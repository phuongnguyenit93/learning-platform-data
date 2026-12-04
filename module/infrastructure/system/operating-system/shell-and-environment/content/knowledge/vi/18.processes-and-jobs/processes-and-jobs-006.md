# Chờ tác vụ và thu nhận trạng thái kết thúc

Khi một shell khởi chạy công việc ở chế độ nền, điều khiển thường quay về prompt hoặc script **trước khi công việc kết thúc**. Thời điểm “lệnh đã được khởi chạy” không đồng nghĩa với “lệnh đã hoàn tất”, và càng không bảo đảm thành công. Để xây dựng tự động hóa đáng tin cậy, người vận hành phải biết **đang chờ đối tượng nào**, **thu trạng thái từ đâu** và **kết luận kết quả theo hợp đồng nào**.

Trong **Bash**, các công cụ quan trọng là `&`, `$!`, `wait`, `$?`, bảng job và cơ chế exit status. Trong **PowerShell**, cần phân biệt hai mô hình khác nhau: **PowerShell background job** với `Start-Job`, `Wait-Job`, `Receive-Job`; và **tiến trình hệ điều hành** với `Start-Process -PassThru`, `WaitForExit()`, `ExitCode`. Cả hai nhóm đều hỗ trợ chờ, nhưng đối tượng trạng thái và cách lấy kết quả không tương đương nhau.

Bài học thuộc chương **Tiến trình và tác vụ** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**: làm chủ shell, đường dẫn, quoting, biến môi trường, luồng vào/ra, pipeline, mã thoát, script, kiểm soát tiến trình và phân biệt Bash với PowerShell để tự động hóa an toàn, dễ kiểm tra.

**Sau bài này, bạn có thể:**

- Giải thích sự khác nhau giữa process, job, task được chạy nền và pipeline.
- Khởi chạy hai tác vụ Bash song song, lưu đúng PID, chờ từng tác vụ và lấy đúng exit status.
- Hiểu vì sao `wait` không đối số, `$?`, `jobs` và `$!` có phạm vi và giới hạn khác nhau.
- Sử dụng `wait -n` có kiểm tra phiên bản khi cần xử lý tác vụ kết thúc trước.
- Kết hợp `pipefail`, `PIPESTATUS`, stderr và exit code để không bỏ sót lỗi trong pipeline.
- Chạy và chờ PowerShell job, thu dữ liệu/error stream và phân biệt `Completed` với “thành công về nghiệp vụ”.
- Chờ native process, lấy exit code và xử lý timeout có kiểm soát.
- Thiết kế cleanup, cancellation, logging và chính sách thất bại cho script chạy trong CI.
- Tự kiểm tra các tình huống “không có dữ liệu”, “không chờ được” và “tác vụ đã chạy xong nhưng báo lỗi”.

## 1. Bốn câu hỏi phải tách biệt

Một workflow bất đồng bộ cần trả lời ít nhất bốn câu hỏi:

| Câu hỏi | Ví dụ | Tín hiệu cần quan sát |
| --- | --- | --- |
| **Đã khởi chạy chưa?** | Shell đã tạo process/job chưa? | PID/job object hoặc lỗi khởi chạy |
| **Đã kết thúc chưa?** | Công việc còn đang chạy không? | `wait`, `Wait-Job`, `WaitForExit()` |
| **Kết thúc ra sao?** | Code 0, 2, tín hiệu, exception? | Exit status, `ExitCode`, job state/error record |
| **Kết quả có hợp lệ không?** | Có đủ file để xử lý tiếp không? | Kiểm tra output, schema và tiêu chí nghiệp vụ |

Ví dụ: tác vụ ghi file JSON có thể kết thúc code `0` nhưng tạo JSON thiếu trường bắt buộc do lỗi logic. Ngược lại, một công cụ tìm kiếm trả code `1` có thể biểu thị “không có kết quả” theo **hợp đồng riêng của chính công cụ** chứ không nhất thiết là sự cố hệ thống.

**Không được lấy việc công việc “không còn chạy” làm bằng chứng thành công.**

## 2. Process, job và pipeline không đồng nghĩa

~~~text
Shell / script điều phối
         |
         +-- Lệnh chạy trước foreground ------> hoàn thành rồi mới trả điều khiển
         |
         +-- Background child process (Bash &) -----+
         |                                         |
         +-- Background child process (Bash &) -----+--> wait từng child
         |
         +-- PowerShell Start-Job --> Job object --> Wait-Job --> Receive-Job
         |
         +-- PowerShell Start-Process --> Process object --> WaitForExit --> ExitCode
~~~

**Process** là tiến trình do hệ điều hành quản lý, có định danh như PID, quyền và vòng đời riêng. **Bash job** là đơn vị shell theo dõi, có thể gồm một tiến trình hoặc một pipeline gồm nhiều tiến trình. **PowerShell job** là đối tượng quản lý tác vụ theo cơ chế job engine của PowerShell; một job có thể chạy ngoài process hoặc một kiểu khác tùy command/provider.

Một **pipeline** là chuỗi các lệnh nối luồng dữ liệu. Trạng thái của toàn pipeline và trạng thái của từng bước có thể khác nhau; vì vậy một pipeline chạy nền cần được đánh giá theo **quy tắc pipeline**, không chỉ PID của một lệnh.

Các từ “background”, “asynchronous” và “parallel” cũng không hoàn toàn giống nhau. Chạy nền có nghĩa caller không phải chờ ngay tại thời điểm khởi chạy; có hai background jobs chưa bảo đảm cả hai được lập lịch chạy đồng thời trong mọi môi trường.

## 3. Bash: foreground và background với dấu &

Chạy ở foreground:

~~~bash
sleep 2
printf 'Sleep finished\n'
~~~

Shell thường chờ `sleep` kết thúc rồi mới chạy `printf`.

Chạy ở background:

~~~bash
sleep 2 &
printf 'Caller continues immediately\n'
~~~

Dấu `&` là **toán tử điều khiển của Bash**, không phải một phần tên lệnh `sleep`. Shell khởi chạy công việc nền, sau đó có thể thực thi câu lệnh tiếp theo trước khi `sleep` hoàn thành.

Đặt trong script, một công việc có mã thoát rõ ràng:

~~~bash
(
    sleep 1
    exit 7
) &

pid=$!
printf 'Started child PID=%s\n' "$pid"
~~~

`$!` của Bash phản ánh PID liên quan tới **công việc nền được khởi chạy gần nhất** trong ngữ cảnh đó. Nếu bắt đầu một công việc nền khác trước khi lưu, bạn có thể mất PID cần chờ.

### 3.1. Vì sao dùng subshell (…) cho ví dụ?

~~~bash
(
    printf 'Worker running\n'
    sleep 1
    exit 7
) &
~~~

Nhóm `(...)` tạo môi trường subshell, cho phép viết nhiều câu lệnh như một công việc nền và chủ động chọn exit code cuối. Các biến được thay đổi bên trong subshell thông thường không quay ngược vào parent shell; muốn trao đổi dữ liệu, cần output, file, pipe hoặc cơ chế IPC rõ ràng.

**Không đặt `exit 7` bên ngoài `(...)` nếu đang thực hành trong shell tương tác**, vì `exit` ở shell hiện tại có thể đóng phiên làm việc.

### 3.2. Cần lưu PID ngay sau khi khởi chạy

~~~bash
(sleep 1; exit 0) &
first_pid=$!

(sleep 2; exit 4) &
second_pid=$!

printf 'first=%s second=%s\n' "$first_pid" "$second_pid"
~~~

Mỗi PID được lưu ngay sau `&` tương ứng. Không dùng `ps | grep` để đoán PID dựa trên tên command khi đã có `$!`; nhiều process có thể trùng command line, PID có thể được tái sử dụng và grep có thể khớp sai.

## 4. Bash: wait PID và lấy trạng thái ngay

Để chờ một child:

~~~bash
(sleep 1; exit 7) &
pid=$!

if wait "$pid"; then
    printf 'Child succeeded\n'
else
    status=$?
    printf 'Child failed: exit status=%s\n' "$status" >&2
fi
~~~

`wait "$pid"` chờ child/job tương ứng theo khả năng theo dõi của **shell gọi** và trả exit status mà Bash thu được. Giá trị không phải “kết quả in trên stdout” của child; nó là **trạng thái kết thúc**.

Phân biệt:

- `0` thường được convention là thành công.
- Số khác `0` thường biểu thị một trạng thái bất thường; ý nghĩa chính xác do chương trình định nghĩa.
- Các giá trị liên quan tín hiệu thường có dạng lớn hơn 128 trong Bash, nhưng không nên hard-code ý nghĩa toàn bộ mã số mà không biết platform.
- PID không phải child mà shell có thể chờ, hoặc định danh job không hợp lệ, có thể khiến `wait` trả nonzero thay vì thu trạng thái công việc mong muốn.

### 4.1. Lưu status trước khi chạy lệnh khác

~~~bash
(sleep 1; exit 7) &
pid=$!

wait "$pid"
status=$?

printf 'Exit status was %s\n' "$status"
~~~

Nếu bạn chạy `printf` **trước** `status=$?`, `$?` thường đã phản ánh status của `printf`, không phải của `wait`.

Một ví dụ dễ sai:

~~~bash
# Sai nếu mục tiêu là giữ mã status gốc:
# if ! wait "$pid"; then
#     status=$?
# fi
~~~

