# Xây dựng interactor cục bộ để mô phỏng hệ thống chấm

## 1. Vì sao cần một interactor cục bộ?

Ở bài tương tác, chương trình không nhận toàn bộ dữ liệu ngay từ đầu. Nó gửi một truy vấn, nhận phản hồi rồi mới quyết định truy vấn tiếp theo. Chạy chương trình với một file input tĩnh chỉ kiểm tra được một hội thoại đã biết trước; khi thuật toán đổi câu hỏi, những dòng phản hồi chuẩn bị sẵn có thể không còn đúng.

**Interactor** là chương trình đóng vai phía chấm: giữ dữ liệu ẩn, đọc yêu cầu của lời giải, kiểm tra giao thức và tạo phản hồi. Một bộ chạy cục bộ còn phải nối hai chương trình với nhau, giới hạn thời gian chờ, thu nhật ký và dọn tiến trình khi phiên kết thúc.

Bài này xây dựng một mô phỏng đầy đủ cho trò đoán số. Mục tiêu không chỉ là thấy lời giải in đúng đáp án, mà còn kiểm tra:

- Mọi lệnh có đúng cú pháp và đúng miền giá trị không?
- Thuật toán có vượt ngân sách truy vấn không?
- Hai phía có thực sự trao đổi dữ liệu qua pipe, thay vì vô tình dựa vào terminal?
- Chương trình có flush, xử lý EOF và kết thúc đúng lúc không?
- Khi thất bại, có tái hiện được hội thoại dẫn đến lỗi không?

Bộ mô phỏng chỉ xác nhận các quy tắc đã được cài đặt. Nó không thay thế hệ thống chấm chính thức và không phải sandbox an toàn để chạy mã không đáng tin cậy.

## 2. Chốt giao thức trước khi viết mã

### 2.1. Bài toán minh họa

Interactor giữ một số nguyên cố định `x` trong đoạn `[1, 100]`. Chương trình dự thi cần tìm `x`, được hỏi tối đa **7 truy vấn**.

Interactor gửi dòng mở đầu:

```text
100 7
```

Hai số lần lượt là cận trên `N` và ngân sách truy vấn `Q`. Mỗi lệnh của chương trình dự thi nằm trên một dòng riêng:

| Hướng gửi | Nội dung | Ý nghĩa |
|---|---|---|
| Lời giải → interactor | `? m` | Hỏi quan hệ giữa số ẩn và `m` |
| Interactor → lời giải | `<` | `x < m` |
| Interactor → lời giải | `>` | `x > m` |
| Interactor → lời giải | `=` | `x = m` |
| Lời giải → interactor | `! a` | Nộp đáp án cuối cùng `a` |
| Interactor → lời giải | `-1` | Báo phiên không hợp lệ; lời giải phải dừng |

Quy ước bổ sung của **bài minh họa này**:

1. `m` và `a` phải thuộc `[1, N]`.
2. Chỉ lệnh `?` tiêu tốn ngân sách. Truy vấn lặp lại vẫn bị tính.
3. Sau phản hồi `=`, lời giải vẫn phải gửi `! a`. Interactor không tự xem đó là nộp đáp án.
4. Sau `! a`, lời giải kết thúc, không chờ một phản hồi xác nhận và không in thêm lên stdout.
5. Số được viết bằng chữ số ASCII không dấu. Cho phép số có số `0` ở đầu và khoảng trắng giữa hai thành phần.
6. Mỗi dòng lệnh dài không quá 64 byte, **tính cả ký tự kết thúc dòng**. Chấp nhận LF hoặc CRLF; dòng cuối thiếu ký tự xuống dòng là sai giao thức.
7. Với lệnh không hợp lệ hoặc đáp án sai, interactor cố gửi `-1` rồi dừng phiên. Nếu lời giải đã đóng đầu đọc thì việc gửi thông báo có thể không thành công.

