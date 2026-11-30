# Tổ chức chương trình thành hàm, mô-đun và hợp đồng rõ ràng

Khi mới học lập trình, ta có thể đặt toàn bộ câu lệnh vào một tệp và chạy từ trên xuống dưới. Cách đó đủ cho một phép tính nhỏ, nhưng nhanh chóng khó sửa khi chương trình phải đọc dữ liệu, kiểm tra lỗi, xử lý thuật toán, trình bày kết quả và giao tiếp với hệ thống khác. Một thay đổi ở bước đọc tệp có thể vô tình làm sai phép tính; một hàm gọi được ở nhiều chỗ có thể gây lỗi vì mỗi nơi hiểu đầu vào theo cách khác nhau.

Để xây dựng nền tảng khoa học máy tính vững chắc, cần biết cách **chia bài toán thành các hàm có trách nhiệm rõ ràng**, **nhóm các hàm và kiểu dữ liệu thành mô-đun có quan hệ hợp lý**, đồng thời định nghĩa **hợp đồng** giữa những phần đó. Hợp đồng mô tả đầu vào hợp lệ, kết quả được bảo đảm, lỗi có thể xảy ra và phần việc mà bên gọi phải chịu trách nhiệm.

Trong bài thực hành này, ta phát triển một chương trình Python nhỏ để phân tích nhật ký phản hồi HTTP. Qua đó, người học vận dụng tư duy phân rã, kiểu dữ liệu, logic điều kiện, thuật toán duyệt, độ phức tạp, thao tác tệp của hệ điều hành và cách tổ chức mã nguồn để dễ kiểm thử, thay đổi và tái sử dụng.

Sau bài học, bạn có thể:

- Biến một yêu cầu thực tế thành danh sách trách nhiệm và hợp đồng đầu vào/đầu ra.
- Phân biệt hàm, mô-đun, gói, giao diện và điểm khởi chạy chương trình.
- Viết và kiểm thử các hàm có kết quả rõ ràng, kiểm tra dữ liệu tại ranh giới và xử lý ngoại lệ có chủ đích.
- Tổ chức một luồng xử lý có thể mở rộng từ tệp CSV sang API hoặc cơ sở dữ liệu mà không phải viết lại thuật toán thống kê.

## 1. Bắt đầu từ một bài toán cụ thể

Một dịch vụ web xuất dữ liệu thống kê yêu cầu dưới dạng CSV:

```csv
status_code,duration_ms
200,10
500,20
404,30
503,60
```

Chương trình cần:

1. Đọc tệp CSV với hai cột bắt buộc `status_code` và `duration_ms`.
2. Bảo đảm mã HTTP là số nguyên trong khoảng từ 100 đến 599; thời gian xử lý là số hữu hạn và không âm.
3. Đếm tổng số yêu cầu và số phản hồi **5xx** (mã 500–599).
4. Tính thời gian xử lý trung bình theo mili giây; nếu không có bản ghi, hiển thị “N/A”.
5. In kết quả dễ đọc ra terminal; nếu dữ liệu hoặc tệp không hợp lệ, báo lỗi có ý nghĩa.

Với dữ liệu mẫu, kết quả mong muốn là:

```text
Số yêu cầu: 4
Lỗi 5xx: 2 (50.0%)
Thời gian trung bình: 30.0 ms
```

Một cách viết ban đầu là tạo một hàm `run()` vừa mở tệp, vừa chuyển kiểu, cộng số liệu, vừa in. Nếu sau đó chương trình cần nhận dữ liệu từ cơ sở dữ liệu hoặc xuất JSON, ta phải chạm vào cùng hàm lớn. Ta có thể giải quyết tận gốc bằng cách tách thành bốn câu hỏi:

| Câu hỏi | Phần chịu trách nhiệm | Kết quả |
|---|---|---|
Một bản ghi hợp lệ trông thế nào? | Mô hình dữ liệu | `Request` và `Summary` có bất biến |
Chuyển CSV thành bản ghi như thế nào? | Bộ phân tích đầu vào | Luồng các `Request` hợp lệ hoặc lỗi rõ ràng |
Tính số liệu từ các bản ghi như thế nào? | Thuật toán thống kê | Một `Summary` |
Đưa kết quả tới người dùng thế nào? | Định dạng và điểm khởi chạy | Chuỗi báo cáo, in ra terminal và mã thoát |

Việc phân chia dựa trên **trách nhiệm thay đổi độc lập**, không chỉ để tạo nhiều tệp. Nếu sau này định dạng dữ liệu từ CSV chuyển sang JSON, thuật toán tính trung bình và đếm 5xx vẫn có thể giữ nguyên.

## 2. Hàm là một đơn vị hành vi có hợp đồng

Một hàm nhận tham số, thực hiện một hành vi đã xác định và có thể trả kết quả. Việc tách hàm giúp đặt tên cho từng bước giải quyết vấn đề:

```python
def is_server_error(status_code: int) -> bool:
    """Trả True nếu status_code thuộc dải HTTP 5xx."""
    return 500 <= status_code <= 599
```

