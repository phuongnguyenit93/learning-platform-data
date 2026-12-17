# Kiểm tra tệp mở, cổng mạng và thư mục làm việc của tiến trình

Một dịch vụ có thể đang giữ tệp log cũ, nghe trên cổng khác cấu hình mong đợi hoặc mở đường dẫn tương đối từ một thư mục bất ngờ. Danh sách PID và mức dùng CPU chưa đủ để giải thích những hiện tượng này. Cần biết tiến trình đang tham chiếu tài nguyên nào và tài nguyên đó thuộc ngữ cảnh nào.

Bài học dùng Ubuntu và Bash để quan sát tệp mở, socket mạng và thư mục làm việc. Những PID, tài khoản, đường dẫn dịch vụ và địa chỉ trong ví dụ là dữ liệu giả định. Phần thực hành có thay đổi trạng thái chỉ tạo một thư mục tạm và một tiến trình con của chính người học.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích file descriptor, tệp mở và quan hệ giữa đường dẫn với đối tượng đang được mở.
- Đọc những cột quan trọng của `lsof` và chọn đúng phạm vi bằng các bộ lọc.
- Dùng `ss` để kiểm tra TCP, UDP và UNIX socket.
- Phân biệt cổng cục bộ, cổng từ xa và trạng thái lắng nghe.
- Kiểm tra `fd`, `cwd`, `exe` và `root` qua `/proc`.
- Nhận ra tệp đã xóa tên nhưng còn được tiến trình giữ.
- Đối chiếu PID, thời điểm bắt đầu và namespace trước khi kết luận.
- Thu thập bằng chứng mà không vô tình đọc nội dung nhạy cảm hoặc làm thay đổi đối tượng đang chẩn đoán.

## 1. Tệp mở không chỉ là tệp văn bản

### File descriptor là một số trong bảng của tiến trình

**File descriptor**, thường viết tắt FD, là một số nguyên không âm mà chương trình dùng để tham chiếu một tài nguyên đã mở.

Ba giá trị quen thuộc:

| FD | Tên thông dụng | Vai trò quy ước |
|---:|---|---|
| 0 | Standard input | Đầu vào chuẩn |
| 1 | Standard output | Đầu ra chuẩn |
| 2 | Standard error | Luồng thông báo lỗi |

Không suy rằng FD 0 luôn là bàn phím hoặc FD 1 luôn là terminal. Shell có thể chuyển hướng chúng đến tệp, pipe hoặc đối tượng khác.

Những FD tiếp theo có thể trỏ đến:

- Tệp dữ liệu hoặc log.
- Thư mục.
- Socket TCP, UDP hoặc UNIX.
- Pipe giữa các chương trình.
- Các đối tượng sự kiện của nhân.

Số FD chỉ có ý nghĩa trong bảng của tiến trình đang xét. FD 7 của PID này không mặc định là cùng tài nguyên với FD 7 của PID khác. Sau khi đóng một FD, số đó có thể được tái sử dụng cho tài nguyên mới.

### Đường dẫn khác đối tượng đang mở

Một đường dẫn là cách tra cứu đối tượng trong cây thư mục. Khi tiến trình mở thành công một tệp, nó giữ tham chiếu đến đối tượng tương ứng, không phải liên tục tra cứu lại chuỗi tên ban đầu cho mỗi lần dùng FD.

Hệ quả thực tế:

1. Đổi tên tệp không tự chuyển FD đang mở sang một tệp mới.
2. Xóa tên tệp không nhất thiết giải phóng dữ liệu ngay nếu đối tượng vẫn còn được giữ.
3. Tạo lại tệp tại cùng đường dẫn có thể tạo một inode khác.
4. Hai đường dẫn khác nhau có thể là hard link của cùng một tệp.

Do đó, khi điều tra log rotation hoặc dung lượng, phải đối chiếu đối tượng đang mở với tệp hiện có. Chuỗi tên giống nhau chưa đủ để chứng minh cùng đối tượng.

### Quan hệ một đến nhiều

Một tiến trình có thể giữ nhiều FD đến cùng tệp. Một tệp cũng có thể được nhiều tiến trình mở. FD còn có thể được thừa kế khi tạo tiến trình con, tùy cơ chế mở và các cờ liên quan.

```text
Tiến trình A: FD 4 ----\
                       >---- cùng một đối tượng tệp
Tiến trình B: FD 9 ----/

Tiến trình A: FD 7 --------- socket TCP
Tiến trình A: FD 8 --------- pipe
Tiến trình A: cwd ---------- tham chiếu thư mục làm việc
```

Sơ đồ thể hiện các tham chiếu, không khẳng định mọi FD đến cùng inode đều có chung vị trí đọc. Chi tiết đó còn phụ thuộc cách mở, nhân bản và thừa kế FD.

## 2. Bắt đầu từ danh tính tiến trình và câu hỏi cụ thể

Trước khi xem tài nguyên, xác định đúng đối tượng:

```bash
ps -p "$target_pid" -o pid,ppid,user,lstart,etime,stat,comm
```

Trong các ví dụ, `target_pid` phải được gán bằng PID thực tế đã xác minh, không phải số chép từ tài liệu.

Ghi nhận:

| Dữ kiện | Lý do cần |
|---|---|
| PID | Định vị đối tượng ở thời điểm quan sát |
| Thời điểm bắt đầu | Phân biệt một lần chạy mới hoặc PID bị tái sử dụng |
| Chủ sở hữu | Xem có đúng danh tính ứng dụng không |
| PPID hoặc manager | Hiểu ai khởi chạy và có thể restart tiến trình |
| Unit/cgroup, nếu có | Phân biệt tiến trình chính với worker liên quan |
| Thời điểm lấy bằng chứng | Giải thích thay đổi giữa các lần đọc |

Tiếp theo chọn một câu hỏi:

- Tiến trình này mở những tệp nào?
- Tệp cụ thể này đang được ai giữ?
- Cổng TCP cục bộ nào đang lắng nghe và có những tiến trình nào giữ socket?
- Một kết nối đến cổng 443 là kết nối đi ra hay socket nghe tại máy này?
- Đường dẫn tương đối của tiến trình bắt đầu từ đâu?
- Tệp log đã đổi tên hoặc xóa nhưng còn giữ tham chiếu không?

Câu hỏi giúp chọn công cụ và bộ lọc. Chạy một danh sách toàn máy quá rộng có thể tạo nhiều dữ liệu nhưng vẫn thiếu câu trả lời.

## 3. Dùng lsof để nhìn các tham chiếu tệp

`lsof`, list open files, trình bày các tệp và tài nguyên liên quan mà công cụ thu thập được từ tiến trình.

Kiểm tra công cụ có sẵn:

```bash
command -v lsof
command -v ss
command -v fuser
```

Một bản Ubuntu tối giản có thể chưa cài đủ những chương trình này. Phần quan sát `/proc` phía sau vẫn giúp hiểu các tham chiếu cơ bản. Không cần cài thêm công cụ chỉ để hiểu cấu trúc dữ liệu.

Liệt kê tài nguyên của PID đã xác minh:

```bash
lsof -nP -p "$target_pid"
```

