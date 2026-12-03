# Quan sát vòng đời tiến trình và các trạng thái luồng bằng công cụ sẵn có

Khi một chương trình đang chạy, hệ điều hành quản lý nó dưới dạng process; trong mỗi process có thể có một hoặc nhiều thread; runtime hoặc ứng dụng có thể quản lý thêm task, job hay coroutine. Các đơn vị này có vòng đời và trạng thái khác nhau. Quan sát đúng chúng giúp trả lời những câu hỏi thực tế: process đã khởi động chưa, còn tồn tại không, đang tiêu thụ CPU hay đang chờ, thread nào đang chạy, thread nào đang đợi, và vì sao ứng dụng không phản hồi.

Bài thực hành này dùng công cụ thường có sẵn trên hệ điều hành như Task Manager, PowerShell, ps, top và thư mục /proc trên Linux. Mục tiêu là quan sát và diễn giải trạng thái, không yêu cầu cài profiler hay viết chương trình riêng. Công cụ thường chỉ cung cấp snapshot hoặc một góc nhìn nhất định; trạng thái có thể thay đổi ngay sau khi lệnh kết thúc.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là môi trường thực thi của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình nào. Bài này phân biệt trạng thái do OS scheduler quản lý với trạng thái logic do runtime/application quản lý. Tên trạng thái và mức độ chi tiết có thể khác giữa Windows, Linux và macOS.

## 1. Mục tiêu thực hành

Sau bài này, người học có thể:

- Phân biệt process, thread và task.
- Quan sát process identity, parent process, thời gian chạy, CPU và memory.
- Nhận biết các giai đoạn chính trong vòng đời process.
- Dùng công cụ hệ điều hành để xem trạng thái process và thread.
- Phân biệt thread đang chạy, sẵn sàng chạy, chờ hoặc đã kết thúc theo cách OS biểu diễn.
- Hiểu vì sao trạng thái thay đổi liên tục và vì sao một snapshot không đủ để kết luận.
- Liên hệ triệu chứng như CPU cao, thread chờ, process không phản hồi hoặc process đã kết thúc với dữ liệu quan sát.
- Ghi lại kết quả theo cách người khác có thể kiểm tra và tái hiện.

## 2. Phân biệt process, thread và task

### 2.1. Process

Process là một instance chương trình được OS quản lý. Process thường có:

- PID (Process ID).
- Parent PID.
- Address space và memory mapping.
- Handle hoặc file descriptor.
- Environment và working directory.
- Một hoặc nhiều thread.
- Thời điểm bắt đầu và trạng thái kết thúc.

PID nhận diện process trong phạm vi hệ thống tại một thời điểm. Sau khi process kết thúc, OS có thể tái sử dụng PID cho process khác. Khi điều tra sự cố dài hạn, nên kết hợp PID với host identity, process start time hoặc một process instance ID.

### 2.2. Thread

Thread là một luồng thực thi được OS hoặc runtime quản lý. Thread trong cùng process thường chia sẻ address space và nhiều tài nguyên process, nhưng có execution state, stack và scheduling state riêng.

OS scheduler quyết định thread nào được chạy trên CPU. Một process nhiều thread nên không có một trạng thái scheduler duy nhất mô tả đầy đủ mọi thread bên trong process.

### 2.3. Task

Task là một đơn vị công việc logic do runtime hoặc application quản lý. Task có thể đại diện cho một operation bất đồng bộ, job, coroutine hoặc callback. Task không nhất thiết gắn cố định với một OS thread: nó có thể tạm dừng chờ I/O rồi tiếp tục trên thread khác.

### 2.4. Vì sao phải tách ba khái niệm?

Một web server có thể có một process, nhiều worker thread và hàng trăm task/request đang chờ. Một thread có thể xử lý nhiều request theo thời gian; một request có thể đi qua nhiều thread; một task có thể chưa được gán cho thread nào tại thời điểm quan sát.

- PID trả lời process instance nào.
- TID trả lời thread nào.
- Task ID hoặc request ID trả lời công việc logic nào.
- Không dùng PID/TID để thay thế định danh request hoặc job.

## 3. Mô hình vòng đời process

### 3.1. Các giai đoạn khái niệm

~~~text
Create / Spawn
      |
      v
Initialized
      |
      v
Runnable / Ready
      |
      v
Running <-------------------+
   |                        |
   | waits for I/O/event    | event completed
   v                        |
Blocked / Waiting ---------+
   |
   +----> Stopped / Suspended (nếu bị dừng)
   |
   v
Terminated / Exited
~~~

Đây là mô hình giải thích, không phải một state machine có tên và chuyển trạng thái giống nhau trên mọi OS. Trên hệ điều hành hiện đại, scheduler thường quản lý trạng thái của từng thread; process là container quản lý các thread và tài nguyên chung.

### 3.2. Created và initialized

Process được tạo khi một thành phần yêu cầu OS khởi chạy chương trình. OS chuẩn bị process object, address space, handle, environment và thread ban đầu. Quá trình này có thể diễn ra rất nhanh nên khó quan sát bằng polling thông thường.

### 3.3. Ready hoặc runnable

Thread đã đủ điều kiện chạy nhưng đang chờ được scheduler cấp CPU. Ready không có nghĩa thread đang thực thi. Nếu CPU bận hoặc thread có priority thấp, thời gian chờ ở trạng thái này có thể tăng.

### 3.4. Running

Thread đang được thực thi trên một CPU logical processor. Một process nhiều thread có thể có nhiều thread ở trạng thái runnable, nhưng số thread thực sự chạy đồng thời bị giới hạn bởi số CPU và scheduling policy.

