# Quản lý process, signal và tự khởi động lại khi có sự cố

> **Trọng tâm bài học:** thiết kế vòng đời process từ khởi tạo, nhận signal đến xác nhận kết thúc và quyết định thử lại. **Nguyên tắc cốt lõi:** chỉ điều khiển process thuộc quyền sở hữu, luôn tôn trọng yêu cầu dừng và giới hạn cả số lần restart lẫn thời gian của phiên.

## Mục tiêu học tập

- Phân biệt process, thread, supervisor, zombie và orphan theo trách nhiệm quản lý vòng đời.
- Thiết kế handler nhỏ và chuỗi shutdown có thứ tự, có deadline.
- Tính số lần start, restart và thời gian backoff từ một chính sách hữu hạn.
- Phân tích các nhánh dừng, lỗi khởi tạo và cleanup chưa được xác nhận trong supervisor mẫu.
- Phân biệt process còn sống, dịch vụ sẵn sàng và ứng dụng có tiến triển đúng.

Ứng dụng Python chạy được một lần chưa chắc vận hành được ổn định. Một công cụ dòng lệnh có thể bị ngắt giữa lúc ghi kết quả; một worker có thể lỗi khi kết nối cơ sở dữ liệu; một dịch vụ web có thể còn request đang xử lý khi nhận yêu cầu dừng. Cần quy định rõ ai khởi tạo process, ai yêu cầu dừng, ai thu nhận kết quả và khi nào được phép thử lại.

Trong phạm vi **PYTHON_APPLICATION_DEVELOPMENT**, bài này nối việc viết ứng dụng với vòng đời chạy thực tế: quản lý process, xử lý signal, đóng tài nguyên và phục hồi có giới hạn. Ví dụ chỉ dùng process cục bộ dùng một lần do chính chương trình mẫu tạo ra, không mở cổng, không kết nối API hay cơ sở dữ liệu thật.

**Phạm vi kỹ thuật:** phần mã đồng bộ dùng thư viện chuẩn của CPython 3.12 trên Linux hoặc macOS. Phần systemd là đối chiếu chính sách theo tài liệu systemd 255, chỉ áp dụng cho Linux có systemd. Không suy hành vi POSIX sang Windows. Các đoạn mã là tài liệu minh họa để đọc và phân tích, không phải bằng chứng đã chạy kiểm thử hay cấu hình triển khai sẵn dùng.

## 1. Xác định chủ sở hữu của process

### 1.1. Process, thread và supervisor

Một **process** là một đơn vị thực thi do hệ điều hành quản lý, có không gian bộ nhớ và các tài nguyên như file descriptor. Trong một ứng dụng có thể có nhiều thread cùng chia sẻ bộ nhớ của process đó. Tạo một thread mới không đồng nghĩa với tạo một process có PID mới.

**Supervisor** là thành phần chịu trách nhiệm quản lý vòng đời process: tạo, theo dõi, yêu cầu dừng và quyết định có tạo phiên thay thế hay không. Supervisor có thể là chương trình cha nhỏ trong ví dụ học tập, trình quản lý dịch vụ của hệ điều hành hoặc lớp điều phối đã được chọn cho ứng dụng.

```text
Người vận hành yêu cầu chạy/dừng
              |
              v
     Supervisor sở hữu vòng đời
              |
              +--> Process ứng dụng
                       +--> tài nguyên do ứng dụng mở
```

Đừng để hai thành phần cùng nghĩ mình là chủ sở hữu của một vòng restart. Ví dụ, nếu một trình quản lý dịch vụ khởi động lại một vòng lặp shell vốn cũng tự khởi động lại ứng dụng, người vận hành khó biết một lệnh dừng đã dừng đúng tầng hay chưa. Với máy chủ nhiều worker, có thể có phân cấp hợp lệ, nhưng mỗi tầng phải có trách nhiệm riêng: tầng ngoài quản lý master; master quản lý worker của nó.

### 1.2. PID là định danh tại một thời điểm, không phải quyền sở hữu

- **PID** định danh process đang tồn tại; **PPID** cho biết quan hệ process cha theo hệ điều hành.
- Một PID cũ có thể được tái sử dụng sau khi process cũ kết thúc.
- Tên chương trình như “Python” không đủ để xác định đối tượng cần dừng.
- Việc process thuộc cùng tài khoản không có nghĩa bài học được phép tác động lên nó.

