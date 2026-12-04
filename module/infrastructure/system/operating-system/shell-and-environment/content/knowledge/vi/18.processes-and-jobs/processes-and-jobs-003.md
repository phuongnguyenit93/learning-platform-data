# Phân biệt job của shell và tiến trình hệ điều hành

## 1. Vì sao thấy một job không có nghĩa chỉ có một process?

Khi gõ trong Bash:

```bash
sleep 2 &
```

Bạn đã yêu cầu shell chạy một **công việc bất đồng bộ** (*background job*). Bash có thể hiển thị thông báo dạng `[1] 12345`, trong đó `1` là **job number** của phiên shell và `12345` thường là một PID liên quan đến công việc vừa khởi chạy. Nhưng hai con số không phải cùng một định danh.

Khi chạy:

```bash
printf 'a\nb\n' | grep b | wc -l
```

Toàn bộ pipeline có thể được shell coi là **một job** cho mục đích job control, trong khi hệ điều hành có thể tạo **nhiều tiến trình** tương ứng với các lệnh của pipeline. Trong các shell nhất định, một số builtin ở pipeline có thể được thực thi ở subshell hoặc bằng cơ chế tối ưu khác. Không thể suy số process chỉ từ số job.

Trong PowerShell, `Start-Job` lại tạo một **PowerShell job object** để quản lý công việc chạy nền. `Get-Job` theo dõi đối tượng quản lý đó, còn `Get-Process` liệt kê các **tiến trình hệ điều hành**. Một PowerShell job có thể có một process riêng, dùng thread/runspace trong cùng process, hoặc đại diện một tác vụ remote, tùy loại job.

Bài thuộc chương **Tiến trình và tác vụ** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ dòng lệnh qua shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát; thực hành script, kiểm soát tiến trình, PATH và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

**Mục tiêu sau bài học:**

1. Giải thích khác biệt giữa **job ID**, **PID**, **PPID**, **process group** và **shell session**.
2. Phân biệt foreground job, background job, suspended job và một tiến trình còn sống.
3. Dùng `jobs`, `fg`, `bg`, `wait` và `$!` của Bash đúng phạm vi.
4. Hiểu job control trong shell tương tác khác xử lý bất đồng bộ của script.
5. Dùng `Start-Job`, `Get-Job`, `Wait-Job`, `Receive-Job` khác `Get-Process`, `Start-Process` và `Stop-Process`.
6. Kiểm tra mã thoát, lưu output và dọn tài nguyên khi công việc kết thúc.
7. Tránh nhầm job với cơ chế chạy tác vụ bền vững như service manager hoặc scheduler.

## 2. Từ vựng nền tảng: các định danh không thể hoán đổi

| Khái niệm | Chủ thể quản lý | Vai trò |
|---|---|---|
| **Process** | Nhân hệ điều hành | Một thực thể thực thi với không gian địa chỉ, tài nguyên, định danh PID |
| **PID** | Hệ điều hành / PID namespace | Định danh process tại một thời điểm trong một không gian PID |
| **PPID** | Hệ điều hành | PID của process cha theo quan hệ đang được ghi nhận |
| **Process group (PGID)** | Hệ điều hành kiểu POSIX | Nhóm process phục vụ signal và terminal job control |
| **Session (SID)** | Hệ điều hành kiểu POSIX | Phạm vi liên kết các process group, liên quan controlling terminal |
| **Shell job** | Shell đang chạy | Mục công việc mà shell theo dõi; thường là một pipeline/command list |
| **Job number** | Shell tương tác | Chỉ số cục bộ như `[1]`, dùng bằng jobspec `%1` |
| **PowerShell job object** | PowerShell job subsystem | Bản ghi tác vụ với Id, State, output/error buffers và metadata |
| **OS service / scheduled task** | Service manager / scheduler | Cơ chế vận hành dài hạn ngoài vòng đời một phiên shell |

**PID không phải job number.** Trong Bash, `%1` thường có nghĩa “job số 1 của shell hiện tại”; `12345` là PID ở tầng OS. Ở một shell khác, `%1` có thể trỏ tới job hoàn toàn khác, hoặc không tồn tại.

**PowerShell job Id không phải PID.** `(Get-Job).Id` là mã của hệ thống job PowerShell, không phải ID của process được `Get-Process` dùng.

## 3. Process hệ điều hành thực chất là gì?

Một **process** thường có:

- PID, quyền truy cập, thông tin user/account và trạng thái điều phối CPU.
- Không gian địa chỉ và bộ nhớ tiến trình (hoặc tài nguyên chia sẻ theo mô hình OS).
- Các handle/file descriptor đang mở và môi trường được truyền vào khi khởi tạo.
- Các thread thực thi, có thể nhiều hơn một.
- Quan hệ với parent process và cơ chế kết thúc/thu trạng thái.

Trên Unix, nhiều process được tạo bằng những cơ chế như `fork`/`exec` hoặc API tương đương; trên Windows thường qua process-creation APIs. **Shell chỉ là một process trong số đó**; shell có thể yêu cầu OS khởi tạo và theo dõi process con, nhưng không sở hữu toàn bộ hệ thống process.

Một process có thể tiếp tục chạy khi shell đã mất khả năng theo dõi nó, tùy tín hiệu, handle, phiên, chính sách OS và tác vụ được khởi chạy thế nào. Ngược lại, shell vẫn có thể còn mục job báo `Done` cho một công việc **đã kết thúc**, trước khi thông báo được dọn khỏi bảng job.

### Đừng nhầm process với thread

Một process có thể chứa nhiều thread. Đổi từ chạy một process sang chạy một thread không phải thay đổi tên gọi: các thread thường chia sẻ không gian bộ nhớ của process và có rủi ro đồng bộ hóa khác. Điều này quan trọng khi so `Start-Job` với `Start-ThreadJob` trong PowerShell.

## 4. Shell job là bản ghi điều phối của shell

Trong Bash tương tác có **job control** bật, shell tổ chức các command/pipeline thành job, quản lý trạng thái như:

- **Running:** công việc đang được thực thi hoặc được phép tiếp tục.
- **Stopped:** công việc bị tạm dừng, thường do tín hiệu từ terminal.
- **Done:** shell đã ghi nhận công việc hoàn tất.

Job table thuộc **phiên shell cụ thể** và có vòng đời của nó. Khi chạy `jobs`, shell hỏi dữ liệu mình theo dõi; nó **không quét toàn bộ process trên máy**.

Ví dụ hai cửa sổ terminal A và B:

- A khởi chạy `sleep 30 &` và thấy job `[1]`.
- B gọi `jobs` có thể không thấy job của A.
- B có thể thấy process `sleep` qua `ps` nếu hệ điều hành cho phép.
- A gọi `fg %1`, nhưng B không thể `fg %1` để chiếm job của A chỉ vì cùng dùng Bash.

Một jobspec của Bash là **tham chiếu tới mục job trong shell**, không phải định danh toàn cục.

## 5. Bản đồ quan hệ: job, pipeline và process

```mermaid
flowchart TD
    T["Terminal / host"] --> S["Bash shell: PID 4000"]
    S --> J["Job table: job %1"]
    J --> G["POSIX process group: PGID 4100"]
    G --> P1["Process: producer PID 4100"]
    G --> P2["Process: filter PID 4101"]
    G --> P3["Process: consumer PID 4102"]
    S --> F["Một lệnh foreground khác"]
    F --> P4["Process PID 4200"]
```

Các số chỉ **minh họa**, không phải PID thực tế. Trong mô hình job control POSIX điển hình, pipeline có thể thuộc **một process group**, còn process group có thể chứa nhiều PID. Cách shell tạo process cho builtin, function và lệnh ngoài phụ thuộc shell và ngữ cảnh.

**Điểm phân biệt quan trọng:**

- **Một shell job** có thể ứng với nhiều OS processes.
- **Một OS process** không nhất thiết nằm trong một job mà shell hiện tại còn theo dõi.
- **Một job number** chỉ có ý nghĩa trong bảng job của shell đang dùng.
- **PGID** giúp OS/terminal gửi tín hiệu tới cả nhóm, không phải synonym của job number.

## 6. Foreground và background nói về quyền điều khiển phiên shell

Trong Bash:

```bash
sleep 1
```

Lệnh chạy **foreground**: shell thường đợi lệnh hoàn tất trước khi nhận tiếp lệnh tương tác. Với job control, terminal xác định foreground process group để điều phối nhập và tín hiệu từ bàn phím.

```bash
sleep 1 &
```

Dấu `&` ở cuối yêu cầu chạy **bất đồng bộ**. Shell có thể trả prompt ngay, trong khi process tiếp tục.

