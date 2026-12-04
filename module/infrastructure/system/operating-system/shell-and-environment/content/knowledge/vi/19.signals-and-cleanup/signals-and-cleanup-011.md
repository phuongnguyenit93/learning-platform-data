# Thiết kế dừng an toàn và thời hạn chờ

Một script tự động hóa không chỉ cần **chạy thành công**; nó còn phải biết **dừng thế nào khi người dùng nhấn Ctrl+C, khi CI hủy job, khi hệ thống gửi tín hiệu yêu cầu thoát hoặc khi công việc vượt thời hạn**. Nếu bỏ qua giai đoạn này, script có thể để lại file tạm, bản ghi đang ghi dở, process con chưa kết thúc, khóa tài nguyên hoặc kết quả báo thành công dù thao tác chưa hoàn tất.

Trên Unix-like, Bash có cơ chế nhận **signal** và đăng ký lệnh xử lý bằng `trap`. Với tác vụ cần thời hạn chờ, GNU `timeout` hoặc một bộ giám sát riêng có thể yêu cầu **dừng mềm** trước rồi **dừng cưỡng bức** nếu quá thời hạn. Trong PowerShell, `Wait-Job -Timeout`, `Stop-Job` và các API process cung cấp khả năng liên quan, nhưng **timeout khi chờ không tự đồng nghĩa với cancel**, và cơ chế signal của Windows khác POSIX.

Bài **“Thiết kế dừng an toàn và thời hạn chờ”** thuộc chương **Tín hiệu và dọn dẹp** của module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. Nội dung kết nối shell, đường dẫn, quoting, biến môi trường, stdin/stdout/stderr, pipeline, exit status, tiến trình và PowerShell để xây workflow **dừng có kiểm soát, có thời hạn, có thể quan sát và giảm nguy cơ hỏng dữ liệu**.

> **Phạm vi:** Các ví dụ Bash ưu tiên Linux/Unix-like, với chú thích riêng cho macOS, WSL và Windows. Ví dụ chỉ thao tác với process do chính ví dụ tạo, không dùng lệnh dừng toàn hệ thống hoặc kill theo tên chương trình. Dừng mềm là cơ chế **hợp tác**, không có bảo đảm tuyệt đối nếu tiến trình treo trong kernel, bị `SIGKILL`, host chết, đĩa hỏng hoặc ứng dụng ngoài không hỗ trợ hủy.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

- Phân biệt **yêu cầu hủy**, **dừng mềm**, **dừng cưỡng bức**, **timeout** và **cleanup**.
- Giải thích `SIGINT`, `SIGTERM`, `SIGHUP`, `SIGQUIT`, `SIGKILL` và `SIGSTOP` ở mức phù hợp shell script.
- Dùng `trap` để xử lý tín hiệu và `EXIT`, lưu mã thoát gốc và cleanup an toàn.
- Hiểu vì sao `SIGKILL`, crash hoặc mất điện không cho script tự dọn qua `trap`.
- Theo dõi đúng child PID bằng `$!`/`wait`; không nhầm PID với job ID, process group hay pipeline.
- Thiết kế **grace period**, deadline và chính sách escalation chỉ đối với tiến trình mình sở hữu.
- Hiểu `timeout -s TERM -k DURATION DURATION command` của GNU coreutils và các mã trả liên quan.
- Phân biệt deadline của toàn workflow với timeout của một lần kết nối, lệnh hoặc bước I/O.
- Tạo và xóa file tạm an toàn bằng `mktemp`/`trap`, tránh xóa nhầm và giữ tính nhất quán của output.
- Thực hiện ghi kết quả qua file tạm rồi rename trong điều kiện phù hợp, phân biệt **atomic visibility** và **durability**.
- Thiết kế retry/backoff/idempotency mà không gây trùng side effect sau hủy.
- So sánh Bash signals với PowerShell jobs, process waiting và Windows process termination.
- Xây ví dụ Bash/PowerShell có timeout và các bài kiểm tra dừng có kiểm soát.

## 2. Hợp đồng dừng: không phải cứ kết thúc process là xong

Một hệ thống có thể dừng theo nhiều tình huống:

| Tình huống | Điều kiện | Quyết định cần có |
| --- | --- | --- |
| Hoàn thành bình thường | Công việc đã xử lý đủ dữ liệu | Lưu kết quả, cleanup, trả 0 |
| Người dùng nhấn Ctrl+C | Terminal gửi cơ chế ngắt | Dừng tiếp nhận việc mới, cleanup có giới hạn |
| CI/orchestrator yêu cầu dừng | Thường gửi tín hiệu/hủy theo policy | Tôn trọng grace period, báo status rõ |
| Một bước vượt thời gian | Deadline cục bộ hết | Cancel hoặc kill đúng bước; phân biệt timeout và lỗi khác |
| Process con bị lỗi | Exit status khác 0 | Thu status, dọn tài nguyên và fail rõ ràng |
| Đĩa hết chỗ/quyền bị từ chối | Lỗi I/O | Tránh công bố output dở dang |
| Tiến trình bị kill cưỡng bức | Không chạy cleanup trong tiến trình bị kill | Cần recovery khi khởi động sau |

Đối với script quản trị, nên xác định ngay từ đầu:

1. **Dừng do ai yêu cầu?** Người dùng, hệ thống, supervisor hay script cha?
2. **Tài nguyên nào script sở hữu?** File tạm, socket, lock, child PID, job object.
3. **Cần ngừng nhận việc mới khi nào?**
4. **Một tác vụ đang chạy được phép hoàn tất tối đa bao lâu?**
5. **Sau thời hạn đó có được cưỡng chế dừng không, và dừng đúng đối tượng nào?**
6. **Cách trả trạng thái nào để caller/CI biết lý do dừng?**
7. **Lần chạy tiếp theo có thể phục hồi hay phát hiện output dở dang không?**

Không câu lệnh `trap` hoặc `timeout` đơn lẻ nào giải quyết tất cả câu hỏi.

## 3. Sơ đồ dừng mềm rồi tăng mức can thiệp

~~~mermaid
flowchart TD
    A["Workflow đang chạy"] --> B{"Có yêu cầu dừng / deadline?"}
    B -->|Không| C["Tiếp tục công việc"]
    C --> A
    B -->|Có| D["Ngừng tạo tác vụ mới"]
    D --> E["Gửi yêu cầu hủy nhẹ tới tác vụ thuộc quyền sở hữu"]
    E --> F["Cho một grace period có giới hạn"]
    F --> G{"Đã hoàn tất và được wait/reap?"}
    G -->|Có| H["Cleanup và lưu status"]
    G -->|Không| I{"Policy cho phép cưỡng chế?"}
    I -->|Có| J["Cưỡng chế đúng PID/process tree đã quản lý"]
    I -->|Không| K["Báo còn tài nguyên chưa dừng, chuyển cho supervisor"]
    J --> H
    K --> H
    H --> L["Trả mã thoát/thông tin kết quả rõ ràng"]
~~~

**Điểm then chốt:** Grace period và escalation phải có **deadline hữu hạn**. Một thao tác “dừng mềm” không được phép vô tình chờ mãi, nhưng cũng không nên lập tức sử dụng hành động cưỡng chế nếu công việc cần flush dữ liệu hoặc rollback có kiểm soát.

## 4. Signal trên Unix-like là gì?

Signal là cơ chế thông báo bất đồng bộ của hệ điều hành cho tiến trình, chẳng hạn khi người dùng ngắt, parent yêu cầu kết thúc, hoặc xảy ra lỗi.

Trong Bash, các tên thường gặp:

| Tín hiệu | Số phổ biến trên Linux | Ý nghĩa thực tế |
| --- | ---: | --- |
| `SIGINT` / `INT` | 2 | Yêu cầu ngắt; thường từ Ctrl+C ở terminal |
| `SIGTERM` / `TERM` | 15 | Yêu cầu kết thúc có thể bắt và xử lý |
| `SIGHUP` / `HUP` | 1 | Hangup; ứng dụng có thể dùng cho reload/stop tùy hợp đồng |
| `SIGQUIT` / `QUIT` | 3 | Quit, hành vi mặc định có thể tạo core dump |
| `SIGKILL` / `KILL` | 9 | OS cưỡng chế kết thúc; không thể bắt/bỏ qua |
| `SIGSTOP` / `STOP` | 19 | OS dừng thực thi; không thể bắt/bỏ qua |
| `SIGCONT` / `CONT` | 18 | Tiếp tục process đã stop |
| `SIGCHLD` / `CHLD` | 17 | Thông báo trạng thái child thay đổi |

**Không dựa vào số tín hiệu ở cột Linux trên mọi Unix.** Con số của một số signal khác nhau theo hệ điều hành/kiến trúc; `kill -l` hoặc tài liệu hệ mục tiêu là nguồn kiểm tra tại runtime. Trong code học thuật, ưu tiên **tên** như `TERM`, `INT`.

### Khác signal và exit status

- **Signal** là yêu cầu/thông báo gửi tới process.
- **Exit status** là số caller/supervisor nhận được sau khi process kết thúc.
- Shell thường biểu diễn tiến trình bị signal bằng mã lớn hơn 128 (thường `128 + signal_number`), nhưng **không coi mọi chương trình luôn tuân quy ước đúng 128+N**.
- Một script có thể chủ động `exit 143` mà không hề bị `SIGTERM`; chỉ nhìn mã 143 không chứng minh nguyên nhân.

## 5. Ai nhận Ctrl+C?

Khi người dùng nhấn Ctrl+C trong terminal Unix-like, terminal driver thường gửi `SIGINT` tới **foreground process group**, không đơn giản chỉ gửi riêng cho Bash.

Ví dụ đang chạy một lệnh foreground:

~~~bash
sleep 30
~~~

Ctrl+C có thể khiến `sleep` bị ngắt và shell tiếp tục (hoặc xử lý theo chế độ script, trap, job control).

Với:

~~~bash
sleep 30 | cat
~~~

có một **pipeline** gồm nhiều process; sự kiện ngắt có thể liên quan cả process group. Vì vậy việc shell script gửi thêm `kill -INT child_pid` một cách mù quáng sau Ctrl+C có thể gửi tín hiệu **lặp** tới child đã nhận INT từ terminal.

### Tác vụ background khác foreground

~~~bash
sleep 2 &
pid=$!

wait "$pid"
~~~

`$!` chứa PID liên quan job background gần nhất trong Bash theo quy tắc shell. Với một lệnh đơn như `sleep`, thường là PID child cần theo dõi. Với pipeline/background group phức tạp, không suy luận đơn giản rằng một PID đại diện **mọi** tiến trình.

