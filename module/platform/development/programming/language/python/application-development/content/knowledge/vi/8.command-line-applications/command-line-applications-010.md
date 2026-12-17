# Xử lý ngắt từ người dùng và dọn dẹp tài nguyên trước khi thoát

> **Trọng tâm bài học:** Thiết kế CLI Python dừng theo yêu cầu mà vẫn đóng tài nguyên, bảo vệ kết quả đã công bố và trả mã thoát đúng. **Nguyên tắc cốt lõi:** Đặt quyền sở hữu tài nguyên trong `with`/`finally`, nhận yêu cầu dừng ở biên CLI và chỉ công bố dữ liệu tại điểm đã xác định rõ.

## Mục tiêu học tập

- Phân biệt `SIGINT`, `SIGTERM`, `KeyboardInterrupt` và giới hạn của việc dọn dẹp khi tiến trình bị dừng cưỡng bức.
- Tổ chức quyền sở hữu tài nguyên bằng context manager, `finally` và `ExitStack` mà không nuốt lỗi gốc.
- Thiết kế handler ngắn, checkpoint an toàn và chính sách mã thoát cho một tác vụ CLI.
- Áp dụng đầu ra tạm và `os.replace()` để bảo vệ kết quả cũ khi hủy trước lúc công bố.
- Kiểm chứng việc hủy bằng trạng thái dữ liệu, phần tạm, handler và mã thoát thay vì chỉ quan sát tiến trình đã dừng.

Một công cụ dòng lệnh không chỉ cần chạy đúng khi mọi việc thuận lợi. Nó còn phải dừng có kiểm soát khi người dùng nhấn `Ctrl+C`, khi hệ thống yêu cầu tiến trình kết thúc, hoặc khi một bước xử lý phát sinh lỗi. Nếu chỉ làm cho thông báo lỗi biến mất, chương trình vẫn có thể để lại tệp kết quả dang dở, giao dịch chưa kết thúc hoặc tiến trình con tiếp tục chạy.

Bài học này tập trung vào ứng dụng CLI Python: xác định nơi nhận yêu cầu dừng, tổ chức quyền sở hữu tài nguyên, lựa chọn trạng thái kết thúc và kiểm tra việc dọn dẹp. Những nguyên tắc này cũng hữu ích khi CLI dùng chung lớp truy cập cơ sở dữ liệu hay gọi API với ứng dụng web, nhưng không thay thế cơ chế quản lý vòng đời của máy chủ WSGI hoặc ASGI.

## 1. Hiểu đúng điều gì xảy ra khi người dùng ngắt chương trình

### `Ctrl+C`, `SIGINT` và `KeyboardInterrupt`

Trong terminal thông thường, `Ctrl+C` gửi tín hiệu ngắt `SIGINT` tới nhóm tiến trình tiền cảnh. Với cách xử lý mặc định của Python, tín hiệu này thường được chuyển thành ngoại lệ `KeyboardInterrupt` trong luồng chính.

```python
try:
    while True:
        item = read_next_item()
        process(item)
except KeyboardInterrupt:
    print("Đã nhận yêu cầu dừng.")
```

Đoạn trên chỉ minh họa chỗ nhận ngắt. Nó chưa chứng minh rằng tài nguyên đã được đóng hoặc kết quả chưa hoàn chỉnh đã được xử lý đúng.

`KeyboardInterrupt` kế thừa trực tiếp từ `BaseException`, không phải `Exception`. Vì vậy:

```python
try:
    run_job()
except Exception:
    report_error()
```

không bắt `KeyboardInterrupt`. Đây thường là hành vi mong muốn: một hàm nghiệp vụ bắt lỗi thông thường không nên vô tình nuốt lệnh hủy của người dùng.

Không sửa bằng cách bắt `BaseException` ở mọi nơi. Nhánh đó cũng bắt những ngoại lệ điều khiển vòng đời khác, chẳng hạn `SystemExit`. Nếu thật sự cần bắt để thực hiện một thao tác rất hẹp, phải phát sinh lại ngoại lệ ngay sau đó; phần lớn trường hợp nên dùng `finally` hoặc context manager.

### Yêu cầu kết thúc không phải lúc nào cũng là `KeyboardInterrupt`

Trên hệ thống POSIX, `SIGTERM` thường được dùng để yêu cầu tiến trình kết thúc. Python không mặc định biến `SIGTERM` thành `KeyboardInterrupt`. Muốn xử lý `SIGTERM` theo cùng chính sách dừng mềm, CLI phải chủ động đăng ký handler phù hợp.

Ngược lại, `SIGKILL` trên POSIX không thể bị bắt hoặc trì hoãn để dọn dẹp. Khi tiến trình bị kết thúc cưỡng bức, mất điện hoặc gặp sự cố nghiêm trọng, không thể trông đợi `finally` chạy. Thiết kế tốt vì thế có hai lớp:

1. **Dừng có kiểm soát:** ngừng nhận thêm việc, hoàn tất hoặc hủy phần đang làm, giải phóng tài nguyên.
2. **Phục hồi sau khi dừng đột ngột:** dùng giao dịch, kết quả tạm và thao tác có thể chạy lại để không phụ thuộc hoàn toàn vào mã dọn dẹp.

### Xác định chính sách trước khi viết handler

Với mỗi tác vụ, hãy trả lời ba câu hỏi:

- Nếu đang xử lý dở một đơn vị công việc, có thể bỏ đơn vị đó hay phải hoàn tất?
- Kết quả đã công bố trước đó có được giữ lại không?
- Tác vụ có thể mất bao lâu để tới điểm dừng tiếp theo?

Ví dụ, công cụ chuyển đổi một tệp có thể chỉ công bố đầu ra sau khi xử lý xong toàn bộ. Công cụ nhập một triệu bản ghi lại có thể cần lưu tiến độ theo từng lô và tiếp tục từ lô cuối đã commit. Không có một handler chung nào tự quyết định đúng cả hai chính sách.

## 2. Tách trách nhiệm: nghiệp vụ, tài nguyên và biên CLI

Một cấu trúc dễ kiểm tra tách biên CLI, tác vụ và phạm vi tài nguyên. Sơ đồ sau thể hiện cả luồng công việc và đường đi của yêu cầu dừng:

```mermaid
flowchart TD
    A["Biên CLI: đọc tham số, cài handler"] --> B["Tác vụ: mở tài nguyên trong phạm vi sở hữu"]
    B --> C{"Checkpoint: có yêu cầu dừng?"}
    S["SIGINT hoặc SIGTERM"] --> H["Handler chỉ ghi nhận yêu cầu"]
    H --> C
    C -->|Có| D["Phát sinh ngoại lệ hủy"]
    C -->|Không| E["Xử lý một đơn vị công việc"]
    E --> F{"Còn công việc?"}
    F -->|Có| C
    F -->|Không| G["Đóng đầu ra tạm, kiểm tra lần cuối rồi công bố"]
    D --> I["Rời phạm vi và dọn tài nguyên"]
    G --> I
    I --> J["Biên CLI: thông báo và chọn mã thoát"]
```

Hàm xử lý dữ liệu không nên tự gọi `sys.exit()` vì người gọi có thể là bài kiểm thử, một CLI khác hoặc dịch vụ web. Nó nên trả kết quả hoặc phát sinh ngoại lệ có ý nghĩa. Biên CLI mới chuyển kết quả đó thành thông báo và mã thoát.

