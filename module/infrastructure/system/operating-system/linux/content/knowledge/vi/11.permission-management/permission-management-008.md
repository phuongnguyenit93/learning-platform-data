# Extended attributes và cờ immutable với chattr, lsattr

Một tệp có owner đúng, mode cho phép ghi và không có ACL bất thường vẫn có thể từ chối cả lệnh ghi của quản trị viên. Nguyên nhân có thể là cờ immutable, một hạn chế ở lớp inode. Trong khi đó, một nhãn như `user.project="training"` là extended attribute dạng tên–giá trị; nó không tự khóa tệp.

Bài thuộc chương Phân quyền của module OPERATING_SYSTEM_LINUX. Bạn sẽ dùng Ubuntu để quan sát hai loại metadata thường bị nhầm, chẩn đoán lỗi do cờ `i`/`a` và thực hành trên dữ liệu riêng. Bài không yêu cầu khóa tệp cấu hình hệ thống hoặc sửa nhãn bảo mật của dịch vụ đang chạy.

## 1. Kết quả cần đạt và phạm vi

Sau bài, bạn cần:

- Phân biệt mode/ownership, ACL, named extended attributes và inode flags.
- Dùng `getfattr`/`setfattr` để đọc, đặt và xóa một xattr trong namespace `user.`.
- Dùng `lsattr` để quan sát cờ và `chattr +i`/`-i` để quản lý immutable trên đúng đối tượng.
- Giải thích vì sao có quyền ghi theo mode vẫn chưa đủ khi inode mang cờ hạn chế.
- Phân biệt immutable với append-only, và phân biệt cờ trên thư mục với cờ trên từng tệp con.
- Xác minh khả năng hỗ trợ của hệ thống tệp và đặc quyền thực tế trước khi thay đổi.
- Ghi lại trạng thái trước/sau và gỡ các cờ thực hành khi kết thúc.

Lab được thiết kế cho **máy ảo Ubuntu riêng với hệ thống tệp ext4** và tài khoản quản trị thường được phép dùng sudo. Hệ thống tệp khác có thể hỗ trợ một phần cờ; container, mount từ xa hoặc môi trường hạn chế capability có thể cho kết quả khác.

Các lệnh trong bài là hướng dẫn thực hành, không phải kết quả đã chạy trên máy bạn. Khi môi trường không hỗ trợ, ghi nhận giới hạn thay vì tắt cơ chế bảo vệ hoặc ép chạy trên dữ liệu thật.

## 2. Hai nghĩa khác nhau thường bị gọi chung là “thuộc tính mở rộng”

### 2.1. Named extended attributes: các cặp tên–giá trị

**Extended attributes**, thường viết là xattr, bổ sung metadata gắn với tệp hoặc thư mục. Mỗi mục có tên đầy đủ và giá trị, ví dụ:

```text
user.project = training
user.review_state = draft
```

