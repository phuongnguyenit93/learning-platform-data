# Thời hạn chờ và hủy tiến trình con

Một ứng dụng gọi chương trình ngoài để nén dữ liệu, chạy test hoặc chuyển đổi ảnh. Bình thường lệnh kết thúc sau vài giây; hôm khác nó chờ mạng vô hạn, khóa pipeline CI, chiếm CPU hoặc khiến người dùng nhấn **Cancel** nhưng công cụ vẫn tiếp tục chạy. Nếu ứng dụng chỉ khởi chạy process rồi đợi không giới hạn, hệ thống có thể treo về mặt nghiệp vụ. Nếu chỉ hủy tác vụ ở tầng ứng dụng mà không quản lý process con, chương trình ngoài có thể trở thành **tiến trình còn sót lại**.

Trong chương **Gọi từ ứng dụng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài học này giải thích cách đặt **thời hạn chờ (timeout/deadline)**, truyền yêu cầu **hủy (cancellation)**, kết thúc **tiến trình con**, thu dọn pipe/tài nguyên và trả trạng thái đúng. Chủ đề gắn với kiến thức runtime và shell nói chung: môi trường thực thi, argument list, stdin/stdout/stderr, pipeline, mã thoát và khác biệt giữa Bash, PowerShell, CMD trên Windows.

Sau bài học, bạn có thể:

- Phân biệt **timeout**, **deadline**, **cancellation**, **termination** và **force kill**.
- Thiết kế lifecycle `spawn → monitor → wait → cancel → terminate → reap/cleanup`.
- Hiểu vì sao hủy việc đợi **không nhất thiết** dừng process và vì sao dừng process cha **không bảo đảm** dừng toàn bộ cây process.
- Thiết lập giới hạn cho từng công cụ và **ngân sách thời gian tổng** của một workflow nhiều bước.
- Thu stdout/stderr không làm đầy pipe, không treo khi đợi EOF và không mất mã thoát.
- Viết các ví dụ có kiểm soát bằng Python, Bash, PowerShell và các công cụ Windows.
- Xử lý tiến trình không hợp tác, tín hiệu Unix, quyền Windows, subprocess grandchildren, timeout trong CI và cleanup an toàn.

> Các lệnh kết thúc process trong bài chỉ dùng **process thử do chính ví dụ tạo**, hoặc trình bày dưới dạng mô tả. Không áp dụng PID tùy ý, pattern tên process hoặc thao tác `kill`/`taskkill` trên máy dùng chung.

## 1. Vấn đề thực tế: một lời gọi có thể không bao giờ trả về

Ứng dụng thường gọi chương trình ngoài cho những nhiệm vụ như:

- Build/test: compiler, test runner hoặc package manager.
- Xử lý tệp: converter, compressor, image processor.
- Giao tiếp hạ tầng: CLI cloud, lệnh kiểm tra mạng, backup tool.
- Tự động hóa: script Bash/PowerShell/CMD được khởi chạy từ IDE, scheduler hoặc CI.

Các công cụ có thể dừng tiến triển vì **chờ stdin**, chờ child khác, deadlock pipe, I/O không phản hồi, khóa tài nguyên, lỗi mạng, vòng lặp vô hạn hoặc lỗi nội bộ. Một số công cụ thực ra vẫn chạy đúng nhưng **thời gian xử lý lớn hơn dự kiến**. Vì vậy cần hợp đồng rõ:

| Câu hỏi | Ví dụ câu trả lời trong hợp đồng |
| --- | --- |
| Đợi bao lâu? | Tối đa 15 giây cho một lệnh thử, 60 giây cho toàn tác vụ |
| Bắt đầu đếm từ đâu? | Trước lúc spawn, hoặc ngay khi spawn thành công |
| Khi hết thời gian? | Đánh dấu TIMEOUT và yêu cầu dừng |
| Cho cleanup bao lâu? | Thời gian grace riêng, ví dụ 2 giây |
| Nếu vẫn không dừng? | Force terminate process do ứng dụng sở hữu |
| Con/cháu? | Chọn isolation và group/job phù hợp |
| Dữ liệu đã phát? | Xác định có chấp nhận output một phần không |
| Lỗi và trạng thái? | Phân biệt timeout, cancel, exit code khác 0 và lỗi spawn |

Các con số ở đây **chỉ là ví dụ**. Timeout hợp lý phải dựa vào SLO, kích thước input, nền tảng và tính chất tác vụ; không có một ngưỡng phù hợp cho mọi công cụ.

## 2. Định nghĩa: timeout khác deadline

**Timeout** là thời lượng tối đa cho một hoạt động, ví dụ `timeout=10s` bắt đầu lúc gọi. **Deadline** là thời điểm cuối cùng mà một hoạt động hoặc toàn workflow được phép kéo dài tới.

Giả sử tác vụ cần ba bước:

```text
Tổng ngân sách: 30 giây
|
|-- Bước A hoàn tất sau 12 giây
|-- Bước B hoàn tất sau 9 giây
|-- Bước C chỉ còn tối đa 9 giây
|
deadline
```

Nếu mỗi bước luôn được cấp lại 30 giây, tổng thời gian có thể lên đến 90 giây. Với **deadline dùng chung**, mỗi bước chỉ được dùng `min(timeout riêng, thời gian còn lại của toàn tác vụ)`.

Cho đo thời lượng trong process, ưu tiên **đồng hồ monotonic** (chẳng hạn `time.monotonic()` trong Python), không dùng đồng hồ thời gian thực có thể bị điều chỉnh bởi NTP hoặc người dùng. Nếu deadline cần đi qua nhiều host, phải xác định giao thức đồng bộ clock/remaining time phù hợp; không truyền vô điều kiện một giá trị monotonic của máy A sang máy B.

## 3. Cancellation là yêu cầu, không phải kết quả cuối cùng

**Cancellation** thường bắt đầu bằng yêu cầu từ người dùng, tín hiệu, API hoặc bộ điều phối. Một tác vụ hợp tác có thể quan sát yêu cầu, dừng nhận công việc mới, hoàn tất phần đang xử lý an toàn và giải phóng tài nguyên.

**Termination** là tác động để process kết thúc. **Force kill** là lựa chọn mạnh hơn, có thể không cho chương trình chạy handler/cleanup tùy OS và API.

Một chuỗi hợp lý:

```mermaid
flowchart TD
    A["Spawn process"] --> B["Monitor progress / wait"]
    B -->|Kết thúc trước deadline| C["Đọc exit status và output"]
    B -->|User cancel hoặc timeout| D["Gửi yêu cầu dừng phù hợp"]
    D --> E{"Thoát trong grace period?"}
    E -->|Có| F["Reap/wait và cleanup"]
    E -->|Không| G["Force terminate process do mình sở hữu"]
    G --> F
    F --> H["Trả trạng thái CANCELLED/TIMED_OUT"]
```

Đừng đồng nhất **“đã gửi yêu cầu dừng”** với **“process thực sự đã thoát”**. Muốn biết chắc, phải quan sát trạng thái process, đợi việc kết thúc và xử lý cả tình huống các child khác còn chạy.

## 4. Bốn nguyên nhân kết thúc cần được phân biệt

| Kết quả | Ý nghĩa | Có phải luôn là lỗi ứng dụng? |
| --- | --- | --- |
| `COMPLETED` | Process kết thúc trước timeout với mã thành công theo hợp đồng | Không |
| `EXIT_NONZERO` | Process tự kết thúc và trả exit code khác thành công | Thường cần xử lý, nhưng một số CLI dùng mã khác 0 cho trạng thái nghiệp vụ |
| `TIMED_OUT` | Hoạt động vượt ngân sách cho phép | Không chứng minh công cụ bị deadlock |
| `CANCELLED` | Người dùng/hệ thống yêu cầu hủy trước khi hoàn tất | Có thể là tình huống bình thường |
| `START_FAILED` | Không tạo được process (file không có, thiếu quyền, argv lỗi...) | Có |
| `TERMINATION_FAILED` | Không thể xác nhận dừng process sau khi yêu cầu/force terminate | Cần báo động và cleanup thủ công theo quy trình |

Những tên `COMPLETED`, `TIMED_OUT`… là **trạng thái ứng dụng minh họa**, không phải exit-code chuẩn của mọi shell. Khi công cụ tự trả mã `124` hoặc `137`, cần hiểu **quy ước của wrapper cụ thể**, không suy ra toàn hệ thống dùng cùng quy tắc.

## 5. Đời sống của tiến trình con và quyền sở hữu cleanup

Trong mô hình thông dụng, ứng dụng gọi API tạo process; hệ điều hành cấp PID/handle; process con chạy độc lập và có thể tạo thêm process cháu:

```text
parent app (giữ handle child)
    |
    +-- child process (đã spawn)
          |
          +-- grandchild 1
          +-- grandchild 2
```

Ứng dụng gọi phải quản lý **process mà nó đã tạo**: theo dõi handle/PID, lấy exit status, giải phóng handle và stream. Trên Unix, parent thường phải `wait`/reap child đã kết thúc để tránh zombie. Trên Windows, process handle phải được đóng sau khi không cần dùng, tránh rò tài nguyên kernel.

**PID không phải định danh tuyệt đối tồn tại mãi.** OS có thể tái sử dụng PID sau khi process thoát. Hạn chế “lưu PID vào file rồi ngày hôm sau kill PID đó”, đặc biệt trên máy dùng chung. Dùng process handle, kiểm thời điểm tạo hoặc cơ chế group/job **thuộc quyền sở hữu của ứng dụng** khi phù hợp.

## 6. Tự nhiên kết thúc, yêu cầu hủy và force kill có tác dụng khác nhau