Dấu `!` đảo trạng thái logic để kiểm tra. Trong nhánh then, `$?` có thể là `0` của biểu thức đảo, **không phải nonzero code gốc**. Mẫu `if wait ...; then ... else status=$?; fi` tránh mất mã gốc.

### 4.2. wait không thể chờ mọi PID tùy ý

`wait` của shell được thiết kế cho **child process/job mà shell đó quản lý**. Không thể cứ có một PID từ file log, SSH hoặc `ps` rồi giả định `wait "$pid"` sẽ lấy exit code.

Khi cần chờ **một process không phải child**, có thể dùng công cụ giám sát tiến trình phù hợp, nhưng việc process biến mất chỉ cho biết không còn hiện diện; thông thường bạn **không thể phục hồi exit status của process xa lạ** chỉ bằng PID. Thiết kế hệ thống phải để parent hoặc supervisor gốc thu và công bố trạng thái.

## 5. Bash: chờ nhiều child và tổng hợp kết quả

Ví dụ chạy hai tác vụ nền độc lập:

~~~bash
#!/usr/bin/env bash

(sleep 1; exit 0) &
pid_a=$!

(sleep 2; exit 5) &
pid_b=$!

if wait "$pid_a"; then
    status_a=0
else
    status_a=$?
fi

if wait "$pid_b"; then
    status_b=0
else
    status_b=$?
fi

printf 'Task A status=%s\n' "$status_a"
printf 'Task B status=%s\n' "$status_b"

if (( status_a != 0 || status_b != 0 )); then
    printf 'At least one task failed\n' >&2
    exit 1
fi
~~~

Cả hai công việc được khởi chạy **trước khi** chương trình chờ `pid_a`, nên thời gian xử lý có thể chồng nhau. Dù `pid_b` hoàn thành sớm, script vẫn có thể đang chờ `pid_a`; Bash giữ thông tin exit status theo quy tắc job/child tương ứng cho các PID có thể chờ.

**Hợp đồng của ví dụ:** toàn bộ công việc chỉ thành công nếu **cả A và B đều trả 0**. Khi bất kỳ tác vụ nào lỗi, script điều phối trả `1`. Có hệ thống cần giữ chính mã thất bại đầu tiên thay vì `1` chung; hãy định nghĩa điều đó trong tài liệu CLI.

### 5.1. Vì sao wait không đối số chưa đủ?

~~~bash
(sleep 1; exit 3) &
(sleep 1; exit 4) &

wait
printf 'wait-without-args returned %s\n' "$?"
~~~

Trong Bash, `wait` **không kèm PID/job ID** chờ tất cả các background jobs đang được shell theo dõi theo quy tắc của nó, nhưng có thể trả `0` sau khi hoàn tất mà **không tổng hợp các mã lỗi riêng**. Do đó, không được viết `wait; echo success` rồi kết luận cả hai công việc đều thành công.

**Muốn tổng hợp lỗi, lưu PID và `wait` riêng cho từng tác vụ.**

### 5.2. Không nên wait một PID nhiều lần để lấy cùng mã

Khi trạng thái của một child đã được tiêu thụ hoặc không còn được shell lưu, lời gọi `wait` tiếp theo cho cùng PID có thể không trả lại exit code ban đầu theo ý định của bạn. Mẫu an toàn là **chờ một lần, lưu status vào biến**, rồi sử dụng biến đó ở các bước khác.

## 6. Bash: job ID, jobs và điều khiển công việc tương tác

Trong shell Bash tương tác với **job control**, người dùng có thể thấy những dạng như:

~~~text
[1] 12345
[2] 12346
~~~

`[1]` là **job number** do shell hiển thị, `12345` thường là PID liên quan. Một job có thể gồm nhiều process trong một pipeline, nên job number không đồng nghĩa một PID tùy ý.

Các lệnh thường gặp:

~~~bash
jobs
jobs -l
jobs -p
~~~

- `jobs` báo những job mà **shell hiện tại** quản lý.
- `jobs -l` có thể hiển thị thêm PID.
- `jobs -p` in thông tin PID theo định dạng hỗ trợ; không phải công cụ liệt kê mọi process của hệ điều hành.
- Trong phiên tương tác, `fg` và `bg` giúp chuyển trạng thái foreground/background cho job phù hợp.

Ví dụ trong Bash tương tác có job control:

~~~bash
sleep 5 &
jobs
wait %1
~~~

`%1` là **jobspec** thuộc bảng job của chính shell hiện tại, không phải string PID số `1`. Trong script không tương tác, job control thường **không bật theo cách của shell tương tác**, và cách xử lý jobspec có thể khác; sử dụng **PID đã lưu trong biến** thường rõ và bền hơn.

### 6.1. jobs không thay thế wait

`jobs` có thể hiển thị `Running` hoặc `Done` nhưng không tạo ra hợp đồng “mỗi task trả status nào” cho chương trình điều phối. `wait` là công cụ lấy trạng thái; nếu đã mất quyền chờ vì job không thuộc shell này, không thể suy status gốc từ việc `jobs` không còn thấy nó.

### 6.2. Kết thúc terminal và job nền

Một child nền không mặc nhiên sống qua mọi trường hợp terminal bị đóng, shell nhận SIGHUP hoặc phiên SSH kết thúc. `nohup`, `disown`, `setsid`, `tmux` và service manager có các mục tiêu khác nhau; **không cái nào bảo đảm bạn sẽ gọi lại `wait` ở một shell mới để lấy exit code của child cũ**.

Muốn job chạy lâu bền và có trạng thái sau khi đăng xuất, hãy dùng supervisor/scheduler thích hợp (systemd, job scheduler, CI runner, container orchestrator hoặc một dịch vụ quản lý tác vụ), đồng thời thiết kế nơi lưu **ID, trạng thái và log** bền vững.

## 7. Bash: wait -n và “tác vụ nào xong trước?”

Bash hiện đại hỗ trợ `wait -n` để chờ một job/child **tiếp theo** hoàn thành, thay vì luôn đợi một PID cụ thể theo thứ tự khởi chạy:

~~~bash
(sleep 1; exit 3) &
pid_a=$!

(sleep 2; exit 0) &
pid_b=$!

# Chờ tác vụ tiếp theo kết thúc.
if wait -n "$pid_a" "$pid_b"; then
    printf 'One task completed successfully\n'
else
    status=$?
    printf 'One task completed with status %s\n' "$status" >&2
fi
~~~

`wait -n` có ích cho worker pools nhưng có những giới hạn:

- Đây là **Bash extension**, không phải cú pháp POSIX `sh` bắt buộc.
- Lệnh chọn một trong những job/child có thể chờ; nếu không có job thích hợp, Bash có thể trả status biểu thị không chờ được (thường `127`).
- Một số phiên bản/điều kiện chỉ coi các child **đang chạy** là ứng viên của `wait -n`, nên nếu các child đã hoàn thành trước lúc gọi, không được coi nó là một hàng đợi bền vững các kết quả chưa đọc.
- `wait -n` đơn lẻ trả **trạng thái** của tác vụ đã hoàn thành; để xác định **tác vụ nào**, cần cơ chế gắn ID bổ sung.

Bash 5.1+ có `wait -p variable` để đưa định danh job/PID được chờ vào biến. Nếu dùng tính năng này, kiểm tra phiên bản Bash đích, đặt biến nhận dạng ở trạng thái xác định trước và xử lý trường hợp không có job nào được chờ.

Đối với **ít tác vụ đã biết**, cách `wait "$pid_a"` và `wait "$pid_b"` riêng vẫn đơn giản, dễ kiểm tra và ít lệ thuộc phiên bản hơn.
## 8. Bash: chờ pipeline và hiểu exit status của từng bước

Một pipeline có thể có nhiều process:

~~~bash
printf 'a\nb\n' | grep 'a' | wc -l
~~~

Với Bash, theo mặc định exit status của pipeline thường là status của **lệnh cuối**. Nếu một lệnh trước đó lỗi còn lệnh cuối trả `0`, script có thể tưởng pipeline thành công.

### 8.1. set -o pipefail

~~~bash
set -o pipefail

if printf 'a\n' | grep 'not-found' | wc -l; then
    printf 'Pipeline status is zero\n'
else
    status=$?
    printf 'Pipeline status=%s\n' "$status" >&2
fi
~~~

Với `pipefail`, một pipeline trả `0` khi tất cả các lệnh có status `0`; nếu có các lệnh nonzero, status toàn pipeline theo Bash thường phản ánh **lệnh thất bại nằm phải nhất**. Điều đó không tự động nói lệnh nào lỗi khi nhiều lệnh cùng thất bại.

**Lưu ý:** `grep` trả `1` khi không có match theo contract thông thường. Nếu “không có kết quả” là bình thường, không nên áp dụng chính sách “mọi nonzero đều lỗi nghiêm trọng” mà không xét ngữ nghĩa chương trình.

### 8.2. PIPESTATUS: thu từng trạng thái ngay

Bash có mảng đặc biệt `PIPESTATUS` để lưu status của các command trong **pipeline foreground** vừa chạy:

~~~bash
printf 'a\nb\n' | grep 'not-found' | wc -l

# Phải chụp ngay, trước khi chạy command khác.
statuses=("$${PIPESTATUS[@]}")