| Thuộc tính | Foreground job | Background job |
|---|---|---|
| Shell có chờ ngay không? | Thường có | Không chờ ngay lúc khởi chạy |
| Job có thể dùng CPU? | Có | Có |
| Nhập từ terminal | Thường được nhận nếu có controlling terminal | Có thể bị chặn/tạm dừng khi đọc terminal trong job control |
| Terminal Ctrl-C | Thường gửi tới foreground process group | Không tự nhắm vào background job |
| Chờ hoàn tất tường minh | Shell chờ trong foreground | Dùng `wait` theo job/PID phù hợp |

**Background không có nghĩa “process ưu tiên thấp”.** `&` không tự giảm CPU priority, memory usage hoặc I/O impact. Nếu muốn thay đổi ưu tiên, cần cơ chế riêng như `nice` trên hệ hỗ trợ và phải hiểu quyền hạn/rủi ro.

**Background cũng không đồng nghĩa “process đã tách khỏi terminal vĩnh viễn”.** Khi phiên kết thúc, tín hiệu, handle và chính sách shell vẫn có thể tác động đến công việc.

## 7. Bash: tạo một job nền rồi lấy PID bằng `$!`

Một bài kiểm tra an toàn, ngắn:

```bash
sleep 2 &
child_pid=$!

printf 'PID được shell ghi nhận: %s\n' "$child_pid"
jobs -l

wait "$child_pid"
child_status=$?
printf 'Status khi job kết thúc: %s\n' "$child_status"
```

**Đọc theo thứ tự:**

1. `sleep 2 &` khởi chạy command bất đồng bộ.
2. `$!` là PID liên quan tới **asynchronous pipeline/job vừa khởi chạy**, thường là PID của process `sleep` ở ví dụ một lệnh.
3. `jobs -l` xem bảng công việc của **shell hiện tại** với thông tin PID nếu shell hỗ trợ.
4. `wait "$child_pid"` đợi job/process child thích hợp và thu status.
5. `$?` sau `wait` là status của **lệnh wait** theo quy tắc Bash, thông thường phản ánh kết quả command được chờ.

`$!` **không phải định danh vĩnh viễn**. Nó có thể bị thay bởi lần khởi chạy bất đồng bộ tiếp theo, và PID có thể được OS tái sử dụng sau khi process kết thúc. Hãy lưu PID ngay khi tạo, không dựng lại bằng `ps | grep` theo tên lệnh.

## 8. Job number và jobspec của Bash

Trong một phiên Bash tương tác có job control:

```bash
sleep 10 &
jobs
jobs -l
jobs -p
```

Output có thể có dạng (các số là ví dụ, thay đổi theo phiên):

```text
[1]+  Running   sleep 10 &
[1]+  12345 Running sleep 10 &
```

`jobs` liệt kê công việc do Bash quản lý. `jobs -l` có thể hiển thị PID; `jobs -p` in những PID/định danh nhóm được shell dùng để mô tả job theo triển khai. Không giả định thông tin này luôn là PID của **mọi** process thuộc job.

Một số jobspec thường gặp:

| Jobspec | Ý nghĩa trong Bash tương tác |
|---|---|
| `%1` | Job có số 1 trong bảng job hiện tại |
| `%2` | Job có số 2 |
| `%%` hoặc `%+` | Job được coi là *current job* |
| `%-` | *Previous job* |
| `%?chuoi` | Job có phần command chứa chuỗi theo quy tắc Bash |

Ký hiệu `%1` không phải `PID=1`. Các số job có thể được tái sử dụng và biến mất khi job hoàn thành/được dọn. **Không lưu jobspec `%1` vào cấu hình để quản lý qua nhiều phiên shell.**

## 9. Một pipeline có thể là một job nhưng nhiều process

Trong Bash:

```bash
printf 'alpha\nbeta\n' | grep -F beta | wc -l
```

Pipeline trên nối stdout của từng thành phần vào stdin thành phần kế tiếp. Trong mô hình Unix thông dụng, có thể có nhiều process; với builtin `printf`, shell còn có lựa chọn chạy nó trong môi trường con.

Thử một pipeline nền không tác động file:

```bash
sleep 2 | cat &
pipeline_last_pid=$!

jobs -l
wait "$pipeline_last_pid"
status=$?

printf 'Wait returned status=%s\n' "$status"
```

`$!` ở pipeline bất đồng bộ thường là PID của **lệnh cuối trong pipeline** theo Bash; nó không phải danh sách mọi PID và không phải “job number”. `cat` trong ví dụ có thể chờ EOF từ `sleep`, sau đó thoát bình thường.

**Không dùng một PID của pipeline làm đại diện chắc chắn cho toàn bộ cây process.** Khi cần tín hiệu tới mọi thành phần, cần hiểu process group/job control hoặc quản lý nhiều process theo API, không đơn giản gọi `kill` trên một PID bất kỳ.

### Pipeline status cũng có thể che lỗi

Trong Bash mặc định, status pipeline thường là status của thành phần cuối; `pipefail` thay đổi quy tắc tổng hợp. Dùng `PIPESTATUS` để xem status từng thành phần sau pipeline **được thực thi foreground** và chụp ngay. Với pipeline chạy nền, `wait` và chính sách Bash mới là điểm cần kiểm tra, không suy mọi exit code từ lệnh consumer cuối.

## 10. Job control trong Bash tương tác khác shell script

**Job control** là tập chức năng điều phối foreground/background/stopped jobs gắn với terminal. Trong Bash tương tác có terminal điều khiển, job control thường được bật mặc định. Trong script Bash **không tương tác**, job control thường không được bật.

Điều này tạo khác biệt:

- Script vẫn có thể chạy `command &` và `wait` để điều phối công việc bất đồng bộ.
- `fg` và `bg` phụ thuộc job-control environment; không thể mặc định khả dụng trong job chạy dưới cron, CI, container không TTY hoặc shell bị tắt monitor mode.
- Job table và thông báo hoàn thành giữa interactive/script không nhất thiết cùng cách hiển thị.
- Thao tác phát Ctrl-Z cần terminal và foreground job phù hợp; không mô phỏng nó bằng một file hay chuỗi ký tự gửi stdin.

Kiểm tra trong Bash:

```bash
printf 'Bash version: %s\n' "$BASH_VERSION"
set -o | grep '^monitor'
```

`monitor` cho biết tùy chọn job control (tương đương `set -m` trong Bash). Không bật monitor mode trong script chỉ để “ép `fg` chạy được”; cách ấy ảnh hưởng process group và signal behavior, không phải giải pháp tổng quát.

**Dành cho script:** xem `&` + `wait` như cơ chế chờ child jobs; dành cho phiên tương tác có TTY mới dùng `jobs`/`fg`/`bg` để điều khiển terminal.

## 11. Ctrl-C, Ctrl-Z, `fg` và `bg`: bốn tác động khác nhau

Trong phiên Bash tương tác có job control:

- **Ctrl-C** thường khiến terminal gửi `SIGINT` tới **foreground process group**.
- **Ctrl-Z** thường gửi `SIGTSTP` để yêu cầu tạm dừng foreground process group.
- `bg %1` yêu cầu job đang dừng tiếp tục chạy **background**.
- `fg %1` đưa job trở lại **foreground**, cho terminal tiếp tục tương tác phù hợp.

Ví dụ thao tác bằng tay, **không phải khối lệnh chạy tự động**:

```text
bash$ sleep 30
    [nhấn Ctrl-Z nếu môi trường hỗ trợ]
bash$ jobs
    [xác định jobspec của tác vụ đang Stopped]
bash$ bg %1
    [ví dụ, thay %1 bằng jobspec thực tế]
bash$ fg %1
    [đưa trở lại foreground, có thể nhấn Ctrl-C để kết thúc]
```

Một số lệnh bỏ qua tín hiệu, dùng terminal khác, không có TTY hoặc đã kết thúc nên hành vi sẽ khác. Không thử `fg %1` mù quáng nếu `%1` trỏ tới công việc khác.

**Stopped không có nghĩa đã hoàn thành.** Một process đang stopped vẫn tồn tại và giữ tài nguyên; không giống một job ở trạng thái Done/Completed.

## 12. `wait`: chờ tiến trình con, không phải danh sách process toàn máy

Bash có builtin `wait` để đợi các child/job mà **shell hiện tại** có quyền chờ:

```bash
sleep 1 &
first=$!

sleep 2 &
second=$!

wait "$first"
first_code=$?

wait "$second"
second_code=$?

printf 'first=%s; second=%s\n' "$first_code" "$second_code"
```

Hai công việc được khởi chạy bất đồng bộ; các lệnh `wait` thu trạng thái của từng job theo PID đã lưu. **Đừng gọi `wait 12345` để chờ process bất kỳ của hệ thống:** shell chỉ có thể chờ những child/job mà nó quản lý theo quy tắc của mình.