## 6. `trap` trong Bash: đăng ký hành động khi nhận tín hiệu

Cú pháp:

~~~bash
trap 'printf "Nhận TERM\n" >&2' TERM
~~~

Khi Bash xử lý `SIGTERM` mà trap này áp dụng, nó sẽ thực thi action thay vì thực hiện đúng hành vi mặc định của signal.

Để hủy đăng ký và trở về hành vi mặc định:

~~~bash
trap - TERM
~~~

Để bỏ qua signal (khi có thể và phù hợp):

~~~bash
trap '' HUP
~~~

**Không dùng `trap '' TERM` để “bảo vệ” một script khỏi bị dừng trong automation**: điều này có thể làm supervisor không dừng được công việc và buộc phải chuyển sang `SIGKILL`.

### `EXIT` không phải signal hệ điều hành

~~~bash
trap 'printf "Shell đang kết thúc\n" >&2' EXIT
~~~

`EXIT` là một **pseudo-signal/trap condition của shell** chạy khi shell kết thúc theo những đường bình thường hoặc những đường được shell xử lý, không phải OS gửi một SIGEXIT.

### Ví dụ nhận tín hiệu và thoát có chủ đích

~~~bash
on_term() {
  printf 'Được yêu cầu dừng bằng TERM\n' >&2
  exit 143
}

on_int() {
  printf 'Được yêu cầu ngắt bằng INT\n' >&2
  exit 130
}

trap on_term TERM
trap on_int INT
~~~

Các mã 143/130 là quy ước hữu ích trên Linux cho TERM/INT (128+15, 128+2), **không phải một bảo đảm toàn nền tảng**.

## 7. `SIGKILL` và `SIGSTOP` không thể được xử lý bằng trap

Đừng viết:

~~~bash
# Không có tác dụng mong muốn:
# trap 'cleanup' KILL
# trap 'cleanup' STOP
~~~

`SIGKILL` và `SIGSTOP` không thể bị process bắt, bỏ qua hoặc chặn theo mô hình POSIX. Khi process bị `SIGKILL`, code Bash không có cơ hội chạy cleanup.

Tương tự, các tình huống:

- Mất điện.
- Kernel panic.
- Host/container bị phá hủy đột ngột.
- Một số fatal crash.
- Filesystem không phản hồi hoặc storage biến mất.

có thể khiến cleanup không được thực thi.

**Do đó phải thiết kế khả năng khôi phục**: file tạm có tên/ownership rõ, phát hiện lần chạy dở dang, output được công bố nguyên tử khi có thể, và supervisor giám sát resource ngoài process.

## 8. `EXIT` trap và bảo toàn exit status

Một lỗi thường gặp:

~~~bash
trap 'rm -f -- "$tmp"' EXIT
~~~

nếu biến `tmp` chưa được gán, đường dẫn rỗng hoặc lệnh cleanup lỗi. Với `set -u`, code có thể gây lỗi ngay trong trap. Nếu cleanup tự thất bại hoặc gọi `exit` không có chủ đích, trạng thái caller nhận có thể bị thay đổi hoặc chẩn đoán bị che.

Mẫu minh họa giữ trạng thái kết thúc và chỉ xóa **tệp do script sở hữu**:

~~~bash
#!/usr/bin/env bash
set -u

tmp=''

cleanup() {
  local original_rc=$1

  # Không cho EXIT trap tái chạy khi ta chủ động exit phía dưới.
  trap - EXIT

  if [[ -n "$tmp" ]]; then
    if ! rm -f -- "$tmp"; then
      printf 'Không xóa được tệp tạm: %s\n' "$tmp" >&2
    fi
  fi

  exit "$original_rc"
}

trap 'cleanup "$?"' EXIT

tmp=$(mktemp) || exit 1
printf 'data\n' > "$tmp" || exit 1
printf 'Xử lý thành công\n'
~~~

### Phân tích

1. `tmp=''` được khởi tạo để trap không đọc biến chưa gán.
2. `mktemp` tạo tên file tạm mà script có quyền sở hữu quản lý.
3. `trap 'cleanup "$?"' EXIT` dùng **nháy đơn**, nên `$?` được mở rộng khi trap chạy, không phải lúc đăng ký.
4. `original_rc` lưu mã kết thúc ban đầu trước khi chạy lệnh cleanup.
5. `trap - EXIT` giúp tránh phụ thuộc vào chi tiết tái nhập khi chủ động exit.
6. `rm -f -- "$tmp"` quote path, tránh shell splitting và xử lý path bắt đầu bằng dấu gạch ngang.
7. Script trả **mã thoát gốc** ngay cả khi việc xóa file tạm gặp lỗi; đó là **chính sách của ví dụ**, không phải bắt buộc cho mọi ứng dụng.

Nếu cleanup thất bại ảnh hưởng tính an toàn/tính nhất quán, chính sách có thể yêu cầu **báo thêm failure** thay vì chỉ giữ mã gốc. Hãy xác định mã nào quan trọng nhất và có cơ chế lưu nguyên nhân gốc riêng.

## 9. Tránh trap mở rộng biến quá sớm

Sai:

~~~bash
# Không khuyến nghị nếu bạn muốn đọc mã cuối vào lúc trap:
# trap "echo status=$?" EXIT
~~~

Dấu nháy kép khiến `$?` được mở rộng **ngay lúc đăng ký trap**, không phải lúc shell kết thúc.

Đúng hơn:

~~~bash
trap 'printf "status at exit=%s\n" "$?" >&2' EXIT
~~~

Tuy vậy, trong trap phức tạp cần **lưu `$?` vào biến ở lệnh đầu**; mỗi lệnh chạy sau đó đều có thể thay đổi mã thoát đang quan sát.

### Tránh chồng trap lẫn nhau không rõ

~~~bash
trap 'cleanup_a' EXIT
trap 'cleanup_b' EXIT
~~~

Dòng thứ hai **thay thế** action của dòng đầu đối với `EXIT` trong Bash, không tự nối hai action. Nếu cần nhiều cleanup, tạo **một hàm điều phối** theo thứ tự có kiểm soát:

~~~bash
cleanup_all() {
  cleanup_socket
  cleanup_temp_file
  cleanup_lock
}
trap 'cleanup_all' EXIT
~~~

Tên hàm trong ví dụ là placeholder; phải định nghĩa trước khi chạy. Nên xem xét thứ tự ngược khi thu hồi tài nguyên theo kiểu stack.

## 10. Dừng mềm: cooperative cancellation

`SIGTERM` là **yêu cầu kết thúc**, không phải một lời bảo đảm child sẽ dừng ngay. Ứng dụng nhận TERM có thể:

- Ngừng tiếp nhận công việc mới.
- Đánh dấu trạng thái “draining”.
- Để tác vụ đang xử lý hoàn tất trong một khoảng thời gian.
- Flush log/buffer.
- Đóng connection và file.
- Trả mã thoát phù hợp.

Ví dụ script làm việc theo từng bước nhỏ:

~~~bash
#!/usr/bin/env bash

stop_requested=0

on_term() {
  stop_requested=1
  printf 'Đã nhận yêu cầu dừng\n' >&2
}

trap on_term TERM

for item in 1 2 3 4 5; do
  if (( stop_requested )); then
    printf 'Không nhận thêm item mới\n' >&2
    break
  fi

  printf 'Đang xử lý item %s\n' "$item"
  sleep 1
done

if (( stop_requested )); then
  exit 143
fi
~~~

### Giới hạn của ví dụ

- Nếu trap chạy trong lúc shell đang `wait` một lệnh foreground như `sleep`, thời điểm xử lý trap có thể bị trì hoãn đến lúc lệnh hoàn thành hoặc `wait` bị ngắt theo quy tắc Bash.
- Trường hợp Ctrl+C ở foreground process group có thể tác động cả `sleep`.
- Trạng thái `stop_requested` chỉ được kiểm tra **giữa các item**, không tự ngắt một thao tác I/O dài hoặc native command bị treo.
- Nếu cần deadline nghiêm ngặt, mỗi bước blocking phải có timeout hoặc một supervisor bên ngoài.

Đây là **dừng hợp tác ở ranh giới công việc**, không phải cơ chế kill tức thời.

## 11. `SIGINT` và `SIGTERM` nên được phân biệt như thế nào?

Một chính sách thường gặp:

| Tín hiệu | Kịch bản | Phản ứng gợi ý |
| --- | --- | --- |
| `INT` | Người vận hành ngắt tác vụ | Dừng intake, cleanup, trả status báo interrupt |
| `TERM` | Supervisor/CI yêu cầu stop | Dừng intake, kết thúc trong grace period |
| `HUP` | Terminal/session hangup | Theo hợp đồng app: thoát, reload hoặc bỏ qua có kiểm soát |
| `QUIT` | Yêu cầu quit/debug | Không tự dùng làm graceful cancel nếu app không thiết kế |
| `KILL` | Buộc OS kết thúc | Không có cleanup bên trong process |

Không nên gom mọi signal thành “thành công và exit 0”. Điều đó làm CI hoặc supervisor tưởng job đã chạy đủ dữ liệu.

Ví dụ:

~~~bash
trap 'printf "Interrupted\n" >&2; exit 130' INT
trap 'printf "Terminated\n" >&2; exit 143' TERM
~~~

Khi workflow dừng có chủ đích từ người vận hành, có ứng dụng coi đây là “cancelled” thay vì “failed”; phần **mã số và trạng thái nghiệp vụ** nên được định nghĩa trong hợp đồng CI/app, không tự suy từ số signal.

## 12. `$!`, `wait` và ownership của child

Một script khởi tạo child background:

~~~bash
sleep 2 &
child_pid=$!

printf 'Child PID=%s\n' "$child_pid"

if wait "$child_pid"; then
  printf 'Child hoàn thành\n'
else
  rc=$?
  printf 'Child lỗi, rc=%s\n' "$rc" >&2
fi
~~~

`$!` có thể giúp theo dõi **PID của lệnh background đơn giản do shell vừa khởi động**. `wait` chờ child và nhận status theo ngữ nghĩa shell.

### Không nhầm ba định danh

| Giá trị | Nghĩa |
| --- | --- |
| `$!` | PID/job-associated PID của background job gần nhất theo shell |
| `$PID` trong PowerShell | PID của tiến trình PowerShell hiện tại |
| `Job.Id` trong PowerShell | ID do job subsystem quản lý; **không phải OS PID** |

Với pipeline background, process group hoặc wrapper phức tạp, **một PID không đại diện chắc chắn mọi descendant**. Cần có mô hình ownership/process tree rõ nếu bạn muốn dừng toàn bộ công việc.

