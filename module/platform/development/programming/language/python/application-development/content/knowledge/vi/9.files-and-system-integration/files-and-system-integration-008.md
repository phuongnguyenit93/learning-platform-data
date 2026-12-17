# Quản lý timeout, mã thoát và đầu ra của tiến trình con

> **Trọng tâm bài học:** Kiểm soát tiến trình con qua ba hợp đồng rõ ràng: thời gian chờ, mã thoát được chấp nhận và cách thu đầu ra. **Nguyên tắc cốt lõi:** Phân biệt lỗi khởi chạy, lỗi mã thoát và timeout; luôn thu hồi tiến trình thuộc quyền quản lý trước khi kết luận kết quả tác vụ.

## Mục tiêu học tập

- Phân biệt lỗi khởi chạy, mã thoát không hợp lệ và timeout qua kiểu ngoại lệ hoặc trạng thái trả về.
- Cấu hình `subprocess.run()` bằng danh sách đối số, giới hạn thời gian và chính sách mã thoát phù hợp công cụ.
- Thiết kế nhánh cleanup cho `Popen.communicate()` khi vượt thời gian, đồng thời nhận diện giới hạn quản lý tiến trình cháu.
- Chọn giữa thu vào bộ nhớ, gộp luồng và chuyển hướng ra tệp theo dung lượng, mục đích sử dụng đầu ra.
- Kiểm chứng các nhánh thành công, lỗi và dữ liệu biên bằng tiến trình Python mô phỏng có kết quả mong đợi cụ thể.

Một ứng dụng Python thường phải gọi chương trình bên ngoài: chuyển đổi tài liệu, nén tệp, chạy công cụ kiểm tra, sao lưu dữ liệu hoặc thực thi một tác vụ xử lý ảnh. Gọi được chương trình mới chỉ là bước đầu. Ứng dụng còn phải biết tác vụ được phép chạy bao lâu, kết quả nào được coi là thành công, đầu ra được đọc ở đâu và tài nguyên nào cần dọn khi tác vụ thất bại.

Nếu bỏ qua những câu hỏi này, một lệnh bị treo có thể giữ mãi worker của dịch vụ web; một lệnh thoát lỗi có thể bị báo thành công; một luồng log lớn có thể làm đầy bộ nhớ. Bài học này xây dựng cách quản lý tiến trình con bằng `subprocess`, từ lệnh ngắn dùng `run()` đến tình huống cần điều khiển vòng đời bằng `Popen`.

## 1. Xác định hợp đồng trước khi chạy lệnh

Trước khi tích hợp một công cụ dòng lệnh vào ứng dụng, hãy xác định ít nhất các điểm sau:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Đầu vào | Đường dẫn chương trình nào? Danh sách đối số nào? Có cần dữ liệu qua `stdin` không? |
| Thư mục và môi trường | Lệnh cần chạy trong thư mục nào? Cần những biến môi trường nào? |
| Thời gian | Tác vụ được chạy tối đa bao lâu? Khi hết thời gian có cần dừng cả cây tiến trình không? |
| Thành công | Chỉ mã `0` hay một tập mã được chấp nhận? Có phải kiểm tra thêm tệp kết quả không? |
| Đầu ra | `stdout` là dữ liệu hay log? `stderr` chứa gì? Dung lượng tối đa dự kiến là bao nhiêu? |
| Thất bại | Lỗi khởi chạy, mã thoát lỗi và timeout được báo khác nhau như thế nào? |
| Dọn dẹp | Ai chờ thu hồi tiến trình? Ai xóa tệp tạm, đóng luồng và giữ log chẩn đoán? |

Một vòng đời đơn giản có dạng:

```mermaid
flowchart TD
    A["Chuẩn bị đối số và ngân sách"] --> B["Khởi chạy tiến trình"]
    B -->|Không khởi chạy được| C["Báo lỗi hệ điều hành"]
    B -->|Đã tạo tiến trình| D["Chờ và xử lý đầu ra"]
    D -->|Kết thúc| E["Đọc mã thoát theo hợp đồng"]
    D -->|Hết thời gian| F["Dừng và thu hồi tiến trình thuộc quyền quản lý"]
    E -->|Mã được chấp nhận| G["Kiểm tra dữ liệu hoặc tệp kết quả"]
    E -->|Mã không hợp lệ| H["Báo lỗi tác vụ và giữ chẩn đoán"]
    F --> I["Báo timeout và kiểm tra tác dụng phụ"]
    G -->|Đạt hợp đồng| J["Trả kết quả nghiệp vụ"]
    G -->|Không hợp lệ| H
```

Không nên gộp ba trường hợp sau thành một thông báo “lệnh lỗi”:

- **Không tạo được tiến trình:** ví dụ không tìm thấy chương trình hoặc thiếu quyền thực thi.
- **Tiến trình đã chạy và trả mã không được chấp nhận:** có thể do dữ liệu đầu vào sai hoặc công cụ bị lỗi.
- **Tiến trình vượt thời gian chờ:** chưa chắc tác vụ không làm gì; có thể nó đã ghi một phần dữ liệu trước khi bị dừng.

Để gọi trực tiếp chương trình, truyền danh sách đối số và giữ `shell=False`, là giá trị mặc định. Cách này tránh việc shell diễn giải ký tự đặc biệt trong đối số. Tuy nhiên, nó không thay thế kiểm tra đầu vào: đối số bắt đầu bằng `-`, đường dẫn ngoài vùng cho phép hoặc tùy chọn nguy hiểm vẫn có ý nghĩa đối với chính chương trình được gọi.

## 2. Điểm xuất phát an toàn với `subprocess.run()`

Với một lệnh hữu hạn, đầu ra nhỏ và không cần giao tiếp tương tác, `run()` thường là lựa chọn đầu tiên. Hàm này khởi chạy, chờ tiến trình kết thúc và trả về `CompletedProcess`.

Ví dụ sau dùng chính trình thông dịch Python đang chạy ứng dụng, nên không phụ thuộc việc máy có lệnh `python` trong `PATH` hay không:

```python
import subprocess
import sys

command = [
    sys.executable,
    "-c",
    "import sys; print('result=42'); "
    "print('diagnostic: completed', file=sys.stderr)",
]

result = subprocess.run(
    command,
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
    timeout=3,
    check=True,
)

print("Mã thoát:", result.returncode)
print("Dữ liệu:", result.stdout.strip())
print("Chẩn đoán:", result.stderr.strip())
```

Các lựa chọn trong ví dụ có vai trò riêng:

- `stdin=DEVNULL` cung cấp đầu vào rỗng. Một công cụ vô tình chờ nhập từ bàn phím sẽ gặp kết thúc đầu vào thay vì giữ tác vụ chờ người dùng. Điều này không bảo đảm công cụ sẽ kết thúc thành công.
- `capture_output=True` thu riêng `stdout` và `stderr` bằng hai pipe. Kết quả được giữ trong bộ nhớ.
- `text=True` bật chế độ văn bản. `encoding="utf-8"` làm rõ cách giải mã thay vì phụ thuộc cấu hình hệ thống.
- `errors="replace"` ưu tiên lấy được log kể cả khi có byte không hợp lệ. Nếu đầu ra là dữ liệu cần kiểm chứng nghiêm ngặt, nên dùng chế độ byte hoặc giải mã nghiêm ngặt thay vì âm thầm thay ký tự.
- `timeout=3` đặt giới hạn chờ tính bằng giây.
- `check=True` yêu cầu phát sinh ngoại lệ nếu mã thoát khác `0`.