### 3.5. Waiting hoặc blocked

Thread đang chờ một điều kiện như:

- I/O hoàn tất.
- Timer hoặc delay hết hạn.
- Lock hoặc synchronization object được mở.
- Message hoặc event đến.
- Process/thread khác hoàn tất.
- Runtime hoặc kernel cấp tài nguyên.

Waiting không nhất thiết là lỗi. Một thread server chờ socket hoặc worker chờ queue có thể là trạng thái bình thường.

### 3.6. Stopped hoặc suspended

Thread/process có thể bị dừng bởi job control, debugger, operator hoặc cơ chế hệ thống. Trên Linux, process bị dừng bằng signal có thể xuất hiện trạng thái T. Windows có các trạng thái thread và cơ chế suspend/resume riêng.

### 3.7. Terminated và exited

Process kết thúc khi luồng điều khiển chính và các thread liên quan đã chấm dứt theo semantics của OS/runtime, hoặc khi process bị terminate. Exit code giúp xác định kết quả kết thúc, nhưng cần biết contract của chương trình để diễn giải mã đó.

### 3.8. Zombie trên Unix-like systems

Trên Unix-like systems, process con đã kết thúc nhưng process cha chưa thu nhận exit status có thể tồn tại tạm thời dưới dạng zombie. Zombie không còn thực thi và không tiêu thụ CPU như process đang chạy, nhưng vẫn giữ một entry để parent thu thập trạng thái. Parent gọi wait/waitpid hoặc kết thúc sẽ cho phép OS thu hồi entry này.

Zombie khác với process đang chạy nền và khác với memory leak. Một zombie tồn tại ngắn có thể bình thường; nhiều zombie tồn tại lâu cho thấy parent có thể không thu nhận child status đúng cách.

## 4. Trạng thái thread và cách diễn giải

### 4.1. Thread state là snapshot

Thread có thể chuyển từ Running sang Waiting chỉ trong thời gian rất ngắn. Công cụ hiển thị trạng thái tại thời điểm lấy mẫu; lần đọc tiếp theo có thể khác. Khi chẩn đoán, cần lấy nhiều snapshot hoặc quan sát trong một khoảng thời gian.

### 4.2. Ready không giống Running

Ready nghĩa là thread có thể chạy nhưng đang chờ CPU. Running nghĩa là thread đang sử dụng CPU tại thời điểm được quan sát. Nếu nhiều thread runnable nhưng CPU capacity bị bão hòa, latency có thể tăng dù thread không bị block trên I/O.

### 4.3. Waiting không đồng nghĩa deadlock

Một thread chờ event hoặc I/O là bình thường. Deadlock cần có quan hệ chờ vòng tròn hoặc một điều kiện không thể được giải phóng; chỉ nhìn thấy nhiều thread ở trạng thái Wait/Sleep không đủ kết luận deadlock.

### 4.4. Một process có thể chứa nhiều trạng thái thread

Ví dụ, trong cùng một process:

- Một thread đang chạy request CPU-intensive.
- Một thread chờ socket.
- Một thread chờ lock.
- Một thread đang chờ timer.
- Một thread runtime phục vụ garbage collection hoặc I/O.

Process-level summary không thể thay thế việc quan sát từng thread khi cần tìm nguyên nhân.

### 4.5. OS state khác runtime task state

Runtime có thể hiển thị task là Pending, Scheduled, Running, Awaiting, Suspended, Completed hoặc Faulted. Đây là trạng thái logic của task. Một task ở trạng thái Awaiting có thể không giữ OS thread nào; worker thread tương ứng có thể đang xử lý task khác.

Không ánh xạ máy móc tên task state sang thread state của kernel.

## 5. Công cụ quan sát trên Windows

### 5.1. Task Manager

Mở Task Manager bằng Ctrl+Shift+Esc.

Ở tab **Processes**:

- Quan sát tên ứng dụng/process.
- Xem CPU, Memory, Disk và Network.
- Nhận biết process đang tiêu thụ tài nguyên cao.

Ở tab **Details**:

- Bật các cột PID, CPU time, Threads, Handles và Working set nếu cần.
- Tìm process theo PID.
- So sánh số thread và tài nguyên giữa các process.

Task Manager phù hợp để quan sát tổng quan. Trạng thái Not responding của một ứng dụng GUI chỉ nói rằng giao diện không xử lý thông điệp trong thời gian nhất định; nó không phải tên thread state của kernel.

### 5.2. PowerShell: liệt kê process

~~~powershell
Get-Process |
  Sort-Object CPU -Descending |
  Select-Object -First 10 Id, ProcessName, CPU, Threads, Handles, WorkingSet64
~~~

Chọn một PID cụ thể để xem chi tiết:

~~~powershell
$targetPid = 1234
$p = Get-Process -Id $targetPid
$p | Format-List Id, ProcessName, StartTime, CPU, Handles, WorkingSet64
"Thread count: $($p.Threads.Count)"
~~~

Thay 1234 bằng PID của process bạn được phép quan sát. Nếu process đã kết thúc giữa hai lệnh, Get-Process có thể báo không tìm thấy process; đó là một race bình thường khi quan sát hệ thống đang thay đổi.

### 5.3. PowerShell: xem thread state

~~~powershell
$p = Get-Process -Id $targetPid
$p.Threads | ForEach-Object {
    $reason = ""
    if ($_.ThreadState -eq "Wait") {
        try {
            $reason = [string]$_.WaitReason
        }
        catch {
            $reason = "Unavailable"
        }
    }
    [pscustomobject]@{
        ThreadId = $_.Id
        State = $_.ThreadState
        WaitReason = $reason
        CpuTime = $_.TotalProcessorTime
        Priority = $_.PriorityLevel
    }
} | Format-Table -AutoSize
~~~