### Vì sao phải `wait`?

- Thu exit status.
- Xác định thời điểm child thực sự kết thúc.
- Tránh để script cha kết thúc quá sớm khi công việc vẫn chạy.
- Hỗ trợ cleanup/giám sát vòng đời child theo hợp đồng OS/shell.

Một child chạy nền không tự phải thành công chỉ vì lệnh khởi tạo nó trả về ngay.

## 13. Đừng gửi tín hiệu tới PID không xác định

Nguy hiểm:

~~~bash
# Không dùng input chưa được kiểm chứng:
# kill -TERM "$user_supplied_pid"
~~~

PID có thể không thuộc workflow hoặc đã được **OS tái sử dụng** sau khi một process khác kết thúc. Vì thế:

1. Lưu PID **ngay sau khi tạo** process con.
2. Chỉ gửi signal khi chính script/supervisor có quyền và ownership rõ.
3. Tránh dùng một file PID cũ mà không xác minh thêm process identity.
4. Sau khi signal, **wait/reap** child theo cơ chế phù hợp.
5. Với job phức tạp, dùng OS supervisor/container/cgroup hoặc cơ chế process group đã thiết kế trước.

### `kill -0` không xác minh identity

~~~bash
if kill -0 "$child_pid" 2> /dev/null; then
  printf 'PID có thể vẫn tồn tại và kiểm tra permission thành công\n'
fi
~~~

`kill -0` dùng để **kiểm tra tồn tại/quyền theo cơ chế OS**, không phải gửi signal thực. Nó **không chứng minh** đó vẫn là cùng process đã lưu, không chứng minh process đang xử lý được input, và không tránh race PID reuse.

### Không dùng `killall` hoặc `pkill` rộng cho cleanup thư viện

Các lệnh kiểu:

~~~bash
# Không thực hiện:
# pkill -f python
# killall node
~~~

có thể làm ngừng process **không thuộc công việc của bạn**. Đối với tự động hóa an toàn, ưu tiên PID/handle/job của chính tiến trình được tạo.

## 14. Process group và dấu âm trước PID trong `kill`

Trên Unix-like, một **process group** có thể bao gồm nhiều process thuộc cùng job. Có thể dùng **PGID** để gửi tín hiệu cho một nhóm, nhưng chỉ khi nhóm đó đã được **thiết lập và sở hữu có chủ đích**.

Ví dụ cú pháp tổng quát:

~~~bash
# Cú pháp minh họa, không chạy nếu chưa có PGID thuộc quyền quản lý:
# kill -TERM -- "-$pgid"
~~~

**Dấu âm trước PGID** có thể biến một lệnh tưởng chỉ gửi cho một child thành lệnh gửi cho **toàn process group**. Nếu PGID là group của terminal/session hiện tại, bạn có thể giết nhầm cả shell hoặc những tác vụ khác.

Vì vậy:

- **Không dùng `kill -TERM 0`** trong ví dụ cleanup chung; trên nhiều Unix nó nhắm vào process group của caller.
- Không đoán PGID bằng PID nếu chưa kiểm tra cấu trúc process group.
- Không dùng group signal với input do người dùng cung cấp.
- Nếu phải kiểm soát descendant processes, cân nhắc launcher/supervisor chủ động tạo session/group riêng và quản lý lifecycle.
- Trên hệ thống có cgroup/container, việc dừng cả workload thường nên giao cho supervisor thay vì script tự quét mọi PID.

## 15. Khác biệt khi trap trong pipeline, subshell và exec

Một script có thể chạy:

~~~bash
producer | consumer
~~~

nên `producer`, `consumer` và parent shell có các context thực thi riêng. Tín hiệu gửi tới **Bash cha** không chắc sẽ được truyền tự động đúng cách tới **mọi process** của pipeline.

### `exec` thay thế process image

~~~bash
#!/usr/bin/env bash
exec some-program --flag
~~~

Khi `exec` thành công, Bash được thay thế bằng chương trình đích trong cùng process identity theo cơ chế OS. **Bash không còn chạy** để thực hiện cleanup khi chương trình đó kết thúc. Đây có thể là thiết kế đúng cho container entrypoint chỉ cần forward signal cho một ứng dụng duy nhất.

Nhưng nếu Bash có trách nhiệm tạo/xóa file tạm hoặc quản lý nhiều child, dùng `exec` bừa bãi sẽ làm mất cơ hội thực hiện bước hậu xử lý sau chương trình.

### Subshell và trap

~~~bash
(
  trap 'printf "Subshell cleanup\n" >&2' EXIT
  printf 'Work in subshell\n'
)
~~~

Trap đặt trong subshell gắn với lifecycle của subshell đó. Nó không tự thay thế trap của parent. Khi dùng command substitution `$(...)`, background command hoặc pipeline, cần hiểu context nào sở hữu tài nguyên và trap nào sẽ chạy.

**Nguyên tắc:** Đặt cleanup ở đúng **process/shell đã tạo và sở hữu tài nguyên**, hoặc ở một supervisor có khả năng quan sát child ngay cả khi nó mất.

## 16. Deadline, timeout và grace period là ba khái niệm khác nhau

- **Deadline:** mốc thời gian tuyệt đối mà một công việc không được tiếp tục vượt qua theo hợp đồng.
- **Timeout:** thời lượng tối đa cho một thao tác hoặc một lần chờ; thường đo từ lúc bắt đầu thao tác.
- **Grace period:** khoảng thời gian cho tiến trình hợp tác hoàn tất/cleanup sau yêu cầu dừng, trước khi supervisor quyết định can thiệp mạnh hơn.

Ví dụ chính sách:

~~~text
T0                  T0+30s                    T0+35s
|---------------------|-------------------------|
     Work allowed      TERM / graceful stop      KILL if still running
                        <--- grace 5 seconds --->
~~~

Một tác vụ có **timeout xử lý 30 giây** và **grace period 5 giây** có thể tiêu tốn tổng thời gian hơn 30 giây vì bạn chủ động cho nó thời gian dừng sạch.

### Không cộng các timeout mà quên ngân sách tổng

Giả sử workflow có năm request, mỗi request timeout 30 giây và retry ba lần. Tổng thời gian xấu nhất có thể lớn hơn nhiều so với deadline 60 giây của CI. Nếu toàn workflow có deadline, nên tính **remaining budget** trước mỗi bước và không khởi chạy tác vụ mới khi không còn thời gian.

### Thời gian đo bằng gì?

Đối với timeout, nên dùng **đồng hồ đơn điệu (monotonic clock)** nếu API cung cấp. Đồng hồ tường (wall clock) có thể bị điều chỉnh bởi NTP, người vận hành hoặc daylight-saving. Công cụ như GNU `timeout` hoặc .NET process wait có cơ chế timing riêng; script không nên tự so sánh chuỗi `date` theo giờ địa phương để làm deadline chính xác.

## 17. GNU `timeout`: giới hạn thời gian của một command

Trên nhiều máy Linux có GNU coreutils:

~~~bash
timeout 5s bash -c 'sleep 2; printf "done\n"'
~~~

Command dự kiến hoàn tất trước năm giây và trả 0.

Với công việc dài hơn deadline:

~~~bash
timeout 1s bash -c 'sleep 20'
rc=$?

printf 'timeout/command rc=%s\n' "$rc"
~~~

GNU `timeout` có thể gửi signal mặc định `TERM` khi hết hạn. Nó theo dõi công việc và trả status theo hợp đồng của chính công cụ.

### Không phải POSIX `sh` builtin

`timeout` là **external utility**, không phải từ khóa shell. Trên macOS, `timeout` của GNU coreutils có thể không có sẵn mặc định; một số môi trường đặt tên `gtimeout`. Trên BusyBox hoặc các Unix khác, các option và mã trả có thể khác. Trước khi dùng trong script production, kiểm tra **implementation và `--help`/manual của môi trường đích**.

## 18. Graceful trước, forced sau: `timeout -k`

Một mẫu GNU coreutils:

~~~bash
timeout --signal=TERM --kill-after=5s 30s bash -c '
  printf "start\n"
  sleep 60
'

rc=$?
printf 'rc=%s\n' "$rc"
~~~

Ý tưởng:

1. Cho command tối đa 30 giây trước khi yêu cầu dừng.
2. Khi deadline tới, gửi **SIGTERM** (hoặc signal do `--signal` chỉ định).
3. Nếu sau thêm năm giây command vẫn chưa chấm dứt, yêu cầu **SIGKILL**.
4. Caller phải **kiểm tra mã thoát**.

Dạng ngắn thường gặp:

~~~bash
timeout -s TERM -k 5s 30s some-command
~~~

`some-command` là placeholder, phải thay bằng chương trình thật với argv tường minh.

### Tại sao `-k` quan trọng?

Chỉ gửi TERM không đảm bảo tiến trình phản hồi. Một ứng dụng có thể bỏ qua TERM hoặc đang chờ I/O bị treo. Khi công việc cần hard deadline, supervisor có thể phải cưỡng chế dừng sau grace period hữu hạn.

Nhưng **`SIGKILL` không chạy cleanup trong process bị kill**. Mọi dữ liệu đã ghi dở, request đã gửi hoặc giao dịch chưa xác nhận cần được xử lý qua thiết kế dữ liệu/khôi phục, không trông chờ `trap EXIT`.

### `--foreground` thay đổi cách giám sát

GNU `timeout --foreground` có thể hữu ích khi command cần đọc trực tiếp từ terminal, nhưng thay đổi hành vi quản lý process group và tín hiệu liên quan descendants. Không dùng chỉ vì thấy một interactive command bị “mất bàn phím” mà chưa đọc hiểu ảnh hưởng tới khả năng dừng tất cả child.

## 19. Exit status của GNU `timeout`

Các kết quả thường được GNU coreutils quy định:

| Mã | Ý nghĩa thường gặp |
| ---: | --- |
| `0` | Command thành công nếu không timeout và chính command trả 0 |
| `124` | Timeout đã xảy ra theo mặc định và công cụ trả mã timeout |
| `125` | Lỗi của chính công cụ `timeout` |
| `126` | Command được chỉ định nhưng không thể thực thi |
| `127` | Không tìm thấy command |
| `137` | Có trường hợp command hoặc chính `timeout` nhận `SIGKILL`; không tự xác định chắc nguồn chỉ từ mã |
| Mã khác | Có thể là exit status của command hoặc signal-related status theo hợp đồng công cụ |

Lệnh mẫu:

~~~bash
if timeout -k 2s 10s some-command --option value; then
  printf 'Hoàn thành trong thời hạn\n'