Trong `lsof`:

- `-p` chọn PID.
- `-n` tránh đổi địa chỉ mạng sang tên máy.
- `-P` tránh đổi số cổng sang tên dịch vụ.

Hai lựa chọn cuối giúp đầu ra dễ đối chiếu chính xác và giảm phụ thuộc tra cứu tên. Chúng không làm thay đổi socket hay cấu hình ứng dụng.

### Đọc các cột

Ví dụ rút gọn, hoàn toàn giả định:

```text
COMMAND   PID USER      FD   TYPE DEVICE SIZE/OFF   NODE NAME
catalogd 4312 catalog  cwd   DIR    8,2     4096 104801 /srv/catalog
catalogd 4312 catalog  txt   REG    8,2   281600 105010 /usr/bin/catalogd
catalogd 4312 catalog    0r  CHR    1,3      0t0      5 /dev/null
catalogd 4312 catalog    4w  REG    8,2    16384 105420 /var/log/catalog/app.log
catalogd 4312 catalog    7u IPv4  99340      0t0    TCP 127.0.0.1:8080 (LISTEN)
catalogd 4312 catalog    9u IPv4  99345      0t0    TCP 10.0.0.5:53044->203.0.113.20:443 (ESTABLISHED)
```

| Cột | Cách đọc |
|---|---|
| `COMMAND` | Tên chương trình được công cụ hiển thị; không phải luôn toàn bộ dòng lệnh |
| `PID` | Tiến trình có tham chiếu được liệt kê |
| `USER` | Thông tin người dùng công cụ báo cáo cho tiến trình |
| `FD` | Số FD kèm chế độ truy cập, hoặc một nhãn tham chiếu đặc biệt |
| `TYPE` | Loại đối tượng: tệp thường, thư mục, socket… |
| `DEVICE` | Thông tin thiết bị hoặc định danh được trình bày tùy loại đối tượng |
| `SIZE/OFF` | Kích thước hoặc offset theo loại và cách hiển thị |
| `NODE` | Inode hoặc giá trị biểu diễn khác, tùy loại đối tượng |
| `NAME` | Đường dẫn, endpoint hoặc thông tin giải thích của đối tượng |

Không đọc `DEVICE` và `NODE` của một socket theo cùng cách với một tệp thường. Ý nghĩa cột thay đổi theo loại đối tượng; đầu ra cũng có thể khác theo phiên bản và nền tảng.

### FD bằng số và những nhãn đặc biệt

| Giá trị ví dụ | Ý nghĩa |
|---|---|
| `4r` | FD 4 được mở để đọc |
| `4w` | FD 4 được mở để ghi |
| `4u` | FD 4 được mở để đọc và ghi |
| `cwd` | Tham chiếu thư mục làm việc |
| `rtd` | Tham chiếu thư mục gốc của tiến trình |
| `txt` | Tham chiếu mã chương trình |
| `mem` | Tệp được ánh xạ bộ nhớ |

Các ký hiệu này không đồng nghĩa đều có một tệp số tương ứng trong `/proc/PID/fd`. Chẳng hạn `cwd` được biểu diễn bằng mục `/proc/PID/cwd`, không phải FD có tên “cwd” trong bảng FD.

Chữ `w` cho biết chế độ mở cho phép ghi; nó chưa chứng minh chương trình đang ghi tại thời điểm quan sát. Tương tự, có một tệp thư viện trong danh sách không chứng minh chương trình vừa thực thi một hàm cụ thể của thư viện đó.