`CompletedProcess` có các thuộc tính thường dùng:

```text
args        Lệnh và các đối số đã truyền
returncode  Mã kết thúc
stdout      Đầu ra chuẩn, nếu đã thu
stderr      Đầu ra lỗi, nếu đã thu riêng
```

Không thu luồng nào thì thuộc tính tương ứng thường là `None`, không phải chuỗi rỗng. Khi có thu một luồng nhưng chương trình không ghi gì, kết quả thường là `""` trong chế độ văn bản hoặc `b""` trong chế độ byte.

Nếu cần gửi dữ liệu đầu vào nhỏ, dùng `input` thay cho việc tự mở và ghi `stdin`:

```python
result = subprocess.run(
    [sys.executable, "-c", "import sys; print(sys.stdin.read().upper())"],
    input="xin chao",
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=3,
    check=True,
)
```

Không truyền đồng thời `input=...` và `stdin=...` cho `run()`. Trong chế độ văn bản, `input` là chuỗi; trong chế độ nhị phân, đó là dữ liệu byte.

## 3. Diễn giải mã thoát theo đúng công cụ

### 3.1. Mã thoát không phải nội dung thông báo

Quy ước thông dụng là `0` biểu thị thành công và mã dương biểu thị một trạng thái khác. Tuy nhiên, ý nghĩa chính xác do công cụ quy định. Chẳng hạn, công cụ tìm kiếm có thể dùng một mã để biểu thị “không có kết quả”, không phải sự cố vận hành.

Với tiến trình được gọi trực tiếp trên POSIX, `returncode` âm `-N` cho biết tiến trình kết thúc do tín hiệu số `N`. Không áp dụng cách giải thích này cho mọi hệ điều hành. Cũng không nên đồng nhất nó với cách shell có thể biểu diễn trạng thái do tín hiệu bằng một mã dương.

Hai suy luận sau đều sai:

```python
# Sai: nhiều chương trình ghi cảnh báo hoặc tiến độ vào stderr khi thành công.
if result.stderr:
    print("Thất bại")

# Sai: một chương trình có thể in dữ liệu rồi mới thoát lỗi.
if result.stdout:
    print("Thành công")
```

Hãy đọc mã thoát theo tài liệu của chương trình, rồi kiểm tra các điều kiện đầu ra mà ứng dụng thực sự cần. Mã `0` có thể chưa đủ nếu ứng dụng còn yêu cầu một tệp kết quả hợp lệ, không rỗng và đúng định dạng.

### 3.2. Dùng `check=True` khi chỉ chấp nhận mã `0`

```python
import subprocess
import sys

try:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; print('invalid input', file=sys.stderr); sys.exit(2)",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=3,
        check=True,
    )
except subprocess.CalledProcessError as exc:
    print("Lệnh đã chạy nhưng trả mã:", exc.returncode)
    print("Chẩn đoán:", exc.stderr)
```

`CalledProcessError` giữ mã thoát, lệnh và phần đầu ra đã thu. Với cấu hình văn bản ở trên, `exc.stdout` và `exc.stderr` là chuỗi nếu luồng tương ứng đã được thu. `exc.output` là tên khác của đầu ra chuẩn.

Nếu bỏ `check=True`, `run()` mặc định không phát sinh `CalledProcessError` chỉ vì mã thoát khác `0`. Có thể kiểm tra muộn hơn bằng:

```python
result.check_returncode()
```

Lệnh này cũng chỉ chấp nhận mã `0`.

### 3.3. Chấp nhận một tập mã có chủ đích

Giả sử hợp đồng của một công cụ quy định:

- `0`: có dữ liệu;
- `1`: không có dữ liệu;
- các mã khác: lỗi thực thi tác vụ.

Có thể mô phỏng tình huống không có dữ liệu bằng một tiến trình Python:

```python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "import sys; sys.exit(1)"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=3,
    check=False,
)

if result.returncode not in {0, 1}:
    raise subprocess.CalledProcessError(
        result.returncode,
        result.args,
        output=result.stdout,
        stderr=result.stderr,
    )

if result.returncode == 1:
    print("Không có dữ liệu phù hợp")
else:
    print("Xử lý dữ liệu:", result.stdout)
```

Tập `{0, 1}` ở đây là giả định của ví dụ, không phải quy tắc chung cho mọi chương trình. Không nên xử lý tất cả mã khác `0` thành danh sách kết quả rỗng; cách đó che cả lỗi thiếu quyền, lỗi kết nối và dữ liệu hỏng.

### 3.4. Phân biệt lỗi khởi chạy

`FileNotFoundError`, `PermissionError` và một số `OSError` khác xuất hiện khi hệ điều hành không khởi chạy được chương trình. Trong tình huống này, không có mã thoát để đọc từ một `CompletedProcess`.

Đặc biệt, nếu dùng shell, chương trình shell có thể khởi chạy thành công rồi tự báo “không tìm thấy lệnh” bằng mã thoát của nó. Đó là một lý do nữa để tránh thêm `shell=True` khi không cần.

## 4. Timeout là một nhánh nghiệp vụ riêng

### 4.1. `run(timeout=...)` làm gì?

Khi hết thời gian chờ, `run()` dừng tiến trình trực tiếp mà nó quản lý, chờ thu hồi tiến trình đó rồi phát sinh `TimeoutExpired`. Khác với `Popen.communicate(timeout=...)`, với `run()` không cần tự gọi `kill()` cho tiến trình trực tiếp trong nhánh bắt ngoại lệ.

Tuy vậy, cần hiểu giới hạn:

- Thời gian khởi tạo tiến trình trên một số nền tảng không thể bị ngắt ngay bằng timeout. Vì vậy tổng thời gian gọi hàm không phải một cam kết chính xác tuyệt đối đến từng mili giây.
- Dừng và thu hồi cũng tốn thời gian.
- Timeout không tự động quản lý mọi tiến trình cháu do công cụ tạo ra.
- Việc bị dừng không hoàn tác tệp đã ghi, thư đã gửi hay dữ liệu đã cập nhật.

### 4.2. Giữ phần đầu ra chẩn đoán khi hết thời gian

Có thể dùng đoạn mã độc lập sau để quan sát một tác vụ vượt thời gian:

```python
import subprocess
import sys


def diagnostic_text(value):
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


try:
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import time; print('started', flush=True); time.sleep(5)",
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=0.5,
        check=True,
    )
except subprocess.TimeoutExpired as exc:
    print(f"Tác vụ vượt giới hạn {exc.timeout} giây")
    print("stdout đã thu:", diagnostic_text(exc.stdout))
    print("stderr đã thu:", diagnostic_text(exc.stderr))
```

Điểm dễ nhầm: đầu ra trong `TimeoutExpired` có thể là **byte ngay cả khi đã yêu cầu chế độ văn bản**. Nếu chưa thu được gì, giá trị cũng có thể là `None`. Vì vậy hàm chuyển đổi chẩn đoán nên xử lý các trường hợp này, thay vì gọi `.strip()` hoặc `.decode()` một cách vô điều kiện.