printf 'printf=%s grep=%s wc=%s\n' \
    "${statuses[0]}" "${statuses[1]}" "${statuses[2]}"
~~~

Phép gán mảng `statuses=("${PIPESTATUS[@]}")` sao chép trạng thái của từng lệnh trước khi câu lệnh tiếp theo ghi đè `PIPESTATUS`. Đây là cú pháp mảng của Bash; POSIX `sh` không bảo đảm hỗ trợ.

Khi pipeline chạy **nền**, `$!` và `wait` cho job nền không tự cung cấp mảng `PIPESTATUS` của từng process con ra cho parent. Nếu cần từng trạng thái của một pipeline nền, có thể chạy một **wrapper Bash** bên trong child để thu các status và xuất một bản báo cáo riêng, hoặc tổ chức thành các tác vụ riêng có PID riêng.

### 8.3. Nên làm gì khi pipeline “thành công giả”?

~~~bash
# Hợp đồng: tất cả các bước của pipeline phải thành công.
set -o pipefail

if producer | transformer | consumer; then
    printf 'Pipeline completed\n'
else
    status=$?
    printf 'Pipeline failed: %s\n' "$status" >&2
fi
~~~

`producer`, `transformer`, `consumer` chỉ là tên minh họa; cần thay bằng công cụ có thật. Nếu consumer chủ động kết thúc sớm (`head` là ví dụ), producer có thể nhận SIGPIPE và trả nonzero — đó là một điều kiện cần được phân loại theo hợp đồng, không cứ thấy status liên quan tín hiệu là “lỗi hạ tầng”.

## 9. Bash: lỗi tín hiệu, stop, termination và mã 128+

Trên Unix-like, một process có thể dừng bởi tín hiệu như `SIGINT` hoặc `SIGTERM` thay vì gọi `exit N`. Trong Bash, status quan sát thường theo quy ước **128 + số hiệu tín hiệu** đối với process kết thúc do tín hiệu; chẳng hạn `130` thường tương ứng SIGINT và `143` thường tương ứng SIGTERM trên hệ có số hiệu tương ứng.

**Không dùng quy ước đó như một API không đổi trên mọi shell/OS**: cách mã hóa và số hiệu tín hiệu có thể khác. Một ứng dụng cũng có thể tự gọi `exit 130`, nên nhìn số `130` không luôn chứng minh signal thực sự đã được gửi.

Ví dụ mô phỏng trạng thái không thành công mà không gửi tín hiệu:

~~~bash
(
    printf 'Task simulated a cancellation\n' >&2
    exit 130
) &
pid=$!

if wait "$pid"; then
    printf 'Success\n'
else
    status=$?
    printf 'Task nonzero status=%s\n' "$status" >&2
fi
~~~

Đây là process **chủ động exit 130**, không phải thí nghiệm gửi SIGINT. Mục tiêu là dạy cách lưu/diễn giải status, tránh ngắt nhầm tiến trình của người dùng.

### 9.1. “Stopped” không giống “Exited”

Trong shell tương tác có job control, một job có thể ở trạng thái **stopped/suspended** sau tín hiệu stop, nhưng process chưa kết thúc. Job khi đó chưa có **exit code cuối cùng** của tác vụ.

Bash cung cấp những tùy chọn `wait` liên quan cách chờ thay đổi trạng thái (ví dụ `-f` khi job control bật). Nếu bài toán yêu cầu kết quả **sau khi process thực sự chấm dứt**, cần xác định đúng trạng thái đích và thử theo Bash version/job-control mode. Với script không tương tác, thường đơn giản hơn để các child chạy đến exit rồi `wait "$pid"`.

## 10. Bash: trap, cleanup và những giới hạn khi hủy

Một script điều phối nhiều child có thể cần xử lý tín hiệu dừng. Việc cleanup cần **chỉ nhắm các child do chính script khởi chạy và đang quản lý**, không tìm theo tên command rồi gửi tín hiệu đến mọi process giống nhau.

Mẫu cấu trúc an toàn về ownership:

~~~bash
#!/usr/bin/env bash

child_pids=()

cleanup() {
    # Thực hiện cleanup riêng của script tại đây.
    # Việc dừng child bằng kill cần chính sách rõ về ownership,
    # thời gian cho phép graceful shutdown và signal escalation.
    :
}

on_interrupt() {
    printf 'Interrupted; stopping coordinator\n' >&2
    exit 130
}

trap cleanup EXIT
trap on_interrupt INT

(sleep 1; exit 0) &
child_pids+=("$!")

(sleep 2; exit 0) &
child_pids+=("$!")

failed=0
for pid in "${child_pids[@]}"; do
    if wait "$pid"; then
        :
    else
        failed=1
    fi
done

exit "$failed"
~~~

Tác vụ giả lập chỉ dùng `sleep` và `exit`, không ghi/xóa dữ liệu. Trong hệ thống production, chỉ định trap không có nghĩa tự bảo đảm mọi child được kết thúc hoặc mọi tài nguyên được phục hồi.

**Các giới hạn phải biết:**

- `SIGKILL` không thể được trap để cleanup; host mất điện cũng vậy.
- Khi parent bị ngắt, một số child có thể còn chạy tùy process group/session và loại tín hiệu.
- Gửi `kill -TERM "$pid"` chỉ hợp lý khi xác minh đó là child đang sở hữu; PID có thể tái sử dụng sau khi child kết thúc.
- `trap ... EXIT` dọn tài nguyên thuộc coordinator, không tự rollback output mà child đã ghi.
- Nếu có nhiều process trong một pipeline/job group, quản lý riêng PID khác với quản lý cả process group.
- Trong shell có `set -e`, một `wait` trả nonzero không được guard có thể kết thúc script trước khi các child khác được xử lý; dùng `if wait ...; then ... else ... fi`.

### 10.1. kill -0 không thu exit code

~~~bash
# Chỉ dùng cho PID của một child đã được ghi nhận.
if kill -0 "$pid" 2>/dev/null; then
    printf 'PID may exist and be signalable\n'
fi
~~~

`kill -0` thường kiểm tra sự tồn tại và quyền gửi tín hiệu, **không chờ child** và **không thu mã thoát**. Nó cũng có thể thấy zombie hoặc nhầm PID được tái sử dụng. Vì vậy không dùng chuỗi polling `kill -0` để thay `wait` khi có quyền chờ child.

## 11. Timeout: hết hạn chờ không đồng nghĩa đã kết thúc

Có ba chính sách khác nhau:

1. **Đợi vô hạn** tới khi child hoàn tất.
2. **Ngừng đợi sau thời gian giới hạn**, nhưng để child tiếp tục chạy.
3. **Yêu cầu dừng child khi hết hạn**, rồi chờ quá trình hủy hoàn tất.

Không dùng chung một nhãn `timeout` cho cả ba mà không mô tả hành vi sau đó.

### 11.1. GNU timeout: tiện nhưng cần hiểu exit status

Trên hệ có GNU coreutils `timeout`:

~~~bash
# Chỉ chạy sleep, không tác động file.
timeout 2s sleep 5
status=$?

printf 'timeout wrapper status=%s\n' "$status"
~~~

Trong cấu hình GNU `timeout` thông thường, mã `124` được dùng khi hết thời gian và wrapper đã xử lý timeout; có các mã riêng cho lỗi gọi command, lỗi wrapper hoặc trường hợp bị tín hiệu/kill. Tùy chọn như `--preserve-status` thay đổi cách trả status. Đây không phải lệnh có cùng tính năng/mặc định trên mọi macOS/BSD hoặc POSIX `sh` tối thiểu.

Nếu cần timeout với **chính sách không dừng child**, không nên áp dụng `timeout` cho đến khi đã hiểu nó gửi tín hiệu gì và việc dừng có phù hợp với tác vụ không. Với một process đang ghi dữ liệu, việc hủy cưỡng bức có thể để lại output không hoàn chỉnh.

### 11.2. Timeout phải được báo khác lỗi nghiệp vụ

Ví dụ hợp đồng:

| Tình huống | Kết quả điều phối nên báo |
| --- | --- |
| Child trả 0 trong hạn | Thành công |
| Child trả nonzero trong hạn | Thất bại theo exit code |
| Coordinator hết hạn đợi, child vẫn chạy | Timed out / chưa biết trạng thái cuối |
| Đã gửi yêu cầu hủy, child chưa dừng | Cancellation pending |
| Child bị hủy và đã reaped | Cancelled với trạng thái cuối được ghi nhận |

Không viết “job failed with code 124” nếu bạn không biết `124` đến từ wrapper timeout hay chính chương trình đích. Ghi cả **nguồn trạng thái** (process, wrapper, scheduler, job engine) nếu cần điều tra.

## 12. Bash: stdout, stderr và status là ba tín hiệu độc lập

Một child có thể ghi cả output và diagnostic:

~~~bash
(
    printf 'DATA: 2 records\n'
    printf 'WARN: fallback enabled\n' >&2
    exit 0
) &
pid=$!

if wait "$pid"; then
    printf 'Child exited 0\n'
else
    status=$?
    printf 'Child exited %s\n' "$status" >&2
fi
~~~

Đọc output cho biết **child đã in gì**, còn `wait` cho biết **child kết thúc thế nào**. Một chương trình có thể ghi warning vào stderr và vẫn thành công; ngược lại, chương trình có thể trả nonzero mà không ghi stderr.

