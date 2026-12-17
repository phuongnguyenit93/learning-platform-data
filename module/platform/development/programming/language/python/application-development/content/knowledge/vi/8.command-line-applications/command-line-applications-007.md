# Hiển thị tiến độ, xác nhận và chế độ không tương tác

> **Trọng tâm bài học:** Thiết kế tiến độ, xác nhận và chế độ không tương tác như một hợp đồng CLI thống nhất, để người dùng terminal và chương trình tự động đều nhận được kết quả đáng tin cậy. **Nguyên tắc cốt lõi:** Giữ kết quả trên `stdout`, đưa thông tin điều hành sang `stderr`, chỉ thực thi khi có sự chấp thuận đúng chính sách và không coi việc “không được hỏi” là “đã đồng ý”.

## Mục tiêu học tập

- Phân biệt vai trò của `stdin`, `stdout`, `stderr` và mã thoát khi thiết kế một lệnh có kết quả JSON.
- Xây dựng bảng quyết định cho `--yes`, `--non-interactive`, `--dry-run` và điều kiện TTY mà không đọc nhầm dữ liệu đầu vào.
- Triển khai tiến độ dựa trên công việc hoàn tất, có giới hạn tần suất và phù hợp với terminal hoặc log.
- Kiểm chứng các nhánh chấp thuận, từ chối, EOF, đầu vào sai và hủy bằng kiểm thử luồng giả hoặc tiến trình con.
- Thiết kế hợp đồng lỗi và kết quả để CLI dùng được trong CI mà không làm lộ kết quả thành công khi công việc thất bại.

Một ứng dụng dòng lệnh Python thường có hai nhóm người dùng: người đang ngồi trước terminal và chương trình khác đang gọi nó. Người thứ nhất cần biết ứng dụng còn hoạt động không, sắp thay đổi điều gì và có thể hủy ở đâu. Nhóm thứ hai cần giao thức ổn định: không bị chặn vì câu hỏi, không phải loại bỏ thanh tiến độ khỏi dữ liệu và nhận được mã thoát đáng tin cậy.

Ba khả năng này phải được thiết kế cùng nhau. Thêm một thanh tiến độ vào `stdout` có thể làm hỏng JSON. Thêm câu hỏi xác nhận có thể khiến tác vụ CI chạy mãi. Thêm `--yes` nhưng bỏ qua kiểm tra đầu vào có thể biến một tiện ích thuận tiện thành công cụ nguy hiểm.

Bài học tập trung vào thiết kế giao diện CLI cho các ứng dụng Python, từ công cụ xử lý dữ liệu đến lệnh quản trị của một dịch vụ web. Các nguyên tắc vẫn áp dụng khi phần xử lý bên dưới sử dụng cơ sở dữ liệu, API hoặc hàng đợi tác vụ.

## 1. Xác lập hợp đồng vào/ra trước khi vẽ thanh tiến độ

Một CLI có ba luồng chuẩn độc lập:

| Luồng | Vai trò nên quy định | Ví dụ |
| --- | --- | --- |
| `stdin` | Dữ liệu đầu vào hoặc câu trả lời, nếu lệnh cho phép | CSV được truyền qua pipe; câu trả lời xác nhận |
| `stdout` | Kết quả chính để người dùng hoặc chương trình khác sử dụng | JSON, danh sách ID, đường dẫn kết quả |
| `stderr` | Thông tin điều hành không phải kết quả chính | Tiến độ, cảnh báo, câu hỏi, thông báo lỗi |

Việc ghi vào `stderr` không tự động có nghĩa là lệnh thất bại. Mã thoát mới biểu thị kết quả thực thi. Chẳng hạn, lệnh thành công vẫn có thể ghi `Đã xử lý 300/300 mục` vào `stderr` rồi trả mã `0`.

Giả sử hợp đồng của `import-data` là xuất một đối tượng JSON khi thành công:

```sh
import-data customers.csv --yes --non-interactive > result.json 2> import.log
```

`result.json` chỉ được chứa kết quả JSON. Nếu ứng dụng in thêm `Đang khởi động...` hoặc ký tự điều khiển thanh tiến độ vào luồng này, chương trình đọc JSON phía sau có thể thất bại dù việc nhập dữ liệu đã hoàn tất.

Nên chốt các quy tắc sau trong tài liệu lệnh:

- Kết quả chính có định dạng gì và có xuất khi thất bại không?
- Tiến độ được ghi vào đâu, bật khi nào và tắt bằng cách nào?
- Khi không có khả năng hỏi người dùng, lệnh từ chối hay dùng một giá trị mặc định?
- `--yes`, `--non-interactive`, `--quiet` và `--dry-run` tác động đến những phần nào?
- Những mã thoát nào được hỗ trợ?

Không nên hiểu `--quiet` là “nuốt cả lỗi”. Một hợp đồng dễ dùng là: tùy chọn này bỏ thông báo mang tính thông tin, nhưng lỗi vẫn xuất hiện ở `stderr`. Nếu muốn hoàn toàn không có thông báo, người gọi có thể chủ động chuyển hướng luồng đó.

## 2. Nhận biết terminal và giới hạn của việc tự động suy đoán

### `isatty()` trả lời một câu hỏi hẹp

Trong Python, `stream.isatty()` cho biết luồng có gắn với thiết bị terminal hay không. Nó không xác nhận rằng có người đang nhìn màn hình, và không đảm bảo terminal hỗ trợ mọi mã màu hay thao tác di chuyển con trỏ.

```python
import sys

can_prompt = sys.stdin.isatty() and sys.stderr.isatty()
show_terminal_progress = sys.stderr.isatty()
```

Hai điều kiện này khác nhau có chủ đích:

- Câu hỏi cần đọc câu trả lời từ `stdin` và hiển thị lời hỏi trên `stderr`.
- Tiến độ chỉ cần biết nơi hiển thị của chính nó có phải terminal hay không.
- Không nên kiểm tra `stdout.isatty()` để quyết định có được vẽ thanh tiến độ trên `stderr` hay không.

Ví dụ, khi chạy `tool | another-tool`, `stdout` là pipe nhưng `stdin` và `stderr` vẫn có thể là terminal. Theo chính sách trên, câu hỏi và tiến độ vẫn có thể xuất hiện trước mắt người dùng, trong khi dữ liệu được truyền sang lệnh kế tiếp. Một pipeline tự động phải truyền thêm cờ không tương tác thay vì trông chờ vào suy đoán TTY.

### Trường hợp `stdin` đang chứa dữ liệu

Lệnh sau dùng `stdin` làm dữ liệu:

```sh
cat customers.csv | import-data --input - --yes --non-interactive
```

Nếu chương trình gọi `input()` để hỏi `Tiếp tục?`, nó có thể lấy dòng đầu tiên của CSV làm câu trả lời hoặc chờ mãi khi nguồn dữ liệu còn mở. Đây không chỉ là vấn đề trải nghiệm, mà còn có thể làm thay đổi dữ liệu được xử lý.