`wait` không có tham số trong Bash thường chờ các background jobs còn lại mà shell biết, nhưng trạng thái trả về khác cách bạn chờ **một** job cụ thể; nếu ứng dụng cần kiểm tra lỗi từng child, phải lưu ID và thu từng status.

### Khi nào dùng `wait -n`?

Một số phiên bản Bash có `wait -n` để chờ *một* child/job hoàn thành tiếp theo. Đây là tính năng Bash có điều kiện phiên bản, không phải cú pháp POSIX `sh` portable. Với script cần hỗ trợ nhiều shell/OS, dùng `wait` trên PID đã lưu hoặc một API điều phối được đặc tả rõ.

## 13. Status sau `wait`: phân biệt khởi chạy được và chạy thành công

Một background command có thể **được khởi chạy** nhưng cuối cùng trả lỗi:

```bash
(
  sleep 1
  exit 7
) &
child_pid=$!

printf 'Đã khởi chạy PID=%s\n' "$child_pid"
wait "$child_pid"
child_status=$?

printf 'Child status=%s\n' "$child_status"
```

Trong Bash thông thường, status sau `wait` là `7`. `&` không có nghĩa “command thành công”, chỉ có nghĩa “khởi chạy không đồng bộ” tại thời điểm đó.

Khi child bị dừng hoặc kết thúc do tín hiệu, cách Bash biểu diễn exit/wait status có thể dùng các số lớn hơn 128 theo quy ước shell. Không tự suy một mã cụ thể luôn bằng `128 + signal number` trên mọi shell/platform; hãy xem shell và công cụ đích.

**Nếu gọi nhiều job trong vòng lặp**, phải tổng hợp lỗi từng job. Chỉ lệnh `wait` cuối cùng thành công không chứng minh tất cả background jobs đã thành công.

## 14. `$!`, `$$`, `BASHPID` và `PPID` đo những điều khác nhau

Trong Bash:

| Biến / cú pháp | Ý nghĩa thường gặp |
|---|---|
| `$!` | PID liên quan job/pipeline bất đồng bộ gần nhất |
| `$$` | PID của shell gốc trong một số ngữ cảnh Bash; có thể không đổi trong subshell `(...)` |
| `$BASHPID` | PID của tiến trình Bash đang thực thi, kể cả subshell |
| `$PPID` | PID của parent process được Bash cung cấp trong môi trường hiện tại |
| `$?` | Status số của command vừa hoàn thành |

Ví dụ chỉ quan sát:

```bash
printf 'Outside: $$=%s BASHPID=%s PPID=%s\n' "$$" "$BASHPID" "$PPID"

(
  printf 'Subshell: $$=%s BASHPID=%s PPID=%s\n' "$$" "$BASHPID" "$PPID"
)

sleep 1 &
child_pid=$!
printf 'Async child PID=%s\n' "$child_pid"
wait "$child_pid"
```

`$$` không phải cách đáng tin cậy để lấy PID của **mọi** process được tạo ở subshell hay stage pipeline. Khi cần định danh job/process riêng, dùng ID do công cụ quản lý trả về hoặc API process, không tự suy từ chuỗi lệnh.

## 15. `ps` quan sát process; `jobs` quan sát shell job

Trên Linux/macOS có công cụ `ps`, bạn có thể quan sát process đang sống:

```bash
sleep 3 &
pid=$!

printf '%s\n' '--- Job table của Bash ---'
jobs -l

printf '%s\n' '--- Process do hệ điều hành quan sát ---'
ps -p "$pid" -o pid,ppid,stat,comm

wait "$pid"
```

Tên cột/format cụ thể của `ps` có thể khác GNU/Linux và BSD/macOS. `STAT` biểu diễn trạng thái process theo quy tắc của OS/tool; nó **không phải** cùng bảng trạng thái `Running/Stopped/Done` của `jobs`.

| Muốn biết | Dùng gì? | Giới hạn |
|---|---|---|
| Shell hiện tại còn theo dõi job nào? | Bash `jobs` | Không liệt kê job của shell khác |
| Job number nào đang Running/Stopped? | Bash `jobs -l` | Job ID chỉ có ý nghĩa cục bộ |
| PID cụ thể có còn được OS liệt kê? | `ps -p PID` | Snapshot có thể lỗi thời ngay sau lệnh |
| Process thuộc user hiện tại? | `ps`/monitor hệ điều hành | Phụ thuộc quyền và namespace |
| Job đã trả exit status nào? | Bash `wait PID/jobspec` khi có thể | Chỉ chờ child/job của shell tương ứng |

Không dùng `ps | grep sleep` để suy ngược chắc chắn PID của **job vừa khởi chạy**: có thể có nhiều process trùng tên, dòng grep tự khớp, process kết thúc trong lúc đọc và PID được tái sử dụng.

## 16. Process group và tín hiệu không đồng nghĩa “kill một PID”

Trong Unix, tín hiệu thường được gửi tới **một process** hoặc **một process group**, tùy cú pháp/API:

- `kill -TERM PID` thường gửi `SIGTERM` tới process mang PID đó.
- Trong shell có job control, `kill %1` (khi jobspec hợp lệ) có thể nhắm tới **job/process group** theo xử lý của shell.
- POSIX có API gửi signal tới process group; đó không phải lời khuyên tùy tiện ghép dấu trừ trước một PID.

`SIGTERM` là yêu cầu kết thúc có thể được xử lý hoặc bỏ qua; `SIGKILL` trên Unix không thể bị bắt, nhưng khiến ứng dụng không có cơ hội dọn dẹp.

**Không chạy những câu lệnh thiếu xác minh ownership:**

```bash
# Các ví dụ nguy hiểm, chỉ để nhận diện:
# kill -9 12345
# kill -TERM -12345
# pkill -f 'chuỗi quá rộng'
```

Chúng có thể tác động tới process khác hoặc cả nhóm ngoài ý định. Cần xác định ID vừa tạo, phạm vi group, quyền và nguy cơ PID reuse trước khi gửi signal.

Trên hệ POSIX có controlling terminal, Ctrl-C/Ctrl-Z thường tác động tới **foreground process group**, không phải mọi background jobs của user.

## 17. `trap` giúp dọn child do chính script tạo

Một script quản lý child cần dọn dẹp khi scope kết thúc trước khi tác vụ hoàn tất:

```bash
(
  child=''

  cleanup() {
    if [[ -n $child ]]; then
      kill -TERM "$child" 2>/dev/null || :
      wait "$child" 2>/dev/null || :
      child=''
    fi
  }

  trap cleanup EXIT

  sleep 2 &
  child=$!

  wait "$child"
  code=$?
  child=''

  printf 'Child kết thúc với status=%s\n' "$code"
)
```

Tất cả nằm trong subshell nên `trap` không thay cấu hình shell cha. `cleanup` chỉ gửi tín hiệu tới PID của child được tạo trong bài, không quét tên process hoặc xóa file. Sau `wait` hoàn tất bình thường, biến `child` được xóa để trap không gửi signal nữa.

Đây không phải cơ chế hoàn hảo trước mọi signal, PID reuse, lỗi OS hoặc grandchildren; `SIGKILL` chẳng hạn không thể bị bắt để cleanup. Với nhiều child, cần lưu danh sách ID và kiểm tra từng trạng thái. Dừng parent **không bảo đảm** mọi process con/cháu đều bị dừng.

## 18. Process kết thúc: exit code, signal và job status

Process có thể kết thúc do trả mã bình thường, nhận tín hiệu, lỗi không thể phục hồi, hoặc không tạo được ngay từ đầu. Shell có thể báo `Done`, `Exit 7` hoặc `Terminated`, nhưng đó là **mô tả của shell**, không phải một định dạng API thống nhất.

```bash
(
  exit 7
) &
pid=$!

wait "$pid"
status=$?

if (( status == 0 )); then
  printf 'Child thành công\n'
else
  printf 'Child không thành công: status=%s\n' "$status" >&2
fi
```

Trong Bash, status chờ child bình thường là 7. Nếu child kết thúc do signal, shell có thể biểu diễn status lớn hơn 128; **không giải mã mã cụ thể trên mọi shell bằng một công thức cố định mà chưa kiểm tra**.

Sau khi process đã hoàn tất và được OS thu trạng thái, PID có thể được tái sử dụng. Một file chỉ lưu PID không đủ chứng minh **cùng process** vẫn sống; audit dài hạn nên có start time, executable, owner và một job/request ID cấp ứng dụng.

## 19. `disown`, `nohup`, `setsid` và terminal multiplexer

