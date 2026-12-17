# Kiểm tra bản ghi trùng, thiếu trường, kết quả rỗng và thay đổi cấu trúc trên nguồn mẫu được phép

> **Trọng tâm bài học:** Xây dựng cổng chất lượng để phát hiện bản ghi trùng, thiếu trường, kết quả rỗng và thay đổi cấu trúc trên nguồn mẫu ngoại tuyến. **Nguyên tắc cốt lõi:** Chỉ công bố dữ liệu khi cả hợp đồng nguồn và quy tắc bản ghi đều đạt; kết quả rỗng cần bằng chứng riêng, còn lần chạy bị chặn phải giữ nguyên dữ liệu đã công bố.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa hợp đồng dữ liệu của một nguồn mẫu: vùng dữ liệu, trường bắt buộc, khóa định danh và cách nhận biết trạng thái không có dữ liệu.
- Phân biệt bản ghi lặp hoàn toàn với những bản ghi cùng khóa nhưng khác nội dung.
- Phát hiện trường bị bỏ hẳn, giá trị rỗng, kiểu hoặc định dạng sai.
- Phân loại kết quả rỗng dựa trên chính sách ứng dụng và bằng chứng của nguồn.
- Chặn xuất bản khi cấu trúc nguồn khác hợp đồng, đồng thời tránh báo động chỉ vì thứ tự cột thay đổi.
- Viết kiểm thử xác định được kết quả mong đợi, không phụ thuộc mạng hoặc thời điểm chạy.

## 1. Bối cảnh và ranh giới của bài

Một tác vụ lấy dữ liệu web có thể chạy hết mà vẫn tạo ra dữ liệu sai. Bộ trích xuất chọn nhầm vùng có thể trả về danh sách rỗng; một khối giao diện xuất hiện hai lần có thể tạo bản ghi trùng; trường giá đổi tên có thể làm mọi bản ghi mất giá. Nếu ứng dụng Python ghi thẳng kết quả đó vào cơ sở dữ liệu, lần chạy “thành công” có thể làm mất hoặc làm sai dữ liệu đang dùng.

Bài học xây dựng một cổng kiểm tra chất lượng giữa bộ trích xuất và bước lưu dữ liệu. Ví dụ chỉ sử dụng fixture bất hoạt, được khai báo ngay trong mã Python, không truy cập mạng và không điều khiển trình duyệt thật. Cách tổ chức này phù hợp với ứng dụng dòng lệnh, dịch vụ web và tác vụ nền: cùng một quy tắc kiểm tra được dùng lại dù đầu vào đến từ bộ phân tích HTML hay bộ trích xuất DOM trong môi trường đã được cho phép.

Phạm vi thực hành là danh mục hàng hóa giả lập do nhóm phát triển kiểm soát. Không dùng URL, tài khoản, dữ liệu cá nhân hay website bên ngoài. Đối với nguồn thực tế, quyền truy cập và phạm vi dữ liệu được phép phải được xác định trước; cổng chất lượng không thay thế những điều kiện đó.

## 2. Viết hợp đồng trước khi viết điều kiện kiểm tra

Giả sử bộ trích xuất trả về bản chụp dữ liệu của một danh mục mẫu. Hợp đồng phiên bản đầu có các quy tắc sau:

| Thành phần | Quy tắc của ví dụ |
| --- | --- |
| Vùng dữ liệu | Có đúng một vùng danh mục khớp dấu hiệu nhận diện đã thống nhất |
| Trạng thái | Nguồn mẫu báo `ready`, nghĩa là đã kết thúc cập nhật danh mục |
| Tập trường | Đúng ba trường `sku`, `name`, `price_vnd`; thứ tự không quan trọng |
| Khóa nghiệp vụ | `sku`, phân biệt chữ hoa và chữ thường; nguồn mẫu dùng mã chữ hoa |
| `sku` hợp lệ | Từ 2 đến 32 ký tự, chỉ có `A-Z`, chữ số ASCII và dấu gạch nối; ký tự đầu không phải dấu gạch nối |
| `name` hợp lệ | Chuỗi không rỗng sau khi bỏ khoảng trắng hai đầu |
| `price_vnd` hợp lệ | Chuỗi số nguyên đồng không âm, không dấu phân cách, không số 0 thừa ở đầu; `0` được phép |
| Số lượng nguồn khai báo | Nếu có, phải bằng số dòng thô được trích xuất, trước loại trùng |
| Rỗng có chủ đích | Phải được cấu hình cho phép, có dấu hiệu “không có dữ liệu” và số lượng nguồn khai báo bằng 0 |
| Dữ liệu lỗi | Không công bố một phần; giữ lần chạy để xem xét và giữ nguyên dữ liệu đã công bố trước đó |

Trong một bộ trích xuất HTML, dấu hiệu nhận diện có thể là thuộc tính do nhóm phát triển kiểm soát, chẳng hạn `data-source="sample-catalog"`. Tên trường có thể lấy từ `data-field`. Đó là hợp đồng của fixture, không phải lời khuyên tự áp dụng lên website bất kỳ.

Ví dụ hình dạng HTML bất hoạt mà một adapter có thể đọc:

```html
<section data-source="sample-catalog" data-state="ready" data-count="2">
  <table>
    <thead>
      <tr>
        <th data-field="sku">Mã</th>
        <th data-field="name">Tên</th>
        <th data-field="price_vnd">Giá (đồng)</th>
      </tr>
    </thead>
    <tbody>
      <tr><td>BOOK-01</td><td>Sổ mẫu</td><td>25000</td></tr>
      <tr><td>PEN-02</td><td>Bút mẫu</td><td>12000</td></tr>
    </tbody>
  </table>
</section>
```

`data-count` ở đây là tổng số dòng trong chính bản chụp, không phải tổng toàn bộ danh mục đang phân trang. Nếu nguồn có nhiều trang, cần hợp đồng riêng về tổng trang và phạm vi bao phủ. Không so số dòng của một trang với tổng toàn danh mục rồi kết luận dữ liệu hỏng.

### Tách lỗi cấu trúc khỏi lỗi giá trị

Hai trường hợp cùng có biểu hiện “không thấy giá” nhưng cách xử lý khác nhau:

- Cột `price_vnd` biến mất khỏi toàn nguồn: hợp đồng cấu trúc không còn đúng. Dừng kiểm tra bản ghi và xem lại adapter.
- Cột còn tồn tại nhưng một dòng có giá trị `None`: cấu trúc tổng thể vẫn đúng, bản ghi đó thiếu giá trị. Ghi nhận lỗi dòng và áp dụng chính sách công bố.

Đừng gán mặc định `0` cho giá bị thiếu. Trong hợp đồng này, `0` có nghĩa là giá bằng không, khác hoàn toàn với chưa lấy được giá.

## 3. Luồng kiểm tra và quyết định công bố

```mermaid
flowchart TD
    A["Fixture hoặc bản chụp ngoại tuyến được phép"] --> B["Adapter ghi nhận cấu trúc và trạng thái"]
    B --> C{"Hợp đồng nguồn hợp lệ?"}
    C -->|Không| X["BLOCK: giữ dữ liệu đã công bố"]
    C -->|Có| D{"Có dòng dữ liệu?"}
    D -->|Không| E{"Cho phép rỗng và đủ bằng chứng?"}
    E -->|Không| X
    E -->|Có| F["ACCEPT_EMPTY: áp dụng chính sách rỗng riêng"]
    D -->|Có| G["Kiểm tra trường và chuẩn hóa giá trị"]
    G --> H["Nhóm theo khóa, phân loại trùng"]
    H --> I{"Có lỗi dòng hoặc trùng xung đột?"}
    I -->|Có| X
    I -->|Không| J["ACCEPT: lưu các bản ghi duy nhất hợp lệ"]
```

Một lần chạy nên tạo báo cáo ngay cả khi bị chặn. Tuy nhiên, báo cáo lỗi không được bị hiểu nhầm thành dữ liệu đầu ra thành công.

| Tình huống | Quyết định trong bài |
| --- | --- |
| Các dòng hợp lệ, không trùng | `ACCEPT` |
| Trùng hoàn toàn sau chuẩn hóa | Giữ một dòng, cảnh báo, vẫn `ACCEPT` |
| Cùng `sku` nhưng tên hoặc giá khác | `BLOCK`, không tự chọn dòng thắng |
| Thiếu trường hoặc giá trị không hợp lệ | `BLOCK` toàn lần chạy |
| Không có vùng dữ liệu, sai tập trường, chưa `ready` | `BLOCK` |
| Không có dòng nhưng thiếu bằng chứng rỗng hợp lệ | `BLOCK` |
| Rỗng được cho phép và có đủ bằng chứng | `ACCEPT_EMPTY` |

Đây là chính sách nghiêm ngặt có chủ đích cho ví dụ nhỏ. Một hệ thống khác có thể cách ly dòng lỗi và chấp nhận phần còn lại, nhưng phải quy định rõ ngưỡng, tác động và cách phục hồi; không âm thầm bỏ dòng lỗi.

## 4. Sản phẩm mẫu: cổng kiểm tra bằng thư viện chuẩn

Ghép các khối Python ở 4.1–4.3 và khối kiểm thử ở mục 6 theo thứ tự thành một tệp thực hành, ví dụ `quality_gate.py`. Cổng kiểm tra chỉ thao tác dữ liệu trong bộ nhớ, không đọc/ghi tệp hay gửi yêu cầu mạng. Khối in báo cáo ở 4.4 là tùy chọn; nếu dùng, đặt trước khối kiểm thử để quan sát đầu ra mẫu.

### 4.1. Mô hình bản chụp và báo cáo

```python
from dataclasses import dataclass, replace
import re
import unittest


EXPECTED_FIELDS = ("sku", "name", "price_vnd")
SKU_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9-]{1,31}")
PRICE_PATTERN = re.compile(r"0|[1-9][0-9]*")


@dataclass
class Snapshot:
    source_count: int
    state: str
    fields: tuple[str, ...]
    rows: tuple[dict[str, str | None], ...]
    reported_count: int | None = None
    empty_marker: bool = False


@dataclass
class Report:
    decision: str
    records: list[dict[str, str | int]]
    errors: list[str]
    warnings: list[str]
    metrics: dict[str, int]
```

`source_count`, `state`, `fields`, `reported_count` và `empty_marker` phải đến từ những gì adapter thực sự quan sát được. Không được điền sẵn `source_count=1` hoặc `fields=EXPECTED_FIELDS` khi adapter không tìm thấy nguồn. Làm vậy sẽ che mất lỗi bộ chọn.

Các kiểu chú thích dùng cú pháp của Python 3.10 trở lên. Chúng mô tả giao diện nội bộ, không tự kiểm tra dữ liệu lúc chạy. Nếu bản chụp đến từ JSON hoặc một tiến trình khác, cần kiểm tra hình dạng và kiểu của cả phong bì dữ liệu trước khi tạo `Snapshot`. Trong bài này, fixture do chương trình khai báo trực tiếp, còn các giá trị bản ghi vẫn được kiểm tra tường minh.

### 4.2. Hàm kiểm tra

