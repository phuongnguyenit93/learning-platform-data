# Độ ưu tiên CPU với nice và renice

Một tác vụ nén dữ liệu chạy nền có thể cần nhường CPU cho công việc tương tác. Nhưng đặt nice cao không có nghĩa tác vụ chỉ được dùng một tỷ lệ CPU cố định, và đưa nice xuống thấp không làm một chương trình đang chờ mạng trở nên nhanh hơn. Trước khi thay độ ưu tiên, cần biết tác vụ có thật sự đang cạnh tranh CPU và đang được quản lý trong ngữ cảnh nào.

Bài thuộc chương Tiến trình của module OPERATING_SYSTEM_LINUX, dùng Ubuntu làm môi trường thực hành. Bạn sẽ học cách khởi chạy công việc với niceness đã điều chỉnh, đổi niceness của tiến trình đang tồn tại và kiểm tra kết quả bằng số đo phù hợp.

## 1. Mục tiêu và giới hạn bài học

Sau bài, bạn cần:

- Đọc đúng thang nice từ -20 đến 19 và phân biệt “tăng số nice” với “tăng độ ưu tiên”.
- Phân biệt điều chỉnh tương đối khi dùng GNU nice với cách chọn giá trị đích của util-linux renice.
- Hiểu giới hạn quyền khi hạ số NI, kể cả trường hợp muốn trở về 0.
- Đọc NI cùng scheduling class, PID/thời điểm bắt đầu và mức CPU gần đây.
- Giải thích tác động của nhiều CPU, affinity, cgroup, autogroup và thread.
- Thực hành trên các tiến trình tự tạo có thời hạn, không đổi ưu tiên dịch vụ hệ thống.

Baseline là một máy ảo Ubuntu riêng, terminal **Bash**, tài khoản thường và các công cụ GNU coreutils/procps/util-linux. Không cần sudo cho lab chính. Phần so sánh có tạo tải ngắn trên một CPU logic; chỉ làm trên máy lab có tài nguyên phù hợp.

Các lệnh là hướng dẫn thực hành, không phải báo cáo đã được chạy trên máy bạn. Khi bản công cụ hoặc chính sách khác ví dụ, đọc manual cục bộ và ghi nhận giá trị thật thay vì ép môi trường khớp một ảnh mẫu.

## 2. Nice là ưu tiên tương đối, không phải mức CPU được bảo đảm

### 2.1. Thang số và chiều ưu tiên

| Giá trị NI | Ý nghĩa tương đối trong ngữ cảnh lịch CPU phù hợp |
| ---: | --- |
| -20 | Mức nice thấp nhất, ưu tiên thuận lợi nhất trong thang này |
| -5 | Thuận lợi hơn NI 0 |
| 0 | Giá trị cơ sở thường gặp |
| 5 | Nhường hơn NI 0 |
| 10 | Nhường hơn NI 5 |
| 19 | Mức nice cao nhất, trọng số thấp nhất trong thang này |

**Số nhỏ hơn → ưu tiên CPU cao hơn. Số lớn hơn → ưu tiên CPU thấp hơn.**

Cách nói “tăng ưu tiên lên 10” dễ gây nhầm. Hãy nói rõ “đặt NI từ 0 thành 10, tức giảm ưu tiên CPU tương đối” hoặc “đặt NI từ 10 về 0, tức tăng ưu tiên tương đối”.

NI 19 không có nghĩa tiến trình bị đình chỉ. Một tiến trình CPU-bound ở NI 19 vẫn có thể dùng gần một CPU nếu không có đối thủ cần năng lực đó. Nó cũng không đồng nghĩa chính sách SCHED_IDLE.

### 2.2. Tác dụng rõ nhất khi có cạnh tranh

Nếu chỉ có một tác vụ có thể chạy trên một CPU đang rảnh, việc tăng NI có thể không làm phần trăm CPU của nó giảm đáng kể. Scheduler vẫn có công việc để thực hiện.

Khi nhiều tác vụ CPU-bound luôn sẵn sàng, cùng cạnh tranh trong cùng ngữ cảnh phân phối phù hợp, nice ảnh hưởng trọng số tương đối để phân chia CPU. Các bước nice không phải thang tuyến tính “thêm 1 bằng giảm 1%”.

Một mô hình khái quát khi chỉ xét hai tác vụ luôn runnable trong cùng nhóm cạnh tranh:

```text
phần CPU tương đối của A ≈ trọng_số_A / (trọng_số_A + trọng_số_B)
```

Ví dụ toán học: nếu trọng số tương đối được giả định là 3:1 thì tỷ lệ là khoảng 75%:25% trong mô hình ấy. Đây không phải tuyên bố một cặp NI cụ thể luôn cho đúng 75%:25% trên mọi máy.

