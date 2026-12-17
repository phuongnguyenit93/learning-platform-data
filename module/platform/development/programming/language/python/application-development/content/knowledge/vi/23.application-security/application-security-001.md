# Xác thực đầu vào và kiểm soát dữ liệu tại ranh giới tin cậy

> **Trọng tâm bài học:** Chuyển dữ liệu ngoài ứng dụng thành đối tượng miền có kiểu, giới hạn và quy tắc chuẩn hóa rõ ràng trước khi thực thi nghiệp vụ. **Nguyên tắc cốt lõi:** Chỉ dùng tiếp chính giá trị đã kiểm tra, từ chối dữ liệu không đạt hợp đồng trước tác dụng phụ và không nhầm tính hợp lệ với quyền sử dụng.

## Mục tiêu học tập

- Xác định ranh giới cần kiểm tra ở API, CLI và worker.
- Thiết kế hợp đồng quy định kiểu, trường bắt buộc, giới hạn và quan hệ giữa các trường.
- Dựng đối tượng miền mới từ dữ liệu đã chuẩn hóa mà không sửa đầu vào.
- Phân biệt giới hạn byte, ngân sách cấu trúc và ngân sách thực thi.
- Kiểm chứng các ca hợp lệ, sai kiểu và giá trị biên bằng fixture cục bộ.

Một ứng dụng Python có thể nhận cùng một yêu cầu qua dòng lệnh, API web hoặc hàng đợi tác vụ. Dù dữ liệu đến từ đâu, chương trình không nên để một `dict` chưa kiểm tra đi thẳng vào logic nghiệp vụ. Mục tiêu là chuyển dữ liệu bên ngoài thành một đối tượng miền có kiểu, giới hạn và ý nghĩa rõ ràng; nếu không chuyển được thì dừng trước khi tạo tác dụng phụ.

Trong bài này, **xác thực đầu vào** có nghĩa là kiểm tra tính hợp lệ của dữ liệu, không phải xác minh danh tính người dùng. Bài tập chỉ dùng dữ liệu giả lập trong bộ nhớ để xây dựng bộ kiểm tra phòng vệ. Không cần máy chủ, cơ sở dữ liệu hay dịch vụ bên ngoài.

## 1. Ranh giới tin cậy nằm ở đâu?

Ranh giới tin cậy là nơi dữ liệu chuyển từ một ngữ cảnh có những bảo đảm nhất định sang ngữ cảnh đòi hỏi bảo đảm khác. Không nên đồng nhất “nằm trong hệ thống” với “đã hợp lệ”.

| Nguồn dữ liệu | Những điều chưa thể mặc nhiên tin | Điểm kiểm soát phù hợp |
|---|---|---|
| Thân yêu cầu HTTP | Kiểu dữ liệu, trường bắt buộc, dung lượng, quan hệ giữa các trường | Bộ tiếp nhận HTTP và bộ dựng đối tượng miền |
| Tham số CLI | Chuỗi có chuyển được thành giá trị nghiệp vụ hợp lệ hay không | Sau bước đọc tham số, trước khi chạy lệnh nghiệp vụ |
| Biến môi trường, tệp cấu hình | Giá trị tồn tại, nằm trong miền cho phép và nhất quán với nhau | Khi khởi động ứng dụng |
| Thông điệp tác vụ nền | Phiên bản hợp đồng, cấu trúc, kích thước và ý nghĩa nghiệp vụ | Khi worker tiếp nhận thông điệp |
| Kết quả từ dịch vụ hoặc dữ liệu lưu trữ cũ | Có còn đáp ứng hợp đồng mà mã hiện tại cần hay không | Adapter chuyển dữ liệu sang mô hình ứng dụng |

Ví dụ, một worker nhận được thông điệp do API của chính hệ thống tạo ra vẫn cần biết thông điệp thuộc hợp đồng nào. Nhà sản xuất và worker có thể được triển khai ở hai thời điểm khác nhau. Kiểm tra tại đây không phải lặp lại mọi phép kiểm tra một cách máy móc, mà là bảo vệ đúng hợp đồng của ranh giới mới.

```mermaid
flowchart TD
    A["Dữ liệu bên ngoài"] --> B["Đọc luồng có giới hạn byte"]
    B --> C["Giải mã và phân tích cú pháp"]
    C --> D["Kiểm tra schema và chuẩn hóa"]
    D --> E["Kiểm tra quy tắc giữa các trường"]
    E --> F["Dựng đối tượng miền mới"]
    F --> G["Kiểm tra quyền và trạng thái nghiệp vụ"]
    G --> H["Thực thi trong ngân sách cho phép"]
    B -->|Vượt giới hạn| X["Dừng trước tác dụng phụ"]
    C -->|Không hợp lệ| X
    D -->|Không đạt hợp đồng| X
    E -->|Sai quan hệ| X
    G -->|Không được phép| X
```

Không thực hiện ghi dữ liệu, gửi tác vụ hoặc gọi nghiệp vụ tốn kém trong quá trình kiểm tra từng trường. Một trường hợp lệ không làm cả yêu cầu trở nên hợp lệ.

## 2. Tách các lớp kiểm tra

### 2.1. Giải mã không đồng nghĩa với hợp lệ

Phân tích JSON thành công chỉ chứng minh dữ liệu tuân theo quy tắc cú pháp mà bộ phân tích chấp nhận. Kết quả có thể là danh sách thay vì đối tượng, hoặc có một trường số đang mang giá trị boolean.

Các câu hỏi cần trả lời theo thứ tự:

1. Có nhận quá nhiều byte không?
2. Dữ liệu có giải mã được theo bảng mã đã công bố không?
3. Cú pháp có được hỗ trợ và không mơ hồ không?
4. Đối tượng gốc và từng trường có đúng kiểu không?
5. Giá trị có nằm trong giới hạn đã công bố không?
6. Các trường có hợp lệ khi xét cùng nhau không?
7. Có thể tạo một biểu diễn miền ổn định mà không phải sửa đoán dữ liệu không?