Một số thuộc tính có thể không đọc được do quyền, process thay đổi hoặc thread đã kết thúc. WaitReason chỉ có ý nghĩa khi thread state là Wait. Hãy lấy snapshot nhiều lần và so sánh thay vì kết luận từ một dòng.

### 5.4. Các trạng thái thread thường gặp trên Windows

Các công cụ .NET/Windows có thể hiển thị những trạng thái như:

| Trạng thái | Ý nghĩa khái quát |
|---|---|
| Initialized | Thread đang được khởi tạo |
| Ready | Đã sẵn sàng và chờ scheduler cấp CPU |
| Running | Đang thực thi trên CPU |
| Standby | Được chọn để chạy tiếp trên một CPU |
| Wait | Đang chờ một điều kiện hoặc đối tượng |
| Transition | Đang chuyển trạng thái, ví dụ chờ memory/resource phù hợp |
| Terminated | Thread đã kết thúc |
| Unknown | Công cụ không xác định được trạng thái |

Tên enum và khả năng quan sát có thể khác theo API/phiên bản. Đây là trạng thái của thread, không phải một bảng trạng thái process tổng quát.

### 5.5. Xem parent process và thời điểm tạo

~~~powershell
Get-CimInstance Win32_Process -Filter "ProcessId = $targetPid" |
  Select-Object ProcessId, ParentProcessId, CreationDate, Name
~~~

Parent PID giúp dựng cây process. Parent process có thể đã kết thúc hoặc PID có thể được tái sử dụng; cần kết hợp CreationDate và thời điểm thu thập để diễn giải lịch sử.

## 6. Công cụ quan sát trên Linux

### 6.1. Liệt kê process

~~~bash
ps -eo pid,ppid,stat,etime,%cpu,%mem,comm --sort=-%cpu | head
~~~

Các cột:

- PID: process ID.
- PPID: parent process ID.
- STAT: trạng thái và một số modifier.
- ETIME: thời gian từ lúc process bắt đầu.
- %CPU và %MEM: mức sử dụng được ps ước lượng theo semantics của công cụ.
- COMMAND: tên lệnh.

Xem một process cụ thể:

~~~bash
ps -p 1234 -o pid,ppid,stat,etime,%cpu,%mem,nlwp,comm
~~~

Thay 1234 bằng PID được phép quan sát. NLWP thường biểu thị số lightweight process/thread mà process có.

### 6.2. Các mã STAT thường gặp trên Linux

| Mã | Ý nghĩa khái quát |
|---|---|
| R | Running hoặc runnable |
| S | Interruptible sleep, thường chờ event |
| D | Uninterruptible sleep, thường chờ trong kernel; có thể liên quan I/O |
| T | Stopped, thường do job-control signal |
| t | Stopped bởi tracing/debugger |
| Z | Zombie process |
| X | Dead, trạng thái hiếm khi quan sát được |
| I | Idle kernel thread trên các kernel hỗ trợ |

STAT có thể có thêm ký tự phụ như s (session leader), l (multi-threaded), + (foreground process group), < hoặc N (priority modifier), L (locked pages). Không diễn giải ký tự phụ như trạng thái chính.

Đặc biệt, D không có nghĩa chắc chắn là disk hỏng; nó biểu thị thread đang ở uninterruptible sleep trong kernel. Cần xem stack, kernel log và I/O context nếu cần điều tra sâu.

### 6.3. Xem từng thread bằng ps

~~~bash
ps -L -p 1234 -o pid,tid,stat,psr,pcpu,comm
~~~

- PID là process chứa thread.
- TID là thread ID.
- STAT là trạng thái tại snapshot.
- PSR là CPU logical processor gần nhất hoặc được gán theo semantics của công cụ.
- %CPU là mức sử dụng CPU được ước lượng.

Một process có thể hiển thị nhiều dòng với cùng PID nhưng TID khác nhau. Nếu chỉ xem ps theo process, các trạng thái thread khác nhau có thể bị che khuất.

### 6.4. top theo thread

~~~bash
top -H -p 1234
~~~

Tùy bản top, phím H có thể bật/tắt chế độ hiển thị thread. Khi bật, có thể quan sát thread nào đang tiêu thụ CPU. Dừng top bằng q.

### 6.5. Thư mục /proc

Linux cung cấp thông tin process và thread trong /proc:

- /proc/PID/status: trạng thái và thông tin process.
- /proc/PID/task/: danh sách thread thuộc process.
- /proc/PID/task/TID/status: thông tin của từng thread.
- /proc/PID/task/TID/stat: trường trạng thái và bộ đếm ở dạng máy đọc.

Xem state của các thread:

~~~bash
for f in /proc/1234/task/*/status; do
  echo "---- $f"
  grep -E '^(Name|Pid|Tgid|State):' "$f"
done
~~~

Thay 1234 bằng PID phù hợp. Trường Pid trong status của từng task là TID; Tgid là thread-group ID, thường tương ứng process ID trên Linux.

### 6.6. Xem cây process

~~~bash
pstree -p 1234
~~~

pstree hiển thị quan hệ cha-con nếu công cụ được cài. Nếu không có, có thể dùng cột PID/PPID của ps để dựng quan hệ. Không phải hệ thống Linux tối giản nào cũng cài pstree.

## 7. Công cụ quan sát trên macOS

### 7.1. Activity Monitor

Mở Activity Monitor trong Applications/Utilities:

- Chọn All Processes.
- Xem CPU, Memory, Threads và PID.
- Mở Inspect để xem thêm thông tin process.
- Quan sát process có CPU cao hoặc số thread tăng bất thường.

Activity Monitor hữu ích cho tổng quan process và thread count; nó không phải lúc nào cũng cung cấp bảng kernel thread state chi tiết như công cụ Linux.

### 7.2. ps

~~~bash
ps -axo pid,ppid,state,etime,%cpu,%mem,comm | head
~~~

Xem một process:

~~~bash
ps -p 1234 -o pid,ppid,state,etime,%cpu,%mem,comm
~~~

Các state code và option có thể khác GNU/Linux. Đọc man ps trên đúng phiên bản macOS trước khi diễn giải mã.

### 7.3. sample

~~~bash
sample 1234 5
~~~

sample lấy một số stack snapshot của process trong khoảng thời gian chỉ định. Kết quả giúp nhận biết thread đang thực thi ở đâu hoặc thường xuyên chờ ở API nào. Đây là stack sampling, không phải bảng trạng thái scheduler hoàn chỉnh.

### 7.4. Giới hạn quan sát

Các công cụ tích hợp sẵn trên macOS có thể không phơi bày cùng mức chi tiết thread state như Windows ProcessThread hoặc Linux /proc. Khi cần phân tích sâu, dùng công cụ phù hợp với phiên bản OS và quyền được cấp; không suy diễn một state code Linux sang macOS.

## 8. Thực hành 1: lập inventory process

### 8.1. Mục đích

Tạo một ảnh chụp ban đầu về các process, quan hệ parent-child và mức sử dụng tài nguyên. Chọn process do bạn sở hữu hoặc process hệ thống mà bạn chỉ quan sát, không thay đổi trạng thái.

### 8.2. Trên Windows

~~~powershell
Get-Process |
  Sort-Object WorkingSet64 -Descending |
  Select-Object -First 10 Id, ProcessName, CPU, Handles, WorkingSet64, Threads
~~~

Chọn một process có nhiều thread và ghi lại PID, tên, CPU time, working set, handle count và thread count.

### 8.3. Trên Linux

~~~bash
ps -eo pid,ppid,stat,etime,%cpu,%mem,nlwp,comm --sort=-%mem | head -n 15
~~~

Chọn một process có NLWP lớn hơn 1. Ghi lại PID, PPID, STAT, elapsed time, CPU, memory và NLWP.

### 8.4. Trên macOS

Dùng Activity Monitor để sắp xếp theo CPU hoặc Memory, sau đó ghi PID, process name, Threads và mức sử dụng. Có thể dùng ps để bổ sung PPID và state nếu cần.

### 8.5. Câu hỏi quan sát

- Process nào có nhiều thread nhất trong nhóm đã chọn?
- Process nào có CPU usage cao tại thời điểm lấy mẫu?
- Process có nhiều thread có nhất thiết dùng CPU nhiều không?
- Process có CPU thấp có thể vẫn đang phục vụ nhiều request không?
- PID có đủ để định danh process trong báo cáo dài hạn không?

## 9. Thực hành 2: quan sát vòng đời process có kiểm soát

Thực hành này tạo một process thử nghiệm do chính bạn khởi chạy, quan sát nó khi còn sống rồi kết thúc nó. Chỉ dừng process thử nghiệm vừa tạo.

### 9.1. Linux: tạo process chờ

~~~bash
sleep 300 &
lab_pid=$!
echo "Lab PID: $lab_pid"
ps -p "$lab_pid" -o pid,ppid,stat,etime,comm
~~~

sleep giữ process tồn tại trong khi chờ timer. Thông thường STAT sẽ hiển thị S vì process đang chờ, không tiêu thụ CPU đáng kể.

### 9.2. Linux: dừng và tiếp tục

~~~bash
kill -STOP "$lab_pid"
ps -p "$lab_pid" -o pid,stat,comm

kill -CONT "$lab_pid"
ps -p "$lab_pid" -o pid,stat,comm
~~~

Sau STOP, STAT thường là T. Sau CONT, process tiếp tục chờ timer nên thường quay lại S. Snapshot có thể bỏ lỡ trạng thái chuyển tiếp.

### 9.3. Linux: kết thúc có kiểm soát

~~~bash
kill -TERM "$lab_pid"
wait "$lab_pid"
ps -p "$lab_pid" -o pid,stat,comm
~~~

SIGTERM yêu cầu process kết thúc. wait thu nhận exit status của child do shell tạo. Sau khi process đã được thu hồi, ps thường không còn tìm thấy PID đó.

### 9.4. Linux: quan sát zombie tùy chọn

~~~bash
sh -c 'exit 0' &
zpid=$!
sleep 1
ps -p "$zpid" -o pid,ppid,stat,comm
wait "$zpid"
~~~

Trên shell giữ child status, process con có thể xuất hiện Z trong khoảng thời gian parent chưa gọi wait. Một số shell hoặc môi trường có thể thu hồi nhanh khiến snapshot không bắt được Z. Nếu không thấy zombie, điều đó không chứng minh lệnh sai; trạng thái này có thể tồn tại quá ngắn.

### 9.5. Windows: tạo process thử nghiệm

PowerShell có thể khởi chạy ping trên loopback ở chế độ liên tục và ẩn cửa sổ:

~~~powershell
$lab = Start-Process -FilePath "$env:WINDIR\System32\PING.EXE" -ArgumentList @("-t", "127.0.0.1") -PassThru -WindowStyle Hidden
Start-Sleep -Seconds 1
Get-Process -Id $lab.Id | Format-List Id, ProcessName, StartTime, CPU, Handles, WorkingSet64
~~~

Ghi lại PID được trả về. Đây là process thử nghiệm do bạn tạo; ping loopback tạo hoạt động mạng cục bộ nhẹ và tiếp tục cho đến khi bị dừng.

### 9.6. Windows: quan sát thread và kết thúc process thử nghiệm

~~~powershell
$p = Get-Process -Id $lab.Id
"Thread count: $($p.Threads.Count)"
$p.Threads | Select-Object Id, ThreadState, TotalProcessorTime
Stop-Process -Id $lab.Id
Start-Sleep -Milliseconds 300
Get-Process -Id $lab.Id -ErrorAction SilentlyContinue
~~~

Lệnh cuối không trả về process nếu nó đã kết thúc. Nếu process còn tồn tại, kiểm tra lại PID và chỉ dừng đúng process thử nghiệm.

### 9.7. Đối chiếu vòng đời

| Quan sát | Linux sleep | Windows ping thử nghiệm |
|---|---|---|
| Process được tạo | Shell nhận PID child | Start-Process trả process object |
| Đang chờ | Thường thấy S | Thread có thể ở Wait |
| Bị dừng | SIGSTOP, thường thấy T | Không cần suspend trong bài cơ bản |
| Tiếp tục | SIGCONT, quay lại chờ | Không áp dụng |
| Kết thúc | SIGTERM rồi wait | Stop-Process |
| Xác minh | ps không còn process | Get-Process không còn kết quả |

Các trạng thái hiển thị không giống nhau giữa hai OS. Bảng so sánh vòng đời quan sát được, không khẳng định hai hệ điều hành có state machine nội bộ giống nhau.

## 10. Thực hành 3: quan sát thread trong một process nhiều luồng

### 10.1. Chọn đúng process

Chọn một process nhiều thread mà bạn có quyền quan sát, chẳng hạn ứng dụng desktop, browser, service phát triển hoặc ứng dụng runtime đang chạy. Tránh process nhạy cảm hoặc process hệ thống nếu không cần thiết.

Đầu tiên xác nhận thread count lớn hơn 1. Không cần dừng hoặc suspend thread để thực hành.

### 10.2. Windows: lấy thread snapshot

~~~powershell
$targetPid = 1234
$p = Get-Process -Id $targetPid
"Process: $($p.ProcessName), PID: $($p.Id), Threads: $($p.Threads.Count)"
$p.Threads | Select-Object Id, ThreadState, TotalProcessorTime, PriorityLevel | Sort-Object TotalProcessorTime -Descending | Format-Table -AutoSize
~~~

Nếu cần WaitReason, chỉ đọc khi ThreadState là Wait:

~~~powershell
$p = Get-Process -Id $targetPid
foreach ($t in $p.Threads) {
    if ($t.ThreadState -eq "Wait") {
        try {
            [pscustomobject]@{
                ThreadId = $t.Id
                State = $t.ThreadState
                WaitReason = $t.WaitReason
            }
        }
        catch {
            "Thread $($t.Id): WaitReason unavailable"
        }
    }
}
~~~

Lấy snapshot thêm một hoặc hai lần cách nhau vài giây. So sánh thread ID, state và CPU time. Thread ID có thể biến mất khi thread kết thúc hoặc xuất hiện mới khi process tạo thread.

### 10.3. Linux: lấy thread snapshot

~~~bash
ps -L -p 1234 -o pid,tid,stat,psr,pcpu,comm
~~~

Sau đó quan sát thread tiêu thụ CPU:

~~~bash
top -H -p 1234
~~~

Ghi lại một số TID, STAT và %CPU. Nếu process có nhiều thread, có thể thấy một thread dùng CPU cao trong khi phần lớn thread ở S.

### 10.4. Linux: đối chiếu /proc

~~~bash
for f in /proc/1234/task/*/status; do
  awk '/^(Name|Pid|Tgid|State):/' "$f"
