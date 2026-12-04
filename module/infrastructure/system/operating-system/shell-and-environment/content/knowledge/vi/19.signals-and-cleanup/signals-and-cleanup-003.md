# Phân biệt gửi tín hiệu và chắc chắn tiến trình đã dừng

Một script triển khai gọi `kill -TERM 12345` và nhận mã thoát `0`. Vậy tiến trình có **đã dừng** hay chưa? **Chưa thể kết luận.** Lệnh `kill` thường chỉ xác nhận rằng yêu cầu gửi tín hiệu được hệ điều hành chấp nhận tại thời điểm đó. Tiến trình có thể cần thời gian để dọn dẹp, tự xử lý hoặc bỏ qua tín hiệu, đang kẹt chờ I/O, đã chết nhưng còn ở trạng thái *zombie*, hoặc vừa được dịch vụ quản lý khởi động lại dưới PID khác.

Bài thuộc chương **Tín hiệu và dọn dẹp** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Trọng tâm là kiểm soát tiến trình qua Bash/POSIX shell, tín hiệu, mã thoát, pipeline, trap và cleanup; đồng thời phân biệt các cơ chế trên PowerShell/Windows. Mục tiêu là để bạn xây dựng tự động hóa **an toàn, có giới hạn thời gian, có thể kiểm chứng**, thay vì nghĩ rằng gửi một lệnh dừng đồng nghĩa với hoàn thành dừng.

> **Phân biệt ba câu hỏi:** (1) **Tín hiệu đã được gửi/chấp nhận chưa?** (2) **Tiến trình cụ thể đã kết thúc chưa?** (3) **Toàn bộ công việc hoặc dịch vụ đã thật sự ngừng và giải phóng tài nguyên chưa?** Ba câu trả lời không nhất thiết xuất hiện cùng lúc.

## 1. Tín hiệu là yêu cầu; trạng thái tiến trình là kết quả

Trên Unix/Linux, *signal* là cơ chế thông báo bất đồng bộ cho một tiến trình hoặc nhóm tiến trình. `kill` là tên một giao diện để **gửi tín hiệu**, không có nghĩa mọi lần gọi `kill` đều là hành động “giết ngay”.

```bash
kill -TERM "$pid"
```

Nếu lệnh trả `0`, thông thường bạn biết **kernel đã chấp nhận yêu cầu gửi SIGTERM** đến đối tượng được chọn ở thời điểm gọi. Bạn **không** biết chắc handler của ứng dụng đã chạy xong, tài nguyên đã được dọn, hay tiến trình đã kết thúc.

### 1.1. Dòng thời gian cần phân biệt

```text
Script điều phối                Kernel/tiến trình đích
      |                                    |
      | --- kill -TERM PID --------------> |
      | <--- lệnh kill trả thành công ---- |
      |                                    | nhận/đợi xử lý tín hiệu
      |                                    | ngừng nhận công việc mới (nếu có)
      |                                    | đóng kết nối, flush, dọn file
      |                                    | thoát hoặc không thoát
      | ---------------- wait/quan sát --> |
      | <--- xác nhận exit/status -------- |
      |                                    |
      v                                    v
Quyết định có chạy bước tiếp         Công việc đã kết thúc?
```

Khoảng thời gian giữa **gửi tín hiệu** và **kết thúc tiến trình** có thể từ gần như bằng không đến nhiều giây/phút, hoặc **không bao giờ** nếu chương trình không thoát như bạn mong muốn.

### 1.2. Ba mức xác nhận

| Mức | Câu hỏi | Bằng chứng thông dụng | Điều chưa được bảo đảm |
| --- | --- | --- | --- |
| Gửi yêu cầu | Đã nhắm đúng đối tượng, hệ thống nhận yêu cầu chưa? | Mã thoát của `kill` hoặc API gửi tín hiệu | Đích đã thoát |
| Kết thúc tiến trình | Process instance đã kết thúc chưa? | `wait` của shell sở hữu child; process handle và API wait | Descendants/dịch vụ được restart đã ngừng hết |
| Hoàn tất dừng dịch vụ | Không còn nhận việc và tài nguyên đã sẵn sàng? | Supervisor/service manager, health/readiness, kết nối, file lock, trạng thái nghiệp vụ | Không thể suy chỉ từ một PID |

**Trong CI/CD:** Chỉ bắt đầu bước xóa thư mục, thay file, giải phóng cổng hoặc phát hành bản mới khi bạn có **đúng mức xác nhận** mà bước đó cần. Một lệnh gửi SIGTERM thành công chưa đủ để khẳng định trạng thái hệ thống an toàn.

## 2. Các trạng thái tiến trình dễ bị nhầm

Một tiến trình Unix có thể đi qua nhiều trạng thái. Những nhãn dưới đây là mô hình học tập; tên chính xác trong `ps` phụ thuộc hệ điều hành:

| Trạng thái khái quát | Đặc điểm | Có nên xem là “đã dừng hẳn”? |
| --- | --- | --- |
| Running/runnable | Đang thực thi hoặc sẵn sàng chạy | Không |
| Sleeping/waiting | Đang chờ sự kiện/I/O | Không |
| Stopped (`SIGSTOP`, job control) | Bị tạm ngừng, có thể tiếp tục bằng `SIGCONT` | **Không**; chưa exit |
| Terminating/shutting down | Đã nhận yêu cầu và đang cleanup | **Chưa** |
| Zombie/defunct | Đã kết thúc thực thi nhưng parent chưa thu trạng thái | Đã hết chạy mã, **nhưng vẫn còn entry cần reap** |
| Reaped | Parent đã thu trạng thái; entry tiến trình được giải phóng | Với child instance đó: đã hoàn tất vòng đời |

### 2.1. `SIGSTOP` không phải chấm dứt

```bash
kill -STOP "$pid"
```

`SIGSTOP` làm tiến trình bị tạm dừng theo cơ chế Unix, **không** yêu cầu nó giải phóng file hoặc kết thúc. `SIGCONT` có thể cho tiếp tục chạy:

```bash
kill -CONT "$pid"
```

Đừng dùng `STOP` để thay `TERM` trong quy trình shutdown. Một tiến trình đang stopped có thể giữ kết nối, file descriptor và tài nguyên khác, khiến dịch vụ trông “yên lặng” nhưng chưa được dọn.

### 2.2. Zombie là một trường hợp đặc biệt

Khi child thoát, parent thường phải gọi cơ chế `wait` hoặc tương đương để thu **exit status**. Trước khi được reap, hệ thống có thể còn hiển thị child dưới trạng thái zombie (`Z` trong một số công cụ Linux).

- Zombie **không tiếp tục chạy công việc bình thường**.
- Zombie vẫn có thể có PID và entry trong bảng tiến trình cho đến lúc được reap.
- Gửi thêm `SIGKILL` tới zombie **không giải quyết việc parent chưa thu trạng thái**.
- Vấn đề cần xử lý thường là **parent/supervisor phải reap**, không phải tiếp tục gửi tín hiệu mạnh hơn.

Vì vậy, `ps` còn thấy PID **không luôn đồng nghĩa** tiến trình còn đang chạy; ngược lại, một PID biến mất cũng chưa chắc toàn bộ descendants hoặc dịch vụ đã dừng.

## 3. Những tín hiệu cần biết trước khi shutdown

Tên và số hiệu signal phụ thuộc nền tảng; trong script nên dùng **tên có ý nghĩa** khi giao diện hỗ trợ, thay vì nhớ một con số không được bảo đảm trên mọi Unix.

| Tín hiệu | Dùng để làm gì? | Có thể bắt/bỏ qua? | Có đồng nghĩa process đã thoát? |
| --- | --- | --- | --- |
| `SIGTERM` (`TERM`) | Yêu cầu kết thúc theo hướng có kiểm soát | Nhiều chương trình có thể bắt hoặc bỏ qua | Không |
| `SIGINT` (`INT`) | Yêu cầu ngắt (thường Ctrl+C ở terminal) | Có thể xử lý/bỏ qua theo quy tắc | Không |
| `SIGHUP` (`HUP`) | Thường liên quan terminal đóng; một số app dùng reload | Tùy chương trình | Không |
| `SIGQUIT` (`QUIT`) | Thường yêu cầu thoát, có thể tạo core dump | Tùy chương trình | Không ngay lập tức |
| `SIGKILL` (`KILL`) | Yêu cầu kernel buộc kết thúc, không để app bắt/bỏ qua | **Không thể bắt hoặc bỏ qua** | Vẫn không chứng minh kết thúc tức thì |
| `SIGSTOP` (`STOP`) | Tạm dừng | **Không thể bắt hoặc bỏ qua** | Không; chỉ stopped |
| `SIGCONT` (`CONT`) | Cho phép tiếp tục từ trạng thái stopped | Có quy tắc xử lý riêng | Không |
| Tín hiệu `0` | Kiểm tra tồn tại/quyền gửi tín hiệu, không gửi tín hiệu thực | Không áp dụng | Không |

**Không phải chương trình nào cũng hỗ trợ SIGTERM như yêu cầu graceful shutdown.** Nếu ứng dụng không cài handler, hành động mặc định của SIGTERM ở nhiều hệ là kết thúc; nếu có handler, ứng dụng có thể đóng kết nối, lưu trạng thái hoặc trì hoãn. Cả hai vẫn phải được xác nhận kết quả, không chỉ dựa vào việc `kill` trả `0`.

### 3.1. Vì sao `kill -9` không phải nút “đã dừng”

Trong Linux và nhiều Unix, `-9` thường tương ứng `SIGKILL`:

```bash
kill -KILL "$pid"
```

SIGKILL không thể bị ứng dụng bắt để chạy cleanup hay bỏ qua, nhưng:

- Tiến trình có thể đang trong trạng thái kernel không thể hoàn tất kết thúc ngay (ví dụ chờ I/O không ngắt được).
- Parent chưa reap nên vẫn thấy zombie.
- Cùng PID có thể được **tái sử dụng** về sau; không thể coi một PID vắng mặt rồi xuất hiện là cùng instance.
- Process khác có thể được supervisor khởi động **thay thế**.
- Dữ liệu chưa flush hoặc cleanup ở mức ứng dụng có thể **không được thực hiện**.

Do đó, SIGKILL là biện pháp leo thang khi cần, **không phải một bản xác nhận đã dừng** hay lựa chọn mặc định cho mọi tác vụ.

## 4. `kill` trả `0` chứng minh điều gì?

Cú pháp phổ biến của Bash/Linux:

```bash
kill -TERM "$pid"
code=$?
printf 'Signal request status: %s\n' "$code"
```

Khi `code=0`, yêu cầu gửi signal được chấp nhận theo hành vi của builtin/công cụ và hệ điều hành. Nếu nonzero, nguyên nhân có thể là PID không tồn tại, không đủ quyền, signal không hợp lệ hoặc lỗi chọn đích.

**Quan trọng:** `code=0` **không phải exit status của tiến trình được nhắm**, và cũng không chứng minh tiến trình đã chạy handler TERM.

### 4.1. Cẩn thận với khoảng thời gian giữa các lệnh

Một vòng điều phối dễ gặp race:

```bash
# Mô hình dễ sai:
if kill -0 "$pid" 2>/dev/null; then
  kill -TERM "$pid"
fi
```

Giữa hai lời gọi, tiến trình có thể đã thoát, PID có thể biến mất hoặc bị tái sử dụng. Vì vậy, kiểm tra trước **không tạo ra quyền sở hữu hay khóa danh tính** của PID.

Khi **bạn là parent** trực tiếp khởi chạy child, hãy giữ `$!` và dùng `wait` đối với **chính child đó**. Khi điều phối một dịch vụ bên ngoài, ưu tiên **service manager, process handle hoặc cơ chế định danh ổn định** thay vì dựa trên kiểm tra PID rời rạc.

## 5. `kill -0`: kiểm tra khả năng truy cập, không kiểm tra “khỏe” hay “đã dừng”

`kill -0 PID` (signal số 0) **không gửi tín hiệu kết thúc**. Nó được dùng để kiểm tra liệu hệ thống nhìn thấy process/đối tượng và caller có quyền gửi tín hiệu theo quy tắc áp dụng.

```bash
if kill -0 "$pid" 2>/dev/null; then
  printf 'PID appears present and signalable\n'
else
  printf 'PID absent or inaccessible (needs diagnosis)\n' >&2
fi
```

Kết quả cần được đọc cẩn trọng:

- Trả `0`: có đối tượng phù hợp và kiểm tra quyền thành công **ở đúng thời điểm**; không chứng minh process đang làm việc, chưa stopped hay chưa zombie.
- Trả nonzero: có thể PID không tồn tại, nhưng cũng có thể **không có quyền** với process đó. Không gộp hai khả năng thành “process đã chết”.
- Kiểm tra lặp không xác nhận **đúng process instance** nếu PID bị tái sử dụng.
- Một process zombie trên một số hệ vẫn có entry và có thể làm `kill -0` trả thành công.
- Nếu service manager luôn restart tiến trình, PID hiện tại không đủ chứng minh **dịch vụ đã tắt**.

### 5.1. Vì sao vòng `while kill -0` không phải bằng chứng hoàn hảo

```bash
# Minh họa ý tưởng, KHÔNG dùng như thuật toán xác nhận chung:
# while kill -0 "$pid" 2>/dev/null; do
#   sleep 0.2
# done
```

Vòng này có thể **chờ mãi** nếu target trở thành zombie chưa reap, có thể chờ nhầm PID được tái sử dụng, và nếu thoát vì `EPERM` thì lại diễn giải sai là process đã dừng. Nó còn không chứng minh child processes hoặc service đã shutdown.

Nếu bạn có quyền gọi `wait` cho **child do shell của bạn quản lý**, `wait` thường là lựa chọn chính xác hơn. Nếu không có quan hệ parent–child, cần cơ chế xác nhận của **đối tượng đang quản lý** và deadline rõ ràng.

## 6. `wait`: chờ child do shell quản lý, thay vì chỉ gửi tín hiệu

Khi script khởi chạy một chương trình nền:

```bash
sleep 15 &
child_pid=$!
```

`$!` trong Bash/POSIX shell thường là PID của job/tiến trình bất đồng bộ gần nhất theo quy tắc shell. Trong trường hợp **một lệnh ngoài đơn giản** như `sleep 15 &`, đó là PID của tiến trình child được shell quản lý.

Sau đó, `wait "$child_pid"` giúp shell đợi child **kết thúc** và thu trạng thái hoàn tất mà shell lưu cho child đó.

### 6.1. Ví dụ an toàn: chỉ gửi TERM tới child vừa tạo

Chạy hoàn toàn trong một **Bash con**, không dùng PID nhập từ bên ngoài:

```bash
bash -c '
  sleep 15 &
  child_pid=$!

  printf "Started demo child PID=%s\n" "$child_pid"

  # Chỉ gửi TERM tới chính child vừa tạo ở dòng trên.
  if kill -TERM "$child_pid"; then
    printf "TERM request accepted\n"
  else
    printf "Could not send TERM\n" >&2
  fi

  # Đây mới là điểm đợi child kết thúc/thu trạng thái:
  if wait "$child_pid"; then
    child_status=0
  else
    child_status=$?
  fi

  printf "Child finished; exit status=%s\n" "$child_status"
'
```

Diễn giải:

1. `sleep 15 &` tạo child demo. Không tác động tới ứng dụng người dùng khác.
2. `child_pid=$!` giữ PID của child được tạo.
3. `kill -TERM` gửi yêu cầu, có thể trả thành công **trước** khi child thực sự kết thúc.
4. `wait "$child_pid"` yêu cầu shell đợi child do nó quản lý; nếu chờ hoàn tất bình thường, trạng thái child được trả về.
5. Khi child bị kết thúc bởi tín hiệu, mã được báo thường khác `0`, và theo nhiều shell là **lớn hơn 128**. Không mặc định `143` là mã bất biến mọi Unix.

**Quan trọng:** Nếu bản thân lệnh `wait` bị **ngắt vì shell nhận một tín hiệu có trap**, nó có thể trả mã lớn hơn 128 **trước khi child kết thúc**. Vì vậy, trong script có signal handler, không suy “`wait` trả nonzero tức là child chắc chắn đã thoát” nếu chưa xử lý trường hợp **wait bị gián đoạn**.

### 6.2. `kill` thành công, `wait` nonzero: đó là lỗi của bước nào?

```bash
kill -TERM "$child_pid"
send_status=$?

wait "$child_pid"
child_status=$?
```

Hai mã khác nhau:

- `send_status` thuộc **lệnh gửi tín hiệu**.
- `child_status` thuộc **việc chờ/thu trạng thái child**, hoặc lỗi của `wait` nếu đối tượng không hợp lệ/không chờ được hay `wait` bị gián đoạn.

Một child được TERM và thoát theo tín hiệu có thể trả trạng thái khác `0` như **kết quả shutdown dự kiến**, không nhất thiết là một lần dừng thất bại. Ngược lại, ứng dụng có thể bắt TERM, cleanup thành công rồi tự exit `0`.

Vì vậy, **“đã kết thúc” và “exit thành công theo hợp đồng nghiệp vụ” là hai tiêu chí riêng**. Hãy định nghĩa rõ từng tiêu chí trong job CI.

## 7. `wait` chỉ chờ được child thuộc phạm vi shell phù hợp

Một nhầm lẫn phổ biến:

```bash
wait 12345
```

Lệnh này **không** phải một công cụ toàn cục để chờ bất kỳ PID nào của hệ thống. Builtin `wait` của shell chủ yếu làm việc với **child/job do chính shell đó quản lý**, theo thông tin shell đang giữ.

Nếu PID thuộc:

- Một service do systemd hoặc launchd quản lý;
- Một ứng dụng do terminal khác mở;
- Một tiến trình do shell khác tạo;
- Một PID vừa được lấy bằng `pgrep`;

thì `wait "$pid"` của shell hiện tại có thể trả lỗi như “not a child of this shell” hoặc mã `127` theo ngữ nghĩa shell. Nó **không** trở thành bằng chứng rằng tiến trình bên ngoài đã dừng.

### 7.1. Không thể “mượn” child của shell khác chỉ bằng biết PID

```text
Shell A ---spawn---> Child P
   |
   +-- wait(P): có cơ chế chờ child của mình

Shell B ----------- biết PID P qua file/log
   |
   +-- wait(P): không sở hữu quan hệ child của Shell A
```

Shell B có thể được cấp quyền gửi tín hiệu tới P, nhưng **quyền gửi signal khác quyền/chức năng chờ child**. Với dịch vụ bên ngoài, dùng service manager, process handle thích hợp hoặc giao thức shutdown riêng.

### 7.2. `wait` không phải lúc nào cũng là phép đo trạng thái duy nhất

Ngay cả trong cùng shell:

- Shell có thể đã thu trạng thái child trước khi bạn gọi `wait`.
- PID/job không hợp lệ hoặc trạng thái đã không còn được lưu có thể khiến `wait` báo lỗi.
- Lệnh `wait` có thể bị **signal handler** gián đoạn.
- Một ứng dụng có thể tạo thêm subprocess rồi thoát: chờ parent **không chứng minh mọi descendant đã thoát**.
- Lệnh `wait` chạy không có đối số trong Bash có những quy tắc khác về trạng thái trả về so với chờ **một PID cụ thể**.

Đừng gộp các trường hợp đó thành một nhánh “chờ xong thì toàn dịch vụ đã dừng”.

## 8. `wait`, mã thoát và báo cáo đúng cho CI

### 8.1. Không đánh đồng mã trả về khác `0` với việc child còn sống

Giả sử child cố ý thoát mã `7`:

```bash
bash -c '
  bash -c "exit 7" &
  child_pid=$!

  if wait "$child_pid"; then
    printf "Child exited with success\n"
  else
    status=$?
    printf "Child exited or wait failed, status=%d\n" "$status"
  fi
'
```

Với child kết thúc bình thường bằng mã `7` và `wait` hoàn tất, thông báo có mã `7`. **Child đã ngừng chạy**, dù status khác `0`. Vì vậy, kiểm tra “status bằng 0” chỉ trả lời về **thành công của công việc**, không phải duy nhất về **sự kiện kết thúc**.

Khi thiết kế shutdown, cần lưu ít nhất hai dữ kiện:

| Dữ kiện | Ý nghĩa |
| --- | --- |
| Đã xác nhận child instance kết thúc? | Cần `wait`/process handle hoàn tất hoặc cơ chế tương đương |
| Exit code/signal nào? | Giải thích kết quả công việc, lỗi và chính sách retry |

Một supervisor có thể coi exit code `143` (thường gặp sau TERM) là kết quả dừng dự kiến, nhưng chính sách này phải dựa trên **môi trường, runtime và contract của ứng dụng**.

### 8.2. `wait` không có đối số trong Bash không phải cách gom lỗi của mọi job