Hàm trên có **tên diễn đạt ý định**, **đầu vào rõ ràng**, **kiểu đầu ra rõ ràng** và một hành vi có thể kiểm tra. Tuy nhiên, chú thích kiểu `int` trong Python không tự động ngăn bên gọi truyền chuỗi hoặc số thực. Vì thế, một hợp đồng hoàn chỉnh còn phải nói rõ những giá trị nào hợp lệ và ai chịu trách nhiệm kiểm tra.

### 2.1. Tiền điều kiện, hậu điều kiện và bất biến

- **Tiền điều kiện (precondition):** Điều phải đúng trước khi gọi. Ví dụ `status_code` phải là số nguyên hợp lệ.
- **Hậu điều kiện (postcondition):** Điều được bảo đảm khi hàm kết thúc thành công. Ví dụ kết quả của `is_server_error` là `True` nếu và chỉ nếu mã nằm trong khoảng 500–599.
- **Bất biến (invariant):** Điều luôn phải đúng với một đối tượng hoặc trạng thái hợp lệ. Ví dụ một bản ghi yêu cầu không thể có thời gian xử lý âm.

Có thể viết hợp đồng dưới dạng logic:

\[
\operatorname{isServerError}(c)=
\begin{cases}
\text{True}, & 500\le c\le599,\\
\text{False}, & \text{ngược lại}.
\end{cases}
\]

Với tiền điều kiện `c` là số nguyên từ 100 đến 599, hàm luôn trả một giá trị Boolean. Đây là hợp đồng về **ngữ nghĩa**, không chỉ là hình dạng của dữ liệu.

### 2.2. Một hàm nên làm bao nhiêu việc?

Một hàm tốt thường làm **một công việc có thể đặt tên và mô tả rõ ràng**. Không cần biến mỗi dòng lệnh thành một hàm mới. Hãy tách khi có ít nhất một lý do thực tế: hành vi cần được kiểm thử riêng, có thể tái sử dụng, có quy tắc lỗi riêng, hoặc thay đổi vì một nguyên nhân độc lập.

Ví dụ, `parse_duration` có thể chuyển một ô CSV sang số; `summarize` chỉ nên tính thống kê từ những bản ghi đã hợp lệ. Nếu `summarize` vừa đọc tệp vừa tính toán, ta khó kiểm thử thuật toán mà không phải tạo dữ liệu trên đĩa.

### 2.3. Hàm thuần và tác dụng phụ

Một **hàm thuần (pure function)** cho cùng đầu vào sẽ tạo cùng kết quả và không tạo tác dụng phụ quan sát được như ghi tệp, gửi yêu cầu mạng hay thay đổi biến toàn cục. Hàm tính toán thuần thường dễ kiểm thử và kết hợp:

```python
def average(total_ms: float, count: int) -> float | None:
    if count < 0:
        raise ValueError("count không được âm")
    if count == 0:
        return None
    return total_ms / count
```

Hàm `average` minh họa cách biểu diễn trường hợp “không có giá trị trung bình” bằng `None` thay vì trả 0 gây hiểu nhầm. Để biến nó thành hợp đồng đầy đủ cho dữ liệu không âm, vẫn cần kiểm tra cả `total_ms` hoặc bảo đảm đầu vào được tạo từ một lớp dữ liệu đã hợp lệ. Đó là ví dụ cho thấy **ghi chú kiểu, kiểm tra ở ranh giới và quy tắc gọi hàm phải thống nhất**.

Không phải mọi hàm đều cần thuần: chương trình vẫn phải đọc tệp, gọi API và ghi báo cáo. Cách tổ chức hiệu quả là giữ **phần tính toán thuần ở lõi** và gom **tác dụng phụ ở ranh giới**.

## 3. Mô-đun, gói và hướng phụ thuộc

Trong Python, **mô-đun (module)** thường là một tệp `.py` chứa các hàm, lớp và hằng số. **Gói (package)** nhóm nhiều mô-đun dưới một tên chung; thư mục có `__init__.py` là dạng gói truyền thống dễ hiểu cho người mới học.

Cấu trúc đề xuất cho ví dụ:

```text
project/
├── request_monitor/
│   ├── __init__.py
│   ├── model.py       # Kiểu dữ liệu và bất biến
│   ├── parser.py      # Đọc và kiểm tra CSV
│   ├── stats.py       # Tính thống kê
│   ├── report.py      # Tạo chuỗi kết quả
│   └── main.py        # Giao diện dòng lệnh
└── tests/
    ├── test_stats.py
    └── test_parser.py
```

Các tệp trên là **cấu trúc minh họa bên trong bài học**; người học có thể tự tạo chúng trong một dự án thử nghiệm để thực hành. Khi chạy lệnh từ thư mục `project/`, Python có thể tìm gói `request_monitor` trên đường dẫn import.

Hướng phụ thuộc mong muốn:

```mermaid
flowchart TD
    A["main.py: xử lý CLI / tệp"] --> B["parser.py: CSV → Request"]
    A --> C["stats.py: Request → Summary"]
    A --> D["report.py: Summary → text"]
    B --> E["model.py: Request, Summary"]
    C --> E
    D --> E
```