else
  rc=$?

  case "$rc" in
    124)
      printf 'Quá thời hạn (timed out)\n' >&2
      ;;
    125)
      printf 'Chính timeout gặp lỗi\n' >&2
      ;;
    126|127)
      printf 'Không chạy được chương trình: rc=%s\n' "$rc" >&2
      ;;
    *)
      printf 'Command thất bại hoặc bị tín hiệu: rc=%s\n' "$rc" >&2
      ;;
  esac

  exit "$rc"
fi
~~~

Đây là **phân loại phù hợp GNU timeout mặc định**, không phải quy tắc tất cả timeout tools. Nếu command thực sự tự trả 124, chỉ nhìn mã cũng không đủ chứng minh đã quá hạn; cân nhắc telemetry/bản ghi của supervisor.

### `--preserve-status` có thể che mã timeout

GNU `timeout --preserve-status` thay đổi cách trả status khi hết hạn. Nếu policy của bạn **dựa vào 124 để xác định timeout**, đừng bật tùy chọn này mà không sửa logic phân loại và kiểm thử hành vi.

## 20. Timeout của một lệnh và timeout của pipeline

Ví dụ:

~~~bash
timeout 5s producer | consumer
~~~

`timeout` ở đây giám sát **producer**; nó không tự đặt deadline độc lập cho `consumer`. Consumer có thể chờ thêm, hoặc một tiến trình khác trong pipeline có thể bị treo.

Nếu muốn giới hạn **toàn bộ pipeline shell**, cân nhắc đặt nó trong một shell con được giám sát:

~~~bash
timeout -k 2s 10s bash -o pipefail -c '
  printf "%s\n" alpha beta gamma | wc -l
'
~~~

`bash -o pipefail -c '...'` làm pipeline chạy trong một shell được `timeout` quản lý theo cách công cụ thiết lập process group. Cần kiểm tra khả năng giám sát descendants của implementation trong môi trường đích, đặc biệt nếu command tự daemonize hoặc tách session.

### Nhìn thấy lỗi của từng thành phần pipeline

Trong Bash, `set -o pipefail` khiến pipeline phản ánh một lỗi của thành phần bên trong thay vì chỉ status thành phần cuối. Nhưng `pipefail` không thay thế deadline và không tự thu kết quả của background process.

~~~bash
(
  set -o pipefail
  producer | consumer
)
rc=$?
~~~

Tên command là placeholder. Với workflow thực, cần phân biệt lỗi producer, lỗi consumer và timeout theo hợp đồng ứng dụng.

## 21. Timeout ở cấp API vẫn cần thiết

Một hard deadline của shell **không thay thế timeout của từng hoạt động mạng hoặc storage**.

Ví dụ với `curl` nếu môi trường có công cụ:

~~~bash
curl --connect-timeout 3 --max-time 10 \
  --fail --silent --show-error \
  'https://example.org/health'
~~~

- `--connect-timeout 3` giới hạn thời gian cho giai đoạn kết nối theo hợp đồng curl.
- `--max-time 10` giới hạn thời gian của một phép chuyển theo hợp đồng curl.
- `--fail` làm nhiều HTTP response lỗi thành exit status khác 0, nhưng có những ngoại lệ theo phiên bản/chức năng.
- Phải kiểm tra mã thoát và phân biệt HTTP result với lỗi transport.

Một worker có thể có **connect timeout 3s**, **request max-time 10s** và **workflow deadline 60s**. Những giới hạn ở các tầng khác nhau bổ trợ lẫn nhau:

| Tầng | Ví dụ | Điều được bảo vệ |
| --- | --- | --- |
| Kết nối | connect timeout | Không treo mãi khi không kết nối được |
| Một request | max-time | Một tác vụ I/O có giới hạn |
| Một command | GNU timeout | Command có giới hạn tổng thời gian |
| Một workflow | supervisor/CI deadline | Tổng job, bao gồm retries/cleanup |
| Container/service | Graceful termination policy | Hệ quản lý có thể dừng workload |

Không nên chỉ dùng SIGKILL ở tầng ngoài để thay thế mọi timeout mềm phía trong.

## 22. `read -t` và giới hạn đợi input của Bash

Bash builtin `read` có `-t` để giới hạn thời gian chờ **một lượt đọc** trong những ngữ cảnh phù hợp, như terminal, pipe hoặc socket:

~~~bash
if IFS= read -r -t 3 answer; then
  printf 'Nhận được: %s\n' "$answer"
else
  rc=$?
  printf 'Không đọc được input đúng hạn/EOF: rc=%s\n' "$rc" >&2
fi
~~~

**Không coi mọi giá trị khác 0 là timeout.** `read` có các trường hợp như EOF, invalid FD hoặc timeout; cần hiểu mã của Bash và nguồn stdin thực tế.

Ngoài ra:

- `read -t` là tính năng của Bash, không phải bảo đảm POSIX `sh`.
- Trên regular file, `read -t` không có cùng tác dụng chờ như trên pipe/terminal.
- `read` có thể đã lấy một phần dữ liệu trước khi hết thời hạn.
- Nếu ứng dụng cần bảo toàn record có newline/byte NUL, phải chọn delimiter đúng.

## 23. Bash `wait` khi nhận tín hiệu

Một chi tiết quan trọng: khi Bash đang chờ một background child bằng builtin `wait`, signal có trap có thể khiến `wait` bị **ngắt** và trả trạng thái lớn hơn 128, rồi trap được chạy theo ngữ nghĩa Bash.

~~~bash
sleep 20 &
child_pid=$!

trap 'printf "Yêu cầu dừng đã tới\n" >&2' TERM

wait "$child_pid"
rc=$?

printf 'wait rc=%s\n' "$rc"
~~~

Nếu Bash nhận TERM trong lúc `wait` đang chờ, status `wait` có thể thể hiện **lệnh wait bị ngắt**, không nhất thiết chính child đã kết thúc. Vì thế:

- Đừng coi mọi lần `wait` trả khác 0 là child đã chết.
- Đừng xóa PID tracking và quên child khi signal handler vừa chạy.
- Phải có kế hoạch yêu cầu child kết thúc, chờ/thu status hoặc giao quyền sở hữu cho supervisor.

### Vấn đề khi `set -e` bật

Nếu `wait "$child_pid"` trả khác 0 ở vị trí chịu `errexit`, script có thể exit trước khi code cleanup dự định xử lý. Dùng `if wait ...; then ... else rc=$? ... fi` hoặc cấu trúc tường minh khi exit status khác 0 là một khả năng hợp lệ.

## 24. Ví dụ theo dõi đúng một child có dừng hợp tác

Mẫu Bash tối thiểu sau xử lý **một background child do script tạo**. Nó minh họa cách tách yêu cầu signal khỏi status sau `wait`:

~~~bash
#!/usr/bin/env bash
set -u

child_pid=''
interrupted=0

on_term() {
  interrupted=143
  printf 'Parent nhận TERM, yêu cầu child dừng\n' >&2

  if [[ -n "$child_pid" ]]; then
    kill -TERM "$child_pid" 2> /dev/null || :
  fi
}

on_int() {
  interrupted=130
  printf 'Parent nhận INT\n' >&2

  if [[ -n "$child_pid" ]]; then
    kill -INT "$child_pid" 2> /dev/null || :
  fi
}

trap on_term TERM
trap on_int INT

# Child chỉ minh họa một công việc chạy ngắn.
bash -c 'sleep 2; printf "child done\n"' &
child_pid=$!

if wait "$child_pid"; then
  child_rc=0
else
  child_rc=$?
fi

# Nếu wait bị ngắt bởi trap, child có thể còn tồn tại.
if (( interrupted != 0 )); then
  printf 'Workflow bị yêu cầu dừng, rc=%s\n' "$interrupted" >&2
  exit "$interrupted"
fi

exit "$child_rc"
~~~

### Giới hạn có chủ đích

Ví dụ **chưa phải supervisor production**:

1. Child `bash -c` còn có thể tạo descendant `sleep`. Gửi TERM cho PID Bash child không bảo đảm tất cả descendant cũng dừng.
2. Khi `wait` bị signal ngắt, script theo mẫu có thể thoát khi descendant còn sống.
3. `SIGINT` từ terminal có thể đã được gửi tới foreground process group, không đơn thuần tới Bash cha.
4. Không có hard deadline khi child bỏ qua signal.
5. Một race tồn tại giữa việc lưu PID, signal và child kết thúc.

Với workload nghiêm ngặt, dùng supervisor có **process ownership/group/cgroup, deadline, escalation và reaping** rõ. Không sao chép mã này để quản lý cây process phức tạp mà không bổ sung những thành phần ấy.

## 25. File tạm và cleanup khi dừng

Để tránh ghi đè trực tiếp file kết quả, script có thể ghi vào một **file tạm** trong cùng thư mục output:

~~~bash
#!/usr/bin/env bash
set -u

dest='./report.txt'
dest_dir=$(dirname -- "$dest")
tmp=''