Không áp dụng máy móc các quy ước trên cho đề khác. Có đề dùng `0/1`, có đề kết thúc ngay khi đoán đúng, có đề không yêu cầu đọc một mã lỗi. Luôn lấy phát biểu bài toán làm hợp đồng giao tiếp.

### 2.2. Dữ liệu ẩn phải nhất quán

Với interactor cố định, `x` được chọn một lần và không đổi trong phiên. Không được trả lời từng truy vấn bằng một lựa chọn ngẫu nhiên độc lập, vì các phản hồi có thể mâu thuẫn với nhau.

Chẳng hạn, với `x = 73`:

```text
Lời giải:    ? 50
Interactor:  >
Lời giải:    ? 75
Interactor:  <
Lời giải:    ? 62
Interactor:  >
Lời giải:    ? 68
Interactor:  >
Lời giải:    ? 71
Interactor:  >
Lời giải:    ? 73
Interactor:  =
Lời giải:    ! 73
```

Đây là 6 truy vấn, không phải 7: dòng `! 73` là nộp đáp án.

## 3. Tách logic chấm khỏi cơ chế chạy tiến trình

Một thiết kế dễ kiểm tra có hai lớp:

```text
                  dữ liệu ẩn, trạng thái, ngân sách
                              │
                              ▼
stdout lời giải ──► bộ chạy ──► logic interactor
stdin  lời giải ◄── bộ chạy ◄── phản hồi / kết thúc
                       │
                       └── nhật ký, timeout, mã thoát
```

**Lớp logic** xử lý một dòng lệnh và trả về phản hồi hoặc kết quả cuối. Nó không cần biết lời giải là chương trình C++, Java hay Python.

**Lớp bộ chạy** tạo tiến trình con và quản lý pipe:

- `stdout` của lời giải là kênh lệnh gửi tới interactor.
- `stdin` của lời giải nhận phản hồi của interactor.
- `stderr` chỉ dành cho chẩn đoán; không được trộn vào luồng lệnh.

Tách hai lớp giúp phân biệt lỗi thuật toán với lỗi giao tiếp. Nếu hàm so sánh đúng nhưng chương trình vẫn treo, hãy kiểm tra flush, thứ tự đọc/ghi và điều kiện kết thúc trước khi đổi thuật toán.

## 4. Bộ mô phỏng hoàn chỉnh bằng Python 3

Lưu mã minh họa dưới đây thành `judge_local.py`. Mã dùng `asyncio` để đọc pipe có timeout, không phụ thuộc `select()` trên pipe, vốn không hoạt động giống nhau trên mọi hệ điều hành. Với Python 3.8 trở lên trên Windows, giữ event loop mặc định có hỗ trợ subprocess.

Các giới hạn 1 giây mỗi lượt và 5 giây toàn phiên là **giới hạn chẩn đoán cục bộ theo thời gian thực**, không phải giới hạn CPU của một hệ thống chấm thật. Có thể tăng chúng khi chạy với debugger hoặc máy chậm.

