# Tín hiệu, kill, pkill và kết thúc tiến trình có kiểm soát

Tên lệnh `kill` dễ khiến người mới hiểu rằng mọi lần gọi đều “giết” tiến trình ngay. Thực tế, công cụ gửi một tín hiệu. Tín hiệu có thể yêu cầu kết thúc, dừng tạm thời, tiếp tục hoặc thông báo một sự kiện; kết quả còn phụ thuộc loại tín hiệu và cách chương trình xử lý.

Kết thúc có kiểm soát gồm nhiều bước: xác định đúng đối tượng, dùng cơ chế dừng phù hợp, cho ứng dụng thời gian xử lý, kiểm tra kết quả và chỉ nâng mức tác động khi có căn cứ. Một lệnh gửi tín hiệu thành công chưa chứng minh dữ liệu đã được ghi xong hoặc cả dịch vụ đã dừng.

Bài học dùng Ubuntu và Bash. Các PID, tên dịch vụ và tài khoản trong ví dụ vận hành là dữ liệu giả định. Phần thực hành chỉ tác động đến tiến trình ngắn do chính bạn tạo, không yêu cầu gửi tín hiệu vào dịch vụ hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích tín hiệu, hành vi mặc định, handler và tín hiệu đang chờ.
- Phân biệt `TERM`, `INT`, `KILL`, `STOP`, `CONT` và một số tín hiệu thông dụng.
- Dùng `kill` cho một PID đã xác minh và hiểu phạm vi PID khác với process group.
- Dùng `pgrep` để xem trước bộ lọc của `pkill` mà không coi đó là bảo đảm bất biến.
- Thực hiện quy trình dừng có thời hạn và kiểm chứng kết quả.
- Phân biệt tiến trình cũ còn sống, zombie, trạng thái chờ và một lần restart.
- Chọn service manager khi mục tiêu là dừng một dịch vụ được quản lý.

## 1. Tín hiệu là một sự kiện điều khiển

**Signal**, tín hiệu, là cơ chế hệ thống dùng để thông báo hoặc yêu cầu một hành vi đối với tiến trình hay luồng. Tín hiệu có thể đến từ nhân, terminal, một tiến trình khác hoặc chính ứng dụng.

Với một tín hiệu thông thường, chương trình có thể:

| Cách xử lý | Ý nghĩa |
|---|---|
| Dùng hành vi mặc định | Nhân thực hiện tác dụng được quy định cho tín hiệu |
| Bắt bằng handler | Chạy logic xử lý mà chương trình đã cài đặt |
| Bỏ qua | Không thực hiện hành vi mặc định khi tín hiệu được xử lý theo cách đó |
| Chặn tạm thời | Tín hiệu có thể ở trạng thái pending cho đến khi điều kiện nhận thay đổi |