```python
def validate(snapshot: Snapshot, *, allow_empty: bool = False) -> Report:
    errors: list[str] = []
    warnings: list[str] = []
    seen: dict[str, dict[str, str | int]] = {}
    metrics = {
        "raw_rows": len(snapshot.rows),
        "valid_rows": 0,
        "invalid_rows": 0,
        "exact_duplicates": 0,
        "conflicting_duplicates": 0,
        "unique_keys": 0,
    }

    def finish(decision: str) -> Report:
        metrics["unique_keys"] = len(seen)
        # Khi bị chặn, tuyệt đối không đưa bản ghi ứng viên cho bước lưu.
        records = list(seen.values()) if decision == "ACCEPT" else []
        return Report(decision, records, errors, warnings, metrics)

    # Chặn sớm nếu bằng chứng về nguồn không còn phù hợp hợp đồng.
    if snapshot.source_count != 1:
        errors.append("SOURCE_COUNT_MISMATCH")
    if snapshot.state != "ready":
        errors.append("SOURCE_NOT_READY")
    if (
        set(snapshot.fields) != set(EXPECTED_FIELDS)
        or len(snapshot.fields) != len(EXPECTED_FIELDS)
    ):
        errors.append("FIELD_SET_CHANGED")
    if (
        snapshot.reported_count is not None
        and snapshot.reported_count != len(snapshot.rows)
    ):
        errors.append("ROW_COUNT_MISMATCH")
    if snapshot.rows and snapshot.empty_marker:
        errors.append("EMPTY_MARKER_CONTRADICTION")
    if errors:
        return finish("BLOCK")

    if not snapshot.rows:
        if not allow_empty:
            errors.append("EMPTY_NOT_ALLOWED")
        if not snapshot.empty_marker or snapshot.reported_count != 0:
            errors.append("EMPTY_UNPROVEN")
        return finish("BLOCK" if errors else "ACCEPT_EMPTY")

    for index, row in enumerate(snapshot.rows, start=1):
        # Thiếu khóa và có khóa lạ đều vi phạm hình dạng của bản ghi.
        if set(row) != set(EXPECTED_FIELDS):
            errors.append(f"ROW_FIELD_SET:{index}")
            metrics["invalid_rows"] += 1
            continue

        cleaned: dict[str, str] = {}
        row_errors: list[str] = []
        for field in EXPECTED_FIELDS:
            value = row[field]
            if value is None:
                row_errors.append(f"MISSING_VALUE:{index}:{field}")
            elif not isinstance(value, str):
                row_errors.append(f"VALUE_TYPE:{index}:{field}")
            elif not value.strip():
                row_errors.append(f"BLANK_VALUE:{index}:{field}")
            else:
                cleaned[field] = value.strip()

        if row_errors:
            errors.extend(row_errors)
            metrics["invalid_rows"] += 1
            continue

        if SKU_PATTERN.fullmatch(cleaned["sku"]) is None:
            row_errors.append(f"SKU_FORMAT:{index}")
        if PRICE_PATTERN.fullmatch(cleaned["price_vnd"]) is None:
            row_errors.append(f"PRICE_FORMAT:{index}")
        if row_errors:
            errors.extend(row_errors)
            metrics["invalid_rows"] += 1
            continue

        normalized: dict[str, str | int] = {
            "sku": cleaned["sku"],
            "name": cleaned["name"],
            "price_vnd": int(cleaned["price_vnd"]),
        }
        metrics["valid_rows"] += 1
        sku = cleaned["sku"]
        previous = seen.get(sku)
        if previous is None:
            seen[sku] = normalized
        elif previous == normalized:
            metrics["exact_duplicates"] += 1
            warnings.append(f"EXACT_DUPLICATE:{index}")
        else:
            metrics["conflicting_duplicates"] += 1
            errors.append(f"CONFLICTING_DUPLICATE:{index}")

    return finish("BLOCK" if errors else "ACCEPT")
```

Hàm không sửa bản chụp đầu vào. Khi một dòng lỗi, `invalid_rows` chỉ tăng một lần dù dòng có nhiều giá trị lỗi. `valid_rows` đếm dòng qua kiểm tra hình dạng và giá trị, bao gồm cả dòng trùng; nó không có nghĩa là số dòng sẽ được công bố. `unique_keys` đếm các khóa hợp lệ đã quan sát, ngay cả khi quyết định cuối là `BLOCK`.

`exact_duplicates` và `conflicting_duplicates` đếm những lần xuất hiện sau lần đầu của khóa, không đếm số nhóm trùng. Với ba dòng giống nhau, kết quả là một khóa duy nhất và hai lần lặp hoàn toàn. Nếu xuất hiện xung đột, cách đếm so với dòng hợp lệ đầu tiên chỉ phục vụ chẩn đoán; toàn lần chạy đã bị chặn, nên không có quy tắc “lấy bản đầu” để xuất bản.

### 4.3. Fixture nhỏ và kết quả dự kiến

```python
GOOD = Snapshot(
    source_count=1,
    state="ready",
    fields=EXPECTED_FIELDS,
    rows=(
        {"sku": "BOOK-01", "name": "Sổ mẫu", "price_vnd": "25000"},
        {"sku": "PEN-02", "name": "Bút mẫu", "price_vnd": "12000"},
    ),
    reported_count=2,
)

EXACT_DUPLICATE = replace(
    GOOD,
    rows=GOOD.rows + (dict(GOOD.rows[0]),),
    reported_count=3,
)

CONFLICT = replace(
    GOOD,
    rows=GOOD.rows + (dict(GOOD.rows[0], price_vnd="26000"),),
    reported_count=3,
)

MISSING_VALUE = replace(
    GOOD,
    rows=(dict(GOOD.rows[0], name=None), GOOD.rows[1]),
)

EMPTY = replace(
    GOOD,
    rows=(),
    reported_count=0,
    empty_marker=True,
)

STRUCTURE_CHANGED = replace(
    GOOD,
    fields=("sku", "name", "amount_vnd"),
)
```

Các kết quả có thể tự đối chiếu:

| Đầu vào và lời gọi | Quyết định | Dấu hiệu quan trọng |
| --- | --- | --- |
| `validate(GOOD)` | `ACCEPT` | Hai dòng đầu ra; giá được chuyển thành số nguyên |
| `validate(EXACT_DUPLICATE)` | `ACCEPT` | Ba dòng thô, hai dòng đầu ra, một cảnh báo trùng |
| `validate(CONFLICT)` | `BLOCK` | `CONFLICTING_DUPLICATE:3`; không có dòng đầu ra |
| `validate(MISSING_VALUE)` | `BLOCK` | `MISSING_VALUE:1:name`; không có dòng đầu ra |
| `validate(EMPTY)` | `BLOCK` | `EMPTY_NOT_ALLOWED` dù nguồn đã chứng minh rỗng |
| `validate(EMPTY, allow_empty=True)` | `ACCEPT_EMPTY` | Rỗng hợp lệ, không phải lỗi bộ chọn |
| `validate(STRUCTURE_CHANGED)` | `BLOCK` | `FIELD_SET_CHANGED` trước kiểm tra từng dòng |

Fixture `STRUCTURE_CHANGED` chủ ý giữ nguyên các dòng để chứng minh rằng không thể “cứu” một nguồn sai cấu trúc chỉ vì vài dòng tình cờ vẫn có dạng quen thuộc.

### 4.4. Đầu ra hoàn chỉnh và phân tích thiết kế