```python
import asyncio
import sys

N = 100
Q = 7
MAX_LINE = 64
TURN_TIMEOUT = 1.0
SESSION_TIMEOUT = 5.0


class Verdict(Exception):
    def __init__(self, tag, message):
        super().__init__(message)
        self.tag = tag


class Judge:
    def __init__(self, secret):
        if not 1 <= secret <= N:
            raise ValueError("secret must be in [1, 100]")
        self.secret = secret
        self.used = 0
        self.finished = False

    def handle(self, raw):
        if self.finished:
            raise Verdict("PROTOCOL", "command after final answer")
        if len(raw) > MAX_LINE:
            raise Verdict("PROTOCOL", "command is longer than 64 bytes")
        if not raw.endswith(b"\n"):
            raise Verdict("PROTOCOL", "missing newline at end of command")
        try:
            parts = raw.decode("ascii").split()
        except UnicodeDecodeError:
            raise Verdict("PROTOCOL", "command is not ASCII")
        if len(parts) != 2 or parts[0] not in ("?", "!"):
            raise Verdict("PROTOCOL", "expected '? number' or '! number'")
        if not parts[1].isdigit():
            raise Verdict("PROTOCOL", "number must contain ASCII digits only")
        value = int(parts[1])
        if not 1 <= value <= N:
            raise Verdict("PROTOCOL", "number is outside [1, 100]")

        if parts[0] == "?":
            if self.used >= Q:
                raise Verdict("QUERY_LIMIT", "more than 7 queries")
            self.used += 1
            if self.secret < value:
                return "<", False
            if self.secret > value:
                return ">", False
            return "=", False

        self.finished = True
        if value != self.secret:
            raise Verdict("WA", "wrong final answer")
        return None, True


async def run(secret, command):
    judge = Judge(secret)
    try:
        process = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=None,  # Inherit terminal stderr, NOT the protocol pipe.
            limit=256,    # Bound buffering while waiting for a newline.
        )
    except OSError as error:
        print(f"LAUNCH_ERROR: {error}", file=sys.stderr)
        return 2

    loop = asyncio.get_running_loop()
    deadline = loop.time() + SESSION_TIMEOUT
    print(f"[case] secret={secret}, N={N}, Q={Q}", file=sys.stderr)

    def allowance():
        remaining = deadline - loop.time()
        if remaining <= 0:
            raise Verdict("TIME_LIMIT", "session deadline exceeded")
        return min(TURN_TIMEOUT, remaining)

    def timeout_verdict():
        if loop.time() >= deadline:
            return Verdict("TIME_LIMIT", "session deadline exceeded")
        return Verdict("IDLE", "no complete command / no process exit in time")

    async def send(message):
        print(f"J> {message}", file=sys.stderr)
        try:
            process.stdin.write((message + "\n").encode("ascii"))
            await asyncio.wait_for(process.stdin.drain(), allowance())
        except (BrokenPipeError, ConnectionResetError):
            raise Verdict("BROKEN_PIPE", "solution closed its input")
        except asyncio.TimeoutError:
            raise timeout_verdict()

    async def receive():
        try:
            raw = await asyncio.wait_for(
                process.stdout.readline(), allowance()
            )
        except asyncio.TimeoutError:
            raise timeout_verdict()
        except ValueError:
            # StreamReader rejects a line exceeding its buffer limit.
            raise Verdict("PROTOCOL", "line exceeds the reader limit")
        if raw:
            print(f"S> {raw!r}", file=sys.stderr)
        return raw

    result = 1
    try:
        await send(f"{N} {Q}")
        while True:
            raw = await receive()
            if not raw:
                raise Verdict("EOF", "stdout closed before final answer")
            response, done = judge.handle(raw)
            if done:
                # No reply to '!'. Close the incoming channel to the solution.
                process.stdin.close()
                extra = await receive()
                if extra:
                    raise Verdict("PROTOCOL", "extra stdout after final answer")
                try:
                    code = await asyncio.wait_for(process.wait(), allowance())
                except asyncio.TimeoutError:
                    raise timeout_verdict()
                if code != 0:
                    raise Verdict("RE", f"solution exit code is {code}")
                print(f"AC: queries={judge.used}")
                result = 0
                break
            await send(response)
    except Verdict as error:
        print(f"{error.tag}: {error}; queries={judge.used}")
        # Best-effort error signal. There may be no reader left.
        try:
            process.stdin.write(b"-1\n")
            await asyncio.wait_for(process.stdin.drain(), 0.1)
        except (BrokenPipeError, ConnectionResetError, RuntimeError,
                asyncio.TimeoutError):
            pass
    finally:
        # This example assumes the solution does not spawn child processes.
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        # Drain remaining stdout after killing, rather than leaving a full pipe.
        await process.communicate()
    return result


def main():
    if len(sys.argv) < 3:
        print("Usage: python judge_local.py SECRET PROGRAM [ARG ...]",
              file=sys.stderr)
        return 2
    try:
        secret = int(sys.argv[1])
    except ValueError:
        print("SECRET must be an integer", file=sys.stderr)
        return 2
    if not 1 <= secret <= N:
        print("SECRET must be in [1, 100]", file=sys.stderr)
        return 2
    return asyncio.run(run(secret, sys.argv[2:]))


if __name__ == "__main__":
    sys.exit(main())
```