Một thiết kế an toàn là không đọc xác nhận từ `stdin` khi luồng này đã được dành cho dữ liệu. Yêu cầu người gọi cung cấp đủ cờ hoặc cấu hình, hoặc tách thao tác xem kế hoạch và thực thi thành hai lệnh. Không tự mở thiết bị terminal riêng để hỏi trong chế độ không tương tác; điều đó phá vỡ cam kết “không hỏi”.

Trong kiểm thử, luồng giả có thể không có `isatty()`, hoặc luôn trả `False`. Vì vậy, các hàm giao diện nên nhận luồng qua tham số để kiểm thử được, thay vì cố định toàn bộ vào terminal thật.

## 3. Tách “không hỏi” khỏi “đồng ý”

Các tùy chọn dưới đây thường được dùng cùng nhau nhưng không đồng nghĩa:

| Tùy chọn | Ý nghĩa đề xuất | Không có nghĩa là |
| --- | --- | --- |
| `--yes` hoặc `-y` | Chấp thuận những câu hỏi xác nhận thông thường đã được tài liệu hóa | Bỏ kiểm tra quyền, bỏ xác thực, bỏ lỗi dữ liệu |
| `--non-interactive` | Không đọc câu trả lời hay yêu cầu nhập liệu | Tự động đồng ý với mọi thay đổi |
| `--dry-run` | Hiển thị kế hoạch, không thực hiện thay đổi theo hợp đồng đã công bố | Chứng minh rằng lần chạy thật chắc chắn thành công |
| `--progress never` | Không xuất thông tin tiến độ | Tắt kết quả chính hoặc lỗi |

Có thể quy định chính sách xác nhận như sau:

| Điều kiện | Hành vi |
| --- | --- |
| Có `--dry-run` | Chỉ xuất kế hoạch; không cần xác nhận thực thi |
| Có `--yes`, đầu vào hợp lệ | Không hỏi câu xác nhận thông thường |
| Có `--non-interactive`, thiếu sự chấp thuận bắt buộc | Thoát với lỗi có hướng khắc phục; không đọc `stdin` |
| Không có hai cờ trên, `stdin` và `stderr` là TTY | Hỏi người dùng; mặc định là không |
| Không có hai cờ trên, không đủ điều kiện TTY | Từ chối thay vì đoán là đồng ý |

`--yes --non-interactive` là một tổ hợp có ý nghĩa: người gọi vừa cấp sự chấp thuận, vừa yêu cầu mọi phần khác của lệnh cũng không được hỏi. Nếu còn thiếu token truy cập, tên môi trường hoặc đường dẫn đầu ra, lệnh vẫn phải báo lỗi rõ ràng. Không được hỏi token chỉ vì câu hỏi xác nhận đã được bỏ qua.

### Trình tự xử lý nên rõ ràng

```mermaid
flowchart TD
    A["Phân tích tham số"] --> B["Kiểm tra cấu hình, đầu vào và phạm vi"]
    B --> C{"Hợp lệ?"}
    C -->|Không| E["Ghi lỗi vào stderr, trả mã khác 0"]
    C -->|Có| D["Lập kế hoạch chỉ đọc"]
    D --> F{"Có dry-run?"}
    F -->|Có| G["Xuất kế hoạch lên stdout, trả 0"]
    F -->|Không| H{"Có yes?"}
    H -->|Có| K["Thực hiện công việc, cập nhật tiến độ trên stderr"]
    H -->|Không| I{"Không tương tác hoặc thiếu TTY?"}
    I -->|Có| E
    I -->|Không| J{"Hỏi cụ thể, nhận chấp thuận?"}
    J -->|Không hoặc EOF| L["Dừng, không xuất kết quả thành công"]
    J -->|Có| K
    K --> M["Xuất kết quả cuối lên stdout, trả mã thoát"]
```

Sơ đồ mô tả chính sách của ví dụ: mọi nhánh thực thi đều đi qua kiểm tra đầu vào; chỉ nhánh hỏi mới đọc câu trả lời. Khi công việc thực tế phát sinh lỗi ở bước thực hiện, nhánh lỗi phải dừng và trả mã thất bại, không đi tiếp đến kết quả thành công.

Trong ứng dụng thực tế, lập kế hoạch có thể cần truy vấn cơ sở dữ liệu hoặc API. Hãy phân biệt thao tác chỉ đọc với thao tác có tác dụng phụ. Một `dry-run` vẫn gửi email thử, tạo bản ghi hoặc kích hoạt job thật thì không còn là chế độ không thay đổi như người dùng kỳ vọng.

Với thao tác có hậu quả lớn, `--yes` có thể chưa đủ. Công cụ có thể đòi hỏi tên đích cụ thể, chẳng hạn `--environment staging --confirm-environment staging`, và không coi cờ chung là sự chấp thuận cho thao tác đó. Quy tắc phải minh bạch, không xuất hiện bất ngờ ở cuối một lần chạy dài.

## 4. Thiết kế tiến độ phản ánh công việc thật

### Chọn đúng đại lượng

Một thanh `60%` chỉ hữu ích khi mẫu số có ý nghĩa. Những đại lượng thường gặp gồm:

- Số bản ghi đã xử lý trên tổng số bản ghi.
- Số byte đã đọc trên kích thước tệp đã biết.
- Số tệp đã hoàn tất trên tổng số tệp.
- Từng giai đoạn như đọc dữ liệu, chuyển đổi, ghi kết quả, xác minh.

Đếm tệp không phản ánh thời gian nếu một tệp lớn hơn hàng nghìn lần các tệp còn lại. Khi chưa biết tổng, hãy hiển thị số lượng đã xử lý, thời gian đã chạy hoặc giai đoạn hiện tại. Một spinner chỉ nói rằng chương trình còn hoạt động; nó không chứng minh phần trăm hoàn thành.

Không dùng thời gian ngủ để tăng phần trăm trong ứng dụng thật. Cập nhật dựa trên mốc có thể kiểm chứng: một bản ghi được xử lý, một lô được máy chủ xác nhận hoặc một giao dịch được commit.

### Phân biệt “đã thử”, “đã hoàn tất” và “đã lưu bền vững”

Giả sử đã gửi 100 yêu cầu ghi dữ liệu nhưng chỉ 80 yêu cầu thành công. Không thể in `100/100 thành công`. Có thể hiển thị:

```text
Đã xử lý: 100/100 | Thành công: 80 | Thất bại: 20
```

Tương tự, tiến độ đọc dữ liệu đạt 100% không có nghĩa là giao dịch cơ sở dữ liệu đã commit. Với một quy trình nhập dữ liệu, nên tách rõ:

```text
Đọc và kiểm tra: 100%
Đang commit giao dịch...
Đã hoàn tất: 1.000 bản ghi
```

Khi thử lại một tác vụ, không tăng số lượng mục hoàn tất lần thứ hai. Nếu một mục có thể bị xử lý lặp, cần định danh mục và cách đếm nhất quán.

### Giới hạn tần suất vẽ

Việc ghi và flush liên tục cho từng dòng có thể làm chậm chương trình hơn chính phần xử lý. Với terminal, có thể làm mới khoảng vài lần mỗi giây và luôn hiển thị trạng thái cuối. Dùng `time.monotonic()` để đo khoảng thời gian; đồng hồ này phù hợp cho đo thời lượng và không phụ thuộc việc đồng hồ lịch bị điều chỉnh.