Với ví dụ trong bài, quyền sở hữu được giữ bằng đối tượng `subprocess.Popen` trả về ngay lúc tạo process con. Không nhận PID từ người dùng, không quét process khác và không đọc PID từ file cũ. Các hàm lấy PID, PPID và chờ process của hệ điều hành được trình bày trong [tài liệu `os` của Python 3.12](https://docs.python.org/3.12/library/os.html#process-management).

### 1.3. Kết thúc chưa đồng nghĩa đã thu nhận kết quả

Trên POSIX, process cha cần thu nhận trạng thái kết thúc của process con. Process con đã kết thúc nhưng chưa được thu nhận có thể còn một bản ghi **zombie**. Zombie không phải worker vẫn tiếp tục xử lý tác vụ; cố gửi thêm yêu cầu dừng không thay thế được trách nhiệm chờ của process cha.

Cũng cần phân biệt với **orphan**: process còn sống nhưng process cha ban đầu đã kết thúc. Không thiết kế ứng dụng dựa vào giả định “cha thoát thì tất cả con tự thoát theo”. Ví dụ trong bài không tạo process cháu và không tách khỏi phiên terminal; nếu ứng dụng có cả cây process, phải chọn cơ chế quản lý cây đó ngay từ đầu thay vì suy từ một PID.

## 2. Signal là yêu cầu điều khiển, không phải cơ chế lưu dữ liệu

### 2.1. Những signal liên quan đến việc dừng

| Signal trên POSIX | Ý nghĩa thường dùng | Điều ứng dụng cần hiểu |
| --- | --- | --- |
| `SIGINT` | Ngắt tương tác, thường từ Ctrl+C | Python mặc định chuyển thành `KeyboardInterrupt` nếu handler không bị thay đổi |
| `SIGTERM` | Yêu cầu kết thúc | Muốn đóng có kiểm soát thì ứng dụng hoặc máy chủ phải có chính sách xử lý |
| `SIGKILL` | Kết thúc cưỡng bức | Không thể bắt, chặn hoặc bỏ qua để chạy cleanup |
| `SIGHUP` | Có thể liên quan terminal hoặc được phần mềm dùng cho reload | Không có nghĩa “reload Python” chung cho mọi chương trình |

Handler Python chạy ở main thread của main interpreter; việc đăng ký handler cũng thuộc main thread đó. Handler có thể bị trì hoãn khi chương trình đang ở một phép tính C kéo dài. Vì vậy, signal không bảo đảm ứng dụng phản hồi trong đúng một số mili giây cố định. Xem [quy tắc xử lý signal trong Python 3.12](https://docs.python.org/3.12/library/signal.html#general-rules).

### 2.2. Giữ handler nhỏ, xử lý thực sự ở luồng điều khiển bình thường

Mẫu thiết kế đồng bộ trong bài là:

```text
Nhận signal
    -> chỉ đánh dấu có yêu cầu dừng
    -> vòng lặp chính nhìn thấy cờ
    -> ngừng nhận việc mới
    -> xử lý phần việc đang có trong ngân sách
    -> đóng tài nguyên
    -> thoát
```

Không đặt một chuỗi thao tác ghi cơ sở dữ liệu, gọi mạng, chờ khóa hoặc in log phức tạp vào handler. Những việc này có thể chậm hoặc bị gọi lại trong lúc chương trình đang ở một trạng thái chưa thích hợp. Handler cũng không nên tạo process thay thế.

Cờ Boolean trong ví dụ là lựa chọn hẹp cho chương trình đồng bộ đơn giản. Nó không phải thiết kế đồng bộ hóa tổng quát cho mọi ứng dụng đa thread. Nếu có thread làm việc, main thread cần chuyển yêu cầu dừng qua cơ chế phối hợp thread thích hợp ngoài handler rồi chờ chúng theo ngân sách.

Signal thông thường cũng không nên được dùng làm hàng đợi đếm chính xác số tác vụ. Một yêu cầu dừng được lặp lại cần dẫn đến cùng một trạng thái dừng, không phát sinh thêm một lần cleanup hay một lần restart.

### 2.3. Không nhầm API giống tên với hành vi giống nhau

Trong `subprocess`, `terminate()` gửi `SIGTERM` trên POSIX, nhưng dùng `TerminateProcess()` trên Windows. `kill()` gửi `SIGKILL` trên POSIX và là bí danh của `terminate()` trên Windows. Vì vậy, không thể coi `terminate()` là shutdown hợp tác đa nền tảng. Xem [mô tả chính thức của các phương thức điều khiển process](https://docs.python.org/3.12/library/subprocess.html#subprocess.Popen.terminate).

Nếu ứng dụng cần chạy trên Windows, hãy thiết kế cơ chế yêu cầu dừng phù hợp với ứng dụng hoặc trình quản lý dịch vụ Windows, rồi kiểm thử riêng. Không sao chép nguyên ví dụ POSIX và chỉ đổi tên signal.

## 3. Shutdown có kiểm soát là một quá trình có trạng thái

### 3.1. Chuỗi trạng thái cần rõ ràng

```mermaid
flowchart TD
    A["STARTING: khởi tạo"] --> B["RUNNING: nhận việc"]
    B -->|"Yêu cầu dừng"| C["DRAINING: ngừng nhận việc mới"]
    C --> D["CLOSING: đóng tài nguyên"]
    D --> E["EXITED: đã kết thúc"]
    A -->|"Lỗi"| F["FAILED: ghi nhận nguyên nhân"]
    B -->|"Lỗi"| F
    F --> G{"Đã thu nhận con cũ và còn quyền thử lại?"}
    G -->|"Có"| H["BACKOFF: chờ có giới hạn"]
    H -->|"Hết chờ, chưa có yêu cầu dừng"| A
    G -->|"Không"| I["STOPPED: không tạo phiên mới"]
    H -->|"Yêu cầu dừng hoặc hết ngân sách"| I
```

- **STARTING:** đọc cấu hình, mở các tài nguyên cần thiết, chưa công bố sẵn sàng quá sớm.
- **RUNNING:** nhận và xử lý công việc bình thường.
- **DRAINING:** không nhận việc mới, cho công việc đã nhận cơ hội hoàn tất.
- **CLOSING:** đóng tài nguyên theo thứ tự phụ thuộc.
- **EXITED:** kết thúc bình thường; **FAILED** ghi nhận lỗi; **STOPPED** là quyết định không tiếp tục tạo phiên mới trong phạm vi đang quản lý.

Một yêu cầu dừng có chủ ý phải được ghi nhận tách biệt với lỗi bất ngờ. Đừng chỉ nhìn exit code cuối cùng rồi tự động khởi động lại sau mọi lần thoát.

Sơ đồ mô tả các nhánh chính; yêu cầu dừng ở cả bước khởi tạo hoặc xử lý lỗi cũng hủy quyền restart và chuyển tài nguyên đã mở sang cleanup. Nếu chưa xác nhận kết thúc con cũ, giữ trạng thái cleanup chưa hoàn tất thay vì hiểu `STOPPED` là mọi tài nguyên đã được thu dọn.

### 3.2. Chọn thứ tự cleanup theo tài nguyên

Ví dụ một worker đọc hàng đợi và ghi kết quả vào cơ sở dữ liệu:

1. Ngừng lấy thêm công việc.
2. Đợi tác vụ đã nhận hoàn tất trong thời hạn cho phép.
3. Chỉ xác nhận hoàn thành khi dữ liệu tương ứng đã được ghi thành công theo giao thức của hệ thống.
4. Với phần chưa hoàn tất, áp dụng chính sách rollback hoặc để hệ thống giao lại công việc nếu giao thức hỗ trợ.
5. Đóng consumer, client HTTP, pool kết nối và các tài nguyên thuộc quyền sở hữu của worker.
6. Ghi nhận kết quả shutdown, rồi thoát.

Nếu đóng pool trước khi tác vụ đang chạy dùng xong, cleanup có thể tự tạo lỗi mới. Nếu đánh dấu hoàn thành trước khi ghi dữ liệu, một lần dừng có thể làm mất công việc. Đây là các quyết định thiết kế của ứng dụng, không phải điều signal tự giải quyết.

Với request hoặc tác vụ có thể được gửi lại sau restart, cần tính **idempotent**: cùng một định danh công việc được xử lý lại không tạo thêm tác dụng ngoài ý muốn. Tùy nghiệp vụ, có thể dùng khóa duy nhất, transaction hoặc bản ghi trạng thái. Không giả định restart mang lại xử lý “đúng một lần”.

### 3.3. Chia ngân sách thời gian

Một chính sách minh họa có thể dành:

| Giai đoạn | Ngân sách minh họa |
| --- | ---: |
| Rút khỏi nơi cấp việc, ngừng nhận việc mới | 1 giây |
| Hoàn tất phần việc đã nhận | 5 giây |
| Đóng tài nguyên | 2 giây |
| Dự phòng cho độ trễ phối hợp | 2 giây |
| Tổng ngân sách phía ngoài | 10 giây |

Các con số trên là giả định để tính toán, không phải mặc định của thư viện. Không đặt giới hạn phía ngoài là 6 giây rồi mong cleanup 8 giây hoàn tất. Các thao tác mạng trong cleanup cũng cần timeout riêng để không chiếm toàn bộ thời gian còn lại.

Dùng deadline dựa trên `time.monotonic()` cho khoảng thời gian chờ; đồng hồ này không lùi khi đồng hồ lịch bị điều chỉnh. Timestamp lịch vẫn hữu ích cho log, nhưng không thay thế deadline. Xem [tài liệu đồng hồ đơn điệu](https://docs.python.org/3.12/library/time.html#time.monotonic).

`finally` là nơi tổ chức cleanup khi luồng điều khiển Python rời khỏi khối mã theo các đường đi bình thường hoặc ngoại lệ. Nó không bảo đảm chạy sau mọi hình thức kết thúc process. Thiết kế dữ liệu phải chịu được trường hợp bị kết thúc cưỡng bức hoặc mất máy trước cleanup.

## 4. Chính sách restart: phục hồi có giới hạn

### 4.1. Phân loại trước khi thử lại

| Tình huống | Chính sách nên xác định |
| --- | --- |
| Người dùng yêu cầu dừng supervisor | Dừng process đang sở hữu, không restart |
| Tác vụ hoàn tất đúng mục tiêu | Kết thúc phiên, không restart chỉ để giữ process tồn tại |
| Lỗi tạm thời đã biết | Cho phép số lần thử lại hữu hạn và có khoảng chờ |
| Thiếu cấu hình hoặc định dạng dữ liệu bắt buộc sai | Dừng để sửa nguyên nhân, không lặp lại cùng đầu vào |
| Không khởi tạo được process | Báo lỗi khởi tạo, không coi là process đã chạy rồi crash |
| Process còn sống nhưng không tiến triển | Cần cơ chế phát hiện riêng và chính sách được phê duyệt |
| Không xác nhận process cũ đã kết thúc | Không tạo phiên thay thế chồng lên phiên cũ |

Exit code phải là một phần giao ước. Trong ví dụ dưới đây, `0` là hoàn tất hoặc dừng hợp tác; `1` là lỗi giả lập được phép thử lại; mã khác không được thử lại. Quy ước này chỉ dành cho ví dụ, không phải ý nghĩa chung của mọi mã thoát Python.

### 4.2. Kết hợp nhiều loại giới hạn

Một cấu hình đầy đủ cần trả lời ít nhất bốn câu hỏi:

1. **Tối đa bao nhiêu lần bắt đầu?** Hai lần restart nghĩa là tối đa ba lần start, tính cả lần đầu.
2. **Chờ bao lâu giữa các lần?** Không tạo vòng lặp crash liên tục.
3. **Cả phiên được kéo dài bao lâu?** Một process không thoát có thể làm giới hạn số lần restart trở nên vô nghĩa.
4. **Đã có yêu cầu dừng chưa?** Dừng trong thời gian backoff cũng phải hủy lần thử tiếp theo.

Một công thức thường dùng để tăng thời gian chờ là:

```text
delay(k) = min(delay_max, delay_base * 2 ** k)
```

Ở đây `k = 0` cho lần restart đầu. Với `delay_base = 0,5 giây`, `delay_max = 2 giây` và tối đa hai lần restart, hai khoảng chờ là `0,5` và `1` giây. Không có lần chờ thứ ba chỉ vì công thức vẫn tính được.

Ở hệ thống có nhiều bản sao, có thể thêm độ lệch ngẫu nhiên hữu hạn để giảm việc cùng thử lại một lúc. Ví dụ trong bài cố ý không thêm ngẫu nhiên để dễ đối chiếu diễn tiến. Trong mọi trường hợp, jitter không được vô tình vượt ngân sách toàn phiên.

Chỉ xóa lịch sử lỗi sau một điều kiện ổn định đã xác định. Nếu xóa bộ đếm ngay khi process vừa được tạo, ứng dụng crash ở bước khởi tạo có thể lặp mãi mà không bao giờ chạm giới hạn.

## 5. Ví dụ hoàn chỉnh: supervisor tiền cảnh cho một process con dùng một lần

### 5.1. Hợp đồng an toàn của ví dụ

Ví dụ được trình bày như nội dung của một file tên `owned_supervisor_demo.py`. Nó chỉ chạy bản sao của chính file đó ở chế độ con với tham số cố định do supervisor tạo. Không nhận lệnh tùy ý, không nhận PID mục tiêu và không điều khiển dịch vụ đang chạy thật.

**Kịch bản đầu-cuối:** trên CPython 3.12/POSIX, phân tích một phiên không truyền tham số: hai thế hệ đầu lỗi giả lập, thế hệ thứ ba hoàn tất. Đầu ra cần đối chiếu là chuỗi sự kiện start, lỗi, backoff, kết thúc và mã trả về cuối phiên; toàn bộ sản phẩm mã nằm trong một file dưới đây. Đây là bài đọc mã, không yêu cầu chạy file.

Các giới hạn được đặt ngay trong mã:

- Tối đa **3 lần start**, tức **2 lần restart**.
- Tại một thời điểm chỉ có một process con do supervisor trực tiếp tạo; process con không sinh thêm process.
- Process con tự kết thúc sau khoảng 3 giây; hai thế hệ đầu trả lỗi giả lập sau khoảng 0,6 giây nếu chưa có yêu cầu dừng.
- Ngân sách vòng giám sát là 15 giây; khi hết ngân sách, chuyển sang cleanup chứ không restart.
- Cleanup yêu cầu dừng hợp tác, chờ tối đa 3 giây, rồi chỉ với process con đó mới dùng bước cưỡng bức và chờ xác nhận tối đa 1 giây nữa.
- Không cài dịch vụ, không đăng ký tự chạy khi đăng nhập hoặc khởi động máy, không tách nền và không vô hiệu hóa yêu cầu dừng.

Giới hạn thời gian là ngân sách ở tầng ứng dụng, không phải bảo đảm thời gian thực của hệ điều hành. Riêng bước tạo process có thể mất lâu hơn dự kiến trước khi Python lấy lại quyền điều khiển; deadline được kiểm tra lại ngay sau đó.

### 5.2. Mã minh họa

```python
# owned_supervisor_demo.py
# CPython 3.12; Linux/macOS; chỉ process cục bộ do chính file này tạo.
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

MAX_STARTS = 3
SESSION_SECONDS = 15.0
GRACE_SECONDS = 3.0
REAP_SECONDS = 1.0
POLL_SECONDS = 0.05

stop_requested = False


def request_stop(signum, frame):
    global stop_requested
    stop_requested = True


def pause(seconds, session_deadline):
    """Chờ hữu hạn, có thể bị rút ngắn bởi yêu cầu dừng."""
    until = min(time.monotonic() + seconds, session_deadline)
    while not stop_requested:
        remaining = until - time.monotonic()
        if remaining <= 0:
            break
        time.sleep(min(POLL_SECONDS, remaining))
    return not stop_requested and time.monotonic() < session_deadline


def child_main(generation):
    started = time.monotonic()
    print(f"event=child_started generation={generation} pid={os.getpid()}",
          flush=True)
    try:
        while not stop_requested:
            elapsed = time.monotonic() - started
            if elapsed >= 3.0:
                print("event=child_completed", flush=True)
                return 0
            if generation < 2 and elapsed >= 0.6:
                print("event=simulated_retryable_failure", flush=True)
                return 1
            # Đại diện cho một đơn vị công việc nhỏ trong bộ nhớ.
            time.sleep(POLL_SECONDS)
        print("event=child_stop_observed", flush=True)
        return 0
    finally:
        # Ví dụ không mở DB, mạng hay file cần đóng.
        print("event=child_cleanup_finished", flush=True)


def stop_owned_child(child):
    """Chỉ tác động lên đối tượng Popen do supervisor này tạo."""
    if child.poll() is not None:
        return True
    print(f"event=stop_requested child_pid={child.pid}", flush=True)
    try:
        child.terminate()
    except ProcessLookupError:
        pass  # Con có thể vừa kết thúc giữa poll() và terminate().
    except OSError as exc:
        print(f"event=terminate_error error={type(exc).__name__}", flush=True)
        return False

    try:
        child.wait(timeout=GRACE_SECONDS)
        return True
    except subprocess.TimeoutExpired:
        print(f"event=grace_expired child_pid={child.pid}", flush=True)

    try:
        child.kill()
    except ProcessLookupError:
        pass
    except OSError as exc:
        print(f"event=force_stop_error error={type(exc).__name__}", flush=True)
        return False

    try:
        child.wait(timeout=REAP_SECONDS)
        return True
    except subprocess.TimeoutExpired:
        print("event=cleanup_unconfirmed no_more_starts=true", flush=True)
        return False


def supervise():
    session_deadline = time.monotonic() + SESSION_SECONDS
    child = None
    starts = 0
    result = 1
    script = str(Path(__file__).resolve())
    try:
        while starts < MAX_STARTS:
            if stop_requested:
                result = 0
                break
            if time.monotonic() >= session_deadline:
                print("event=session_budget_exhausted", flush=True)
                result = 2
                break

            generation = starts
            child = subprocess.Popen(
                [sys.executable, "-u", script, "--owned-child", str(generation)],
                stdin=subprocess.DEVNULL,
                shell=False,
                # stdout/stderr kế thừa terminal, không tạo PIPE bỏ không đọc.
            )
            starts += 1
            print(f"event=started start={starts} child_pid={child.pid}",
                  flush=True)

            while (child.poll() is None
                   and not stop_requested
                   and time.monotonic() < session_deadline):
                time.sleep(POLL_SECONDS)

            if stop_requested:
                result = 0
                break
            if time.monotonic() >= session_deadline:
                print("event=session_budget_exhausted", flush=True)
                result = 2
                break

            code = child.returncode  # poll() đã nhận trạng thái kết thúc.
            print(f"event=child_exited start={starts} code={code}", flush=True)
            child = None
            if code == 0:
                result = 0
                break
            if code != 1 or starts >= MAX_STARTS:
                print("event=restart_denied", flush=True)
                result = 1
                break

            delay = min(2.0, 0.5 * (2 ** (starts - 1)))
            print(f"event=backoff seconds={delay}", flush=True)
            if not pause(delay, session_deadline):
                result = 0 if stop_requested else 2
                break
    except OSError as exc:
        print(f"event=supervisor_os_error error={type(exc).__name__}", flush=True)
        result = 2
    finally:
        if child is not None and not stop_owned_child(child):
            result = 2
        print(f"event=supervisor_finished starts={starts} code={result}",
              flush=True)
    return result


def main():
    if os.name != "posix":
        print("Ví dụ này chỉ dành cho Linux/macOS.", file=sys.stderr)
        return 2

    args = sys.argv[1:]
    valid_child = (len(args) == 2 and args[0] == "--owned-child"
                   and args[1] in {"0", "1", "2"})
    if args and not valid_child:
        print("Không nhận PID hay lệnh bên ngoài.", file=sys.stderr)
        return 2

    previous = {}
    try:
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous[signum] = signal.signal(signum, request_stop)
        if valid_child:
            return child_main(int(args[1]))
        return supervise()
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)


if __name__ == "__main__":
    raise SystemExit(main())
```

### 5.3. Đọc diễn tiến thay vì dựa vào PID cụ thể

Khi không có yêu cầu dừng và không gặp lỗi môi trường, diễn tiến dự kiến là:

```text
start 1 -> generation 0 -> lỗi giả lập 1 -> chờ 0,5 giây
start 2 -> generation 1 -> lỗi giả lập 1 -> chờ 1 giây
start 3 -> generation 2 -> hoàn tất 0 -> supervisor kết thúc 0
```

PID và thứ tự xen kẽ log cha/con không cố định. Các mốc thời gian có độ trễ do lập lịch. Đây là kết quả suy ra từ mã, không phải bản log đo được.

Nếu terminal gửi Ctrl+C tới nhóm tiền cảnh, cả cha và con có thể cùng nhận yêu cầu ngắt. Cả hai chỉ đặt cờ; cha vẫn thực hiện thủ tục xác nhận con kết thúc. Nếu chỉ cha nhận yêu cầu dừng, cha gửi `SIGTERM` qua đối tượng `Popen` của con đó. Không cần tìm một process khác theo tên.

Có một khoảng đua nhỏ giữa kiểm tra cờ và gọi `Popen`: signal có thể đến ngay sau kiểm tra. Vì thế, sau khi tạo con, vòng giám sát vẫn kiểm tra yêu cầu dừng và đưa con vừa tạo vào cleanup. Thiết kế không được giả định một lần kiểm tra trước start loại bỏ mọi khả năng đua.

Các điểm cần giữ khi sửa mã:

- Không reset `starts` khi child vừa khởi tạo thành công.
- Không restart sau khi supervisor đã chuyển sang nhánh dừng hoặc hết ngân sách.
- Không đặt `child = None` trước khi đã thu nhận trạng thái thoát của con.
- Không tạo con mới khi cleanup con cũ chưa được xác nhận.
- Không đổi bước cưỡng bức thành một vòng gửi lặp vô hạn.
- Nếu nhận `cleanup_unconfirmed` hoặc lỗi điều khiển process, trả lỗi để người sở hữu môi trường xử lý; không báo “đã dừng sạch”.

Ba lựa chọn thiết kế giải thích các ràng buộc này:

1. **Giữ đối tượng `Popen` và lệnh con cố định:** xác định đúng con trực tiếp, tránh điều khiển nhầm PID cũ hoặc biến ví dụ thành công cụ chạy lệnh tùy ý.
2. **Kết hợp bộ đếm tổng phiên với deadline đơn điệu:** bộ đếm chặn vòng crash ngắn; deadline chặn một lần chạy kéo dài. Hai cơ chế giải quyết hai kiểu vượt ngân sách khác nhau.
3. **Tách handler, backoff có thể ngắt và cleanup hữu hạn:** yêu cầu dừng vẫn có hiệu lực lúc chờ, còn cleanup diễn ra trong luồng điều khiển bình thường. Nhánh biên `cleanup_unconfirmed` trả lỗi và không mở thêm con, thay vì che giấu một lần dừng chưa được xác nhận.

`Popen.wait(timeout=...)` chỉ chờ và phát sinh `TimeoutExpired` khi hết hạn, không tự kết thúc con. Khi dùng `stdout=PIPE` hoặc `stderr=PIPE`, việc chỉ chờ mà không đọc có thể làm con kẹt do đầy pipe. Ví dụ kế thừa output terminal để tránh tạo trách nhiệm đọc pipe; nếu đổi thiết kế, phải bổ sung cơ chế thu output có giới hạn. Xem [tài liệu phương thức chờ và giao tiếp của `Popen`](https://docs.python.org/3.12/library/subprocess.html#popen-objects).

Mẫu này chỉ giám sát một process con trực tiếp. Nó không thay thế trình quản lý dịch vụ, không giải quyết trường hợp supervisor bị kết thúc cưỡng bức, và không bảo đảm thu dọn process cháu nếu sau này người học tự thêm chúng. Việc giữ con cùng phiên terminal giúp minh bạch thao tác tương tác, không phải một cam kết cleanup tự động trong mọi trường hợp.

## 6. Đặt chính sách ở đúng tầng khi dùng máy chủ WSGI hoặc ASGI

### 6.1. Đừng để mã ứng dụng tranh quyền xử lý signal với máy chủ

Trong ứng dụng web, process chạy ứng dụng có thể do máy chủ WSGI/ASGI quản lý. Hãy tách:

| Tầng | Trách nhiệm điển hình |
| --- | --- |
| Bộ quản lý dịch vụ | Khởi tạo và theo dõi process cấp cao thuộc dịch vụ |
| Máy chủ ứng dụng hoặc master | Quản lý worker, kết nối và quy trình dừng của máy chủ |
| Mã ứng dụng | Hoàn tất hoặc hủy công việc, đóng tài nguyên qua hook vòng đời được hỗ trợ |

Không chép `signal.signal(...)` của ví dụ vào module được import bởi mọi worker. Việc thay handler có thể phá vỡ quy trình do máy chủ đang sở hữu. Tra tài liệu đúng máy chủ, đúng phiên bản và đúng worker class trước khi lựa chọn hook hay tín hiệu điều khiển.

Với một dịch vụ web giả định, shutdown có thể được phối hợp theo thứ tự: ngừng được cấp request mới, chờ request đang xử lý theo giới hạn, dừng tác vụ nền thuộc ứng dụng, rồi đóng tài nguyên. Chỉ báo “process còn sống” không chứng minh các bước này đang tiến triển. Những kết nối dài hoặc tác vụ nền có thể cần chính sách riêng chứ không dùng chung thời gian xử lý request ngắn.

### 6.2. Với asyncio, yêu cầu hủy vẫn cần được chờ

Trên Unix, `loop.add_signal_handler()` cho phép đăng ký callback với event loop từ main thread; callback được thực thi cùng các callback khác của loop. API này không được hỗ trợ trên Windows. Nếu máy chủ đã sở hữu loop và signal, hãy dùng cơ chế vòng đời của nó thay vì đăng ký chồng. Xem [Unix signals trong tài liệu event loop Python 3.12](https://docs.python.org/3.12/library/asyncio-eventloop.html#unix-signals).

Khi dừng task, `cancel()` là yêu cầu hủy, không phải chứng nhận task đã hoàn tất. Coroutine nên dùng `try/finally` cho cleanup; nếu bắt `CancelledError` thì thường phải phát sinh lại sau cleanup. `asyncio.wait_for()` có thể mất lâu hơn timeout được đặt vì còn chờ việc hủy hoàn tất. Bởi vậy, cần phân biệt timeout hợp tác của coroutine với hạn chót do lớp quản lý process áp dụng. Xem [hủy task và timeout trong Python 3.12](https://docs.python.org/3.12/library/asyncio-task.html#task-cancellation).

Đối với process con bất đồng bộ, `asyncio.subprocess.Process.wait()` không nhận tham số `timeout`; phải kết hợp cơ chế timeout riêng. Hủy coroutine đang chờ không mặc nhiên xác nhận process hệ điều hành đã dừng. Trách nhiệm yêu cầu dừng, chờ và thu output vẫn tồn tại. Xem [API process con của asyncio](https://docs.python.org/3.12/library/asyncio-subprocess.html#interacting-with-subprocesses).

## 7. Đối chiếu với trình quản lý dịch vụ mà không tạo cơ chế chạy dai dẳng

Trong một triển khai được chủ sở hữu phê duyệt, nên ưu tiên bộ quản lý vòng đời đã có thay vì nhân rộng supervisor tự viết. Bảng dưới đây giúp đọc cấu hình **systemd 255**; nó không phải hướng dẫn cài hoặc kích hoạt một dịch vụ. Bài học không yêu cầu thay đổi máy đang dùng.

| Thiết lập | Câu hỏi cần trả lời khi đọc cấu hình |
| --- | --- |
| `Restart=` | Lý do kết thúc nào cho phép hệ thống thử khởi động lại? |
| `RestartSec=` | Khoảng nghỉ giữa các lần thử có tránh vòng crash dồn dập không? |
| `TimeoutStopSec=` | Ứng dụng có đủ thời gian shutdown, và có hạn chót rõ ràng không? |
| `StartLimitIntervalSec=` cùng `StartLimitBurst=` | Có giới hạn số lần start trong cửa sổ xác định không? |
| `KillMode=` | Việc dừng bao phủ những process nào thực sự thuộc unit? |

Trong systemd 255, `Restart=on-failure` xét các dạng lỗi được tài liệu định nghĩa, không tương đương “restart sau mọi lần thoát”. Với dịch vụ không phải `oneshot`, một số signal như `SIGTERM` được coi là kết thúc sạch trong phép phân loại mặc định. Hành động stop do systemd thực hiện không bị `Restart=` biến thành một lần tự chạy lại. Các ngoại lệ và tùy chọn liên quan phải được đọc cùng nhau trong [tài liệu `systemd.service` 255](https://www.freedesktop.org/software/systemd/man/255/systemd.service.html#Restart=).

Giới hạn trong một cửa sổ thời gian không mặc nhiên là giới hạn tổng số lần chạy của cả bài thực hành. Các lần start thủ công cũng được tính; bộ đếm còn có vòng đời riêng. Với cửa sổ hữu hạn, đừng khẳng định “không bao giờ quá ba lần start” cho mọi thời điểm. Tài liệu còn mô tả giá trị `infinity` và việc bộ đếm được xóa khi unit được unload. Xem [giới hạn tần suất khởi động trong `systemd.unit` 255](https://www.freedesktop.org/software/systemd/man/255/systemd.unit.html#StartLimitIntervalSec=interval).

`KillMode=control-group` bao phủ các process còn lại trong control group của unit; `mixed` và `process` có phạm vi khác. Tài liệu không khuyến khích lựa chọn khiến process còn sống ngoài vòng đời quản lý của dịch vụ. Không thay đổi phạm vi này chỉ để làm quá trình dừng có vẻ nhanh hơn. Xem [chính sách kết thúc process của `systemd.kill` 255](https://www.freedesktop.org/software/systemd/man/255/systemd.kill.html#KillMode=).

Bài mẫu dùng bộ đếm tổng phiên và deadline ngay trong supervisor để thể hiện rõ ranh giới học tập. Không bổ sung cơ chế tự chạy khi khởi động máy, tự đăng ký lại hoặc bỏ qua lệnh dừng. Nếu vận hành thật cần một chính sách phục hồi dài hạn, chính sách đó phải minh bạch, được phê duyệt và vẫn chịu sự giám sát của chủ sở hữu hệ thống.

## 8. Quan sát đúng để không nhầm restart với sửa được lỗi

### 8.1. Ba loại trạng thái

- **Đang tồn tại:** process chưa kết thúc.
- **Sẵn sàng nhận việc:** quá trình khởi tạo đã hoàn tất và hiện có thể nhận công việc phù hợp.
- **Có tiến triển đúng:** công việc thực sự được xử lý trong giới hạn chấp nhận được.

Một process bị deadlock có thể vẫn tồn tại. Một process vừa restart có thể chưa sẵn sàng. Một dịch vụ trả lời được đường kiểm tra đơn giản có thể vẫn thất bại ở nghiệp vụ cần cơ sở dữ liệu. Không cho rằng cứ restart thành công là sự cố đã hết.

### 8.2. Ghi log theo vòng đời

Những trường nên có trong một thiết kế vận hành gồm: định danh phiên, thế hệ process, số lần start, lý do thoát, exit code hoặc signal được báo cáo, khoảng backoff, ngân sách còn lại và kết quả cleanup. Không ghi token, mật khẩu, toàn bộ biến môi trường hay dữ liệu request nhạy cảm chỉ để chẩn đoán restart.

Trên POSIX, `Popen.returncode` âm `-N` cho biết process bị kết thúc bởi signal `N`; khác với mã dương do chương trình trả về. Không trộn trực tiếp biểu diễn này với quy ước mã thoát của shell. Xem [thuộc tính `returncode`](https://docs.python.org/3.12/library/subprocess.html#subprocess.Popen.returncode).

Các chỉ số nên được xem cùng nhau:

| Chỉ số | Có thể cho biết |
| --- | --- |
| Số lần start và restart trong phiên | Ứng dụng có đang lặp lỗi không |
| Thời gian từ start đến sẵn sàng | Khởi tạo có đang chậm dần không |
| Thời gian drain và cleanup | Ngân sách shutdown có phù hợp không |
| Số lần phải kết thúc cưỡng bức | Đường dừng hợp tác có vấn đề không |
| Số công việc dở dang hoặc phải giao lại | Tác động nghiệp vụ của việc dừng |
| Số phiên chạm giới hạn restart | Có lỗi cần người xử lý thay vì thử tiếp không |

### 8.3. Đọc triệu chứng theo thứ tự

1. Xác định process đang xét có đúng thuộc phiên do mình quản lý không.
2. Xác định ứng dụng chưa tạo được process, crash sau khi tạo, hay vẫn sống nhưng bị kẹt.
3. Đọc lỗi gốc trước thông báo “đang restart”.
4. Đối chiếu cấu hình, môi trường ảo, đường dẫn làm việc và quyền truy cập cần thiết.
5. Kiểm tra ai thực sự sở hữu restart và ai nhận yêu cầu stop.
6. Kiểm tra lần cleanup trước đã được xác nhận chưa, rồi mới cân nhắc một lần thử mới được phép.

Nếu lỗi cấu hình lặp lại, tăng số lần restart thường chỉ làm tăng log và tải lên phụ thuộc. Nếu stop xong ứng dụng lại xuất hiện, trước hết tìm tầng quản lý vòng đời còn hoạt động thay vì tác động lên các process khác cùng tên.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dừng theo tên “Python” hoặc PID lưu từ phiên trước | Tên không thể hiện quyền sở hữu; PID có thể tái sử dụng, dẫn đến tác động nhầm công việc | Chỉ dùng đối tượng `Popen` của con do phiên hiện tại tạo; không nhận PID bên ngoài |
| Handler đóng pool, ghi log phức tạp hoặc chờ khóa | Handler có thể chạy khi mã đang ở trạng thái chưa thích hợp, làm dừng chậm hoặc gây lỗi tái nhập | Handler chỉ đặt cờ; vòng lặp chính ngừng nhận việc rồi cleanup theo thứ tự |
| Gọi `wait(timeout=3)` rồi kết luận con đã bị dừng | Timeout chỉ chấm dứt việc chờ, nên con có thể còn sống | Bắt `TimeoutExpired`, áp dụng chính sách dừng hữu hạn chỉ cho con sở hữu và chờ xác nhận kết thúc |
| Reset số lần lỗi ngay sau mỗi `Popen` thành công | Khởi tạo được process không chứng minh hoạt động ổn định; lỗi khởi động có thể lặp vô hạn | Giữ `starts` cho cả phiên; chỉ tạo thêm khi còn lượt, thời gian và chưa có yêu cầu dừng |
| Dùng một lần `sleep` dài cho backoff | Yêu cầu dừng bị bỏ chờ đến hết khoảng nghỉ | Chờ từng lát ngắn theo deadline như `pause()`, kiểm tra cờ trong lúc chờ và trước lần start tiếp |
| Chỉ `wait()` trong khi output nối vào `PIPE` không được đọc | Bộ đệm pipe đầy có thể làm con kẹt, khiến cha chờ một con không tiến triển | Với ví dụ này, giữ output kế thừa terminal; nếu cần thu output, thiết kế đọc đồng thời có giới hạn dung lượng và thời gian |

## Bài thực hành

Các bài tập sau chỉ yêu cầu đọc mã và suy luận với dữ kiện đã cho. Không thực thi ví dụ, gửi signal, sửa dịch vụ hệ thống hoặc tác động lên process đang chạy.

### Bài 1: Đếm số lần chạy

Một phiên giả định có `MAX_STARTS = 3`. Khác nhánh thành công của mẫu, cả ba process con đều trả `1`, không có yêu cầu dừng và không hết ngân sách thời gian. Hai khoảng backoff vẫn là 0,5 và 1 giây. Tính các giá trị sau:

- Có bao nhiêu lần start và restart?
- Sau lần thoát thứ ba có tiếp tục chờ để restart không?
- Tổng thời gian backoff là bao nhiêu?

### Bài 2: Dừng trong thời gian backoff

Thế hệ đầu đã thoát với `1`; supervisor đang ở thời gian chờ trước lần start thứ hai. Cờ `stop_requested` được đặt thành `True` trong khoảng chờ đó. Viết chuỗi chuyển trạng thái còn lại rồi trả lời:

- Phiên tiếp theo có được tạo không?
- Có cần gửi thêm yêu cầu dừng tới process con đã được thu nhận trước đó không?

### Bài 3: Con không dừng hợp tác

Giả định đang phân tích nhánh cleanup của một process con dùng một lần do supervisor sở hữu. Sau `terminate()`, con chưa kết thúc khi hết `GRACE_SECONDS = 3`. Sau bước `kill()`, con kết thúc trong ngân sách `REAP_SECONDS = 1`. Phân tích các quyết định sau:

- Có phải `wait(timeout=3)` đã tự thực hiện bước cưỡng bức không?
- Sau bước cưỡng bức còn phải xác nhận điều gì?
- Nếu lần chờ cuối cũng hết hạn, kết quả cần được báo ra sao?

### Bài 4: Thời gian shutdown không khớp

Ứng dụng giả định cần tối đa 1 giây ngừng nhận việc, 5 giây drain và 2 giây đóng tài nguyên. Lớp quản lý ngoài dự định chỉ dành 6 giây cho toàn bộ shutdown. Tính ngân sách và đề xuất cách sửa:

- Phần thiếu tối thiểu là bao nhiêu, chưa tính dự phòng?
- Nên thay đổi điều gì trước khi đưa cấu hình đó vào sử dụng?

### Bài 5: Trường hợp không nên thử lại

Process không mở được file cấu hình bắt buộc và luôn kết thúc với mã được ứng dụng quy ước là lỗi cấu hình, khác mã `1` được phép thử lại. Một người đề xuất cho phép restart không giới hạn để “tăng tính sẵn sàng”. Hãy viết quyết định chấp nhận hoặc bác bỏ kèm lý do, rồi lập một bản ghi sự cố gồm ít nhất bốn trường không nhạy cảm cần giữ cho người xử lý.

<details>
<summary>Đáp án gợi ý bài thực hành 1–5</summary>

1. **Ba start, hai restart.** Không có backoff sau lần thoát thứ ba. Tổng hai lần chờ là **1,5 giây**, chưa tính thời gian các con chạy và độ trễ lập lịch.
2. Chuỗi còn lại là **BACKOFF → quan sát yêu cầu dừng → kết thúc supervisor với mã 0**. Không tạo lần tiếp theo khi hàm chờ quan sát được cờ dừng. Process con trước đó đã kết thúc và được thu nhận, nên không có đối tượng đang sống cần dừng thêm ở nhánh này.
3. `wait(timeout=3)` chỉ chờ. Supervisor chủ động quyết định bước cưỡng bức sau khi hết hạn. Sau đó vẫn cần xác nhận trạng thái kết thúc; nếu không xác nhận được thì báo cleanup chưa hoàn tất, trả lỗi và không tạo con thay thế.
4. Các giai đoạn đã cần **8 giây**, thiếu tối thiểu **2 giây**, chưa kể dự phòng. Cần giảm công việc phải hoàn tất, rút ngắn các giai đoạn bằng thiết kế phù hợp hoặc tăng giới hạn ngoài theo yêu cầu đã được chấp nhận. Không chỉ đổi thông báo log thành “graceful”.
5. **Bác bỏ restart không giới hạn.** Cùng đầu vào sai sẽ tạo cùng lỗi và có thể gây vòng crash; mã lỗi này không thuộc nhóm được thử lại. Bản ghi có thể gồm `reason=config_missing`, `exit_code`, `start_count`, `cleanup_result` và phiên bản ứng dụng, không kèm bí mật cấu hình. Dừng ngay theo phân loại lỗi để người sở hữu sửa nguyên nhân.

</details>

## Câu hỏi tự kiểm tra

1. Một process còn bản ghi zombie khác process orphan ở điểm nào, và trách nhiệm của cha là gì?
2. Vì sao `terminate()` không mang cùng bảo đảm dừng hợp tác trên POSIX và Windows?
3. Vì sao deadline dùng `time.monotonic()` còn log vẫn có thể dùng giờ lịch?
4. Điều gì xảy ra nếu giả định `finally` luôn bảo vệ dữ liệu, kể cả khi process bị kết thúc cưỡng bức?
5. Vì sao `cancel()` một task asyncio không chứng minh process hệ điều hành mà nó chờ đã kết thúc?
6. Process vừa khởi động lại và còn sống có đủ để công bố ứng dụng sẵn sàng không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Zombie đã kết thúc nhưng còn chờ thu nhận trạng thái; orphan vẫn sống sau khi cha ban đầu kết thúc. Cha cần thu nhận con đã thoát, không gửi thêm signal cho zombie để thay việc chờ.
2. Trên POSIX, phương thức gửi `SIGTERM` mà ứng dụng có thể xử lý; trên Windows, nó gọi `TerminateProcess()`. Vì vậy, cơ chế shutdown phải được thiết kế và kiểm chứng riêng theo nền tảng.
3. Đồng hồ đơn điệu không lùi do chỉnh giờ hệ thống nên phù hợp đo thời gian còn lại. Giờ lịch giúp đối chiếu sự kiện với người vận hành, nhưng một lần chỉnh giờ không được kéo dài hoặc rút ngắn ngân sách một cách sai lệch.
4. Cleanup có thể không chạy khi bị kết thúc cưỡng bức hoặc mất máy. Dữ liệu cần transaction, idempotency hoặc giao thức phục hồi thích hợp, không chỉ dựa vào một khối `finally`.
5. `cancel()` yêu cầu hủy coroutine, không điều khiển hay thu nhận trạng thái process bên ngoài một cách tự động. Chủ sở hữu vẫn cần quy trình dừng và chờ process riêng, vì hai vòng đời khác nhau.
6. Không. Cần kiểm tra khởi tạo đã hoàn tất và ứng dụng thực sự có tiến triển đúng; process còn sống có thể đang kẹt hoặc chưa kết nối được phụ thuộc cần thiết.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định rõ supervisor nào sở hữu từng process và từng quyết định restart.
- [ ] Ví dụ chỉ nhận tham số cố định, giữ đối tượng `Popen` của con trực tiếp và không nhận PID bên ngoài.
- [ ] Handler chỉ đặt cờ; cleanup nằm trong luồng điều khiển bình thường.
- [ ] Có thứ tự ngừng nhận việc, xử lý phần dở dang và đóng tài nguyên đúng phụ thuộc.
- [ ] Deadline dùng đồng hồ đơn điệu; ngân sách shutdown ngoài đủ cho các giai đoạn đã cộng và dự phòng.
- [ ] Giới hạn tổng số start, khoảng backoff và thời gian phiên đều có giá trị hữu hạn rõ ràng.
- [ ] Yêu cầu dừng lúc backoff hoặc vừa tạo con đều dẫn tới dừng, không cho phép restart tiếp.
- [ ] Chỉ tạo con thay thế sau khi xác nhận con cũ đã kết thúc; cleanup chưa xác nhận phải báo lỗi.
- [ ] Phân biệt mã thoát, signal và lỗi khởi tạo; không thử lại lỗi cấu hình với cùng đầu vào.
- [ ] Output không tạo pipe bỏ không đọc; log không chứa bí mật và phân biệt sống, sẵn sàng, có tiến triển.
- [ ] Không cài tự khởi động, không tách nền và không điều khiển process hoặc dịch vụ thật trong bài thực hành.

## Kết luận

Quản lý vòng đời bắt đầu bằng quyền sở hữu rõ ràng: chỉ điều khiển đúng process được giao, giữ trạng thái và thu nhận kết quả kết thúc. Signal giúp chuyển sang quy trình dừng, còn ứng dụng phải tự tổ chức việc ngừng nhận việc, hoàn tất phần dở dang và đóng tài nguyên trong ngân sách.

Restart hữu ích khi có lỗi phù hợp để thử lại, nhưng phải có số lần hữu hạn, khoảng chờ, giới hạn thời gian và đường dừng luôn có hiệu lực. Một hệ thống đáng tin cậy cần biết khi nào nên phục hồi, khi nào nên dừng và khi nào chưa đủ bằng chứng để báo rằng cleanup đã thành công.

## Tài liệu tham khảo

- [Python 3.12: `subprocess`](https://docs.python.org/3.12/library/subprocess.html): tra cứu `Popen`, `poll()`, `wait()`, mã trả về, pipe và khác biệt `terminate()`/`kill()` giữa các nền tảng.
- [Python 3.12: `signal`](https://docs.python.org/3.12/library/signal.html): tra cứu thời điểm handler Python chạy, giới hạn main thread và ý nghĩa signal.
- [Python 3.12: `time`](https://docs.python.org/3.12/library/time.html): tra cứu `monotonic()` để thiết kế deadline không phụ thuộc thay đổi giờ lịch.
- [Python 3.12: asyncio Tasks](https://docs.python.org/3.12/library/asyncio-task.html): tra cứu yêu cầu hủy, `CancelledError` và hành vi chờ hủy khi dùng timeout.
- [systemd 255: `systemd.service`](https://www.freedesktop.org/software/systemd/man/255/systemd.service.html): đối chiếu phân loại `Restart=`, thời gian chờ và ngân sách stop; đây không phải chỉ dẫn cài dịch vụ trong bài.
