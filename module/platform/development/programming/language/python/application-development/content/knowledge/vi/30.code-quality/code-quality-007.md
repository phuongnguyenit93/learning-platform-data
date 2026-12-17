# Kiểm tra kiểu bằng mypy hoặc Pyright và xử lý sai khác giữa kiểu khai báo với dữ liệu runtime

> **Trọng tâm bài học:** Kết hợp mypy hoặc Pyright với kiểm tra dữ liệu runtime để tìm nơi hợp đồng kiểu không khớp giá trị thực. **Nguyên tắc cốt lõi:** Chỉ đưa dữ liệu chưa tin cậy vào mô hình nghiệp vụ sau khi đã kiểm tra hình dạng, kiểu và miền giá trị; annotation hay một lần kiểm tra tĩnh thành công không thay thế bước này.

## Mục tiêu học tập

- Chọn và cấu hình một công cụ kiểm tra kiểu cho dự án.
- Đọc chẩn đoán theo luồng dữ liệu thay vì sửa annotation chỉ để hết gạch đỏ.
- Phân biệt `Any`, `object`, union, giá trị `None` và giới hạn của kiểu cấu trúc.
- Đưa dữ liệu chưa xác thực qua một lớp kiểm tra trước khi tạo đối tượng nghiệp vụ.
- Viết kiểm thử để phát hiện trường hợp kiểm tra tĩnh vẫn bỏ lọt.
- Giữ cấu hình giữa máy phát triển và CI nhất quán.

## 1. Kiểu khai báo là hợp đồng cần được kiểm chứng

Trong phát triển ứng dụng Python, cùng một hàm nghiệp vụ có thể được gọi từ CLI, một API, tác vụ nền hoặc lớp truy cập cơ sở dữ liệu. Ghi `row_limit: int` giúp người đọc hiểu hàm cần gì, nhưng không biến chuỗi đến từ một tệp cấu hình thành số nguyên.

Bài học thuộc chủ đề **Chất lượng mã** của mô-đun **PYTHON_APPLICATION_DEVELOPMENT**. Trọng tâm là kết hợp kiểm tra kiểu tĩnh với kiểm tra dữ liệu khi chạy, để ứng dụng có thể được kiểm thử, đóng gói và phát hành với hợp đồng dữ liệu rõ ràng. Ví dụ chỉ dùng yêu cầu xuất báo cáo giả lập trong bộ nhớ, không kết nối máy chủ, cơ sở dữ liệu hay dịch vụ thật.

### 1.1. Ba câu hỏi khác nhau

| Lớp kiểm tra | Câu hỏi | Ví dụ |
|---|---|---|
| Kiểm tra kiểu tĩnh | Các phép gán, lời gọi và nhánh trả về có phù hợp với kiểu mà công cụ biết không? | Truyền `"25"` vào tham số `int` |
| Kiểm tra dữ liệu runtime | Giá trị thực nhận được có đúng hình dạng, kiểu và miền giá trị không? | JSON có `row_limit` là `true` hoặc `-4` |
| Kiểm thử nghiệp vụ | Với đầu vào hợp lệ, ứng dụng có xử lý đúng yêu cầu không? | Giới hạn 25 dòng nhưng hàm lại xuất 26 dòng |