done
~~~

Đối chiếu TID từ ps với trường Pid trong từng file status. Tgid cho biết thread group chứa thread đó. Nếu thread kết thúc giữa lúc duyệt thư mục và đọc file, một số file có thể biến mất; đây là race bình thường.

### 10.5. macOS: quan sát thread và stack

Trong Activity Monitor, chọn process và xem số thread. Để xem các stack snapshot:

~~~bash
sample 1234 5
~~~

Kết quả có thể cho thấy thread đang chạy trong function nào hoặc thường xuyên chờ ở API nào. Không diễn giải một stack snapshot như state code chính xác; cần đọc cùng tài liệu công cụ và lấy mẫu nhiều lần nếu điều tra.

### 10.6. Ghi nhận kết quả

Với ít nhất ba thread, ghi:

- TID.
- State ở mỗi lần lấy mẫu.
- CPU time hoặc %CPU nếu có.
- Wait reason nếu công cụ cung cấp.
- Stack/function quan sát được nếu có.
- Thời điểm snapshot.

Không cần giải thích được mọi thread hệ thống. Mục tiêu là phân biệt thread đang thực thi, thread chờ và thread có hoạt động thay đổi giữa các snapshot.

## 11. Thực hành 4: diễn giải CPU-bound và waiting thread

### 11.1. Thread CPU-bound

Một thread thực hiện tính toán liên tục có thể thường xuyên xuất hiện Running hoặc R. CPU time tăng giữa hai lần đo là dấu hiệu thread đã nhận CPU trong khoảng đó.