Bộ kiểm tra không nên tự thay dữ liệu không hợp lệ bằng giá trị mặc định. Mặc định chỉ dành cho trường tùy chọn được hợp đồng cho phép vắng mặt. Trường bắt buộc vắng mặt, trường có giá trị `null`, chuỗi rỗng và danh sách rỗng là những trạng thái khác nhau.

### 2.2. Schema chặt tại đầu vào, mô hình có kiểu ở bên trong

Một schema nên quy định ít nhất:

- Kiểu đối tượng gốc và danh sách trường được nhận.
- Trường bắt buộc, trường tùy chọn và giá trị mặc định.
- Chính sách đối với trường không được khai báo.
- Kiểu dữ liệu chính xác, bao gồm việc có cho phép chuyển kiểu hay không.
- Giới hạn số, độ dài chuỗi, số phần tử và độ phức tạp cấu trúc.
- Quy tắc chuẩn hóa và quan hệ giữa các trường.

Trong ví dụ của bài, trường không được khai báo bị từ chối. Lựa chọn này giúp phát hiện sớm tên trường viết nhầm và tránh một thành phần hiểu trường mà thành phần khác bỏ qua. Một giao diện cần tương thích mở rộng có thể chọn chính sách khác, nhưng phải công bố và kiểm thử chính sách ấy.

### 2.3. Tính hợp lệ và quyền sử dụng là hai điều khác nhau

Mã dự án có đúng định dạng không là câu hỏi của bộ kiểm tra đầu vào. Người đang gọi có được tạo báo cáo cho dự án đó không là câu hỏi về quyền. Dự án có đang cho phép lập báo cáo không còn phụ thuộc trạng thái nghiệp vụ hiện tại.

Đối tượng miền đã qua kiểm tra không phải bằng chứng về quyền truy cập. Không lấy danh tính hoặc quyền hạn từ những trường mà người gọi tự cung cấp rồi coi chúng là ngữ cảnh đáng tin. Luồng nghiệp vụ vẫn phải kiểm tra quyền và trạng thái ở nơi thích hợp trước tác dụng phụ.

## 3. Chuẩn hóa cần làm rõ điều gì?

Chuẩn hóa là đưa những biểu diễn được hợp đồng coi là tương đương về cùng một dạng. Nó không phải thao tác “làm sạch mọi thứ” một cách chung chung.

| Loại dữ liệu | Chính sách trong ví dụ | Lý do |
|---|---|---|
| Mã dự án | Bỏ khoảng trắng hai đầu, chỉ nhận ASCII, chuyển chữ thường ASCII thành chữ hoa | Mã máy có một dạng lưu trữ thống nhất |
| Tiêu đề tiếng Việt | Chuẩn Unicode NFC, bỏ khoảng trắng hai đầu, giữ nguyên hoa/thường | Không làm thay đổi nội dung người dùng |
| Nhãn | NFC, bỏ khoảng trắng hai đầu, `casefold`, rồi NFC lần nữa | Miền nghiệp vụ coi nhãn không phân biệt hoa/thường |
| Ngày | Chỉ nhận chuỗi ngày chuẩn `YYYY-MM-DD` | Không suy đoán thứ tự ngày/tháng hoặc chấp nhận nhiều dạng ngầm định |
| Định dạng báo cáo | Chỉ nhận chính xác `csv` hoặc `json` | Đây là lựa chọn có tập giá trị đóng |
| Số dòng | Chỉ nhận số nguyên JSON thực sự | Không chuyển chuỗi, số thực hoặc boolean thành số nguyên |

NFC giúp các cách biểu diễn Unicode tương đương có dạng nhất quán; nó không xác định hai từ có cùng ý nghĩa và không giải quyết mọi trường hợp ký tự trông giống nhau. `casefold()` cũng chỉ phù hợp khi miền dữ liệu chủ đích không phân biệt hoa/thường. Không áp dụng đồng loạt lên mọi chuỗi.

Kiểm tra các điều kiện nghiệp vụ trên **giá trị đã chuẩn hóa** và dùng chính giá trị đó ở phía sau. Nếu kiểm tra một bản rồi lưu bản khác, bảo đảm của bộ kiểm tra không còn rõ ràng. Với nhãn, hai giá trị trùng nhau sau chuẩn hóa sẽ bị từ chối thay vì âm thầm gộp.

Độ dài chuỗi Python trong ví dụ được tính bằng số code point, không phải số byte UTF-8 hay số ký tự hiển thị mà người dùng cảm nhận. Vì vậy giới hạn thân yêu cầu và giới hạn trường là hai lớp riêng biệt. Nếu sản phẩm cần giới hạn theo ký tự hiển thị, hợp đồng và bộ kiểm tra phải dùng cách đếm phù hợp với yêu cầu đó.

## 4. Sản phẩm mẫu: yêu cầu tạo báo cáo

Giả sử ứng dụng Python cung cấp chức năng tạo báo cáo cho một dự án. Đây là các giới hạn minh họa của bài, không phải cấu hình mặc định cho mọi hệ thống:

| Thành phần | Hợp đồng |
|---|---|
| Thân JSON | Không quá 16 KiB, UTF-8, đối tượng gốc là object |
| Trường lạ | Từ chối |
| Khóa JSON trùng | Từ chối, không lựa chọn âm thầm giá trị đầu hoặc cuối |
| `project_code` | Bắt buộc; sau chuẩn hóa có dạng `PRJ-` và 3–8 ký tự ASCII in hoa hoặc chữ số |
| `title` | Bắt buộc; chuỗi sau chuẩn hóa dài 1–120 code point |
| `start_date`, `end_date` | Bắt buộc; ngày hợp lệ dạng `YYYY-MM-DD` |
| Khoảng báo cáo | Ngày kết thúc không trước ngày bắt đầu; tối đa 31 ngày, tính cả hai đầu |
| `max_rows` | Bắt buộc; số nguyên từ 1 đến 1.000; boolean không được coi là số nguyên |
| `format` | Bắt buộc; `csv` hoặc `json` |
| `tags` | Tùy chọn, mặc định không có nhãn; tối đa 5 chuỗi, mỗi chuỗi sau chuẩn hóa dài 1–24 code point; không trùng |
| Chuỗi nội dung | Sau chuẩn hóa không chứa ký tự điều khiển nhóm Unicode `Cc` hoặc surrogate nhóm `Cs` |
| Cấu trúc sau phân tích | Tối đa 64 nút giá trị, độ sâu tối đa 3, với gốc có độ sâu 0 |