```bash
bash -c '
  bash -c "exit 7" &
  bash -c "exit 0" &
  wait
  printf "wait-all status=%s\n" "$?"
'
```

Trong Bash, `wait` **không có đối số** đợi các job còn chờ được và thường trả `0` sau khi xử lý mọi job, **không phải mã lỗi lớn nhất hay OR của mọi child**. Vì thế, “`wait` cuối script thành công” **không** chứng minh từng job nền đã thành công.

Nếu cần biết trạng thái từng child, lưu PID riêng rồi `wait` **từng PID**, xử lý mã ngay sau lời gọi (và trường hợp wait bị gián đoạn khi có trap).

### 8.3. `wait -n` không phải POSIX `sh` phổ quát

Bash hiện đại có `wait -n` để chờ **một job/child hoàn tất tiếp theo** trong tập được quản lý, với cú pháp tùy phiên bản. Tuy nhiên:

- `wait -n` không phải tùy chọn bắt buộc của mọi POSIX `sh`.
- Trạng thái trả về là trạng thái của job được chờ hoặc lỗi/cơ chế gián đoạn theo shell.
- Nếu cần gắn trạng thái với child nào, phải dùng khả năng tương ứng của Bash phiên bản đích hoặc lưu quan hệ PID rõ ràng.

Với workflow nhiều child, đừng chỉ `wait -n` rồi vứt bỏ thông tin child nào vừa hoàn thành.

## 9. `ps`/`pgrep` có tác dụng quan sát, không phải cơ chế đồng bộ chắc chắn

Các công cụ như `ps` giúp bạn **quan sát** tiến trình ở một thời điểm:

```bash
ps -p "$pid" -o pid=,ppid=,stat=,comm=
```

Ví dụ tùy chọn trên phổ biến ở GNU/BSD `ps`, nhưng chi tiết cột và khả năng hỗ trợ khác nhau theo hệ điều hành. Trên Linux, `stat` có thể hiển thị:

- `R`: running/runnable.
- `S`: sleeping.
- `D`: uninterruptible sleep, thường liên quan chờ I/O.
- `T`: stopped/traced.
- `Z`: zombie.

Một dòng `ps` chỉ là **ảnh chụp trạng thái**, không tạo khóa ngăn tiến trình thay đổi sau đó.

### 9.1. Vắng mặt trong `ps` chưa chắc toàn bộ công việc đã kết thúc

Nếu tiến trình đã fork ra child khác rồi tự thoát, PID ban đầu có thể biến mất trong khi descendant còn chạy. Nếu service manager đã restart service, một PID mới đang làm cùng chức năng. Vì vậy, mục tiêu “dừng một PID” **khác** mục tiêu “dừng service hoặc tất cả worker của một job”.

### 9.2. PID có thể được tái sử dụng

Hệ điều hành tái sử dụng PID sau khi process instance cũ kết thúc và được dọn. Một script kiểu:

```bash
# KHÔNG khuyến khích như giao thức shutdown có chứng thực:
# kill -TERM "$pid"
# sleep 1
# kill -0 "$pid" 2>/dev/null
```

không biết chắc PID sau một giây vẫn đại diện **cùng process instance**. Với một hệ thống có tốc độ tạo process lớn, độ trễ hoặc điều kiện race, vấn đề này thực sự quan trọng.

**Giải pháp định danh:** giữ **handle** từ lúc tạo child, để shell parent `wait`, dùng cơ chế pidfd trên Linux khi ứng dụng/runtime hỗ trợ, hoặc giao diện của service manager. Không phát tín hiệu “bừa” tới PID chỉ lấy từ file/log không được bảo vệ.

## 10. PID file, lock file và lỗi định danh

Một ứng dụng có thể ghi PID vào file:

```text
/var/run/example.pid
12345
```

File PID là **dữ liệu gợi ý** để tìm đối tượng, không phải một handle ràng buộc vĩnh viễn với process instance.

Các vấn đề thường gặp:

- File cũ còn lại sau crash.
- Process đã chết, PID được cấp cho ứng dụng khác.
- File bị ghi sửa bởi user không tin cậy.
- Đường dẫn file có symlink hoặc quyền không phù hợp.
- Một app có thể có nhiều worker hoặc đổi PID khi restart.
- Đọc file, xác nhận PID và gửi signal là nhiều thao tác có khoảng hở TOCTOU.

### 10.1. Không gửi signal ngay từ dữ liệu PID chưa xác minh

```bash
# MẪU NGUY HIỂM: KHÔNG dùng với file PID tùy ý.
# pid=$(cat ./service.pid)
# kill -KILL "$pid"
```

Nếu file rỗng, dữ liệu sai, PID không thuộc dịch vụ dự kiến hoặc bị tái sử dụng, hệ quả có thể là **nhắm nhầm tiến trình**. Cần cơ chế xác thực danh tính, ownership của file, ràng buộc service và quản lý vòng đời do supervisor cung cấp.

Một số giải pháp như lock file với `flock` giúp giảm vấn đề **nhiều instance chạy đồng thời**, nhưng **lock không tự đồng nghĩa tiến trình đã thoát** hoặc file PID là bằng chứng ổn định. Hãy phân biệt vai trò từng cơ chế.

### 10.2. Linux có thông tin PID và thời điểm tạo, nhưng vẫn có race

Trên Linux, một số công cụ/supervisor có thể xác định process instance bằng kết hợp PID và thông tin thời điểm tạo từ `/proc`, hoặc dùng `pidfd` khi có hỗ trợ của kernel/runtime. Đây là các kỹ thuật nâng cao để giảm nhầm PID, nhưng việc **tự ghép nhiều lần đọc độc lập** vẫn có race.

Trong script điều phối phổ thông, ưu tiên **quản lý child trực tiếp** hoặc **giao diện service manager** hơn việc tự triển khai cơ chế bắt cặp PID phức tạp.

## 11. Dừng một PID không giống dừng cả cây tiến trình

Một chương trình có thể tạo nhiều child hoặc grandchildren:

```text
Script chính (PID A)
   |
   +-- worker (PID B)
         |
         +-- helper (PID C)
               |
               +-- task (PID D)
```

Nếu script chỉ gửi:

```bash
kill -TERM "$worker_pid"
```

thì yêu cầu thông thường được nhắm tới **PID B**, không tự phát SIGTERM riêng cho C và D. Những process còn lại có thể:

- Tiếp tục thực hiện công việc.
- Được nhận nuôi bởi một process khác khi parent thoát.
- Giữ cổng, kết nối, file descriptor hoặc file lock.
- Được một process manager tạo lại.

Vì vậy, dừng **một process instance** và dừng **một job có nhiều process** là hai yêu cầu khác nhau.

### 11.1. Process group là một khái niệm riêng

Các tiến trình Unix có **process group ID (PGID)**. Một nhóm có thể nhận một tín hiệu thông qua giao diện thích hợp nếu caller đủ quyền.

Trên hệ hỗ trợ, ký hiệu **PID âm** trong API `kill` có thể chỉ định một process group; ví dụ minh họa cú pháp, **không thực thi với PGID thực tế**:

```bash
# CHỈ MINH HỌA — KHÔNG CHẠY với PGID chưa xác minh.
# kill -TERM -- "-$pgid"
```

Nguy hiểm của lệnh này cao hơn gửi tới một PID: **nó có thể nhắm nhiều tiến trình**, bao gồm shell điều khiển và job khác nếu bạn chọn nhầm group.

- Không tự suy rằng PGID luôn bằng PID của process bạn thấy.
- Một child có thể tự tạo session/group mới, không còn thuộc nhóm cũ.
- Shell tương tác, job control, pipeline và `setsid` có thể thay đổi việc chia nhóm.
- Một process được restart có thể không còn nằm trong group cũ.
- Gửi signal đến group thành công **không chứng minh mọi thành viên đã thoát**.

**Quy tắc an toàn:** Chỉ quản lý nhóm tiến trình khi **chính bạn tạo và sở hữu nhóm chuyên dụng đó**, hiểu đầy đủ membership và có quyền điều phối; không lấy PGID ngẫu nhiên từ output `ps` rồi gửi signal hàng loạt.

### 11.2. Không dùng `pkill -f` hoặc `killall` theo chuỗi mơ hồ

```bash
# KHÔNG chạy trên máy chia sẻ chỉ vì muốn "dọn hết":
# pkill -f python
# killall node
```

Các lệnh theo tên/pattern có thể trúng **nhiều tiến trình không liên quan**. Tên executable không đủ chứng minh ownership của một job. Nếu công việc do systemd, Docker hoặc một orchestration platform quản lý, ưu tiên giao diện của công cụ đó.

## 12. Trap cleanup trong Bash: quyền gửi signal và trách nhiệm chờ

Một script chạy foreground có thể tạo child nền để làm việc. Khi script nhận `SIGINT`/`SIGTERM` hoặc chuẩn bị exit, nó cần quyết định:

1. Có đang sở hữu child nào phải dọn không?
2. Child đó cần nhận TERM hay đã kết thúc?
3. Có cần **chờ** child và thu trạng thái không?
4. Nếu child không dừng, điều kiện timeout/escalation là gì?
5. Status cuối trả cho CI phải là gì?

### 12.1. Mẫu minh họa chỉ quản lý child do script tạo

Đoạn Bash sau quản lý **một child demo `sleep`**; không gửi tín hiệu tới PID tùy ý hoặc process bên ngoài:

```bash
#!/usr/bin/env bash

child_pid=''

cleanup() {
  original_status=$?

  # Tránh gọi lại cùng EXIT trap nếu cleanup tự exit.
  trap - EXIT

  if [[ -n "$child_pid" ]]; then
    # Child có thể đã thoát rồi: lỗi "no such process" có thể chấp nhận.
    kill -TERM "$child_pid" 2>/dev/null || :

    # Với demo sleep, TERM thường khiến child kết thúc.
    # wait thu trạng thái nếu child vẫn thuộc quyền wait của shell.
    if wait "$child_pid"; then
      :
    else
      :
    fi
  fi

  exit "$original_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 15 &
child_pid=$!

if wait "$child_pid"; then
  result=0
else
  result=$?
fi

# Child đã được wait xong trên đường đi bình thường.
child_pid=''
exit "$result"
```

Trong ví dụ:

- `child_pid` được ghi ngay sau khi tạo child.
- Khi script thoát bình thường, child đã được `wait` nên `cleanup` không cần gửi TERM nữa.
- Khi shell nhận INT/TERM và trap tương ứng thực thi, trap yêu cầu `exit`; trap EXIT sẽ cố gửi TERM tới child còn được theo dõi rồi `wait`.
- `original_status=$?` được lấy đầu cleanup để không mất trạng thái của câu lệnh/`exit` gây shutdown.
- `trap - EXIT` và `exit "$original_status"` tránh lặp cleanup và bảo toàn status đã chọn.

**Giới hạn:** Mẫu phù hợp để giảng giải với child đơn giản đáp ứng TERM. Với process có thể bỏ qua TERM hoặc kẹt vô hạn, `wait` trong cleanup có thể **treo mãi**. Khi cần deadline bắt buộc, phải dùng cơ chế chờ có timeout/cơ chế giám sát ở cấp thích hợp, không dùng nguyên mẫu này như shutdown production có SLA.

### 12.2. Khi `wait` bị signal ngắt

Một ngữ nghĩa dễ nhầm của Bash: nếu shell đang chờ child bằng `wait` và nhận một signal có trap, `wait` có thể **trả sớm** với trạng thái lớn hơn 128; trap sau đó chạy. Điều đó **không đồng nghĩa child đã kết thúc**.

Trong mẫu trên, trap INT/TERM khiến shell exit và chuyển trách nhiệm dọn child cho EXIT trap. Nếu viết một trap chỉ log rồi tiếp tục chạy, phải xác định khi nào **gọi lại `wait` hoặc kiểm tra child**. Không lấy `$?` từ lần `wait` bị ngắt làm bằng chứng child đã được reap.

### 12.3. `SIGKILL` và cleanup

`SIGKILL` **không thể bắt** để chạy trap cleanup của process bị nhắm. Nếu shell script bị SIGKILL, trap EXIT của nó không được bảo đảm chạy; trên hệ Unix thông thường nó sẽ **không được chạy**.

Vì vậy, không phụ thuộc duy nhất vào trap để bảo vệ dữ liệu quan trọng. Một quy trình an toàn cần:

- File tạm có tên riêng/quyền phù hợp.
- Cách khôi phục sau crash hoặc shutdown cưỡng bức.
- Transaction hoặc atomic replace khi công cụ/filesystem cho phép.
- Supervisor hoặc parent có trách nhiệm dọn/reap.
- Deadline và chính sách xử lý trường hợp kẹt.

Traps là **cơ chế phối hợp**, không phải bảo đảm dọn dẹp trong mọi tình huống mất điện, SIGKILL hay crash kernel.

## 13. Tránh những bẫy trong trap

### 13.1. Trap gửi tín hiệu lại cho chính shell

Một trap xử lý TERM nhưng lại gọi `kill -TERM "$$"` mà chưa tháo handler hoặc xác định vòng đời có thể tạo logic lặp hoặc gây hành vi bất ngờ. Trong Bash, `$$` là PID của shell theo ngữ nghĩa riêng; ở một số subshell, `$$` vẫn phản ánh PID của shell gốc thay vì PID subshell. **Không** dùng `$$` như một shortcut phổ quát để tự xác định child cần dọn.

### 13.2. Trap EXIT bị ghi đè bởi thư viện

```bash
trap 'cleanup_A' EXIT
# Sau đó source một thư viện:
# trap 'cleanup_B' EXIT
```

Một `trap` mới cho EXIT có thể thay handler cũ. Thư viện không nên tự ý chiếm trap của caller nếu chưa có hợp đồng rõ. Việc “nối chuỗi handler” cần xử lý quoting, exit status, thứ tự và trường hợp reentrancy; không chỉ đơn giản nối hai chuỗi shell.

### 13.3. `exit` sau lệnh log làm mất mã lỗi

```bash
# Cẩn trọng:
# failed_command
# printf 'FAILED\n' >&2
# exit $?
```

`$?` ở dòng cuối lúc này có thể là trạng thái của `printf`, không còn là mã của `failed_command`. Hãy lưu status **ngay sau tác vụ**, rồi mới ghi log và trả mã đã lưu.

### 13.4. `wait` trong cleanup có thể block vô hạn

Nếu child bắt TERM, chạy cleanup lâu hoặc bỏ qua tín hiệu, script cleanup chờ không có giới hạn sẽ khiến CI không hoàn tất. Vì vậy, những hệ yêu cầu shutdown time budget phải **định nghĩa deadline** và ứng xử sau deadline, thay vì chỉ viết `kill -TERM; wait` và hy vọng child tự thoát.

## 14. Timeout: nếu chưa xác nhận dừng thì phải có trạng thái “không chắc chắn”

Một quy trình dừng có kiểm soát thường:

```text
Yêu cầu graceful shutdown
          |
          v
Chờ trong thời gian giới hạn
          |
          +--- Đã xác nhận kết thúc --> Ghi status / dọn tài nguyên
          |
          +--- Hết thời gian --------> Escalate theo chính sách
                                           |
                                           v
                                   Xác nhận lại hoặc báo FAILED/UNKNOWN
```

Các trạng thái cần tách biệt:

- **STOPPED_CONFIRMED:** Có bằng chứng đáng tin process instance đã kết thúc.
- **REQUEST_ACCEPTED:** Yêu cầu gửi signal thành công, **chưa có bằng chứng kết thúc**.
- **TIMED_OUT:** Chưa xác nhận kết thúc trước deadline.
- **UNVERIFIED:** Công cụ không đủ quyền/đủ thông tin để xác nhận đối tượng.
- **FAILED_TO_REQUEST:** Không gửi được yêu cầu; cần xem PID/permission/policy.

Không biến `TIMED_OUT` hoặc `UNVERIFIED` thành `SUCCESS` chỉ vì log đã ghi “SIGTERM sent”.

### 14.1. GNU `timeout` là cách quản lý deadline cho công việc được khởi chạy mới

Trên Linux có GNU coreutils, bạn có thể giới hạn thời gian của **một lệnh được khởi chạy qua `timeout`**:

```bash
# Ví dụ minh họa: chạy tối đa khoảng 10 giây,
# gửi TERM khi hết thời gian và KILL sau 3 giây nếu vẫn cần.
timeout --signal=TERM --kill-after=3s 10s sleep 60
```

Chương trình `timeout` giám sát command do nó khởi chạy; đây **không phải một lệnh để chờ tùy ý một PID bên ngoài**. GNU `timeout` thường trả mã `124` khi timeout theo mặc định, có quy tắc riêng cho `--preserve-status` và tình huống KILL (có thể `137`). Đừng chỉ suy kết quả từ một mã mà không xem tài liệu của phiên bản đang dùng.

**Không giả định `timeout` hoặc các option GNU này có trên mọi POSIX `sh`, macOS hoặc image container tối giản.** Kiểm tra công cụ thật và chính sách của runner.

### 14.2. Escalation không thay thế xác nhận

Ngay cả khi lệnh quản lý timeout đã gửi SIGKILL, hệ thống vẫn có thể cần thời gian để kernel dọn process, parent reap, hoặc service manager ổn định. Khi SLA yêu cầu **tài nguyên cụ thể sẵn sàng**, phải kiểm tra trạng thái tài nguyên hoặc API của supervisor, không chỉ xem đã phát SIGKILL.

## 15. Kết thúc tiến trình không đồng nghĩa tài nguyên đã sẵn sàng

Bạn đã `wait` được child instance và biết nó exit. Có thể vẫn còn:

- Child/grandchild tiếp tục giữ cổng hoặc file descriptor.
- Socket ở trạng thái kernel chưa cho ứng dụng mới bind theo cách mong muốn.
- Dữ liệu ghi bất đồng bộ chưa được xác nhận bền vững.
- File tạm hoặc file lock bị process khác giữ.
- Một job/message đang xử lý chưa được ack hoặc rollback.
- Một instance mới do supervisor auto-restart.

Vì vậy, cần xác định **tiêu chí kết thúc nghiệp vụ**. Ví dụ trước khi deploy một dịch vụ mới lên cùng cổng, kiểm tra **dịch vụ cũ không còn nhận yêu cầu và điều kiện bind cổng đã đạt**, chứ không chỉ kiểm tra PID cũ biến mất.

### 15.1. Dọn dẹp cần idempotent

Cleanup có thể được gọi từ đường thoát bình thường và từ signal handler. Một tác vụ dọn tốt nên **chịu được lần gọi lặp** theo hợp đồng, ví dụ thử xóa file tạm riêng có kiểm tra hoặc đóng resource đã mở.

Tuy nhiên, “idempotent” không có nghĩa **bỏ qua mọi lỗi**. Khi thất bại trong việc đóng tài nguyên quan trọng, phải ghi và chuyển trạng thái cho bộ điều phối, thay vì `|| true` ở mọi bước rồi báo đã dừng thành công.

## 16. Signal không phải là cơ chế đồng bộ trạng thái dịch vụ

Một ứng dụng có thể nhận TERM rồi:

1. Đặt cờ ngừng nhận request mới.
2. Chờ request đang xử lý.
3. Ghi trạng thái và đóng connection.
4. Đợi worker nội bộ.
5. Thoát.

Nếu cần biết **bước 2 đã xong** để đưa traffic sang nơi khác, `wait` cho đến khi process exit chỉ phù hợp nếu giao thức ứng dụng định nghĩa exit xảy ra **sau bước 2**. Nếu process có thể exit sớm nhưng còn công việc ở hệ thống khác, phải dùng thêm **readiness/health/quiescence protocol**.

Đây là nguyên tắc chung với shell, supervisor, container, CI và hệ phân tán: **signal là yêu cầu thay đổi trạng thái; xác nhận trạng thái phải xuất phát từ đối tượng có thẩm quyền**.

## 17. Linux service manager: ưu tiên thành phần chịu trách nhiệm xác nhận

Khi một dịch vụ do **systemd** quản lý, người vận hành thường không nên tự tìm MainPID rồi gửi `kill` tới PID đó. Service manager biết cấu hình `ExecStop`, `KillMode`, cgroup, các tiến trình liên quan và chính sách restart.

Các lệnh **quan sát** trên hệ có systemd:

```bash
systemctl status example.service
systemctl show example.service -p ActiveState -p SubState -p MainPID
```

`example.service` chỉ là tên minh họa. Lệnh thay đổi trạng thái dưới đây **chỉ dùng với service do bạn quản lý và được phép dừng**:

```bash
# Có tác động thật: không chạy nếu chưa được ủy quyền.
# systemctl stop example.service
```

### 17.1. Kết quả yêu cầu stop và trạng thái service