Không kết luận CPU-bound chỉ từ một snapshot R; hãy so sánh CPU time hoặc %CPU qua một khoảng thời gian và quan sát cùng process.

### 11.2. Thread chờ I/O hoặc event

Thread chờ socket, file, timer hoặc event thường không tiêu thụ CPU liên tục. Nó có thể ở Waiting/Wait trên Windows hoặc S/D tùy điều kiện kernel trên Linux.

Một service có nhiều thread chờ là điều bình thường nếu chúng đang đợi request hoặc I/O.

### 11.3. Thread chờ lock

Thread có thể chờ mutex, condition variable, monitor hoặc synchronization primitive. Nhiều thread cùng chờ một lock có thể gợi ý contention; muốn kết luận cần stack, lock owner và thời gian chờ.

### 11.4. Ready nhưng không được chạy

Nếu thread runnable nhưng CPU capacity bị bão hòa hoặc scheduling priority không thuận lợi, thread có thể chờ CPU. Đây khác với waiting vì I/O hoặc lock.

### 11.5. Deadlock cần bằng chứng quan hệ

Để xác nhận deadlock, cần tìm vòng chờ hoặc chứng minh các điều kiện cần không thể được giải phóng. Số lượng thread ở Wait/Sleep không đủ. Dùng stack dump, lock diagnostics hoặc debugger khi có quyền và công cụ phù hợp.

## 12. Quan sát process tree và quan hệ cha-con

### 12.1. Vì sao parent-child quan trọng?

Process thường được tạo bởi process khác hoặc bởi service manager. Parent-child relationship giúp giải thích:

- Ai khởi chạy process?
- Process nào tạo worker/helper?
- Vì sao child còn tồn tại sau khi parent thay đổi?
- Process nào cần thu nhận exit status?

### 12.2. Windows

~~~powershell
Get-CimInstance Win32_Process | Select-Object ProcessId, ParentProcessId, Name | Sort-Object ParentProcessId
~~~

Lọc theo PID cụ thể để giảm output. Không công bố command line hoặc path có thể chứa secret khi chia sẻ kết quả.

### 12.3. Linux

~~~bash
ps -eo pid,ppid,stat,comm --forest
~~~

Hoặc dùng pstree nếu có. Cây process là snapshot; process có thể fork/exit trong lúc công cụ đang đọc.

### 12.4. Reparenting

Nếu parent kết thúc trước child, child có thể được reparent theo cơ chế OS. Vì vậy PPID hiện tại không nhất thiết luôn là process đã khởi tạo ban đầu. Muốn biết nguồn gốc lâu dài cần audit/process event hoặc telemetry được ghi từ lúc spawn.

## 13. Đọc kết quả mà không nhầm lẫn

### 13.1. Process tồn tại không có nghĩa đang chạy CPU

Process có thể tồn tại trong khi tất cả thread đang chờ. CPU usage thấp không chứng minh process bị treo.

### 13.2. Thread Wait không có nghĩa bị lỗi

Worker chờ queue, I/O thread chờ socket hoặc timer thread chờ deadline là trạng thái bình thường. Cần biết thread role và expected behavior.

### 13.3. CPU thấp không có nghĩa hệ thống rảnh

Request có thể chờ network, lock, disk hoặc downstream service. Latency cao có thể đi cùng CPU thấp.

### 13.4. CPU cao không luôn do một thread

Nhiều thread có thể chia sẻ CPU; process có thể dùng nhiều core. Cần so CPU usage theo process và thread, đồng thời xem quota hoặc CPU limit.

### 13.5. Snapshot không phải timeline

Một lần đọc chỉ cho biết một lát cắt. Muốn biết thread có luân phiên Running/Waiting, process có restart hoặc queue có tăng, cần lấy nhiều mẫu có timestamp hoặc dùng tracing/event tool.

### 13.6. OS thread state khác application status

Một ứng dụng có thể báo request Pending trong khi thread worker đang Running một request khác. Một task Awaiting có thể không giữ thread. Đừng suy luận trạng thái nghiệp vụ chỉ từ kernel thread state.

### 13.7. Process exit khác process object cleanup

Trên Unix-like systems, zombie là ví dụ process đã kết thúc nhưng entry còn chờ parent thu nhận status. Trên Windows, process handle có thể còn được giữ bởi chương trình khác sau khi process đã kết thúc. Sự tồn tại của handle không có nghĩa process vẫn thực thi.

## 14. Bài tập diễn giải tình huống

### Tình huống A: process có CPU thấp và nhiều thread ở trạng thái chờ

Một service có 40 thread, CPU gần 0%, request latency tăng.

**Câu hỏi:** Có thể kết luận service bị treo không?

**Gợi ý:** Chưa. Kiểm tra thread đang chờ loại gì, downstream dependency, queue, connection pool và deadline. Nhiều thread chờ có thể là bình thường hoặc dấu hiệu bottleneck bên ngoài.

### Tình huống B: một thread dùng CPU cao liên tục

Một process có 20 thread, một thread chiếm phần lớn CPU và các thread khác ít hoạt động.

**Câu hỏi:** Cần kiểm tra gì tiếp theo?

**Gợi ý:** Lấy stack/profile của thread nóng, xác định loop hoặc computation, xem CPU quota và workload. Một thread nóng có thể là expected worker hoặc vòng lặp bất thường.

### Tình huống C: Linux process có STAT là D

Một process có thread ở trạng thái D trong nhiều snapshot.

**Câu hỏi:** Có thể khẳng định ổ đĩa hỏng không?

