# Ghi nhận trình tự dừng, mã thoát và việc dọn dẹp của một chương trình mẫu

## 1. Mục tiêu thực hành

Trong bài thực hành này, bạn sẽ quan sát một chương trình mẫu có worker đang xử lý công việc và sử dụng một số tài nguyên tạm. Bạn sẽ yêu cầu chương trình dừng, ghi lại thứ tự các sự kiện, thu thập exit code từ process cha và kiểm tra tài nguyên nào đã được dọn.

Mục tiêu không chỉ là thấy process biến mất. Bạn cần xác định:

- Shutdown được yêu cầu vào thời điểm nào?
- Chương trình ngừng nhận công việc mới trước hay sau khi bắt đầu dọn dẹp?
- Công việc đang chạy được drain, cancel hay bị ngắt?
- Worker và dependency được dừng theo thứ tự nào?
- Cleanup handler nào thực sự được chạy?
- Process cha quan sát exit code nào?
- Tài nguyên nào đã được ứng dụng xóa và tài nguyên nào do hệ điều hành thu hồi?
- Kết quả có thay đổi khi process bị dừng cưỡng bức không?

Bài học thuộc chương **Thực hành nền tảng** của mô-đun **RUNTIME_FUNDAMENTALS**, có mô tả **Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Runtime trong bài này là runtime của chương trình và phần mềm nói chung, không thuộc riêng một ngôn ngữ lập trình. Vì vậy, bài tập tập trung vào hành vi process, worker, operating system, filesystem và lifecycle contract; pseudocode mô tả logic để có thể triển khai bằng nhiều ngôn ngữ.

Sau khi hoàn thành, bạn cần có bằng chứng có thể kiểm tra lại: event log, exit status, danh sách tài nguyên trước/sau và ghi chú về giới hạn của lần chạy.

## 2. Kết quả cần nộp

Tạo một thư mục riêng cho mỗi lần thử, ví dụ `run-01`, và lưu:

1. **Event log:** các lifecycle event theo thứ tự, kèm timestamp.
2. **Process result:** exit code hoặc termination status mà process cha quan sát được.
3. **Resource inventory:** file/thư mục tạm trước và sau shutdown.
4. **Observation notes:** điều gì đã xảy ra, điều gì không xảy ra và điều gì chưa thể kết luận.
5. **Comparison:** khác biệt giữa graceful shutdown và forced termination.

Không dùng dữ liệu production hoặc process không thuộc bài tập. Chạy chương trình mẫu trong thư mục tạm do bạn tạo và chỉ gửi stop/kill tới đúng process mẫu.

## 3. Mô hình chương trình mẫu

Chương trình mẫu có các thành phần:

- **Main process:** khởi tạo tài nguyên, nhận stop request và điều phối shutdown.
- **Worker:** xử lý một chuỗi job có thời lượng xác định.
- **Admission gate:** quyết định có nhận job mới không.
- **Temporary workspace:** chứa file đánh dấu công việc và dữ liệu tạm.
- **Event logger:** ghi lifecycle event ra log.
- **Exit policy:** chọn exit code theo kết quả xử lý và cleanup.

Luồng bình thường:

~~~mermaid
flowchart TD
    A["Start process"] --> B["Initialize logger and temp workspace"]
    B --> C["Start worker"]
    C --> D["Accept and process work"]
    D --> E{"Stop requested?"}
    E -->|No| D
    E -->|Yes| F["Close admission gate"]
    F --> G["Drain in-flight work"]
    G --> H["Stop worker"]
    H --> I["Close resources"]
    I --> J["Remove temporary artifacts"]
    J --> K["Write cleanup result"]
    K --> L["Exit with status"]
~~~

Chương trình cần ghi event đủ rõ để phân biệt việc được yêu cầu, việc bắt đầu, việc hoàn tất và việc thất bại. Ví dụ, `worker_stop_requested` khác `worker_stopped`; `cleanup_started` khác `cleanup_completed`.

## 4. Xác định lifecycle event cần ghi

Sử dụng một tập event nhất quán. Có thể bổ sung event phù hợp với implementation, nhưng không nên đổi ý nghĩa event giữa các lần chạy.