Phần đầu ra trong ngoại lệ là dữ liệu đã thu được, không phải cam kết rằng đã có toàn bộ log của tác vụ. Dữ liệu vẫn còn trong bộ đệm của chương trình con có thể chưa được ghi ra. `flush=True` trong ví dụ làm cho thông báo bắt đầu được đẩy ra sớm; nó không bảo đảm tiến trình sẽ được hệ điều hành lập lịch kịp trước mọi giới hạn thời gian rất ngắn.

### 4.3. Chọn giới hạn theo ngân sách của ứng dụng

Không nên dùng cùng một con số cho mọi tác vụ. Một lệnh đọc metadata có thể có giới hạn ngắn; một tác vụ chuyển đổi tài liệu lớn cần ngân sách khác.

Nếu một công việc gọi ba lệnh, đặt mỗi lệnh timeout bằng toàn bộ ngân sách sẽ cho phép tổng thời gian vượt xa dự định. Có thể tính thời gian còn lại bằng đồng hồ đơn điệu:

```python
import subprocess
import time


def run_with_budget(commands, total_seconds):
    deadline = time.monotonic() + total_seconds
    results = []

    for command in commands:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Đã hết ngân sách trước khi chạy lệnh tiếp theo")

        results.append(
            subprocess.run(
                command,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=remaining,
                check=True,
            )
        )

    return results
```

Ở đây `TimeoutError` biểu thị ngân sách đã hết trước một lần khởi chạy, còn `subprocess.TimeoutExpired` biểu thị một lệnh đã chạy quá giới hạn được giao. Cả hai cần được lớp gọi xử lý. Đồng hồ `monotonic()` phù hợp cho khoảng thời gian vì không phụ thuộc việc người dùng chỉnh giờ hệ thống.

Đây vẫn không phải cơ chế deadline thời gian thực tuyệt đối. Nếu yêu cầu là ngắt cả cây tác vụ trong một hạn cứng của hạ tầng, cần phối hợp với bộ quản lý job hoặc cơ chế cô lập của nền tảng triển khai.

Trước khi thử lại sau timeout, hãy kiểm tra tính lặp an toàn của tác vụ. Ví dụ, chuyển đổi vào một tệp tạm riêng thường dễ kiểm soát hơn một lệnh trực tiếp ghi đè sản phẩm đang phục vụ. Với tác vụ có tác dụng phụ, nên dùng mã công việc, khóa chống trùng hoặc cơ chế kiểm tra trạng thái trước khi chạy lại.

## 5. Khi dùng `Popen`, phải tự hoàn tất vòng đời

Dùng `Popen` khi cần giữ đối tượng tiến trình, phối hợp nhiều bước hoặc áp dụng chính sách dừng mềm rồi dừng cưỡng bức. Đổi lại, ứng dụng phải chịu trách nhiệm chờ và thu hồi tiến trình ở mọi nhánh liên quan.

### 5.1. `communicate()` và cleanup sau timeout

`communicate()` có thể gửi dữ liệu vào `stdin`, đọc các pipe đầu ra và chờ tiến trình kết thúc. Nó tránh việc ứng dụng chỉ đọc một pipe trong khi pipe kia bị đầy.

Khác biệt quan trọng: `Popen.communicate(timeout=...)` phát sinh `TimeoutExpired` nhưng **không tự dừng tiến trình**.

```python
import subprocess
import sys

command = [
    sys.executable,
    "-c",
    "import time; print('working', flush=True); time.sleep(5)",
]

timed_out = False

with subprocess.Popen(
    command,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
    errors="replace",
) as process:
    try:
        stdout, stderr = process.communicate(timeout=0.5)
    except subprocess.TimeoutExpired:
        timed_out = True
        process.kill()
        stdout, stderr = process.communicate()

    returncode = process.returncode

if timed_out:
    print("Tác vụ hết thời gian; đầu ra chẩn đoán:", stdout, stderr)
elif returncode != 0:
    raise subprocess.CalledProcessError(
        returncode,
        command,
        output=stdout,
        stderr=stderr,
    )
else:
    print(stdout)
```

Sau khi dừng tiến trình, lần gọi `communicate()` tiếp theo vừa đọc phần còn lại vừa chờ thu hồi. Khi tiếp tục `communicate()` sau timeout, không nối thêm `exc.output` vào kết quả trả về: có thể lặp lại dữ liệu đã được phương thức giữ trong bộ đệm.

Cờ `timed_out` giữ lại nguyên nhân tác vụ thất bại. Mã kết thúc sau `kill()` chỉ cho biết trạng thái cuối cùng của tiến trình, không thay thế việc báo rằng tác vụ đã vượt hạn.

Ví dụ này giả định tiến trình trực tiếp không để tiến trình cháu giữ các đầu ghi pipe. Nếu còn một tiến trình khác giữ pipe mở, lần đọc để chờ EOF có thể vẫn chờ lâu. Trong hệ thống chạy công cụ có khả năng tạo tiến trình cháu, cần chính sách quản lý cả cây tiến trình, không chỉ sao chép mẫu này rồi coi cleanup là đã có giới hạn tuyệt đối.

### 5.2. Cho cơ hội kết thúc mềm

Nếu công cụ hỗ trợ dừng có kiểm soát, có thể dành một khoảng ngắn để nó đóng tệp hoặc giải phóng tài nguyên:

```python
try:
    stdout, stderr = process.communicate(timeout=work_timeout)
except subprocess.TimeoutExpired:
    process.terminate()
    try:
        stdout, stderr = process.communicate(timeout=grace_period)
    except subprocess.TimeoutExpired:
        process.kill()
        stdout, stderr = process.communicate()
```

Đoạn trên là phần xử lý bên trong một vòng đời `Popen`, với `process`, `work_timeout` và `grace_period` đã được thiết lập. Lớp gọi vẫn phải ghi nhận timeout, dù tiến trình kết thúc với mã `0` trong thời gian chờ dừng.

Trên POSIX, `terminate()` thường gửi `SIGTERM`, còn `kill()` gửi `SIGKILL`. Trên Windows, không nên hiểu `terminate()` là một yêu cầu mềm tương đương `SIGTERM`; hai phương thức không cung cấp cùng sự phân biệt mềm/cứng như trên POSIX. Nếu cần tắt mềm trên Windows, phải dùng giao thức hoặc cơ chế mà ứng dụng con và nền tảng thực sự hỗ trợ.

### 5.3. Phạm vi dừng: tiến trình hay cả cây?

Một công cụ có thể gọi chương trình phụ trợ. Dừng tiến trình cha không có nghĩa mọi tiến trình con cháu đều đã dừng.

- Trên POSIX, có thể thiết kế nhóm tiến trình hoặc phiên riêng, rồi gửi tín hiệu cho đúng nhóm do ứng dụng tạo. `start_new_session=True` là một thành phần hỗ trợ cách tổ chức này, không tự nó tạo chính sách timeout cho cả cây.
- Trên Windows, thường cần cơ chế quản lý cây tiến trình của hệ điều hành hoặc bộ điều phối job phù hợp.
- Trong môi trường worker, container hay dịch vụ quản lý, nên tận dụng phạm vi tài nguyên và cơ chế hủy tác vụ mà hạ tầng cung cấp.

Không giải quyết bằng cách tìm theo tên tiến trình rồi dừng hàng loạt; có thể làm ảnh hưởng tác vụ khác. Hãy xác định phạm vi sở hữu ngay khi tạo tác vụ và thử chính sách hủy trên đúng nền tảng triển khai.

## 6. Chọn chiến lược đầu ra theo dung lượng và mục đích

