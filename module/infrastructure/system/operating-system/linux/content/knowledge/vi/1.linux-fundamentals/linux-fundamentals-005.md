# Mô hình đa người dùng, đa nhiệm và tài nguyên dùng chung

Một máy Ubuntu có thể phục vụ đồng thời người đang mở terminal, quản trị viên kết nối SSH và các dịch vụ chạy nền. Mỗi bên có danh tính và quyền truy cập riêng, nhưng cùng sử dụng CPU, RAM, ổ đĩa và mạng. Vì vậy, một tác vụ của người này có thể làm chậm công việc của người khác dù họ không có quyền đọc tệp của nhau.

Bài học thuộc phần Tổng quan Linux của module OPERATING_SYSTEM_LINUX, lấy Ubuntu làm môi trường quan sát. Hiểu mô hình này giúp người quản trị giải thích được ai đang làm gì, tài nguyên nào đang bị tranh chấp và nên kiểm tra gì trước khi thay đổi hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tài khoản, phiên đăng nhập, tiến trình và luồng thực thi.
- Giải thích tính đa nhiệm và sự khác nhau giữa đồng thời với song song.
- Nhận diện tài nguyên dùng chung và giới hạn của việc phân tách bằng tài khoản.
- Quan sát người dùng, tiến trình và tài nguyên bằng các lệnh cơ bản trên Ubuntu.
- Đọc một số dấu hiệu tải hệ thống mà không kết luận vội nguyên nhân.

## 1. Đa người dùng: nhiều danh tính trên cùng hệ thống

### Tài khoản không đồng nghĩa với một người đang ngồi trước máy

Linux gắn hoạt động của tiến trình và quyền sở hữu tệp với các định danh người dùng, nhóm. Tên như `an` hoặc `www-data` giúp con người nhận biết; hệ thống sử dụng các số định danh như UID và GID.

Một tài khoản có thể đại diện cho:

- Một người dùng có nhu cầu đăng nhập và làm việc tương tác.
- Một dịch vụ như máy chủ web, chạy bằng tài khoản chuyên dụng.
- Một chức năng quản trị hệ thống.

Một người có thể mở nhiều phiên, còn dịch vụ có thể chạy mà không có người đăng nhập. Do đó, không thể lấy số tài khoản, số phiên đăng nhập và số tiến trình làm ba đại lượng tương đương.

### UID, GID và quyền của tiến trình

Một tiến trình có thông tin danh tính, gồm UID thực, UID hiệu lực, nhóm chính và các nhóm bổ sung. UID hiệu lực thường quyết định quyền mà chương trình đang thực thi có thể sử dụng; ở mức chi tiết, Linux còn có các định danh phục vụ kiểm tra quyền hệ thống tệp. Khi chạy chương trình qua cơ chế thay đổi quyền, danh tính hiệu lực có thể khác danh tính ban đầu. [Tài liệu credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html).

Vì vậy, câu hỏi “tôi đăng nhập bằng ai?” và “tiến trình này đang có quyền của ai?” có liên quan nhưng không luôn có cùng câu trả lời.

Trong hệ thống thông thường, UID 0 gắn với `root`, tài khoản có đặc quyền rất rộng. Cơ chế capabilities và các ràng buộc bảo mật khác làm mô hình quyền chi tiết hơn một phép chia đơn giản giữa root và người dùng thường. Trong công việc hằng ngày, nên chạy tác vụ bằng đúng tài khoản cần thiết và chỉ nâng quyền cho thao tác quản trị cụ thể.

### Nhóm giúp chia sẻ quyền có tổ chức

Một thư mục dự án có thể thuộc nhóm `developers`; những người trong nhóm được cấp quyền phù hợp để cộng tác. Điều này khác với việc cho tất cả người dùng quyền ghi.