Mô-đun `stats.py` không cần biết dữ liệu đến từ CSV, HTTP hay bảng SQL. Mô-đun `report.py` không cần mở tệp. Sự tách biệt này gọi là **ghép nối lỏng (low coupling)**: các phần phụ thuộc vào ít chi tiết của nhau nhất có thể. Mỗi mô-đun cũng nên có **tính kết dính cao (high cohesion)**: những thành phần trong đó phục vụ một trách nhiệm gần nhau.

### 3.1. Hợp đồng công khai giữa các mô-đun

| Thành phần | Đầu vào | Đầu ra thành công | Lỗi được công bố |
|---|---|---|---|
`Request(status_code, duration_ms)` | Mã HTTP, thời gian tính bằng ms | Đối tượng bất biến chứa bản ghi hợp lệ | `ValueError` nếu ngoài miền giá trị |
`iter_requests(source)` | Luồng văn bản CSV có hai cột bắt buộc | Iterator các `Request` hợp lệ | `ValueError` nếu dữ liệu sai; lỗi đọc từ nguồn có thể nổi lên |
`summarize(requests)` | Iterable các `Request` hợp lệ | `Summary` với số lượng, số lỗi và trung bình | Sai hợp đồng đầu vào có thể gây lỗi thay vì tự sửa ngầm |
`render_summary(summary)` | `Summary` hợp lệ | Chuỗi nhiều dòng để hiển thị | Không truy cập tệp, không in |
`main(argv)` | Tham số dòng lệnh và hệ thống tệp | Mã thoát 0 khi thành công, 2 cho lỗi dữ liệu/tệp | Báo chi tiết lỗi ra stderr |

Lỗi trong mô-đun cũng là một phần của hợp đồng. Trả một chuỗi rỗng khi tệp hỏng có thể khiến bên gọi lầm tưởng rằng dữ liệu hợp lệ nhưng không có yêu cầu nào. Với lỗi dữ liệu, **báo lỗi có cấu trúc rõ ràng thường tốt hơn âm thầm tạo số liệu sai**.

## 4. Bước 1 — Mô hình dữ liệu với bất biến

Trong `request_monitor/model.py`, dùng `dataclass` để biểu diễn dữ liệu và dùng `__post_init__` để kiểm tra bất biến:

```python
# request_monitor/model.py
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Request:
    status_code: int
    duration_ms: float

    def __post_init__(self) -> None:
        if type(self.status_code) is not int or not (100 <= self.status_code <= 599):
            raise ValueError("status_code phải là số nguyên từ 100 đến 599")

        duration = self.duration_ms
        if (
            isinstance(duration, bool)
            or not isinstance(duration, (int, float))
            or not isfinite(duration)
            or duration < 0
        ):
            raise ValueError("duration_ms phải là số hữu hạn không âm")


@dataclass(frozen=True)
class Summary:
    total: int
    server_errors: int
    average_ms: float | None

    def __post_init__(self) -> None:
        if type(self.total) is not int or self.total < 0:
            raise ValueError("total phải là số nguyên không âm")
        if (
            type(self.server_errors) is not int
            or not (0 <= self.server_errors <= self.total)
        ):
            raise ValueError("server_errors không hợp lệ")

        if self.total == 0:
            if self.average_ms is not None:
                raise ValueError("Tập rỗng phải có average_ms=None")
        elif (
            isinstance(self.average_ms, bool)
            or not isinstance(self.average_ms, (int, float))
            or not isfinite(self.average_ms)
            or self.average_ms < 0
        ):
            raise ValueError("average_ms phải là số hữu hạn không âm")
```

`frozen=True` ngăn các thao tác gán trường thông thường sau khi đối tượng được tạo, giúp hạn chế trạng thái bị sửa ngoài ý muốn. Nó **không phải cơ chế bất biến tuyệt đối trước mọi kỹ thuật phản chiếu trong Python**; với các kiểu dữ liệu đơn giản của ví dụ, đó là lựa chọn phù hợp.

**Tại sao kiểm tra cả `NaN` và vô cực?** Python chấp nhận `float("nan")` và `float("inf")`, nhưng chúng không đại diện cho thời gian xử lý hợp lệ. Nếu để lọt vào phép tính trung bình, chương trình có thể sinh kết quả khó hiểu. `isfinite` giúp bảo đảm số thực hữu hạn.

**Tại sao kiểm tra `type(...) is int` ở `status_code`?** Trong Python, `bool` là kiểu con của `int`: `isinstance(True, int)` trả `True`. Ở đây mã HTTP phải là số nguyên thật, không phải giá trị Boolean hoặc số thực.

Đây là ví dụ về **thiết kế kiểu dữ liệu để trạng thái sai khó xuất hiện**. Những kiểm tra lặp lại tại mọi nơi sử dụng `Request` được gom về ranh giới tạo đối tượng.

## 5. Bước 2 — Chuyển dữ liệu ngoài thành dữ liệu miền