Khi không có terminal, ký tự `\r` không còn tạo thành một thanh gọn trên màn hình. Nó có thể trở thành ký tự khó đọc trong log. Nên có các lựa chọn:

- `auto`: chỉ vẽ giao diện tiến độ khi `stderr` là TTY.
- `never`: không xuất tiến độ.
- `always`: vẫn xuất tiến độ khi chuyển hướng, nhưng dùng các dòng văn bản hoàn chỉnh nếu không có TTY.
- `json`: xuất sự kiện JSON Lines trên `stderr`, mỗi dòng là một đối tượng độc lập.

Các tên cờ này là hợp đồng của ứng dụng, không phải quy ước bắt buộc cho mọi CLI. Cần giải thích cách chúng phối hợp với tùy chọn log và kết quả JSON của chính công cụ.

### Màu và ký tự điều khiển là lớp trình bày

Ứng dụng vẫn phải đọc được khi tắt màu. Không dùng màu đỏ làm cách duy nhất để biểu thị lỗi. Với log tự động, tránh mã ANSI hoặc escape sequence di chuyển con trỏ. Nếu có `--no-color`, cờ đó chỉ tắt màu, không nhất thiết tắt tiến độ; ngược lại, tắt tiến độ không nhất thiết tắt màu của thông báo lỗi.

Trong môi trường nhiều luồng hoặc nhiều tiến trình, không để mọi worker tự vẽ lên cùng một terminal. Một thành phần điều phối nên tổng hợp trạng thái và chịu trách nhiệm hiển thị. Nếu cần ghi log khi thanh đang mở, hãy xuống dòng hoặc dùng cơ chế phối hợp của thư viện hiển thị để tránh hai nguồn ghi đè nhau.

## 5. Câu hỏi xác nhận phải cụ thể và mặc định an toàn

Một câu `Bạn chắc chứ?` không nói đủ điều người dùng đang chấp thuận. Câu hỏi tốt nên nêu hành động, đích và phạm vi:

```text
Sắp thay thế tệp reports/monthly.json bằng báo cáo gồm 24 mục.
Tiếp tục? [y/N]:
```

Ở ví dụ này:

- `N` viết hoa cho biết Enter đơn thuần là từ chối.
- Chỉ những câu trả lời nằm trong tập giá trị được chấp nhận mới được coi là đồng ý.
- Câu trả lời lạ, EOF hoặc lỗi đọc không được biến thành đồng ý.
- Không dùng “bất kỳ phím nào” để chấp thuận thao tác khó hoàn tác.

Nếu hỗ trợ tiếng Việt và tiếng Anh, có thể chấp nhận `y`, `yes`, `c`, `co`, `có`. Dù vậy, lời nhắc cần cho biết rõ lựa chọn, và kiểm thử phải bao phủ tập từ đã công bố. Chuẩn hóa bằng `strip()` và `casefold()` giúp xử lý khoảng trắng và chữ hoa/chữ thường; nó không phải cơ chế diễn giải ngôn ngữ tự nhiên.

Đừng coi câu hỏi là một lớp bảo vệ quyền truy cập. Người dùng vẫn cần có quyền phù hợp; phạm vi đích vẫn cần được kiểm tra. Trong một lệnh quản trị dịch vụ Python, xác nhận trước khi xóa dữ liệu không thay thế được phân quyền trên API hoặc ràng buộc của cơ sở dữ liệu.

Cũng không hỏi quá nhiều. Nếu mọi thao tác vô hại đều yêu cầu `yes`, người dùng sẽ hình thành thói quen bỏ qua lời nhắc. Dành xác nhận cho những thay đổi hoặc chi phí đáng để dừng lại xem xét.

## 6. Ví dụ hoàn chỉnh bằng thư viện chuẩn Python

Ví dụ dưới đây là một lệnh **mô phỏng xử lý theo lô**. Nó không sửa tệp, không gọi API và không ghi cơ sở dữ liệu. Câu hỏi xác nhận được giữ lại có chủ đích để quan sát các nhánh tương tác trước khi đưa cơ chế này vào một lệnh có tác dụng phụ. Khoảng ngủ chỉ tạo công việc giả cho phần trình bày, không phải cách tính tiến độ cho ứng dụng thật.

Lưu mã thành `batch_demo.py` trong một thư mục thực hành. Ví dụ dùng `argparse`, `json`, `sys` và `time`, không cần cài gói bên ngoài.

```python
import argparse
import json
import sys
import time


class ConfirmationRequired(Exception):
    pass


def item_count(value):
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Số mục phải là số nguyên") from exc
    if not 1 <= number <= 1000:
        raise argparse.ArgumentTypeError("Số mục phải nằm trong khoảng 1..1000")
    return number


def confirm(message, *, assume_yes, non_interactive, input_stream, error_stream):
    if assume_yes:
        return True
    if non_interactive:
        raise ConfirmationRequired(
            "Chế độ không tương tác cần --yes để chấp thuận lần chạy này."
        )
    if not (input_stream.isatty() and error_stream.isatty()):
        raise ConfirmationRequired(
            "Không có terminal để hỏi xác nhận; "
            "dùng --yes --non-interactive hoặc --dry-run."
        )

    print(message, file=error_stream)
    print("Tiếp tục? [y/N]: ", end="", file=error_stream, flush=True)
    answer = input_stream.readline()
    if answer == "":
        print(file=error_stream)
        raise ConfirmationRequired("Hết đầu vào khi chờ xác nhận; chưa thực hiện.")
    return answer.strip().casefold() in {"y", "yes", "c", "co", "có"}


class Progress:
    def __init__(self, total, mode, stream, interval=0.2):
        self.total = total
        self.stream = stream
        self.terminal = stream.isatty()
        self.interval = interval
        self.last_emit = None
        self.line_open = False
        self.width = 0
        if mode == "auto":
            self.mode = "text" if self.terminal else "none"
        elif mode == "never":
            self.mode = "none"
        elif mode == "always":
            self.mode = "text"
        else:
            self.mode = "json"

    def update(self, completed, *, force=False):
        if not 0 <= completed <= self.total:
            raise ValueError("Tiến độ nằm ngoài phạm vi")
        if self.mode == "none":
            return
        now = time.monotonic()
        if (
            not force
            and completed != self.total
            and self.last_emit is not None
            and now - self.last_emit < self.interval
        ):
            return
        self.last_emit = now

        if self.mode == "json":
            event = {
                "type": "progress",
                "completed": completed,
                "total": self.total,
                "unit": "item",
            }
            print(json.dumps(event), file=self.stream, flush=True)
            return

        percent = 100 * completed / self.total
        text = f"Tiến độ: {completed}/{self.total} ({percent:.0f}%)"
        if self.terminal:
            self.width = max(self.width, len(text))
            final = completed == self.total
            print(
                "\r" + text.ljust(self.width),
                end="\n" if final else "",
                file=self.stream,
                flush=True,
            )
            self.line_open = not final
        else:
            print(text, file=self.stream, flush=True)

    def close(self):
        if self.line_open:
            print(file=self.stream, flush=True)
            self.line_open = False


def emit_result(result):
    print(json.dumps(result, ensure_ascii=False))


def build_parser():
    parser = argparse.ArgumentParser(
        description="Mô phỏng xử lý theo lô, không thay đổi dữ liệu.",
        allow_abbrev=False,
    )
    parser.add_argument("--items", type=item_count, default=25)
    parser.add_argument("-y", "--yes", action="store_true")
    parser.add_argument("--non-interactive", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--progress",
        choices=("auto", "never", "always", "json"),
        default="auto",
    )
    return parser


def main():
    args = build_parser().parse_args()
    progress = None
    try:
        if args.dry_run:
            emit_result({"mode": "dry-run", "planned": args.items})
            return 0

        accepted = confirm(
            f"Sắp mô phỏng xử lý {args.items} mục; không sửa dữ liệu.",
            assume_yes=args.yes,
            non_interactive=args.non_interactive,
            input_stream=sys.stdin,
            error_stream=sys.stderr,
        )
        if not accepted:
            print("Đã từ chối; chưa thực hiện.", file=sys.stderr)
            return 1

        progress = Progress(args.items, args.progress, sys.stderr)
        progress.update(0, force=True)
        for completed in range(1, args.items + 1):
            time.sleep(0.02)  # Thay bằng một đơn vị công việc thật khi tích hợp.
            progress.update(completed)

        emit_result({"mode": "run", "processed": args.items})
        return 0
    except ConfirmationRequired as exc:
        print(f"Lỗi xác nhận: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        if progress is not None:
            progress.close()
        print("Đã hủy bằng bàn phím.", file=sys.stderr)
        return 130
    finally:
        if progress is not None:
            progress.close()


if __name__ == "__main__":
    raise SystemExit(main())
```