Khi chương trình kết thúc bình thường, nó thường có cơ hội flush output, đóng file, xóa temporary resources và trả exit code. Khi nhận **tín hiệu dừng hợp tác**, nó có thể thực hiện cleanup nếu được thiết kế để làm vậy. Khi bị **force terminate**, nhiều bước cleanup ở tầng ứng dụng không chạy.

Hậu quả khi dừng cưỡng bức có thể gồm:

- File mới ghi được một phần, JSON/CSV đang dang dở.
- Temporary files và lock files còn lại.
- Database transaction chưa hoàn tất hoặc công cụ cần recovery riêng.
- Worker cháu vẫn chạy và giữ file handle/pipe mở.
- Chương trình đã gọi API ngoài có side effect không thể rollback chỉ bằng kill.

Một timeout nên được coi là **kết quả chưa xác định về trạng thái tác vụ bên ngoài**, không mặc định là “chưa có thay đổi gì”. Với tác vụ có side effects, cần thiết kế **idempotency, transaction hoặc cơ chế đối soát** riêng.

## 7. Chờ process và chờ output là hai hoạt động khác nhau

Ứng dụng có thể **chờ process thoát** và đồng thời phải đọc **stdout/stderr**. Cả hai điều kiện đều cần được xem xét:

- Process có thể chưa thoát nhưng đang chờ ứng dụng **đọc stdout** vì pipe đầy.
- Process có thể đã thoát nhưng một **descendant** vẫn giữ đầu ghi pipe, khiến parent không nhận EOF.
- Ứng dụng chờ một dòng output, nhưng child chờ stdin hoặc đang buffer output.
- Process có thể thoát với mã khác 0 dù vẫn phát output có vẻ hợp lệ.

Vì vậy API `wait()` và API `communicate()` không có hợp đồng tương đương ở mọi runtime. `wait` thường tập trung vào trạng thái process; `communicate` có nhiệm vụ trao đổi dữ liệu qua stream và thu output theo cách hạn chế deadlock pipe.

Nếu dùng stdout/stderr dạng pipe, hãy **đọc đồng thời** khi cần, dùng API communicate/async phù hợp và đặt giới hạn bộ nhớ. Không chờ process trước khi đọc một lượng output lớn chỉ vì nghĩ mọi lệnh đều in rất ít.

## 8. Pipe buffer hữu hạn có thể gây deadlock

Tình huống:

```text
parent                         child
  |                             |
  |---- spawn stdout=PIPE -----> |
  |---- wait() ------------------>|  write(stdout) liên tục
  |        chờ child thoát       |  pipe đầy, write() bị block
  |                              |
  |<----------- hai bên đợi nhau ----------->
```

Khi stdout pipe đầy, child có thể bị chặn ở `write`; parent đang `wait` cho đến khi child thoát nên không ai đọc pipe. Tương tự với stderr.

Trong Python:

```python
# Không khuyến khích nếu child có thể ghi nhiều dữ liệu:
# p = subprocess.Popen(argv, stdout=subprocess.PIPE)
# p.wait()
# data = p.stdout.read()
```

Giải pháp với output nhỏ và hữu hạn:

```python
import subprocess

result = subprocess.run(
    ["python", "--version"],
    capture_output=True,
    text=True,
    timeout=5,
    check=False,
)
print("Return code:", result.returncode)
```

Đây là ví dụ cho một command thường có output ngắn; Python phiên bản cụ thể có thể in version ra stdout hoặc stderr. **`capture_output=True` giữ toàn bộ output trong bộ nhớ**: không phù hợp nếu child có thể phát nhiều gigabyte. Với output lớn, nên stream vào file/consumer có giới hạn, hoặc thiết kế cơ chế giới hạn bytes và báo lỗi khi vượt ngưỡng.

## 9. Đọc stdout mà bỏ stderr cũng có thể treo

Một lỗi phổ biến là đọc toàn bộ stdout nhưng bỏ quên stderr:

```python
# Không an toàn cho child ghi nhiều stderr:
# p = subprocess.Popen(argv, stdout=PIPE, stderr=PIPE)
# output = p.stdout.read()
# errors = p.stderr.read()
```

Nếu child ghi nhiều stderr trước khi hoàn tất stdout, pipe stderr đầy và child bị chặn, trong khi parent vẫn chờ EOF của stdout.

Những chiến lược có thể đúng:

1. Dùng **`communicate()`** để xử lý các pipe đồng thời khi output có giới hạn.
2. Đọc stdout và stderr **bất đồng bộ hoặc bằng thread/event loop** nếu cần streaming.
3. Redirect một stream vào file/log an toàn, stream kia cho parser, đồng thời giới hạn kích thước.
4. Gộp `stderr=STDOUT` chỉ khi **hợp đồng chấp nhận** việc log và dữ liệu cùng một stream.

Nếu stdout là JSONL, không gộp stderr vào nó một cách vô điều kiện; những dòng diagnostic sẽ khiến parser dữ liệu hỏng.

## 10. Timeout không thay thế giới hạn số byte output

Một process có thể phát hàng trăm megabyte chỉ trong một giây. Dù đặt timeout 5 giây, một `communicate()` thu tất cả output vẫn có nguy cơ **hết RAM**.

Hợp đồng an toàn hơn có thể đặt:

| Giới hạn | Ví dụ mục đích |
| --- | --- |
| Wall-clock timeout | Không chờ process quá lâu |
| CPU/time budget | Giới hạn tiêu thụ CPU khi nền tảng hỗ trợ |
| Maximum stdout bytes | Tránh output vượt bộ nhớ |
| Maximum stderr bytes | Tránh log vô hạn |
| Maximum file size | Tránh tool ghi ra đầy đĩa |
| Maximum child/descendant count | Tránh công cụ tạo quá nhiều process |
| Temporary directory quota | Giới hạn artifact của tool |

Các giới hạn này **không tự được áp đặt bởi API timeout**. Tùy OS/runtime, cần cơ chế sandbox, cgroup, Job Object, resource limits, worker isolation hoặc phần mềm điều phối tương ứng.

Trong những pipeline có dữ liệu lớn, ưu tiên **streaming parser, backpressure và giới hạn output**; đừng chọn `capture_output=True` chỉ vì ví dụ trông ngắn.

## 11. Phải phân biệt timeout khi start với timeout khi chạy

Có ít nhất ba loại chờ:

1. **Startup:** tìm executable, cấp tài nguyên, tạo process, thiết lập IO.
2. **Execution:** child xử lý input và tiến tới hoàn tất.
3. **Shutdown/cleanup:** sau yêu cầu dừng, child flush, đóng tài nguyên và trả mã.

Một số API nhận `timeout` nhưng **không thể ngắt mọi hoạt động spawn ở mức hệ điều hành**: thời gian khởi tạo process có thể không bị chặn chính xác bởi timeout execution. Một số API timeout chỉ giới hạn **đợi**, chứ không tự kill.

Với hệ thống có SLO nghiêm ngặt, nên dùng **deadline tổng từ trước spawn** và đo thực tế. Nếu timeout đã hết trước khi có PID/handle, cần đánh dấu rõ trạng thái. Nếu process đã xuất hiện và còn chạy, cleanup phải có process ownership đủ để tránh orphan.

## 12. “Timeout 5 giây” không có nghĩa sẽ trả về đúng giây thứ năm

Khi deadline đến, ứng dụng còn phải:

- Lên lịch callback/event-loop xử lý timeout.
- Gửi yêu cầu dừng/terminate.
- Đợi grace period hoặc force kill.
- Đọc những byte còn trong pipe.
- `wait` process, đóng handle và xóa dữ liệu tạm.

Tổng wall-clock có thể **vượt 5 giây**. Do đó nên định nghĩa riêng:

```text
execution_budget = 5s
graceful_shutdown_budget = 2s
cleanup_budget = bounded by environment policy
overall_deadline = explicit, including spawn/cleanup if required
```

Không hứa một deadline tuyệt đối cứng trong ngôn ngữ có scheduler không real-time, trừ khi môi trường có cơ chế cưỡng chế cụ thể. Nếu đáp ứng thời gian tối đa là điều kiện bắt buộc, dùng **supervisor ngoài process** hoặc resource policy phù hợp.

## 13. Python `subprocess.run(timeout=...)`: đường ngắn nhất cho một process

Python có API cấp cao `subprocess.run`:

```python
import subprocess
import sys

argv = [
    sys.executable, "-c",
    "import time; time.sleep(20)",
]

try:
    result = subprocess.run(
        argv,
        timeout=3,
        check=False,
        capture_output=True,
        text=True,
    )
except subprocess.TimeoutExpired:
    print("TIMED_OUT: child exceeded 3 seconds")
else:
    print("Exit status:", result.returncode)
```

Ví dụ tạo **một child Python của chính interpreter hiện tại** chỉ ngủ trong thời gian xác định, không sửa file hay tiến trình khác. Khi vượt `timeout`, `run` gọi cơ chế hủy/kết thúc **direct child** và đợi việc kết thúc trước khi nâng `TimeoutExpired` (theo hợp đồng Python tiêu chuẩn).

Những giới hạn quan trọng:

- `timeout` của `run` **không bảo đảm toàn bộ cây process cháu đã dừng**.
- Việc tạo process ban đầu có thể không bị chặn tức thời bởi `timeout` trên mọi nền tảng.
- `capture_output=True` gom stdout/stderr vào RAM, chỉ phù hợp với output được giới hạn.
- `check=False` chỉ tác động cách xử lý **exit code khác 0**, không làm `TimeoutExpired` biến thành kết quả thành công.
- `TimeoutExpired` không phải một integer exit code do chương trình con tự phát.

