# Vòng đời tiến trình, PID, PPID và quan hệ cha con

Khi chạy một lệnh, bạn không chỉ yêu cầu máy đọc một tệp chương trình. Hệ điều hành còn quản lý một lần thực thi với danh tính, bộ nhớ, tài nguyên, trạng thái lập lịch và kết quả kết thúc. Những thông tin đó giúp giải thích vì sao một lệnh đang chờ, một chương trình sinh nhiều worker hoặc một tiến trình đã kết thúc vẫn còn được công cụ quan sát hiển thị.

Bài học dùng Ubuntu và Bash làm môi trường thực hành. Trọng tâm là vòng đời tiến trình người dùng, PID, PPID và quan hệ cha con; phần điều khiển tín hiệu, lập lịch và quản lý dịch vụ chỉ được nhắc khi giúp phân biệt đúng khái niệm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt chương trình trên đĩa với một tiến trình đang được hệ điều hành quản lý.
- Đọc PID, PPID, trạng thái và thời điểm bắt đầu của tiến trình.
- Giải thích vai trò của tạo tiến trình, `exec`, kết thúc và `wait`.
- Vẽ cây cha con từ một bảng quan sát có thời điểm rõ ràng.
- Phân biệt tiến trình đang ngủ, bị dừng, zombie và tiến trình được nhận nuôi.
- Thực hành tạo một tiến trình con ngắn, quan sát và lấy kết quả kết thúc trong Bash.
- Nhận ra giới hạn của PID, tên chương trình và một ảnh chụp trạng thái.

## 1. Chương trình và tiến trình là hai đối tượng khác nhau

**Chương trình** là mã có thể được thực thi, ví dụ tệp `/usr/bin/sleep`. **Tiến trình** là một lần thực thi được hệ điều hành quản lý.

Nếu hai terminal cùng chạy `sleep 30`, chúng có thể dùng cùng tệp chương trình nhưng tạo hai tiến trình khác nhau:

```text
Chương trình /usr/bin/sleep
        |
        +--> Lần chạy A: PID 5101
        |
        +--> Lần chạy B: PID 5220
```

Mỗi lần chạy có thể có thời điểm bắt đầu, cha, môi trường và trạng thái riêng. Hai tiến trình cùng tên không vì thế trở thành cùng một đối tượng.

Một tiến trình thường liên quan đến:

| Thành phần | Ví dụ thông tin |
|---|---|
| Định danh | PID, PPID |
| Danh tính quyền | UID, GID, nhóm và các đặc quyền liên quan |
| Không gian địa chỉ | Mã đang thực thi, dữ liệu, stack và ánh xạ bộ nhớ |
| Tài nguyên mở | File descriptor, socket, pipe |
| Ngữ cảnh | Môi trường, thư mục làm việc, namespace |
| Điều khiển thực thi | Luồng, trạng thái chờ hoặc sẵn sàng được chạy |
| Kết quả | Mã thoát hoặc thông tin kết thúc do tín hiệu |

Các thành phần có thể được kế thừa, chia sẻ hoặc thay đổi theo những cơ chế khác nhau. Không nên hiểu “hai tiến trình khác nhau” thành “chúng không thể có tài nguyên dùng chung”.

### Một chương trình không nhất thiết chỉ có một tiến trình

Trình duyệt, cơ sở dữ liệu hoặc máy chủ ứng dụng có thể dùng nhiều tiến trình. Một tiến trình cũng có thể có nhiều luồng thực thi.

Trong quan sát thông thường:

- PID nhận diện tiến trình theo góc nhìn của công cụ.
- TID nhận diện một luồng ở mức nhân.
- Các luồng trong cùng nhóm luồng có cùng TGID; TGID tương ứng với PID tiến trình theo cách dùng thông thường.