### Những quyết định quan trọng trong mã

1. **Kiểm tra tham số trước khi chấp thuận.** `--yes --items 0` vẫn là lỗi. Cờ xác nhận không đi vòng qua `item_count()`.
2. **Không đọc đầu vào trong nhánh không tương tác.** Hàm `confirm()` kiểm tra `non_interactive` trước khi gọi `readline()`.
3. **Phạm vi câu hỏi được tạo từ kế hoạch đã biết.** Người dùng nhìn thấy số mục trước khi trả lời.
4. **Mọi thông tin tiến độ đi qua `stderr`.** `stdout` chỉ có một đối tượng JSON khi thành công hoặc khi xem kế hoạch.
5. **Luồng không phải TTY không nhận `\r`.** Trong chế độ `always`, log là các dòng hoàn chỉnh.
6. **Giảm tần suất xuất, không giảm số công việc thực hiện.** Vòng lặp vẫn xử lý từng mục; chỉ việc hiển thị được giới hạn.
7. **Trạng thái cuối không bị bỏ qua bởi ngưỡng thời gian.** Khi `completed == total`, hàm luôn xuất cập nhật cuối nếu tiến độ được bật.
8. **Hủy không giả vờ thành công.** Khi nhận `KeyboardInterrupt`, lệnh kết thúc dòng tiến độ đang mở và không xuất JSON thành công.

Ví dụ giới hạn số mục từ 1 đến 1000, nên không có mẫu số bằng không. Một ứng dụng cho phép tập đầu vào rỗng phải xử lý riêng trường hợp tổng bằng 0, chẳng hạn trả kết quả rỗng mà không chia để tính phần trăm.

Các mã thoát được lựa chọn cho ví dụ là: `0` cho hoàn tất hoặc dry-run hợp lệ; `1` cho người dùng từ chối; `2` cho lỗi tham số hoặc thiếu sự chấp thuận; `130` cho hủy bằng Ctrl+C. Đây là hợp đồng của ví dụ, không phải yêu cầu chung cho mọi ứng dụng. Một CLI khác có thể coi “không thay đổi vì người dùng chọn không” là thành công; điều quan trọng là công bố và giữ nhất quán.

Ví dụ không bao phủ mọi lỗi hệ thống, tín hiệu hay cơ chế khôi phục nghiệp vụ. Khi thay công việc giả bằng thao tác thật, phải bổ sung xử lý lỗi đúng miền bài toán. Không nên bắt mọi `Exception` rồi chỉ in `Đã xong`, vì điều đó che khuất thất bại.

### Kịch bản đầu-cuối: một bước CI xử lý 12 mục

Một bước CI cần mô phỏng một lô **12 mục**, lưu đúng một kết quả JSON và lưu riêng tiến độ. Đầu vào là số nguyên `12`; người cấu hình cấp chấp thuận bằng cờ tường minh, không truyền câu trả lời qua `stdin`. Sau khi lưu toàn bộ mã trên thành `batch_demo.py`, bước CI chạy:

```sh
python batch_demo.py --items 12 --yes --non-interactive --progress json \
  > result.json 2> progress.jsonl
```

Khi hoàn tất, mã thoát là `0` và toàn bộ `result.json` là:

```json
{"mode": "run", "processed": 12}
```

Trong lần chạy thành công này, `progress.jsonl` có sự kiện đầu với `completed: 0` và sự kiện cuối với `completed: 12`, cùng `total: 12` và `unit: "item"`. Số sự kiện giữa hai mốc không phải hợp đồng cố định vì bộ hiển thị giới hạn tần suất. Công việc thực sự ở đây vẫn là mô phỏng, nên sản phẩm này kiểm chứng giao diện CI chứ không xác nhận một giao dịch dữ liệu thật.

Ba lựa chọn thiết kế tạo nên hợp đồng đầu-cuối: (1) bộ phân tích từ chối số ngoài phạm vi trước mọi xác nhận; (2) cặp cờ chấp thuận/không tương tác làm rõ cả sự chấp thuận chạy lẫn cam kết không hỏi, không thay thế kiểm tra quyền; (3) hai luồng riêng giúp bộ đọc kết quả không phải loại bỏ tiến độ. Các quyết định chi tiết khác đã được phân tích ở trên.

Nhánh ngoại lệ cần kiểm chứng: bỏ `--yes` nhưng giữ `--non-interactive` thì lệnh trả `2`, `stdout` rỗng, `stderr` nêu thiếu chấp thuận và không xử lý mục nào. Thay `12` bằng `0` cũng trả `2`, ngay cả khi có `--yes`; còn `--items 12 --dry-run --non-interactive` trả `0` với `{"mode": "dry-run", "planned": 12}` mà không cần chấp thuận thực thi. Không phân tích tệp tiến độ như JSON Lines thuần khi nhánh lỗi có thể ghi thông báo văn bản.

## 7. Các cách chạy và kết quả mong đợi

Các lệnh dưới đây minh họa cho shell kiểu POSIX. `python` cần trỏ đến trình thông dịch Python trong môi trường dự án.

### Chạy bằng terminal

```sh
python batch_demo.py --items 30
```

Lệnh hỏi trước. Trả lời `y` để chạy; Enter đơn thuần hoặc câu trả lời không được hỗ trợ sẽ từ chối. Tiến độ xuất trên `stderr`, kết quả trên `stdout`:

```json
{"mode": "run", "processed": 30}
```

### Tự động hóa, không cần giao diện tiến độ

```sh
python batch_demo.py --items 30 --yes --non-interactive --progress never
```