| Cơ chế | Mục đích chính | Không bảo đảm |
|---|---|---|
| Bash `disown` | Bỏ/đánh dấu job trong bảng Bash | Không biến process thành OS service |
| `nohup command` | Bỏ qua `SIGHUP` theo tiện ích Unix | Không tồn tại qua reboot; không tự restart |
| `setsid`/tạo session mới | Tách process khỏi session/controlling terminal theo POSIX | Không giám sát hoặc quản lý logs |
| `tmux`/`screen` | Duy trì môi trường terminal sau khi client rời | Không chống host reboot |
| Service manager / scheduler | Theo dõi, khởi chạy/restart theo policy | Vẫn cần cấu hình quyền và ứng dụng phù hợp |

`disown` không xóa OS process; sau khi job bị loại khỏi bảng shell, process có thể còn chạy nhưng không còn trong `jobs`. Nó cũng có thể chết vì đóng luồng I/O, tín hiệu khác hoặc lỗi riêng.

`nohup` không bảo đảm các file descriptor đã được quản lý đúng, và `setsid` dưới dạng tiện ích dòng lệnh không nhất thiết có trên mọi Unix/macOS. **Tác vụ quan trọng, dài hạn** nên dùng supervisor/service manager/scheduler thay vì một dấu `&` hoặc `nohup`.

## 20. Vòng đời job và vòng đời process không trùng nhau

Những tình huống khác nhau:

- **Shell còn chạy, job đang Running:** `jobs` biết job, OS có thể thấy process.
- **Job đã Done:** shell có thể còn giữ bản ghi hoàn tất, nhưng OS process tương ứng đã kết thúc.
- **Shell mới, process cũ còn sống:** `jobs` ở shell mới không thấy job; `ps` có thể thấy process nếu quyền cho phép.
- **Process đã kết thúc:** PID có thể tái sử dụng, job table có thể đã dọn mục.
- **Host reboot:** không còn process đang chạy trước reboot; scheduler/service manager có thể tạo lần chạy mới.

**Tác vụ nghiệp vụ** như “đồng bộ báo cáo hằng ngày” có thể trải qua nhiều lần chạy process hoặc nhiều lần retry. Không dùng PID làm định danh nghiệp vụ bền vững, mà nên có job/request ID của ứng dụng và metadata trạng thái.

## 21. Orphan và zombie không phải trạng thái shell job

Trên POSIX:

- **Orphan process** vẫn sống nhưng parent ban đầu đã kết thúc, thường được hệ điều hành reparent tới một process như init/subreaper theo namespace.
- **Zombie process** đã kết thúc nhưng parent chưa thu `wait` status; nó không còn thực thi tác vụ nhưng vẫn có mục trong process table chờ được reap.

Hai trạng thái này **khác** với Bash job Running/Stopped/Done. Một process zombie không phải job đang “ngủ”, và process orphan không tự xuất hiện trong `jobs` của một shell mới.

`wait` giúp parent thu trạng thái của child. Trong ứng dụng thực tế, runtime dùng những API quản lý child tương ứng.

**Không cố tình tạo orphan/zombie trên máy đang vận hành** để học job control. Khi điều tra hệ thống, hãy xem process tree, parent/subreaper và cơ chế reaping.

## 22. PID namespace, container và quyền truy cập

Trong container, PID mà process thấy bên trong **có thể khác** PID nhìn từ host. `ps` và các lệnh quan sát process còn phụ thuộc quyền và phạm vi namespace:

- PID `1` trong container không phải lúc nào là PID 1 của host.
- Process ở namespace khác có thể không nhìn thấy nhau.
- Một PID từ log môi trường A không phải mục tiêu hợp lệ để gửi signal ở môi trường B.
- PID 1 trong container có thể có trách nhiệm về forwarding signals và reaping children tùy cấu hình.

Không lấy PID làm ID toàn cục của một tác vụ chạy trên nhiều máy/container. Dùng định danh nghiệp vụ độc lập và metadata có kiểm soát. Trong production, chọn init/reaper và trình điều phối phù hợp nếu ứng dụng có nhiều child processes.

## 23. PowerShell job là một đối tượng quản lý tác vụ

Trong PowerShell, hệ thống **background jobs** theo dõi công việc bất đồng bộ:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Milliseconds 300
    'Hoàn thành.'
}

$job | Select-Object Id, Name, State
```

`$job` là một **job object** với `Id`, `Name`, `State` và metadata. `Id` này **không phải PID**. `Get-Job` xem job được PowerShell quản lý; `Get-Process` xem OS process.

`Start-Job` local thường thực thi bằng một PowerShell worker process khác, nhưng **không phải mọi PowerShell job** đều tạo process riêng: thread job chạy trong cùng process qua runspace khác, còn remote job có thể điều phối lệnh ở máy khác.

Ví dụ mới **khởi tạo** tác vụ; chưa chờ/thu output hoặc bảo đảm kết quả đã thành công. Phần tiếp theo minh họa vòng đời đầy đủ.

## 24. `Start-Job`, `Wait-Job`, `Receive-Job`, `Remove-Job`

Mẫu có thể chạy trên Windows PowerShell 5.1 và PowerShell 7+ khi local jobs được hỗ trợ:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Milliseconds 250
    [pscustomobject]@{
        Result = 42
        Message = 'Done'
    }
}

try {
    $null = Wait-Job -Job $job

    $job | Select-Object Id, State
    $output = @(Receive-Job -Job $job)

    foreach ($item in $output) {
        Write-Output ("Result={0}; Message={1}" -f $item.Result, $item.Message)
    }
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

1. `Start-Job` trả object điều phối, không trả trực tiếp kết quả của script block.
2. `Wait-Job` chờ trạng thái kết thúc, **không tự bảo đảm kết quả nghiệp vụ đúng**.
3. `Receive-Job` nhận output/error records đã được job lưu.
4. `Remove-Job` xóa job record sau khi đã xử lý.

Cần kiểm tra `State` (như Running/Completed/Failed/Stopped), error và schema output. Job `Completed` vẫn có thể tạo dữ liệu không hợp lệ; job `Failed` cần được xử lý theo error contract.

Nếu code thoát khỏi khối `try` khi job còn Running, `Remove-Job` không có `-Force` có thể từ chối xóa; script sản xuất cần quyết định `Stop-Job`/`Wait-Job` và cleanup an toàn, không dùng force bừa bãi.

## 25. `Get-Job` khác `Get-Process`

```powershell
# PowerShell jobs do phiên hiện tại quản lý:
Get-Job | Select-Object Id, Name, State

# OS process của PowerShell hiện tại:
Get-Process -Id $PID |
    Select-Object Id, ProcessName, StartTime
```

Một job Completed có thể vẫn xuất hiện qua `Get-Job` dù worker process đã kết thúc. Ngược lại, một process được `Start-Process` khởi chạy có thể xuất hiện trong `Get-Process` nhưng không có job object nào trong `Get-Job`.

| Câu hỏi | PowerShell cmdlet | Không nên suy |
|---|---|---|
| Job ID, trạng thái | `Get-Job` | Job Id là PID |
| Chờ job kết thúc | `Wait-Job` | Đã chờ là chắc thành công |
| Thu output và errors | `Receive-Job` | Đó là stdout native nguyên byte |
| Xem OS process | `Get-Process` | Mỗi process có PowerShell job |
| Mã thoát OS process | `Process.ExitCode` hoặc `$LASTEXITCODE` theo cách gọi | Mọi process code nằm trong Get-Job |

`Receive-Job` có thể tiêu thụ output đã thu; `-Keep` cho phép giữ theo semantics của job. Không xem job repository như kho lưu trữ kết quả bền vững qua các phiên. Muốn giữ lâu, xuất artifact có schema và quyền rõ ràng.

## 26. `Start-Job` tách scope, môi trường và process

Một local background job của `Start-Job` thường có process/runspace khác, nên không tự nhận biến local từ phiên cha và không tự thay đổi biến của caller.

Truyền input có chủ đích:

```powershell
$label = 'report'

$job = Start-Job -ArgumentList $label -ScriptBlock {
    param($incomingLabel)

    [pscustomobject]@{
        Label = $incomingLabel
        WorkerPid = $PID
    }
}