| Event | Ý nghĩa |
|---|---|
| `process_started` | Main process bắt đầu |
| `workspace_created` | Temporary workspace đã được tạo |
| `worker_started` | Worker đã sẵn sàng |
| `work_admitted` | Một đơn vị công việc được chấp nhận |
| `work_started` | Worker bắt đầu xử lý |
| `work_completed` | Công việc hoàn tất |
| `shutdown_requested` | Chương trình nhận yêu cầu dừng |
| `admission_closed` | Không nhận công việc độc lập mới |
| `worker_stop_requested` | Worker được yêu cầu dừng |
| `in_flight_drained` | Công việc đã nhận đã hoàn tất hoặc được xử lý theo policy |
| `worker_stopped` | Worker đã kết thúc |
| `resource_closed` | Resource/handle được ứng dụng đóng |
| `temporary_artifact_removed` | File hoặc thư mục tạm đã được xóa |
| `cleanup_completed` | Các bước cleanup đã hoàn tất |
| `cleanup_failed` | Có ít nhất một bước cleanup thất bại |
| `process_exit_decided` | Ứng dụng đã chọn exit status |
| `child_exit_observed` | Process cha đã quan sát process con kết thúc |

`child_exit_observed` do process cha ghi sau khi đợi process mẫu kết thúc; process mẫu không thể tự ghi một event đáng tin cậy sau khi nó đã exit. Điều này giúp phân biệt log nội bộ của ứng dụng với bằng chứng từ bên ngoài.

## 5. Định dạng event log

Mỗi event nên có:

- Timestamp hoặc elapsed time.
- Sequence number nếu nhiều thread có thể ghi đồng thời.
- Process ID và thread/worker ID nếu có.
- Event name.
- Operation/job ID nếu event thuộc một công việc.
- Kết quả hoặc error category.

Ví dụ:

~~~text
elapsed_ms=0      seq=1  pid=4200 event=process_started
elapsed_ms=4      seq=2  pid=4200 event=workspace_created path=run-01/work
elapsed_ms=12     seq=3  pid=4200 event=worker_started worker=worker-1
elapsed_ms=20     seq=4  pid=4200 event=work_admitted job=job-001
elapsed_ms=21     seq=5  pid=4200 event=work_started job=job-001
elapsed_ms=800    seq=6  pid=4200 event=shutdown_requested source=operator
elapsed_ms=801    seq=7  pid=4200 event=admission_closed
elapsed_ms=802    seq=8  pid=4200 event=worker_stop_requested
elapsed_ms=1050   seq=9  pid=4200 event=work_completed job=job-001
elapsed_ms=1051   seq=10 pid=4200 event=in_flight_drained
elapsed_ms=1053   seq=11 pid=4200 event=worker_stopped worker=worker-1
elapsed_ms=1055   seq=12 pid=4200 event=resource_closed resource=work-file
elapsed_ms=1060   seq=13 pid=4200 event=temporary_artifact_removed
elapsed_ms=1062   seq=14 pid=4200 event=cleanup_completed
elapsed_ms=1063   seq=15 pid=4200 event=process_exit_decided exit_code=0
~~~

Các con số chỉ minh họa. Không yêu cầu chương trình phải hoàn tất đúng số mili giây này.

### 5.1. Dùng monotonic clock cho elapsed time

Timestamp lịch giúp liên hệ log với thời điểm bên ngoài, nhưng có thể bị chỉnh. Để đo khoảng thời gian trong một process, dùng monotonic clock hoặc timer API phù hợp. Nếu log nhiều process hoặc máy, cần thêm timestamp có nguồn thời gian được đồng bộ và correlation ID; không giả định clock của các máy hoàn toàn giống nhau.

### 5.2. Buffering có thể làm sai thứ tự log quan sát

Log có thể được buffer ở application, runtime, OS hoặc log collector. Một event xảy ra trước có thể được flush sau event khác. Để bài tập đơn giản, có thể flush mỗi event hoặc dùng logger đồng bộ; ghi rõ lựa chọn này vì nó ảnh hưởng overhead.

### 5.3. Sequence number và nhiều worker

Timestamp có độ phân giải thấp hoặc các thread ghi đồng thời có thể tạo event cùng timestamp. Sequence number được cấp tại một điểm đồng bộ giúp xác định thứ tự ghi nhận. Tuy vậy, thứ tự log không tự chứng minh quan hệ nhân quả nếu event được ghi ở những boundary khác nhau.