Theo quy tắc của service manager, `systemctl stop` mặc định thường **đợi job stop hoàn tất**, khác việc gọi `kill` đơn thuần. Tuy nhiên:

- Tùy chọn `--no-block` có thể thay đổi việc có đợi job hoàn tất hay không.
- Unit có thể có cấu hình lifecycle, cgroup và kiểu service riêng.
- Service có thể được kích hoạt lại qua dependency hoặc nguồn ngoài.
- Unit stop hoàn tất không tự chứng minh **giao dịch nghiệp vụ ngoài process** đã commit/rollback.
- Quyền quản lý và quan sát có thể khác nhau.

Vì vậy, **API service manager** thường là nơi có thẩm quyền hơn để xác nhận trạng thái unit, nhưng vẫn phải định nghĩa **mức xác nhận công việc cần**.

### 17.2. `systemctl is-active` không kiểm tra mọi hậu điều kiện

```bash
systemctl is-active example.service
```

`is-active` chủ yếu kiểm tra trạng thái active theo mô hình unit; nó **không xác thực** queue đã rỗng, dữ liệu đã flush, client đã ngừng gửi request hay traffic đã drain. Nếu triển khai cần bảo đảm những điều đó, phải có thêm giao thức readiness/shutdown của ứng dụng.

## 18. Container và orchestration: process chính khác toàn bộ workload

Trong container, tiến trình PID 1 trong namespace có vai trò đặc biệt. Một shell wrapper hoặc entrypoint không chuyển tiếp TERM đúng có thể khiến workload thực sự **không nhận được yêu cầu shutdown**.

Ví dụ entrypoint:

```bash
#!/usr/bin/env bash
exec my-server --config ./server.conf
```

`exec` thay shell wrapper bằng chương trình server trong cùng vị trí tiến trình, giúp việc nhắm tín hiệu tới process chính rõ ràng hơn. `my-server` là tên minh họa.

Nếu wrapper phải quản lý nhiều child, chỉ `exec` một lần không còn đáp ứng yêu cầu; cần thiết kế **forward signal, wait/reap và cleanup**. Một init phù hợp với container có nhiều process có thể giải quyết một phần trách nhiệm reap child.

### 18.1. Docker: không đánh đồng stop container với kill một host PID

Với Docker:

```bash
# Chỉ khi được ủy quyền và chủ động muốn dừng container:
# docker stop --time 10 my-container
```

`docker stop` quản lý quy trình stop container theo cấu hình signal, grace period và cơ chế cưỡng bức khi hết thời gian. Đây là **cấp quản lý khác** với việc gửi `kill -TERM` tới host PID.

Lệnh kiểm tra trạng thái:

```bash
docker inspect --format '{{.State.Status}}' my-container
```

Lệnh đọc trạng thái chỉ hữu ích khi Docker CLI kết nối được với daemon và container tồn tại. Container ở trạng thái `exited` không chứng minh **mọi công việc được gửi sang hệ thống bên ngoài** đã drain hoặc hoàn tất.

### 18.2. Kubernetes: yêu cầu xóa Pod là một quá trình

Khi xóa Pod, Kubernetes có thể thực hiện grace period, preStop hook và quy trình gửi tín hiệu tới container. Một yêu cầu API thành công hoặc Pod có deletion timestamp **không phải bằng chứng tức thì** rằng tất cả tiến trình đã biến mất.

```bash
# Chỉ là cú pháp minh họa; thao tác có tác động thật.
# kubectl delete pod demo-pod --namespace demo
```

Trong thực tế, dùng trạng thái Pod/Deployment và cơ chế chờ của Kubernetes. Ngay cả khi Pod đã biến mất khỏi API, các hoạt động bên ngoài như queue, dữ liệu đã commit hoặc khóa phân tán vẫn cần cơ chế xác nhận riêng.

**Quy tắc:** dừng một PID, dừng một container và dừng một workload phân tán là **ba cấp đối tượng khác nhau**. Mỗi cấp cần điều kiện thành công đúng với trách nhiệm của cấp đó.

## 19. PowerShell: `Stop-Process` khác `Wait-Process`

Trên Windows, PowerShell có `Stop-Process` để yêu cầu kết thúc process và `Wait-Process` để đợi process dừng. Các cơ chế này **không phải bản sao** POSIX signal trên Unix.

| Giao diện | Điều nó làm | Điều chưa được chứng minh |
| --- | --- | --- |
| `Get-Process` | Quan sát process tại một thời điểm | Process sẽ giữ nguyên PID mãi |
| `Stop-Process` | Yêu cầu dừng process được chọn | Các child, service và tài nguyên đã cleanup |
| `Wait-Process` | Chờ process theo khả năng cmdlet | Cùng PID không thể bị tái sử dụng |
| `Start-Process -PassThru` | Tạo process và trả đối tượng Process | Mọi descendant đều được quản lý |
| `$p.HasExited` | Đọc trạng thái instance được đối tượng tham chiếu | Công việc bên ngoài process đã xong |
| `$p.WaitForExit(...)` | Chờ instance, có thể giới hạn thời gian | Toàn dịch vụ đã dừng theo hợp đồng nghiệp vụ |

`Stop-Process -Force` và `Process.Kill()` không đồng nghĩa với “gửi SIGKILL Unix tới cả cây process”. Ứng dụng Windows có thể cần cơ chế **đóng mềm qua UI**, Service Control Manager hoặc API riêng.

### 19.1. Quan sát bằng PowerShell

```powershell
Get-Process -Name 'notepad' -ErrorAction SilentlyContinue |
    Select-Object Id, ProcessName, HasExited
```

`notepad` là ví dụ trên Windows và có thể không có process đang chạy. Kết quả chỉ là **ảnh chụp tại thời điểm quan sát**, không khóa danh tính.

### 19.2. Ví dụ an toàn: chỉ dừng process demo vừa tạo

Đoạn dành cho Windows có `powershell.exe`. Nó tạo một process con **chỉ ngủ 15 giây** và giữ đối tượng `System.Diagnostics.Process` để chờ **đúng instance**:

```powershell
$child = Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile', '-Command', 'Start-Sleep -Seconds 15' -PassThru

try {
    if (-not $child.HasExited) {
        try {
            # Cưỡng bức, KHÔNG phải graceful shutdown.
            $child.Kill()
        }
        catch [System.InvalidOperationException] {
            if (-not $child.HasExited) {
                throw
            }
        }
    }

    $confirmed = $child.WaitForExit(5000)  # 5000 ms.
    if (-not $confirmed) {
        throw 'Demo process did not exit within the deadline'
    }

    Write-Output ("Confirmed process exit; code={0}" -f $child.ExitCode)
}
finally {
    $child.Dispose()
}
```

- `Start-Process -PassThru` giữ **Process object**, thay vì lấy PID từ file/log.
- `Kill()` yêu cầu kết thúc cưỡng bức process demo, không hứa cleanup ứng dụng.
- `WaitForExit(5000)` trả boolean cho biết instance đã thoát trước deadline không.
- `ExitCode` chỉ được đọc **sau khi xác nhận** process đã exit.
- `finally` giải phóng handle/tài nguyên của đối tượng; không phải lệnh kill thứ hai.

Với database/server thật, ưu tiên API graceful shutdown hoặc service manager thay vì sao chép `Kill()` của ví dụ.

### 19.3. `Wait-Process -Id` và rủi ro chọn PID quá muộn

```powershell
# Chỉ dùng khi PID có nguồn gốc đáng tin:
# Wait-Process -Id $pid -Timeout 10
```

`Wait-Process` có `-Timeout` trong những phiên PowerShell hỗ trợ. Nhưng tìm process qua một PID **sau một khoảng hở** vẫn có thể gặp process đã thoát, PID tái sử dụng hoặc lỗi quyền. Khi tự khởi chạy child, giữ process handle từ đầu thường đáng tin hơn.

## 20. CMD: `taskkill` gửi yêu cầu, `tasklist` quan sát

Windows Command Prompt có thể quan sát PID:

```bat
tasklist /FI "PID eq 12345"
```

Và có lệnh thay đổi trạng thái:

```bat
rem KHÔNG chạy với PID thật chưa xác minh:
rem taskkill /PID 12345
```

`taskkill` hỗ trợ `/F` (cưỡng bức) và `/T` (nhắm cây process theo khả năng công cụ). Tuy nhiên, `/F` có thể bỏ qua cleanup của ứng dụng; `/T` không bảo đảm kiểm soát mọi descendant đã tách khỏi cây hay worker được restart. `tasklist` chỉ là ảnh chụp và có rủi ro PID reuse. Quyền Windows/ACL và chính sách bảo mật còn có thể từ chối thao tác.

Với Windows Service, ưu tiên Service Control Manager, PowerShell service cmdlets hoặc API quản trị ứng dụng, thay vì nhắm một host PID bằng tay.

### 20.1. `ERRORLEVEL` của `taskkill` không phải exit code ứng dụng

```bat
rem Chỉ minh họa cú pháp, không chạy với PID chưa xác minh:
rem taskkill /PID 12345
rem echo taskkill exit code=%ERRORLEVEL%
```

`%ERRORLEVEL%` sau `taskkill` là trạng thái của **công cụ taskkill**, không phải mã kết thúc của process bị nhắm. Một công cụ điều phối trả thành công không tự chứng minh mọi hậu điều kiện của tài nguyên đã đạt.

## 21. Bảng so sánh Unix và Windows

| Vấn đề | Bash/Unix | PowerShell/Windows |
| --- | --- | --- |
| Gửi yêu cầu dừng một process | `kill -TERM PID` hoặc signal API | `Stop-Process`, .NET Process API hoặc API ứng dụng |
| Dừng cưỡng bức | `SIGKILL` | `Stop-Process -Force`/`Process.Kill()` tùy runtime |
| Quan sát sơ bộ | `kill -0 PID`, `ps` | `Get-Process`, `HasExited` |
| Chờ child do chính mình tạo | `wait "$!"` | `Process.WaitForExit(...)` hoặc `Wait-Process` |
| Mã hoàn tất công việc | Exit status sau `wait` hoàn tất | `ExitCode` sau khi xác nhận process exit |
| Cleanup/handler | `trap` (trừ signal không thể bắt) | API/sự kiện/service-specific |
| Quản lý cây/nhóm process | Process group, session, cgroup, supervisor | Job object, service manager, `taskkill /T` tùy mục tiêu |
| Tránh PID reuse | Child relationship, pidfd/handle khi có | Giữ Process object/handle từ khi start |
| Xác nhận service ngừng | Service manager và readiness/protocol | SCM/service cmdlet/API ứng dụng |

