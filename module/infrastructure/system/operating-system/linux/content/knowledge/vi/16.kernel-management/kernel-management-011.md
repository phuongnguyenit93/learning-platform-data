# Đọc /proc, /sys và thông báo kernel bằng dmesg

Khi Linux chậm, một thiết bị không hoạt động hoặc driver phát sinh lỗi, bạn cần phân biệt trạng thái hiện tại với lịch sử sự kiện. `/proc` và `/sys` cung cấp các giao diện để đọc dữ liệu kernel; `dmesg` giúp xem những thông báo còn trong bộ đệm kernel. Ba nguồn bổ sung cho nhau nhưng không trả lời cùng một câu hỏi.

Bài học thực hành trên Ubuntu bằng Bash, ưu tiên các đường dẫn phổ biến ở Ubuntu 24.04 LTS. Các thuộc tính và trường dữ liệu có thể khác theo kiến trúc, cấu hình kernel, driver và môi trường ảo hóa. Không thấy một tệp trong ví dụ chưa đủ để kết luận hệ thống hỏng.

## 1. Mục tiêu và nguyên tắc thực hành

Sau bài học, bạn có thể:

- Giải thích `/proc` và `/sys` là giao diện dữ liệu kernel, không phải thư mục dữ liệu thông thường trên đĩa.
- Đọc một số trạng thái hệ thống và tiến trình trong `/proc`.
- Tìm thuộc tính của một interface mạng hoặc thiết bị trong `/sys`.
- Xem, lọc và đối chiếu thông báo kernel bằng `dmesg`.
- Phân biệt bộ đếm tích lũy, giá trị tức thời và trung bình theo thời gian.
- Lập báo cáo có thời điểm, phạm vi và giới hạn của bằng chứng.

Các lệnh thực hành chỉ đọc. Không ghi giá trị vào `/proc/sys` hoặc `/sys`, không đổi quyền, không bind/unbind driver, không bật tắt interface và không xóa bộ đệm log.

Bắt đầu bằng tài khoản thông thường. Nếu `dmesg` bị giới hạn quyền, dùng quyền đọc thích hợp trong môi trường được quản lý hoặc ghi rõ rằng nguồn này chưa truy cập được. Không hạ chính sách bảo vệ chỉ để tạo đầu ra giống ví dụ.

## 2. Chọn đúng nguồn thông tin

| Nguồn | Câu hỏi điển hình | Đặc điểm cần nhớ |
|---|---|---|
| `/proc` | Kernel và các tiến trình đang báo trạng thái gì? | Nhiều nội dung được tạo khi đọc; một số tệp cho phép điều khiển hệ thống. |
| `/sys` | Kernel đang biểu diễn thiết bị, driver và thuộc tính nào? | Có quan hệ qua thư mục và symlink; nhiều thuộc tính có thể ghi nếu đủ quyền. |
| `dmesg` | Kernel đã ghi những sự kiện nào còn trong ring buffer? | Bộ đệm có giới hạn; không phải kho lịch sử đầy đủ qua mọi lần boot. |
| `journalctl -k` | Journal có lưu thông báo kernel của lần boot cần tìm không? | Phụ thuộc quyền, cách thu thập và thời hạn lưu journal. |

Ví dụ, `/sys/class/net/enp1s0/operstate` cho một trạng thái interface tại lúc đọc, còn log có thể cho biết nó vừa chuyển từ down sang up. Đọc trạng thái hiện tại không thay thế lịch sử; đọc một thông báo cũ cũng không chứng minh trạng thái hiện tại vẫn như cũ.

### 2.1. Kiểm tra điểm mount, không tự mount lại

```bash
findmnt --target /proc
findmnt --target /sys
```

Trên Ubuntu cài thông thường, bạn sẽ thấy procfs tại `/proc` và sysfs tại `/sys`. Bài này chỉ quan sát kết quả. Nếu đang ở container, chroot hoặc môi trường tối giản, có thể có mount, giới hạn và nội dung khác.