cleanup() {
  local original_rc=$?
  trap - EXIT

  if [[ -n "$tmp" ]]; then
    rm -f -- "$tmp" || {
      printf 'Cảnh báo: không xóa được temp %s\n' "$tmp" >&2
    }
  fi

  exit "$original_rc"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

tmp=$(mktemp "$dest_dir/.report.XXXXXXXX") || exit 1

if printf 'report completed\n' > "$tmp"; then
  :
else
  rc=$?
  printf 'Không ghi được temp: rc=%s\n' "$rc" >&2
  exit "$rc"
fi

# Kiểm tra thêm theo hợp đồng định dạng trước khi công bố.
if mv -f -- "$tmp" "$dest"; then
  tmp=''
else
  rc=$?
  printf 'Không công bố được output: rc=%s\n' "$rc" >&2
  exit "$rc"
fi
~~~

Ví dụ tạo/ghi đè `report.txt` trong thư mục thực hành. **Không chạy lên file chứa dữ liệu thật chưa sao lưu**.

### Vì sao đặt temp cùng thư mục đích?

Nếu temp và destination trên **cùng filesystem**, rename file thông thường có thể cung cấp **atomic visibility**: người đọc thấy bản cũ hoặc bản mới, thay vì một file bị ghi từng phần.

Tuy nhiên:

- `mv` có thể có semantics khác giữa hệ điều hành/filesystem; nếu vượt filesystem nó có thể trở thành copy+delete, không còn atomic rename.
- Atomic visibility **không đồng nghĩa crash durability**. Để bảo đảm dữ liệu còn sau mất điện, ứng dụng có thể cần flush/fsync file và thư mục theo OS/filesystem.
- Nếu có nhiều writer, cần concurrency control: một rename thành công vẫn có thể ghi đè kết quả của writer khác.
- Symlink, ownership, ACL, antivirus và network filesystem có thể làm hành vi khác trên Windows/WSL.
- Nếu script nhận signal ngay trong cửa sổ giữa `mv` và `tmp=''`, cleanup có thể thử xóa tên temp đã được di chuyển; `rm -f` với đúng path sẽ thường không xóa đích, nhưng vẫn cần audit nếu thiết kế phức tạp.

## 26. Vì sao không ghi trực tiếp vào file kết quả?

Ví dụ rủi ro:

~~~bash
some-producer > './report.json'
~~~

Redirection `>` có thể truncate/tạo file đích **trước khi producer hoàn tất**. Nếu producer lỗi hoặc bị kill giữa chừng, một chương trình khác có thể đọc file JSON không hoàn chỉnh.

Thiết kế tốt hơn:

~~~text
Tạo temp riêng
    ↓
Producer ghi vào temp
    ↓
Kiểm tra exit status của producer
    ↓
Validate định dạng/schema trên temp
    ↓
Flush theo yêu cầu durability (nếu có)
    ↓
Atomic rename/công bố output
    ↓
Dọn temp còn lại
~~~

Không “đánh dấu thành công” trước khi kết quả được **validate và công bố**. Nếu code xử lý JSON, CSV hoặc backup, hãy dùng parser đúng định dạng chứ không chỉ kiểm tra phần mở rộng tên file.

### Nếu producer là pipeline

~~~bash
set -o pipefail

if producer | validator > "$tmp"; then
  :
else
  rc=$?
  printf 'Pipeline thất bại: rc=%s\n' "$rc" >&2
  exit "$rc"
fi
~~~

`pipefail` giúp tránh producer lỗi bị validator cuối trả 0 che trong Bash, nhưng **không tự bảo đảm** tính chính xác của file hoặc việc cleanup khi bị SIGKILL.

## 27. Resource ownership: ai tạo, người đó dọn

Một quy tắc thiết kế quan trọng:

> **Không xóa hoặc gửi tín hiệu cho resource mà workflow không chứng minh được mình sở hữu.**

Ví dụ nếu tạo temp bằng `mktemp`:

~~~bash
tmp=$(mktemp) || exit 1
~~~

script nên lưu **đúng path trả về** và chỉ xóa path đó, không quét một thư mục chung theo mẫu tên:

~~~bash
# Không khuyến nghị:
# rm -rf /tmp/my-job-*
~~~

Wildcard có thể khớp file của workflow khác. `rm -rf` trên input do bên ngoài kiểm soát còn có nguy cơ xóa nhầm dữ liệu.

Tương tự, một script tạo một child process nên giữ handle/PID đó và chỉ stop đúng đối tượng. Không dùng `killall` theo tên executable nếu có thể có những phiên khác đang chạy.

### Cleanup nên idempotent

Một hàm cleanup **idempotent** khi gọi nhiều lần không gây hành vi ngoài ý muốn:

~~~bash
cleanup_temp() {
  if [[ -n "${tmp:-}" ]]; then
    rm -f -- "$tmp" || :
    tmp=''
  fi
}
~~~

Với resource khác như lock, network session hoặc transaction, idempotency cần thiết kế theo cơ chế tương ứng; không đủ chỉ thêm `|| :` để bỏ qua lỗi.

## 28. Lock và yêu cầu dừng

Một script có thể giữ lock để ngăn hai bản chạy đồng thời. Nếu bị hủy:

- Lock gắn với **file descriptor/process** có thể được OS thu hồi khi process chết, tùy loại lock.
- Lock tạo bằng **thư mục/file marker** có thể để lại dấu vết nếu process bị SIGKILL.
- Việc xóa lock không thuộc quyền sở hữu có thể cho hai writer chạy đồng thời.

Trên Linux, `flock` có thể hỗ trợ quản lý lock với FD/tiến trình; nhưng tiện ích, option và semantics không portable trên mọi Unix/macOS/WSL.

Nếu dùng `mkdir lockdir` như một primitive:

~~~bash
lock_dir='./.my-workflow.lock'

if mkdir -- "$lock_dir"; then
  printf 'Đã giữ lock theo hợp đồng thư mục\n'
else
  printf 'Có thể workflow khác đang giữ lock\n' >&2
fi
~~~

Cần **cơ chế recovery cho lock mồ côi**; không tự `rm -rf "$lock_dir"` khi thấy nó tồn tại mà không xác minh ownership. Một lock file marker chứa PID **không đủ** để xác minh process identity vì PID có thể tái sử dụng.

## 29. Thời hạn chờ và retry: tránh nhân đôi tác dụng phụ

Giả sử một HTTP request gửi yêu cầu tạo hóa đơn, nhưng client timeout trước khi nhận phản hồi. Điều đó **không chứng minh server chưa tạo hóa đơn**.

Một retry vô điều kiện có thể tạo bản ghi trùng:

~~~text
Client gửi request tạo đối tượng
    ↓
Server đã xử lý
    ↓
Phản hồi bị mất / client timeout
    ↓
Client retry cùng request
    ↓
Nguy cơ tạo hai đối tượng
~~~

Các chiến lược tốt:

1. Dùng **idempotency key** nếu API hỗ trợ.
2. Chọn operation idempotent hoặc có transaction semantics.
3. Chỉ retry những lỗi được quy định là retryable.
4. Giới hạn số lần, backoff và tổng deadline.
5. Giữ correlation ID/log để đối soát.
6. Đối với tác vụ không idempotent, hỏi/kiểm tra trạng thái server trước khi thử lại.

Timeout có nghĩa **caller không nhận kết quả trong thời hạn**, chứ không có nghĩa **thao tác chắc chắn chưa xảy ra**.

## 30. Tránh zombie và orphan process

Trên Unix-like:

- **Zombie process** là child đã kết thúc nhưng parent chưa thu exit status bằng cơ chế wait thích hợp; nó không còn thực thi lệnh.
- **Orphan process** là process mất parent ban đầu và có thể được nhận nuôi bởi process quản lý khác theo hệ điều hành.
- **Running descendant** là child/cháu vẫn làm việc sau khi shell cha thoát.

Các trạng thái này khác nhau. Không “kill zombie” như một process đang chạy; parent cần **reap** đúng child hoặc hệ quản lý process phải xử lý lifecycle.

Một script khởi chạy nhiều background jobs:

~~~bash
pids=()

for n in 1 2 3; do
  sleep "$n" &
  pids+=("$!")
done

failed=0

for pid in "${pids[@]}"; do
  if wait "$pid"; then
    :
  else
    rc=$?
    printf 'Child %s thất bại: %s\n' "$pid" "$rc" >&2
    failed=1
  fi
done

exit "$failed"
~~~

Đây là ví dụ nhỏ với các lệnh `sleep` an toàn. Khi có signal giữa vòng `wait`, phải xem thêm chính sách dừng tất cả child; ví dụ trên chỉ minh họa **thu status khi kết thúc bình thường**, chưa phải supervisor hoàn chỉnh.

## 31. Logging trạng thái dừng và mã thoát

Để chẩn đoán, một workflow nên ghi:

- Thời điểm bắt đầu/yêu cầu dừng/hoàn tất.
- Task ID, process owner và child PID nếu hợp lệ.
- Nguyên nhân: normal completion, user interrupt, supervisor TERM, deadline, native failure.
- Grace period đã cấp và có escalation hay không.
- Status từng bước và exit code cuối.
- File tạm/lock đã được dọn hay cleanup có lỗi.
- Hệ nào là nguồn xác nhận output/transaction đã commit.

Nhưng không cần log toàn bộ command line nếu chứa secret, token hoặc thông tin nhạy cảm. Cần có **retention** phù hợp và phân biệt timestamp tường với monotonic duration.

Ví dụ một helper Bash:

~~~bash
log_event() {
  local level=$1
  shift

  printf '[%s] %s\n' "$level" "$*" >&2
}

log_event INFO 'Bắt đầu kiểm tra'
log_event WARN 'Gần hết deadline'
log_event ERROR 'Producer trả mã 7'
~~~

Trên đây là logging đơn giản; production có thể dùng JSON structured logs/trace ID, nhưng không nên in ra stdout nếu stdout là dữ liệu dùng trong pipeline.

## 32. PowerShell: `try/finally` và cleanup có kiểm soát

Trong PowerShell, `try { ... } finally { ... }` giúp dọn tài nguyên khi rời khối xử lý theo những đường thực thi engine hỗ trợ:

~~~powershell
$tempFile = Join-Path -Path ([System.IO.Path]::GetTempPath()) -ChildPath ("demo-" + [guid]::NewGuid().ToString('N') + '.txt')

try {
    'temporary data' | Set-Content -LiteralPath $tempFile -ErrorAction Stop
    $content = Get-Content -LiteralPath $tempFile -Raw -ErrorAction Stop
    Write-Output $content
}
finally {
    if (Test-Path -LiteralPath $tempFile) {
        Remove-Item -LiteralPath $tempFile -Force -ErrorAction SilentlyContinue
    }
}
~~~

- `try` giữ thao tác chính.
- `finally` cố thực hiện cleanup khi rời khối.
- `-LiteralPath` tránh coi ký tự đặc biệt trong đường dẫn là wildcard.
- `-ErrorAction Stop` giúp nhiều lỗi cmdlet trở thành terminating error.
- Tên file ngẫu nhiên là minh họa; dữ liệu nhạy cảm cần ACL và nơi lưu thích hợp.

**Giới hạn:** `finally` không bảo đảm chạy khi process bị termination cưỡng bức, host chết hoặc mất điện. Cleanup ném exception mới có thể che lỗi gốc; cần ghi nhận cả hai nguyên nhân khi quan trọng.

## 33. PowerShell `Wait-Job -Timeout` chỉ giới hạn việc đợi

~~~powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Seconds 20
    'finished'
}

try {
    $done = Wait-Job -Job $job -Timeout 2

    if ($null -eq $done) {
        Write-Warning 'Job chưa hoàn thành trong thời gian đợi'
        Stop-Job -Job $job
        Wait-Job -Job $job | Out-Null
    }

    $result = Receive-Job -Job $job
    Write-Output $result
}
finally {
    Remove-Job -Job $job -ErrorAction SilentlyContinue
}
~~~

`Wait-Job -Timeout 2` giới hạn khoảng đợi của **caller**, không tự hủy job. `Stop-Job` là yêu cầu riêng; không phải mọi job type hay native descendant đều phản hồi ngay.