Nếu dùng `check=True`, Python cũng có thể nâng `CalledProcessError` khi child thoát khác 0. Hãy xử lý **timeout** và **lỗi do child tự báo** ở những nhánh riêng.

## 14. Python: phân biệt `TimeoutExpired`, `CalledProcessError` và `OSError`

Ví dụ:

```python
import subprocess
import sys

argv = [sys.executable, "-c", "import sys; sys.exit(3)"]

try:
    completed = subprocess.run(
        argv,
        check=True,
        timeout=5,
        capture_output=True,
        text=True,
    )
except subprocess.TimeoutExpired as exc:
    print("TIMEOUT:", exc.timeout)
except subprocess.CalledProcessError as exc:
    print("CHILD_EXIT_NONZERO:", exc.returncode)
except OSError as exc:
    print("SPAWN_OR_IO_ERROR:", type(exc).__name__)
else:
    print("COMPLETED:", completed.returncode)
```

Đây là ví dụ cố ý tạo direct child thoát mã `3`, không cần quyền quản trị. Khi child thật bị timeout, nên giữ thông tin **argv đã được làm sạch secrets**, timeout dự kiến và ID của job; không log nguyên credentials/arguments nhạy cảm.

Không phân loại mọi lỗi thành `"timed out"`. Ví dụ file executable không tồn tại có thể gây `FileNotFoundError` (một loại `OSError`), khác với child đã chạy nhưng hết thời gian.

## 15. `Popen.communicate(timeout)` không tự kill child

API cấp thấp `Popen` cho phép kiểm soát process lâu sống:

```python
import subprocess
import sys

child = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(20)"],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

try:
    out, err = child.communicate(timeout=3)
except subprocess.TimeoutExpired:
    # Chỉ hủy direct child do chính đoạn code này tạo.
    child.kill()
    out, err = child.communicate()
    status = "TIMED_OUT"
else:
    status = "COMPLETED" if child.returncode == 0 else "EXIT_NONZERO"

print(status, child.returncode, len(out), len(err))
```

Khác `subprocess.run`, khi `Popen.communicate(timeout=...)` nâng `TimeoutExpired`, **process vẫn có thể đang chạy**. Người gọi phải quyết định `terminate`/`kill`, rồi `communicate`/`wait` để thu dọn.

**Cảnh báo về descendants:** nếu process cháu còn giữ đầu ghi stdout/stderr pipe, `communicate()` sau khi giết direct child **có thể vẫn chờ EOF lâu**. Với công cụ tạo nhiều process, phải thiết kế **process group/job isolation** và cleanup toàn nhóm thay vì áp dụng mẫu đơn tiến trình này một cách máy móc.

Đừng gọi `communicate(input=...)` nhiều lần với các input khác nhau sau timeout khi chưa hiểu hợp đồng API: dữ liệu đã gửi một phần có thể không an toàn để gửi lại. Giao thức stdin của child phải có chính sách retry/close riêng.

## 16. `terminate()` và `kill()` trong Python khác nhau theo OS

Trong Python `subprocess.Popen`:

| API | POSIX thường gặp | Windows thường gặp |
| --- | --- | --- |
| `p.terminate()` | Gửi `SIGTERM` cho direct child | Dùng cơ chế `TerminateProcess` cho direct child |
| `p.kill()` | Gửi `SIGKILL` cho direct child | Tương tự `terminate()`, không phải một SIGKILL của Unix |
| `p.wait(timeout=...)` | Đợi direct child thoát; nâng `TimeoutExpired` nếu hết thời gian | Đợi direct child; không tự terminate chỉ vì hết timeout |
| `p.communicate(timeout=...)` | Trao đổi stdin/stdout/stderr; timeout không tự kill | Ngữ nghĩa cấp cao tương tự, không tự kill |

Đừng viết code dựa trên giả định `terminate()` luôn là yêu cầu **graceful** trên mọi OS. Trên Windows, API này thường dùng kết thúc cưỡng bức; nếu muốn graceful cần **giao thức hợp tác của ứng dụng hoặc cơ chế console/window/service phù hợp**.

Nếu muốn ưu tiên graceful trên POSIX, dùng `SIGTERM` rồi đợi grace period và nâng lên `SIGKILL` **chỉ cho nhóm process do mình sở hữu** nếu chưa dừng. Trên Windows cần thiết kế tương ứng bằng control event/IPC/Job Object và xử lý giới hạn riêng.

## 17. Hủy chờ không đồng nghĩa hủy thực thi

Một số API asynchronous chỉ hủy **Future/Task đại diện cho việc đợi**, không tự hủy process OS.

Ví dụ giả lập:

```text
task = wait_for_process(child)
cancel(task)
    -> task chờ bị hủy
    -> child có thể vẫn chạy
    -> stdout/stderr vẫn cần người đọc
    -> handle và process lifecycle vẫn cần cleanup
```

Trong Python `asyncio`, `asyncio.wait_for(coro, timeout)` có thể hủy coroutine theo cơ chế `asyncio`, nhưng **không nên suy ra process con bị kill** nếu không có code quản lý `asyncio.subprocess.Process` cụ thể.

Trong JavaScript, `AbortController` và `AbortSignal` cũng chỉ có tác dụng khi API gọi thực sự **hỗ trợ signal/cancellation** và định nghĩa phải làm gì với child.

Hãy tách rõ hai tài nguyên: **công việc đại diện bởi callback/task** và **OS process**. Mỗi tài nguyên cần chủ sở hữu và quy trình cleanup riêng.

## 18. POSIX: `SIGTERM`, `SIGINT` và `SIGKILL`

Trên Linux/Unix với cơ chế tín hiệu POSIX:

| Tín hiệu | Mục đích thường gặp | Child có thể xử lý/bỏ qua? |
| --- | --- | --- |
| `SIGINT` | Ngắt từ terminal, ví dụ Ctrl+C | Có thể bắt/điều chỉnh theo quy định |
| `SIGTERM` | Yêu cầu process kết thúc | Có thể bắt, xử lý hoặc bỏ qua |
| `SIGKILL` | Bắt buộc kernel kết thúc process | **Không thể bắt hoặc bỏ qua** trong process |
| `SIGCHLD` | Thông báo trạng thái của child cho parent | Parent có thể xử lý/`wait` theo API |

**`SIGTERM` không bảo đảm graceful:** chương trình có thể không cài handler, có thể cần lâu để cleanup, hoặc bị chặn ở trạng thái không phản hồi. **`SIGKILL` cũng không nhất thiết dừng tức thời** với mọi loại trạng thái kernel/I/O; và nó không chạy cleanup của ứng dụng.

Trong hệ POSIX, mã exit thường cho biết process bị tín hiệu. Python `Popen.returncode` âm `-N` có thể biểu diễn tín hiệu `N` làm child kết thúc; trong shell, mã trạng thái khi process chết do signal thường có dạng liên quan `128+N`, nhưng cách biểu diễn không phải hợp đồng hợp nhất của mọi wrapper.

Để biết **nguyên nhân nghiệp vụ**, cần lưu **ai gửi cancel/timeout, thời điểm deadline và điều gì đã được quan sát**, không chỉ dựa vào số exit code.

## 19. Process group: vì sao kill direct child có thể không đủ

Ví dụ một launcher:

```text
Python parent
   |
   +-- shell script (child PID 1001)
          |
          +-- compiler (PID 1002)
          +-- test-runner (PID 1003)
```

Nếu chỉ kết thúc `shell script`, compiler hoặc test runner **có thể còn chạy**, nhất là nếu launcher không chuyển tiếp tín hiệu hoặc đã tách process.

Trên POSIX, có thể cô lập child bằng **process group/session riêng** khi spawn. Sau đó gửi tín hiệu tới **group của những process được kiểm soát** thay vì chỉ PID của shell wrapper.

Hình dung:

```mermaid
flowchart TD
    A["Parent app"] --> B["Spawn child trong session/process group riêng"]
    B --> C["Tool launcher"]
    C --> D["Worker 1 trong group"]
    C --> E["Worker 2 trong group"]
    A --> F{"Timeout/cancel?"}
    F -->|Có| G["SIGTERM đến group"]
    G --> H["Grace period"]
    H -->|Còn chạy| I["SIGKILL đến group"]
```

Nhưng process có thể **tự tách session/group**, chạy qua service manager hoặc daemonize; group kill không bao trùm mọi descendant trong mọi trường hợp. Nếu cần cam kết quản lý toàn bộ cây, dùng sandbox/cgroup/service supervisor hoặc cơ chế hệ điều hành bảo đảm sở hữu nhóm phù hợp.

**Tuyệt đối không gửi signal đến group/PID không chắc thuộc job của mình.** Các ví dụ này chỉ áp dụng khi parent trực tiếp tạo và quản lý child/group riêng.

## 20. Python POSIX: ưu tiên `SIGTERM` rồi mới `SIGKILL` cho group riêng

Mẫu dưới đây **chỉ chạy trên POSIX**, dùng một Python child ngủ 20 giây:

```python
import os
import signal
import subprocess
import sys

if os.name != "posix":
    raise RuntimeError("Ví dụ cần POSIX process groups")

proc = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(20)"],
    start_new_session=True,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)

try:
    out, err = proc.communicate(timeout=3)
    status = "COMPLETED" if proc.returncode == 0 else "EXIT_NONZERO"
except subprocess.TimeoutExpired:
    status = "TIMED_OUT"
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass

    try:
        out, err = proc.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, err = proc.communicate()

print(status, proc.returncode)
```

**Điều kiện an toàn:** `start_new_session=True` yêu cầu child bắt đầu **session mới**; thông thường group ID ban đầu bằng PID của child, vì vậy `killpg(proc.pid, ...)` hướng tới **group vừa tạo**. Không copy `killpg(pid)` cho một PID lấy từ người dùng.