Ví dụ yêu cầu hợp lệ:

```json
{
  "project_code": " prj-a17 ",
  "title": "  Báo cáo tháng 6  ",
  "start_date": "2028-06-01",
  "end_date": "2028-06-30",
  "max_rows": 200,
  "format": "csv",
  "tags": [" Nội Bộ ", "THÁNG"]
}
```

Biểu diễn miền cần thu được có mã dự án `PRJ-A17`, tiêu đề đã bỏ khoảng trắng hai đầu, hai giá trị ngày thực sự, một giá trị enum và bộ nhãn `("nội bộ", "tháng")`.

Case đầu-cuối gồm hợp đồng và đầu vào ở mục này, mô-đun hoàn chỉnh ở mục 5 và phép kiểm thử qua `decode_report_request()` ở mục 8. Đầu ra đầy đủ, dùng các tên kiểu trong mô-đun, là:

```python
ReportRequest(
    project_code="PRJ-A17",
    title="Báo cáo tháng 6",
    start_date=date(2028, 6, 1),
    end_date=date(2028, 6, 30),
    max_rows=200,
    output_format=OutputFormat.CSV,
    tags=("nội bộ", "tháng"),
)
```

Ba quyết định thiết kế cần đối chiếu khi đọc mã:

- Tách bộ giải mã byte khỏi bộ dựng miền để CLI có thể dùng chung quy tắc nghiệp vụ mà không giả định đầu vào luôn là JSON.
- Chuyển ngày và định dạng sang `date` và enum để phần nghiệp vụ không phải diễn giải lại chuỗi thô.
- Tạo `tuple` nhãn mới để thay đổi danh sách của người gọi không làm đổi yêu cầu đã kiểm tra.

Nhánh ngoại lệ: giữ nguyên đầu vào mẫu nhưng đặt `max_rows` thành `1001` thì nhận `InputError` tại `$.max_rows` với mã `out_of_range`; không trả đối tượng miền và không tạo báo cáo. Hai biên `1` và `1000` vẫn hợp lệ theo hợp đồng gốc.

## 5. Hiện thực bộ dựng đối tượng miền bằng thư viện chuẩn

Đoạn mã dưới đây có thể đặt trong mô-đun học tập `report_input.py`. Mã chỉ xử lý dữ liệu trong bộ nhớ và không tạo tác dụng phụ. Bộ kiểm tra dừng ở lỗi đầu tiên để có hành vi đơn giản, xác định được. Mỗi lỗi chỉ chứa đường dẫn trường và mã lỗi, không kèm giá trị đầu vào.

```python
from dataclasses import dataclass
from datetime import date
from enum import Enum
import json
import re
import unicodedata


MAX_BODY_BYTES = 16 * 1024
MAX_TREE_NODES = 64
MAX_TREE_DEPTH = 3

REQUIRED_FIELDS = frozenset({
    "project_code", "title", "start_date", "end_date",
    "max_rows", "format",
})
ALLOWED_FIELDS = REQUIRED_FIELDS | {"tags"}
PROJECT_CODE = re.compile(r"PRJ-[A-Z0-9]{3,8}")


class InputError(ValueError):
    def __init__(self, path: str, code: str):
        self.path = path
        self.code = code
        super().__init__(f"{path}: {code}")


class OutputFormat(Enum):
    CSV = "csv"
    JSON = "json"


@dataclass(frozen=True)
class ReportRequest:
    project_code: str
    title: str
    start_date: date
    end_date: date
    max_rows: int
    output_format: OutputFormat
    tags: tuple[str, ...]


def _string(value: object, path: str) -> str:
    if type(value) is not str:
        raise InputError(path, "string_required")
    return value


def _text(value: object, path: str, max_chars: int,
          *, fold_case: bool = False) -> str:
    text = unicodedata.normalize("NFC", _string(value, path)).strip()
    if fold_case:
        text = unicodedata.normalize("NFC", text.casefold())
    if not 1 <= len(text) <= max_chars:
        raise InputError(path, "text_length")
    if any(unicodedata.category(ch) in {"Cc", "Cs"} for ch in text):
        raise InputError(path, "invalid_text_character")
    return text


def _project_code(value: object) -> str:
    path = "$.project_code"
    text = _string(value, path).strip()
    # Xác nhận ASCII trước khi đổi hoa/thường, tránh mở rộng hợp đồng.
    if not text.isascii():
        raise InputError(path, "project_code_format")
    code = text.upper()
    if PROJECT_CODE.fullmatch(code) is None:
        raise InputError(path, "project_code_format")
    return code


def _calendar_date(value: object, path: str) -> date:
    text = _string(value, path)
    if len(text) != 10:
        raise InputError(path, "date_format")
    try:
        parsed = date.fromisoformat(text)
    except ValueError:
        raise InputError(path, "invalid_date") from None
    if parsed.isoformat() != text:
        raise InputError(path, "date_format")
    return parsed


def build_report_request(data: object) -> ReportRequest:
    if type(data) is not dict:
        raise InputError("$", "object_required")
    if any(type(key) is not str for key in data):
        raise InputError("$", "string_keys_required")

    # Không đưa tên khóa lạ tùy ý vào thông báo trả về.
    if set(data) - ALLOWED_FIELDS:
        raise InputError("$", "unknown_field")
    missing = sorted(REQUIRED_FIELDS - data.keys())
    if missing:
        raise InputError(f"$.{missing[0]}", "required")

    project_code = _project_code(data["project_code"])
    title = _text(data["title"], "$.title", 120)
    start_date = _calendar_date(data["start_date"], "$.start_date")
    end_date = _calendar_date(data["end_date"], "$.end_date")
    if end_date < start_date:
        raise InputError("$.end_date", "date_order")
    if (end_date - start_date).days + 1 > 31:
        raise InputError("$.end_date", "date_span")

    max_rows = data["max_rows"]
    # bool là lớp con của int trong Python: isinstance(True, int) là True.
    if type(max_rows) is not int:
        raise InputError("$.max_rows", "integer_required")
    if not 1 <= max_rows <= 1000:
        raise InputError("$.max_rows", "out_of_range")

    format_text = _string(data["format"], "$.format")
    try:
        output_format = OutputFormat(format_text)
    except ValueError:
        raise InputError("$.format", "unsupported_format") from None

    raw_tags = data.get("tags", [])
    if type(raw_tags) is not list:
        raise InputError("$.tags", "array_required")
    if len(raw_tags) > 5:
        raise InputError("$.tags", "too_many_items")
    tags = []
    seen = set()
    for index, raw_tag in enumerate(raw_tags):
        path = f"$.tags[{index}]"
        tag = _text(raw_tag, path, 24, fold_case=True)
        if tag in seen:
            raise InputError(path, "duplicate_tag")
        tags.append(tag)
        seen.add(tag)

    return ReportRequest(
        project_code=project_code,
        title=title,
        start_date=start_date,
        end_date=end_date,
        max_rows=max_rows,
        output_format=output_format,
        tags=tuple(tags),
    )


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError("$", "duplicate_key")
        result[key] = value
    return result


def _reject_constant(_value: str) -> object:
    # Không nhận các hằng số số học ngoài chuẩn JSON.
    raise InputError("$", "invalid_json_constant")


def _check_tree_budget(root: object) -> None:
    pending = [(root, 0)]
    visited = 0
    while pending:
        value, depth = pending.pop()
        visited += 1
        if visited > MAX_TREE_NODES:
            raise InputError("$", "too_many_nodes")
        if depth > MAX_TREE_DEPTH:
            raise InputError("$", "structure_too_deep")
        if type(value) is dict:
            pending.extend((item, depth + 1) for item in value.values())
        elif type(value) is list:
            pending.extend((item, depth + 1) for item in value)


def decode_report_request(raw: bytes) -> ReportRequest:
    if type(raw) is not bytes:
        raise InputError("$", "bytes_required")
    if len(raw) > MAX_BODY_BYTES:
        raise InputError("$", "body_too_large")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        raise InputError("$", "invalid_utf8") from None

    try:
        data = json.loads(
            text,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
    except InputError:
        raise
    except RecursionError:
        raise InputError("$", "structure_too_deep") from None
    except ValueError:
        raise InputError("$", "invalid_json") from None

    _check_tree_budget(data)
    return build_report_request(data)
```