Tệp CSV là dữ liệu văn bản; trước khi được kiểm tra, các ô `"500"` và `"20"` vẫn chỉ là chuỗi. Mô-đun `parser.py` chịu trách nhiệm đọc, chuyển kiểu và phát hiện lỗi:

```python
# request_monitor/parser.py
import csv
from collections.abc import Iterator
from typing import TextIO

from .model import Request


REQUIRED_COLUMNS = {"status_code", "duration_ms"}


def iter_requests(source: TextIO) -> Iterator[Request]:
    """Đọc các bản ghi CSV; cột bắt buộc phải có tên chính xác."""
    rows = csv.DictReader(source)

    if (
        rows.fieldnames is None
        or len(rows.fieldnames) != len(set(rows.fieldnames))
        or not REQUIRED_COLUMNS.issubset(rows.fieldnames)
    ):
        raise ValueError(
            "CSV phải có hai cột không trùng: status_code, duration_ms"
        )

    for row in rows:
        line_no = rows.line_num
        try:
            if None in row:
                raise ValueError("Số cột vượt quá tiêu đề")

            status_code = int(row["status_code"])
            duration_ms = float(row["duration_ms"])
            yield Request(status_code=status_code, duration_ms=duration_ms)
        except (TypeError, ValueError, KeyError) as exc:
            raise ValueError(f"Dòng {line_no}: dữ liệu không hợp lệ") from exc
```

Ở đây, `iter_requests` là **generator**: nó sinh từng `Request` khi bên gọi duyệt, thay vì bắt buộc tạo danh sách chứa toàn bộ tệp. Điều này hữu ích khi nhật ký có hàng triệu bản ghi.

Hợp đồng của parser có vài chi tiết cần hiểu:

- Tên cột phải chính xác, không trùng; thứ tự các cột có thể thay đổi và có thể có cột bổ sung.
- Ô thiếu, ô không chuyển được thành số, mã HTTP ngoài miền giá trị và thời gian `NaN`/vô cực đều gây `ValueError`.
- Lỗi kèm số dòng CSV giúp xác định nơi cần sửa. Với trường CSV nhiều dòng đặt trong dấu nháy kép, `rows.line_num` tính số dòng vật lý đến cuối bản ghi hiện tại.
- Parser **không tự đóng** `source` vì nó không sở hữu luồng đã được truyền vào. Bên gọi chịu trách nhiệm mở và đóng; việc duyệt generator phải diễn ra khi luồng còn mở.

Nhờ vậy, bộ thống kê không phải đoán xem một chuỗi “không có dữ liệu” có nghĩa là giá trị 0, thiếu dữ liệu hay lỗi.

## 6. Bước 3 — Thuật toán thống kê chỉ xử lý dữ liệu hợp lệ

Trong `request_monitor/stats.py`:

```python
# request_monitor/stats.py
from collections.abc import Iterable

from .model import Request, Summary


def summarize(requests: Iterable[Request]) -> Summary:
    """Duyệt một lượt để thống kê phản hồi HTTP."""
    total = 0
    server_errors = 0
    total_duration = 0.0

    for request in requests:
        total += 1
        if 500 <= request.status_code <= 599:
            server_errors += 1
        total_duration += request.duration_ms

    mean = total_duration / total if total > 0 else None
    return Summary(
        total=total,
        server_errors=server_errors,
        average_ms=mean,
    )
```

Tại sao không mở tệp bên trong `summarize`? Bởi vì phép tính không phụ thuộc CSV. Có thể gọi hàm này từ:

```python
from request_monitor.model import Request
from request_monitor.stats import summarize

data = [
    Request(200, 10.0),
    Request(500, 20.0),
    Request(404, 30.0),
    Request(503, 60.0),
]

result = summarize(data)
print(result.total)          # 4
print(result.server_errors)  # 2
print(result.average_ms)     # 30.0
```

Đây là ví dụ của **đảo phụ thuộc theo cách thực dụng**: thay vì thuật toán tự tìm nguồn dữ liệu, bên gọi cung cấp một iterable. Một iterator từ tệp, danh sách trong bộ nhớ hoặc luồng dữ liệu từ cơ sở dữ liệu đều có thể đáp ứng cùng giao diện duyệt.

### 6.1. Phân tích độ phức tạp

Giả sử có `n` bản ghi hợp lệ. Hàm `summarize` duyệt qua mỗi bản ghi đúng một lần và thực hiện số phép toán hằng số cho mỗi lần:

\[
T(n)=O(n).
\]

Nó chỉ giữ ba biến cộng dồn và một đối tượng kết quả, nên phần bộ nhớ tăng thêm do thuật toán là:

\[
S(n)=O(1).
\]

Nếu `requests` là danh sách có sẵn, danh sách đó vẫn chiếm `O(n)` bộ nhớ; kết luận `O(1)` chỉ nói về **bộ nhớ bổ sung của `summarize`**. Khi parser và thuật toán được ghép theo kiểu generator, chương trình có thể xử lý dữ liệu tuần tự mà không phải giữ toàn bộ tệp trong RAM.