Đoạn code thử chỉ dùng `time.sleep`, không có side effects. Với tool thật, thêm xử lý lỗi spawn/permission, giới hạn output, thời gian tối đa của cleanup và quy tắc kiểm descendants. Nếu một grandchild cố ý tách group rồi giữ pipe, lần `communicate()` cuối vẫn có thể bị chờ; **process group không phải lời hứa dừng mọi tiến trình của một ứng dụng**.

## 21. Bash: `timeout` GNU coreutils cho một lệnh

Trên hệ có `timeout` từ GNU coreutils:

```bash
timeout --signal=TERM --kill-after=2s 5s sleep 20
rc=$?
printf 'Wrapper exit status: %s\n' "$rc" >&2
```

Ở đây `sleep 20` chỉ là process thử không sửa tài nguyên. Wrapper yêu cầu dừng sau khoảng 5 giây, và có thể nâng lên `SIGKILL` sau grace period 2 giây nếu command chưa kết thúc.

Theo hành vi GNU `timeout` thông thường, khi hết thời gian mà không bật `--preserve-status`, wrapper thường trả **`124`**; có những mã khác cho lỗi wrapper, không chạy được command hoặc khi có signal. Đừng dựa vào một bảng exit code “chuẩn POSIX” cho `timeout`: **tiện ích này không được chuẩn POSIX `sh` bắt buộc có**, và BusyBox/macOS hoặc bản dựng khác có thể không hỗ trợ đủ cờ.

Trong CI, kiểm tra tool thật:

```bash
command -v timeout
timeout --help
```

Nếu không có, chọn supervisor/API của runtime hoặc cài tool được quản lý; không âm thầm bỏ timeout rồi để process chạy vô hạn.

## 22. Bash: `wait`, `$!` và `kill` chỉ áp dụng cho child bạn sở hữu

Trong Bash, `$!` sau một lệnh chạy nền thường là PID/job liên quan lời gọi nền gần nhất:

```bash
sleep 2 &
child_pid=$!

wait "$child_pid"
rc=$?
printf 'Child exit: %s\n' "$rc"
```

`wait` không có timeout chuẩn chỉ vì nhận PID. Đoạn trên chỉ minh họa cách **đợi process con do chính shell tạo** và đọc exit code; nó không cần kill.

Khi nhận Ctrl+C, việc signal được gửi đến foreground process group hay chỉ process nào **phụ thuộc shell, terminal, job control và cách launcher tạo process**. Không suy ra `kill "$child_pid"` sẽ luôn kết thúc descendants.

Tránh mẫu "`ps | grep | awk | xargs kill`" để dừng job theo **tên chung**: dễ chọn nhầm process của người khác. Dùng process handle/PID do launcher đang giữ và cơ chế group/job theo quyền sở hữu.

## 23. Graceful shutdown cần giao thức hợp tác

Với công cụ **do bạn thiết kế**, bạn có thể hỗ trợ:

- Tín hiệu `SIGTERM` trên POSIX; handler đánh dấu `stop_requested`.
- Đóng stdin để báo **EOF** khi giao thức cho phép.
- Gửi thông điệp `{"command":"shutdown"}` qua pipe/socket riêng.
- Hủy request đang xử lý ở tầng application bằng cancellation token.
- Đối với server, dừng nhận request mới, đợi request đang chạy đến giới hạn, flush log rồi thoát.

Một ví dụ hợp đồng:

```text
Parent sends cancellation request
Child acknowledges within 500 ms (if responsive)
Child stops accepting new work
Child flushes and exits within grace budget
Parent force terminates if child does not exit
```

Các mốc thời gian chỉ là **ví dụ thiết kế**. Nếu child không có handler, việc gửi `SIGTERM` trên POSIX có thể kết thúc nó ngay theo hành vi mặc định; trên Windows, `TerminateProcess` không mang ngữ nghĩa “hãy cleanup gracefully”.

Với thao tác có tác dụng phụ bên ngoài, đừng tự retry sau timeout mà không kiểm **idempotency** và trạng thái của công việc trước đó.

## 24. Windows: không dùng mô hình tín hiệu Unix một cách máy móc

Windows có những cơ chế riêng:

- **Process handle:** đối tượng OS dùng để chờ process và thực hiện thao tác được quyền cho phép.
- **TerminateProcess:** yêu cầu hệ điều hành kết thúc một process; thông thường không cho cleanup handler của chương trình chạy như một lời gọi shutdown hợp tác.
- **Console control events** như `CTRL_C_EVENT`, `CTRL_BREAK_EVENT`: áp dụng trong những điều kiện về console/process group cụ thể, không giống `SIGTERM` POSIX.
- **Job Objects:** có thể dùng để quản lý một nhóm process và áp các giới hạn; tùy cấu hình có thể kết thúc những process nằm trong job khi handle cuối cùng đóng.
- **Service Control Manager:** cơ chế yêu cầu stop cho Windows Service, không nên thay bằng giết PID nếu cần shutdown hợp tác.

Trên Windows, **`SIGTERM` của Python không phải tín hiệu POSIX thật**; `Popen.terminate()`/`kill()` thường sử dụng kết thúc process trực tiếp. Vì vậy cách "send TERM → chờ handler → send KILL" của POSIX **không có bảo đảm tương đương** khi chuyển sang Windows.

Đối với công cụ do bạn xây dựng, có thể tạo **IPC cancellation protocol** hoặc sử dụng API dừng riêng (service, console application có handler phù hợp). Khi không có giao thức hợp tác, kết thúc cưỡng bức phải đi kèm kế hoạch recovery.

## 25. PowerShell: `Start-Process` và `WaitForExit(milliseconds)`

Ví dụ kiểm tra timeout an toàn tạo **PowerShell child chỉ ngủ**:

```powershell
$exe = (Get-Process -Id $PID).Path
$child = Start-Process -FilePath $exe `
    -ArgumentList '-NoProfile -Command "Start-Sleep -Seconds 20"' `
    -PassThru -ErrorAction Stop

try {
    if ($child.WaitForExit(3000)) {
        Write-Output ("COMPLETED: exit={0}" -f $child.ExitCode)
    }
    else {
        Write-Warning 'TIMED_OUT after 3 seconds'
        try {
            if (-not $child.HasExited) {
                $child.Kill()
            }
        }
        catch [System.InvalidOperationException] {
            # Child đã thoát giữa lúc kiểm tra và lúc Kill.
        }

        if (-not $child.WaitForExit(2000)) {
            throw 'Không xác nhận được child đã kết thúc'
        }
    }
}
finally {
    $child.Dispose()
}
```

`WaitForExit(3000)` nhận **mili giây** và trả Boolean: `True` nếu direct child đã kết thúc trước khi timeout, `False` nếu thời gian chờ hết. **Nó không tự kill child**. Nhánh else mới chủ động dừng process do đoạn code tạo.

Những giới hạn:

- Đây là **demo direct child**, không phải lời giải hoàn chỉnh cho child tạo descendants.
- `Kill()` trên Windows thường là cưỡng bức. Cần giao thức riêng nếu muốn graceful shutdown.
- Nếu child đã thoát trong lúc kiểm tra, `Kill()` có thể báo lỗi race; chương trình thật còn cần xử lý quyền và lỗi OS khác.
- Không có guarantee tuyệt đối cleanup trong 2 giây; nhánh thất bại phải báo lỗi và xử lý lifecycle.
- `ExitCode` chỉ nên đọc khi process đã được xác nhận kết thúc.

`Start-Process -PassThru` cung cấp đối tượng Process để theo dõi. Khi không cần nữa, **dispose handle**; nếu ứng dụng cần kết quả stdout/stderr nhiều dữ liệu, phải bổ sung cơ chế đọc stream an toàn.

## 26. `Wait-Process -Timeout` không tự trở thành policy kill

PowerShell có `Wait-Process`, với tham số `-Timeout` trong các phiên bản hỗ trợ. Nhưng **hết timeout khi chờ không có nghĩa OS đã kết thúc target process**.

Ví dụ:

```powershell
# Chỉ là mẫu minh họa; dùng PID của child do bạn vừa tạo.
# Wait-Process -Id $child.Id -Timeout 3
```

Nếu cần chính sách "sau 3 giây thì dừng child", ứng dụng phải **thực hiện bước dừng riêng**, xử lý tình huống child đã thoát trong khi kiểm tra, rồi xác nhận trạng thái kết thúc.

`Stop-Process` cũng là tác vụ có thể ảnh hưởng người dùng khác nếu chọn sai target; **không dùng `Get-Process -Name powershell | Stop-Process`** để demo vì có thể dừng các phiên PowerShell không liên quan.

Một điểm cần chú ý: `Start-Process -Wait` có cách đợi theo hợp đồng của phiên bản PowerShell và có thể tính cả descendants ở một số môi trường, nhưng **nó không phải một tham số timeout và không thay thế chính sách cancellation**. Khi cần kiểm soát chính xác, đọc tài liệu của đúng runtime/API và kiểm thử.

## 27. CMD: `timeout /t` chỉ là ngủ, không phải deadline của child

Trên Windows CMD:

```bat
timeout /t 5 /nobreak >nul
```

lệnh này **đợi khoảng 5 giây** rồi quay về, không tự giám sát hay hủy một process con đang chạy.

So sánh hai tiện ích cùng tên:

| Công cụ | Mục đích |
| --- | --- |
| Windows `timeout /t 5` | Tạm dừng CMD trong một khoảng thời gian; không kill child |
| GNU coreutils `timeout 5s command` | Wrapper chạy command với thời hạn chờ và chính sách tín hiệu |