### Những bảo đảm của ví dụ

- Hàm dựng không sửa `dict` đầu vào, cũng không giữ tham chiếu tới danh sách nhãn của người gọi.
- Đối tượng kết quả dùng `date`, `OutputFormat` và `tuple`, không tiếp tục mang các giá trị chuỗi thô cho những trường đã có kiểu miền.
- `frozen=True` giúp ngăn việc gán lại trường theo cách thông thường; đây không phải cơ chế phân quyền hoặc hàng rào chống mã Python cố tình bỏ qua quy ước. Các đường tiếp nhận dữ liệu bên ngoài phải đi qua bộ dựng, không tự khởi tạo `ReportRequest` rồi gọi đó là đã kiểm tra.
- Kiểm tra ngày bao gồm cả tính tồn tại của ngày và quan hệ giữa hai ngày. Đúng định dạng chưa đủ để đúng nghiệp vụ.
- `max_rows` không chấp nhận `True`, `"200"` hoặc `200.0`, dù một số phép chuyển kiểu Python có thể tạo ra số nguyên từ chúng.
- Khóa trùng bị phát hiện ngay trong quá trình dựng object JSON. Nếu đợi đến lúc đã có `dict` thông thường thì thông tin về khóa bị lặp có thể đã mất.
- Lỗi do đầu vào không hợp lệ được chuyển thành `InputError`. Không dùng `except Exception` để che lỗi lập trình hoặc lỗi hạ tầng thành lỗi của người gọi.

### Giới hạn của lớp giải mã

`_check_tree_budget()` chạy **sau** khi phân tích JSON, vì vậy nó giới hạn cấu trúc được cho đi tiếp, không bảo đảm rằng bộ phân tích chưa dùng tài nguyên để tạo cấu trúc ấy. Việc bắt `RecursionError` cũng không thay thế giới hạn độ sâu trong bộ phân tích.

Với giao diện cần xử lý dữ liệu lớn hoặc có yêu cầu ngân sách phân tích chặt hơn, dùng cơ chế đọc có giới hạn và bộ phân tích có khả năng giới hạn phù hợp. Trong mọi trường hợp, giới hạn 16 KiB của ví dụ phải được áp dụng cả khi đọc luồng, trước khi gom toàn bộ thân yêu cầu vào `bytes`. Chỉ kiểm tra `len(raw)` sau khi đọc không thể thu hồi bộ nhớ đã cấp phát cho yêu cầu quá lớn.

## 6. Đưa bộ kiểm tra vào ứng dụng mà không đánh mất giới hạn

### 6.1. Bộ tiếp nhận HTTP trên WSGI hoặc ASGI

Bộ tiếp nhận chịu trách nhiệm đọc thân yêu cầu theo ngân sách đã cấu hình, xác nhận loại nội dung được hỗ trợ và gọi bộ giải mã. Không dựa riêng vào khai báo độ dài của người gửi. Cấu hình proxy, máy chủ và ứng dụng cần tương thích để yêu cầu không bị đọc hết ở lớp trước rồi mới bị chặn ở lớp sau.

Một trình tự tích hợp phù hợp:

1. Áp dụng giới hạn số byte, thời gian đọc và số yêu cầu đồng thời tại các lớp có trách nhiệm tương ứng.
2. Đọc dữ liệu có giới hạn; nếu vượt mức thì dừng tiếp nhận theo khả năng của ngăn xếp phục vụ.
3. Giải mã thành `ReportRequest` hoặc nhận `InputError`.
4. Đưa đối tượng đã kiểm tra và ngữ cảnh người gọi vào dịch vụ nghiệp vụ.
5. Chỉ sau các kiểm tra quyền, trạng thái và ngân sách thực thi mới tạo báo cáo hoặc đưa công việc vào hàng đợi.

Nếu thư viện web đã phân tích JSON thành `dict` trước khi chuyển cho mã ứng dụng, gọi `build_report_request()` vẫn kiểm tra được hợp đồng miền, nhưng **không** tự khôi phục khả năng phát hiện khóa trùng hoặc giới hạn trong giai đoạn phân tích. Cần kiểm tra khả năng của lớp giải mã thực tế thay vì tưởng rằng mọi bảo đảm của `decode_report_request()` vẫn còn nguyên.

### 6.2. Công cụ dòng lệnh và worker

CLI có thể dùng bộ đọc tham số để tạo giá trị Python phù hợp rồi gọi cùng bộ dựng miền. Nếu CLI đọc tệp JSON, cần giới hạn lượng dữ liệu đọc từ tệp trước khi gọi bộ giải mã. Không có lý do để quy tắc “tối đa 31 ngày” khác nhau giữa API và CLI nếu cả hai cùng thực hiện một nghiệp vụ.

Worker cần giới hạn kích thước thông điệp ở bộ nhận và xác định hợp đồng trước khi dựng yêu cầu miền. Lỗi schema cố định không tự trở thành hợp lệ chỉ vì được thử lại nhiều lần; áp dụng chính sách xử lý thông điệp lỗi đã được hệ thống quy định. Bài này không tự thêm cơ chế gửi lại hoặc chuyển tiếp dữ liệu.

### 6.3. Giới hạn trường không thay thế ngân sách thực thi

`max_rows <= 1000` chỉ là điều kiện của yêu cầu. Lớp thực thi phải dùng giá trị đã kiểm tra ấy để giới hạn kết quả theo đúng ý nghĩa hợp đồng. Nó không tự chứng minh rằng thao tác phía sau sẽ nhanh hoặc rẻ.

Cần xác định riêng ngân sách cho thời gian chạy, số công việc đồng thời và lượng dữ liệu kết quả. Không để một trường tùy chọn hoặc một đường gọi nội bộ vô tình bỏ qua những ngân sách đó. Những giới hạn này thuộc thiết kế vận hành, không được bộ kiểm tra chuỗi tự động giải quyết.

## 7. Trả lỗi đủ dùng, không phản chiếu dữ liệu thô

Thông báo lỗi nên giúp người gọi sửa yêu cầu mà không lộ nội dung khác trong yêu cầu, cấu trúc nội bộ hoặc dấu vết thực thi.

```json
{
  "error": "invalid_input",
  "field": "$.max_rows",
  "code": "out_of_range"
}
```

Đường dẫn trong ví dụ do ứng dụng tạo từ tên trường đã biết; tên trường lạ chỉ tạo lỗi tại gốc `$`. Không đưa nguyên giá trị lỗi, toàn bộ thân yêu cầu hay chuỗi ngoại lệ của bộ phân tích vào phản hồi.

Một ứng dụng HTTP có thể phân biệt thân yêu cầu vượt giới hạn, cú pháp không hợp lệ và dữ liệu không đạt hợp đồng bằng các loại phản hồi đã công bố. CLI có thể ánh xạ thành thông báo ngắn và mã thoát dành cho lỗi sử dụng. Không để khác biệt kênh giao tiếp làm thay đổi quy tắc miền.

Trong nhật ký, ưu tiên mã lỗi, tên tuyến hoặc thao tác và mã tương quan do hệ thống quản lý. Không ghi toàn bộ dữ liệu đầu vào chỉ để biết bộ kiểm tra đã từ chối trường nào. Nếu giao diện thu thập nhiều lỗi một lần thay vì dừng ở lỗi đầu, cũng cần giới hạn số lỗi và kích thước phản hồi.

## 8. Kiểm thử bằng fixture cục bộ, không cần hệ thống thật

Kiểm thử nên kiểm tra ba nhóm kết quả:

- **Chấp nhận đúng:** đầu vào hợp lệ tạo được đúng đối tượng miền đã chuẩn hóa.
- **Từ chối đúng:** sai kiểu, thiếu trường hoặc vượt giới hạn bị từ chối với mã lỗi ổn định.
- **Không làm đổi dữ liệu:** chuẩn hóa không sửa cấu trúc của người gọi, và kết quả không bị thay đổi theo danh sách đầu vào.

Dưới đây là các fixture tổng hợp, trơ, chỉ dùng trong tiến trình kiểm thử. Mã không mở kết nối, không gửi yêu cầu và không cần tạo báo cáo thật.