## 6. Mô tả logic chương trình bằng pseudocode

Pseudocode sau chỉ mô tả contract của bài tập, không phụ thuộc API của một ngôn ngữ:

~~~text
main():
    logger.open()
    log(process_started)

    workspace = create_unique_temp_workspace()
    log(workspace_created)

    admission_gate.open()
    worker.start()
    log(worker_started)

    wait_until(stop_requested OR normal_work_finished)

    begin_shutdown()

    worker.join_until(grace_deadline)

    if worker_is_still_active:
        request_cooperative_cancel()
        wait_until(cancellation_deadline)

    cleanup_result = cleanup_resources()
    exit_code = choose_exit_code(work_result, cleanup_result)

    log(process_exit_decided, exit_code)
    logger.flush_with_timeout()
    process.exit(exit_code)
~~~

Hàm `begin_shutdown()` cần đóng admission gate trước khi chờ worker. Nếu gate và in-flight registration có thể xảy ra đồng thời, implementation phải bảo đảm một điểm chuyển trạng thái nhất quán để công việc không lọt vào sau khi drain bắt đầu.

## 7. Chương trình mẫu phải quản lý tài nguyên nào?

Chọn tài nguyên đơn giản và an toàn:

| Tài nguyên | Khi tạo | Cleanup mong đợi |
|---|---|---|
| Temporary workspace | Khi khởi động | Xóa sau khi worker dừng |
| Work file | Khi nhận job | Đóng handle rồi xóa hoặc đánh dấu hoàn tất |
| Worker thread/task | Khi khởi động | Yêu cầu dừng và join/await |
| Timer | Khi lên lịch job | Cancel timer chưa chạy |
| Log file | Khi khởi động | Flush và đóng handle |
| Socket local nếu có | Khi mở listener | Ngừng accept và đóng socket |

Không cần thêm database hoặc network dependency cho lần đầu. Có thể mở rộng bài tập sau khi đã hiểu lifecycle local.

### 7.1. Tạo workspace riêng

Mỗi lần chạy nên có một thư mục duy nhất, ví dụ:

~~~text
exercise-output/
  run-01/
    app.log
    work/
      job-001.tmp
~~~

Đặt log ở ngoài thư mục mà chương trình sẽ xóa để có thể đọc log sau cleanup. Trước khi chạy, ghi lại nội dung workspace. Sau khi chạy, kiểm tra file nào còn lại.

### 7.2. Không dùng tên file chung cho nhiều lần thử

Nếu nhiều lần chạy cùng dùng `work.tmp`, một process cũ có thể xóa file của process mới hoặc kết quả lần thử bị trộn. Dùng run ID hoặc thư mục riêng cho từng lần.

## 8. Định nghĩa exit code của chương trình mẫu

Exit code là giá trị process trả về cho parent/supervisor khi kết thúc. Quy ước thường gặp là `0` biểu thị thành công và giá trị khác `0` biểu thị một dạng lỗi, nhưng ý nghĩa cụ thể do chương trình và môi trường quy định.

Đối với bài tập, dùng một bảng mapping tường minh:

| Exit code mẫu | Ý nghĩa |
|---:|---|
| `0` | Công việc và cleanup hoàn tất theo policy |
| `2` | Input hoặc cấu hình không hợp lệ |
| `3` | Công việc chính thất bại |
| `4` | Cleanup thất bại |
| `5` | Không thể drain trong deadline của bài tập |

Đây là quy ước riêng của chương trình mẫu, không phải mã lỗi chuẩn của mọi OS hoặc runtime. Nếu cả công việc chính và cleanup cùng thất bại, cần định nghĩa precedence, ví dụ giữ mã lỗi chính và ghi cleanup error riêng, hoặc trả mã tổng hợp đã được tài liệu hóa.

### 8.1. Exit code không thay thế event log

Exit code `4` chỉ nói rằng chương trình kết thúc theo nhánh cleanup failure đã định nghĩa. Nó không cho biết file nào còn sót hoặc bước nào thất bại. Cần log chi tiết và kiểm tra resource state.

### 8.2. Process bị terminate bởi signal