Thiết kế lịch Linux và cách thực hiện đã thay đổi qua các thế hệ; tài liệu nhân mô tả nice theo trọng số và các nhân mới có quá trình chuyển từ CFS sang EEVDF. Không nên học một công thức time slice cũ rồi áp nguyên xi cho mọi Ubuntu. [Thiết kế nice của Linux](https://docs.kernel.org/scheduler/sched-nice-design.html), [EEVDF](https://docs.kernel.org/scheduler/sched-eevdf.html)

### 2.3. Nice không trực tiếp điều khiển những gì?

| Nhu cầu | Nice có tự giải quyết không? |
| --- | --- |
| Nhường CPU tương đối khi cùng cạnh tranh phù hợp | Có thể là công cụ phù hợp |
| Đặt trần CPU cứng, chẳng hạn tối đa một mức theo thời gian | Không; cần cơ chế hạn mức phù hợp |
| Giới hạn RAM | Không |
| Đặt ưu tiên truy cập đĩa theo cơ chế I/O | Không trực tiếp |
| Sửa lỗi chờ mạng hoặc chờ khóa | Không chỉ bằng thay NI |
| Cấp quyền đọc/ghi tệp | Không |
| Chuyển sang lịch real-time hoặc bảo đảm deadline | Không |

Nếu yêu cầu là giới hạn cả dịch vụ hoặc nhóm tiến trình, cần xem cơ chế quản lý tài nguyên như cgroup. Cgroup v2 phân biệt trọng số phân phối CPU với giới hạn băng thông CPU; không dùng nice thay cho cả hai. [Tài liệu cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html)

## 3. nice: khởi chạy lệnh với một điều chỉnh

Với GNU nice:

```bash
nice -n 10 command arg1 arg2
```

Giá trị sau `-n` là **mức cộng vào niceness được kế thừa**, không nhất thiết là NI đích. Không ghi điều chỉnh thì giá trị mặc định là +10. Nếu không có lệnh, nice in niceness hiện tại của chính nó, thông thường được kế thừa từ shell gọi. [nice(1)](https://man7.org/linux/man-pages/man1/nice.1.html)

Ví dụ có điều kiện rõ:

| NI của môi trường gọi | Lệnh | NI dự kiến nếu được phép và không chạm giới hạn |
| ---: | --- | ---: |
| 0 | `nice -n 5 command` | 5 |
| 5 | `nice -n 5 command` | 10 |
| 0 | `nice command` | 10 |
| 10 | `nice -n 0 command` | 10 |

Vì vậy, `nice -n 0` không phải lệnh đưa một tiến trình về NI 0. Nó không thay đổi niceness được kế thừa.

Các kết quả còn bị giới hạn bởi thang -20..19 và quyền được cấp. Chọn điều chỉnh nằm trong mục tiêu hợp lý, rồi đọc NI thật của tiến trình; không suy từ phép cộng vượt giới hạn hoặc từ việc chương trình đã khởi chạy.

### 3.1. Kiểm tra niceness của shell và lệnh con

```bash
nice
ps -p "$$" -o pid,cls,ni,pri,comm
```

Nếu shell có NI 0, các lệnh ngắn sau thường in 5 và 10:

```bash
nice -n 5 nice
nice -n 5 nice -n 5 nice
```

Mỗi nice ngoài điều chỉnh trước khi thực thi lệnh bên trong. Shell cha không bị đổi NI lâu dài bởi các lệnh con này.

Đây là ví dụ của GNU nice trên môi trường đã nêu. Nếu shell có builtin hoặc một triển khai khác, dùng `type -a nice` và manual để xác định mình đang gọi công cụ nào.

### 3.2. Điều chỉnh áp dụng cho lệnh nào trong pipeline?

```bash
nice -n 10 producer | consumer
```

Ở dạng này, nice điều chỉnh producer; consumer do shell tạo riêng không tự nhận cùng điều chỉnh chỉ vì nằm trong pipeline.

Nếu cần cho cả một nhóm công việc thừa kế cùng thiết lập khởi đầu, có thể khởi chạy một shell có chủ đích:

```bash
nice -n 10 bash -c 'producer | consumer'
```

Đây chỉ là cú pháp minh họa, producer/consumer là chỗ giữ chỗ. Các con mới của shell đó thường kế thừa NI. Cách tổ chức công việc phải được hiểu rõ; không bọc tùy ý một chuỗi lệnh chưa tin cậy chỉ để thay priority.

## 4. renice: thay niceness của đối tượng đang tồn tại

Trong util-linux trên Ubuntu, dạng dùng giá trị đích rõ ràng trong bài là:

```bash
renice 10 -p "$demo_pid"
```

Ở cú pháp này, 10 là **NI tuyệt đối mong muốn**, không phải cộng thêm 10. `demo_pid` phải là PID thật vừa được xác nhận.

Ví dụ, nếu NI hiện tại là 5 thì lệnh trên yêu cầu đưa thành 10. Chạy lại cùng yêu cầu không có nghĩa tăng tiếp thành 20.

### 4.1. Cẩn thận với -n và khác biệt triển khai

Bạn có thể gặp:

```bash
renice -n 10 -p "$demo_pid"
```

Không nên ghi nhớ rằng `-n` của mọi renice giống `-n` của GNU nice. Trong util-linux, hành vi của `-n` có thể phụ thuộc `POSIXLY_CORRECT`; những phiên bản có `--priority`/`--relative` cung cấp cách diễn đạt tường minh hơn.

Bài dùng dạng `renice 10 -p PID` của util-linux để diễn đạt NI đích. Trước khi đưa vào script đa nền tảng hoặc dùng tùy chọn dài, đọc `renice --help` và `man renice` trên máy đang vận hành. [renice(1)](https://man7.org/linux/man-pages/man1/renice.1.html)

### 4.2. Phạm vi -p, -g và -u

- `-p`: diễn giải các ID tiếp theo là PID.
- `-g`: là process group ID, không phải GID của nhóm tài khoản trên tệp.
- `-u`: chọn theo user/UID, có thể ảnh hưởng nhiều tiến trình.

Lab chỉ dùng PID riêng đã biết. Không dùng lựa chọn toàn user hoặc process group khi yêu cầu chỉ là điều chỉnh một tác vụ.

Một lệnh áp dụng nhiều đối tượng có thể thành công ở một số và thất bại ở số khác. Không coi một thông báo đơn hoặc một exit code là thay thế cho việc đọc lại NI của từng đối tượng cần thiết.

### 4.3. Đọc lại ngay sau thay đổi

```bash
ps -p "$demo_pid" -o pid,ppid,user,lstart,cls,ni,pri,pcpu,etime,comm
```

Cần xác nhận cả:

1. Đây vẫn là đúng lần đời PID, đúng người dùng và chương trình.
2. NI hiện tại đúng mục tiêu.
3. Hiệu quả tài nguyên/độ trễ có thay đổi theo mục tiêu trong điều kiện đo phù hợp.

Đổi được số NI không tự chứng minh ứng dụng nhanh hơn hoặc máy đã hết chậm.

## 5. Quyền thay niceness: đi một chiều có thể không tự quay lại được

Người dùng thường thường có thể tăng số nice của tiến trình thuộc phạm vi mình được phép quản lý, tức giảm ưu tiên tương đối. Muốn giảm số nice để tăng ưu tiên có thể cần `CAP_SYS_NICE` hoặc giới hạn tài nguyên `RLIMIT_NICE` phù hợp được quản trị viên cấp.

Bởi vậy, từ NI 10 về NI 0 vẫn là một yêu cầu **tăng ưu tiên**, không được miễn kiểm tra chỉ vì 0 là giá trị cơ sở. Owner của tiến trình không mặc nhiên được làm mọi thay đổi trong cả hai chiều. [getpriority(2)](https://man7.org/linux/man-pages/man2/getpriority.2.html)

| Thay đổi yêu cầu | Chiều ưu tiên CPU | Tài khoản thường, chính sách thông dụng |
| --- | --- | --- |
| 0 → 10 | Giảm ưu tiên | Thường được phép với đối tượng của mình |
| 10 → 15 | Giảm ưu tiên thêm | Thường được phép |
| 15 → 5 | Tăng ưu tiên | Có thể bị từ chối |
| 10 → 0 | Tăng ưu tiên | Có thể bị từ chối |
| 0 → -5 | Tăng ưu tiên | Cần quyền/limit phù hợp |
| Thay tiến trình thuộc người khác | Còn phụ thuộc chủ thể | Không tự được cấp chỉ vì biết PID |

Nếu máy được cấu hình delegation hoặc RLIMIT_NICE khác mặc định, một phép giảm NI có thể thành công với user thường. Đó không nhất thiết là lỗi bảo mật; phải xem quyền thực tế.

### 5.1. Kế hoạch hoàn tác cần ghi giá trị cũ

Trước một thay đổi thật, lưu NI ban đầu và đối tượng áp dụng. Nếu cần khôi phục mà user không có quyền theo chiều ấy, phải có chủ thể quản trị phù hợp hoặc kế hoạch kết thúc/khởi tạo lại tác vụ.

Không mặc định giá trị ban đầu là 0. Không thêm sudo một cách tự động vào mọi lần lỗi mà chưa xác nhận PID, phạm vi và chính sách.

Lab giảm ưu tiên của các tiến trình tự tạo rồi cho chúng kết thúc, nên không cần nâng quyền để khôi phục một dịch vụ thật.

### 5.2. Đọc lỗi cùng trạng thái sau lệnh

- “Permission denied” hoặc “Operation not permitted” cần xem quyền, target user và chiều đổi NI.
- “No such process” có thể vì tiến trình đã kết thúc hoặc PID không đúng ngữ cảnh.
- Công cụ hoặc cách gọi khác triển khai có thể diễn giải tham số khác dự kiến.

Một chương trình được khởi chạy sau lời cảnh báo không tự chứng minh điều chỉnh priority đã áp dụng. Trong mọi trường hợp, đọc NI của đúng tiến trình cuối.

## 6. NI, PRI và scheduling class là các cột khác nhau

Dùng:

```bash
ps -p "$demo_pid" -o pid,cls,rtprio,pri,ni,pcpu,stat,comm
```

- NI là niceness cần quản lý trong bài.
- PRI/PR là cách công cụ biểu diễn priority theo định dạng của nó; không đồng nhất máy móc với NI.
- CLS cho biết scheduling class quan sát được.
- RTPRIO dành cho ngữ cảnh priority real-time, không phải một tên khác của NI.

Nice áp dụng trong ngữ cảnh lịch thông thường thích hợp; nó không biến tiến trình thành SCHED_FIFO hoặc SCHED_RR. NI -20 cũng không phải real-time priority 20.

SCHED_IDLE là một chính sách riêng; không gọi một tiến trình NI 19 là SCHED_IDLE. Với SCHED_IDLE, nice không có tác dụng theo cùng cách như SCHED_OTHER. Những thay đổi policy real-time nằm ngoài lab này.

Khi một tiến trình không thuộc lớp mà bạn đang giả định, dừng suy luận từ NI và đối chiếu policy trước. Không đổi policy sang real-time để cố “sửa hiệu suất”.

## 7. Kế thừa, thread và vòng đời dịch vụ

### 7.1. Con mới kế thừa, con cũ không tự đổi theo parent

Trong trường hợp thông thường, nice được kế thừa qua fork và giữ qua exec. Vì vậy, khởi chạy một chương trình bằng nice có thể làm các worker nó tạo sau đó kế thừa mức ấy.

Nhưng renice một parent **không tự đi đệ quy đổi mọi con đã tồn tại**. Parent đang ngủ có thể không phải worker đang dùng CPU. Đọc cây tiến trình và NI của worker trước khi kết luận thay đổi đã bao phủ công việc.

Những chính sách đặc biệt về khởi tạo/reset scheduling có thể cần xét riêng; bài dùng các tiến trình thông thường không cấu hình đặc biệt.

### 7.2. Trên Linux, niceness có thể khác giữa các thread

Linux/NPTL triển khai nice như thuộc tính theo thread. Một lệnh renice nhắm PID chính không nên được hiểu mặc định là đã cập nhật mọi thread của ứng dụng.

Quan sát:

```bash
ps -L -p "$demo_pid" -o pid,lwp,cls,ni,pri,pcpu,comm
```

Nếu ứng dụng nhiều thread, cần xác định TID/LWP và cơ chế quản lý phù hợp thay vì suy từ một dòng duy nhất. Lab dùng Bash đơn luồng để không trộn hai vấn đề. [getpriority(2): kế thừa và thread](https://man7.org/linux/man-pages/man2/getpriority.2.html)

### 7.3. Renice thủ công không phải cấu hình bền vững của dịch vụ

Khi dịch vụ restart, PID mới không kế thừa trạng thái chỉ vì nó thay vai trò của PID cũ. Nó nhận ngữ cảnh từ launcher và cơ chế quản lý dịch vụ.

Nếu yêu cầu áp dụng lâu dài cho một dịch vụ, thiết kế trong cấu hình khởi chạy/tài nguyên được quản lý, kiểm tra sau restart và đánh giá cả nhóm worker. Bài chỉ minh họa tác động tạm thời lên PID cụ thể.

## 8. Nhiều CPU, autogroup và cgroup làm thay đổi cách so sánh

### 8.1. Hai tiến trình có thể không cạnh tranh cùng năng lực

Trên máy nhiều CPU, hai vòng lặp đơn luồng có thể mỗi vòng dùng một CPU riêng và cùng gần 100%, dù NI khác nhau. Nếu chưa có thiếu hụt CPU trong phạm vi của chúng, số nice khác không buộc phần trăm sử dụng phải khác.

Affinity quy định CPU nào được phép chạy. Lab dùng taskset để đặt **hai tiến trình lab mới** lên cùng một CPU được phép; không đổi affinity của shell hay dịch vụ có sẵn. [taskset(1)](https://man7.org/linux/man-pages/man1/taskset.1.html)

### 8.2. Autogroup và group scheduling

Trên hệ thống có autogroup, các tác vụ ở những session/terminal khác nhau có thể thuộc các nhóm lập lịch khác nhau. Nice của một task được xét trong ngữ cảnh nhóm phù hợp, không nên giả định hai tác vụ ở hai terminal chắc chắn cạnh tranh như hai task cùng nhóm.

Có thể quan sát khi giao diện có sẵn:

```bash
cat /proc/"$demo_pid"/autogroup
cat /proc/"$demo_pid"/cgroup
```

Hai lớp này không phải process group/PGID của job control và cũng không phải nhóm tài khoản/GID. Trong lab, khởi chạy từ cùng Bash giúp giữ nhiều điều kiện chung; vẫn đọc ngữ cảnh nếu kết quả khác kỳ vọng. [sched(7): autogroup và group scheduling](https://man7.org/linux/man-pages/man7/sched.7.html)

Không tắt autogroup hoặc sửa cgroup chỉ để làm một phép minh họa khớp tỷ lệ mong muốn.

### 8.3. Trọng số không vượt qua mọi giới hạn

Một tác vụ NI thấp trong cgroup bị quota vẫn có thể bị giới hạn bởi quota. Thay NI không tự cho nó vượt ra ngoài affinity, giới hạn nhóm hoặc năng lực máy ảo.

Tương tự, tăng ưu tiên cho một tác vụ đang chờ I/O, mạng hoặc khóa không biến thời gian chờ ấy thành công việc CPU. Đầu tiên cần xác định tài nguyên đang là nút thắt.

## 9. Lab thứ nhất: kiểm tra giá trị và chiều thay đổi

### 9.1. Chuẩn bị baseline

Thực hiện trong một terminal Bash trên máy ảo riêng:

```bash
id -u
type -a nice
command -v renice
command -v ps
nice
ps -p "$$" -o pid,cls,ni,pri,comm
```

Baseline số của lab là tài khoản thường, shell thuộc lớp lịch thông thường và NI 0. Nếu shell đã có NI khác 0, không áp nguyên bảng số 0/5/15: các lệnh nice sẽ điều chỉnh từ giá trị được kế thừa. Ghi nhận khác biệt hoặc dùng một môi trường lab đã chuẩn bị đúng baseline; không tự nâng ưu tiên shell hoặc dịch vụ để “sửa” điều kiện.

Không cần sudo. Tác vụ kiểm tra là một sleep tự kết thúc sau 300 giây. Giữ nguyên terminal để các biến và trạng thái job còn đúng.

### 9.2. Tạo tác vụ với điều chỉnh +5

```bash
demo_parent_pid=$$

nice -n 5 sleep 300 &
demo_sleep_pid=$!

printf 'parent=%s demo_sleep=%s\n' "$demo_parent_pid" "$demo_sleep_pid"
ps -p "$demo_sleep_pid" -o pid,ppid,user,lstart,cls,ni,pri,stat,comm,args
jobs -l
```

Với baseline, mong đợi:

- PID là của sleep 300 do shell vừa tạo.
- User là tài khoản hiện tại, PPID là shell ban đầu.
- NI bằng 5.
- Sleep thường ở trạng thái S và gần như không dùng CPU.

`$!` được ghi ngay sau lệnh nền. Không thay nó bằng PID ví dụ hoặc một số lấy từ tác vụ khác.

Sleep không CPU-bound nên thay NI chưa tạo ra một khác biệt hiệu suất có ích để đo. Ở lab này, điều cần xác minh là giá trị, chủ thể và quyền thay đổi.

### 9.3. Đặt NI đích thành 15 bằng renice

Chỉ tiếp tục nếu PID vẫn là đúng sleep của lab và NI thực tế phù hợp với điều kiện đã nêu:

```bash
renice 15 -p "$demo_sleep_pid"
printf 'renice_to_15_exit=%s\n' "$?"
ps -p "$demo_sleep_pid" -o pid,ppid,lstart,cls,ni,pri,stat,comm
```

Mong đợi NI thành 15. Đây là từ 5 đến 15, không phải 5 + 15.

Chạy lại yêu cầu cùng giá trị:

```bash
renice 15 -p "$demo_sleep_pid"
ps -p "$demo_sleep_pid" -o pid,ni,comm
```

Mong đợi vẫn là 15. Nhờ đó bạn có bằng chứng phân biệt giá trị đích của cách gọi renice trong bài với điều chỉnh cộng của nice.

### 9.4. Thử quay lại 5 bằng tài khoản thường

```bash
renice 5 -p "$demo_sleep_pid"
printf 'renice_back_to_5_exit=%s\n' "$?"
ps -p "$demo_sleep_pid" -o pid,ppid,lstart,ni,comm
```

Với quyền thông thường không cho tăng ưu tiên, mong đợi lệnh thất bại và NI vẫn 15. Việc đây là tiến trình của bạn không tự cấp quyền giảm số NI.

Nếu lệnh thành công, ghi lại kết quả: có thể máy đã cấp limit/capability phù hợp hoặc có chính sách khác baseline. Không gọi kết quả đó là sai chỉ vì khác dự kiến phổ biến.

Không thêm sudo để ép phần thử này thành công. Mục tiêu là hiểu kiểm tra quyền và đọc trạng thái thật, không phải đạt bằng được một con số.

### 9.5. Kết thúc đúng tác vụ đã tạo

Trước khi dừng:

```bash
jobs -l
ps -p "$demo_sleep_pid" -o pid,ppid,lstart,comm,args
```

Nếu đó vẫn là sleep 300 của lab, cùng PPID/thời điểm bắt đầu đã ghi, có thể thu dọn:

```bash
kill -TERM -- "$demo_sleep_pid"
wait "$demo_sleep_pid"
printf 'demo_sleep_wait_exit=%s\n' "$?"
```

Nếu sleep đã tự kết thúc, không gửi tín hiệu vào một PID đã được tái sử dụng. Mã wait khác 0 sau kết thúc bởi tín hiệu có thể là bình thường. Bài không yêu cầu thay NI của shell hoặc một tiến trình có sẵn nào khác.

## 10. Lab thứ hai: nice khi thật sự cạnh tranh CPU

### 10.1. Thiết kế phép so sánh

Hai tác vụ Bash đơn luồng sẽ:

- Được tạo từ cùng terminal của cùng user.
- Chạy theo lớp lịch thông thường.
- Được giới hạn chạy trên cùng một CPU logic đang được phép.
- Lặp tính toán trong khoảng 45 giây rồi tự thoát.
- Ban đầu có NI 0 và NI 10 theo baseline.
- Sau khoảng quan sát đầu, A được đặt sang NI 19 để B trở thành bên có NI nhỏ hơn.

Không tạo thêm bản sao hoặc kéo dài vô hạn. Taskset chỉ áp dụng cho hai tác vụ lab mới; shell và các dịch vụ khác giữ phạm vi CPU của chúng.

Chuẩn bị công cụ:

```bash
command -v taskset
command -v awk
command -v top
taskset -pc "$$"
```

Không mặc định CPU số 0 được phép trong mọi VM/container. Danh sách affinity có thể bắt đầu ở số khác.

### 10.2. Chọn một CPU từ danh sách được phép

Lệnh dưới lấy số đầu tiên từ Cpus_allowed_list của shell hiện tại:

```bash
demo_cpu=$(awk '/^Cpus_allowed_list:/ {split($2, demo_cpu_parts, /[-,]/); print demo_cpu_parts[1]; exit}' /proc/$$/status)
printf 'selected_cpu=%s\n' "$demo_cpu"
```

Ví dụ, nếu danh sách là 2-5, số được chọn là 2. Đây là đọc metadata, chưa thay affinity của shell.

Chỉ tiếp tục khi giá trị là một số CPU đã được liệt kê trong phạm vi được phép. Nếu trống hoặc không hợp lệ, dừng phần tạo tải và xác định môi trường; không đoán CPU khác.

### 10.3. Chạy cả khối đo sau khi đã đọc phần giải thích

Khối này tự kết thúc sau thời hạn của các tác vụ. Điều kiện là baseline NI 0 và công cụ khởi chạy thành công. Nếu có lỗi khởi chạy, dừng phần đo, không dùng một PID chưa được xác nhận cho renice.

```bash
taskset -c "$demo_cpu" nice -n 0 bash -c 'demo_end=$((SECONDS + 45)); while (( SECONDS < demo_end )); do :; done' &
demo_cpu_a=$!

taskset -c "$demo_cpu" nice -n 10 bash -c 'demo_end=$((SECONDS + 45)); while (( SECONDS < demo_end )); do :; done' &
demo_cpu_b=$!

printf 'cpu_A=%s cpu_B=%s cpu=%s\n' "$demo_cpu_a" "$demo_cpu_b" "$demo_cpu"

ps -p "$demo_cpu_a,$demo_cpu_b" -o pid,ppid,user,lstart,cls,ni,pri,stat,comm
taskset -pc "$demo_cpu_a"
taskset -pc "$demo_cpu_b"

top -b -d 1 -n 5 -p "$demo_cpu_a,$demo_cpu_b"

ps -p "$demo_cpu_a" -o pid,ppid,lstart,ni,comm,args
renice 19 -p "$demo_cpu_a"
ps -p "$demo_cpu_a,$demo_cpu_b" -o pid,ppid,cls,ni,pri,stat,comm

top -b -d 1 -n 5 -p "$demo_cpu_a,$demo_cpu_b"

wait "$demo_cpu_a"
printf 'cpu_A_wait_exit=%s\n' "$?"
wait "$demo_cpu_b"
printf 'cpu_B_wait_exit=%s\n' "$?"
```

Giữ lại lỗi nếu có. Phần ps trước renice giúp đối chiếu A vẫn là lần đời Bash lab đã tạo; nếu bạn chạy từng dòng chậm đến mức tác vụ đã kết thúc, không tiếp tục dùng PID cũ. Khối được thiết kế để các lần đo và thay đổi diễn ra trong thời hạn 45 giây.

`SECONDS` là biến thời gian của Bash, chỉ được đọc để đặt hạn kết thúc. Những vòng lặp không mở tệp, không gọi mạng và không sinh chuỗi worker vô hạn.

### 10.4. Kết quả cần tìm, không ép một tỷ lệ cố định

Ở khoảng đầu:

- NI của A dự kiến 0, của B dự kiến 10.
- Affinity của cả hai cùng một CPU đã chọn.
- Khi cả hai luôn runnable và các điều kiện nhóm phù hợp, A thường nhận phần CPU lớn hơn B.

Sau renice:

- A dự kiến NI 19, B vẫn NI 10.
- B nay có NI nhỏ hơn, nên thường nhận phần CPU lớn hơn A trong các mẫu ổn định tiếp theo.
- Sự đảo chiều là điều cần quan sát, không phải một tỷ lệ phần trăm chính xác bắt buộc.

Không đòi tổng hai dòng đúng 100.0 hoặc mẫu đầu ngay sau thay đổi đã phản ánh hoàn toàn trạng thái mới. Các task khác, overhead đo, quota, chuẩn hóa của top và khoảng lấy mẫu đều ảnh hưởng số.

Nếu baseline NI khác 0, B có thể không phải 10 hoặc đã chạm giới hạn 19. Đừng dùng bảng dự kiến để thay cho cột NI thực tế; nếu hai bên cuối cùng cùng NI, bạn đã không còn đúng phép so sánh chênh ưu tiên ban đầu.

### 10.5. Vì sao không chỉ nhìn ps %CPU sau renice?

Ps thường trình bày tỷ lệ CPU tích lũy trên thời gian tồn tại. Sau khi A chuyển sang NI 19, %CPU trung bình của nó vẫn chứa giai đoạn trước đó được ưu tiên hơn B.

Các khung top sau khung đầu cho góc nhìn gần với khoảng vừa đo hơn. Khi viết kết luận, ghi rõ bạn đang dùng CPU theo khoảng hay CPU trung bình tuổi đời. Không gọi renice thất bại chỉ vì một số trung bình chưa đảo chiều tức thì.

### 10.6. Nếu kết quả không thể hiện khác biệt rõ

Kiểm tra theo thứ tự:

1. Hai tác vụ còn tồn tại trong khoảng đo không?
2. Cột NI thực tế trước/sau có đúng điều kiện thử không?
3. Cả hai có cùng CPU trong affinity không?
4. Có đúng là hai tác vụ CPU-bound, cùng lớp lịch, đang luôn sẵn sàng không?
5. Có khác cgroup/autogroup, quota hoặc tải khác làm thay bối cảnh không?
6. Công cụ đang tính %CPU theo chuẩn hóa và khoảng đo nào?

Nếu các PID còn sống, có thể đọc ngữ cảnh nhóm trong thời hạn lab:

```bash
cat /proc/"$demo_cpu_a"/cgroup
cat /proc/"$demo_cpu_b"/cgroup
cat /proc/"$demo_cpu_a"/autogroup
cat /proc/"$demo_cpu_b"/autogroup
```

Giao diện autogroup có thể không có trong mọi cấu hình. Thiếu tệp đó không tự chứng minh nice không tồn tại. Không thay kernel tunable hoặc chuyển các tác vụ giữa cgroup chỉ để tạo kết quả mong muốn.

Hai tác vụ sẽ tự thoát; wait thu hồi trạng thái của con trong shell ban đầu. Nếu biến mất trước một phép đọc, ghi nhận thời điểm và không dùng PID đó để thao tác tiếp.

## 11. Bốn phép phân biệt quan trọng khi áp dụng thật

### 11.1. Khởi chạy với nice khác renice một launcher đang chờ

Nếu job tạo nhiều worker, nice ở thời điểm khởi chạy có thể làm các worker mới kế thừa. Renice launcher sau khi worker đã có không tự đổi worker.

Cần xem:

```bash
pstree -ap "$demo_pid"
ps --ppid "$demo_pid" -o pid,ppid,cls,ni,pcpu,comm
```

`--ppid` chỉ chọn con trực tiếp. Với cây nhiều cấp, xác định worker cần quản lý thay vì mặc định một lệnh trên parent bao phủ hết cây.

### 11.2. User group khác process group và scheduler task group

Cả ba có chữ “group” nhưng không đồng nghĩa:

| Khái niệm | Ví dụ nhận diện | Liên quan |
| --- | --- | --- |
| Nhóm tài khoản | GID, lệnh id | Quyền truy cập và danh tính |
| Process group | PGID trong ps | Job control và các thao tác theo nhóm tiến trình |
| Scheduler/cgroup/autogroup | Đường cgroup hoặc autogroup | Phân phối tài nguyên theo lớp nhóm |

Tùy chọn `renice -g` nhận PGID, không nhận GID của nhóm tài khoản. Muốn điều chỉnh toàn bộ dịch vụ theo cgroup cũng không nên suy rằng một PGID lúc đầu chứa mọi worker hiện tại/tương lai.

### 11.3. Giá trị NI có thể đúng nhưng mục tiêu hiệu suất vẫn chưa đạt

Tác vụ nền đã chuyển NI 15, nhưng ứng dụng tương tác vẫn chậm có thể vì:

- Cả hai không thiếu CPU trong cùng phạm vi cạnh tranh.
- Ứng dụng chờ I/O, mạng, bộ nhớ hoặc khóa.
- Cgroup đang có giới hạn hoặc trọng số khác.
- Worker thực hiện công việc chưa được điều chỉnh.
- Chỉ một thread thay đổi, các thread khác vẫn khác NI.
- Tác vụ đã restart với cấu hình cũ.

Đừng tăng dần đặc quyền hoặc giảm NI cực thấp để bù cho một nguyên nhân chưa đo được.

### 11.4. Giảm ưu tiên cũng có thể có chi phí

Một job hoàn thành chậm hơn có thể giữ tài nguyên hoặc khóa mà tác vụ khác cần. Nếu tác vụ “nền” thực ra là một phần phụ thuộc của giao dịch đang chờ, hạ ưu tiên quá mức có thể làm độ trễ chung xấu đi.

Vì vậy, đo mục tiêu người dùng hoặc công việc thực tế, không chỉ vui vì một dòng CPU đã giảm. Thay đổi hẹp, giữ giá trị cũ, xác định cách hoàn tác và quan sát đủ lâu trong tải đại diện.

## 12. Sáu tình huống phân tích

Các ca sau độc lập, là dữ kiện giả lập.

### Ca A — NI 19 vẫn dùng gần một CPU

Một tiến trình đơn luồng có NI 19 và liên tục runnable. Trên CPU được phép của nó không có tác vụ khác cần năng lực đáng kể. Top cho gần 100% theo đơn vị một CPU logic.

Giải thích phù hợp: nice là ưu tiên tương đối, không phải trần sử dụng. Kết quả không đủ để kết luận lệnh nice thất bại. Nếu yêu cầu là giới hạn mức sử dụng cứng, cần cơ chế hạn mức thích hợp.

### Ca B — NI khác nhau nhưng chạy trên hai CPU riêng

A có NI 0, B có NI 10. Affinity và scheduler cho chúng chạy trên hai CPU đang rảnh; mỗi bên gần 100%.

Chưa có cạnh tranh chung đủ để dự đoán B phải giảm phần trăm. Muốn kiểm tra tác động tương đối trong lab, phải làm rõ phạm vi CPU và các điều kiện nhóm, không chỉ thay NI.

### Ca C — Từ 15 về 0 bị từ chối

Một user đã đưa tác vụ của mình từ NI 0 lên 15. Lệnh đưa về 0 bị lỗi trong môi trường không có capability hoặc RLIMIT_NICE cho phép nâng ưu tiên.

Đây là kết quả phù hợp với quyền một chiều. Số 0 không được miễn kiểm tra. Kế hoạch khôi phục cần một chủ thể có quyền phù hợp hoặc vòng đời tác vụ đã thiết kế.

### Ca D — Parent đổi, worker không đổi

Parent có NI 15 sau renice, nhưng worker được tạo trước đó vẫn NI 0 và tiếp tục dùng CPU. Parent thường ở S.

Không có mâu thuẫn: renice parent không tự truy cập mọi con. Cần điều chỉnh đúng worker hoặc thiết kế thiết lập lúc khởi chạy/quản lý dịch vụ theo phạm vi đã xác định.

### Ca E — Restart mất điều chỉnh thủ công

Một dịch vụ đã được renice sang 10 trên PID cũ. Sau restart, PID mới có NI 0 theo launcher.

Kết quả phù hợp với vòng đời tiến trình. Nếu yêu cầu bền vững, đưa vào cấu hình khởi chạy hoặc chính sách tài nguyên được quản lý; không tìm lại PID cũ để tiếp tục renice.

### Ca F — Một ứng dụng, nhiều NI

Ps -L cho thread chính NI 10 còn một số worker thread NI 0. Người thao tác trước đó chỉ nhắm PID chính.

Dữ kiện phù hợp với niceness theo thread trên Linux. Một dòng ps của PID chính không chứng minh mọi thread đã cùng NI. Cần xác định phạm vi thread và phương án quản lý được ứng dụng/hệ thống hỗ trợ.

## 13. Bảng chẩn đoán

| Triệu chứng | Điều cần xác minh |
| --- | --- |
| Nice -n 10 không cho NI đúng 10 | NI được kế thừa, ý nghĩa điều chỉnh tương đối, giới hạn thang và lời cảnh báo |
| Renice không ra số dự kiến | Triển khai, cách dùng -n/POSIXLY_CORRECT, cú pháp giá trị đích và NI đọc lại |
| Không giảm được số NI dù là owner | Chiều tăng ưu tiên, CAP_SYS_NICE/RLIMIT_NICE và chính sách |
| Không đổi được tiến trình người khác | Chủ thể và phạm vi quyền, không chỉ giá trị priority |
| No such process | Lifetime, PID/namespace, thời điểm bắt đầu và việc đã restart chưa |
| NI đổi nhưng CPU không giảm | Có cạnh tranh CPU không, nhiều CPU/affinity, quota và task group |
| NI parent đổi nhưng job vẫn mạnh | Worker con hoặc thread khác mới là bên dùng CPU |
| %CPU ps chưa đổi sau renice | Trung bình tuổi đời còn mang lịch sử; xem mẫu theo khoảng |
| NI đúng nhưng ứng dụng vẫn chậm | Nút thắt không phải CPU hoặc có phụ thuộc/khóa |
| Sau restart NI trở lại | Cấu hình launcher khác thay đổi tạm thời trên PID |
| Một số đối tượng đổi, số khác không | Lựa chọn nhiều PID/user/group và lỗi riêng từng đối tượng |

Một bộ quan sát trước/sau nhỏ:

```bash
date -Is
ps -p "$demo_pid" -o pid,ppid,user,lstart,cls,rtprio,ni,pri,stat,pcpu,etime,comm
ps -L -p "$demo_pid" -o pid,lwp,cls,ni,pcpu,comm
taskset -pc "$demo_pid"
```

Chỉ dùng demo_pid đã được xác nhận. Thêm thông tin cgroup/autogroup và nhiều mẫu CPU nếu chúng liên quan giả thuyết; không cần thu toàn bộ dữ liệu hệ thống cho một câu hỏi nhỏ.

## 14. Quy trình thay đổi có thể kiểm tra lại

Trước một tác vụ thật:

1. **Nêu mục tiêu.** Nhường CPU cho công việc nào, giảm độ trễ gì, có chấp nhận tác vụ nền xong chậm hơn không?
2. **Đo baseline.** Đúng PID/lstart, class, NI, worker/thread và mức cạnh tranh CPU.
3. **Chọn phạm vi.** Một PID, một job mới hay toàn bộ dịch vụ được quản lý?
4. **Ghi NI cũ và quyền khôi phục.** Đừng mặc định user có thể tự giảm số NI về sau.
5. **Thay một mức có chủ đích.** Tránh thay đồng thời affinity, quota và NI nếu mục tiêu là biết yếu tố nào gây tác dụng.
6. **Đọc lại metadata và đo hành vi.** Số NI đúng là kiểm tra kỹ thuật; đáp ứng tốt hơn mới là kiểm tra mục tiêu vận hành.
7. **Khôi phục hoặc quản lý lâu dài.** Dùng cấu hình vòng đời phù hợp nếu thay đổi cần sống qua restart.

Không cần chuyển tác vụ sang root để có nice thấp hơn. Đặc quyền chạy và độ ưu tiên CPU là hai quyết định khác nhau; chỉ cấp đúng quyền mà nhiệm vụ yêu cầu.

Mẫu ghi nhận:

```text
Máy, thời điểm và môi trường:
PID/PPID, user, lstart:
Scheduling class:
NI trước -> NI sau:
Phạm vi: một thread/PID, worker hay nhóm được quản lý:
CPU được phép, cgroup/autogroup liên quan:
Cách đo: khoảng cập nhật, CPU gần đây hay trung bình tuổi đời:
Mục tiêu công việc:
Kết quả quan sát:
Giá trị cũ và cách khôi phục:
Điều chưa được chứng minh:
```

## 15. Bài tập tự kiểm tra

Hãy trả lời trước phần gợi ý. Mỗi bài độc lập.

### Bài 1 — Cộng hay đặt đích?

Shell có NI 4. Bạn chạy GNU `nice -n 5 command`, không gặp giới hạn hay lỗi quyền.

NI dự kiến của command là bao nhiêu? Nếu dùng dạng util-linux `renice 5 -p PID` cho một tiến trình NI 9 thì giá trị yêu cầu là bao nhiêu, và chiều thay đổi có cần thêm quyền không?

### Bài 2 — Về 0 không phải mặc định được phép

Tác vụ của bạn có NI 12. Bạn muốn đưa về 0 nhưng bị từ chối.

Vì sao việc bạn là owner và 0 là mức cơ sở chưa đủ? Trước khi thực hiện thay đổi thật cần chuẩn bị gì cho hoàn tác?

### Bài 3 — Không có cạnh tranh

Một tác vụ NI 19 chạy gần 100% trên CPU rảnh. Có đủ căn cứ nói nice hỏng không? Nếu yêu cầu là trần CPU, lớp cơ chế nào phù hợp hơn?

### Bài 4 — Tỷ lệ trọng số giả định

Trong một mô hình lý tưởng chỉ có hai task luôn runnable, cùng nhóm và cùng một CPU, trọng số được cho là A:B = 4:1.

Tính phần CPU tương đối theo mô hình. Có được suy rằng một cặp số NI bất kỳ luôn tương ứng đúng tỷ lệ này không?

### Bài 5 — Hai terminal

Hai tác vụ luôn runnable được mở từ hai terminal khác nhau. NI khác nhưng CPU chia gần đều. Hệ thống có autogroup và group scheduling.

Nêu một lý do cần kiểm tra trước khi kết luận renice không có tác dụng. Có nên tự tắt autogroup để làm phép thử khớp kỳ vọng không?

### Bài 6 — Worker và thread

Bạn renice PID chính của ứng dụng rồi thấy CPU tổng ứng dụng gần như cũ. Pstree có nhiều worker, ps -L cũng có nhiều thread.

Nêu hai phạm vi có thể chưa được cập nhật và cách quan sát chúng.

### Bài 7 — CPU giảm nhưng người dùng không đỡ chậm

Sau khi hạ ưu tiên một tác vụ nền, CPU của nó giảm; thời gian phản hồi ứng dụng quan trọng lại xấu hơn. Tác vụ nền có thể đang giữ một khóa mà ứng dụng cần.

Vì sao chỉ nhìn phần trăm CPU giảm chưa đủ để đánh giá thành công?

### Bài 8 — Cùng PID số sau một thời gian

Bạn lưu một PID và NI cũ rồi nhiều giờ sau muốn renice lại. Ps vẫn có số PID ấy nhưng lstart khác.

Phải hiểu điều gì? Có nên dùng trực tiếp giá trị cũ cho tiến trình hiện tại không?

## 16. Gợi ý đối chiếu

**Bài 1.** Nice cộng +5 vào 4 nên dự kiến 9. Dạng renice trong bài yêu cầu giá trị đích 5, không cộng thêm 5. Từ 9 về 5 là tăng ưu tiên nên có thể cần quyền/limit phù hợp.

**Bài 2.** Giảm số NI là tăng ưu tiên; ownership không tự vượt kiểm tra quyền ấy. Cần ghi giá trị trước, xác định chủ thể có quyền khôi phục hoặc vòng đời tác vụ phù hợp, không chỉ tin rằng “về 0 thì được”.

**Bài 3.** Chưa đủ căn cứ. Khi CPU rảnh, task vẫn được dùng năng lực dù trọng số thấp. Nếu cần trần sử dụng, xem cơ chế hạn mức CPU của môi trường quản lý tài nguyên, thay vì dùng nice như phần trăm cố định.

**Bài 4.** A = 4/(4+1) = 80%, B = 20% trong mô hình đã cho. Không được gán tỷ lệ ấy cho một cặp NI không có dữ kiện trọng số và bối cảnh; thực tế còn có task khác, nhóm, quota và khoảng đo.

**Bài 5.** Hai session có thể thuộc các autogroup khác nhau, nên NI task được xét trong bối cảnh phân phối theo nhóm. Đọc ngữ cảnh và thiết kế phép so sánh cùng điều kiện. Không tự thay tunable của hệ thống chỉ để chứng minh một dự đoán từ lab đơn giản.

**Bài 6.** Các worker con đã tồn tại không tự theo renice parent; các thread khác cũng có thể mang NI riêng trên Linux. Dùng pstree/ps theo PPID để xác định worker, và ps -L với LWP/NI để xem thread. Sau đó chọn cơ chế quản lý đúng phạm vi.

**Bài 7.** Mục tiêu là công việc/độ trễ, không chỉ tỷ lệ CPU. Hạ ưu tiên một thành phần phụ thuộc có thể kéo dài thời gian giữ khóa hoặc hoàn thành công việc mà ứng dụng đang chờ. Cần đo đúng chuỗi phụ thuộc và kết quả người dùng quan sát.

**Bài 8.** Lstart khác chỉ ra một lần đời khác dù số PID được dùng lại. Phải nhận diện lại đối tượng và yêu cầu quản trị; không áp giá trị cũ cho một tiến trình khác chỉ vì số trùng.

## 17. Tiêu chí hoàn thành

Bạn đạt mục tiêu khi có bằng chứng cho các điểm sau:

- Đọc đúng chiều ưu tiên của thang -20..19.
- Dự đoán được nice điều chỉnh từ NI kế thừa và renice theo cú pháp giá trị đích đã chọn.
- Xác minh NI trước/sau trên đúng PID/lstart, không chỉ tin thông báo.
- Giải thích được vì sao hạ số NI có thể bị từ chối kể cả khi trở về 0.
- Nếu làm phần CPU, ghi affinity, class, NI và nhiều mẫu trước/sau trong cùng điều kiện cạnh tranh.
- Nêu được giới hạn của nice đối với quota, I/O, thread/worker và restart.
- Kết thúc các tác vụ lab hoặc ghi nhận chúng đã tự thoát, không thao tác theo tên rộng lên công việc khác.

Tra cứu bằng `man nice`, `man renice`, `man 2 getpriority`, `man sched` và `man taskset` theo phiên bản trên máy. Mỗi thay đổi nên bắt đầu từ mục tiêu vận hành và phạm vi cạnh tranh CPU đã xác định, rồi mới chọn số NI.