### 4.1. Những chi tiết không nên bỏ qua

**Dùng `create_subprocess_exec`, không ghép một chuỗi lệnh shell.** Tên chương trình và từng đối số được truyền riêng. Đường dẫn có khoảng trắng vẫn cần được đặt trong dấu nháy đúng ở dòng lệnh gọi bộ mô phỏng, nhưng không cần tự nối thêm một lớp shell bên trong Python.

**Đọc từng dòng có giới hạn.** Nếu chỉ gọi `readline()` không có giới hạn và lời giải liên tục in mà không xuống dòng, bộ mô phỏng có thể tiêu tốn bộ nhớ hoặc chờ vô hạn. Ở đây, một dòng hợp lệ dài tối đa 64 byte; giới hạn bộ đệm 256 byte còn chặn dòng quá dài chưa có ký tự xuống dòng. Với dòng ngắn nhưng chưa hoàn tất, timeout sẽ kết thúc phiên.

**Kiểm tra ngân sách trước khi trả lời truy vấn tiếp theo.** Truy vấn thứ 8 không được trả một dấu so sánh rồi mới báo vượt giới hạn. Nếu làm vậy, lời giải sai vẫn có thể nhận thêm thông tin và trông như tìm được đáp án.

**Không chuyển `stderr` vào `stdout`.** Lệnh `cerr << "debug";` không phải một truy vấn. Trộn hai kênh khiến interactor hiểu nhầm thông tin chẩn đoán là dữ liệu giao thức. Mẫu trên để lời giải dùng trực tiếp `stderr` của terminal, tránh tạo một pipe stderr mà không ai đọc.

**Đáp án đúng chưa phải toàn bộ điều kiện thành công.** Sau `! a`, bộ chạy còn đợi EOF trên stdout và mã thoát `0`. Một chương trình in đúng đáp án rồi tiếp tục hỏi, in debug hoặc chạy mãi vẫn bị phát hiện.

**Luôn dọn tiến trình.** Khi gặp lỗi, hai phía không còn tiếp tục hội thoại bình thường. Bộ chạy kết thúc lời giải còn sống và rút dữ liệu còn lại khỏi pipe. Mẫu này dành cho chương trình dự thi thông thường không sinh tiến trình con. Công cụ dùng cho mã không tin cậy cần sandbox, hạn chế tài nguyên và quản lý cả cây tiến trình; `kill()` một tiến trình không thay thế những cơ chế đó.

## 5. Lời giải C++17 để thử bộ mô phỏng

Lưu chương trình sau thành `solution.cpp`:

```cpp
#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, queryLimit;
    if (!(cin >> n >> queryLimit)) return 0;

    int low = 1, high = n;
    int used = 0;
    while (low <= high && used < queryLimit) {
        int mid = low + (high - low) / 2;
        cout << "? " << mid << endl;  // endl writes newline AND flushes.
        ++used;

        string reply;
        if (!(cin >> reply) || reply == "-1") return 0;
        if (reply == "=") {
            cout << "! " << mid << endl;
            return 0;  // Do not wait for a reply to the final answer.
        }
        if (reply == "<") high = mid - 1;
        else if (reply == ">") low = mid + 1;
        else return 0;  // Unexpected protocol response.
    }
    // Valid responses for N=100 must find equality within 7 queries.
    cerr << "No final answer: inconsistent replies or insufficient budget\n";
    return 1;
}
```