Thông tin nhóm của phiên đang chạy không nhất thiết tự cập nhật ngay sau khi quản trị viên sửa danh sách thành viên. Khi kiểm tra quyền của một tiến trình đang hoạt động, cần xem danh tính của chính tiến trình hoặc phiên đó, thay vì chỉ nhìn cấu hình tài khoản hiện tại.

## 2. Phiên đăng nhập và dịch vụ nền

Một phiên đăng nhập cung cấp môi trường làm việc cho người dùng, ví dụ phiên đồ họa hoặc một phiên SSH. Cùng tài khoản `an` có thể đồng thời có hai terminal và một kết nối SSH. Mỗi phiên có thể tạo nhiều tiến trình.

Trong khi đó, dịch vụ nền thường được trình quản lý dịch vụ khởi động và giám sát. Máy chủ web không cần chờ quản trị viên mở terminal rồi đứng đó giữ phiên đăng nhập.

```text
Tài khoản an ── phiên terminal ── shell ── trình soạn thảo
           └─ phiên SSH      ── shell ── lệnh sao chép

Tài khoản dịch vụ ── dịch vụ web ── các tiến trình/luồng xử lý

                   ↓ cùng sử dụng ↓
              Nhân Linux và tài nguyên máy
```

`who` cho biết những phiên đăng nhập được cơ chế ghi nhận phiên báo cáo. Nó không liệt kê toàn bộ tài khoản hoặc toàn bộ tiến trình. Một kết quả rỗng, đặc biệt trong container hoặc môi trường không ghi thông tin phiên theo cách đó, không chứng minh rằng hệ thống không có tác vụ nào đang chạy. [Hướng dẫn who(1)](https://man7.org/linux/man-pages/man1/who.1.html).

Việc đóng một terminal cũng không đồng nghĩa mọi tiến trình của tài khoản đều dừng. Kết quả phụ thuộc vào quan hệ phiên, tín hiệu, cách khởi chạy và trình quản lý tác vụ. Không dùng “đã đăng xuất” làm bằng chứng rằng dịch vụ đã ngừng.

## 3. Đa nhiệm: nhiều công việc cùng tiến triển

### Chương trình, tiến trình và luồng

**Chương trình** là mã và dữ liệu được lưu để thực thi. **Tiến trình** là một lần thực thi với trạng thái hoạt động, tài nguyên và định danh PID. Chạy hai lần cùng một trình soạn thảo có thể tạo ra hai tiến trình độc lập.

Một tiến trình có thể có nhiều **luồng**. Các luồng trong cùng tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên, nhưng có luồng điều khiển riêng. Ở mức lập lịch CPU trên Linux, đơn vị được lập lịch là luồng thực thi. [Tổng quan lập lịch sched(7)](https://man7.org/linux/man-pages/man7/sched.7.html).

PID giúp nhận diện tiến trình trong ngữ cảnh quan sát. PID có thể được tái sử dụng sau khi tiến trình cũ kết thúc, vì vậy một PID ghi từ nhiều giờ trước không đủ để quyết định gửi tín hiệu cho tác vụ hiện tại mang cùng số đó. Khi cần thao tác, phải kiểm tra lại chủ sở hữu, thời điểm và lệnh liên quan.

### Đồng thời và song song

Trên một CPU logic, nhiều luồng có thể luân phiên được thực thi. Bộ lập lịch chọn luồng sẵn sàng; khi một tác vụ chờ I/O, tác vụ khác có thể sử dụng CPU. Cách chia sẻ này tạo ra khả năng nhiều công việc cùng tiến triển theo thời gian.

Với nhiều CPU logic, một số luồng còn có thể thực thi song song. Tuy vậy, số tiến trình đang tồn tại thường lớn hơn số CPU logic vì nhiều tiến trình đang ngủ, chờ mạng, chờ ổ đĩa hoặc chờ một sự kiện.

Ví dụ minh họa trên một CPU logic:

```text
Thời gian →
CPU:  [tác vụ A] [tác vụ B] [tác vụ A] [tác vụ C]
A:     chạy      chờ lượt    chạy      chờ I/O
B:     chờ       chạy        chờ mạng  chờ mạng
```

Đây là sơ đồ khái niệm, không mô tả một thuật toán hay độ dài lát thời gian cố định cho mọi nhân Linux.

### Không phải mọi tiến trình đều cần CPU ngay

Khi quan sát bằng `ps`, các trạng thái thường gặp gồm:

| Ký hiệu chính | Cách hiểu ban đầu |
| --- | --- |
| `R` | Đang chạy hoặc sẵn sàng chạy |
| `S` | Đang ngủ, chờ một sự kiện có thể ngắt |
| `D` | Đang chờ trong trạng thái ngủ không thể ngắt, thường liên quan I/O |
| `T` | Đang bị dừng |
| `Z` | Đã kết thúc nhưng chưa được tiến trình cha thu nhận trạng thái kết thúc |

Cột trạng thái có thể có ký tự bổ sung. Một tiến trình `S` không mặc nhiên bị lỗi; máy chủ chờ yêu cầu mới thường dành nhiều thời gian ở trạng thái ngủ. Tiến trình `Z` cũng không còn thực thi để chiếm CPU như một tác vụ đang chạy. Xem [bảng trạng thái trong ps(1)](https://man7.org/linux/man-pages/man1/ps.1.html).

## 4. Những tài nguyên nào được dùng chung?

| Tài nguyên | Cách chia sẻ và biểu hiện tranh chấp | Quan sát ban đầu |
| --- | --- | --- |
| CPU | Các luồng chờ đến lượt; tính toán nặng có thể làm tăng độ trễ của tác vụ khác | `top`, `ps`, `uptime` |
| RAM | Tiến trình, nhân và bộ đệm cùng sử dụng bộ nhớ vật lý | `free -h` |
| Dung lượng hệ thống tệp | Tệp của nhiều tài khoản có thể nằm trên cùng một phân vùng | `df -h`, `df -i` |
| Băng thông và I/O lưu trữ | Sao lưu, cơ sở dữ liệu và ứng dụng có thể tranh chấp thiết bị | Trạng thái chờ và số liệu I/O chuyên biệt khi cần |
| Mạng | Các tác vụ dùng chung liên kết mạng và các giới hạn kết nối | Công cụ quan sát socket, giao diện và ứng dụng |
| Các giới hạn hệ thống | Số tệp mở hoặc số tác vụ có thể bị giới hạn | `ulimit -a`, cấu hình dịch vụ và cgroup |

### Tách quyền truy cập chưa phải tách tài nguyên

Hai người dùng không có quyền đọc tệp riêng của nhau vẫn có thể ghi vào cùng hệ thống tệp. Nếu một bên làm đầy phân vùng chứa `/var`, dịch vụ của bên khác có thể không ghi thêm được log hoặc dữ liệu.

Tương tự, tài khoản dịch vụ ít quyền vẫn có thể gây áp lực RAM nếu không có giới hạn tài nguyên phù hợp. Phân quyền trả lời “được phép truy cập gì”; quản lý tài nguyên còn phải trả lời “được dùng bao nhiêu và ảnh hưởng đến ai”.

### Không gian địa chỉ riêng không tạo ra lượng RAM vô hạn

Các tiến trình thông thường có không gian địa chỉ riêng, giúp phân tách bộ nhớ của chương trình. Nhưng chúng vẫn tranh chấp lượng RAM vật lý hữu hạn. Linux còn chủ động sử dụng bộ nhớ làm cache để tăng hiệu năng.

Vì thế, cột `free` thấp chưa đủ để kết luận máy thiếu RAM. Cột `available` của `free` ước lượng lượng bộ nhớ có thể phục vụ ứng dụng mới mà không cần swap, có xét đến phần bộ nhớ có thể thu hồi. Cần xem thêm diễn biến theo thời gian và triệu chứng thực tế. [Hướng dẫn free(1)](https://man7.org/linux/man-pages/man1/free.1.html).

### Dữ liệu chia sẻ cần cả quyền và cơ chế phối hợp

Quyền ghi cho phép một tiến trình thay đổi dữ liệu; nó không tự bảo đảm hai chương trình cập nhật cùng lúc sẽ giữ dữ liệu đúng. Ứng dụng có thể cần khóa, giao dịch hoặc cơ chế đồng bộ riêng.

Ví dụ, hai người cùng sửa một tệp cấu hình bằng hai trình soạn thảo có thể ghi đè thay đổi của nhau. Cấp quyền đúng là điều kiện cần; thống nhất cách thay đổi và công cụ phối hợp vẫn là trách nhiệm vận hành.

## 5. Các cơ chế giúp kiểm soát việc chia sẻ

### Quyền tệp và tài khoản dịch vụ

Tệp có UID chủ sở hữu, GID nhóm và các bit quyền cơ bản cho chủ sở hữu, nhóm, người khác. ACL và các cơ chế bảo mật khác có thể bổ sung điều kiện. [Tài liệu inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html).

Tài khoản chuyên dụng giúp giới hạn phạm vi dữ liệu và thao tác mà dịch vụ cần. Không nên dùng chung tài khoản root cho mọi tác vụ vì khó kiểm soát quyền và khó quy trách nhiệm khi điều tra sự cố.

### Ưu tiên CPU và giới hạn tài nguyên

Giá trị nice ảnh hưởng đến ưu tiên tương đối của tác vụ dùng chính sách lập lịch thông thường. Nó không phải cam kết dành riêng một tỷ lệ CPU và không giải quyết được mọi vấn đề RAM hoặc I/O.

Các giới hạn tài nguyên theo tiến trình và cơ chế **cgroup** có vai trò khác. Cgroup tổ chức các tiến trình thành nhóm để kiểm soát việc sử dụng tài nguyên theo nhóm, chẳng hạn CPU, bộ nhớ và số tác vụ. Nó phù hợp với nhu cầu giới hạn cả dịch vụ gồm nhiều tiến trình thay vì chỉ một PID. [Tài liệu cgroup v2 của nhân Linux](https://docs.kernel.org/admin-guide/cgroup-v2.html).

Trên Ubuntu dùng systemd, cấu hình tài nguyên có thể gắn với service, scope hoặc slice. Các thiết lập như `CPUQuota=`, `MemoryMax=` và `TasksMax=` phục vụ những loại giới hạn khác nhau; cần kiểm tra phiên bản và cấu hình thực tế trước khi áp dụng. [Tài liệu systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html).

Trong bài này, chỉ quan sát mô hình. Không cần sửa giới hạn, đổi ưu tiên hoặc tạo tài khoản mới để hiểu nguyên lý.

## 6. Thực hành quan sát trên Ubuntu

### Chuẩn bị

Dùng Bash trong một terminal trên Ubuntu. Những bước quan sát không cần `sudo`. Bước minh họa tác vụ nền chỉ tạo một lệnh `sleep` tồn tại tối đa 45 giây, không tạo dữ liệu và không sinh tải CPU đáng kể.

Trong máy ảo hoặc container, kết quả có thể phản ánh phạm vi tài nguyên được cấp và khả năng quan sát của môi trường đó. Không so sánh một cách máy móc với tài nguyên vật lý của máy chủ bên ngoài.

### Bước 1: xác định mình và phiên đang được ghi nhận

```bash
id
who
w
```

`id` cho biết danh tính và nhóm của tiến trình gọi lệnh. `who` và `w` cung cấp góc nhìn về phiên đăng nhập được ghi nhận; `w` có thêm thông tin hoạt động và tải hệ thống.

Ghi lại:

- Tên tài khoản và UID của bạn.
- Một nhóm bạn đang thuộc về.
- Có bao nhiêu dòng phiên được liệt kê và có tài khoản nào lặp lại không.

Không dùng kết quả này để suy ra tổng số tài khoản đã cấu hình trên máy.

### Bước 2: nhìn tiến trình của chính shell

```bash
ps -p "$$" -o pid,ppid,ruid,euid,stat,comm
```

Trong Bash tương tác ở đây, `$$` là PID của shell. Quan sát PID, PID cha, UID thực và UID hiệu lực. Giá trị hai UID thường giống nhau trong phiên thông thường; bài không yêu cầu làm chúng khác nhau.

Xem các tiến trình toàn hệ thống mà phiên của bạn có quyền quan sát:

```bash
ps -eo user,pid,ppid,stat,pcpu,pmem,comm --sort=-pcpu | head -n 11
```

Lệnh giữ dòng tiêu đề cùng tối đa mười dòng tiến trình phía trên. Các giới hạn bảo mật có thể làm thông tin không đầy đủ. `ps` là ảnh chụp tại thời điểm chạy; `%CPU` của nó phản ánh cách tính của công cụ trên thời gian hoạt động, không nhất thiết giống mẫu đo tức thời của công cụ khác.

### Bước 3: tạo một tác vụ nền có thời hạn

```bash
sleep 45 &
demo_pid=$!
printf 'PID tac vu nen: %s\n' "$demo_pid"
jobs -l
ps -p "$demo_pid" -o user,pid,ppid,stat,comm
```

Dấu `&` yêu cầu shell chạy công việc ở nền. `$!` lấy PID của tác vụ nền vừa khởi chạy trong ví dụ đơn giản này. Trong khi `sleep` chờ, shell vẫn nhận lệnh tiếp theo: đó là quan sát trực tiếp rằng hai công việc có thể cùng tồn tại và cùng tiến triển mà không cần cả hai luôn chiếm CPU.

`jobs` chỉ phản ánh các công việc mà shell hiện tại quản lý, không phải danh mục tiến trình của cả máy. Sau đó đợi tác vụ kết thúc:

```bash
wait "$demo_pid"
jobs -l
```

Nếu thao tác chậm hơn 45 giây, tiến trình có thể đã kết thúc trước lúc chạy `ps`; khi ấy không thấy dòng tương ứng là kết quả bình thường. Không cần chạy lại liên tục hoặc thay bằng vòng lặp tạo tải.

### Bước 4: quan sát tài nguyên dùng chung

```bash
nproc
uptime
free -h
df -h /
df -i /
```

Đọc kết quả theo từng câu hỏi:

| Lệnh | Câu hỏi trả lời |
| --- | --- |
| `nproc` | Môi trường báo có bao nhiêu đơn vị xử lý khả dụng cho tiến trình hiện tại? |
| `uptime` | Máy đã hoạt động bao lâu và load average trong 1, 5, 15 phút là bao nhiêu? |
| `free -h` | Bộ nhớ vật lý và swap đang được sử dụng, còn khả dụng ra sao? |
| `df -h /` | Hệ thống tệp chứa `/` còn dung lượng bao nhiêu? |
| `df -i /` | Hệ thống tệp đó còn inode ra sao, nếu loại hệ thống tệp cung cấp số liệu này? |

Một máy có thể còn dung lượng nhưng thiếu inode, hoặc thiếu dung lượng ở một phân vùng khác với `/`. Vì vậy, khi chẩn đoán đường dẫn cụ thể, cần kiểm tra đúng hệ thống tệp chứa đường dẫn đó.

### Bước 5: đọc load average đúng phạm vi

Trên Linux, load average tính cả các tác vụ có thể chạy và các tác vụ đang chờ không thể ngắt, thường gặp khi chờ I/O. Nó không phải phần trăm CPU. Ba số lần lượt là trung bình 1, 5 và 15 phút. [Hướng dẫn uptime(1) trên Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/uptime.1.html).

Nếu load lớn hơn số CPU logic, cần kiểm tra thêm tác vụ có thể chạy và tác vụ đang chờ; chưa đủ để nói CPU đã sử dụng 100%. Cũng không lấy một giá trị load thấp để bảo đảm mọi dịch vụ có độ trễ tốt.

Có thể mở `top` để quan sát thay đổi trong một khoảng ngắn và nhấn `q` để thoát. Kết hợp số liệu tổng quan với triệu chứng của ứng dụng, thay vì chọn một con số duy nhất làm kết luận.

## 7. Tình huống tự luyện

### Đề bài

Một máy Ubuntu dùng chung cho nhóm phát triển có các quan sát trong cùng khoảng điều tra:

| Quan sát | Dữ kiện minh họa |
| --- | --- |
| CPU khả dụng do `nproc` báo | 4 |
| Load average | 6.2, 5.8, 4.1 |
| RAM khả dụng | Khoảng 3.5 GiB |
| Hệ thống tệp chứa `/` | Dùng 98%, còn khoảng 1 GiB |
| Ảnh chụp tiến trình | Có nhiều tiến trình trạng thái `D` |
| Triệu chứng | Lệnh lưu tệp và ghi log chậm |

Các dữ kiện chỉ phục vụ tình huống độc lập này, không phải kết quả bắt buộc của bài thực hành.

Hãy trả lời:

1. Vì sao “load 6.2 nghĩa là CPU dùng 620%” là cách đọc sai?
2. Tài nguyên nào cần được điều tra thêm từ các triệu chứng trên?
3. Có đủ dữ liệu để kết luận thiếu RAM không?
4. Tài khoản của hai người dùng khác nhau có ngăn họ làm đầy cùng phân vùng không?
5. Ba thông tin nào bạn sẽ ghi lại trước khi đề xuất dừng một tác vụ?

### Gợi ý tự đối chiếu

1. Load là số liệu về các tác vụ chạy được hoặc chờ không thể ngắt, không phải một tỷ lệ CPU. Số CPU cung cấp ngữ cảnh nhưng không biến load thành phần trăm sử dụng CPU.
2. Nhiều trạng thái `D`, thao tác lưu chậm và phân vùng gần đầy khiến lưu trữ/I/O trở thành hướng điều tra đáng chú ý. Tuy vậy, đây vẫn là giả thuyết; cần thêm số liệu I/O, lỗi thiết bị và hoạt động ứng dụng để xác nhận.
3. Chỉ riêng các dữ kiện trên chưa chứng minh thiếu RAM. Cần xem diễn biến bộ nhớ, swap và lỗi liên quan nếu có.
4. Không. Phân quyền tài khoản không tự tạo hạn ngạch dung lượng; các tệp vẫn có thể nằm chung một hệ thống tệp.
5. Có thể ghi thời điểm quan sát, PID kèm tên lệnh/chủ sở hữu, vai trò dịch vụ và mức tài nguyên. Trước thao tác thật, xác minh lại tiến trình và tác động đến người đang sử dụng.

## 8. Thói quen khi quản trị máy dùng chung

Trước một thay đổi, xác định tài khoản thực hiện, phạm vi ảnh hưởng và tài nguyên liên quan. Khi máy chậm, xem cùng lúc phiên, tiến trình và tài nguyên để tránh nhầm giữa thiếu quyền, chờ I/O và thiếu CPU.

Không tùy tiện dừng tiến trình chỉ vì thấy nó dùng tài nguyên nhiều: đó có thể là tác vụ quan trọng đang hoạt động đúng kế hoạch. Sau khi xác nhận nguyên nhân, lựa chọn có thể là điều chỉnh lịch chạy, sửa ứng dụng, phân bổ hoặc giới hạn tài nguyên, hay bổ sung năng lực hệ thống. Mô hình đa người dùng và đa nhiệm giúp thực hiện những quyết định đó trên bằng chứng cụ thể.