### 6.1. Thu riêng, gộp hay chuyển hướng?

| Nhu cầu | Cấu hình gợi ý | Đánh đổi |
|---|---|---|
| Dữ liệu và log nhỏ, cần phân biệt | `capture_output=True` | Dễ dùng nhưng giữ toàn bộ trong RAM |
| Một log chung để đọc thủ công | `stdout=PIPE, stderr=STDOUT` | Không còn phân biệt nguồn của từng dòng |
| Log lớn cần giữ lại | Chuyển hướng đến tệp | Cần quản lý dung lượng đĩa và thời hạn lưu |
| Không cần đầu ra | `stdout=DEVNULL`, có thể cả `stderr=DEVNULL` | Mất dữ liệu chẩn đoán nếu bỏ cả hai |
| Xem trực tiếp trong terminal | Để luồng kế thừa mặc định | Không có bản sao trong `CompletedProcess` |

Ví dụ gộp hai luồng:

```python
result = subprocess.run(
    command,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    encoding="utf-8",
    errors="replace",
    timeout=3,
    check=False,
)

combined_log = result.stdout
assert result.stderr is None
```

Không dùng đồng thời `capture_output=True` với `stdout=...` hoặc `stderr=...`; phải chọn một cách cấu hình.

Khi thu riêng hai luồng, không thể ghép tất cả `stdout` rồi tất cả `stderr` để khôi phục thứ tự thời gian ban đầu. Khi gộp, thứ tự quan sát vẫn chịu ảnh hưởng của bộ đệm và thời điểm chương trình con thực sự ghi dữ liệu, không phải thứ tự tuyệt đối của các sự kiện nghiệp vụ.

### 6.2. Tránh deadlock do pipe đầy

Hai mẫu dễ gặp vấn đề:

```python
# Nguy hiểm nếu đầu ra đủ lớn để làm đầy pipe.
process = subprocess.Popen(command, stdout=subprocess.PIPE)
process.wait()
output = process.stdout.read()
```

```python
# Nguy hiểm nếu stderr đầy trong lúc chương trình cha đang chờ stdout kết thúc.
process = subprocess.Popen(
    command,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
output = process.stdout.read()
errors = process.stderr.read()
```

Pipe có dung lượng hữu hạn. Nếu chương trình con bị chặn vì không thể ghi thêm, còn chương trình cha đang chờ nó kết thúc hoặc chờ EOF ở luồng khác, cả hai có thể không tiến lên được.

Với đầu ra hữu hạn và nhỏ, dùng `run()` hoặc `communicate()`. Nếu cần truyền log trực tiếp mà vẫn giữ hai luồng, phải đọc đồng thời bằng cơ chế phù hợp như luồng đọc riêng hoặc API bất đồng bộ. Không nên tự xây một vòng lặp chỉ đọc `stdout.readline()` rồi cho rằng timeout luôn được kiểm tra: thao tác đọc có thể đang chặn, và tiến trình con có thể không ghi ký tự xuống dòng.

### 6.3. Log lớn: ghi ra tệp, chỉ đọc phần đuôi

`capture_output=True` không có giới hạn dung lượng tự động. Cắt chuỗi sau khi `run()` trả về chỉ giảm lượng hiển thị, không giảm đỉnh bộ nhớ đã dùng để thu log.

Ví dụ dưới đây chuyển hướng log vào tệp nhị phân tạm, tránh pipe và chỉ đọc tối đa một đoạn cuối để chẩn đoán:

```python
from pathlib import Path
import subprocess
import sys
import tempfile


def read_tail(path, max_bytes=4096):
    with path.open("rb") as stream:
        stream.seek(0, 2)
        size = stream.tell()
        stream.seek(max(0, size - max_bytes))
        return stream.read(max_bytes).decode("utf-8", errors="replace")


command = [
    sys.executable,
    "-c",
    "import sys; print('output data'); print('job log', file=sys.stderr)",
]

with tempfile.TemporaryDirectory(prefix="app-job-") as directory:
    root = Path(directory)
    stdout_path = root / "stdout.log"
    stderr_path = root / "stderr.log"
    timed_out = False
    result = None

    with stdout_path.open("wb") as stdout_file, stderr_path.open("wb") as stderr_file:
        try:
            result = subprocess.run(
                command,
                stdin=subprocess.DEVNULL,
                stdout=stdout_file,
                stderr=stderr_file,
                timeout=3,
                check=False,
            )
        except subprocess.TimeoutExpired:
            timed_out = True

    stdout_tail = read_tail(stdout_path)
    stderr_tail = read_tail(stderr_path)

    if timed_out:
        print("Hết thời gian:", stderr_tail)
    elif result.returncode != 0:
        print("Mã thoát:", result.returncode)
        print("Chẩn đoán:", stderr_tail)
    else:
        print("Hoàn thành:", stdout_tail)
```

Do đầu ra được chuyển hướng vào tệp, `result.stdout` và `result.stderr` không chứa nội dung log. Phần đuôi byte có thể bắt đầu giữa một ký tự UTF-8; `errors="replace"` phù hợp cho bản chẩn đoán này, không phù hợp để phân tích dữ liệu chính xác.

Thư mục tạm sẽ bị xóa khi ra khỏi khối. Nếu cần giữ log, hãy sao chép hoặc đưa tệp vào nơi lưu trữ được phép trước thời điểm đó. Không trả đường dẫn của tệp tạm đã xóa cho lớp gọi.

Ghi ra tệp đổi rủi ro đầy RAM thành rủi ro đầy đĩa. Hệ thống thực tế còn cần hạn mức, kiểm soát số job đồng thời và chính sách lưu/xóa log. Timeout giới hạn thời gian, không phải giới hạn dung lượng: một chương trình có thể ghi rất nhiều dữ liệu trong thời gian ngắn.

### 6.4. Đừng để giải mã hoặc parse che mất lỗi chính

Nếu công cụ trả JSON, hãy kiểm tra trạng thái thành công trước khi parse kết quả, trừ khi hợp đồng của công cụ định nghĩa rõ JSON cho cả trạng thái lỗi. Nếu không, một lỗi quyền truy cập được in bằng văn bản có thể bị báo nhầm thành lỗi cú pháp JSON.

Với dữ liệu nhị phân như ảnh hoặc tệp nén, không bật `text=True`. Với văn bản có yêu cầu chính xác, nên thu byte rồi giải mã theo hợp đồng của công cụ. Cần tách ba loại lỗi: công cụ thực thi thất bại, dữ liệu không giải mã được và dữ liệu không đúng cấu trúc ứng dụng mong đợi.

## 7. Đóng gói thành một ranh giới tích hợp cho ứng dụng

Không nên để mỗi route web hoặc mỗi job tự bắt ngoại lệ theo một cách khác nhau. Một hàm tích hợp nhỏ có thể chuẩn hóa ba nhánh lỗi, trong khi giữ chính sách timeout và tập mã chấp nhận ở nơi gọi.

Ví dụ sau dành cho công cụ có **đầu ra văn bản nhỏ**, chạy trực tiếp, không cần quản lý cây tiến trình. Đây không phải bộ chạy lệnh tổng quát cho mọi loại workload.