try {
    $null = Wait-Job -Job $job
    $result = Receive-Job -Job $job

    Write-Output "Label=$($result.Label)"
    Write-Output "Worker PID=$($result.WorkerPid)"
    Write-Output "Caller PID=$PID"
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

`Start-Job` local thông thường có WorkerPid khác caller PID; nhưng worker có thể đã kết thúc trước lúc caller nhận output. **Một PID được ghi trong kết quả không chứng minh process vẫn đang sống**.

### Serialization là một ranh giới quan trọng

Output từ job ngoài process có thể đi qua serialization/deserialization, nên object ở caller có thuộc tính dữ liệu mà không giữ nguyên identity, handle hoặc mọi phương thức của object gốc. Với dữ liệu trao đổi giữa các process, ưu tiên kiểu đơn giản hoặc schema rõ ràng; đừng trả live resources rồi kỳ vọng dùng nguyên vẹn ở phiên cha.

## 27. Thread job và remote job chứng minh job không đồng nghĩa PID

| Loại PowerShell job | Mô hình thực thi thường gặp | Điều cần chú ý |
|---|---|---|
| Local `Start-Job` | PowerShell worker process khác | Scope, output serialization và process lifetime |
| `Start-ThreadJob` | Runspace/thread khác trong cùng process | Không có một OS PID riêng cho từng thread job |
| Remote job như `Invoke-Command -AsJob` | Host remote nếu remoting đã cấu hình | Client không tự nhìn thấy process remote qua Get-Process |
| Job do module/job adapter cung cấp | Phụ thuộc triển khai | Không có quan hệ 1:1 chắc chắn với PID |

`Start-ThreadJob` thường có trong PowerShell 7+, nhưng Windows PowerShell 5.1 có thể phải cài module `ThreadJob`. Kiểm tra khả năng hỗ trợ:

```powershell
Get-Command Start-ThreadJob -ErrorAction SilentlyContinue |
    Select-Object Name, Source
```

Một **thread job** chia sẻ process với caller nhưng dùng runspace khác. Khi các task thao tác đối tượng hoặc trạng thái dùng chung, phải xem xét race condition, synchronization và thread safety. Dừng thread job **không** đồng nghĩa kết thúc toàn bộ process PowerShell.

Với remote job, job object trên client có thể đại diện các child jobs trên server; OS process của worker nằm ở host khác. Đừng gửi PID local tới server rồi giả định nó chỉ đến cùng tác vụ.

## 28. Dấu `&` trong Bash, PowerShell và `cmd.exe` không luôn cùng nghĩa

Trong Bash, `&` ở sau lệnh có thể tạo asynchronous job:

```bash
sleep 1 &
```

Trong PowerShell, `&` ở **trước** tên lệnh/biểu thức là **call operator**:

```powershell
$commandName = 'Get-Date'
& $commandName
```

Lời gọi này thông thường đồng bộ, không tự tạo background job. PowerShell 7+ còn có background operator `&` ở **cuối pipeline**, có thể tạo job khi cú pháp được phiên bản hỗ trợ:

```powershell
# Dành cho PowerShell 7+ (chỉ minh họa cú pháp):
# Get-Date &
```

Windows PowerShell 5.1 không hỗ trợ kiểu suffix background operator ấy. Trong `cmd.exe`, `&` thường là dấu **phân cách lệnh**, không phải phép chạy nền của Bash.

**Muốn script PowerShell tương thích 5.1/7+**, dùng `Start-Job` (nếu hosting environment hỗ trợ) thay vì phụ thuộc toán tử chỉ có trong phiên bản mới.

## 29. `Get-Process`, `Start-Process` và `Stop-Process` tác động lên OS processes

```powershell
# Quan sát process PowerShell hiện tại, không dừng gì:
Get-Process -Id $PID |
    Select-Object Id, ProcessName

Get-Process |
    Select-Object -First 5 Id, ProcessName
```

`Start-Process` yêu cầu OS tạo **process mới**; `-PassThru` có thể trả Process object. Khi dùng `-Wait -PassThru`, có thể lấy thuộc tính `ExitCode` sau khi process hoàn tất:

```powershell
# Mẫu dành cho executable đã được xác minh:
# $process = Start-Process -FilePath $trustedExe -ArgumentList $trustedArgs -Wait -PassThru
# $code = $process.ExitCode
```

`Start-Process -ArgumentList` có quy tắc ghép và quote riêng; không tự bảo đảm giữ nguyên từng ranh giới argv chỉ vì caller truyền một mảng. Nếu executable nhận dấu nháy, chuỗi rỗng và space, phải kiểm tra ở OS/phiên bản đích.

`Stop-Process` nhắm vào **process OS** theo Id hoặc Process object. Nó không phải alias của `Stop-Job`, và có thể dừng ứng dụng không liên quan nếu ID bị nhầm. **Không chạy `Stop-Process -Id $PID` trong phiên đang học**, vì đó chính là PowerShell hiện tại.

## 30. `Stop-Job` khác `Stop-Process` về phạm vi

Có thể dừng một PowerShell job **do chính bài thực hành tạo**:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 2
    'Finished'
}

