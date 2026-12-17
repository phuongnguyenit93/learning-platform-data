# Sử dụng strace để quan sát system call khi chương trình bị treo

## Mục tiêu

Sau bài học, bạn có thể:

- Thu một phiên trace ngắn trên Ubuntu mà không khởi động lại chương trình đang gặp sự cố.
- Đọc tên system call, file descriptor, giá trị trả về và thời gian chờ.
- Phân biệt chờ dữ liệu hợp lệ với dấu hiệu cần điều tra tiếp.
- Chuyển một quan sát thành giả thuyết có thể kiểm chứng, thay vì kết luận từ dòng cuối của log.

Bài thực hành dùng tiến trình do chính bạn tạo. Với máy chủ thực tế, chỉ quan sát tiến trình thuộc phạm vi quản trị đã được cho phép.

## 1. strace cho biết chương trình đang chờ điều gì?

Một chương trình có thể trông như bị treo vì đang chờ đầu vào, phản hồi từ dịch vụ khác, khóa đồng bộ hoặc tiến trình con. Nó cũng có thể đang tính toán lâu trong user space.

`strace` quan sát ranh giới giữa tiến trình và nhân Linux, gồm system call và signal. Công cụ hoạt động dựa trên `ptrace`, không yêu cầu biên dịch lại ứng dụng. Nó không tự giải thích logic nghiệp vụ hoặc chỉ ra dòng mã nguồn gây lỗi. Xem [giới thiệu của dự án strace](https://strace.io/).

Quy trình suy luận nên là:

```text
Triệu chứng
    ↓
Đúng PID và các thread liên quan
    ↓
System call nào? Đối tượng nào? Chờ bao lâu?
    ↓
Điều kiện nào có thể làm nó tiếp tục?
    ↓
Đối chiếu với log, cấu hình và tiến trình đối tác
```

Ví dụ, quan sát một lệnh đọc từ FIFO đang chờ chỉ giúp xác định điểm chờ. Muốn biết đó có phải lỗi hay không, cần biết phía ghi có đáng lẽ phải hoạt động tại thời điểm ấy hay không.

## 2. Chuẩn bị và giới hạn an toàn

### 2.1. Công cụ trên Ubuntu

Kiểm tra trước:

```bash
command -v strace
strace -V
```

Nếu chưa có, cài gói từ kho APT đã cấu hình, khi bạn có quyền cài phần mềm:

```bash
sudo apt update
sudo apt install strace
```

Các ví dụ dùng Bash và những tùy chọn thông dụng trên Ubuntu 24.04 LTS. Với bản phân phối hoặc phiên bản khác, kiểm tra `man strace` tại máy; tên system call và cách trình bày có thể khác theo kiến trúc, nhân và phiên bản công cụ.

### 2.2. Trace vẫn có thể làm thay đổi hành vi

Không coi một phiên quan sát là hoàn toàn không tác động. Dừng và tiếp tục tiến trình để trace có thể ảnh hưởng độ trễ, thứ tự thực thi và lỗi phụ thuộc thời điểm. Trên môi trường phục vụ người dùng:

- Chọn một PID cụ thể, khung quan sát ngắn và thời điểm được phép.
- Theo dõi dung lượng log; không để trace chạy vô hạn.
- Không tự khởi động lại dịch vụ chỉ để có trace đẹp hơn.
- Không dùng tùy chọn sửa kết quả system call hoặc chèn lỗi trong quy trình quan sát này.
- Không bắt đầu bằng tiến trình xác thực, quản lý khóa hoặc tiến trình chứa bí mật nếu chưa có phương án bảo vệ dữ liệu.

Log có thể chứa tên tệp, địa chỉ kết nối và dữ liệu đọc/ghi. Tạo thư mục riêng bằng `mktemp -d`, dùng `umask 077`, và rà soát trước khi chia sẻ. `-s 64` chỉ giới hạn chuỗi được in, không ẩn danh dữ liệu; đường dẫn vẫn có thể xuất hiện đầy đủ.

## 3. Xác định đúng tiến trình và quyền attach

### 3.1. PID, thread và thời điểm quan sát

Giả sử bạn đã xác định PID cần chẩn đoán là `1234`. Đây chỉ là số minh họa, phải thay bằng PID thật:

```bash
pid=1234
ps -p "$pid" -o pid,user,stat,etime,comm
ps -L -p "$pid" -o pid,tid,stat,comm
```

Kiểm tra lại ngay trước khi attach: tiến trình cũ có thể đã thoát và PID có thể được tái sử dụng. Trong dịch vụ nhiều worker, PID chính có thể chỉ chờ worker; hãy xác định worker xử lý yêu cầu bị chậm. `-f -p PID` theo dõi các thread hiện có của PID đó và các tiến trình con phát sinh tiếp theo, không tự bao phủ mọi worker con đã tồn tại độc lập.

### 3.2. Khi gặp `Operation not permitted`

Cùng UID chưa bảo đảm attach được. Kiểm tra cấu hình Yama nếu máy cung cấp mục này:

```bash
cat /proc/sys/kernel/yama/ptrace_scope
```

Các mức đáng chú ý:

| Giá trị | Ý nghĩa khái quát |
| --- | --- |
| `0` | Vẫn phải đáp ứng quyền ptrace thông thường, chẳng hạn UID và trạng thái dumpable. |
| `1` | Hạn chế quan hệ tracer/tracee; trường hợp cha theo dõi con thường được phép nếu đủ điều kiện khác. |
| `2` | Cần `CAP_SYS_PTRACE`, kể cả kiểu chạy chương trình mới để trace. |
| `3` | Cấm ptrace theo chính sách này. |

Nếu tệp không tồn tại, không suy ra rằng mọi attach đều được phép. Container, namespace và cơ chế bảo vệ khác cũng có thể giới hạn truy cập. Không tự hạ `ptrace_scope` toàn hệ thống hoặc bật container đặc quyền để vượt lỗi. Dùng tiến trình lab do mình tạo, hoặc đề nghị quản trị viên cấp cách quan sát phù hợp với chính sách. Căn cứ: [tài liệu Yama của nhân Linux](https://docs.kernel.org/admin-guide/LSM/Yama.html).

## 4. Thu một phiên trace ngắn

Có hai tình huống khác nhau:

```bash
# Chạy một chương trình mới để quan sát từ đầu, thích hợp với lab.
strace /duong/dan/chuong-trinh

# Gắn vào một tiến trình đã chạy.
strace -p "$pid"
```

Không chạy lại một tác vụ có tác dụng phụ, như gửi đơn hàng hay sửa dữ liệu, chỉ để trace từ đầu.

Một mẫu thu log cho tiến trình đang chạy:

```bash
umask 077
trace_dir=$(mktemp -d "${TMPDIR:-/tmp}/strace-hang.XXXXXX")
printf 'Thu muc trace: %s\n' "$trace_dir"

strace -f -tt -T -yy -s 64 \
  -o "$trace_dir/trace.log" -p "$pid"
```

Quan sát trong một khoảng đã định, chẳng hạn 10 giây, rồi nhấn **Ctrl+C ở terminal chạy strace**. Với kiểu attach `-p` trên, thao tác này yêu cầu strace detach, không phải lệnh kết thúc ứng dụng. Tránh gửi signal trực tiếp cho PID ứng dụng. Kiểu chạy chương trình mới có quan hệ signal khác; không suy rộng hướng dẫn dừng này sang mọi cách chạy.

| Tùy chọn | Công dụng |
| --- | --- |
| `-f` | Theo dõi thread và con phát sinh. |
| `-tt` | Ghi giờ với phần microsecond. |
| `-T` | Ghi khoảng từ lúc vào đến lúc ra syscall. |
| `-yy` | Bổ sung thông tin đối tượng của file descriptor. |
| `-s 64` | Giới hạn chuỗi hiển thị. |
| `-o` | Ghi trace vào tệp riêng. |

Đối chiếu cú pháp và cách detach trong [strace(1)](https://man7.org/linux/man-pages/man1/strace.1.html).

Sau khi detach, xác nhận ứng dụng còn hoạt động và kiểm tra lại yêu cầu ban đầu. Đừng cam kết trace không ảnh hưởng gì: attach có thể làm lộ khác biệt thời điểm hoặc gián đoạn một số thao tác đang chờ.

## 5. Đọc một dòng trace

Ví dụ minh họa:

```text
10:20:00.100000 read(7</tmp/demo/events.fifo>, "ready\n", 131072) = 6 <4.002100>
```

Đọc theo thứ tự:

1. `10:20:00.100000`: mốc ghi nhận lời gọi.
2. `read`: thao tác đọc.
3. `7`: file descriptor, tức số hiệu của một đối tượng đang mở trong tiến trình.
4. `</tmp/demo/events.fifo>`: thông tin bổ sung để nhận diện đối tượng.
5. `131072`: số byte tối đa được yêu cầu, không phải số byte bắt buộc phải có.
6. `= 6`: thực tế đọc được 6 byte.
7. `<4.002100>`: lời gọi mất khoảng 4 giây để hoàn thành.

Theo [read(2)](https://man7.org/linux/man-pages/man2/read.2.html), đọc được ít hơn số byte yêu cầu không phải lỗi; với yêu cầu đọc có độ dài khác 0, kết quả `0` biểu thị hết dữ liệu theo ngữ nghĩa của đối tượng. Đừng nhầm `read(...)=0` với đọc thành công 0 byte rồi bắt buộc phải chờ tiếp.

Các điểm cần phân biệt:

- `-1 EAGAIN` ở đối tượng nonblocking có thể là “chưa có dữ liệu lúc này”, cần đọc tiếp diễn biến, không lập tức quy lỗi.
- `<unfinished ...>` và `<... read resumed>` có thể là hai phần của cùng lời gọi khi có nhiều luồng thực thi xen kẽ. Ghép theo PID/TID và tên syscall.
- Một lời gọi đang chờ có thể chưa có giá trị trả về hoặc thời lượng cuối cùng. Không có `<4.002100>` chưa chứng minh rằng nó chạy nhanh.
- Thời gian chờ không tương đương CPU đã tiêu thụ. Một `read` kéo dài 4 giây không có nghĩa nhân bận tính toán suốt 4 giây.
- FD chỉ có ý nghĩa trong tiến trình và tại thời điểm ấy. Sau `close`, số FD có thể được dùng lại cho đối tượng khác.

## 6. Ví dụ xuyên suốt: cat “treo” khi đọc FIFO

### 6.1. Đề bài và dự đoán

Bạn chạy `cat` để nhận một dòng từ FIFO. Không có dòng nào xuất hiện. Hãy xác định:

- Nó đang chờ mở FIFO hay đã mở và đang chờ dữ liệu?
- Vì sao đã nhận một dòng nhưng chương trình vẫn chưa thoát?
- Sự kiện nào làm chương trình hoàn thành bình thường?

FIFO là named pipe, không phải tệp thường chứa sẵn nội dung. Ở chế độ blocking, mở một đầu thường chờ đầu kia được mở. Quy tắc này được mô tả trong [fifo(7)](https://man7.org/linux/man-pages/man7/fifo.7.html).

### 6.2. Terminal A: tạo đúng một tiến trình lab

Dùng hai terminal trên cùng máy và cùng tài khoản. Ở terminal A:

```bash
umask 077
lab=$(mktemp -d "${TMPDIR:-/tmp}/strace-fifo.XXXXXX")
mkfifo -- "$lab/events.fifo"
printf 'Duong dan lab: %s\n' "$lab"

strace -tt -T -yy -s 64 \
  -e trace=openat,read,write,close \
  -o "$lab/trace.log" \
  cat -- "$lab/events.fifo"
```

Giữ nguyên terminal A. Lúc này chưa có bên ghi, nên việc không có đầu ra là điều đã được thiết kế trong lab. Bộ lọc hẹp chỉ dùng vì ta biết chính xác tình huống; chẩn đoán ứng dụng chưa rõ nguyên nhân không nên bắt đầu bằng giả định này.

### 6.3. Terminal B: quan sát từng giai đoạn

Gán `lab` bằng **đúng đường dẫn terminal A đã in**, không dùng nguyên đường dẫn mẫu bên dưới:

```bash
lab=/tmp/strace-fifo.ABC123
ls -l -- "$lab/events.fifo"
tail -n 12 -- "$lab/trace.log"
```

Đầu ra `ls -l` phải cho thấy loại tệp `p`. Nếu sai đường dẫn hoặc strace ở terminal A đã báo lỗi, sửa điều kiện lab trước khi tiếp tục.

**Giai đoạn 1: chưa có bên ghi**

Quan sát phần cuối trace. Lời gọi mở `events.fifo` có thể mới được in một phần, chưa có `= ...`. Đây là bằng chứng cần kiểm tra điểm chờ ở `openat`, không phải kết luận đã đến `read`.

**Giai đoạn 2: mở bên ghi nhưng chưa gửi dữ liệu**

Ở terminal B, chạy riêng lệnh sau:

```bash
exec 3>"$lab/events.fifo"
```

Bash giữ FD 3 ở phía ghi. Lệnh này kết nối hai đầu FIFO nhưng chưa ghi byte nào. Chờ vài giây, rồi đọc lại log:

```bash
tail -n 12 -- "$lab/trace.log"
```

Bây giờ `openat` phía `cat` đã có thể hoàn thành; điểm chờ chuyển sang đọc dữ liệu. FD 3 của terminal B không bắt buộc trùng FD mà `cat` nhận được: đây là hai tiến trình khác nhau.

**Giai đoạn 3: gửi một dòng nhưng vẫn giữ đầu ghi**

```bash
printf 'ready\n' >&3
```

Terminal A in `ready`. Tuy nhiên, `cat` chưa nhất thiết thoát: đầu ghi còn mở, nên chương trình tiếp tục chờ dòng tiếp theo. Một dòng đã được xử lý và một phiên đã kết thúc là hai điều khác nhau.

**Giai đoạn 4: đóng đầu ghi**

```bash
exec 3>&-
```

Khi không còn bên ghi và dữ liệu trong pipe đã được đọc hết, phía đọc nhận EOF. `cat` và phiên strace sẽ kết thúc; terminal A trả lại dấu nhắc. Ngữ nghĩa “pipe rỗng nhưng còn writer” và EOF khi hết writer được mô tả trong [pipe(7)](https://man7.org/linux/man-pages/man7/pipe.7.html).

### 6.4. Tự đối chiếu bằng timeline

Sau khi terminal A đã trở lại dấu nhắc:

```bash
cat -- "$lab/trace.log"
```

Đoạn dưới là **đầu ra minh họa đã lược bớt**, không phải kết quả chạy đo trên máy của bạn. Đường dẫn, FD, kích thước buffer và thời gian thực tế sẽ khác:

```text
10:00:00.000000 openat(AT_FDCWD, "/tmp/strace-fifo.ABC123/events.fifo", O_RDONLY) = 3</tmp/strace-fifo.ABC123/events.fifo> <3.000000>
10:00:03.001000 read(3</tmp/strace-fifo.ABC123/events.fifo>, "ready\n", 131072) = 6 <4.000000>
10:00:07.001100 write(1</dev/pts/0>, "ready\n", 6) = 6 <0.000010>
10:00:07.002000 read(3</tmp/strace-fifo.ABC123/events.fifo>, "", 131072) = 0 <2.000000>
10:00:09.002100 close(3</tmp/strace-fifo.ABC123/events.fifo>) = 0 <0.000010>
10:00:09.002200 +++ exited with 0 +++
```

| Khoảng trong ví dụ | Quan sát | Suy luận phù hợp |
| --- | --- | --- |
| Khoảng 3 giây đầu | `openat` chưa trả về | Đầu đọc đang chờ bên ghi mở FIFO. |
| Khoảng 4 giây sau khi mở được | `read` trả về 6 byte sau thời gian chờ | Bên ghi đã mở nhưng chưa gửi dữ liệu ngay. |
| Sau khi in một dòng | Lần `read` tiếp theo vẫn chờ | Bên ghi còn mở, có thể có dữ liệu tiếp theo. |
| Sau khi đóng FD ghi | `read` trả về `0`, rồi thoát `0` | Đã đến EOF và kết thúc bình thường. |

Đây là một ví dụ về **chờ hợp lệ**, không phải lỗi quyền truy cập hay deadlock. Nếu đối chiếu với một tác vụ thật mà bên ghi đáng lẽ phải hoạt động, bước tiếp theo là kiểm tra vòng đời của bên ghi và thỏa thuận kết thúc luồng dữ liệu, không phải đổi quyền FIFO một cách tùy ý.

Sau khi `cat` đã thoát, có thể xóa riêng FIFO lab:

```bash
rm -- "$lab/events.fifo"
```

Giữ `trace.log` để học, rồi xóa theo nhu cầu. Không áp dụng lệnh dọn dẹp cho FIFO hoặc log của dịch vụ thật.

## 7. Từ điểm chờ đến giả thuyết điều tra

Dùng bảng này để chọn kiểm tra tiếp theo, không dùng nó như bảng chẩn đoán chắc chắn:

| Mẫu quan sát | Câu hỏi tiếp theo |
| --- | --- |
| `read` hoặc `recvfrom` chờ | FD là terminal, pipe, tệp hay socket? Bên cung cấp dữ liệu đã gửi chưa? |
| `poll`, `ppoll`, `epoll_wait` chờ | Ứng dụng có đang nhàn rỗi đúng thiết kế không? Sự kiện cần có đã phát sinh chưa? |
| `futex(... FUTEX_WAIT ...)` | Thread nào phải đánh thức thread này? Có worker khác đang xử lý hay không? |
| `wait4` chờ | Tiến trình con nào chưa kết thúc? Nó đang làm gì? |
| Nhiều lời gọi ngắn lặp lại | Có vòng retry thiếu khoảng nghỉ không? Đối chiếu tần suất với CPU và log ứng dụng. |
| Hầu như không có syscall mới | Có lọc nhầm, trace nhầm thread, đang chờ trong một syscall, hay đang tính toán trong user space? |

`poll` chờ độ sẵn sàng I/O; timeout `-1` nghĩa là không giới hạn thời gian chờ. Một event loop chờ không tự chứng minh mất mạng. Xem [poll(2)](https://man7.org/linux/man-pages/man2/poll.2.html).

`futex` thường tham gia đồng bộ bộ nhớ dùng chung. Một thread đang đợi không đủ chứng minh deadlock; cần hiểu điều kiện đánh thức và các thread còn lại. Xem [futex(2)](https://man7.org/linux/man-pages/man2/futex.2.html).

Nếu nghi tiến trình bận CPU trong user space, dùng `top -H -p "$pid"` để đối chiếu hoạt động của thread theo thời gian và cân nhắc công cụ profiling được phê duyệt. Nếu hệ thống có dấu hiệu kẹt I/O hoặc nhân, bổ sung trạng thái tiến trình và log hệ thống; strace không thay thế toàn bộ chẩn đoán Linux.

## 8. Lọc trace mà không làm mất dấu vết quan trọng

Thu ngắn và tương đối rộng trước nếu phạm vi dữ liệu cho phép; chỉ thu hẹp khi đã có giả thuyết.

- `-e trace=openat,read,write,close`: phù hợp với lab này, không phải bộ lọc tổng quát cho mọi chương trình.
- `-e trace=%file`: tập trung các lời gọi nhận đường dẫn; không bao gồm mọi lần đọc/ghi FD đã mở.
- `-e trace=%network,%desc`: hữu ích khi cần theo dõi thao tác mạng cùng I/O trên FD; vẫn có thể sinh nhiều log.

Nhóm `%network` riêng lẻ có thể bỏ qua I/O socket qua `read` và `write`. Log vắng lời gọi sau khi lọc không có nghĩa ứng dụng không hoạt động. Các nhóm lọc và giải mã FD được giới thiệu tại [trang dự án strace](https://strace.io/).

Đừng chỉ tìm `ENOENT` hoặc chỉ giữ lỗi. Lời gọi chờ lâu có thể hoàn thành thành công; lỗi tìm tệp trong chuỗi dò đường dẫn cũng có thể được ứng dụng xử lý bình thường. Giữ đủ diễn biến trước và sau điểm đáng nghi.

## 9. Ghi kết luận có thể kiểm chứng

Một ghi nhận hữu ích nên tách rõ quan sát khỏi suy luận:

> Trong lần thu lúc X, thread Y chờ đọc từ FIFO Z. Sau khi đầu ghi gửi 6 byte, lời gọi đọc trả về và ứng dụng in một dòng. Khi đóng đầu ghi, ứng dụng nhận EOF rồi thoát thành công. Hiện tượng tái tạo được bằng việc để đầu ghi mở mà không gửi dữ liệu.

Với hệ thống thật, bổ sung thời gian thu, phiên bản công cụ, PID/TID, phạm vi lọc và ảnh hưởng quan sát được. Chỉ chia sẻ đoạn đã loại dữ liệu nhạy cảm. Nếu chưa chứng minh được nguyên nhân, ghi “đang chờ đối tượng X; cần đối chiếu bên Y”, không viết “đã tìm thấy lỗi mạng” hay “đã xác nhận deadlock”.

### Checklist kết thúc phiên

- [ ] Đã xác nhận đúng PID và thread liên quan.
- [ ] Biết syscall đáng chú ý thao tác lên đối tượng nào.
- [ ] Phân biệt giá trị trả về, thời gian chờ và CPU sử dụng.
- [ ] Biết sự kiện nào có thể làm lời gọi tiếp tục.
- [ ] Đã detach hoặc để tiến trình lab kết thúc; xác nhận trạng thái ứng dụng.
- [ ] Đã bảo vệ log và ghi rõ những điều còn chưa biết.

**Điểm cần nhớ:** strace giúp xác định ranh giới nơi chương trình đang đợi. Kết luận nguyên nhân cần thêm điều kiện hoạt động mong đợi và bằng chứng từ bên cung cấp dữ liệu, tiến trình phối hợp hoặc logic ứng dụng.