Python không tự cưỡng chế annotation của hàm và biến. Vì vậy, vượt qua kiểm tra tĩnh không đồng nghĩa mọi dữ liệu bên ngoài đều hợp lệ. [Tài liệu Python về type hints](https://docs.python.org/3.11/library/typing.html).

Ví dụ sau **cố ý sai**, không thuộc bộ mã đạt kiểm tra ở phần thực hành:

```python
def doubled_limit(limit: int) -> int:
    return limit * 2

doubled_limit("25")  # Công cụ kiểm tra kiểu cần báo lỗi đối số.
```

Nếu bỏ qua chẩn đoán và chạy lời gọi này bằng Python thông thường, phép nhân chuỗi có thể tạo `"2525"`. Không có ngoại lệ không có nghĩa kết quả đúng kiểu hoặc đúng nghiệp vụ. Một lỗi tương tự có thể đi qua một thư viện thiếu thông tin kiểu rồi mới xuất hiện ở lớp xuất báo cáo.

### 1.2. Phạm vi phiên bản của ví dụ

Mã minh họa nhắm tới **Python 3.11**, dùng cú pháp `list[str]`, `str | None` và `Literal` có sẵn trong môi trường này. Đây là phiên bản đích của bài, không phải tuyên bố rằng mọi bản phát hành mới của công cụ đều chạy trên mọi Python cũ.

Mypy và Pyright phát triển độc lập. Hãy ghi lại phiên bản CLI được nhóm chọn, khóa phụ thuộc phát triển và đọc tài liệu tương ứng khi nâng cấp. Tập cờ được bật bởi `strict` của mypy có thể thay đổi giữa các phiên bản. [Cấu hình strict của mypy](https://mypy.readthedocs.io/en/stable/config_file.html#confval-strict).

Các chẩn đoán và kết quả kiểm thử được mô tả dưới đây là **kỳ vọng để đối chiếu**, không phải nhật ký chạy đã được thu thập. Không phụ thuộc vào nguyên văn thông báo hay số dòng của một phiên bản công cụ cụ thể.

## 2. Chọn công cụ và khai báo phạm vi kiểm tra

### 2.1. Mypy hoặc Pyright, không bắt buộc cả hai

Cả hai đều phân tích mã Python và thông tin kiểu mà không cần thực thi luồng nghiệp vụ của ứng dụng. Hãy chọn một công cụ làm chuẩn chặn lỗi trong CI. Chạy thêm công cụ thứ hai có thể hữu ích khi đánh giá sự khác biệt, nhưng không nên vô tình tạo hai bộ quy tắc mà nhóm không có khả năng duy trì.

| Điểm cần quyết định | Mypy | Pyright |
|---|---|---|
| Cấu hình trong bài | `[tool.mypy]` | `[tool.pyright]` |
| Chế độ dùng trong bộ ví dụ hoàn chỉnh | `strict = true` | `typeCheckingMode = "strict"` |
| Cách gọi minh họa | `python -m mypy` | `pyright` |
| Nơi công bố chuẩn của nhóm | Cấu hình dự án và phiên bản CLI đã khóa | Cấu hình dự án và phiên bản CLI đã khóa |
| Điều không thay thế | Kiểm tra dữ liệu và kiểm thử | Kiểm tra dữ liệu và kiểm thử |

Không suy ra hai chế độ có cùng tên sẽ đưa ra mọi kết luận giống nhau. Khi kết quả khác nhau, cần xem kiểu công cụ suy luận, cấu hình, thông tin thư viện và đoạn mã tối thiểu gây khác biệt.

### 2.2. Bố cục dự án học tập

Bộ ví dụ hoàn chỉnh sử dụng bố cục sau:

```text
type_boundary_demo/
├── pyproject.toml
├── export_job.py
└── tests/
    ├── __init__.py
    └── test_export_job.py
```

`tests/__init__.py` là tệp rỗng. Các đoạn mã được gắn nhãn “cố ý sai” trong bài chỉ để phân tích, không chép vào hai tệp Python trên.

Nếu chọn mypy, phần cấu hình tối thiểu trong `pyproject.toml` là:

```toml
[tool.mypy]
python_version = "3.11"
files = ["export_job.py", "tests"]
strict = true
show_error_codes = true
warn_unused_ignores = true
```

Gọi từ thư mục `type_boundary_demo`, trong môi trường đã cài mypy:

```sh
python --version
python -m mypy --version
python -m mypy --config-file pyproject.toml
```

`files` là phạm vi kiểm tra mặc định khi không truyền danh sách đích khác trên dòng lệnh. `--config-file` chọn cấu hình một cách tường minh. Lưu cấu hình vào kho mã thay vì dựa vào thiết lập riêng của một IDE. [Tài liệu cấu hình mypy](https://mypy.readthedocs.io/en/stable/config_file.html).

Nếu chọn Pyright, dùng phần cấu hình thay thế sau; có thể giữ cả hai bảng trong cùng TOML nếu dự án chủ động dùng hai công cụ:

```toml
[tool.pyright]
include = ["export_job.py", "tests"]
pythonVersion = "3.11"
typeCheckingMode = "strict"
reportUnnecessaryTypeIgnoreComment = "error"
```

Với Pyright CLI đã được cài:

```sh
pyright --version
pyright --project pyproject.toml
```

Pyright hỗ trợ `[tool.pyright]` trong TOML; nếu cùng tồn tại, `pyrightconfig.json` có ưu tiên cao hơn. `pythonVersion` mô tả phiên bản Python để phân tích, không cài đặt hoặc chuyển trình thông dịch đang chạy. [Cấu hình Pyright](https://github.com/microsoft/pyright/blob/main/docs/configuration.md). Cờ `--project` chọn tệp hoặc thư mục cấu hình. [CLI Pyright](https://github.com/microsoft/pyright/blob/main/docs/command-line.md).

Việc cài công cụ là bước chuẩn bị môi trường, không thuộc đường chạy offline của ví dụ. Có thể tham khảo [hướng dẫn bắt đầu của mypy](https://mypy.readthedocs.io/en/stable/getting_started.html) hoặc [hướng dẫn cài Pyright](https://github.com/microsoft/pyright/blob/main/docs/installation.md), chọn phiên bản phù hợp với môi trường rồi khóa lại. Sau khi chuẩn bị xong, ví dụ và bộ kiểm thử bên dưới không cần mạng.

## 3. Đọc chẩn đoán và thu hẹp kiểu có căn cứ

### 3.1. Theo dõi kiểu từ nguồn đến nơi sử dụng

Với mỗi lỗi, hãy đọc đủ bốn yếu tố:

1. Biểu thức nào đang được kiểm tra?
2. Kiểu công cụ suy luận cho biểu thức đó là gì?
3. Kiểu mà phép gán, tham số hoặc nhánh trả về yêu cầu là gì?
4. Hợp đồng nào thực sự đúng với ứng dụng?

Ví dụ một tham số yêu cầu `int` nhưng nhận `str` có thể được sửa theo các hướng rất khác nhau:

- Nơi gọi truyền nhầm biến: sửa nơi gọi.
- CLI thực sự nhận chuỗi số: phân tích cú pháp ở lớp CLI, xử lý lỗi rồi truyền số.
- Hàm có chủ đích hỗ trợ hai loại đầu vào: khai báo union và định nghĩa rõ hành vi cho từng loại.
- Chú thích của hàm sai với hợp đồng đã thống nhất: sửa annotation và các kiểm thử liên quan.

Không đổi mọi tham số sang `Any` chỉ vì cả bốn hướng đều cần suy nghĩ.

### 3.2. Xử lý `None` bằng nhánh rõ ràng

```python
def display_label(label: str | None) -> str:
    if label is None:
        return "Không nhãn"
    return label.strip()
```

Sau nhánh trả về sớm, phần còn lại chỉ xử lý chuỗi. Đây là thu hẹp kiểu theo luồng điều khiển. Các điều kiện như `isinstance(value, int)` và `value is not None` cũng cung cấp thông tin cho mypy. [Tài liệu type narrowing](https://mypy.readthedocs.io/en/stable/type_narrowing.html).

Tránh thay `is None` bằng `if not label` khi cần phân biệt `None` với chuỗi rỗng. “Không được cung cấp”, “được cung cấp nhưng rỗng” và “chuỗi có nội dung” có thể là ba trạng thái nghiệp vụ khác nhau.

### 3.3. Dùng công cụ quan sát kiểu đúng mục đích

Trong một đoạn thăm dò riêng, có thể dùng:

```python
from typing import TYPE_CHECKING, reveal_type

def usable_label(label: str | None) -> str:
    if label is None:
        return "Không nhãn"
    if TYPE_CHECKING:
        reveal_type(label)
    return label.strip()
```

`reveal_type` cho biết kiểu tĩnh mà công cụ hiểu, không thay thế `type(value)` hoặc kiểm tra dữ liệu thật. Đặt lời gọi trong nhánh `TYPE_CHECKING` giúp ví dụ không tạo đầu ra quan sát kiểu khi chạy thông thường. [Chỉ thị kiểm tra kiểu](https://typing.python.org/en/latest/spec/directives.html).

Nếu annotation là `int` nhưng giá trị runtime lại là `str`, cần truy về điểm mà dữ liệu đi vào hợp đồng đó, thay vì chỉ quan sát thêm ở chỗ lỗi phát ra.

### 3.4. `Any` và `object` có vai trò khác nhau

```python
from typing import Any

def unsafe_use(value: Any) -> int:
    return value + 1

def checked_use(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Cần một số nguyên, không nhận boolean")
    return value + 1
```

`unsafe_use` cố ý minh họa lỗ hổng: phép toán được cho qua vì `Any`, còn việc trả về `Any` có thể bị mypy strict cảnh báo. Không dùng hàm này như mẫu đạt chuẩn.

`Any` cho phép lan truyền các phép toán thiếu đảm bảo kiểu. `object` tiếp nhận giá trị bất kỳ nhưng buộc mã phải thu hẹp trước các phép toán chuyên biệt. Vì vậy, `object` là lựa chọn hữu ích tại đầu vào chưa xác thực. [Mypy về mã động](https://mypy.readthedocs.io/en/stable/dynamic_typing.html).

Một trường hợp như `dict[str, Any]` có kiểu khóa nhưng chưa bảo vệ được kiểu của giá trị. Đổi nó thành `dict[str, object]` cũng chưa xác thực dữ liệu; điều thay đổi là người viết không còn được tùy ý thao tác trên giá trị mà không kiểm tra.

## 4. Sản phẩm mẫu: ranh giới dữ liệu cho một yêu cầu xuất báo cáo

### 4.1. Hợp đồng của fixture

Ứng dụng giả lập nhận JSON mô tả một yêu cầu xuất báo cáo. Không tạo tệp báo cáo thật trong bài; phần nghiệp vụ chỉ lập một dòng mô tả.

| Trường | Bắt buộc | Quy tắc |
|---|---|---|
| `job_id` | Có | Số nguyên từ 1 đến 1.000.000.000, không nhận boolean |
| `format` | Có | Chuỗi chính xác `"csv"` hoặc `"json"` |
| `row_limit` | Có | Số nguyên từ 1 đến 1.000, không nhận boolean |
| `label` | Không | Thiếu hoặc `null` thành `None`; nếu là chuỗi thì bỏ khoảng trắng hai đầu, còn 1 đến 40 ký tự |

Chính sách bổ sung:

- Gốc dữ liệu phải là một object JSON, không phải mảng hoặc một giá trị đơn.
- Từ chối khóa ngoài bốn khóa đã công bố.
- Không tự đổi `"25"` thành `25` hoặc `25.0` thành `25` trong adapter JSON.
- Không tự đổi `"CSV"` thành `"csv"`.
- Lỗi dữ liệu phải có vị trí trường, không chỉ là một `KeyError` xuất hiện sâu trong xử lý.
- Chuỗi rỗng không tương đương với việc thiếu `label`.

Đây là quyết định hợp đồng của ví dụ. Một ứng dụng khác có thể cho phép ép kiểu, bỏ qua khóa dư hoặc dùng nhãn rỗng, nhưng phải công bố và kiểm thử chính sách đó.

Trong Python, `bool` là lớp con của `int`. Vì vậy, kiểm tra chỉ bằng `isinstance(value, int)` sẽ chấp nhận `True`. Muốn phân biệt số lượng với cờ bật/tắt phải loại boolean một cách tường minh. [Các kiểu dựng sẵn của Python](https://docs.python.org/3.11/library/stdtypes.html#boolean-type-bool).

### 4.2. Luồng xử lý

```mermaid
flowchart TD
    A["Chuỗi JSON giả lập"] --> B["Giải mã cú pháp JSON"]
    B --> C["object chưa xác thực"]
    B -->|Sai cú pháp| X["PayloadError tại ranh giới"]
    C --> D["Kiểm tra container và khóa"]
    D --> E["Kiểm tra từng trường và miền giá trị"]
    D -->|Sai cấu trúc| X
    E -->|Không hợp lệ| X
    E -->|Hợp lệ| F["ExportJob có kiểu rõ ràng"]
    F --> G["Hàm nghiệp vụ lập kế hoạch xuất báo cáo"]
    X --> H["Báo lỗi trường và dừng yêu cầu"]
```

Đặt annotation tại lớp cuối mà bỏ qua các bước ở giữa chỉ che mất vấn đề. Ngược lại, để mọi hàm nghiệp vụ tự đọc từ một dictionary thô sẽ nhân bản cùng một tập kiểm tra và làm hợp đồng khó bảo trì.

### 4.3. Mã hoàn chỉnh: `export_job.py`

```python
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Literal, cast


ExportFormat = Literal["csv", "json"]


class PayloadError(ValueError):
    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field


@dataclass(frozen=True)
class ExportJob:
    job_id: int
    format: ExportFormat
    row_limit: int
    label: str | None


def object_dict(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise PayloadError("$", "gốc dữ liệu phải là object")

    # Chỉ mô tả container đã được kiểm tra; chưa tin kiểu của khóa/giá trị.
    source = cast(dict[object, object], value)
    result: dict[str, object] = {}
    for key, item in source.items():
        if not isinstance(key, str):
            raise PayloadError("$", "khóa phải là chuỗi")
        result[key] = item
    return result


def bounded_int(
    value: object,
    field: str,
    minimum: int,
    maximum: int,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise PayloadError(field, "phải là số nguyên, không nhận boolean")
    if not minimum <= value <= maximum:
        raise PayloadError(field, f"phải nằm trong [{minimum}, {maximum}]")
    return value


def parse_format(value: object) -> ExportFormat:
    if not isinstance(value, str):
        raise PayloadError("format", "phải là chuỗi")
    if value == "csv":
        return "csv"
    if value == "json":
        return "json"
    raise PayloadError("format", "chỉ nhận csv hoặc json")


def parse_label(value: object) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise PayloadError("label", "phải là chuỗi hoặc null")
    normalized = value.strip()
    if not 1 <= len(normalized) <= 40:
        raise PayloadError("label", "cần từ 1 đến 40 ký tự sau khi strip")
    return normalized


def parse_job(value: object) -> ExportJob:
    data = object_dict(value)
    required = {"job_id", "format", "row_limit"}
    allowed = required | {"label"}

    missing = required - data.keys()
    if missing:
        raise PayloadError("$", f"thiếu trường: {', '.join(sorted(missing))}")

    unexpected = data.keys() - allowed
    if unexpected:
        raise PayloadError(
            "$",
            f"trường không hỗ trợ: {', '.join(sorted(unexpected))}",
        )

    job_id = bounded_int(data["job_id"], "job_id", 1, 1_000_000_000)
    output_format = parse_format(data["format"])
    row_limit = bounded_int(data["row_limit"], "row_limit", 1, 1_000)
    label = parse_label(data.get("label"))

    return ExportJob(
        job_id=job_id,
        format=output_format,
        row_limit=row_limit,
        label=label,
    )


def job_from_json(text: str) -> ExportJob:
    try:
        raw: object = json.loads(text)
    except json.JSONDecodeError as exc:
        raise PayloadError("$", "JSON không hợp lệ") from exc
    return parse_job(raw)


def describe_job(job: ExportJob) -> str:
    label = "Không nhãn" if job.label is None else job.label
    return (
        f"{job.job_id} | {job.format} | "
        f"tối đa {job.row_limit} dòng | {label}"
    )
```

### 4.4. Vì sao có một `cast` trong adapter?

`cast` không chuyển đổi giá trị và không thực hiện xác thực runtime. [Tài liệu `typing.cast`](https://docs.python.org/3.11/library/typing.html#typing.cast). Vị trí duy nhất sử dụng nó trong mã hoàn chỉnh có phạm vi hẹp:

1. `isinstance` đã kiểm tra container là dictionary.
2. `dict[object, object]` không hứa rằng khóa hay giá trị có kiểu nghiệp vụ nào.
3. Vòng lặp kiểm tra khóa rồi sao chép sang dictionary có khóa chuỗi.
4. Các hàm tiếp theo kiểm tra riêng từng giá trị.

Mục đích là mô tả các phần tử còn chưa biết của một container đã nhận diện, tránh để `Any` hoặc kiểu phần tử chưa xác định lan ra cả adapter. Nó không tương đương với `cast(ExportJob, raw)` hoặc `cast(dict[str, int], raw)` khi chưa xác thực.

Các trường của `ExportJob` đều là giá trị vô hướng và adapter tạo đối tượng mới. Điều này giúp tránh giữ lại tham chiếu đến một dictionary đầu vào có thể bị sửa sau khi kiểm tra. Khi mở rộng sang danh sách hay cấu trúc lồng nhau, cần kiểm tra phần tử và quyết định sao chép hoặc chuẩn hóa chúng, không chỉ kiểm tra container ngoài.

### 4.5. Những đảm bảo và giới hạn

- `parse_job` nhận `object` nên bộ kiểm thử có thể đưa vào cả dữ liệu sai mà không phải dùng `Any`.
- `bounded_int` tách hai yêu cầu: kiểu số nguyên và khoảng giá trị. Kiểu `int` tự nó không diễn đạt khoảng từ 1 đến 1.000.
- `parse_format` trả về các literal cụ thể; lớp nghiệp vụ không cần so sánh với mọi chuỗi có thể có.
- `data.get("label")` chủ ý gộp thiếu trường và `null`. Nếu hợp đồng cần phân biệt hai trường hợp, phải kiểm tra sự hiện diện của khóa riêng.
- `describe_job` chỉ nhận mô hình nội bộ, không đọc JSON và không tự lặp lại việc kiểm tra dữ liệu thô.

`@dataclass` giúp tạo các phương thức thông thường; nó không tự kiểm tra mọi annotation. `frozen=True` không phải một bộ xác thực đầu vào. Mã nội bộ vẫn phải tôn trọng hợp đồng khi tự gọi constructor. [Tài liệu dataclasses](https://docs.python.org/3.11/library/dataclasses.html).

Bộ giải mã JSON xử lý cú pháp và ánh xạ giá trị JSON sang giá trị Python; nó không biết `row_limit` của ứng dụng phải nằm trong khoảng nào. [Tài liệu json](https://docs.python.org/3.11/library/json.html). Ví dụ này giả định fixture nhỏ, thông thường. Với đầu vào từ dịch vụ thật còn phải đặt giới hạn kích thước ở lớp nhận dữ liệu và quyết định chính sách cho khóa trùng, phiên bản schema, thời gian xử lý hoặc dữ liệu lồng nhau. Không coi parser minh họa là toàn bộ lớp bảo vệ của một API.

### 4.6. Ghép đầu vào, mô hình và đầu ra hoàn chỉnh

Bối cảnh: một yêu cầu giả lập muốn xuất tối đa 25 dòng CSV, mã công việc 7 và nhãn có khoảng trắng thừa. Sau khi lưu mã mục 4.3 thành `export_job.py`, đoạn sử dụng độc lập sau chỉ xử lý fixture trong bộ nhớ; không xuất tệp, gọi mạng hay kết nối dữ liệu thật:

```python
from export_job import PayloadError, describe_job, job_from_json


def show_request(text: str) -> str:
    try:
        job = job_from_json(text)
    except PayloadError as exc:
        return f"Từ chối: {exc}"
    return describe_job(job)


valid = (
    '{"job_id": 7, "format": "csv", '
    '"row_limit": 25, "label": "  Bao cao thang  "}'
)
invalid = '{"job_id": 7, "format": "csv", "row_limit": true}'

print(show_request(valid))
print(show_request(invalid))
```

Đầu ra kỳ vọng để tự đối chiếu, không phải kết quả đã chạy:

```text
7 | csv | tối đa 25 dòng | Bao cao thang
Từ chối: row_limit: phải là số nguyên, không nhận boolean
```

Ba quyết định thiết kế nối toàn bộ kịch bản:

1. **Một ranh giới nhận `object`:** `json.loads` chỉ giải mã; `parse_job` kiểm tra trước khi tạo `ExportJob`. Nhờ đó, nghiệp vụ không phải đoán `row_limit` có phải chuỗi hay boolean.
2. **Tách chuẩn hóa khỏi ép kiểu ngầm:** chỉ nhãn được `strip` theo hợp đồng; số và `format` không được tự chuyển đổi. Đầu ra vì thế phản ánh đúng 25 dòng, không lặng lẽ chấp nhận một yêu cầu khác schema.
3. **Lỗi có vị trí, nghiệp vụ nhận mô hình:** lớp giao tiếp bắt `PayloadError` và báo trường; `describe_job` chỉ định dạng đối tượng hợp lệ. Có thể đổi giao diện CLI hoặc web mà vẫn giữ parser và kiểm thử offline.

Nhánh ngoại lệ dùng `true` cho `row_limit`: dù `bool` có quan hệ kế thừa với `int`, adapter phải từ chối trước khi gọi `describe_job`. Ở biên hợp lệ, `row_limit` bằng 1 hoặc 1.000 được nhận; bằng 0 hoặc 1.001 bị từ chối, còn thiếu `label` cho đầu ra `Không nhãn`. Đây là những nhánh cần đối chiếu thêm bằng bộ kiểm thử ở mục 5.

## 5. Đối chiếu kiểu tĩnh với dữ liệu runtime bằng kiểm thử offline

### 5.1. Mã kiểm thử: `tests/test_export_job.py`

```python
import unittest

from export_job import PayloadError, describe_job, job_from_json, parse_job


class ExportJobTests(unittest.TestCase):
    def test_valid_job_and_normalized_label(self) -> None:
        job = job_from_json(
            '{"job_id": 7, "format": "csv", '
            '"row_limit": 25, "label": "  Bao cao thang  "}'
        )
        self.assertEqual(job.job_id, 7)
        self.assertEqual(job.row_limit, 25)
        self.assertEqual(job.label, "Bao cao thang")
        self.assertEqual(
            describe_job(job),
            "7 | csv | tối đa 25 dòng | Bao cao thang",
        )

    def test_missing_and_null_label_have_same_policy(self) -> None:
        missing = job_from_json(
            '{"job_id": 8, "format": "json", "row_limit": 1}'
        )
        explicit_null = job_from_json(
            '{"job_id": 8, "format": "json", '
            '"row_limit": 1, "label": null}'
        )
        self.assertIsNone(missing.label)
        self.assertEqual(missing, explicit_null)

    def test_row_limit_endpoints(self) -> None:
        for limit in (1, 1_000):
            with self.subTest(limit=limit):
                job = parse_job(
                    {"job_id": 1, "format": "csv", "row_limit": limit}
                )
                self.assertEqual(job.row_limit, limit)

    def test_invalid_payloads(self) -> None:
        cases: list[tuple[str, str, str]] = [
            ("array-root", "[]", "$"),
            ("missing-fields", "{}", "$"),
            (
                "job-id-boolean",
                '{"job_id": true, "format": "csv", "row_limit": 25}',
                "job_id",
            ),
            (
                "job-id-float",
                '{"job_id": 7.0, "format": "csv", "row_limit": 25}',
                "job_id",
            ),
            (
                "row-limit-string",
                '{"job_id": 7, "format": "csv", "row_limit": "25"}',
                "row_limit",
            ),
            (
                "row-limit-boolean",
                '{"job_id": 7, "format": "csv", "row_limit": true}',
                "row_limit",
            ),
            (
                "row-limit-zero",
                '{"job_id": 7, "format": "csv", "row_limit": 0}',
                "row_limit",
            ),
            (
                "row-limit-overflow",
                '{"job_id": 7, "format": "csv", "row_limit": 1001}',
                "row_limit",
            ),
            (
                "unknown-format",
                '{"job_id": 7, "format": "xml", "row_limit": 25}',
                "format",
            ),
            (
                "blank-label",
                '{"job_id": 7, "format": "csv", '
                '"row_limit": 25, "label": "   "}',
                "label",
            ),
            (
                "extra-field",
                '{"job_id": 7, "format": "csv", '
                '"row_limit": 25, "extra": 1}',
                "$",
            ),
        ]
        for name, text, field in cases:
            with self.subTest(name=name):
                with self.assertRaises(PayloadError) as caught:
                    job_from_json(text)
                self.assertEqual(caught.exception.field, field)

    def test_json_syntax_error_is_reported(self) -> None:
        with self.assertRaises(PayloadError) as caught:
            job_from_json("{")
        self.assertEqual(caught.exception.field, "$")

    def test_result_does_not_follow_input_mutation(self) -> None:
        source: dict[str, object] = {
            "job_id": 9,
            "format": "json",
            "row_limit": 10,
            "label": "Ban dau",
        }
        job = parse_job(source)
        source["row_limit"] = "khong con la so"
        self.assertEqual(job.row_limit, 10)

    def test_non_string_key_from_python_fixture_is_rejected(self) -> None:
        source: dict[object, object] = {
            "job_id": 10,
            "format": "csv",
            "row_limit": 10,
            3: "khong phai khoa chuoi",
        }
        with self.assertRaises(PayloadError) as caught:
            parse_job(source)
        self.assertEqual(caught.exception.field, "$")


if __name__ == "__main__":
    unittest.main()
```

Các trường hợp có tên trong `subTest` giúp xác định dữ liệu nào vi phạm hợp đồng; `assertRaises` kiểm tra loại lỗi thay vì chỉ kiểm tra “có thất bại”. Đây là những cơ chế có sẵn trong thư viện chuẩn. [Tài liệu unittest](https://docs.python.org/3.11/library/unittest.html).

### 5.2. Hai bước kiểm tra độc lập

Từ thư mục ví dụ, người học chạy kiểm tra kiểu bằng **công cụ đã chọn**:

```sh
python -m mypy --config-file pyproject.toml
```

Hoặc:

```sh
pyright --project pyproject.toml
```

Sau đó kiểm thử runtime:

```sh
python -m unittest discover -s tests -v
```

Kỳ vọng: mã hoàn chỉnh không có lỗi kiểu dưới cấu hình đã chọn và các phương thức kiểm thử đều đạt. Nếu phiên bản đang dùng cho kết quả khác, ghi lại phiên bản, cấu hình và chẩn đoán trước khi sửa. Không chép một dòng “success” giả định vào báo cáo thực nghiệm.

### 5.3. Ma trận đối chiếu

| Đầu vào hoặc thay đổi | Kiểm tra tĩnh biết được gì? | Kiểm tra runtime cần làm gì? |
|---|---|---|
| Gọi trực tiếp hàm nhận `int` bằng chuỗi literal | Thấy ngay kiểu đối số không phù hợp | Không nên cho mã sai đi tiếp đến phát hành |
| JSON chứa `"row_limit": "25"` | Không suy ra schema của mọi chuỗi JSON | `bounded_int` từ chối trường đó |
| JSON chứa `"row_limit": 1001` | Đều là `int` nếu chỉ xét kiểu | Từ chối vì vượt miền giá trị |
| JSON chứa `"row_limit": true` | Quan hệ `bool`/`int` không diễn đạt chính sách số lượng | Từ chối boolean tường minh |
| JSON hợp lệ, nhãn có khoảng trắng hai đầu | Biết nhãn có thể là chuỗi hoặc `None` | Chuẩn hóa theo quy tắc đã công bố |
| Sửa dữ liệu đầu vào sau khi phân tích | Không tự chứng minh mọi bất biến theo thời gian | Kiểm thử đối tượng kết quả không đổi theo dictionary nguồn |
| Đổi `describe_job` thành trả về `job.row_limit` | Kiểu trả về `int` mâu thuẫn với `str` | Kiểm thử đầu ra cũng phải phát hiện hành vi sai |

Kiểm tra tĩnh và kiểm thử có vùng giao nhau nhưng không thay thế nhau. Một phép toán có thể hoàn toàn hợp kiểu mà vẫn sai quy tắc sản phẩm, chẳng hạn lấy `row_limit - 1` thay cho `row_limit`.

## 6. Lỗi thường gặp và cách sửa

Năm cách làm dưới đây đều có thể tạo cảm giác an toàn giả: mã nhìn có kiểu nhưng dữ liệu vẫn chưa được kiểm chứng. Với mỗi lỗi, cần sửa tại nguồn giả định sai thay vì chỉ làm chẩn đoán biến mất.

### 6.1. Gán kết quả chưa xác thực vào biến có annotation

Đoạn dưới đây cố ý không an toàn:

```python
import json

def next_limit(limit: int) -> int:
    return limit + 1

value: int = json.loads('"25"')
next_limit(value)
```

Một API được mô tả trả về `Any` có thể đi qua phép gán có annotation mà không tạo ra kiểm tra runtime. Với các stub thường dùng của `json.loads`, đây là nguồn dễ phát sinh vấn đề. Cần xem kiểu thực tế bằng công cụ của dự án và đưa dữ liệu vào `object` rồi xác thực, thay vì coi phép gán là chứng cứ. Quy tắc gán của `Any` được mô tả trong [đặc tả typing](https://typing.python.org/en/latest/spec/special-types.html#any).

### 6.2. Dùng `TypedDict` như một schema validator

```python
from typing import TypedDict


class JobPayload(TypedDict):
    job_id: int
    row_limit: int


payload: JobPayload = {"job_id": 7, "row_limit": 25}
```

`TypedDict` hữu ích để mô tả dictionary có các trường đã biết cho kiểm tra tĩnh. Nó không thay việc kiểm tra dictionary nhận từ JSON. Không dùng `isinstance(raw, JobPayload)` như phép xác thực schema. [Đặc tả TypedDict](https://typing.python.org/en/latest/spec/typeddict.html).

Có thể xây dựng một hàm kiểm tra từng trường rồi trả về `TypedDict` đã chuẩn hóa. Trong bài này chọn dataclass cho lớp nghiệp vụ để tách rõ mô hình nội bộ khỏi dữ liệu trao đổi.

### 6.3. Dùng `cast` để khai báo điều mình hy vọng

```python
from typing import cast

raw: object = {"job_id": 7, "format": "csv", "row_limit": "25"}
job = cast(ExportJob, raw)  # Không tạo ExportJob, không kiểm tra dictionary.
```

Đoạn này giả định đã có `ExportJob` từ mô-đun ví dụ. Nó cố ý minh họa một cách sửa sai: runtime vẫn giữ nguyên dictionary, nên truy cập `job.row_limit` không trở thành an toàn.

Một `cast` cần có chứng cứ nằm ngoài khả năng suy luận của checker, phạm vi nhỏ và kiểm thử tương ứng. Nếu bằng chứng chỉ là “dữ liệu thường như vậy”, nên viết parser thay vì cast.

### 6.4. Dùng `assert` làm cửa kiểm tra đầu vào bắt buộc

```python
def fragile_limit(value: object) -> int:
    assert isinstance(value, int)
    return value
```

Ngoài việc vẫn chấp nhận boolean, đây là chỗ không phù hợp để kiểm tra dữ liệu bên ngoài bắt buộc phải bị từ chối. Khi chạy với tối ưu hóa `-O`, câu lệnh `assert` có thể bị loại bỏ. Hãy dùng `if` và `raise` ở ranh giới dữ liệu. [Đặc tả câu lệnh assert](https://docs.python.org/3.11/reference/simple_stmts.html#the-assert-statement).

### 6.5. Tắt lỗi quá rộng

Biểu hiện là thêm ignore hàng loạt hoặc bỏ qua cả gói để CI xanh; hệ quả là cả vi phạm hợp đồng mới cũng có thể bị che, khiến kết quả kiểm tra không còn phản ánh phạm vi cần bảo vệ.

Không dùng `# type: ignore` hoặc cấu hình bỏ qua toàn bộ gói để thay cho việc hiểu lỗi. Nếu thật sự cần một ngoại lệ tạm thời:

- Giới hạn ở dòng hoặc mô-đun nhỏ nhất.
- Ghi lý do kỹ thuật có thể kiểm chứng.
- Với mypy, chỉ định mã lỗi khi phù hợp; với Pyright, dùng quy tắc của chính công cụ đó.
- Thêm kiểm thử cho giả định mà công cụ chưa hiểu.
- Có điều kiện gỡ bỏ khi thư viện, stub hoặc mã được cập nhật.

Đừng dùng cú pháp mã lỗi của công cụ này cho công cụ kia rồi cho rằng hiệu lực tương đương. Bật cảnh báo comment bỏ qua không còn cần thiết giúp phát hiện ngoại lệ đã hết lý do tồn tại. [Comment của Pyright](https://github.com/microsoft/pyright/blob/main/docs/comments.md).

## 7. Áp dụng vào CLI, web, cơ sở dữ liệu và tác vụ nền

Cùng một mô hình `ExportJob` có thể phục vụ nhiều lối vào. Chia trách nhiệm theo hướng:

| Ranh giới | Công việc của adapter | Công việc của phần nghiệp vụ |
|---|---|---|
| CLI | Đọc đối số, phân tích chuỗi số, báo lỗi sử dụng | Nhận giá trị đã có kiểu và quy tắc hợp lệ |
| API | Giải mã body, kiểm tra schema, chuyển lỗi dữ liệu thành phản hồi phù hợp | Xử lý mô hình đã xác thực |
| Cơ sở dữ liệu | Đối chiếu dữ liệu cột, `NULL` và chuyển đổi driver | Không đoán rằng mọi hàng luôn có đủ giá trị |
| Tác vụ nền | Kiểm tra thông điệp sau khi giải mã, nhận diện phiên bản hợp đồng | Không thao tác trực tiếp trên dictionary tùy ý |
| Cấu hình ứng dụng | Phân tích và kiểm tra biến cấu hình trước khi khởi động | Dùng cấu hình có kiểu rõ ràng |

Bảng là đề xuất phân lớp cho ứng dụng, không phải cam kết rằng mọi framework hoặc driver có cùng hành vi tự động.

### 7.1. Chấp nhận chuỗi số ở CLI nhưng từ chối ở JSON có mâu thuẫn không?

Không, nếu đây là hai hợp đồng đầu vào khác nhau. Đối số CLI thường bắt đầu dưới dạng văn bản. Adapter CLI có thể công bố nhận chuỗi chữ số, chuyển đổi rồi gọi cùng quy tắc giới hạn. Adapter JSON trong ví dụ công bố yêu cầu một số nguyên JSON và không ép chuỗi.

Điểm quan trọng là không để một phép `int(value)` xuất hiện tùy tiện sâu trong nghiệp vụ. Cần quyết định các giá trị như `"25.0"`, chuỗi rỗng hoặc `25.8` phải bị từ chối hay được chuyển đổi trước khi viết mã.

### 7.2. Kiểu nullable phải phản ánh dữ liệu có thể có

Nếu truy vấn có thể không tìm thấy bản ghi, hãy để giao diện trả về `ExportJob | None` hoặc mô hình kết quả phù hợp, rồi xử lý nhánh không có dữ liệu ở nơi gọi. Không khai báo trả về `ExportJob` chỉ để tránh kiểm tra `None`.

Tương tự, một cột cho phép giá trị rỗng không tự nhiên trở thành `str` không rỗng chỉ vì một lớp model đã được chú thích như vậy. Cần phối hợp schema, dữ liệu đang có và mã chuyển đổi. Việc sửa annotation mà bỏ qua dữ liệu cũ có thể biến lỗi dễ thấy thành một giả định sai khó truy tìm.

### 7.3. Giữ đúng ranh giới khi đổi cách triển khai

Việc ứng dụng được phục vụ bằng WSGI, ASGI hay một worker nền không làm annotation tự trở thành bộ xác thực dữ liệu. Đặt parser và kiểm thử trong lớp có thể gọi độc lập với máy chủ. Như vậy có thể kiểm tra hợp đồng bằng fixture offline trước khi đóng gói và triển khai.

Khi thêm thư viện xác thực runtime, cần đọc chính sách ép kiểu, xử lý khóa dư và báo lỗi của đúng phiên bản thư viện. Không mặc nhiên cho rằng một trường được ghi là `int` trong mọi thư viện đều từ chối chuỗi số hoặc boolean giống parser của bài này.

## 8. Đưa kiểm tra kiểu vào quy trình chất lượng mã

### 8.1. Bắt đầu với phạm vi có thể chịu trách nhiệm

Với dự án mới, có thể áp dụng strict cho mã ứng dụng và kiểm thử ngay từ đầu. Với dự án cũ:

1. Chọn một lát cắt có hợp đồng tương đối rõ, chẳng hạn parser và lớp nghiệp vụ.
2. Thêm annotation cho giao diện vào/ra trước.
3. Tìm nguồn phát sinh `Any`, thông tin kiểu thiếu hoặc giao diện quá rộng.
4. Viết adapter để dữ liệu chưa biết không đi xuyên qua mọi lớp.
5. Tăng phạm vi kiểm tra khi mỗi vùng đã có người chịu trách nhiệm.
6. Không cho mã mới tùy ý bổ sung ignore để giữ nguyên số lỗi cũ.

Đối với mypy, thân hàm không có annotation có thể không được kiểm tra như người viết mong đợi; các lựa chọn như `check_untyped_defs` và `disallow_untyped_defs` phục vụ những mục đích khác nhau. [Các cờ cho hàm chưa có kiểu](https://mypy.readthedocs.io/en/stable/command_line.html#untyped-definitions-and-calls). Đừng chỉ chạy công cụ rồi mặc nhiên coi toàn bộ kho mã đã được phân tích sâu.

### 8.2. Xử lý thiếu thông tin kiểu từ thư viện

Trước khi sửa mã nghiệp vụ, phân biệt:

- Thư viện chưa được cài trong môi trường công cụ đang nhìn thấy.
- Đường dẫn import hoặc cấu trúc gói không đúng.
- Thư viện có thể import khi chạy nhưng thiếu thông tin kiểu.
- Stub có nhưng lệch phiên bản với thư viện thực.
- Mã ứng dụng đang vi phạm hợp đồng đúng của thư viện.

Stub `.pyi` mô tả giao diện cho công cụ, không sửa hành vi của thư viện đang chạy. Khi cần stub riêng, chỉ mô tả phần giao diện đã kiểm chứng và giữ kiểm thử tích hợp phù hợp. [Mypy về import và gói thiếu kiểu](https://mypy.readthedocs.io/en/stable/running_mypy.html).

Nếu công cụ trong IDE báo khác CLI, kiểm tra trình thông dịch, môi trường ảo, thư mục gốc, phiên bản công cụ và tệp cấu hình trước. Với Pyright, cách chọn interpreter và tìm import là các yếu tố cần kiểm tra riêng. [Cơ chế import của Pyright](https://github.com/microsoft/pyright/blob/main/docs/import-resolution.md).

### 8.3. Cổng kiểm tra trước khi đóng gói và phát hành

Một pipeline có thể sắp xếp các bước độc lập:

```text
Cài phụ thuộc từ bản khóa
        |
        +--> định dạng / lint
        +--> kiểm tra kiểu với cấu hình dự án
        +--> kiểm thử runtime và kiểm thử hợp đồng
        |
        v
Tạo gói -> kiểm tra gói -> phát hành theo quy trình dự án
```

Để kết quả có ý nghĩa:

- Chặn bước tiếp theo khi công cụ báo lỗi, không thêm lệnh nuốt mã thoát.
- Dùng cùng phạm vi tệp và cùng Python đích như cấu hình đã cam kết.
- Không chỉ kiểm tra các tệp đang mở trong trình soạn thảo.
- Lưu chẩn đoán thực, phiên bản và cấu hình khi cần điều tra khác biệt.
- Nâng phiên bản checker hoặc stub bằng thay đổi riêng, xem xét lỗi mới thay vì tắt đồng loạt.
- Giữ kiểm thử dữ liệu lỗi trong pipeline, không chỉ kiểm tra “happy path”.

Với Pyright CLI, mã thoát 0 cho biết không có lỗi được báo cáo; tùy chọn `--warnings` cho phép coi cảnh báo là điều kiện thất bại. [Mã thoát Pyright](https://github.com/microsoft/pyright/blob/main/docs/command-line.md#pyright-exit-codes). Chính sách chặn cảnh báo phải được nhóm chọn rõ, không suy từ màu hiển thị trong IDE.

### 8.4. Khi runtime khác với annotation

Một trình tự điều tra thực dụng:

1. Giữ một fixture nhỏ tái hiện sai khác, bỏ thông tin cá nhân và dữ liệu sản xuất không cần thiết.
2. Ghi giá trị đại diện và kiểu runtime tại ranh giới nhận dữ liệu.
3. Xem kiểu tĩnh ở cùng vị trí bằng `reveal_type`.
4. Lần ngược qua `Any`, cast, ignore, hàm thiếu annotation, stub và adapter.
5. Quyết định hợp đồng đúng, rồi sửa nơi tạo giả định sai.
6. Thêm một kiểm thử hồi quy với dữ liệu đã làm lộ lỗi.
7. Kiểm tra lại cả đường tĩnh lẫn đường runtime trong môi trường dự án.

Ví dụ: nếu API gửi `"row_limit": "25"`, không sửa `describe_job` để chấp nhận mọi đối tượng. Lỗi nằm ở hợp đồng trao đổi hoặc ở adapter; sửa ở đó giúp mọi nơi sử dụng `ExportJob` tiếp tục đơn giản.

## Bài thực hành

Dùng lại dự án fixture, không cần dịch vụ thật. Bốn bài độc lập và tăng dần từ nhận diện lỗi, xử lý biên, mở rộng hợp đồng đến thiết kế quy trình kiểm tra; bắt đầu mỗi bài từ bản gốc ở mục 4 và 5, không cộng dồn thay đổi giữa các bài.

**Bài 1: tìm các lỗ hổng độc lập**

Một người đề xuất chỉ dùng:

```python
def parse_count(value: object) -> int:
    assert isinstance(value, int)
    return value
```

Đầu vào để phân tích là `True`, `0`, `1`, `1_000`, `1_001` và `"25"`. Giải thích vì sao hàm không đáp ứng quy tắc `row_limit` của bài, kể cả khi công cụ không báo lỗi kiểu. Đầu ra cần nộp: bảng nhận/từ chối cho sáu giá trị theo hợp đồng, danh sách thiếu sót của hàm và cách thay thế không dùng ignore, vẫn giữ kiểm tra đầu vào khi tối ưu hóa Python.

**Bài 2: thiết kế adapter CLI**

Viết đề xuất ngắn cho cú pháp nhận giới hạn dòng từ CLI: những chuỗi nào được chấp nhận, những chuỗi nào bị từ chối, lỗi được báo ở đâu. Chỉ sau khi chốt chính sách mới viết phép chuyển đổi. Không thay chính sách JSON của ví dụ.

Trong bài này, chính sách đã chọn là chỉ nhận chuỗi chữ số ASCII `0`–`9`, không dấu, không khoảng trắng, sau đó kiểm tra khoảng 1 đến 1.000; chấp nhận số 0 ở đầu. Đầu vào fixture: `"25"`, `"00025"`, `"+25"`, `"25.0"`, `" 25 "`, `""`, `"0"`, `"1001"`, `"٢٥"`. Đầu ra cần nộp: hàm `parse_cli_limit(text: str) -> int`, bảng kết quả cho chín chuỗi và cách báo `PayloadError` tại `row_limit`. Không dùng `int` như bước xác thực duy nhất.

**Bài 3: mở rộng hợp đồng**

Thêm trường tùy chọn `preview`:

- Nếu thiếu, dùng `False`.
- Nếu có, chỉ nhận boolean thật.
- Không nhận số `0`, `1`, chuỗi `"false"` hoặc `null`.
- `describe_job` phải thể hiện rõ chế độ xem trước trong kết quả.
- Giữ nguyên các quy tắc cũ.

Dùng fixture gốc `{"job_id": 7, "format": "csv", "row_limit": 25}` rồi lần lượt thêm mỗi giá trị `preview` nêu trên. Viết thay đổi mô hình, adapter và kiểm thử. Có ít nhất một fixture cho trường thiếu, một cho `true`, một cho `false` và các trường hợp bị từ chối ở trên. Đầu ra cần nộp là bản thay đổi ba phần cùng ma trận bảy ca; chuỗi mô tả kết thúc bằng ` | xem trước: có` hoặc ` | xem trước: không`. Không đổi annotation thành `Any` để làm kiểm thử đi qua.

**Bài 4: đọc sai khác giữa công cụ và thiết kế cổng chất lượng**

Chọn một công cụ làm chuẩn. Nếu có điều kiện cài cả hai, phân tích cùng mã, cùng Python đích và cùng phạm vi. Khi có khác biệt, ghi lại phiên bản và tạo ví dụ tối thiểu; không chấm dựa trên công cụ nào “ít báo lỗi hơn”.

Đầu vào là cấu hình mục 2 cho Python 3.11 và bốn ca độc lập: gọi `doubled_limit("25")`; gán `value: int = json.loads('"25"')`; JSON có `row_limit` bằng `true`; JSON có `row_limit` bằng `1001`. Đầu ra cần nộp: cấu hình của checker đã chọn, bảng phân công kiểm tra tĩnh/runtime cho bốn ca, cùng quy trình điều tra khi IDE và CLI khác nhau. Phân biệt dự đoán với quan sát: nếu chưa chạy công cụ, ghi “chưa thực nghiệm”, không bịa phiên bản, chẩn đoán hay kết quả. Hai đoạn cố ý sai phải nằm ngoài bộ mã hoàn chỉnh đạt chuẩn.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1:** Có ba thiếu sót rõ ràng: `assert` có thể bị bỏ khi tối ưu hóa; `bool` vẫn lọt qua phép `isinstance`; chưa kiểm tra khoảng 1 đến 1.000. Có thể gọi `bounded_int(value, "row_limit", 1, 1_000)` để dùng lại quy tắc đã viết. Chỉ thêm annotation không khắc phục các thiếu sót này. Theo hợp đồng, chỉ `1` và `1_000` được nhận; `True`, `0`, `1_001` và `"25"` bị từ chối. `if` kết hợp `raise` trong `bounded_int` không phụ thuộc cơ chế loại bỏ `assert`.

**Bài 2:** Một phương án nhất quán là chỉ nhận chuỗi chữ số thập phân ASCII không có dấu, không nhận chuỗi rỗng hay số thập phân; sau khi chuyển đổi vẫn kiểm tra khoảng. Với đề bài này, triển khai adapter riêng như sau:

```python
from export_job import PayloadError, bounded_int


def parse_cli_limit(text: str) -> int:
    if not text or not text.isascii() or not text.isdecimal():
        raise PayloadError("row_limit", "CLI chỉ nhận chữ số ASCII không dấu")
    return bounded_int(int(text), "row_limit", 1, 1_000)
```

`"25"` và `"00025"` cùng trả về `25`; năm chuỗi `"+25"`, `"25.0"`, `" 25 "`, `""`, `"٢٥"` sai cú pháp đã chọn; `"0"` và `"1001"` đúng cú pháp nhưng vượt miền giá trị. Tất cả ca bị từ chối báo `PayloadError` với `field` là `row_limit`. Có thể chọn chính sách khác trong ứng dụng khác, nhưng cần nêu rõ và kiểm thử. Đừng tự chấp nhận thêm định dạng chỉ vì hàm chuyển đổi tình cờ hỗ trợ nó; JSON vẫn từ chối chuỗi số.

**Bài 3:** Thêm `preview: bool` vào dataclass và thêm `"preview"` vào tập khóa được phép, không thêm vào tập bắt buộc. Dùng mặc định chỉ khi khóa không có:

```python
def parse_preview(value: object) -> bool:
    if not isinstance(value, bool):
        raise PayloadError("preview", "phải là boolean")
    return value

# Bên trong parse_job, sau khi đã kiểm tra các khóa:
preview = parse_preview(data["preview"]) if "preview" in data else False
```

Đoạn trên là gợi ý cho bản mở rộng, không phải phần còn thiếu của mã hoàn chỉnh ở mục 4. Khi triển khai phải truyền `preview` vào constructor, cập nhật `describe_job` và kỳ vọng đầu ra của kiểm thử cũ. Không dùng `bool(value)` để xác thực: cách đó biến nhiều loại giá trị thành boolean theo tính đúng/sai, trái với yêu cầu.

Ma trận bảy ca: thiếu khóa và `false` tạo `preview=False`, đầu ra kết thúc bằng ` | xem trước: không`; `true` tạo `preview=True`, đầu ra kết thúc bằng ` | xem trước: có`. Bốn ca `0`, `1`, `"false"`, `null` đều phát sinh `PayloadError` ở `preview`. Kiểm thử cần đối chiếu cả giá trị mô hình lẫn toàn bộ chuỗi đầu ra, vì kiểu trả về `str` không đảm bảo nội dung hiển thị đúng.

**Bài 4:** Một báo cáo hữu ích phải có lệnh chạy, cấu hình, phiên bản, kiểu suy luận và lý do chọn hợp đồng khi có thực nghiệm; nếu chỉ phân tích, ghi rõ phần nào chưa kiểm chứng. Nếu không có khác biệt thì ghi nhận điều đó; không cần cố tạo lỗi bằng cách tắt một số quy tắc. Có thể chọn mypy với nguyên cấu hình mục 2: `strict`, `files`, `python_version` và cảnh báo ignore đều được lưu trong dự án.

| Ca | Phân công kiểm tra và lý do |
|---|---|
| `doubled_limit("25")` | Checker phải phát hiện đối số `str` không phù hợp `int`; không cần chạy để biết vi phạm hợp đồng khai báo. |
| Gán kết quả `json.loads` cho `int` | Không coi việc gán được chấp nhận là xác thực; nguồn `Any` có thể che kiểu thật. Đưa vào `object` và parser trước khi dùng. |
| JSON có boolean | Adapter phải loại `bool` tường minh; checker không tự diễn giải hợp đồng của chuỗi JSON. |
| JSON có `1001` | Adapter phải kiểm tra khoảng; chỉ annotation `int` không biểu diễn trần 1.000. |

Khi IDE và CLI khác nhau, đối chiếu lần lượt công cụ/phiên bản, interpreter và môi trường ảo, thư mục gốc, cấu hình thực được đọc, phạm vi tệp và stub. Sau đó thu nhỏ ví dụ, xem kiểu suy luận rồi sửa hợp đồng hoặc adapter đúng lớp. Quy trình này tránh dùng ignore chỉ để làm hai giao diện cùng xanh.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một hàm có thể vượt qua kiểm tra kiểu nhưng vẫn xuất sai số dòng?
2. Khác biệt quan trọng giữa `Any` và `object` tại ranh giới dữ liệu là gì?
3. `cast(ExportJob, raw)` có tạo đối tượng hoặc xác thực các trường không? Khi nào một `cast` hẹp có thể chấp nhận được?
4. Vì sao `TypedDict` hoặc `@dataclass(frozen=True)` chưa đủ để xác thực JSON nhận vào?
5. Điều gì khác nhau giữa `reveal_type(value)` và quan sát kiểu runtime của một giá trị?
6. Khi nào `label is None` và `not label` không thay thế được nhau? Liên hệ với chính sách nhãn trong ví dụ.

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Kiểm tra tĩnh kiểm tra tính nhất quán kiểu, không chứng minh toàn bộ nghiệp vụ. `row_limit - 1` vẫn là `int` nhưng sai số dòng; kiểm thử đầu ra và dữ liệu biên phải phát hiện lỗi đó.
2. `Any` cho phép nhiều phép toán và phép gán mà checker không chứng minh an toàn; `object` buộc thu hẹp trước khi thao tác đặc thù. `object` giúp lộ nhu cầu kiểm tra, nhưng bản thân annotation này không xác thực dữ liệu.
3. Không. `cast` chỉ chỉ dẫn công cụ và giữ nguyên giá trị runtime. `cast(dict[object, object], value)` trong ví dụ được giới hạn sau kiểm tra container, rồi từng khóa và giá trị vẫn được xác thực; không dùng cast để nhảy thẳng sang mô hình nghiệp vụ.
4. `TypedDict` mô tả hình dạng dictionary cho phân tích tĩnh; dataclass tạo mô hình và `frozen=True` hạn chế gán lại trường theo cơ chế thông thường. Chúng không tự kiểm tra mọi giá trị nhận từ JSON, nên parser vẫn phải kiểm tra kiểu, khóa và khoảng.
5. `reveal_type` báo kiểu mà checker suy luận từ annotation và luồng điều khiển, không đọc một yêu cầu thực tế. Kiểu runtime phản ánh giá trị đang có; sự lệch nhau là dấu hiệu cần truy về `Any`, cast, ignore hoặc ranh giới chưa xác thực.
6. `None` khác chuỗi rỗng: `not label` đúng cho cả hai, còn `label is None` chỉ nhận trường hợp vắng nhãn. Hợp đồng ví dụ gộp thiếu trường với `null` thành `None`, nhưng từ chối chuỗi rỗng sau `strip`, nên không được dùng tính đúng/sai để lặng lẽ gộp cả ba.

</details>

## Checklist trước khi xuất bản

- [ ] Chọn rõ mypy hoặc Pyright làm chuẩn và ghi nhận phiên bản công cụ/phụ thuộc phát triển đã khóa.
- [ ] Lưu cấu hình trong dự án, chỉ rõ Python 3.11 đích và phạm vi gồm cả mã ứng dụng lẫn kiểm thử.
- [ ] Giữ các đoạn cố ý sai ngoài bộ mã hoàn chỉnh dùng để nghiệm thu.
- [ ] Đưa kết quả giải mã chưa tin cậy vào `object`, không cast thẳng sang `ExportJob`.
- [ ] Từ chối gốc sai container, khóa không phải chuỗi, khóa dư và trường bắt buộc bị thiếu.
- [ ] Kiểm tra riêng boolean, chuỗi số, số thực và miền giá trị của `job_id` cùng `row_limit`.
- [ ] Có ca nhận đúng hai đầu mút 1 và 1.000, từ chối 0 và 1.001 cho `row_limit`.
- [ ] Kiểm thử `label` thiếu, `null`, chuỗi sau `strip` và chuỗi rỗng theo đúng chính sách.
- [ ] Báo `PayloadError` với đúng `field`; lỗi JSON không hợp lệ không lọt vào nghiệp vụ.
- [ ] Mỗi cast hoặc ignore còn lại có lý do kiểm chứng được, phạm vi hẹp và kiểm thử cho giả định liên quan.
- [ ] Đối chiếu cả kết quả kiểm tra kiểu và kiểm thử runtime bằng fixture offline; không ghi kỳ vọng thành kết quả thực chạy.
- [ ] CI chặn lỗi bằng mã thoát, không bỏ qua kiểm thử dữ liệu lỗi trước khi đóng gói/phát hành.

### Tiêu chí hoàn thành và bằng chứng

| Tiêu chí | Bằng chứng cần có |
|---|---|
| Hợp đồng rõ | Phân biệt trường thiếu, null, sai kiểu và vượt miền giá trị |
| Kiểm tra tĩnh có phạm vi | Cấu hình lưu trong dự án, công cụ đã chọn kiểm tra cả mã và kiểm thử |
| Dữ liệu chưa tin được cô lập | Không đưa dictionary thô vào lớp nghiệp vụ bằng cast |
| Kiểm thử có sức phát hiện lỗi | Có trường hợp chuỗi số, boolean, giá trị biên và dữ liệu thiếu |
| Sửa lỗi đúng lớp | Chuyển đổi ở adapter, không mở rộng mọi kiểu thành `Any` |
| Có khả năng lặp lại | Ghi phiên bản công cụ, dùng phụ thuộc đã khóa và báo kết quả chạy thực |

Điểm cốt lõi của bài là duy trì một đường đi có thể giải thích: **dữ liệu thực → kiểm tra và chuẩn hóa → mô hình có kiểu → nghiệp vụ có kiểm thử**. Mypy hoặc Pyright kiểm tra tính nhất quán của hợp đồng; adapter và kiểm thử chứng minh rằng dữ liệu của ứng dụng thực sự được đưa vào hợp đồng ấy.

## Tài liệu tham khảo

- [Python 3.11: typing](https://docs.python.org/3.11/library/typing.html): Tra giới hạn của annotation, `Any`, `Literal`, `TypedDict` và hành vi của `cast`.
- [Mypy: cấu hình dự án](https://mypy.readthedocs.io/en/stable/config_file.html): Tra `strict`, phạm vi tệp, Python đích và các tùy chọn cảnh báo khi chọn mypy làm chuẩn.
- [Pyright: cấu hình](https://github.com/microsoft/pyright/blob/main/docs/configuration.md): Tra `[tool.pyright]`, chế độ kiểm tra và thứ tự ưu tiên tệp cấu hình.
- [Đặc tả Python typing: chỉ thị cho checker](https://typing.python.org/en/latest/spec/directives.html): Tra ý nghĩa của `reveal_type` và các chỉ thị chỉ phục vụ kiểm tra tĩnh.
- [Python 3.11: json](https://docs.python.org/3.11/library/json.html): Tra giải mã JSON và ngoại lệ cú pháp, phân biệt giải mã với xác thực hợp đồng ứng dụng.
- [Python 3.11: unittest](https://docs.python.org/3.11/library/unittest.html): Tra `subTest`, `assertRaises` và cách xây dựng kiểm thử hồi quy cho dữ liệu runtime sai.