Không coi mọi dòng khi bật chế độ hiển thị thread là một tiến trình con riêng. Mối liên hệ PID/TGID/TID được giải thích trong [getpid(2)](https://man7.org/linux/man-pages/man2/getpid.2.html).

## 2. PID và PPID cho biết điều gì?

**PID**, Process ID, là số định danh tiến trình. **PPID**, Parent Process ID, là PID của cha hiện tại theo ngữ cảnh quan sát.

Ví dụ giả định:

| PID | PPID | Tên |
|---|---|---|
| `4000` | `1800` | `bash` |
| `4100` | `4000` | `worker` |
| `4101` | `4000` | `sleep` |
| `4200` | `4100` | `helper` |

Quan hệ:

```text
bash(4000)
├── worker(4100)
│   └── helper(4200)
└── sleep(4101)
```

Từ bảng này:

- `worker` và `sleep` là con trực tiếp của Bash.
- `helper` là con trực tiếp của `worker`.
- `helper` là hậu duệ của Bash, nhưng PPID của nó không phải `4000`.
- Hai tiến trình có cùng PPID là anh em trong cây hiện tại.

PPID mô tả quan hệ ở thời điểm đọc. Nếu cha ban đầu đã kết thúc, con có thể được nhận nuôi và PPID đổi. Vì vậy không khẳng định PPID hiện tại luôn là tiến trình đầu tiên tạo ra nó.

### PID không phải UID

PID `1001` là số của một tiến trình; UID `1001` là số của một danh tính người dùng. Hai số giống nhau không tạo ra quan hệ đặc biệt.

Tương tự, một tiến trình con không nhất thiết luôn có cùng UID với cha suốt vòng đời. Quan hệ cha con và danh tính quyền là hai loại thông tin phải đọc riêng.

### PID không phải tên vĩnh viễn

Sau khi một tiến trình kết thúc và được thu hồi, số PID có thể được tái sử dụng. PID thấp không chứng minh tiến trình có quyền cao hơn; PID lớn không tự cho biết nó là tiến trình con của PID nhỏ gần nhất.

Khi báo cáo sự cố, ghi cả máy, thời điểm, PID, thời điểm bắt đầu và chương trình liên quan. Đừng lưu một PID rồi nhiều giờ sau tác động lên số đó mà chưa xác nhận lại đối tượng.

Procfs có thông tin `starttime` tính từ lúc khởi động để phân biệt các lần sống cùng số PID. Không tự tách `/proc/<PID>/stat` chỉ bằng đếm từ trắng đơn giản nếu cần viết bộ phân tích, vì trường tên chương trình có định dạng cần xử lý đúng. [proc_pid_stat(5)](https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html)

### Namespace làm góc nhìn PID khác nhau

Trong PID namespace, cùng một tiến trình có thể có số khác nhau ở những lớp quan sát khác nhau. PID `1` trong container không tự đồng nghĩa là PID `1` của host. Những namespace khác nhau cũng có thể dùng cùng một số PID cho những đối tượng khác. [pid_namespaces(7)](https://man7.org/linux/man-pages/man7/pid_namespaces.7.html)

Các ví dụ tiếp theo xét cùng một máy và cùng góc nhìn PID. Khi làm việc với container, cần ghi rõ ngữ cảnh trước khi ghép dữ liệu từ nhiều nguồn.

## 3. Vòng đời điển hình: tạo, chạy, chờ, kết thúc, thu hồi

Một mô hình khái quát:

```text
Được tạo
    |
    v
Sẵn sàng được lập lịch <----+
    |                      |
    v                      |
Được CPU chạy              |
    |                      |
    +--> Chờ sự kiện ------+
    |
    +--> Bị dừng rồi tiếp tục, nếu có
    |
    v
Kết thúc thực thi
    |
    v
Còn thông tin kết thúc để cha thu nhận, nếu cần
    |
    v
Được thu hồi
```

Không phải mọi tiến trình đi qua từng ô theo cùng trình tự. Một tiến trình có thể ngủ và được đánh thức nhiều lần, hoặc kết thúc rất nhanh đến mức công cụ không kịp bắt gặp.

“Chạy” trong ngôn ngữ thường ngày có thể nghĩa chương trình còn sống. Ở mức lập lịch, một tiến trình còn sống có thể đang chờ và không dùng CPU tại thời điểm đó.

## 4. Tạo tiến trình con và chạy chương trình khác

### `fork` tạo một đối tượng tiến trình mới

Mô hình Unix thường dùng `fork` để tạo con:

```text
Trước:
parent PID 4000

Sau fork:
parent PID 4000
└── child PID 4100, PPID 4000
```

Cha và con có không gian bộ nhớ riêng theo cơ chế của `fork`; ban đầu nội dung tương ứng giống nhau. Linux dùng kỹ thuật copy-on-write để tránh chép ngay toàn bộ các trang bộ nhớ khi chưa cần. Con cũng nhận bản sao bảng file descriptor; những descriptor tương ứng có thể tham chiếu cùng open file description. [fork(2)](https://man7.org/linux/man-pages/man2/fork.2.html)

Điểm cần giữ:

- PID của cha không đổi chỉ vì có con mới.
- Con có PID riêng và PPID trỏ tới cha.
- Thay một biến thông thường trong bộ nhớ riêng của con không tự sửa biến đó ở cha.
- Hai phía vẫn có thể dùng tài nguyên chung hoặc IPC nếu được thiết kế như vậy.

Đây là mô hình để hiểu quan hệ. Không suy rằng mọi shell và mọi thư viện đều phải gọi đúng một syscall mang tên `fork` cho mỗi lệnh; Linux còn có các cơ chế và đường triển khai khác như clone hoặc spawn.

### `exec` thay chương trình trong cùng tiến trình

Sau khi có con, một đường phổ biến là con gọi `exec` để chạy chương trình đích:

```text
child PID 4100 đang chạy mã chuẩn bị
        |
        | exec chương trình worker
        v
PID 4100 đang chạy worker
```

`execve` thay ảnh chương trình trong tiến trình; không tự tạo một PID mới. Một lần `exec` thành công không quay về tiếp tục mã của chương trình cũ như một lời gọi hàm bình thường. [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html)

Vì vậy:

| Sự kiện | Có tiến trình mới? | PID đang xét |
|---|---|---|
| Tạo con | Có | Con nhận PID riêng |
| Con thực thi chương trình khác bằng exec | Không phải một lần tạo con mới | PID của con giữ nguyên |
| Chương trình kết thúc rồi supervisor chạy lại bản mới | Có một lần sống mới | Thường là PID khác; vẫn cần kiểm tra |

Nếu thấy cùng PID nhưng tên chương trình đổi, một khả năng hợp lệ là đã có `exec`. Nếu thấy cùng tên với PID khác, có thể đó là hai bản chạy hoặc một lần restart.

### Cha không tự chờ theo một quy tắc bắt buộc duy nhất

Cha có thể chờ con, tiếp tục làm việc song song hoặc quản lý nhiều con. Chính chương trình cha và cơ chế khởi chạy quyết định cách phối hợp.

Cha cũng không được bảo đảm luôn chạy trước con ngay sau tạo. Hai bên được lập lịch; không dùng thứ tự in ra màn hình của một ví dụ nhỏ để suy một quy tắc cố định cho mọi hệ thống.

## 5. Những trạng thái thường thấy

Khi quan sát trên Ubuntu, các ký tự trạng thái giúp đặt câu hỏi tiếp theo:

| Ký tự | Ý nghĩa cơ bản | Cách hiểu khi điều tra |
|---|---|---|
| `R` | Đang chạy hoặc có thể chạy | Có thể đang được CPU chạy hoặc chờ lượt CPU |
| `S` | Chờ có thể bị đánh thức theo cơ chế ngắt phù hợp | Thường gặp ở chương trình chờ dữ liệu, timer hoặc sự kiện |
| `D` | Chờ không ngắt được theo trạng thái đó | Thường liên quan I/O; cần xem tài nguyên đang chờ |
| `T` | Bị dừng | Chưa kết thúc; có thể được tiếp tục |
| `t` | Dừng do tracing | Phân biệt với một lần dừng thông thường |
| `Z` | Zombie | Đã kết thúc thực thi, còn thông tin kết thúc chưa được thu hồi |
| `I` | Idle kernel thread trong những trường hợp tương ứng | Không áp dụng như cách gọi chung mọi ứng dụng ít dùng CPU |

Bộ mã và các ký tự bổ sung trong `STAT` được mô tả bởi [ps(1)](https://man7.org/linux/man-pages/man1/ps.1.html). Những ký tự theo sau trạng thái đầu có thể là cờ như session leader hoặc foreground process group, không phải toàn bộ một trạng thái mới.

### `S` thường là hành vi bình thường

`sleep` chờ timer, shell chờ đầu vào và một máy chủ chờ yêu cầu có thể ở `S`. “Sleeping” không đồng nghĩa ứng dụng hỏng.

Một worker đang chờ I/O cũng không thể được đánh giá chỉ bằng phần trăm CPU thấp. Cần xem tiến độ công việc và điều kiện nó đang chờ.

### `D` cần tìm điều kiện chờ, không vội tăng mức tín hiệu

`D` không chứng minh chắc chắn ổ đĩa đã hỏng hoặc tiến trình không bao giờ thoát được. Nó là dấu hiệu cần đối chiếu I/O, bộ lưu trữ hoặc tài nguyên liên quan.

Một yêu cầu kết thúc có thể chưa được xử lý ngay khi task còn ở trạng thái chờ không ngắt được. Gửi lặp lại tín hiệu mạnh không sửa nguyên nhân của phép chờ.

### `T` khác `Z`

Tiến trình bị dừng vẫn còn trạng thái thực thi để tiếp tục. Zombie đã kết thúc và không quay lại chạy công việc cũ. Hai trường hợp cần những hướng xử lý khác nhau.

## 6. Kết thúc và vai trò của `wait`

Một tiến trình có thể kết thúc bằng đường bình thường của chương trình hoặc do một tín hiệu có tác dụng kết thúc. Hệ thống giữ thông tin để cha biết kết quả; việc lấy kết quả và thu hồi là một phần của vòng đời.

Trong mô hình thông thường:

```text
Child kết thúc
       |
       v
Kernel giữ trạng thái kết thúc
       |
       v
Parent dùng wait/waitpid hoặc cơ chế tương ứng
       |
       v
Thông tin được thu nhận, phần còn lại được thu hồi
```

Họ hàm `wait` có thể chờ thay đổi trạng thái của con và lấy thông tin kết thúc. Nếu con đã kết thúc trước lúc gọi, một phép chờ thích hợp có thể trả về ngay; nếu chưa, nó có thể phải chờ. [wait(2)](https://man7.org/linux/man-pages/man2/wait.2.html)

Cha không nhất thiết phải đứng im trong một lệnh blocking mới có thể quản lý con; ứng dụng có thể dùng lựa chọn không chặn hoặc vòng sự kiện. Điều cần thiết là nó xử lý vòng đời con đúng theo thiết kế.

### Mã thoát không phải PID

PID nhận diện lần chạy; mã thoát cho biết kết quả của lần chạy theo quy ước của chương trình.

Ví dụ giả định:

```text
PID: 4100
Kết thúc bình thường với mã: 7
```

PID `4100` không có nghĩa mã thoát `4100`. Mã `0` thường biểu diễn thành công; mã khác `0` cần được giải thích theo chương trình. Kết thúc do tín hiệu còn có thông tin riêng ở mức giao diện hệ thống.

Trong Bash, `$?` là trạng thái của lệnh vừa hoàn tất. Nếu chạy thêm lệnh khác trước khi lưu, giá trị bạn muốn đọc có thể đã bị thay.

## 7. Zombie và tiến trình mồ côi

### Zombie: đã kết thúc nhưng chưa được thu hồi theo đường thông thường

Zombie không còn thực thi mã ứng dụng. Nó giữ một lượng thông tin quản lý để cha nhận kết quả, thay vì tiếp tục giữ toàn bộ không gian làm việc như một tiến trình đang sống.

Một zombie xuất hiện ngắn giữa lúc con kết thúc và lúc cha thu hồi có thể là bình thường. Nhiều zombie tồn tại lâu cần điều tra cha hoặc cơ chế giám sát đang quản lý chúng.

Không “giết thêm lần nữa” một zombie để buộc nó kết thúc: phần thực thi đã kết thúc rồi. Hướng điều tra là tiến trình cha có xử lý trạng thái con hay không và có cần khắc phục ứng dụng quản lý con.

Cũng không kết thúc một tiến trình cha quan trọng chỉ vì thấy một dòng `Z`. Trước hết xác nhận số lượng, thời gian tồn tại và tác động; hành động với cha có thể ảnh hưởng nhiều công việc.

### Mồ côi: cha ban đầu kết thúc

Một tiến trình có thể vẫn đang sống khi cha ban đầu đã thoát. Nó được gán cha mới theo cơ chế nhận nuôi.

```text
Ban đầu:
parent(4100)
└── worker(4200)

Sau khi parent kết thúc:
reaper(3000)
└── worker(4200)
```

PID `4200` của worker giữ nguyên; PPID đổi từ `4100` sang `3000` theo dữ kiện minh họa. Worker có thể tiếp tục chạy hoặc chờ bình thường.

Trên Linux, một orphan được nhận bởi ancestor subreaper còn sống gần nhất nếu có, hoặc bởi tiến trình init tương ứng theo cơ chế của hệ thống. Vì vậy, không dùng quy tắc tuyệt đối “mọi orphan đều lập tức có PPID 1”. [PR_SET_CHILD_SUBREAPER](https://man7.org/linux/man-pages/man2/PR_SET_CHILD_SUBREAPER.2const.html)

### Phân biệt bằng hai câu hỏi

| Khái niệm | Câu hỏi chính |
|---|---|
| Zombie | Tiến trình đã kết thúc nhưng trạng thái kết thúc còn chờ thu hồi không? |
| Orphan được nhận nuôi | Cha ban đầu đã kết thúc, nên quan hệ cha được chuyển sang đối tượng khác chưa? |

Một tiến trình được nhận nuôi không vì thế là zombie. Việc thoát và việc đổi cha là hai sự kiện khác nhau.

Khi một tiến trình kết thúc, các con còn lại được nhận nuôi; thông tin thoát của chính nó có thể được cha nhận qua wait. Những hành vi này được mô tả trong [_exit(2)](https://man7.org/linux/man-pages/man2/_exit.2.html).

## 8. Không đồng nhất cây cha con với nhóm quản lý dịch vụ

Cây PPID trả lời “ai là cha hiện tại?”. Nó không tự trả lời:

- Những tiến trình nào thuộc cùng một service unit?
- Tín hiệu gửi tới một PID có tác động đến toàn bộ hậu duệ không?
- Những tiến trình nào thuộc cùng process group hoặc session?
- Chương trình nào sẽ tự được supervisor khởi chạy lại?

Kết thúc một cha không mặc nhiên kết thúc mọi con và cháu. Chúng có thể được nhận nuôi, nhận một tín hiệu từ cơ chế khác hoặc bị service manager xử lý theo chính sách riêng.

Một lệnh gửi tín hiệu có thể nhắm PID hoặc process group tùy cách sử dụng; đó là phạm vi khác với toàn bộ cây hậu duệ. [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html)

Với dịch vụ systemd, cgroup và các cấu hình như `KillMode` tham gia vào cách dừng nhóm tiến trình. Không thay quy trình dừng một unit bằng việc giết ngẫu nhiên PID mà bạn đoán là cha lớn nhất. [systemd.kill](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html)

Bài thực hành dưới đây chỉ tạo các tiến trình thử ngắn, không thao tác trên dịch vụ hệ thống.

## 9. Quan sát bằng `ps`, `pstree` và procfs

### Chọn cột để tránh đọc nhầm

Quan sát shell hiện tại trong Bash:

```bash
ps -p "$$" -o pid,ppid,user,stat,lstart,etime,comm
```

| Cột | Cách dùng |
|---|---|
| `PID` | Số định danh theo góc nhìn hiện tại |
| `PPID` | Cha hiện tại |
| `USER` | Người dùng hiệu lực theo định dạng công cụ |
| `STAT` | Trạng thái và những cờ bổ sung |
| `LSTART` | Thời điểm bắt đầu theo cách hiển thị của công cụ |
| `ELAPSED` hoặc `ETIME` | Thời gian đã trôi qua từ khi bắt đầu |
| `COMMAND` từ `comm` | Tên chương trình theo trường ngắn |

Nếu cần đối số để phân biệt các lần chạy, có thể thêm `args`. Tuy nhiên, đối số có thể chứa dữ liệu nội bộ hoặc bí mật do ứng dụng đưa vào, nên chỉ lấy phần cần thiết.

Quan sát toàn bộ tập tiến trình mà môi trường cho phép thấy:

```bash
ps -eo pid,ppid,user,stat,etime,comm --forest
```

Đây là ảnh chụp trạng thái. Các tiến trình có thể được tạo hoặc kết thúc ngay sau khi lệnh đọc thông tin; không coi bảng là một nhật ký đầy đủ mọi sự kiện.

### Lọc con trực tiếp của một tiến trình

Với Bash hiện tại:

```bash
ps --ppid "$$" -o pid,ppid,stat,etime,comm
```

Phép lọc này chọn theo PPID trực tiếp tại lúc quan sát. Nó không tự tìm toàn bộ cháu, chắt. Lệnh `ps` đang thu thập cũng có thể xuất hiện như một con ngắn của shell.

Nếu không thấy một lệnh rất nhanh như `true` trong bảng, điều đó có thể chỉ vì lệnh đã kết thúc trước khi bạn lấy mẫu.

### Xem cây

Nếu có công cụ `pstree`:

```bash
pstree -p "$$"
pstree -sp "$$"
```

- `-p` thêm PID.
- `-s` hiển thị chuỗi cha của đối tượng được chọn.
- Dạng tên trong ngoặc nhọn có thể biểu diễn thread, cần phân biệt với tiến trình con.

`pstree` có thể gộp những nhánh giống nhau ở chế độ mặc định hoặc không hiển thị đủ dữ liệu vì chính sách procfs. [pstree(1)](https://man7.org/linux/man-pages/man1/pstree.1.html)

Nếu máy không có `pstree`, các lệnh `ps` đã đủ để làm phần đọc PID/PPID. Không cần cài thêm công cụ chỉ để hoàn thành bài tập dữ liệu ở cuối bài.

### Đọc thông tin từ procfs

Với shell chính trong phiên Bash:

```bash
sed -n \
    -e '/^Name:/p' \
    -e '/^State:/p' \
    -e '/^Tgid:/p' \
    -e '/^Pid:/p' \
    -e '/^PPid:/p' \
    -e '/^Threads:/p' \
    "/proc/$$/status"
```

`/proc/<PID>/status` chứa thông tin định danh, trạng thái, cha và số luồng theo định dạng dễ đọc. [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)

Procfs là giao diện trạng thái của nhân, không phải thư mục chứa các bản ghi vĩnh viễn của những tiến trình đã từng tồn tại. Một đường `/proc/<PID>` có thể biến mất khi đối tượng được thu hồi.

Cũng cần phân biệt cách hiển thị của tiến trình với luồng. Đối với chương trình đa luồng, việc xem một entry của một luồng không có nghĩa bạn đang nhìn một tiến trình con có PPID riêng theo cách suy luận đơn giản.

## 10. Các giá trị PID trong Bash

Trong một phiên Bash thông thường:

| Biểu thức | Vai trò |
|---|---|
| `$$` | PID của shell theo quy tắc của Bash |
| `$PPID` | PID cha mà Bash cung cấp cho ngữ cảnh của nó |
| `$!` | PID của lệnh/job bất đồng bộ gần nhất theo cách Bash định nghĩa |
| `$BASHPID` | PID của tiến trình Bash hiện tại, hữu ích khi phân biệt ngữ cảnh subshell |
| `$?` | Trạng thái lệnh vừa hoàn tất, không phải PID |

Các quy tắc tham số và biến này thuộc [bash(1)](https://man7.org/linux/man-pages/man1/bash.1.html). Đặc biệt, `$$` trong một subshell Bash không nhất thiết đổi theo cách người mới dự đoán; đừng dùng riêng nó để phủ nhận rằng một ngữ cảnh con đã tồn tại.

Ví dụ tạo một lệnh nền đơn giản:

```bash
sleep 15 &
child_pid=$!
printf 'parent=%s child=%s\n' "$$" "$child_pid"
```

Lưu `$!` ngay sau đúng lệnh cần theo dõi. Nếu khởi chạy một lệnh nền khác trước khi lưu, bạn có thể lấy PID của đối tượng mới hơn.

Phần thực hành dùng một lệnh nền đơn, không dùng pipeline hoặc danh sách phức tạp. Với một pipeline, một job có thể gồm nhiều tiến trình và `$!` không phải danh sách toàn bộ PID trong job.

### Builtin không nhất thiết tạo một tiến trình riêng

Các lệnh như `cd` hoặc một lần `printf` builtin có thể được shell thực hiện trong chính ngữ cảnh của nó. Gõ một dòng lệnh không đồng nghĩa luôn có một tiến trình mới mang tên dòng đó.

Ngược lại, pipeline, lệnh ngoài và ngữ cảnh con có thể tạo nhiều tiến trình. Đọc cấu trúc lệnh và bảng tiến trình cùng nhau, thay vì đếm số dòng lệnh để suy số PID.

## 11. Thực hành vòng đời của một tiến trình con ngắn

Không cần `sudo` và không cần tạo tệp. Thực hiện trong một terminal Bash của tài khoản hiện có. Các số PID trên máy bạn sẽ khác ví dụ.

### Bước 1: quan sát shell cha

```bash
printf 'shell pid=%s ppid=%s\n' "$$" "$PPID"
ps -p "$$" -o pid,ppid,user,stat,lstart,comm
```

Ghi lại PID shell và đối chiếu PPID. Tùy bạn mở terminal từ desktop, SSH hoặc một công cụ khác, chuỗi cha có thể khác nhau. Không yêu cầu mọi Ubuntu có cùng cây cha.

### Bước 2: tạo con và lưu đúng PID

```bash
sleep 15 &
child_pid=$!
printf 'observing child=%s of shell=%s\n' "$child_pid" "$$"
```

Lệnh `sleep` này không tạo tải CPU cao. Nó chờ một khoảng thời gian ngắn rồi kết thúc.

Ngay sau đó:

```bash
ps -p "$$,$child_pid" -o pid,ppid,stat,etime,comm
jobs -l
```

Dự kiến:

- Shell có PID như đã ghi.
- `sleep` có PID bằng `child_pid`.
- PPID của `sleep` là PID shell trong ca đơn giản này.
- `sleep` thường ở `S` trong lúc chờ timer.

Nếu bạn đọc hướng dẫn quá lâu và `sleep` đã xong, bảng có thể không còn dòng đó. Đó là một kết quả phù hợp vòng đời; tạo một lệnh thử mới cùng cách và lưu lại PID mới nếu cần quan sát lần nữa.

### Bước 3: lấy kết quả hoàn tất

Trong chính shell đã khởi chạy nó:

```bash
if wait "$child_pid"; then
    child_status=0
else
    child_status=$?
fi
printf 'child=%s status=%s\n' "$child_pid" "$child_status"
```

`wait` có thể chờ phần thời gian còn lại của `sleep` hoặc trả ngay nếu Bash đã biết nó hoàn tất. Với lần chạy kết thúc bình thường, trạng thái dự kiến là `0`.

Bash có thể đã thu nhận trạng thái con ở mức hệ thống trước khi bạn gõ `wait` và giữ kết quả để builtin trả lại. Vì vậy, không yêu cầu phải thấy zombie trong khoảng từ lúc `sleep` hết giờ đến khi bạn gõ lệnh này.

### Bước 4: xem lại

```bash
ps -p "$child_pid" -o pid,ppid,stat,lstart,comm
```

Nếu tiến trình đã được thu hồi, không còn dòng tương ứng trong lần quan sát đó. Header còn được in không có nghĩa tiến trình vẫn sống.

Trong một môi trường rất bận, số PID có thể được dùng lại về sau. Nếu thấy một dòng khác, đối chiếu thời điểm bắt đầu và chương trình, không mặc định đó vẫn là `sleep` cũ.

Dọn các biến thử:

```bash
unset child_pid child_status
```

Không có tiến trình cần kết thúc bằng tín hiệu nếu bạn đã chờ lệnh thử hoàn tất.

## 12. Thực hành: mã thoát khác PID

Tạo một Bash con kết thúc ngay bằng mã giả định `7`:

```bash
bash -c 'exit 7' &
exit_demo_pid=$!
```

Lấy kết quả:

```bash
if wait "$exit_demo_pid"; then
    exit_demo_status=0
else
    exit_demo_status=$?
fi

printf 'pid=%s exit_status=%s\n' "$exit_demo_pid" "$exit_demo_status"
```

Kết quả mong đợi:

- `pid` là số do hệ điều hành cấp, không cần bằng một giá trị cố định.
- `exit_status` là `7` theo đoạn chương trình đã cho.

Không dùng sự vắng mặt trong `ps` để thay cho kết quả thành công hoặc thất bại. Tiến trình biến mất chỉ cho biết nó không còn trong tập quan sát hiện tại; kết quả hoàn tất cần được lấy bằng cơ chế phù hợp.

Sau đó:

```bash
unset exit_demo_pid exit_demo_status
```

Nếu gõ `wait` từ một terminal khác, terminal đó không phải shell đã quản lý lệnh nền trong ví dụ. Đừng kỳ vọng nó lấy được cùng kết quả chỉ vì bạn biết số PID.

## 13. Thực hành: exec giữ nguyên PID

Đoạn sau tạo một Bash con dành riêng cho phép thử rồi cho nó `exec` một Bash khác. Shell tương tác của bạn vẫn tồn tại sau khi phép thử xong.

```bash
env -u BASH_ENV bash --noprofile --norc <<'BASH_DEMO'
printf 'before exec: pid=%s ppid=%s\n' "$$" "$PPID"
exec bash --noprofile --norc -c 'printf "after exec: pid=%s ppid=%s\n" "$$" "$PPID"'
BASH_DEMO
```

`env -u BASH_ENV` chỉ bỏ biến khởi động không tương tác đó khỏi môi trường của lần chạy thử; không đổi ngược môi trường shell cha. Các cờ giúp tránh nạp profile/rc trong ca minh họa.

Hai dòng dự kiến có cùng PID và cùng PPID, nếu không có sự kiện làm thay đổi quan hệ cha trong lúc thử. Chương trình Bash thứ hai thay chương trình thứ nhất trong chính tiến trình thử.

Không gõ trực tiếp `exec bash ...` vào shell làm việc rồi kỳ vọng shell cũ vẫn còn chạy ở phía sau. Trong đoạn trên, `exec` được đặt bên trong tiến trình con có chủ đích.

Phép thử dùng hai chương trình cùng loại để in PID thuận tiện; ý nghĩa vẫn là thay ảnh chương trình, không phải tạo thêm một con bằng `exec`.

## 14. Kế thừa môi trường không phải đồng bộ hai chiều

Một tiến trình con có thể nhận môi trường từ cha. Sau đó, sửa biến trong con không tự cập nhật lại giá trị ở cha; hai bên giữ trạng thái riêng theo cơ chế kế thừa. [environ(7)](https://man7.org/linux/man-pages/man7/environ.7.html)

Ví dụ không cần tạo tệp:

```bash
PROCESS_DEMO_STAGE='parent'
export PROCESS_DEMO_STAGE

bash -c '
    printf "child received=%s\n" "$PROCESS_DEMO_STAGE"
    PROCESS_DEMO_STAGE=child
    printf "child changed=%s\n" "$PROCESS_DEMO_STAGE"
'

printf 'parent still=%s\n' "$PROCESS_DEMO_STAGE"
unset PROCESS_DEMO_STAGE
```

Dự kiến:

```text
child received=parent
child changed=child
parent still=parent
```

Điều này giúp giải thích vì sao một script chạy như chương trình con không tự đổi môi trường terminal gọi nó. Nếu nạp mã vào shell hiện tại bằng `.` hoặc `source`, đó là một ngữ cảnh thực hiện khác và có thể thay đổi trạng thái của shell hiện tại.

Tương tự, một tiến trình con đổi thư mục làm việc không tự buộc cha chuyển thư mục. Quan hệ cha con không phải một liên kết tự đồng bộ mọi thuộc tính.

## 15. Bài tập: dựng cây từ bảng PID/PPID

### Dữ kiện

Bảng dưới là một ảnh chụp giả định ở cùng thời điểm, cùng máy và cùng góc nhìn PID. Tên được dùng để mô tả; các PID là dữ kiện bài tập.

| PID | PPID | Trạng thái | Tên |
|---|---|---|---|
| `1` | `0` | `S` | `systemd` |
| `300` | `1` | `S` | `user-manager` |
| `500` | `300` | `S` | `bash` |
| `700` | `500` | `S` | `runner` |
| `701` | `700` | `R` | `worker` |
| `702` | `500` | `S` | `sleep` |
| `800` | `700` | `Z` | `worker` |

### Câu hỏi

1. Vẽ cây quan hệ hiện tại.
2. Những con trực tiếp của `bash(500)` là ai?
3. `worker(701)` có phải con trực tiếp của `bash(500)` không?
4. Hai dòng có tên `worker` có phải cùng một tiến trình không?
5. Dòng nào đã kết thúc thực thi nhưng còn thông tin chờ thu hồi?
6. Trạng thái `S` của `runner` có chứng minh nó bị hỏng không?
7. Một tín hiệu gửi riêng tới PID `500` có tự biểu diễn thao tác dừng toàn bộ cây không?

### Tự đối chiếu

Cây:

```text
systemd(1)
└── user-manager(300)
    └── bash(500)
        ├── runner(700)
        │   ├── worker(701)
        │   └── worker(800) [Z]
        └── sleep(702)
```

1. Quan hệ được nối bằng PPID, không bằng tên hoặc độ gần số PID.
2. `runner(700)` và `sleep(702)`.
3. Không. Nó là con của `runner(700)` và là hậu duệ của Bash.
4. Không. PID `701` và `800` là hai đối tượng trong bảng này; trạng thái còn khác nhau.
5. `worker(800)` đang ở `Z`.
6. Không. Nó có thể đang chờ một sự kiện hoặc công việc của con theo thiết kế.
7. Không. Một đích PID đơn không tự là toàn bộ cây hậu duệ; cần phân biệt phạm vi tín hiệu và cơ chế quản lý.

## 16. Bài tập: tạo con, exec và nhận nuôi

### Dữ kiện

Đây là một tình huống giả định riêng. Không có PID namespace khác trong ca.

- Tiến trình supervisor `3000` còn sống và được đặt làm subreaper.
- `launcher(4000)` là con trực tiếp của `3000`.
- `4000` tạo con `4100`.
- `4100` exec chương trình `worker` thành công.
- Sau đó `4000` kết thúc.
- `4100` vẫn còn sống.
- Không có ancestor subreaper nào gần `4100` hơn `3000`.

### Câu hỏi

1. PID của worker sau exec là gì?
2. PPID ngay sau exec, trước khi launcher thoát, là bao nhiêu?
3. Sau khi launcher kết thúc và việc nhận nuôi được thực hiện, PPID của worker là gì?
4. Worker có bắt buộc thành zombie ngay khi launcher thoát không?
5. Nếu sau này worker kết thúc, tiến trình nào theo dữ kiện có thể nhận trạng thái kết thúc với vai trò cha mới?

### Tự đối chiếu

1. `4100`. Exec không tạo một PID mới.
2. `4000`.
3. `3000`, ancestor subreaper còn sống gần nhất theo giả định.
4. Không. Worker còn sống; sự kiện đã cho là mất cha ban đầu và được nhận nuôi.
5. Supervisor `3000` theo quan hệ mới.

Không suy từ kết quả này rằng mọi hệ thống đều có một subreaper PID `3000`. Đây là dữ kiện riêng để người học áp dụng quy tắc nhận nuôi.

## 17. Bài tập: zombie tồn tại lâu

### Dữ kiện

Trong một ứng dụng giả định:

- Cha `6000` tạo con `6100`.
- Con `6100` hoàn tất công việc và kết thúc bình thường.
- Cha `6000` vẫn sống nhưng không thu nhận trạng thái kết thúc của con.
- Theo chính sách xử lý con của ca này, kernel giữ `6100` ở trạng thái zombie.
- Nhiều lần quan sát trong hai phút vẫn thấy `6100` với PPID `6000` và trạng thái `Z`.

### Câu hỏi

1. `6100` có còn chạy vòng tính toán hoặc xử lý yêu cầu mới không?
2. “Gửi tín hiệu kết thúc mạnh hơn cho `6100`” có xử lý đúng nguyên nhân đã cho không?
3. Thành phần nào cần điều tra đầu tiên?
4. Có nên kết thúc ngay `6000` mà không biết nó đang làm những công việc khác không?
5. Bằng chứng nào nên lưu?

### Tự đối chiếu

1. Không. Phần thực thi của con đã kết thúc.
2. Không. Vấn đề đã cho là trạng thái kết thúc chưa được thu nhận.
3. Cha `6000` và logic quản lý con/thu hồi của nó.
4. Không. Cần đánh giá ảnh hưởng và chọn cách khắc phục ứng dụng hoặc vòng đời quản lý phù hợp.
5. Thời điểm quan sát, PID/PPID, trạng thái, thời điểm bắt đầu của cha, số zombie và dữ kiện ứng dụng liên quan.

Một zombie thoáng qua và một tập zombie tích lũy lâu là hai mức bằng chứng khác nhau. Đừng coi một ảnh chụp duy nhất có chữ `Z` là đủ để quyết định restart toàn bộ hệ thống.

## 18. Những giới hạn khi đọc cây tiến trình

| Quan sát | Không nên suy ra ngay |
|---|---|
| Cùng PID trong hai log cách nhau lâu | Chắc chắn cùng một lần sống |
| Cùng tên chương trình | Cùng một tiến trình |
| Cùng PPID | Cùng UID, cùng quyền hoặc cùng service unit |
| PPID đã đổi | Tiến trình con nhất thiết đã restart |
| PID không xuất hiện trong một lần `ps` | Chương trình chắc chắn chưa từng chạy |
| Tiến trình ở `S` | Ứng dụng bị lỗi |
| Tiến trình ở `Z` | Còn đang dùng CPU chạy công việc |
| Tiến trình không có terminal | Chắc chắn là một daemon được cấu hình đúng |
| Cha đã thoát | Mọi hậu duệ đã dừng |
| PID `1` trong container | PID `1` của host |

Công cụ chỉ hiển thị dữ liệu mà procfs và chính sách môi trường cho phép thấy. Khi có khoảng trống, ghi rõ giới hạn thay vì điền quan hệ bằng suy đoán.

Tên chương trình hoặc đối số cũng không phải định danh bất biến. Đối chiếu PID, thời điểm, nguồn khởi chạy và trạng thái quan hệ khi cần điều tra chính xác.

Một ghi nhận hữu ích có thể là:

```text
Máy/ngữ cảnh PID:
Thời điểm quan sát:
PID và thời điểm bắt đầu:
PPID tại thời điểm đó:
Tên chương trình:
Trạng thái:
Tiến trình con trực tiếp:
Sự kiện đã biết: tạo, exec, kết thúc hoặc nhận nuôi
Điều còn chưa xác minh:
```

Hiểu vòng đời giúp bạn đọc bảng tiến trình như trạng thái của những lần thực thi đang thay đổi, thay vì một danh sách tên tĩnh. PID cho biết đối tượng trong ngữ cảnh; PPID cho biết quan hệ hiện tại; trạng thái, thời điểm và cơ chế quản lý giải thích điều gì đang xảy ra với đối tượng đó.