**Không ánh xạ máy móc:** PowerShell chạy được trên Linux/macOS, Bash có thể chạy trong WSL. Hành vi chính xác phụ thuộc OS, runtime, shell và process manager.

## 22. Quy trình dừng an toàn: định nghĩa hậu điều kiện trước `kill`

Một playbook đáng tin nên:

1. **Xác định đối tượng:** Child do script tạo, systemd unit, container Docker, Windows Service hay workload Kubernetes?
2. **Định danh instance:** Giữ handle/PID từ lúc tạo nếu có; không lấy PID không xác thực từ file tùy ý.
3. **Xác định quyền:** Ai được phép dừng, có ảnh hưởng job khác không?
4. **Định nghĩa graceful shutdown:** Ứng dụng hỗ trợ TERM, API stop hoặc protocol drain nào?
5. **Gửi yêu cầu:** Ghi nhận mã gửi, thời điểm và đích.
6. **Chờ có giới hạn:** Dùng `wait` cho child, process handle hoặc service manager cho service.
7. **Phân biệt kết quả chờ:** Child exit, timeout, thiếu quyền, lỗi wait hay wait bị trap ngắt?
8. **Kiểm tra hậu điều kiện:** Còn descendant, worker được restart, port/file lock hoặc job chưa ack?
9. **Escalate có kiểm soát:** Chỉ khi chính sách cho phép và phải nhắm đúng đối tượng.
10. **Báo chính xác:** STOPPED_CONFIRMED, REQUEST_ACCEPTED, TIMED_OUT, UNVERIFIED hoặc FAILED_TO_REQUEST.

### 22.1. Bảng quyết định theo đối tượng

| Đối tượng bạn quản lý | Cơ chế xác nhận ưu tiên | Không dùng làm bằng chứng duy nhất |
| --- | --- | --- |
| Child do Bash script tạo | `wait "$child_pid"` khi không bị ngắt và còn quyền wait | Mã `kill` hay `kill -0` |
| Nhóm child của supervisor | Supervisor và trạng thái các job cần thiết | Một PID cha biến mất |
| systemd unit | Trạng thái unit/cgroup và ứng dụng | File PID tự tạo |
| Docker container | CLI/daemon container state | Host PID cũ |
| Kubernetes workload | Kubernetes API và điều kiện readiness/termination | Một lệnh kill |
| Process Windows do PowerShell tạo | Process object/handle và `WaitForExit` | `tasklist` tại một thời điểm |
| Windows Service | SCM/service API và ứng dụng | `Stop-Process` trả thành công |

### 22.2. “Không có quyền kiểm tra” khác “đã dừng”

Nếu `kill -0`, `ps` hoặc `Get-Process` báo lỗi quyền, bạn **chưa có thông tin** để kết luận đã dừng. Một hệ thống điều phối an toàn nên báo **UNVERIFIED** và chuyển sang cơ chế quan sát có thẩm quyền, không coi nonzero là thành công.

### 22.3. Không giấu sự không chắc chắn trong log

Ngay sau `kill -TERM`, không nên in:

```text
Stopped worker successfully.
```

Thay bằng các trạng thái riêng:

```text
TERM request accepted for child.
Waiting for process termination...
Child exit confirmed; status=143.
```

Đây là **log minh họa**, không phải mã exit cố định. Hết deadline mà chưa có xác nhận phải báo rõ `TIMED_OUT` hoặc `UNVERIFIED`.

## 23. Những nhầm lẫn thường gặp

| Ngộ nhận | Thực tế |
| --- | --- |
| “`kill` trả `0` nên process đã chết” | Chỉ biết yêu cầu gửi signal được chấp nhận |
| “`kill -9` tức là dừng tức khắc” | SIGKILL không thể bắt nhưng kernel/reap không nhất thiết tức thì |
| “`kill -0` trả `0` nghĩa là process khỏe” | Process có thể stopped, zombie hoặc chờ I/O |
| “`kill -0` trả nonzero nghĩa là đã chết” | Có thể thiếu quyền |
| “`ps` không thấy PID thì cả workload đã dừng” | Descendant/restart có thể vẫn chạy |
| “`wait PID` chờ mọi PID” | Shell chủ yếu chờ child/job nó quản lý |
| “`wait` nonzero nghĩa là process chưa kết thúc” | Child có thể exit nonzero; hoặc wait bị signal ngắt |
| “`wait` không đối số sẽ báo lỗi nếu một job lỗi” | Bash wait-all thường không tổng hợp lỗi của mọi child |
| “SIGSTOP giúp chạy cleanup” | STOP chỉ tạm dừng |
| “Zombie cần thêm SIGKILL” | Zombie cần parent reap |
| “Trap EXIT chạy khi SIGKILL” | SIGKILL không thể bắt, cleanup trap không được bảo đảm |
| “Dừng PID cha là dừng mọi child” | Descendant có thể còn |
| “Kill một group luôn an toàn” | Nhầm PGID có thể ảnh hưởng shell/job khác |
| “Service stop nghĩa là mọi dữ liệu đã flush” | Cần hậu điều kiện ở mức ứng dụng |
| “Taskkill/Stop-Process giống SIGTERM Unix” | Windows có mô hình kết thúc khác |
| “Timeout nghĩa là chắc chắn đã kill” | Deadline/escalation phải được xác nhận trạng thái |

### 23.1. Dừng thành công nhưng nghiệp vụ chưa hoàn tất

Ứng dụng có thể exit `0` sau khi gửi một request bất đồng bộ nhưng request đó chưa được xử lý. Ngược lại, app có thể exit khác `0` dù đã đóng hết tài nguyên tại chỗ. Vì vậy phải phân biệt **exit status kỹ thuật** và **điều kiện nghiệp vụ đã hoàn tất**; với queue cần kiểm tra queue, không chỉ `wait` một worker.

## 24. Mẫu CI: không báo “đã dừng” chỉ vì gửi TERM thành công

Trong CI/CD, bạn thường cần kiểm soát **một tiến trình do chính job tạo**. Với child đơn giản, mô hình có thể tách rõ trạng thái gửi yêu cầu và chờ hoàn tất.

Ví dụ sau chỉ khởi chạy **một `sleep` demo**; nó không nhắm các PID hệ thống khác:

```bash
#!/usr/bin/env bash

sleep 15 &
child_pid=$!

printf 'REQUESTED_TARGET child=%s\n' "$child_pid"

if kill -TERM "$child_pid"; then
  printf 'REQUEST_ACCEPTED child=%s\n' "$child_pid"
else
  send_code=$?
  printf 'FAILED_TO_REQUEST code=%s\n' "$send_code" >&2
  # Child có thể vừa tự thoát; tiếp tục thu trạng thái của child.
fi

if wait "$child_pid"; then
  child_code=0
else
  child_code=$?
fi

printf 'WAIT_RETURNED child=%s status=%s\n' "$child_pid" "$child_code"
```

**Giới hạn của mẫu:**

- Trong đường thực thi **không có signal handler của shell đang ngắt `wait`**, `wait` cho child do mình tạo là cơ chế chờ/thu trạng thái thích hợp. Nếu shell có trap và `wait` bị gián đoạn, phải phân biệt việc **chưa chờ xong**.
- `WAIT_RETURNED` không có nghĩa `child_code=0`. Process bị tín hiệu kết thúc thường trả status khác `0`.
- Script không bảo đảm **grandchildren, file lock, network hoặc queue** của ứng dụng thật đã xong.
- Chưa có timeout cho child không phản hồi TERM. Ví dụ `sleep` chỉ nhằm minh họa; production cần deadline.
- Không nên sửa ví dụ thành đọc PID tùy ý từ tham số CLI rồi gửi tín hiệu mà thiếu xác minh ownership.

### 24.1. Khi cần thời hạn cụ thể trong CI

Thay vì viết một vòng `kill -0` không giới hạn và có thể sai vì PID reuse, hãy:

1. Dùng một **supervisor/wrapper** được thiết kế để quản lý process do nó tạo.
2. Định nghĩa `grace_period` cho ứng dụng cleanup.
3. Dùng cơ chế chờ với **deadline** của runtime, service manager hoặc chương trình `timeout` phù hợp.
4. Nếu quá hạn, chỉ escalate tới **đúng đối tượng** theo chính sách đã được phê duyệt.
5. Tiếp tục xác nhận trạng thái hoặc báo **TIMED_OUT/UNVERIFIED**; không tự coi leo thang thành công là xác nhận dừng.

Ví dụ deadline khi chạy **một command mới** với GNU `timeout`:

```bash
timeout --signal=TERM --kill-after=2s 10s \
  bash -c 'sleep 60'
```

Chương trình wrapper quản lý command do nó khởi chạy; không phải phép chờ bất kỳ PID bên ngoài. Trên hệ không có GNU `timeout`, phải dùng cơ chế tương ứng hoặc supervisor của môi trường.

### 24.2. Nếu child cần hoàn tất cleanup trước bước triển khai

Một kịch bản triển khai có thể cần:

```text
Stop requested
    |
    v
No new work accepted ----> Existing work drained
    |                               |
    +---------------+---------------+
                    |
                    v
        Process exit confirmed
                    |
                    v
    External state checks passed
                    |
                    v
          New deployment starts
```

Không có một mã thoát của `kill` nào đại diện cho toàn bộ quy trình trên. Hệ thống phải có các điều kiện quan sát tương ứng: API ứng dụng, supervisor, job queue, file lock, readiness hay kết quả giao dịch.

## 25. Chẩn đoán theo từng loại lỗi

