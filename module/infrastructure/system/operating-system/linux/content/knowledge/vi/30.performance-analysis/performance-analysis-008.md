# Xác định giới hạn file descriptor, tiến trình và kết nối

## Mục tiêu và phạm vi

Một dịch vụ có thể không nhận thêm khách dù CPU còn rảnh và RAM chưa đầy. Nguyên nhân có thể là hết chỗ trong bảng file descriptor, chạm giới hạn tạo luồng hoặc đầy hàng đợi kết nối. Những trường hợp này cần đo đúng **đối tượng, phạm vi và thời điểm**, không chỉ xem phần trăm CPU.

Sau bài học, bạn có thể:

- Đọc giới hạn thực tế của tiến trình Linux đang phục vụ yêu cầu.
- Phân biệt giới hạn của một tiến trình, một tài khoản, một cgroup và toàn máy.
- Phân biệt socket đã nhận, kết nối đang chờ nhận, cổng nguồn tạm thời và bảng theo dõi kết nối.
- Dùng bằng chứng để chọn thay đổi nhỏ, có kiểm chứng và có đường quay lại.

Môi trường thực hành là Ubuntu dùng Bash và systemd. Phần cgroup bên dưới giả định **cgroup v2**, quan sát từ máy chủ. Các tên dịch vụ, PID và kết quả minh họa đều là dữ liệu giả lập, không phải số đo trên máy của bạn. Chỉ thay đổi cấu hình trong máy lab hoặc theo quy trình vận hành đã được phê duyệt.

## 1. Bắt đầu từ lỗi, không bắt đầu từ việc tăng giới hạn

Ghi lại thời điểm, tên dịch vụ, PID phát sinh lỗi, thao tác thất bại và mã lỗi nếu ứng dụng cung cấp.

| Bằng chứng | Nhánh cần kiểm tra trước | Điều chưa thể kết luận |
|---|---|---|
| `open()` hoặc `accept()` báo `EMFILE` | File descriptor của tiến trình gây lỗi | Chưa chứng minh toàn máy hết file handle |
| `open()` hoặc `accept()` báo `ENFILE` | File handle ở mức hệ thống | Không giải quyết bằng cách chỉ đổi shell hiện tại |
| `fork()` báo `EAGAIN` | Giới hạn task: UID, cgroup, kernel | Không đồng nghĩa riêng `LimitNPROC` quá nhỏ |
| `connect()` báo `EADDRNOTAVAIL` khi tự chọn cổng nguồn | Cổng nguồn tạm thời và địa chỉ nguồn | Không đồng nghĩa máy chủ đích hết socket |
| Khách timeout, hàng đợi nghe thường xuyên đầy | Tốc độ nhận kết nối, hàng đợi và tình trạng ứng dụng | Một lần timeout chưa chứng minh backlog là nguyên nhân |