```python
import json
import unittest
from datetime import date

from report_input import (
    InputError,
    MAX_BODY_BYTES,
    OutputFormat,
    build_report_request,
    decode_report_request,
)


def valid_data():
    return {
        "project_code": " prj-a17 ",
        "title": "  Báo cáo tháng 6  ",
        "start_date": "2028-06-01",
        "end_date": "2028-06-30",
        "max_rows": 200,
        "format": "csv",
        "tags": [" Nội Bộ ", "THÁNG"],
    }


class ReportInputTests(unittest.TestCase):
    def assert_rejected(self, data, path, code):
        with self.assertRaises(InputError) as caught:
            build_report_request(data)
        self.assertEqual(caught.exception.path, path)
        self.assertEqual(caught.exception.code, code)

    def test_valid_json_becomes_normalized_domain_object(self):
        raw = json.dumps(valid_data(), ensure_ascii=False).encode("utf-8")
        request = decode_report_request(raw)
        self.assertEqual(request.project_code, "PRJ-A17")
        self.assertEqual(request.title, "Báo cáo tháng 6")
        self.assertEqual(request.start_date, date(2028, 6, 1))
        self.assertEqual(request.output_format, OutputFormat.CSV)
        self.assertEqual(request.tags, ("nội bộ", "tháng"))

    def test_required_unknown_and_root_type(self):
        data = valid_data()
        del data["title"]
        self.assert_rejected(data, "$.title", "required")
        data = valid_data()
        data["preview"] = True
        self.assert_rejected(data, "$", "unknown_field")
        self.assert_rejected([], "$", "object_required")

    def test_integer_type_and_range(self):
        cases = [
            (True, "integer_required"),
            ("200", "integer_required"),
            (200.0, "integer_required"),
            (0, "out_of_range"),
            (1001, "out_of_range"),
        ]
        for value, expected_code in cases:
            with self.subTest(value=value):
                data = valid_data()
                data["max_rows"] = value
                self.assert_rejected(data, "$.max_rows", expected_code)
        for boundary in (1, 1000):
            with self.subTest(boundary=boundary):
                data = valid_data()
                data["max_rows"] = boundary
                self.assertEqual(build_report_request(data).max_rows, boundary)

    def test_date_existence_order_and_inclusive_span(self):
        data = valid_data()
        data["start_date"] = "2028-02-30"
        self.assert_rejected(data, "$.start_date", "invalid_date")
        data = valid_data()
        data["end_date"] = "2028-05-31"
        self.assert_rejected(data, "$.end_date", "date_order")
        data = valid_data()
        data["end_date"] = "2028-07-01"  # 31 ngày, tính cả hai đầu.
        build_report_request(data)
        data["end_date"] = "2028-07-02"  # 32 ngày.
        self.assert_rejected(data, "$.end_date", "date_span")

    def test_optional_tags_null_and_normalized_duplicate(self):
        data = valid_data()
        del data["tags"]
        self.assertEqual(build_report_request(data).tags, ())
        data["tags"] = None
        self.assert_rejected(data, "$.tags", "array_required")
        data["tags"] = ["Tháng", " tháng "]
        self.assert_rejected(data, "$.tags[1]", "duplicate_tag")

    def test_text_length_and_enum(self):
        data = valid_data()
        data["title"] = " "
        self.assert_rejected(data, "$.title", "text_length")
        data["title"] = "a" * 121
        self.assert_rejected(data, "$.title", "text_length")
        data = valid_data()
        data["format"] = "xml"
        self.assert_rejected(data, "$.format", "unsupported_format")

    def test_input_list_is_not_shared_with_result(self):
        data = valid_data()
        request = build_report_request(data)
        self.assertEqual(data["tags"], [" Nội Bộ ", "THÁNG"])
        data["tags"].append("mới")
        self.assertEqual(request.tags, ("nội bộ", "tháng"))

    def test_decoder_rejects_oversize_and_duplicate_keys(self):
        fixtures = [
            (b" " * (MAX_BODY_BYTES + 1), "body_too_large"),
            (b'{"title":"one","title":"two"}', "duplicate_key"),
        ]
        for raw, expected_code in fixtures:
            with self.subTest(code=expected_code):
                with self.assertRaises(InputError) as caught:
                    decode_report_request(raw)
                self.assertEqual(caught.exception.code, expected_code)


if __name__ == "__main__":
    unittest.main()
```

Đây là bộ kiểm thử minh họa, không phải bằng chứng rằng mọi nhánh đều đã được phủ. Những ca bổ sung hữu ích gồm đúng 120 code point và 121 code point cho tiêu đề; đúng 5 và 6 nhãn; phần tử nhãn sai kiểu; chuỗi ngày không ở dạng chuẩn; chuỗi Unicode tương đương sau NFC; thân dữ liệu đúng giới hạn byte; lỗi UTF-8; và cấu trúc vượt ngân sách nút hoặc độ sâu. Vẫn chỉ cần dữ liệu giả lập cục bộ nhỏ và kết quả mong đợi rõ ràng.

Khi thay đổi hợp đồng, sửa cả bộ kiểm tra và các ca ở hai phía của ranh giới. Đừng chỉ thêm ca “được chấp nhận”: một lần nới kiểu ngầm định cũng có thể làm những dữ liệu trước đây bị từ chối đi tiếp mà không ai nhận ra.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao làm mất bảo đảm | Cách điều chỉnh |
|---|---|---|
| Chỉ kiểm tra ở giao diện người dùng | CLI, API hoặc worker khác có thể không đi qua giao diện đó | Đặt kiểm tra bắt buộc tại điểm tiếp nhận của ứng dụng |
| Dùng `int(value)` cho mọi đầu vào | Chấp nhận thêm những kiểu ngoài hợp đồng | Kiểm tra kiểu trước, chỉ chuyển đổi ở adapter được thiết kế rõ |
| Chỉ kiểm tra độ dài chuỗi ngày | Không chứng minh ngày tồn tại hoặc khoảng ngày hợp lệ | Phân tích thành `date`, kiểm tra dạng chuẩn và quan hệ giữa các trường |
| Kiểm tra trước, chuẩn hóa sau nhưng không kiểm tra lại | Giá trị được dùng không còn là giá trị đã xét | Tạo giá trị chuẩn, kiểm tra bất biến rồi dựng đối tượng miền |
| Tự bỏ trường lạ mà không công bố | Lỗi tên trường có thể trôi qua im lặng | Chọn chính sách rõ ràng và kiểm thử nó |
| Gán toàn bộ `dict` vào mô hình hoặc thực thể | Không kiểm soát được tập trường được phép cập nhật | Chỉ dựng đối tượng từ các trường đã khai báo |
| Đọc hết dữ liệu rồi mới kiểm tra dung lượng | Tài nguyên đọc và bộ nhớ đã được dùng | Áp dụng giới hạn ngay trong quá trình tiếp nhận |
| Sửa `dict` của người gọi khi chuẩn hóa | Các phần khác có thể nhìn thấy dữ liệu bị đổi bất ngờ | Dựng giá trị mới và không giữ cấu trúc thay đổi được của đầu vào |
| Dùng một giới hạn cho mọi tầng | Byte, số phần tử, thời gian và đồng thời là các đại lượng khác nhau | Định nghĩa ngân sách riêng, rõ nơi chịu trách nhiệm |
| Cho rằng dữ liệu hợp lệ thì mọi cách dùng đều an toàn | Mỗi nơi sử dụng dữ liệu có hợp đồng riêng | Giữ kiểm tra quyền, trạng thái và xử lý dữ liệu phù hợp tại nơi dùng |

