# Quyền mount, bind mount và các tùy chọn noexec, nosuid, nodev

Một người dùng có quyền ghi vào thư mục chưa chắc được quyền mount lên thư mục đó. Một tệp có bit thực thi chưa chắc chạy được qua mọi đường dẫn. Ngược lại, một điểm gắn được đặt `noexec` vẫn có thể cho phép đọc tệp văn bản và ghi dữ liệu nếu các quyền khác cho phép.

Để quản trị đúng, cần trả lời riêng bốn câu hỏi: **ai được tạo hoặc thay đổi mount, mount đưa dữ liệu nào vào cây thư mục, ai được truy cập dữ liệu và những hành vi nào bị hạn chế tại điểm gắn**. Bài học dùng Ubuntu làm môi trường thực hành, tập trung vào mount thông thường, bind mount và ba tùy chọn `noexec`, `nosuid`, `nodev`.

## 1. Mục tiêu và phạm vi

Sau bài học, người học có thể:

- Phân biệt quyền thực hiện mount với quyền đọc, ghi, tìm kiếm thư mục và thực thi tệp.
- Giải thích các cách cấp quyền mount qua quản trị viên, cấu hình `fstab` hoặc dịch vụ quản lý thiết bị.
- Dùng bind mount để cung cấp thêm một đường truy cập tới dữ liệu đang có.
- Hiểu khác biệt giữa bind thông thường, bind đệ quy và truyền sự kiện mount.
- Áp dụng các cờ hạn chế cho đúng điểm gắn và xác minh trạng thái thực tế.
- Nhận ra giới hạn của `noexec`, `nosuid` và `nodev` để không coi chúng là một cơ chế cô lập hoàn chỉnh.
- Chẩn đoán lỗi theo từng lớp thay vì sửa quyền hàng loạt hoặc tắt các hạn chế ngay lập tức.

Các lệnh trong phần thực hành chạy trong Bash trên máy Ubuntu thử nghiệm, với tài khoản thường có quyền dùng `sudo` cho phạm vi lab. Không thực hiện trên `/`, `/usr`, `/home`, `/tmp` đang phục vụ hệ thống hoặc thư mục dữ liệu của dịch vụ thật.

Bài này không yêu cầu định dạng ổ, thay đổi phân vùng, sửa quyền toàn cây hay tạo chương trình nâng đặc quyền. Có thể hoàn thành phần quan sát mà không thay đổi mount nào.

## 2. Bốn lớp quyết định khác nhau

### 2.1. Quyền thực hiện thao tác mount

Mount làm thay đổi cách một cây thư mục được trình bày cho tiến trình. Vì vậy, sở hữu thư mục đích không tự cấp quyền gắn hệ thống tệp hoặc tạo bind mount.