Chặn không đồng nghĩa bỏ qua. Một tín hiệu đang pending chưa chắc handler đã chạy. Các quy tắc xử lý và mặt nạ tín hiệu được mô tả trong [signal(7)](https://man7.org/linux/man-pages/man7/signal.7.html).

Luồng suy luận cần giữ:

```text
Chọn đích
   |
   v
Yêu cầu gửi tín hiệu được chấp nhận
   |
   v
Tín hiệu được xử lý theo trạng thái và chính sách của chương trình
   |
   v
Ứng dụng có thể thực hiện dọn dẹp, dừng hoặc hành vi khác
   |
   v
Người vận hành kiểm chứng kết quả thực tế
```

Một số bước có thể diễn ra nhanh, nhưng không vì vậy trở thành cùng một sự kiện. Tiến trình có thể đã bắt đầu dừng mà chưa kết thúc.

## 2. Những tín hiệu cần biết

| Tên | Mục đích hoặc hành vi thường gặp | Điểm cần xác nhận |
|---|---|---|
| `SIGTERM`, `TERM` | Yêu cầu kết thúc; mặc định là kết thúc | Ứng dụng có thể bắt, chặn hoặc bỏ qua |
| `SIGINT`, `INT` | Yêu cầu ngắt, thường liên quan Ctrl+C | Ứng dụng có thể có cách xử lý riêng |
| `SIGKILL`, `KILL` | Buộc kết thúc theo cơ chế của nhân | Không có cơ hội chạy handler dọn dẹp của ứng dụng |
| `SIGSTOP`, `STOP` | Dừng thực thi tạm thời | Không phải kết thúc hoặc giải phóng toàn bộ tài nguyên |
| `SIGCONT`, `CONT` | Cho tiến trình bị dừng tiếp tục | Không chứng minh công việc sẽ hoàn tất |
| `SIGHUP`, `HUP` | Mặc định có thể kết thúc; một số daemon dùng để nạp lại | Chỉ coi là reload khi tài liệu ứng dụng quy định |
| `SIGUSR1`, `SIGUSR2` | Cho ứng dụng định nghĩa hành vi riêng | Không có một ý nghĩa reload hoặc shutdown chung cho mọi chương trình |
| `SIGCHLD`, `CHLD` | Liên quan thay đổi trạng thái của tiến trình con | Không phải lệnh buộc cha tự thu hồi mọi con theo ý người gửi |

Bảng giúp chọn câu hỏi, không thay tài liệu của chương trình. Một tín hiệu có thể kết thúc một chương trình nhưng được chương trình khác dùng cho hành vi tùy chỉnh.

Ưu tiên tên tín hiệu trong hướng dẫn và script để ý định rõ ràng. Số của một số tín hiệu phụ thuộc kiến trúc; có thể xem ánh xạ tại máy:

```bash
kill -l
```

### TERM tạo cơ hội dừng có kiểm soát

Một ứng dụng được thiết kế tốt có thể bắt TERM để ngừng nhận yêu cầu mới, hoàn tất phần việc cho phép, ghi trạng thái và thoát. Nhưng không phải cứ gửi TERM là chắc chắn tất cả các bước đó đã được triển khai hoặc đã thành công.

Nếu chương trình dùng hành vi mặc định và không có handler phù hợp, TERM cũng có thể làm nó kết thúc mà không chạy một quy trình dọn dẹp do ứng dụng tự viết.

### KILL và STOP không thể bị bắt hoặc bỏ qua

SIGKILL và SIGSTOP không thể được chương trình bắt, chặn hay bỏ qua như những tín hiệu thông thường. Tuy vậy, “không thể bắt” không đồng nghĩa giao diện quan sát chắc chắn mất PID ngay lập tức trong mọi trạng thái của nhân.

SIGKILL không chạy đoạn dọn dẹp trong ứng dụng. Nhân vẫn xử lý tài nguyên theo cơ chế kết thúc, nhưng logic như ghi file trạng thái cuối, xóa file tạm hoặc trao trả một khóa ở hệ thống bên ngoài có thể không được thực hiện.

### Dừng tạm thời khác dừng dịch vụ

STOP giữ tiến trình ở trạng thái bị dừng; nó vẫn có thể giữ bộ nhớ, file descriptor và tài nguyên. CONT cho tiếp tục chạy.

Trong terminal, Ctrl+Z thường liên quan SIGTSTP đối với foreground job, còn Ctrl+C thường gửi SIGINT tới foreground process group. Đó không phải cùng tín hiệu với STOP/KILL và cũng không mặc định chỉ nhắm một PID mà bạn đang nhìn.

## 3. Hiểu công cụ `kill` đang dùng

Bash thường có builtin `kill`; hệ thống cũng có thể có một chương trình ngoài cùng tên. Cú pháp mở rộng và những lựa chọn nâng cao không nhất thiết giống nhau.

Quan sát:

```bash
type -a kill
help kill
```

Trong Bash, `help kill` mô tả builtin. Đọc manual của chương trình ngoài khi bạn định dùng những tùy chọn riêng của nó.

Dạng cơ bản với một PID dương đã xác minh:

```bash
kill -TERM -- "$target_pid"
```

`target_pid` phải là giá trị của đối tượng bạn đang quản lý. Không chép một PID cố định từ ví dụ rồi gửi trên máy thật.

Nếu bỏ lựa chọn tín hiệu, hành vi thông thường là gửi TERM. Ghi rõ `-TERM` giúp người đọc nhận ra mục đích. Công cụ `kill` có vai trò gửi tín hiệu và thường có bản triển khai builtin bên cạnh chương trình ngoài. [kill(1)](https://man7.org/linux/man-pages/man1/kill.1.html)

### Một PID khác process group

Ở giao diện gửi tín hiệu của Linux, các loại giá trị đích mang phạm vi khác nhau:

| Giá trị đích | Phạm vi cơ bản |
|---|---|
| PID dương | Tiến trình có PID đó |
| `0` | Process group của bên gửi |
| Giá trị âm nhỏ hơn `-1` | Process group có ID tương ứng với trị tuyệt đối |
| `-1` | Phạm vi rất rộng gồm những tiến trình mà bên gửi được phép tác động, với các quy tắc ngoại lệ |

Những phạm vi này được mô tả trong [kill(2)](https://man7.org/linux/man-pages/man2/kill.2.html).

Không dùng `0` hoặc PID âm như giá trị thay thế khi chưa biết PID đích. Nó có thể đổi một phép gửi đơn thành tác động lên nhiều tiến trình.

Process group cũng không phải toàn bộ cây cha con. Gửi tín hiệu cho cha không tự có nghĩa mọi con và cháu nhận cùng tín hiệu; gửi cho một group không có nghĩa đã chọn đúng mọi thành phần của một service unit.

### Quyền gửi tín hiệu

Không phải cứ biết PID là được phép gửi. Linux xét danh tính người gửi, người nhận và những đặc quyền liên quan; SIGCONT còn có quy tắc phiên riêng.

Khi gặp `Operation not permitted`, xác nhận đúng tiến trình và đúng danh tính vận hành. Không tăng quyền ngay để biến một đích chọn sai thành đích gửi được.

Khi gặp `No such process`, đối tượng có thể đã kết thúc hoặc không nằm trong góc nhìn PID hiện tại. Không lấy PID cũ rồi gán cho một chương trình mới chỉ vì tên gần giống.

## 4. Kiểm tra tồn tại bằng `kill -0` có giới hạn

Ví dụ quan sát với PID đã xác định:

```bash
kill -0 -- "$target_pid"
```

Tín hiệu số `0` không gửi một tín hiệu điều khiển thật; nó thực hiện kiểm tra tồn tại và quyền theo cơ chế gửi.

Không suy rộng kết quả:

- Thành công không chứng minh ứng dụng khỏe hoặc có thể phục vụ yêu cầu.
- Đối tượng có thể đang ở trạng thái zombie.
- Thất bại do quyền khác với thất bại do không có đối tượng.
- Kết quả chỉ phản ánh thời điểm kiểm tra, không giữ PID đó cho thao tác sau.

Vì vậy, dùng thêm thông tin:

```bash
ps -p "$target_pid" -o pid,ppid,user,stat,lstart,etime,comm
```

Đối chiếu thời điểm bắt đầu, chủ sở hữu và chương trình với đối tượng cần quản lý. Nếu đó là dịch vụ, đối chiếu unit/cgroup và chính sách restart.

## 5. `pgrep` để tìm, `pkill` để gửi theo bộ lọc

`pgrep` liệt kê đối tượng khớp tiêu chí; `pkill` gửi tín hiệu cho đối tượng khớp. Mẫu tìm kiếm là biểu thức chính quy, không phải một bộ chọn literal mặc định.

Ví dụ chỉ đọc cho ứng dụng giả định:

```bash
pgrep -a -u catalog -x 'catalog-worker'
```

Ý nghĩa:

| Lựa chọn | Tác dụng |
|---|---|
| `-a` của pgrep | In PID cùng dòng lệnh |
| `-u catalog` | Lọc effective user |
| `-x` | Yêu cầu khớp toàn bộ trường được so |
| Mẫu | Biểu thức được so với tên, trừ khi chọn trường khác |

Sau khi kiểm kê xác nhận mọi đối tượng khớp đều phải nhận TERM, dạng gửi tương ứng là:

```bash
pkill -TERM -u catalog -x 'catalog-worker'
```

Đây là ví dụ vận hành có thay đổi trạng thái. Không chạy nó chỉ để xem những PID nào sẽ khớp; dùng `pgrep` cho bước đọc.

Những tiêu chí khác nhau như user và tên thường kết hợp bằng điều kiện AND; một danh sách nhiều giá trị trong cùng một lựa chọn có thể biểu diễn OR. Các quy tắc được mô tả trong [pgrep/pkill](https://man7.org/linux/man-pages/man1/pkill.1.html).

### Khớp tên khác khớp toàn dòng lệnh

Mặc định, việc khớp thường dựa vào tên tiến trình ngắn. Tên này trên Linux có giới hạn độ dài; hai chương trình có tên dài giống phần đầu có thể khó phân biệt bằng trường đó.

Với `-f`, mẫu được so với toàn dòng lệnh. Phạm vi rộng hơn cũng dễ khớp wrapper, lệnh cha hoặc đối số không mong muốn. Ví dụ một từ “catalog” trong đường dẫn cấu hình chưa chắc nhận diện đúng chương trình Catalog.

`-x` vẫn áp dụng cho một mẫu regex. Nó không làm mọi ký tự có ý nghĩa regex thành ký tự thường. Với tên có dấu chấm hoặc ký tự đặc biệt, phải viết mẫu đúng ý định và xem đầu ra thật.

### PPID chỉ chọn con trực tiếp

Ví dụ quan sát:

```bash
pgrep -a -P "$parent_pid"
```

Bộ lọc PPID không tự đi đệ quy qua toàn bộ cháu, chắt. Nếu tiến trình đã được nhận nuôi hoặc đổi cha, kết quả có thể khác cây bạn ghi trước đó.

### Xem trước không cố định tập đối tượng

Giữa `pgrep` và `pkill`:

- Một tiến trình cũ có thể kết thúc.
- Tiến trình mới có thể xuất hiện.
- Đối tượng mới có thể khớp cùng mẫu.
- Supervisor có thể đã restart chương trình.

Do đó, hai lệnh dùng cùng bộ lọc không tạo một giao dịch nguyên tử. Khi cần quản lý chính xác một lần chạy hoặc cả dịch vụ, dùng cơ chế quản lý có định danh và vòng đời phù hợp, thay vì tăng độ rộng regex.

`pkill` báo thành công không có nghĩa tất cả đối tượng đã kết thúc; nó báo kết quả tìm/gửi theo quy tắc công cụ. Với các trường hợp cần chắc chắn, luôn có bước quan sát sau gửi.

## 6. Quy trình kết thúc có kiểm soát

### Bước 1: xác định phạm vi và chủ thể quản lý

Ghi rõ:

```text
Mục tiêu là dừng một lần chạy, một job hay toàn bộ dịch vụ?
Ai khởi chạy và có tự restart không?
Danh tính, PID, thời điểm bắt đầu và unit/cgroup liên quan là gì?
Có đang xử lý yêu cầu, ghi dữ liệu hoặc giữ tài nguyên cần bàn giao không?
```

Nếu ứng dụng có giao diện shutdown riêng hoặc được một service manager quản lý, cơ chế đó có thể phù hợp hơn gửi trực tiếp vào PID.

### Bước 2: yêu cầu dừng theo cách ứng dụng hỗ trợ

Ưu tiên đường dừng được tài liệu ứng dụng quy định. Nếu dùng tín hiệu, TERM thường là điểm bắt đầu phù hợp cho yêu cầu kết thúc.

Không thay TERM bằng HUP chỉ vì nghe rằng “HUP là reload”. Dùng sai tín hiệu có thể kết thúc một chương trình mà bạn định nạp lại.

### Bước 3: cho thời gian và theo dõi tiến độ

Thời hạn phải phù hợp công việc: một worker có thể cần hoàn tất mục đang xử lý, một cơ sở dữ liệu có cơ chế checkpoint riêng, một job có thể cần hủy tác vụ ở hệ thống ngoài.

Quan sát:

- Log đã bắt đầu shutdown chưa?
- Còn nhận công việc mới không?
- Những tài nguyên hoặc worker nào còn hoạt động?
- Đối tượng còn cùng thời điểm bắt đầu hay đã là một lần chạy mới?

Không dùng một khoảng chờ cố định rất ngắn cho mọi loại dịch vụ rồi luôn ép KILL. Thời gian dừng là một phần của thiết kế vận hành.

### Bước 4: nếu còn sống, xác định nguyên nhân trước khi nâng mức

Những khả năng khác nhau:

| Quan sát | Câu hỏi tiếp theo |
|---|---|
| Đang hoàn tất shutdown | Có còn trong thời hạn và có tiến độ không? |
| TERM bị bỏ qua hoặc bị chặn | Có đúng tín hiệu và cấu hình handler không? |
| Trạng thái `T` | Tiến trình đang bị dừng nên việc shutdown cần được xem xét thế nào? |
| Trạng thái `D` | Đang chờ I/O hoặc điều kiện nhân nào? |
| Trạng thái `Z` | Cha nào cần thu hồi trạng thái kết thúc? |
| PID khác xuất hiện cùng tên | Có supervisor hoặc tác nhân khởi chạy lại không? |

Khi đối tượng còn thực thi, đã quá thời hạn hợp lý và quyết định vận hành cho phép buộc kết thúc, mới dùng KILL trên đối tượng vừa được xác minh lại:

```bash
kill -KILL -- "$target_pid"
```

Không gửi KILL vào một PID lấy từ log cũ sau nhiều phút mà không kiểm tra. PID có thể đã được tái sử dụng.

### Bước 5: kiểm chứng trạng thái và hậu quả

Kiểm tra không chỉ một dòng PID đã mất:

- Lần chạy cũ đã kết thúc và được thu hồi chưa?
- Còn worker hoặc tiến trình con thuộc phạm vi phải dừng không?
- Supervisor có khởi chạy bản mới không?
- Cổng, file descriptor hoặc tài nguyên ngoài cần thu hồi đã được xử lý chưa?
- Dữ liệu có cần phục hồi hoặc kiểm tra tính nhất quán sau lần buộc dừng không?

Nếu tiến trình là con của shell bạn đang quản lý, dùng `wait` để lấy kết quả. Với dịch vụ, xem trạng thái và kết quả từ manager cùng kiểm tra chức năng cần thiết.

## 7. PID tái sử dụng và gửi theo định danh ổn định hơn

Một chuỗi giản lược:

```text
Quan sát PID 4312 của worker cũ
        |
        | worker kết thúc và PID được thu hồi
        v
Một tiến trình mới được cấp PID 4312
        |
        | gửi theo số cũ mà không đối chiếu
        v
Tín hiệu có thể nhắm đối tượng khác
```

`ps` ngay trước thao tác giúp giảm nhầm lẫn, nhưng không loại hoàn toàn khoảng đua giữa kiểm tra và gửi.

Linux có giao diện pidfd để tham chiếu một đối tượng tiến trình qua file descriptor. Những công cụ hỗ trợ có thể dùng cơ chế này để giảm vấn đề tái sử dụng PID. [pidfd_send_signal(2)](https://man7.org/linux/man-pages/man2/pidfd_send_signal.2.html)

Một số bản chương trình `kill` ngoài có tính năng hẹn tín hiệu tiếp theo dựa trên pidfd. Không giả định Bash builtin có cùng lựa chọn. Kiểm tra đúng công cụ đã cài trước khi đưa cú pháp nâng cao vào script tự động.

Đối với dịch vụ đã có manager, quản lý theo unit hoặc cơ chế của nền tảng thường rõ phạm vi hơn một script giữ số PID trong thời gian dài.

## 8. Dừng dịch vụ thông qua systemd

Một dịch vụ có thể gồm tiến trình chính, worker và chương trình hỗ trợ. Nếu chỉ kết thúc PID chính, bạn có thể để lại thành phần khác hoặc khiến manager khởi chạy một lần mới.

Với dịch vụ giả định `catalog-worker.service`, trước hết đọc thông tin:

```bash
systemctl status catalog-worker.service --no-pager
systemctl show catalog-worker.service \
  -p MainPID -p ControlGroup -p KillMode -p KillSignal \
  -p TimeoutStopUSec -p SendSIGKILL -p Restart
```

Tên unit trong ví dụ không phải yêu cầu thao tác trên máy thật. Với một unit thực tế, cần biết vai trò và ảnh hưởng của việc dừng trước khi thực hiện.

Những thông tin cần hiểu:

| Thông tin | Câu hỏi vận hành |
|---|---|
| `MainPID` | Tiến trình chính nào thuộc lần chạy hiện tại? |
| `ControlGroup` | Những tiến trình nào được quản lý cùng vòng đời? |
| `KillMode` | Phạm vi các tiến trình nhận tín hiệu lúc dừng là gì? |
| `KillSignal` | Tín hiệu dừng ban đầu được cấu hình là gì? |
| `TimeoutStopUSec` | Manager đang thể hiện thời hạn dừng như thế nào? |
| `SendSIGKILL` | Có cho phép gửi tín hiệu kết thúc cuối nếu quy trình dừng không hoàn tất không? |
| `Restart` | Các kiểu kết thúc nào có thể làm manager tạo lần chạy mới? |

Với systemd, `KillMode=control-group` là mặc định; các chế độ khác thay đổi phạm vi. Quy trình thông thường dùng TERM trước, rồi tín hiệu kết thúc cuối khi điều kiện cấu hình yêu cầu. `KillSignal`, `FinalKillSignal` và `SendSIGKILL` có thể thay đổi hành vi này. [systemd.kill](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html)

Vì vậy, không suy từ một cấu hình phổ biến thành bảo đảm cho mọi unit. Đọc cấu hình thực tế và tài liệu ứng dụng.

Khi mục tiêu là dừng toàn bộ dịch vụ đã được xác định và thao tác quản trị đã được phép, dùng đường dừng của manager, chẳng hạn:

```bash
sudo systemctl stop catalog-worker.service
```

Sau đó quan sát unit, log và các thành phần liên quan thay vì gửi tiếp tín hiệu vào một PID ghi từ trước.

`TimeoutStopSec=` là tên cấu hình trong unit; `TimeoutStopUSec` là tên thuộc tính có thể thấy qua `systemctl show`. Thời hạn dừng không nên được chọn chỉ để lệnh kết thúc nhanh: nó cần phù hợp phần việc ứng dụng phải hoàn tất. Cách thực hiện `ExecStop=` và các cơ chế thông báo của ứng dụng cũng ảnh hưởng quá trình dừng. [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

### Restart không có nghĩa “không thể dừng”

Phân biệt hai tình huống:

- Gửi tín hiệu trực tiếp vào tiến trình có thể khiến manager ghi nhận một kiểu kết thúc phù hợp với chính sách restart.
- Yêu cầu dừng chủ động bằng `systemctl stop` không làm chính sách `Restart=` tự khởi chạy lại dịch vụ chỉ vì lần dừng đó.

Một socket, timer, tác vụ quản trị hoặc hệ thống điều phối khác vẫn có thể yêu cầu khởi động về sau. Nếu mục tiêu là ngăn cả những lần kích hoạt tiếp theo trong một đợt bảo trì, cần xác định cơ chế kích hoạt và phạm vi bảo trì riêng; không giải quyết bằng cách liên tục diệt những PID mới.

## 9. Vì sao gửi KILL mà vẫn thấy một dòng tiến trình?

Đọc trường `STAT` trước khi kết luận tín hiệu “không hoạt động”.

### Trạng thái chờ trong nhân

Một tiến trình hiển thị `D` đang ở dạng chờ không ngắt thông thường, thường liên quan I/O. Một số lượt chờ trong nhân chưa thể hoàn tất việc kết thúc ngay khi có yêu cầu.

Ví dụ, worker đang chờ một hệ thống lưu trữ không phản hồi. Việc gửi cùng tín hiệu KILL nhiều lần không sửa đường truyền lưu trữ, thiết bị hoặc điều kiện mà nhân đang chờ.

Hướng chẩn đoán:

1. Xác nhận cùng PID và cùng lần chạy.
2. Xem trạng thái chờ và thông tin sự cố I/O liên quan.
3. Xác định các tiến trình khác có gặp cùng tài nguyên không.
4. Xử lý nguyên nhân theo quy trình của thiết bị, filesystem hoặc dịch vụ lưu trữ.
5. Kiểm tra lại sau khi điều kiện chờ thay đổi.

Không suy rằng mọi tiến trình có chữ `D` đều chỉ có thể xử lý bằng reboot. Cần biết nó đang chờ gì và trạng thái có thay đổi theo thời gian không.

### Zombie đã kết thúc phần thực thi

Tiến trình `Z` đã kết thúc nhưng thông tin kết quả còn chờ phía cha thu hồi. Nó không phải một worker còn chạy mã ứng dụng để nhận thêm yêu cầu dọn dẹp.

Việc thu hồi trạng thái con được thực hiện bằng họ giao diện `wait`. Một zombie tồn tại kéo dài gợi ý cần xem trách nhiệm quản lý tiến trình con của cha hoặc supervisor. [wait(2)](https://man7.org/linux/man-pages/man2/wait.2.html)

Quan sát PID và PPID:

```bash
ps -p "$target_pid" -o pid,ppid,user,stat,lstart,comm
```

Không gửi KILL lặp vào zombie để mong nó tự thu hồi. Cũng không mặc định kết thúc cha là cách sửa phù hợp; cha có thể đang quản lý nhiều công việc quan trọng khác.

Bash `wait` chỉ quản lý những tiến trình con phù hợp của shell đó. Mở một terminal mới rồi `wait` một PID tùy ý không biến terminal thành cha của PID ấy.

### Một PID mới không phải tiến trình cũ “sống lại”

Giả sử:

```text
10:20:00  PID 5201, bắt đầu lúc 10:05, tên catalog-worker
10:20:05  PID 5201 kết thúc
10:20:06  PID 5288, bắt đầu lúc 10:20, tên catalog-worker
```

Đây là hai lần chạy khác nhau. Cần xem ai tạo PID 5288 và vì sao, thay vì khẳng định KILL không kết thúc PID 5201.

Tên giống nhau là một dấu hiệu tìm kiếm; nó không phải định danh bất biến cho một lần chạy.

## 10. Đọc dấu hiệu xử lý tín hiệu trong /proc

Khi cần chẩn đoán sâu hơn, Linux cung cấp những trường trong `/proc/PID/status`:

| Trường | Ý nghĩa khái quát |
|---|---|
| `SigPnd` | Tập tín hiệu đang chờ gắn với luồng được quan sát |
| `ShdPnd` | Tập tín hiệu đang chờ dùng chung ở mức tiến trình |
| `SigBlk` | Mặt nạ tín hiệu đang bị chặn |
| `SigIgn` | Tập tín hiệu bị bỏ qua |
| `SigCgt` | Tập tín hiệu có handler |

Đây là những mặt nạ bit, không phải danh sách số lần nhận tín hiệu. Đối với chương trình nhiều luồng, cách chặn tín hiệu có thể khác giữa các luồng. [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)

Ví dụ đọc với PID đã xác minh:

```bash
cat "/proc/$target_pid/status"
```

Không cần học thuộc toàn bộ giá trị hex để thực hiện quy trình dừng cơ bản. Những trường này có ích khi bạn cần đặt câu hỏi cụ thể: TERM có đang bị chặn, bị bỏ qua hoặc có handler không?

Ngay cả khi thấy một handler được cài, bạn vẫn chưa biết handler có chạy thành công hoặc hoàn tất ghi dữ liệu hay chưa. Cần đối chiếu log và trạng thái ứng dụng.

Nếu tệp không còn tồn tại lúc đọc, đối tượng có thể đã kết thúc giữa hai lần quan sát. Không đổi sang một PID khác chỉ để tiếp tục đọc “cho đủ kết quả”.

## 11. Thực hành: STOP, CONT, TERM trên tiến trình do mình tạo

Mục tiêu là quan sát ba hành vi khác nhau và thu kết quả của một tiến trình con. Bài này dùng Bash tương tác trên Ubuntu, cùng một terminal từ đầu đến cuối.

Không cần `sudo`. Không thay PID bằng tiến trình hệ thống hoặc một tiến trình lấy từ bài viết.

### Bước A: tạo và ghi nhận tiến trình con

Chạy:

```bash
sleep 120 &
demo_pid=$!
printf 'PID cua bai thuc hanh: %s\n' "$demo_pid"
jobs -l
ps -p "$demo_pid" -o pid,ppid,user,stat,lstart,comm
```

`$!` lấy PID của công việc nền vừa tạo. Trong bài này, đó là chương trình `sleep` trực tiếp, không phải một pipeline hoặc cả cây tiến trình.

Đối chiếu:

- PID trong biến có thuộc đúng job vừa tạo không?
- Lệnh có đúng `sleep` không?
- Chủ sở hữu và thời điểm bắt đầu có phù hợp không?
- PPID có liên quan đến Bash đang thực hành không?

Giữ terminal mở và thực hiện các bước tiếp theo ngay. `sleep` tự kết thúc sau thời hạn; nếu đã hết thời gian, không tiếp tục dùng PID cũ. Bắt đầu lại bằng một lần tạo mới.

Đây là bài thực hành thao tác tương tác trong một khoảng ngắn. Nó không phải mẫu tự động hóa bảo đảm loại hết đua do tái sử dụng PID.

### Bước B: dừng tạm thời và quan sát

Với đúng tiến trình con còn tồn tại:

```bash
kill -STOP -- "$demo_pid"
ps -p "$demo_pid" -o pid,ppid,user,stat,lstart,comm
jobs -l
```

Bạn cần nhận ra trạng thái bị dừng, thường có `T` trong `STAT`, hoặc thông báo job bị dừng của Bash.

Lần quan sát diễn ra quá sát thời điểm gửi có thể chưa thể hiện trạng thái mới; có thể đọc lại để theo dõi. Đừng gửi thêm những tín hiệu khác chỉ để ép đầu ra giống ảnh minh họa.

Lúc này:

- Tiến trình chưa hoàn tất theo nghĩa đã thoát.
- PID vẫn là đối tượng thực hành.
- Dừng tạm thời không chứng minh mọi tài nguyên đã được giải phóng.
- Chờ bằng cách để terminal yên không thay cho việc yêu cầu tiếp tục.

### Bước C: tiếp tục

```bash
kill -CONT -- "$demo_pid"
ps -p "$demo_pid" -o pid,ppid,user,stat,lstart,comm
```

Nếu `sleep` vẫn còn trong thời hạn chạy, trạng thái bị dừng sẽ được gỡ. Trạng thái quan sát có thể là ngủ hoặc một trạng thái nhất thời khác; không bắt buộc phải thấy `R` để chứng minh CONT có tác dụng.

Thời gian thực đã trôi trong lúc bị dừng có thể ảnh hưởng thời điểm `sleep` hoàn tất. Nếu nó đã kết thúc khi được tiếp tục, hãy ghi nhận kết quả và tạo lại khi cần quan sát thêm, không gửi theo PID cũ.

### Bước D: yêu cầu kết thúc và lấy kết quả

Sau khi xác nhận đúng con vừa tạo vẫn còn sống, gửi TERM:

```bash
kill -TERM -- "$demo_pid"

if wait -f "$demo_pid"; then
    demo_status=0
else
    demo_status=$?
fi

printf 'Trang thai wait: %s\n' "$demo_status"
```

`wait -f` ở đây là lựa chọn của Bash: khi job control đang bật, nó chờ kết thúc thay vì chỉ trả về vì một thay đổi trạng thái như bị dừng. Không giả định mọi shell đều có cùng lựa chọn.

Dùng `if` để ghi nhận trạng thái khác không như một kết quả cần giải thích. Với một chương trình kết thúc do tín hiệu, Bash trả một giá trị lớn hơn 128. Nếu TERM có số 15 tại môi trường đang dùng, giá trị thường gặp là 143; không coi số này là mã thành công chung của mọi ứng dụng hay mọi shell.

Một ứng dụng bắt TERM rồi tự thoát sạch có thể trả mã khác với `sleep` bị kết thúc theo hành vi mặc định. Kết quả của `wait` và việc gửi tín hiệu là hai lớp thông tin riêng. Xem quy tắc của builtin trong [Bash](https://man7.org/linux/man-pages/man1/bash.1.html).

Sau khi thu kết quả, xem job đã hoàn tất:

```bash
jobs -l
```

Không gửi tiếp tín hiệu vào số PID đó để kiểm chứng. Lần chạy đã xong; PID về sau có thể được dùng lại.

Có thể xóa biến thực hành sau khi đã ghi nhận kết quả:

```bash
unset demo_pid demo_status
```

### Nếu dừng giữa bài

Nếu bạn còn giữ đúng job thực hành và nó đang bị STOP, hãy xác minh lại bằng `jobs -l` và `ps`, gửi CONT rồi TERM, sau đó `wait -f` trong cùng Bash như trên.

Không rời bài khi biết mình vừa để một tiến trình ở trạng thái dừng. Nếu đã mất thông tin định danh, hãy tìm lại đúng đối tượng trước khi thao tác; không dùng `pkill` rộng theo tên `sleep` để “dọn hết”.

### Quan sát bộ lọc mà không gửi hàng loạt

Trong khi tiến trình thực hành còn tồn tại, bạn có thể dùng lệnh chỉ đọc:

```bash
pgrep -a -P "$$" -x 'sleep'
```

Trong cùng Bash tương tác này, `$$` biểu diễn PID của shell. Bộ lọc tìm các tiến trình tên `sleep` có cha trực tiếp là shell ấy. Nếu shell còn những job `sleep` khác, chúng cũng có thể xuất hiện.

Đối chiếu PID với `demo_pid`. Bài thực hành không yêu cầu chuyển bộ lọc đó thành `pkill`; mục tiêu là thấy một bộ lọc đúng cú pháp vẫn có thể chọn nhiều đối tượng hơn ý định.

## 12. Tình huống chọn đích: tên, user và toàn dòng lệnh

Dữ liệu sau hoàn toàn giả định và độc lập với máy của bạn. Tài khoản `catalog` và `backup` đã tồn tại trong tình huống; mọi PID trong bảng đang sống tại thời điểm khảo sát.

| PID | PPID | Effective user | Tên ngắn | Dòng lệnh đầy đủ |
|---:|---:|---|---|---|
| 6101 | 6000 | catalog | catalog-worker | `/opt/catalog/catalog-worker --queue image` |
| 6102 | 6000 | catalog | catalog-worker | `/opt/catalog/catalog-worker --queue report` |
| 6103 | 6000 | backup | catalog-worker | `/opt/catalog/catalog-worker --queue archive` |
| 6104 | 6000 | catalog | bash | `bash /opt/catalog/catalog-worker-wrapper.sh` |
| 6105 | 6104 | catalog | sleep | `sleep 60` |
| 6106 | 6000 | catalog | catxlog-worker | `/opt/tools/catxlog-worker` |

Đối với bài tập, coi dòng lệnh chính xác như bảng, không có đối tượng khác khớp và chưa có thay đổi giữa các lần đọc.

### Đề bài

1. Những PID nào khớp `pgrep -u catalog -x 'catalog-worker'`?
2. Những PID nào khớp `pgrep -u catalog -f 'catalog-worker'`?
3. Những PID nào khớp `pgrep -P 6104`? Lệnh này có tự tìm toàn bộ hậu duệ không?
4. Vì sao `pgrep -u catalog -x 'cat.log-worker'` có thể chọn một tên khác chuỗi `cat.log-worker` theo nghĩa văn bản thường?
5. Nếu yêu cầu chỉ dừng queue `image` của PID 6101, có nên gửi TERM theo toàn bộ bộ lọc của câu 1 không?
6. Nếu sau khi xem trước xuất hiện một worker mới dưới tài khoản `catalog`, kết quả `pkill` chạy sau có chắc bằng danh sách đã xem không?

### Tự đối chiếu

**Câu 1:** 6101 và 6102. Hai tiêu chí effective user và tên chính xác phải cùng thỏa. PID 6103 đúng tên nhưng khác user; PID 6104 có user đúng nhưng tên ngắn là `bash`.

**Câu 2:** 6101, 6102 và 6104. Với `-f`, đối số hoặc đường dẫn wrapper cũng có thể chứa chuỗi cần tìm. Chương trình cha không trở thành worker chỉ vì dòng lệnh có chữ `catalog-worker`.

**Câu 3:** 6105. Đây là con trực tiếp của 6104 theo dữ liệu. Một tiến trình cháu ở mức sâu hơn, nếu có, sẽ không tự được chọn chỉ nhờ `-P 6104`.

**Câu 4:** Dấu chấm là một ký tự đặc biệt của regex, có thể khớp một ký tự. Mẫu trên khớp cả `catalog-worker` và `catxlog-worker` trong dữ liệu khi kết hợp user phù hợp. `-x` yêu cầu khớp toàn trường nhưng vẫn giữ ý nghĩa regex. Muốn dấu chấm là dấu chấm literal phải biểu diễn nó đúng trong mẫu.

**Câu 5:** Không. Bộ lọc câu 1 bao gồm cả queue `report`. Cần chọn đúng phạm vi được yêu cầu và xác minh danh tính lần chạy. Nếu ứng dụng có giao diện dừng theo queue, dùng cơ chế ứng dụng có thể phù hợp hơn kết thúc chung cả tiến trình theo tên.

**Câu 6:** Không chắc. Trong tình huống thực, xem trước và gửi là hai thời điểm. Worker mới cũng có thể khớp bộ lọc lúc gửi, còn một worker cũ có thể đã kết thúc.

Điểm cần luyện là chuyển yêu cầu nghiệp vụ thành phạm vi kỹ thuật đủ chính xác. “Có chữ giống nhau trong dòng lệnh” không phải một điều kiện ủy quyền.

## 13. Tình huống dừng có thời hạn

Đây là một tình huống giả định riêng, không cộng dồn với bảng ở trên.

Một worker xử lý báo cáo có thông tin:

```text
Unit: report-worker.service
Main PID ban đầu: 7201
Thời điểm bắt đầu: 09:00:00
Thời điểm yêu cầu dừng: 09:10:00
Thời hạn dừng đã thống nhất cho tình huống: 45 giây
Cơ chế ứng dụng: nhận TERM, ngừng nhận việc mới,
                 hoàn tất mục đang chạy rồi thoát
Manager: quản lý cả worker trong cgroup của unit
```

Nhật ký quan sát:

| Thời điểm | Quan sát |
|---|---|
| 09:10:00 | Manager nhận yêu cầu dừng |
| 09:10:02 | Ứng dụng ghi log đã ngừng nhận việc mới |
| 09:10:20 | Cùng lần chạy đang hoàn tất mục cuối |
| 09:10:35 | PID 7201 kết thúc; manager ghi nhận quy trình dừng hoàn tất |
| 09:10:36 | Không còn worker của lần chạy trong phạm vi phải dừng |

### Đề bài

1. Ở 09:10:20 có đủ lý do gửi KILL chỉ vì PID còn hiện diện không?
2. Điều gì giúp phân biệt đang hoàn tất công việc với treo không có tiến độ?
3. Cần đối chiếu gì trước khi coi việc dừng đã hoàn tất?
4. Nếu ở 09:10:50 xuất hiện PID 7280 cùng tên, bắt đầu lúc 09:10:49, cần hỏi gì?
5. Nếu PID 7201 vẫn ở trạng thái `Z` sau 09:10:35, có nên gửi KILL cho nó không?
6. Con số 45 giây có phải khuyến nghị chung cho mọi Linux service không?

### Tự đối chiếu

**Câu 1:** Chưa. Tình huống vẫn trong thời hạn và có bằng chứng tiến độ. Cần tiếp tục quan sát theo quy trình đã thống nhất thay vì dùng sự tồn tại của PID làm điều kiện duy nhất để buộc dừng.

**Câu 2:** Log chuyển sang chế độ dừng, việc không nhận công việc mới và tiến độ hoàn tất mục cuối. Chỉ một dòng log “received TERM” chưa chứng minh mọi bước sau đã hoàn thành.

**Câu 3:** Đúng lần chạy đã thoát, manager ghi nhận kết quả, các worker trong phạm vi đã dừng và tài nguyên hoặc dữ liệu cần bàn giao đạt yêu cầu. Không suy rằng mất PID chính thì mọi tác vụ ngoài hệ thống cũng tự hủy.

**Câu 4:** PID mới do ai khởi tạo, chính sách hoặc sự kiện nào kích hoạt nó và phạm vi bảo trì có yêu cầu ngăn lần kích hoạt đó không? Không gửi vào 7201 vì đó là số lấy từ lần chạy cũ.

**Câu 5:** Không. Zombie đã kết thúc phần thực thi; cần xem việc thu hồi trạng thái con ở cha hoặc manager. Gửi thêm KILL không thay cho trách nhiệm ấy.

**Câu 6:** Không. Đó là dữ kiện của bài tập. Thời hạn thực tế cần căn cứ hành vi ứng dụng, yêu cầu dịch vụ và đặc điểm công việc.

Nếu đến hạn mà cùng lần chạy vẫn còn hoạt động, quyết định tiếp theo cần dựa vào phạm vi đã được phép, tiến độ, trạng thái và hậu quả mất phần việc đang làm. Trong một dịch vụ do manager quản lý, phải hiểu manager đang thực hiện giai đoạn nào trước khi can thiệp bằng tín hiệu riêng.

## 14. Những lỗi thường gặp và cách sửa cách suy luận

| Nhận định hoặc thao tác | Vấn đề | Cách tiếp cận phù hợp |
|---|---|---|
| Luôn bắt đầu bằng `kill -9` | Bỏ qua cơ hội dừng do ứng dụng hỗ trợ | Bắt đầu từ đường shutdown phù hợp và có thời hạn |
| TERM luôn ghi xong dữ liệu | Tín hiệu không tự triển khai logic ứng dụng | Đọc cơ chế shutdown và kiểm chứng kết quả |
| `kill` trả 0 nên dịch vụ đã dừng | Kết quả gửi khác kết quả vòng đời | Theo dõi tiến trình, manager và trạng thái ứng dụng |
| `kill -0` thành công nên ứng dụng khỏe | Chỉ là kiểm tra tồn tại/quyền | Dùng kiểm tra sức khỏe phù hợp với chức năng |
| Dùng `pkill -f` chỉ vì dễ khớp | Có thể chọn wrapper hoặc đối số không liên quan | Xem trước, thu hẹp và đối chiếu từng đối tượng |
| `-x` biến mẫu thành literal | Regex vẫn có ký tự đặc biệt | Viết mẫu đúng ý định và kiểm tra đầu ra |
| Gửi cho cha sẽ dừng mọi con | Quan hệ cha con không tự truyền tín hiệu như vậy | Quản lý đúng group, cgroup hoặc cơ chế của ứng dụng |
| `-P` tự đi toàn cây | Chỉ lọc theo cha trực tiếp | Xác định cấu trúc thực tế, tránh suy từ một cấp |
| PID giống nhau nghĩa cùng lần chạy | PID có thể được tái sử dụng | Đối chiếu định danh và thời điểm bắt đầu |
| Một tên xuất hiện lại nghĩa KILL thất bại | Có thể là một lần chạy mới | Xem supervisor, thời điểm và nguyên nhân khởi động |
| Gửi KILL lặp cho `D` hoặc `Z` | Không xử lý điều kiện chờ hoặc việc thu hồi | Phân loại trạng thái rồi tìm trách nhiệm xử lý |
| Lỗi quyền thì dùng sudo ngay | Có thể làm tăng tác động lên đích chọn sai | Xác minh phạm vi, danh tính và quyền cần thiết |

Một bản ghi thao tác ngắn giúp lần kiểm tra sau dựa trên dữ kiện:

```text
Phạm vi cần dừng:
Đối tượng / unit / tài khoản:
PID và thời điểm bắt đầu của lần chạy:
Cơ chế dừng được ứng dụng hỗ trợ:
Thời điểm yêu cầu:
Thời hạn và căn cứ:
Các dấu hiệu tiến độ:
Quyết định nâng mức, nếu có, và căn cứ:
Kết quả của lần chạy cùng các worker liên quan:
Việc kiểm tra dữ liệu / tài nguyên sau dừng:
```

Không cần biến mọi lần thử `sleep` thành một thủ tục dài. Mẫu này phục vụ những thao tác thật có nhiều thành phần hoặc có ảnh hưởng dữ liệu.

## 15. Tự kiểm tra kiến thức

Bạn đã nắm được bài khi có thể giải thích bằng lời của mình:

1. Vì sao tên `kill` không đồng nghĩa luôn kết thúc tiến trình?
2. TERM có thể bị chặn hoặc bị bỏ qua, còn KILL và STOP có giới hạn xử lý nào?
3. Tại sao STOP không thay cho shutdown?
4. Một kết quả `kill -0` thành công cho biết gì và chưa cho biết gì?
5. `pgrep` và `pkill` khác nhau ở tác động nào?
6. Vì sao xem trước bộ lọc vẫn không bảo đảm tập đích bất biến?
7. Tại sao một zombie không được giải quyết bằng KILL?
8. Khi nào nên thao tác theo service unit thay cho một PID riêng?
9. Cần bằng chứng nào để phân biệt cùng lần chạy còn sống với một lần restart?
10. Sau khi gửi tín hiệu, những điều gì phải được kiểm chứng trước khi kết luận công việc đã xong?

Kỹ năng cốt lõi là giữ rõ ba câu hỏi: **đang tác động đến ai, đang yêu cầu hành vi gì, và có bằng chứng nào về kết quả**. Khi ba câu hỏi này có câu trả lời cụ thể, việc dùng tín hiệu trở thành một thao tác quản trị có thể kiểm chứng.