Một số shell Unix-like biểu diễn process bị kết thúc bởi signal bằng status theo quy ước như `128 + signal number`; shell và platform khác có thể hiển thị khác. Windows cũng có termination status riêng. Không nên áp dụng một công thức cho mọi môi trường.

### 8.3. Phân biệt exit status của child và command điều khiển

Lệnh gửi signal có thể thành công trong khi child chưa kết thúc, hoặc lệnh gửi signal thất bại vì process đã exit. Cần `wait`/join process rồi mới ghi nhận exit status của child. Exit status của `kill` command không phải exit code của chương trình mẫu.

## 9. Thực hành 1: chạy bình thường và ghi baseline

Mục tiêu là biết chương trình làm gì khi không có shutdown request bất thường.

1. Tạo thư mục `run-01`.
2. Khởi chạy chương trình với một số job hữu hạn.
3. Chờ chương trình hoàn tất tự nhiên.
4. Thu exit code từ process cha.
5. Đọc event log.
6. Kiểm tra temporary workspace và file.

Kết quả mong đợi:

- Có `process_started` và `worker_started`.
- Mỗi job được admit đều có outcome tương ứng.
- Cleanup được ghi nhận.
- Exit code là `0` nếu công việc và cleanup thành công theo contract mẫu.
- Temporary artifact được xóa hoặc chuyển sang trạng thái hoàn tất đúng policy.

Ghi baseline để so sánh với các lần shutdown tiếp theo.

## 10. Thực hành 2: yêu cầu graceful shutdown khi worker đang làm việc

Mục tiêu là quan sát thứ tự đóng admission, drain và cleanup.

1. Khởi chạy chương trình với một job có thời lượng đủ dài.
2. Xác nhận `work_started` đã xuất hiện.
3. Gửi stop request được chương trình hỗ trợ.
4. Chờ process kết thúc.
5. Thu exit status từ parent.
6. Đọc event log và kiểm tra workspace.

Thứ tự logic mong đợi:

~~~text
shutdown_requested
admission_closed
worker_stop_requested
work_completed OR work_cancelled
in_flight_drained
worker_stopped
resource_closed
temporary_artifact_removed
cleanup_completed
process_exit_decided
child_exit_observed
~~~

Một số event có thể không xuất hiện nếu chương trình không có loại tài nguyên tương ứng. Điều quan trọng là không có work độc lập mới được admit sau `admission_closed`, và resource không bị đóng khi worker còn sử dụng.

### 10.1. Nếu request đang chạy vẫn hoàn tất

Đó là graceful drain nếu chương trình cho phép in-flight work hoàn tất trong grace period. Ghi lại thời gian từ `shutdown_requested` tới `work_completed` và tổng shutdown duration.

### 10.2. Nếu request bị cancel

Kiểm tra cancellation có được ghi nhận, resource đang dùng có được release và job có được lưu trạng thái/requeue theo policy hay không. Không coi `worker_stop_requested` là bằng chứng worker đã dừng.

## 11. Thực hành 3: thu exit code từ process cha

Process mẫu không phải lúc nào cũng có thể ghi trạng thái cuối ra log. Process cha/supervisor là nơi quan sát child exit và lưu exit code.

### 11.1. Ví dụ trên POSIX shell

Giả sử chương trình mẫu là executable `./sample-program`:

~~~sh
./sample-program --work-ms 3000 --temp-dir "./run-02/work" \
  > "./run-02/app.log" 2>&1
child_status=$?
printf 'child_exit_status=%s\n' "$child_status" \
  >> "./run-02/parent.log"
~~~

Lấy `$?` ngay sau lệnh cần đo vì lệnh shell tiếp theo sẽ thay đổi giá trị đó.

### 11.2. Ví dụ trên PowerShell