```python
from dataclasses import dataclass
import subprocess
from typing import Sequence


@dataclass(frozen=True)
class ToolResult:
    returncode: int
    stdout: str
    stderr: str


class ToolError(RuntimeError):
    def __init__(
        self,
        kind: str,
        *,
        returncode=None,
        stdout="",
        stderr="",
    ):
        super().__init__(f"Tool execution failed: {kind}")
        self.kind = kind
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def as_text(value):
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def execute_tool(
    args: Sequence[str],
    *,
    timeout: float,
    allowed_codes=frozenset({0}),
) -> ToolResult:
    if isinstance(args, (str, bytes)) or not args:
        raise ValueError("args phải là danh sách đối số không rỗng")
    if timeout <= 0:
        raise ValueError("timeout phải lớn hơn 0")
    if not allowed_codes:
        raise ValueError("Cần ít nhất một mã thoát được chấp nhận")

    try:
        completed = subprocess.run(
            list(args),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ToolError(
            "timeout",
            stdout=as_text(exc.stdout),
            stderr=as_text(exc.stderr),
        ) from exc
    except OSError as exc:
        raise ToolError("start_failed") from exc

    if completed.returncode not in allowed_codes:
        raise ToolError(
            "exit_code",
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )

    return ToolResult(
        completed.returncode,
        completed.stdout,
        completed.stderr,
    )
```

Lớp gọi có thể quyết định:

- `start_failed`: đánh dấu vấn đề cấu hình hoặc môi trường triển khai; kiểm tra nguyên nhân gốc từ chuỗi ngoại lệ.
- `exit_code`: dùng hợp đồng riêng của công cụ để phân loại lỗi đầu vào, lỗi hệ thống hay tình trạng có thể thử lại.
- `timeout`: ghi nhận đã vượt ngân sách, kiểm tra kết quả dở dang và chỉ thử lại nếu chính sách nghiệp vụ cho phép.

Không trả nguyên văn toàn bộ lệnh hoặc `stderr` cho người dùng cuối. Chúng có thể chứa token, địa chỉ nội bộ, đường dẫn tệp hay dữ liệu người dùng. Có thể lưu thông tin chẩn đoán đã che dữ liệu nhạy cảm trong log được kiểm soát quyền truy cập, còn phản hồi công khai chỉ gồm mã công việc và thông báo phù hợp.

Khi đưa vào dịch vụ WSGI hoặc ASGI, cần xét cả tải đồng thời. Timeout giúp giới hạn một tác vụ nhưng không ngăn hàng trăm yêu cầu cùng sinh hàng trăm tiến trình. Hãy giới hạn số tác vụ đồng thời, dùng hàng đợi cho việc dài và thống nhất ngân sách giữa request, worker và lệnh bên ngoài.

Trong hàm `async def`, gọi trực tiếp `subprocess.run()` sẽ chặn event loop. Nếu chọn API tiến trình của `asyncio` hoặc chuyển việc sang worker khác, vẫn phải thiết kế xử lý hủy, timeout, thu đầu ra và cleanup; việc hủy coroutine không tự bảo đảm tiến trình hệ điều hành đã dừng.

## 8. Kiểm thử các nhánh lỗi một cách có chủ đích

Các lệnh thử dưới đây dùng `sys.executable`, tránh phụ thuộc công cụ ngoài máy. Không cần gây treo vô hạn để thử timeout; một tác vụ ngủ hữu hạn dài hơn giới hạn là đủ.

| Kịch bản | Mã nguồn truyền qua `-c` | Điều cần xác nhận |
|---|---|---|
| Thành công có dữ liệu | `print('ok')` | Mã `0`, đọc được `stdout` |
| Thành công có chẩn đoán | `import sys; print('warning', file=sys.stderr)` | Không báo lỗi chỉ vì có `stderr` |
| Thoát lỗi | `import sys; print('bad', file=sys.stderr); sys.exit(2)` | Giữ được mã `2` và chẩn đoán |
| Không có dữ liệu nhưng hợp lệ | `import sys; sys.exit(1)` | Chỉ chấp nhận `1` khi hợp đồng cho phép |
| Vượt thời gian | `import time; print('start', flush=True); time.sleep(5)` | Báo timeout với giới hạn ngắn hơn `5` giây |
| Cả hai luồng đều lớn | `import os; os.write(1, b'x' * 200000); os.write(2, b'y' * 200000)` | Không mắc kẹt do đợi/đọc pipe sai thứ tự |
| Byte không phải UTF-8 | `import os; os.write(1, bytes([255]))` | Chính sách giải mã hoạt động như đã chọn |

Ngoài kiểm thử tích hợp với tiến trình thật, có thể dùng mock ở tầng ứng dụng để kiểm tra cách ánh xạ `ToolError` thành trạng thái job hoặc phản hồi cho người dùng. Mock không thay thế kiểm thử vòng đời: deadlock, bộ đệm, tín hiệu và quản lý tiến trình con cháu cần được xác minh trên môi trường thực tế phù hợp.

Không kiểm tra timeout bằng cách đòi hàm trả về đúng một mốc thời gian quá sát. Máy CI có thể chậm khi khởi tạo và lập lịch. Hãy xác nhận loại lỗi, dữ liệu chẩn đoán khi có và việc tài nguyên được thu hồi; nếu đo thời gian, dùng biên dung sai hợp lý. Bản thân bộ kiểm thử cũng nên có giới hạn ngoài để một lỗi cleanup không làm treo toàn bộ pipeline.

## 9. Ví dụ hoàn chỉnh: worker đọc thống kê từ công cụ CLI

Một worker cần đọc số bản ghi từ công cụ thống kê trước khi tạo báo cáo. Hợp đồng mô phỏng: mã `0` phải kèm JSON có trường `rows` là số nguyên không âm; mã `4` nghĩa là không có dữ liệu và không cần parse `stdout`; mã khác là lỗi công cụ. Giới hạn mỗi lượt là `2` giây. Công cụ mô phỏng chỉ tạo đầu ra ngắn, không tạo tiến trình cháu và không ghi dữ liệu bên ngoài.

Lưu toàn bộ mã dưới đây thành `probe_job.py` rồi chạy bằng trình thông dịch Python của môi trường ứng dụng. Mã không cần gói bên ngoài và tạo năm ca độc lập, gồm cả trường hợp mã `0` nhưng đầu ra sai định dạng.

```python
import json
import subprocess
import sys


CHILD = r"""
import json
import sys
import time

mode = sys.argv[1]
if mode == "empty":
    sys.exit(4)
if mode == "failure":
    print("cannot read source", file=sys.stderr)
    sys.exit(2)
if mode == "slow":
    print("started", file=sys.stderr, flush=True)
    time.sleep(5)
if mode == "malformed":
    print("not JSON")
else:
    print(json.dumps({"rows": 12}))
"""


def diagnostic(value):
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def record(status, code=None, rows=None, message=""):
    return {
        "status": status,
        "returncode": code,
        "rows": rows,
        "diagnostic": message,
    }


def run_job(mode):
    if mode not in {"success", "empty", "failure", "slow", "malformed"}:
        raise ValueError("Chế độ mô phỏng không hợp lệ")
    try:
        completed = subprocess.run(
            [sys.executable, "-c", CHILD, mode],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=2,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        return record("timeout", message=diagnostic(exc.stderr))
    except OSError:
        return record("start_failed", message="Không khởi chạy được công cụ")

    code = completed.returncode
    message = diagnostic(completed.stderr)
    if code == 4:
        return record("empty", code, message=message)
    if code != 0:
        return record("tool_failed", code, message=message)

    try:
        payload = json.loads(completed.stdout.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Cần một JSON object")
        rows = payload.get("rows")
        if type(rows) is not int or rows < 0:
            raise ValueError("rows phải là số nguyên không âm")
    except (UnicodeDecodeError, ValueError):
        return record("invalid_output", code, message="Đầu ra không đúng hợp đồng")

    return record("ready", code, rows, message)


if __name__ == "__main__":
    for mode in ("success", "empty", "failure", "slow", "malformed"):
        print(json.dumps({"mode": mode, **run_job(mode)}, ensure_ascii=False))
```