## Bài thực hành

Mỗi bài độc lập, bắt đầu từ hợp đồng gốc và mô-đun ở mục 5, trừ các thay đổi được nêu ngay trong đề. Chỉ dùng fixture tổng hợp trong bộ nhớ; không gọi hệ thống bên ngoài.

### Bài 1. Dựng và giữ ổn định đối tượng miền

Dùng đầu vào mẫu ở mục 4, đổi `title` thành `"  Tổng hợp  "`, giữ nguyên các trường khác. Viết kiểm thử xác nhận tiêu đề kết quả là `"Tổng hợp"`, mã dự án là `"PRJ-A17"` và nhãn là `("nội bộ", "tháng")`. Sau khi dựng, thêm `"mới"` vào danh sách `tags` đầu vào; đầu ra phải giữ nguyên, còn các chuỗi gốc trong đầu vào không bị chuẩn hóa tại chỗ.

### Bài 2. Kiểu và biên của số dòng

Tạo fixture mới từ đầu vào mẫu cho từng giá trị `max_rows`: `1`, `1000`, `0`, `1001`, `True`, `"200"`. Viết bảng kết quả và kiểm thử cả đường dẫn lẫn mã lỗi cho các ca bị từ chối. Không thay đổi bộ dựng và không tự chuyển kiểu để làm ca kiểm thử đi qua.

### Bài 3. Kiểm tra quan hệ ngày

Dùng đầu vào mẫu, đặt `start_date` là `"2028-06-01"` và lần lượt đặt `end_date` là `"2028-06-01"`, `"2028-07-01"`, `"2028-07-02"`, `"2028-05-31"`. Thêm một ca mới có `start_date` là `"2028-02-30"`. Viết kiểm thử xác nhận các khoảng hợp lệ được dựng thành `date`, các ca còn lại trả đúng đường dẫn và mã lỗi. Nêu số ngày tính cả hai đầu ở hai biên 31 và 32 ngày.

### Bài 4. Thay đổi hợp đồng có kiểm soát

Dựa trên ví dụ báo cáo, điều chỉnh yêu cầu sau mà không thêm kết nối bên ngoài hoặc tác dụng phụ:

1. `tags` vẫn tùy chọn và không được nhận `null`, nhưng chỉ cho phép tối đa 3 nhãn.
2. `max_rows` phải có kiểu số nguyên đúng như trước. Với `format` là `json`, giới hạn trên là 500; với `csv`, giới hạn trên vẫn là 1.000.
3. Giữ nguyên các quy tắc mã dự án, tiêu đề và khoảng ngày.
4. Không sửa dữ liệu đầu vào và không thêm trường ngoài hợp đồng.
5. Bổ sung kiểm thử cho từng giá trị biên và từng trường hợp bị từ chối dưới đây.

| Fixture | Kết quả mong đợi |
|---|---|
| Không có trường `tags` | Chấp nhận, nhận bộ nhãn rỗng |
| Có 3 nhãn khác nhau sau chuẩn hóa | Chấp nhận |
| Có 4 nhãn khác nhau | Từ chối vì số phần tử |
| Có `tags: null` | Từ chối vì sai kiểu |
| `format: json`, `max_rows: 500` | Chấp nhận |
| `format: json`, `max_rows: 501` | Từ chối vì vượt giới hạn của định dạng |
| `format: csv`, `max_rows: 1000` | Chấp nhận |
| `format: csv`, `max_rows: 1001` | Từ chối |
| `max_rows` là boolean hoặc chuỗi số | Từ chối vì sai kiểu, không chuyển kiểu |

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `request.title == "Tổng hợp"`, `request.project_code == "PRJ-A17"` và `request.tags == ("nội bộ", "tháng")`. Kiểm tra đầu vào vẫn có `title == "  Tổng hợp  "` và hai nhãn gốc; sau thao tác thêm nhãn, `request.tags` vẫn giữ hai phần tử. Bộ dựng tạo chuỗi và `tuple` mới nên không chia sẻ danh sách thay đổi được.

**Bài 2.** `1` và `1000` được chấp nhận. `0` và `1001` bị từ chối tại `$.max_rows`, mã `out_of_range`; `True` và `"200"` bị từ chối tại cùng đường dẫn, mã `integer_required`. Kiểm tra kiểu chính xác diễn ra trước kiểm tra miền số nên boolean không được coi là một số dòng hợp lệ.

**Bài 3.** Kết thúc ngày `2028-06-01` cho khoảng 1 ngày, kết thúc ngày `2028-07-01` cho khoảng 31 ngày: cả hai hợp lệ. Ngày `2028-07-02` tạo khoảng 32 ngày nên lỗi `$.end_date: date_span`; ngày `2028-05-31` cho lỗi `$.end_date: date_order`. Ca bắt đầu `2028-02-30` cho lỗi `$.start_date: invalid_date`, vì phải có ngày tồn tại trước khi tính quan hệ ngày.

**Bài 4.** Sửa giới hạn số nhãn từ `5` thành `3`, giữ lỗi `too_many_items` và `array_required`. Giữ kiểm tra kiểu số nguyên và biên chung `1..1000`; sau khi dựng được `output_format`, thêm quy tắc:

```python
if output_format is OutputFormat.JSON and max_rows > 500:
    raise InputError("$.max_rows", "out_of_range")
```

Xác nhận `format` thuộc enum trước khi áp dụng giới hạn riêng của định dạng. Có thể kiểm tra kiểu và giới hạn chung của `max_rows` trước, sau đó thêm điều kiện miền sau khi đã có `output_format`. Dù chọn thứ tự nào, phải xác định rõ mã lỗi và không dựng đối tượng miền khi điều kiện liên trường chưa đạt.