Một khung tối thiểu dùng cách nhận `KeyboardInterrupt` mặc định:

```python
import sys


def main() -> int:
    try:
        run_job()
    except KeyboardInterrupt:
        print("Đã hủy theo yêu cầu người dùng.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

`130` là quy ước phổ biến trên shell POSIX cho `128 + SIGINT`, không phải yêu cầu bắt buộc cho mọi nền tảng hay mọi ứng dụng. Điều quan trọng là tài liệu CLI và hệ thống gọi nó hiểu cùng một quy ước. Thông báo hủy nên đi tới `stderr`; `stdout` dành cho kết quả mà chương trình khác có thể đọc qua pipeline.

`run_job()` vẫn phải tự quản lý tài nguyên. Bắt ngắt ở `main()` không thay thế các phạm vi `with` ở bên trong.

## 3. Dùng phạm vi tài nguyên thay vì nhớ gọi `close()`

### Context manager cho tài nguyên có vòng đời xác định

```python
from pathlib import Path


def copy_text(source: Path, destination: Path) -> None:
    with source.open("r", encoding="utf-8") as reader:
        with destination.open("w", encoding="utf-8") as writer:
            for line in reader:
                writer.write(line)
```

Khi khối lệnh kết thúc bình thường, có lỗi đọc/ghi hoặc có `KeyboardInterrupt`, các context manager sẽ thoát theo thứ tự ngược lúc mở. Nếu mở `writer` thất bại, `reader` đã mở trước đó vẫn được đóng.

Tuy nhiên, ví dụ này vẫn có một lỗi về **tính đúng của đầu ra**: mở tệp đích bằng chế độ `w` làm mất nội dung cũ ngay lập tức, và ngắt giữa chừng để lại tệp mới chưa hoàn chỉnh. Đóng tệp đúng chưa đồng nghĩa với khôi phục được trạng thái dữ liệu.

Ngoài ra, không được giả định mọi context manager đều có cùng ý nghĩa. Với tệp, thoát khối thường đóng tệp. Với kết nối cơ sở dữ liệu, context manager có thể chỉ commit/rollback giao dịch mà không đóng kết nối. Phải hiểu hợp đồng của thư viện đang dùng.

### `try/finally` khi tài nguyên không hỗ trợ `with`

```python
resource = acquire_resource()
try:
    use_resource(resource)
finally:
    release_resource(resource)
```

Đặt `try` ngay sau khi lấy được tài nguyên, không chèn thêm bước có thể lỗi vào giữa. Nếu `acquire_resource()` thất bại, không có tài nguyên hoàn chỉnh để đoạn `finally` này giải phóng.

Với nhiều tài nguyên phụ thuộc nhau, việc gộp mọi lời gọi `close()` vào một `finally` dễ bị lỗi: nếu lần đóng đầu tiên phát sinh ngoại lệ, các lời gọi phía sau không chạy. Nên dùng các context manager lồng nhau hoặc `ExitStack` thay vì tự mô phỏng cơ chế đó bằng nhiều biến cờ.

### `ExitStack` cho số tài nguyên thay đổi

```python
from contextlib import ExitStack


def read_headers(paths):
    with ExitStack() as stack:
        readers = [
            stack.enter_context(path.open("r", encoding="utf-8"))
            for path in paths
        ]
        return [reader.readline() for reader in readers]
```

Nếu mở tệp thứ ba thất bại, hai tệp đã mở được đóng. Khi kết thúc bình thường, toàn bộ tệp cũng được đóng theo thứ tự ngược. `ExitStack.callback()` còn có thể đăng ký một hàm giải phóng riêng sau khi lấy được tài nguyên không hỗ trợ context manager.

Không trả về các `reader` để dùng sau khi thoát `with`: chúng đã đóng. Phạm vi sở hữu phải bao trùm cả thời gian sử dụng tài nguyên.

## 4. Tránh làm mất lỗi gốc khi dọn dẹp

`finally` chạy trước khi giá trị `return` thực sự được trả về và trong quá trình ngoại lệ lan ra. Vì vậy, `return` trong `finally` có thể nuốt cả lỗi lẫn yêu cầu hủy:

```python
# Không làm như vậy.
try:
    perform_work()
finally:
    return 0
```

Tương tự, nếu `cleanup()` phát sinh ngoại lệ mới, ngoại lệ đó có thể trở thành lỗi nổi bật ở biên CLI, còn lỗi ban đầu chỉ nằm trong chuỗi ngữ cảnh. Không nên giải quyết bằng `except: pass` vì khi đó lỗi giải phóng tài nguyên bị che giấu hoàn toàn.

Một chính sách hợp lý là:

- Thao tác giải phóng càng nhỏ, ít phụ thuộc và có giới hạn thời gian càng tốt.
- Không coi lỗi của bước dọn dẹp quan trọng là thành công.
- Nếu cần tiếp tục giải phóng các tài nguyên khác sau một lỗi, dùng cơ chế quản lý nhiều tài nguyên phù hợp và ghi nhận lỗi, thay vì bỏ qua im lặng.
- Chỉ bỏ qua một lỗi cụ thể khi trạng thái đó đúng với ý nghĩa của thao tác.

Ví dụ, xóa một tệp tạm đã không còn tồn tại có thể được coi là hoàn tất:

```python
from pathlib import Path


def remove_temp(path: Path) -> None:
    path.unlink(missing_ok=True)
```

Nhưng `missing_ok=True` không bỏ qua lỗi quyền truy cập và cũng không biến việc xóa tùy ý thành an toàn. Chỉ xóa đường dẫn do chính tác vụ tạo và sở hữu, không đoán tên tệp tạm rồi xóa theo mẫu rộng.

Dọn dẹp nên có tính **gọi lại an toàn** khi có thể: gọi lần hai không làm hỏng trạng thái đã đúng. Điều đó không có nghĩa mọi tài nguyên đều hỗ trợ `close()` lặp lại hoặc mọi hàm hủy đều tự nhiên an toàn; hợp đồng này cần được thiết kế và kiểm tra.

## 5. Hai cách nhận yêu cầu dừng

### Cách A: để `KeyboardInterrupt` lan tới biên CLI

Đây là lựa chọn đơn giản cho nhiều công cụ ngắn, dùng tài nguyên nằm trong các khối `with`. Khi `Ctrl+C` đến, ngoại lệ làm thoát các phạm vi tài nguyên rồi được chuyển thành thông báo hủy ở `main()`.

Ưu điểm là ít mã và phản hồi tự nhiên. Hạn chế là ngoại lệ có thể xuất hiện ở một thời điểm không thuận lợi cho thao tác nhiều bước. Nếu người dùng tiếp tục nhấn `Ctrl+C` trong lúc dọn dẹp, một `KeyboardInterrupt` khác có thể làm gián đoạn chính việc dọn dẹp.

Không được hứa rằng một khối `finally` sẽ hoàn thành bất chấp mọi ngắt. Nó chỉ là cơ chế bảo đảm cấu trúc luồng điều khiển trong điều kiện tiến trình còn được thực thi bình thường.

### Cách B: handler chỉ ghi nhận yêu cầu, tác vụ dừng tại checkpoint

Với tác vụ dài hoặc có bước cần giữ nguyên vẹn, handler có thể chỉ đặt một cờ. Tác vụ kiểm tra cờ tại các điểm dừng an toàn, còn việc đóng tài nguyên vẫn nằm trong `with`/`finally`.

```text
SIGINT hoặc SIGTERM
        │
        ▼