Kết quả nghiệp vụ mong đợi, không phụ thuộc nội dung log từng lượt:

| Đầu vào `mode` | `status` | `returncode` | `rows` |
|---|---|---|---|
| `success` | `ready` | `0` | `12` |
| `empty` | `empty` | `4` | `null` |
| `failure` | `tool_failed` | `2` | `null` |
| `slow` | `timeout` | `null` | `null` |
| `malformed` | `invalid_output` | `0` | `null` |

Phân tích lựa chọn thiết kế:

1. **Danh sách đối số và chế độ hữu hạn:** dữ liệu `mode` được truyền thành một đối số riêng, không ghép thành lệnh shell hoặc chèn vào mã Python của công cụ. Giới hạn các chế độ còn giúp phát hiện lỗi gọi hàm trước khi sinh tiến trình.
2. **Kiểm tra mã trước dữ liệu:** mã `4` được ánh xạ thành kết quả rỗng có chủ đích; mã `2` không bị che thành lỗi JSON. `check=False` cần thiết vì mã `4` không phải lỗi theo hợp đồng này.
3. **Tách dữ liệu khỏi chẩn đoán:** `stdout` được giải mã UTF-8 nghiêm ngặt trước khi parse; `stderr` cho phép thay byte hỏng để còn đọc được log. Kiểm tra `type(rows) is int` loại cả giá trị Boolean mà Python có thể coi là một dạng số nguyên.
4. **Trạng thái công việc độc lập mã thoát:** timeout vẫn là timeout, không suy ra mã công cụ từ cách nó bị dừng. `run()` thu hồi tiến trình trực tiếp; giả định không có tiến trình cháu là ranh giới áp dụng của ví dụ, không phải bảo đảm chung cho mọi CLI.

Nhánh biên `malformed` cho thấy mã `0` chưa đủ để công bố báo cáo: đầu ra không hợp đồng phải thành `invalid_output`. Với `slow`, trường chẩn đoán có thể có `started` hoặc rỗng; không lấy sự hiện diện của log làm điều kiện nhận diện timeout. Không tự thử lại. Khi thay công cụ mô phỏng bằng công cụ thật, cần kiểm tra tác dụng phụ và chính sách hủy cả cây tiến trình; nếu đầu ra không còn nhỏ thì đổi chiến lược thu log trước khi triển khai.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Có `stderr` là báo thất bại, có `stdout` là báo thành công | Nhầm kênh dữ liệu với trạng thái; cảnh báo hợp lệ bị báo lỗi, còn kết quả dở dang có thể được chấp nhận | Kiểm tra `returncode` theo tập mã của công cụ, sau đó kiểm tra cấu trúc đầu ra; giữ `stderr` để chẩn đoán |
| Đặt `check=True` dù mã `3` được quy định là “không có nội dung” | `check=True` chỉ chấp nhận `0`, nên kết quả nghiệp vụ hợp lệ bị biến thành ngoại lệ | Dùng `check=False` và kiểm tra rõ `returncode in {0, 3}`; các mã khác vẫn phải thành lỗi |
| Bắt `TimeoutExpired` từ `Popen.communicate()` rồi trả về ngay | Tiến trình vẫn có thể chạy, giữ tài nguyên hoặc tiếp tục ghi tệp | Ghi nhận timeout, gọi `kill()` hoặc quy trình dừng có thời gian ân hạn, rồi `communicate()` để đọc phần còn lại và thu hồi; xử lý riêng phạm vi tiến trình cháu |
| Gọi `wait()` trước khi đọc pipe, hoặc đọc hết `stdout` rồi mới đọc `stderr` | Pipe kia có thể đầy, chặn tiến trình con và gây deadlock | Với đầu ra nhỏ dùng `communicate()`; với log lớn dùng tệp hoặc bộ đọc đồng thời có giới hạn, không chờ một pipe hoàn tất trước pipe kia |
| Dùng `capture_output=True` cho log lớn rồi cắt chuỗi còn 4 KiB | Toàn bộ log đã ở RAM trước lúc cắt, đỉnh bộ nhớ vẫn tăng theo đầu ra | Chuyển hướng log sang tệp có hạn mức; chỉ đọc tối đa số byte chẩn đoán cần dùng và có chính sách lưu/xóa |
| Gọi `.decode()` trực tiếp trên `exc.stdout` trong mọi nhánh | Giá trị có thể là `None`; trộn byte và chuỗi làm phát sinh lỗi mới che mất timeout | Chuẩn hóa `None`/byte/chuỗi bằng hàm như `as_text()`; không nối `exc.output` vào lần `communicate()` tiếp theo |
| Tự chạy lại ngay sau timeout vì cho rằng tác vụ chưa làm gì | Dừng tiến trình không hoàn tác dữ liệu đã ghi; lần chạy lại có thể tạo kết quả trùng hoặc ghi đè tệp | Kiểm tra trạng thái theo mã job, dùng tệp tạm riêng hoặc khóa chống trùng và chỉ retry khi hợp đồng cho phép |

## Bài thực hành

### Bài 1. Phân loại bằng mã thoát, không bằng log

Cho hai lệnh độc lập, đều có giới hạn `2` giây và đầu ra UTF-8 ngắn:

- Lệnh A: `[sys.executable, "-c", "import sys; print('warning', file=sys.stderr)"]`.
- Lệnh B: `[sys.executable, "-c", "import sys; print('partial'); sys.exit(2)"]`.

Viết đoạn gọi không dùng shell, chấp nhận duy nhất mã `0`, thu riêng hai luồng và in mỗi dòng kết quả gồm tên ca, trạng thái, mã thoát, `stdout`, `stderr`. Ghi rõ trạng thái mong đợi của A và B trước khi đối chiếu với kết quả.

### Bài 2. Hoàn tất cleanup khi `Popen` hết hạn

Lệnh đầu vào là `[sys.executable, "-c", "import time; print('begin', flush=True); time.sleep(5)"]`; giả định nó không tạo tiến trình cháu. Dùng `Popen` với hai pipe, chế độ văn bản và `communicate(timeout=0.5)`.

Viết nhánh xử lý để tiến trình trực tiếp được dừng, được thu hồi và không cộng trùng dữ liệu đầu ra sau timeout. Đầu ra cần có `status="timeout"`, mã kết thúc cuối để chẩn đoán và `stdout`/`stderr` sau cleanup. Giải thích vì sao không được đổi trạng thái thành lỗi mã thoát thông thường, kể cả khi mã sau dừng khác `0`.

### Bài 3. Worker chuyển đổi với mã nghiệp vụ hợp lệ

Bạn đang xây dựng một worker chuyển đổi tệp cho ứng dụng Python. Hợp đồng mô phỏng của công cụ như sau:

- Mã `0`: xử lý thành công.
- Mã `3`: không có nội dung để chuyển đổi, là kết quả nghiệp vụ hợp lệ.
- Các mã khác: lỗi tác vụ.
- Mỗi lần thực thi được chờ tối đa `2` giây.
- Đầu ra chỉ gồm văn bản ngắn, mã hóa UTF-8.

Dùng `sys.executable` và mã Python truyền qua `-c` để tạo ba ca độc lập:

1. In `converted=1`, kết thúc với mã `0`.
2. Kết thúc với mã `3`, không có dữ liệu đầu ra.
3. In `started` với `flush=True`, ngủ `5` giây.

Viết hàm gọi công cụ đáp ứng các yêu cầu:

- Không dùng shell; không chờ nhập từ terminal.
- Phân biệt thành công có nội dung, không có nội dung và timeout.
- Giữ riêng `stdout`, `stderr` và mã thoát khi mã thoát tồn tại.
- Không coi `stderr` khác rỗng là điều kiện đủ để kết luận thất bại.
- Không tự động thử lại ca timeout.

Sau đó giải thích phải thay chiến lược đầu ra như thế nào nếu công cụ thật có thể ghi log hàng trăm MB.

### Bài 4. Hai bước dùng chung ngân sách và log lớn

Một job có hai lệnh chạy lần lượt; mỗi lệnh có thể ghi `2 MiB` vào **mỗi** luồng. Tổng ngân sách chờ của job là `3` giây, chỉ mã `0` hợp lệ. Mỗi job có thư mục log riêng trên vùng lưu trữ được hạ tầng áp hạn mức `16 MiB`; không yêu cầu đọc log trực tiếp. Công cụ không sinh tiến trình cháu. Khi kết thúc, lớp gọi chỉ cần tối đa `4096` byte cuối của mỗi luồng của từng bước đã chạy.

Thiết kế thuật toán hoặc mã gọi, kèm bảng kết quả có các cột `step`, `status`, `returncode`, `stdout_tail`, `stderr_tail`. Nêu cách tính timeout bước hai, cách xử lý khi ngân sách đã hết trước bước đó và việc cần làm với tệp trước khi xóa thư mục tạm. Đề xuất ba phép kiểm chứng cho: cả hai bước thành công, bước đầu dùng hết ngân sách và đầu ra lớn trên cả hai luồng. Không dùng `capture_output=True` để giữ toàn bộ log.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** A thành công với mã `0` dù có `stderr`; B thất bại với mã `2` dù có `stdout`. Ví dụ đối chiếu:

```python
import subprocess
import sys

commands = {
    "A": [sys.executable, "-c", "import sys; print('warning', file=sys.stderr)"],
    "B": [sys.executable, "-c", "import sys; print('partial'); sys.exit(2)"],
}
for name, args in commands.items():
    result = subprocess.run(
        args, stdin=subprocess.DEVNULL, capture_output=True,
        text=True, encoding="utf-8", timeout=2, check=False,
    )
    status = "success" if result.returncode == 0 else "exit_code"
    print(name, status, result.returncode, repr(result.stdout), repr(result.stderr))
```

Hai ca được thiết kế kết thúc nhanh; trong bộ gọi dùng thật vẫn cần nhánh riêng cho `OSError` và `TimeoutExpired`. Việc thu được dữ liệu không thay đổi ý nghĩa mã thoát.

**Bài 2.** Giữ cờ timeout riêng và dùng đúng kết quả của lần `communicate()` hoàn tất:

```python
import subprocess
import sys

args = [sys.executable, "-c",
        "import time; print('begin', flush=True); time.sleep(5)"]
status = "finished"
with subprocess.Popen(
    args, stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    text=True, encoding="utf-8", errors="replace",
) as process:
    try:
        stdout, stderr = process.communicate(timeout=0.5)
    except subprocess.TimeoutExpired:
        status = "timeout"
        process.kill()
        stdout, stderr = process.communicate()
    final_code = process.returncode

print(status, final_code, repr(stdout), repr(stderr))
```

Mã cuối phản ánh việc tiến trình đã kết thúc như thế nào, còn `status` giữ nguyên nguyên nhân công việc không đạt thời hạn. Không nối thêm đầu ra của ngoại lệ vì lần gọi tiếp theo giữ lại phần đã đọc. Chữ `begin` có thể chưa kịp được ghi trên máy quá chậm; đó không phải lý do để bỏ trạng thái timeout. Phạm vi bảo đảm của mẫu này vẫn chỉ là tiến trình trực tiếp không có tiến trình cháu giữ pipe.

**Bài 3.**

Có thể dùng `execute_tool()` ở phần trước với `timeout=2` và `allowed_codes=frozenset({0, 3})`. Ca thứ nhất trả `ToolResult` với mã `0`; ca thứ hai trả kết quả mã `3` và được lớp nghiệp vụ diễn giải là “không có nội dung”; ca thứ ba phát sinh `ToolError` với `kind="timeout"`.

Đoạn gọi sau dùng lại định nghĩa `execute_tool()` và `ToolError` ở mục 7, không thay đổi mã công cụ thành trạng thái nghiệp vụ một cách ngầm định:

```python
import sys

scenarios = {
    "content": "print('converted=1')",
    "empty": "import sys; sys.exit(3)",
    "slow": "import time; print('started', flush=True); time.sleep(5)",
}
for name, source in scenarios.items():
    try:
        result = execute_tool(
            [sys.executable, "-c", source],
            timeout=2,
            allowed_codes=frozenset({0, 3}),
        )
    except ToolError as exc:
        print({"case": name, "status": exc.kind,
               "returncode": exc.returncode,
               "stdout": exc.stdout, "stderr": exc.stderr})
    else:
        status = "converted" if result.returncode == 0 else "empty"
        print({"case": name, "status": status,
               "returncode": result.returncode,
               "stdout": result.stdout, "stderr": result.stderr})
```

Không khẳng định `stdout` của ca timeout luôn có chữ `started` trong mọi điều kiện lập lịch. Nếu thu được thông báo đó, dùng nó để chẩn đoán; nếu chưa thu được, vẫn phải báo timeout đúng cách. Không lấy mã kết thúc sau khi bị dừng để báo đây là lỗi mã thoát thông thường.

Với log hàng trăm MB, không giữ `capture_output=True` rồi chỉ cắt chuỗi lúc hiển thị. Nên chuyển log sang tệp hoặc hệ thống thu log có hạn mức, chỉ lấy đoạn chẩn đoán cần thiết và quản lý vòng đời lưu trữ. Nếu cần xem trực tiếp, phải xử lý đồng thời các luồng và áp dụng cơ chế giới hạn phù hợp.

**Bài 4.** Tạo `deadline = time.monotonic() + 3` trước vòng lặp. Với mỗi bước, tính lại `remaining = deadline - time.monotonic()`; nếu không dương thì ghi trạng thái `budget_exhausted`, mã `None`, không khởi chạy bước đó và dừng job. Nếu còn thời gian, mở hai tệp nhị phân riêng rồi dùng `run(args, stdin=DEVNULL, stdout=out_file, stderr=err_file, timeout=remaining, check=False)`. Không đặt lại một ngân sách `3` giây mới cho bước hai.