### 6.2. Bất biến của vòng lặp

Sau khi xử lý `k` bản ghi, các biến phải thỏa:

- `total = k`.
- `server_errors` bằng số bản ghi có mã trong khoảng 500–599 thuộc `k` bản ghi đầu.
- `total_duration` bằng tổng thời gian của `k` bản ghi đầu (trong giới hạn số học dấu phẩy động).

Đây là **bất biến vòng lặp**: khởi đầu đúng ở `k=0`, mỗi bước duy trì tính đúng đắn và khi kết thúc suy ra kết quả. Phân tích này cho thấy việc tổ chức hàm hỗ trợ cả **lập luận logic về thuật toán**, không chỉ cải thiện cách đọc mã.

## 7. Bước 4 — Định dạng kết quả tách khỏi tính toán

Mô-đun `request_monitor/report.py` biến đối tượng `Summary` thành chuỗi:

```python
# request_monitor/report.py
from .model import Summary


def render_summary(summary: Summary) -> str:
    if summary.total == 0:
        return (
            "Số yêu cầu: 0\n"
            "Lỗi 5xx: 0 (N/A)\n"
            "Thời gian trung bình: N/A"
        )

    error_rate = 100.0 * summary.server_errors / summary.total
    return (
        f"Số yêu cầu: {summary.total}\n"
        f"Lỗi 5xx: {summary.server_errors} ({error_rate:.1f}%)\n"
        f"Thời gian trung bình: {summary.average_ms:.1f} ms"
    )
```

Hàm này **không gọi `print`** và không ghi tệp. Do đó, khi muốn hiển thị trên web, lưu báo cáo hoặc viết bài kiểm thử, chương trình có thể dùng cùng chuỗi theo cách khác. Giá trị `N/A` cho tệp rỗng làm rõ rằng trung bình và tỷ lệ lỗi **chưa có mẫu để tính**, khác với giá trị số 0.

Việc trình bày một chữ số sau dấu phẩy là yêu cầu giao diện. Khi cần phân tích thống kê chính xác hơn, dữ liệu gốc vẫn là số thực trong `Summary`; không nên dùng chuỗi đã làm tròn làm đầu vào cho phép tính tiếp theo.

## 8. Bước 5 — Điểm khởi chạy phối hợp các mô-đun

Mô-đun `request_monitor/main.py` sở hữu thao tác tệp và xuất thông tin ra terminal:

```python
# request_monitor/main.py
import argparse
import csv
import sys
from pathlib import Path

from .parser import iter_requests
from .report import render_summary
from .stats import summarize


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(
        description="Thống kê thời gian phản hồi và số yêu cầu 5xx."
    )
    cli.add_argument("csv_path", type=Path, help="Đường dẫn tệp CSV")
    args = cli.parse_args(argv)

    try:
        with args.csv_path.open("r", encoding="utf-8", newline="") as source:
            summary = summarize(iter_requests(source))
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 2

    print(render_summary(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Giả sử đã tạo các tệp đúng cấu trúc `project/` và lưu dữ liệu mẫu thành `requests.csv` tại thư mục đó, có thể chạy từ `project/`:

```bash
python -m request_monitor.main requests.csv
```

Lệnh `python -m` thực thi mô-đun trong ngữ cảnh gói, nên những import tương đối như `from .parser import ...` có ngữ cảnh phù hợp. Chạy trực tiếp `python request_monitor/main.py` có thể khiến import tương đối lỗi vì mô-đun không được thực thi với cùng ngữ cảnh gói.

Ở đây có ba lớp trách nhiệm:

1. **Hệ điều hành** cung cấp cơ chế mở tệp, đọc ký tự, ghi chuẩn ra (`stdout`), ghi lỗi (`stderr`) và mã thoát của tiến trình.
2. **Mô-đun điều phối** quyết định trình tự đọc → phân tích → trình bày và bắt các lỗi được quy định ở ranh giới.
3. **Lõi tính toán** chỉ cần các đối tượng hợp lệ, không phụ thuộc đường dẫn, terminal hay kiểu tệp.

Một điểm dễ bỏ sót là generator `iter_requests(source)` được tiêu thụ **bên trong** khối `with`. Nếu trả generator ra ngoài khối rồi mới duyệt, tệp có thể đã đóng. Quyền sở hữu tài nguyên cũng là một phần của hợp đồng.

## 9. Kiểm thử từng hợp đồng và tích hợp chúng

Các hàm nhỏ cho phép kiểm thử những hành vi cốt lõi mà không cần khởi động toàn bộ chương trình.

### 9.1. Kiểm thử thuật toán độc lập với tệp

Trong `tests/test_stats.py`:

```python
import unittest

from request_monitor.model import Request
from request_monitor.stats import summarize