handler đặt cờ dừng
        │
        ▼
checkpoint giữa các đơn vị công việc
        │
        ▼
thoát phạm vi tài nguyên → báo hủy → mã thoát khác 0
```

Handler nên ngắn: không commit cơ sở dữ liệu, không gọi API, không chờ tiến trình con, không thực hiện chuỗi logging phức tạp. Làm việc lớn tại đó dễ tạo tái nhập hoặc phụ thuộc vào trạng thái đang thay đổi.

Trong Python, handler tín hiệu được thực thi ở luồng chính của interpreter chính, và việc đăng ký handler bằng `signal.signal()` cũng phải thực hiện ở luồng đó. Tín hiệu không phải cơ chế để ép một thread bất kỳ phát sinh ngoại lệ.

Một cờ dừng cũng không tự đánh thức mọi thao tác chặn. Một số lời gọi có thể được tiếp tục/chạy lại sau tín hiệu nếu handler trở về bình thường. Đọc từ pipe, chờ mạng không timeout hay một hàm C chạy lâu có thể khiến CLI chưa tới checkpoint. Muốn phản hồi nhanh phải thiết kế timeout, kích thước lô và cách chờ có thể hủy phù hợp.

## 6. Ví dụ hoàn chỉnh: chuyển đổi tệp và chỉ công bố kết quả đầy đủ

Ví dụ dưới đây dành cho Python 3.10 trở lên, minh họa CLI chạy trên môi trường POSIX. Chương trình đọc tệp UTF-8 theo dòng, chuyển chữ thành chữ hoa và chuẩn hóa kết thúc mỗi dòng thành `\n`.

**Kịch bản cụ thể:** Cần chuyển `source.txt` chứa đúng `xin chào\npython\n` thành `result.txt`; tệp đích hiện chứa `previous\n`. Khi thành công, nội dung đích phải là `XIN CHÀO\nPYTHON\n`, thông báo `Đã ghi 2 dòng vào result.txt` đi tới `stderr`, `stdout` rỗng và mã thoát là `0`. Nếu hủy tại checkpoint trước lúc công bố, đầu ra cũ `previous\n` phải còn nguyên; một tệp không phải UTF-8 cũng không được thay thế kết quả cũ.

Chính sách đã chọn:

- Kết quả ghi vào một thư mục tạm riêng bên cạnh tệp đích.
- Chỉ thay tệp đích sau khi đã đọc và ghi xong, đóng các tệp, đồng thời qua checkpoint cuối.
- Nếu hủy trước thời điểm công bố, giữ nguyên tệp đích cũ và xóa phần tạm.
- `SIGINT` hoặc `SIGTERM` chỉ ghi nhận yêu cầu đầu tiên. Các yêu cầu tiếp theo không ép ngắt phần dọn dẹp trong phạm vi handler này.
- Tệp nguồn và thư mục chứa tệp đích phải tồn tại; chương trình không tự tạo cây thư mục.

Lưu mã ví dụ thành `normalize_cli.py` khi thực hành:

```python
import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import signal
import sys
import tempfile


@dataclass
class StopState:
    signum: int | None = None


class StopRequested(Exception):
    def __init__(self, signum: int) -> None:
        super().__init__(f"stop requested by signal {signum}")
        self.signum = signum


def check_stop(state: StopState) -> None:
    if state.signum is not None:
        raise StopRequested(state.signum)


@contextmanager
def capture_stop_signals(state: StopState):
    previous_handlers = {}

    def remember_stop(signum, frame):
        if state.signum is None:
            state.signum = signum

    try:
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous_handlers[signum] = signal.signal(signum, remember_stop)
        yield
    finally:
        for signum, handler in reversed(list(previous_handlers.items())):
            signal.signal(signum, handler)