Lệnh không đọc câu trả lời. Nếu cấu hình bổ sung trong một ứng dụng thật chưa đầy đủ, phải thoát với lỗi, không tự chuyển sang hỏi.

### Xem trước mà không chấp thuận thực thi

```sh
python batch_demo.py --items 30 --non-interactive --dry-run
```

Kết quả:

```json
{"mode": "dry-run", "planned": 30}
```

Đây là một lần xem kế hoạch, không phải bằng chứng rằng thao tác thật đã chạy. Trong ví dụ mô phỏng, cả hai chế độ đều không thay đổi dữ liệu; khi tích hợp nghiệp vụ thật, cần giữ sự phân biệt này.

### Ghi riêng kết quả và các sự kiện tiến độ

```sh
python batch_demo.py --items 30 --yes --non-interactive --progress json \
  > result.json 2> progress.jsonl
```

`result.json` chứa kết quả cuối. Các dòng tiến độ có dạng:

```json
{"type": "progress", "completed": 0, "total": 30, "unit": "item"}
{"type": "progress", "completed": 30, "total": 30, "unit": "item"}
```

Giữa hai dòng có thể có các cập nhật khác tùy thời lượng chạy. Không dùng số dòng tiến độ làm số lượng công việc đã xử lý, vì các bản cập nhật bị giới hạn tần suất.

Trong ví dụ, `--progress json` chỉ định định dạng của **sự kiện tiến độ**. Lỗi xác nhận và thông báo hủy vẫn là văn bản trên cùng `stderr`, nên không được giả định mọi lần chạy đều tạo ra tệp JSON Lines thuần. Nếu hệ thống cần phân tích cả lỗi bằng máy, hãy thiết kế một chế độ sự kiện bao phủ mọi loại thông báo, hoặc tách log có cấu trúc sang một đích riêng. Đừng suy từ tên tệp `.jsonl` rằng nội dung luôn hợp lệ.

### Thiếu chấp thuận trong chế độ không tương tác

```sh
python batch_demo.py --items 30 --non-interactive
```

Kết quả mong đợi là lỗi xác nhận trên `stderr`, mã thoát `2` và không có JSON thành công. Lệnh không chờ câu trả lời. Đây là hành vi khác hẳn với tự động trả lời `yes`.

Không nên dùng cách sau làm cơ chế tích hợp chính:

```sh
printf 'y\n' | python batch_demo.py
```

Theo chính sách TTY của ví dụ, cách này bị từ chối. Ngay cả với một CLI chấp nhận câu trả lời qua pipe, cách làm đó vẫn phụ thuộc nội dung và thứ tự các câu hỏi. Cờ tường minh tạo ra giao diện tự động hóa ổn định hơn.

## 8. Kiểm thử giao diện, không chỉ kiểm thử nghiệp vụ

Một CLI có thể tính đúng nhưng không dùng được trong CI vì nó hỏi ở nơi không có người trả lời. Kiểm thử cần xem cả nội dung từng luồng, mã thoát và việc chương trình có đọc đầu vào hay không.

| Ca kiểm thử | Điều cần chứng minh |
| --- | --- |
| Có `--yes --non-interactive` | Hoàn tất không đọc `stdin`; `stdout` phân tích được thành JSON |
| Chỉ có `--non-interactive` | Thoát sớm với mã đã quy định, không chờ |
| Không có TTY và không có `--yes` | Không tự chấp thuận |
| TTY, trả lời Enter hoặc `no` | Không bắt đầu công việc |
| TTY, trả lời `YES` hoặc `có` | Chấp thuận theo tập giá trị công bố |
| TTY nhưng nhận EOF | Không biến EOF thành đồng ý |
| `--dry-run --non-interactive` | Xuất kế hoạch, không chạy công việc và không hỏi |
| `--items 0 --yes` | Vẫn bị kiểm tra đầu vào từ chối |
| `--progress never` | Không xuất tiến độ, nhưng lỗi vẫn còn |
| `--progress auto`, `stderr` không phải TTY | Không có giao diện tiến độ |
| `--progress always`, `stderr` không phải TTY | Có các dòng hoàn chỉnh, không có `\r` |
| Hủy trong lúc chạy | Không xuất kết quả thành công, dòng terminal được kết thúc |

Có thể lưu bài kiểm thử tích hợp sau trong dự án thực hành, cạnh tệp ví dụ. Đoạn này minh họa cách kiểm thử bằng `unittest` và `subprocess`, không cần điều khiển terminal thật:

```python
import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).with_name("batch_demo.py")


class BatchCliTests(unittest.TestCase):
    def run_cli(self, *arguments):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *arguments],
            input="",
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )

    def test_automation_outputs_only_result_on_stdout(self):
        result = self.run_cli(
            "--items", "2", "--yes", "--non-interactive", "--progress", "never"
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout), {"mode": "run", "processed": 2})
        self.assertEqual(result.stderr, "")

    def test_non_interactive_requires_consent(self):
        result = self.run_cli("--items", "2", "--non-interactive")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("--yes", result.stderr)

    def test_dry_run_does_not_require_consent(self):
        result = self.run_cli("--items", "2", "--dry-run", "--non-interactive")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout), {"mode": "dry-run", "planned": 2})

    def test_json_progress_is_separate(self):
        result = self.run_cli(
            "--items", "2", "--yes", "--non-interactive", "--progress", "json"
        )
        self.assertEqual(result.returncode, 0)
        events = [json.loads(line) for line in result.stderr.splitlines()]
        self.assertEqual(events[0]["completed"], 0)
        self.assertEqual(events[-1]["completed"], 2)
        self.assertEqual(json.loads(result.stdout)["processed"], 2)


if __name__ == "__main__":
    unittest.main()
```

Các kiểm thử qua `subprocess` ở trên sử dụng pipe nên không kiểm chứng nhánh TTY. Để kiểm thử hàm xác nhận ở mức đơn vị, có thể truyền luồng giả trả `True` cho `isatty()` và chứa các câu trả lời khác nhau. Muốn kiểm chứng cách hiển thị trong terminal thật cần kiểm thử tích hợp với pseudo-terminal trên môi trường hỗ trợ.

Một kiểm thử hữu ích khác là truyền một luồng có `readline()` luôn ném lỗi nếu bị gọi. Chạy hàm xác nhận với `non_interactive=True` rồi kiểm tra nó báo thiếu chấp thuận mà không chạm vào `readline()`. Cách này kiểm tra trực tiếp cam kết “không đọc”, thay vì chỉ nhận thấy chương trình kết thúc nhanh.

Không nên so sánh toàn bộ chuỗi thanh tiến độ theo thời gian thực. Tần suất hiển thị phụ thuộc lịch chạy của hệ điều hành. Kiểm thử những bất biến như luồng xuất, tổng số cuối, không có mã điều khiển trong log và mã thoát sẽ bền vững hơn.

## 9. Đưa vào ứng dụng Python thực tế

### Tách nghiệp vụ khỏi giao diện

Hàm nhập dữ liệu, gọi API hoặc chạy tác vụ nền nên cung cấp thông tin trạng thái qua callback hoặc sự kiện. Nó không nên tự gọi `input()` hay tự in thanh tiến độ. Lớp CLI quyết định trình bày thông tin đó như thế nào.