class SummaryTests(unittest.TestCase):
    def test_counts_and_average(self):
        requests = [
            Request(200, 10.0),
            Request(500, 20.0),
            Request(404, 30.0),
            Request(503, 60.0),
        ]
        result = summarize(requests)
        self.assertEqual(result.total, 4)
        self.assertEqual(result.server_errors, 2)
        self.assertEqual(result.average_ms, 30.0)

    def test_empty_input(self):
        result = summarize([])
        self.assertEqual(result.total, 0)
        self.assertEqual(result.server_errors, 0)
        self.assertIsNone(result.average_ms)

    def test_invalid_domain_value(self):
        with self.assertRaises(ValueError):
            Request(700, 10.0)
        with self.assertRaises(ValueError):
            Request(200, float("nan"))


if __name__ == "__main__":
    unittest.main()
```

Kiểm thử trên cho biết thuật toán có xử lý đúng trường hợp thông thường, dữ liệu rỗng và điều kiện bất biến của mô hình dữ liệu hay không.

### 9.2. Kiểm thử bộ phân tích dữ liệu

Trong `tests/test_parser.py`:

```python
import unittest
from io import StringIO

from request_monitor.parser import iter_requests


class ParserTests(unittest.TestCase):
    def test_valid_csv(self):
        source = StringIO(
            "status_code,duration_ms\n"
            "200,12.5\n"
            "500,9.0\n"
        )
        records = list(iter_requests(source))
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0].duration_ms, 12.5)
        self.assertEqual(records[1].status_code, 500)

    def test_missing_column(self):
        source = StringIO("status_code\n200\n")
        with self.assertRaises(ValueError):
            list(iter_requests(source))

    def test_non_finite_duration(self):
        source = StringIO("status_code,duration_ms\n200,nan\n")
        with self.assertRaises(ValueError):
            list(iter_requests(source))


if __name__ == "__main__":
    unittest.main()
```

Ví dụ dùng `StringIO` làm nguồn dữ liệu trong bộ nhớ. Đây là **thay thế phụ thuộc** ở mức đơn giản: parser chỉ cần đối tượng cung cấp giao diện đọc văn bản tương thích, không yêu cầu một tệp thật trên đĩa.

Sau khi tạo các tệp ví dụ, từ thư mục `project/` có thể chạy:

```bash
python -m unittest discover -s tests -v
```

Ngoài các bài kiểm thử đơn vị, nên kiểm tra luồng từ đầu đến cuối bằng một tệp CSV mẫu, xác minh mã thoát và chuỗi in ra. Những tình huống bổ sung có giá trị gồm tệp không tồn tại, thiếu cột, dữ liệu bị thiếu, mã HTTP ở biên 499/500/599 và tệp rỗng chỉ có dòng tiêu đề.

**Không nên kiểm thử chỉ bằng cách lặp lại mã nguồn trong bài kiểm thử.** Hãy dựa vào hợp đồng và kết quả mong đợi. Nếu implementation thay đổi nhưng vẫn giữ đúng hợp đồng, kiểm thử nên tiếp tục đạt.

## 10. Hợp đồng rõ ràng còn bao gồm lỗi, trạng thái và quyền sở hữu

### 10.1. Trả kết quả hay phát sinh ngoại lệ?

Có hai cách phổ biến để biểu diễn trường hợp không thành công:

- **Ngoại lệ (exception):** phù hợp khi dữ liệu vi phạm tiền điều kiện hoặc việc truy cập tệp thất bại. Ví dụ, mã HTTP `700` không hợp lệ nên tạo `Request` gây `ValueError`.
- **Giá trị kết quả có trạng thái:** hữu ích khi thất bại là khả năng được kỳ vọng thường xuyên, ví dụ API trả về đối tượng chứa `success`, `value` và `error`. Một số ngôn ngữ cung cấp kiểu `Result<T, E>` hoặc `Either`.

Không có một cách dùng duy nhất cho mọi hệ thống. Điều quan trọng là **bên gọi biết phải xử lý trường hợp không thành công ra sao**. Trong ví dụ này, parser báo lỗi; `main` dịch lỗi thành thông báo và mã thoát. Không được bắt mọi ngoại lệ rồi tiếp tục trả kết quả giả như không có dữ liệu.

### 10.2. Đừng dùng `assert` để xác nhận dữ liệu không tin cậy

`assert` hữu ích khi kiểm tra giả định nội bộ trong lúc phát triển, nhưng trong Python các câu lệnh `assert` có thể bị bỏ qua khi chạy chế độ tối ưu hóa (`python -O`). Vì vậy, điều kiện bắt buộc để chấp nhận dữ liệu ngoài nên được kiểm tra bằng điều kiện tường minh và phát sinh ngoại lệ phù hợp:

```python
def parse_port(raw: str) -> int:
    try:
        port = int(raw)
    except ValueError as exc:
        raise ValueError("Cổng mạng phải là số nguyên") from exc

    if not (1 <= port <= 65535):
        raise ValueError("Cổng mạng phải nằm trong khoảng 1..65535")
    return port