Kịch bản đầu-cuối: danh mục mẫu có hai mặt hàng như `GOOD`, nhưng adapter nhận thêm một bản sao của `BOOK-01`, tạo fixture `EXACT_DUPLICATE` gồm ba dòng thô. Sau các định nghĩa ở 4.1–4.3, thêm đoạn sau để nhận báo cáo có thể đối chiếu đầy đủ:

```python
from dataclasses import asdict
import json

sample_report = validate(EXACT_DUPLICATE)
print(json.dumps(asdict(sample_report), ensure_ascii=False, indent=2))
```

Đầu ra của kịch bản:

```json
{
  "decision": "ACCEPT",
  "records": [
    {"sku": "BOOK-01", "name": "Sổ mẫu", "price_vnd": 25000},
    {"sku": "PEN-02", "name": "Bút mẫu", "price_vnd": 12000}
  ],
  "errors": [],
  "warnings": ["EXACT_DUPLICATE:3"],
  "metrics": {
    "raw_rows": 3,
    "valid_rows": 3,
    "invalid_rows": 0,
    "exact_duplicates": 1,
    "conflicting_duplicates": 0,
    "unique_keys": 2
  }
}
```

JSON trên được rút gọn khoảng trắng trong từng bản ghi cho dễ đọc; giá trị và cấu trúc khớp kết quả in. Khi ứng dụng kiểm tra `decision == "ACCEPT"`, chỉ hai bản ghi trong `records` được chuyển tới bước lưu. Ví dụ này dừng ở báo cáo trong bộ nhớ, không ghi cơ sở dữ liệu hay thay dữ liệu thật.

Ba lựa chọn thiết kế quan trọng:

1. **Kiểm tra bằng chứng nguồn trước dữ liệu dòng.** `source_count`, `state` và `fields` giúp phân biệt lỗi adapter với dữ liệu thiếu thật; những dòng tình cờ trông hợp lệ không cứu được một nguồn sai cấu trúc.
2. **Chuẩn hóa có giới hạn rồi nhóm theo khóa nghiệp vụ.** Bỏ khoảng trắng hai đầu trước khi so sánh, nhưng không tự đổi chữ hoa/thường hoặc sửa định dạng tiền. So cả nội dung sau khi tìm cùng `sku` để không che mất xung đột bằng phép loại trùng toàn bản ghi.
3. **Tách báo cáo chẩn đoán khỏi dữ liệu được công bố.** `metrics` vẫn phục vụ điều tra, nhưng `records` rỗng khi `BLOCK`; `ACCEPT_EMPTY` là quyết định riêng để bên lưu không suy ra thao tác xóa chỉ từ danh sách rỗng.

Nhánh ngoại lệ: thay đầu vào bằng `CONFLICT` thì quyết định phải là `BLOCK`, lỗi có `CONFLICTING_DUPLICATE:3`, `records=[]`, dù hai dòng đầu vẫn hợp lệ. Nhánh biên khác là `replace(EMPTY, empty_marker=False)` với `allow_empty=True`: vẫn `BLOCK` với `EMPTY_UNPROVEN`, vì cho phép rỗng không chứng minh đã đọc đúng nguồn. Các kiểm thử ở mục 6 khóa cả hai hành vi này.

## 5. Những quyết định dễ làm sai

### 5.1. Chọn khóa và chuẩn hóa khi phát hiện trùng

Không dùng toàn bộ bản ghi làm khóa duy nhất nếu muốn phát hiện xung đột. Hai dòng có cùng `sku` nhưng khác giá sẽ là hai phần tử khác nhau trong một tập hợp toàn bản ghi, làm mất tín hiệu xung đột nghiệp vụ.

Trong ví dụ, khoảng trắng hai đầu được bỏ trước khi so sánh. `" BOOK-01 "` và `"BOOK-01"` do đó có cùng khóa. Chương trình không tự chuyển mã thành chữ hoa, bỏ dấu tên hàng hoặc đổi tên thành chữ thường. Những phép chuẩn hóa mạnh hơn có thể nhập nhầm hai giá trị thực sự khác nhau nếu hợp đồng không cho phép.

Nếu kết hợp nhiều nguồn mà `sku` chỉ duy nhất trong từng nguồn, khóa phải bao gồm nguồn, chẳng hạn `(source_id, sku)`. Nếu thu thập nhiều phiên bản theo thời gian, cần xác định đang kiểm tra một bản chụp hay cả lịch sử. Giá thay đổi giữa hai bản chụp có thể hợp lệ, còn hai giá khác nhau trong cùng một bản chụp ổn định cần được xem xét.

Loại trùng trong một lô không thay thế tính lặp an toàn khi lưu. Cơ sở dữ liệu vẫn cần ràng buộc duy nhất phù hợp và chiến lược ghi lại không tạo bản ghi mới mỗi lần thử lại. Chỉ bước lưu mới biết quy tắc cập nhật giữa các lần chạy.

### 5.2. Trường vắng, giá trị rỗng và định dạng sai

Các ca này cần kiểm thử riêng:

```python
# Không có khóa name: ROW_FIELD_SET.
{"sku": "BOOK-01", "price_vnd": "25000"}

# Có khóa nhưng chưa lấy được giá trị: MISSING_VALUE.
{"sku": "BOOK-01", "name": None, "price_vnd": "25000"}

# Có chuỗi nhưng không có nội dung: BLANK_VALUE.
{"sku": "BOOK-01", "name": "   ", "price_vnd": "25000"}

# Có nội dung, nhưng không đúng định dạng máy đọc của hợp đồng: PRICE_FORMAT.
{"sku": "BOOK-01", "name": "Sổ mẫu", "price_vnd": "25.000 ₫"}
```

Một lỗi định dạng tiền không nên được “sửa” bằng cách xóa tất cả ký tự không phải chữ số. Cách đó có thể diễn giải sai số âm, phần thập phân hoặc chuỗi không phải giá. Nếu nguồn mẫu đổi sang định dạng hiển thị địa phương, hãy thiết kế và kiểm thử bộ phân tích riêng trước khi đổi hợp đồng.

### 5.3. Kết quả rỗng phải có nghĩa cụ thể

Danh sách rỗng có thể xuất hiện vì:

- Bộ lọc hợp lệ thực sự không có bản ghi.
- Vùng dữ liệu chưa hoàn tất cập nhật.
- Bộ chọn không còn khớp sau khi HTML thay đổi.
- Adapter đọc nhầm trang thông báo hoặc sai phạm vi phân trang.

Với fixture, mô phỏng mỗi nguyên nhân bằng một bản chụp có bằng chứng khác nhau. `source_count=0` hoặc `state="loading"` không được chuyển thành thành công rỗng. Khi thử nghiệm một adapter trình duyệt trên môi trường mẫu được phép, điều kiện sẵn sàng phải cho phép quan sát một trong hai kết quả: có dòng hoặc có dấu hiệu rỗng rõ ràng. Chỉ chờ “có ít nhất một dòng” sẽ làm ca rỗng hợp lệ không bao giờ hoàn tất.

`allow_empty=True` là quyết định của ứng dụng, không phải giá trị do nguồn tùy ý cấp. Hơn nữa, `ACCEPT_EMPTY` chỉ xác nhận tính hợp lệ của bản chụp. Nó không tự cho phép xóa danh mục hiện có. Nếu bản chụp rỗng được dùng để thay thế toàn bộ dữ liệu cũ, tác động đó cần một chính sách công bố riêng, được kiểm thử độc lập.

### 5.4. Thay đổi cấu trúc không chỉ là thay tên cột

Một hợp đồng có thể bị phá vỡ khi vùng dữ liệu biến mất, khớp nhiều vùng, cột bị thiếu, cột bị lặp hoặc tên trường đổi. Ngược lại, thứ tự ba cột đổi không nhất thiết phá vỡ hợp đồng nếu adapter ánh xạ theo tên trường thay vì vị trí.

Hàm kiểm tra dùng cả tập trường lẫn độ dài. Chỉ so `set(fields)` sẽ bỏ sót trường lặp. Tập trường có thêm cột cũng bị chặn trong bài vì hợp đồng cố ý nghiêm ngặt. Trong hệ thống cho phép cột tùy chọn, hãy tách `required_fields`, `optional_fields` và tập trường chưa biết thay vì nới lỏng bằng cách bỏ qua mọi khác biệt.

Đừng âm thầm thử một bộ chọn rộng hơn sau khi bộ chọn chính trả về rỗng. Cách “tự sửa” đó có thể lấy cả khối gợi ý, dòng tổng cộng hoặc nội dung không thuộc danh mục. Giữ fixture lỗi, đối chiếu thay đổi đã biết và sửa adapter trong một thay đổi có kiểm thử.

## 6. Kiểm thử hồi quy hoàn toàn ngoại tuyến

Thêm khối sau sau các định nghĩa và fixture. Các ca kiểm thử chỉ gọi hàm thuần trên dữ liệu bất hoạt.

```python
class QualityGateTests(unittest.TestCase):
    def test_good_records(self):
        report = validate(GOOD)
        self.assertEqual(report.decision, "ACCEPT")
        self.assertEqual(len(report.records), 2)
        self.assertEqual(report.records[0]["price_vnd"], 25000)
        self.assertEqual(GOOD.rows[0]["price_vnd"], "25000")

    def test_exact_duplicate_is_visible_and_removed(self):
        report = validate(EXACT_DUPLICATE)
        self.assertEqual(report.decision, "ACCEPT")
        self.assertEqual(len(report.records), 2)
        self.assertEqual(report.metrics["exact_duplicates"], 1)
        self.assertIn("EXACT_DUPLICATE:3", report.warnings)

    def test_conflict_never_produces_publishable_records(self):
        report = validate(CONFLICT)
        self.assertEqual(report.decision, "BLOCK")
        self.assertEqual(report.records, [])
        self.assertIn("CONFLICTING_DUPLICATE:3", report.errors)

    def test_missing_and_blank_fields(self):
        cases = [
            ({"sku": "BOOK-01", "price_vnd": "25000"}, "ROW_FIELD_SET:1"),
            (dict(GOOD.rows[0], name=None), "MISSING_VALUE:1:name"),
            (dict(GOOD.rows[0], name="  "), "BLANK_VALUE:1:name"),
            (dict(GOOD.rows[0], price_vnd="25.000 ₫"), "PRICE_FORMAT:1"),
        ]
        for row, error in cases:
            with self.subTest(error=error):
                sample = replace(GOOD, rows=(row,), reported_count=1)
                report = validate(sample)
                self.assertEqual(report.decision, "BLOCK")
                self.assertEqual(report.records, [])
                self.assertEqual(report.metrics["invalid_rows"], 1)
                self.assertIn(error, report.errors)

    def test_empty_requires_policy_and_source_evidence(self):
        self.assertEqual(validate(EMPTY).decision, "BLOCK")
        self.assertEqual(
            validate(EMPTY, allow_empty=True).decision,
            "ACCEPT_EMPTY",
        )
        unproven = replace(EMPTY, empty_marker=False)
        self.assertIn(
            "EMPTY_UNPROVEN",
            validate(unproven, allow_empty=True).errors,
        )

    def test_structure_and_capture_failures(self):
        cases = [
            (STRUCTURE_CHANGED, "FIELD_SET_CHANGED"),
            (replace(GOOD, source_count=0), "SOURCE_COUNT_MISMATCH"),
            (replace(GOOD, source_count=2), "SOURCE_COUNT_MISMATCH"),
            (replace(GOOD, state="loading"), "SOURCE_NOT_READY"),
            (replace(GOOD, reported_count=3), "ROW_COUNT_MISMATCH"),
            (replace(GOOD, empty_marker=True), "EMPTY_MARKER_CONTRADICTION"),
            (
                replace(GOOD, fields=EXPECTED_FIELDS + ("sku",)),
                "FIELD_SET_CHANGED",
            ),
        ]
        for sample, error in cases:
            with self.subTest(error=error):
                report = validate(sample)
                self.assertEqual(report.decision, "BLOCK")
                self.assertEqual(report.records, [])
                self.assertIn(error, report.errors)

    def test_field_order_alone_is_not_schema_drift(self):
        sample = replace(GOOD, fields=tuple(reversed(EXPECTED_FIELDS)))
        self.assertEqual(validate(sample).decision, "ACCEPT")


if __name__ == "__main__":
    unittest.main()
```