| Hiện tượng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `kill -TERM` trả 0 nhưng `ps` còn process | Handler cleanup đang chạy, process ignored TERM, stopped/chờ I/O hoặc zombie | Quan sát state; đợi bằng cơ chế có thẩm quyền và deadline |
| `kill -TERM` trả lỗi | PID mất, không đủ quyền, chọn sai đích | Xem stderr/errno qua công cụ, không suy process chết |
| `kill -0` luôn trả 0 | Target còn, zombie, PID tái sử dụng hoặc process khác | Dùng wait/handle/supervisor; xác minh danh tính |
| `wait PID` báo “not a child” | PID không thuộc child/job của shell | Dùng process manager hoặc handle từ tiến trình tạo |
| `wait` nonzero ngay khi shell nhận TERM | `wait` có thể bị tín hiệu có trap ngắt | Xử lý trap và tiếp tục xác nhận child |
| `wait` báo 7 | Child có thể đã exit bình thường mã 7 | Tách “đã exit” khỏi “thành công nghiệp vụ” |
| PID cha biến mất, cổng vẫn bị chiếm | Descendant/worker còn sống | Kiểm tra mô hình cây/process group hoặc service manager |
| SIGKILL rồi còn `Z` trong `ps` | Zombie chưa được parent reap | Xác minh parent/supervisor, không tiếp tục kill zombie |
| CI không kết thúc dù đã TERM | Cleanup hang, child không thoát hoặc wait vô hạn | Đặt deadline và escalation được kiểm soát |
| Script nhận KILL nên trap không chạy | SIGKILL không thể bắt | Thiết kế khôi phục sau crash, không lệ thuộc trap |
| Process cũ vừa mất nhưng service vẫn active | Auto-restart bởi supervisor | Dừng ở cấp service, không chỉ một PID |
| `taskkill` trả 0 nhưng service vẫn chạy | SCM restart hoặc nhiều process | Quan sát service state và chính sách restart |
| PowerShell `Wait-Process` lỗi dù PID vừa thấy | Target đã thoát hoặc danh tính thay đổi | Giữ Process object/handle hoặc dùng service API |
| Container thoát nhưng queue còn việc | Tác động nghiệp vụ ngoài container chưa xong | Xác minh queue/drain/protocol |

### 25.1. Những câu hỏi cần ghi trong biên bản sự cố

- Yêu cầu dừng nhắm tới **PID, process group, container hay service**?
- PID được lấy từ đâu? Có phải child do job tạo không?
- Yêu cầu được gửi lúc nào và công cụ trả mã gì?
- Có bằng chứng nào cho thấy **đúng instance** đã kết thúc?
- Có trap/handler, timeout, log cleanup hay tín hiệu bị ngắt không?
- Có descendant, process restart hoặc worker ở host khác không?
- Hậu điều kiện cụ thể là **không còn PID**, **dịch vụ inactive**, **cổng rảnh**, hay **queue đã drain**?
- Có bước nào báo thành công trước khi điều kiện đó được kiểm chứng không?

### 25.2. Mã lỗi có thể thay đổi theo ngữ cảnh

Đừng mặc định “mọi process chết vì SIGTERM trả 143” hoặc “mọi timeout trả 124” trên mọi shell và hệ. Giá trị như `128+signal` hoặc mã GNU `timeout` là **quy ước/contract theo công cụ**, không thay thế kiểm tra tài liệu và runtime thật.

Khi chẩn đoán một pipeline có `kill`, `wait` và `grep`:

```bash
# Chụp trạng thái của đúng lệnh ngay sau nó:
kill -TERM "$child_pid"
send_status=$?

wait "$child_pid"
wait_status=$?
```

`send_status` và `wait_status` trả lời **hai câu hỏi khác nhau**. Nếu có signal handler, `wait_status` còn phải được hiểu theo hoàn cảnh `wait` đã hoàn tất hay bị ngắt.

## 26. Bài thực hành có đáp án

**Nguyên tắc thực hành:** Chỉ gửi signal tới child do chính ví dụ tạo. Không dùng PID của service, editor, trình duyệt hoặc người dùng khác. Những bài về process group, service manager và zombie **không yêu cầu thực thi lệnh kill trên hệ thống thật**.

### Bài A — `kill` trả 0 thì kết luận gì?

```bash
bash -c '
  sleep 10 &
  child=$!

  kill -TERM "$child"
  printf "send_status=%s\n" "$?"

  if wait "$child"; then
    printf "wait_status=0\n"
  else
    code=$?
    printf "wait_status=%s\n" "$code"
  fi
'
```

**Đáp án:** `send_status=0` chỉ xác nhận yêu cầu gửi TERM được chấp nhận. `wait` mới là điểm đợi child và thu trạng thái. Mã `wait_status` có thể khác `0` vì child bị tín hiệu kết thúc.

### Bài B — Child trả lỗi nhưng đã kết thúc chưa?

```bash
bash -c '
  bash -c "exit 7" &
  child=$!

  if wait "$child"; then
    printf "success\n"
  else
    code=$?
    printf "status=%s\n" "$code"
  fi
'
```

**Đáp án:** Child đã hoàn tất với mã `7` nếu `wait` chờ xong bình thường và trả trạng thái của child. Không được suy “status khác `0` nên process vẫn đang sống”.

### Bài C — `kill -0` có nói process khỏe không?

Giả sử một PID ở trạng thái stopped hoặc zombie nhưng `kill -0` trả `0`.

**Đáp án:** Không. Signal 0 kiểm tra khả năng nhìn thấy/cho phép gửi tín hiệu tại thời điểm đó, không chứng minh process đang hoạt động hoặc có thể nhận request.

### Bài D — `kill -0` trả lỗi có nghĩa process đã chết?

Tài khoản A kiểm tra process thuộc tài khoản B và nhận lỗi permission.

**Đáp án:** Không. Nonzero có thể do thiếu quyền, không chỉ vì PID không tồn tại. Phải phân loại lỗi và dùng cơ chế quản lý/quan sát được cấp quyền.

### Bài E — `wait` một PID từ terminal khác

Một shell đọc PID `12345` từ file do service ghi rồi gọi `wait 12345`.

**Đáp án:** Shell hiện tại không tự có quan hệ child/job với process đó. `wait` có thể báo lỗi; điều ấy không chứng minh process đã dừng. Hãy dùng service manager hoặc handle đáng tin.

### Bài F — Zombie có cần `kill -KILL` thêm?

Một child đã exit, trạng thái `Z` vẫn hiện trong `ps`.

**Đáp án:** Không. Zombie đã ngừng thực thi mã; parent chưa thu exit status. Cần cơ chế `wait`/reaping của parent hoặc supervisor, không thêm SIGKILL để “giết zombie”.

### Bài G — `SIGSTOP` có phải shutdown không?

```bash
# Chỉ minh họa cú pháp, không chạy với PID bên ngoài:
# kill -STOP "$pid"
# kill -CONT "$pid"
```

**Đáp án:** Không. STOP tạm dừng process, không tự cleanup/giải phóng tài nguyên; CONT có thể cho chạy tiếp.

### Bài H — SIGKILL và trap EXIT

Một script có `trap cleanup EXIT` rồi bị SIGKILL.

**Đáp án:** SIGKILL không thể bắt; trap EXIT không được bảo đảm chạy và trên Unix thông thường sẽ không chạy. Cần thiết kế khôi phục sau crash.

### Bài I — `wait` bị signal handler ngắt

Bash đang `wait "$child"`, nhận TERM có trap log rồi tiếp tục. `wait` trả lớn hơn 128.

**Đáp án:** `wait` có thể đã bị **gián đoạn**, không chứng minh child kết thúc. Handler phải phối hợp gửi tín hiệu, tiếp tục chờ hoặc chuyển cho supervisor, không lấy status lần wait bị ngắt làm bằng chứng exit.

### Bài J — `wait` không đối số có tổng hợp lỗi mọi child không?

```bash
bash -c '
  bash -c "exit 7" &
  bash -c "exit 0" &
  wait
  printf "wait_all=%s\n" "$?"
'
```

**Đáp án:** Trong Bash, `wait` không đối số thường trả `0` sau khi đợi các job có thể chờ, **không** tổng hợp trạng thái thất bại của tất cả child. Muốn kiểm tra từng job, hãy lưu và `wait` từng PID riêng.

### Bài K — PID bị tái sử dụng

Script gửi TERM tới PID `12345`, đợi một chút, rồi thấy PID `12345` vẫn tồn tại.

**Đáp án:** Không chắc đó là process cũ. PID có thể đã được tái sử dụng sau khi instance cũ kết thúc. Dùng child relationship, handle/pidfd hoặc service manager để xác nhận đúng instance.

### Bài L — PID cha mất nhưng cổng vẫn bị giữ

Worker B tạo helper C rồi B exit. `wait B` đã xong, nhưng helper C vẫn giữ cổng.

**Đáp án:** `wait B` chỉ xác nhận B kết thúc; **không** xác nhận C dừng. Khi mục tiêu là giải phóng cổng/job, cần điều phối tất cả process liên quan hoặc supervisor.

### Bài M — Gửi TERM tới process group

Người vận hành đề xuất `kill -TERM -- "-$pgid"` với PGID từ một lần `ps` bất kỳ.

**Đáp án:** Nguy hiểm vì một process group có thể chứa shell hoặc job không liên quan. Chỉ quản lý group **chuyên dụng được xác minh ownership**, và vẫn cần xác nhận từng phần của workload đã thoát.

### Bài N — Hết thời gian graceful shutdown

Chương trình nhận TERM nhưng không dừng trong 10 giây.

**Đáp án:** Bước graceful là **TIMED_OUT**. Chỉ leo thang tới KILL nếu chính sách cho phép và đích vẫn được xác minh; sau đó tiếp tục xác nhận hoặc báo UNVERIFIED, không tự đổi thành STOPPED_CONFIRMED.

### Bài O — GNU `timeout`

```bash
timeout --signal=TERM --kill-after=2s 5s sleep 30
```

**Đáp án:** `timeout` quản lý command `sleep` nó khởi chạy: gửi TERM khi đến deadline và có cơ chế KILL sau khoảng đợi bổ sung. Nó **không** chờ một PID tùy ý ngoài tiến trình của nó. Mã trả về phụ thuộc trạng thái command và option của GNU `timeout`.

### Bài P — PowerShell `Kill()` có bảo đảm flush data không?

Một script gọi `$process.Kill()` rồi lập tức in “All data flushed”.

**Đáp án:** Sai. `Kill()` yêu cầu kết thúc cưỡng bức, không thực hiện giao thức flush ứng dụng. Cần `WaitForExit` để xác nhận process kết thúc và **giao thức riêng** để xác minh dữ liệu/tài nguyên nghiệp vụ.

### Bài Q — `Stop-Process` khác `Wait-Process`

Một operator gọi `Stop-Process -Id ...` rồi lập tức mở database mới trên cùng tài nguyên.

**Đáp án:** Đây là race tiềm ẩn. Cần chờ process exit/đúng service state và xác minh tài nguyên sẵn sàng theo yêu cầu, không chỉ tin công cụ gửi yêu cầu đã trả thành công.

### Bài R — Dừng Pod đồng nghĩa hết request đang xử lý?

Một lệnh yêu cầu xóa Kubernetes Pod thành công, nhưng request đang xử lý có thể vẫn ở giai đoạn graceful termination.