Khi nhiều background children dùng chung stdout, dòng dữ liệu từ các tác vụ có thể **xen kẽ hoặc trộn thứ tự**, đặc biệt nếu output dài/nhiều lần ghi. Chỉ ghép stdout của nhiều child khi hợp đồng downstream chấp nhận điều đó.

### 12.1. Thu output theo từng child

Trong workflow thực tế, có thể hướng mỗi child tới một file tạm hoặc pipe riêng và chờ xong trước khi đọc. Ví dụ:

~~~bash
log_a=$(mktemp) || exit 1
log_b=$(mktemp) || {
    rm -f -- "$log_a"
    exit 1
}

cleanup_logs() {
    rm -f -- "$log_a" "$log_b"
}
trap cleanup_logs EXIT

(
    printf 'A: completed\n'
    exit 0
) >"$log_a" 2>&1 &
pid_a=$!

(
    printf 'B: failed intentionally\n'
    exit 6
) >"$log_b" 2>&1 &
pid_b=$!

if wait "$pid_a"; then status_a=0; else status_a=$?; fi
if wait "$pid_b"; then status_b=0; else status_b=$?; fi

printf 'Task A output:\n'
cat -- "$log_a"
printf 'Task B output:\n'
cat -- "$log_b"

printf 'A=%d B=%d\n' "$status_a" "$status_b"
~~~

Hai tệp tạm được tạo bằng `mktemp` để tránh tên cố định; `trap` chỉ dọn những file do ví dụ tạo. Lệnh `2>&1` **gộp stderr vào stdout của từng child** trong chính file log của child đó. Khi cần giữ tách Error và Success, dùng hai file riêng cho mỗi child.

**Lưu ý:** ví dụ minh họa cơ chế thu log và code, không phải một giao thức log đầy đủ. File tạm có thể chứa dữ liệu nhạy cảm; cần đặt quyền và thư mục tạm phù hợp. `cat` sau khi wait cũng có thể thất bại; trong workflow nghiêm ngặt cần kiểm tra cả lỗi đọc/ghi log.

## 13. Bash: không được đánh mất status khi xử lý job theo nhóm

Một số mẫu dễ gây sai:

~~~bash
# A. Không tổng hợp lỗi từng job:
# job_a &
# job_b &
# wait
# echo "Everything succeeded"

# B. Không chờ child mà đã đọc file output:
# producer > report.json &
# cat report.json

# C. Không giữ đúng PID:
# job_a & job_b &
# pid=$!    # Chỉ lưu thông tin của job gần nhất.

# D. Đảo status rồi đọc $?:
# if ! wait "$pid"; then
#     status=$?  # Không còn là nonzero code gốc.
# fi
~~~

Cách đúng về nguyên tắc:

~~~bash
job_a & pid_a=$!
job_b & pid_b=$!

if wait "$pid_a"; then a=0; else a=$?; fi
if wait "$pid_b"; then b=0; else b=$?; fi

if (( a == 0 && b == 0 )); then
    printf 'All children exited zero\n'
else
    printf 'Some children failed: A=%s B=%s\n' "$a" "$b" >&2
fi
~~~

`job_a` và `job_b` ở ví dụ cuối là các hàm/lệnh **do ứng dụng định nghĩa**, không phải builtin có sẵn. Trong production, chỉ gọi chúng sau khi đã xác minh tên hàm, input, quyền và các side effect.

### 13.1. Mã thoát của coordinator phải có hợp đồng

Một coordinator có thể chọn:

- Trả `0` nếu tất cả tác vụ trả `0`.
- Trả `1` nếu một hoặc nhiều tác vụ lỗi.
- Trả mã lỗi **đầu tiên** để caller phân loại nguyên nhân.
- Trả trạng thái riêng cho timeout/cancelled.
- Trả một bản báo cáo có cấu trúc gồm `job_id`, `exit_code`, `completed`, `error`, đồng thời mã thoát tổng hợp.

Không có lựa chọn nào đúng cho mọi hệ thống; vấn đề là phải **không âm thầm coi lỗi thành công**.
## 14. PowerShell: Start-Job tạo một job chạy nền

PowerShell có **job engine** để chạy một script block bất đồng bộ:

~~~powershell
$job = Start-Job -Name 'sample' -ScriptBlock {
    Start-Sleep -Seconds 2
    [pscustomobject]@{
        Task   = 'sample'
        Count  = 3
        Status = 'ready'
    }
}

$job
~~~

`Start-Job` trả về **job object** trước khi script block chắc chắn đã hoàn thành. Job object có `Id`, `Name`, `State`, `HasMoreData` và thông tin liên quan.

**Job ID khác PID.** `$job.Id` là định danh job của PowerShell, không phải mã process hệ điều hành; không dùng `Stop-Process -Id $job.Id` hay `kill -9 $job.Id` để dừng job theo kiểu suy đoán.

Job thông thường do `Start-Job` tạo thường chạy trong một PowerShell process nền; những loại job khác (thread job, remote job hoặc job của module) có execution model riêng.

### 14.1. Chờ job rồi nhận output

~~~powershell
$finished = Wait-Job -Job $job

"Job state: $($finished.State)"

$data = Receive-Job -Job $job
$data

Remove-Job -Job $job
~~~

`Wait-Job` chờ job đạt trạng thái kết thúc phù hợp và trả **job object**, không tự trả toàn bộ dữ liệu nghiệp vụ. `Receive-Job` mới lấy dữ liệu và những stream records được job lưu.

Theo mặc định, `Receive-Job` có thể **tiêu thụ** các record được nhận. Nếu cần đọc lại, phải hiểu `-Keep` ở phần sau; không mặc định gọi hai lần sẽ nhận hai bản dữ liệu độc lập.

`Remove-Job -Job $job` chỉ xóa **job do ví dụ tạo**. Đừng viết `Get-Job | Remove-Job -Force` trong phiên shell dùng chung: có thể xóa việc đang làm của người khác.

## 15. PowerShell: State khác trạng thái nghiệp vụ

Những state có thể gặp tùy loại job:

| State | Ý nghĩa khái quát | Có đủ để kết luận thành công? |
| --- | --- | --- |
| `NotStarted` | Chưa chạy | Chưa |
| `Running` | Đang chạy | Chưa |
| `Completed` | Job engine đã ghi nhận hoàn tất | Chưa chắc: có thể có non-terminating error hoặc dữ liệu không hợp lệ |
| `Failed` | Lỗi kết thúc hoặc thất bại do engine ghi nhận | Không; cần đọc error |
| `Stopped` | Bị dừng | Không |
| `Blocked`/`Suspended` | Tạm dừng/chờ điều kiện theo job type | Chưa hoàn thành |

Một số remote/custom job có trạng thái bổ sung. Không suy mọi trạng thái hoạt động giống hệt nhau trên mọi PowerShell job implementation.

### 15.1. Completed vẫn có thể có Write-Error

~~~powershell
$job = Start-Job -ScriptBlock {
    Write-Error 'An optional input failed'
    [pscustomobject]@{ Processed = 2; Skipped = 1 }
}

Wait-Job -Job $job | Out-Null

"State: $($job.State)"