~~~powershell
& .\sample-program.exe --work-ms 3000 --temp-dir .\run-02\work `
  *> .\run-02\app.log
$childStatus = $LASTEXITCODE
"child_exit_status=$childStatus" |
  Add-Content .\run-02\parent.log
~~~

`$LASTEXITCODE` là exit code của executable ngoài cùng vừa chạy. Nếu chương trình được gọi qua wrapper script, cần xác định wrapper có truyền lại exit code của child hay không.

### 11.3. Ghi nhận cả hai phía

So sánh:

- `process_exit_decided` trong application log.
- `child_exit_observed` trong parent log.

Nếu ứng dụng ghi đã chọn exit code `0` nhưng parent quan sát termination status khác, cần kiểm tra crash/force kill sau event log, wrapper process, shell semantics hoặc lỗi trong giai đoạn cuối.

## 12. Thực hành 4: kiểm tra cleanup thành công

Trước khi chạy, tạo resource inventory:

~~~text
run-03/work/
    job-001.tmp
    job-002.tmp
~~~

Sau graceful shutdown, kiểm tra:

- File handle đã đóng chưa?
- Worker đã kết thúc chưa?
- Temporary file nào được xóa?
- Workspace có còn không?
- Log có được flush và đọc được không?
- Có child process nào còn sống không?

Nếu chương trình xóa toàn bộ workspace, log cần nằm ngoài workspace đó. Nếu policy giữ artifact hoàn tất để audit, hãy phân biệt file được giữ có chủ đích với file tạm bị bỏ sót.

### 12.1. Cleanup thất bại một phần

Có thể thêm một chế độ test như `--simulate-cleanup-error` để một bước cleanup trả lỗi có kiểm soát. Không cần thay permission của thư mục hệ thống hoặc xóa dữ liệu thật.

Quan sát:

- `cleanup_failed` có ghi tên resource/bước lỗi không?
- Các bước cleanup độc lập còn lại có tiếp tục không?
- Exit code có theo mapping đã định nghĩa không?
- Tài nguyên còn sót có được báo cáo để recovery không?

Một cleanup failure không nên bị che bằng exit code `0` nếu contract của chương trình yêu cầu cleanup là điều kiện thành công.

## 13. Thực hành 5: forced termination trong môi trường thử nghiệm

Mục tiêu là so sánh với graceful shutdown. Chỉ thực hiện trên process mẫu do bạn vừa khởi chạy trong thư mục bài tập. Không gửi force-kill tới process hệ thống hoặc ứng dụng khác.

### 13.1. POSIX shell: chỉ dừng PID của sample process

Ví dụ chạy nền và gửi `SIGKILL` tới đúng PID đã lưu:

~~~sh
./sample-program --work-ms 30000 --temp-dir "./run-04/work" \
  > "./run-04/app.log" 2>&1 &
sample_pid=$!

# Xác nhận đây là PID của sample process trong lần chạy này.
kill -KILL "$sample_pid"
wait "$sample_pid"
child_status=$?

printf 'child_termination_status=%s\n' "$child_status" \
  >> "./run-04/parent.log"
~~~

`SIGKILL` không cho process chạy signal handler hoặc graceful cleanup. Nếu process đã kết thúc trước lệnh kill, lệnh gửi signal có thể báo lỗi; hãy ghi nhận tình huống đó thay vì coi nó là forced termination thành công.

### 13.2. Windows PowerShell

Với executable mẫu đã được khởi chạy và process object được giữ:

~~~powershell
$p = Start-Process -FilePath ".\sample-program.exe" `
  -ArgumentList @("--work-ms", "30000", "--temp-dir", ".\run-04\work") `
  -PassThru

# Xác minh $p là process mẫu vừa tạo trước khi force stop.
Stop-Process -Id $p.Id -Force
$p.WaitForExit()
"child_termination_status=$($p.ExitCode)" |
  Add-Content .\run-04\parent.log
~~~

Chi tiết exit status và process object có thể khác theo PowerShell/Windows version. Nếu `ExitCode` không có sẵn sau khi chờ, dùng cơ chế process wait/exit-code phù hợp phiên bản đang chạy và ghi rõ nguồn status.

### 13.3. Kết quả dự kiến

- Application log có thể dừng đột ngột và thiếu `cleanup_completed`.
- Parent vẫn có thể quan sát child đã kết thúc và lưu termination status.
- OS thu hồi memory, thread và handle thuộc process khi process thực sự kết thúc.
- File tạm trên disk có thể còn lại vì ứng dụng không chạy bước xóa.
- Child process hoặc remote operation có lifecycle riêng và có thể tiếp tục.

Không kết luận chỉ từ một file log. Đối chiếu parent status, filesystem và process tree.

## 14. So sánh graceful shutdown và forced termination

Điền bảng sau bằng kết quả thực tế:

| Bằng chứng | Graceful shutdown | Forced termination |
|---|---|---|
| `shutdown_requested` | Ghi nhận nếu có stop request | Có thể không có |
| `admission_closed` | Mong đợi có | Có thể không có |
| In-flight work | Drain/cancel theo policy | Có thể bị ngắt giữa chừng |
| `worker_stopped` | Mong đợi có nếu join hoàn tất | Có thể không được ghi |
| `cleanup_completed` | Mong đợi có nếu cleanup thành công | Thường không có |
| Parent exit status | Theo exit policy ứng dụng | Theo OS/shell termination semantics |
| Temp file | Theo cleanup policy | Có thể còn |
| Process-owned handles | Ứng dụng đóng, OS thu hồi phần còn lại | OS thu hồi khi process kết thúc |
| Remote operation | Theo protocol shutdown/cancel | Có thể tiếp tục hoặc kết quả không rõ |

### 14.1. Không giả định forced termination luôn để lại mọi thứ

OS thường tự thu hồi resource gắn riêng với process. Bài tập tập trung tìm những dấu vết có thể tồn tại ngoài process như file, child process, remote operation hoặc durable state.

### 14.2. Không giả định graceful shutdown luôn hoàn tất

Grace period có thể hết, dependency có thể treo hoặc cleanup có thể lỗi. Một lần chạy graceful thành công không chứng minh mọi lần shutdown đều thành công.

## 15. Đọc exit code cùng event log

Exit code là kết quả tổng hợp; event log giải thích các bước dẫn tới kết quả đó.

| Quan sát | Diễn giải cần kiểm tra |
|---|---|
| Exit `0`, cleanup completed | Công việc và cleanup đạt policy mẫu |
| Exit `3`, work failed | Công việc chính thất bại; xem job/error event |
| Exit `4`, cleanup failed | Một hoặc nhiều resource còn sót; cần kiểm tra inventory |
| Exit `5`, drain timeout | Còn in-flight work hoặc worker không dừng đúng hạn |
| Parent thấy signal/termination status | Process có thể bị dừng ngoài exit path bình thường |
| Không có exit event trong app log | Có thể bị force kill, crash trước flush hoặc log bị mất |

Một exit code không mô tả toàn bộ trạng thái tài nguyên. Ngược lại, cleanup log có thể ghi thành công nhưng process vẫn gặp lỗi sau đó trước khi exit. Cần đọc cả hai phía.

## 16. Xác định thứ tự sự kiện và quan hệ nhân quả

Đặt câu hỏi cụ thể:

1. `admission_closed` có xảy ra trước khi worker stop không?
2. Có `work_admitted` nào sau `admission_closed` không?
3. Mỗi job đã admit có outcome cuối cùng chưa?
4. Worker có dừng trước khi resource nó dùng bị đóng không?
5. `temporary_artifact_removed` có sau khi file handle đóng không?
6. `cleanup_completed` có trước `process_exit_decided` không?
7. Parent có quan sát exit status sau khi child kết thúc không?

Nếu nhiều worker ghi log đồng thời, timestamp có thể trùng. Dùng sequence number hoặc trace/span relationship để hiểu thứ tự. Không suy ra causal order chỉ từ hai dòng log có timestamp gần nhau.

## 17. Phân biệt cleanup của ứng dụng và thu hồi của OS

| Resource | Application cleanup | OS/platform behavior sau process exit |
|---|---|---|
| Memory riêng của process | Có thể giải phóng sớm | Thu hồi address space khi process kết thúc |
| Thread thuộc process | Request stop/join | Không tiếp tục chạy sau khi process kết thúc |
| File descriptor/handle | Đóng có chủ đích và ghi log | Đóng reference thuộc process khi exit |
| Temporary file | Xóa hoặc publish | Thường không tự xóa file trên disk |
| PID/lock marker do app tạo | Xóa hoặc cập nhật | Thường không hiểu semantics marker ứng dụng |
| Child process | Dừng/join theo process-tree policy | Có thể tiếp tục tùy OS và supervisor |
| Remote transaction | Commit/rollback/query status | Remote service tự quản lý transaction |
| Distributed lease | Release có chủ đích | Lease có thể hết hạn theo protocol |
| Message đã nhận | Ack/release/checkpoint | Broker áp dụng delivery/visibility semantics |

Đây là phân loại khái quát; semantics cụ thể phụ thuộc OS, resource API và dịch vụ bên ngoài.

## 18. Ghi nhận và kiểm tra process cha

Process cha hoặc supervisor cần ghi:

- Child PID hoặc process identity.
- Thời điểm start và thời điểm exit được quan sát.
- Exit code/termination status.
- Lệnh hoặc nguyên nhân stop được gửi.
- Timeout và kết quả wait.
- Child process còn lại nếu có.

### 18.1. Parent là nguồn quan sát độc lập

Nếu child bị crash trước khi flush log, parent vẫn có thể ghi nhận child đã kết thúc và exit status mà OS trả về. Đây là bằng chứng độc lập với application log.

### 18.2. Wrapper có thể thay đổi exit status

Nếu process được khởi chạy qua script, service manager hoặc container entrypoint, wrapper có thể bắt lỗi, đổi mã hoặc không propagate child status. Khi đó cần ghi riêng status của child và wrapper.

### 18.3. Exit code không có một không gian mã lỗi phổ quát

Ý nghĩa số `2`, `3`, `4` trong bài là do chương trình mẫu định nghĩa. Signal termination, NTSTATUS và exit code của application không nên bị gộp thành cùng một quy ước nếu platform không làm vậy.

## 19. Mẫu bảng ghi kết quả thực hành

Sao chép bảng và điền cho từng run:

| Trường | Giá trị |
|---|---|
| Run ID | `run-01` |
| Build/version |  |
| OS/runtime/platform |  |
| Stop method | Normal / graceful / forced |
| Shutdown requested at |  |
| Admission closed at |  |
| Last work completed at |  |
| Cleanup completed at |  |
| Child exit status |  |
| Parent wait result |  |
| Temp files remaining |  |
| Child process remaining |  |
| Cleanup errors |  |
| Conclusion |  |

### 19.1. Ghi điều kiện chạy

Ghi cả worker count, job duration, grace period, resource limits và stop trigger. Nếu không ghi, hai run có thể khác nhau về điều kiện dù cùng dùng một binary.

### 19.2. Ghi sự kiện không quan sát được

Nếu một event không xuất hiện, ghi `not observed` thay vì tự kết luận event chắc chắn không xảy ra. Có thể log bị buffer, bị truncate hoặc event không được instrument.

## 20. Bài tập mở rộng: cleanup lỗi nhưng process vẫn thoát có kiểm soát

Bật chế độ mô phỏng một bước cleanup thất bại:

1. Cho worker hoàn tất công việc.
2. Đóng admission gate.
3. Dừng worker.
4. Cho thao tác xóa một file tạm trả lỗi giả lập.
5. Tiếp tục cleanup những resource độc lập còn lại.
6. Ghi `cleanup_failed` cùng resource và error category.
7. Chọn exit code theo policy đã định nghĩa.
8. Parent ghi child exit status.

Câu hỏi:

- File nào còn lại?
- Các resource khác có được cleanup không?
- Exit code phản ánh lỗi công việc hay lỗi cleanup?
- Lần chạy sau có thể nhận diện và dọn file còn sót không?
- Cleanup có thể chạy lại mà không làm hỏng kết quả hợp lệ không?

## 21. Bài tập mở rộng: crash trong lúc có remote operation

Nếu muốn thêm dependency, tạo một service giả lập nhận `operation_id` và ghi trạng thái operation vào một store riêng. Cho client process gửi request rồi bị terminate trước khi nhận response.

Sau restart:

- Tra cứu operation theo ID.
- Xác định remote side effect đã commit hay chưa.
- Retry bằng cùng idempotency key nếu contract hỗ trợ.
- Kiểm tra không tạo duplicate side effect.

Mục tiêu là chứng minh process client chết không tự động rollback operation ở server.

## 22. Những lỗi thường gặp khi làm bài

| Lỗi | Vì sao gây sai lệch | Cách khắc phục |
|---|---|---|
| Gửi kill tới nhầm PID | Có thể dừng process khác | Lưu và xác minh PID/Process object của sample |
| Lấy `$?` sau nhiều lệnh khác | Đã mất exit status cần đo | Capture ngay sau child command hoặc `wait` |
| Đọc exit status của `kill` thay child | Đó là kết quả lệnh gửi signal | Wait child rồi đọc status của child |
| Đặt log trong thư mục bị cleanup | Log biến mất cùng workspace | Lưu log ở thư mục run bên ngoài |
| Chỉ xem log mà không kiểm tra filesystem | Có thể bỏ sót file còn lại | Inventory trước/sau |
| Coi `worker_stop_requested` là worker đã dừng | Request stop chưa chứng minh completion | Chờ join/await và event `worker_stopped` |
| Dùng sleep để ép thứ tự | Timing không tạo synchronization guarantee | Dùng event/condition và sequence |
| Coi exit code `0` là mọi external work đã rollback/commit | Exit status không mô tả mọi dependency | Tra cứu external operation/resource state |
| Không ghi platform/version | Exit semantics và process handling khác nhau | Ghi môi trường của từng run |
| Force kill trước khi xác nhận sample PID | Có thể ảnh hưởng process không liên quan | Chỉ terminate process do bài tập tạo |

## 23. Câu hỏi tự đánh giá

1. Vì sao `shutdown_requested` phải khác `worker_stopped`?
2. Tại sao cần đóng admission gate trước khi drain?
3. Vì sao process cha phải thu exit status sau khi wait child?
4. Exit status của lệnh gửi signal có giống exit status của child không?
5. Vì sao forced termination có thể làm mất `cleanup_completed` event?
6. OS thường thu hồi những loại resource nào khi process exit?
7. Vì sao temporary file có thể còn dù file handle đã đóng?
8. Parent chết có bảo đảm child process cũng chết không?
9. Client timeout có chứng minh remote operation chưa commit không?
10. Vì sao cần nhiều run và ghi lại environment để so sánh?

## 24. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể:

- Vẽ hoặc giải thích lifecycle của sample process.
- Ghi nhận event theo thứ tự có thể kiểm tra.
- Phân biệt request stop, worker stopped và process exited.
- Thu exit status của child từ parent đúng cách.
- Chỉ ra tài nguyên nào được application cleanup và tài nguyên nào do OS thu hồi.
- So sánh resource inventory sau graceful và forced termination.
- Giải thích giới hạn của một lần chạy và những khác biệt theo platform.
- Đề xuất cách recovery cho file, child process hoặc remote operation còn sót.

Không cần mọi lần chạy có timestamp hoặc exit status giống nhau. Điều cần nhất quán là contract và invariant: không nhận work mới sau admission close; resource không bị đóng khi còn được worker sử dụng; exit status được thu từ đúng process; và forced termination không bị nhầm với graceful cleanup.

## 25. Cách tư duy về trình tự dừng, exit code và cleanup

~~~text
             START SAMPLE PROCESS
                     |
             RECORD BASELINE STATE
                     |
             RUN WORKER / CREATE TEMP
                     |
              REQUEST SHUTDOWN
                     |
             CLOSE ADMISSION GATE
                     |
              DRAIN / STOP WORKER
                     |
             CLEANUP APPLICATION RESOURCES
                     |
              SELECT APPLICATION EXIT CODE
                     |
                 PROCESS EXIT
                     |
             PARENT WAITS / RECORDS STATUS
                     |
              INSPECT REMAINING RESOURCES
                     |
             COMPARE WITH FORCED STOP RUN
~~~

Bài thực hành giúp phân biệt ba bằng chứng: **event log** mô tả trình tự mà ứng dụng ghi nhận, **exit status** cho biết process cha quan sát kết quả kết thúc, và **resource inventory** cho biết tài nguyên nào còn tồn tại sau đó. Không nguồn nào riêng lẻ mô tả toàn bộ shutdown.

Khi kiểm tra một chương trình runtime, hãy xác định **ai yêu cầu dừng, admission đóng lúc nào, công việc nào còn in-flight, worker kết thúc ra sao, cleanup bước nào thành công/thất bại, process cha nhận status nào và resource nào còn sót**. So sánh graceful shutdown với forced termination trong một môi trường thử nghiệm cô lập sẽ giúp hiểu lifecycle, OS resource reclamation và recovery của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