Không chép `timeout --kill-after=...` của GNU vào `cmd.exe` rồi tin Windows hiểu được. Trong PowerShell trên Windows, tên `timeout` còn có thể trỏ tới executable khác theo `PATH` và cấu hình máy; cần kiểm `Get-Command timeout` và dùng đường dẫn tool khi độ tin cậy quan trọng.

CMD thuần không có một builtin duy nhất đầy đủ thay thế supervisor timeout/process-tree. Nếu cần tính năng đó, dùng API của ngôn ngữ gọi hoặc một công cụ supervisor được quản lý rõ.

## 28. Windows `taskkill`: chỉ dừng cây do job thử sở hữu

Windows cung cấp tiện ích `taskkill`:

```bat
rem Chỉ mô tả cú pháp; KHÔNG thay <YOUR_CHILD_PID> bằng PID tùy ý.
rem taskkill /PID <YOUR_CHILD_PID> /T /F
```

- `/PID` chọn PID.
- `/T` yêu cầu dừng tiến trình mục tiêu và các process con được xác định theo cơ chế tool.
- `/F` là force terminate.

`taskkill /T /F` **không phải giải pháp được chứng minh sẽ dừng mọi descendant trong mọi tình huống**: tiến trình có thể đã thoát, PID bị tái sử dụng, một descendant có thể không còn quan hệ như tool trông đợi hoặc process thuộc nhóm tài khoản/quyền khác.

Đặc biệt, **không dùng `/IM python.exe`, `/IM node.exe` hay tên công cụ chung** trong bài tập: có thể dừng app/worker của người khác. Một supervisor tốt lưu **handle và ID của process do chính nó tạo**, dùng chính sách OS khi cần, và xác nhận tiến trình đã kết thúc.

## 29. Windows Job Object và ý nghĩa quản lý cây process

Ứng dụng Windows cần quản lý nhiều child có thể sử dụng **Job Objects** để gom process và áp hạn chế. Một cấu hình thường được nhắc đến là `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, cho phép OS kết thúc những process gắn với job khi **handle cuối cùng của job bị đóng** theo điều kiện áp dụng.

Điều này hữu ích để quản lý **process tree** của một công cụ:

```text
Supervisor giữ job handle
      |
      +-- child A thuộc job
      |     +-- grandchild thuộc job
      +-- child B thuộc job

Supervisor kết thúc / job handle cuối đóng
      -> chính sách job có thể kết thúc members
```

Tuy nhiên Job Objects có **chi tiết nền tảng và quyền**: assignment thời điểm nào, process vốn nằm trong job khác, nested jobs, khả năng breakaway, child không thuộc job, thứ tự cleanup và quyền OS. **Không mặc định một lệnh PowerShell `Kill()` tự tạo Job Object**.

Khi cần ràng buộc descendants trên Windows, hãy dùng thư viện/supervisor có hỗ trợ Windows Job Object đúng cách và **kiểm thử tình huống child tự spawn hoặc thoát sớm**. Phần này không yêu cầu viết code P/Invoke và không khuyên chỉnh quyền hệ thống.

## 30. Console Ctrl+C trên Windows không tương đương force kill

Khi người dùng nhấn Ctrl+C ở console, Windows có cơ chế **console control event**. Ứng dụng console có thể xử lý event theo điều kiện phù hợp và chọn dừng hợp tác.

Python trên Windows cho phép dùng các hằng như `signal.CTRL_BREAK_EVENT` với process tạo theo các cờ/điều kiện console process group thích hợp, chẳng hạn `CREATE_NEW_PROCESS_GROUP`, nhưng việc này **không bảo đảm thành công trong mọi terminal, process hoặc môi trường CI**.

Không suy diễn:

```text
Ctrl+C == SIGTERM trên Unix == Popen.terminate() trên Windows
```

Ba cơ chế này khác nhau. Nếu một CLI cần graceful cancellation đa nền tảng, hãy thiết kế **giao thức riêng, handler phù hợp từng OS và thử trên đúng terminal/runner**. Với GUI app hay Windows Service, không giả định console event là kênh shutdown phù hợp.

## 31. Node.js `execFile` và các lựa chọn timeout

Trong Node.js, `child_process.execFile` có thể chạy executable trực tiếp, không cần shell mặc định ở môi trường hỗ trợ. Ví dụ chỉ chạy **Node child ngủ**:

```javascript
const { execFile } = require("node:child_process");

execFile(
  process.execPath,
  ["-e", "setTimeout(() => {}, 20000)"],
  {
    timeout: 3000,
    killSignal: "SIGTERM",
    maxBuffer: 1024 * 1024,
  },
  (error, stdout, stderr) => {
    if (error) {
      console.error("Child failed or timed out:", {
        code: error.code,
        signal: error.signal,
        killed: error.killed,
      });
      return;
    }
    console.log("COMPLETED, stdout bytes:", Buffer.byteLength(stdout));
  },
);
```

`timeout` ở đây tính bằng **milli giây** và `maxBuffer` giới hạn dữ liệu được thu vào bộ đệm của `execFile`. Khi timeout, runtime có thể gửi `killSignal` đến **direct child**; cơ chế thực tế và thời điểm callback khác nhau theo OS. **Không suy ra rằng toàn bộ cây process hoặc side effects đã được thu dọn**.

Tham số `killSignal: "SIGTERM"` trên Windows **không tạo ra tín hiệu POSIX có handler SIGTERM giống Linux**. Khi cần chương trình Windows shutdown hợp tác, thiết kế giao thức hoặc dùng control event phù hợp.

`execFile` thích hợp cho output tương đối nhỏ có giới hạn. Khi cần xử lý data stream lớn, `spawn` với đọc stdout/stderr và chính sách backpressure phù hợp thường là lựa chọn tốt hơn.

## 32. Node.js `spawn`: quản lý stream và sự kiện kết thúc

Một mẫu Node.js ngắn:

```javascript
const { spawn } = require("node:child_process");

const child = spawn(
  process.execPath,
  ["-e", "console.log('done')"],
  { stdio: ["ignore", "pipe", "pipe"] },
);

child.stdout.setEncoding("utf8");
child.stderr.setEncoding("utf8");

child.stdout.on("data", (chunk) => {
  process.stdout.write(chunk);
});

child.stderr.on("data", (chunk) => {
  process.stderr.write(chunk);
});

child.on("error", (error) => {
  console.error("SPAWN/PROCESS ERROR:", error.message);
});

child.on("close", (code, signal) => {
  console.error("CLOSED:", { code, signal });
});
```

`close` báo child đã đóng và các stdio streams được đóng theo hợp đồng Node; `exit` liên quan sự kiện process thoát và có thể xảy ra trước khi stream đóng. Không dùng duy nhất `exit` để kết luận mọi byte output đã được tiêu thụ.

Đây chỉ là **mẫu stream không giới hạn bytes**. Với dữ liệu thật, không ghi một luồng lớn vào stdout mà không xét backpressure, không bỏ stderr, và không gửi JSONL qua cùng kênh với log nếu contract không cho phép.

## 33. Node.js `AbortController`: cancel phải được API hỗ trợ

Ở những phiên bản Node.js có hỗ trợ truyền `AbortSignal` cho `spawn`, có thể viết:

```javascript
const { spawn } = require("node:child_process");

const controller = new AbortController();
const child = spawn(
  process.execPath,
  ["-e", "setTimeout(() => {}, 20000)"],
  {
    signal: controller.signal,
    stdio: ["ignore", "pipe", "pipe"],
  },
);

child.stdout.resume();
child.stderr.resume();

const timer = setTimeout(() => controller.abort(), 3000);
child.on("error", (err) => {
  console.error("Child error/cancellation:", err.name);
});
child.on("close", (code, signal) => {
  clearTimeout(timer);
  console.error("CLOSED:", { code, signal });
});
```

Với Node.js hỗ trợ API này, abort có thể dẫn đến yêu cầu dừng **direct child** và sự kiện lỗi liên quan `AbortError`. Nhưng **AbortSignal không phải cơ chế process-tree kill đa nền tảng**. Nó cũng không tự khôi phục file, database hay request đã gửi.

Khi tích hợp vào server/CI, phải ghép signal của request/app với **deadline thực**, tránh hủy cả một process đang được chia sẻ bởi nhiều request không liên quan.

## 34. `shell=True` hoặc gọi qua shell làm tăng số process và rủi ro

So sánh trong Python:

```python
import subprocess

# Lời gọi trực tiếp argv:
subprocess.run(["python", "--version"], check=False)

# Không khuyến khích khi command chứa input không tin cậy:
# subprocess.run("python --version", shell=True)
```

Khi dùng `shell=True`, ứng dụng thường tạo **shell trung gian**, và shell mới tạo command thực. Timeout có thể dừng **shell wrapper** nhưng không bảo đảm dừng executable đang chạy bên dưới.

Đồng thời, việc ghép đầu vào người dùng thành command string có nguy cơ **shell injection**. Một chuỗi tên file chứa `;`, `&`, `|`, quote hoặc dấu `$` có thể bị diễn giải thành cú pháp shell thay vì đối số nguyên vẹn.

Khi có thể, dùng:

- **Executable path** đã xác minh.
- **Argument list/argv riêng biệt**.
- **CWD** và environment được truyền qua API thay vì nối chuỗi `cd ... && export ...`.
- **Process group/job** nếu tool có descendants cần quản lý.

Không có bảo đảm `shell=False` sẽ tự xử lý mọi rủi ro: command vẫn có thể nhận argument nguy hiểm theo **cú pháp riêng của tool**, hoặc load file/config chưa tin cậy.

## 35. stdin cũng có thể khiến child chờ mãi

Một child chờ đọc stdin có thể không bao giờ kết thúc nếu parent **giữ pipe đầu vào mở** nhưng không gửi dữ liệu hoặc EOF.

Ví dụ:

```python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "import sys; print(len(sys.stdin.read()))"],
    input="",
    text=True,
    capture_output=True,
    timeout=5,
)
print(result.stdout.strip())
```

`subprocess.run(input="")` thiết lập việc truyền stdin và **đóng đầu gửi** theo API, để child thấy EOF và kết thúc. Nếu dùng `Popen` với `stdin=PIPE`, bạn cần **gửi xong rồi đóng stdin** hoặc dùng `communicate(input=...)` đúng cách.

Khi giao thức là REPL hoặc dịch vụ lâu sống, stdin không nhất thiết cần đóng mỗi request; thay vào đó phải định nghĩa **message framing, cancellation và shutdown protocol**. Không được dùng timeout để chữa một giao thức thiếu ký hiệu kết thúc thông điệp.

## 36. EOF của stdout có thể đến muộn hơn lúc direct child thoát

Một parent đọc stdout cho đến EOF:

```text
parent reads stdout pipe
    |
    +-- child A writes and exits
          |
          +-- grandchild B inherits stdout write handle
                -> B còn sống, pipe vẫn chưa có EOF