### Job không phải toàn bộ process tree

Nếu job tạo một executable ngoài, dừng job **không bảo đảm mọi process con đã được dừng sạch**. Phải xác định owner và lifecycle của chúng. `Remove-Job` xóa job khỏi bộ quản lý, không phải lệnh kill universal.

Không dùng `Get-Job | Stop-Job` khi trong phiên có job do workflow khác tạo; luôn quản lý đúng những object bạn sở hữu.

## 34. PowerShell `Start-Process` và timeout của process

`Start-Process -PassThru` trả một object `System.Diagnostics.Process`:

~~~powershell
$pwshExe = (Get-Command -Name 'pwsh' -CommandType Application -ErrorAction Stop).Source
$process = Start-Process -FilePath $pwshExe -ArgumentList '-NoProfile', '-NonInteractive', '-Command', 'Start-Sleep -Seconds 30' -PassThru -ErrorAction Stop

try {
    $finished = $process.WaitForExit(2000)

    if (-not $finished) {
        Write-Warning 'Quá thời hạn chờ 2 giây'

        # Cưỡng chế đúng process vừa tạo, không phải graceful stop.
        $process.Kill()

        if (-not $process.WaitForExit(2000)) {
            throw 'Không xác nhận được process đã kết thúc'
        }

        throw [System.TimeoutException]::new('Native process timed out')
    }

    if ($process.ExitCode -ne 0) {
        throw "Native process failed: $($process.ExitCode)"
    }
}
finally {
    $process.Dispose()
}
~~~

`.WaitForExit(2000)` dùng timeout **mili giây**, trả Boolean có kết thúc kịp không. Ví dụ chỉ chạy khi `pwsh` có sẵn.

**Cảnh báo:**

- `.Kill()` là cưỡng chế; không bảo đảm ứng dụng có cơ hội cleanup mềm.
- Giết một process không luôn giết hết descendants.
- `Dispose()` giải phóng handle trong caller, không tự dừng process còn sống.
- `Start-Process -ArgumentList` có quy tắc quote/argv riêng; cần thử các đối số phức tạp trên OS/PowerShell đích.
- Nếu Kill/WaitForExit lỗi, báo trạng thái resource chưa xác nhận dừng.
- Windows PowerShell 5.1 dùng .NET Framework, không bảo đảm có các overload API mới như `Kill(entireProcessTree)`.

Nếu ứng dụng hỗ trợ shutdown API, service stop, IPC cancel hoặc graceful interface riêng, hãy dùng nó **trước** khi cưỡng chế.

## 35. Windows và POSIX khác về signal

Windows có process termination API, console control events và service control, không phải cùng mô hình POSIX signal. Vì vậy `Stop-Process` trên Windows **không phải bản dịch đầy đủ** của `kill -TERM` Unix.

| Nhu cầu | Unix-like/Bash | Windows/PowerShell |
| --- | --- | --- |
| Ngắt tương tác | `SIGINT` tới foreground process group | Console Ctrl+C và host-specific handling |
| Dừng mềm | `SIGTERM` nếu app hỗ trợ | Service control, app cancel API, cooperative flag |
| Cưỡng chế | `SIGKILL` | Process termination / `Stop-Process` |
| Cleanup | `trap EXIT`/signal traps | `try/finally`, disposal, cancellation |
| Timeout job | Supervisor / GNU `timeout` | `Wait-Job -Timeout` chỉ giới hạn chờ |
| Timeout process | External supervisor | `WaitForExit(timeoutMs)` |
| Theo dõi job | Bash job/process PID | PowerShell `Job` objects |
| Theo dõi process | PID và `wait` | Process object/`ExitCode` |

**PowerShell Job** khác **Windows Job Object** của OS. Job Object ở Windows quản lý nhóm process và tài nguyên theo cơ chế riêng; không giả định PowerShell `Start-Job` tự có cùng policy.

Không dùng `Stop-Process -Name ...` rộng để cleanup; chỉ quản lý process/PID đã biết và sở hữu.

## 36. Hủy hợp tác bằng cancellation token trong PowerShell/.NET

`CancellationTokenSource` là một cơ chế **cooperative cancellation**, không phải lệnh giết process:

~~~powershell
$cts = [System.Threading.CancellationTokenSource]::new()

try {
    $cts.CancelAfter([TimeSpan]::FromSeconds(2))

    foreach ($item in 1..10) {
        # Kiểm tra tại ranh giới mỗi đơn vị công việc.
        $cts.Token.ThrowIfCancellationRequested()

        Write-Output "Processing $item"
        Start-Sleep -Milliseconds 300
    }
}
catch [System.OperationCanceledException] {
    Write-Warning 'Đã nhận yêu cầu hủy theo deadline'
}
finally {
    $cts.Dispose()
}
~~~

Khi deadline tới, token được đánh dấu cancelled; code phát hiện **ở lần kiểm tra kế tiếp**. Nếu script đang mắc kẹt ở native executable hoặc I/O không theo dõi token, cancellation request **không tự ngắt ngay**.

Để cơ chế này hữu ích:

1. Ngừng nhận thêm tác vụ mới.
2. Kiểm tra token ở các điểm an toàn.
3. Báo **cancelled** thay vì success nếu chưa hoàn tất.
4. Dọn/đóng resource theo giới hạn thời gian.
5. Truyền trạng thái đến caller bằng exception/result object.

Không catch `OperationCanceledException` rồi lặng lẽ trả một kết quả “thành công” cho CI.

## 37. Ctrl+C và giới hạn `finally` trong PowerShell

Trong terminal PowerShell, Ctrl+C thường yêu cầu ngừng pipeline hiện tại. Nhưng hành vi thực tế chịu ảnh hưởng của **host**, native executable đang chạy, remoting, console control và phiên PowerShell.

Không nên khẳng định:

- Mọi Ctrl+C đều tạo exception mà `catch` bắt được.
- Mọi `finally` chắc chắn hoàn tất sau Ctrl+C.
- `Stop-Job` luôn dừng sạch process tree.
- Windows có `SIGTERM` giống hệt POSIX.
- `Stop-Process` luôn cho ứng dụng cơ hội flush dữ liệu.

**Cách thiết kế:** cleanup theo luồng code có thể xử lý, đồng thời có **recovery sau crash** để xử lý file tạm/lock/output dở dang.

Với Windows services, dùng service control hoặc cơ chế dừng của ứng dụng; không dựa vào console Ctrl+C của một terminal không sở hữu service.

## 38. CI, container và PID 1

Trong CI hoặc container orchestrator, hệ quản lý có thể gửi yêu cầu dừng mềm trước, rồi cưỡng chế sau một grace period. Hành vi tín hiệu, deadline và quản lý descendants phụ thuộc runtime/configuration.

Những điểm dễ sai:

- Shell wrapper ở PID 1 có trách nhiệm khác shell tương tác; Linux xử lý một số signal với PID 1 theo quy tắc đặc biệt.
- Wrapper không forward signal thì ứng dụng chính có thể không nhận yêu cầu dừng.
- Nếu script dùng `exec`, Bash được thay bằng app; nó không thể thực hiện hậu xử lý như shell supervisor sau khi app kết thúc.
- Nếu không reap child, process kết thúc có thể để lại zombie.
- Khi supervisor hết grace period, process có thể bị kill, không có cleanup theo trap.

### Mô hình một ứng dụng chính

~~~bash
#!/usr/bin/env bash

# Thiết lập môi trường xong, chuyển quyền chạy cho chương trình chính.
exec some-application --config '/app/config.json'
~~~

`some-application` là placeholder; trong ứng dụng thật phải thay bằng executable có thật.

Khi cần quản lý **nhiều process**, nên dùng init/supervisor chuyên dụng hoặc launcher đã kiểm tra khả năng **forward signal, chờ/reap và escalate theo deadline**, không chỉ viết vài dòng trap rồi mong mọi descendant được dừng.

**Deadline của hệ bên ngoài là giới hạn cao hơn**: timeout nội bộ trong Bash/PowerShell không thể buộc CI hoặc orchestrator kéo dài thời hạn của nó.

## 39. Dừng giữa các bước và điểm commit

Một workflow xuất báo cáo có thể là:

~~~text
Tải dữ liệu → Xử lý → Ghi report.tmp → Validate → Rename thành report.json
~~~

Nếu dừng:

| Giai đoạn | Chiến lược |
| --- | --- |
| Trước khi tải | Không công bố kết quả |
| Trong request | Hủy theo API nếu có; timeout không chứng minh server chưa xử lý |
| Đang tính | Không báo success khi mới hoàn tất một phần |
| Đang ghi temp | Không đè file đích; cleanup temp/recovery |
| Sau validate, trước rename | Cân nhắc retry commit theo contract |
| Sau rename | Output mới đã thấy; có thể cần đồng bộ log/checkpoint |
| Sau SIGKILL/mất điện | Khởi động lại cần phát hiện temp/lock mồ côi |

### Atomic file rename khác distributed transaction

Rename một file trên filesystem hỗ trợ có thể cung cấp **atomic visibility**, nhưng nó không làm cho **database + API + nhiều file** cùng commit nguyên tử. Workflow nhiều hệ thống cần transaction, outbox/saga, idempotency và đối soát theo yêu cầu nghiệp vụ.

## 40. Ví dụ tổng hợp Bash: deadline, file tạm và kết quả nguyên vẹn

Script mẫu dùng GNU `timeout` để giám sát producer an toàn, kiểm tra status, rồi chỉ công bố output nếu hoàn thành.

~~~bash
#!/usr/bin/env bash
set -u