```python
def import_records(records, on_progress):
    completed = 0
    for record in records:
        save_record(record)
        completed += 1
        on_progress(completed)
    return completed
```

Đây là phác thảo kiến trúc, không phải mã có thể chạy độc lập: `save_record()` đại diện cho phần lưu dữ liệu của ứng dụng. Ý nghĩa của `completed` phải được xác định theo cơ chế lưu thực tế. Nếu `save_record()` chỉ đưa bản ghi vào bộ đệm, không nên gọi đó là số bản ghi đã commit.

Nhờ tách lớp, cùng một chức năng có thể được gọi từ CLI, job nền hoặc endpoint web mà không mang theo câu hỏi terminal. Với một tác vụ gửi sang hàng đợi, CLI cần phân biệt “đã nhận job” và “job đã hoàn tất”. Nếu chỉ tạo job rồi thoát, hãy xuất ID và trạng thái đã gửi, không vẽ 100% xử lý nghiệp vụ.

### Hủy, thử lại và tác động một phần

Ctrl+C không tự hoàn tác những gì đã làm. Nếu 40 trong 100 tệp đã được ghi, cần nói rõ công việc dừng ở đâu và cách tiếp tục. Với giao dịch cơ sở dữ liệu, xử lý rollback theo thư viện đang dùng; với API ngoài, thiết kế tính lặp an toàn hoặc cơ chế khôi phục phù hợp. Thanh tiến độ không thay thế nhật ký tác vụ bền vững.

Ở môi trường dịch vụ hoặc container, yêu cầu dừng có thể đến dưới dạng tín hiệu khác, không chỉ `KeyboardInterrupt`. Kế hoạch dừng an toàn cần phù hợp với hệ điều hành và cách triển khai. Không quảng bá đoạn bắt Ctrl+C trong ví dụ như một giải pháp xử lý toàn bộ tín hiệu.

### Khi dùng thư viện hiển thị

Các thư viện như `tqdm` hoặc Rich có thể cung cấp thanh tiến độ, spinner, nhiều tác vụ và phối hợp log tốt hơn phần minh họa tự viết. Trước khi chọn, kiểm tra phiên bản được khóa trong môi trường dự án, luồng đầu ra mặc định, tùy chọn tắt hiển thị và hành vi khi không có TTY. Dù dùng thư viện nào, ứng dụng vẫn phải tự quyết định chính sách xác nhận và chế độ không tương tác.

Giữ tầng hiển thị thay thế được: xử lý nghiệp vụ phát ra trạng thái, còn một bộ hiển thị tiêu thụ trạng thái đó. Một bộ hiển thị có thể vẽ thanh terminal; một bộ khác có thể ghi log có cấu trúc; một bộ thứ ba không xuất gì. Thay bộ hiển thị không được làm thay đổi số bản ghi được xử lý hay chính sách chấp thuận.

### Nguyên tắc chốt lại

Tiến độ cho biết điều đã xảy ra, xác nhận giới hạn điều được phép xảy ra, còn chế độ không tương tác làm cho hành vi đó có thể dự đoán được trong tự động hóa. Một CLI tốt phải làm đúng cả ba: không trộn dữ liệu với trình bày, không coi sự im lặng là chấp thuận và không biến “không hỏi” thành “bỏ qua mọi kiểm tra”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| In `Đang chạy` rồi in JSON cùng trên `stdout`. | Trộn thông tin điều hành với dữ liệu khiến `json.loads()` của chương trình gọi thất bại. | Sai: `print("Đang chạy")`. Đúng: `print("Đang chạy", file=sys.stderr)`; dành `stdout` cho đúng kết quả đã công bố. |
| Coi `--non-interactive` như `--yes`, tự chạy khi chưa được chấp thuận. | Nhầm chính sách không được hỏi với quyền thực thi; CI có thể thay đổi dữ liệu ngoài dự kiến. | Tách hai cờ. Thiếu chấp thuận trong chế độ không tương tác thì trả lỗi trước công việc; chỉ bỏ câu hỏi thông thường khi có `--yes`. |
| Đọc `input()` khi `stdin` là CSV hoặc pipe. | Một dòng dữ liệu bị tiêu thụ thành câu trả lời, hoặc tác vụ chờ không giới hạn. | Dành `stdin` cho đúng một vai trò. Nếu dùng nó làm dữ liệu, yêu cầu cờ chấp thuận và không đọc xác nhận từ cùng luồng. |
| Dùng `stdout.isatty()` để quyết định vẽ tiến độ trên `stderr`. | Kiểm tra nhầm nơi hiển thị: khi chỉ chuyển hướng kết quả, tiến độ trên terminal bị tắt không cần thiết. | Kiểm tra `stderr.isatty()` cho tiến độ; kiểm tra cả `stdin` và `stderr` theo chính sách hỏi của ví dụ. Vẫn dùng cờ không tương tác trong pipeline tự động. |
| Tăng “hoàn tất” sau mỗi lần thử lại, hoặc báo 100% ngay khi gửi job. | Đếm lần thử thay vì mục hoàn tất, hoặc nhầm được nhận với đã xử lý; số hiển thị không phản ánh trạng thái nghiệp vụ. | Đếm ID hoàn tất duy nhất, tách số lần thử và số lỗi; chỉ gọi trạng thái “đã commit” sau commit thật. Với hàng đợi, trả ID job và trạng thái đã gửi. |
| Ghi `\r` liên tục vào tệp log, flush từng mục bất kể tốc độ. | Giả định mọi đích đều là terminal làm log khó đọc và tăng chi phí I/O. | `auto` tắt tiến độ khi không có TTY; `always` dùng dòng hoàn chỉnh trong log. Giới hạn tần suất bằng `time.monotonic()`, nhưng vẫn xuất mốc cuối. |
| Bắt lỗi hoặc Ctrl+C rồi trả `0`, vẫn in JSON thành công. | Đường kết thúc dùng chung xóa dấu hiệu thất bại; hệ thống gọi có thể tiếp tục với kết quả chưa hoàn chỉnh. | Tách nhánh thành công và thất bại, đóng dòng tiến độ trong `finally`; khi hủy, không xuất kết quả thành công và trả mã đã công bố, như `130` trong ví dụ. Không hứa tự rollback nếu nghiệp vụ chưa hỗ trợ. |

## Bài thực hành