**Gợi ý:** Không. D là uninterruptible sleep trong kernel, thường liên quan I/O nhưng có thể chờ kernel operation khác. Kiểm tra wait channel/stack nếu quyền cho phép, storage/network filesystem và kernel log.

### Tình huống D: nhiều thread cùng ở Wait

Một ứng dụng GUI có nhiều thread ở Wait và giao diện không phản hồi.

**Câu hỏi:** Điều đó có đủ chứng minh deadlock không?

**Gợi ý:** Không. Cần xem UI thread đang chờ gì, lock owner, call stack và quan hệ chờ. Thread nền chờ event là bình thường.

### Tình huống E: PID xuất hiện lại sau khi process cũ kết thúc

Một báo cáo hai thời điểm có cùng PID nhưng executable path hoặc start time khác.

**Câu hỏi:** Có chắc là cùng process không?

**Gợi ý:** Không. PID có thể được tái sử dụng. So sánh host identity, start time và process instance metadata.

## 15. Mẫu ghi chép kết quả

Hãy lưu snapshot theo mẫu sau. Không ghi command line, username, path hoặc payload nhạy cảm nếu không cần thiết.

| Trường | Giá trị |
|---|---|
| Ngày/giờ quan sát | |
| OS và phiên bản | |
| Công cụ và phiên bản | |
| Process name | |
| PID / PPID | |
| Process start time | |
| Process state hoặc STAT | |
| Thread count | |
| TID được chọn | |
| Thread state | |
| Wait reason / stack clue | |
| CPU time hoặc %CPU | |
| Memory / working set | |
| Số lần snapshot và khoảng cách | |
| Kết luận và mức độ chắc chắn | |

Khi so sánh hai snapshot, ghi rõ timestamp và PID/TID. Không giả định một TID vẫn chỉ cùng thread nếu process đã restart hoặc thread đã kết thúc.

## 16. An toàn khi quan sát

- Ưu tiên process do bạn tạo hoặc process mà bạn có quyền quan sát.
- Không kill, suspend hoặc attach debugger vào process production nếu chưa được phép.
- Không dùng lệnh terminate hàng loạt theo tên process.
- Không đọc memory dump hoặc command line có thể chứa secret nếu không cần.
- Không chạy lệnh với quyền Administrator/root chỉ để lấy thêm thông tin không cần thiết.
- Khi thử STOP/CONT hoặc terminate, chỉ thao tác trên PID thử nghiệm do chính bạn tạo.
- Ghi lại lệnh đã chạy và cách khôi phục trạng thái.
- Nếu process thử nghiệm không kết thúc như dự kiến, xác minh đúng PID trước khi thao tác tiếp.

## 17. Lỗi quan sát thường gặp

| Lỗi | Vì sao sai | Cách làm tốt hơn |
|---|---|---|
| Xem process state như thread state | Process có thể chứa thread ở nhiều trạng thái | Quan sát thread khi cần |
| Dùng PID làm định danh vĩnh viễn | PID có thể được tái sử dụng | Ghi host và process start time |
| Dùng TID làm request ID | Thread pool tái sử dụng thread | Dùng request/task correlation ID |
| Thấy Wait rồi kết luận deadlock | Waiting có thể là hành vi bình thường | Xem wait reason, stack và lock owner |
| Thấy CPU thấp rồi kết luận process idle | Process có thể chờ I/O hoặc lock | Đo latency và dependency |
| Thấy R một lần rồi kết luận CPU-bound | R là snapshot tức thời | So CPU time qua nhiều lần đo |
| Nhầm Linux D với disk failure | D chỉ biểu thị uninterruptible sleep | Điều tra kernel wait và I/O context |
| Nhầm Task Manager Not responding với kernel state | Đây là chỉ báo responsiveness của GUI | Kiểm tra UI thread và message handling |
| Chỉ lấy một snapshot | Bỏ lỡ chuyển trạng thái | Lấy nhiều mẫu có timestamp |
| Không phân biệt task với thread | Task có thể chuyển thread hoặc không giữ thread | Quan sát runtime task telemetry riêng |
| Coi zombie là process đang chạy | Zombie đã kết thúc và chờ thu nhận status | Kiểm tra parent và wait/reap behavior |
| Dừng nhầm process | PID được chọn không đúng hoặc đã reuse | Xác minh tên, start time và command trước khi dừng |

## 18. Quy trình thực hành đề xuất

1. **Chọn môi trường.** Xác định Windows, Linux hoặc macOS và công cụ sẵn có.
2. **Chọn process an toàn.** Ưu tiên process thử nghiệm hoặc process được phép quan sát.
3. **Ghi process identity.** Tên, PID, PPID, start time và host context.
4. **Đo process summary.** CPU, memory, handle/file descriptor và thread count.
5. **Quan sát vòng đời.** Tạo process thử nghiệm, xem trạng thái, dừng/tiếp tục nếu OS hỗ trợ và kết thúc có kiểm soát.
6. **Quan sát thread.** Ghi TID, state, CPU time hoặc WaitReason nếu công cụ hỗ trợ.
7. **Lặp snapshot.** So sánh ít nhất hai thời điểm để thấy trạng thái thay đổi.
8. **Đối chiếu process tree.** Xác định parent/child và khả năng reparenting.
9. **Phân biệt OS và runtime state.** Ghi rõ state nào đến từ kernel, state nào đến từ runtime/application.
10. **Diễn giải thận trọng.** Không kết luận deadlock, leak hoặc I/O failure chỉ từ một state code.
11. **Dọn lab.** Kết thúc process thử nghiệm và xác minh nó đã biến mất.
12. **Viết kết quả.** Lưu lệnh, timestamp, snapshot và kết luận có mức độ chắc chắn.

