# Giới hạn tài nguyên bằng ulimit và cấu hình limits

Thông báo `Too many open files` có thể xuất hiện khi tiến trình chạm giới hạn file descriptor, dù máy vẫn còn RAM. Sửa cấu hình limits rồi kiểm tra trong một shell cũ có thể không thấy thay đổi. Một dịch vụ systemd cũng không nhất thiết nhận giới hạn giống phiên SSH của người quản trị.

Bài thuộc chương Tiến trình của module OPERATING_SYSTEM_LINUX, lấy Ubuntu làm môi trường thực hành. Bạn sẽ đọc giới hạn thật của đúng tiến trình, dùng ulimit có phạm vi và cấu hình limits cho một tài khoản lab qua đường tạo phiên đã xác định.

## 1. Mục tiêu và môi trường

Sau bài, bạn cần:

- Phân biệt soft limit, hard limit và tài nguyên đã dùng.
- Dùng Bash ulimit với `-S`/`-H` tường minh.
- Giải thích kế thừa qua tiến trình con và vì sao thay đổi ở con không sửa shell cha.
- Đọc `/proc/PID/limits` hoặc prlimit để kiểm tra một PID cụ thể.
- Phân biệt giới hạn file descriptor, CPU time, address space và số task theo UID.
- Viết đúng cú pháp limits.conf/limits.d và xác định đường PAM áp dụng.
- Phân biệt cấu hình phiên PAM với cấu hình dịch vụ systemd.
- Thử giới hạn nhỏ trong tiến trình con có kiểm soát, không gây cạn tài nguyên toàn máy.

Lab dùng máy ảo Ubuntu riêng, **Bash**, tài khoản thường. Các phần thử ulimit không cần sudo; phần cấu hình PAM có tài khoản lab riêng và cần quyền quản trị đã được cấp. Không dùng tài khoản thật đang phục vụ công việc để thử giới hạn quá thấp.

Các lệnh trong bài là hướng dẫn cho người học, không phải báo cáo đã thực thi trên máy của bạn.

## 2. Mô hình giới hạn của một tiến trình

Mỗi loại resource limit có hai giá trị:

| Thành phần | Vai trò |
| --- | --- |
| Soft limit | Giá trị đang được áp dụng để kiểm tra mức tài nguyên tương ứng |
| Hard limit | Trần mà tiến trình thường được phép nâng soft limit tới |
| Mức đã dùng | Trạng thái sử dụng hiện tại, không phải chính bản thân soft/hard limit |

Quan hệ hợp lệ cơ bản:

```text
0 <= soft limit <= hard limit
```

Một tiến trình thường có thể nâng/hạ soft trong phạm vi hard hiện tại. Nó có thể hạ hard, nhưng không tự nâng hard trở lại khi thiếu đặc quyền phù hợp. Trên Linux, việc nâng hard liên quan `CAP_SYS_RESOURCE` và các điều kiện của tài nguyên/hệ thống. [getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html)

Vì thế, “tôi chỉ hạ giới hạn để thử rồi đặt lại sau” chỉ an toàn khi đã xác định mình hạ soft hay hard, ở tiến trình nào và còn khả năng khôi phục hay không.

### 2.1. Giới hạn được kế thừa, không phải một biến toàn máy

Các giới hạn được kế thừa khi fork và giữ qua exec. Một shell có soft nofile 256 thường truyền giá trị ấy cho lệnh nó tạo, trừ khi có thành phần sau đó đặt lại.

Chiều ngược lại không xảy ra: chạy ulimit trong một shell con không tự sửa shell cha hoặc các tiến trình anh em đã có.

```text
Shell A: soft 1024, hard 4096
    |
    +-- Shell B đổi soft thành 256
    |       |
    |       +-- Lệnh C kế thừa soft 256, hard 4096
    |
    +-- Shell A vẫn giữ soft 1024, hard 4096
```

Sơ đồ là dữ kiện minh họa, không phải bộ mặc định bắt buộc của Ubuntu.

Giới hạn cũng không đồng nghĩa một ngân sách chung cho toàn bộ hậu duệ. Nhiều loại RLIMIT được tính theo từng tiến trình, trong khi một số tài nguyên có cách tính theo UID. Khi cần giới hạn tổng của cả dịch vụ/cây tiến trình, phải xét cơ chế nhóm tài nguyên thích hợp.

### 2.2. unlimited không nghĩa tài nguyên vật lý vô hạn

Giá trị unlimited biểu thị không có trần theo cơ chế giới hạn tương ứng, không tạo thêm RAM, file descriptor, CPU hoặc quyền truy cập.

Một số loại vẫn chịu trần kernel, chính sách nhóm, namespace hoặc tài nguyên thực tế. Nofile còn có ràng buộc hệ thống như `fs.nr_open`; không coi unlimited là cách xử lý chung mọi lỗi.

## 3. Bash ulimit: đọc và đặt đúng soft/hard

Ulimit thường là **shell builtin** vì nó cần thay trạng thái của chính shell:

```bash
type ulimit
help ulimit
```

Trong Bash:

```bash
ulimit -Sa
ulimit -Ha

ulimit -S -n
ulimit -H -n
```

`-a` là xem các giới hạn; `-S` chọn soft, `-H` chọn hard. Không truyền giá trị thì lệnh chỉ đọc.

Ví dụ đặt soft nofile cho shell đang thực hiện:

```bash
ulimit -S -n 2048
```

Giá trị này phải không vượt hard hiện tại và đáp ứng các điều kiện khác. Đọc hard trước, không giả định mọi shell đều có cùng trần.

### 3.1. Bỏ -S/-H khi đặt có thể thay cả hai

Trong Bash, nếu đặt giá trị mà không chọn `-S` hoặc `-H`, lệnh đặt cả soft và hard. Ví dụ một lệnh ngắn đặt nofile 128 có thể hạ cả hard của shell xuống 128.