Dấu `<` mô tả **số ẩn nhỏ hơn `mid`**, nên cập nhật `high = mid - 1`. Đảo ý nghĩa của dấu là lỗi phổ biến khi viết cả lời giải lẫn interactor mà không có bảng giao thức rõ ràng.

Ở mỗi phản hồi không bằng nhau, khoảng còn lại không quá một nửa khoảng trước đó. Với 100 giá trị, tìm kiếm nhị phân cần không quá 7 lần so sánh để gặp số ẩn. Phần tính toán của lời giải là `O(log N)`, bộ nhớ phụ `O(1)`; chi phí trao đổi còn phụ thuộc thời gian phản hồi.

### Cách chạy

Ví dụ trên Linux/macOS có `g++` và Python 3:

```bash
g++ -std=c++17 -O2 solution.cpp -o solution
python3 judge_local.py 73 ./solution
```

Ví dụ trên Windows có `g++` và Python 3:

```powershell
g++ -std=c++17 -O2 solution.cpp -o solution.exe
python judge_local.py 73 .\solution.exe
```

Nếu lời giải là Python, truyền cả trình thông dịch và tên file:

```text
python judge_local.py 73 python solution.py
```

Trong lời giải Python vẫn cần `print(..., flush=True)` hoặc flush tương đương. Không nên chỉ dựa vào cờ `-u` của trình thông dịch trong lần thử cục bộ: nó có thể che lỗi thiếu flush của mã được nộp.

Với `x = 73`, mẫu C++ in chuỗi truy vấn ở phần 2.2 và bộ chạy kết luận:

```text
AC: queries=6
```

Dòng `J>` trong nhật ký là dữ liệu gửi từ phía chấm; `S>` là byte đọc từ stdout của lời giải. Cách ghi `raw!r` làm lộ `\n`, `\r\n` và các khoảng trắng khó thấy khi chẩn đoán lỗi cú pháp.

## 6. Kiểm thử cả lời giải lẫn interactor

### 6.1. Các ca mà lời giải đúng phải vượt qua

Vì miền dữ liệu chỉ có 100 số, có thể kiểm tra **toàn bộ** số ẩn, không cần chỉ chọn ngẫu nhiên. Mỗi ca phải tạo một `Judge` và một tiến trình lời giải mới; không cộng dồn ngân sách truy vấn giữa các ca độc lập.

| Nhóm ca | Giá trị gợi ý | Mục tiêu |
|---|---|---|
| Biên dưới, biên trên | `1`, `100` | Phát hiện lệch cận hoặc bỏ sót phần tử cuối |
| Bằng ngay truy vấn đầu | `50` | Kiểm tra nhánh `=` và việc nộp đáp án |
| Sát điểm chia | `49`, `51`, `74`, `75` | Phát hiện cập nhật sai `mid ± 1` |
| Hội thoại nhiều bước | `73`, `99` | Kiểm tra ngân sách và thứ tự trao đổi |
| Vét cạn | Mọi `x` từ `1` đến `100` | Bao phủ toàn miền dữ liệu ẩn của bài minh họa |

Vét cạn dữ liệu ẩn không đồng nghĩa đã bao phủ mọi lỗi môi trường, lịch chạy hay mọi dòng đầu ra sai. Vì thế vẫn cần các lời giải giả cố tình vi phạm giao thức.

### 6.2. Dùng chương trình sai để kiểm tra bộ chấm

Một interactor luôn báo thành công không có giá trị. Hãy tạo từng biến thể nhỏ của lời giải, mỗi biến thể chỉ gây một lỗi:

| Hành vi cố tình sai | Kết quả cục bộ mong đợi |
|---|---|
| In `hello` lên stdout rồi flush | `PROTOCOL` |
| Hỏi `? 0` hoặc `? 101` | `PROTOCOL` |
| In `? abc` hoặc thêm token thứ ba | `PROTOCOL` |
| Với `x=73`, hỏi `? 1` đủ 8 lần và đọc phản hồi từng lần | `QUERY_LIMIT` ở lần thứ 8 |
| Với `x=73`, nộp `! 72` | `WA` |
| Thoát trước khi gửi `! a` | `EOF` |
| In một truy vấn nhưng không flush, sau đó chờ phản hồi | Có thể `IDLE` do truy vấn vẫn nằm trong bộ đệm |
| In truy vấn không có xuống dòng, flush rồi chờ | `IDLE` vì chưa có một dòng lệnh hoàn chỉnh |
| In đáp án đúng rồi in thêm một dòng lên stdout | `PROTOCOL` |
| In đáp án đúng, đóng stdout nhưng không thoát | Timeout khi chờ tiến trình kết thúc |
| In đáp án đúng rồi thoát với mã khác `0` | `RE` |

Thiếu flush là lỗi phụ thuộc cơ chế đệm: một số môi trường có thể vô tình đẩy dữ liệu ra sớm. Không nên kết luận “đã flush đúng” chỉ vì một lần chạy không treo. Mẫu C++ tắt liên kết tự flush giữa `cin` và `cout`, nên phải flush rõ ràng trước khi chờ phản hồi.

Các nhãn trong bảng là quy ước của bộ chạy này, không phải tên verdict thống nhất giữa các nền tảng. Khi nhiều lỗi xảy ra cùng lúc, bộ chạy thường chỉ báo lỗi quan sát được đầu tiên.

### 6.3. Kiểm tra riêng logic chấm

Không cần mở tiến trình để kiểm tra `Judge.handle`. Có thể tạo một đối tượng với `secret=73`, rồi đưa lần lượt các byte lệnh:

```python
judge = Judge(73)
assert judge.handle(b"? 50\n") == (">", False)
assert judge.handle(b"? 75\n") == ("<", False)
assert judge.used == 2
assert judge.handle(b"! 73\n") == (None, True)
```

Ngoài nhánh đúng, cần kiểm tra rằng những dòng như `b"? 0\n"`, `b"? 1 extra\n"` và `b"! 72\n"` ném lỗi tương ứng. Mỗi kiểm tra độc lập dùng một trạng thái mới, trừ khi mục đích là kiểm tra chuyển trạng thái như lệnh xuất hiện sau đáp án cuối.

Việc này kiểm tra logic so sánh, đếm truy vấn và kiểm tra cú pháp, nhưng **không** kiểm tra flush hay deadlock. Hai nhóm kiểm tra bổ sung cho nhau.

## 7. Đọc nhật ký để tìm lỗi nhanh

Khi một ca thất bại, giữ lại ít nhất:

- Dữ liệu ẩn hoặc seed tạo dữ liệu.
- Lệnh chạy và phiên bản lời giải đang thử.
- Các dòng `J>` và `S>` theo đúng thứ tự.
- Số truy vấn đã dùng, verdict và mã thoát nếu có.

Một số mẫu chẩn đoán:

**Nhật ký dừng sau `J> 100 7`.** Chưa nhận được dòng lệnh hoàn chỉnh. Lời giải có thể đang đọc nhầm thêm input, đang chờ một giá trị mà giao thức không cung cấp, chưa flush hoặc chưa xuống dòng.

**Đã có `S> b'? 50\n'` rồi `J> >`, sau đó treo.** Truy vấn đầu đã tới nơi. Kiểm tra lời giải có đọc đúng kiểu dữ liệu phản hồi không; ví dụ đọc một số nguyên khi phía chấm gửi ký tự `>` sẽ làm trạng thái luồng nhập lỗi.

**Vượt ngân sách dù khoảng tìm kiếm nhỏ dần.** Kiểm tra truy vấn có bị in hai lần, biến đếm có bỏ qua truy vấn lặp, hoặc điều kiện dừng có hỏi thêm khi đã có thể kết luận không.