Sau khi đóng các tệp, đọc đuôi bằng logic `seek` như `read_tail()` ở mục 6.3. Để bảo đảm đúng giới hạn **byte**, giữ tối đa `4096` byte thô trước khi giải mã bản hiển thị. Bước mã `0` có trạng thái `success`; mã khác là `exit_code`; `TimeoutExpired` là `timeout` với mã chưa được cung cấp bởi `run()`. Dừng chuỗi sau lỗi. Các bước không chạy không được giả là thành công. Lưu bản đuôi đã đọc vào kết quả; nếu cần tệp đầy đủ cho điều tra thì chuyển chúng sang kho log có quyền truy cập và thời hạn lưu trước khi thư mục tạm bị xóa.

| Phép kiểm chứng | Điều kiện đạt |
|---|---|
| Hai lệnh ngắn kết thúc mã `0` | Hai hàng `success`; timeout bước hai lấy từ thời gian còn lại, không phải ngân sách mới |
| Bước đầu chạy quá thời gian được cấp | Bước đầu `timeout`, đã được `run()` thu hồi; bước hai không được khởi chạy |
| Hai lệnh ghi đủ `2 MiB` mỗi luồng | Không giữ toàn bộ log trong RAM, không deadlock pipe; mỗi đoạn đuôi thô không quá `4096` byte; tổng dữ liệu log dự kiến `8 MiB` nằm trong hạn mức đã cho |

Hạn mức đĩa là tiền điều kiện do hạ tầng cung cấp, không tự xuất hiện từ việc truyền file handle. Lỗi mở/ghi tệp hoặc hết hạn mức vẫn phải được báo; timeout không thay thế hạn mức dung lượng. Ngân sách này cũng không biến khởi tạo và cleanup thành một deadline thời gian thực tuyệt đối.

</details>

## Câu hỏi tự kiểm tra

1. `run(check=True)` có phát sinh ngoại lệ chỉ vì `stderr` có dữ liệu không? Vì sao?
2. Khi nào `CompletedProcess.stdout` là `None`, khi nào có thể là chuỗi rỗng?
3. Điểm khác nhau quan trọng giữa timeout của `run()` và timeout của `Popen.communicate()` là gì?
4. Vì sao cắt `result.stdout` sau khi lệnh kết thúc không giải quyết rủi ro hết RAM?
5. Đầu ra trong `TimeoutExpired` có luôn là chuỗi khi đặt `text=True` không? Hàm chẩn đoán cần xử lý những dạng nào?
6. Điều gì có thể xảy ra nếu thử lại ngay sau timeout? Vì sao dừng tiến trình cha chưa đủ để khẳng định tác vụ đã ngừng hoàn toàn?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** `check=True` kiểm tra mã thoát khác `0`, không kiểm tra nội dung `stderr`. Công cụ có thể ghi cảnh báo mà vẫn trả kết quả hợp lệ.
2. **`None` khi không thu `stdout`; chuỗi rỗng khi đã thu ở chế độ văn bản nhưng không có dữ liệu.** Không được coi hai trạng thái này là đồng nghĩa: một bên là không có bản sao, bên kia là bản sao không có nội dung. Chế độ byte dùng `b""` cho đầu ra rỗng đã thu.
3. **`run()` dừng và thu hồi tiến trình trực tiếp trước khi ném `TimeoutExpired`; `Popen.communicate()` không tự dừng nó.** Với `Popen`, bên gọi phải có chính sách dừng rồi tiếp tục thu đầu ra/chờ kết thúc. Cả hai đều không bảo đảm quản lý mọi tiến trình cháu.
4. **Dữ liệu đã được gom vào bộ nhớ trước thao tác cắt.** Cần đổi nơi nhận đầu ra ngay khi khởi chạy, chẳng hạn tệp có hạn mức, thay vì chỉ giảm lượng dữ liệu hiển thị ở cuối.
5. **Không.** Khi đã thu dữ liệu, thuộc tính này có thể là byte dù cấu hình văn bản; khi chưa thu được gì có thể là `None`. Hàm dùng chung nên nhận `None`, byte và chuỗi để không che lỗi chính bằng lỗi chuyển đổi kiểu.
6. **Có thể lặp tác dụng phụ hoặc ghi đè kết quả dở dang.** Tiến trình cháu còn chạy có thể tiếp tục làm việc hoặc giữ pipe mở sau khi tiến trình cha bị dừng. Cần kiểm tra trạng thái job và phạm vi sở hữu, thiết kế tính lặp an toàn và cơ chế hủy phù hợp nền tảng trước khi retry.

</details>

## Checklist trước khi xuất bản

- [ ] Lệnh được truyền bằng danh sách đối số; không dùng shell ngoài nhu cầu đã đánh giá và không chèn dữ liệu người dùng vào mã chạy.
- [ ] `stdin` được cấp dữ liệu có chủ đích hoặc đặt `DEVNULL`, không chờ nhập tương tác ngoài ý muốn.
- [ ] Tập mã thoát được chấp nhận lấy từ hợp đồng công cụ, không suy ra từ việc có `stdout` hay `stderr`.
- [ ] Lỗi khởi chạy, lỗi mã thoát và timeout được phân loại riêng; mã thoát không bị bịa ở nhánh không có mã.
- [ ] Timeout được xác định theo ngân sách công việc; chuỗi nhiều lệnh tính thời gian còn lại bằng đồng hồ đơn điệu.
- [ ] Mọi nhánh timeout của `Popen` đều có dừng và thu hồi; đã đánh giá trường hợp tiến trình cháu giữ pipe hoặc tiếp tục chạy.
- [ ] Đầu ra nhỏ mới thu toàn bộ vào RAM; log lớn có nơi lưu, hạn mức và chính sách xóa cụ thể.
- [ ] Hai pipe được xử lý đồng thời bằng API phù hợp, không dùng `wait()` trước khi rút pipe hoặc đọc tuần tự hai luồng có thể đầy.
- [ ] Dữ liệu được kiểm tra mã thoát, giải mã và kiểm tra cấu trúc theo đúng thứ tự; log nhạy cảm được che trước khi công khai.
- [ ] Đã kiểm thử thành công có `stderr`, mã lỗi, timeout và đầu ra lớn; không đòi log trước timeout luôn xuất hiện.
- [ ] Đã kiểm tra tính lặp an toàn trước retry và giữ bản chẩn đoán cần thiết trước khi xóa thư mục tạm.

## Tổng kết

Điểm cốt lõi là quản lý ba hợp đồng độc lập nhưng liên quan: **thời gian được phép chạy**, **trạng thái kết thúc được chấp nhận** và **cách vận chuyển đầu ra**. Khi cả ba được xác định rõ, lệnh bên ngoài mới trở thành một thành phần có thể kiểm soát trong ứng dụng Python thay vì một điểm treo hoặc thất bại khó truy vết.

## Tài liệu tham khảo

1. [Python Standard Library — subprocess](https://docs.python.org/3/library/subprocess.html)  
   Tra cứu `run()`, `Popen`, mã thoát, các ngoại lệ, pipe và trách nhiệm cleanup sau timeout.
2. [Python Standard Library — asyncio subprocesses](https://docs.python.org/3/library/asyncio-subprocess.html)  
   Đối chiếu cách quản lý đầu ra, chờ kết thúc và giới hạn chờ khi tích hợp tiến trình con vào ứng dụng bất đồng bộ.
3. [Python Standard Library — time.monotonic()](https://docs.python.org/3/library/time.html#time.monotonic)  
   Tra cứu tính chất của đồng hồ đơn điệu để tính ngân sách còn lại giữa nhiều lần chạy lệnh.