procfs cung cấp giao diện tới cấu trúc dữ liệu kernel; không phải mọi tệp của nó chỉ đọc. Xem [tài liệu proc](https://man7.org/linux/man-pages/man5/proc.5.html). sysfs biểu diễn đối tượng kernel, thuộc tính và quan hệ giữa chúng; xem [tài liệu sysfs](https://docs.kernel.org/filesystems/sysfs.html).

### 2.2. Tệp có kích thước 0 vẫn có thể đọc được

```bash
ls -l /proc/meminfo
head -n 8 /proc/meminfo
```

Kích thước do `ls` hiển thị không nhất thiết là kích thước văn bản sẽ được sinh khi đọc. Vì thế, không kết luận một tệp procfs rỗng hoặc lỗi chỉ dựa vào trường size.

Không sao chép toàn bộ `/proc` hoặc `/sys` để làm bản sao lưu cấu hình. Trong đó có dữ liệu động, symlink, giao diện điều khiển và các mục không phù hợp để đọc hàng loạt. Chọn đúng đường dẫn theo câu hỏi cần trả lời.

### 2.3. Hai lần đọc không tạo thành một ảnh chụp nguyên tử

Giữa lúc đọc `/proc/meminfo`, một thuộc tính mạng và log, hệ thống vẫn hoạt động. Tiến trình có thể kết thúc; interface có thể đổi tên hoặc biến mất; số liệu có thể tăng.

Ghi thời điểm gần các phép đo và giữ cùng phạm vi môi trường. Khi cần so sánh trước/sau, dùng cùng đối tượng, cùng đơn vị và ghi khoảng thời gian. Không cộng hoặc so khớp mọi số liệu như thể chúng được chụp đồng thời.

## 3. Đọc thông tin nền từ /proc

### 3.1. Xác nhận kernel đang chạy

```bash
uname -r
cat /proc/sys/kernel/osrelease
cat /proc/version
```

Release trong `uname -r` và `/proc/sys/kernel/osrelease` thông thường khớp nhau. `/proc/version` bổ sung thông tin bản dựng kernel và công cụ biên dịch.

Các dữ kiện này nói về kernel đang thực thi, không liệt kê mọi ảnh kernel đã cài trên đĩa. Ngày biên dịch không phải thời điểm máy boot. Cũng không dùng riêng số release để khẳng định máy đã có mọi bản vá bảo mật.

Có thể đọc tham số boot hiện tại bằng:

```bash
cat /proc/cmdline
```

Đây là tham số kernel của lần boot hiện tại, không phải tệp để sửa mặc định cho lần boot sau. Nếu đưa vào báo cáo chia sẻ, kiểm tra thông tin định danh và các tham số triển khai có thể cần lược bỏ.

### 3.2. Uptime và thời gian idle

```bash
cat /proc/uptime
```

Ví dụ:

```text
10000.00 24000.00
```

Hai giá trị có đơn vị giây:

- Số đầu là thời gian hệ thống đã hoạt động, có tính thời gian suspend.
- Số sau là thời gian idle được thống kê.

Trên máy nhiều CPU, giá trị idle tổng hợp có thể lớn hơn uptime. Ví dụ trên không có nghĩa một đồng hồ đã chạy ngược hoặc máy “nhàn rỗi 240%” theo cách tính của một CPU đơn.

Dùng uptime để có bối cảnh thời gian, không suy ra trực tiếp mức sử dụng CPU hiện tại từ một dòng. Xem ý nghĩa trường tại [tài liệu proc_uptime](https://man7.org/linux/man-pages/man5/proc_uptime.5.html).

### 3.3. Load average không phải phần trăm CPU

```bash
cat /proc/loadavg
```

Ví dụ:

```text
2.40 1.60 0.90 3/820 24127
```

Ba trường đầu là load average theo 1, 5 và 15 phút. Nó liên quan đến công việc runnable và công việc chờ không ngắt được, thường gặp trong chờ I/O; không phải ba phần trăm CPU.

Trường `3/820` cho biết số thực thể lập lịch hiện runnable so với số hiện tồn tại theo định dạng này. Trường cuối là PID mới được tạo gần nhất ở phạm vi thông tin được cung cấp; không phải PID gây tải cao nhất. Xem [tài liệu proc_loadavg](https://man7.org/linux/man-pages/man5/proc_loadavg.5.html).

Trong ví dụ, giá trị ngắn hạn cao hơn giá trị dài hạn gợi ý tải gần đây tăng, nhưng chưa chỉ ra nguyên nhân. Cần bối cảnh CPU được phép dùng, trạng thái tiến trình và I/O. Không kết luận “CPU quá tải” chỉ vì số đầu lớn hơn 1.

### 3.4. Đọc bộ nhớ với đúng ý nghĩa trường

```bash
grep -E '^(MemTotal|MemFree|MemAvailable|Buffers|Cached|SwapTotal|SwapFree):' /proc/meminfo
```

Ví dụ rút gọn để luyện đọc:

```text
MemTotal:        8388608 kB
MemFree:          262144 kB
MemAvailable:    3145728 kB
Buffers:          131072 kB
Cached:         2097152 kB
SwapTotal:       2097152 kB
SwapFree:        2097152 kB
```

| Trường | Cách diễn giải |
|---|---|
| MemTotal | RAM dùng được theo thống kê kernel, không nhất thiết bằng toàn bộ dung lượng vật lý ghi trên nhãn. |
| MemFree | RAM đang hoàn toàn rảnh theo trường này. |
| MemAvailable | Ước lượng bộ nhớ còn có thể dành cho ứng dụng mới mà không cần swap. |
| Buffers, Cached | Các phần liên quan bộ đệm và cache; không được coi tất cả là lãng phí. |
| SwapTotal, SwapFree | Tổng swap và phần còn rảnh theo thống kê. |

Các giá trị `kB` của những trường này được dùng theo quy ước đơn vị nhị phân của giao diện Linux: chia cho 1024 để chuyển sang MiB. Ví dụ MemAvailable ở trên tương đương 3072 MiB, còn MemFree là 256 MiB.

MemFree thấp chưa đủ kết luận máy sắp hết RAM vì kernel tận dụng RAM cho cache. MemAvailable là ước lượng, không phải cam kết mọi yêu cầu cấp phát đều thành công. Các trường có thể chồng lấp hoặc mang ý nghĩa riêng; không cộng tất cả dòng thành “RAM đã dùng”. Xem [mô tả meminfo](https://man7.org/linux/man-pages/man5/proc_meminfo.5.html) và [hướng dẫn procfs của kernel](https://docs.kernel.org/filesystems/proc.html).

Một mẫu bộ nhớ hiện tại cũng không giải thích chắc chắn một sự kiện OOM đã xảy ra trước đó: trạng thái có thể đã thay đổi sau khi tiến trình kết thúc. Muốn điều tra lịch sử, đối chiếu log và thời điểm.

## 4. Đọc thông tin tiến trình trong /proc

### 4.1. Chọn tiến trình của chính phiên shell

Trong Bash:

```bash
shell_pid=$$
printf 'PID của shell: %s\n' "$shell_pid"
grep -E '^(Name|State|Pid|PPid|Threads|VmSize|VmRSS|VmSwap|Cpus_allowed_list):' "/proc/$shell_pid/status"
```

Các trường thường hữu ích:

| Trường | Ý nghĩa thực hành |
|---|---|
| Name | Tên ngắn của tiến trình; có thể bị giới hạn độ dài. |
| State | Trạng thái tại lúc lấy thông tin, chẳng hạn sleeping hoặc running. |
| Pid, PPid | PID và PID cha trong phạm vi được biểu diễn. |
| Threads | Số thread hiện được báo cho tiến trình. |
| VmSize | Không gian địa chỉ ảo, không phải lượng RAM vật lý mà tiến trình đang chiếm toàn bộ. |
| VmRSS | Ước lượng bộ nhớ resident theo thống kê của giao diện. |
| VmSwap | Một chỉ số về swap của tiến trình theo định nghĩa trường; không thay thế thống kê toàn hệ thống. |
| Cpus_allowed_list | Danh sách CPU logic mà tiến trình được phép chạy theo thông tin này. |

Một số số liệu bộ nhớ trong status là thống kê xấp xỉ; không dùng một mẫu để tính toán mức tiêu thụ chính xác tới từng byte. Trạng thái sleeping không có nghĩa tiến trình bị lỗi; đa số chương trình có thời gian chờ hợp lệ. Xem [tài liệu proc_pid_status](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html).

### 4.2. /proc/self phụ thuộc chương trình nào đang đọc

`/proc/self` tham chiếu tới tiến trình thực hiện thao tác truy cập, không cố định là shell của bạn. Ví dụ `cat /proc/self/status` thường cho thông tin của chính lệnh cat trong lần chạy đó.

Dùng `/proc/$$/status` từ shell hoặc biến `shell_pid` như trên khi muốn chọn đúng shell. Khi chọn một PID khác, phải xác nhận nó thuộc đối tượng đang điều tra. Vai trò của `/proc/<pid>` và `/proc/self` có trong [tài liệu thư mục tiến trình của procfs](https://man7.org/linux/man-pages/man5/proc_self.5.html).

Một tiến trình có thể kết thúc giữa lúc liệt kê và đọc. Khi đó “No such file or directory” chưa chứng minh procfs hỏng. PID còn có thể được tái sử dụng; không dùng một PID ghi từ nhiều giờ trước mà chưa xác nhận lại danh tính tiến trình.

### 4.3. Quyền đọc là một phần của kết quả

Một số tệp của tiến trình khác có thể bị giới hạn bởi chủ sở hữu, chính sách bảo vệ hoặc tùy chọn mount như hidepid. Trong container, danh sách PID nhìn thấy cũng có thể khác host.

Không đổi quyền các tệp procfs hoặc thay tùy chọn mount để hoàn thành bài. Với tiến trình không thuộc phạm vi đọc, ghi “không đủ quyền” và tiếp tục bằng dữ liệu được phép. Cũng không thu thập hàng loạt môi trường hoặc tham số tiến trình, vì chúng có thể chứa thông tin triển khai và bí mật không cần cho câu hỏi hiện tại.

## 5. Đọc trạng thái thiết bị trong /sys

### 5.1. Đọc theo một đối tượng đã xác định

Một số nhánh thường gặp:

| Nhánh | Mục đích quan sát |
|---|---|
| `/sys/class` | Tìm đối tượng theo lớp chức năng, như net hoặc block. |
| `/sys/devices` | Cây đối tượng thiết bị và thuộc tính theo mô hình kernel. |
| `/sys/bus` | Đối tượng và driver theo bus. |
| `/sys/module` | Thông tin module được kernel biểu diễn; không phải danh sách mọi tệp module đã cài. |

Có thể có nhiều symlink dẫn tới cùng đối tượng. `/sys/class/net/<iface>` thường là một điểm tiếp cận tiện dụng tới một nút trong cây thiết bị. Không đếm số đường dẫn liên kết như số thiết bị độc lập.

sysfs thường dùng thuộc tính văn bản gọn, nhiều thuộc tính có một giá trị mỗi tệp, nhưng không phải mọi tệp đều là văn bản hoặc đều có cùng quy tắc. Chỉ đọc các thuộc tính đã biết ý nghĩa. Đọc và ghi thuộc tính có thể gọi trực tiếp các hàm của subsystem/driver; không xem chúng là tệp cấu hình có thể sửa tùy ý.

### 5.2. Chọn interface mạng có thật trên máy

```bash
ls -l /sys/class/net
ip -brief link
```

Chọn tên từ kết quả thật. Ví dụ sau chỉ dùng nếu máy có `enp1s0`:

```bash
iface='enp1s0'
printf 'Đang quan sát interface: %s\n' "$iface"
readlink -f -- "/sys/class/net/$iface"
cat "/sys/class/net/$iface/ifindex"
cat "/sys/class/net/$iface/mtu"
cat "/sys/class/net/$iface/operstate"
```

`ifindex` nhận diện interface trong phạm vi mạng liên quan. `mtu` là thông số MTU, không phải tốc độ truyền đo được. `operstate` thể hiện trạng thái hoạt động được kernel/driver phản ánh, có thể là up, down, unknown, dormant hoặc giá trị khác theo định nghĩa.

Không coi `unknown` là “card mạng hỏng”. Một số interface ảo hoặc driver không báo trạng thái theo cách bạn chờ đợi. Cũng không coi `up` là bằng chứng DNS, route và kết nối Internet đều hoạt động. Các trạng thái hoạt động được giải thích trong [tài liệu Operational States của kernel](https://docs.kernel.org/networking/operstates.html).

### 5.3. Carrier, speed và driver là những thông tin khác nhau

Với interface hỗ trợ:

```bash
cat "/sys/class/net/$iface/carrier"
cat "/sys/class/net/$iface/speed"
cat "/sys/class/net/$iface/duplex"
readlink -f -- "/sys/class/net/$iface/device/driver"
```

Cách đọc:

- Carrier thường là 1 khi link được báo có tín hiệu, 0 khi không có theo driver/loại thiết bị.
- Speed là giá trị tốc độ link được giao diện hỗ trợ báo, thường theo Mbit/s; nó không phải tốc độ tải file thực tế.
- Duplex mô tả chế độ truyền của link khi thuộc tính được hỗ trợ.
- Symlink driver giúp đối chiếu driver gắn với thiết bị phần cứng tương ứng.

Một thuộc tính có thể báo “Invalid argument” nếu thiết bị hoặc trạng thái hiện tại không cung cấp giá trị đó. Interface ảo có thể không có symlink `device/driver` như card PCI. Ghi trường không áp dụng hoặc chưa lấy được; không dùng sudo để kỳ vọng một thuộc tính không được driver hỗ trợ sẽ tự xuất hiện. Xem các định nghĩa thuộc tính tại [ABI sysfs-class-net](https://linux.googlesource.com/linux/kernel/git/viro/vfs/+/refs/heads/work.cifs/Documentation/ABI/testing/sysfs-class-net).

### 5.4. Bộ đếm mạng cần được đọc theo khoảng thời gian

```bash
cat "/sys/class/net/$iface/statistics/rx_bytes"
cat "/sys/class/net/$iface/statistics/tx_bytes"
cat "/sys/class/net/$iface/statistics/rx_errors"
cat "/sys/class/net/$iface/statistics/tx_errors"
```

Đây là các bộ đếm, không phải tốc độ tức thời. Một số byte lớn có thể chỉ phản ánh interface đã hoạt động lâu.

Muốn ước tính tốc độ trung bình, lấy hai mẫu cùng interface và ghi thời gian:

```text
Tốc độ byte/giây ≈ (bộ đếm sau - bộ đếm trước) / số giây giữa hai mẫu
```

Chỉ tính khi hai mẫu thuộc cùng đối tượng và bộ đếm không bị reset. Nếu interface bị tái tạo hoặc driver reset, phép trừ có thể không còn hợp lệ. Trong một báo cáo, phân biệt tốc độ trung bình đo từ bộ đếm với speed của link.

Bộ đếm lỗi tăng là tín hiệu cần điều tra; một giá trị lỗi tồn tại không xác định thời điểm và nguyên nhân nếu chưa có mẫu so sánh. Không quy mọi lỗi mạng cho cáp chỉ từ một số rx_errors.

### 5.5. Đối chiếu với /proc/net/dev

```bash
cat /proc/net/dev
```

Dòng của mỗi interface có hai nhóm Receive và Transmit theo tiêu đề. Đọc tiêu đề trước khi lấy cột; không dựa vào một vị trí cột đoán sẵn. Bạn có thể đối chiếu byte và packet của interface đang quan sát với nhóm thống kê thích hợp.

`/proc/net` phản ánh network namespace của tiến trình truy cập. Trong container, đây thường là phạm vi mạng của container, không phải toàn bộ interface host. Xem [tài liệu proc_net](https://man7.org/linux/man-pages/man5/proc_net.5.html).

Hai lần đọc từ procfs và sysfs không nhất thiết bằng nhau tuyệt đối nếu lưu lượng vẫn chạy giữa hai lệnh. Một chênh lệch nhỏ có thể là do thời điểm, không phải bộ đếm sai.

## 6. Thêm một ví dụ: thống kê thiết bị khối

Liệt kê đối tượng trước:

```bash
ls -l /sys/class/block
```

Chọn đúng thiết bị đĩa thật từ danh sách, ví dụ `nvme0n1` khi máy có tên đó:

```bash
block_device='nvme0n1'
readlink -f -- "/sys/class/block/$block_device"
cat "/sys/class/block/$block_device/dev"
cat "/sys/class/block/$block_device/stat"
grep -w -- "$block_device" /proc/diskstats
```

`dev` cho số major:minor, không phải dung lượng. Tệp stat có các trường thống kê I/O; `/proc/diskstats` bổ sung major, minor và tên thiết bị trước các trường đó.

Chỉ đọc thống kê ở đây; không truy cập trực tiếp nội dung thiết bị trong `/dev`. Các trường có thể có số lượng và ý nghĩa theo kernel hỗ trợ. Tài liệu mô tả nhiều bộ đếm tích lũy cùng một trường số I/O đang thực hiện; không coi mọi cột là tốc độ hoặc mọi cột đều chỉ tăng. Xem [tài liệu I/O statistics của kernel](https://docs.kernel.org/admin-guide/iostats.html).

Không cộng cả thống kê đĩa và từng phân vùng của chính đĩa đó rồi gọi là lưu lượng độc lập toàn máy. Tương tự, thiết bị logic và thiết bị bên dưới có thể cùng phản ánh một luồng I/O ở các lớp khác nhau.

Việc kernel nhận một thiết bị và xuất hiện thống kê không chứng minh filesystem trên đó đã mount đúng hoặc đĩa hoàn toàn khỏe. Muốn trả lời các câu hỏi đó phải dùng nguồn phù hợp, chẳng hạn mount hiện tại, log lỗi và công cụ của thiết bị.

## 7. Xem thông báo kernel bằng dmesg

### 7.1. Đọc bộ đệm hiện có

```bash
dmesg --color=never
```

Nếu được phép đọc, lệnh in thông báo còn trong ring buffer. Có thể chuyển qua pager:

```bash
dmesg --color=never | less
```

Trong less, dùng `/` để tìm, `n` để tới kết quả tiếp theo và `q` để thoát. Không cần xóa bộ đệm để dễ tìm.

dmesg không phải công cụ chỉ đọc trong mọi chế độ. Trong bài này không dùng tùy chọn clear hoặc read-clear: chúng làm mất nội dung bộ đệm. Cũng không thay mức in console để lọc báo cáo. Ý nghĩa các chế độ có trong [tài liệu dmesg](https://man7.org/linux/man-pages/man1/dmesg.1.html).

### 7.2. Khi gặp Operation not permitted

Trước tiên ghi lại lỗi. Có thể đọc trạng thái chính sách:

```bash
cat /proc/sys/kernel/dmesg_restrict
```

Giá trị 1 thể hiện yêu cầu quyền `CAP_SYSLOG` để đọc bộ đệm theo chính sách này. Nếu tài khoản được phép quản trị và môi trường hỗ trợ, đọc bằng:

```bash
sudo dmesg --color=never
```

Trong container, root bên trong chưa chắc có capability cần thiết hoặc quyền đọc log host. Nếu vẫn bị chặn, ghi nhận giới hạn thay vì đổi sysctl. Tài liệu giải thích chính sách tại [dmesg_restrict của kernel](https://docs.kernel.org/admin-guide/sysctl/kernel.html#dmesg-restrict).

Không biến một lỗi quyền thành kết luận “không có lỗi kernel”. Nếu dmesg thất bại trước pipeline, bộ lọc phía sau có thể không nhận được dữ liệu nào.

### 7.3. Bộ đệm có giới hạn và không phải toàn bộ lịch sử

Thông báo cũ có thể đã bị ghi đè hoặc không còn sau reboot. Một sự kiện có thể bị giới hạn tần suất ghi log hoặc chưa được driver ghi theo cách bạn mong đợi.

Vì vậy:

- Không thấy thông báo không chứng minh sự kiện chưa từng xảy ra.
- Dòng đầu đang thấy không nhất thiết là dòng đầu của lần boot.
- Mặc định dmesg đang đọc bộ đệm hiện tại, không tự truy xuất lần boot trước.
- Lọc chỉ vài dòng cuối có thể bỏ mất nguyên nhân trước đó.

Đừng tạo sự cố, tháo thiết bị quan trọng hoặc reboot chỉ để có log cho bài thực hành.

## 8. Đọc thời gian và mức nghiêm trọng

### 8.1. Giữ cả trục thời gian gốc khi đối chiếu

Một dòng minh họa:

```text
[  125.420000] sample_net 0000:00:03.0: link is down
```

Phần trong ngoặc vuông ở dạng mặc định thể hiện thời gian theo mốc khởi động mà công cụ hiển thị, không phải giờ địa phương. Phần tiếp theo có thể gồm tên driver, định danh thiết bị và nội dung sự kiện.

Có thể xem dạng thời gian lịch:

```bash
dmesg --ctime --color=never
```

Dạng lịch giúp đối chiếu với người vận hành, nhưng chuyển đổi có thể thiếu chính xác, đặc biệt qua suspend/resume. Không tự cộng một thời điểm boot suy đoán vào mọi dòng rồi coi là mốc thời gian tuyệt đối. Khi làm báo cáo, nêu dạng thời gian đã dùng và giữ các dòng liên quan ở dạng gốc nếu cần truy vết.

Tương tự, hai mốc `[125]` ở hai lần boot khác nhau không cùng một thời điểm. Phải ghi rõ lần boot và nguồn log. Giới hạn chuyển đổi thời gian được nêu trong [tài liệu tùy chọn ctime của dmesg](https://man7.org/linux/man-pages/man1/dmesg.1.html).

### 8.2. Lọc đúng mức, không lọc nhầm nội dung

Xem thông báo từ warning trở lên theo danh sách mức cụ thể:

```bash
sudo dmesg --level=emerg,alert,crit,err,warn --color=never
```

Nếu tài khoản thường đã đọc được, không cần sudo. Đây là lọc theo mức metadata, khác với tìm chữ “error” trong nội dung.

Hai mức `err,warn` chỉ chọn đúng hai mức đó; chúng không tự bao gồm emerg, alert và crit. Danh sách rõ ràng giúp tránh hiểu sai. Một thông báo ở mức info vẫn có thể chứa dữ kiện quan trọng như tên thiết bị, việc nạp driver hoặc kết quả phục hồi.

Không có kết quả sau lọc không chứng minh kernel không có vấn đề. Bạn còn phải xác nhận lệnh đọc thành công, phạm vi thời gian phù hợp và không bỏ qua phần ngữ cảnh.

### 8.3. Lọc từ khóa để tìm vị trí, rồi đọc xung quanh

Ví dụ tìm nhóm thông báo liên quan thiết bị và I/O:

```bash
sudo dmesg --color=never | grep -iE -C 4 'firmware|nvme|ata[0-9]|I/O error|reset|timeout'
```

Hoặc tìm đúng tên interface sau khi đã gán `iface`:

```bash
sudo dmesg --color=never | grep -F -C 4 -- "$iface"
```

`-C 4` giữ bốn dòng trước và sau điểm khớp; đây chỉ là một điểm bắt đầu. Nếu chuỗi sự kiện dài, quay lại log đầy đủ. Có thể phải tìm thêm tên driver, địa chỉ bus hoặc tên cũ của interface thay vì chỉ tên hiện tại.

Tìm từ khóa không phải công cụ chẩn đoán tự động:

- Một dòng có “error” có thể mô tả lỗi đã được xử lý.
- Một lỗi quan trọng có thể không chứa đúng từ khóa bạn chọn.
- Từ “reset” không tự kết luận phần cứng đã hỏng.
- Các dòng liên quan có thể nằm ở mức info nên bị mất khi chỉ lọc mức lỗi.

## 9. Theo dõi sự kiện mới và đối chiếu journal

### 9.1. Theo dõi có chủ đích

Nếu môi trường hỗ trợ đọc `/dev/kmsg`:

```bash
sudo dmesg --follow --color=never
```

Lệnh có thể hiển thị nội dung hiện có rồi tiếp tục chờ thông báo mới. Nhấn Ctrl+C để dừng. Ctrl+C dừng chương trình theo dõi, không xóa bộ đệm và không tắt kernel logging.

Đây là một lệnh chờ, không phải “bị treo” vì chưa có dòng mới. Chỉ theo dõi trong một khoảng cần thiết và ghi sự kiện quan sát tự nhiên. Không tháo ổ gốc, rút kết nối quản trị hoặc gây tải lớn để ép xuất hiện thông báo.

### 9.2. Journal có thể cung cấp lịch sử theo lần boot

Trên Ubuntu dùng systemd journal:

```bash
journalctl -k -b --no-pager
journalctl -k -b -o short-monotonic --no-pager
journalctl --list-boots
```

`-k` chọn thông báo kernel, `-b` chọn lần boot hiện tại. Dạng `short-monotonic` thuận tiện khi đọc thứ tự sự kiện trong một lần boot.

Nếu cần lần trước và journal còn lưu:

```bash
journalctl -k -b -1 --no-pager
```

Chọn lần boot từ danh sách và đối chiếu thời điểm; `-1` là vị trí tương đối trong lịch sử được cung cấp, không tự có nghĩa “lần bị lỗi”. Journal có thể không giữ lịch sử qua reboot hoặc tài khoản không có quyền đọc. Nó cũng không bảo đảm thu thập mọi thông báo đã mất trước đó. Xem [tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

Không yêu cầu journal và dmesg phải có cùng số dòng: chúng đọc từ nguồn lưu trữ và chính sách khác nhau.

## 10. Ghép ba nguồn thành một lập luận

### 10.1. Ví dụ interface mạng

Dữ liệu giả định:

```text
/proc/net/dev: interface enp1s0 tồn tại, bộ đếm byte đang tăng
/sys/class/net/enp1s0/operstate: up
/sys/class/net/enp1s0/carrier: 1

dmesg:
[ 125.420000] sample_net 0000:00:03.0 enp1s0: link down
[ 128.960000] sample_net 0000:00:03.0 enp1s0: link up
```

Kết luận hợp lý: ở mẫu hiện tại interface được báo up, carrier có và có lưu lượng; log còn lại cho thấy đã có chuyển trạng thái trước đó. Chưa thể kết luận link đã ổn định trong cả ngày hoặc dịch vụ Internet đều hoạt động.

Bước kiểm tra tiếp là quan sát đúng khoảng sự cố, lấy mẫu lặp lại và kiểm tra chức năng mạng phù hợp. Chưa có cơ sở để sửa Netplan hay đổi driver chỉ từ hai dòng này.

### 10.2. Ví dụ OOM nhưng hiện tại còn RAM

Giả sử log có thông điệp một tiến trình bị chọn để kết thúc trong tình huống OOM, còn MemAvailable hiện tại khá cao.

Hai dữ kiện không nhất thiết mâu thuẫn. Trạng thái bộ nhớ đã có thể thay đổi sau khi tiến trình dừng, hoặc sự kiện liên quan một giới hạn cgroup thay vì toàn bộ RAM host. Cần đọc chuỗi OOM, phạm vi tiến trình và thời điểm. Không dùng một ảnh chụp meminfo sau sự kiện để phủ nhận log.

### 10.3. Ví dụ lỗi I/O rồi phục hồi

Nếu log có timeout, reset và sau đó thiết bị tiếp tục xuất hiện trong sysfs, bạn biết kernel đang nhìn thấy đối tượng đó. Bạn chưa biết mọi yêu cầu I/O đều thành công hay lỗi đã hết.

Đối chiếu đúng thiết bị, thống kê theo khoảng và thông báo tiếp theo. Giữ cả các dòng trước/sau reset. Với thiết bị chứa dữ liệu, chuyển sang quy trình chẩn đoán lưu trữ thích hợp; không thử ghi dữ liệu ngẫu nhiên chỉ để xem có lỗi nữa không.

### 10.4. Phân biệt quan sát với giả thuyết

Một báo cáo rõ có thể ghi:

```text
Quan sát:
  Lúc thu thập, interface được báo operstate=up và carrier=1.
  Log còn trong bộ đệm có một lần down rồi up trước đó.
  Chưa quan sát liên tục thời gian người dùng báo mất kết nối.

Giả thuyết:
  Có thể đã có gián đoạn link; chưa xác định do cáp, switch hay driver.

Bước xác minh:
  Đối chiếu thời điểm, log driver/switch và mẫu bộ đếm trong khoảng phù hợp.
```

Không thay “có thể” bằng một kết luận phần cứng đã hỏng khi chưa có bằng chứng phân biệt nguyên nhân.

## 11. Giới hạn môi trường và những điều không được suy diễn

### 11.1. Container, namespace và cgroup

Trong container, một số nguồn được giới hạn theo namespace, một số bị che bởi mount và một số vẫn phản ánh thông tin ở phạm vi rộng hơn. Không mặc định:

- PID nhìn thấy là toàn bộ tiến trình host.
- Interface trong `/proc/net/dev` là toàn bộ mạng vật lý.
- MemTotal chính là hạn mức RAM mà container được phép dùng.
- Root trong container có quyền đọc bộ đệm kernel host.
- Uptime chính là tuổi đời của container.

Nếu đang chẩn đoán container, ghi rõ phạm vi và đối chiếu hạn mức cgroup bằng công cụ/quy trình phù hợp. Không thay mount hoặc cấp thêm capability chỉ để làm kết quả giống máy vật lý.

Máy ảo có kernel máy khách riêng; log trong khách không tự kiểm kê lỗi kernel của host. Với WSL, xác định kiểu môi trường và nguồn kernel trước khi áp dụng kết luận quản trị kernel của Ubuntu cài trực tiếp.

### 11.2. Không phải mọi giá trị đều tồn tại hoặc có cùng ý nghĩa trên mọi máy

Tệp và trường dữ liệu phụ thuộc cấu hình kernel, phần cứng, driver và phiên bản. Một thuộc tính có thể tồn tại nhưng chỉ trả dữ liệu hợp lệ trong trạng thái nhất định.

Sử dụng tài liệu của subsystem và `man` trên máy khi cần giải thích sâu một trường. Không thay một giá trị không lấy được bằng số 0: 0 là một dữ kiện khác với không có dữ liệu.

### 11.3. Dữ liệu kernel không thay thế kiểm tra chức năng

| Quan sát | Chưa chứng minh |
|---|---|
| Interface có trong sysfs | Có địa chỉ đúng, route đúng hoặc truy cập dịch vụ thành công. |
| Carrier=1 | Không có lỗi packet, DNS hoặc ứng dụng. |
| Thiết bị khối xuất hiện | Filesystem đã mount đúng hoặc dữ liệu không lỗi. |
| Load average thấp tại lúc đọc | Cả khoảng sự cố trước đó đều không có tải. |
| MemAvailable hiện tại cao | Chưa từng xảy ra thiếu bộ nhớ hoặc chạm giới hạn cgroup. |
| Không có dòng cảnh báo trong bộ lọc dmesg | Kernel hoàn toàn không có lỗi hay thông báo đã được giữ đầy đủ. |
| Có một log lỗi cũ | Lỗi vẫn đang diễn ra ở thời điểm hiện tại. |

Mỗi kết luận nên gắn với đối tượng và thời điểm đo. “Thiết bị đang được kernel biểu diễn” là kết luận khác với “thiết bị đáp ứng yêu cầu của ứng dụng”.

## 12. Thực hành: thu thập một hồ sơ chẩn đoán chỉ đọc

### 12.1. Bối cảnh

Bạn được giao ghi nhận trạng thái một máy Ubuntu vì người dùng báo có lúc chậm hoặc mất kết nối. Chưa có bằng chứng phải thay đổi cấu hình. Nhiệm vụ là thu thập dữ liệu, chọn một đối tượng và mô tả điều đã biết.

Không cần hệ thống phải đang lỗi. Nếu không có sự kiện bất thường, báo cáo điều đó trong phạm vi đã đọc; không tạo lỗi để hoàn thành bài.

### 12.2. Bước 1 — Ghi thời điểm và phạm vi

```bash
date -Is
uname -r
findmnt --target /proc
findmnt --target /sys
```

Ghi loại môi trường từ thông tin triển khai: máy vật lý, VM, container hay WSL. Nếu chưa xác định được, giữ trạng thái “chưa xác định” thay vì đoán.

### 12.3. Bước 2 — Đọc ba chỉ số nền

```bash
cat /proc/uptime
cat /proc/loadavg
grep -E '^(MemTotal|MemFree|MemAvailable|SwapTotal|SwapFree):' /proc/meminfo
```

Viết một câu cho mỗi nguồn:

- Uptime cung cấp bối cảnh nào?
- Load average có xu hướng ngắn/dài hạn như thế nào, và còn thiếu dữ kiện gì?
- MemFree và MemAvailable khác nhau ra sao ở mẫu này?

Không tự đặt một ngưỡng lỗi chung chỉ từ các số ví dụ trong bài.

### 12.4. Bước 3 — Đọc tiến trình của mình

```bash
shell_pid=$$
grep -E '^(Name|State|Pid|PPid|Threads|VmSize|VmRSS):' "/proc/$shell_pid/status"
```

Giải thích vì sao bạn chọn PID này thay vì dùng `/proc/self/status` mà không xét chương trình đọc. Không đổi quyền hoặc chọn tiến trình người khác chỉ để tạo đầu ra nhiều hơn.

### 12.5. Bước 4 — Chọn một interface và đối chiếu

Liệt kê tên thật, gán lại `iface` trong phiên Bash đang dùng, rồi đọc operstate, carrier nếu hỗ trợ và byte counters theo mục 5. Đối chiếu dòng tương ứng trong `/proc/net/dev`.

Lấy hai mẫu byte trong một khoảng thời gian ngắn đã ghi nhận nếu muốn tính tốc độ. Không cần gây thêm lưu lượng. Nếu bộ đếm không đổi, đó có thể là không có lưu lượng trong khoảng quan sát; không tự kết luận interface hỏng.

Nếu chỉ có loopback hoặc interface ảo, ghi đúng loại đối tượng; không yêu cầu nó có speed hay symlink driver như card Ethernet vật lý.

### 12.6. Bước 5 — Đọc log hiện có

1. Chạy dmesg trực tiếp để xác nhận đọc thành công hay thất bại.
2. Nếu đọc được, quan sát thời gian gốc và chọn một chuỗi sự kiện liên quan thiết bị hoặc driver.
3. Dùng bộ lọc mức để tìm điểm đáng chú ý.
4. Quay lại ngữ cảnh đủ rộng, kể cả dòng info.
5. Nếu cần lịch sử mà ring buffer không có, kiểm tra journal theo lần boot.

Không có chuỗi sự kiện liên quan cũng là kết quả hợp lệ. Ghi bộ lọc đã dùng và giới hạn thời gian; không viết “không có lỗi toàn hệ thống”.

### 12.7. Bước 6 — Lập báo cáo

Mẫu:

```text
Thời điểm thu thập:
Môi trường và phạm vi:
Kernel đang chạy:

Nguồn /proc:
  Uptime và cách hiểu:
  Load average và giới hạn:
  MemFree/MemAvailable và đơn vị:
  Tiến trình được chọn:

Nguồn /sys:
  Đối tượng:
  Trạng thái hiện tại:
  Thuộc tính không hỗ trợ/không đọc được:
  Bộ đếm và khoảng lấy mẫu nếu có:

Thông báo kernel:
  Nguồn dmesg hoặc journal:
  Lần boot và dạng thời gian:
  Chuỗi sự kiện liên quan:
  Quyền hoặc lịch sử còn thiếu:

Kết luận từ bằng chứng:
Giả thuyết còn cần kiểm tra:
Bước xác minh tiếp theo:
```

Chỉ đưa các dòng log và thông tin nhận diện cần thiết cho người nhận. Giữ bản đối chiếu đủ ngữ cảnh theo quy trình môi trường; không chia sẻ toàn bộ dữ liệu tiến trình hoặc log không liên quan.

## 13. Xử lý các vướng mắc thường gặp

| Vướng mắc | Cách diễn giải và xử lý trong bài |
|---|---|
| `ls` báo size=0 cho tệp procfs nhưng cat có dữ liệu | Dữ liệu được sinh khi đọc; không sửa hay tạo lại tệp. |
| Không thấy PID hoặc tệp status biến mất | Tiến trình có thể đã kết thúc, ngoài phạm vi PID hoặc bị giới hạn; xác nhận đối tượng. |
| `cat /proc/self/status` cho tên cat | self là tiến trình truy cập; dùng PID shell cụ thể nếu muốn quan sát shell. |
| Thiếu MemAvailable hoặc trường khác | Kiểm tra cấu hình/phiên bản và ghi thiếu dữ liệu, không thay bằng 0. |
| Load average lớn nhưng CPU chưa dùng hết | Có thể liên quan công việc chờ hoặc phạm vi CPU; chưa đủ kết luận từ một nguồn. |
| Thuộc tính sysfs báo Invalid argument | Có thể không hợp lệ với loại thiết bị/trạng thái hiện tại; đối chiếu tài liệu driver. |
| Interface ảo không có device/driver | Không áp dụng quan hệ phần cứng như card vật lý; dùng nguồn phù hợp. |
| Byte counters tăng nhưng tải ứng dụng chậm | Bộ đếm chỉ phản ánh một lớp lưu lượng; còn đường đi, lỗi, đích và ứng dụng. |
| dmesg bị từ chối quyền | Ghi giới hạn, dùng quyền đọc phù hợp nếu được cấp; không tắt dmesg_restrict. |
| grep không có kết quả | Xác nhận nguồn đọc thành công và từ khóa đúng; mở log đầy đủ quanh đối tượng. |
| Không thấy đầu log boot | Ring buffer có thể đã ghi đè; kiểm tra journal nếu còn lưu. |
| Giờ từ dmesg ctime khác sự kiện người dùng nhớ | Đối chiếu dạng thời gian, lần boot, suspend/resume và nguồn đồng hồ. |
| `dmesg --follow` chưa kết thúc | Đó là chế độ chờ; dùng Ctrl+C khi xong, không xóa log. |

## 14. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — RAM rảnh**

Máy báo:

```text
MemFree:          262144 kB
MemAvailable:    3145728 kB
```

Chuyển hai giá trị sang MiB. Có thể kết luận máy chỉ còn 256 MiB để ứng dụng mới sử dụng không?

**Bài 2 — Bộ đếm mạng**

Hai mẫu cùng một interface cách nhau đúng 5 giây, không có reset:

```text
rx_bytes lúc đầu:  1000000
rx_bytes lúc sau:  1600000
speed:            1000
```

Tính tốc độ nhận trung bình theo byte/giây và bit/giây. Vì sao không bằng giá trị speed?

**Bài 3 — Self là ai?**

Bạn chạy `cat /proc/self/status` rồi ngạc nhiên vì Name là cat, không phải bash. Giải thích và viết cách đọc status của shell đang dùng.

**Bài 4 — Log cũ và trạng thái mới**

Log có một dòng interface down, sau đó một dòng up. Hiện tại sysfs báo operstate=up. Người học kết luận dòng down chứng minh card hiện đang hỏng. Kết luận đó có đủ bằng chứng không?

**Bài 5 — Thời gian log**

Hai máy đều có một dòng `[125.000000]`. Có thể nói hai sự kiện xảy ra cùng giờ không? Nếu dùng ctime trên máy đã suspend/resume thì cần lưu ý gì?

**Bài 6 — Lọc sai mức**

Lệnh chỉ chọn `--level=err,warn` không có dòng nào. Có thể khẳng định không có thông báo emerg/alert/crit không? Có thể khẳng định cả hệ thống không có lỗi không?

**Bài 7 — Phạm vi container**

Trong container, `/proc/net/dev` chỉ có lo và eth0; dmesg bị từ chối dù tài khoản là root trong container. Nêu hai kết luận được phép và hai kết luận cần tránh.

**Bài 8 — Lấy mẫu không đồng thời**

Bạn đọc rx_bytes trong sysfs rồi vài giây sau đọc `/proc/net/dev`, thấy số byte lớn hơn. Đây có phải bằng chứng kernel ghi sai không? Cần điều kiện gì để so sánh hợp lý?

### Gợi ý đáp án

**Bài 1:** MemFree là 256 MiB, MemAvailable là 3072 MiB. Không nên kết luận chỉ có 256 MiB khả dụng cho ứng dụng mới; MemAvailable là ước lượng phù hợp hơn cho câu hỏi đó nhưng vẫn không bảo đảm mọi cấp phát sẽ thành công. Cần xem thêm giới hạn tiến trình/cgroup và bối cảnh khi cần chẩn đoán.

**Bài 2:** Chênh lệch 600000 byte trong 5 giây bằng 120000 byte/giây, tương đương 960000 bit/giây, tức 0,96 Mbit/s theo hệ thập phân. Speed=1000 thường là tốc độ link 1000 Mbit/s mà thiết bị hỗ trợ báo. Lưu lượng đo trong khoảng không phải năng lực link; ứng dụng có thể truyền ít hơn rất nhiều.

**Bài 3:** self được giải quyết theo tiến trình truy cập nên ở lệnh này là cat. Trong Bash, dùng `shell_pid=$$` rồi đọc `cat "/proc/$shell_pid/status"`, hoặc `cat /proc/$$/status` từ đúng shell. Name cũng là tên ngắn, không thay thế mọi thông tin định danh của tiến trình.

**Bài 4:** Chưa đủ. Dòng down là sự kiện quá khứ, sau đó có up và trạng thái hiện tại phù hợp với up. Chưa biết lỗi có tái diễn hay nguyên nhân là phần cứng, cấu hình hoặc thiết bị bên ngoài. Đối chiếu thời điểm, mẫu lặp lại và kiểm tra chức năng.

**Bài 5:** Không. Đây là thời gian theo mốc boot của từng máy; hai máy có thể boot vào các giờ khác nhau. Chuyển sang ctime có thể không chính xác qua suspend/resume; giữ trục thời gian gốc, xác định lần boot và đối chiếu nguồn giờ phù hợp.

**Bài 6:** Không. err,warn là hai mức được chọn, không tự gồm các mức khác. Dù đã chọn toàn bộ mức nghiêm trọng hơn, không thấy dòng vẫn có thể do bộ đệm, quyền, phạm vi hoặc cách ghi log. Trước tiên phải xác nhận lệnh đọc thành công.

**Bài 7:** Có thể nói danh sách nhìn thấy trong phạm vi mạng hiện tại có lo và eth0, và tài khoản đang dùng chưa đọc được bộ đệm kernel qua dmesg. Không được kết luận host chỉ có hai interface hoặc kernel không có lỗi. Root container không đồng nghĩa có mọi quyền host.

**Bài 8:** Chưa có bằng chứng ghi sai. Lưu lượng có thể tăng giữa hai thời điểm. Cần cùng đối tượng, phạm vi, đơn vị, định nghĩa bộ đếm và thời gian lấy mẫu; phải phát hiện reset hoặc thay đổi interface trước khi tính chênh lệch.

## 15. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Phân biệt trạng thái procfs/sysfs với lịch sử thông báo kernel.
- Đọc uptime, load average và bộ nhớ mà không nhầm đơn vị hoặc ý nghĩa.
- Chọn đúng PID và giải thích được `/proc/self`.
- Tìm đúng interface/thiết bị trong sysfs, đọc thuộc tính phù hợp và nhận biết trường không áp dụng.
- Phân biệt giá trị tức thời, bộ đếm tích lũy và trung bình theo thời gian.
- Đọc dmesg mà không xóa bộ đệm hoặc đổi cấu hình.
- Lọc mức và từ khóa nhưng vẫn giữ đủ ngữ cảnh để giải thích.
- Nêu giới hạn thời gian, quyền truy cập, namespace và lịch sử còn lưu.
- Đối chiếu ít nhất một trạng thái hiện tại với một chuỗi sự kiện, hoặc ghi rõ không có sự kiện phù hợp.
- Báo cáo riêng điều quan sát được, giả thuyết và bước xác minh tiếp theo.

Mục tiêu là đọc dữ liệu kernel có phương pháp: biết mỗi nguồn đang mô tả ai, vào lúc nào và trong phạm vi nào trước khi quyết định bước xử lý.