**Đáp án:** Không. Yêu cầu xóa, việc Pod thực tế kết thúc và hoàn tất request là những trạng thái riêng. Cần readiness/drain protocol và cơ chế quan sát của Kubernetes cùng ứng dụng.

### Bài S — Cleanup báo “done” nhưng trap EXIT không chạy

Một CI job bị kill cưỡng bức trước khi đi vào trap EXIT.

**Đáp án:** Không dựa vào trap làm bảo đảm dọn dẹp tuyệt đối. Hệ thống cần cơ chế phục hồi sau crash, file tạm có vòng đời được quản lý và supervisor có trách nhiệm.

### Bài T — Exit status `0` đã đủ chứng minh job hoàn tất?

Một process exit `0` sau khi gửi một tác vụ sang queue, nhưng consumer chưa thực hiện.

**Đáp án:** Không. Process hoàn tất hành động của **chính nó**, chưa chứng minh công việc bên ngoài hoàn thành. Dùng queue/job status hoặc giao thức ack/transaction của hệ thống có thẩm quyền.

## 27. Câu hỏi tự kiểm tra

1. **`kill -TERM PID` trả `0` có chứng minh PID đã dừng không?** Không; thường chỉ chứng minh yêu cầu gửi signal được chấp nhận.
2. **SIGTERM có thể được ứng dụng xử lý không?** Có; ứng dụng có thể trap, trì hoãn hoặc bỏ qua theo quy tắc áp dụng.
3. **Vì sao SIGKILL không phải bằng chứng dừng tức thì?** Kernel có thể còn cần hoàn tất kết thúc, process có thể đang chờ I/O hoặc chưa được reap.
4. **SIGSTOP khác SIGTERM thế nào?** STOP tạm dừng, TERM yêu cầu kết thúc theo cơ chế signal.
5. **`kill -0` có gửi tín hiệu kết thúc không?** Không; nó kiểm tra sự tồn tại/quyền theo cơ chế signal.
6. **`kill -0` thành công có chứng minh process khỏe không?** Không; có thể stopped, zombie hoặc không còn xử lý công việc.
7. **`kill -0` thất bại có luôn nghĩa PID đã biến mất?** Không; có thể thiếu quyền.
8. **`ps` thấy trạng thái `Z` nghĩa là gì?** Zombie: child đã exit nhưng chưa được parent reap.
9. **Gửi thêm SIGKILL tới zombie có giúp reap không?** Không; việc reap thuộc parent/supervisor.
10. **`$!` trong Bash thường cung cấp gì?** PID của job/tiến trình bất đồng bộ gần nhất theo ngữ nghĩa shell, hữu ích khi chính script tạo child.
11. **`wait "$child_pid"` có tác dụng gì?** Đợi child/job do shell quản lý và thu trạng thái khi wait hoàn tất.
12. **`wait` có chờ được mọi PID trên hệ thống không?** Không; chủ yếu child/job thuộc shell phù hợp.
13. **`wait` trả mã `7` có chứng minh child vẫn chạy không?** Không; child có thể đã exit bình thường với mã 7.
14. **Khi nào `wait` khác `0` mà chưa chứng minh child đã thoát?** Khi wait bị signal có trap ngắt hoặc có lỗi wait/đích.
15. **`wait` không đối số trong Bash có gộp mọi lỗi child không?** Không; thường trả 0 sau việc chờ các job có thể chờ.
16. **`wait -n` có dùng được trong mọi POSIX `sh` không?** Không.
17. **PID reuse là gì?** PID của process cũ được cấp lại cho instance khác sau khi process cũ kết thúc và dọn.
18. **Tại sao PID file không đủ để chứng minh danh tính instance?** File có thể stale, bị sửa hoặc PID bị tái sử dụng.
19. **Vì sao kiểm tra `kill -0` rồi `kill` vẫn có race?** Process có thể kết thúc/đổi PID owner giữa hai thao tác.
20. **Dừng PID cha có chắc dừng mọi descendant không?** Không; các process con/cháu có thể còn chạy.
21. **Process group có thể nhận một signal chung không?** Có theo API Unix phù hợp, nhưng phải xác minh group và ownership.
22. **Vì sao không dùng `pkill -f` với pattern mơ hồ?** Có thể nhắm nhiều process không liên quan.
23. **Trap EXIT có chạy khi script nhận SIGKILL không?** Không được bảo đảm; SIGKILL không thể bắt.
24. **Trap INT/TERM có thể làm `wait` bị gián đoạn không?** Có; phải phân biệt wait interrupted với child exited.
25. **Vì sao cần giới hạn thời gian shutdown?** Để không chờ vô hạn khi app bỏ qua TERM hoặc cleanup bị kẹt.
26. **Deadline hết có đồng nghĩa process đã chết không?** Không; đó là TIMED_OUT cho điều kiện đã chờ.
27. **`timeout` có phải công cụ chờ PID tùy ý?** Không; nó thường giám sát command do chính nó khởi chạy.
28. **Exit code process và mã `kill` khác gì?** Một mã thuộc công việc đã hoàn tất, mã kia thuộc yêu cầu gửi signal.
29. **systemd stop và `kill -TERM` có cùng mức xác nhận không?** Không; systemd quản lý unit/job/cgroup theo hợp đồng riêng.
30. **Container `exited` có chứng minh queue đã drain không?** Không; phải xác minh tại hệ thống queue/ứng dụng.
31. **`Process.WaitForExit(5000)` trả gì?** Boolean cho biết process được theo dõi đã kết thúc trước deadline.
32. **Nên đọc `Process.ExitCode` khi nào?** Sau khi có xác nhận process đã exit.
33. **`Stop-Process -Force` có phải graceful shutdown mặc định không?** Không; cần API/service protocol phù hợp nếu cần cleanup.
34. **`tasklist`/`ps` dùng làm bằng chứng duy nhất được không?** Không; là ảnh chụp, có race và PID reuse.
35. **Khi nào kết luận STOPPED_CONFIRMED?** Khi có bằng chứng xác nhận đúng đối tượng và các hậu điều kiện cần thiết theo hợp đồng.
36. **Nếu thiếu quyền quan sát, nên báo gì?** UNVERIFIED hoặc lỗi quyền theo contract, không tự báo đã dừng.
37. **Nếu signal được chấp nhận nhưng chưa wait thì trạng thái gì?** REQUEST_ACCEPTED, không phải STOPPED_CONFIRMED.
38. **Bài học chính cho CI/CD?** Dùng cơ chế quản lý đúng cấp, chờ có deadline, ghi trạng thái thật và kiểm tra hậu điều kiện trước bước tiếp theo.

## 28. Checklist triển khai shutdown và cleanup

- [ ] Đã xác định **đúng đối tượng quản lý**: child, process group, service, container hay workload?
- [ ] Đã biết tín hiệu/lệnh gửi có **ý nghĩa yêu cầu** chứ không phải chứng nhận exit?
- [ ] Đã xác minh PID/handle thuộc process instance mong muốn, không tin file PID tùy ý?
- [ ] Nếu tự tạo child, đã giữ `$!` hoặc Process object từ lúc khởi chạy?
- [ ] Nếu dùng Bash, đã phân biệt `kill` status với `wait`/child exit status?
- [ ] Đã biết `wait` chủ yếu chờ child/job của shell, không phải mọi PID?
- [ ] Đã xử lý trường hợp `wait` bị signal handler ngắt trước khi child kết thúc?
- [ ] Đã kiểm tra trường hợp child exit khác 0 nhưng thực sự đã dừng?
- [ ] Đã tránh dùng `wait` không đối số như cơ chế tổng hợp lỗi mọi background job?
- [ ] Đã tránh coi `kill -0` hoặc `ps` là bằng chứng liveness, health hoặc định danh ổn định?
- [ ] Đã tính tới zombie và parent/reaper thay vì gửi SIGKILL lặp?
- [ ] Đã phân biệt SIGSTOP (tạm dừng) với SIGTERM/SIGKILL (kết thúc)?
- [ ] Đã ưu tiên graceful shutdown theo protocol của ứng dụng trước cưỡng bức?
- [ ] Có deadline rõ cho việc chờ và chính sách escalation được phê duyệt?
- [ ] Đã tránh kill process group hoặc tìm theo pattern không xác minh ownership?
- [ ] Đã tính tới child/grandchild có thể tiếp tục chạy sau khi parent exit?
- [ ] Đã biết trap không chạy chắc chắn trong SIGKILL, crash hoặc mất điện?
- [ ] Cleanup có khả năng chạy lặp an toàn và có kế hoạch phục hồi sau crash?
- [ ] Với systemd/Docker/Kubernetes/Windows Service, đã dùng **giao diện manager** thích hợp?
- [ ] Với PowerShell, đã phân biệt `Stop-Process`, `Wait-Process` và Process object/handle?
- [ ] Với CMD, đã hiểu `ERRORLEVEL` của `taskkill` là mã của công cụ, không phải mã ứng dụng?
- [ ] Đã xác định hậu điều kiện: PID exit, cổng sẵn sàng, lock được giải phóng hay queue drain?
- [ ] Đã tách **dừng process** khỏi **hoàn tất giao dịch nghiệp vụ bên ngoài**?
- [ ] Log phân biệt REQUEST_ACCEPTED, STOPPED_CONFIRMED, TIMED_OUT và UNVERIFIED?
- [ ] Nếu lỗi quyền/thiếu thông tin, đã báo UNVERIFIED thay vì coi là thành công?
- [ ] Đã thử các trường hợp không phản hồi TERM, exit nonzero, SIGKILL, zombie và auto-restart?
- [ ] Đã kiểm tra trên OS, shell, phiên bản và runner/container thật sự triển khai?
- [ ] Đã đảm bảo ví dụ/test chỉ nhắm **child demo do chính mình tạo**, không nhắm service người khác?

**Ghi nhớ:** `kill` thành công chỉ là **bước gửi yêu cầu**. `kill -0` và `ps` là **các phép quan sát tại một thời điểm**, không phải lời xác nhận process khỏe, đã dừng hay không bị PID reuse. Với child do shell tự tạo, giữ `$!` và dùng `wait` để thu trạng thái khi việc chờ hoàn tất; với process/service ngoài phạm vi đó, dùng **process handle hoặc giao diện supervisor** phù hợp. Trong mọi trường hợp, hãy đặt **deadline**, xử lý tín hiệu ngắt `wait`, phân biệt exit status với thành công nghiệp vụ, và chỉ báo **STOPPED_CONFIRMED** khi có bằng chứng đáp ứng hậu điều kiện thật sự.