Chạy tệp trong môi trường thực hành của người học:

```bash
python quality_gate.py
```

Khi ghép đủ các khối mã, bộ kiểm thử có bảy phương thức kiểm thử, trong đó một số phương thức dùng nhiều ca con. Kết quả mong đợi là toàn bộ đều đạt. Một kiểm thử tốt phải xác nhận cả quyết định, mã lỗi và việc không có dữ liệu có thể công bố khi bị chặn; chỉ kiểm tra rằng chương trình không ném ngoại lệ là chưa đủ.

### Kiểm thử adapter khác với kiểm thử cổng chất lượng

Những kiểm thử trên chứng minh quy tắc xử lý `Snapshot`, không chứng minh một bộ chọn HTML/DOM thực tế lấy đúng nội dung. Để kiểm thử adapter, dùng bản HTML fixture lưu trong bộ kiểm thử của dự án, không dùng nguồn trực tiếp:

1. Đọc fixture nền và xác nhận adapter tạo đúng `source_count`, `fields`, `rows` và số lượng.
2. Tạo một biến thể chỉ đổi thứ tự cột. Adapter theo tên trường phải giữ nguyên ý nghĩa bản ghi.
3. Tạo biến thể đổi `data-field="price_vnd"` thành tên khác. Adapter phải phản ánh thay đổi, không tự điền trường cũ.
4. Tạo biến thể không có vùng danh mục, một biến thể có hai vùng và một biến thể rỗng hợp lệ có dấu hiệu riêng.
5. So sánh với kết quả kỳ vọng do người viết kiểm thử xác định. Không lấy đầu ra hiện tại của adapter làm đáp án mới một cách tự động.

Giữ fixture nhỏ, có nguồn gốc rõ ràng và không chứa thông tin nhạy cảm. Khi nguồn mẫu được nâng phiên bản có chủ đích, cập nhật hợp đồng, adapter và kiểm thử trong cùng một thay đổi được xem xét. Đừng cập nhật đáp án chỉ để làm bộ kiểm thử xanh.

## 7. Đưa cổng kiểm tra vào ứng dụng Python

Trong công cụ dòng lệnh, lệnh thu thập nên trả mã thoát khác 0 khi `BLOCK`, ghi tóm tắt lỗi ra luồng lỗi chuẩn và không thay tệp dữ liệu cuối. Trong tác vụ nền, phân biệt lỗi nguồn với lần chạy rỗng hợp lệ để cơ chế thử lại và cảnh báo không dựa riêng vào số bản ghi. Lỗi hợp đồng thường cần xem xét adapter, không nên thử lại vô hạn.

Trong dịch vụ web, WSGI hoặc ASGI chỉ là cách phục vụ ứng dụng; không thay thế cổng dữ liệu. Việc kiểm tra và quyết định ghi vẫn nên nằm trong lớp nghiệp vụ dùng chung, độc lập với trình xử lý HTTP. Với lô nhỏ có thể kiểm tra trong bộ nhớ như bài này; lô lớn cần vùng dữ liệu tạm và giao dịch phù hợp thay vì giữ toàn bộ trong tiến trình phục vụ yêu cầu.

Một trình tự công bố an toàn cho lô nhỏ:

1. Thu thập vào vùng tạm, chưa thay dữ liệu đang phục vụ.
2. Kiểm tra hợp đồng, trường, khóa và mức bao phủ của bản chụp.
3. Nếu `BLOCK`, giữ nguyên dữ liệu trước đó và lưu báo cáo chẩn đoán tối thiểu.
4. Nếu `ACCEPT`, ghi lô đã chuẩn hóa trong giao dịch với ràng buộc duy nhất.
5. Nếu `ACCEPT_EMPTY`, áp dụng chính sách rỗng riêng; không suy ra thao tác xóa từ `records == []`.

Báo cáo vận hành nên kèm mã lần chạy, mã nguồn mẫu, phiên bản adapter và hợp đồng. Những số đếm hữu ích gồm dòng thô, dòng không hợp lệ, số lần trùng hoàn toàn, số lần trùng xung đột và số khóa duy nhất. Ví dụ `EXACT_DUPLICATE` có 3 dòng thô và 1 lần lặp hoàn toàn, nên tỷ lệ lặp theo dòng thô là `1 / 3`, khoảng 33,3%. Với 0 dòng thô, tỷ lệ này không xác định; ghi “không áp dụng”, không chia cho 0.

Chỉ ghi mã lỗi và tham chiếu dòng cần thiết. Không đưa toàn bộ nội dung trang, cookie hay dữ liệu riêng tư vào log. Với những nguồn có số lượng thay đổi tự nhiên, so sánh với lần chạy trước là tín hiệu cảnh báo bổ sung, không phải bằng chứng chắc chắn về lỗi. Một ngưỡng giảm mạnh cần có căn cứ nghiệp vụ và không thay thế kiểm tra cấu trúc.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Loại trùng bằng tập hợp toàn bản ghi | Cùng `sku` nhưng khác giá vẫn thành hai phần tử khác nhau; xung đột nghiệp vụ bị bỏ qua | Nhóm theo `sku` đã chuẩn hóa, so nội dung với dòng đầu: giống thì cảnh báo, khác thì `BLOCK` |
| Dùng `row.get("price_vnd", "0")` để bù giá thiếu | Nhập nhằng lỗi trích xuất với giá miễn phí; dữ liệu sai được coi là hợp lệ | Kiểm tra đủ khóa, `None`, chuỗi trắng và định dạng; chỉ chấp nhận giá 0 khi nguồn thực sự có chuỗi `"0"` |
| Coi mọi `rows=()` là thành công | Bộ chọn hỏng và danh mục thực sự rỗng trở nên không phân biệt; có thể thay nhầm dữ liệu cũ | Đòi hỏi nguồn đúng, `ready`, chính sách `allow_empty`, dấu hiệu rỗng và `reported_count=0`; xử lý `ACCEPT_EMPTY` riêng |
| Chỉ kiểm tra `set(fields)` | Tập hợp xóa phần tử lặp nên không phát hiện cột bị lặp | So cả tập tên và độ dài như `validate`; thêm fixture `EXPECTED_FIELDS + ("sku",)` phải bị chặn |
| So số lượng nguồn với số dòng sau loại trùng | `EXACT_DUPLICATE` có 3 dòng thô nhưng 2 dòng xuất bản, gây báo sai số lượng | So `reported_count` với `len(snapshot.rows)` trước loại trùng; dùng `unique_keys` cho số khóa sau kiểm tra |
| Ghi dữ liệu dù báo cáo có `BLOCK` | Chỉ ghi log mà không chặn luồng lưu khiến lô lỗi vẫn thay dữ liệu trước đó | Rẽ nhánh theo `decision` trước bước lưu, trả mã thoát lỗi ở CLI và kiểm thử rằng `BLOCK` không công bố bản ghi |
| Adapter luôn điền `fields=EXPECTED_FIELDS` | Cột đổi tên bị che mất, cổng kiểm tra không còn bằng chứng thật để phát hiện thay đổi | Trả đúng tên trường quan sát từ fixture; fixture đổi tên cột phải tạo `FIELD_SET_CHANGED`, không tự phục hồi bằng trường giả |