```

Với hệ điều hành quản lý pipe theo **số đầu ghi còn mở**, parent có thể phải chờ cho tới khi B đóng handle/descriptor, dù A đã thoát. Đây là nguyên nhân một lời gọi `communicate()` có thể **bị chặn sau khi direct child đã chết**.

Hướng giải quyết tùy công cụ:

- Giới hạn việc handle inheritance khi tạo child/grandchild.
- Không để daemon con kế thừa stdout/stderr của CLI ngắn hạn nếu không cần.
- Quản lý session/process group hoặc Windows Job Object đúng cách.
- Dùng timeout riêng cho **drain streams** và cleanup, không chỉ timeout cho process chính.
- Khi phát hiện vẫn còn process giữ pipe, báo trạng thái cleanup chưa hoàn tất thay vì trả thành công.

**Không đóng ngay đầu đọc để “cho process chạy nốt” mà không hiểu hậu quả**: child có thể nhận broken pipe, mất log hoặc tác vụ cuối cùng thất bại.

## 37. Case study: CI test treo vì stdout/stderr bị đầy

**Bối cảnh:** ứng dụng CI tạo test-runner, redirect cả stdout và stderr vào pipe nhưng gọi `wait` trước khi đọc log. Test-runner ghi hàng nghìn dòng stderr và đứng yên.

**Nguyên nhân khả dĩ:** child bị chặn do pipe đầy, còn CI đang đợi child kết thúc. Timeout tăng lên 30 phút **không sửa deadlock**, chỉ kéo dài thời gian đợi.

**Thiết kế sửa:**

1. Dùng API communicate hoặc đọc **đồng thời** stdout/stderr.
2. Giới hạn dung lượng log và không giữ output quá lớn trong RAM.
3. Đặt timeout tổng của test job, rồi dừng các process đúng phạm vi sở hữu.
4. Sau khi child thoát, thu exit code và những byte log còn hợp lệ.
5. Phân biệt **test failed**, **test timed out**, **log exceeded limit** và **infrastructure error**.

Đừng chỉ redirect `stderr=STDOUT` nếu stdout là stream máy đọc (JSONL, JUnit XML hoặc protocol khác), vì log lẫn vào có thể làm hỏng dữ liệu.

## 38. Case study: bấm Cancel nhưng compiler vẫn còn chạy

**Bối cảnh:** GUI app gọi `sh -c "build-tool ..."`. Người dùng bấm Cancel; app hủy Future đại diện cho lời gọi, nhưng compiler vẫn chiếm CPU.

**Nguyên nhân:** Future cancellation **không mặc nhiên kết thúc OS process**. Nếu chỉ kill shell trung gian, compiler có thể tồn tại như descendant.

**Hướng sửa:**

1. Tránh shell trung gian khi có API truyền argv trực tiếp.
2. Tạo **process group/session riêng** trên POSIX, hoặc process ownership/Job Object trên Windows khi cần.
3. Khi Cancel, gửi yêu cầu shutdown hợp tác nếu công cụ có hỗ trợ.
4. Nếu không đáp ứng trong grace budget, force terminate **nhóm được phép quản lý**.
5. Đợi kết thúc, drain/close pipes và trả `CANCELLED`, không `COMPLETED`.

Không dùng thao tác kill tất cả process có tên `compiler`: có thể dừng job của người khác hoặc các build song song không liên quan.

## 39. Case study: timeout của ứng dụng và timeout mạng là hai lớp riêng

**Bối cảnh:** một Python app gọi CLI tải dữ liệu. App đặt `subprocess.run(timeout=10)`, còn CLI có retry mạng trong 60 giây.

Một chính sách hợp lý là **phân bổ thời gian**:

```text
Overall deadline: 30s
  CLI connect timeout: 3s
  CLI read timeout: 8s
  Max retries: 2, có backoff có giới hạn
  Parent process timeout: remaining budget
  Termination grace: dự trù riêng
```

Nếu parent timeout xảy ra giữa một request đã gửi lên server, việc kill CLI **không đảm bảo request phía server bị hủy**. Tác vụ ngoài có thể vẫn tiếp tục hoặc đã hoàn tất.

Vì thế cần:

- Idempotency key hoặc request ID nếu API hỗ trợ.
- Truy vấn trạng thái kết quả sau timeout.
- Giới hạn retry và **không tự gửi lại một thao tác không idempotent**.
- Ghi trạng thái `UNKNOWN_AFTER_TIMEOUT` khi không thể xác nhận kết quả ngoài.

**Timeout process chỉ giới hạn thời gian quan sát ở client**, không tương đương giao dịch phân tán có rollback.

## 40. Case study: Windows CMD `timeout /t` không dừng tác vụ

**Bối cảnh:** script viết:

```bat
@echo off
rem Lệnh sau CHỈ đợi 5 giây, không kiểm soát process con:
timeout /t 5 /nobreak >nul
echo After delay
```

Người viết nhầm đây là deadline cho compiler được khởi chạy ở nơi khác. Nếu compiler đã chạy nền, `timeout /t` chỉ làm CMD chờ, không báo OS phải kết thúc compiler.

**Sửa:** chuyển trách nhiệm sang ứng dụng hoặc supervisor sở hữu process handle/job, ví dụ PowerShell/.NET Process API, một runtime có subprocess API hoặc scheduler có job-level timeout. Hợp đồng phải phân biệt **delay** với **cancel/terminate**.

Nếu dùng `taskkill /T /F` như giải pháp có kiểm soát, chỉ được nhắm tới PID **do chính tác vụ tạo** và có kế hoạch ngăn PID reuse/nhầm job. Trong sản phẩm chuyên nghiệp, ưu tiên cơ chế OS job/process management được kiểm chứng.

## 41. Case study: child đã thoát nhưng parent vẫn đợi EOF

**Bối cảnh:** shell wrapper tạo một worker nền, worker **kế thừa stdout pipe** rồi shell thoát. Parent chỉ đợi hết stdout để hoàn tất, nhưng EOF không đến.

Nguyên nhân là **pipe còn đầu ghi mở ở worker**, không phải direct child vẫn chưa thoát.

Giải pháp:

1. Kiểm **process còn giữ pipe handle/descriptor**, không chỉ PID shell.
2. Nếu worker cần tồn tại độc lập, **không cho nó kế thừa các stream của lời gọi ngắn hạn** trừ khi thiết kế cần.
3. Với child thuộc cùng job, quản lý và kết thúc theo process group/job.
4. Đặt timeout cho việc drain stream; không chờ EOF mãi.
5. Ghi rõ nếu log bị cắt/truncated do cleanup, không giả vờ output đầy đủ.

Một API `waitpid` hoặc `WaitForExit` chỉ nói về direct child; **nó không giải quyết mọi descriptor do descendants giữ**.

## 42. Case study: force kill để lại file kết quả dở dang

**Bối cảnh:** tool chuyển đổi dữ liệu ghi trực tiếp vào `result.json`, bị kill giữa chừng. File hiện tồn tại nhưng chỉ có một phần JSON.

**Giải pháp thiết kế cho tool do bạn kiểm soát:**

1. Ghi vào **file tạm mới** trong cùng filesystem khi phù hợp.
2. Validate cấu trúc và đóng/flush file.
3. Chỉ khi thành công mới **publish bằng rename/replace** theo API và điều kiện atomicity của filesystem đích.
4. Khi cancel/timeout, xóa file tạm trong cleanup nếu an toàn; giữ log/diagnostic theo chính sách.
5. Consumer xác minh **exit code và file đã publish**; không coi file tồn tại là bằng chứng thành công.

`rename` **không phải transaction tuyệt đối trên mọi filesystem/đường mạng**; cần test trên nơi đặt artifact thật. Nếu tool tác động vào database, cloud hoặc file ngoài phạm vi ứng dụng, có thể cần transaction/idempotency và đối soát riêng.

## 43. Case study: 20 request cùng hủy một worker dùng chung

**Bối cảnh:** một ứng dụng server dùng **một subprocess lâu sống** phục vụ nhiều request. Request A bị cancel và code gọi `process.kill()` trực tiếp.

Hậu quả: requests B–T cũng có thể thất bại dù chưa đến timeout.

**Thiết kế sửa:** phân biệt **request cancellation** và **worker process lifecycle**:

- Hủy riêng message/request ID nếu protocol của worker cho phép.
- Chỉ kill worker khi nó bị lỗi hoặc không còn an toàn để dùng, theo **policy của cả pool**.
- Tách worker cho từng job khi cần isolation mạnh.
- Giới hạn concurrency, queue length và memory.
- Báo lỗi cho những request chịu ảnh hưởng, không âm thầm retry thao tác không idempotent.

Timeout cần được đặt **đúng mức abstraction**: lời gọi của một người dùng, một job, một process hoặc toàn dịch vụ có thể có deadline khác nhau.

## 44. Race condition: child có thể thoát đúng lúc deadline đến

Giữa những thao tác sau có thể có race:

```text
T0: parent kiểm tra child.HasExited == false
T1: child tự kết thúc thành công
T2: timer hết thời gian và callback gọi Kill()
T3: Kill() báo process đã thoát
```

Không nên vì `Kill()` báo "process already exited" mà kết luận OS không ổn định. Đây có thể là **race bình thường** giữa hai sự kiện.

Giải pháp:

1. Dùng process handle và API wait đúng cách.
2. Quy định **state transition** và sự kiện nào thắng nếu completed/cancel xảy ra gần nhau.
3. Khi kill gặp race, kiểm `HasExited`/wait thay vì lặp kill theo PID tùy ý.
4. Chỉ công bố `COMPLETED` nếu hợp đồng cho phép và **đã xác nhận kết quả**, không chỉ vì process từng báo "đã chạy xong".
5. Ghi timestamp từ monotonic clock khi cần đối soát, tránh so thời gian wall clock không đồng nhất.

Một state machine giản lược:

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Running: spawn success
    Starting --> StartFailed: spawn error
    Running --> Completed: observed exit and validated output
    Running --> Cancelling: cancellation or deadline
    Cancelling --> Stopped: confirmed exit
    Cancelling --> CleanupFailed: could not confirm
    Completed --> [*]
    StartFailed --> [*]
    Stopped --> [*]
    CleanupFailed --> [*]
```