1. **Tạo giao thức CI tối thiểu.** Dùng `batch_demo.py` đã lưu ở phần sản phẩm mẫu. CI cần mô phỏng **7 mục**, không đọc câu trả lời, không ghi bất kỳ tiến độ nào, lưu kết quả vào `seven.json` và lỗi vào `seven.log`. Viết lệnh với đầy đủ cờ, nêu chính xác nội dung hai tệp và mã thoát khi thành công. Sau đó nêu kết quả nếu thay số mục bằng `0` nhưng giữ các cờ còn lại.
2. **Chứng minh không đọc đầu vào.** Viết kiểm thử đơn vị cho `confirm()` với luồng đầu vào giả có `isatty()` trả `False`, còn `readline()` tăng bộ đếm rồi ném `AssertionError`. Chạy hai trường hợp `non_interactive=True`: `assume_yes=False` và `assume_yes=True`. Đầu ra cần đạt: trường hợp đầu ném `ConfirmationRequired`, trường hợp sau trả `True`, và bộ đếm đọc bằng `0` trong cả hai. Dùng `io.StringIO()` làm luồng lỗi, không cần terminal thật.
3. **Kiểm chứng bộ hiển thị trên log.** Với `total=3`, dùng `io.StringIO()` lần lượt cho ba chế độ `auto`, `always`, `json`. Chỉ gọi `update(0, force=True)`, `update(3)` và `close()`. Viết kiểm thử chứng minh: `auto` không xuất gì; `always` có đúng hai dòng tiến độ đầu/cuối và không chứa `\r`; `json` có đúng hai đối tượng sự kiện, lần lượt `completed=0` và `completed=3`, cùng `total=3`. Không phụ thuộc thời gian ngủ hoặc số lần hệ điều hành lập lịch.
4. **Thiết kế một lệnh đồng bộ có thất bại một phần.** Một lệnh mới nhận dãy ID `a, b, b, c, d`, loại trùng nhưng giữ thứ tự nên kế hoạch có **4 ID**. Giả định mỗi lần chạy mới dùng kho rỗng: `a`, `b`, `c` lưu thành công; lần ghi `b` đầu gặp lỗi tạm thời rồi thử lại thành công; `d` gặp lỗi vĩnh viễn. Chốt hợp đồng cho ba chế độ: dry-run, chạy không tương tác thiếu chấp thuận, chạy `--yes --non-interactive`. Sản phẩm cần nộp là bảng điều kiện/hành vi, JSON đầu ra cho từng chế độ có kết quả, mã thoát và ít nhất ba tiêu chí Given–When–Then về không ghi khi dry-run, không đọc khi thiếu chấp thuận, không đếm lặp `b`. Quy ước cho bài này: mã `2` khi thiếu chấp thuận; mã `3` khi có thất bại một phần; một JSON tổng kết thất bại được phép xuất trên `stdout` nhưng phải có `status: "partial"`, không giả là thành công. Không gọi API thật.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài thực hành 1–4</summary>

**Bài 1.** Một lệnh đáp ứng hợp đồng là:

```sh
python batch_demo.py --items 7 --yes --non-interactive --progress never \
  > seven.json 2> seven.log
```

Mã thoát `0`; `seven.json` chứa `{"mode": "run", "processed": 7}` và một ký tự xuống dòng cuối; `seven.log` rỗng. `--yes` cấp chấp thuận, `--non-interactive` cấm hỏi và `never` tắt tiến độ chứ không tắt lỗi. Nếu đổi thành `--items 0`, mã thoát là `2`, `seven.json` rỗng và `seven.log` có thông báo cách dùng/lỗi tham số chứa `1..1000`. Không cần khớp toàn bộ thông báo của `argparse`; điều quan trọng là lỗi được phát hiện trước khi chạy và `--yes` không vượt qua ràng buộc đầu vào. Mỗi lần chạy với `>` sẽ ghi lại nội dung hai tệp, không nối thêm kết quả cũ.

**Bài 2.** Lưu kiểm thử trong thư mục thực hành có `batch_demo.py`:

```python
import io
import unittest

from batch_demo import ConfirmationRequired, confirm


class UnreadableInput:
    def __init__(self):
        self.reads = 0

    def isatty(self):
        return False

    def readline(self):
        self.reads += 1
        raise AssertionError("Không được đọc stdin")


class ConfirmationTests(unittest.TestCase):
    def test_non_interactive_never_reads(self):
        for assume_yes in (False, True):
            with self.subTest(assume_yes=assume_yes):
                source = UnreadableInput()
                errors = io.StringIO()
                kwargs = dict(
                    assume_yes=assume_yes,
                    non_interactive=True,
                    input_stream=source,
                    error_stream=errors,
                )
                if assume_yes:
                    self.assertTrue(confirm("Xử lý 2 mục", **kwargs))
                else:
                    with self.assertRaises(ConfirmationRequired):
                        confirm("Xử lý 2 mục", **kwargs)
                self.assertEqual(source.reads, 0)
                self.assertEqual(errors.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
```

Phép thử không chỉ đặt timeout: nó khiến mọi lần đọc ngoài hợp đồng thất bại ngay. Hàm `confirm()` ném ngoại lệ chứ không tự in lỗi ở nhánh này; lớp `main()` mới chuyển ngoại lệ thành thông báo và mã thoát.

**Bài 3.** Hai cập nhật bắt buộc không bị giới hạn tần suất bỏ qua: mốc đầu có `force=True`, mốc cuối bằng tổng. Do `StringIO` không phải TTY, có thể kiểm tra chính xác như sau:

```python
import io
import json
import unittest

from batch_demo import Progress


class ProgressTests(unittest.TestCase):
    def render(self, mode):
        target = io.StringIO()
        progress = Progress(3, mode, target)
        progress.update(0, force=True)
        progress.update(3)
        progress.close()
        return target.getvalue()

    def test_log_modes(self):
        self.assertEqual(self.render("auto"), "")
        text = self.render("always")
        self.assertNotIn("\r", text)
        self.assertEqual(
            text.splitlines(),
            ["Tiến độ: 0/3 (0%)", "Tiến độ: 3/3 (100%)"],
        )
        events = [json.loads(line) for line in self.render("json").splitlines()]
        self.assertEqual(events, [
            {"type": "progress", "completed": 0, "total": 3, "unit": "item"},
            {"type": "progress", "completed": 3, "total": 3, "unit": "item"},
        ])


if __name__ == "__main__":
    unittest.main()
```

Đây là kiểm thử bất biến của bộ hiển thị, không khẳng định rằng mọi lần chạy nghiệp vụ chỉ có hai sự kiện. Nó cũng không thay thế kiểm thử terminal có khả năng ghi đè dòng.

**Bài 4.** Một hợp đồng hợp lệ giữ việc loại trùng và kiểm tra đầu vào trước chính sách xác nhận:

| Điều kiện | Hành vi / đầu ra | Mã thoát |
| --- | --- | --- |
| `--dry-run --non-interactive` | Không ghi kho, không hỏi; `stdout` là `{"mode":"dry-run","ids":["a","b","c","d"],"planned":4}`. | `0` |
| Chỉ `--non-interactive`, không dry-run | Không ghi, không đọc câu trả lời; `stdout` rỗng, `stderr` hướng dẫn thêm chấp thuận hoặc dùng dry-run. | `2` |
| `--yes --non-interactive` | Thử xử lý bốn ID, chỉ thử lại lỗi tạm thời theo giới hạn công bố; `stdout` là `{"status":"partial","total":4,"processed":4,"succeeded":3,"failed":1,"failed_ids":["d"]}`. | `3` |

Trong hợp đồng này, `processed` là số **ID đã có kết quả cuối cùng**, không phải số đã lưu thành công; sự kiện tiến độ phải dùng cùng định nghĩa. Lần thử lại `b` không tăng bộ đếm ID hoàn tất, dù có thể tăng một bộ đếm riêng về số lần thử. `processed=4` không được trình bày thành “4 mục lưu thành công”; số thành công là `3` và dữ liệu đã lưu một phần không tự biến mất vì mã thoát khác `0`.