## Bài thực hành

Chỉ dùng dữ liệu trong bộ nhớ đã khai báo ở mục 4; mỗi bài bắt đầu lại từ fixture gốc, không cộng dồn thay đổi và không dùng nguồn bên ngoài.

1. **Đếm trùng hoàn toàn.** Thêm dòng thứ tư giống dòng `BOOK-01` vào `EXACT_DUPLICATE`, sửa `reported_count` cho đúng. Hãy nêu quyết định, số dòng thô, số khóa duy nhất, số lần trùng hoàn toàn và số dòng đầu ra dự kiến.
2. **Giá bằng không và định dạng sai.** Tạo hai bản sao độc lập của `GOOD`: bản thứ nhất đổi giá `PEN-02` thành `"0"`, bản thứ hai thành `"012000"`. Với mỗi bản, dự đoán quyết định, giá đầu ra nếu có hoặc mã lỗi và số dòng đầu ra nếu bị chặn; giải thích theo hợp đồng.
3. **Rỗng chưa đủ bằng chứng.** Tạo bản chụp từ `GOOD` với `rows=()`, `reported_count=0`, `empty_marker=False`, giữ nguyên nguồn và trạng thái. Gọi với `allow_empty=True`. Nêu quyết định, mã lỗi chính xác và vì sao không được thay danh mục đã công bố.
4. **Lỗi dòng và lỗi cấu trúc.** Tạo hai bản chụp độc lập từ `GOOD`: bản A bỏ khóa `price_vnd` khỏi dòng đầu nhưng giữ đủ `fields`; bản B giữ các dòng nhưng bỏ `price_vnd` khỏi `fields`. Nêu quyết định, mã lỗi và `invalid_rows` cho mỗi bản; giải thích vì sao chúng khác nhau.
5. **Thiết kế kiểm thử chuẩn hóa khóa.** Từ `GOOD`, thêm dòng `{"sku": " BOOK-01 ", "name": " Sổ mẫu ", "price_vnd": "25000"}` và đặt số lượng khai báo là 3. Viết một phương thức `unittest` có các xác nhận quyết định, số dòng đầu ra và bộ đếm trùng. Trong cùng phương thức, tạo biến thể chỉ đổi giá dòng mới thành `"26000"` và xác nhận xung đột chặn toàn lô. Không thay đổi quy tắc phân biệt chữ hoa và chữ thường.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. `reported_count=4`; có 4 dòng thô, 2 khóa duy nhất, 2 lần trùng hoàn toàn và 2 dòng đầu ra; quyết định `ACCEPT`. Các dòng lặp sau lần đầu không thêm khóa nhưng vẫn được đếm để quan sát chất lượng nguồn.
2. Với `"0"`, quyết định `ACCEPT`, bản ghi `PEN-02` có `price_vnd=0` và có tổng cộng 2 dòng đầu ra. Với `"012000"`, quyết định `BLOCK`, lỗi `PRICE_FORMAT:2`, `records=[]`. Giá 0 được phép còn số 0 thừa đầu chuỗi vi phạm hợp đồng; lô lỗi không công bố riêng dòng tốt.
3. `BLOCK`, có lỗi `EMPTY_UNPROVEN`, `records=[]`; không có `EMPTY_NOT_ALLOWED` vì ứng dụng đã cho phép rỗng. Tuy nhiên thiếu dấu hiệu rỗng nên chưa phân biệt được kết quả thật với lỗi trích xuất; không được thay danh mục cũ.
4. Bản A: `BLOCK`, lỗi `ROW_FIELD_SET:1`, `invalid_rows=1`; hình dạng một dòng sai nhưng hợp đồng nguồn vẫn đúng nên có kiểm tra dòng. Bản B: `BLOCK`, lỗi `FIELD_SET_CHANGED`, `invalid_rows=0`; hàm dừng ở cấu trúc nguồn trước vòng lặp, số 0 này không chứng minh mọi dòng đã được kiểm tra và hợp lệ.
5. Thêm phương thức sau vào `QualityGateTests`; nhánh thứ nhất chứng minh so sánh sau khi bỏ khoảng trắng, nhánh thứ hai chứng minh không bỏ qua giá xung đột:

```python
    def test_normalized_key_and_conflict(self):
        duplicate = {"sku": " BOOK-01 ", "name": " Sổ mẫu ", "price_vnd": "25000"}
        sample = replace(GOOD, rows=GOOD.rows + (duplicate,), reported_count=3)
        report = validate(sample)
        self.assertEqual(report.decision, "ACCEPT")
        self.assertEqual(len(report.records), 2)
        self.assertEqual(report.metrics["exact_duplicates"], 1)
        self.assertEqual(report.metrics["conflicting_duplicates"], 0)

        changed = dict(duplicate, price_vnd="26000")
        conflict = replace(sample, rows=GOOD.rows + (changed,))
        blocked = validate(conflict)
        self.assertEqual(blocked.decision, "BLOCK")
        self.assertEqual(blocked.records, [])
        self.assertEqual(blocked.metrics["conflicting_duplicates"], 1)
        self.assertIn("CONFLICTING_DUPLICATE:3", blocked.errors)
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `valid_rows` không thể dùng trực tiếp làm số dòng được công bố?
2. `unique_keys > 0` có bảo đảm `decision == "ACCEPT"` không? Giải thích tình huống có thể bác bỏ.
3. `ACCEPT_EMPTY` xác nhận điều gì và chưa cấp quyền cho thao tác nào ở bước lưu?
4. Đổi thứ tự cột khác gì với lặp lại một tên cột khi adapter ánh xạ theo tên?
5. Vì sao kiểm thử hàm `validate` đạt hết vẫn chưa chứng minh adapter HTML lấy đúng danh mục?
6. Vì sao không nên tự bỏ mọi ký tự không phải chữ số khỏi giá trước khi kiểm tra?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `valid_rows` đếm các dòng qua kiểm tra hình dạng và giá trị, kể cả trùng hoàn toàn hoặc trùng xung đột. Số dòng được công bố còn phụ thuộc loại trùng và quyết định toàn lô; chỉ đọc `records` sau khi kiểm tra quyết định.
2. Không. Khóa hợp lệ của dòng đầu vẫn được giữ trong bộ đếm khi một dòng sau cùng khóa có giá khác, nhưng báo cáo là `BLOCK` và không có dòng xuất bản. Bộ đếm phục vụ chẩn đoán, không thay quyết định công bố.
3. Nó xác nhận bản chụp rỗng phù hợp hợp đồng và chính sách chấp nhận rỗng của cổng kiểm tra. Nó chưa tự cho phép xóa dữ liệu cũ; bước lưu phải có chính sách riêng về thay thế danh mục.
4. Thứ tự đổi vẫn có cùng tập tên và số cột nên không phá hợp đồng của adapter theo tên. Cột lặp làm hình dạng nguồn khác hợp đồng, vì vậy cần cả kiểm tra tập tên và độ dài để chặn.
5. Các kiểm thử đó chỉ kiểm tra xử lý `Snapshot` đã được khai báo đúng trong bộ nhớ. Adapter còn có thể đọc sai vùng hoặc che tên cột; cần kiểm thử riêng bằng HTML fixture có kết quả kỳ vọng độc lập.
6. Phép xóa đó có thể biến số âm hoặc giá có phần thập phân thành số nguyên mang nghĩa khác. Hãy báo lỗi định dạng theo hợp đồng, hoặc xây bộ phân tích định dạng mới và kiểm thử trước khi chấp nhận thay đổi.

</details>

## Checklist nghiệm thu

- [ ] Fixture là dữ liệu bất hoạt do nhóm kiểm soát; luồng kiểm thử không mở mạng, trình duyệt thật hay nguồn bên ngoài.
- [ ] Adapter cung cấp bằng chứng thực về số vùng, trạng thái, tên trường và số dòng khai báo; không tự điền giá trị để vượt kiểm tra.
- [ ] Sai số vùng hoặc trạng thái chưa `ready` đều trả `BLOCK` trước bước lưu.
- [ ] Thiếu, thừa, lặp hoặc đổi tên cột bị chặn; chỉ đổi thứ tự cột vẫn qua khi ánh xạ theo tên.
- [ ] Có ca riêng cho thiếu khóa, `None`, chuỗi trắng, sai kiểu và định dạng giá sai; không bù giá thiếu bằng 0.
- [ ] Khóa được chuẩn hóa đúng hợp đồng; trùng hoàn toàn giữ một dòng và cảnh báo, trùng xung đột chặn toàn lô.
- [ ] Số lượng nguồn được so với số dòng thô trước loại trùng, không so với số dòng duy nhất.
- [ ] Rỗng chỉ được chấp nhận khi nguồn đúng, sẵn sàng, chính sách cho phép và đủ bằng chứng rỗng; ca thiếu dấu hiệu bị chặn.
- [ ] Mọi nhánh `BLOCK` trả `records=[]` và ứng dụng không thay dữ liệu đã công bố.
- [ ] `ACCEPT_EMPTY` đi qua chính sách rỗng riêng; không suy ra yêu cầu xóa từ danh sách rỗng.
- [ ] Bộ kiểm thử đối chiếu quyết định, mã lỗi, số đếm và dữ liệu đầu ra; kiểm thử adapter không dùng chính đầu ra hiện tại làm đáp án tự động.
- [ ] Báo cáo chỉ giữ chẩn đoán tối thiểu, không chứa cookie, thông tin nhạy cảm hoặc toàn bộ trang; tỷ lệ với 0 dòng thô được ghi là không áp dụng.

## Kết luận

Cổng chất lượng phải kiểm tra cả ý nghĩa dữ liệu lẫn bằng chứng rằng bộ trích xuất vẫn đọc đúng nguồn mẫu. Khóa nghiệp vụ giúp nhận diện trùng; hợp đồng trường giúp phân biệt lỗi dòng với đổi cấu trúc; bằng chứng rỗng giúp tránh biến lỗi thu thập thành thành công giả. Quan trọng nhất, phát hiện lỗi phải làm thay đổi quyết định công bố, không chỉ tạo thêm một dòng cảnh báo rồi vẫn ghi dữ liệu sai vào ứng dụng.

## Tài liệu tham khảo

- [Python: `dataclasses`](https://docs.python.org/3/library/dataclasses.html): Tra cứu cách biểu diễn `Snapshot`/`Report`, sao chép fixture bằng `replace` và chuyển báo cáo thành từ điển bằng `asdict`.
- [Python: kiểu ánh xạ `dict`](https://docs.python.org/3/library/stdtypes.html#mapping-types-dict): Tra cứu cách truy xuất theo khóa, so sánh từ điển và kiểm tra thành viên để tách nhận diện khóa nghiệp vụ khỏi so sánh nội dung bản ghi.
- [Python: `re`](https://docs.python.org/3/library/re.html): Tra cứu `fullmatch` và biểu thức chính quy dùng kiểm tra toàn bộ mã hàng, giá theo hợp đồng, thay vì chỉ khớp một phần chuỗi.
- [Python: `unittest`](https://docs.python.org/3/library/unittest.html): Tra cứu `TestCase`, các phép xác nhận và `subTest` để kiểm thử riêng các nhánh trùng, thiếu trường, rỗng và thay đổi cấu trúc bằng fixture ngoại tuyến.