Ở mức hệ thống, thao tác mount chịu kiểm tra đặc quyền; Linux dùng capability `CAP_SYS_ADMIN` cùng các điều kiện liên quan tới loại mount và namespace. Khi chạy `sudo mount ...`, người dùng yêu cầu thực thi theo quyền đã được chính sách sudo cấp. [Tài liệu mount(2)](https://man7.org/linux/man-pages/man2/mount.2.html)

Không nên giải quyết một yêu cầu mount nhỏ bằng cách trao tùy ý `CAP_SYS_ADMIN` cho ứng dụng. Capability này bao phủ nhiều thao tác quản trị ngoài mount, nên phải thiết kế cơ chế cấp quyền đúng phạm vi. [Tài liệu capabilities](https://man7.org/linux/man-pages/man7/capabilities.7.html)

### 2.2. Quyền truy cập tệp sau khi mount

Sau khi dữ liệu đã được gắn, quyền của tiến trình đối với tệp vẫn cần được kiểm tra: UID, nhóm, mode, ACL nếu có và các chính sách bảo mật liên quan.

Với đường dẫn thư mục, tiến trình cần quyền tìm kiếm trên các thành phần phải đi qua. Chỉ thấy quyền đọc của tệp cuối chưa đủ để giải thích toàn bộ một lỗi `Permission denied`. [Tài liệu phân giải đường dẫn](https://man7.org/linux/man-pages/man7/path_resolution.7.html)

Ví dụ:

```text
/srv/bao-cao
└── thang-12.txt
```

Tệp `thang-12.txt` có thể cho nhóm đọc, nhưng người dùng không đi qua được `/srv/bao-cao` nếu thiếu quyền tìm kiếm cần thiết. Thêm tùy chọn `exec` cho mount không giải quyết thiếu quyền tìm kiếm thư mục.

### 2.3. Hạn chế tại điểm gắn

Các cờ như `noexec`, `nosuid`, `nodev` giới hạn những hành vi nhất định khi dữ liệu được truy cập qua một mount. Chúng không thay thế quyền sở hữu hay ACL.

Một cấu hình `rw,noexec,nosuid,nodev` có thể vẫn cho người dùng tạo và sửa tệp dữ liệu. `rw` cho biết mount không bị đặt chỉ đọc; quyền ghi vào từng thư mục hoặc tệp vẫn phải được cấp riêng.

### 2.4. Phạm vi quan sát của tiến trình

Các tiến trình có thể nằm trong những mount namespace khác nhau. Khi đó, cùng một chuỗi đường dẫn có thể dẫn tới cây mount khác nhau. Kết quả từ terminal quản trị không tự chứng minh dịch vụ hoặc container nhìn thấy đúng cùng mount và cùng tùy chọn. [Tài liệu mount namespaces](https://man7.org/linux/man-pages/man7/mount_namespaces.7.html)

Một bảng quyết định thực tế:

| Câu hỏi | Lớp cần xem trước | Ví dụ nguyên nhân |
|---|---|---|
| Vì sao lệnh mount bị từ chối? | Quyền thao tác, chính sách và môi trường | Tài khoản chưa được cấp quyền hoặc container bị giới hạn |
| Vì sao đọc tệp bị từ chối? | Quyền đường dẫn, tệp và chính sách truy cập | Thiếu quyền tìm kiếm hoặc quyền đọc |
| Vì sao chạy trực tiếp tệp bị từ chối? | Quyền thực thi, cờ mount và chính sách | Có `noexec` hoặc thiếu bit thực thi |
| Vì sao chương trình không nâng quyền như dự kiến? | Cơ chế đặc quyền khi exec | `nosuid`, trạng thái tiến trình hoặc chính sách khác |
| Vì sao máy chủ và container báo khác nhau? | Namespace và đường dẫn thực tế | Hai tiến trình có cây mount khác nhau |

## 3. Ai được mount trên Ubuntu?

### 3.1. Quản trị viên và sudo

Mount tạm thời thường được quản trị viên thực hiện:

```bash
sudo mount --bind /srv/nguon /mnt/khung-nhin
```

Đây chỉ là minh họa cú pháp, chưa phải lệnh để chạy. Cả nguồn, đích và phạm vi dữ liệu phải được xác minh trước.

Quyền sudo là quyền gọi thao tác theo chính sách hệ thống. Nó không tự chứng minh rằng chọn đúng nguồn, rằng đích rỗng hoặc rằng thao tác không ảnh hưởng dịch vụ. Một lệnh hợp lệ về quyền vẫn có thể sai về mục tiêu.

Tránh mở rộng chính sách thành “người dùng được chạy mọi lệnh mount với mọi đối số” khi nhu cầu chỉ là một mount cố định. Nguồn và đích do người dùng thay đổi có thể làm tăng đáng kể phạm vi tác động.

### 3.2. Cho phép mount qua fstab

Quản trị viên có thể khai báo một hệ thống tệp được phép mount trong `/etc/fstab`. Các tùy chọn như `user`, `users` hoặc `owner` liên quan tới việc ai được thao tác, không phải chủ sở hữu tự động của mọi tệp bên trong.

| Tùy chọn | Ý nghĩa cần phân biệt |
|---|---|
| `user` | Cho phép người dùng thường mount mục được khai báo; cơ chế này ghi nhận người mount để cho phép họ unmount |
| `users` | Cho phép người dùng thường mount và unmount, kể cả khi người thường khác đã mount |
| `owner` | Quyền mount gắn với người sở hữu tệp thiết bị tương ứng |
| `group` | Quyền mount gắn với thành viên nhóm của tệp thiết bị tương ứng |
| `nouser` | Không cấp quyền mount cho người dùng thường qua cơ chế này |

Quản trị viên vẫn có thể có quyền thao tác riêng. `users` không phải cách cấp quyền đọc/ghi mọi tệp cho mọi tài khoản, còn `user` không có nghĩa “chỉ tài khoản có tên user được mount”.

Chi tiết quyền unmount và các cờ được suy ra phụ thuộc cơ chế của `mount`. Đặc biệt, `user` và `users` suy ra `noexec,nosuid,nodev` nếu không bị tùy chọn phía sau ghi đè. [Phần mount cho người dùng thường](https://man7.org/linux/man-pages/man8/mount.8.html)

Không dùng `user=lan` để suy luận rằng `mount` thông thường sẽ chỉ cho tài khoản Lan thao tác. Dạng có dấu bằng còn có ý nghĩa tương thích với một số helper; nó không thay thế thiết kế cấp quyền theo tài khoản.

### 3.3. Các từ giống nhau nhưng làm việc khác nhau

| Thành phần | Nó điều khiển gì? | Không được suy ra |
|---|---|---|
| `user` trong mục fstab | Quyền mount của người thường theo cơ chế mount | Mọi tệp được đổi chủ thành người mount |
| `uid=` hoặc `gid=` của một số hệ thống tệp | Cách trình bày hoặc gán chủ sở hữu theo hỗ trợ riêng của loại hệ thống tệp | Là tùy chọn chung để đổi chủ ext4 |
| `chown` | Chủ sở hữu của đối tượng được hỗ trợ | Cấp quyền thực hiện mount |
| `chmod`, ACL | Quyền truy cập dữ liệu | Gỡ bỏ `noexec` của mount |
| `sudo` | Thực thi theo quyền được cấp bởi chính sách sudo | Mọi thao tác sau mount đều do người dùng được quyền đọc/ghi |

Không áp dụng `uid=1000` vào mọi hệ thống tệp để sửa lỗi quyền. Với hệ thống tệp lưu quyền Unix như ext4, phải kiểm tra quyền trên dữ liệu thực tế và dùng cơ chế phù hợp.

### 3.4. Mount qua desktop và dịch vụ quản lý thiết bị

Trên Ubuntu Desktop, Files có thể yêu cầu UDisks thực hiện mount. Khi đó, việc cấp quyền được dịch vụ kiểm tra qua polkit. Đây là một đường cấp quyền khác với việc một người dùng tự chạy `mount` tùy ý. [Hướng dẫn udisksctl](https://storaged.org/doc/udisks2-api/latest/udisksctl.1.html)

Không kết luận `fstab` đã cấp quyền chỉ vì nhấn một nút trong Files mount được ổ. Ngược lại, một dòng `nouser` cũng chưa mô tả đầy đủ mọi cơ chế quản trị hoặc dịch vụ có quyền trên máy.

Cần biết mount đang do công cụ nào quản lý để chọn cách thay đổi và unmount tương ứng.

### 3.5. Root trong container không luôn là root của máy chủ

UID `0` trong một user namespace có thể tương ứng với một tài khoản không đặc quyền ở bên ngoài. Quyền và capability có phạm vi; không thể chỉ nhìn `whoami` trả về `root` rồi kết luận mọi mount của máy chủ đều có thể thay đổi. [Tài liệu user namespaces](https://man7.org/linux/man-pages/man7/user_namespaces.7.html)

Nếu lệnh mount bị từ chối trong container hoặc môi trường được quản lý, hãy xác định giới hạn của nền tảng. Không tự vô hiệu hóa các cơ chế cô lập của máy chủ để làm cho bài thực hành chạy được.

## 4. Ba tùy chọn hạn chế làm gì?

### 4.1. Bảng so sánh

| Tùy chọn | Hành vi bị hạn chế | Hành vi không tự bị cấm |
|---|---|---|
| `noexec` | Thực thi chương trình trực tiếp từ mount theo cơ chế thực thi của hệ thống | Đọc tệp văn bản, ghi dữ liệu, duyệt thư mục khi quyền cho phép |
| `nosuid` | Dùng set-user-ID, set-group-ID và file capabilities để nhận đặc quyền khi thực thi từ mount | Chạy chương trình với quyền thông thường hoặc dùng đặc quyền đã được cấp bằng cơ chế khác |
| `nodev` | Diễn giải và truy cập tệp thiết bị trên mount như thiết bị | Dùng tệp dữ liệu, thư mục; truy cập một thiết bị khác qua đường dẫn được phép ở nơi khác |

Các cờ này được mô tả riêng ở giao diện mount của kernel. Chúng không có nghĩa “ngăn mọi hành vi nguy hiểm” hoặc “từ chối toàn bộ nội dung không đáng tin”. [Các cờ mount của Linux](https://man7.org/linux/man-pages/man2/mount.2.html)

### 4.2. noexec và bit x của tệp

Giả sử một tệp có mode `0755`. Mode cho biết quyền thực thi ở mức tệp, nhưng mount chứa đường truy cập đó còn có thể mang `noexec`. Thêm bit `x` không làm cờ mount biến mất.

Ngược lại, `exec` cũng không tự thêm bit thực thi cho tệp hoặc cấp quyền tìm kiếm trên thư mục cha. Cần thỏa điều kiện ở các lớp liên quan.

`noexec` không có nghĩa người dùng không được `cd` vào thư mục. Bit `x` của thư mục được dùng cho tìm kiếm/đi qua đường dẫn; đây là vai trò khác với chạy một tệp chương trình.

### 4.3. Giới hạn đối với script và trình thông dịch

So sánh hai cách gọi một script vô hại:

```bash
/path/to/demo.sh
/bin/bash /path/to/demo.sh
```

Cách thứ nhất yêu cầu hệ thống thực thi tệp tại đường dẫn đó. Cách thứ hai thực thi Bash ở `/bin/bash` rồi để Bash đọc tệp script như dữ liệu. Khi các quyền khác cho phép, `noexec` trên nơi chứa script không phải bảo đảm rằng trình thông dịch đáng tin ở nơi khác sẽ từ chối đọc và xử lý nội dung ấy.

Giao diện `execve` cũng kiểm tra những điều kiện riêng, bao gồm quyền thực thi và trạng thái `noexec` của nơi chứa chương trình. [Tài liệu execve](https://man7.org/linux/man-pages/man2/execve.2.html)

Bài thực hành chỉ dùng script tự viết có nội dung in một dòng. Không dùng ví dụ này để chạy mã lạ hoặc để coi `noexec` là “không có giá trị”. Cờ vẫn hạn chế một nhóm hành vi; chỉ cần đặt kỳ vọng đúng và kết hợp các kiểm soát khác.

Người có thể đọc tệp còn có thể chép nó sang một vị trí được phép thực thi nếu quyền và chính sách cho phép. Vì vậy, bảo vệ trước mã không đáng tin cần xét tài khoản, quyền ghi, trình thông dịch, ứng dụng và môi trường thực thi, thay vì chỉ thêm một cờ mount.

### 4.4. nosuid không xóa metadata

`nosuid` không phải lệnh xóa bit setuid/setgid khỏi tệp và không thay thế việc kiểm tra file capabilities. Những metadata đó có thể vẫn thấy khi liệt kê; tác động liên quan đến việc có được dùng để thay đổi đặc quyền khi thực thi qua mount hay không.

Cần phân biệt setgid trên **tệp thực thi** với setgid trên **thư mục**. Setgid của thư mục có thể tham gia cách kế thừa nhóm cho đối tượng mới; không được suy ra `nosuid` vô hiệu hóa mọi ý nghĩa của chữ `s` xuất hiện trong mode. [Tài liệu inode](https://man7.org/linux/man-pages/man7/inode.7.html)

Cờ này cũng không thu hồi một đặc quyền tiến trình đã có, không vô hiệu hóa chính sách sudo và không ngăn chương trình truy cập một dịch vụ đặc quyền qua giao diện khác. Bài học không cần tạo bản sao setuid của chương trình hệ thống để thử.

### 4.5. nodev không phải bộ lọc tên tệp

`nodev` liên quan tới đối tượng tệp thiết bị, không phải việc tên tệp có bắt đầu bằng `dev` hay không. Một tệp văn bản tên `device.txt` không trở thành thiết bị vì tên của nó.

Cờ cũng không có nghĩa “không thể tạo bất kỳ đối tượng nào” hay “cấm mọi loại tệp đặc biệt”. Cần phân biệt thiết bị ký tự/khối với FIFO và socket.

Nếu một đường dẫn tượng trưng dẫn sang thiết bị trên mount khác, cần đánh giá đường dẫn cuối và chính sách ở đó; không suy ra mọi truy cập thiết bị của tiến trình đều bị chặn chỉ vì thư mục ban đầu có `nodev`. Để giới hạn thiết bị cho một dịch vụ hoặc container, còn phải dùng cơ chế quản lý thiết bị của môi trường đó.

### 4.6. Kết hợp ba cờ với ro hoặc rw

`rw,noexec,nosuid,nodev` thích hợp về mặt ý tưởng cho một vùng **dữ liệu được phép ghi**, khi ứng dụng không cần thực thi chương trình hoặc dùng tệp thiết bị từ đó. Đây chưa phải cấu hình đúng cho mọi hệ thống.

`ro,noexec,nosuid,nodev` bổ sung hạn chế ghi qua mount đó, nhưng cần xét các đường truy cập khác tới cùng dữ liệu. Một bind mount chỉ đọc không làm mọi đường truy cập nguồn đều chỉ đọc.

Các cờ hạn chế cũng có thể làm hỏng luồng làm việc hợp lệ: công cụ build cần chạy tệp vừa tạo, ứng dụng cần tải thành phần thực thi hoặc phần mềm triển khai cần thao tác khác với một thư mục tài liệu. Lựa chọn chính sách phải xuất phát từ hành vi ứng dụng được phép có.

## 5. Quan sát mount trước khi thay đổi

### 5.1. Đọc đúng đường dẫn

Có thể bắt đầu bằng:

```bash
findmnt --target /srv/du-lieu -o TARGET,SOURCE,FSTYPE,OPTIONS
```

`--target` tìm hệ thống tệp đang chứa đường dẫn được chỉ định. Nếu `/srv/du-lieu` chỉ là một thư mục trên ổ gốc, lệnh có thể trả về mount của `/`. Đây không phải bằng chứng rằng `/srv/du-lieu` đã có mount riêng.

Để yêu cầu đúng điểm gắn:

```bash
findmnt --mountpoint /srv/du-lieu -o TARGET,SOURCE,FSTYPE,OPTIONS
```

`findmnt` hỗ trợ hai cách tìm khác nhau này; phải chọn theo câu hỏi đang kiểm tra. Mã thoát không thành công có thể biểu thị không có kết quả hoặc có lỗi, nên đọc cả thông báo. [Tài liệu findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html)

Với đường dẫn giả định trong bài, không có mount riêng là kết quả hợp lệ để phân tích; không cần tạo mount chỉ để làm xuất hiện một dòng.

### 5.2. Tách cờ VFS và tùy chọn hệ thống tệp

Nếu phiên bản `findmnt` hỗ trợ, xem thêm:

```bash
findmnt --target /srv/du-lieu \
  -o TARGET,SOURCE,FSTYPE,VFS-OPTIONS,FS-OPTIONS
```

Các cờ như `noexec,nosuid,nodev` thuộc nhóm liên quan tới đường truy cập qua mount. Một số tùy chọn khác thuộc chính hệ thống tệp. Tách các cột giúp tránh đọc mọi từ trong `OPTIONS` như có cùng phạm vi tác động.

Nếu công cụ không có một cột, xem `findmnt --help` và dùng `OPTIONS` cùng tài liệu của phiên bản cài đặt. Không giả định mọi Ubuntu có cùng util-linux, cùng kernel và cùng giao diện mount mới.

Không nhất thiết thấy các tùy chọn mặc định ở dạng khẳng định như `exec`, `suid`, `dev` trong mọi cách hiển thị. Khi đánh giá chính sách, cần hiểu quy tắc biểu diễn của công cụ và các cờ phủ định đang có, không chỉ tìm một chuỗi theo thói quen.

### 5.3. Mountinfo cung cấp cấu trúc chi tiết hơn

`/proc/self/mountinfo` mô tả cây mount mà tiến trình đang đọc nhìn thấy, bao gồm mount ID, quan hệ cha, gốc bên trong hệ thống tệp, điểm gắn và các nhóm tùy chọn. Nó có thể giúp giải thích vì sao hai điểm gắn khác nhau cùng cung cấp dữ liệu từ một hệ thống tệp. [Tài liệu proc_pid_mountinfo](https://man7.org/linux/man-pages/man5/proc_pid_mountinfo.5.html)

Đây là nguồn để đối chiếu khi công cụ tổng hợp chưa thể hiện rõ. Không cần tự viết trình phân tích bằng cách chia dòng theo khoảng trắng một cách tùy tiện: đường dẫn có cách escape riêng và có các trường tùy chọn.

`findmnt` thường là lựa chọn dễ đọc hơn cho thao tác tương tác. Khi chẩn đoán dịch vụ, cần quan sát thông tin tương ứng với tiến trình hoặc namespace thực sự của dịch vụ nếu có đủ quyền.

### 5.4. Ghi trạng thái dự kiến trước trạng thái thực tế

Một bản ghi thay đổi nên có hai cột:

| Nội dung | Dự kiến | Thực tế cần thu thập |
|---|---|---|
| Dữ liệu nguồn | Một thư mục đã được duyệt | Đường dẫn và nguồn mount hiện có |
| Đích | Một điểm gắn riêng | Đúng đích, không bị mount chồng ngoài dự kiến |
| Cờ mount | Ví dụ `ro,nosuid,nodev,noexec` | Cờ thực tế sau thao tác |
| Quyền ứng dụng | Ví dụ chỉ đọc | Thử hành vi bằng đúng tài khoản ứng dụng |
| Mount con | Có hoặc không theo thiết kế | Cây mount thực tế |
| Phạm vi | Host, dịch vụ hoặc container cụ thể | Namespace đang quan sát |
| Khôi phục | Gỡ đúng mount đã tạo | Các đối tượng sẽ còn lại sau unmount |

Gõ đúng lệnh là một phần của thao tác. Trạng thái đạt yêu cầu phải được xác nhận bằng kết quả và hành vi tương ứng.

## 6. Bind mount: thêm đường truy cập tới cùng dữ liệu

### 6.1. Cơ chế cơ bản

Giả sử có một thư mục đã tồn tại:

```text
/srv/du-lieu/bao-cao
├── thang-11.txt
└── thang-12.txt
```

Quản trị viên muốn cung cấp thư mục này tại `/mnt/bao-cao` trong cùng cây hệ thống. Cú pháp bind là:

```bash
sudo mount --bind /srv/du-lieu/bao-cao /mnt/bao-cao
```

Sau khi thành công, cả hai đường dẫn cung cấp cùng dữ liệu. Bind không phải thao tác sao chép thư mục và không tạo bản sao dự phòng. Tạo một tên tệp qua đường đích có thể làm tên đó xuất hiện qua đường nguồn nếu quyền và cờ mount cho phép.

Với trường hợp đơn giản không có overlay hoặc cấu hình đặc biệt, có thể đối chiếu đối tượng qua thiết bị và inode:

```bash
stat -c '%d:%i %n' /srv/du-lieu/bao-cao/thang-12.txt \
  /mnt/bao-cao/thang-12.txt
```

Đây là cách minh họa cho dữ liệu đã xác minh, không phải phép kiểm tra danh tính phổ quát cho mọi loại hệ thống tệp và mọi lớp lưu trữ.

### 6.2. So sánh bind, symlink và sao chép

| Cách làm | Quan hệ với dữ liệu | Điểm quản trị cần nhớ |
|---|---|---|
| Sao chép thư mục | Tạo tập dữ liệu khác ở thời điểm sao chép | Có thể lệch nội dung theo thời gian |
| Liên kết tượng trưng | Lưu một đường dẫn được phân giải khi truy cập | Phụ thuộc việc đường dẫn đích tồn tại và chính sách theo đường đó |
| Bind mount | Tạo một điểm truy cập mount tới dữ liệu hiện có | Có cờ và vòng đời mount cần quản lý |
| Bản chụp do hệ thống lưu trữ hỗ trợ | Có ngữ nghĩa riêng theo công nghệ | Không được suy ra từ một bind mount |

Nếu mục tiêu là phát hành một bản tài liệu cố định, bind chỉ đọc chưa tạo ra bản phát hành bất biến. Người có quyền ghi qua nguồn hoặc đường khác vẫn có thể thay đổi dữ liệu đang được người đọc nhìn thấy.

Nếu mục tiêu là sao lưu, bind không tạo thêm một bản dữ liệu độc lập. Xóa nhầm qua một đường có quyền ghi có thể ảnh hưởng nội dung được thấy qua đường kia.

### 6.3. Quyền trên dữ liệu không được nhân bản riêng

Trong bind thông thường, tệp ở nguồn và tệp thấy tại đích không có hai bộ mode hoặc hai chủ sở hữu độc lập. Chạy `chmod` hoặc `chown` lên dữ liệu qua một đường truy cập có thể làm thay đổi metadata của chính dữ liệu nguồn.

Vì vậy, không chạy:

```text
chmod -R ...
chown -R ...
```

trên đường bind để “chỉ sửa quyền bản được trình bày” nếu chưa đánh giá tác động tới dữ liệu chung. Bài này không yêu cầu các lệnh đó.

Muốn hạn chế một đường truy cập, cân nhắc cờ của mount và quyền của tài khoản sử dụng. Nếu cần hai bộ dữ liệu có quyền và nội dung độc lập, đó là yêu cầu khác với bind thông thường.

### 6.4. Nguồn và đích có chuỗi thư mục cha khác nhau

Một tài khoản có thể không đi được qua một thư mục cha của đường nguồn nhưng lại đi được tới đường bind đích. Khi dữ liệu được cung cấp tại đích, quá trình phân giải đường dẫn bắt đầu theo cây chứa đích, không tự đi lại toàn bộ chuỗi tên của đường nguồn ban đầu.

Điều đó làm bind hữu ích khi trình bày dữ liệu cho một môi trường có bố cục khác, đồng thời tạo thêm đường tiếp cận dữ liệu cần được kiểm soát. Không dùng việc thư mục cha của nguồn có mode chặt làm bằng chứng rằng đường bind mới cũng đã được bảo vệ.

Vẫn phải kiểm tra quyền trên gốc thư mục được bind, các thư mục con, tệp và các chính sách bảo mật áp dụng cho tiến trình.

### 6.5. Dữ liệu có sẵn ở đích bị che

Khi mount lên một thư mục, các mục cũ bên dưới điểm đó không còn được thấy qua đường dẫn đang mount. Điều này không có nghĩa các mục cũ đã được xóa hoặc chuyển vào nguồn mới.

Chuẩn bị đích riêng, rỗng và do quản trị viên kiểm soát. Nếu trước đây đích có dữ liệu, ghi lại rõ ràng trước thao tác. Sau khi unmount, nội dung bên dưới có thể xuất hiện lại; tránh nhầm chúng với dữ liệu vừa được cung cấp qua bind.

Không kiểm tra đích bằng cách chỉ xem nó có tồn tại không. Cần biết nó có đang là mountpoint, có phải liên kết tượng trưng và có chứa dữ liệu hay không.

### 6.6. Gỡ bind không phải xóa nguồn

Để gỡ một bind đã được tạo và không còn bận:

```bash
sudo umount -- /mnt/bao-cao
```

Đối tượng cần tháo là điểm gắn đích đã xác minh. Không xóa thư mục đích khi bind còn hoạt động để thử “gỡ liên kết”, vì thao tác xóa bên trong có thể tác động tới dữ liệu được trình bày ở đó.

Một đường nguồn biến mất khỏi cây truy cập cũng chưa chứng minh các bind khác không còn giữ dữ liệu. Cần quản lý mọi điểm gắn và bên đang dùng trước khi tháo thiết bị bên dưới.

## 7. Đặt chính sách riêng trên bind mount

### 7.1. Hai bước dễ quan sát

Với thư mục nguồn và đích được chuẩn bị trong lab, một quy trình cổ điển là:

```bash
sudo mount --bind /srv/du-lieu/bao-cao /mnt/bao-cao
sudo mount -o remount,bind,ro,nosuid,nodev,noexec /mnt/bao-cao
```

Đây là hai thao tác có thứ tự. Chỉ áp dụng cho đúng bind đích, sau khi xác nhận các đường dẫn và trạng thái. Bước thứ nhất tạo thêm đường truy cập; bước thứ hai yêu cầu các cờ mong muốn trên đường đích. Nếu bước thứ hai thất bại, bind đã tạo vẫn có thể tồn tại với chính sách chưa đạt yêu cầu.

Không công bố đường đích cho ứng dụng hoặc người dùng trước khi trạng thái cuối được xác minh. Khi yêu cầu an toàn không cho phép một khoảng giữa hai thao tác, cần thiết kế cơ chế triển khai phù hợp nền tảng thay vì giả định chuỗi lệnh là nguyên tử.

Các phiên bản util-linux và kernel mới có thêm giao diện khác; hành vi hợp nhất tùy chọn và cách thực hiện có thể khác. Luôn đối chiếu tài liệu cài trên máy với trạng thái sau lệnh. [Phần bind và remount của mount](https://man7.org/linux/man-pages/man8/mount.8.html)

### 7.2. Vì sao phải có bind trong remount?

Một remount thông thường và một remount có ngữ nghĩa bind không nhất thiết tác động cùng lớp. Mục tiêu ở đây là thay đổi cờ của **đường truy cập đích**, giữ dữ liệu nguồn phục vụ theo chính sách riêng của nó.

Ở giao diện kernel, remount kèm bind có thể thay đổi các cờ theo mount như `noexec,nosuid,nodev` và trạng thái chỉ đọc của mount. Không được suy ra mọi tùy chọn riêng của hệ thống tệp đều có thể đổi bằng cùng cách. [Ngữ nghĩa remount của mount(2)](https://man7.org/linux/man-pages/man2/mount.2.html)

Không bỏ từ `bind` trong ví dụ rồi thử trên một hệ thống tệp thật để xem có khác không. Cần xác định trước lớp nào muốn thay đổi.

### 7.3. Nêu đầy đủ nhóm cờ đang muốn giữ

Khi remount, việc giữ hoặc đặt lại các cờ không được nêu chịu ảnh hưởng giao diện kernel, cách `mount` hợp nhất trạng thái và cấu hình có sẵn. Vì vậy, không giả định lệnh chỉ có `ro` sẽ chắc chắn giữ đúng mọi hạn chế đã mong muốn trong mọi môi trường.

Trong lab, dùng rõ nhóm `ro,nosuid,nodev,noexec`, rồi đọc lại nguồn và đích. Trên hệ thống thật, còn phải ghi nhận những tùy chọn đang có khác cần được bảo toàn; không thay thế toàn bộ chính sách bằng một mẫu ngắn trong bài.

Tương tự, khi được phép chuyển lại đọc/ghi, đừng chỉ quan tâm chữ `rw` mà quên ba cờ hạn chế. Mục tiêu là một tập trạng thái đã định nghĩa, không phải mỗi lần sửa một từ mà không biết phần còn lại.

### 7.4. Đích chỉ đọc, nguồn vẫn có thể ghi

Ví dụ kết quả mong muốn:

```text
/srv/du-lieu/bao-cao
    Đường nguồn: còn được phép ghi theo chính sách nguồn
              │
              └── /mnt/bao-cao
                    Đường bind: ro,nosuid,nodev,noexec
```

Ứng dụng chỉ đọc qua `/mnt/bao-cao` có thể bị từ chối khi tạo tệp ở đó. Tuy vậy, tiến trình có quyền ghi qua nguồn vẫn có thể cập nhật báo cáo, và người đọc tại đích nhìn thấy dữ liệu mới.

Đây có thể là đúng yêu cầu “một bên cập nhật, một bên chỉ đọc”. Nó không đáp ứng yêu cầu “nội dung tuyệt đối không thay đổi sau khi phát hành”.

Phải đánh giá các đường khác mà ứng dụng có thể dùng. Nếu ứng dụng vẫn thấy đường nguồn ghi được, nó có thể không bị giới hạn bởi riêng đường bind chỉ đọc.

### 7.5. Cờ không đồng nghĩa với cách ly tiến trình

Một ứng dụng có `CAP_SYS_ADMIN` phù hợp có thể có khả năng thay đổi cấu trúc mount hoặc chính sách trong phạm vi được phép. Một tài khoản còn có thể dùng đường khác được cấp quyền.

Do đó, muốn cung cấp thư mục chỉ đọc cho dịch vụ, cần xét cả quyền ứng dụng, namespace, đường dẫn còn nhìn thấy và các cơ chế bảo vệ khác. Với dịch vụ systemd, những thiết lập như `BindReadOnlyPaths=` hoặc `ReadOnlyPaths=` thuộc thiết kế môi trường của dịch vụ và cần được kiểm tra theo đúng tài liệu phiên bản. [Tài liệu môi trường thực thi systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)

Không thêm cấu hình dịch vụ thật chỉ để hoàn thành bài này. Phần lab trình bày nguyên lý, còn triển khai cần đánh giá riêng vòng đời và yêu cầu ứng dụng.

## 8. Bind, rbind và propagation

### 8.1. Bind thông thường không phải toàn bộ cây mount con

Giả sử:

```text
/srv/du-lieu
├── thuong/          thư mục trong hệ thống tệp nguồn
└── luu-tru/         một hệ thống tệp khác đang mount ở đây
```

Bind thông thường vào `/srv/du-lieu` không có cùng ý nghĩa với việc sao chép toàn bộ cây mount con đang gắn bên dưới. Bind đệ quy dùng `--rbind` để bao gồm các submount phù hợp.

Trước khi chọn, cần xem có mount con hay không và người nhận cần thấy dữ liệu nào. Việc dùng `--rbind` theo thói quen có thể cung cấp thêm dữ liệu ngoài phạm vi ban đầu.

### 8.2. Hạn chế ở mount cha không tự chứng minh hạn chế trên mọi con

Một cây rbind có nhiều mount. Đặt một cờ lên mount gốc của cây không phải bằng chứng rằng mọi mount con đều có cùng cờ.

Nếu yêu cầu là mọi nơi trong cây đều `nodev,nosuid,noexec` hoặc chỉ đọc, phải xác định cách áp dụng đệ quy được phiên bản hỗ trợ và kiểm tra từng mount liên quan. Không lấy việc đường gốc báo `ro` để khẳng định toàn bộ cây không còn vùng ghi được.

Kernel có giao diện `mount_setattr` cho việc thay đổi thuộc tính mount với ngữ nghĩa đệ quy; khả năng dùng từ công cụ dòng lệnh còn phụ thuộc phiên bản. Bài thực hành không dựa vào một cú pháp mới làm điều kiện bắt buộc. [Tài liệu mount_setattr](https://man7.org/linux/man-pages/man2/mount_setattr.2.html)

### 8.3. Propagation là câu hỏi khác

Propagation mô tả việc sự kiện mount/unmount được truyền giữa các mount có quan hệ. Nó khác với quyền đọc/ghi nội dung tệp.

Các nhóm cần biết ở mức khái niệm:

| Kiểu | Ý nghĩa định hướng |
|---|---|
| shared | Có cơ chế truyền sự kiện giữa các mount ngang hàng liên quan |
| private | Không truyền sự kiện theo quan hệ đó |
| slave | Nhận sự kiện từ nguồn quan hệ master, không truyền ngược theo cùng cách |
| unbindable | Có đặc tính riêng tư và không cho tạo bind từ mount đó |

Sự kiện mount và cập nhật nội dung tệp là hai hiện tượng khác nhau. Đặt private không tạo bản sao nội dung và không ngăn một thay đổi tệp xuất hiện qua hai đường bind của cùng dữ liệu. [Tài liệu Shared Subtrees của kernel](https://docs.kernel.org/filesystems/sharedsubtree.html)

Có thể quan sát:

```bash
findmnt --target /srv/du-lieu -o TARGET,PROPAGATION
```

Không chạy `--make-rprivate /` hoặc thay propagation toàn hệ thống chỉ để thử. Một thay đổi phạm vi rộng có thể ảnh hưởng container, dịch vụ và cách mount mới được nhìn thấy.

## 9. Cấu hình tạm thời và cấu hình duy trì

### 9.1. Một lệnh mount không tự tạo cấu hình khởi động

Mount thực hiện trong phiên hiện tại không đồng nghĩa có một khai báo để tái tạo sau khởi động. Ngược lại, sửa `fstab` không tự chứng minh mount đang hoạt động đã đổi tùy chọn.

Phải quản lý hai trạng thái:

- **Cấu hình mong muốn:** hệ thống sẽ dùng nguồn, đích và tùy chọn nào khi tạo mount.
- **Trạng thái đang chạy:** tiến trình hiện thấy mount nào và các cờ nào thực sự có hiệu lực.

Nếu hai trạng thái lệch nhau, ghi nhận và xử lý có kiểm soát. Đừng khởi động lại máy chỉ để xem một cấu hình chưa được kiểm tra có hoạt động hay không.

### 9.2. Minh họa fstab cho một hệ thống tệp dữ liệu

Dòng sau là mẫu để đọc hiểu, **không chép nguyên vào máy**:

```fstab
UUID=<UUID_DA_XAC_MINH> /mnt/du-lieu ext4 noauto,user,rw,nosuid,nodev,noexec 0 2
```

Ý nghĩa của mẫu:

- Nguồn được định danh bằng UUID đã được đối chiếu.
- Đích là điểm gắn riêng được quản trị viên chuẩn bị.
- Loại hệ thống tệp được ghi đúng.
- `noauto` không tự mount qua cơ chế `mount -a` thông thường.
- `user` cấp quyền thao tác theo cơ chế mount dành cho người dùng thường.
- `rw,nosuid,nodev,noexec` thể hiện nhóm chính sách dữ liệu mong muốn.
- Hai trường cuối phải được chọn theo quy trình kiểm tra/sao lưu của hệ thống; `0 2` ở đây chỉ minh họa một mục ext4 không phải gốc.

`fstab` có sáu trường và có quy tắc escape riêng cho khoảng trắng trong trường. Nó còn được nhiều công cụ sử dụng; trên hệ thống dùng systemd, việc sửa cấu hình có thể cần `systemctl daemon-reload`. [Tài liệu fstab](https://man7.org/linux/man-pages/man5/fstab.5.html)

`noauto` không phải cơ chế bảo mật ngăn một người có quyền chủ động mount. `nofail` cũng không có nghĩa mount đã thành công hoặc dữ liệu được bảo vệ; nó liên quan tới cách xử lý trường hợp không có thiết bị trong luồng quản lý.

### 9.3. Minh họa fstab cho bind

Một mẫu khác để phân tích:

```fstab
/srv/du-lieu/bao-cao /mnt/bao-cao none bind,ro,nosuid,nodev,noexec 0 0
```

Nguồn là một thư mục đã có. Nếu thư mục này nằm trên một hệ thống tệp được mount ở bước khác, phải bảo đảm nguồn thực sự sẵn sàng trước khi bind. Chỉ kiểm tra rằng tên thư mục tồn tại có thể dẫn đến bind nhầm phần thư mục bên dưới khi mount nguồn chưa hoàn tất.

Không tự thêm `user` hoặc `users` vào một bind cung cấp dữ liệu dịch vụ chỉ vì muốn thao tác thuận tiện. Cần quyết định ai được tạo, tháo và thay đổi đường truy cập, cùng mức độ kiểm soát đối với nguồn và đích.

Công cụ quản lý mount có thể xử lý thứ tự và tùy chọn theo cách riêng. systemd có các quy tắc và phụ thuộc cho mount unit, trong đó có quan hệ với mount của nguồn bind. Cần đọc cấu hình hiệu lực và kiểm tra kết quả trên phiên bản dùng thực tế. [Tài liệu systemd.mount](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html)

### 9.4. Kiểm tra cấu hình mà không mount hàng loạt

Sau một thay đổi fstab đã được cấp quyền, có thể dùng:

```bash
findmnt --verify --verbose
```

Lệnh giúp kiểm tra khả năng phân tích và tính dùng được của khai báo theo công cụ. Nó không chạy đầy đủ workload của ứng dụng và không chứng minh mọi yêu cầu bảo vệ đã có hiệu lực.

Chỉ thử mục cụ thể theo kế hoạch thay đổi. Không chạy `mount -a` như bước kiểm tra vô hại trên máy dùng chung, vì lệnh có thể thực hiện nhiều mục khác ngoài bài đang xử lý.

Khi cần áp dụng trạng thái cho một mount đang hoạt động, xác định chính xác cơ chế được quản lý, tác động đến ứng dụng và cách khôi phục. Đừng thay phiên bản, đổi cấu hình khởi động và remount dữ liệu thật cùng lúc rồi mới tìm nguyên nhân nếu thất bại.

## 10. Thực hành: hai đường truy cập, hai chính sách

### 10.1. Thiết kế lab

Lab tạo một tmpfs nhỏ làm nguồn, sau đó bind nguồn sang một đích khác:

```text
Thư mục lab mới /mnt/mount-policy-lab.<chuỗi_ngẫu_nhiên>
├── source        tmpfs: rw,exec,nosuid,nodev
└── view          bind từ source: ro,noexec,nosuid,nodev
```

Mục tiêu:

1. Chứng minh hai đường thấy cùng dữ liệu.
2. Chứng minh `ro` ở đường bind không buộc nguồn cũng chỉ đọc.
3. Phân biệt bit thực thi của tệp với `noexec` của mount.
4. Quan sát giới hạn đối với script được đọc bởi trình thông dịch.
5. Gỡ đúng mount, không xóa đệ quy dữ liệu qua một bind còn hoạt động.

Tmpfs có thể dùng RAM và swap, chỉ cấp phát theo nội dung đang chứa trong giới hạn. Khi không còn mount/tham chiếu giữ hệ thống tệp sau khi tháo, dữ liệu lab là dữ liệu tạm thời, không dùng để lưu công việc cần giữ. [Tài liệu tmpfs](https://man7.org/linux/man-pages/man5/tmpfs.5.html)

Đây không phải lab để chứng minh an toàn của một sandbox hoàn chỉnh. Không tạo tệp thiết bị, không gán file capabilities và không tạo tệp setuid/setgid.

### 10.2. Điều kiện và quy tắc dừng

Chỉ tiếp tục nếu:

- Đang ở máy thử nghiệm được phép thay đổi mount.
- Đăng nhập bằng tài khoản thường, có sudo cho bài lab.
- `/mnt` là vị trí lab được quản trị viên chấp nhận.
- Không có phần mềm tự động quản lý hoặc sử dụng thư mục lab sẽ tạo.
- Có thể giữ cùng một phiên Bash cho các biến trong quá trình thực hành.

Nếu đang ở container, WSL hoặc môi trường bị quản lý, kết quả có thể khác do quyền và chính sách nền tảng. Nếu mount bị từ chối, ghi nhận và dừng nhánh thao tác; không gỡ giới hạn môi trường để ép chạy.

Mỗi nhóm lệnh dưới đây chỉ được thực hiện khi nhóm trước đã thành công và kết quả đúng dự kiến. Không dán toàn bộ bài thành một script dài.

### 10.3. Ghi thông tin phiên và tạo thư mục mới

Xem tài khoản và phiên bản công cụ:

```bash
id
uname -r
mount --version
findmnt --version
```

Nếu `id -u` bằng `0`, chuyển sang tài khoản lab thường trước khi làm tiếp. Bài thử quyền truy cập cần chạy bằng người dùng thường, còn `sudo` chỉ dùng tại thao tác quản trị đã chỉ rõ.

Tạo một thư mục lab mới do root quản lý dưới `/mnt`:

```bash
lab_uid=$(id -u)
lab_gid=$(id -g)
lab_root=$(sudo mktemp -d /mnt/mount-policy-lab.XXXXXX)
```

Kiểm tra ngay:

```bash
printf 'Thu muc lab: %s\n' "$lab_root"
sudo ls -ld -- "$lab_root"
```

Chỉ tiếp tục nếu `mktemp` thành công và đường trả về đúng mẫu dưới `/mnt`. Không đặt lại `lab_root` bằng một đường có sẵn để bỏ qua bước này.

Chuẩn bị hai thư mục con:

```bash
sudo chmod 0755 -- "$lab_root"
sudo mkdir -- "$lab_root/source" "$lab_root/view"
src="$lab_root/source"
view="$lab_root/view"
sudo ls -ld -- "$src" "$view"
```

Dùng `mkdir` không có `-p` ở đây giúp việc thư mục con đã tồn tại trở thành một dấu hiệu cần xem lại. Cây lab vừa tạo không được có dữ liệu của người khác.

### 10.4. Xác minh chưa có mount riêng ở hai đích

```bash
findmnt --mountpoint "$src" -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt --mountpoint "$view" -o TARGET,SOURCE,FSTYPE,OPTIONS
```

Kết quả mong đợi là chưa có mount riêng cho hai thư mục mới. Đọc thông báo để phân biệt không có kết quả với lỗi thực thi. Nếu thấy một mount không do bài lab này tạo, dừng; không unmount nó để “dọn đường”.

Có thể xem hệ thống tệp cha bằng `--target`, nhưng đừng nhầm dòng đó với mount riêng vừa kiểm tra.

### 10.5. Tạo nguồn tmpfs

Mount nguồn nhỏ, cấp chủ sở hữu gốc của tmpfs cho đúng tài khoản lab:

```bash
sudo mount -t tmpfs \
  -o "size=16M,mode=0755,uid=$lab_uid,gid=$lab_gid,rw,exec,nosuid,nodev" \
  tmpfs "$src"
```

Sau lệnh, kiểm tra:

```bash
findmnt --mountpoint "$src" -o TARGET,SOURCE,FSTYPE,OPTIONS
ls -ld -- "$src"
```

Phải thấy đúng `tmpfs` tại `src` và nhóm cờ phù hợp. Nếu mount thất bại, không tạo tệp tiếp ở `src` vì chúng có thể rơi vào thư mục bên dưới trên hệ thống tệp cha.

`exec` trong lab nhằm làm rõ khác biệt với đường bind sắp đặt `noexec`. Nếu chính sách máy không cho phép hành vi này, giữ nguyên chính sách của máy, ghi nhận giới hạn và dừng phần thử thực thi.

### 10.6. Tạo dữ liệu và script vô hại

Chạy bằng tài khoản thường, không thêm sudo:

```bash
printf 'Du lieu phien ban 1\n' > "$src/note.txt"

cat > "$src/demo.sh" <<'EOF'
#!/bin/sh
printf 'Script lab: chi in mot dong.\n'
EOF

chmod 0755 -- "$src/demo.sh"
ls -l -- "$src/note.txt" "$src/demo.sh"
```

Dữ liệu đều nằm trên tmpfs mới, tên tệp thuộc phạm vi lab. Script không sửa hệ thống và không truy cập dữ liệu bên ngoài.

Nếu không tạo được tệp, xem lại mount và quyền sở hữu. Không dùng `chmod -R 777`, không đổi chủ toàn `/mnt` và không chuyển sang ghi bằng root để bỏ qua lỗi chưa hiểu.

### 10.7. Tạo bind rồi đặt cờ ở đích

Tạo đường truy cập thứ hai:

```bash
sudo mount --bind "$src" "$view"
findmnt --mountpoint "$view" -o TARGET,SOURCE,FSTYPE,OPTIONS
```

Lúc này bind đã tồn tại nhưng chính sách hạn chế cuối cùng chưa được coi là đạt. Thực hiện bước kế tiếp ngay trong môi trường lab không có bên dùng khác:

```bash
sudo mount -o remount,bind,ro,nosuid,nodev,noexec "$view"
```

Xác minh cả hai đường:

```bash
findmnt --mountpoint "$src" -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt --mountpoint "$view" -o TARGET,SOURCE,FSTYPE,OPTIONS
```

Nếu công cụ hỗ trợ:

```bash
findmnt --mountpoint "$view" \
  -o TARGET,SOURCE,FSTYPE,VFS-OPTIONS,FS-OPTIONS
```

Mục tiêu là nguồn còn đọc/ghi và có thể thực thi theo cấu hình lab, trong khi đích mang `ro,noexec,nosuid,nodev`. Nếu trạng thái khác, dừng phần thử và ghi đầu ra. Không tiếp tục chỉ vì câu lệnh đã trả prompt.

### 10.8. Đối chiếu cùng dữ liệu

```bash
cat -- "$src/note.txt"
cat -- "$view/note.txt"
stat -c '%d:%i %n' "$src/note.txt" "$view/note.txt"
```

Kết quả nội dung phải khớp. Với cấu trúc lab đơn giản, cặp thiết bị và inode của cùng tệp có thể được đối chiếu để giải thích rằng đây không phải hai bản sao độc lập.

Các dòng `findmnt` vẫn mô tả hai đường truy cập mount. Cùng dữ liệu không đồng nghĩa cùng mọi cờ tại mọi đường.

### 10.9. Thử ghi qua đích chỉ đọc

Vẫn bằng tài khoản thường:

```bash
touch -- "$view/should-not-exist.txt"
```

Kỳ vọng thao tác bị từ chối do đường bind chỉ đọc. Đọc thông báo cụ thể. Nếu tạo tệp thành công, chính sách chưa đạt yêu cầu; dừng và kiểm tra lại `findmnt`, đường dẫn và kết quả remount.

Không thử lại với `sudo` để làm cho phép thử “thành công”. Phép thử đang đánh giá trạng thái đọc/ghi của đường mount và hành vi của tài khoản lab.

Cũng không dùng tên một tệp quan trọng làm đích thử ghi. Tên ở ví dụ thuộc cây lab mới và chưa tồn tại.

### 10.10. Cập nhật qua nguồn

Nguồn vẫn được thiết kế cho phép ghi:

```bash
printf 'Du lieu phien ban 2\n' > "$src/note.txt"
cat -- "$view/note.txt"
```

Đích nhìn thấy nội dung mới dù không cho ghi qua chính đường đó. Đây là bằng chứng thực hành cho giới hạn của “bind chỉ đọc”: nó bảo vệ cách truy cập, không đóng băng toàn bộ dữ liệu khỏi các bên ghi khác.

Nếu bài toán yêu cầu người đọc luôn thấy một bản nội dung bất biến, phải dùng thiết kế phát hành hoặc lưu trữ đáp ứng điều đó. Không đổi cách diễn đạt để coi kết quả này là một snapshot.

### 10.11. Thử noexec bằng script tự viết

Kiểm tra bit thực thi và chạy qua đường nguồn:

```bash
ls -l -- "$src/demo.sh" "$view/demo.sh"
"$src/demo.sh"
```

Nếu nguồn đã được thiết kế đúng và không có chính sách khác chặn, script in một dòng. Nếu bị từ chối, ghi nhận nguyên nhân; không vội thay chính sách của máy.

Sau đó chạy trực tiếp qua đích:

```bash
"$view/demo.sh"
```

Kỳ vọng bị từ chối thực thi tại đường `noexec` dù bit `x` của cùng tệp vẫn có. Ghi lại thông báo; không cần sửa mode của tệp.

Cuối cùng, với chính script vô hại đó:

```bash
/bin/bash "$view/demo.sh"
```

Khi các điều kiện khác cho phép, Bash đọc script và in dòng thông báo. Chương trình đang được thực thi là Bash ở vị trí của nó; script được đọc như dữ liệu. Đây là phép thử giới hạn của `noexec`, không phải yêu cầu chạy mã không đáng tin.

Không dùng kết quả của một script để khẳng định tất cả ngôn ngữ, loader hoặc ứng dụng đều có hành vi giống hệt. Điều cần rút ra là `noexec` không thay thế chính sách xử lý nội dung.

### 10.12. Đánh giá nosuid và nodev trong lab

Trong bài này, chỉ xác minh hai cờ qua trạng thái mount và giải thích đúng ngữ nghĩa. Không tạo tệp thiết bị, không đổi chủ script sang root, không đặt setuid cho chương trình và không sửa file capabilities.

Sự hiện diện của cờ là bằng chứng cấu hình. Nếu môi trường có yêu cầu kiểm thử hành vi nâng đặc quyền hoặc thiết bị, cần một kế hoạch riêng do người phụ trách phê duyệt, với chương trình và đối tượng kiểm thử được thiết kế cho việc đó.

Không chép chương trình đặc quyền hệ thống vào lab để “xem có lên root không”. Điều này không cần thiết cho mục tiêu bài học và có thể làm sai lệch kết quả bởi những điều kiện ngoài mount.

### 10.13. Gỡ mount theo thứ tự

Đóng tệp và chuyển mọi terminal ra ngoài cây lab. Trong terminal đang dùng:

```bash
cd /
```

Xác nhận chính xác giá trị `lab_root`, `src` và `view` vẫn là cây vừa tạo. Nếu mất phiên và mất biến, đọc lại trạng thái thực tế; không đoán tên thư mục ngẫu nhiên.

Tháo đích bind trước:

```bash
sudo umount -- "$view"
findmnt --mountpoint "$view" -o TARGET,SOURCE,FSTYPE,OPTIONS
```

Đối chiếu `src` vẫn còn mount và dữ liệu lab vẫn truy cập được:

```bash
findmnt --mountpoint "$src" -o TARGET,SOURCE,FSTYPE,OPTIONS
cat -- "$src/note.txt"
```

Sau khi không cần dữ liệu lab nữa, tháo nguồn:

```bash
sudo umount -- "$src"
findmnt --mountpoint "$src" -o TARGET,SOURCE,FSTYPE,OPTIONS
```

Nếu bất kỳ lệnh tháo nào báo bận hoặc lỗi, dừng bước dọn thư mục. Giữ kết nối và điều tra các bên sử dụng. Không thay bằng lazy hoặc force để hoàn thành báo cáo.

### 10.14. Dọn thư mục rỗng sau khi đã tháo thành công

Chỉ khi cả hai mount đã được tháo bình thường, đường dẫn đã đối chiếu và không còn dữ liệu cần giữ:

```bash
sudo rmdir -- "$view"
sudo rmdir -- "$src"
sudo rmdir -- "$lab_root"
```

`rmdir` chỉ xóa thư mục rỗng, nên đây là cách dọn phù hợp phạm vi lab. Nếu báo không rỗng, dừng để xem lại; không chuyển sang `rm -rf`.

Việc nguồn tmpfs đã tháo không có nghĩa mọi tệp thấy trong thư mục bên dưới đều cần xóa. Nếu có dữ liệu phát sinh ngoài dự kiến, trước hết xác định chúng đã được tạo vào lúc nào và trên hệ thống tệp nào.

### 10.15. Bảng kết quả cần ghi

| Phép kiểm tra | Kỳ vọng | Ý nghĩa |
|---|---|---|
| Đọc `note.txt` qua hai đường | Nội dung giống nhau | Bind cung cấp cùng dữ liệu |
| Tạo tệp qua `view` | Bị từ chối | Cờ chỉ đọc có tác dụng ở đường đích |
| Sửa `note.txt` qua `source` | Thành công theo thiết kế lab | Đích chỉ đọc không làm nguồn bất biến |
| Chạy script qua `source` | Có thể chạy nếu chính sách máy cho phép | Đường nguồn có quyền/cờ phù hợp |
| Chạy trực tiếp script qua `view` | Bị từ chối | Bit thực thi chưa đủ khi mount có `noexec` |
| Đọc script bằng Bash | Có thể in một dòng | `noexec` không ngăn mọi cách xử lý nội dung |
| Gỡ bind | Nguồn vẫn còn | Unmount đích không xóa dữ liệu nguồn |
| Gỡ tmpfs cuối cùng | Kết thúc dữ liệu tạm của lab | Không dùng tmpfs này làm nơi lưu lâu dài |

## 11. Chẩn đoán theo triệu chứng

### 11.1. Lệnh mount báo không đủ quyền

Kiểm tra lần lượt:

1. Đang thao tác trên host, máy ảo hay container nào?
2. Lệnh được chạy bằng tài khoản và chính sách nào?
3. Có mục fstab cho phép đúng thao tác không, hay thao tác phải qua dịch vụ quản lý?
4. Nguồn và đích có đúng đối tượng được cấp quyền không?
5. Có chính sách bảo mật hoặc giới hạn môi trường khác từ chối không?

Không sửa mode của đích thành `0777` để giải quyết một lỗi đặc quyền mount. Quyền ghi thư mục không tương đương quyền thay đổi cấu trúc mount.

Nếu đang dựa vào mục fstab dành cho người dùng thường, ưu tiên gọi đúng điểm gắn đã được khai báo và xem tài liệu của cơ chế đó. Không thêm tùy ý nguồn khác để biến một quyền mount cố định thành quyền mount tổng quát.

### 11.2. Mount thành công nhưng người dùng không ghi được

Xem đúng nguồn và tùy chọn:

```bash
findmnt --target /duong/dan/can-ghi -o TARGET,SOURCE,FSTYPE,OPTIONS
ls -ld -- /duong/dan/can-ghi
id
```

Cần phân biệt:

- Mount đang chỉ đọc.
- Thư mục không cấp quyền ghi hoặc tìm kiếm cho tài khoản.
- ACL hoặc chính sách bảo mật khác hạn chế.
- Đường dẫn thực tế rơi vào một mount con khác.
- Dữ liệu được trình bày qua một loại hệ thống tệp có quy tắc quyền riêng.

Nếu trước mount đã `chown` thư mục trống làm điểm gắn, quyền ấy có thể không phải quyền của thư mục gốc hệ thống tệp sau khi mount. Phải đọc đối tượng đang được trình bày tại thời điểm hiện tại.

### 11.3. Tệp có x nhưng không chạy

Đầu tiên xác minh đang chạy đường nào:

```bash
ls -l -- /duong/dan/chuong-trinh
findmnt --target /duong/dan/chuong-trinh -o TARGET,SOURCE,FSTYPE,OPTIONS
```

Sau đó xem:

- Quyền thực thi của đúng tệp và quyền đi qua các thư mục.
- `noexec` trên mount chứa đường truy cập.
- Loại tệp, kiến trúc và trình thông dịch được chỉ định nếu là script.
- Sự tồn tại và quyền truy cập của thành phần cần thiết.
- Chính sách bảo mật và thông báo lỗi thực tế.

`Permission denied` không chỉ có một nguyên nhân. Lỗi không tìm thấy tệp cũng có thể cần xem trình thông dịch hoặc thành phần mà chương trình phụ thuộc, không chỉ kiểm tra tên chương trình chính.

Không remount toàn `/home` với `exec` chỉ vì một tệp trong đó không chạy. Xác định yêu cầu ứng dụng và phạm vi thay đổi trước.

### 11.4. nosuid có mặt nhưng chương trình vẫn chạy

Đây không phải bằng chứng cờ thất bại. `nosuid` không mang mục tiêu chặn mọi lần thực thi; nó hạn chế việc nhận đặc quyền qua các metadata thực thi liên quan.

Câu hỏi cần hỏi là chương trình chạy với thông tin xác thực và capability nào, nhận chúng từ đâu. Một chương trình đã được gọi bằng sudo, được dịch vụ đặc quyền hỗ trợ hoặc vốn không cần nâng quyền là các tình huống khác với việc dùng setuid trên chính mount đó.

Không thử bằng một chương trình chưa biết rõ hành vi rồi suy luận chỉ từ thông báo giao diện của nó.

### 11.5. nodev có mặt nhưng ứng dụng vẫn dùng được thiết bị

Xác định đường thiết bị thực tế mà ứng dụng mở. Nếu ứng dụng mở một node ở `/dev` thuộc mount khác, cờ `nodev` tại thư mục dữ liệu không tự chặn truy cập đó.

Cũng cần phân biệt tên tệp và kiểu tệp. Một chương trình báo “device” trong nội dung log chưa chứng minh nó đã mở một tệp thiết bị tại vùng đang kiểm tra.

Muốn giới hạn thiết bị cho ứng dụng, phải thiết kế quyền và chính sách thiết bị của tiến trình hoặc môi trường. Không mở rộng kết luận của `nodev` ra toàn host.

### 11.6. Thay cờ ở đích nhưng ứng dụng không đổi hành vi

Các hướng cần đối chiếu:

- Ứng dụng có thật sự dùng đường bind đích hay dùng đường nguồn?
- Có mount con hoặc đường khác tới cùng dữ liệu không?
- Lệnh remount có thành công và cờ thực tế đúng không?
- Ứng dụng và terminal kiểm tra có cùng namespace không?
- Ứng dụng có giữ tài nguyên mở trước khi thay đổi và cần một quy trình chuyển trạng thái riêng không?
- Chính sách cần đạt là hạn chế lần truy cập mới hay phải làm cho dữ liệu bất biến?

Không coi remount là cách thu hồi mọi tài nguyên đang có và dừng mọi hoạt động của tiến trình. Nếu cần chuyển ứng dụng sang chính sách khác, lên kế hoạch dừng hoặc tái khởi tạo môi trường theo cơ chế quản lý ứng dụng.

### 11.7. Unmount báo bận

Tìm các terminal đang đứng trong cây, tệp mở, ứng dụng, mount con và môi trường khác đang sử dụng. Đóng hoặc dừng theo cách bình thường trước khi thử lại.

Unmount lazy có thể tách mount khỏi cây trước khi các tham chiếu được giải phóng, nên không dùng nó làm bằng chứng rằng nguồn hoặc thiết bị bên dưới đã hết người dùng. [Tài liệu umount](https://man7.org/linux/man-pages/man8/umount.8.html)

Không xóa cây thư mục để chữa lỗi bận. Không unmount hàng loạt mọi mount trên máy để gỡ một đích lab.

## 12. Tình huống tự phân tích

Hãy trả lời từng tình huống trước khi xem phần tự đối chiếu. Các tình huống độc lập, không cộng dồn cấu hình của tình huống trước sang tình huống sau.

### Tình huống A — Có quyền ghi đích nhưng mount bị từ chối

Lan sở hữu `/home/lan/view` và tạo tệp trong đó được. Lệnh bind mount tới thư mục này bị từ chối vì không đủ quyền. Lan định đặt mode `0777` cho toàn bộ thư mục cha.

**Câu hỏi:** Vì sao cách sửa đó chưa giải quyết đúng lớp? Cần kiểm tra quyền hoặc cơ chế nào?

### Tình huống B — noexec nhưng Bash vẫn đọc script

Một thư mục có `rw,noexec,nosuid,nodev`. Script tự viết có bit thực thi. Gọi trực tiếp thất bại, còn gọi bằng Bash ở hệ thống in được một dòng.

**Câu hỏi:** Hai kết quả có mâu thuẫn không? Điều gì vẫn chưa được bảo đảm về mã không đáng tin?

### Tình huống C — Bind chỉ đọc vẫn thấy nội dung thay đổi

Thư mục nguồn được bind sang đích `ro` cho ứng dụng xem báo cáo. Một tiến trình được phép cập nhật báo cáo tại nguồn; ứng dụng ở đích thấy nội dung mới.

**Câu hỏi:** Cờ `ro` ở đích có thất bại không? Nếu muốn bản báo cáo không đổi, yêu cầu thiết kế phải bổ sung gì?

### Tình huống D — Đổi quyền qua đích

Quản trị viên muốn người đọc truy cập dễ hơn nên chạy `chmod` trên tệp qua đường bind đích đang cho ghi. Sau đó chủ dữ liệu nguồn thấy mode tệp cũng đổi.

**Câu hỏi:** Vì sao điều này xảy ra? Bind có tạo một bộ metadata quyền độc lập không?

### Tình huống E — rbind và mount con

Một cây chứa ba mount con được rbind sang môi trường khác. Quản trị viên kiểm tra đích gốc thấy `noexec` rồi kết luận mọi mount con đều không cho chạy chương trình.

**Câu hỏi:** Còn thiếu bằng chứng nào? Cần phân biệt cờ ở mount cha với thao tác đệ quy ra sao?

### Tình huống F — users và dữ liệu riêng

Một mục fstab dùng `users`. Minh cho rằng chỉ người mount mới có thể unmount và mọi tệp bên trong tự chuyển chủ sang Minh.

**Câu hỏi:** Hai kết luận sai ở đâu? Những quyền nào vẫn cần được kiểm tra riêng?

### Tình huống G — Bind đã tạo, remount thất bại

Lệnh tạo bind thành công. Lệnh remount để thêm `ro,noexec,nosuid,nodev` thất bại, nhưng quy trình triển khai vẫn khởi động ứng dụng đọc dữ liệu qua đích.

**Câu hỏi:** Vì sao chưa thể xem triển khai đạt? Cần xử lý trạng thái từng phần như thế nào?

### Tình huống H — Đường dẫn của dịch vụ khác terminal

Terminal quản trị cho thấy thư mục dữ liệu chỉ đọc. Dịch vụ tiếp tục ghi được ở một đường dẫn có cùng chuỗi tên trong log.

**Câu hỏi:** Vì sao chỉ so chuỗi đường dẫn chưa đủ? Những thông tin môi trường nào cần đối chiếu?

## 13. Tự đối chiếu

### Tình huống A

Quyền ghi thư mục thuộc quyền dữ liệu, còn tạo bind mount là thao tác quản trị mount. Đổi mode rộng hơn không tự cấp đặc quyền cần thiết và còn làm giảm kiểm soát đối với đường dẫn.

Cần xác định cách được phép: thao tác sudo trong phạm vi quản trị, mục fstab được chuẩn bị đúng hoặc cơ chế dịch vụ tương ứng. Không biến thư mục cha thành vùng ai cũng sửa được chỉ để thử sửa lỗi.

### Tình huống B

Không mâu thuẫn. Lần gọi trực tiếp chịu kiểm tra thực thi qua mount chứa script; lần gọi Bash thực thi trình thông dịch ở nơi khác rồi đọc script như dữ liệu.

Cờ chưa bảo đảm nội dung không thể được xử lý bằng trình thông dịch, chưa cấm sao chép sang nơi khác và chưa tạo một sandbox. Cần quản lý quyền, ứng dụng và môi trường xử lý nội dung theo yêu cầu.

### Tình huống C

Không phải thất bại. Đích chỉ đọc hạn chế ghi qua đích đó; tiến trình ghi qua nguồn vẫn tác động tới cùng dữ liệu.

Yêu cầu nội dung không đổi cần cơ chế phát hành một bộ dữ liệu cố định hoặc công nghệ lưu trữ có ngữ nghĩa thích hợp, cùng kiểm soát các bên có thể ghi. Bind chỉ đọc không tự tạo phiên bản hay snapshot.

### Tình huống D

Hai đường cung cấp cùng tệp trong bind thông thường. Sửa metadata qua một đường thay đổi dữ liệu/metadata được dùng chung, không tạo riêng quyền cho bản hiển thị.

Nếu mục tiêu chỉ là hạn chế một đường truy cập, xem cờ mount và phạm vi người dùng; nếu cần metadata độc lập, xác định lại mô hình dữ liệu.

### Tình huống E

Phải xem từng mount trong cây liên quan hoặc kiểm chứng cơ chế thay đổi đệ quy được hỗ trợ. Một cờ ở gốc chưa chứng minh các mount con có cùng cờ.

Đồng thời cần đánh giá liệu rbind có cung cấp dữ liệu ngoài phạm vi hay không. Đệ quy nội dung mount và propagation là những câu hỏi khác nhau, không được suy từ một từ “recursive” rằng mọi chính sách đã đồng nhất.

### Tình huống F

`users` cho phép các người dùng thường thao tác mount/unmount theo cơ chế đó, kể cả khi người thường khác đã mount. Nó không có cùng giới hạn ghi nhận người mount như `user`.

Cả `users` lẫn `user` không tự đổi chủ mọi tệp. Vẫn xem loại hệ thống tệp, quyền sở hữu, nhóm, mode, ACL và chính sách truy cập của dữ liệu.

### Tình huống G

Trạng thái hiện tại là bind tồn tại nhưng chính sách cuối chưa được thiết lập thành công. Không khởi động bên tiêu thụ với giả định nó đã được bảo vệ.

Dừng chuyển bước, thu thập thông báo và trạng thái thực tế. Nếu chưa có bên dùng và thuộc phạm vi thay đổi, có thể gỡ đúng bind đã tạo theo kế hoạch khôi phục, hoặc sửa nguyên nhân rồi xác minh đầy đủ trước khi tiếp tục. Không báo thành công chỉ vì bước đầu đã xong.

### Tình huống H

Hai tiến trình có thể có namespace, root directory, mount con hoặc đường truy cập khác nhau. Log chỉ ghi chuỗi tên chưa mô tả mount thực tế mà tiến trình đã dùng.

Cần đối chiếu môi trường của dịch vụ, cấu hình hiệu lực, mountinfo hoặc đầu ra quan sát trong namespace phù hợp và thông tin tài khoản/quyền của tiến trình. Không tắt cơ chế bảo vệ của dịch vụ để làm cho kết quả giống terminal.

## 14. Tiêu chí hoàn thành một thay đổi mount

Một thay đổi được coi là có thể bàn giao khi trả lời được các mục sau:

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Mục đích | Đang cấp quyền mount, cung cấp đường truy cập hay hạn chế hành vi nào? |
| Danh tính nguồn | Nguồn đã sẵn sàng và đúng dữ liệu chưa? |
| Đích | Đúng vị trí, không che dữ liệu ngoài dự kiến, được kiểm soát bởi ai? |
| Phạm vi | Mount nào, mount con nào và namespace nào chịu tác động? |
| Chính sách | Cờ thực tế có đúng tập được yêu cầu không? |
| Quyền dữ liệu | Tài khoản ứng dụng có đúng quyền đọc/ghi và tìm kiếm không? |
| Giới hạn | Ứng dụng còn đường khác hoặc quyền khác tới cùng dữ liệu không? |
| Hành vi | Phép thử vô hại bằng đúng tài khoản cho kết quả gì? |
| Duy trì | Cấu hình sau khởi động và trạng thái đang chạy có được quản lý nhất quán không? |
| Khôi phục | Có thể gỡ đúng mount đã tạo mà không xóa dữ liệu hoặc ảnh hưởng ngoài phạm vi không? |

Không phải mọi dòng đều cần một bộ công cụ riêng. Điều quan trọng là phân biệt đúng lớp quyết định và giữ được bằng chứng cho trạng thái mong muốn.

Trong quản trị Linux, `noexec`, `nosuid` và `nodev` là những hạn chế cụ thể trên đường truy cập mount. Bind giúp trình bày cùng dữ liệu theo bố cục hoặc chính sách khác, nhưng không tạo bản sao, không tự đổi quyền dữ liệu và không tự cô lập ứng dụng. Quy trình tốt luôn đi từ yêu cầu cụ thể, quan sát trạng thái, thay đổi đúng phạm vi rồi xác minh bằng cả cấu hình và hành vi phù hợp.