Giảm giới hạn nhãn tại đúng nơi kiểm tra số phần tử, không cắt danh sách xuống ba phần tử. Cắt danh sách sẽ biến một yêu cầu sai thành một yêu cầu khác mà người gọi không chủ đích gửi.

Bài làm đạt khi mọi trường hợp hợp lệ tạo ra biểu diễn miền nhất quán, các trường hợp không hợp lệ dừng trước tác dụng phụ, và các ca kiểm thử xác nhận cả kiểu, biên số lượng lẫn việc không sửa đầu vào.

Đối chiếu đủ bảng fixture của Bài 4: thiếu `tags` cho `()`; 3 nhãn khác nhau được nhận; 4 nhãn cho `$.tags: too_many_items`; `null` cho `$.tags: array_required`. JSON nhận `500`, từ chối `501`; CSV nhận `1000`, từ chối `1001`, đều dùng `$.max_rows: out_of_range` khi vượt biên. Boolean và chuỗi số vẫn cho `integer_required`, vì thay giới hạn không thay hợp đồng kiểu.

</details>

## Câu hỏi tự kiểm tra

1. JSON phân tích thành công đã đủ để gọi dịch vụ nghiệp vụ chưa? Vì sao?
2. Vì sao đối tượng miền hợp lệ không chứng minh người gọi có quyền tạo báo cáo?
3. Giới hạn 16 KiB và giới hạn 120 code point cho tiêu đề bảo vệ hai điều gì khác nhau?
4. Tại sao `isinstance(value, int)` chưa đủ cho `max_rows` theo hợp đồng này?
5. Vì sao phải kiểm tra nhãn trùng sau chuẩn hóa và dùng chính nhãn đã chuẩn hóa ở phía sau?
6. Nếu framework đã chuyển JSON thành `dict`, những bảo đảm nào không tự có lại khi chỉ gọi `build_report_request()`?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chưa đủ: cú pháp đúng không bảo đảm đối tượng gốc, trường, kiểu, giới hạn hoặc quan hệ ngày đúng. Cần dựng được đối tượng miền, rồi kiểm tra quyền và trạng thái trước nghiệp vụ.
2. Bộ dựng chỉ xác nhận hợp đồng dữ liệu; quyền phụ thuộc ngữ cảnh người gọi và tài nguyên thực tế. Không dùng trường do người gọi tự khai làm bằng chứng về quyền.
3. Byte giới hạn lượng dữ liệu tiếp nhận; code point giới hạn độ dài giá trị văn bản sau chuẩn hóa. Một code point có thể chiếm nhiều byte UTF-8 nên hai phép đếm không thay thế nhau.
4. `bool` là lớp con của `int`, nên phép kiểm tra ấy nhận cả `True`. `type(value) is int` giữ đúng hợp đồng chỉ nhận số nguyên, không nhận boolean hay tự chuyển chuỗi số.
5. Hai chuỗi khác nhau ban đầu có thể thành cùng một nhãn theo chính sách miền. Kiểm tra và sử dụng cùng biểu diễn giúp bảo đảm không trùng tiếp tục đúng sau bộ dựng.
6. Thông tin khóa JSON trùng có thể đã mất và tài nguyên phân tích đã được dùng. Bộ dựng không khôi phục hai điều đó; ngân sách byte, giải mã và cấu trúc phải được kiểm soát ở lớp tiếp nhận thích hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi điểm tiếp nhận API, CLI và worker có hợp đồng và bộ dựng được xác định rõ.
- [ ] Giới hạn byte được áp dụng khi đọc, không chỉ sau khi gom đủ dữ liệu.
- [ ] Đối tượng gốc, trường bắt buộc, trường lạ và khóa trùng có chính sách kiểm thử được.
- [ ] Số dòng từ chối boolean, chuỗi số và giá trị ngoài hai biên đã công bố.
- [ ] Chuẩn hóa đúng từng loại chuỗi trước khi kiểm tra bất biến và phát hiện trùng.
- [ ] Ngày được phân tích thành `date`, kiểm tra thứ tự và số ngày tính cả hai đầu.
- [ ] Đầu ra không giữ danh sách đầu vào và bộ dựng không sửa dữ liệu người gọi.
- [ ] Kiểm thử cục bộ có ca hợp lệ, thiếu trường, sai kiểu và hai phía của giới hạn.
- [ ] Lỗi chỉ trả đường dẫn trường được kiểm soát cùng mã lỗi, không phản chiếu dữ liệu thô.
- [ ] Quyền, trạng thái và ngân sách thực thi được kiểm tra riêng trước tác dụng phụ.

## Kết luận

Kiểm soát dữ liệu tại ranh giới tin cậy là quá trình thu hẹp dữ liệu bên ngoài thành một hợp đồng có thể dựa vào: giới hạn khi tiếp nhận, giải mã rõ ràng, kiểm tra schema, chuẩn hóa có chủ đích, kiểm tra quan hệ nghiệp vụ và dựng đối tượng miền mới. Khi API, CLI và worker cùng dùng một bộ dựng phù hợp, ứng dụng Python có một nền tảng nhất quán để xử lý dữ liệu mà không nhầm tính hợp lệ với quyền sử dụng hoặc với ngân sách thực thi.

## Tài liệu tham khảo

- [Python: `json` — JSON encoder and decoder](https://docs.python.org/3/library/json.html): Tra cứu `object_pairs_hook`, `parse_constant`, ngoại lệ phân tích và lưu ý về tài nguyên khi đọc JSON.
- [Python: `datetime` — Basic date and time types](https://docs.python.org/3/library/datetime.html): Tra cứu `date.fromisoformat()`, `date.isoformat()` và phép trừ ngày để kiểm tra khoảng ngày.
- [Python: `unicodedata` — Unicode Database](https://docs.python.org/3/library/unicodedata.html): Tra cứu chuẩn hóa NFC và phân loại ký tự bằng `category()` theo chính sách chuỗi của ví dụ.