$jobErrors = @()
$data = @(Receive-Job -Job $job -ErrorAction Continue `
    -ErrorVariable jobErrors)

"Errors observed: $($jobErrors.Count)"
$data

Remove-Job -Job $job
~~~

`Write-Error` thường là **non-terminating error**. Script block có thể tiếp tục và job có thể kết thúc ở `Completed` dù có ErrorRecord. Nếu nghiệp vụ yêu cầu mọi input phải hợp lệ, **chỉ kiểm tra `State -eq 'Completed'` là chưa đủ**.

`-ErrorAction Continue` trên `Receive-Job` điều khiển cách caller nhận/display lỗi, **không quay lại sửa cách job đã chạy**.

### 15.2. Failed nên được điều tra bằng Receive-Job

~~~powershell
$job = Start-Job -ScriptBlock {
    throw 'Required input was missing'
}

Wait-Job -Job $job | Out-Null

"State: $($job.State)"

Receive-Job -Job $job -ErrorAction Continue

Remove-Job -Job $job
~~~

`throw` sinh terminating error. Job `Start-Job` thông thường có thể chuyển sang `Failed`; chi tiết lỗi được phát khi `Receive-Job` và có thể được thu như ErrorRecord.

Đừng chỉ parse chuỗi hiển thị màu đỏ để phân loại lỗi. Khi cần tự động hóa, kiểm tra exception, category, error ID và trạng thái hợp đồng của tác vụ.

### 15.3. HasMoreData không phải cờ thành công

`HasMoreData` cho biết job còn output/stream records có thể nhận, **không nói tác vụ thành công hay thất bại**. Một job hoàn tất không output có thể hợp lệ; một job lỗi vẫn có thể đã phát dữ liệu trước đó.

## 16. PowerShell: chờ nhiều job và tổng hợp kết quả

~~~powershell
$jobs = @(
    Start-Job -Name 'alpha' -ScriptBlock {
        Start-Sleep -Seconds 1
        [pscustomobject]@{ Task = 'alpha'; Passed = $true }
    }

    Start-Job -Name 'beta' -ScriptBlock {
        Start-Sleep -Seconds 2
        [pscustomobject]@{ Task = 'beta'; Passed = $true }
    }
)

Wait-Job -Job $jobs | Out-Null

$allPassed = $true

foreach ($job in $jobs) {
    if ($job.State -ne 'Completed') {
        $allPassed = $false
    }

    $received = @(Receive-Job -Job $job -ErrorAction Continue)

    foreach ($item in $received) {
        if (-not $item.Passed) {
            $allPassed = $false
        }
    }
}

Remove-Job -Job $jobs
"All business checks passed: $allPassed"
~~~

Hai job được tạo trước khi `Wait-Job`, nên có thể chạy đồng thời. `Wait-Job -Job $jobs` chờ **tất cả job được truyền** đến trạng thái kết thúc thích hợp. Sau đó script kiểm tra từng `State` và kết quả nghiệp vụ `Passed`.

**Chỗ cần bổ sung trong hệ thống thật:** nếu `Start-Job` thứ hai lỗi trước khi tạo job, `$jobs` có thể không đủ phần tử. Dùng `-ErrorAction Stop` trên bước tạo job khi được hỗ trợ, kiểm tra số job đã tạo, và dọn những job đã tạo nếu gặp lỗi khởi chạy khác.

### 16.1. Chờ job bất kỳ kết thúc trước

`Wait-Job` có tham số `-Any` trong môi trường hỗ trợ:

~~~powershell
# $jobs là danh sách job do script đang sở hữu.
$firstFinished = Wait-Job -Job $jobs -Any

"First finished job: $($firstFinished.Name)"
~~~

Khi xử lý tiếp các job còn lại, tránh đếm hoặc nhận trùng job đầu tiên. Với ít job và không cần kết quả sớm, chờ tất cả rồi duyệt từng job thường đơn giản hơn.
## 17. PowerShell: Wait-Job -Timeout không tự hủy job

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 5
    'finished'
}

# Timeout tính bằng giây; ngừng chờ sớm nếu job chưa xong.
Wait-Job -Job $job -Timeout 1 | Out-Null

if ($job.State -eq 'Running') {
    Write-Warning 'Wait expired; job is still running'
}

# Ví dụ chủ động chờ tiếp rồi mới nhận output.
Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

`Wait-Job -Timeout` giới hạn **thời gian chờ**, không tự dừng job. Nếu cần chờ đến cuối, phải tiếp tục `Wait-Job`; nếu muốn hủy, dùng chính sách riêng cho job thuộc quyền quản lý của script.

- **`Stop-Job`:** yêu cầu dừng job, không mặc nhiên xóa mọi metadata/output.
- **`Remove-Job`:** xóa job khỏi cơ chế quản lý sau khi đã xử lý vòng đời phù hợp.
- **`Stopped`:** không được coi như `Completed thành công`.
- Remote/thread/custom job có thể khác nhau trong hành vi dừng và cleanup.

Không chạy `Get-Job | Stop-Job` trên một session dùng chung vì có thể gián đoạn công việc của người khác.

## 18. PowerShell: Receive-Job, -Keep và output từng phần

Job có thể có cả Success data và các stream chẩn đoán:

~~~powershell
$job = Start-Job -ScriptBlock {
    Write-Output 'DATA'
    Write-Warning 'Using fallback'
    Write-Information 'Job started' -InformationAction Continue
    Write-Verbose 'Diagnostic detail' -Verbose
}

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

`Receive-Job` phát dữ liệu và diagnostic theo cơ chế stream tương ứng. Không coi mọi thứ nhìn thấy ở terminal đều là **đối tượng Success**. Đối với JSON/CSV, giữ các error/warning/verbose ngoài luồng dữ liệu chính.

### 18.1. -Keep không phải “chỉ nhận record mới”

~~~powershell
$job = Start-Job -ScriptBlock { 10; 20 }
Wait-Job -Job $job | Out-Null

$first = @(Receive-Job -Job $job -Keep)
$second = @(Receive-Job -Job $job -Keep)

"First count: $($first.Count)"
"Second count: $($second.Count)"

Remove-Job -Job $job
~~~

`-Keep` giữ những record đã nhận để có thể xem lại. Vì vậy lần nhận sau có thể nhận **cùng dữ liệu cũ**; không cộng dồn mỗi lần mà không chống trùng. Không dùng `HasMoreData` như cờ thành công/thất bại; nó chủ yếu phản ánh data còn để nhận.

### 18.2. Nhận output sớm chưa chắc job hoàn tất

~~~powershell
$job = Start-Job -ScriptBlock {
    'Early'
    Start-Sleep -Seconds 3
    'Final'
}

# Có thể chỉ nhận phần output hiện có.
Receive-Job -Job $job

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

Nếu công việc cần đầu ra đầy đủ, chỉ công bố kết quả khi đã xác minh **job kết thúc và dữ liệu thỏa hợp đồng**, không phải sau khi thấy dòng `Early`.

## 19. PowerShell: biến và function của caller không tự chia sẻ

`Start-Job` thông thường thực thi trong môi trường khác. Đừng giả định nó truy cập cùng biến/function như caller; truyền input rõ ràng:

~~~powershell
$label = 'inventory'
$count = 4

$job = Start-Job -ScriptBlock {
    param([string] $TaskName, [int] $ItemCount)

    [pscustomobject]@{
        Task  = $TaskName
        Count = $ItemCount
    }
} -ArgumentList $label, $count

Wait-Job -Job $job | Out-Null
Receive-Job -Job $job
Remove-Job -Job $job
~~~

Job process có thể **serialize và deserialize** dữ liệu. Một `FileInfo`, process object hoặc custom object nhận từ `Receive-Job` không nhất thiết còn cùng phương thức, handle hay reference identity như trong worker. Các kiểu job khác (thread/remote) có cơ chế chia sẻ hoặc chuyển dữ liệu khác; xác minh theo job type.

Trong một số trường hợp hỗ trợ `$using:variable`, tham chiếu này cũng **không tự bảo đảm đồng bộ thay đổi một biến sống** giữa nhiều process.

### 19.1. Job không tự tồn tại qua phiên đăng nhập mới

Local `Start-Job` thường gắn với session/host quản lý. Không đóng terminal rồi kỳ vọng `Get-Job` ở phiên mới vẫn thấy job/output cũ.

Nếu cần tác vụ chạy qua nhiều phiên, dùng scheduler, system service hoặc orchestration có nơi lưu **task ID, log và trạng thái** bền vững. Một số remote jobs có cơ chế reconnect riêng, nhưng đó không phải mặc định của local `Start-Job`.

## 20. PowerShell: Completed khác Passed

~~~powershell
$job = Start-Job -ScriptBlock {
    [pscustomobject]@{
        Task     = 'validate-sample'
        Passed   = $false
        Problems = 2
    }
}

Wait-Job -Job $job | Out-Null
$result = Receive-Job -Job $job

if ($job.State -ne 'Completed') {
    Write-Error "Job did not complete: $($job.State)"
}
elseif (-not $result.Passed) {
    Write-Error "Validation failed: $($result.Problems) problems"
}
else {
    'Validation passed'
}

Remove-Job -Job $job
~~~

`State` là trạng thái của job engine, còn `Passed` là **kết quả nghiệp vụ**. `Completed` có thể đi cùng `Passed = $false`. Khi script điều phối cần báo fail cho CI, chỉ `Write-Error` thường là non-terminating; cần rethrow hoặc đặt exit code tại ranh giới script/process theo chính sách.
## 21. PowerShell: Start-Process trả Process object, không phải Job

Khi cần chạy **native executable** và thu **exit code số**, dùng `Start-Process -PassThru` hoặc API process phù hợp.

Ví dụ chỉ chạy một PowerShell process con trả mã 7, giả sử có executable `pwsh`:

~~~powershell
$exe = (Get-Command pwsh -CommandType Application `
    -ErrorAction Stop).Source

$process = Start-Process -FilePath $exe `
    -ArgumentList @('-NoProfile', '-Command', 'exit 7') `
    -Wait -PassThru

$exitCode = $process.ExitCode

if ($exitCode -ne 0) {
    Write-Warning "Native process exited with code $exitCode"
}
~~~

`Start-Process -Wait` đợi process theo cơ chế cmdlet. `-PassThru` trả `System.Diagnostics.Process` để đọc `ExitCode`. **Đừng dùng `$LASTEXITCODE` của một lệnh native trước đó** để đánh giá kết quả `Start-Process`.

Trên Windows PowerShell 5.1, có thể dùng `powershell.exe` thay cho `pwsh`. Cách truyền `-ArgumentList` và việc quote argument phức tạp có thể khác giữa phiên bản, nền tảng và executable đích; cần kiểm tra argv mà chương trình thật nhận.

### 21.1. Chạy trước, chờ sau

~~~powershell
$process = Start-Process -FilePath $exe `
    -ArgumentList @('-NoProfile', '-Command', 'exit 0') `
    -PassThru

$process.WaitForExit()
$code = $process.ExitCode

"Native process status: $code"
~~~

`WaitForExit()` chờ **Process object** và không nhận PowerShell jobs. Chỉ đọc `ExitCode` khi process đã thực sự kết thúc.

### 21.2. Timeout tính bằng milliseconds

~~~powershell
$process = Start-Process -FilePath $exe `
    -ArgumentList @('-NoProfile', '-Command', 'Start-Sleep -Seconds 5') `
    -PassThru

$exited = $process.WaitForExit(1000)