**Timeout hoặc hủy** là nguyên nhân yêu cầu dừng; **exit code** là thông tin quan sát của child. Báo cáo nên lưu cả hai, không ép một exit code thay thế toàn bộ ngữ cảnh.

## 45. Thiết kế API gọi công cụ: cần công bố những gì?

Một hàm gọi process có thể nhận tham số:

```text
run_tool(
    executable: trusted absolute path,
    args: list[str],
    cwd: explicit directory,
    env: selected process environment,
    deadline: monotonic deadline,
    stdout_limit_bytes: integer,
    stderr_limit_bytes: integer,
    cancellation_token: optional,
    graceful_shutdown_budget: duration,
    cleanup_policy: direct child / group / job,
) -> Result
```

`Result` nên có:

| Trường | Mục đích |
| --- | --- |
| `status` | Completed, Timeout, Cancelled, StartFailed, Nonzero, CleanupFailed… |
| `exit_code` | Mã child khi có, không bịa khi chưa thoát |
| `elapsed_ms` | Thời lượng quan sát đã đo |
| `stdout` / `stderr` | Data/log theo contract và hạn mức |
| `stdout_truncated` | Có mất dữ liệu khi vượt giới hạn không |
| `timeout_requested` | Ngân sách/timeout áp dụng |
| `termination_attempted` | Có gửi yêu cầu dừng/force kill không |
| `cleanup_confirmed` | Đã xác nhận direct child/nhóm theo chính sách chưa |
| `operation_id` | ID không nhạy cảm để đối soát/retry |

Đây là **một hợp đồng thiết kế** chứ không phải API có sẵn trong mọi ngôn ngữ. Bảo vệ logs: command line và môi trường có thể chứa secret, nên không serialize toàn bộ argv/env mà không che/loại bỏ giá trị nhạy cảm.

## 46. Định nghĩa deadline theo tầng: request, process và job

Ví dụ một ứng dụng API gọi ba công cụ:

```text
HTTP request deadline: 60s
    |
    +-- validate inputs: 2s
    +-- CLI A: timeout tối đa 10s
    +-- CLI B: timeout tối đa 20s
    +-- CLI C: timeout = min(15s, thời gian request còn lại)
    +-- cleanup của child trong ngân sách còn lại
```

Khi request đã bị client hủy, ứng dụng cần quyết định liệu **job thực sự phải hủy** hay đã được bàn giao sang queue chạy độc lập. Không dùng chung một cancellation token mà không hiểu **ownership** của job.

Nếu executor có queue, thời gian chờ trong queue cũng cần được tính khi mục tiêu là **deadline tổng**, không chỉ thời gian từ lúc child bắt đầu chạy.

Nếu có retry:

- Không tự reset full deadline cho mỗi lần.
- Thêm backoff có giới hạn và kiểm tra remaining budget.
- Chỉ retry thao tác an toàn/idempotent hoặc có cơ chế đối soát.
- Nếu không còn thời gian cho spawn + chạy + cleanup, **fail early** thay vì tạo child chắc chắn không thể hoàn thành.

## 47. Checklist trước khi đưa timeout/cancellation vào CI

1. **Interpreter/executable:** xác minh đường dẫn, phiên bản và cách tạo process; có shell trung gian không?
2. **Arguments:** truyền argv riêng, không ghép input chưa tin cậy thành một chuỗi lệnh.
3. **Ownership:** process nào do chính job tạo? Có process cháu/daemon không?
4. **Timeout:** timeout tương đối hay deadline tổng? Đơn vị giây/milli giây có đúng?
5. **Monotonic clock:** đo thời lượng bằng clock phù hợp, không lệ thuộc thay đổi giờ hệ thống.
6. **Startup:** có phân biệt lỗi spawn với timeout execution không?
7. **Streams:** stdin có được đóng/định dạng đúng, stdout và stderr được đọc đồng thời không?
8. **Limits:** output bytes, memory, file size và số process có giới hạn không?
9. **Cancellation:** user cancel có truyền tới OS process hay chỉ hủy việc đợi?
10. **Graceful:** tool có protocol shutdown hợp tác hay handler tín hiệu không?
11. **Escalation:** sau grace, policy force terminate trên Windows/POSIX là gì?
12. **Descendants:** có process group, cgroup, Job Object hay supervisor kiểm soát toàn bộ job không?
13. **Wait/cleanup:** có xác nhận process kết thúc, đóng pipe/handle và reap child không?
14. **Races:** child thoát ngay khi timer nổ; code có xử lý trường hợp process already exited không?
15. **Output partial:** dữ liệu chưa đủ có bị nhầm là success không? Artifact có cần publish atomic không?
16. **Exit status:** trả đúng mã của child khi completed; timeout/cancel/start failure là trạng thái riêng?
17. **SLO:** có tính thời gian spawn, drain pipes và cleanup trong ngân sách tổng không?
18. **Privileges:** không kill process không thuộc sở hữu; không dùng danh sách PID tùy ý hoặc tên process chung.
19. **External effects:** request ngoài/cloud/database có cần idempotency key hoặc status reconciliation không?
20. **Security:** không in token/argv nhạy cảm hay output không được phép lên log.
21. **Testing:** success, nonzero, timeout, cancel, child ignores TERM, child spawns descendant, stdout lớn, stderr lớn, stdin blocking, Windows/Unix.
22. **Runner:** CI job-level timeout có thực sự kết thúc job/process tree theo tài liệu của runner không?

Một script được gọi với `timeout` **chưa được xem là hoàn chỉnh** nếu chỉ thử trường hợp lệnh ngủ 20 giây. Phải kiểm cả **đúng process nào còn sống sau timeout**, trạng thái file/output, và thông tin caller nhận khi lỗi.

## 48. Bài tập thực hành

Các bài tập dùng **child do chính bạn tạo trong môi trường thử**, chẳng hạn `python -c "import time; time.sleep(20)"`. Không chạy lệnh kill theo tên process chung hoặc nhắm tới PID không thuộc job mình quản lý. Với các bài về POSIX/Windows, chỉ thực hiện trên đúng nền tảng và quyền cho phép.

**Bài 1 — Định nghĩa.** Phân biệt timeout tương đối và deadline tuyệt đối. Với ba bước lần lượt mất 12, 9 và 15 giây, nếu deadline tổng 30 giây thì bước cuối có bao nhiêu thời gian?

**Bài 2 — Monotonic clock.** Giải thích vì sao dùng thời gian wall clock `datetime.now()` để đo thời lượng có thể sai nếu đồng hồ hệ thống được điều chỉnh. Thiết kế pseudocode dùng `time.monotonic()`.

**Bài 3 — Cancellation vs termination.** Một người dùng bấm Cancel trong GUI. Tại sao việc hủy một Future chưa chứng minh process ngoài đã kết thúc?

**Bài 4 — Bốn trạng thái.** Phân loại: không tìm thấy executable, child tự thoát mã 2, child ngủ quá hạn, user yêu cầu hủy, child hoàn tất mã 0. Gán trạng thái và dữ liệu lỗi tương ứng.

**Bài 5 — Graceful shutdown.** Thiết kế trình tự yêu cầu dừng hợp tác, chờ grace period và force terminate nếu quá hạn. Vì sao phải xác nhận process đã thoát?

**Bài 6 — Parent/child/grandchild.** Vẽ cây process gồm một parent, một shell child và hai grandchildren. Nếu chỉ kill shell, những gì có thể còn chạy?

**Bài 7 — Pipe deadlock.** Mô tả tình huống parent gọi `wait` trước khi đọc stdout còn child ghi rất nhiều output. Vì sao tăng timeout không giải quyết được nguyên nhân?

**Bài 8 — Hai stream.** Parent đọc `stdout.read()` đến EOF rồi mới đọc stderr. Nếu child ghi nhiều stderr, điều gì có thể xảy ra? Đề xuất cách đọc an toàn.

**Bài 9 — Bộ nhớ output.** Một child phát 200 MB log trong hai giây. Vì sao `capture_output=True, timeout=3` chưa phải giải pháp bảo vệ RAM?