## 19. Checklist hoàn thành

- [ ] Đã phân biệt process, thread và task.
- [ ] Đã xác định PID và PPID của process quan sát.
- [ ] Đã ghi process start time hoặc instance context nếu có.
- [ ] Đã xem CPU, memory và thread count.
- [ ] Đã tạo và kết thúc một process thử nghiệm an toàn.
- [ ] Đã quan sát ít nhất hai trạng thái hoặc hai thời điểm của process.
- [ ] Đã liệt kê thread của một process nhiều luồng.
- [ ] Đã ghi TID và state của ít nhất ba thread nếu process có đủ thread.
- [ ] Đã phân biệt Ready/Running với Waiting.
- [ ] Đã hiểu giới hạn của snapshot và khác biệt giữa các OS.
- [ ] Đã xác minh process thử nghiệm kết thúc.
- [ ] Đã ghi kết quả mà không tiết lộ thông tin nhạy cảm.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Process khác thread thế nào?

**Trả lời:** Process là instance chương trình và container quản lý tài nguyên; thread là luồng thực thi được scheduler quản lý bên trong process.

**Câu 2.** Task có nhất thiết tương ứng một OS thread không?

**Trả lời:** Không. Task là đơn vị công việc logic, có thể tạm dừng và tiếp tục trên thread khác hoặc chờ mà không giữ thread.

**Câu 3.** Ready khác Running thế nào?

**Trả lời:** Ready là đủ điều kiện chạy nhưng đang chờ CPU; Running là đang thực thi trên CPU.

**Câu 4.** Vì sao một process có thể chứa nhiều thread state?

**Trả lời:** Mỗi thread có trạng thái scheduler riêng; một thread có thể chạy trong khi thread khác chờ I/O hoặc lock.

**Câu 5.** Linux STAT R có nghĩa gì?

**Trả lời:** Thread/process đang chạy hoặc runnable, tức đang thực thi hoặc sẵn sàng chờ CPU theo cách công cụ biểu diễn.

**Câu 6.** Linux STAT S và D khác nhau thế nào?

**Trả lời:** S là interruptible sleep; D là uninterruptible sleep trong kernel. D thường liên quan I/O nhưng không khẳng định thiết bị lưu trữ bị hỏng.

**Câu 7.** Zombie process có còn thực thi không?

**Trả lời:** Không. Nó đã kết thúc và chỉ còn entry chờ parent thu nhận exit status.

**Câu 8.** Vì sao PID không phải định danh vĩnh viễn?

**Trả lời:** OS có thể tái sử dụng PID sau khi process kết thúc; cần kết hợp host và start time hoặc instance ID.

**Câu 9.** Thread ở Wait có chứng minh deadlock không?

**Trả lời:** Không. Cần biết wait reason, stack, lock owner và quan hệ chờ để xác định có vòng deadlock hay không.

**Câu 10.** Vì sao nên lấy nhiều snapshot?

**Trả lời:** Trạng thái thay đổi nhanh; nhiều snapshot giúp thấy xu hướng, thời gian chờ và chuyển trạng thái thay vì dựa vào một thời điểm.

**Câu 11.** Task Awaiting có thể tương ứng với điều gì ở OS?

**Trả lời:** Task có thể không giữ OS thread; worker thread có thể đang chạy task khác hoặc không có thread nào dành riêng cho task đó.

**Câu 12.** Task Manager báo Not responding có phải kernel thread state không?

**Trả lời:** Không. Đây là chỉ báo ứng dụng GUI không xử lý thông điệp kịp thời, cần kiểm tra UI thread và nguyên nhân chờ.

**Câu 13.** Vì sao không nên suspend hoặc kill process production để học?

**Trả lời:** Có thể làm gián đoạn dịch vụ, mất dữ liệu hoặc gây side effect. Dùng process thử nghiệm do mình tạo.

**Câu 14.** Muốn biết thread nào đang tiêu thụ CPU cần quan sát gì?

**Trả lời:** Xem thread-level CPU time hoặc %CPU qua nhiều snapshot, kết hợp TID và stack/profile nếu cần.

## 21. Tóm lược tư duy

Process là instance chương trình; thread là luồng thực thi được OS scheduler quản lý; task là đơn vị công việc logic của runtime/application. Vòng đời process đi từ tạo, khởi tạo, thực thi hoặc chờ đến kết thúc. Trong process nhiều luồng, mỗi thread có state riêng nên không thể dùng một process summary để giải thích mọi hoạt động.

Task Manager và PowerShell giúp quan sát process/thread trên Windows; ps, top và /proc cung cấp thông tin tương ứng trên Linux; Activity Monitor, ps và sample hỗ trợ quan sát trên macOS. Các mã state và mức độ chi tiết khác nhau giữa hệ điều hành. Ready, Running, Waiting, Stopped và Terminated cần được diễn giải theo đúng công cụ; Linux R/S/D/T/Z không phải bộ mã phổ quát.

Một snapshot không đủ để kết luận deadlock hoặc bottleneck. Hãy kết hợp process identity, thread state, CPU time, wait reason, stack, process tree và nhiều thời điểm quan sát. Thực hành trên process thử nghiệm, chỉ thao tác PID do mình tạo và xác minh cleanup sau khi kết thúc. Đây là nền tảng để quan sát vòng đời tiến trình và các trạng thái luồng bằng công cụ sẵn có trong runtime của chương trình và phần mềm nói chung.