```

Ví dụ này còn minh họa quan hệ giữa **biểu diễn văn bản** và **giá trị số**: chuyển kiểu phải được thực hiện trước khi kiểm tra miền giá trị.

### 10.3. Làm rõ tác dụng phụ và quyền sở hữu tài nguyên

Hợp đồng nên trả lời được:

- Hàm có sửa đối tượng đầu vào không?
- Hàm có truy cập tệp, cơ sở dữ liệu, mạng hoặc đồng hồ hệ thống không?
- Nếu gọi hai lần, kết quả có giống nhau không?
- Ai mở và đóng tệp hoặc kết nối? Có trả một iterator chỉ còn hợp lệ khi nguồn đang mở không?
- Hàm có thể ném ngoại lệ nào; những ngoại lệ đó được xử lý ở đâu?

Ví dụ, một hàm truy vấn dữ liệu từ mạng cần mô tả thêm timeout, khả năng lỗi kết nối và việc gọi lại có an toàn không. Đây là lúc các khái niệm **hệ điều hành, mạng, cơ sở dữ liệu và hợp đồng API** kết nối trực tiếp với cách chia mô-đun.

## 11. Tránh các lỗi thiết kế thường gặp

| Dấu hiệu | Vì sao gây vấn đề? | Cách cải thiện |
|---|---|---|
Một hàm vừa đọc tệp, tính toán, in báo cáo và gửi HTTP | Khó kiểm thử riêng; thay đổi I/O ảnh hưởng thuật toán | Đưa I/O ra ranh giới, giữ hàm tính toán nhận dữ liệu đã hợp lệ |
Hàm có tên `process_data` hoặc `handle` nhưng làm nhiều việc | Người đọc không biết hợp đồng cụ thể | Đặt tên theo kết quả như `iter_requests`, `summarize`, `render_summary` |
Hàm trả `0` khi dữ liệu rỗng dù 0 là giá trị hợp lệ | Không phân biệt “không có dữ liệu” và “trung bình bằng 0” | Dùng `None` hoặc kiểu kết quả diễn đạt rõ trường hợp vắng giá trị |
Tham số truyền bằng thứ tự mà không rõ đơn vị | Dễ nhầm giây với mili giây, hoặc phần trăm với tỷ lệ 0–1 | Dùng tên chứa đơn vị, kiểu có ý nghĩa và tài liệu hợp đồng |
Mô-đun import lẫn nhau theo vòng | Khó xác định thứ tự khởi tạo; kiến trúc phụ thuộc chồng chéo | Tách kiểu dữ liệu/hợp đồng chung xuống mô-đun thấp hơn |
Biến toàn cục bị sửa từ nhiều hàm | Khó tìm nguyên nhân và tái hiện lỗi | Truyền trạng thái tường minh hoặc gói trạng thái trong một đối tượng có hợp đồng |
Hàm bắt `Exception` rồi bỏ qua | Lỗi dữ liệu và lỗi lập trình có thể bị che mất | Bắt ngoại lệ dự kiến ở ranh giới có khả năng xử lý |
Chia một dòng mã thành một mô-đun riêng | Nhiều tệp nhưng không thêm ranh giới trách nhiệm hữu ích | Chia theo những lý do thay đổi độc lập, tránh phân mảnh quá mức |

### 11.1. Sử dụng kiểu dữ liệu để chống nhầm lẫn

Xét hai giá trị `duration_ms = 300` và `duration_seconds = 300`. Cả hai đều là số, nhưng mang ý nghĩa khác nhau. Với hệ thống lớn, có thể dùng kiểu riêng, đối tượng giá trị (*value object*) hoặc kiểu có nhãn để giảm nguy cơ nhầm đơn vị. Bài thực hành đơn giản đã dùng tên `duration_ms` và kiểm tra số không âm như bước khởi đầu.

### 11.2. Hợp đồng phải ổn định khi thay đổi implementation

Một mô-đun có thể thay danh sách bằng generator, thay thuật toán cộng lặp bằng cách khác, hoặc dùng thư viện phân tích CSV mới. Nếu đầu vào, đầu ra, quy tắc lỗi và hành vi quan sát được của giao diện công khai vẫn đúng, phần còn lại của chương trình ít phải thay đổi.

Đây là lý do **kiểm thử hợp đồng** quan trọng: nó bảo vệ điều người dùng và mô-đun khác đang dựa vào, thay vì buộc mọi chi tiết bên trong phải giữ nguyên.

## 12. Bài thực hành mở rộng

### Bài 1 — Thêm tỷ lệ lỗi 4xx mà vẫn giữ phân chia trách nhiệm

Yêu cầu: đếm thêm các yêu cầu có mã 400–499. Xác định những phần thực sự cần sửa. Một hướng giải quyết là thêm trường `client_errors` vào `Summary`, cập nhật `summarize` để đếm, và cập nhật `render_summary` để hiển thị. Parser CSV và điểm mở tệp không cần thay đổi. Nhớ bổ sung bất biến `0 <= client_errors <= total` và kiểm thử trường hợp mã 399, 400, 499, 500.

**Điều cần rút ra:** thay đổi một quy tắc nghiệp vụ không nên buộc sửa các lớp đọc tệp vốn không liên quan.

### Bài 2 — Thay CSV bằng dữ liệu từ cơ sở dữ liệu

Giả sử một truy vấn SQL trả các hàng có `status_code` và `duration_ms`. Hãy viết một adapter chuyển từng hàng thành `Request` hợp lệ rồi đưa vào `summarize`. Cần xử lý lỗi truy vấn, vòng đời kết nối và giá trị SQL `NULL`. Thuật toán thống kê không nên phụ thuộc tên bảng hoặc loại cơ sở dữ liệu.

**Điều cần rút ra:** tách phần **cung cấp dữ liệu** khỏi phần **xử lý dữ liệu** làm chương trình dễ mở rộng.

### Bài 3 — Kiểm chứng độ phức tạp với nhật ký lớn

Tạo tập dữ liệu có `n` và `2n` bản ghi, ước lượng thời gian xử lý khi chạy trong cùng điều kiện, rồi so sánh với kỳ vọng `O(n)`. Số đo thực tế chịu ảnh hưởng của đọc đĩa, cache, bộ lập lịch tiến trình và môi trường chạy, nên không nhất thiết thời gian tăng chính xác gấp đôi.

**Điều cần rút ra:** phân tích độ phức tạp là mô hình lý thuyết; đo hiệu năng giúp hiểu thêm tác động của hệ điều hành và I/O.

### Bài 4 — Thiết kế hợp đồng trước khi viết mã

Chọn bài toán: “đọc danh sách điểm số và tìm điểm trung bình cho từng lớp”. Tự viết hợp đồng cho bốn trách nhiệm: đọc dữ liệu, kiểm tra điểm hợp lệ, nhóm theo lớp và định dạng báo cáo. Trả lời rõ điều gì xảy ra khi lớp không có học viên, điểm ngoài khoảng 0–10 hoặc tệp không tồn tại. Sau đó mới viết mã.

**Điều cần rút ra:** hợp đồng làm rõ các quyết định thường bị bỏ sót, nhất là trường hợp biên và lỗi.

## 13. Checklist khi tổ chức một chương trình mới

Trước khi coi chương trình đã hoàn chỉnh, kiểm tra:

1. **Trách nhiệm:** Mỗi hàm và mô-đun có mục đích mô tả được bằng một câu không?
2. **Đầu vào:** Kiểu, miền giá trị, đơn vị đo và thứ tự tham số đã rõ chưa?
3. **Đầu ra:** Kết quả có ý nghĩa xác định, kể cả trường hợp tập rỗng không?
4. **Bất biến:** Dữ liệu sai được chặn tại ranh giới thích hợp chưa?
5. **Lỗi:** Bên gọi biết ngoại lệ hoặc trạng thái lỗi nào có thể xảy ra chưa?
6. **Tác dụng phụ:** Hàm nào được phép đọc/ghi tệp, dùng mạng hoặc thay đổi trạng thái?
7. **Phụ thuộc:** Thuật toán cốt lõi có tránh phụ thuộc trực tiếp chi tiết I/O không?
8. **Kiểm thử:** Có kiểm tra kết quả đúng, trường hợp biên và đầu vào sai không?
9. **Hiệu năng:** Có hiểu độ phức tạp theo kích thước dữ liệu và mức dùng bộ nhớ không?
10. **Tái sử dụng:** Thay nguồn dữ liệu hoặc cách hiển thị có cần sửa thuật toán không?

Không nhất thiết tạo một hệ thống nhiều lớp cho mọi bài tập năm dòng. Mục tiêu là chọn **mức cấu trúc đủ rõ để người khác hiểu và kiểm tra**, tương ứng với quy mô, số lần thay đổi và rủi ro của chương trình.

## 14. Tổng kết

**Hàm** đóng gói một hành vi có đầu vào, đầu ra và quy tắc xác định. **Mô-đun** nhóm các thành phần có trách nhiệm gần nhau và cung cấp giao diện để những phần khác sử dụng. **Hợp đồng** nêu rõ tiền điều kiện, hậu điều kiện, bất biến, lỗi và tác dụng phụ. Khi các khái niệm này kết hợp đúng cách, chương trình dễ hiểu hơn, dễ kiểm thử hơn và có thể thay đổi một phần mà ít ảnh hưởng phần khác.

Bài phân tích nhật ký HTTP minh họa một quy trình đầy đủ: kiểm tra kiểu dữ liệu ở mô hình `Request`, chuyển CSV thành bản ghi hợp lệ ở `parser.py`, tính thống kê trong `stats.py`, định dạng kết quả tại `report.py` và giao tiếp với hệ điều hành qua `main.py`. Thuật toán tính toán chỉ cần một lượt duyệt `O(n)` và bộ nhớ bổ sung `O(1)`, thể hiện cách tư duy phân rã và tổ chức phần mềm gắn trực tiếp với logic, cấu trúc dữ liệu và độ phức tạp.

Khi thiết kế bài toán tiếp theo, hãy bắt đầu bằng câu hỏi: **“Thành phần này cam kết điều gì với bên sử dụng, và nó có cần biết chi tiết bên trong của thành phần khác không?”** Trả lời rõ hai điều đó là nền tảng để xây dựng chương trình có cấu trúc và đáng tin cậy.