**Bài 10 — Python run.** Chạy ví dụ `subprocess.run(timeout=3)` với child `sleep(20)`. Bắt `TimeoutExpired` và giải thích liệu direct child có được Python cleanup không.

**Bài 11 — Python returncode.** Tạo Python child `sys.exit(3)`. So sánh `check=False` và `check=True`. Trường hợp nào nâng `CalledProcessError`?

**Bài 12 — Popen communicate.** Trong ví dụ `Popen.communicate(timeout=3)`, điều gì xảy ra nếu code chỉ catch `TimeoutExpired` rồi return mà không `kill`/`wait`?

**Bài 13 — API khác nhau.** So sánh `Popen.wait(timeout)`, `Popen.communicate(timeout)` và `subprocess.run(timeout)`. API nào tự dừng direct child theo contract khi quá hạn?

**Bài 14 — SIGTERM.** Trên POSIX, phân biệt `SIGINT`, `SIGTERM` và `SIGKILL`. Vì sao signal có thể cần grace period và vì sao SIGKILL không chạy cleanup handler?

**Bài 15 — Process group.** Giải thích vai trò của `start_new_session=True` và `os.killpg` trong mẫu Python POSIX. Tại sao không dùng một PGID được cung cấp từ input người dùng?

**Bài 16 — GNU timeout.** Nếu hệ thống có GNU coreutils, thử `timeout --signal=TERM --kill-after=2s 5s sleep 20`. Ghi exit status và phân biệt với mã của `sleep` khi hoàn tất bình thường.

**Bài 17 — Bash wait.** Chạy `sleep 2 &`, lưu `$!` rồi `wait "$child_pid"`. Giải thích vì sao `wait` không mặc định cho timeout và vì sao không nên kill theo tên `sleep` chung.

**Bài 18 — Grace protocol.** Thiết kế một JSON message `{"command":"cancel","job_id":"demo"}` cho worker do bạn sở hữu. Quy định acknowledgment, khi nào flush log và khi nào parent force terminate.

**Bài 19 — Windows Process API.** Trên PowerShell Windows thử nghiệm, tạo một PowerShell child `Start-Sleep -Seconds 20`, gọi `WaitForExit(3000)`, sau đó chỉ `Kill` child bạn tạo nếu chưa thoát. Vì sao cần `Dispose()`?

**Bài 20 — Wait-Process.** Giải thích vì sao `Wait-Process -Timeout 3` không tự thay thế logic terminate-and-wait của một supervisor.

**Bài 21 — CMD timeout.** So sánh `timeout /t 5 /nobreak` của Windows với `timeout 5s command` của GNU coreutils. Lệnh nào chỉ delay, lệnh nào có cơ chế giới hạn thời gian command?

**Bài 22 — taskkill.** Nêu ý nghĩa `/PID`, `/T` và `/F`. Vì sao ví dụ không được dùng `taskkill /IM python.exe /F` trên máy nhiều người dùng?

**Bài 23 — Job Objects.** Giải thích `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` giúp supervisor Windows trong trường hợp nào và liệt kê ít nhất hai giới hạn của cơ chế này.

**Bài 24 — Ctrl+C.** So sánh Ctrl+C trong terminal Windows, `SIGINT` trong POSIX và `Popen.terminate()` trên Windows. Vì sao không thể mặc định tất cả đều graceful?

**Bài 25 — Node execFile.** Thử ví dụ `execFile` với `timeout`, `killSignal` và `maxBuffer`. Vì sao hạn mức output và timeout cần được thiết kế riêng?

**Bài 26 — Node streams.** Dùng `spawn` với `stdout`/`stderr`, gắn listeners cho `data` và `close`. Khác biệt giữa sự kiện `exit` và `close` liên quan việc thu output là gì?

**Bài 27 — AbortSignal.** Một request Node bị abort. Giải thích điều kiện để `AbortSignal` tác động tới child và giới hạn khi child tạo grandchildren.

**Bài 28 — shell trung gian.** So sánh `subprocess.run(["tool", "arg"])` với `subprocess.run("tool arg", shell=True)`. Nêu tác động đến process tree và rủi ro shell injection.

**Bài 29 — stdin/EOF.** Viết child Python đọc `sys.stdin.read()` cho đến EOF. So sánh trường hợp parent đóng stdin với parent giữ pipe mở nhưng không gửi dữ liệu.

**Bài 30 — Grandchild giữ stdout.** Vẽ tình huống direct child đã thoát nhưng grandchild còn giữ stdout write descriptor. Vì sao `communicate()` hoặc đọc đến EOF vẫn có thể chờ?

**Bài 31 — CI deadlock.** Một test-runner phát 500 MB stderr; CI chỉ đọc stdout. Thiết kế chính sách streaming/log limit/timeout và báo lỗi để tránh deadlock và OOM.

**Bài 32 — Side effects.** Tool gửi request tạo tài nguyên cloud rồi bị timeout. Vì sao không nên tự retry vô hạn? Đề xuất idempotency key hoặc truy vấn trạng thái trước retry.

**Bài 33 — Output atomic.** Một converter có thể bị kill giữa lúc ghi `result.json`. Thiết kế cách ghi file tạm, validate, publish và xử lý khi process timeout.

**Bài 34 — Deadline tổng.** Một request có 30 giây; validate hết 4 giây, tool A hết 15 giây. Tool B có timeout riêng 20 giây. Tính ngân sách còn lại và đề xuất cách dự trù shutdown/cleanup.

**Bài 35 — Thiết kế tổng hợp.** Đặc tả một `run_external_tool` đa nền tảng nhận executable path, argv, cwd, env, deadline, cancellation token, stdout/stderr byte limits và cleanup policy. Xây bộ test cho success, spawn failure, nonzero, timeout, Ctrl+C/user cancel, child không hợp tác, descendants, pipe đầy, stdin chờ EOF, race child thoát đúng lúc deadline, output partial và CI bị hủy. Không kill bất kỳ PID nào ngoài process thử do chính bài tạo.

## 49. Ghi nhớ

- **Timeout là thời lượng chờ; deadline là mốc giới hạn của toàn tác vụ**. Một workflow nhiều bước phải dùng ngân sách thời gian còn lại, tránh reset thời hạn sau mỗi bước.
- **Cancellation là yêu cầu**, không tự chứng minh process đã thoát; termination và force kill là các bước khác nhau, với hậu quả cleanup khác nhau.
- **Chờ process và đọc stdout/stderr có thể phụ thuộc lẫn nhau**. Pipe đầy hoặc child chờ stdin/EOF có thể làm cả parent lẫn child mắc kẹt.
- **Đọc cả stdout và stderr**, có giới hạn byte/memory. `capture_output` và `communicate` không tự giải quyết output vô hạn hoặc descendant giữ pipe.
- **`subprocess.run(timeout)` trong Python xử lý direct child khi timeout**, còn `Popen.wait(timeout)` và `Popen.communicate(timeout)` không tự kill child.
- **POSIX `SIGTERM` cho phép yêu cầu dừng; `SIGKILL` cưỡng chế**, nhưng việc dừng cả process tree cần group/supervisor phù hợp; descendants có thể tự tách group.
- **Windows có process handles, TerminateProcess và Job Objects**, không có phép ánh xạ một-một từ SIGTERM/SIGKILL của Unix.
- **`WaitForExit(timeout)` của .NET/PowerShell chỉ đợi**. Nếu hết hạn, ứng dụng phải gửi yêu cầu dừng riêng, kiểm race và xác nhận child đã kết thúc.
- **Windows CMD `timeout /t` chỉ tạm dừng shell**, không đặt deadline cho process khác; GNU `timeout` là wrapper có hợp đồng riêng và không thuộc mọi POSIX installation.
- **`taskkill` phải nhắm đúng child của job**, không dừng process theo tên chung trên máy dùng chung.
- **Node.js `execFile`, `spawn` và `AbortSignal` có chính sách riêng**; abort/timeout không tự bảo đảm descendants đã bị hủy hoặc side effects được rollback.
- **Dùng executable và argv rõ ràng**, hạn chế shell trung gian; timeout không làm một chuỗi lệnh không tin cậy trở nên an toàn.
- **Trước khi force kill, ưu tiên giao thức graceful nếu công cụ hỗ trợ** và đặt grace budget rõ; sau đó phải cleanup/reap/close handles đúng nền tảng.
- **Đừng coi file tồn tại hoặc log “done” là thành công** nếu tool bị timeout; cần exit code, validation output và publish/rollback có chủ đích.
- **Với request ngoài/cloud/database, timeout ở client không bảo đảm tác vụ server bị hủy**. Dùng idempotency, operation ID và đối soát.
- **Kết quả phải phân biệt COMPLETED, EXIT_NONZERO, TIMED_OUT, CANCELLED, START_FAILED và CLEANUP_FAILED**; ghi cả nguyên nhân hủy và trạng thái đã quan sát.
- **Tính bảo vệ sản xuất cần thử các trường hợp xấu**, gồm pipe đầy, descendants, stdin không đóng, lỗi spawn, output lớn, race, giới hạn RAM và thời gian cleanup.

Nắm vững **thời hạn chờ và hủy tiến trình con** giúp bạn xây lời gọi công cụ ngoài không khiến giao diện, backend hoặc CI bị treo vô hạn. Một thiết kế đáng tin không chỉ đặt timer, mà còn hiểu **ai sở hữu process**, **stream nào phải được đọc**, **quyền nào cần để kết thúc**, **kết quả nào có thể còn dang dở**, và **khi nào có đủ bằng chứng để thông báo tác vụ đã hoàn tất hoặc đã được hủy**.