try {
    Stop-Job -Job $job
    $job | Select-Object Id, State
}
finally {
    $null = Wait-Job -Job $job
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

`Stop-Job` yêu cầu hệ thống job PowerShell dừng công việc, tùy loại job/state/adapter. Nó không có hợp đồng tuyệt đối rằng **mọi native process do script block tự khởi chạy** cũng bị dừng, nhất là grandchildren đã tách rời.

`Stop-Process` yêu cầu dừng một **OS process**. Dùng job Id làm OS PID có thể nhắm tới process không liên quan nếu con số trùng; dùng PID như job Id cũng có thể dừng sai job trong PowerShell.

**Chỉ dừng những tài nguyên do workflow thực sự sở hữu.** Khi cleanup, lưu job object/PID ngay lúc tạo và xác minh trạng thái; không dừng process bằng một tên chung hoặc regex rộng.

## 31. Job `Completed` không bảo đảm command native bên trong trả 0

Một job chạy hết script block và **không ném terminating error** có thể được PowerShell ghi nhận `Completed` dù chương trình native bên trong trả một mã lỗi, nếu script block không kiểm tra mã ấy.

Hãy phân biệt trạng thái quản lý job với **kết quả nghiệp vụ**:

```powershell
$job = Start-Job -ScriptBlock {
    # Ví dụ mô phỏng kết quả của một executable:
    $nativeCode = 7

    [pscustomobject]@{
        NativeExitCode = $nativeCode
        BusinessSuccess = ($nativeCode -eq 0)
    }
}

try {
    $null = Wait-Job -Job $job
    Write-Output "PowerShell job State=$($job.State)"

    $result = Receive-Job -Job $job
    Write-Output "BusinessSuccess=$($result.BusinessSuccess)"
    Write-Output "NativeExitCode=$($result.NativeExitCode)"
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

Đây là mô phỏng **không chạy executable bên ngoài**. Job có thể đạt `Completed` nhưng `BusinessSuccess=False` và `NativeExitCode=7`. Khi thay mô phỏng bằng native call thực tế trong `Start-Job`:

```powershell
# Bên trong script block:
# & $trustedExe @arguments
# $nativeCode = $LASTEXITCODE
# if ($nativeCode -ne 0) {
#     throw "Native command failed with exit code $nativeCode"
# }
```

Nếu muốn báo lỗi job bằng `throw`, caller vẫn cần cơ chế lưu mã native cụ thể khi nghiệp vụ phải phân loại nhiều lỗi. `Receive-Job` có thể trả error records và `Job.State` có thể là `Failed`; không suy rằng status PowerShell và numeric exit code tự đồng bộ.

## 32. State của PowerShell job và trạng thái của OS process khác nhau

Những PowerShell job states thường gặp gồm:

| Job state | Ý nghĩa quản lý công việc | Không suy ra |
|---|---|---|
| `NotStarted` | Job chưa bắt đầu thực thi | OS process chắc chắn chưa tồn tại trong mọi adapter |
| `Running` | Job đang được theo dõi là chạy | Mỗi job có process riêng |
| `Completed` | Script block/job đã hoàn thành theo job subsystem | Output hợp lệ hoặc exit code native bằng 0 |
| `Failed` | Job thất bại theo cơ chế lỗi của PowerShell | Một mã native cụ thể nếu chưa kiểm tra |
| `Stopped` | Job đã bị yêu cầu/ngừng thực thi | Mọi child/grandchild OS process đều chết |
| `Blocked`/`Disconnected` hoặc trạng thái khác | Phụ thuộc loại job/remote adapter | Cùng nghĩa với POSIX process `Stopped` |

Một OS process có trạng thái như running, sleeping hoặc stopped theo scheduler/kernel; đó là **một trục trạng thái khác**. Không ánh xạ trực tiếp `Job.State='Stopped'` sang tín hiệu `SIGSTOP`, hoặc `'Completed'` sang `'zombie'`.

Để xử lý lỗi PowerShell job, kiểm tra bản ghi lỗi, thông báo chẩn đoán và dữ liệu được job xuất ra. Với native child, dùng `$LASTEXITCODE` hoặc process object `ExitCode` tại đúng scope.

## 33. Output buffering, nhận dữ liệu và bộ nhớ của job

Trong Bash, một background process có thể tiếp tục ghi vào stdout/stderr của terminal nếu chưa redirect; điều đó khiến prompt và log xen kẽ. Với `Start-Job`, output/error của script block thường được **job subsystem thu lại** và caller nhận qua `Receive-Job`.

Hai mô hình khác nhau:

- **Bash `command &`:** công việc có thể vẫn kế thừa stdout/stderr hiện tại, nên dữ liệu xuất có thể xuất hiện trực tiếp và xen kẽ với prompt.
- **PowerShell `Start-Job`:** caller nhận một job object, còn dữ liệu success/error thường nằm trong job streams/buffers để nhận sau.
- **PowerShell `Start-Process`:** là tạo process; cách stdio redirect/console khác với `Start-Job`, phụ thuộc tham số và host.
- **Thread job:** output cũng được quản lý theo job abstraction, nhưng thực thi trong runspace/thread của process chính.

**Cẩn thận với tác vụ sinh output lớn:** buffer job có thể chiếm nhiều bộ nhớ. Đừng dùng job repository như kho lưu trữ log dài hạn. Với dữ liệu lớn, thiết kế stream/file/artifact có giới hạn, schema, rotation và quyền truy cập phù hợp.

`Receive-Job -Keep` cho phép giữ output để xem lại nhưng cũng có thể kéo dài việc giữ dữ liệu trong bộ nhớ. Sau khi xử lý, dọn job record bằng `Remove-Job` theo chính sách.

## 34. Bảng so sánh Bash shell jobs và PowerShell jobs

| Mục tiêu | Bash | PowerShell |
|---|---|---|
| Khởi chạy việc bất đồng bộ | `command &` | `Start-Job -ScriptBlock { ... }` |
| Xem công việc do shell biết | `jobs` | `Get-Job` |
| Định danh nội bộ | Jobspec `%1`, `%+` | Job object `Id` / `InstanceId` |
| Xem process hệ điều hành | `ps` | `Get-Process` |
| Chờ công việc | `wait PID/jobspec` | `Wait-Job` |
| Lấy status số của child | `$?` ngay sau `wait` | Không tự có numeric exit từ `Wait-Job`; cần contract job/native riêng |
| Thu output | stdout/pipe/file theo redirect | `Receive-Job` cho job streams |
| Tạm dừng/tiếp tục tương tác | Ctrl-Z, `bg`, `fg` với job control | Không đồng nhất với `Start-Job`; không có tương đương 1:1 |
| Dừng công việc | Signal/job control khi thuộc ownership | `Stop-Job` cho PowerShell job |
| Dừng process OS | `kill` đúng PID/group theo quyền | `Stop-Process` đúng Process/Id |
| Giữ việc qua thoát phiên | Không bảo đảm chỉ với `&` | Không bảo đảm chỉ với `Start-Job` |
| Chạy lâu dài qua reboot | Service manager/scheduler | OS service/Task Scheduler hoặc nền tảng orchestration |

Các tên lệnh trong bảng phục vụ **ý nghĩa tương ứng**, không phải bản dịch cú pháp từng ký tự. `wait` của Bash gắn với child process/job status; `Wait-Job` của PowerShell gắn với job object/state. Chúng không trả cùng loại dữ liệu.

## 35. Tác vụ cần chạy bền vững: chọn service manager hoặc scheduler

Nếu yêu cầu là “chạy hằng ngày dù không ai đăng nhập”, “tự khởi động lại sau crash” hoặc “khởi động sau reboot”, **shell background job không phải lời giải hoàn chỉnh**.

Những cơ chế thường gặp:

- Linux: systemd service/timer hoặc một service manager/scheduler tương ứng theo bản phân phối.
- macOS: launchd jobs/agents với phạm vi user/system thích hợp.
- Windows: Task Scheduler, Windows Service hoặc nền tảng quản lý tương ứng.
- Container/orchestration: init/reaper, container runtime, Kubernetes Job/CronJob hoặc cơ chế tương đương nếu hệ thống đang sử dụng.
- CI/CD: runner quản lý lifecycle của từng build step và artifact; quy định timeout, retry, cancellation.

Chúng quản lý **công việc nghiệp vụ có vòng đời vượt quá một shell session**. Shell vẫn có thể được dùng làm entrypoint thực thi script, nhưng supervisor/scheduler là chủ thể khởi chạy và theo dõi process.

| Yêu cầu | Cơ chế khởi đầu phù hợp |
|---|---|
| Thử một lệnh trong terminal và tiếp tục gõ | Bash `&` hoặc PowerShell `Start-Job` |
| Điều khiển Ctrl-Z/fg/bg bằng bàn phím | Bash job control với controlling terminal |
| Chạy song song vài child rồi đợi tất cả | Bash `&` + `wait`, hoặc PowerShell jobs |
| Chạy sau đăng xuất/reboot theo lịch | Scheduler/service manager |
| Quản lý restart và logs tập trung | Service manager/orchestrator |
| Phân phối nhiều node/máy | Queue/orchestrator với job/request ID cấp ứng dụng |

Đừng xem `disown`, `nohup` hay `Start-Job` là bảo đảm tự phục hồi, lưu trạng thái bền vững hoặc sống qua việc host mất điện.

## 36. CI và script không tương tác: chờ tất cả, tổng hợp lỗi rõ ràng

Trong CI, người dùng không thể nhấn Ctrl-Z rồi dùng `fg`. Một script thường phải **tạo các child**, ghi nhận ID, chờ kết thúc và **trả status chính xác cho runner**.

Mẫu Bash giới hạn hai tác vụ mô phỏng:

```bash
(
  children=()

  (
    sleep 1
    exit 0
  ) &
  children+=("$!")

  (
    sleep 2
    exit 7
  ) &
  children+=("$!")

  failed=0

  for child in "${children[@]}"; do
    if wait "$child"; then
      printf 'Child %s thành công\n' "$child"
    else
      code=$?
      printf 'Child %s lỗi status=%s\n' "$child" "$code" >&2
      ((failed+=1))
    fi
  done

  printf 'Total failed=%s\n' "$failed"
)
```

Hai child chạy bất đồng bộ. Vòng `wait` có thể chờ tuần tự theo danh sách ID, nhưng cả hai **đã được khởi chạy từ trước**. Kết quả dự kiến: một thành công, một trả lỗi 7.

Đoạn trên không dùng `exit` của shell cha vì là ví dụ thực hành trong subshell. Trong **entrypoint CI thật**, nếu `failed>0`, cần quyết định mã thoát cuối theo policy. Chỉ in dòng lỗi hoặc để một lệnh `printf` cuối cùng thành công có thể khiến CI hiểu sai.

### PowerShell CI tương ứng

Với PowerShell, đợi `Wait-Job` không đủ: phải đọc `State`, thu `Receive-Job`, xem error records hoặc dữ liệu theo schema. Một job Completed có thể chứa một kết quả như `BusinessSuccess=False`, nên entrypoint phải kiểm tra điều kiện nghiệp vụ **trước khi publish artifact**.

## 37. An toàn khi điều khiển process: ownership, race và lệnh động

Các sai lầm phổ biến khi quản lý job/process:

1. **Nhầm job ID với PID:** dùng số `1` của `[1]` làm mục tiêu `kill 1` hoặc `Stop-Process -Id 1`.
2. **Tìm process bằng tên rồi dừng hàng loạt:** có thể ảnh hưởng ứng dụng khác cùng tên.
3. **Dùng PID cũ:** process đã kết thúc và OS có thể tái sử dụng PID.
4. **Giả định dừng parent là dừng mọi grandchildren:** có process con đã tách group/session.
5. **Đưa command do người dùng nhập vào shell evaluator:** `eval`/`Invoke-Expression` với dữ liệu chưa tin cậy gây rủi ro injection.
6. **Dùng `SIGKILL` như bước đầu:** mất cơ hội graceful cleanup và ghi log.
7. **Không kiểm tra exit status sau `wait`/`Receive-Job`:** có thể công bố artifact chưa hoàn chỉnh.
8. **Không giới hạn concurrency:** nhiều background jobs có thể bão hòa CPU, RAM, file descriptors hoặc network.

Thiết kế an toàn: chỉ điều khiển child/job mà workflow tự tạo, lưu object/ID ngay lúc khởi chạy, kiểm tra thời điểm và quyền, dùng timeout rõ, thử graceful stop rồi mới escalation có kiểm soát.

**Không đọc hoặc ghi PID file từ nguồn không tin cậy rồi dùng `kill`/`Stop-Process` ngay**. PID không phải token ủy quyền hoặc định danh bền vững. Trong hệ điều phối thực tế, cần xác thực owner, namespace, executable/start time và phạm vi process/group.

## 38. Bài thực hành A — Bash: một job nền và một OS process

Chỉ sử dụng `sleep`, `jobs` và `ps`; không ghi file và không dừng process lạ:

```bash
(
  sleep 3 &
  child=$!

  printf 'PID đã lưu: %s\n' "$child"
  printf '%s\n' '--- Bash jobs ---'
  jobs -l

  printf '%s\n' '--- OS process snapshot ---'
  ps -p "$child" -o pid,ppid,stat,comm || :

  wait "$child"
  code=$?
  printf 'wait status=%s\n' "$code"
)
```

**Điều cần quan sát:**

- `$!` cung cấp định danh của child bất đồng bộ gần nhất.
- `jobs` quan sát công việc do subshell hiện tại biết tới.
- `ps` quan sát process theo PID trong OS/namespace, nếu nó còn sống khi chụp.
- `wait` đợi và trả status của child. Khi child đã kết thúc, `ps` có thể không thấy process nữa.

Nếu chạy trong môi trường không có `ps` hoặc không hỗ trợ tùy chọn giống ví dụ, chỉ bỏ qua bước `ps` và dùng công cụ giám sát OS tương ứng. **Không suy process đã lỗi** chỉ vì lệnh snapshot chạy sau khi process đã kết thúc.

## 39. Bài thực hành B — Bash: một pipeline nền có nhiều process

```bash
(
  sleep 3 | cat &
  last_pid=$!

  printf 'PID gắn với cuối pipeline: %s\n' "$last_pid"
  jobs -l

  wait "$last_pid"
  code=$?
  printf 'wait status=%s\n' "$code"
)
```

Một pipeline được shell biểu diễn như **một job** cho job control, nhưng thông thường cần nhiều process khi thực thi các thành phần ngoài như `sleep` và `cat`.

`$!` ở đây thường liên quan tới **lệnh cuối pipeline**, không phải danh sách tất cả process hoặc job number. `jobs -l` có thể đưa thông tin nhiều thành phần của job, tùy môi trường.

**Tự kiểm tra:** so với bài A, liệu một mục trong `jobs` có chứng minh chỉ có một PID không? Nếu child `sleep` lỗi nhưng `cat` kết thúc bình thường, việc chỉ nhìn status cuối pipeline có thể che lỗi gì? Hãy nhắc lại ý nghĩa của `pipefail` và sự khác nhau giữa status pipeline foreground với `wait` cho job nền.

## 40. Bài thực hành C — Bash: thu mã của nhiều child

Ví dụ này cho một job hoàn thành bình thường và một job trả lỗi mà không gây tác động hệ thống:

```bash
(
  pids=()

  ( sleep 1; exit 0 ) &
  pids+=("$!")

  ( sleep 2; exit 7 ) &
  pids+=("$!")

  errors=0

  for child in "${pids[@]}"; do
    if wait "$child"; then
      printf 'OK child=%s\n' "$child"
    else
      code=$?
      printf 'ERROR child=%s code=%s\n' "$child" "$code" >&2
      ((errors+=1))
    fi
  done

  printf 'errors=%s\n' "$errors"
)
```

**Kỳ vọng:** hai ID được tạo, child đầu kết thúc 0, child sau kết thúc 7, biến `errors` là 1. Việc tạo hai child trước khi chờ giúp chúng có thể chạy đồng thời; vòng `wait` thu từng kết quả theo danh sách.

**Bẫy cần tránh:** đặt `printf` trước `code=$?` trong nhánh lỗi sẽ làm mất mã gốc. Không chờ một PID bất kỳ chỉ vì nó đang xuất hiện trong `ps`; `wait` chỉ thu child/job thuộc shell có liên quan.

## 41. Bài thực hành D — PowerShell: job object, output và trạng thái

Đoạn sau không tạo file và không gọi native executable ngoài:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Milliseconds 400
    [pscustomobject]@{
        Count = 3
        FinishedAt = [DateTimeOffset]::UtcNow
    }
}

try {
    Write-Output "Job Id=$($job.Id); initial State=$($job.State)"

    $null = Wait-Job -Job $job
    Write-Output "Final State=$($job.State)"

    $result = Receive-Job -Job $job
    Write-Output "Count=$($result.Count)"
    Write-Output "FinishedAt=$($result.FinishedAt)"
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

**Quan sát:**

- `Id` thuộc hệ thống job PowerShell, không phải PID.
- `State` chuyển từ Running hoặc trạng thái phù hợp sang Completed khi script block thành công.
- `Receive-Job` lấy data record, không phải mã exit process.
- `Remove-Job` chỉ xóa job record do bài thực hành tạo.

Giá trị `FinishedAt` thay đổi giữa các lần chạy, nhưng không ảnh hưởng ý nghĩa quản lý job. Nếu cần reproducible output trong CI, không dùng timestamp hiện tại như dữ liệu golden file trừ khi nó được cố định theo hợp đồng.

## 42. Bài thực hành E — PowerShell: đối chiếu Job Id và OS PID

```powershell
$callerPid = $PID

$job = Start-Job -ScriptBlock {
    [pscustomobject]@{
        WorkerPid = $PID
        Description = 'Worker example'
    }
}

try {
    $null = Wait-Job -Job $job
    $result = Receive-Job -Job $job

    Write-Output "PowerShell Job Id: $($job.Id)"
    Write-Output "Caller OS PID: $callerPid"
    Write-Output "Worker OS PID recorded: $($result.WorkerPid)"

    Get-Process -Id $callerPid |
        Select-Object Id, ProcessName
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

Trong local `Start-Job` thông thường, worker có PID khác caller. Nhưng **không so sánh `Job.Id` với `WorkerPid` như thể chúng cùng loại ID**; nếu hai con số tình cờ giống nhau, đó không phải ánh xạ có ý nghĩa.

Sau `Wait-Job`, worker process có thể đã kết thúc; `Get-Process -Id $result.WorkerPid` có thể không còn thấy nó. Nếu OS sau này tái sử dụng số PID ấy, một lần tra cứu mới thậm chí có thể trỏ tới process khác.

**Biến thể tùy chọn:** nếu PowerShell có `Start-ThreadJob`, hãy thử một thread job ghi `$PID`; nó thường trùng PID caller dù job Id khác, vì thread job không tạo process riêng.

## 43. Bài thực hành F — Tác vụ báo Completed nhưng kết quả nghiệp vụ thất bại

```powershell
$job = Start-Job -ScriptBlock {
    # Mô phỏng kết quả native: 7 là mã lỗi theo hợp đồng giả định.
    $code = 7

    [pscustomobject]@{
        ExitCode = $code
        Valid = ($code -eq 0)
        Rows = 2
    }
}

try {
    $null = Wait-Job -Job $job
    $result = Receive-Job -Job $job

    Write-Output "Job State=$($job.State)"
    Write-Output "Business Valid=$($result.Valid)"
    Write-Output "ExitCode=$($result.ExitCode)"

    if ($job.State -ne 'Completed' -or -not $result.Valid) {
        Write-Warning 'Không publish artifact.'
    }
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
```

Kết quả dự kiến: job `Completed` vì script block chạy hết mà không throw, nhưng `Valid=False`. Script cho biết **không được publish**. Đây là cách thể hiện rõ hai câu hỏi: *hệ thống job đã hoàn thành vòng đời chưa?* và *tác vụ nghiệp vụ có thành công không?*

Khi thay kết quả mô phỏng bằng executable thật trong job, phải đọc `$LASTEXITCODE` **bên trong worker**, rồi truyền status ra ngoài bằng một object có schema rõ hoặc ném terminating error theo contract. Caller không nên đọc `$LASTEXITCODE` của **phiên PowerShell cha** rồi tưởng đó là mã native đã chạy trong job con.

## 44. Bảng xử lý sự cố: job nào, process nào, lỗi ở tầng nào?

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách giải quyết |
|---|---|---|
| `jobs` không thấy process đang chạy | Process không thuộc job table shell hiện tại | Dùng `ps`/API OS, xác minh PID và owner |
| `%1` không hoạt động ở terminal khác | Jobspec cục bộ mỗi Bash session | Không dùng jobspec qua phiên |
| `jobs` có một mục nhưng `ps` nhiều PID | Pipeline/process group chứa nhiều process | Xem group và từng process |
| `sleep 30 &` vẫn ảnh hưởng terminal | Background vẫn kế thừa I/O và session | Quản lý stdio/terminal, chọn supervisor khi cần |
| `fg`/`bg` báo không có job control | Shell không tương tác/không có TTY/monitor off | Script dùng `wait`, không ép job control |
| Ctrl-C không dừng background task | Terminal gửi signal tới foreground group | Dừng đúng child/job có ownership |
| `wait PID` báo không phải child | PID không thuộc child/job có thể wait | Lưu ID ngay khi tạo từ shell tương ứng |
| Script xong nhưng job nền lỗi | Chưa chờ, chưa thu status | `wait` từng child và tổng hợp lỗi |
| `$!` trỏ tới PID không đại diện toàn pipeline | `$!` không là danh sách PID | Dùng jobspec/group hoặc API đúng phạm vi |
| `disown` xong process không còn trong `jobs` | Job bị loại khỏi shell table | Phân biệt OS process và job record |
| `nohup` vẫn không giữ task qua reboot | Nó không phải supervisor/scheduler | Dùng service manager/scheduler |
| `Get-Job` không thấy `Start-Process` | Process không phải PowerShell job object | Dùng `Get-Process` |
| `Get-Process` không thấy job Completed | Worker process có thể đã kết thúc | Xem `Get-Job`/`Receive-Job` |
| `Job.Id` trùng một PID | Hai không gian ID độc lập | Không dùng ID lẫn nhau |
| `Wait-Job` đã về nhưng dữ liệu sai | Completed không bảo đảm business success | Nhận output và validate |
| `Receive-Job` lần hai rỗng | Output đã bị lấy/tiêu thụ | Sử dụng `-Keep` nếu cần, lưu artifact |
| ThreadJob không có PID riêng | Chạy trong process caller | Hiểu thread/runspace, không dừng process cha |
| `Stop-Job` xong native child vẫn sống | Descendant process có lifecycle khác | Quản lý tree/process group theo policy |
| CI xanh dù child code 7 | Log cuối thành công hoặc không propagate status | Thu code và exit rõ ở entrypoint |
| PID trong container khác host | PID namespace khác nhau | Dùng ID đúng namespace hoặc orchestration |

**Quy trình chẩn đoán:** xác định shell, phiên bản và TTY → phân biệt job Id/jobspec/PID → kiểm tra job table và OS process snapshot → xác minh child ownership → chờ/thu trạng thái → đối chiếu kết quả nghiệp vụ → dọn đúng tài nguyên.

## 45. Checklist triển khai script quản lý jobs và processes

1. **Xác định đơn vị quản lý**: Bash job, PowerShell job, OS process hay tác vụ nghiệp vụ bền vững.
2. **Không coi job ID bằng PID.** Cả jobspec `%1`, PowerShell `Job.Id` và PID đều có phạm vi riêng.
3. **Lưu PID/job object ngay khi tạo**, không truy lại bằng lọc process name rộng.
4. **Dùng `jobs`/`fg`/`bg` trong môi trường Bash có job control**, không giả định tương tác trên CI.
5. **Dùng `wait` trong script Bash** để chờ child; chụp status ngay sau wait.
6. **Tổng hợp status của tất cả child**, không để lệnh log cuối che failure.
7. **Với PowerShell, dùng `Wait-Job` và `Receive-Job`**, kiểm tra `State` lẫn dữ liệu nghiệp vụ.
8. **Không coi `Completed` là mã exit 0 của native child** nếu job không truyền status rõ.
9. **Dùng `Get-Process` để quan sát process OS**, không dùng `Get-Job` làm công cụ thay thế.
10. **Dùng `Stop-Job` cho PowerShell job do workflow sở hữu** và `Stop-Process` chỉ khi thực sự muốn dừng OS process tương ứng.
11. **Ưu tiên graceful stop và timeout**, tránh buộc kill tùy tiện.
12. **Không dựa vào PID cũ khi process đã kết thúc**; đề phòng OS tái sử dụng PID.
13. **Không dùng `disown`/`nohup` như giải pháp bền vững** cho tác vụ cần chạy qua logout/reboot.
14. **Giới hạn số job đồng thời**, kiểm soát CPU/RAM/I/O và output buffers.
15. **Tách stdout dữ liệu với stderr/log**, tránh việc nhiều background tasks ghi xen kẽ làm hỏng parser.
16. **Không truyền input chưa tin cậy thành code shell**, tránh `eval`/`Invoke-Expression`.
17. **Định nghĩa entrypoint/CI exit status** để failure của bất kỳ tác vụ bắt buộc nào được phản ánh rõ.
18. **Kiểm thử đúng OS/shell/version/namespace** và quyền của tài khoản chạy.

## 46. Câu hỏi tự kiểm tra và đáp án định hướng

1. OS process khác shell job ở điểm cốt lõi nào?
2. Bash job number `[1]` có phải PID 1 không?
3. Vì sao một pipeline có thể là một job nhưng nhiều process?
4. `PGID` khác PID như thế nào?
5. `jobs` và `ps` truy vấn hai nguồn thông tin gì?
6. Tại sao `jobs` ở terminal B không thấy job của terminal A?
7. `sleep 1 &` bảo đảm điều gì và không bảo đảm điều gì?
8. `$!` của Bash đại diện điều gì sau một asynchronous pipeline?
9. `wait PID` có thể chờ process bất kỳ đang chạy trên máy không?
10. `$?` sau `wait` khác `$?` ngay sau câu lệnh `command &` ở đâu?
11. Vì sao `fg`, `bg` và Ctrl-Z không nên được coi là giao diện chuẩn cho script CI?
12. Ctrl-C thường được gửi tới process group nào trong terminal POSIX?
13. `Stopped` và `Done` khác nhau thế nào?
14. `SIGTERM` khác `SIGKILL` về cơ hội cleanup ra sao?
15. `disown` có làm OS process biến mất không?
16. `nohup` có bảo đảm chạy qua reboot hoặc tự restart không?
17. Orphan và zombie process có phải Bash shell jobs không?
18. Vì sao PID trong container có thể khác PID trên host?
19. PowerShell `Start-Job` trả process ID hay job object?
20. `Get-Job` và `Get-Process` khác nhau thế nào?
21. `Wait-Job` có bảo đảm output hợp lệ không?
22. Vì sao `Receive-Job` là bước cần thiết khi lấy dữ liệu từ job?
23. `Start-ThreadJob` có tạo OS process riêng cho mỗi job không?
24. `Start-Process` có bắt buộc tạo `Get-Job` record không?
25. `Stop-Job` có đồng nghĩa `Stop-Process` không?
26. Job Completed nhưng native code 7 có mâu thuẫn không?
27. Vì sao không đọc `$LASTEXITCODE` của phiên cha để suy exit code native chạy trong `Start-Job`?
28. Nếu tác vụ phải sống qua logout/reboot, nên chọn công cụ quản lý nào?
29. Kể ba lý do không nên dùng một PID lưu từ hôm trước để dừng process hôm nay.
30. Hãy nêu cách thử có hai child, một trả 0 và một trả 7, sao cho CI nhận lỗi cuối.

**Gợi ý:** (1) OS quản lý process, shell quản lý job record; (2) không; (3) một pipeline gồm nhiều commands/processes; (4) group ID tập hợp nhiều PID; (5) shell table so với OS table; (6) khác session/job table; (7) khởi chạy nền, không bảo đảm thành công hay tồn tại lâu; (8) PID liên quan job/pipeline bất đồng bộ gần nhất; (9) không, phải là child/job có thể chờ; (10) wait nhận kết quả hoàn tất, `&` chỉ khởi chạy; (11) phụ thuộc TTY/job control; (12) foreground process group; (13) tạm dừng so với kết thúc; (14) TERM có thể dọn dẹp, KILL không; (15) không; (16) không; (17) không; (18) PID namespace; (19) job object; (20) job subsystem so với OS process list; (21) không; (22) output được lưu trong job streams; (23) thường không; (24) không; (25) không; (26) không, job state và business status riêng; (27) biến ở process/scope khác; (28) scheduler/service manager; (29) PID reuse, namespace, ownership/start time khác; (30) tạo và lưu từng PID, wait từng child, tổng hợp lỗi và exit nonzero ở entrypoint.

**Ghi nhớ:** **job là đơn vị công việc do shell hoặc PowerShell job subsystem quản lý; process là thực thể thực thi do hệ điều hành quản lý**. Trong Bash, một job có thể là cả pipeline và có jobspec riêng; dùng `jobs`/`fg`/`bg` cho job control tương tác, `$!` và `wait` cho child chạy nền trong script. Trong PowerShell, `Start-Job` trả job object; `Wait-Job`/`Receive-Job` quản lý vòng đời và dữ liệu, còn `Get-Process`/`Start-Process` làm việc với OS process. Tách ID, trạng thái, output và scope giúp script an toàn và kiểm tra được; tác vụ bền vững cần supervisor/scheduler, không chỉ dấu `&`.
