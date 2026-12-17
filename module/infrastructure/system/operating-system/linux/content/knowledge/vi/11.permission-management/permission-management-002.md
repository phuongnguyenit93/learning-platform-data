# Chủ sở hữu, nhóm sở hữu và thay đổi bằng chown, chgrp

Một tệp được tạo bằng `sudo` có thể thuộc root dù nằm trong thư mục làm việc của người dùng. Một thư mục dự án đã đổi sang nhóm chung vẫn có thể chứa nhiều tệp mang nhóm cũ. Một lệnh đổi owner đi qua symlink có thể tác động đến tệp đích thay vì bản thân liên kết. Muốn xử lý đúng, cần xác định **đối tượng nào đang được thay đổi, UID/GID nào sẽ được ghi và quyền truy cập nào thực sự phát sinh sau đó**.

Bài thuộc chương Phân quyền của module OPERATING_SYSTEM_LINUX. Nội dung phục vụ quản trị máy trạm và máy chủ Ubuntu: đọc thông tin sở hữu, dùng `chown`/`chgrp` có phạm vi, xác minh kết quả và chẩn đoán lỗi. Các ví dụ dùng GNU coreutils; phần lab được thiết kế cho một máy ảo Ubuntu riêng với hệ thống tệp Linux thông thường như ext4.

## 1. Những điều cần làm được sau bài

- Phân biệt user sở hữu, group sở hữu và quyền `rwx`.
- Đọc cả tên lẫn UID/GID số để tránh nhầm do tra cứu tài khoản.
- Chọn cú pháp đổi riêng owner, riêng group hoặc cả hai.
- Giải thích ai được phép đổi owner/group và vì sao có quyền ghi dữ liệu vẫn có thể bị từ chối `chown`.
- Phân biệt đổi symlink với đổi tệp được symlink trỏ đến.
- Nhận ra hard link cùng dùng một đối tượng và hiểu phạm vi của thay đổi đệ quy.
- Kiểm tra metadata và hành động đọc/ghi thực tế sau khi thay đổi.

Bài không yêu cầu sửa sở hữu của home thật, thư mục hệ thống hoặc dữ liệu dịch vụ đang chạy. Các lệnh trong phần lab chỉ là hướng dẫn thực hành; chúng chưa được thực thi trên máy của bạn.

## 2. Mỗi đối tượng có một owner và một group sở hữu

Trên hệ thống tệp Linux thông thường, metadata của một tệp hoặc thư mục chứa:

- **UID sở hữu:** số định danh user sở hữu.
- **GID sở hữu:** số định danh group sở hữu.
- Mode, loại đối tượng và những metadata khác.

Tên như `labown_a` hoặc `labown_team` là cách công cụ trình bày các số qua cơ chế tra cứu tài khoản. Metadata sở hữu không lưu một danh sách mọi tên người được phép truy cập. Một đối tượng có thể có ACL bổ sung, nhưng ACL là lớp khác với cặp owner/group. [inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html)

Ví dụ minh họa:

```text
-rw-r----- 1 labown_a labown_team 42 ... report.txt
```

Trong mô hình quyền cơ bản, không có ACL hoặc đặc quyền bổ sung:

| Thành phần | Dữ kiện trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| Owner | labown_a | Lớp quyền owner là `rw-` |
| Group sở hữu | labown_team | Tiến trình thuộc nhóm phù hợp dùng lớp quyền group `r--` nếu không khớp owner |
| Others | Mọi danh tính còn lại | Lớp quyền others là `---` |
| Mode | 0640 | Biểu diễn các bit quyền; không phải UID/GID |

Nhóm sở hữu không tự cho mọi thành viên quyền ghi. Trong ví dụ, thành viên labown_team chỉ được đọc theo lớp group. Khi UID của tiến trình khớp owner, lớp owner được áp dụng trong mô hình cơ bản; không cộng tùy ý quyền owner, group và others để chọn cách có lợi nhất.

### 2.1. Owner không phải nhật ký người tạo

Owner hiện tại có thể được quản trị viên thay đổi sau khi tạo. Vì vậy, thấy tệp thuộc một người không chứng minh người đó là người đã tạo nội dung hoặc thực hiện thay đổi gần nhất.

Đổi tên tài khoản cũng không tự đổi số UID đã ghi trên mọi tệp. Khi xóa tài khoản rồi tạo tài khoản khác dùng lại UID cũ, các tệp mang UID ấy có thể được hiển thị bằng tên mới. Đây là lý do cần ghi nhận UID/GID số khi chuyển dữ liệu hoặc xử lý người dùng đã nghỉ việc.

### 2.2. Owner của thư mục không tự là owner mọi tệp bên trong

Thư mục và từng tệp con là những đối tượng riêng. Đổi sở hữu của thư mục bằng lệnh không đệ quy không đổi sở hữu của các tệp đã tồn tại trong đó.

Đối với đối tượng mới, owner thường theo danh tính thực thi tạo nó; chính xác trên Linux là filesystem UID, thông thường bằng effective UID. Group của đối tượng mới phụ thuộc ngữ cảnh tạo, hệ thống tệp, tùy chọn mount và setgid trên thư mục cha. Đổi group của thư mục hôm nay không tự hồi tố group cho các tệp cũ.

Vì vậy, thiết kế thư mục dùng chung thường cần xem đồng thời group sở hữu, quyền thư mục, cơ chế kế thừa cho tệp mới và quyền của tệp đã có. Một lệnh `chgrp` không giải quyết tất cả những phần đó.

## 3. Quan sát trước khi thay đổi

### 3.1. Xem chính đối tượng, tránh vô tình chỉ liệt kê nội dung

```bash
ls -l -- /duong/dan/tep
ls -ld -- /duong/dan/thu-muc
ls -ln -- /duong/dan/tep
```

- `ls -l` in tên owner và group khi tra được.
- `ls -ld` xem bản thân thư mục; thiếu `-d` thường sẽ xem các mục bên trong.
- `ls -ln` in UID/GID số, hữu ích khi tên không tra được hoặc có xung đột giữa tài khoản local và tài khoản miền.

Các đường dẫn trên là chỗ giữ chỗ, không phải đường dẫn để chạy nguyên xi.

### 3.2. Dùng stat để đối chiếu trường cần thiết

Trên Ubuntu với GNU `stat`:

```bash
stat -c 'type=%F uid=%u(%U) gid=%g(%G) mode=%a inode=%i links=%h path=%n' -- /duong/dan/tep
```

Các trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| `%u`, `%g` | UID và GID số |
| `%U`, `%G` | Tên owner và group nếu được tra cứu |
| `%a` | Mode dạng bát phân |
| `%i` | Số inode trong hệ thống tệp |
| `%h` | Số hard link |
| `%F` | Loại đối tượng |

Đây là định dạng của GNU coreutils; nếu dùng môi trường khác, đọc manual cục bộ trước khi sao chép tùy chọn. [stat(1)](https://manpages.debian.org/bookworm/coreutils/stat.1.en.html)

### 3.3. Xác nhận người và nhóm đích

```bash
getent passwd labown_a
getent group labown_team
id labown_a
id
```

Ba lệnh đầu tra dữ liệu về tài khoản/nhóm được đặt tên. `id` không có đối số quan sát danh tính của tiến trình hiện tại. Sau khi chỉnh thành viên nhóm, một phiên cũ có thể chưa mang nhóm mà `id labown_a` đã tra ra.

Nếu một tên được kỳ vọng là tài khoản miền, cần xác nhận tên chuẩn và UID/GID qua NSS/SSSD trước khi đổi sở hữu. Thông báo `invalid user` hoặc `invalid group` không được giải quyết bằng cách đổi mode tệp.

## 4. chown: chọn đúng thành phần sẽ đổi

Cú pháp cơ bản của GNU `chown`:

```text
chown [tùy_chọn] [owner][:group] đối_tượng...
```

Các ví dụ sau minh họa cú pháp; chỉ dùng tên và đường dẫn thật sau khi đã xác định phạm vi:

| Lệnh | Owner sau lệnh | Group sau lệnh |
| --- | --- | --- |
| `chown labown_b report.txt` | labown_b | Giữ group hiện tại |
| `chown labown_b:labown_team report.txt` | labown_b | labown_team |
| `chown :labown_team report.txt` | Giữ owner hiện tại | labown_team |
| `chown labown_b: report.txt` | labown_b | Group đăng nhập/chính được tra cho labown_b |

**Dấu hai chấm cuối không có nghĩa “giữ nguyên group”.** Khi muốn đổi riêng owner, dùng tên owner không kèm dấu hai chấm. Khi muốn cặp rõ ràng, ghi đầy đủ `owner:group`. [chown(1)](https://manpages.debian.org/bookworm/coreutils/chown.1.en.html)

Ví dụ có phân tách tùy chọn và đường dẫn:

```bash
sudo chown labown_a:labown_team -- /srv/labown-demo/files/report.txt
```

`--` kết thúc phần tùy chọn. Đặt dấu nháy cho đường dẫn có khoảng trắng hoặc biến shell:

```bash
sudo chown labown_a:labown_team -- '/srv/labown-demo/files/report draft.txt'
```

Không chèn khoảng trắng vào giữa owner, dấu hai chấm và group. Không dùng dấu chấm thay cho dấu hai chấm chỉ vì đã gặp cú pháp cũ trên một hệ thống khác.

### 4.1. Dùng ID số khi cần, nhưng phải biết chúng đại diện ai

`chown` cũng có thể nhận UID/GID số. Điều này hữu ích khi khôi phục dữ liệu hoặc làm việc với số ID chưa tra được tên. Tuy nhiên, một số UID trên máy nguồn không mặc nhiên là cùng người trên máy đích.

Trước khi áp dụng ID số, đối chiếu:

- ID trên tệp hoặc bản sao lưu.
- ID mong muốn trong nguồn tài khoản hiện tại.
- Phạm vi hệ thống tệp và cơ chế ánh xạ nếu có NFS, container hoặc thư mục miền.

Không đổi ownership sang UID của người đang đăng nhập chỉ để hết thấy số lạ trong `ls -l`.

### 4.2. Đổi ownership không tự chuyển dữ liệu tài khoản

`chown` sửa metadata của đối tượng được chỉ định. Nó không chuyển thư mục home, không đổi nội dung cấu hình, không thêm người dùng vào nhóm và không cấp quyền sudo.

Sau khi chuyển dữ liệu của một dịch vụ sang tài khoản khác, còn cần kiểm tra tiến trình thật chạy bằng ai, đường dẫn cấu hình, mode/ACL và những tệp nào chỉ được phép đọc. Chỉ chuyển ownership của những đối tượng thuộc phạm vi dữ liệu đã xác định.

## 5. chgrp: diễn đạt rõ việc chỉ đổi group

Cú pháp:

```bash
chgrp labown_team -- report.txt
```

`chgrp` đổi group sở hữu và giữ owner. Nó tương ứng về mục tiêu với:

```bash
chown :labown_team -- report.txt
```

Khi yêu cầu công việc chỉ là “giao tệp này cho nhóm dự án”, dùng `chgrp` giúp người đọc nhận ra ngay rằng owner không nằm trong thay đổi dự định.

GNU `chgrp` cũng hỗ trợ các tùy chọn như `-c`, `-v`, `--reference`, `-h` và `-R`. `--reference` của chgrp chỉ lấy group từ đối tượng mẫu. [chgrp(1)](https://manpages.debian.org/bookworm/coreutils/chgrp.1.en.html)

Ví dụ:

```bash
sudo chgrp -c labown_team -- /srv/labown-demo/files/report.txt
```

`-c` in thông báo khi có thay đổi; `-v` in thông tin cho từng đối tượng được xử lý. Không thêm `-f` để che lỗi trong lúc đang chẩn đoán một thay đổi ownership.

Đổi group sang labown_team nhưng giữ mode 0600 vẫn không cho thành viên nhóm khác đọc tệp. Mode 0640 thì cho group đọc; mode 0660 mới cho group đọc và ghi trong mô hình quyền cơ bản. Hãy xác định quyền cần thiết trước khi chọn group đích.

## 6. Ai có thể đổi owner hoặc group?

Trên Linux thông thường:

- Đổi owner sang một UID khác cần đặc quyền phù hợp, cụ thể là `CAP_CHOWN` trong ngữ cảnh áp dụng.
- Owner của tệp có thể đổi group sang GID hiệu lực hoặc một nhóm bổ sung mà tiến trình thực hiện đang mang.
- Tiến trình đặc quyền phù hợp có thể thay group vượt giới hạn của owner thường.

Quyền ghi nội dung tệp không đồng nghĩa có quyền đổi owner/group. Một người dùng thường cũng không thể tự “tặng” tệp của mình cho người khác bằng `chown` chỉ vì người kia đồng ý. [chown(2)](https://man7.org/linux/man-pages/man2/chown.2.html)

| Người thực hiện trong trường hợp không có đặc quyền bổ sung | Thao tác | Kết quả dự kiến |
| --- | --- | --- |
| Owner, có nhóm dự án trong credential hiện tại | `chgrp` tệp sang nhóm dự án | Có thể được phép |
| Owner, không mang nhóm đích | `chgrp` sang nhóm đó | Bị từ chối |
| Người không phải owner nhưng được group cấp quyền ghi | Đổi ownership tệp | Không được cấp chỉ nhờ quyền ghi |
| Owner thường | Đổi owner sang user khác | Bị từ chối |
| Quản trị viên qua sudo được cấp quyền | Đổi owner/group trong phạm vi được phép | Có thể được phép, còn tùy hệ thống tệp và hạn chế khác |

Trong lab, `sudo -u labown_a -- chgrp ...` là cách quản trị viên chạy phép thử bằng labown_a. Lệnh `chgrp` bên trong mang quyền của tài khoản đích, không tự giữ toàn bộ quyền root chỉ vì bên ngoài đã dùng sudo.

### 6.1. Là owner cũng không có nghĩa mọi thao tác dữ liệu đều được phép

Owner có mode 0400 không được ghi nội dung bằng một phép mở tệp thông thường nếu không có đặc quyền khác, dù owner thường có thể thay mode để cấp quyền phù hợp cho mình. Người chỉ được ACL hoặc group cấp quyền ghi không tự trở thành owner.

Việc xóa/đổi tên một mục chủ yếu liên quan đến quyền trên thư mục chứa và các điều kiện như sticky bit. Đổi owner của tệp không tự cho phép xóa nó ở mọi thư mục.

### 6.2. Đổi ownership có thể ảnh hưởng metadata đặc quyền

Trên Linux, khi ownership của tệp thực thi thay đổi, setuid/setgid và file capabilities có thể bị xóa theo quy tắc của nhân. Không giả định mọi bit đặc biệt được giữ nguyên, kể cả khi thao tác do quản trị viên thực hiện.

Sau khi chạm đến chương trình có đặc quyền, cần kiểm tra lại mode/capabilities và khôi phục qua quy trình đáng tin cậy của gói hoặc triển khai, không bật lại các bit một cách máy móc. Lab chỉ dùng tệp văn bản thường để tránh trộn nội dung này vào phép thử cơ bản.

## 7. Đổi link hay đổi đối tượng được link trỏ tới?

### 7.1. Symlink là đối tượng riêng

Một symbolic link chứa đường dẫn tới tên khác. Nó có owner/group riêng, tách khỏi owner/group của đích. Khi đổi ownership của một đường dẫn là symlink, cần nói rõ muốn thay bên nào.

Với GNU `chown` và thao tác không đệ quy:

```bash
sudo chown --dereference labown_b:labown_team -- /srv/labown-demo/report-link
sudo chown -h labown_a:labown_a -- /srv/labown-demo/report-link
```

- `--dereference` tác động lên đích của liên kết.
- `-h` hay `--no-dereference` tác động lên chính symlink.

Dùng tùy chọn tường minh giúp kết quả dễ kiểm tra hơn. Với link hỏng, thao tác trên đích không thể hoàn tất vì không có đối tượng đích, trong khi thao tác lên bản thân link là việc khác.

Kiểm tra riêng hai đối tượng:

```bash
stat -c 'type=%F owner=%U:%G mode=%a path=%n' -- /srv/labown-demo/report-link
stat -L -c 'type=%F owner=%U:%G mode=%a path=%n' -- /srv/labown-demo/report-link
```

GNU `stat` không có `-L` quan sát link ở vị trí cuối; thêm `-L` theo link đến đích.

Trên Linux, mode 0777 thường thấy ở symlink thông thường không cấp quyền đọc/ghi nội dung đích cho mọi người. Ownership của link vẫn có thể liên quan đến quy tắc sticky directory và bảo vệ symlink. [symlink(7)](https://man7.org/linux/man-pages/man7/symlink.7.html)

`-h` không có nghĩa bỏ qua mọi symlink ở các thư mục cha của đường dẫn. Hãy xác nhận đường dẫn gốc và các thành phần cha trước khi dùng đặc quyền trên một cây do người khác có thể thay đổi.

### 7.2. Hard link là nhiều tên cho cùng đối tượng

Hai hard link cùng hệ thống tệp trỏ đến cùng inode. Vì vậy, đổi owner/group qua một tên sẽ được thấy qua tên còn lại; không có cặp ownership độc lập cho mỗi tên.

Ví dụ khái niệm:

```text
report.txt -----+
                +---- cùng inode: UID A, GID team, mode 0640
report-copy ---+
```

Nếu đó là hai hard link, `chown` qua report-copy cũng thay owner nhìn qua report.txt. Nếu chỉ là hai bản sao dữ liệu có inode khác nhau, thay một bên không tự thay bên kia.

So sánh cả số thiết bị và inode khi cần xác nhận danh tính đối tượng; số inode chỉ duy nhất trong cùng hệ thống tệp. Số link lớn hơn 1 là dấu hiệu cần xem xét phạm vi tác động. Đường dẫn có vẻ nằm trong cây đã chọn không bảo đảm đối tượng không có thêm hard link ở nơi khác.

## 8. Đệ quy, điều kiện hiện tại và đối tượng mẫu

### 8.1. -R đổi cả cây, không chỉ thư mục gốc

```bash
sudo chown -R -h -P --preserve-root labown_a:labown_team -- /srv/labown-demo/archive
```

Đây là ví dụ chỉ dành cho cây lab đã được kiểm tra:

- `-R` xử lý thư mục và các mục bên dưới.
- `-P` không đi vào symlink trỏ tới thư mục khi duyệt cây.
- `-h` chọn thay metadata của symlink thay vì theo nó để đổi đích.
- `--preserve-root` từ chối thao tác đệ quy lên `/`.

Hai câu hỏi “có duyệt theo link vào cây khác không?” và “đổi link hay đích?” là hai câu hỏi riêng. Các tùy chọn `-H` và `-L` điều khiển việc đi theo symlink khi duyệt; đừng đổi chúng để vượt một lỗi mà chưa xác định đối tượng nằm ở đâu.

`--preserve-root` không bảo vệ mọi đường dẫn quan trọng như `/home` hoặc thư mục dữ liệu ứng dụng. `-P` không ngăn vượt qua mount point và không làm hard link trở thành đối tượng độc lập. Lệnh đệ quy vẫn cần phạm vi được khảo sát, quyền truy cập thích hợp và cây đủ ổn định để không bị thay đổi giữa lúc kiểm tra và thực hiện.

Đổi riêng một tệp hoặc một thư mục không cần `-R`. Đổi toàn bộ cây cũng không phải giao dịch nguyên tử: lỗi ở giữa không tự hoàn tác những mục đã đổi trước đó.

### 8.2. --from chỉ chọn những mục còn khớp cặp cũ

Ví dụ:

```bash
sudo chown -c --from=labown_a:labown_team labown_b:labown_team -- /srv/labown-demo/files/report.txt
```

Lệnh chỉ thực hiện thay đổi khi ownership hiện tại khớp điều kiện cũ. Có thể dùng điều kiện owner hoặc group riêng theo cú pháp GNU, nhưng ghi đủ cặp khi đó là điều bạn đã khảo sát.

Nếu không khớp, đối tượng có thể được bỏ qua mà không có lỗi thực thi. Vì vậy, mã thoát 0 không đủ để kết luận ownership đích đã được áp dụng; vẫn phải đọc lại metadata. `--from` giúp thu hẹp đối tượng phù hợp, không thay thế việc khóa phạm vi hoặc giải quyết mọi tình huống thay đổi đồng thời.

### 8.3. --reference lấy ownership từ mẫu, không sao chép dữ liệu

```bash
sudo chown --reference=/srv/labown-demo/files/template.txt -- /srv/labown-demo/files/report.txt
sudo chgrp --reference=/srv/labown-demo/files/template.txt -- /srv/labown-demo/files/report.txt
```

- `chown --reference` lấy cả owner và group của mẫu.
- `chgrp --reference` chỉ lấy group.
- Hai lệnh không sao chép nội dung và không phải lệnh sao chép mode.

Chọn một tệp mẫu thường, được bảo vệ và đã kiểm tra. Không dựa vào một mẫu có thể bị người khác thay ownership ngay trước lúc chạy. Nếu cây ban đầu có nhiều cặp owner/group khác nhau, một mẫu duy nhất cũng không thể khôi phục toàn bộ trạng thái ban đầu.

## 9. Lab: đổi owner/group và kiểm tra tác động thật

### 9.1. Dữ kiện và điều kiện bắt đầu

Thực hiện trên máy ảo Ubuntu riêng, dùng tài khoản quản trị thường đã được phép chạy các lệnh sudo trong bài. Không thực hiện bằng root shell và không thay tên lab bằng tài khoản dịch vụ thật.

| Đối tượng | Giá trị | Vai trò |
| --- | --- | --- |
| Người dùng A | `labown_a` | Owner ban đầu của tệp báo cáo |
| Người dùng B | `labown_b` | Nhận quyền đọc qua nhóm, sau đó nhận ownership |
| Nhóm dự án | `labown_team` | Cả A và B là thành viên |
| Nhóm ngoài | `labown_other` | A và B không là thành viên |
| Gốc lab | `/srv/labown-demo` | Root sở hữu, cho phép đi qua để kiểm tra tệp |
| Tệp báo cáo | `/srv/labown-demo/files/report.txt` | Đối tượng thay ownership chính |

Tài khoản được tạo với nhóm chính riêng cùng tên. Lab giả định hệ thống tệp hỗ trợ UID/GID và không có default ACL hoặc giới hạn bổ sung làm thay đổi kết quả cơ bản.

Trước khi tạo, chạy:

```bash
id -u
sudo -v
getent passwd labown_a
getent passwd labown_b
getent group labown_a
getent group labown_b
getent group labown_team
getent group labown_other
sudo ls -ld -- /home/labown_a /home/labown_b /srv/labown-demo
```

Chỉ tiếp tục khi UID hiện tại khác 0, quyền sudo cần thiết đã được cấp, các tên chưa có và cả ba đường dẫn chưa tồn tại. Phân biệt lỗi “không có đường dẫn” với lỗi không đủ quyền kiểm tra. Nếu đối tượng đã tồn tại hoặc nguồn tài khoản đang lỗi, dừng phần tạo; không xóa hay ghi đè dữ liệu để làm cho lab chạy được.

### 9.2. Tạo tài khoản và tệp văn bản

```bash
sudo groupadd labown_team
sudo groupadd labown_other
sudo useradd -m -U -s /bin/bash labown_a
sudo useradd -m -U -s /bin/bash labown_b
sudo usermod -aG labown_team labown_a
sudo usermod -aG labown_team labown_b

sudo install -d -o root -g root -m 0755 /srv/labown-demo
sudo install -d -o root -g root -m 0755 /srv/labown-demo/files

printf 'report-data\n' | sudo tee /srv/labown-demo/files/report.txt > /dev/null
sudo chown labown_a:labown_a -- /srv/labown-demo/files/report.txt
sudo chmod 0640 -- /srv/labown-demo/files/report.txt
```

Không đặt mật khẩu cho các tài khoản lab, không thêm chúng vào nhóm sudo. Quản trị viên chạy phép thử bằng `sudo -u`.

Xác minh trước khi đi tiếp:

```bash
sudo -u labown_a -- id
sudo -u labown_b -- id
getent group labown_other
stat -c 'owner=%U:%G uid=%u gid=%g mode=%a path=%n' -- /srv/labown-demo/files/report.txt
```

Mong đợi:

- A và B có nhóm labown_team trong credential của tiến trình thử mới.
- A và B không có GID của labown_other.
- Tệp là labown_a:labown_a, mode 640.
- Các thư mục cha cho phép B đi qua, để phép thử tiếp theo chỉ tập trung vào quyền tệp.

Nếu một bước tạo thất bại, dừng và kiểm tra trạng thái đã có. Không suy luận từ một lab chỉ tạo được một phần.

### 9.3. Owner đổi group sang nhóm mình đang mang

Trước khi đổi group, B thử đọc:

```bash
sudo -u labown_b -- cat /srv/labown-demo/files/report.txt
printf 'read_before_exit=%s\n' "$?"
```

Mong đợi: bị từ chối, mã thoát khác 0. B không phải owner, không thuộc nhóm chính riêng labown_a và others không có quyền đọc.

A thực hiện đổi riêng group:

```bash
sudo -u labown_a -- chgrp -c labown_team -- /srv/labown-demo/files/report.txt
printf 'chgrp_exit=%s\n' "$?"
stat -c 'owner=%U:%G mode=%a' -- /srv/labown-demo/files/report.txt
```

Mong đợi: chgrp thành công, owner vẫn labown_a, group thành labown_team và mode thường vẫn là 640.

B đọc lại rồi thử ghi nối:

```bash
sudo -u labown_b -- cat /srv/labown-demo/files/report.txt
printf 'read_after_exit=%s\n' "$?"

sudo -u labown_b -- /bin/sh -c 'printf "should-not-write\n" >> /srv/labown-demo/files/report.txt'
printf 'write_after_exit=%s\n' "$?"
```

Mong đợi: đọc thành công, ghi bị từ chối. Đổi group đã cho B rơi vào lớp group có `r--`; nó không tự biến quyền đó thành `rw-`.

### 9.4. Ba trường hợp từ chối cần giải thích được

**A muốn đổi group sang nhóm không mang:**

```bash
sudo -u labown_a -- chgrp labown_other -- /srv/labown-demo/files/report.txt
printf 'nonmember_group_exit=%s\n' "$?"
```

Mong đợi: thất bại. A là owner nhưng không mang nhóm đích.

**B muốn đổi group của tệp không thuộc mình:**

```bash
sudo -u labown_b -- chgrp labown_b -- /srv/labown-demo/files/report.txt
printf 'not_owner_exit=%s\n' "$?"
```

Mong đợi: thất bại. B có nhóm labown_b, nhưng không phải owner của tệp.

**A muốn chuyển owner sang B:**

```bash
sudo -u labown_a -- chown labown_b -- /srv/labown-demo/files/report.txt
printf 'give_away_exit=%s\n' "$?"
```

Mong đợi: thất bại vì tiến trình A thông thường không có đặc quyền đổi UID sở hữu sang người khác.

Đọc lại trạng thái:

```bash
stat -c 'owner=%U:%G mode=%a' -- /srv/labown-demo/files/report.txt
```

Tệp vẫn phải là labown_a:labown_team, mode 640. Lỗi ở ba phép thử này là kết quả cần quan sát, không phải lý do mở quyền 0777.

### 9.5. Quản trị viên chuyển owner, giữ group

Quản trị viên thực hiện với điều kiện cặp hiện tại đã được xác minh:

```bash
sudo chown -c --from=labown_a:labown_team labown_b -- /srv/labown-demo/files/report.txt
printf 'admin_chown_exit=%s\n' "$?"
stat -c 'owner=%U:%G mode=%a' -- /srv/labown-demo/files/report.txt
```

Mong đợi: owner thành labown_b, group vẫn labown_team vì không có dấu hai chấm sau owner mới.

Bây giờ thử ghi bằng từng người:

```bash
sudo -u labown_a -- /bin/sh -c 'printf "old-owner-write\n" >> /srv/labown-demo/files/report.txt'
printf 'old_owner_write_exit=%s\n' "$?"

sudo -u labown_b -- /bin/sh -c 'printf "new-owner-write\n" >> /srv/labown-demo/files/report.txt'
printf 'new_owner_write_exit=%s\n' "$?"
```

Mong đợi:

- A không ghi được vì nay chỉ còn quyền group đọc.
- B ghi được nhờ lớp owner có quyền ghi.
- Nội dung báo cáo giữ dòng gốc và có thêm dòng `new-owner-write`.

Chạy lại cùng lệnh có `--from=labown_a:labown_team` sẽ không còn khớp cặp hiện tại. Nó có thể không đổi gì mà vẫn kết thúc không lỗi. Luôn đọc lại `stat`; đừng dùng mỗi mã thoát để khẳng định đã đổi đúng ownership.

### 9.6. Lấy ownership từ một tệp mẫu

Tạo tệp mẫu khác nội dung và khác mode:

```bash
printf 'template-data\n' | sudo tee /srv/labown-demo/files/template.txt > /dev/null
sudo chown labown_a:labown_team -- /srv/labown-demo/files/template.txt
sudo chmod 0600 -- /srv/labown-demo/files/template.txt

sudo chown --reference=/srv/labown-demo/files/template.txt -- /srv/labown-demo/files/report.txt
stat -c 'owner=%U:%G mode=%a path=%n' -- /srv/labown-demo/files/template.txt /srv/labown-demo/files/report.txt
sudo cat /srv/labown-demo/files/report.txt
```

Mong đợi:

- Hai tệp cùng owner/group labown_a:labown_team.
- Template có mode 600, report vẫn mode 640 trong lab văn bản thường này.
- Report không bị thay nội dung bằng `template-data`.

Để quan sát `chgrp --reference` riêng:

```bash
sudo chgrp labown_b -- /srv/labown-demo/files/report.txt
sudo chgrp --reference=/srv/labown-demo/files/template.txt -- /srv/labown-demo/files/report.txt
stat -c 'owner=%U:%G mode=%a' -- /srv/labown-demo/files/report.txt
```

Kết quả cuối là labown_a:labown_team. Trong hai thao tác chỉ đổi group vừa rồi, owner labown_a không nằm trong thành phần được đổi.

### 9.7. Đổi symlink và đổi đích là hai phép thử

Tạo link bằng quản trị viên trong gốc lab do root quản lý:

```bash
sudo ln -s -- files/report.txt /srv/labown-demo/report-link
stat -c 'type=%F owner=%U:%G path=%n' -- /srv/labown-demo/report-link
stat -L -c 'type=%F owner=%U:%G path=%n' -- /srv/labown-demo/report-link
```

Sau đó đổi chính link:

```bash
sudo chown -h labown_b:labown_b -- /srv/labown-demo/report-link
stat -c 'type=%F owner=%U:%G path=%n' -- /srv/labown-demo/report-link
stat -L -c 'type=%F owner=%U:%G path=%n' -- /srv/labown-demo/report-link
```

Mong đợi: symlink mang labown_b:labown_b, tệp đích vẫn labown_a:labown_team.

Bây giờ chọn rõ việc đổi đích:

```bash
sudo chown --dereference labown_b:labown_team -- /srv/labown-demo/report-link
stat -c 'type=%F owner=%U:%G path=%n' -- /srv/labown-demo/report-link
stat -L -c 'type=%F owner=%U:%G path=%n' -- /srv/labown-demo/report-link
```

Mong đợi: tệp đích thành labown_b:labown_team; ownership riêng của link vẫn labown_b:labown_b. Không suy quyền truy cập báo cáo từ mode 777 hiển thị trên symlink.

### 9.8. Hard link làm thay đổi hiện qua nhiều tên

Tạo thêm một tên cho chính inode báo cáo:

```bash
sudo ln -- /srv/labown-demo/files/report.txt /srv/labown-demo/files/report-alias.txt
stat -c 'dev=%d inode=%i links=%h owner=%U:%G path=%n' -- /srv/labown-demo/files/report.txt /srv/labown-demo/files/report-alias.txt
```

Mong đợi: cùng số thiết bị và inode, số link là 2 trong lab vừa tạo.

Đổi group qua tên alias:

```bash
sudo chgrp labown_other -- /srv/labown-demo/files/report-alias.txt
stat -c 'dev=%d inode=%i owner=%U:%G path=%n' -- /srv/labown-demo/files/report.txt /srv/labown-demo/files/report-alias.txt
```

Cả hai tên đều thấy group labown_other vì đó là cùng metadata. Việc thay một tên không tạo ra một bản sao ownership riêng.

Khôi phục group dự án cho inode để các bước sau có trạng thái rõ:

```bash
sudo chgrp labown_team -- /srv/labown-demo/files/report.txt
stat -c 'owner=%U:%G path=%n' -- /srv/labown-demo/files/report.txt /srv/labown-demo/files/report-alias.txt
```

Cả hai trở lại labown_b:labown_team. Ownership của bản thân report-link không tham gia thay đổi này.

### 9.9. Đệ quy trong một cây nhỏ đã biết

Tạo cây con mới; bước preflight đảm bảo toàn bộ gốc lab ban đầu chưa có:

```bash
sudo install -d -o root -g root -m 0755 /srv/labown-demo/archive
sudo install -d -o root -g root -m 0755 /srv/labown-demo/archive/sub
printf 'archived-data\n' | sudo tee /srv/labown-demo/archive/sub/item.txt > /dev/null
sudo chmod 0644 -- /srv/labown-demo/archive/sub/item.txt

sudo find -P /srv/labown-demo/archive -maxdepth 2 -printf '%y %u:%g %m %p\n'
```

Đọc toàn bộ danh sách nhỏ này. Lab không đặt symlink hoặc mount point vào archive. Chỉ khi thấy đúng các đối tượng mới được tạo, thực hiện:

```bash
sudo chown -R -h -P --preserve-root --from=root:root labown_a:labown_team -- /srv/labown-demo/archive
printf 'recursive_exit=%s\n' "$?"

sudo find -P /srv/labown-demo/archive -maxdepth 2 -printf '%y %u:%g %m %p\n'
stat -c 'owner=%U:%G mode=%a path=%n' -- /srv/labown-demo/files/report.txt
```

Mong đợi: archive, sub và item.txt cùng chuyển sang labown_a:labown_team. Các thư mục thường giữ mode 755, tệp văn bản giữ mode 644. Report ngoài cây archive vẫn là labown_b:labown_team.

Đừng suy ra từ ví dụ nhỏ rằng mọi cây thật đều đồng nhất root:root. Nếu chỉ một số mục khớp `--from`, chỉ những mục ấy thuộc phạm vi thay đổi theo điều kiện.

### 9.10. Hoàn tất và ghi nhận

Ghi lại cặp owner/group và mode ở các mốc chính, cùng kết quả đọc/ghi của A và B. Thoát mọi shell lab còn mở và xác nhận bạn vẫn quản trị từ tài khoản thường.

Bài giữ dữ liệu để đối chiếu, không tự chạy xóa đệ quy. Khi dọn máy ảo, đối chiếu chính xác tài khoản, nhóm, home và đường dẫn đã tạo; không áp dụng lệnh dọn cho dữ liệu ngoài lab.

## 10. Chọn mô hình sở hữu theo nhu cầu quản trị

### 10.1. Dữ liệu ghi của dịch vụ

Một thư mục trạng thái do ứng dụng cần tạo/sửa tệp có thể thuộc tài khoản chạy ứng dụng. Tuy nhiên, mã chương trình, cấu hình quản trị và dữ liệu ghi không nhất thiết cùng một owner.

Ví dụ thiết kế:

| Loại dữ liệu | Cặp sở hữu có thể phù hợp | Quyền cần kiểm tra |
| --- | --- | --- |
| Tệp cấu hình chỉ cho dịch vụ đọc | Root làm owner, group dịch vụ | Dịch vụ đọc được nhưng không tự sửa cấu hình |
| Dữ liệu trạng thái dịch vụ cần ghi | Tài khoản dịch vụ làm owner | Ghi được đúng thư mục dữ liệu |
| Tệp bàn giao cho nhóm cộng tác | Owner chịu trách nhiệm, group dự án | Group có quyền đọc/ghi đúng nhu cầu |
| Mã triển khai | Tài khoản quản lý triển khai theo thiết kế | Tài khoản chạy ứng dụng có được sửa mã hay chỉ đọc |

Đây là các mẫu để suy nghĩ, không phải cặp cụ thể áp dụng cho mọi phần mềm. Trước khi chạy chown, đọc yêu cầu của dịch vụ và kiểm tra danh tính tiến trình đang chạy. Không đổi toàn bộ thư mục của gói sang tài khoản ứng dụng chỉ vì một tệp dữ liệu cần được ghi.

### 10.2. Thư mục nhóm có cả tệp cũ và tệp mới

Nếu chỉ đổi group của thư mục dự án:

- Các tệp cũ không tự đổi group khi thiếu đệ quy.
- Quyền group hiện tại của tệp vẫn có thể là chỉ đọc hoặc không có quyền.
- Tệp mới cần cơ chế tạo phù hợp để nhận group và mode mong muốn.

Khi cần kế thừa group, xem setgid trên thư mục; khi cần quyền mặc định nhất quán, xem umask và default ACL. Thay đổi ownership là một phần của thiết kế truy cập, không thay thế việc kiểm soát cách tệp mới được tạo.

### 10.3. Khôi phục hoặc chuyển dữ liệu giữa máy

Bản sao lưu có thể chứa nhiều owner/group khác nhau. Tên giống nhau giữa hai máy không bảo đảm UID/GID giống nhau; các số giống nhau cũng có thể đại diện người khác nếu hệ thống quản lý tài khoản không thống nhất.

Trước khi chuyển:

1. Ghi nhận mapping nguồn và đích theo phạm vi dữ liệu.
2. Chọn cách sao chép/khôi phục có chủ đích đối với owner/group.
3. Xác minh số ID sau khi dữ liệu nằm trên đích.
4. Chỉ sửa những đối tượng có mapping đã xác định.

Một lệnh chown đệ quy về “người dùng hiện tại” sẽ làm mất sự phân biệt giữa tệp của các tài khoản nếu cây ban đầu có nhiều owner.

## 11. Chẩn đoán khi lệnh không đạt kết quả

Luôn giữ thông báo lỗi và đọc lại metadata. Nếu xử lý nhiều đối tượng, một số mục có thể đã đổi trong khi các mục khác thất bại.

| Dấu hiệu | Hướng kiểm tra |
| --- | --- |
| `invalid user` hoặc `invalid group` | Tên, cú pháp owner:group, NSS, tài khoản local/miền, UID/GID mong muốn |
| `Operation not permitted` khi người dùng thường đổi owner | Đặc quyền đổi UID sở hữu; không nhầm với quyền ghi dữ liệu |
| `Operation not permitted` khi owner đổi group | Nhóm đích có trong credential của tiến trình không; đối tượng có thuộc người đó không |
| `Permission denied` trên đường dẫn | Quyền tìm kiếm thư mục cha và đối tượng thực tế đang được phân giải |
| `Read-only file system` | Mount và trạng thái hệ thống tệp; sudo không làm mount chỉ đọc thành ghi được |
| Root vẫn bị từ chối | Capability/user namespace, thuộc tính immutable, chính sách hệ thống tệp, NFS/root squashing hoặc hạn chế khác |
| Lệnh kết thúc 0 nhưng cặp sở hữu chưa đổi | Điều kiện `--from` không khớp, đang xem nhầm link/đích, hoặc ngữ nghĩa hệ thống tệp khác |
| Đổi thư mục rồi tệp con vẫn group cũ | Lệnh không đệ quy hoặc mục đó không khớp điều kiện chọn |
| Một tên khác ngoài dự kiến cũng thấy ownership mới | Hard link cùng inode hoặc đã theo symlink |
| Owner/group đúng nhưng ứng dụng vẫn không ghi được | Mode/ACL, thư mục cha, danh tính thật của tiến trình, mount/AppArmor hoặc phạm vi dịch vụ |

Một bộ quan sát nhỏ trên đường dẫn cụ thể:

```bash
id
getent passwd labown_a
getent group labown_team
stat -c 'type=%F uid=%u gid=%g mode=%a dev=%d inode=%i links=%h path=%n' -- /srv/labown-demo/files/report.txt
namei -l /srv/labown-demo/files/report.txt
findmnt -T /srv/labown-demo/files/report.txt
```

Khi cần và hệ thống tệp hỗ trợ, có thể kiểm tra ACL hoặc thuộc tính inode bằng công cụ tương ứng, chẳng hạn `getfacl` và `lsattr`. Đừng tự gỡ thuộc tính bảo vệ chỉ để chown thành công trước khi hiểu vì sao nó được đặt.

FAT/exFAT, một số cấu hình NTFS hoặc mount từ xa có thể trình bày ownership theo tùy chọn mount hoặc cơ chế của máy chủ. Không mặc định rằng mọi phân vùng hỗ trợ thay UID/GID từng tệp giống ext4. Với NFS hoặc container, quyền root nhìn thấy trong một ngữ cảnh cũng không tự đồng nghĩa có toàn bộ quyền trên nguồn dữ liệu.

Nếu tên được tra đúng nhưng số ID không khớp, xử lý mapping trước khi thay hàng loạt. Nếu lệnh đệ quy báo lỗi, không chạy lại rộng hơn hoặc bỏ qua stderr; xác định các mục đã đổi, các mục chưa đổi và nguyên nhân tương ứng.

## 12. Quy trình thay đổi ownership có thể kiểm tra lại

Với công việc quản trị thật, cần đủ dữ kiện để người khác xem lại quyết định:

1. **Nêu nhu cầu cụ thể.** Ai cần đọc/ghi phần nào, tiến trình chạy bằng tài khoản nào?
2. **Xác định phạm vi.** Đường dẫn tuyệt đối, đối tượng hay cây con, có symlink/hard link/mount bên trong không?
3. **Ghi nhận trước thay đổi.** UID/GID số, mode, ACL và metadata đặc biệt liên quan; với cây có nhiều owner, giữ dữ liệu theo từng đối tượng.
4. **Chọn lệnh hẹp nhất đáp ứng nhu cầu.** Chỉ owner thì chown owner; chỉ group thì chgrp; chỉ thêm -R khi cần cả cây.
5. **Giữ lỗi và kiểm tra sau lệnh.** Đọc lại metadata, tìm các mục không khớp kỳ vọng và ghi nhận trường hợp bị bỏ qua.
6. **Thử hành động bằng đúng danh tính.** Chứng minh quyền cần có và kiểm tra một hành động cần bị từ chối.
7. **Đánh giá việc khôi phục.** Dựa trên dữ liệu trước thay đổi và trạng thái hiện tại, không dựa vào một owner cũ đoán chung cho mọi tệp.

Đổi lại cặp owner/group không tự khôi phục setuid/setgid, capabilities, ACL hoặc những metadata khác nếu chúng đã bị thay đổi bởi thao tác liên quan. Với tệp của gói hệ thống, quy trình khôi phục của gói có thể phù hợp hơn việc đoán mode thủ công.

Không cần một cây lab nhỏ phải có cơ chế triển khai phức tạp. Điều cần giữ là khả năng trả lời chính xác: đã đổi đối tượng nào, từ cặp nào sang cặp nào và hành vi nào được kiểm chứng.

## 13. Bài tập tự kiểm tra

Các câu độc lập. Hãy tự giải trước khi đọc phần đối chiếu.

### Bài 1 — Group sở hữu và quyền ghi

Tệp thuộc `labown_a:labown_team`, mode 0640. B thuộc labown_team, không phải owner và không có ACL/đặc quyền khác. B đọc được nhưng không ghi được.

Đây có phải dấu hiệu chgrp thất bại không? Nếu mục tiêu là cộng tác ghi qua nhóm, chỉ đổi owner sang B có đạt đúng mô hình đó không?

### Bài 2 — Dấu hai chấm cuối

Tệp đang là `labown_a:labown_team`. Group chính của B là labown_b. Quản trị viên muốn đổi riêng owner sang B và chạy:

```bash
chown labown_b: report.txt
```

Cặp kết quả dự kiến là gì? Viết cách thể hiện rõ yêu cầu giữ group dự án.

### Bài 3 — Có quyền ghi nhưng không đổi group được

A được quyền ghi một tệp qua group labown_team. Owner của tệp là B. A thuộc cả labown_team và nhóm chính riêng labown_a, nhưng lệnh chgrp tệp sang labown_a bị từ chối.

Vì sao việc A đang mang nhóm đích chưa đủ?

### Bài 4 — Symlink và hard link

Link `shortcut` trỏ đến `report.txt`. Tên `alias.txt` là một hard link của report.txt trong cùng hệ thống tệp.

- Chown với `-h` lên shortcut tác động đến metadata nào?
- Chgrp lên alias.txt được nhìn thấy qua report.txt không?
- Mode 777 của shortcut có cho mọi người đọc report.txt không?

### Bài 5 — Không lỗi nhưng không đổi

Một lệnh chown có `--from=labown_a:labown_team` kết thúc 0. Đọc lại tệp thấy nó vẫn thuộc labown_b:labown_team.

Điều này có thể hợp lệ không? Phép kiểm tra sau lệnh cần ghi nhận gì?

### Bài 6 — Hoàn tác cây có nhiều owner

Cây dữ liệu ban đầu có tệp của ba tài khoản, nhưng một lệnh chown -R đã đổi toàn bộ sang một tài khoản. Người thao tác chỉ nhớ owner của thư mục gốc.

Có thể bảo đảm khôi phục đúng bằng một lệnh chown -R về owner thư mục gốc không? Cần dữ liệu nào?

### Bài 7 — Đã đổi group thư mục

Một thư mục đã chgrp sang nhóm dự án. Các tệp cũ vẫn có nhóm cá nhân; tệp mới đôi lúc cũng có nhóm cá nhân. Thành viên dự án chưa ghi được mọi tệp.

Tách ít nhất ba phần cần kiểm tra thay vì chỉ chạy chgrp lặp lại.

## 14. Gợi ý đối chiếu

**Bài 1.** Không có bằng chứng chgrp thất bại: quyền group của mode 0640 chỉ là đọc. Chuyển owner sang B chỉ đổi ai được dùng lớp owner; nó không cấp quyền ghi qua group cho mọi cộng tác viên. Cần thiết kế mode/ACL phù hợp với nhu cầu dùng chung và giữ owner có chủ đích.

**Bài 2.** Kết quả dự kiến là labown_b:labown_b vì dấu hai chấm cuối yêu cầu group đăng nhập của B. Dùng `chown labown_b report.txt` để đổi riêng owner, hoặc ghi rõ `chown labown_b:labown_team report.txt` khi muốn áp dụng cặp đó.

**Bài 3.** A không phải owner và không có đặc quyền thay ownership phù hợp. Quyền ghi dữ liệu được cấp qua group không trao quyền quản lý owner/group. Điều kiện mang nhóm đích chỉ là một phần của trường hợp owner thường được đổi group.

**Bài 4.** `-h` tác động lên bản thân symbolic link. Thay group qua alias được nhìn thấy qua report vì cùng inode. Mode 777 của symlink thông thường không thay quyền nội dung đích; vẫn phải xét report và đường đi tới nó.

**Bài 5.** Có thể hợp lệ: cặp hiện tại không khớp điều kiện nên đối tượng bị bỏ qua. Ghi cặp thực tế sau lệnh, điều kiện đã dùng, thông báo thay đổi nếu có và liệu trạng thái cuối có đáp ứng yêu cầu không. Không coi mã thoát 0 là bằng chứng mọi mục đã chuyển sang cặp mới.

**Bài 6.** Không thể bảo đảm từ owner thư mục gốc. Cần bản ghi theo từng đối tượng hoặc nguồn khôi phục đáng tin cậy về UID/GID ban đầu, cùng metadata liên quan. Nếu thiếu dữ liệu, phải nói rõ giới hạn thay vì gọi một cặp chung là “khôi phục nguyên trạng”.

**Bài 7.** Kiểm tra riêng group của các tệp đã có, quyền group/mode/ACL, nhóm trong credential của tiến trình tạo tệp, setgid trên thư mục và umask/default ACL cho tệp mới. Chgrp thư mục không tự thay tất cả những yếu tố này.

## 15. Tiêu chí hoàn thành

Bạn đạt mục tiêu khi có thể chứng minh:

- Đọc được cả owner/group dạng tên và UID/GID dạng số của tệp, thư mục và link.
- Chọn đúng cú pháp đổi riêng owner, riêng group hoặc cả cặp, kể cả ý nghĩa dấu hai chấm cuối.
- Giải thích được ba trường hợp bị từ chối trong lab bằng danh tính và đặc quyền của tiến trình.
- Quan sát được group đọc khác group ghi, và owner mới nhận lớp quyền owner sau thay đổi.
- Phân biệt được metadata symlink với đích, và nhận ra nhiều hard link cùng chia sẻ một ownership.
- Nêu được phạm vi, điều kiện bỏ qua và giới hạn khôi phục của một thay đổi đệ quy.

Tra cứu theo phiên bản trên máy bằng `man chown`, `man chgrp`, `man stat` và `man 2 chown`. Khi xử lý một yêu cầu thật, bắt đầu từ cặp UID/GID và hành động cần được phép, rồi mới chọn lệnh thay đổi.