Giá trị có thể là dữ liệu nhị phân, không bắt buộc là chuỗi văn bản. Tên thường gồm namespace và tên thuộc tính, phân cách bằng dấu chấm. Ứng dụng có thể dùng xattr để lưu nhãn, thông tin xử lý hoặc metadata bổ sung. [xattr(7)](https://man7.org/linux/man-pages/man7/xattr.7.html)

Công cụ chính trong bài:

- `getfattr`: đọc tên/giá trị xattr.
- `setfattr`: đặt giá trị hoặc xóa một xattr.

### 2.2. Inode flags: các cờ làm thay đổi ngữ nghĩa thao tác

Linux còn có các cờ inode như:

- `i`: immutable.
- `a`: append-only.
- `d`: no-dump theo cơ chế/công cụ có hỗ trợ.
- `A`: hạn chế cập nhật atime theo cờ tương ứng.
- Một số cờ đặc thù hệ thống tệp hoặc chỉ dùng để biểu thị trạng thái.

Công cụ `lsattr`/`chattr` là giao diện xem/đổi những cờ mà hệ thống tệp hỗ trợ qua cơ chế ioctl tương ứng. Chúng không phải giao diện để đọc/ghi mọi cặp `user.*`, `security.*` hoặc `system.*`. [FS_IOC_SETFLAGS](https://man7.org/linux/man-pages/man2/FS_IOC_SETFLAGS.2const.html)

Tên lệnh dễ gây nhầm: `chattr` nghĩa là thay thuộc tính tệp, nhưng không có nghĩa nó đặt named xattr tùy ý.

### 2.3. Bảng phân biệt công cụ

| Lớp metadata | Ví dụ | Công cụ quan sát | Công cụ thay đổi phù hợp |
| --- | --- | --- | --- |
| Owner/group và mode | UID 1001, GID 1001, mode 0640 | `stat`, `ls -l`/`ls -ln` | `chown`, `chgrp`, `chmod` |
| POSIX ACL | Một user được cấp thêm quyền đọc | `getfacl` | `setfacl` |
| Named xattr | `user.project="training"` | `getfattr` | `setfattr` hoặc công cụ của ứng dụng |
| Inode flag | `i`, `a` | `lsattr` | `chattr` nếu cờ có thể đổi và môi trường cho phép |

ACL hoặc một tính năng bảo mật có thể được hệ thống tệp lưu bằng xattr ở tầng bên dưới. Điều đó không có nghĩa nên dùng setfattr để sửa trực tiếp dữ liệu nội bộ của ACL hay nhãn bảo mật. Hãy dùng công cụ hiểu đúng định dạng và chính sách của tính năng ấy.

`ls -l` không thay thế lsattr/getfattr. Dấu `+` sau mode thường gợi ý ACL hoặc phương thức truy cập bổ sung, không phải bản kê mọi xattr và inode flag.

## 3. Namespace của xattr và quyền truy cập

Một số namespace thường gặp:

| Namespace | Mục đích khái quát | Cách tiếp cận trong bài |
| --- | --- | --- |
| `user.` | Metadata bổ sung do người dùng/ứng dụng quản lý | Chỉ dùng nhãn demo trong namespace này |
| `trusted.` | Metadata giới hạn cho tiến trình có đặc quyền phù hợp | Không tự đặt để thử trên dữ liệu thật |
| `security.` | Metadata của cơ chế bảo mật, gồm các trường hợp như file capabilities | Dùng công cụ/chính sách chuyên biệt |
| `system.` | Metadata hệ thống, chẳng hạn dữ liệu ACL ở một số triển khai | Không sửa thô bằng setfattr |

Quyền đọc/ghi tùy namespace, loại đối tượng, hệ thống tệp và cơ chế bảo mật. Với xattr `user.` trên tệp thường, các quyền đọc/ghi tệp có vai trò trong việc đọc/đổi giá trị; việc nhìn thấy một tên thuộc tính không tự đảm bảo được đọc hoặc sửa giá trị của nó.

Xattr không phải nơi mặc định an toàn để giấu mật khẩu hoặc token. Một nhãn do ứng dụng tự hiểu cũng chỉ có tác dụng khi có thành phần thật sự đọc và thực thi ý nghĩa của nhãn đó.

Ví dụ, tự đặt `user.immutable="1"` không có nghĩa nhân Linux đặt cờ inode `i`. Trên tệp lab không có ứng dụng xử lý nhãn riêng, nó chỉ là metadata tên–giá trị.

## 4. Đọc, đặt và xóa named xattr

### 4.1. Công cụ và cách quan sát

Trên Ubuntu, `getfattr` và `setfattr` thường được cung cấp qua gói `attr`; `chattr` và `lsattr` thuộc bộ `e2fsprogs`. Kiểm tra công cụ trước:

```bash
command -v getfattr
command -v setfattr
command -v lsattr
command -v chattr
```

Nếu thiếu, chuẩn bị công cụ qua APT theo phạm vi quản trị của máy lab. Lỗi “không có lệnh” chưa nói gì về việc hệ thống tệp có hỗ trợ tính năng không.

Ví dụ đọc một nhãn:

```bash
getfattr -n user.project --absolute-names -- /duong/dan/tep
```

Ví dụ đọc các xattr phù hợp mặc định:

```bash
getfattr -d --absolute-names -- /duong/dan/tep
```

Mặc định, mẫu tên của getfattr tập trung vào namespace `user.`. Để yêu cầu mọi namespace mà người gọi có thể quan sát, dùng `-m -`:

```bash
getfattr -d -m - --absolute-names -- /duong/dan/tep
```

Không có đầu ra trong một phép dump chưa chứng minh mọi metadata đều vắng: phải biết mẫu tên, quyền người gọi và đối tượng thực tế. `--absolute-names` giữ dấu gạch chéo đầu của đường dẫn trong đầu ra, không cấp thêm quyền. [getfattr(1)](https://man7.org/linux/man-pages/man1/getfattr.1.html)

### 4.2. Đặt hoặc thay một giá trị

```bash
setfattr -n user.project -v 'training' -- /duong/dan/tep
getfattr -n user.project --absolute-names -- /duong/dan/tep
```

Nếu tên đã có, thao tác đặt ghi giá trị mới theo ngữ nghĩa của lệnh. Nó không nối thêm vào giá trị cũ như ghi nối một tệp log.

Khi giá trị nhị phân hoặc cần mã hóa, getfattr/setfattr có các cách biểu diễn riêng. Bài chỉ dùng chuỗi demo ngắn để không lẫn việc mã hóa với kiểm tra quyền.

### 4.3. Xóa một tên thuộc tính

```bash
setfattr -x user.project -- /duong/dan/tep
getfattr -n user.project --absolute-names -- /duong/dan/tep
```

Sau khi xóa thành công, phép đọc tên đó dự kiến báo không có thuộc tính. Xóa xattr không xóa nội dung tệp. [setfattr(1)](https://man7.org/linux/man-pages/man1/setfattr.1.html)

Chỉ xóa nhãn bạn biết mục đích. Không xóa toàn bộ `security.*` hoặc `system.*` với giả định chúng là metadata thừa.

## 5. Đọc lsattr đúng đối tượng

Ví dụ đầu ra khái quát trên một tệp ext4:

```text
----i---------e------- /srv/labattr-demo/work/config.txt
```

Số vị trí và cờ trình bày có thể khác theo phiên bản. Điều cần nhận ra ở đây là có `i`; `e` biểu thị extent format, không phải một lỗi và không đồng nghĩa mã hóa.

Các lệnh cơ bản:

```bash
lsattr /duong/dan/tep
lsattr -d /duong/dan/thu-muc
```

`-d` quan sát chính thư mục; nếu chỉ đưa thư mục mà không dùng `-d`, công cụ thường liệt kê các mục bên trong. `-a` giúp xem cả mục ẩn trong phép liệt kê, `-R` mở rộng việc liệt kê xuống cây. [lsattr(1)](https://man7.org/linux/man-pages/man1/lsattr.1.html)

Không học thuộc toàn bộ dãy dấu gạch ngang để so chuỗi cứng. Hãy đọc cờ cần kiểm tra, loại đối tượng và khả năng hỗ trợ của hệ thống tệp.

Một số cờ như `E`, `I`, `N`, `V` có thể là trạng thái chỉ đọc theo tài liệu phiên bản, không phải mọi chữ hiện trong lsattr đều có thể bật/tắt bằng chattr. Các chữ phân biệt hoa/thường; `a` và `A` là hai ý nghĩa khác nhau.

### 5.1. Hệ thống tệp là một phần của bằng chứng

```bash
findmnt -T /duong/dan/tep
stat -f -c 'filesystem_type=%T' /duong/dan/tep
```

Không phải mọi hệ thống tệp hỗ trợ mọi cờ. Một filesystem có named xattr không bắt buộc hỗ trợ cờ immutable theo cùng giao diện, và ngược lại.

Nếu lsattr báo không hỗ trợ ioctl hoặc chattr báo không hỗ trợ thao tác, đừng kết luận ngay tệp bị hỏng. Trước hết xác định filesystem, mount, loại đối tượng và lớp như overlay/container. Trên symlink hoặc đối tượng đặc biệt, hành vi cũng không nên được suy từ lab tệp thường.

## 6. Immutable: cờ i hạn chế thay đổi nội dung và metadata

Cú pháp tiêu biểu:

```bash
sudo chattr +i /duong/dan/tep
lsattr /duong/dan/tep

sudo chattr -i /duong/dan/tep
lsattr /duong/dan/tep
```

`+i` thêm cờ, `-i` bỏ cờ, giữ những cờ khác ngoài thay đổi được yêu cầu. Không dùng phép gán `=` nếu mục tiêu chỉ là thêm hoặc bỏ một cờ: phép gán có ý nghĩa rộng hơn và có thể làm thay đổi các cờ đang có.

Với tệp thường trên filesystem hỗ trợ, immutable ngăn những thay đổi như ghi nội dung, cắt ngắn, xóa, đổi tên và nhiều thay đổi metadata. Mode cho phép ghi không tự vượt qua cờ này. Một tiến trình root cũng có thể bị từ chối khi nó chưa gỡ cờ. [chattr(1)](https://man7.org/linux/man-pages/man1/chattr.1.html)

### 6.1. Ai được đặt hoặc gỡ i?

Đặt/gỡ immutable cần đặc quyền thích hợp, cụ thể liên quan `CAP_LINUX_IMMUTABLE`, cùng các điều kiện kiểm tra khác. Owner của tệp không tự có quyền đó chỉ vì sở hữu tệp.

Trên máy ảo quản trị thông thường, sudo có thể cung cấp ngữ cảnh cần thiết. Trong container hoặc namespace hạn chế, UID 0 vẫn có thể thiếu capability hoặc không được lớp lưu trữ cho đổi cờ. Không coi “đã sudo” là bằng chứng mọi capability đều có hiệu lực.

Nếu `+i` thất bại, không giả định tệp đã được bảo vệ. Phải đọc lại lsattr và giữ mã lỗi.

### 6.2. i không tự cấp hoặc thu hồi quyền đọc

Immutable không mã hóa dữ liệu và không biến mọi người thành người được đọc. Quyền đọc/đi qua đường dẫn vẫn cần xét mode, ACL và các cơ chế khác.

Một tệp 0640 có `i` vẫn có thể được owner đọc, nhưng owner bị chặn ghi dù có `w`. Một người không có quyền đọc không được cấp quyền đọc chỉ vì tệp trở thành immutable.

### 6.3. Immutable không phải bảo đảm chống quản trị viên có toàn quyền

Người có đủ đặc quyền có thể gỡ cờ rồi sửa lại. Một tệp có `i` cũng có thể đã chứa nội dung sai trước khi được khóa.

Cờ không thay thế chữ ký, kiểm tra nguồn, giám sát thay đổi hoặc bản sao lưu phù hợp. Nó hữu ích như một rào cản chống thay đổi không mong muốn trong quy trình đã thiết kế, nhưng không phải bằng chứng mật mã về nguồn gốc hoặc tính toàn vẹn.

### 6.4. Cờ trên thư mục khác cờ trên tệp con

Đặt `i` lên thư mục ngăn thay đổi các mục trong chính thư mục đó, chẳng hạn thêm, xóa hoặc đổi tên mục. Nó không đồng nghĩa tự đặt `i` lên mọi tệp con đã có.

Nếu một tệp con vẫn mutable và người dùng có quyền ghi nội dung, họ có thể sửa nội dung tệp đó trong khi thư mục cha bị khóa danh sách mục. Do đó, “không tạo tệp mới được” và “không sửa tệp con được” là hai câu hỏi khác nhau.

Không dùng `chattr -R +i` làm mặc định cho một cây chưa khảo sát. Một lệnh rộng có thể chặn công cụ cập nhật, log rotation, tạo tệp tạm hoặc quy trình triển khai; việc mở lại phải biết chính xác đối tượng nào cần gỡ cờ và trạng thái ban đầu của chúng.

## 7. Append-only: cờ a không giống immutable

Với tệp thường, `a` cho phép mở để ghi theo chế độ append và chặn những cách ghi không phù hợp:

```bash
sudo chattr +a /duong/dan/demo.log
lsattr /duong/dan/demo.log

sudo chattr -a /duong/dan/demo.log
```

Điều này vẫn chịu quyền truy cập cơ bản. Một người không có quyền ghi tệp không tự được phép ghi nối chỉ vì có cờ a.

| Tình huống trên tệp, khi các quyền khác đã phù hợp | Không i/a | Có i | Có a |
| --- | --- | --- | --- |
| Đọc nội dung | Theo quyền đọc | Theo quyền đọc | Theo quyền đọc |
| Ghi nối bằng cách mở O_APPEND | Có thể được phép | Bị chặn | Có thể được phép |
| Ghi đè/cắt ngắn | Có thể được phép | Bị chặn | Bị chặn |
| Xóa/đổi tên tệp | Theo quyền thư mục và điều kiện khác | Bị chặn | Bị chặn |
| Gỡ cờ i/a | Không áp dụng | Cần đặc quyền phù hợp | Cần đặc quyền phù hợp |

Trên thư mục, append-only có ngữ nghĩa liên quan việc thêm mục và hạn chế xóa/đổi tên; đừng áp bảng tệp nguyên xi sang mọi loại đối tượng.

Một log append-only không tự trở thành nhật ký đáng tin cậy trước mọi kẻ tấn công. Người được ghi vẫn có thể ghi dữ liệu giả hoặc dữ liệu không mong muốn; người đủ đặc quyền có thể gỡ cờ. Một chương trình log rotation cần đổi tên hoặc cắt ngắn cũng có thể bị cờ chặn. Phải thiết kế vòng đời log thay vì chỉ thêm `+a` rồi bỏ quên.

## 8. Trước khi thực hành: chọn đối tượng và đường quay lại

Mỗi thay đổi cần trả lời được:

1. Đối tượng cụ thể là tệp hay thư mục? Đường dẫn đang nhìn có liên kết hay mount nào ảnh hưởng không?
2. Mode, owner/group, ACL và cờ hiện tại là gì?
3. Công cụ nào đang cần ghi, đổi tên hoặc thay thế đối tượng?
4. Filesystem có hỗ trợ thao tác không? Tiến trình quản trị có đặc quyền cần thiết không?
5. Ai sẽ gỡ cờ, khi nào và bằng chứng sau khi gỡ là gì?

Trong bài, mọi cờ hạn chế chỉ được đặt lên đối tượng demo đã biết. Sử dụng dấu `+`/`-` có phạm vi, đọc lại trạng thái ngay sau lệnh và không che lỗi bằng `-f` khi đang chẩn đoán.

Với công việc thật, ghi lại mục đích, chủ thể chịu trách nhiệm và quy trình cập nhật. Khóa một tệp mà không ghi nhận có thể khiến một lỗi cập nhật nhiều tháng sau bị hiểu nhầm là lỗi quyền Unix thông thường.

## 9. Lab: named xattr và immutable trên một tệp thường

### 9.1. Dữ kiện và lưu ý về phép thử

Thực hiện trên máy ảo Ubuntu riêng:

| Đối tượng | Giá trị | Vai trò |
| --- | --- | --- |
| Tài khoản thử | `labattr_u` | Owner của dữ liệu, không có quyền sudo |
| Nhóm chính riêng | `labattr_u` | Tạo cùng tài khoản |
| Gốc lab | `/srv/labattr-demo` | Root sở hữu, mode 0755 |
| Thư mục làm việc | `/srv/labattr-demo/work` | labattr_u sở hữu, mode 0750 |
| Tệp cấu hình demo | `/srv/labattr-demo/work/config.txt` | Văn bản thường, mode 0640 |
| Nhãn xattr | `user.lab_note` | Giá trị do lab tự đặt |

Các phép ghi trong lab **mở tệp sau khi cờ đã được đặt**. Không dùng kết quả này để khẳng định mọi file descriptor đã mở từ trước đều bị thu hồi khả năng ghi: tài liệu chattr nêu giới hạn với descriptor có sẵn. Trong công việc thật, cần kiểm soát các tiến trình đang ghi và xác minh trạng thái nhất quán trước khi gọi một đối tượng là đã được khóa. [Giới hạn của chattr](https://man7.org/linux/man-pages/man1/chattr.1.html)

Kiểm tra trước khi tạo:

```bash
id -u
sudo -v
command -v getfattr
command -v setfattr
command -v lsattr
command -v chattr
findmnt -T /srv -o TARGET,FSTYPE,OPTIONS
getent passwd labattr_u
getent group labattr_u
sudo ls -ld -- /home/labattr_u /srv/labattr-demo
```

Chỉ tiếp tục khi:

- UID hiện tại khác 0; tài khoản quản trị có quyền sudo cần thiết.
- Công cụ đã được chuẩn bị.
- Nền lưu trữ của lab phù hợp, được phép ghi và hỗ trợ tính năng đang học; baseline của bài là ext4.
- Tên user/group và hai đường dẫn chưa tồn tại.

Nếu tên hoặc đường dẫn đã có, dừng phần tạo. Phân biệt lỗi “không có đối tượng” với lỗi thiếu quyền khảo sát hoặc lỗi nguồn tài khoản. Không xóa hay ghi đè dữ liệu cũ để làm bài.

### 9.2. Tạo dữ liệu thuộc tài khoản thường

```bash
sudo useradd -m -U -s /bin/bash labattr_u
sudo install -d -o root -g root -m 0755 /srv/labattr-demo
sudo install -d -o labattr_u -g labattr_u -m 0750 /srv/labattr-demo/work

sudo -u labattr_u -- /bin/sh -c 'umask 027; printf "mode=demo\n" > /srv/labattr-demo/work/config.txt'
```

Không đặt mật khẩu đăng nhập cho tài khoản lab và không thêm nó vào nhóm sudo. Người quản trị chạy các phép thử bằng tiến trình mới qua `sudo -u`.

Quan sát baseline:

```bash
sudo -u labattr_u -- id
sudo stat -c 'owner=%U:%G uid=%u gid=%g mode=%a path=%n' -- /srv/labattr-demo/work/config.txt
sudo lsattr /srv/labattr-demo/work/config.txt
sudo -u labattr_u -- getfattr -d --absolute-names -- /srv/labattr-demo/work/config.txt
```

Mong đợi file thuộc labattr_u:labattr_u, mode 640, chưa có cờ i/a do lab đặt. Cờ e trên ext4 có thể có sẵn và không phải vấn đề cần sửa.

Nếu một bước tạo thất bại, dừng để xác định trạng thái. Không diễn giải kết quả trên một lab chỉ tạo được một phần.

### 9.3. Đặt, đổi và đọc một nhãn user

```bash
sudo -u labattr_u -- setfattr -n user.lab_note -v 'training-only' -- /srv/labattr-demo/work/config.txt
sudo -u labattr_u -- getfattr -n user.lab_note --absolute-names -- /srv/labattr-demo/work/config.txt

sudo -u labattr_u -- setfattr -n user.lab_note -v 'training-v2' -- /srv/labattr-demo/work/config.txt
sudo -u labattr_u -- getfattr -n user.lab_note --absolute-names -- /srv/labattr-demo/work/config.txt
```

Mong đợi lần đọc sau có giá trị training-v2. Đây là thay giá trị của cùng một thuộc tính, không tạo thêm một phiên bản lịch sử tự động.

Đối chiếu inode flags:

```bash
sudo lsattr /srv/labattr-demo/work/config.txt
```

Thêm một xattr user không tự thêm `i` vào dòng lsattr.

### 9.4. Một tên xattr có chữ immutable cũng không là cờ i

Trên đúng tệp demo, thử nhãn tự đặt:

```bash
sudo -u labattr_u -- setfattr -n user.immutable -v '1' -- /srv/labattr-demo/work/config.txt
sudo -u labattr_u -- /bin/sh -c 'printf "still-writable-with-user-label\n" >> /srv/labattr-demo/work/config.txt'
printf 'label_write_exit=%s\n' "$?"

sudo -u labattr_u -- getfattr -n user.immutable --absolute-names -- /srv/labattr-demo/work/config.txt
sudo lsattr /srv/labattr-demo/work/config.txt
```

Mong đợi phép ghi vẫn thành công và lsattr chưa có i. Trong lab không có ứng dụng nào được cấu hình để diễn giải tên này; nhân không coi xattr user.immutable là cờ FS_IMMUTABLE_FL.

Xóa đúng nhãn tự tạo:

```bash
sudo -u labattr_u -- setfattr -x user.immutable -- /srv/labattr-demo/work/config.txt
sudo -u labattr_u -- getfattr -n user.immutable --absolute-names -- /srv/labattr-demo/work/config.txt
printf 'removed_label_read_exit=%s\n' "$?"
```

Mong đợi phép đọc tên vừa xóa báo không có thuộc tính và kết thúc khác 0. Nhãn user.lab_note vẫn còn; nội dung văn bản không bị xóa theo nhãn.

### 9.5. Đặt cờ immutable và đọc lại ngay

Người quản trị thực hiện:

```bash
sudo chattr +i /srv/labattr-demo/work/config.txt
printf 'set_i_exit=%s\n' "$?"
sudo lsattr /srv/labattr-demo/work/config.txt
sudo stat -c 'owner=%U:%G mode=%a path=%n' -- /srv/labattr-demo/work/config.txt
```

Chỉ tiếp tục các phép thử “bị chặn bởi i” khi lệnh thành công và lsattr thật sự có i. Nếu báo không hỗ trợ hoặc thiếu đặc quyền, ghi lỗi và dừng phần cờ tương ứng; không đánh dấu tệp đã khóa.

Mong đợi owner/group và mode thông thường vẫn là labattr_u:labattr_u, 640. Đó là lớp quyền vẫn cho owner ghi, nhưng còn cờ i áp điều kiện hạn chế.

### 9.6. Owner và root cùng thử ghi khi cờ còn đặt

Owner thử ghi nối bằng một lần mở mới:

```bash
sudo -u labattr_u -- /bin/sh -c 'printf "blocked-owner-write\n" >> /srv/labattr-demo/work/config.txt'
printf 'immutable_write_exit=%s\n' "$?"
```

Mong đợi: bị từ chối, mã thoát khác 0.

Owner thử đổi tên và xóa:

```bash
sudo -u labattr_u -- mv -- /srv/labattr-demo/work/config.txt /srv/labattr-demo/work/config-renamed.txt
printf 'immutable_rename_exit=%s\n' "$?"

sudo -u labattr_u -- rm -f -- /srv/labattr-demo/work/config.txt
printf 'immutable_delete_exit=%s\n' "$?"
```

Mong đợi: hai thao tác thất bại, config.txt vẫn tồn tại. Quyền ghi thư mục mà owner đang có chưa đủ để vượt cờ của tệp.

Owner thử thay mode và nhãn:

```bash
sudo -u labattr_u -- chmod 0600 -- /srv/labattr-demo/work/config.txt
printf 'immutable_chmod_exit=%s\n' "$?"

sudo -u labattr_u -- setfattr -n user.lab_note -v 'blocked-update' -- /srv/labattr-demo/work/config.txt
printf 'immutable_xattr_exit=%s\n' "$?"
```

Trong baseline ext4, mong đợi các thay đổi này bị chặn. Đọc lại mode và nhãn để đối chiếu, không chỉ nhìn thông báo:

```bash
sudo stat -c 'owner=%U:%G mode=%a' -- /srv/labattr-demo/work/config.txt
sudo -u labattr_u -- getfattr -n user.lab_note --absolute-names -- /srv/labattr-demo/work/config.txt
```

Root thử ghi mà chưa gỡ i:

```bash
sudo -- /bin/sh -c 'printf "blocked-root-write\n" >> /srv/labattr-demo/work/config.txt'
printf 'root_write_with_i_exit=%s\n' "$?"
```

Mong đợi: cũng bị từ chối. Chuyển hướng nằm trong shell root, nên đây không phải lỗi do shell thường bên ngoài mở tệp trước sudo.

Owner thử tự gỡ cờ:

```bash
sudo -u labattr_u -- chattr -i /srv/labattr-demo/work/config.txt
printf 'owner_clear_i_exit=%s\n' "$?"
sudo lsattr /srv/labattr-demo/work/config.txt
```

Với tài khoản thường không có capability bổ sung, mong đợi thất bại và i vẫn có. Đủ quyền sở hữu dữ liệu không đồng nghĩa đủ quyền quản lý cờ này.

### 9.7. Đọc và sao chép vẫn là các thao tác khác

Owner đọc tệp bị khóa:

```bash
sudo -u labattr_u -- cat /srv/labattr-demo/work/config.txt
```

Mong đợi đọc được theo mode. Sau đó tạo một bản sao mới trong thư mục work:

```bash
sudo -u labattr_u -- cp --preserve=xattr -- /srv/labattr-demo/work/config.txt /srv/labattr-demo/work/config-copy.txt
sudo -u labattr_u -- getfattr -n user.lab_note --absolute-names -- /srv/labattr-demo/work/config-copy.txt
sudo lsattr /srv/labattr-demo/work/config.txt /srv/labattr-demo/work/config-copy.txt
```

Tùy chọn GNU cp ở đây yêu cầu giữ xattr; nó không phải tùy chọn giữ mọi inode flag. Trong baseline, bản sao mới có nhãn user.lab_note nhưng không tự có i của nguồn. [cp(1)](https://manpages.debian.org/bookworm/coreutils/cp.1.en.html)

Xác minh bằng hành động trên **bản sao**:

```bash
sudo -u labattr_u -- /bin/sh -c 'printf "copy-is-separate\n" >> /srv/labattr-demo/work/config-copy.txt'
printf 'copy_write_exit=%s\n' "$?"
```

Mong đợi ghi được bản sao; nguồn vẫn có i. Đây cũng là bằng chứng rằng immutable không ngăn người có quyền đọc tạo bản sao dữ liệu.

Nếu công cụ báo không giữ được metadata, giữ thông báo ấy và kiểm tra đích. Không gọi một bản sao là đã giữ đủ metadata chỉ vì nội dung đọc giống nguồn.

### 9.8. Gỡ cờ đúng đối tượng và kiểm tra lại

Quản trị viên mở khóa:

```bash
sudo chattr -i /srv/labattr-demo/work/config.txt
sudo lsattr /srv/labattr-demo/work/config.txt
sudo -u labattr_u -- /bin/sh -c 'printf "updated-after-unlock\n" >> /srv/labattr-demo/work/config.txt'
printf 'write_after_clear_i_exit=%s\n' "$?"
```

Mong đợi không còn i, quyền ghi của owner theo mode 0640 lại được áp dụng và lần ghi mới thành công.

Điều này không nói mọi lỗi ghi đều được chữa bằng chattr -i. Trong lab, i là nguyên nhân đã được đặt và kiểm chứng; trên máy thật cần có bằng chứng tương tự trước khi gỡ bảo vệ.

## 10. Lab tiếp: thư mục immutable không tự khóa nội dung tệp con

Tạo thư mục và một tệp con trước khi đặt cờ:

```bash
sudo -u labattr_u -- mkdir /srv/labattr-demo/work/locked-dir
sudo -u labattr_u -- chmod 0750 -- /srv/labattr-demo/work/locked-dir
sudo -u labattr_u -- /bin/sh -c 'umask 077; printf "existing-child\n" > /srv/labattr-demo/work/locked-dir/child.txt'

sudo lsattr -d /srv/labattr-demo/work/locked-dir
sudo lsattr /srv/labattr-demo/work/locked-dir/child.txt
sudo chattr +i /srv/labattr-demo/work/locked-dir
sudo lsattr -d /srv/labattr-demo/work/locked-dir
```

Chỉ tiếp tục khi thư mục có i và child.txt không có i.

Thử thêm và xóa mục:

```bash
sudo -u labattr_u -- /bin/sh -c 'printf "new-child\n" > /srv/labattr-demo/work/locked-dir/new.txt'
printf 'create_in_i_directory_exit=%s\n' "$?"

sudo -u labattr_u -- rm -f -- /srv/labattr-demo/work/locked-dir/child.txt
printf 'delete_from_i_directory_exit=%s\n' "$?"
```

Mong đợi: cả hai bị chặn vì thay đổi danh sách mục của thư mục.

Thử sửa nội dung tệp con đã có, đang mutable:

```bash
sudo -u labattr_u -- /bin/sh -c 'printf "child-content-updated\n" >> /srv/labattr-demo/work/locked-dir/child.txt'
printf 'write_existing_child_exit=%s\n' "$?"
sudo -u labattr_u -- cat /srv/labattr-demo/work/locked-dir/child.txt
```

Mong đợi: ghi nối thành công theo quyền tệp con. Không có mâu thuẫn: tệp con không mang i và thao tác không thêm/xóa mục.

Một editor hoặc công cụ triển khai có thể lưu bằng cách tạo tệp tạm rồi rename thay thế. Cách lưu đó bị ảnh hưởng bởi quyền/cờ của thư mục, nên có thể thất bại dù ghi tại chỗ vào một tệp con hiện có được phép. Phải xác định cách chương trình cập nhật, không chỉ hỏi chung “tệp có ghi được không”.

Gỡ cờ thư mục và chứng minh tạo mục lại được:

```bash
sudo chattr -i /srv/labattr-demo/work/locked-dir
sudo lsattr -d /srv/labattr-demo/work/locked-dir
sudo -u labattr_u -- /bin/sh -c 'printf "created-after-unlock\n" > /srv/labattr-demo/work/locked-dir/new.txt'
printf 'create_after_directory_unlock_exit=%s\n' "$?"
```

## 11. Lab tiếp: append-only với tệp log demo

Tạo log mới:

```bash
sudo -u labattr_u -- /bin/sh -c 'umask 027; printf "first-entry\n" > /srv/labattr-demo/work/demo.log'
sudo chattr +a /srv/labattr-demo/work/demo.log
sudo lsattr /srv/labattr-demo/work/demo.log
```

Chỉ tiếp tục khi a thật sự có trong kết quả. Tệp không có i trong phần này.

Owner ghi nối:

```bash
sudo -u labattr_u -- /bin/sh -c 'printf "appended-entry\n" >> /srv/labattr-demo/work/demo.log'
printf 'append_only_append_exit=%s\n' "$?"
```

Mong đợi: thành công vì shell mở ở chế độ append và owner có quyền ghi.

Owner thử ghi đè/cắt ngắn và xóa:

```bash
sudo -u labattr_u -- /bin/sh -c 'printf "replacement-entry\n" > /srv/labattr-demo/work/demo.log'
printf 'append_only_replace_exit=%s\n' "$?"

sudo -u labattr_u -- rm -f -- /srv/labattr-demo/work/demo.log
printf 'append_only_delete_exit=%s\n' "$?"

sudo -u labattr_u -- cat /srv/labattr-demo/work/demo.log
```

Mong đợi: hai thao tác bị chặn; log vẫn giữ hai dòng đã ghi hợp lệ.

Mở khóa để hoàn tất vòng đời demo:

```bash
sudo chattr -a /srv/labattr-demo/work/demo.log
sudo lsattr /srv/labattr-demo/work/demo.log
sudo -u labattr_u -- /bin/sh -c 'printf "replacement-after-clear-a\n" > /srv/labattr-demo/work/demo.log'
printf 'replace_after_clear_a_exit=%s\n' "$?"
```

Mong đợi phép ghi đè bây giờ thành công. Nội dung ở đây chỉ là log demo; không áp dụng việc cắt ngắn này cho log thật cần lưu giữ.

## 12. Kiểm tra trạng thái cuối lab

Đối chiếu chính các đối tượng đã đặt cờ:

```bash
sudo lsattr -d /srv/labattr-demo/work/config.txt /srv/labattr-demo/work/locked-dir /srv/labattr-demo/work/demo.log
```

Kết thúc lab khi không còn i/a do bài đặt trên ba đối tượng này. Nếu còn, dùng đúng lệnh có phạm vi:

```bash
sudo chattr -i /srv/labattr-demo/work/config.txt /srv/labattr-demo/work/locked-dir
sudo chattr -a /srv/labattr-demo/work/demo.log
sudo lsattr -d /srv/labattr-demo/work/config.txt /srv/labattr-demo/work/locked-dir /srv/labattr-demo/work/demo.log
```

Không dùng phép gán xóa mọi cờ hoặc thao tác đệ quy để dọn lab. Cờ e hoặc trạng thái khác của filesystem không thuộc mục tiêu cần gỡ.

Các tệp, bản sao và nhãn demo được giữ để đối chiếu. Chỉ dọn tài khoản và dữ liệu sau khi đã xác nhận chính xác đường dẫn, không còn tiến trình cần chúng và không còn cờ hạn chế ngoài dự định.

## 13. Sao lưu, khôi phục và cập nhật: kiểm tra hai lớp metadata riêng

Một phương án sao chép cần trả lời riêng:

- Có giữ owner/group, mode và ACL theo yêu cầu không?
- Có giữ các named xattr cần thiết không?
- Có giữ hoặc thiết lập lại inode flags phù hợp không?
- Đích có hỗ trợ các tính năng đó và người thực hiện có quyền áp dụng không?

Tùy chọn xattr của một công cụ không mặc nhiên bao gồm immutable. Ngược lại, chỉ ghi lại lsattr không lưu các giá trị user.* hoặc nhãn bảo mật.

Với getfattr/setfattr, định dạng dump và restore có thể hỗ trợ lưu/khôi phục named xattr. Tuy nhiên, một tệp dump có thể chứa nhiều namespace, đường dẫn và giá trị nhạy cảm. Chỉ khôi phục từ nguồn tin cậy, hiểu rõ phạm vi và kiểm tra sau thao tác; không xem nó là bản sao toàn bộ metadata của hệ thống tệp.

Khi cập nhật một tệp đã chủ động đặt immutable, quy trình quản trị cần nêu rõ: kiểm soát writers, ghi nhận trạng thái, mở đúng cờ cần thiết, thực hiện cập nhật bằng nguồn đã xác minh, kiểm tra nội dung/metadata rồi áp lại bảo vệ theo thiết kế. Một lần cập nhật thất bại không phải lý do gỡ i khỏi cả cây.

Với log append-only, cần thiết kế cách rotation và lưu giữ phù hợp. Không lặng lẽ tắt a để tác vụ chạy qua rồi quên đánh giá trạng thái sau cập nhật.

## 14. Chẩn đoán theo bằng chứng

Khi ghi/xóa/đổi tên thất bại, xác định thông báo phát ra ở lớp nào trước khi thay mode hoặc gỡ cờ.

Một bộ quan sát nhỏ:

```bash
id
sudo stat -c 'type=%F uid=%u gid=%g mode=%a path=%n' -- /srv/labattr-demo/work/config.txt
sudo lsattr /srv/labattr-demo/work/config.txt
sudo lsattr -d /srv/labattr-demo/work
sudo namei -l /srv/labattr-demo/work/config.txt
findmnt -T /srv/labattr-demo/work/config.txt
```

Có thể cần sudo để đi qua thư mục trong một phép quan sát quản trị. Nhưng phép thử hành động phải chạy bằng đúng danh tính cần kiểm tra, ngoại trừ khi đang chứng minh một hạn chế áp dụng cả root.

| Quan sát | Hướng kiểm tra |
| --- | --- |
| Owner có w nhưng lần mở ghi bị từ chối | i/a, ACL, mount, AppArmor và ngữ cảnh thực thi |
| Root không ghi/xóa được | Xem cờ trước; root có thể chưa gỡ i/a hoặc bị giới hạn khác |
| chattr +i báo Operation not permitted | Owner/capability, namespace/container, filesystem và mount; chưa kết luận đã khóa |
| lsattr báo ioctl không phù hợp/không hỗ trợ | Loại đối tượng và hệ thống tệp; lỗi này không tự chứng minh hỏng ổ đĩa |
| getfattr không hiện gì | Mẫu tên, namespace, quyền quan sát và có hỏi đúng đối tượng không |
| getfattr -n báo không có thuộc tính | Tên cụ thể có thể vắng; phân biệt với không hỗ trợ hoặc không đủ quyền |
| Named xattr đặt được nhưng cờ i không đặt được | Hai cơ chế có điều kiện hỗ trợ/quyền khác nhau |
| Không tạo tệp mới trong thư mục nhưng sửa tệp cũ được | Cờ/quyền của thư mục khác cờ/quyền của tệp con |
| Log ghi nối được nhưng rotation thất bại | a có thể chặn rename/truncate mà rotation cần |
| Bản sao có nhãn user nhưng sửa được dù nguồn có i | Named xattr và inode flag được xử lý riêng; kiểm tra chính bản sao |
| Editor báo lỗi dù ghi trực tiếp có thể được | Cách lưu bằng tệp tạm/rename và cờ/quyền thư mục cha |
| Sau gỡ i vẫn không ghi được | Còn a hoặc lớp hạn chế khác; không chỉ có một điều kiện truy cập |

Một nhánh chẩn đoán có thứ tự:

1. Xác định danh tính và thao tác thật: mở ghi, append, truncate, unlink hay rename.
2. Đọc mode/owner, đường dẫn cha và ACL liên quan.
3. Đọc cờ của đúng tệp và đúng thư mục.
4. Xem filesystem/mount và đặc quyền khi thao tác với cờ.
5. Chỉ thay điều kiện đã có bằng chứng là nguyên nhân và được chủ đích quản trị cho phép thay.
6. Thử lại và ghi nhận trạng thái cuối, kể cả trường hợp lỗi còn tồn tại.

Không dùng một lần root ghi thất bại để kết luận ngay “chắc chắn immutable”. Read-only mount, thuộc tính khác hoặc chính sách kiểm soát bắt buộc cũng có thể cho triệu chứng tương tự.

## 15. Bài tập tự kiểm tra

Các câu độc lập, không yêu cầu thay cờ của dữ liệu hệ thống. Hãy tự giải trước phần đối chiếu.

### Bài 1 — Hai thuộc tính cùng có chữ immutable

Một tệp có `user.immutable="1"` nhưng lsattr không có i. Owner mở ghi thành công.

Đây có phải bằng chứng kernel bỏ qua cờ immutable không? Cần công cụ nào để xem hai lớp metadata?

### Bài 2 — Mode cho ghi nhưng owner vẫn không ghi được

Tệp ext4 thuộc A, mode 0640, lsattr có i. A không có capability đặc biệt. A đọc được nhưng một lần mở ghi mới, chmod và xóa đều thất bại.

Các kết quả có phù hợp không? Có nên chmod 0777 để khắc phục?

### Bài 3 — Root cũng bị chặn

Root mở ghi vào tệp có i và bị từ chối. Một người nói immutable chống được mọi quản trị viên và vì thế không cần sao lưu.

Phân biệt giới hạn thao tác khi cờ đang đặt với quyền quản lý cờ và yêu cầu bảo vệ dữ liệu.

### Bài 4 — Khóa thư mục, tệp con vẫn đổi nội dung

Một thư mục có i; tệp con đã có không mang i và mode cho owner ghi. Tạo tệp mới thất bại nhưng ghi tại chỗ vào tệp con thành công.

Điều này có mâu thuẫn không? Vì sao một ứng dụng dùng rename thay thế vẫn có thể lỗi?

### Bài 5 — Xattr thành công, chattr thất bại trong container

Một tiến trình UID 0 trong container đặt được user.lab_note nhưng chattr +i báo Operation not permitted.

Có được kết luận filesystem không hỗ trợ mọi loại thuộc tính không? Cần đối chiếu những yếu tố nào?

### Bài 6 — Append-only và quyền cơ bản

Tệp log có a, mode 0640, thuộc A:team. B thuộc team nhưng chỉ có quyền group đọc. A ghi nối thành công; B ghi nối thất bại.

Có phải cờ a chỉ hoạt động cho owner theo một quy tắc riêng? Giải thích vai trò của mode trong ca này.

### Bài 7 — Bản sao giữ nhãn nhưng không bị khóa

Nguồn có user.lab_note và i. Một bản sao mới được tạo với cp --preserve=xattr, nhãn được giữ nhưng bản sao không có i.

Có đủ căn cứ nói công cụ đã làm mất xattr không? Cần kiểm tra gì để đánh giá mục tiêu sao lưu?

### Bài 8 — Descriptor đã mở trước khi khóa

Một chương trình giữ file descriptor có thể ghi từ trước. Người quản trị thêm i rồi chỉ nhìn lsattr để tuyên bố mọi writer cũ đã bị ngắt.

Kết luận này có đủ bằng chứng không? Lab trong bài đã cố ý giới hạn các phép thử như thế nào?

## 16. Gợi ý đối chiếu

**Bài 1.** Không. user.immutable là named xattr tự đặt, không phải cờ inode i. Dùng getfattr cho tên/giá trị và lsattr cho flags. Trong môi trường không có ứng dụng diễn giải nhãn đó, nhãn không tự tạo hạn chế của nhân.

**Bài 2.** Phù hợp với cờ i trên baseline đã nêu. Quyền w là một điều kiện, không vượt hạn chế immutable. Chmod rộng vừa không xử lý đúng nguyên nhân vừa có thể bị chặn; cần chủ thể đủ đặc quyền và quy trình chủ đích để gỡ i, sửa và kiểm tra sau đó.

**Bài 3.** Cờ có thể chặn lần mở ghi của root khi còn đặt, nhưng người có capability thích hợp có thể gỡ cờ. Nó không xác minh nguồn dữ liệu, không phục hồi dữ liệu đã sai và không thay thế sao lưu hoặc kiểm tra toàn vẹn phù hợp.

**Bài 4.** Không mâu thuẫn. Danh sách mục của thư mục bị hạn chế, còn nội dung tệp con mutable được xét riêng. Ứng dụng tạo tệp tạm rồi rename cần thay đổi mục thư mục nên có thể bị chặn dù ghi tại chỗ thành công.

**Bài 5.** Chưa đủ căn cứ. Named xattr và inode flags có cơ chế/quyền khác nhau. Xem filesystem và mount, lớp overlay nếu có, capability thực tế, phạm vi namespace và điều kiện của đối tượng. UID 0 trong container không tự có mọi quyền quản trị của host.

**Bài 6.** Cờ a giới hạn cách ghi, không tự cấp quyền ghi. A có owner w và mở append phù hợp; B chỉ có group r nên thiếu điều kiện ghi ngay từ mode. Cần xét cả quyền cơ bản lẫn cờ.

**Bài 7.** Không. Nhãn xattr đã được giữ theo dữ kiện; i thuộc lớp inode flag riêng. Đánh giá sao lưu cần kiểm tra nội dung, owner/mode/ACL, xattr và flags theo đúng yêu cầu, khả năng của công cụ và filesystem đích.

**Bài 8.** Chưa đủ. Tài liệu nêu giới hạn với descriptor đã tồn tại; cần kiểm soát writers và xác minh trạng thái phù hợp. Lab chỉ khẳng định kết quả với các lần mở mới sau khi đặt cờ, không dùng chúng làm chứng cứ thu hồi mọi truy cập đã mở.

## 17. Tiêu chí hoàn thành

Bạn đạt mục tiêu khi có thể ghi lại:

- Một named xattr được đặt, thay giá trị, đọc và xóa bằng đúng công cụ.
- Bằng chứng nhãn user.immutable không tự là inode flag i.
- Mode/owner và cờ của config.txt trước khóa, khi có i và sau mở khóa.
- Một lần mở ghi mới bị chặn với owner, một lần bị chặn với root và một lần thành công sau gỡ i.
- Sự khác biệt giữa thay danh sách mục của thư mục và sửa nội dung tệp con mutable.
- Phép append được phép và phép truncate bị chặn khi có a.
- Trạng thái cuối không còn i/a do lab đặt trên các đối tượng đã thực hành.

Tra cứu theo phiên bản máy bằng `man xattr`, `man getfattr`, `man setfattr`, `man chattr` và `man lsattr`. Mỗi lần điều tra, giữ riêng câu hỏi về cặp tên–giá trị, cờ inode và quyền của tiến trình đang thực hiện thao tác.