- **Given** kho rỗng và dãy ID trên, **When** dry-run, **Then** kế hoạch có bốn ID đúng thứ tự và số lần gọi hàm ghi bằng `0`.
- **Given** chế độ không tương tác thiếu chấp thuận và luồng đọc sẽ ném lỗi nếu bị gọi, **When** thực thi lệnh, **Then** trả `2`, số lần đọc/ghi đều bằng `0` và không có JSON tổng kết chạy thật.
- **Given** `b` thất bại tạm thời một lần, **When** thử lại thành công, **Then** `b` chỉ đóng góp một vào `processed` và một vào `succeeded`.
- **Given** `d` lỗi vĩnh viễn, **When** lô kết thúc, **Then** trả `3`, tổng kết có `status="partial"`, có `failed_ids=["d"]` và không khẳng định rollback ba ID đã lưu.

Hợp đồng thất bại một phần này được định nghĩa riêng cho bài 4, không thay đổi quy tắc “không có JSON thành công khi hủy/thiếu chấp thuận” của `batch_demo.py`.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `stderr` có nội dung không đủ để kết luận lệnh thất bại? Thành phần nào của hợp đồng cho biết thành công hay thất bại?
2. `isatty()` có chứng minh rằng có người đang quan sát, hoặc rằng người gọi có quyền thay đổi dữ liệu không?
3. Điều gì xảy ra với khả năng hỏi xác nhận khi chỉ `stdout` bị truyền qua pipe, còn `stdin` và `stderr` vẫn là TTY? CI nên làm gì để không phụ thuộc trạng thái này?
4. Vì sao phải kiểm tra dữ liệu và phạm vi tác động trước khi áp dụng `--yes`? Cờ này có thể thay thế xác thực hay phân quyền không?
5. Vì sao không thể luôn coi tệp được đặt tên `progress.jsonl` là JSON Lines hợp lệ khi dùng ví dụ của bài?
6. Ctrl+C có đồng nghĩa rollback không? Khi tích hợp ghi dữ liệu thật, cần phân biệt những trạng thái nào trước khi báo hoàn tất?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. `stderr` còn chứa tiến độ và cảnh báo trong lần chạy thành công. Chương trình gọi cần kiểm tra **mã thoát theo hợp đồng của CLI**, đồng thời đọc định dạng kết quả đã công bố; không suy thất bại chỉ vì luồng lỗi không rỗng.
2. Không. `isatty()` chỉ nhận diện luồng gắn với terminal. Sự hiện diện của con người và quyền truy cập là hai điều kiện khác, phải do chính sách xác nhận và lớp kiểm tra quyền bảo đảm.
3. Theo ví dụ, vẫn có thể hỏi vì điều kiện hỏi dùng `stdin` và `stderr`, không dùng `stdout`. CI cần `--non-interactive` cùng thông tin/chấp thuận cần thiết để cam kết không hỏi, thay vì trông chờ pipe vô hiệu hóa tương tác.
4. Một câu trả lời đồng ý không làm đầu vào sai trở thành đúng và không thu hẹp đích chạy nhầm. `--yes` chỉ bỏ câu hỏi thông thường đã tài liệu hóa; kiểm tra dữ liệu, phạm vi, xác thực và phân quyền vẫn phải chạy.
5. Tên tệp không quyết định định dạng. Ví dụ chỉ mã hóa **tiến độ** thành JSON; lỗi xác nhận hoặc thông báo hủy trên cùng `stderr` vẫn là văn bản. Bộ tích hợp phải xử lý mã thoát và hợp đồng này, hoặc thiết kế kênh sự kiện bao phủ mọi loại thông báo.
6. Không. Ctrl+C chỉ yêu cầu dừng; tác động đã ghi có thể vẫn còn. Cần phân biệt đã thử, đã hoàn tất từng mục, đã ghi vào bộ đệm và đã commit bền vững; chỉ báo trạng thái đã được chứng minh, kèm cách tiếp tục/khôi phục nếu nghiệp vụ hỗ trợ.

</details>

## Checklist trước khi xuất bản

- [ ] Khi thành công, toàn bộ `stdout` phân tích được theo định dạng kết quả đã công bố, không có lời nhắc hoặc thanh tiến độ chen vào.
- [ ] Mỗi mã thoát cho thành công, từ chối, thiếu chấp thuận và hủy đã được ghi rõ và có ca kiểm thử tương ứng.
- [ ] Đầu vào ngoài phạm vi vẫn bị từ chối khi có `--yes`; kiểm tra đích và quyền không bị cờ này bỏ qua.
- [ ] Nhánh không tương tác thiếu chấp thuận dừng trước công việc; kiểm thử luồng giả chứng minh số lần đọc câu trả lời bằng `0`.
- [ ] Lời hỏi nêu hành động, đích/phạm vi; Enter, câu trả lời lạ và EOF đều không trở thành chấp thuận.
- [ ] `stdin` dành cho dữ liệu không bị dùng đồng thời để đọc xác nhận; pipeline có cờ tường minh thay vì phụ thuộc suy đoán TTY.
- [ ] Dry-run chỉ tạo kế hoạch theo hợp đồng; kiểm thử xác nhận hàm ghi/gửi tác vụ có tác dụng phụ không được gọi.
- [ ] `auto` không vẽ tiến độ vào đích không phải TTY; `always` trên log không tạo `\r` hoặc mã điều khiển terminal.
- [ ] `never` tắt tiến độ nhưng không nuốt thông báo lỗi hoặc kết quả chính.
- [ ] Bộ đếm tiến độ có đơn vị/ý nghĩa rõ, không đếm lặp khi thử lại; mốc cuối vẫn được xuất dù đang giới hạn tần suất.
- [ ] Hủy đóng dòng terminal đang mở, trả mã đúng và không xuất JSON thành công; tài liệu không hứa rollback nếu chưa có cơ chế đó.
- [ ] Bộ đọc sự kiện có kiểm thử nhánh lỗi/hủy, không giả định mọi dòng `stderr` là JSON chỉ vì đã chọn `--progress json`.

## Tài liệu tham khảo

- [Python — sys: System-specific parameters and functions](https://docs.python.org/3/library/sys.html): Tra cứu các luồng chuẩn `stdin`, `stdout`, `stderr` và cách kết thúc chương trình với mã thoát.
- [Python — argparse](https://docs.python.org/3/library/argparse.html): Tra cứu khai báo cờ boolean, `choices`, chuyển đổi kiểu, báo lỗi tham số và trợ giúp CLI.
- [Python — io](https://docs.python.org/3/library/io.html): Tra cứu `isatty()`, luồng văn bản và `StringIO` để tạo đầu vào/đầu ra giả khi kiểm thử giao diện.
- [Python — time](https://docs.python.org/3/library/time.html): Tra cứu `time.monotonic()` khi giới hạn tần suất cập nhật bằng thời lượng thay vì đồng hồ lịch.
- [Python — subprocess](https://docs.python.org/3/library/subprocess.html): Tra cứu `run()`, bắt hai luồng xuất, `returncode` và `timeout` để kiểm thử hành vi CLI trong tiến trình con.