if ($exited) {
    "Exit code: $($process.ExitCode)"
}
else {
    Write-Warning 'Wait expired; process may still be running'
    # Coordinator cần quyết định tiếp tục chờ hoặc hủy
    # đúng process mà script đã tạo và sở hữu.
}
~~~

Overload `WaitForExit(1000)` dùng **milliseconds**, khác `Wait-Job -Timeout 1` dùng **seconds**. Nó trả boolean, **không trả exit code**. Khi `$exited` là `$false`, process có thể vẫn chạy nên chưa có mã thoát cuối.

Không gọi `Kill()` vô điều kiện để “giải quyết timeout”: dừng process cần có chính sách ownership, xử lý các child liên quan và tránh để dữ liệu ghi dở.

## 22. Wait-Process, Get-Process và giới hạn lấy mã thoát

`Wait-Process` có thể chờ process bằng ID/name theo nền tảng và phiên bản:

~~~powershell
# Mẫu minh họa, chỉ dùng với PID đã xác minh:
# Wait-Process -Id $process.Id -Timeout 5
~~~

Tuy nhiên:

- `Wait-Process` **không tự trả một mã exit code số** để coordinator kiểm tra.
- `Get-Process` quan sát process nhưng không khôi phục exit status của process không thuộc quyền chờ sau khi process đã biến mất.
- PID có thể bị tái sử dụng; không lấy PID từ log cũ rồi mặc định nó vẫn là tác vụ cần theo dõi.
- Nếu cần trạng thái chính xác của process do script khởi tạo, giữ `Process object` từ `Start-Process -PassThru` hoặc giao diện supervisor phù hợp.

### 22.1. Call operator & và $LASTEXITCODE

~~~powershell
& $exe -NoProfile -Command 'exit 7'
$code = $LASTEXITCODE

if ($code -ne 0) {
    Write-Warning "Direct native call exited $code"
}
~~~

Đây là lời gọi native trực tiếp, đồng bộ theo ngữ nghĩa thông thường của PowerShell. `$LASTEXITCODE` phản ánh mã thoát của native executable vừa gọi; nó không phải mã thoát phổ quát của mọi cmdlet.

**Khác biệt cú pháp:** PowerShell `&` ở **đầu lời gọi** là call operator; Bash `&` ở **cuối một command** đưa công việc chạy nền. Không đổi một thành cái kia khi chuyển script giữa shell.

## 23. Bảng chọn lệnh chờ theo đối tượng

| Việc cần làm | Bash | PowerShell |
| --- | --- | --- |
| Tạo child chạy nền | `command &` | `Start-Process` hoặc `Start-Job` theo yêu cầu |
| Nhận định danh | `$!` | `$process.Id` hoặc `$job.Id` — hai loại ID |
| Chờ child/job | `wait "$pid"` | `WaitForExit()` hoặc `Wait-Job` |
| Thu trạng thái native | Exit status từ `wait` | `ExitCode` của Process object hoặc `$LASTEXITCODE` của lời gọi trực tiếp |
| Chờ toàn bộ | `wait` không đối số nhưng không tổng hợp lỗi riêng | `Wait-Job -Job $jobs` với job collection |
| Nhận dữ liệu job | stdout/stderr/pipe/file theo ứng dụng | `Receive-Job` |
| Xác minh nghiệp vụ | Parse output và status theo contract | `State`, ErrorRecord và data object như `Passed` |
| Timeout | GNU `timeout` hoặc supervisor phù hợp | `Wait-Job -Timeout` hay `WaitForExit(ms)` |
| Hủy | Signal/kill đúng process group có kiểm soát | `Stop-Job` hoặc process termination có chính sách |
| Lưu qua phiên mới | Supervisor/scheduler và log bền vững | Supervisor/scheduler hoặc job type có reconnect rõ |

Không có API duy nhất bao phủ mọi Process và PowerShell Job. **Trước khi chờ, phải biết đối tượng đang chờ là gì.** Đừng lấy trạng thái ở “bảng job” để thay exit code của executable, hoặc lấy PID process làm Job ID.
## 24. Ví dụ hoàn chỉnh Bash: hai tác vụ, hai mã thoát

Mẫu sau chạy hai worker giả lập **không sửa file nguồn**. Coordinator chỉ báo thành công nếu cả hai worker trả `0`.

~~~bash
#!/usr/bin/env bash
set -u

worker_a() {
    sleep 1
    printf 'A completed\n'
    return 0
}

worker_b() {
    sleep 2
    printf 'B simulated failure\n' >&2
    return 6
}

worker_a &
pid_a=$!

worker_b &
pid_b=$!

if wait "$pid_a"; then
    code_a=0
else
    code_a=$?
fi

if wait "$pid_b"; then
    code_b=0
else
    code_b=$?
fi

printf 'Worker A exit=%s\n' "$code_a"
printf 'Worker B exit=%s\n' "$code_b"

if (( code_a != 0 || code_b != 0 )); then
    printf 'Coordinator: at least one worker failed\n' >&2
    exit 1
fi

printf 'Coordinator: all workers succeeded\n'
exit 0
~~~

**Kết quả dự kiến:** A trả `0`, B trả `6`, coordinator trả `1`. Hai worker được khởi chạy trước khi chờ nên có thể thực thi chồng thời gian. Các dòng stdout/stderr từ worker có thể xen kẽ trong terminal; **thứ tự hiển thị không là hợp đồng dữ liệu**.

### 24.1. Vì sao không thay bằng wait không đối số?

~~~bash
# Không đủ để kết luận mọi worker thành công:
# worker_a &
# worker_b &
# wait
# exit $?
~~~

Trong Bash, `wait` không đối số có thể chờ tất cả nhưng trả `0` mà không tổng hợp code `6` của B. Muốn biết task nào lỗi, **lưu PID và mã trạng thái từng task**.

### 24.2. Cần bổ sung gì cho production?

- Giới hạn số worker và lượng CPU/RAM/I/O chúng có thể tiêu thụ.
- Chính sách timeout, interruption, graceful shutdown, cleanup và PID ownership.
- Tách stdout/stderr riêng nếu downstream cần JSON/CSV hoặc log đáng tin cậy.
- Nếu worker ghi file, cần xử lý trạng thái dữ liệu từng phần, rollback/idempotency.
- Không báo `success` trước khi toàn bộ bước bắt buộc xong.
- Có nơi lưu task ID, log và kết quả nếu session có thể kết thúc trước khi job hoàn tất.

## 25. Ví dụ hoàn chỉnh PowerShell: hai job, kiểm tra cả business result

Đoạn sau tự kiểm tra **khởi chạy**, **job state**, **Error stream**, **record count** và **Passed**. Nó chỉ dùng dữ liệu giả lập.

~~~powershell
$jobs = @()
$failed = $false