Quy tắc cột và các loại tham chiếu được mô tả trong [lsof(8)](https://man7.org/linux/man-pages/man8/lsof.8.html).

## 4. Chọn đúng phạm vi trong lsof

### Lọc một nhóm FD của một PID

Chỉ xem đầu vào, đầu ra và thông báo lỗi:

```bash
lsof -nP -a -p "$target_pid" -d 0,1,2
```

Chỉ xem thư mục làm việc và thư mục gốc:

```bash
lsof -nP -a -p "$target_pid" -d cwd,rtd
```

`-d` chọn các nhãn hoặc số FD. Các giá trị trong danh sách `0,1,2` tạo một nhóm lựa chọn: FD 0 hoặc 1 hoặc 2.

### Chú ý AND và OR

Một điểm dễ nhầm là nhiều tiêu chí chọn của `lsof` mặc định được kết hợp theo OR. Muốn đồng thời giới hạn theo PID và loại tài nguyên, dùng `-a`.

Ví dụ muốn chỉ xem socket Internet thuộc PID:

```bash
lsof -nP -a -p "$target_pid" -i
```

Ý định:

```text
PID được chọn
      AND
Đối tượng thuộc nhóm Internet socket
```

Nếu bỏ `-a`, việc ghép các tiêu chí chọn có thể mở rộng danh sách thành tài nguyên của PID được chọn **hoặc** các socket khớp yêu cầu mạng. Kết quả không còn tương đương “socket của PID này”.

Không suy quy tắc ghép của `pgrep` hay một công cụ khác sang `lsof`. Đọc cú pháp đúng công cụ đang sử dụng.

### Tìm ai đang giữ một tệp

Với một đường dẫn thực tế đã xác định:

```bash
lsof -nP -- /var/log/catalog/app.log
```

Đây là truy vấn đối tượng tại đường dẫn đó, không phải tìm mọi chuỗi có chữ `app.log` trong toàn bộ đầu ra.

Cần chú ý:

- Nếu tiến trình đang giữ một inode cũ sau rotation, đường dẫn hiện tại có thể trỏ đến tệp mới.
- Tên tệp có khoảng trắng cần đặt trong dấu nháy.
- Một tệp có nhiều dòng không nhất thiết là nhiều bản dữ liệu độc lập; có thể có nhiều FD hoặc nhiều tiến trình cùng tham chiếu.
- Tệp có thể được mở hoặc đóng ngay sau khi công cụ đọc.

Một truy vấn vào thư mục không tự có nghĩa tìm mọi tệp bên dưới nó. `lsof` có `+d` cho mức đầu và `+D` để tìm sâu trong cây thư mục, nhưng những lựa chọn đó có thể tốn chi phí và bị giới hạn bởi quyền, mount hoặc filesystem. Bắt đầu từ PID hay tệp cụ thể khi đã có manh mối.

## 5. Dùng ss để kiểm tra socket và cổng mạng

Socket là đối tượng giao tiếp. Một tiến trình có thể giữ socket nghe, kết nối đang hoạt động hoặc socket trao đổi nội bộ. Nói “tiến trình chiếm cổng” thường là cách nói rút gọn cần làm rõ.

Một cổng cần được đặt trong ngữ cảnh:

```text
Giao thức + họ địa chỉ + địa chỉ cục bộ + số cổng + namespace
```

TCP 8080 không phải cùng đối tượng với UDP 8080. Cùng số cổng cũng có thể xuất hiện ở địa chỉ khác hoặc namespace khác.

### Xem TCP đang lắng nghe

```bash
ss -lntp
```

| Lựa chọn | Vai trò |
|---|---|
| `-l` | Chọn socket lắng nghe |
| `-n` | Hiển thị địa chỉ và cổng bằng số |
| `-t` | Chọn TCP |
| `-p` | Yêu cầu thông tin tiến trình đang dùng socket |

Ví dụ giả định:

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      128    127.0.0.1:8080      0.0.0.0:*         users:(("catalogd",pid=4312,fd=7))
```

Dòng này hỗ trợ nhận định:

- Có socket TCP đang nghe tại `127.0.0.1:8080` trong namespace được quan sát.
- Công cụ gắn một tham chiếu của `catalogd`, PID 4312, FD 7 với socket đó.
- Địa chỉ peer dạng wildcard phù hợp socket nghe chưa gắn với một kết nối riêng.

Nó chưa chứng minh ứng dụng xử lý HTTP đúng, truy cập được từ một máy khác hoặc đã mở qua firewall.

Một socket có thể được nhiều tiến trình cùng giữ do cơ chế thừa kế hoặc chia sẻ. Đừng giả định mỗi dòng socket luôn có đúng một chủ sở hữu duy nhất.

### Lọc cổng cục bộ chính xác

```bash
ss -lntp 'sport = :8080'
```

Ở đây bộ lọc chọn cổng nguồn/cục bộ mà `ss` trình bày cho socket. Với truy vấn socket nghe, nó là cổng đang lắng nghe ở phía máy đang xem.

Đặt biểu thức trong dấu nháy giúp shell chuyển nó nguyên vẹn cho `ss`. Dùng bộ lọc của công cụ giúp tránh nhầm số cổng với PID, FD hoặc một phần địa chỉ khi lọc chuỗi chung.

### Xem kết nối TCP

```bash
ss -ntp state established
```

Ví dụ:

```text
ESTAB 0 0 10.0.0.5:53044 203.0.113.20:443 users:(("catalogd",pid=4312,fd=9))
```

Trong dòng này:

- `53044` là cổng cục bộ.
- `443` là cổng của đầu bên kia.
- Trạng thái ESTAB là một kết nối, không phải bằng chứng máy cục bộ đang nghe trên 443.

Muốn quan sát các kết nối đã thiết lập có liên quan đến cổng 443 ở một trong hai phía:

```bash
ss -ntp state established '( sport = :443 or dport = :443 )'
```

Sau đó vẫn phải đọc hai endpoint để biết phía nào là cục bộ. Số cổng quen thuộc chỉ là dấu hiệu; nó không tự xác nhận giao thức ứng dụng hoặc danh tính dịch vụ.

### UDP và UNIX socket

Xem UDP:

```bash
ss -lnup
ss -uanp
```

Lệnh đầu thường hữu ích để xem các socket UDP đang chờ nhận; lệnh sau chọn tất cả trạng thái UDP. UDP không có quá trình thiết lập kết nối TCP và thường hiển thị `UNCONN` cho socket chưa gắn peer. Không diễn giải “LISTEN của TCP” thành yêu cầu phải có cùng trạng thái ở UDP.

Xem UNIX socket:

```bash
ss -xap
```

UNIX socket có thể dùng đường dẫn hoặc tên trong abstract namespace. Nó phục vụ giao tiếp nội bộ và không có cổng TCP/UDP để đem so trực tiếp.

Các bộ lọc, nhóm giao thức và lựa chọn hiển thị của công cụ được trình bày trong [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html).

### Địa chỉ bind cho biết phạm vi nào?

| Địa chỉ quan sát | Cách hiểu ban đầu |
|---|---|
| `127.0.0.1` | Loopback IPv4 trong network namespace đó |
| `0.0.0.0` | Wildcard IPv4, không giới hạn ở một địa chỉ IPv4 cụ thể |
| `[::1]` | Loopback IPv6 |
| `[::]` hoặc wildcard IPv6 | Wildcard IPv6; cần kiểm tra riêng khả năng nhận IPv4 |
| Một IP cụ thể | Socket bind vào địa chỉ đó theo cấu hình và ngữ cảnh mạng |

Khả năng nhận IPv4 của socket IPv6 wildcard còn phụ thuộc lựa chọn socket và cấu hình hệ thống. Không kết luận chỉ từ `[::]` rằng cả IPv4 và IPv6 chắc chắn đều truy cập được.

Việc bind rộng cũng chưa phải bằng chứng có thể truy cập từ Internet. Còn đường đi mạng, firewall, NAT và hành vi ứng dụng.

## 6. Dùng lsof để nối PID với socket

Khi đã có PID và muốn chỉ xem socket TCP nghe của nó:

```bash
lsof -nP -a -p "$target_pid" -iTCP -sTCP:LISTEN
```

Khi câu hỏi bắt đầu từ cổng TCP:

```bash
lsof -nP -iTCP:8080 -sTCP:LISTEN
```

Cần giữ đủ thông tin về giao thức và trạng thái. Một truy vấn chỉ có `-i :8080` có thể rộng hơn ý định “socket TCP đang lắng nghe tại cổng cục bộ 8080”.

`lsof` và `ss` có góc nhìn bổ sung:

| Câu hỏi | Điểm bắt đầu phù hợp |
|---|---|
| PID này đang giữ những tài nguyên gì? | `lsof -p` và `/proc/PID` |
| Cổng TCP này có socket nghe nào? | `ss -lntp` cùng bộ lọc |
| Socket có những PID/FD nào đang giữ? | Thông tin process của `ss`, đối chiếu `lsof` |
| Cùng PID còn mở log và thư mục nào? | `lsof` hoặc các liên kết `/proc` |
| Chỉ muốn biết ai dùng một tệp cụ thể? | `lsof` theo đường dẫn hoặc `fuser` |

Không coi hai kết quả khác nhau là lỗi ngay. Chúng có thể được lấy ở hai thời điểm, với quyền hoặc namespace khác nhau.

### Khi không thấy PID trong ss

Có thể gặp socket mà phần process trống:

- Bạn thiếu quyền đọc thông tin tiến trình liên quan.
- Đối tượng đã thay đổi giữa lúc đọc socket và đọc tiến trình.
- Socket đang ở trạng thái không còn được giữ bởi một FD của tiến trình sống, chẳng hạn một số bản ghi TIME-WAIT.
- Bạn đang quan sát ở ngữ cảnh khác với nơi tiến trình được quản lý.

Dòng socket không kèm PID không đồng nghĩa “không có gì dùng cổng”, và một PID không xuất hiện không có nghĩa tiến trình ấy chắc chắn chưa từng tạo kết nối.

Khi cần quyền quản trị để quan sát đầy đủ trong phạm vi nhiệm vụ, thực hiện truy vấn đọc với quyền được cấp và ghi nhận sự khác biệt. Không chuyển việc tìm PID thành hành động kết thúc tiến trình.

## 7. Kiểm tra trực tiếp qua /proc/PID/fd

Linux trình bày bảng FD trong:

```text
/proc/PID/fd/
```

Mỗi mục số tương ứng với một FD đang mở. Các mục thường là symbolic link mô tả đối tượng mà FD tham chiếu.

Quan sát:

```bash
ls -l "/proc/$target_pid/fd"
```

Ví dụ giả định:

```text
0 -> /dev/null
1 -> /var/log/catalog/stdout.log
2 -> /var/log/catalog/stderr.log
4 -> /srv/catalog/data/index.db
7 -> socket:[99340]
8 -> pipe:[99341]
10 -> anon_inode:[eventpoll]
```

Cách đọc:

| Đích liên kết | Ý nghĩa |
|---|---|
| Một đường dẫn | Đối tượng filesystem được biểu diễn bằng đường dẫn |
| `socket:[99340]` | Socket có định danh inode được hiển thị |
| `pipe:[99341]` | Pipe tương ứng |
| `anon_inode:[eventpoll]` | Một đối tượng nhân không có tên tệp thông thường như dữ liệu trong thư mục |

`socket:[99340]` không phải đường dẫn của một tệp có tên `socket`. Số trong ngoặc cũng không phải số cổng.

Muốn biết FD 7 đang trỏ tới đâu:

```bash
readlink "/proc/$target_pid/fd/7"
```

Kết quả có thể dùng để đối chiếu với thông tin socket có inode tương ứng, nếu công cụ và ngữ cảnh cung cấp dữ kiện đó. Ưu tiên `ss` hoặc `lsof` cho việc đọc endpoint, thay vì tự giải mã toàn bộ bảng mạng của nhân.

Cấu trúc đích liên kết và kiểm tra quyền được mô tả trong [proc_pid_fd(5)](https://man7.org/linux/man-pages/man5/proc_pid_fd.5.html).

### Đọc metadata khác mở nội dung

`readlink` đọc chuỗi đích liên kết. Nó không thực hiện một lần đọc dữ liệu ứng dụng như khi mở tệp được tham chiếu.

Tránh coi mọi mục dưới `fd` là tệp văn bản để `cat`:

- Pipe có thể làm bạn chờ dữ liệu hoặc tiêu thụ dữ liệu mà chương trình khác cần.
- Đối tượng có thể không hỗ trợ kiểu đọc bạn mong đợi.
- Tệp có thể chứa khóa, token, cấu hình hoặc dữ liệu người dùng.
- Ghi hoặc chuyển hướng đầu ra vào một đường dẫn FD có thể làm thay đổi đối tượng thật.

Mục tiêu ban đầu là xác định loại và quan hệ tài nguyên. Chỉ đọc nội dung khi nhiệm vụ thực sự cần và bạn có quyền xử lý dữ liệu đó.

### fdinfo bổ sung thông tin gì?

Ví dụ:

```bash
cat "/proc/$target_pid/fdinfo/4"
```

Với tệp thường, có thể thấy `pos`, `flags`, `mnt_id` và `ino`:

- `pos` là offset hiện tại được báo cáo.
- `flags` biểu diễn chế độ mở và các cờ liên quan.
- `mnt_id` giúp nối với thông tin mount của tiến trình.
- `ino` cho biết inode của đối tượng.

Nội dung khác nhau theo loại FD. Không dùng một giá trị `pos` duy nhất để kết luận chương trình đang đọc, đang ghi hoặc bị treo; cần quan sát theo thời gian và biết cách ứng dụng dùng tài nguyên. [proc_pid_fdinfo(5)](https://man7.org/linux/man-pages/man5/proc_pid_fdinfo.5.html)

## 8. Phân biệt cwd, exe và root

Ba câu hỏi thường bị trộn lẫn:

| Câu hỏi | Mục quan sát |
|---|---|
| Đường dẫn tương đối thông thường của tiến trình bắt đầu ở đâu? | `/proc/PID/cwd` |
| Chương trình thực thi đang được tham chiếu là gì? | `/proc/PID/exe` |
| Đâu là thư mục gốc trong góc nhìn filesystem của tiến trình? | `/proc/PID/root` |

Quan sát từng mục:

```bash
readlink "/proc/$target_pid/cwd"
readlink "/proc/$target_pid/exe"
readlink "/proc/$target_pid/root"
```

### cwd là trạng thái hiện tại của tiến trình

Nếu tiến trình có cwd `/srv/catalog`, một lần mở thông thường với đường dẫn tương đối `data/index.db` sẽ được phân giải dựa trên cwd lúc mở, trừ khi ứng dụng dùng cơ chế khác như một directory FD với họ lời gọi `openat`.

Cwd có thể thay đổi trong vòng đời tiến trình. Nó cũng không nhất thiết là:

- Thư mục chứa binary.
- Thư mục chứa script.
- Thư mục home của tài khoản.
- Thư mục mà terminal của bạn đang đứng.
- Thư mục chứa mọi tệp đã mở trước đó.

`pwd` trong terminal cho biết thư mục của shell đang chạy lệnh đó, không tự cho biết cwd của dịch vụ. Liên kết `/proc/PID/cwd` cung cấp tham chiếu đến cwd của đối tượng cần xem. [proc_pid_cwd(5)](https://man7.org/linux/man-pages/man5/proc_pid_cwd.5.html)

### exe không phải luôn là tên script

Với chương trình được thông dịch, liên kết `exe` có thể trỏ đến interpreter đang thực thi thay vì tệp script xuất hiện trong lệnh gọi. Vì vậy, kết hợp thông tin thực thi với dòng lệnh và cách manager khởi chạy; không suy từ một mục duy nhất.

Nếu binary đã bị unlink sau nâng cấp hoặc thay thế, `exe` có thể có hậu tố `(deleted)`. Đó là dấu hiệu cần xem phiên bản đang chạy và quy trình cập nhật, không tự chứng minh tiến trình có hành vi độc hại. [proc_pid_exe(5)](https://www.man7.org/linux/man-pages/man5/proc_pid_exe.5.html)

### root là gốc filesystem, không phải tài khoản root

Mục `root` đề cập đến gốc cây đường dẫn mà tiến trình thấy. Nó không cho biết tiến trình có UID 0 hay không.

Với chroot hoặc container, đường dẫn mà tiến trình gọi là `/var/log/app.log` có thể thuộc một cây filesystem khác với đường dẫn cùng chuỗi ở phía host. Muốn nối hai góc nhìn, cần hiểu mount namespace và môi trường chạy, không chỉ ghép chuỗi đường dẫn.

## 9. fuser: bắt đầu từ một tệp hoặc cổng

`fuser` có thể trả lời nhanh những tiến trình nào dùng đối tượng được chỉ định.

Ví dụ chỉ đọc:

```bash
fuser -v /var/log/catalog/app.log
fuser -v -n tcp 8080
fuser -v -n udp 5353
```

`-v` yêu cầu đầu ra chi tiết hơn. `-n tcp` và `-n udp` chọn loại đối tượng cần tìm; chúng không chuyển lệnh vào một Linux network namespace khác.

Một số ký hiệu truy cập thường gặp:

| Ký hiệu | Ý nghĩa khái quát |
|---|---|
| `c` | Thư mục làm việc hiện tại |
| `e` | Chương trình đang thực thi |
| `f` | Tệp đang mở |
| `F` | Tệp mở để ghi |
| `r` | Thư mục gốc |
| `m` | Tệp ánh xạ bộ nhớ hoặc thư viện |

Dùng `fuser` để tìm đối tượng liên quan, rồi kiểm tra thêm bằng `ps`, `lsof` hoặc `/proc`. Truy vấn cổng không thay cho việc xác nhận giao thức và trạng thái bằng `ss`.

Cần phân biệt lựa chọn đọc với lựa chọn có tác động: `fuser` có tùy chọn `-k` để gửi tín hiệu. Không thêm nó vào một lệnh chỉ nhằm xác định ai đang dùng tệp hoặc cổng.

Tương tự, phạm vi `-m` của `fuser` liên quan filesystem chứa đối tượng và có thể rộng hơn nhiều so với một thư mục hoặc một tệp bạn định xem. Tìm một đối tượng cụ thể trước khi mở rộng phạm vi. Cú pháp và giới hạn quyền được mô tả trong [fuser(1)](https://manpages.debian.org/trixie/psmisc/fuser.1.en.html).

## 10. Tệp đã xóa tên nhưng còn mở

Một tình huống phổ biến:

```text
Ứng dụng mở app.log ----> giữ FD đến inode A
        |
        | công cụ rotation đổi tên hoặc unlink tệp cũ
        v
Đường dẫn app.log mới --> inode B
        |
        v
Ứng dụng vẫn có thể giữ FD đến inode A
```

Nếu tên cuối cùng của một tệp đã bị xóa nhưng tệp vẫn còn được mở, đối tượng chưa được giải phóng theo cách chỉ nhìn danh sách thư mục có thể gợi ra. Đó là cơ chế bình thường của filesystem. [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html)

### Tìm tham chiếu không còn hard link

Với một PID đã biết:

```bash
lsof -nP -a -p "$target_pid" +L1
```

`+L1` chọn những đối tượng mở có số hard link nhỏ hơn 1 trong phạm vi công cụ quan sát được. Đây là lựa chọn hữu ích khi tìm tệp đã unlink.

Ví dụ:

```text
COMMAND   PID USER     FD TYPE DEVICE SIZE/OFF NLINK   NODE NAME
catalogd 4312 catalog   4w REG    8,2 536870912     0 105420 /var/log/catalog/app.log.1 (deleted)
```

Bằng chứng ở đây gồm PID, FD, loại tệp, device/inode và số link. Chuỗi `(deleted)` giúp nhận biết, nhưng không nên chỉ tìm chữ đó trong một bản chụp rồi bỏ qua các trường khác.

Có thể đọc thêm metadata của FD cụ thể:

```bash
stat -L -c 'device=%d inode=%i links=%h size=%s' "/proc/$target_pid/fd/4"
```

Lệnh trên là ví dụ với cú pháp `stat` hỗ trợ `-L` và `-c` tại môi trường thực hành. Nó lấy metadata của đối tượng được FD tham chiếu, không đọc nội dung log.

### Không suy thẳng SIZE/OFF thành dung lượng có thể giải phóng

Cần phân biệt:

- Kích thước logic của tệp.
- Số block thực sự được cấp phát.
- Nhiều dòng cùng tham chiếu một đối tượng.
- Những đối tượng khác trên filesystem, snapshot hoặc cơ chế lưu trữ liên quan.

Hai worker cùng giữ một inode kích thước 512 MiB không tự tạo ra hai bản dữ liệu 512 MiB. Cộng mọi dòng `lsof` có thể đếm lặp.

Một tệp sparse cũng có thể có kích thước logic lớn hơn nhiều dung lượng block thực tế. Vì vậy, `SIZE/OFF` không phải con số chắc chắn sẽ giảm ở `df` sau khi đóng FD.

### Giải quyết theo vòng đời ứng dụng

Sau khi xác định tệp cũ đang được giữ:

1. Tìm đúng ứng dụng và các tham chiếu còn lại.
2. Đọc cơ chế reopen log hoặc reload mà ứng dụng hỗ trợ.
3. Thực hiện cơ chế đó theo phạm vi vận hành được phép.
4. Kiểm tra lại FD, inode và việc ghi log vào tệp mong muốn.
5. Đối chiếu dung lượng nếu đó là mục tiêu điều tra.

Không mặc định gửi HUP cho mọi chương trình: ý nghĩa của tín hiệu phụ thuộc ứng dụng.

Cũng không ghi dữ liệu rỗng vào `/proc/PID/fd/N` để xử lý dung lượng theo một mẹo chung. Thao tác ghi hoặc truncate có thể phá dữ liệu của đối tượng thật, trong khi chưa sửa được cơ chế reopen và rotation.

Nếu cần restart, quyết định đó phải dựa trên cơ chế quản lý dịch vụ và ảnh hưởng công việc. Kết quả quan sát tài nguyên chưa tự cho phép dừng mọi tiến trình có liên quan.

## 11. Quyền truy cập, namespace và tính thời điểm

### Không thấy không đồng nghĩa không có

Một truy vấn không có kết quả có thể do:

| Khả năng | Cần kiểm tra |
|---|---|
| Không có đối tượng khớp | Bộ lọc đã đúng PID, đường dẫn, giao thức và trạng thái chưa? |
| Thiếu quyền | Công cụ có cảnh báo hoặc mục nào không đọc được không? |
| Tiến trình đã kết thúc | Cùng PID và cùng thời điểm bắt đầu còn tồn tại không? |
| FD đã đóng hoặc đổi | Các lần đọc có thực hiện ở những thời điểm khác nhau không? |
| Khác namespace | Đang quan sát từ host, container hay ngữ cảnh nào? |
| Đối tượng tại đường dẫn đã được thay thế | Có inode cũ vẫn đang mở không? |

Quyền đọc các liên kết `fd`, `cwd` và `exe` được Linux kiểm soát bằng các kiểm tra truy cập liên quan, không chỉ dựa vào việc bạn gõ đúng PID. Cấu hình `/proc` và chính sách bảo mật cũng có thể giới hạn thông tin.

Khi nhận `Permission denied`, giữ nguyên kết quả đó như một dữ kiện. Xác định quyền quan sát phù hợp với nhiệm vụ trước khi tăng quyền.

### Ba loại namespace cần nhớ

- **PID namespace:** PID nhìn từ trong container có thể khác PID nhìn từ host.
- **Mount namespace:** cùng chuỗi đường dẫn có thể chỉ tới các đối tượng hoặc mount khác nhau.
- **Network namespace:** danh sách giao diện và socket có thể khác nhau.

Có thể đọc các tham chiếu namespace để đối chiếu:

```bash
readlink "/proc/$target_pid/ns/pid"
readlink "/proc/$target_pid/ns/mnt"
readlink "/proc/$target_pid/ns/net"
```

So sánh với ngữ cảnh đang quan sát khi cần. Những giá trị này cho biết quan hệ namespace; chúng không tự cấp quyền đi vào namespace hoặc giải thích toàn bộ cấu hình container.

`/proc/PID/root` còn cho phép biểu diễn góc nhìn filesystem của tiến trình, gồm các mount liên quan, chứ không chỉ là một chuỗi đường dẫn “/”. Vì vậy, hai liên kết cùng in `/` chưa đủ chứng minh hai tiến trình thấy cùng cây filesystem. [proc_pid_root(5)](https://man7.org/linux/man-pages/man5/proc_pid_root.5.html)

### /proc/PID/net không phải danh sách socket riêng của PID

Tên đường dẫn dễ gây hiểu nhầm. Những bảng dưới `/proc/PID/net` trình bày thông tin mạng theo network namespace mà tiến trình thuộc về; chúng không được tự giới hạn thành các socket mà riêng PID đó mở.

Muốn xác định socket của PID, cần liên hệ với bảng FD hoặc dùng công cụ đã làm việc đối chiếu này. [proc_pid_net(5)](https://man7.org/linux/man-pages/man5/proc_pid_net.5.html)

Một cổng được công bố cho container còn có thể được chuyển tiếp bởi NAT hoặc proxy. Danh sách socket ở host và bên trong container không nhất thiết trình bày cùng một tiến trình ở cùng số cổng.

### Các lần đọc không tạo một snapshot nguyên tử

Trong thời gian bạn chạy lần lượt:

```text
ps -> lsof -> readlink -> ss
```

tiến trình có thể mở hoặc đóng FD, đổi cwd, tạo con, kết thúc hoặc được restart. Một số lỗi “không còn tệp” là hệ quả của thay đổi đó.

FD 7 cũng có thể được đóng rồi cấp lại cho đối tượng khác ngay trong cùng PID. Khi cần đối chiếu kỹ, giữ cả thời điểm quan sát và thông tin tài nguyên, không chỉ số PID/FD.

Với chẩn đoán thông thường, lấy bằng chứng gần nhau về thời gian và kiểm tra lại danh tính trước khi kết luận thường hữu ích hơn thu một danh sách lớn từ lâu rồi tiếp tục suy luận.

## 12. Một quy trình quan sát có mục đích

Có thể dùng trình tự sau:

### Bước 1: xác định đối tượng

Lấy PID từ nguồn phù hợp, xem chủ sở hữu, thời điểm bắt đầu, manager và vai trò. Nếu dịch vụ có nhiều worker, xác định cần xem tiến trình nào hoặc toàn nhóm nào.

### Bước 2: chọn hướng đi

| Biết trước | Truy vấn tiếp theo |
|---|---|
| PID | `lsof -p`, `/proc/PID/fd`, `cwd`, `exe` |
| Tệp | `lsof` theo tệp hoặc `fuser -v` |
| Cổng TCP nghe | `ss -lntp` với bộ lọc cổng |
| Kết nối mạng | `ss` theo giao thức, trạng thái và endpoint |
| Lỗi đường dẫn tương đối | `cwd`, cách khởi chạy và góc nhìn filesystem |

### Bước 3: đối chiếu hai góc nhìn

Ví dụ:

- `ss` báo PID/FD cho socket, `/proc/PID/fd/FD` cho thấy liên kết socket.
- `lsof` báo `cwd`, `readlink /proc/PID/cwd` cho cùng tham chiếu phù hợp.
- `lsof +L1` báo tệp cũ, metadata FD xác nhận inode và số link.
- `exe` cho thấy binary, thông tin khởi chạy giải thích vai trò của script hoặc wrapper.

Hai bằng chứng cần tương thích về thời điểm, quyền và namespace.

### Bước 4: nêu kết luận đúng mức

Ví dụ một kết luận đủ hẹp:

> Tại thời điểm kiểm tra, PID 4312 của lần chạy bắt đầu lúc 09:00 giữ FD 7 đến socket TCP nghe trên 127.0.0.1:8080 trong namespace đã quan sát. Chưa có kiểm tra chức năng ứng dụng hoặc truy cập từ xa.

Cách ghi này cho người khác biết dữ kiện nào đã được xác nhận và bước nào còn cần thực hiện.

### Bước 5: chỉ thay đổi sau khi có nguyên nhân và phạm vi

Tìm được tiến trình liên quan chưa đồng nghĩa cần kết thúc nó. Một port conflict có thể được xử lý bằng cấu hình đúng; log cũ có thể cần reopen; đường dẫn sai có thể đến từ cwd hoặc cách triển khai.

Chọn thay đổi dựa trên nguyên nhân, rồi quan sát lại cùng loại bằng chứng để kiểm tra kết quả.

## 13. Thực hành trên một tiến trình và tệp tạm của chính bạn

Bài này không cần mở cổng mạng hoặc dùng `sudo`. Bạn sẽ tạo tệp nhỏ, giữ nó ở FD 3 của một tiến trình con và kiểm tra cwd.

Dùng cùng một Bash từ đầu đến cuối. Những biến `lab_dir` và `demo_pid` chỉ dùng cho lần thực hành này.

### Bước A: tạo môi trường riêng

Chạy cả khối:

```bash
demo_pid=''

if lab_dir=$(mktemp -d /tmp/proc-observe.XXXXXX) &&
   printf 'du lieu thu nghiem\n' > "$lab_dir/held.txt"; then
    (
        cd -- "$lab_dir" || exit 1
        exec 3< "$lab_dir/held.txt" || exit 1
        exec sleep 300
    ) &
    demo_pid=$!
    printf 'Thu muc: %s\nPID: %s\n' "$lab_dir" "$demo_pid"
else
    printf 'Khong tao duoc moi truong thuc hanh\n' >&2
fi
```

Nếu tạo môi trường thất bại hoặc `demo_pid` rỗng, dừng phần thao tác với tiến trình và xác định lỗi trước khi tiếp tục.

Trong nhánh thành công:

- `mktemp -d` tạo một thư mục tạm mới với tên riêng.
- Một tệp nhỏ được tạo trong thư mục đó.
- Cặp ngoặc tạo subshell; việc `cd` không đổi cwd của Bash cha.
- `exec 3<` mở tệp để đọc ở FD 3 của subshell.
- `exec sleep 300` thay chương trình của subshell bằng `sleep`, giữ PID của nó và FD được truyền qua trong bài thực hành.

Đây không phải tiến trình dịch vụ của hệ thống. Nó tự kết thúc sau thời hạn.

### Bước B: xác nhận tiến trình đã sẵn sàng

```bash
ps -p "$demo_pid" -o pid,ppid,user,lstart,stat,comm
readlink "/proc/$demo_pid/cwd"
readlink "/proc/$demo_pid/fd/3"
```

Cần thấy:

1. Đúng PID vừa được ghi nhận.
2. Chương trình đã chuyển sang `sleep`.
3. Cwd là thư mục tạm vừa tạo.
4. FD 3 tham chiếu `held.txt` trong thư mục đó.

Ngay sau khi tạo nền, có thể bạn quan sát trước lúc tiến trình con hoàn tất thiết lập. Nếu chưa có trạng thái mong đợi, đọc lại để xác nhận; không thao tác xóa trước khi đã thấy đúng FD.

Nếu `sleep` đã hết thời hạn hoặc PID không còn đúng đối tượng, không dùng tiếp số cũ. Bắt đầu một lần thực hành mới sau khi xác định và dọn đúng tài nguyên còn lại của lần cũ.

### Bước C: nối các nguồn quan sát

Nếu có `lsof`:

```bash
lsof -nP -p "$demo_pid"
lsof -nP -a -p "$demo_pid" -d cwd,3
```

Đối chiếu dòng `cwd` và dòng `3r` với hai kết quả `readlink`.

Xem bảng FD:

```bash
ls -l "/proc/$demo_pid/fd"
cat "/proc/$demo_pid/fdinfo/3"
```

FD 0, 1 và 2 của lần chạy này phụ thuộc môi trường terminal và cách shell tạo job nền. Hãy đọc kết quả thật thay vì yêu cầu cả ba đều phải là terminal.

Có thể so cwd của Bash cha:

```bash
readlink "/proc/$$/cwd"
```

Cwd của cha không bị đổi bởi `cd` trong subshell. Việc parent khởi chạy child không có nghĩa cả hai tiếp tục giữ cwd giống nhau suốt vòng đời.

### Bước D: tùy chọn quan sát tệp đã unlink

Chỉ thực hiện với đúng tệp nhỏ do bài này tạo, sau khi Bước B và C đã xác nhận tiến trình vẫn giữ FD 3:

```bash
rm -- "$lab_dir/held.txt"
readlink "/proc/$demo_pid/fd/3"
stat -L -c 'device=%d inode=%i links=%h size=%s' "/proc/$demo_pid/fd/3"
```

Tên `held.txt` đã bị gỡ khỏi thư mục nhưng FD vẫn có thể tham chiếu đối tượng. Trên môi trường Linux thông thường, chuỗi đích của liên kết có hậu tố `(deleted)` và số link là 0.

Nếu có `lsof`:

```bash
lsof -nP -a -p "$demo_pid" +L1
```

Bài thực hành dùng tệp rất nhỏ để quan sát cơ chế. Không dùng biến động dung lượng `df` làm tiêu chí bắt buộc cho ví dụ này.

Nếu không còn thấy FD, kiểm tra tiến trình có hết thời hạn, kết thúc hoặc thay đổi chưa. Không lặp lại thao tác xóa trên một đường dẫn khác để mong có cùng đầu ra.

### Bước E: kết thúc đúng tiến trình con và dọn thư mục

Trước hết kiểm tra `jobs -l` và `ps` để xác nhận đó vẫn là tiến trình `sleep` của lần thực hành hiện tại:

```bash
jobs -l
ps -p "$demo_pid" -o pid,ppid,user,lstart,stat,comm
```

Nếu đúng con còn sống, yêu cầu nó kết thúc:

```bash
kill -TERM -- "$demo_pid"
```

Sau đó lấy kết quả trong cùng Bash:

```bash
if wait -f "$demo_pid"; then
    demo_status=0
else
    demo_status=$?
fi

printf 'Trang thai ket thuc: %s\n' "$demo_status"
```

Giá trị khác không do kết thúc bằng TERM là một kết quả có thể dự kiến trong bài này. Nếu con đã tự kết thúc trước đó, bỏ bước gửi tín hiệu và lấy kết quả bằng `wait`; không gửi vào một PID cũ chỉ để hoàn tất đủ các dòng lệnh.

Khi con đã kết thúc và bạn đã xác minh đúng thư mục tạm của lần thực hành, dọn tệp nếu bỏ qua Bước D:

```bash
if [ -e "$lab_dir/held.txt" ]; then
    rm -- "$lab_dir/held.txt"
fi

rmdir -- "$lab_dir"
unset demo_pid demo_status lab_dir
```

`rmdir` ở đây chỉ xóa thư mục rỗng. Nếu nó báo còn nội dung, xem lại nội dung thuộc lần thực hành trước khi quyết định xử lý; không mở rộng phạm vi dọn dẹp một cách máy móc.

### Quan sát socket chỉ đọc

Bạn có thể thực hành thêm:

```bash
ss -lntp
ss -lnup
ss -xap
```

Chọn một dòng để đọc giao thức, địa chỉ cục bộ, peer, trạng thái và thông tin process nếu có. Không cần dừng bất kỳ dịch vụ nào để hoàn thành phần này.

Nếu không có socket ở nhóm đang lọc hoặc không thấy tên tiến trình do quyền, ghi nhận đúng giới hạn đó. Một bài quan sát vẫn có giá trị khi kết quả là “không có dữ kiện trong phạm vi này”.

## 14. Tình huống tự giải và phần đối chiếu

### Tình huống A: nhầm cổng đi ra thành cổng đang nghe

Dữ liệu giả định, cùng một thời điểm và namespace:

```text
PID 8101, comm=api-worker, cwd=/srv/api

TCP LISTEN:
127.0.0.1:8080    peer 0.0.0.0:*          PID 8101 FD 6

TCP ESTABLISHED:
10.0.0.8:54120    peer 203.0.113.30:443  PID 8101 FD 9

UDP:
0.0.0.0:8080      peer 0.0.0.0:*         PID 8200 FD 4
```

**Đề bài**

1. Có đủ bằng chứng PID 8101 đang nghe TCP 443 không?
2. TCP 8080 của PID 8101 và UDP 8080 của PID 8200 có phải cùng một socket không?
3. Có thể kết luận dịch vụ TCP 8080 truy cập trực tiếp từ máy khác chỉ từ dòng trên không?
4. Dùng truy vấn nào để xác nhận lại socket nghe TCP 8080 trong ngữ cảnh đang xem?
5. Nếu cần kết nối được từ bên ngoài, bước tiếp theo nên xác nhận điều gì trước khi thay đổi cấu hình?

**Tự đối chiếu**

1. Không. Dữ kiện cho thấy một kết nối đến cổng 443 ở đầu xa, với cổng cục bộ 54120. Nó không phải dòng LISTEN tại cổng 443.
2. Không. Hai đối tượng khác giao thức và còn khác PID/FD. Cùng số cổng không biến TCP và UDP thành một.
3. Không. Socket TCP bind loopback; còn phải hiểu topology, proxy hoặc chuyển tiếp nếu có và yêu cầu truy cập thực tế.
4. Có thể dùng `ss -lntp 'sport = :8080'` rồi đọc địa chỉ và các tham chiếu tiến trình.
5. Xác nhận cách dịch vụ được thiết kế để cung cấp truy cập: bind trực tiếp, qua reverse proxy hay qua cơ chế khác. Sau đó mới xem cấu hình ứng dụng, đường đi mạng và firewall trong phạm vi cần thiết.

### Tình huống B: log cũ còn được giữ

Dữ kiện riêng, không cộng dồn với tình huống A:

- 10:00: PID 9101 mở `/var/log/batch/app.log`, device `8,2`, inode `70001`.
- 10:05: công cụ rotation đổi tên tệp cũ thành `app.log.1` và tạo `app.log` mới, inode `70002`.
- 10:10: tên `app.log.1` được unlink.
- 10:11: cả PID 9101 và worker PID 9102 đều còn giữ một FD đến inode `70001`.
- Inode cũ có số link 0, kích thước logic 536.870.912 byte, tương đương 512 MiB.
- Trong tình huống, ứng dụng có cơ chế reopen log được tài liệu riêng quy định; chưa thực hiện cơ chế đó.

**Đề bài**

1. Vì sao xem `app.log` hiện tại không đủ để tìm tệp cũ đang được giữ?
2. Dùng loại truy vấn nào để tìm các tham chiếu đã unlink?
3. Có nên cộng hai dòng cùng inode thành 1 GiB không?
4. Có thể khẳng định filesystem sẽ có thêm đúng 512 MiB trống sau khi đóng các FD không?
5. Vì sao xác định được PID không có nghĩa phải gửi KILL?
6. Cần kiểm chứng gì sau khi dùng cơ chế reopen được ứng dụng hỗ trợ?

**Tự đối chiếu**

1. Đường dẫn hiện tại trỏ đến inode 70002, còn FD cũ giữ inode 70001. Tên hiện có và đối tượng mở trước đó đã tách nhau.
2. Dùng `lsof +L1` với phạm vi phù hợp; khi đã biết PID, ghép `-a -p` để tránh mở rộng danh sách ngoài ý định.
3. Không. Đó là hai tham chiếu đến cùng đối tượng trên cùng device, không phải hai bản dữ liệu độc lập.
4. Không chắc. Đây là kích thước logic; cần xem block cấp phát và những yếu tố lưu trữ khác. Đồng thời phải bảo đảm mọi tham chiếu cần giải phóng đã được xử lý.
5. Ứng dụng có thể hỗ trợ reopen log mà không cần buộc kết thúc. KILL có thể làm mất phần việc hoặc bỏ qua dọn dẹp và chưa sửa nguyên nhân rotation.
6. Kiểm tra các FD cũ không còn giữ đối tượng ngoài ý muốn, việc ghi chuyển sang đúng tệp mới, log tiếp tục đầy đủ và tình trạng dung lượng phù hợp nếu đó là mục tiêu ban đầu.

### Tình huống C: đường dẫn tương đối

Một chương trình được khởi chạy như sau trong dữ liệu giả định:

```text
exe: /usr/bin/report-engine
cwd: /srv/report-run
đường dẫn chương trình mở: output/result.csv
đường dẫn cấu hình mà người vận hành đang xem:
    /opt/report/output/result.csv
```

Giả sử chương trình dùng cách mở đường dẫn tương đối thông thường, không đổi cwd trước lúc mở và không dùng directory FD khác.

**Đề bài**

1. Đường dẫn được phân giải từ thư mục nào?
2. Vị trí `/usr/bin/report-engine` có quyết định cwd không?
3. Tệp ở `/opt/report/output/result.csv` có chắc là tệp tiến trình đã mở không?
4. Nếu tiến trình nằm trong container, cần bổ sung dữ kiện nào?

**Tự đối chiếu**

1. Từ `/srv/report-run`, nên đường dẫn được hiểu trong góc nhìn của tiến trình là `/srv/report-run/output/result.csv`.
2. Không. Binary và cwd là hai trạng thái khác nhau.
3. Không. Cần đối chiếu đối tượng thật, chẳng hạn qua FD, metadata và cấu hình khởi chạy. Hai đường dẫn có thể khác hoặc có quan hệ link/mount; dữ kiện hiện tại chưa xác nhận điều đó.
4. Cần hiểu root và mount namespace của tiến trình cùng ánh xạ đường dẫn giữa container và nơi người vận hành đang đọc.

## 15. Lỗi thường gặp và dữ kiện cần bổ sung

| Nhận định dễ sai | Vì sao chưa đủ | Dữ kiện hoặc cách kiểm tra |
|---|---|---|
| “Có chữ 443 nên máy này nghe HTTPS” | Có thể là cổng peer của kết nối đi ra | Đọc local/peer và trạng thái LISTEN |
| “Không thấy PID nên không có tiến trình liên quan” | Có thể thiếu quyền hoặc socket đã đổi trạng thái | Xem quyền, thời điểm và loại trạng thái |
| “FD 7 luôn là socket vừa tìm” | FD có thể bị đóng và tái sử dụng | Đọc lại đích và đối chiếu thời điểm |
| “PID giống nhau nên vẫn là lần chạy cũ” | PID có thể tái sử dụng | Đối chiếu thời điểm bắt đầu |
| “cwd là thư mục chứa binary” | Hai tham chiếu có vai trò khác nhau | Đọc riêng `cwd` và `exe` |
| “pwd của tôi cho biết cwd dịch vụ” | Lệnh đang phản ánh shell hiện tại | Xem `/proc/PID/cwd` của đích |
| “Tệp đã mất tên thì không còn dùng dung lượng” | Vẫn có thể còn tham chiếu mở | Tìm số link 0 và các FD liên quan |
| “Hai dòng lsof là hai bản tệp” | Có thể cùng device/inode | Nhóm theo đối tượng phù hợp |
| “lsof -p và -i tự là giao nhau” | Quy tắc chọn có thể kết hợp OR | Dùng `-a` theo ý định |
| “/proc/PID/net chỉ chứa socket PID đó” | Đó là góc nhìn network namespace | Nối với bảng FD hoặc dùng công cụ phù hợp |
| “Cùng chuỗi đường dẫn là cùng tệp host” | Có thể khác root/mount namespace | Đối chiếu ngữ cảnh filesystem |
| “Có socket nghe thì ứng dụng khỏe” | Chưa kiểm tra xử lý yêu cầu | Thực hiện kiểm tra chức năng phù hợp |

Một bản ghi chẩn đoán gọn có thể gồm:

```text
Thời điểm quan sát:
PID, thời điểm bắt đầu, chủ sở hữu:
Ngữ cảnh host/container và namespace liên quan:
Câu hỏi cần trả lời:
Lệnh đọc và bộ lọc:
FD / device / inode / endpoint tìm được:
Bằng chứng đối chiếu:
Giới hạn quyền hoặc dữ liệu chưa có:
Kết luận được dữ kiện hỗ trợ:
Bước tiếp theo để xác nhận nguyên nhân:
```

## 16. Tự kiểm tra kiến thức

1. Vì sao cùng số FD ở hai tiến trình không xác nhận cùng tài nguyên?
2. Khác biệt giữa đường dẫn hiện có và đối tượng được FD giữ là gì?
3. Vì sao cần `-a` khi ghép nhiều tiêu chí `lsof`?
4. Socket nghe TCP khác một kết nối ESTABLISHED ở điểm nào?
5. Trong một dòng có hai endpoint, làm sao tránh nhầm cổng từ xa thành cổng cục bộ?
6. `cwd`, `exe` và `root` trả lời ba câu hỏi nào?
7. Vì sao chỉ nên đọc liên kết và metadata trước khi quyết định mở nội dung một FD?
8. Tệp có số link 0 nhưng còn mở gợi ý điều gì?
9. Kết quả trống có thể bị ảnh hưởng bởi quyền và namespace như thế nào?
10. Cần ghi thêm dữ kiện gì để người khác biết bằng chứng thuộc đúng lần chạy?

Khi hoàn tất bài, bạn cần đọc được một chuỗi liên hệ cụ thể: **lần chạy của tiến trình → tham chiếu FD hoặc cwd → đối tượng filesystem hay socket → ngữ cảnh và thời điểm quan sát**. Chuỗi này giúp chuyển từ việc thấy một tên hoặc một cổng sang một nhận định có thể kiểm chứng.