def convert(source: Path, destination: Path, state: StopState) -> int:
    line_count = 0

    # Cùng thư mục cha giúp tránh đổi tên qua hai filesystem khác nhau.
    with tempfile.TemporaryDirectory(
        prefix=f".{destination.name}.",
        dir=destination.parent,
    ) as temp_dir:
        staging = Path(temp_dir) / "result.tmp"

        with source.open("r", encoding="utf-8") as reader:
            with staging.open("w", encoding="utf-8", newline="\n") as writer:
                for line in reader:
                    check_stop(state)
                    writer.write(line.rstrip("\r\n").upper() + "\n")
                    line_count += 1

                check_stop(state)

        # Đây là checkpoint cuối trước quyết định công bố kết quả.
        check_stop(state)
        os.replace(staging, destination)

    return line_count


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Chuyển tệp UTF-8 thành chữ hoa bằng đầu ra tạm."
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    state = StopState()

    try:
        with capture_stop_signals(state):
            count = convert(args.source, args.destination, state)
    except StopRequested as exc:
        print(
            f"Đã hủy theo tín hiệu {exc.signum}; chưa công bố kết quả mới.",
            file=sys.stderr,
        )
        return 128 + int(exc.signum)
    except KeyboardInterrupt:
        # Dự phòng cho KeyboardInterrupt phát sinh ngoài cơ chế cờ dừng.
        print("Đã ngắt chương trình.", file=sys.stderr)
        return 130
    except (OSError, UnicodeError) as exc:
        print(f"Không thể hoàn tất: {exc}", file=sys.stderr)
        return 1

    print(f"Đã ghi {count} dòng vào {args.destination}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

### Ba quyết định thiết kế cần kiểm chứng

1. **Phân tách yêu cầu hủy và giải phóng tài nguyên:** Handler chỉ lưu tín hiệu đầu tiên; `StopRequested` phát sinh tại checkpoint. Nhờ vậy việc hủy đi qua cùng các phạm vi `with` như lỗi đọc/ghi, thay vì thực hiện thao tác tệp trong handler. Quy tắc luồng chính và độ trễ handler được mô tả trong [tài liệu Python về signal](https://docs.python.org/3/library/signal.html).
2. **Đóng đầu ra trước khi thay tên đích:** Kết quả được tạo trong thư mục tạm cùng thư mục cha với đích; lỗi ghi hoặc lỗi đóng không làm mất tệp cũ. Chỉ sau checkpoint cuối mới gọi `os.replace()`, tạo một ranh giới công bố dễ mô tả và kiểm thử; xem hợp đồng trong [tài liệu Python về os.replace](https://docs.python.org/3/library/os.html#os.replace).
3. **Đặt thay đổi toàn tiến trình trong một phạm vi:** `capture_stop_signals()` khôi phục handler cũ khi rời khối, còn `TemporaryDirectory` sở hữu phần tạm. Hai trách nhiệm tách biệt này tránh để một lần chạy ảnh hưởng đến người gọi tiếp theo và không đòi hàm chuyển đổi tự quyết định mã thoát.

### Luồng chạy bình thường

```bash
python normalize_cli.py source.txt result.txt
```

1. Cài handler và giữ lại handler cũ để khôi phục khi rời phạm vi.
2. Tạo thư mục tạm có tên riêng, rồi mở nguồn và đầu ra tạm.
3. Xử lý từng dòng, kiểm tra yêu cầu dừng trước mỗi lần chuyển đổi.
4. Đóng cả hai tệp. Việc đóng đầu ra có thể phát hiện lỗi flush; nếu lỗi xảy ra thì chưa gọi `os.replace()`.
5. Kiểm tra yêu cầu dừng lần cuối, thay thế tên đích bằng kết quả hoàn chỉnh.
6. Dọn thư mục tạm, khôi phục handler và kết thúc với mã `0`.

### Luồng hủy trước lúc công bố

Khi có yêu cầu dừng, handler chỉ gán `state.signum`. Ở checkpoint tiếp theo, `StopRequested` được phát sinh. Ngoại lệ rời các khối `with`, đóng tệp và xóa thư mục tạm trước khi `main()` thông báo hủy. Ngoại lệ được bắt riêng, không bị trộn với lỗi đọc tệp hoặc lỗi mã hóa.

Handler cũ được khôi phục trong `finally`, kể cả nếu cài một handler khác thất bại giữa chừng. Đây là trách nhiệm quan trọng khi một hàm thay đổi trạng thái toàn tiến trình. Thư viện dùng chung thường không nên tự cài handler; biên chương trình là nơi quyết định chính sách đó.

### Điều ví dụ bảo đảm và điều không bảo đảm

`os.replace()` thay thế tên đích khi thao tác thành công. Đặt tệp tạm cùng thư mục cha giúp giữ thao tác đổi tên trong cùng filesystem; trên POSIX, việc đổi tên thành công có tính nguyên tử ở mức quan sát tên tệp. Người đọc tệp đích không nên thấy trạng thái mà chương trình đang ghi dở vào chính tên đích đó.

Tuy nhiên, cần phân biệt:

- **Nguyên tử về công bố** không đồng nghĩa **bền vững sau mất điện**. Yêu cầu bền vững nghiêm ngặt cần xem xét đồng bộ tệp, thư mục và bảo đảm của filesystem; ví dụ chưa thực hiện chính sách đó.
- Tệp kết quả mới không tự kế thừa mọi quyền truy cập, metadata hay thuộc tính của tệp đích cũ. Nếu công cụ phải bảo toàn chúng, đó là một yêu cầu riêng cần triển khai.
- Ví dụ không khóa tệp đích. Hai tác vụ đồng thời ghi cùng một đích có thể thay kết quả của nhau.
- Nếu thao tác thay thế đã thành công rồi việc xóa thư mục tạm thất bại, CLI có thể báo lỗi dù kết quả đã được công bố. Mã lỗi không luôn đồng nghĩa mọi tác dụng trước đó đã được hoàn tác.
- Có một khoảng rất ngắn giữa checkpoint cuối và thao tác thay thế. Chính sách ở đây là đi tiếp với quyết định công bố sau checkpoint đó. Không có cam kết rằng mọi tín hiệu đến sát thời điểm hoàn tất đều biến thành hủy.
- Một dòng quá lớn, filesystem chậm hoặc thao tác C kéo dài có thể làm tăng độ trễ tới checkpoint. Cần thay đổi đơn vị xử lý nếu độ trễ đó không chấp nhận được.

Nếu cần phục hồi cả sau khi tiến trình bị cưỡng bức dừng, hãy thiết kế thêm nhận diện phần tạm thuộc tác vụ nào, thời hạn của nó và điều kiện xóa an toàn. Không quét xóa mọi thư mục có tiền tố giống nhau vì một tiến trình khác có thể vẫn đang dùng chúng.

## 7. Chọn mã thoát và thông báo có thể dùng trong tự động hóa

Một hợp đồng CLI có thể quy định:

| Tình huống | Mã ví dụ | Ý nghĩa với chương trình gọi |
|---|---:|---|
| Hoàn tất theo hợp đồng | `0` | Có thể dùng kết quả |
| Lỗi thao tác hoặc dữ liệu | `1` | Không coi lần chạy là thành công |
| Tham số không hợp lệ do `argparse` xử lý | `2` | Kiểm tra cách gọi |
| Hủy theo `SIGINT` trong ví dụ POSIX | `130` | Người dùng đã yêu cầu ngắt |
| Dừng theo `SIGTERM` trong ví dụ POSIX | `143` | Đã nhận yêu cầu kết thúc |

Các mã `130` và `143` trong ví dụ là mã CLI chủ động trả về. Chúng không nhất thiết giống cách một thư viện giám sát biểu diễn tiến trình bị hệ điều hành kết thúc trực tiếp bằng tín hiệu. Chẳng hạn, giao diện chờ tiến trình có thể biểu diễn việc chết bởi tín hiệu khác với một mã thoát thông thường. Không trộn hai cách diễn giải khi viết bộ điều phối.

Không trả `0` chỉ vì đã bắt được ngoại lệ. Với shell script, điều đó có thể làm bước tiếp theo gửi đi một báo cáo chưa hoàn chỉnh hoặc đánh dấu một lần nhập dữ liệu là đã thành công.

Thông báo nên phản ánh trạng thái đã biết:

```text
Đã hủy; tệp kết quả cũ được giữ nguyên.
```

chỉ phù hợp khi cơ chế thực sự bảo đảm điều đó tại nhánh hủy. Nếu tác vụ commit theo lô, cần nói rõ tiến độ đã lưu, thay vì thông báo “không có thay đổi” một cách sai lệch.

Không in traceback cho một lần hủy đã được dự kiến. Ngược lại, đừng bắt mọi `Exception` chỉ để in “Đã hủy”: lỗi lập trình cần được nhận diện là lỗi, có đủ thông tin chẩn đoán theo chính sách logging của ứng dụng.

## 8. Khi CLI có thêm cơ sở dữ liệu, mạng hoặc tiến trình nền

### Kết nối cơ sở dữ liệu: đóng không thay cho quyết định giao dịch

Nếu một nhóm cập nhật phải cùng thành công, ranh giới giao dịch cần bao quanh cả nhóm. Khi hủy trước commit, rollback theo API của thư viện. Đừng đặt `commit()` trong `finally`, vì `finally` cũng chạy khi lỗi hoặc ngắt.

Với tác vụ nhiều lô, cần phân biệt “đã đọc”, “đã xử lý trong bộ nhớ” và “đã commit”. Chỉ lưu mốc tiếp tục tương ứng với dữ liệu thực sự đã commit, hoặc thiết kế cách đối chiếu để chạy lại không tạo bản ghi trùng.

Đóng kết nối, trả kết nối về pool và hoàn tất giao dịch là các thao tác có liên quan nhưng không đồng nghĩa. Nếu CLI dùng chung lớp dữ liệu với dịch vụ web, chính sách của pool không được che khuất quyền sở hữu kết nối của tác vụ CLI.

### HTTP và thao tác từ xa: hủy chờ không chắc đã hủy tác dụng

Đặt timeout cho kết nối và phản hồi theo API của HTTP client. Không có timeout thì cờ dừng có thể đã được bật nhưng tác vụ vẫn mắc ở một lần gọi mạng.

Nếu đã gửi yêu cầu tạo dữ liệu rồi bị ngắt trước khi nhận phản hồi, trạng thái từ xa có thể chưa rõ: máy chủ có thể đã hoàn tất. Không tự động gửi lại vô điều kiện. Dùng khóa chống trùng khi API hỗ trợ, mã tác vụ hoặc thao tác truy vấn trạng thái để xác minh trước khi thử lại.

### Thread, tiến trình con và tác vụ nền

Một lệnh `close()` ở thread chính không tự hủy toàn bộ công việc nền. Với thread, thường cần một cờ/sự kiện dừng chung, vòng lặp kiểm tra nó và thời gian chờ `join()` hợp lý. Không có cơ chế tổng quát an toàn để cưỡng bức kết thúc một thread Python bất kỳ mà vẫn bảo đảm trạng thái của nó.

Với tiến trình con do CLI sở hữu, quy trình dừng thường là:

1. Ngừng cấp thêm công việc.
2. Yêu cầu tiến trình con kết thúc bằng cơ chế đã thống nhất.
3. Chờ với timeout.
4. Nếu quá hạn, áp dụng chính sách cưỡng bức đã công bố.
5. Gọi cơ chế chờ để thu hồi trạng thái kết thúc của tiến trình con.

Không giả định nhận `Ctrl+C` ở tiến trình cha đồng nghĩa mọi tiến trình con đã dừng. Hành vi phụ thuộc terminal, nhóm tiến trình, cách khởi chạy và hệ điều hành. Cũng không giả định dừng một tiến trình con sẽ dừng cả cây hậu duệ. Chỉ điều khiển tiến trình do ứng dụng tạo và sở hữu; không tìm theo tên rồi kết thúc một cách rộng rãi.

Nếu thu `stdout`/`stderr` của tiến trình con qua pipe, cần sử dụng cơ chế đọc/chờ phù hợp để không bị kẹt vì pipe đầy trong lúc đang dọn dẹp.

### CLI bất đồng bộ

Trong CLI dùng `asyncio`, hủy một task không thay thế đóng mọi tài nguyên của task đó. Dùng `async with` và `try/finally` cho tài nguyên bất đồng bộ, đồng thời để tín hiệu hủy lan truyền sau khi giải phóng phần mà task sở hữu. Nếu chủ động bắt `asyncio.CancelledError`, thông thường cần phát sinh lại sau bước dọn dẹp có giới hạn.

Không đặt một chính sách signal toàn tiến trình trong thư viện dùng chung rồi mong nó phù hợp với cả CLI và máy chủ ASGI. Đối tượng sở hữu vòng lặp và vòng đời ứng dụng phải quyết định cách chuyển tín hiệu hệ điều hành thành yêu cầu hủy tác vụ.

## 9. Vì sao `atexit` không phải kế hoạch dọn dẹp chính

`atexit` hữu ích cho một số công việc ngắn khi interpreter kết thúc bình thường, nhưng không nên là nơi duy nhất đóng giao dịch, gửi dữ liệu quan trọng hoặc dừng worker.

| Cơ chế | Vai trò phù hợp | Giới hạn cần nhớ |
|---|---|---|
| `with` / `finally` | Vòng đời tài nguyên trong phạm vi xử lý | Có thể bị ngắt tiếp hoặc không chạy khi tiến trình bị cưỡng bức kết thúc |
| Handler tín hiệu | Ghi nhận và điều phối yêu cầu dừng | Không xử lý được mọi tín hiệu, không tự hủy lời gọi đang chặn |
| `atexit` | Công việc phụ ngắn khi thoát bình thường | Không chạy trong mọi kiểu kết thúc |
| Giao dịch / đầu ra tạm / checkpoint | Giữ tính đúng và khả năng phục hồi | Cần thiết kế hợp đồng dữ liệu, không tự xuất hiện nhờ bắt ngoại lệ |

`sys.exit()` phát sinh `SystemExit`, nên trong luồng thoát bình thường các `finally` và context manager đang bao quanh vẫn được xử lý. Nó không phải lệnh “giết ngay tiến trình” và cũng không phải cách bắt một thread khác dừng.

`os._exit()` bỏ qua cơ chế dọn dẹp Python và flush buffer thông thường. Nó dành cho những tình huống mức thấp đặc biệt, không phải cách làm cho CLI thoát nhanh khi gặp lỗi. Tương tự, không dựa vào `__del__()` để đảm bảo giải phóng đúng thời điểm: thời điểm thu gom đối tượng và trạng thái lúc interpreter dừng không phải hợp đồng vòng đời đáng tin cậy cho tài nguyên quan trọng.

## 10. Kiểm tra cả trạng thái dữ liệu lẫn trạng thái tiến trình

Một kiểm tra “ấn `Ctrl+C` thấy chương trình dừng” là chưa đủ. Cần xác minh đầu ra, phần tạm, mã thoát và tài nguyên do tiến trình sở hữu.

### Kiểm thử xác định bằng cách đặt yêu cầu dừng

Không cần gửi tín hiệu thật cho tiến trình chạy toàn bộ test để kiểm tra logic hủy. Với ví dụ trên, có thể gọi `convert()` cùng `StopState` đã có yêu cầu. Các tài nguyên vẫn được mở trong phạm vi, rồi checkpoint đầu tiên kích hoạt nhánh dọn dẹp.

Ví dụ kiểm thử riêng cho `normalize_cli.py`:

```python
from pathlib import Path
import signal
import tempfile
import unittest

from normalize_cli import StopRequested, StopState, convert


class ConvertTests(unittest.TestCase):
    def test_success_publishes_complete_file(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            source = base / "source.txt"
            destination = base / "result.txt"
            source.write_text("hello\npython\n", encoding="utf-8")

            count = convert(source, destination, StopState())

            self.assertEqual(count, 2)
            self.assertEqual(
                destination.read_text(encoding="utf-8"),
                "HELLO\nPYTHON\n",
            )
            self.assertEqual(
                {path.name for path in base.iterdir()},
                {"source.txt", "result.txt"},
            )

    def test_cancel_preserves_existing_destination(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            source = base / "source.txt"
            destination = base / "result.txt"
            source.write_text("new data\n", encoding="utf-8")
            destination.write_text("old data\n", encoding="utf-8")

            with self.assertRaises(StopRequested):
                convert(
                    source,
                    destination,
                    StopState(signum=signal.SIGINT),
                )

            self.assertEqual(
                destination.read_text(encoding="utf-8"),
                "old data\n",
            )
            self.assertEqual(
                {path.name for path in base.iterdir()},
                {"source.txt", "result.txt"},
            )

    def test_invalid_encoding_does_not_publish_partial_output(self):
        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            source = base / "source.txt"
            destination = base / "result.txt"
            source.write_bytes(b"\xff\xfe")
            destination.write_text("old data\n", encoding="utf-8")

            with self.assertRaises(UnicodeError):
                convert(source, destination, StopState())

            self.assertEqual(
                destination.read_text(encoding="utf-8"),
                "old data\n",
            )
            self.assertEqual(
                {path.name for path in base.iterdir()},
                {"source.txt", "result.txt"},
            )


if __name__ == "__main__":
    unittest.main()
```

Kiểm thử này kiểm tra chính sách dữ liệu và phần tạm, chưa kiểm tra việc terminal phát tín hiệu hay việc handler được cài và khôi phục. Muốn thử hủy giữa nhiều dòng, có thể đưa vào một checkpoint có thể điều khiển trong test và bật cờ sau số lần kiểm tra đã định. Cách đó xác định hơn việc ngủ một khoảng cố định rồi mong tiến trình đã chạy tới đúng chỗ.

### Kiểm thử tích hợp trong tiến trình riêng

Để kiểm tra signal thật, khởi chạy CLI bằng một tiến trình test riêng. Chờ một dấu hiệu sẵn sàng rõ ràng rồi mới gửi tín hiệu tới đúng tiến trình hoặc nhóm tiến trình do test tạo. Không gửi `SIGINT` vào chính tiến trình chạy cả bộ kiểm thử.

Với kiểm tra thủ công POSIX, chạy một đầu vào đủ lớn rồi nhấn `Ctrl+C`. Sau khi chương trình thoát, kiểm tra ngay mã thoát:

```bash
python normalize_cli.py large-source.txt result.txt
# Nhấn Ctrl+C khi tác vụ còn đang xử lý.
printf 'exit=%s\n' "$?"
```

Đầu vào phải đủ lớn để thực sự còn chạy lúc ngắt; nếu đã hoàn tất thì mã `0` là hợp lý. Không thêm lệnh khác giữa CLI và bước đọc `$?` vì giá trị đó là trạng thái của lệnh vừa chạy gần nhất.

Các ca tích hợp quan trọng gồm:

- Hủy khi mới bắt đầu và khi đang xử lý.
- Hủy khi chưa có tệp đích và khi đã có tệp đích cũ.
- Gửi yêu cầu dừng lần hai trong thời gian dọn dẹp theo đúng chính sách ứng dụng.
- Tệp nguồn sai mã hóa, tệp nguồn không tồn tại và thư mục đích không cho phép ghi.
- Lỗi lúc đóng/flush hoặc lúc thay thế kết quả, bằng cơ chế tiêm lỗi có kiểm soát.
- Nếu có worker, xác minh không còn worker do lần chạy đó để lại.

Không suy ra mọi lời gọi `close()` đã thành công chỉ vì không thấy tệp tạm. Với tài nguyên khác, hãy kiểm tra điều tương ứng: giao dịch đã rollback, khóa đã nhả, tiến trình con đã được chờ hoặc yêu cầu từ xa đã được đối chiếu trạng thái.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Dùng `except BaseException: return 0` để mọi lần thoát đều không có traceback. | Nuốt cả `KeyboardInterrupt` và `SystemExit`; hệ thống gọi tưởng tác vụ đã thành công. | Bắt riêng `KeyboardInterrupt` ở biên CLI và trả mã hủy như `130`; chỉ bắt lỗi nghiệp vụ đã biết tại tầng phù hợp. |
| Đặt `return 0` hoặc `commit()` trong `finally`. | `finally` cũng chạy khi lỗi/hủy: `return` che ngoại lệ, còn commit có thể lưu phần việc dở. | Chỉ giải phóng tài nguyên trong `finally`; return thành công hoặc commit nằm sau bước xử lý thành công, rollback theo hợp đồng giao dịch khi lỗi/hủy. |
| Mở trực tiếp tệp đích bằng `w` rồi định xóa nó nếu hủy. | Kết quả cũ bị cắt ngay khi mở; đóng tệp đúng cũng không khôi phục được nội dung đã mất. | Ghi vào phần tạm do tác vụ sở hữu, đóng tệp, kiểm tra dừng rồi mới `os.replace()`; kiểm thử rằng hủy giữ nguyên đích cũ. |
| Handler gọi API, chờ worker hoặc thực hiện logging phức tạp. | Handler chạy khi trạng thái chương trình có thể đang thay đổi; chờ hoặc dùng khóa có thể gây kẹt. | Handler chỉ ghi nhận tín hiệu; chuyển công việc dừng vào checkpoint, với timeout cho các thao tác có thể chặn. |
| Cài handler trong thread phụ hoặc không khôi phục handler cũ. | `signal.signal()` yêu cầu luồng chính; handler bị lưu lại còn làm thay đổi hành vi của người gọi sau đó. | Cài tại biên CLI trong luồng chính, lưu giá trị trả về của `signal.signal()` và khôi phục bằng `finally`. |
| Chỉ đặt `atexit` để xóa phần tạm, mặc định nó chạy cả khi bị dừng cưỡng bức. | Tiến trình có thể kết thúc mà callback không được gọi, để lại phần tạm hoặc trạng thái chưa hoàn chỉnh. | Dùng `with`/`finally` cho vòng đời bình thường, kèm quy tắc phục hồi an toàn cho lần chạy sau; không coi callback thoát là bảo đảm duy nhất. |
| Chỉ bật cờ dừng rồi chờ một HTTP request không có timeout. | Cờ không tự ngắt mọi lời gọi đang chặn; tác vụ không tới được checkpoint. | Đặt timeout theo API client, kiểm tra cờ giữa các đơn vị công việc và đo độ trễ dừng trên ca có thao tác chậm. |

## Bài thực hành

### Bài 1. Đóng đúng các tệp đã mở

Viết hàm `read_first_lines(paths)` nhận danh sách `Path`, mở tất cả tệp bằng UTF-8 qua `ExitStack` rồi trả danh sách dòng đầu, giữ nguyên dấu xuống dòng. Tệp `a.txt` chứa `alpha\n`, `b.txt` chứa `beta\n`; `missing.txt` không tồn tại.

- Với `[a, b]`, đầu ra phải là `["alpha\n", "beta\n"]` và cả hai reader đã đóng sau khi hàm trả về.
- Với `[a, b, missing]`, hàm phải phát sinh `FileNotFoundError`, không trả danh sách dở; hai reader đã mở phải được đóng.
- Nêu thứ tự đóng ở hai ca và cách quan sát thuộc tính `closed` qua reader được ghi lại trong kiểm thử. Không trả reader ra để dùng tiếp sau phạm vi.

### Bài 2. Chuyển kết quả tác vụ thành hợp đồng CLI

Viết `main(run_job) -> int`, trong đó `run_job` là callable không nhận tham số và tự sở hữu tài nguyên. Kiểm thử ba callable độc lập: trả về bình thường, phát sinh `KeyboardInterrupt`, phát sinh `OSError("disk full")`.

Đầu ra yêu cầu lần lượt là mã `0`, `130`, `1`. Hai ca lỗi in đúng một dòng tương ứng `Đã hủy.` và `Lỗi thao tác: disk full` vào `stderr`, không in gì vào `stdout`, không in traceback cho các lỗi đã dự kiến. Một `ValueError` ngoài hợp đồng phải tiếp tục lan ra thay vì bị báo nhầm là hủy.

### Bài 3. Bổ sung một điểm hủy giữa chừng

Từ ví dụ chuyển đổi tệp, hãy bổ sung khả năng kiểm thử việc hủy sau khi đã ghi ít nhất một dòng vào đầu ra tạm, không dùng tín hiệu thật và không dựa vào tốc độ máy.

Yêu cầu:

1. Dữ liệu nguồn có ba dòng: `alpha`, `beta`, `gamma`.
2. Tệp đích ban đầu chứa đúng `previous\n`.
3. Cơ chế test kích hoạt yêu cầu dừng trước lúc ghi dòng thứ hai.
4. Lần gọi phát sinh `StopRequested`, tệp đích vẫn chứa `previous\n` và không còn thư mục tạm của lần gọi đó.
5. Một lần chạy tiếp theo không có yêu cầu dừng tạo đúng `ALPHA\nBETA\nGAMMA\n`.

Không sửa logic để ghi thẳng vào tệp đích rồi xóa tệp đích lúc hủy: cách đó làm mất kết quả cũ và không đáp ứng hợp đồng bài toán.

### Bài 4. Thiết kế hủy với giao dịch theo lô

Một CLI nhập các bản ghi có ID lần lượt `1` đến `7`, mỗi lô tối đa `3` bản ghi. Mỗi lô dùng một giao dịch, chỉ công bố checkpoint sau commit; dữ liệu ban đầu rỗng. Tác vụ đã commit lô `1, 2, 3`, đã ghi bản ghi `4` trong giao dịch tiếp theo nhưng chưa commit, rồi nhận yêu cầu dừng ngay trước khi ghi bản ghi `5`.

Hãy lập bảng diễn biến từ lúc nhận yêu cầu dừng đến lúc chạy lại. Ghi rõ: bản ghi nào được giữ, bản ghi nào rollback, checkpoint cuối, ID bắt đầu lần tiếp theo, mã thoát khi nhận `SIGINT` và thông báo `stderr` không được hứa sai là “không có thay đổi”. Thiết kế phải xác định nơi đóng/trả kết nối và cách tránh nhập trùng nếu tiến trình dừng ngay sau commit nhưng trước khi công bố checkpoint. Giả định có thể lưu checkpoint trong cùng giao dịch với dữ liệu của lô.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Đặt mọi lần mở trong cùng một `ExitStack`:

```python
from contextlib import ExitStack


def read_first_lines(paths):
    with ExitStack() as stack:
        readers = [
            stack.enter_context(path.open("r", encoding="utf-8"))
            for path in paths
        ]
        return [reader.readline() for reader in readers]
```

Ca thành công trả `["alpha\n", "beta\n"]`; ca thiếu tệp phát sinh `FileNotFoundError`. Cả hai ca đều đóng `b` rồi `a`, vì callback thoát chạy ngược thứ tự đăng ký; tệp mở thất bại chưa có reader để đóng. Trong test, dùng wrapper của `Path.open` lưu từng reader mở thành công vào danh sách, rồi xác nhận `all(reader.closed for reader in opened_readers)` sau lần gọi hoặc sau `assertRaises`. Việc giữ tham chiếu để quan sát trong test không đồng nghĩa cho phép mã nghiệp vụ tiếp tục đọc các tệp đã đóng.

**Bài 2.** Bắt hủy và lỗi thao tác thành hai nhánh riêng:

```python
import sys


def main(run_job) -> int:
    try:
        run_job()
    except KeyboardInterrupt:
        print("Đã hủy.", file=sys.stderr)
        return 130
    except OSError as exc:
        print(f"Lỗi thao tác: {exc}", file=sys.stderr)
        return 1
    return 0
```

Ba ca cho mã `0`, `130`, `1`; ca thành công không in thông báo vì đề không yêu cầu. Dùng `redirect_stdout`/`redirect_stderr` với `io.StringIO` để kiểm tra chính xác hai kênh. `ValueError` không khớp hai nhánh nên lan ra, giữ nguyên khả năng chẩn đoán lỗi ngoài hợp đồng. Hàm này không tự đóng tài nguyên của `run_job` vì quyền sở hữu thuộc callable đó.

**Bài 3.** Bổ sung tham số mặc định `checkpoint=check_stop` vào chữ ký `convert`, sau `state`; thay cả ba lời gọi `check_stop(state)` bên trong hàm bằng `checkpoint(state)`. Không thay các khối `with` hay vị trí `os.replace()`. Sau thay đổi đó, kiểm thử sau kiểm tra được cả hủy giữa chừng lẫn lần chạy lại:

```python
from pathlib import Path
import signal
import tempfile
import unittest

from normalize_cli import StopRequested, StopState, check_stop, convert


class MidwayCancelTests(unittest.TestCase):
    def test_cancel_then_retry(self):
        calls = 0

        def cancel_before_second_line(state):
            nonlocal calls
            calls += 1
            if calls == 2:
                state.signum = signal.SIGINT
            check_stop(state)

        with tempfile.TemporaryDirectory() as root:
            base = Path(root)
            source = base / "source.txt"
            destination = base / "result.txt"
            source.write_text("alpha\nbeta\ngamma\n", encoding="utf-8")
            destination.write_text("previous\n", encoding="utf-8")

            with self.assertRaises(StopRequested):
                convert(
                    source,
                    destination,
                    StopState(),
                    checkpoint=cancel_before_second_line,
                )

            self.assertEqual(calls, 2)
            self.assertEqual(
                destination.read_text(encoding="utf-8"), "previous\n"
            )
            self.assertEqual(
                {path.name for path in base.iterdir()},
                {"source.txt", "result.txt"},
            )

            count = convert(source, destination, StopState())
            self.assertEqual(count, 3)
            self.assertEqual(
                destination.read_text(encoding="utf-8"),
                "ALPHA\nBETA\nGAMMA\n",
            )
            self.assertEqual(
                {path.name for path in base.iterdir()},
                {"source.txt", "result.txt"},
            )


if __name__ == "__main__":
    unittest.main()
```

Có thể truyền một hàm checkpoint vào hàm xử lý, với giá trị mặc định là hàm gọi `check_stop(state)`. Trong test, checkpoint tăng một bộ đếm và phát sinh `StopRequested` ở lần kiểm tra trước dòng thứ hai. Giữ nguyên các khối quản lý tài nguyên để test kiểm tra đúng cơ chế dọn dẹp đang dùng trong thực tế.

Không bắt `StopRequested` bên trong vòng lặp rồi tiếp tục xử lý. Điểm kích hoạt phải dẫn tới việc rời phạm vi và dọn dẹp, còn quyết định chuyển thành mã thoát vẫn thuộc biên CLI.

**Bài 4.** Diễn biến đúng là:

| Bước | Dữ liệu bền vững | Trạng thái / hành động |
|---|---|---|
| Đã commit lô đầu | `1, 2, 3` | Checkpoint `3` đã lưu cùng giao dịch của lô đầu. |
| Nhận dừng trước ID `5` | `1, 2, 3` | ID `4` mới ghi trong giao dịch mở; ngừng cấp việc mới. |
| Rời lô đang xử lý | `1, 2, 3` | Rollback ID `4`, rồi đóng hoặc trả kết nối về pool theo API. Không commit trong `finally`. |
| Biên CLI kết thúc | `1, 2, 3` | Trả `130`; báo `Đã hủy; đã lưu đến ID 3, lô đang làm đã rollback.` vào `stderr`. |
| Chạy lại | Bắt đầu từ ID `4` | Đọc checkpoint `3`; xử lý lô `4, 5, 6` rồi lô `7`. |

Lưu checkpoint và dữ liệu lô trong cùng giao dịch làm chúng cùng có hiệu lực hoặc cùng rollback; “công bố checkpoint” cho tiến trình khác chỉ sau commit. Nếu mất tiến trình sau commit, lần chạy lại đọc được checkpoint mới từ cơ sở dữ liệu, không dựa vào log hay biến trong bộ nhớ. Ràng buộc duy nhất theo ID có thể bổ sung lớp chống trùng, nhưng không thay thế chính sách giao dịch và checkpoint đã nêu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `except Exception` không bắt `KeyboardInterrupt`, và vì sao đổi thành `except BaseException` ở mọi tầng lại nguy hiểm?
2. `finally` và `atexit` có bảo đảm chạy khi nhận `SIGKILL` hoặc khi mất điện không? Điều này ảnh hưởng thế nào tới thiết kế lưu dữ liệu?
3. Vì sao một cờ dừng đã bật vẫn không bảo đảm CLI thoát nhanh khi đang chờ mạng hoặc chạy một phép tính trong C?
4. Công bố tệp nguyên tử bằng `os.replace()` khác gì với bảo đảm dữ liệu bền vững sau mất điện?
5. Điều gì xảy ra nếu trong khi ngoại lệ hủy đang lan ra, `finally` thực hiện `return 0` hoặc lại phát sinh một lỗi mới?
6. Sau khi CLI trả mã `1`, có thể kết luận mọi tác dụng phụ đã rollback không? Hãy nêu một tình huống trong ví dụ chuyển đổi tệp.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `KeyboardInterrupt` kế thừa trực tiếp `BaseException`, không thuộc nhánh `Exception`. Bắt quá rộng dễ nuốt lệnh hủy hoặc `SystemExit`, khiến tác vụ tiếp tục hoặc báo thành công sai; nên xử lý hủy ở biên thích hợp.
2. Không. Không thể bắt `SIGKILL`, còn mất điện làm tiến trình ngừng thực thi; callback Python không thể là kế hoạch phục hồi duy nhất. Giao dịch và đầu ra tạm giúp bảo vệ tính đúng khi không có cơ hội chạy dọn dẹp.
3. Tác vụ chỉ phản ứng khi tới nơi kiểm tra cờ, và Python handler có thể bị trì hoãn bởi mã C chạy lâu. Cần timeout, đơn vị xử lý đủ nhỏ hoặc cơ chế chờ có thể hủy để giới hạn độ trễ, không chỉ thêm biến trạng thái.
4. Nguyên tử về công bố mô tả cách người đọc quan sát tên đích: không thấy nội dung đang được ghi dở vào tên đó. Bền vững còn phụ thuộc việc đồng bộ dữ liệu và metadata xuống thiết bị cùng bảo đảm filesystem; `os.replace()` đơn lẻ không cung cấp toàn bộ chính sách đó.
5. `return 0` thay thế luồng ngoại lệ bằng kết quả trả về, làm mất dấu yêu cầu hủy. Lỗi mới từ dọn dẹp có thể trở thành ngoại lệ nổi bật với lỗi cũ trong chuỗi ngữ cảnh; cần tránh return trong `finally` và có chính sách ghi nhận lỗi dọn dẹp thay vì bỏ qua im lặng.
6. Không. Trong ví dụ, `os.replace()` có thể đã thành công rồi việc xóa thư mục tạm mới thất bại; biên CLI trả lỗi nhưng đích mới đã tồn tại. Vì vậy phải đối chiếu trạng thái đã công bố, không suy rollback chỉ từ mã thoát.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng CLI quy định mã thành công, lỗi và hủy; test xác nhận hủy không trả `0`.
- [ ] Mỗi tài nguyên có phạm vi sở hữu rõ ràng bằng `with`, `finally` hoặc `ExitStack`, kể cả khi mở tài nguyên sau bị lỗi.
- [ ] Handler chỉ ghi nhận yêu cầu, được cài ở luồng chính và khôi phục đúng handler cũ sau cả thành công lẫn hủy.
- [ ] Checkpoint nằm ở ranh giới công việc đã mô tả; timeout và kích thước đơn vị xử lý đáp ứng giới hạn độ trễ dừng của CLI.
- [ ] Hủy trước điểm công bố giữ nguyên tệp đích cũ và xóa đúng phần tạm của lần chạy, không xóa phần tạm của tác vụ khác.
- [ ] Test có cả tệp nguồn rỗng, UTF-8 không hợp lệ, nguồn không tồn tại và lỗi ghi/đóng/thay thế đầu ra.
- [ ] Không có `return` che lỗi hay commit vô điều kiện trong `finally`; lỗi dọn dẹp không bị bỏ qua im lặng.
- [ ] Thông báo hủy/lỗi vào `stderr`; `stdout` chỉ chứa dữ liệu đã cam kết cho pipeline.
- [ ] Kiểm thử hủy giữa chừng xác định được thời điểm, chạy lại thành công và kiểm tra cả dữ liệu lẫn phần tạm còn lại.
- [ ] Kiểm thử signal thật dùng tiến trình riêng, chờ dấu hiệu sẵn sàng và không gửi tín hiệu vào tiến trình chạy cả bộ test.
- [ ] Nếu có worker/kết nối, test xác nhận worker đã được chờ và giao dịch đã commit/rollback đúng, kết nối đã đóng hoặc trả pool theo hợp đồng.
- [ ] Tài liệu nêu rõ điểm công bố, cửa sổ tín hiệu sát lúc hoàn tất và giới hạn khi bị dừng cưỡng bức; không hứa `finally` bảo vệ trước mọi sự cố.

## Kết luận

Xử lý ngắt tốt là thiết kế vòng đời, không chỉ là thêm `except KeyboardInterrupt`. Hãy để tài nguyên có một chủ sở hữu rõ ràng, dùng `with`/`finally` để giải phóng, nhận yêu cầu dừng tại biên CLI và chọn checkpoint theo tính chất công việc. Với dữ liệu quan trọng, bổ sung giao dịch hoặc bước công bố đầu ra nguyên tử để việc dừng đột ngột không biến thành dữ liệu nửa chừng.

Một CLI đáng tin cậy phải cho người dùng và chương trình gọi nó biết ba điều: công việc đã hoàn tất hay đã hủy, phần dữ liệu nào đã được giữ lại và liệu còn bước phục hồi nào cần thực hiện.

## Tài liệu tham khảo

- [Python: signal — Set handlers for asynchronous events](https://docs.python.org/3/library/signal.html)
  Tra cứu hành vi mặc định của `SIGINT`, giới hạn luồng chính, tín hiệu không thể bắt và độ trễ thực thi handler.
- [Python: contextlib — Utilities for with-statement contexts](https://docs.python.org/3/library/contextlib.html)
  Tra cứu `contextmanager`, `ExitStack` và thứ tự giải phóng khi quản lý nhiều tài nguyên.
- [Python: os.replace](https://docs.python.org/3/library/os.html#os.replace)
  Tra cứu điều kiện thay thế đích, giới hạn khác filesystem và tính nguyên tử khi đổi tên thành công.
- [Python: atexit — Exit handlers](https://docs.python.org/3/library/atexit.html)
  Tra cứu callback kết thúc bình thường và các tình huống mà callback không được thực thi.