Đối chiếu mã lỗi với **lời gọi hệ thống tương ứng**. Ví dụ, `EAGAIN` từ một thao tác I/O không chặn có ý nghĩa khác `EAGAIN` từ `fork()`. Thông báo chung như “Resource temporarily unavailable” chưa đủ để chọn thông số cần sửa. Xem [open(2)](https://man7.org/linux/man-pages/man2/open.2.html), [accept(2)](https://man7.org/linux/man-pages/man2/accept.2.html) và [fork(2)](https://www.man7.org/linux/man-pages/man2/fork.2.html).

Một biên bản chẩn đoán hữu ích có dạng:

~~~text
Dịch vụ / PID / UID / cgroup / network namespace
Thời điểm và mức tải
Thao tác thất bại + mã lỗi
Mức đang dùng / giới hạn có hiệu lực
Bằng chứng loại trừ các nhánh khác
Thay đổi đề xuất + cách xác minh + cách hoàn tác
~~~

## 2. Chọn đúng tiến trình và ngữ cảnh đo

Thay `api-demo.service` bằng dịch vụ có thật trong máy lab:

~~~bash
unit=api-demo.service
systemctl status "$unit" --no-pager
systemctl show "$unit" -p MainPID -p ControlGroup
pid=$(systemctl show "$unit" -p MainPID --value)

# Chỉ tiếp tục khi đây là PID đang tồn tại của dịch vụ cần đo.
if [[ "$pid" =~ ^[1-9][0-9]*$ ]] && [[ -d "/proc/$pid" ]]; then
    ps -p "$pid" -o pid,ppid,ruid,euid,nlwp,comm
else
    printf 'Dịch vụ chưa có MainPID hợp lệ; cần xác định lại PID.\n'
fi
~~~

Các lệnh sau chỉ áp dụng khi kiểm tra trên đã thành công. `MainPID` có thể là tiến trình quản lý, trong khi worker mới giữ socket và báo lỗi. Với dịch vụ nhiều worker, cần đo từng PID liên quan, không cộng số FD rồi so với giới hạn của một PID. Sau restart, lấy lại PID; không tái sử dụng biến cũ. `systemctl show` hỗ trợ đọc thuộc tính unit, còn `status` giúp xem cây tiến trình và trạng thái hiện tại. Xem [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Đối với container hoặc dịch vụ có mạng riêng, số socket nhìn từ host có thể khác số socket ứng dụng nhìn thấy:

~~~bash
readlink /proc/self/ns/net
sudo readlink "/proc/$pid/ns/net"

# Nếu khác network namespace, quan sát socket trong namespace của ứng dụng:
sudo nsenter -t "$pid" -n ss -s
~~~

Chỉ thêm `-n` để vào network namespace cần quan sát, không mở shell quản trị không cần thiết. Các lệnh `ss`, `nstat` và sysctl mạng bên dưới cũng cần chạy trong đúng ngữ cảnh đó. Phần cgroup cần góc nhìn host đầy đủ để thấy giới hạn của các nhóm cha. Xem [nsenter(1)](https://www.man7.org/linux/man-pages/man1/nsenter.1.html).

## 3. File descriptor: tiến trình còn mở thêm được gì?

### 3.1. FD không chỉ đại diện cho tệp trên đĩa

File descriptor, viết tắt FD, là số nguyên mà tiến trình dùng để tham chiếu một tài nguyên đang mở. Socket, pipe, tệp log và các đối tượng như eventfd, epoll cũng có thể chiếm FD. Thư mục `/proc/PID/fd` có một mục cho mỗi descriptor; liên kết có thể trỏ tới đường dẫn, `socket:[inode]`, `pipe:[inode]` hoặc `anon_inode:...`. Xem [proc_pid_fd(5)](https://www.man7.org/linux/man-pages/man5/proc_pid_fd.5.html).

Khi `accept()` thành công, ứng dụng nhận một FD mới cho socket kết nối; socket nghe vẫn tồn tại riêng. Vì vậy, một cổng nghe không giới hạn dịch vụ ở một khách. Xem [accept(2)](https://man7.org/linux/man-pages/man2/accept.2.html).

### 3.2. Soft limit, hard limit và giới hạn thực tế

`RLIMIT_NOFILE` đặt cận trên cho số hiệu FD có thể cấp: nếu giá trị là 1024, các số hiệu được cấp mới phải nhỏ hơn 1024. Soft limit là mức kernel thực thi; hard limit là trần mà tiến trình không đặc quyền có thể tự nâng soft limit tới. Tiến trình không đặc quyền không được tự nâng hard limit. Xem [getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html).

Đọc giới hạn của **PID đích**:

~~~bash
cat "/proc/$pid/limits"
sudo prlimit --pid "$pid" --nofile --nproc
~~~

`/proc/PID/limits` hiển thị soft, hard và đơn vị. Với `prlimit`, không truyền `=giá_trị` nghĩa là đọc, không sửa giới hạn. Xem [proc_pid_limits(5)](https://man7.org/linux/man-pages/man5/proc_pid_limits.5.html) và [prlimit(1)](https://man7.org/linux/man-pages/man1/prlimit.1.html).

Trong Bash, các lệnh sau chỉ mô tả **shell hiện tại**:

~~~bash
ulimit -Sn
ulimit -Hn
ulimit -Su
ulimit -Hu
~~~

Đừng dùng kết quả này làm bằng chứng rằng một dịch vụ đang chạy có cùng giới hạn. Hãy lấy `/proc/PID/limits` làm điểm đối chiếu cuối cùng.

### 3.3. Đếm và phân loại FD đang mở

~~~bash
# Một dấu chấm cho mỗi liên kết FD, rồi đếm ký tự.
sudo find "/proc/$pid/fd" -mindepth 1 -maxdepth 1 -type l -printf '.' | wc -c

# Xem một mẫu để biết tài nguyên nào đang chiếm FD.
sudo ls -l "/proc/$pid/fd" | head -n 25
~~~

Đây là ảnh chụp gần đúng vì tiến trình vẫn mở và đóng FD trong lúc đọc. Nếu có lỗi quyền truy cập hoặc PID biến mất, số đếm không đáng tin; **không diễn giải kết quả 0 là không có FD**. Đường dẫn tệp và địa chỉ socket có thể là thông tin nội bộ, cần che trước khi chia sẻ.

Những bẫy thường gặp:

- Một dòng của `lsof` không luôn tương ứng một FD số; có thể là thư mục làm việc hoặc vùng ánh xạ.
- `FDSize` trong trạng thái tiến trình không phải số FD đang mở.
- Cùng một tệp có thể được mở nhiều lần. Ngược lại, descriptor được nhân bản hoặc kế thừa có thể tham chiếu cùng một open file description.
- Số FD và số kết nối TCP không bằng nhau: còn có log, pipe, socket Unix, UDP và FD nội bộ.

Sự khác biệt giữa FD và open file description được mô tả trong [open(2)](https://man7.org/linux/man-pages/man2/open.2.html).

Lấy mẫu ở tải bình thường, tải cao và sau khi tải giảm. Nếu FD không trở về vùng nền mà tăng qua nhiều chu kỳ, cần điều tra vòng đời tài nguyên hoặc pool. Một ảnh chụp cao đơn lẻ chưa chứng minh rò rỉ.

### 3.4. Phân biệt giới hạn một PID với giới hạn toàn máy

~~~bash
sysctl fs.nr_open fs.file-max
cat /proc/sys/fs/file-nr
~~~

| Giá trị | Cách hiểu |
|---|---|
| `fs.nr_open` | Trần kernel cho cấu hình `RLIMIT_NOFILE` |
| `fs.file-max` | Giới hạn file handle ở mức hệ thống |
| `file-nr`, trường 1 | File handle đã cấp phát |
| `file-nr`, trường 2 | Đã cấp phát nhưng chưa dùng; Linux hiện đại thường báo 0 |
| `file-nr`, trường 3 | Mức tối đa |

Ví dụ `8000 0 1000000` không có nghĩa máy đã hết tài nguyên vì trường thứ hai bằng 0. Cũng không dùng tổng FD của mọi PID để thay thế trường thứ nhất. Khi kernel chạm `file-max`, có thể thấy thông báo `VFS: file-max limit ... reached` trong log. Xem [tài liệu sysctl fs của kernel](https://docs.kernel.org/admin-guide/sysctl/fs.html).

Nếu lỗi là `EMFILE` của một worker trong khi file handle toàn máy còn xa trần, tăng `fs.file-max` không giải quyết đúng nút thắt.

## 4. Giới hạn tiến trình thực chất còn liên quan đến luồng

### 4.1. Đếm theo real UID, không chỉ theo PID

Trên Linux, `RLIMIT_NPROC` liên quan đến tổng tiến trình/luồng của **real UID**. Hai dịch vụ dùng chung tài khoản có thể cùng tiêu thụ ngân sách đó. Một ứng dụng chỉ có một PID nhưng hàng trăm luồng vẫn có thể gặp giới hạn tạo task. `fork()` cũng có thể thất bại do `kernel.threads-max`, `kernel.pid_max` hoặc `pids.max` của cgroup; `ENOMEM` lại hướng tới vấn đề cấp phát bộ nhớ. Xem [fork(2)](https://www.man7.org/linux/man-pages/man2/fork.2.html).

~~~bash
ps -p "$pid" -o pid,ruid,euid,nlwp,comm

ruid=$(awk '/^Uid:/ {print $2}' "/proc/$pid/status")
# -U chọn real UID; -L hiển thị từng luồng; bỏ header trước khi đếm.
ps -U "$ruid" -L -o lwp= | wc -l

# Tìm các tiến trình có nhiều luồng trên host.
ps -e -o pid,ppid,ruid,nlwp,comm --sort=-nlwp | head -n 15

sysctl kernel.threads-max kernel.pid_max
~~~

`NLWP` cho biết số luồng của tiến trình; `-U` và `-u` không đồng nghĩa: `-u` chọn effective UID. Xem [ps(1)](https://man7.org/linux/man-pages/man1/ps.1.html).

`RLIMIT_NPROC` không được thực thi với tiến trình có real UID 0 hoặc có `CAP_SYS_ADMIN`/`CAP_SYS_RESOURCE`. Chạy lại ứng dụng bằng `sudo` có thể che mất giới hạn cần chẩn đoán, không phải cách sửa. Xem [getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html).

Không lấy PID lớn nhất đang thấy làm số task đang dùng. `pid_max` mô tả không gian số định danh, không phải phép đo tổng tiến trình hiện tại. Các lệnh tạo tiến trình cũng có thể thất bại khi máy gần cạn task; không chạy vòng lặp tạo thêm tải để “chứng minh” trên máy thật.

### 4.2. systemd và cgroup có thể chặn trước giới hạn UID

~~~bash
systemctl show "$unit" \
    -p TasksCurrent -p TasksMax -p LimitNPROC -p ControlGroup
stat -fc %T /sys/fs/cgroup
cat "/proc/$pid/cgroup"
~~~

`TasksMax=` giới hạn task của unit qua bộ điều khiển pids; mỗi luồng được tính riêng. Vì vậy, `TasksCurrent=512` và `TasksMax=512` đáng chú ý ngay cả khi chỉ có vài PID. Xem [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html).

Nếu `stat` trả về `cgroup2fs`, trên host có thể lấy đường dẫn nhóm thực tế của PID:

~~~bash
cg=$(awk -F: '$1 == "0" {print $3}' "/proc/$pid/cgroup")
# Chỉ chạy phần dưới sau khi đã xác nhận cg là đường dẫn cgroup v2 đúng.
dir="/sys/fs/cgroup$cg"
while [[ "$dir" != /sys/fs/cgroup && "$dir" != / ]]; do
    printf '\n%s\n' "$dir"
    for f in pids.current pids.max pids.events; do
        if [[ -r "$dir/$f" ]]; then
            printf '%s: ' "$f"
            cat "$dir/$f"
        fi
    done
    dir=${dir%/*}
done
~~~

Đọc cả các nhóm cha vì task mới phải thỏa mọi giới hạn trên nhánh:

- `pids.current`: task hiện tại của nhóm và hậu duệ.
- `pids.max`: giới hạn, hoặc `max` nếu không đặt trần tại tầng đó.
- Trường `max` trong `pids.events`: bộ đếm sự kiện chạm giới hạn; so hai thời điểm, không chỉ nhìn tổng tích lũy.
- Nhóm con còn chỗ chưa đủ nếu nhóm cha đã đầy.

Có thể gặp `pids.current > pids.max` sau thao tác quản trị như hạ giới hạn; kernel không tự giết task đang có chỉ để ép số đếm xuống. Xem [bộ điều khiển PID của cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html#pid).

Nếu hệ thống dùng cgroup v1/hybrid, không áp dụng máy móc đường dẫn trên. Với container, giới hạn cha có thể chỉ thấy từ host hoặc công cụ quản lý container.

## 5. “Giới hạn kết nối” là nhiều giới hạn khác nhau

### 5.1. Socket đã nhận khác hàng đợi chờ nhận

Luồng nhận kết nối TCP có thể hình dung như sau:

~~~text
Khách kết nối
    → yêu cầu đang bắt tay
    → kết nối hoàn tất, chờ accept()
    → ứng dụng accept() thành công, nhận FD mới
    → xử lý và đóng/tái sử dụng kết nối
~~~

`listen(backlog)` trên Linux giới hạn hàng đợi kết nối đã hoàn tất nhưng chưa được ứng dụng nhận. Giá trị backlog ứng dụng yêu cầu bị chặn bởi `net.core.somaxconn`. Hàng yêu cầu chưa hoàn tất bắt tay liên quan đến `tcp_max_syn_backlog`; khi dùng SYN cookies, không thể diễn giải cơ chế đó như một hàng đợi thông thường. Không thông số nào trong số này là trần tổng kết nối đã phục vụ. Xem [listen(2)](https://www.man7.org/linux/man-pages/man2/listen.2.html).

~~~bash
sudo ss -lntp 'sport = :8080'
ss -Hnt state established '( sport = :8080 )' | wc -l
ss -Hnt state syn-recv '( sport = :8080 )' | wc -l
ss -Hnt state close-wait '( sport = :8080 )' | wc -l
ss -s
sysctl net.core.somaxconn net.ipv4.tcp_max_syn_backlog
~~~

Với dòng **TCP LISTEN**, `Recv-Q` là số kết nối đang chờ `accept()`; `Send-Q` cho biết mức backlog được báo cho listener. Đừng đọc chúng như số byte của socket đang truyền dữ liệu. Nếu có nhiều listener hoặc `SO_REUSEPORT`, xem từng dòng. Ý nghĩa hàng đợi của socket nghe được mô tả trong [sock_diag(7)](https://man7.org/linux/man-pages/man7/sock_diag.7.html).

Các tùy chọn `-n`, `-t`, `-l`, `-p`, `-H` lần lượt giúp giữ địa chỉ dạng số, chọn TCP, chọn listener, hiển thị tiến trình và bỏ header. Bộ lọc cổng ở ví dụ chỉ đếm phía có cổng nguồn cục bộ 8080, không phải tất cả socket của dịch vụ. Xem [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html).

Bổ sung bộ đếm theo thời gian:

~~~bash
date -Is
nstat -asz TcpExtListenOverflows TcpExtListenDrops
# Lặp lại sau một khoảng đo phù hợp và tự tính chênh lệch.
~~~

`-a` lấy giá trị tuyệt đối, `-s` không cập nhật lịch sử riêng của công cụ, `-z` hiện cả giá trị 0. Như vậy hai người cùng đo ít làm ảnh hưởng cách tính của nhau. Các bộ đếm này thuộc network namespace, không gắn riêng với PID hay cổng 8080. Xem [nstat(8)](https://www.man7.org/linux/man-pages/man8/nstat.8.html).

Hàng đợi gần đầy liên tục và bộ đếm tăng là lý do để điều tra. Tuy nhiên, ứng dụng hết FD, worker bị chặn ở backend hoặc xử lý chậm đều có thể làm hàng đợi tích tụ. Tăng backlog chỉ chứa thêm phần chờ, không làm ứng dụng xử lý nhanh hơn.

### 5.2. Cổng tạm thời chủ yếu cần xét khi mở kết nối đi ra

~~~bash
sysctl net.ipv4.ip_local_port_range net.ipv4.ip_local_reserved_ports
ss -Hnt state time-wait | wc -l
~~~

Nếu máy lab có dải `32768 60999`, số cổng trong dải là:

~~~text
60999 - 32768 + 1 = 28232
~~~

Cần xét các cổng bị dành riêng trong dải đó. Đây không phải công thức “máy chỉ có 28232 kết nối TCP”: còn phụ thuộc địa chỉ nguồn/đích, cổng đích, cách bind và trạng thái TCP. Phạm vi tự chọn và danh sách dành riêng được mô tả trong [IP sysctl của kernel](https://docs.kernel.org/networking/ip-sysctl.html#ip-variables).

`connect()` trên socket Internet chưa bind có thể trả `EADDRNOTAVAIL` khi không cấp được cổng tạm thời. Khi thấy lỗi này, kiểm tra thêm địa chỉ nguồn ứng dụng dùng, đích kết nối và cách tạo kết nối, không chỉ đếm mọi socket trên host. Xem [connect(2)](https://www.man7.org/linux/man-pages/man2/connect.2.html).

Nhiều `TIME_WAIT` có thể phản ánh nhiều kết nối ngắn, không tự chứng minh rò FD. Socket TCP có thể tiếp tục tồn tại trong kernel sau khi không còn FD người dùng; trạng thái `CLOSE_WAIT` kéo dài lại đáng kiểm tra việc ứng dụng đóng kết nối. Đối chiếu vòng đời TCP thay vì coi mọi dòng `ss` là một FD còn mở. Xem [tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html).

Ưu tiên xem khả năng tái sử dụng kết nối và giới hạn pool. Không tùy tiện đổi các cơ chế tái sử dụng TCP hay timeout chỉ để làm số `TIME_WAIT` nhỏ đi.

### 5.3. Conntrack không phải bảng FD của ứng dụng

Trên máy có firewall stateful, NAT hoặc vai trò gateway, kiểm tra thêm:

~~~bash
sysctl net.netfilter.nf_conntrack_count net.netfilter.nf_conntrack_max
sudo journalctl -k -b --no-pager | grep -i 'nf_conntrack.*table full'
~~~

`nf_conntrack_count` là số flow entry đã cấp; `nf_conntrack_max` là giới hạn entry. Không quy đổi trực tiếp số này thành số FD hoặc số khách của một dịch vụ. Xem [tài liệu conntrack của kernel](https://docs.kernel.org/networking/nf_conntrack-sysctl.html).

Nếu các khóa không tồn tại, ghi nhận conntrack chưa sẵn có trong ngữ cảnh đang quan sát; không tự nạp module chỉ để làm lệnh hết lỗi. Nếu sự cố ở thiết bị NAT ngoài máy ứng dụng, số đo tại ứng dụng không thay cho số đo trên thiết bị đó.

Cuối cùng, kiểm tra giới hạn do ứng dụng đặt: worker, connection pool, số khách, hàng đợi công việc hoặc quota ở proxy/load balancer. Hạn mức hệ điều hành cao không vô hiệu hóa giới hạn riêng của phần mềm.

## 6. Ví dụ có lời giải: CPU rảnh nhưng accept() báo EMFILE

### 6.1. Dữ kiện để tự phân tích

Một dịch vụ giả lập `api-demo.service` chạy trên Ubuntu, có một tiến trình giữ toàn bộ socket, PID 4120. Dịch vụ dùng `epoll`, không dùng `select()`, cùng network namespace với host. Không có lỗi tạo task.

Trong cùng phút xảy ra lỗi, thu được:

| Dữ kiện | Giá trị giả lập |
|---|---|
| Log PID 4120 | `accept() failed: EMFILE` |
| `Max open files` của PID | Soft 1024, hard 65536 |
| FD sau đỉnh tải | 1018 |
| Phân loại 1018 FD | 98 FD nền, 600 socket khách, 320 socket upstream |
| `fs.nr_open` | 1048576 |
| `file-nr` | `8000 0 1000000` |
| `TasksCurrent / TasksMax` | 64 / 512; nhóm cha cũng còn dư |
| Task toàn real UID / soft NPROC | 80 / 4096 |
| Listener 8080 | `Recv-Q=120`, `Send-Q=128` |
| `TcpExtListenOverflows` | Tăng 45 trong khoảng đo 60 giây của namespace |
| CPU và RAM | Chưa có dấu hiệu bão hòa |

Đề bài:

1. Giới hạn nào có bằng chứng trực tiếp nhất?
2. Vì sao hàng đợi nghe đông không đủ để chọn tăng `somaxconn`?
3. Nếu mục tiêu mới là 1000 socket khách, tối đa 400 socket upstream và 100 FD nền, cần ngân sách FD bao nhiêu nếu thêm 25% dự phòng?
4. Sau thay đổi, cần xác minh gì ngoài việc dịch vụ khởi động được?

### 6.2. Tự đối chiếu: lập luận và tính toán

**Nút thắt có bằng chứng trực tiếp là FD của PID 4120.** Mã `EMFILE` khớp nhánh đó. Tại lần chụp sau đỉnh, tiến trình dùng:

~~~text
98 + 600 + 320 = 1018 FD
1018 / 1024 × 100 ≈ 99,41%
~~~

Ảnh chụp còn 6 vị trí theo phép trừ đơn giản không mâu thuẫn với lỗi ở đỉnh: một số kết nối đã đóng trước khi đo. Phép trừ này là chỉ báo dung lượng, không bảo đảm mọi lần cấp FD tiếp theo sẽ thành công.

Ngược lại, file handle toàn máy mới ở khoảng `8000 / 1000000 = 0,8%`. Không có bằng chứng chạm giới hạn task. Chưa có lý do tăng `fs.file-max`, `TasksMax` hoặc `LimitNPROC`.

Hàng đợi 120/128 phù hợp với khả năng ứng dụng không nhận kịp kết nối vì thiếu FD, nhưng đây là **suy luận cần kiểm chứng sau khắc phục**. Bộ đếm namespace tăng cũng không tự chỉ đích danh listener 8080.

Ngân sách mục tiêu:

~~~text
FD cơ sở = 1000 + 400 + 100 = 1500
Có dự phòng 25% = 1500 × 1,25 = 1875
Mức soft thử nghiệm đề xuất = 2048
Giữ hard hiện có = 65536
~~~

2048 là lựa chọn cho dữ kiện này, không phải cấu hình chuẩn cho mọi dịch vụ. Tăng FD không cấp sẵn đủ RAM, không đảm bảo backend chịu được tải và không chữa rò tài nguyên.

### 6.3. Chọn đúng nơi cấu hình

Với system service, dùng cấu hình unit. `LimitNOFILE=` chấp nhận một giá trị cho cả soft/hard hoặc cặp `soft:hard`. `LimitNPROC` không tương đương `TasksMax`; systemd khuyến nghị dùng điều khiển task của unit khi muốn giới hạn dịch vụ như một nhóm. Xem [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html).

Trong **máy lab của ví dụ**, tạo drop-in riêng:

~~~text
/etc/systemd/system/api-demo.service.d/40-capacity-lab.conf
~~~

Nội dung:

~~~ini
[Service]
LimitNOFILE=2048:65536
~~~

Trước khi ghi, kiểm tra đường dẫn này chưa có cấu hình của người khác; nếu đã có, lưu và xem lại nội dung thay vì ghi đè. Sau khi lưu thay đổi đã được chấp thuận:

~~~bash
sudo systemctl daemon-reload
# Restart có thể ngắt kết nối; thực hiện trong cửa sổ bảo trì/lab.
sudo systemctl restart "$unit"

pid=$(systemctl show "$unit" -p MainPID --value)
systemctl status "$unit" --no-pager
sudo prlimit --pid "$pid" --nofile
~~~

Chỉ tiếp tục đọc PID mới nếu nó hợp lệ như bước đầu. `daemon-reload` không tự thay giới hạn của tiến trình đã chạy; cần xác minh trên tiến trình mới. Nếu ứng dụng tự hạ giới hạn khi khởi động, cấu hình unit không thay thế được việc kiểm tra `/proc/PID/limits`. Cách nạp lại unit và restart được mô tả trong [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Không nâng soft limit vượt 1024 cho phần mềm cũ một cách mù quáng. Giao diện `select()` với `fd_set` trên Linux bị giới hạn số hiệu FD nhỏ hơn 1024; ứng dụng dùng `poll` hoặc `epoll` không có giới hạn đó. Xem [select(2)](https://www.man7.org/linux/man-pages/man2/select.2.html).

Đối với phiên đăng nhập qua PAM, `/etc/security/limits.conf` và `limits.d/*.conf` có thể là nơi cấu hình, nếu luồng đăng nhập dùng `pam_limits`. Đừng sửa chúng rồi mặc định system service sẽ nhận giá trị mới; chúng điều chỉnh phiên đăng nhập. Xem [limits.conf(5)](https://man7.org/linux/man-pages/man5/limits.conf.5.html).

### 6.4. Tiêu chí xác minh và hoàn tác

Phát lại tải đã được cho phép, tăng dần tới mục tiêu. So trước/sau trong khoảng đo tương đương:

- PID thực tế có soft/hard `2048/65536`.
- Không còn `EMFILE` ở mức tải mục tiêu.
- FD đạt vùng ổn định và giảm khi tải giảm.
- Hàng đợi nghe không tích tụ kéo dài; xem chênh lệch bộ đếm, không yêu cầu tổng tích lũy trở về 0.
- Tỷ lệ lỗi và độ trễ đáp ứng mục tiêu.
- Bộ nhớ, số task và pool upstream không trở thành nút thắt kế tiếp.

Nếu không cải thiện, giữ bằng chứng và quay lại giả thuyết, không tiếp tục tăng mọi giới hạn. Để hoàn tác drop-in **chỉ do bài lab này tạo**, xóa đúng `40-capacity-lab.conf`, chạy `daemon-reload`, restart có kiểm soát và đọc lại giới hạn của PID mới. Không dùng thao tác hoàn nguyên toàn bộ unit vì có thể xóa các tùy chỉnh không liên quan.

## 7. Checklist kết luận sự cố

Trước khi nói “Linux thiếu tài nguyên”, hãy trả lời được:

1. PID nào thất bại, thao tác nào thất bại, mã lỗi gì và vào lúc nào?
2. Giới hạn đọc từ shell hay từ đúng PID?
3. FD có đang sát soft limit, và loại tài nguyên nào chiếm phần lớn?
4. Nếu tạo task thất bại: real UID, cgroup và các nhóm cha có còn dư không?
5. Nếu kết nối thất bại: đang thiếu FD, đầy hàng chờ nhận, thiếu cổng nguồn, đầy conntrack hay chạm giới hạn ứng dụng?
6. Số đo có cùng namespace và cùng khoảng thời gian với lỗi không?
7. Thay đổi có ngân sách tính toán, kiểm tra tương thích, tiêu chí thành công và cách hoàn tác không?

**Nguyên tắc chốt:** đo giới hạn có hiệu lực trên đối tượng gặp lỗi, ghép số đo với bằng chứng cùng thời điểm, rồi chỉ thay đổi tầng đã xác định. Một con số lớn hơn không thay cho một chẩn đoán đúng.