Điều đó khác với chỉ đặt soft 128. Nếu không có đặc quyền nâng hard lại, shell ấy không tự trở về trần cũ. Khi thử nghiệm, dùng `-S` tường minh hoặc đặt thay đổi vào một tiến trình con riêng. [Bash: ulimit](https://manpages.debian.org/bookworm/bash/bash.1.en.html)

### 3.2. Dấu ngoặc tạo phạm vi thử nghiệm

```bash
(
    ulimit -S -n 64 || exit 1
    ulimit -S -n
    ulimit -H -n
)
```

Đổi giới hạn trong subshell này không sửa giới hạn của shell ngoài. Đừng bỏ dấu ngoặc chỉ để lệnh trông ngắn hơn.

Bash có điểm dễ nhầm khi xác định PID: `$$` trong subshell vẫn có thể là PID của shell ban đầu, còn `BASHPID` là PID Bash hiện tại. Khi đọc giới hạn của chính subshell, dùng:

```bash
(
    printf 'subshell_pid=%s\n' "$BASHPID"
    grep 'Max open files' /proc/"$BASHPID"/limits
)
```

Biến BASHPID là đặc thù Bash; bài không áp nguyên cú pháp này cho mọi shell.

### 3.3. Đơn vị phụ thuộc tài nguyên và giao diện

| Tài nguyên | Bash ulimit | Ý nghĩa/đơn vị cần nhớ |
| --- | --- | --- |
| File descriptors | `-n` | Số không scale; cần hiểu dải số descriptor |
| CPU time | `-t` | Giây CPU |
| Address space | `-v` | Đơn vị 1024 byte trong Bash |
| Stack | `-s` | Đơn vị 1024 byte trong Bash |
| Locked memory | `-l` | Đơn vị 1024 byte trong Bash |
| File size | `-f` | Thông thường 1024 byte; trong POSIX mode là 512 byte |
| Số task theo user | `-u` | Số không scale, ngữ nghĩa Linux cần xét UID/thread |

Không sao chép cùng một con số giữa ulimit, limits.conf, prlimit và systemd rồi cho rằng cùng ý nghĩa. Ví dụ item `cpu` trong limits.conf dùng phút, trong khi `ulimit -t` dùng giây.

## 4. Các giới hạn thường gặp và điều chúng thật sự kiểm soát

### 4.1. nofile: descriptor, không chỉ tệp trên đĩa

File descriptor còn dùng cho socket, pipe và các đối tượng I/O khác. Lỗi `Too many open files` không bắt buộc liên quan nhiều tệp văn bản.

Trên Linux, RLIMIT_NOFILE quy định một giá trị lớn hơn số descriptor lớn nhất được phép mở. Trong cách dùng thông thường với dải số liên tục, nó gần với số FD tối đa, nhưng không nên xem là “được mở thêm N tệp mới”.

Các FD 0, 1, 2 và FD nội bộ đã có chiếm một phần dải. Hạ giới hạn không tự đóng mọi FD đang mở; nó có thể làm lần mở/dup/pipe tiếp theo thất bại.

Cần phân biệt lỗi giới hạn theo tiến trình với cạn bảng file toàn hệ thống. Tăng nofile cũng không sửa được ứng dụng đang rò rỉ FD; cần quan sát việc mở/đóng và xu hướng.

### 4.2. cpu: CPU time khác thời gian đồng hồ

RLIMIT_CPU giới hạn thời gian CPU của tiến trình. Một tác vụ ngủ hoặc chờ mạng không dùng CPU theo cùng tốc độ với thời gian thực.

Trên Linux, chạm soft CPU limit có thể phát SIGXCPU; hard limit có thể dẫn tới SIGKILL khi tiếp tục tiêu thụ CPU. Điều này không tương đương đặt trần 20% CPU hoặc thời hạn “phải kết thúc trong 20 giây đồng hồ”.

Tác vụ nhiều thread có thể tích lũy CPU trên nhiều CPU. Nếu yêu cầu là timeout theo đồng hồ hoặc ngân sách CPU của cả dịch vụ, chọn cơ chế phù hợp với mục tiêu ấy.

### 4.3. as, data và rss không phải ba cách giống nhau để giới hạn RAM

Address-space limit `as`/`ulimit -v` liên quan không gian địa chỉ ảo, ảnh hưởng việc cấp phát/mapping. Nó không phải giới hạn RSS hoặc tổng RAM của cả dịch vụ.

Một runtime có thể đặt trước vùng địa chỉ lớn dù chưa dùng nhiều RAM resident. Hạ address-space limit tùy ý có thể làm ứng dụng lỗi cấp phát hoặc không khởi động được.

Trên Ubuntu/Linux hiện đại, RLIMIT_RSS không cung cấp cách giới hạn RAM resident hiệu quả như nhiều người kỳ vọng. Không dùng `ulimit -m` hoặc item rss như biện pháp bảo đảm trần RAM. Với dịch vụ, cơ chế kiểm soát bộ nhớ theo cgroup thường phù hợp hơn.

### 4.4. nproc: cần xét cùng real UID và thread

Trên Linux, RLIMIT_NPROC liên quan số task, chính xác hơn là thread, của **real UID**. Nó không đơn giản là số con mà một parent cụ thể được fork.

Nhiều ứng dụng chạy chung một UID có thể cùng ảnh hưởng điều kiện kiểm tra. Tiến trình real UID 0 hoặc có capability được miễn tương ứng có thể không bị thực thi giới hạn theo cách bạn đang giả định. [getrlimit(2): NOFILE, NPROC và RSS](https://man7.org/linux/man-pages/man2/getrlimit.2.html)

Không thực hành bằng fork bomb hoặc hạ nproc quá thấp trên UID đang dùng cho cả phiên desktop. Nếu mục tiêu là tổng task trong một dịch vụ, cơ chế nhóm như TasksMax của systemd cần được xem xét riêng.

### 4.5. stack, memlock, core và fsize

Các giới hạn này phục vụ nhu cầu cụ thể:

- Stack quá thấp có thể làm chương trình lỗi, không chỉ giảm một con số bộ nhớ.
- Memlock liên quan vùng bị khóa trong RAM, không phải mọi bộ nhớ cấp phát.
- Core liên quan kích thước core theo cơ chế tương ứng; bộ thu crash qua hệ thống có thể có chính sách riêng.
- Fsize liên quan kích thước tệp mà tiến trình được phép tạo/mở rộng, không phải quota tổng của thư mục hoặc filesystem.

Luôn đọc đơn vị, cách áp dụng và triệu chứng trước khi thay. Bài không tạo crash, cạn bộ nhớ hoặc cạn task để minh họa các mục này.

## 5. Kiểm tra đúng PID bằng /proc và prlimit

Đối với Bash hiện tại:

```bash
cat /proc/"$BASHPID"/limits
prlimit --pid "$BASHPID"
prlimit --pid "$BASHPID" --nofile
```

Với một ứng dụng khác, xác nhận PID cùng user, lstart và lệnh rồi thay bằng PID thật. Ulimit trong terminal quản trị không phải phép đọc giới hạn của một daemon đã chạy từ trước.

Prlimit hỗ trợ cả đọc và đặt. Không có giá trị sau resource là xem; có biểu thức giới hạn là yêu cầu thay đổi. Cú pháp cặp:

```text
soft:hard
soft:
:hard
value
```

Một `value` đơn đặt cả hai thành cùng giá trị trong cách gọi prlimit này. Ví dụ chạy lệnh mới trong một phạm vi riêng:

```bash
prlimit --nofile=64:128 -- command arg
```

Command là chỗ giữ chỗ, không chạy nguyên xi. Khi tiến trình command kết thúc, thiết lập đó không quay ngược để sửa shell cha. [prlimit(1)](https://manpages.debian.org/bookworm/util-linux/prlimit.1.en.html)

Thay giới hạn của PID đang chạy qua prlimit cần quyền phù hợp và tác động lên lần đời PID đó, không tự trở thành cấu hình bền vững sau restart. Hạ giới hạn cũng không phải giao dịch dọn sạch tài nguyên đã tồn tại.

## 6. limits.conf và limits.d: cấu hình được PAM đọc khi tạo phiên

Các đường dẫn thường dùng trên baseline Ubuntu:

```text
/etc/security/limits.conf
/etc/security/limits.d/*.conf
```

Cú pháp:

```text
<domain> <type> <item> <value>
```

Ví dụ dành riêng cho tài khoản lab:

```text
lablimits_demo soft nofile 2048
lablimits_demo hard nofile 4096
```

Hai số này chỉ là dữ kiện thực hành, không phải khuyến nghị chung cho mọi ứng dụng.

| Trường | Cách đọc |
| --- | --- |
| domain | User cụ thể, group dạng @group hoặc mẫu được module hỗ trợ |
| type | soft, hard hoặc dấu - để đặt cả hai |
| item | nofile, nproc, cpu, stack, as... |
| value | Giá trị theo đơn vị/ý nghĩa của item |

Các file được đọc theo thứ tự và quy tắc của phiên bản PAM; giới hạn riêng theo user còn có quan hệ ưu tiên so với quy tắc group. Không giải quyết xung đột bằng giả định “dòng cuối ở bất cứ đâu luôn thắng”. [limits.conf(5)](https://man7.org/linux/man-pages/man5/limits.conf.5.html)

### 6.1. File cấu hình không phải daemon tự áp dụng cho mọi PID

Pam_limits là session module. Dịch vụ tạo phiên phải thật sự đi qua PAM stack có module này; nếu không, tệp cấu hình có thể không được dùng trong đường khởi tạo bạn đang thử.

Một dòng minh họa trong PAM stack là:

```text
session required pam_limits.so
```

Đây là cú pháp để nhận diện, không phải yêu cầu chép vào mọi tệp PAM. Cần chọn đúng dịch vụ và lần theo các include/substack liên quan. Tùy chọn `conf=` của module có thể chọn nguồn khác với các tệp mặc định. [pam_limits(8)](https://man7.org/linux/man-pages/man8/pam_limits.8.html)

Một phiên SSH, su, sudo và dịch vụ systemd có thể đi qua những đường khởi tạo khác nhau. Chỉ đổi user bằng một lệnh không tự chứng minh đã tái hiện đúng phiên cần kiểm tra.

### 6.2. Thay cấu hình thường cần phiên mới

Cấu hình limits được đọc khi đường tạo phiên áp dụng module, không tự quét để sửa shell và ứng dụng đang sống.

Một terminal cũ giữ soft/hard cũ là kết quả có thể hoàn toàn hợp lệ. Khi kiểm tra, ghi PID/thời điểm bắt đầu và tạo phiên mới qua đúng dịch vụ. Cũng cần xem profile hoặc ứng dụng có tự đặt lại giới hạn sau đó không.

Đừng đăng xuất phiên quản trị đang hoạt động trước khi kiểm tra được đường truy cập mới khi thay cấu hình đăng nhập. Lab chỉ tác động tài khoản riêng và giữ terminal quản trị để xem lại hoặc xóa đúng cấu hình demo.

### 6.3. Đơn vị và phạm vi cần đọc theo item

Ví dụ trong limits.conf, `cpu` dùng phút; các mục bộ nhớ/kích thước thường ghi KB theo tài liệu, khác với giao diện syscall nhận byte. Nofile/nproc là số theo ngữ nghĩa tài nguyên tương ứng.

Một số mục như maxlogins là kiểm soát của PAM, không phải một cặp RLIMIT có cùng tên trong mọi ulimit. Không dùng bảng ulimit để suy ra toàn bộ hành vi của mọi item trong limits.conf.

Quy tắc wildcard/group và trường hợp root có quy định riêng theo module/phiên bản; không coi một dòng * là chính sách đã bao phủ mọi UID, mọi loại phiên và mọi dịch vụ.

## 7. Dịch vụ systemd cần kiểm tra lớp cấu hình riêng

Dịch vụ do system manager khởi chạy thường nhận giới hạn từ cấu hình unit/manager, không tự lấy kết quả ulimit của terminal người quản trị hoặc mọi dòng limits.d như một phiên PAM.

Ví dụ cấu hình minh họa cho unit:

```ini
[Service]
LimitNOFILE=2048:4096
```

Trong cú pháp này, cặp là soft:hard. Để đọc một unit thật đã xác định:

```bash
systemctl show ten-dich-vu.service -p MainPID -p LimitNOFILE -p LimitNOFILESoft
```

Tên dịch vụ là chỗ giữ chỗ. Lấy MainPID còn đang chạy, xác nhận lần đời rồi đọc `/proc/PID/limits` để kiểm chứng. MainPID bằng 0 không phải PID để đem đi kiểm tra như một daemon đang sống.

Daemon-reload làm manager đọc lại cấu hình unit, không tự thay mọi giới hạn của tiến trình đang chạy. Một thay đổi khởi tạo cần được kiểm tra trên lần chạy mới theo quy trình dịch vụ.

Systemd cũng phân biệt giới hạn từng tiến trình với kiểm soát cả cgroup. LimitNPROC tính theo real UID có thể không đúng yêu cầu “tổng task của riêng service”; TasksMax giải quyết một phạm vi khác. LimitRSS không được Linux thực thi như trần bộ nhớ, trong khi MemoryMax là cơ chế cgroup cần xem xét khi mục tiêu là bộ nhớ dịch vụ. [systemd.exec: resource limits](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)

Không đặt một hard limit cực cao chỉ để hết lỗi mà chưa xét ứng dụng, kernel và tổng tài nguyên. Với nofile, ứng dụng cũ dùng select có thể không hỗ trợ descriptor trên 1023; nâng soft cao cần đánh giá khả năng của chính ứng dụng.

User manager còn bị giới hạn bởi ngữ cảnh nó nhận khi khởi chạy. Vì vậy, sửa limits rồi mở một shell mới chưa chắc tự nâng được hard limit của một user manager đã sống từ trước.

## 8. Lab cơ bản: soft limit, hard limit và phạm vi kế thừa

### 8.1. Điều kiện bắt đầu

Dùng một terminal Bash của tài khoản thường trên máy ảo riêng:

```bash
id -u
type ulimit
command -v prlimit
ulimit -S -n
ulimit -H -n
```

Các số nhỏ trong lab yêu cầu hard nofile ban đầu ít nhất 256 hoặc unlimited. Nếu trần hiện tại thấp hơn, ghi nhận môi trường và không chạy nguyên khối số bên dưới. Không nâng quyền hoặc thay cấu hình toàn máy chỉ để đủ điều kiện minh họa.

Lưu lại hai giá trị của shell ngoài:

```bash
demo_parent_soft=$(ulimit -S -n)
demo_parent_hard=$(ulimit -H -n)
printf 'parent_soft=%s parent_hard=%s\n' "$demo_parent_soft" "$demo_parent_hard"
```

Các command substitution chỉ đọc giá trị được kế thừa. Chúng không đổi giới hạn của shell cha.

### 8.2. Chỉ đổi soft trong subshell

```bash
(
    ulimit -S -n 64 || exit 1
    printf 'subshell_pid=%s\n' "$BASHPID"
    printf 'soft='
    ulimit -S -n
    printf 'hard='
    ulimit -H -n

    bash --noprofile --norc -c 'printf "child_soft="; ulimit -S -n; printf "child_hard="; ulimit -H -n'

    ulimit -S -n 128 || exit 1
    printf 'raised_soft_within_hard='
    ulimit -S -n
)
```

Mong đợi trên baseline không có startup tùy chỉnh tự thay giới hạn:

- Subshell có soft 64, hard vẫn bằng hard đã kế thừa.
- Bash con được tạo bên trong nhận soft 64 và cùng hard.
- Nâng soft từ 64 lên 128 được phép vì vẫn dưới hard.
- Khi subshell kết thúc, shell ngoài không đổi.

Kiểm tra ngoài dấu ngoặc:

```bash
printf 'parent_soft_after='
ulimit -S -n
printf 'parent_hard_after='
ulimit -H -n
```

Đối chiếu với hai giá trị ban đầu, không với một số mặc định học thuộc. Nếu Bash con có kết quả khác, xem startup như BASH_ENV hoặc cơ chế tự đặt limit của môi trường; `--noprofile --norc` không phải lời hứa bỏ qua mọi nguồn cấu hình có thể có.

### 8.3. Hạ hard trong một phạm vi riêng rồi thử nâng lại

Chỉ thực hiện trong đúng dấu ngoặc sau:

```bash
(
    ulimit -S -n 32 || exit 1
    ulimit -H -n 64 || exit 1
    ulimit -S -n 48 || exit 1

    printf 'soft_before_attempt='
    ulimit -S -n
    printf 'hard_before_attempt='
    ulimit -H -n

    if ulimit -H -n 128; then
        printf 'hard_raise=allowed-by-current-privileges\n'
    else
        printf 'hard_raise=denied\n'
    fi

    if ulimit -S -n 80; then
        printf 'soft_80=allowed\n'
    else
        printf 'soft_80=denied\n'
    fi

    printf 'soft_final='
    ulimit -S -n
    printf 'hard_final='
    ulimit -H -n
)
```

Với tài khoản thường không có đặc quyền nâng hard, mong đợi hard giữ 64 và yêu cầu soft 80 thất bại. Soft cuối vẫn 48.

Nếu nâng hard được cho phép, ghi nhận quyền thực tế khác baseline; khi đó soft 80 cũng có thể hợp lệ. Mục tiêu là hiểu điều kiện, không ép mọi môi trường cho một thông báo giống nhau.

Đọc lại soft/hard của shell ngoài để xác nhận không bị ảnh hưởng. Nếu bỏ dấu ngoặc rồi hạ hard trong terminal chính, bạn không còn cùng điều kiện hoàn tác này.

## 9. Lab hữu hạn: chạm nofile mà không cạn tài nguyên toàn máy

### 9.1. Thiết kế

Lab chỉ mở `/dev/null` nhiều lần trong một subshell có soft nofile 32:

- Không tạo dữ liệu lớn hoặc nhiều tệp trên đĩa.
- Không tạo thêm tiến trình cho mỗi descriptor.
- Vòng lặp tối đa 64 lần, không vô hạn.
- Descriptor tự được đóng khi subshell kết thúc.
- Sau khi gần cạn FD, chỉ dùng builtin để in kết quả.

Cú pháp `exec {ten_bien}<>...` là tính năng Bash cấp một FD động. Tắt varredir_close trong subshell để FD không tự đóng sau mỗi lệnh; không thay tùy chọn shell ngoài.

### 9.2. Thực hiện

```bash
(
    set +o posix
    shopt -u varredir_close
    ulimit -S -n 32 || exit 1

    demo_opened=0

    for ((demo_i=0; demo_i<64; demo_i++)); do
        if exec {demo_fd}<>/dev/null; then
            demo_opened=$((demo_opened + 1))
        else
            printf 'open_failed_after=%s\n' "$demo_opened" >&2
            break
        fi
    done

    printf 'successful_dynamic_opens=%s\n' "$demo_opened"
    printf 'soft_nofile='
    ulimit -S -n
)
```

Mong đợi có lần mở thất bại với lỗi liên quan quá nhiều file descriptor, rồi vòng lặp dừng. Không đòi số lần thành công đúng 32:

- Một số FD đã có từ trước.
- Bash cấp FD động từ một phần của dải số.
- FD nội bộ và ngữ cảnh đọc script/terminal có thể khác.

Giới hạn là dải descriptor mà tiến trình được phép mở, không phải một ngân sách “32 lần mở thêm” bên cạnh mọi FD đã có.

Kiểm tra shell ngoài:

```bash
ulimit -S -n
ulimit -H -n
```

Giá trị ngoài vẫn như trước. Bài không cần thao tác lên nofile của tiến trình khác hoặc nâng fs.file-max để minh họa một lỗi theo tiến trình.

### 9.3. Ý nghĩa vận hành

Trong ứng dụng thật, sockets, pipes và tệp đều có thể tiêu thụ FD. Khi số lượng tăng liên tục mà không đóng tương ứng, chỉ nâng limit có thể trì hoãn lỗi mà chưa sửa nguyên nhân.

Cần phân biệt:

- Tải hợp lệ cần nhiều kết nối/FD đồng thời.
- FD bị rò rỉ theo thời gian.
- Giới hạn soft quá thấp so với hard và cấu hình ứng dụng.
- Một trần khác của môi trường.

Lab chỉ chứng minh một cơ chế lỗi với phạm vi nhỏ, không đưa ra một giá trị nofile phù hợp cho mọi máy chủ.

## 10. Lab ngắn với prlimit: cặp soft:hard cho lệnh mới

Với điều kiện hard ban đầu phù hợp đã kiểm tra:

```bash
prlimit --nofile=64:128 -- bash --noprofile --norc -c 'printf "soft="; ulimit -S -n; printf "hard="; ulimit -H -n'
```

Mong đợi tiến trình mới in soft 64, hard 128. Shell ngoài giữ giới hạn ban đầu.

Đối chiếu dạng chỉ đọc:

```bash
prlimit --pid "$BASHPID" --nofile
```

Lệnh này xem Bash hiện tại. Nếu bạn thay bằng PID của một ứng dụng thật, xác nhận lstart, user và lệnh trước; đừng nhầm một PID cũ được tái sử dụng với đối tượng cần kiểm tra.

Không dùng ví dụ đặt hard 128 lên một daemon đang chạy chỉ để xem “có được không”. Giới hạn thấp có thể làm lần mở tài nguyên sau thất bại dù ứng dụng vẫn đang phục vụ các yêu cầu hiện có.

## 11. Lab cấu hình limits cho một tài khoản riêng qua PAM

### 11.1. Dữ kiện và điều kiện

Phần này chỉ dùng trên máy ảo riêng có quyền quản trị. Tạo:

| Đối tượng | Giá trị |
| --- | --- |
| Tài khoản và nhóm chính | `lablimits_demo` |
| Home do useradd tạo | `/home/lablimits_demo` |
| Tệp cấu hình mới | `/etc/security/limits.d/90-lablimits-demo.conf` |
| Item | nofile |
| Soft/hard của cấu hình demo | 2048/4096 |
| Đường tạo phiên được thử | su --login qua PAM của máy lab |

Bài **không sửa PAM stack** và không thay rule cho user quản trị hoặc wildcard toàn máy. Trước khi tiếp tục, phải xác nhận đường su login của máy có gọi pam_limits với nguồn cấu hình mặc định, không có profile của tài khoản lab tự đặt nofile.

Có thể đọc các dòng liên quan trong các tệp PAM thực tế của su/su-l và lần theo include:

```bash
sudo grep -nE 'pam_limits|include|substack' /etc/pam.d/su /etc/pam.d/su-l
```

Một tệp có thể không tồn tại trên triển khai khác. Không tự tạo tệp đó hoặc chép dòng session từ bài vào cấu hình xác thực. Nếu đường tạo phiên chưa được chuẩn bị để dùng pam_limits, dừng phần PAM và giữ lại các lab per-process đã hoàn thành.

Đồng thời xem nguồn limits được module dùng, các quy tắc có thể áp dụng và thứ tự đọc theo phiên bản. Một tệp tên 90- không tự chứng minh không có rule khác ảnh hưởng kết quả.

Kiểm tra tên và đường dẫn mới:

```bash
getent passwd lablimits_demo
getent group lablimits_demo
sudo ls -ld -- /home/lablimits_demo /etc/security/limits.d/90-lablimits-demo.conf
sudo test -d /etc/security/limits.d
printf 'limits_directory_check_exit=%s\n' "$?"
```

Chỉ tiếp tục nếu user/group và hai đường dẫn chưa có, thư mục limits.d đã có và các điều kiện PAM nêu trên được xác nhận. Phân biệt lỗi không tồn tại với thiếu quyền khảo sát. Không ghi đè một tệp đã tồn tại.

### 11.2. Tạo tài khoản và quan sát một phiên trước cấu hình

Tại terminal quản trị A:

```bash
sudo useradd -m -U -s /bin/bash lablimits_demo
getent passwd lablimits_demo
```

Không đặt mật khẩu cho tài khoản này và không thêm nó vào nhóm sudo.

Tại terminal B của người quản trị, tạo phiên su login:

```bash
sudo -- su --pty --login lablimits_demo
```

Trong shell lablimits_demo, xác minh:

```bash
id
printf 'old_session_pid=%s\n' "$BASHPID"
printf 'old_soft='
ulimit -S -n
printf 'old_hard='
ulimit -H -n
grep 'Max open files' /proc/"$BASHPID"/limits
```

Ghi kết quả baseline và **giữ phiên B mở**.

Cách gọi sudo rồi su ở đây có chủ đích: quản trị viên chạy su qua đường PAM đã chọn, không cần mở mật khẩu tài khoản demo. Nó không chứng minh giới hạn của SSH hoặc mọi dịch vụ khác. Nếu PAM/account policy không cho tạo phiên, dừng và đọc nguyên nhân; không mở mật khẩu root hoặc sửa xác thực để ép ví dụ.

### 11.3. Ghi đúng hai rule cho user demo

Quay về terminal A:

```bash
sudo tee /etc/security/limits.d/90-lablimits-demo.conf > /dev/null <<'EOF'
lablimits_demo soft nofile 2048
lablimits_demo hard nofile 4096
EOF

sudo chown root:root -- /etc/security/limits.d/90-lablimits-demo.conf
sudo chmod 0644 -- /etc/security/limits.d/90-lablimits-demo.conf
sudo cat /etc/security/limits.d/90-lablimits-demo.conf
```

Đối chiếu đúng user, item, hai loại soft/hard và điều kiện 2048 <= 4096. Các con số được chọn cho việc học, không phải cấu hình tối ưu của một sản phẩm.

Không có bước “reload limits daemon” vì đây không phải daemon tự cập nhật mọi tiến trình. Cần phiên mới đi qua module.

### 11.4. So phiên cũ với phiên mới

Trong terminal B vẫn đang là phiên cũ:

```bash
printf 'old_soft_after_config='
ulimit -S -n
printf 'old_hard_after_config='
ulimit -H -n
```

Mong đợi giữ giá trị baseline của phiên ấy. Nếu baseline tình cờ đã bằng 2048/4096, việc hai con số trùng không tự chứng minh cấu hình vừa được áp dụng vào PID cũ.

Mở terminal C của người quản trị và tạo **một phiên su login mới**:

```bash
sudo -- su --pty --login lablimits_demo
```

Trong shell mới:

```bash
id
printf 'new_session_pid=%s\n' "$BASHPID"
printf 'new_soft='
ulimit -S -n
printf 'new_hard='
ulimit -H -n
grep 'Max open files' /proc/"$BASHPID"/limits
```

Nếu PAM stack, nguồn cấu hình và các rule đúng dữ kiện, mong đợi soft 2048, hard 4096.

Nếu khác, không lập tức ghi thêm rule trùng:

- Phiên thật sự mới và đúng user chưa?
- Dịch vụ PAM nào được dùng, module có gọi nguồn mặc định không?
- Có rule khác theo user/group hoặc tùy chọn conf= không?
- Có lỗi áp dụng giới hạn được ghi trong log không?
- Profile hoặc ứng dụng có tự đặt lại sau khi PAM chạy không?
- Có ràng buộc môi trường/đặc quyền khiến giá trị không đặt được không?

Giữ terminal A quản trị để xem lại hoặc gỡ đúng file demo. Không tự chỉnh hàng loạt PAM hoặc restart các dịch vụ đăng nhập chỉ để đổi một item của tài khoản lab.

### 11.5. Gỡ cấu hình demo và kết thúc các phiên

Thoát các shell lablimits_demo bằng exit để trở lại tài khoản quản trị:

```bash
exit
```

Ở terminal A, đọc lại đúng tệp do bài tạo, rồi chỉ xóa tệp đó:

```bash
sudo cat /etc/security/limits.d/90-lablimits-demo.conf
sudo rm -- /etc/security/limits.d/90-lablimits-demo.conf
```

Đây là file demo đã được kiểm tra không có trước khi tạo. Không xóa thư mục limits.d hoặc các tệp khác.

Một phiên mới sau khi gỡ sẽ theo những chính sách còn lại của hệ thống; một phiên cũ chưa thoát không tự mất cặp limit đã nhận. Tài khoản/home lab được giữ để đối chiếu và chỉ dọn theo đúng danh sách đã tạo khi không còn cần.

## 12. Đối chiếu với một dịch vụ systemd thật

Phần này là quy trình chỉ đọc cho một unit bạn được phép quản trị, không phải lệnh áp dụng nguyên xi với tên giữ chỗ.

1. Xác định unit và PID chính đang chạy.
2. Đọc các thuộc tính Limit của unit.
3. Đọc limits thật của PID đó.
4. Đối chiếu launcher, cgroup và lần đời PID.

Ví dụ cú pháp:

```bash
systemctl show ten-dich-vu.service -p MainPID -p LimitNOFILE -p LimitNOFILESoft
ps -p PID_THAT -o pid,ppid,user,lstart,comm
cat /proc/PID_THAT/limits
```

Thay cả tên unit và PID_THAT bằng dữ kiện thật; nếu không có quyền đọc, ghi rõ phần bị giới hạn.

Nếu cần sửa unit trong một công việc được giao, chuẩn bị drop-in đúng phạm vi, ghi trạng thái trước, nạp lại cấu hình và tạo lần chạy mới theo quy trình dịch vụ. Đừng dùng kết quả ulimit của terminal để khẳng định daemon đã nhận cùng limit.

Với user service, kiểm tra cả user manager đã khởi chạy từ trước. Đặt một giới hạn lớn trong một phiên mới không tự vượt hard limit mà manager hiện tại đang giữ.

## 13. Năm tình huống phân tích

Các ca độc lập, là dữ kiện giả lập.

### Ca A — Soft thấp, hard đủ cao

Một ứng dụng có nofile soft 1.024, hard 4.096. Tải hợp lệ cần mở thêm FD và ứng dụng báo lỗi khi chạm soft.

Về mô hình quyền thông thường, tiến trình có thể nâng soft tới mức trong hard nếu thiết kế cho phép. Nhưng trước khi chọn số cần kiểm tra nhu cầu thật, FD đã mở, khả năng của ứng dụng và có rò rỉ không. Không có dữ kiện bắt buộc phải nâng trần toàn máy.

### Ca B — Đã sửa limits nhưng shell cũ không đổi

Rule user được ghi đúng và một phiên mới qua PAM nhận 2.048/4.096. Shell cũ giữ 1.024/4.096.

Đây là kết quả phù hợp với thời điểm áp dụng và kế thừa. Không cần coi shell cũ là lỗi hoặc chép thêm cùng rule vào profile để mọi nơi “trông giống nhau”.

### Ca C — Cùng UID chạm nproc dù chỉ thấy ít con

Một phiên có RLIMIT_NPROC soft 64. Tổng task thuộc real UID đó trên máy đã là 80 do những công việc khác; fork mới thất bại. Người dùng chỉ nhìn cây của terminal hiện tại và thấy ít tiến trình.

Không có mâu thuẫn: điều kiện tính theo real UID/thread, không chỉ số con của terminal. Hạ limit cũng không tự giết các task đang tồn tại. Cần xem đúng phạm vi và tránh thử nproc thấp trên UID dùng chung cho cả phiên desktop.

### Ca D — AS thấp nhưng RSS còn nhỏ

Một runtime muốn dành trước vùng địa chỉ lớn, RSS hiện chưa cao. RLIMIT_AS thấp làm mmap/cấp phát thất bại.

Kết quả có thể phù hợp vì AS không phải RSS. Nếu mục tiêu là kiểm soát RAM dịch vụ, cần cơ chế phù hợp và hiểu cách runtime cấp phát, không chỉ đổi giữa các mục tên “memory”.

### Ca E — Phiên mới đúng, service vẫn khác

Tài khoản thử qua PAM nhận nofile 2.048/4.096 nhưng một service của cùng tài khoản vẫn có giá trị khác do unit/manager khởi chạy.

Cùng username không tạo một cấu hình limit duy nhất cho mọi PID. Kiểm tra unit và limits của service, không kết luận PAM đã lỗi chỉ từ sự khác biệt này.

## 14. Chẩn đoán và chọn lớp sửa

| Triệu chứng | Điều cần xem |
| --- | --- |
| Cannot modify limit khi nâng soft | Soft yêu cầu có vượt hard hiện tại không? |
| Không nâng lại được hard đã hạ | Quyền và phạm vi tiến trình; có kế hoạch tạo phiên mới phù hợp không? |
| Ulimit ngoài terminal đã đúng nhưng app vẫn lỗi | Limits của đúng PID, FD usage, nguồn khởi chạy và lỗi thật |
| Too many open files | Nofile/FD của tiến trình hay giới hạn khác của toàn hệ thống? |
| Fork báo Resource temporarily unavailable | Nproc theo real UID/thread, giới hạn cgroup/task và điều kiện khác |
| Limits.d không có hiệu lực | Đúng phiên mới, PAM stack, conf=, rule, đơn vị và profile chưa? |
| Daemon-reload rồi PID vẫn giữ limit cũ | Cấu hình khởi chạy không tự sửa tiến trình đang sống |
| Ulimit -v làm ứng dụng lỗi dù RAM còn | Address space và mô hình cấp phát, không đồng nhất với RAM resident |
| Cpu limit không ngắt một lệnh ngủ sau số giây tương ứng | CPU time khác thời gian đồng hồ |
| Bản lab mở được ít hơn 32 FD mới | FD đã có và dải descriptor động của Bash, không phải 32 lượt mở thêm |
| Root/container không đặt được giới hạn | Capability và namespace, trần kernel hoặc lớp quản lý khác |
| Limit quá cao nhưng ứng dụng vẫn không hỗ trợ | Cách ứng dụng dùng FD/API và ràng buộc riêng, chẳng hạn select |

Khi thu thập bằng chứng, ghi ít nhất:

```text
Máy và ngữ cảnh: host/container, phiên PAM hoặc service
Thời điểm:
PID, user, lstart và launcher:
Resource đang điều tra:
Soft/hard thật của PID, kèm đơn vị:
Mức sử dụng/hoạt động gây lỗi:
Thông báo lỗi:
Nguồn cấu hình dự định:
Phiên/PID được tạo trước hay sau thay đổi:
Kết luận được hỗ trợ:
Kế hoạch khôi phục và điều chưa biết:
```

Đừng tăng mọi giới hạn thành unlimited để chữa một lỗi chưa xác định. Các limit bảo vệ những phạm vi khác nhau; việc nới một giới hạn có thể chỉ chuyển điểm lỗi sang RAM, kernel hoặc hệ thống phụ khác.

## 15. Bài tập tự kiểm tra

Hãy trả lời trước phần đối chiếu. Các câu độc lập.

### Bài 1 — Soft và hard

Một shell có nofile soft 256, hard 4.096. User thường muốn đặt soft 2.048, rồi muốn đặt hard 8.192.

Yêu cầu nào có thể hợp lệ theo mô hình quyền thông thường? Cần phân biệt gì trước khi thực hiện?

### Bài 2 — Bỏ cờ chọn loại

Bạn chạy Bash ulimit để đặt nofile 128 mà không có -S hoặc -H trong terminal chính, sau đó không nâng lại được.

Vì sao điều này có thể xảy ra? Cách thử an toàn hơn trong bài là gì?

### Bài 3 — Đúng PID trong subshell

Bên trong dấu ngoặc Bash, bạn đổi soft nofile rồi đọc /proc/$$/limits và thấy giá trị giống shell ngoài.

Có thể bạn đang đọc nhầm PID không? Biến nào giúp quan sát chính Bash subshell?

### Bài 4 — Giới hạn CPU

Một tiến trình ngủ ba giây có CPU limit một giây CPU và không dùng CPU đáng kể.

Có bắt buộc nó bị dừng sau một giây đồng hồ không? Nếu ứng dụng nhiều thread cùng dùng CPU, đồng hồ thực và CPU time có còn tăng cùng tốc độ không?

### Bài 5 — PAM và service

Bạn sửa limits.d cho user, tạo phiên su mới đúng đường PAM và thấy giá trị mong đợi. Một systemd service đã chạy trước đó vẫn có limit cũ.

Nêu hai lý do chưa thể gọi đó là cấu hình limits sai.

### Bài 6 — Nproc không là số con riêng

Một user có nhiều task từ các phiên khác nhau. Trong một terminal chỉ có hai con nhưng fork bị lỗi khi giới hạn nproc thấp.

Vì sao chỉ nhìn pstree của terminal chưa đủ? Root có luôn là đối tượng phù hợp để kiểm tra tính thực thi của nproc không?

### Bài 7 — Đơn vị không giống nhau

Bạn muốn CPU limit một phút. Hãy so giá trị trong Bash ulimit -t với item cpu của limits.conf. Có nên sao chép nguyên con số giữa hai giao diện không?

### Bài 8 — Nofile cao để chữa rò rỉ

Số FD của ứng dụng tăng đều qua nhiều giờ mà không giảm tương ứng. Một người đề nghị chỉ tăng soft/hard thật lớn.

Nêu dữ kiện cần xác minh để phân biệt nhu cầu tải hợp lệ với rò rỉ, và giới hạn của việc chỉ nới limit.

## 16. Gợi ý đối chiếu

**Bài 1.** Nâng soft lên 2.048 có thể được phép vì không vượt hard 4.096; nâng hard lên 8.192 thường cần đặc quyền phù hợp. Phải đọc trạng thái thật và biết thay đổi đặt ở shell/PID nào, không tự áp cho mọi hậu duệ đang có.

**Bài 2.** Bash có thể đặt cả soft và hard khi không chọn loại; hard 128 đã bị hạ và user không tự nâng lại được. Dùng -S tường minh hoặc một subshell/tiến trình lab riêng có vòng đời rõ ràng.

**Bài 3.** Có. Trong Bash subshell, $$ vẫn có thể chỉ shell gốc. Dùng BASHPID tại đúng nơi và mở /proc theo số ấy; đồng thời tránh một command substitution làm đổi ngữ cảnh mà bạn không để ý.

**Bài 4.** Không bắt buộc. RLIMIT_CPU đo CPU time, không phải timeout đồng hồ. Nhiều thread có thể tích lũy CPU trên nhiều CPU, còn tác vụ chờ có thể tồn tại lâu với CPU time thấp.

**Bài 5.** Rule PAM không tự sửa PID đã sống; service systemd còn có nguồn khởi chạy/unit/manager riêng. Kiểm tra đúng PID và cấu hình unit, không lấy một phiên user làm đại diện cho mọi tiến trình cùng user.

**Bài 6.** RLIMIT_NPROC liên quan tổng task/thread theo real UID, không chỉ cây con của một terminal. Root và một số capability có ngoại lệ thực thi, nên phép thử bằng root không đại diện user thường.

**Bài 7.** Bash -t dùng giây nên một phút là 60; limits.conf cpu dùng phút nên dữ kiện tương ứng là 1. Không sao chép nguyên số giữa các giao diện khi đơn vị khác.

**Bài 8.** Theo dõi FD theo thời gian, loại FD, tải/connection đồng thời và các đường đóng tài nguyên. Nới limit có thể cần cho tải hợp lệ nhưng với rò rỉ chỉ trì hoãn lỗi và tăng mức tài nguyên có thể bị chiếm; phải xử lý nguyên nhân cùng thiết kế bảo vệ.

## 17. Tiêu chí hoàn thành

Bạn đạt mục tiêu khi có thể trình bày:

- Soft/hard ban đầu và sau lab, chứng minh shell ngoài giữ trạng thái.
- Một ví dụ nâng soft trong hard và một ví dụ không tự nâng lại hard trong phạm vi thử riêng.
- Kết quả nofile với vòng lặp mở FD hữu hạn, giải thích số lần mở mới không bằng nguyên giá trị limit.
- Sự khác nhau giữa limits của shell hiện tại, giới hạn kế thừa của con và limits của PID thật.
- Nếu làm phần PAM, rule riêng cho user demo, phiên cũ/phiên mới và trạng thái đã gỡ file cấu hình demo.
- Phạm vi khác nhau của nofile, CPU time, address space, nproc và kiểm soát cgroup/systemd.

Tra cứu bằng `help ulimit`, `man 2 getrlimit`, `man prlimit`, `man limits.conf`, `man pam_limits` và `man systemd.exec` theo phiên bản máy. Khi xử lý lỗi thật, xác định đúng tài nguyên, đơn vị, PID và đường khởi tạo trước khi quyết định nới hoặc hạ một giới hạn.