if (( $# != 1 )); then
  printf 'Usage: %s OUTPUT_PATH\n' "$0" >&2
  exit 2
fi

output=$1
output_dir=$(dirname -- "$output")
tmp=''

cleanup() {
  local rc=$?
  trap - EXIT

  if [[ -n "$tmp" ]]; then
    rm -f -- "$tmp" || {
      printf 'Cảnh báo: không xóa được %s\n' "$tmp" >&2
    }
  fi

  exit "$rc"
}

trap cleanup EXIT
trap 'printf "INT: stopping\n" >&2; exit 130' INT
trap 'printf "TERM: stopping\n" >&2; exit 143' TERM

if ! command -v timeout > /dev/null 2>&1; then
  printf 'Cần GNU timeout hoặc supervisor phù hợp\n' >&2
  exit 127
fi

# output_dir phải là thư mục đã được chọn và kiểm soát.
tmp=$(mktemp "$output_dir/.report.XXXXXXXX") || exit 1

# Producer giả lập, hoàn toàn không dùng dữ liệu ngoài.
if timeout -s TERM -k 2s 5s bash -c '
  printf "item,value\n"
  printf "A,1\n"
  sleep 1
  printf "B,2\n"
' > "$tmp"; then
  :
else
  rc=$?
  printf 'Producer thất bại: rc=%s\n' "$rc" >&2
  exit "$rc"
fi

if [[ ! -s "$tmp" ]]; then
  printf 'Output rỗng\n' >&2
  exit 3
fi

# Ứng dụng thực tế phải validate CSV/schema thật ở đây.
if mv -f -- "$tmp" "$output"; then
  tmp=''
  printf 'Đã công bố: %s\n' "$output" >&2
else
  rc=$?
  printf 'Rename thất bại: rc=%s\n' "$rc" >&2
  exit "$rc"
fi
~~~

Chỉ chạy trong thư mục học tập, ví dụ sau khi lưu script:

~~~bash
bash ./safe-report.sh './report-demo.csv'
rc=$?
printf 'workflow rc=%s\n' "$rc"
~~~

**Cảnh báo:** `mv -f` có thể ghi đè file đích; không chạy lên dữ liệu thật chưa sao lưu.

### Những gì ví dụ thể hiện

- Producer được giám sát theo deadline và grace period của GNU `timeout`.
- Exit status của producer được kiểm tra trước khi commit.
- File đích không bị ghi từng phần trực tiếp.
- File temp được tạo cùng thư mục output, thuận lợi cho rename trong cùng filesystem.
- `EXIT` trap cố cleanup, INT/TERM handler trả mã thể hiện dừng.
- Không kill theo tên chương trình/PID không được quản lý.
- Log đi stderr, không trộn với dữ liệu output.

### Giới hạn cần bổ sung trong production

- `SIGKILL`/mất điện không chạy trap.
- Chỉ kiểm tra `-s`, chưa xác thực định dạng/schema CSV.
- Rename không tự đảm bảo fsync/crash durability.
- Thời gian toàn workflow có thể vượt 5 giây do validate/rename/cleanup.
- Descendant daemonize/tách process group có thể vượt ngoài cơ chế giám sát đơn giản.
- Multiple writers, symlink, thư mục không tin cậy hoặc network filesystem cần bảo vệ thêm.

## 41. Chiến lược kiểm thử việc dừng an toàn

Kiểm thử shutdown chỉ với đường chạy thành công là chưa đủ. Một script có thể chạy bình thường hàng trăm lần rồi để lại dữ liệu hỏng khi bị gián đoạn đúng thời điểm.

Hãy phân biệt các nhóm bài thử:

| Nhóm | Điều kiện mô phỏng | Kỳ vọng |
| --- | --- | --- |
| Hoàn tất bình thường | Producer kết thúc trước deadline | Output đúng, status 0, temp được dọn |
| Lỗi command | Producer trả status khác 0 | Không công bố output dở dang; báo mã lỗi |
| Timeout mềm | Producer lâu hơn deadline, nhận TERM | Có yêu cầu cancel, status timeout theo hợp đồng |
| Không hợp tác | Producer bỏ qua TERM | Supervisor escalate sau grace period hữu hạn |
| User interrupt | Ctrl+C trong terminal test | Không khởi chạy thêm công việc, cleanup tốt nhất có thể |
| Lỗi khi tạo temp | Không có quyền ghi trong thư mục thử | Báo lỗi sớm, không sửa output cũ |
| Lỗi rename/commit | Đích không phù hợp/chính sách mô phỏng | Không báo success, giữ thông tin nguyên nhân |
| Nhiều writer | Hai bản script cùng ghi một đích | Có lock/concurrency policy rõ |
| Shutdown giữa ghi | Có dữ liệu temp chưa hoàn tất | Output chính vẫn nhất quán |
| SIGKILL/crash mô phỏng | Test runner chỉ kill process của chính nó | Không dựa vào trap; kiểm tra recovery lần sau |

### Mô phỏng timeout không gây tác dụng phụ

Trong môi trường GNU timeout:

~~~bash
if timeout -k 1s 1s sleep 10; then
  printf 'Không timeout\n'
else
  rc=$?
  printf 'Đã kết thúc theo hạn/lỗi: %s\n' "$rc" >&2
fi
~~~

Với GNU timeout mặc định, mã thường là `124` khi quá hạn; không trộn với trường hợp command tự trả `124` mà không có telemetry bổ sung.

### Mô phỏng nhận TERM với shell thử độc lập

Ví dụ **chỉ minh họa**:

~~~bash
bash -c '
  trap '\''printf "child received TERM\n" >&2; exit 143'\'' TERM
  while :; do sleep 1; done
' &
test_pid=$!

# Chỉ gửi tín hiệu tới process vừa tạo:
kill -TERM "$test_pid"

if wait "$test_pid"; then
  printf 'Child status 0\n'
else
  rc=$?
  printf 'Child status %s\n' "$rc"
fi
~~~

Lưu ý các race khi child chưa kịp cài trap và việc shell đang đợi `sleep`. Bài thử tự động nên dùng synchronization/handshake, không suy luận chắc chắn từ vài mili giây `sleep`.

### Kiểm thử phải cô lập tài nguyên

- Chỉ dùng thư mục sandbox và file output **riêng** cho mỗi test.
- Không gửi tín hiệu theo tên process hoặc PID từ bên ngoài.
- Nếu test dùng deadline dài, supervisor của test cũng phải có timeout.
- Không mô phỏng crash bằng cách dừng process quan trọng trên máy.
- Test phải dọn đúng process/file mà **test tạo**.
- Nếu chưa thể kiểm thử hard kill an toàn, hãy ghi rõ giới hạn kiểm tra thay vì mô tả như đã được xác nhận.

## 42. Lỗi thường gặp và hướng xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `trap EXIT` không chạy sau `kill -9` | SIGKILL không thể bắt | Cần recovery/atomic output, không phụ thuộc trap |
| Ctrl+C dừng lệnh nhưng shell không nhận trap như dự tính | Signal tác động foreground process group, ngữ cảnh shell khác | Xác định TTY/process group và host thực tế |
| `trap "echo $?" EXIT` in status sai | Mở rộng biến lúc đăng ký | Dùng nháy đơn, lưu `$?` ngay đầu handler |
| Cleanup làm mất mã lỗi gốc | Lệnh cleanup cuối hoặc `exit` thay status | Lưu original status, quyết định rõ chính sách trả lỗi |
| Ghi log/cleanup chạy lặp | Nhiều trap bị ghi đè/tái nhập hoặc nhiều nguồn cleanup | Một cleanup owner, idempotent, tắt trap khi cần |
| Gửi TERM mà child không dừng | Child bỏ qua TERM hoặc đang blocking | Grace period hữu hạn, supervisor escalation |
| Parent thoát nhưng descendant còn chạy | Chỉ gửi signal tới một PID wrapper | Quản lý process tree/group/cgroup có chủ đích |
| `kill -0 PID` trả 0 nhưng process không đúng | PID tái sử dụng hoặc không khẳng định identity | Sở hữu handle và kiểm tra metadata/process identity |
| `kill -TERM -- "-$pgid"` làm dừng shell khác | PGID không thuộc group riêng của workflow | Không kill group chưa tạo/xác minh |
| `wait` trả mã khác 0 dù child có thể còn sống | Wait bị signal/trap ngắt | Kiểm tra và quản lý trạng thái child tường minh |
| `timeout` không có trên macOS | GNU timeout không mặc định | Kiểm tra tool, dùng supervisor/tùy chọn OS phù hợp |
| `timeout 5s cmd1 \| cmd2` không giới hạn toàn pipeline | Chỉ giám sát một vế | Thiết kế supervisor cho cả pipeline/workload |
| `timeout` báo 124 nhưng command cũng có thể tự trả 124 | Mã timeout không luôn phân biệt nguồn duy nhất | Thêm telemetry/contract không trùng mã |
| `--preserve-status` làm mất 124 | Đã thay chính sách status của GNU timeout | Hiểu tùy chọn và sửa cách phân loại |
| Temp còn sau crash | SIGKILL/mất điện không cleanup | Recovery và retention policy |
| Output bị cắt dở | Ghi trực tiếp bằng `> dest` trước khi commit | Temp + validate + rename khi phù hợp |
| Rename thành công nhưng mất dữ liệu sau mất điện | Atomic visibility không tương đương durability | Cân nhắc fsync theo filesystem/OS |
| Retry tạo bản ghi trùng | Timeout không chứng minh server chưa xử lý | Idempotency key/đối soát |
| `Wait-Job -Timeout` hết hạn mà job còn chạy | Timeout chỉ áp dụng cho wait | Chủ động `Stop-Job`/cleanup đúng job |
| `Stop-Job` không dừng native descendant | Job lifecycle khác process tree | Quản lý native process riêng |
| `Start-Process` không nhận `Receive-Job` | Process object khác PowerShell Job | Dùng process methods và `ExitCode` |
| PowerShell `finally` không cứu được sau process kill | Process không còn thực thi mã | Thiết kế persistent recovery |
| Container không nhận TERM | Wrapper/PID 1/forwarding không phù hợp | Dùng `exec` đúng trường hợp hoặc init/supervisor |
| Cleanup xóa nhầm file | Wildcard/path không kiểm soát | Chỉ dọn resource được tạo và ghi nhận owner |

## 43. Bài tập có đáp án

### Bài 1 — Dừng mềm khác dừng cưỡng bức?

**Câu hỏi:** `SIGTERM` và `SIGKILL` khác nhau thế nào?

**Đáp án:** TERM thường là yêu cầu dừng mà process có thể bắt/xử lý để cleanup. KILL yêu cầu OS cưỡng chế kết thúc và không thể bị bắt/bỏ qua; không có cơ hội chạy `trap EXIT` trong process bị kill.

### Bài 2 — Exit status và signal

**Câu hỏi:** Exit status `143` chứng minh chắc chắn process nhận SIGTERM không?

**Đáp án:** Không. Trên Linux nó thường theo quy ước 128+15, nhưng script có thể chủ động `exit 143`. Muốn xác định nguồn phải kết hợp thông tin từ supervisor, status và logs.

### Bài 3 — `EXIT` trap

~~~bash
trap 'printf "cleanup\n" >&2' EXIT
~~~

**Câu hỏi:** Nó có chạy sau `SIGKILL` không?

**Đáp án:** Không. `SIGKILL` không cho Bash chạy action trong process bị kill. Cần thiết kế phục hồi tài nguyên còn lại.

### Bài 4 — Mở rộng `$?`

~~~bash
trap "echo $?" EXIT
~~~

**Câu hỏi:** Vì sao có thể in status cũ?

**Đáp án:** Vì `$?` được mở rộng khi dòng `trap` được thực thi. Dùng nháy đơn để trì hoãn, và lưu status đầu tiên trong handler.

### Bài 5 — GNU timeout với grace period

**Yêu cầu:** Cho lệnh tối đa 20 giây trước TERM, và thêm 3 giây trước khi KILL nếu vẫn không dừng.

**Đáp án:**

~~~bash
timeout -s TERM -k 3s 20s some-command
~~~

`some-command` là placeholder. Dùng theo hợp đồng GNU coreutils, không mặc định portable trên mọi OS.

### Bài 6 — `timeout` trả 124

**Câu hỏi:** Có thể phân loại 124 là timeout ở mọi chương trình và mọi phiên bản `timeout` không?

**Đáp án:** Không. GNU timeout mặc định thường dùng 124 khi timeout, nhưng command tự có thể trả 124, `--preserve-status` thay đổi cách trả và các triển khai khác có thể khác.

### Bài 7 — `wait` với child PID

~~~bash
sleep 1 &
pid=$!
wait "$pid"
rc=$?
~~~

**Câu hỏi:** Điều gì đang được theo dõi?

**Đáp án:** Shell lưu PID liên quan background command mới tạo và dùng `wait` để chờ/thu status của child theo quy tắc Bash. Nếu signal làm `wait` bị ngắt, cần kiểm tra child có còn chạy không.

### Bài 8 — `kill -0`

**Câu hỏi:** `kill -0 1234` trả 0 có chứng minh PID 1234 vẫn là child ban đầu?

**Đáp án:** Không. Nó chủ yếu kiểm tra tồn tại/quyền; PID có thể tái sử dụng. Cần quản lý identity/ownership từ lúc tạo.

### Bài 9 — Process group

**Câu hỏi:** Vì sao không dùng `kill -TERM 0` trong cleanup chung?

**Đáp án:** Nó có thể nhắm vào process group của caller, bao gồm các process không thuộc resource mà script có quyền dừng. Chỉ gửi signal tới nhóm đã tạo và xác minh đúng.

### Bài 10 — File tạm và atomic rename

**Câu hỏi:** Ghi vào temp trong cùng thư mục rồi rename giúp điều gì?

**Đáp án:** Trong filesystem hỗ trợ, có thể tránh để người đọc thấy file đích được ghi dở và cung cấp atomic visibility. Nó không tự cung cấp crash durability, không ngăn concurrent writers và không tạo transaction qua nhiều hệ thống.

### Bài 11 — Retry sau timeout

**Tình huống:** Client gửi yêu cầu tạo hóa đơn rồi timeout. Có nên gửi lại ngay không?

**Đáp án:** Không mặc định. Server có thể đã tạo hóa đơn. Cần idempotency key, kiểm tra trạng thái hoặc cơ chế retry phù hợp để tránh trùng side effect.

### Bài 12 — PowerShell `Wait-Job -Timeout`

**Câu hỏi:** Lệnh này có hủy job không?

~~~powershell
Wait-Job -Job $job -Timeout 5
~~~

**Đáp án:** Không. Nó chỉ giới hạn thời gian caller chờ. Cần quyết định có `Stop-Job` đúng job hay tiếp tục theo policy.

### Bài 13 — PowerShell process timeout

**Yêu cầu:** Kiểm tra một process object `$process` có kết thúc trong 2 giây hay không.

**Đáp án:**

~~~powershell
$finished = $process.WaitForExit(2000)

if (-not $finished) {
    Write-Warning 'Timeout waiting for process'
}
~~~

Không tự kill nếu bài chỉ yêu cầu **kiểm tra**. Nếu cần kill, chỉ thao tác process đang thuộc workflow và hiểu đây có thể là dừng cưỡng bức.

### Bài 14 — `Stop-Job` và `Stop-Process`

**Câu hỏi:** Hai lệnh có cùng object/semantics không?

**Đáp án:** Không. Một lệnh tác động PowerShell job, một lệnh tác động OS process. Job không đồng nghĩa process tree; không dùng job object như PID.

### Bài 15 — PowerShell `finally`

**Câu hỏi:** Có đảm bảo chạy sau khi Windows cưỡng chế terminate process không?

**Đáp án:** Không. Khi process không còn khả năng thực thi code, `finally` không thể bảo đảm dọn. Cần persistent recovery.

### Bài 16 — PID 1 trong container

**Câu hỏi:** Khi nào dùng `exec some-app` trong Bash entrypoint?

**Đáp án:** Thích hợp khi script chỉ chuẩn bị môi trường rồi chuyển thành **một ứng dụng chính**, không cần post-processing/cleanup bởi chính Bash sau khi app kết thúc. Nếu cần nhiều child và quản lý lifecycle, dùng init/supervisor hoặc launcher có policy rõ.

### Bài 17 — Kết quả sau signal

**Yêu cầu:** Script bị hủy giữa lúc ghi report. Có được ghi “SUCCESS” vào log chỉ vì cleanup đã chạy không?

**Đáp án:** Không. Cleanup là hoàn tất công việc hậu xử lý tài nguyên, không phải bằng chứng report đã được validate và commit. Phải trả cancelled/failed trừ khi nghiệp vụ thực sự đã hoàn thành và có thể chứng minh.

### Bài 18 — Lựa chọn deadline

**Tình huống:** CI deadline 60 giây; request đơn có thể mất 30 giây, retry ba lần.

**Đáp án:** Phải phân chia **time budget tổng** và giới hạn số retry/backoff. Không để ba lần 30 giây cộng cleanup vượt 60 giây rồi mong CI cho thêm thời gian. Nên đặt per-operation timeout nhỏ hơn và kiểm tra remaining budget.

## 44. Checklist thiết kế shutdown và deadline

- [ ] Tôi xác định **nguyên nhân dừng**: normal, INT, TERM, lỗi, deadline hay external supervisor.
- [ ] Tôi biết process/script nào sở hữu mỗi child PID, temp file, lock, socket và job.
- [ ] Tôi phân biệt **graceful cancel** với **forceful termination**.
- [ ] Tôi biết SIGKILL/SIGSTOP không thể bắt bằng `trap`.
- [ ] Tôi không coi `trap EXIT`/PowerShell `finally` là bảo đảm khi host chết.
- [ ] Tôi đăng ký trap bằng quoting đúng và lưu exit status gốc trước cleanup.
- [ ] Tôi không ghi đè nhiều `EXIT` trap mà không có một cleanup coordinator.
- [ ] Hàm cleanup chỉ đụng tài nguyên do chính workflow tạo.
- [ ] Tôi không dùng `killall`/`pkill` hoặc `Stop-Process -Name` rộng trong cleanup.
- [ ] Tôi không dùng PGID âm/`kill 0` nếu chưa tạo và xác minh process group riêng.
- [ ] Tôi biết `kill -0` không xác minh process identity tuyệt đối.
- [ ] Tôi `wait` những child cần theo dõi và hiểu `wait` có thể bị signal ngắt.
- [ ] Tôi có deadline cho mỗi bước blocking và **time budget tổng**.
- [ ] Grace period hữu hạn; escalation chỉ khi policy cho phép.
- [ ] Tôi biết implementation `timeout` thực tế và trạng thái trả của nó.
- [ ] Tôi không nhầm `--preserve-status`/mã 124 với phép chứng minh tuyệt đối timeout.
- [ ] Tôi không nghĩ `pipefail` hay `set -e` tự xử lý được mọi lỗi trong signal handler.
- [ ] Tôi ghi vào file tạm rồi validate/commit nếu cần tránh output dở dang.
- [ ] Tôi phân biệt atomic visibility với crash durability.
- [ ] Tôi có recovery khi SIGKILL/mất điện để lại temp/lock.
- [ ] Tôi dùng retry với idempotency, không coi timeout là “server chắc chắn chưa làm gì”.
- [ ] Tôi kiểm tra version/khả năng của GNU timeout, macOS và WSL.
- [ ] Tôi biết PowerShell `Wait-Job -Timeout` không tự stop job.
- [ ] Tôi phân biệt PowerShell Job, Windows Job Object và OS Process.
- [ ] Tôi biết `.Kill()`/`Stop-Process` có thể là cưỡng chế và không bảo đảm cleanup.
- [ ] Tôi không bật debug/log làm lộ secret/token.
- [ ] Tôi chỉ test signal/kill trong sandbox với process do mình tạo.
- [ ] Tôi có bài thử success, lỗi, timeout, TERM, không hợp tác, crash/restart và concurrent writers.

## 45. Ghi nhớ

**Dừng an toàn là một giao thức nhiều bước**, không phải một lệnh `kill`. Khi có yêu cầu dừng hoặc hết thời hạn, workflow nên **ngừng tạo việc mới**, thông báo cho những worker có quyền quản lý, cấp một **grace period có giới hạn**, theo dõi status, rồi chỉ cưỡng chế những tiến trình phù hợp nếu chính sách cho phép. Cần phân biệt tín hiệu, mã thoát, PID, process group, timeout của từng bước và deadline của toàn workflow.

Trong Bash, `trap` giúp phản ứng với `INT`/`TERM` và cleanup qua `EXIT` ở những đường thực thi được shell xử lý, nhưng **`SIGKILL`, crash và mất điện không cho cleanup chạy**. `wait` giúp thu child status, còn GNU `timeout -s TERM -k ...` cung cấp cơ chế giới hạn thời gian với escalation theo contract GNU. Không được giết bừa một process group hoặc PID không được quản lý; cần hiểu signal forwarding, process trees và trạng thái sau hủy.

Trong PowerShell, `try/finally`, `Wait-Job -Timeout`, `Stop-Job`, `Start-Process` và `WaitForExit(timeoutMs)` giải quyết những phần khác nhau của lifecycle. **Timeout của một lần đợi không tự động là cancel**; `Stop-Job` không mặc nhiên quản lý mọi native descendant, còn `.Kill()` có thể là cưỡng chế không cleanup. Windows cũng không có một bản sao hoàn toàn tương đương POSIX `SIGTERM`.

Độ tin cậy phụ thuộc cả vào **tính nhất quán dữ liệu**: ghi temp, validate, công bố output theo điểm commit rõ, kiểm tra mã lỗi, làm retry idempotent và có recovery sau crash. Một automation tốt phải trả lời được: **công việc nào đang chạy, ai có quyền dừng, deadline nào đang áp dụng, kết quả đã commit chưa, khi dừng còn tài nguyên nào và lần chạy sau khôi phục thế nào**.