try {
    $jobs += Start-Job -Name 'task-a' -ErrorAction Stop -ScriptBlock {
        Start-Sleep -Seconds 1
        [pscustomobject]@{
            Task   = 'task-a'
            Passed = $true
            Count  = 3
        }
    }

    $jobs += Start-Job -Name 'task-b' -ErrorAction Stop -ScriptBlock {
        Start-Sleep -Seconds 2
        [pscustomobject]@{
            Task   = 'task-b'
            Passed = $false
            Count  = 0
        }
    }

    if ($jobs.Count -ne 2) {
        throw 'Not all jobs were created'
    }

    Wait-Job -Job $jobs | Out-Null

    foreach ($job in $jobs) {
        if ($job.State -ne 'Completed') {
            $failed = $true
        }

        $errorsForJob = @()
        $results = @(Receive-Job -Job $job -ErrorAction Continue `
            -ErrorVariable errorsForJob)

        if ($errorsForJob.Count -gt 0 -or $results.Count -ne 1) {
            $failed = $true
        }
        elseif (-not $results[0].Passed) {
            $failed = $true
        }

        Write-Information `
            "Job=$($job.Name) State=$($job.State) Errors=$($errorsForJob.Count)" `
            -InformationAction Continue
    }
}
catch {
    $failed = $true
    Write-Error "Coordinator failure: $($_.Exception.Message)" `
        -ErrorAction Continue
}
finally {
    # Chỉ cleanup jobs do script này tạo.
    foreach ($job in $jobs) {
        if ($job.State -eq 'Running') {
            Stop-Job -Job $job -ErrorAction Continue
        }
        Remove-Job -Job $job -Force -ErrorAction Continue
    }
}

if ($failed) {
    throw 'At least one task did not pass'
}

'All tasks passed'
~~~

**Kết quả dự kiến:** A trả `Passed = $true`, B trả `Passed = $false`. Cả hai có thể có `State = Completed`, nhưng coordinator vẫn phát terminating error do dữ liệu nghiệp vụ B không đạt.

Mẫu này dùng `throw` sau `finally` để caller có thể xử lý lỗi. Khi chạy như một script trong **PowerShell process riêng** và CI cần exit code số, entry-point nên có hợp đồng rõ để biến lỗi cuối thành exit code nonzero. Tránh đặt `exit` sâu trong function tái sử dụng hoặc dán `exit` ở terminal tương tác vì có thể kết thúc session.

**Giới hạn:** Với job phát nhiều record, script phải có schema/logic validate riêng. Với job bị `Failed` sau khi đã phát dữ liệu từng phần, không được dùng dữ liệu ấy như báo cáo hoàn chỉnh. Với số job rất lớn, cần worker pool và chính sách giới hạn concurrency, không tạo mọi job cùng lúc.
## 26. Mô hình kết quả chuẩn cho hệ thống điều phối

Trong hệ thống thật, việc chỉ có một chuỗi “Completed” hoặc một mã số đơn lẻ thường chưa đủ để người vận hành đánh giá.

Một bản ghi trạng thái có thể chứa:

~~~json
{
  "task_id": "inventory-2026-01",
  "started": true,
  "finished": true,
  "engine_state": "Completed",
  "exit_code": 0,
  "business_passed": true,
  "partial_output": false,
  "error_count": 0
}
~~~

Đây là **schema minh họa**, không phải object được Bash hay PowerShell tự động trả theo đúng dạng này. Từng trường có ngữ nghĩa khác nhau:

- `started`: trình điều phối đã khởi chạy thành công hay chưa.
- `finished`: công việc có trạng thái cuối hay vẫn chạy.
- `engine_state`: tên trạng thái job engine/supervisor (nếu có).
- `exit_code`: mã kết thúc của process native, có thể là `null` trước khi xong hoặc không áp dụng với job engine không có mã số.
- `business_passed`: dữ liệu đầu ra có thỏa điều kiện nghiệp vụ không.
- `partial_output`: output đã phát có thể chưa phải toàn bộ kết quả.
- `error_count`: số lỗi đã được thu theo hợp đồng, không nhất thiết là số lần một lệnh in stderr.

**Không ép** PowerShell `Job.State` thành native `exit_code` nếu không có hợp đồng chuyển đổi rõ. Tương tự, exit code `0` của native process không tự chứng minh file kết quả có đúng schema.

### 26.1. Phân biệt “chưa rõ” với “thất bại”

Nếu coordinator không còn quyền chờ child hoặc kết thúc trước khi child hoàn tất, trạng thái đúng có thể là **Unknown** thay vì tự kết luận **Failed** hoặc **Succeeded**. Nếu timeout chỉ làm ngừng đợi, cũng phải báo rõ **TimedOut/StillRunning** theo cách thích hợp.

Một bảng trạng thái tổng hợp:

| Khởi chạy | Đã kết thúc | Kiểm tra kết quả | Kết luận |
| --- | --- | --- | --- |
| Không | Không | Không có | LaunchFailed |
| Có | Không | Chưa đủ | Running/Pending |
| Có | Không rõ do mất liên kết quản lý | Không có | Unknown |
| Có | Có, code nonzero/job Failed | Có lỗi | Failed |
| Có | Có, code 0/job Completed | Dữ liệu không đạt | BusinessFailed |
| Có | Có, code 0/job Completed | Dữ liệu đạt | Succeeded |

Mục đích của schema là để không làm mất sự khác biệt giữa **trạng thái chạy** và **trạng thái dữ liệu**.

## 27. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Bash in `Done` dù một worker lỗi | Chỉ gọi `wait` không đối số | Lưu PID và `wait` riêng để lấy từng code |
| `$?` là 0 dù `wait` trước đó khác 0 | Đã chạy lệnh khác trước khi lưu status | Gán `status=$?` ngay sau `wait` |
| `if ! wait...` lưu được 0 khi task lỗi | `!` đảo trạng thái trước khi lấy `$?` | Dùng `if wait; then ... else code=$?; fi` |
| `wait "$pid"` báo không phải child | PID thuộc shell/process khác hoặc trạng thái đã không còn | Parent/supervisor phải thu status |
| `jobs` không liệt kê tiến trình trong hệ thống | Chỉ là job table của shell hiện tại | Dùng quan sát OS để xem process, không suy exit code |
| `wait -n` không thấy job đã xong | Version/điều kiện chỉ chờ job active | Dùng wait từng PID khi cần status đã biết |
| Pipeline được xem là thành công dù bước đầu lỗi | Mặc định status của lệnh cuối | Kiểm tra `pipefail`/`PIPESTATUS` |
| `grep` trả 1 và script báo hỏng toàn bộ | Không-match là trạng thái dự kiến theo contract `grep` | Phân loại exit code theo ứng dụng |
| File kết quả bị đọc trước khi ghi xong | Consumer chạy trước khi producer kết thúc | Chờ producer và xác minh file hoàn chỉnh |
| PowerShell `Wait-Job` xong nhưng không có dữ liệu | Chưa gọi `Receive-Job` | Nhận output và xử lý stream |
| Job có `Completed` nhưng vẫn có lỗi | Non-terminating ErrorRecord không đổi job sang Failed | Thu errors và kiểm tra business result |
| `Receive-Job` lần hai không có kết quả | Lần đầu đã tiêu thụ record | Dùng `-Keep` có chủ đích hoặc lưu local |
| `Receive-Job -Keep` đếm trùng | Lần nhận tiếp có lại record cũ | Deduplicate và phân biệt lịch sử/current |
| `Wait-Job -Timeout` xong nhưng job còn chạy | Timeout không có nghĩa hủy job | Chọn tiếp tục chờ/Stop-Job có kiểm soát |
| `$LASTEXITCODE` có giá trị cũ sau Start-Process | Lấy sai cơ chế status | Đọc `$process.ExitCode` |
| `WaitForExit(1000)` được hiểu là 1000 giây | Giá trị timeout là milliseconds | Xác minh đơn vị API |
| `Wait-Process` không cho mã thoát | Cmdlet chờ không tự trả ExitCode | Giữ Process object hoặc supervisor có status |
| Job không còn sau khi mở terminal mới | Local job gắn với session | Dùng scheduler/supervisor và storage bền vững |
| CI cứ chạy mà không kết thúc | Child/job kẹt, timeout không có cleanup | Giới hạn thời gian, cancellation, resource policy |

### 27.1. Thu thập thông tin môi trường trước khi sửa

Bash:

~~~bash
printf 'Bash version: %s\n' "$BASH_VERSION"
printf 'Shell PID: %s\n' "$$"

# Những job do shell này quản lý, nếu có:
jobs -l
~~~

PowerShell:

~~~powershell
$PSVersionTable.PSVersion
Get-Job | Select-Object Id, Name, State, HasMoreData

# Process PowerShell hiện tại:
Get-Process -Id $PID | Select-Object Id, ProcessName
~~~

Các lệnh trên mang tính quan sát, không tự dừng job. Khi debug môi trường production, **không dump toàn bộ command line, environment hay output nhạy cảm** vào log công khai.

### 27.2. Xác minh vòng đời trước khi dọn

Trước khi gọi `Stop-Job`, `Remove-Job`, `Stop-Process` hoặc gửi tín hiệu, cần có câu trả lời cho:

- Đối tượng này có được chính coordinator khởi tạo không?
- Có người dùng/chương trình nào khác đang quản lý nó không?
- Nó còn là cùng process/job mình lưu ID lúc khởi chạy không?
- Worker đã ghi dữ liệu một phần hay giữ file lock chưa?
- Nếu dừng, có cơ chế rollback và báo trạng thái hủy rõ ràng không?

Không dùng một PID tìm từ `grep` rồi gửi `kill -9` hay dừng tất cả job trong session chỉ vì “máy chạy nhiều process”.

## 28. An toàn, hiệu năng và tính bền vững

### 28.1. Giới hạn số lượng tác vụ đồng thời

Khởi chạy hàng trăm process/job không kiểm soát có thể làm cạn CPU, RAM, file descriptor, network connections hoặc quota của CI. Worker pool nên có **giới hạn concurrency** và cơ chế backpressure.

Với ít job, chạy nền rồi `wait` theo PID là đủ. Với số lượng lớn, một scheduler/worker pool có thể phù hợp hơn một vòng lặp tạo tất cả children cùng lúc.

### 28.2. Trạng thái job cần nguồn lưu bền vững

Trong các hệ thống có thể bị restart, hãy lưu:

- ID của tác vụ ở **supervisor** (không chỉ PID/job ID của shell).
- Thời điểm tạo, bắt đầu, kết thúc và thời hạn.
- Kết quả exit code/exception/status theo nguồn.
- Thông tin retry và số lần thử.
- Vị trí log/đầu ra đã được kiểm soát quyền truy cập.
- Trạng thái partial output và commit nếu có.

Không đặt toàn bộ độ tin cậy của workflow vào `$!` hoặc `$job.Id` rồi kết thúc session điều phối.

### 28.3. Log và exit code không được tiết lộ secret

Worker có thể phát token, dữ liệu cá nhân hoặc đường dẫn nhạy cảm khi gặp lỗi. Chuyển stderr vào file, bật `-Verbose` hay gọi `Receive-Job -Keep` có thể giữ lại thông tin đó lâu hơn dự kiến. Chỉ thu những trường cần thiết, phân quyền file log và có thời gian lưu giữ phù hợp.

### 28.4. Hủy tác vụ có thể để lại dữ liệu một phần

Nếu child đang ghi báo cáo, việc dừng process có thể để lại file bị cắt. Mẫu đáng tin cậy thường là **ghi tệp tạm → hoàn tất và validate → chuyển/commit an toàn**, với cơ chế rollback khi có thể. Chờ đúng không có nghĩa side effect tự được giao dịch hóa.

### 28.5. Chờ không thay thế kiểm tra quyền và filesystem

Một PID có thể kết thúc thành công nhưng output file đã bị thay thế bởi process khác. Nếu dữ liệu dùng cho thao tác quan trọng, kiểm tra đường dẫn, ownership, checksum/schema và điều kiện sử dụng lại **sau khi chờ**. Với trường hợp có race/TOCTOU, cần API handle hoặc transaction phù hợp.

## 29. Bài tập tự luyện

### Bài tập A — Tại sao wait không đối số gây nhầm?

~~~bash
(sleep 1; exit 0) &
(sleep 2; exit 7) &
wait
printf 'Status=%s\n' "$?"
~~~

**Câu hỏi:** `Status` có nhất thiết là `7` không?

**Đáp án:** Không. Với Bash, `wait` không đối số có thể trả `0` sau khi chờ mọi job mà không tổng hợp status của từng worker. Phải lưu PID và `wait` riêng.

### Bài tập B — Lưu exit code đúng cách

Sửa đoạn sau để không làm mất code khi child thất bại:

~~~bash
(sleep 1; exit 9) &
pid=$!

if ! wait "$pid"; then
    result=$?
fi
~~~

**Đáp án tham khảo:**

~~~bash
if wait "$pid"; then
    result=0
else
    result=$?
fi
~~~

`!` đảo status, nên không dùng cùng `$?` nếu cần mã gốc.

### Bài tập C — Phân biệt ba loại ID

Giải thích `$!`, `$job.Id` và `$process.Id` trong những ví dụ Bash, PowerShell `Start-Job` và `Start-Process`.

**Định hướng:** `$!` phản ánh PID/job nền gần nhất của Bash; `$job.Id` là job ID PowerShell; `$process.Id` là PID process hệ điều hành. Không dùng thay thế lẫn nhau.

### Bài tập D — State Completed nhưng có lỗi

~~~powershell
$job = Start-Job -ScriptBlock {
    Write-Error 'Bad optional row'
    'OK'
}
~~~

**Câu hỏi:** Job có thể thành `Completed` không? Làm sao biết có lỗi?

**Định hướng:** Có, vì `Write-Error` thường non-terminating. Chờ `Wait-Job` rồi `Receive-Job`, thu ErrorRecord và áp dụng chính sách nghiệp vụ.

### Bài tập E — Timeout chưa phải cancelled

~~~powershell
Wait-Job -Job $job -Timeout 1 | Out-Null
~~~

**Câu hỏi:** Nếu job vẫn `Running`, dòng trên có dừng nó không?

**Đáp án:** Không. Timeout chỉ giới hạn đợi. Cần quyết định tiếp tục chờ hay yêu cầu `Stop-Job` đúng job và kiểm tra cleanup.

### Bài tập F — Nhận lặp với -Keep

`Receive-Job -Keep` được gọi ba lần và mỗi lần trả hai record. Có thể kết luận job tạo sáu record khác nhau không?

**Đáp án:** Không. `-Keep` có thể trả lại dữ liệu đã nhận. Cần chống trùng hoặc chỉ thu một lần và lưu vào biến.

### Bài tập G — Lấy mã native đúng nguồn

Một process được tạo bằng:

~~~powershell
$p = Start-Process -FilePath $exe -PassThru
$p.WaitForExit()
~~~

**Câu hỏi:** Đọc `$LASTEXITCODE` hay `$p.ExitCode`?

**Đáp án:** `$p.ExitCode`. `$LASTEXITCODE` có thể là code cũ của native command được gọi trực tiếp.

### Bài tập H — PIPESTATUS và pipefail

~~~bash
printf 'x\n' | grep 'no-match' | wc -l
statuses=("$${PIPESTATUS[@]}")
~~~

Vì sao `grep` có thể trả `1` nhưng status mặc định của toàn pipeline lại là `0`? `set -o pipefail` thay đổi điều gì?

**Định hướng:** status mặc định của pipeline Bash thường dựa trên lệnh cuối; `wc` có thể trả `0`. `pipefail` báo nonzero của lệnh thất bại phải nhất trong pipeline. Không-match của `grep` có thể là case nghiệp vụ hợp lệ, nên vẫn cần phân loại.

### Bài tập I — Job output khác trạng thái nghiệp vụ

Một `Start-Job` trả:

~~~powershell
[pscustomobject]@{ Passed = $false; Problems = 3 }
~~~

Nhưng `State` là `Completed`. Coordinator nên xử lý thế nào?

**Định hướng:** job engine hoàn tất nhưng test nghiệp vụ không đạt. Đánh dấu BusinessFailed, báo số vấn đề và cho CI nonzero nếu hợp đồng yêu cầu.

### Bài tập J — Process không phải child

Bạn nhận PID từ một file log được tạo hôm qua và gọi `wait PID` từ shell Bash mới. Có đảm bảo lấy exit code của process đó không?

**Đáp án:** Không. Shell mới không quản lý child ban đầu; PID có thể đã đổi/tái sử dụng. Cần supervisor/scheduler giữ trạng thái bền vững.

### Bài tập K — Output chưa hoàn chỉnh

Một worker được chạy nền để tạo `report.json`. Coordinator đọc file ngay sau khi khởi chạy và parse thất bại. Lỗi thiết kế là gì?

**Định hướng:** đã dùng output trước khi xác nhận worker kết thúc và dữ liệu đã hoàn chỉnh. Chờ theo cơ chế phù hợp, kiểm tra status, schema và chiến lược commit dữ liệu.

### Bài tập L — Thiết kế kiểm tra hai job

Hãy viết pseudocode để chạy 2 tác vụ, chờ cả hai, thu riêng output/error và trả thành công chỉ khi:

1. Cả hai khởi chạy hợp lệ;
2. Cả hai thực sự kết thúc;
3. Cả hai không có lỗi bắt buộc;
4. Kết quả nghiệp vụ của từng tác vụ đạt.

**Định hướng:** tạo + lưu ID → chờ theo ID/job object → thu stream/status → validate data → cleanup → quyết định exit code tổng hợp; timeout/unknown phải là trạng thái riêng.

## 30. Checklist trước khi giao việc chạy nền

- [ ] Đối tượng cần chờ là **Bash child**, **PowerShell job** hay **OS process**?
- [ ] Sau mỗi `command &`, tôi đã lưu `$!` ngay chưa?
- [ ] Tôi dùng `wait "$pid"` riêng để lấy status từng child thay vì chỉ `wait` không đối số?
- [ ] Tôi có lưu `$?` ngay trước khi lệnh khác làm thay đổi nó?
- [ ] Tôi tránh `if ! wait ...; then status=$?` khi cần mã gốc?
- [ ] Với pipeline, tôi đã xác định cần `pipefail`/`PIPESTATUS` hay không?
- [ ] Tôi phân biệt tín hiệu, code native và code của timeout wrapper?
- [ ] Nếu `wait -n`, tôi đã kiểm tra Bash version và cách gắn ID với kết quả?
- [ ] Tôi không gọi `wait` trên PID không phải child mà shell sở hữu?
- [ ] PowerShell `Start-Job` có được `Wait-Job` trước khi xác nhận hoàn tất?
- [ ] Tôi đã gọi `Receive-Job` để thu dữ liệu/error, không chỉ xem `State`?
- [ ] Tôi không nhầm `Completed` với `Passed` hoặc “không có non-terminating error”?
- [ ] Tôi hiểu `-Keep` có thể làm dữ liệu được nhận lại và đếm trùng?
- [ ] `Wait-Job -Timeout` không bị hiểu nhầm là `Stop-Job`?
- [ ] Với `Start-Process`, tôi lấy `ExitCode` từ Process object sau khi process thoát?
- [ ] Tôi đã phân biệt `WaitForExit(ms)` với `Wait-Job -Timeout seconds`?
- [ ] Nếu timeout, tôi có chính sách về process/job còn sống và output từng phần?
- [ ] Tôi chỉ dừng/xóa các job và process do script **sở hữu**?
- [ ] Có giới hạn số job/process chạy đồng thời để tránh cạn tài nguyên?
- [ ] Script có báo cáo **LaunchFailed/Running/TimedOut/Failed/BusinessFailed/Succeeded/Unknown** theo hợp đồng?
- [ ] Dữ liệu Success, diagnostic streams, exit status và metadata có được tách rõ?
- [ ] Nếu session bị đóng, có supervisor/ID/log bền vững để theo dõi lại?
- [ ] Đã kiểm tra output cuối cùng trước khi coi là hợp lệ hoặc thực hiện bước thay đổi dữ liệu?
- [ ] Đã thử cả trường hợp success, error, timeout, cancelled, không output và partial output?
- [ ] Log không tiết lộ token, thông tin riêng tư hoặc đường dẫn nhạy cảm không cần thiết?

**Kết luận:** để *chờ tác vụ và thu nhận trạng thái kết thúc*, không chỉ gọi một lệnh “wait” rồi in “Done”. Với **Bash**, hãy lưu PID từ `$!`, chờ từng child bằng `wait "$pid"` và thu exit status kịp thời; phân biệt pipeline, tín hiệu và timeout. Với **PowerShell**, `Wait-Job` xác nhận vòng đời job, `Receive-Job` lấy dữ liệu/lỗi, còn `Start-Process -PassThru` và `ExitCode` dành cho native process. Trong cả hai shell, thành công chỉ được công bố khi **đúng công việc đã kết thúc**, trạng thái được thu **đúng nguồn**, và **dữ liệu đáp ứng hợp đồng nghiệp vụ**.