**Chỉ sai ở `1` hoặc `100`.** Ưu tiên kiểm tra khoảng đóng/mở và điều kiện `low <= high`, thay vì lập tức tăng timeout.

**Thấy `=` nhưng không có `!`.** Thuật toán tìm được số nhưng chương trình chưa hoàn thành giao thức nộp đáp án.

Không sửa một lỗi treo bằng cách luôn tăng timeout. Trước hết xác định phía nào đang chờ dữ liệu của phía nào. Timeout là triệu chứng; thứ tự đọc/ghi và flush mới thường là nguyên nhân.

## 8. Mở rộng cho bài tương tác khác

### Nhiều test trong cùng một tiến trình

Chỉ hỗ trợ nếu đề thật quy định như vậy. Cần xác định rõ ai gửi số lượng test, khi nào bắt đầu ca tiếp theo và ngân sách được đặt lại ở đâu. Không tùy ý gộp nhiều ca vì có thể tạo một giao thức khác đề.

### Dữ liệu ngẫu nhiên có thể tái hiện

Khi miền ẩn lớn, sinh dữ liệu bằng seed cố định rồi ghi seed vào nhật ký. Mỗi seed phải tạo một trạng thái nhất quán cho cả phiên. Khi tìm được lỗi, giữ nguyên ca lỗi để đối chiếu các lần sửa, thay vì chỉ chạy một tập seed mới.

### Interactor thích nghi

Một số đề cho phép phía chấm lựa chọn phản hồi dựa trên lịch sử truy vấn, miễn là vẫn tồn tại dữ liệu ẩn phù hợp với toàn bộ lịch sử. Khi đó interactor cần duy trì tập ứng viên hoặc một biểu diễn tương đương. Không được biến interactor cố định thành “đối thủ thích nghi” nếu đề không cho phép, cũng không được chọn tùy tiện các câu trả lời mâu thuẫn.

### Giới hạn tài nguyên sát thực tế hơn

Có thể bổ sung giới hạn tổng byte đầu ra, tổng thời gian, bộ nhớ và lưu lượng truy vấn. Phân biệt thời gian thực với thời gian CPU; đợi phản hồi qua pipe có thể làm tăng thời gian thực mà không tiêu tốn nhiều CPU. Những cơ chế này cần được thiết kế riêng cho nền tảng chạy, không thể thay hoàn toàn bằng timeout đọc một dòng.

## 9. Checklist trước khi tin kết quả cục bộ

- [ ] Giao thức, chiều so sánh và điều kiện kết thúc được viết rõ.
- [ ] Trạng thái ẩn nhất quán với toàn bộ phản hồi.
- [ ] Ngân sách chỉ đếm đúng loại lệnh và được kiểm tra trước khi trả lời.
- [ ] Có giới hạn dòng, timeout, xử lý EOF và mã thoát.
- [ ] Stdout là kênh giao thức; debug đi qua stderr.
- [ ] Lời giải flush trước mỗi lần chờ phản hồi.
- [ ] Đáp án cuối được kiểm tra và không cho phép stdout phát sinh sau đó.
- [ ] Có các ca biên, ca đúng và chương trình cố tình sai để thử bộ chấm.
- [ ] Mỗi ca lỗi giữ được dữ liệu ẩn hoặc seed cùng nhật ký hội thoại.
- [ ] Đã đối chiếu lại với giao thức đề thật trước khi nộp.

Một bộ mô phỏng đáng tin cậy không chỉ trả lời “đáp án có đúng không”, mà còn chỉ ra **phiên trao đổi có hợp lệ không, dừng ở đâu và có thể tái hiện thế nào**. Đó là công cụ quan trọng để sửa lỗi bài tương tác mà không phải tiêu tốn nhiều lần nộp lên hệ thống chấm.
