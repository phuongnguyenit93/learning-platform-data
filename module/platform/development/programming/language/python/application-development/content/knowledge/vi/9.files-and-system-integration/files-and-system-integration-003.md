# Xử lý JSON, CSV và tệp cấu hình có cấu trúc

> **Trọng tâm bài học:** Xây dựng ranh giới nhập/xuất JSON, CSV và cấu hình TOML có hợp đồng rõ ràng, từ giải mã đến xác minh dữ liệu và công bố kết quả. **Nguyên tắc cốt lõi:** Chỉ đưa dữ liệu đã hợp lệ vào ứng dụng và chỉ thay thế đầu ra sau khi toàn bộ lần nhập thành công; phân tích được cú pháp không có nghĩa là dữ liệu đã an toàn hoặc đúng nghiệp vụ.

## Mục tiêu học tập

- Phân biệt lỗi truy cập/giải mã, lỗi cú pháp và lỗi hợp đồng để báo đúng nguyên nhân cho người dùng.
- Thiết kế bộ đọc JSON từ chối khóa trùng, số đặc biệt và trường sai kiểu theo hợp đồng danh mục.
- Xử lý CSV có BOM, dấu nháy, dấu phẩy và xuống dòng trong ô mà vẫn bảo toàn SKU dạng chuỗi.
- Áp dụng thứ tự ưu tiên cấu hình TOML, biến môi trường và CLI, đồng thời xác minh kiểu và đường dẫn.
- Kiểm chứng luồng nhập toàn bộ hoặc không nhập gì, ghi JSON qua tệp tạm và bảo toàn đầu ra cũ khi đầu vào lỗi.

Ứng dụng Python thường trao đổi dữ liệu bằng tệp: một lệnh CLI nhập danh mục từ CSV, một dịch vụ web nhận tài liệu JSON, một tác vụ nền đọc thông số kết nối từ TOML. Việc mở và phân tích được tệp mới chỉ giải quyết phần cú pháp. Để dùng trong ứng dụng thật, ta còn phải xác minh cấu trúc, chuyển kiểu đúng, báo lỗi có ngữ cảnh và tránh làm hỏng dữ liệu khi ghi.

Bài học sử dụng Python 3.11 trở lên để có sẵn `tomllib`. Các ví dụ dùng thư viện chuẩn, trừ phần minh họa YAML được ghi rõ. Mục tiêu là xây dựng một ranh giới nhập/xuất có thể dùng lại trong CLI, API hoặc worker nền, không gắn logic nghiệp vụ vào một framework cụ thể.

## 1. Chọn định dạng theo hợp đồng dữ liệu

| Định dạng | Phù hợp khi | Điểm cần thỏa thuận |
| --- | --- | --- |
| JSON | Trao đổi dữ liệu có đối tượng, danh sách, giá trị lồng nhau; lưu kết quả xử lý | Kiểu trường, khóa bắt buộc, phiên bản cấu trúc, giới hạn kích thước |
| CSV | Nhập/xuất dữ liệu dạng bảng; giao tiếp với phần mềm bảng tính | Dấu phân cách, encoding, tên và thứ tự cột, biểu diễn ô rỗng, đơn vị |
| TOML | Cấu hình do con người chỉnh sửa, có nhóm và kiểu dữ liệu rõ | Tên nhóm, đường dẫn tương đối, nguồn ghi đè, trường được phép |
| YAML | Hệ sinh thái hoặc công cụ triển khai đã chọn YAML | Bộ phân tích an toàn, kiểu ngầm định, giới hạn tài nguyên |

Không nên suy ra hợp đồng chỉ từ phần mở rộng. Hai tệp `.csv` có thể khác nhau về dấu phân cách và dấu thập phân; hai tài liệu JSON đều hợp lệ nhưng không cùng ý nghĩa. Ví dụ, `{"items": []}` khác với `[]` dù cùng biểu diễn một tập rỗng đối với người đọc.

Một hợp đồng nhập danh mục có thể quy định:

- Encoding UTF-8; riêng CSV chấp nhận BOM UTF-8 ở đầu tệp.
- Cột CSV chính xác là `sku,name,price_vnd`, theo đúng thứ tự.
- `sku` là chuỗi định danh, giữ nguyên số 0 ở đầu; `name` không rỗng.
- `price_vnd` là số nguyên đồng không âm, không có dấu phân cách hàng nghìn.
- SKU không trùng nhau trong một lần nhập; lỗi ở bất kỳ hàng nào khiến cả lần nhập bị từ chối.
- JSON kết quả có `schema_version` và `items`; số phiên bản được kiểm tra khi đọc lại.

Những quy ước này nên xuất hiện trong tài liệu giao tiếp và trong kiểm thử, không chỉ nằm trong trí nhớ người viết chương trình.

## 2. Tách ba lớp xử lý

```mermaid
flowchart TD
    A["Byte trong tệp"] --> B["Giải mã theo encoding đã công bố"]
    B --> C["Văn bản"]
    C --> D["Phân tích JSON, CSV hoặc TOML"]
    D --> E["Cấu trúc Python thô"]
    E --> F{"Đúng trường, kiểu, giới hạn và nghiệp vụ?"}
    F -->|Có| G["Dữ liệu ứng dụng đã hợp lệ"]
    G --> H["Xử lý và tạo đầu ra tạm"]
    H --> I["Công bố bằng thay thế tệp"]
    B -->|Lỗi giải mã| J["Báo lỗi có ngữ cảnh; giữ đầu ra cũ"]
    D -->|Lỗi cú pháp| J
    F -->|Không| J
```

Ba lớp có các nhóm lỗi khác nhau:

1. **Lỗi truy cập/giải mã:** tệp không tồn tại, thiếu quyền, UTF-8 không hợp lệ.
2. **Lỗi cú pháp định dạng:** dấu ngoặc JSON thiếu, dấu nháy CSV sai, TOML không phân tích được.
3. **Lỗi hợp đồng:** JSON thiếu `items`, CSV có giá âm, cấu hình dùng khóa viết sai.

Đừng bắt toàn bộ bằng `except Exception: return []`. Cách đó biến tệp hỏng thành dữ liệu rỗng hợp lệ, khiến tác vụ sau có thể xóa hoặc thay thế dữ liệu đang đúng. Hàm đọc nên trả dữ liệu hợp lệ hoặc phát sinh lỗi rõ ràng. Lớp ngoài cùng quyết định hiển thị thông báo CLI, trả lỗi HTTP hay ghi trạng thái thất bại cho tác vụ nền.

Các ví dụ dưới đây dùng một ngoại lệ chung cho lỗi dữ liệu đầu vào:

```python
class DataFileError(ValueError):
    """Tệp đọc được nhưng không đáp ứng định dạng/hợp đồng đã công bố."""
```

Các lỗi I/O như `PermissionError` vẫn có thể được giữ nguyên cho lớp ứng dụng xử lý. Không cần chuyển mọi nguyên nhân thành một thông báo mơ hồ.

## 3. Đọc JSON: cú pháp hợp lệ chưa đủ

### 3.1. Ánh xạ kiểu và encoding

```python
import json
from pathlib import Path

path = Path("catalog.json")
with path.open("r", encoding="utf-8") as stream:
    document = json.load(stream)
```

`json.load()` đọc từ đối tượng tệp; `json.loads()` phân tích một chuỗi hoặc dữ liệu byte đã có. Tương tự, `dump()` ghi vào tệp, còn `dumps()` tạo chuỗi.

| JSON | Python khi đọc mặc định |
| --- | --- |
| object | `dict` |
| array | `list` |
| string | `str` |
| integer number | `int` |
| non-integer number | `float` |
| true / false | `True` / `False` |
| null | `None` |

Khóa đối tượng JSON là chuỗi. Nếu dùng khóa số trong `dict` rồi ghi JSON, đọc lại sẽ không còn cùng kiểu khóa. `datetime`, `Path`, `Decimal` và `set` cũng không tự trở thành JSON theo một hợp đồng nghiệp vụ thống nhất. Hãy chuyển chúng có chủ đích, chẳng hạn thời gian thành chuỗi ISO 8601 có múi giờ, đường dẫn thành chuỗi, tiền thành số nguyên theo đơn vị nhỏ nhất hoặc chuỗi thập phân đã thỏa thuận.

Không dùng `default=str` để né mọi lỗi tuần tự hóa: nó có thể âm thầm biến cả kiểu dữ liệu ngoài dự kiến thành chuỗi.

### 3.2. Từ chối khóa trùng và số không thuộc chuẩn JSON

Bộ giải mã mặc định của Python chấp nhận một số trường hợp ứng dụng có thể không muốn: khóa trùng thường giữ giá trị cuối, còn `NaN` và `Infinity` được chấp nhận dù không thuộc chuẩn JSON. Với cấu hình hay dữ liệu trao đổi cần nghiêm ngặt, nên từ chối chúng tại ranh giới đọc.

```python
import json
from pathlib import Path


class DataFileError(ValueError):
    pass


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DataFileError(f"Khóa JSON bị lặp: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise DataFileError(f"Giá trị số JSON không được chấp nhận: {value}")


def read_json(path: Path, *, max_bytes: int = 2_000_000):
    if max_bytes <= 0:
        raise ValueError("max_bytes phải dương")
    # Đọc tối đa giới hạn + 1 byte để không nạp toàn bộ tệp quá lớn.
    with path.open("rb") as stream:
        raw = stream.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise DataFileError(f"{path.name}: vượt giới hạn {max_bytes} byte")

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DataFileError(f"{path.name}: dữ liệu không phải UTF-8 hợp lệ") from exc

    try:
        return json.loads(
            text,
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
        )
    except json.JSONDecodeError as exc:
        raise DataFileError(
            f"{path.name}:{exc.lineno}:{exc.colno}: {exc.msg}"
        ) from exc
```

Hợp đồng ví dụ này không chấp nhận BOM trong JSON. Nếu nguồn nhập thực tế quy định cho phép BOM UTF-8, có thể giải mã bằng `utf-8-sig`; hãy công bố và kiểm thử quyết định đó thay vì thử nhiều encoding đến khi đọc được.

Giới hạn byte không thay thế giới hạn độ sâu, số phần tử hoặc thời gian xử lý. Với dữ liệu từ nguồn không tin cậy, cần thêm giới hạn ở tầng tiếp nhận và tầng thực thi. `parse_constant` từ chối các token đặc biệt, nhưng một số rất lớn dạng `1e999` vẫn có thể trở thành số thực vô hạn. Nếu trường là số thực, phải kiểm tra thêm `math.isfinite()` và miền giá trị, hoặc chọn cách biểu diễn khác.

### 3.3. Kiểm tra cấu trúc riêng khỏi thao tác đọc

Giả sử JSON danh mục có dạng:

```json
{
  "schema_version": 1,
  "items": [
    {"sku": "0007", "name": "Sổ tay", "price_vnd": 35000}
  ]
}
```

Hàm sau chỉ kiểm tra dữ liệu Python, vì vậy có thể dùng cho tệp hoặc cho nội dung nhận qua API:

```python
def validate_catalog(document):
    if type(document) is not dict:
        raise DataFileError("Gốc JSON phải là object")
    if set(document) != {"schema_version", "items"}:
        raise DataFileError("Gốc JSON phải có đúng schema_version và items")
    if type(document["schema_version"]) is not int:
        raise DataFileError("schema_version phải là số nguyên")
    if document["schema_version"] != 1:
        raise DataFileError("Phiên bản danh mục chưa được hỗ trợ")

    items = document["items"]
    if type(items) is not list or len(items) > 10_000:
        raise DataFileError("items phải là danh sách tối đa 10.000 phần tử")

    seen = set()
    for index, item in enumerate(items, start=1):
        label = f"items[{index - 1}]"
        if type(item) is not dict:
            raise DataFileError(f"{label}: phải là object")
        if set(item) != {"sku", "name", "price_vnd"}:
            raise DataFileError(f"{label}: sai bộ trường")
        for key in ("sku", "name"):
            value = item[key]
            if not isinstance(value, str) or not value.strip():
                raise DataFileError(f"{label}.{key}: phải là chuỗi không rỗng")
            if value != value.strip():
                raise DataFileError(f"{label}.{key}: không có khoảng trắng thừa ở hai đầu")
        if len(item["sku"]) > 64 or len(item["name"]) > 200:
            raise DataFileError(f"{label}: chuỗi vượt độ dài cho phép")
        price = item["price_vnd"]
        if type(price) is not int or not 0 <= price <= 1_000_000_000:
            raise DataFileError(f"{label}.price_vnd: phải là số nguyên trong miền cho phép")
        if item["sku"] in seen:
            raise DataFileError(f"{label}: SKU bị lặp")
        seen.add(item["sku"])
    return document
```

Dùng `type(price) is int` ở đây là có chủ ý: trong Python, `bool` là lớp con của `int`, nhưng `true` không phải giá tiền hợp lệ. Việc từ chối khóa lạ cũng là một lựa chọn hợp đồng, giúp phát hiện lỗi gõ sai. Một API công khai cần tương thích tiến có thể cho phép một số trường bổ sung; khi đó phải xác định rõ chính sách, không vô tình thay đổi nó trong quá trình refactor.

## 4. CSV: dữ liệu bảng không đồng nghĩa với chuỗi tách bằng dấu phẩy

Một ô CSV có thể chứa dấu phẩy, dấu nháy kép và ký tự xuống dòng. Vì vậy, `line.split(",")` không phải bộ đọc CSV đúng.

```csv
sku,name,price_vnd
0007,"Sổ tay, bìa cứng",35000
0012,"Túi giấy ""Xanh""",5000
```

Hai dấu nháy kép liên tiếp bên trong ô có nháy được dùng để biểu diễn một dấu nháy kép trong giá trị. Hãy để `csv` xử lý các quy tắc đó.

### 4.1. Đọc tuần tự và kiểm tra header

Hàm dưới đây dùng lại `DataFileError` và `validate_catalog` ở trên. Nó nạp tối đa 10.000 bản ghi để thực hiện chính sách nhập toàn bộ hoặc không nhập gì.

```python
import csv
from pathlib import Path


def read_catalog_csv(path: Path):
    columns = ["sku", "name", "price_vnd"]
    items = []
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, delimiter=",", strict=True)
            if reader.fieldnames != columns:
                raise DataFileError(
                    f"{path.name}: header phải là {','.join(columns)}"
                )

            for record_number, row in enumerate(reader, start=1):
                location = (
                    f"{path.name}, bản ghi {record_number}, "
                    f"kết thúc ở dòng vật lý {reader.line_num}"
                )
                if record_number > 10_000:
                    raise DataFileError(f"{location}: quá 10.000 bản ghi")
                # DictReader gom ô thừa vào khóa None; ô thiếu có giá trị None.
                if None in row or any(value is None for value in row.values()):
                    raise DataFileError(f"{location}: thừa hoặc thiếu ô")

                sku = row["sku"].strip()
                name = row["name"].strip()
                raw_price = row["price_vnd"].strip()
                if not raw_price or any(ch not in "0123456789" for ch in raw_price):
                    raise DataFileError(f"{location}: price_vnd phải chỉ gồm chữ số 0-9")
                if len(raw_price) > 10:
                    raise DataFileError(f"{location}: price_vnd vượt độ dài cho phép")
                items.append({
                    "sku": sku,
                    "name": name,
                    "price_vnd": int(raw_price),
                })
    except UnicodeDecodeError as exc:
        raise DataFileError(f"{path.name}: CSV không phải UTF-8 hợp lệ") from exc
    except csv.Error as exc:
        raise DataFileError(f"{path.name}: cú pháp CSV không hợp lệ: {exc}") from exc

    return validate_catalog({"schema_version": 1, "items": items})
```

Các quyết định quan trọng:

- `newline=""` để mô-đun `csv` tự xử lý xuống dòng, kể cả xuống dòng bên trong ô. Khi ghi cũng dùng tham số này.
- `utf-8-sig` chấp nhận cả UTF-8 có và không có BOM, tránh việc tên cột đầu thành `\ufeffsku`.
- Header được so khớp nguyên danh sách, nên header lặp, sai thứ tự, thiếu hoặc thừa cột đều bị từ chối trước khi dữ liệu bị ghi đè vào `dict`.
- Chuỗi được `strip()` theo chính sách nhập CSV; SKU vẫn là chuỗi nên `0007` không biến thành `7`.
- Một bản ghi CSV có thể trải qua nhiều dòng vật lý. `reader.line_num` không phải số thứ tự bản ghi, vì vậy thông báo lỗi phân biệt hai khái niệm.
- `strict=True` hỗ trợ phát hiện lỗi cú pháp CSV, không thay thế kiểm tra số cột và kiểu dữ liệu.

CSV rỗng không có header là lỗi. CSV chỉ có header tạo danh mục rỗng và được chấp nhận trong ví dụ. Nếu danh mục rỗng có nguy cơ khiến hệ thống xóa dữ liệu hiện có, lớp nghiệp vụ phải yêu cầu thêm điều kiện trước khi thay thế.

Với đầu vào từ người dùng, nên chặn kích thước tải lên, số dòng và kích thước trường ở tầng tiếp nhận. `csv.field_size_limit()` điều chỉnh giới hạn trường của bộ phân tích, nhưng là thiết lập dùng chung trong tiến trình; không đổi nó tùy tiện trong từng request của máy chủ nhiều luồng. Không chỉ dựa vào kiểm tra kích thước qua `stat()` rồi cho rằng tệp không thể thay đổi sau đó.

### 4.2. Dấu phân cách, ô rỗng và số thập phân

Nếu bên gửi sử dụng dấu chấm phẩy, cấu hình `delimiter=";"` rõ ràng. `csv.Sniffer` có thể hỗ trợ khám phá nguồn lạ, nhưng suy đoán trên mẫu ngắn không đủ làm hợp đồng sản xuất.

Đừng tự coi mọi ô rỗng là `None`. Với dữ liệu nghiệp vụ, có thể cần phân biệt:

- Trường không được cung cấp.
- Chuỗi rỗng có chủ ý.
- Giá trị chưa biết.
- Giá trị số bằng 0.

CSV không có biểu diễn `null` chuẩn dùng chung. Nếu cần phân biệt, phải thống nhất một quy ước và cách escape giá trị trùng với ký hiệu đó. Khi ghi, `csv.writer` biến `None` thành ô rỗng, nên phép ghi rồi đọc lại mặc định không bảo toàn sự phân biệt này.

Với tiền có phần lẻ, dùng `Decimal` từ chuỗi, không tạo qua `float`:

```python
from decimal import Decimal, InvalidOperation


def parse_amount(text: str) -> Decimal:
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise DataFileError("Số tiền không hợp lệ") from exc
    if not amount.is_finite() or not Decimal("0") <= amount <= Decimal("1000000"):
        raise DataFileError("Số tiền ngoài miền cho phép")
    if amount.as_tuple().exponent < -2:
        raise DataFileError("Số tiền được phép tối đa hai chữ số thập phân")
    return amount
```

Hàm này kiểm tra giá trị sau khi bỏ qua các chi tiết trình bày của chuỗi. Nếu hợp đồng chỉ cho phép dạng như `12.50`, không cho ký pháp mũ hoặc khoảng trắng, cần kiểm tra thêm mẫu chuỗi trước khi tạo `Decimal`. Việc làm tròn cũng phải là quyết định nghiệp vụ rõ ràng, không phải hệ quả vô tình của ép kiểu.

### 4.3. Ghi CSV và nguy cơ công thức bảng tính

```python
import csv


def write_catalog_csv(path, items):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=["sku", "name", "price_vnd"],
            extrasaction="raise",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(items)
```

Hàm trên minh họa tuần tự hóa, nhưng mở trực tiếp với `"w"` sẽ cắt tệp cũ ngay. Với đầu ra quan trọng, áp dụng kỹ thuật tệp tạm và thay thế ở phần sau.

Quoting CSV chỉ bảo vệ cấu trúc CSV, không vô hiệu hóa công thức của Excel hay phần mềm bảng tính. Chuỗi không tin cậy bắt đầu bằng `=`, `+`, `-`, `@` hoặc một số ký tự điều khiển có thể bị diễn giải thành công thức tùy công cụ. Nếu tệp phục vụ người mở bằng bảng tính, cần chính sách xuất riêng: kiểm tra công cụ đích, xuất ô kiểu văn bản bằng định dạng phù hợp, hoặc trung hòa giá trị theo quy ước đã kiểm thử. Thêm dấu nháy đơn có thể hữu ích trong một luồng cụ thể nhưng làm thay đổi dữ liệu và không phải bảo đảm phổ quát.

Nên tách **CSV trao đổi máy-máy** cần giữ nguyên dữ liệu khỏi **bản xuất dành cho bảng tính** có yêu cầu bảo vệ người mở. Không âm thầm sửa dữ liệu gốc để phục vụ cả hai mục đích.

## 5. Ghi JSON an toàn bằng thay thế tệp

Ghi thẳng vào tệp đích có thể để lại nửa tài liệu khi tiến trình lỗi. Một cách thông dụng là ghi đầy đủ vào tệp tạm cùng thư mục, đóng tệp rồi thay thế tệp đích.

```python
import json
import os
import tempfile
from pathlib import Path


def atomic_write_json(path: Path, document) -> None:
    # Kiểm tra khả năng tuần tự hóa trước khi tạo tệp tạm.
    payload = json.dumps(
        document,
        ensure_ascii=False,
        allow_nan=False,
        indent=2,
        sort_keys=True,
    ) + "\n"

    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
```

Thư mục cha phải tồn tại; hàm không tự tạo thư mục ngoài ý muốn. `ensure_ascii=False` giúp tiếng Việt dễ đọc, `allow_nan=False` ngăn ghi các giá trị số đặc biệt không thuộc chuẩn JSON. `sort_keys=True` và thụt lề giúp dễ so sánh thay đổi, nhưng không phải chuẩn ký số hay biểu diễn JSON chính tắc.

Cần hiểu đúng phạm vi bảo đảm:

- Tệp tạm cùng thư mục giúp tránh di chuyển qua hai filesystem. Trên filesystem hỗ trợ thay thế nguyên tử, người đọc nhìn thấy bản cũ hoặc bản mới thay vì bản đang ghi dở.
- `flush()` đẩy bộ đệm Python; `fsync()` yêu cầu đồng bộ nội dung tệp. Bảo đảm tồn tại sau sự cố mất điện còn phụ thuộc hệ điều hành/filesystem và có thể cần đồng bộ thư mục cha theo nền tảng.
- Thay thế nguyên tử **không** giải quyết hai tiến trình cùng đọc-sửa-ghi: tiến trình ghi sau vẫn có thể làm mất cập nhật của tiến trình trước. Khi có nhiều writer, dùng khóa thích hợp, một writer duy nhất hoặc cơ sở dữ liệu có giao dịch.
- Quyền truy cập và metadata của tệp mới không nhất thiết giống tệp bị thay thế. Tệp cấu hình chứa bí mật cần chính sách quyền riêng, không chỉ kỹ thuật ghi nguyên tử.
- Đường dẫn đầu ra phải đến từ nguồn tin cậy hoặc được kiểm tra trong phạm vi thư mục cho phép. Ghi nguyên tử không tự ngăn đường dẫn vượt thư mục hay rủi ro liên kết tượng trưng.

Không nối nhiều lần `json.dump()` vào cùng tệp rồi coi đó là một tài liệu JSON hợp lệ. Nếu cần xử lý luồng nhiều bản ghi, có thể chọn JSON Lines: mỗi dòng là một giá trị JSON hoàn chỉnh, không thụt lề qua nhiều dòng. Đây là hợp đồng khác với một mảng JSON và phải được công bố riêng.

## 6. Cấu hình TOML: đọc, xác minh và nạp một lần

### 6.1. Cấu hình có kiểu không có nghĩa là cấu hình đã đúng

Ví dụ tệp `app.toml`:

```toml
[app]
data_dir = "data"
batch_size = 500
log_level = "INFO"
```

`tomllib` phân tích TOML thành các giá trị Python nhưng không biết `batch_size` có được phép âm hay không. Mô hình cấu hình nên nhận dữ liệu thô ở lúc khởi động, xác minh rồi trả về một đối tượng mà các phần còn lại của chương trình có thể tin cậy.

Ví dụ sau là một khối độc lập, dùng Python 3.11 trở lên:

```python
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Mapping


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    batch_size: int
    log_level: str


def parse_batch_size(value: str) -> int:
    if not value or len(value) > 4 or any(ch not in "0123456789" for ch in value):
        raise ConfigError("APP_BATCH_SIZE phải là chuỗi chữ số")
    result = int(value)
    if not 1 <= result <= 5000:
        raise ConfigError("APP_BATCH_SIZE phải trong khoảng 1..5000")
    return result


def load_settings(
    config_path: Path,
    *,
    env: Mapping[str, str] | None = None,
    cli_batch_size: int | None = None,
) -> Settings:
    environment = os.environ if env is None else env
    config_path = config_path.resolve()
    try:
        # tomllib.load nhận tệp nhị phân, không phải tệp text.
        with config_path.open("rb") as stream:
            raw = tomllib.load(stream)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{config_path.name}: TOML không hợp lệ") from exc

    if set(raw) != {"app"} or type(raw["app"]) is not dict:
        raise ConfigError("Cấu hình phải có đúng bảng [app]")
    section = raw["app"]
    unknown = set(section) - {"data_dir", "batch_size", "log_level"}
    if unknown:
        raise ConfigError(f"Khóa cấu hình chưa được hỗ trợ: {', '.join(sorted(unknown))}")

    data_dir = section.get("data_dir", "data")
    batch_size = section.get("batch_size", 500)
    log_level = section.get("log_level", "INFO")

    # Kiểm tra từng nguồn trước khi cho phép nguồn khác ghi đè.
    if not isinstance(data_dir, str) or not data_dir.strip():
        raise ConfigError("app.data_dir phải là chuỗi đường dẫn không rỗng")
    if type(batch_size) is not int or not 1 <= batch_size <= 5000:
        raise ConfigError("app.batch_size phải là số nguyên trong khoảng 1..5000")
    levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    if not isinstance(log_level, str) or log_level not in levels:
        raise ConfigError("app.log_level không được hỗ trợ")

    if "APP_DATA_DIR" in environment:
        data_dir = environment["APP_DATA_DIR"]
        if not data_dir.strip():
            raise ConfigError("APP_DATA_DIR không được rỗng")
    if "APP_BATCH_SIZE" in environment:
        batch_size = parse_batch_size(environment["APP_BATCH_SIZE"])
    if "APP_LOG_LEVEL" in environment:
        log_level = environment["APP_LOG_LEVEL"].upper()
        if not isinstance(log_level, str) or log_level not in levels:
            raise ConfigError("APP_LOG_LEVEL không được hỗ trợ")

    if cli_batch_size is not None:
        if type(cli_batch_size) is not int or not 1 <= cli_batch_size <= 5000:
            raise ConfigError("--batch-size phải là số nguyên trong khoảng 1..5000")
        batch_size = cli_batch_size

    resolved_dir = Path(data_dir).expanduser()
    if not resolved_dir.is_absolute():
        resolved_dir = config_path.parent / resolved_dir
    return Settings(
        data_dir=resolved_dir.resolve(),
        batch_size=batch_size,
        log_level=log_level,
    )
```

Thứ tự ưu tiên trong ví dụ là:

```text
Giá trị mặc định < tệp TOML < biến môi trường < tham số CLI được truyền rõ ràng
```

Với `argparse`, đặt mặc định của `--batch-size` là `None` để phân biệt “không truyền” với “người dùng yêu cầu một giá trị”. Không dùng `cli_value or file_value`, vì cách đó đánh đồng `0`, chuỗi rỗng và thiếu giá trị.

Ví dụ chọn kiểm tra giá trị trong tệp ngay cả khi có biến môi trường sẽ ghi đè nó, nhằm phát hiện cấu hình sai sớm. Một chính sách khác là chỉ kiểm tra cấu hình sau khi hợp nhất; cả hai đều có thể dùng được nếu được công bố và kiểm thử. Với cấu hình lồng nhau, cần quy tắc hợp nhất theo từng trường, không mặc định `dict.update()` sẽ hợp nhất sâu.

### 6.2. Tránh các bẫy cấu hình thường gặp

**Đường dẫn tương đối:** ví dụ luôn giải theo thư mục chứa `app.toml`, kể cả đường dẫn lấy từ biến môi trường. Điều này giúp CLI, worker và dịch vụ có cùng kết quả khi thư mục làm việc khác nhau. Nếu muốn biến môi trường giải theo thư mục làm việc, phải nói rõ. `Path.resolve()` chuẩn hóa đường dẫn, không kiểm tra quyền, không tạo thư mục và không chứng minh đường dẫn nằm trong vùng được phép.

**Boolean từ biến môi trường:** `bool("false")` là `True` vì chuỗi không rỗng. Dùng ánh xạ cho phép rõ ràng như `{"true": True, "false": False}` sau khi chuẩn hóa chữ hoa/thường và từ chối giá trị khác.

**Không tự nội suy bí mật:** `tomllib` không tự thay `${DATABASE_URL}` bằng biến môi trường. Nếu cần tham chiếu môi trường, triển khai một quy tắc giới hạn, tránh diễn giải biểu thức tùy ý. Không dùng `eval()` cho cấu hình.

**Không giấu lỗi bằng mặc định:** trong ví dụ, thiếu tệp phát sinh `FileNotFoundError`; không tự chạy với mặc định. Một ứng dụng có thể cho phép thiếu tệp tùy chọn, nhưng phải phân biệt nó với tệp có tồn tại mà sai cú pháp.

**Không dùng đường dẫn triển khai cố định:** tệp cấu hình của người vận hành không nên được ghi vào thư mục package đã cài. Thư mục đó có thể chỉ đọc, thay đổi khi nâng cấp hoặc có nhiều phiên bản cùng tồn tại. CLI nên nhận `--config`; dịch vụ nên có vị trí cấu hình được khai báo trong môi trường triển khai.

**Không đọc lại cho mỗi bản ghi:** cấu hình thường được nạp và xác minh khi khởi động. CLI truyền `Settings` vào hàm xử lý; ứng dụng WSGI/ASGI có thể nạp trong bước khởi tạo của từng tiến trình. Nếu cần tải lại nóng, hãy nạp và xác minh bản mới trước rồi mới thay thế cấu hình đang dùng; không để một nửa hệ thống dùng cấu hình chưa hợp lệ.

`tomllib` chỉ đọc TOML, không có API ghi. Nếu cần công cụ chỉnh cấu hình đồng thời giữ chú thích và trình bày, chọn một thư viện chuyên xử lý tài liệu TOML và kiểm thử round-trip. Không chuyển qua JSON chỉ vì bộ ghi có sẵn nếu điều đó làm mất trải nghiệm chỉnh sửa mà người vận hành cần.

### 6.3. Khi dự án bắt buộc YAML hoặc JSON làm cấu hình

JSON không có cú pháp chú thích chuẩn. Đừng tự xóa mọi phần sau `//`, vì đó có thể là một phần của URL hoặc chuỗi hợp lệ. Dùng định dạng có chú thích nếu thực sự cần, hoặc chọn bộ phân tích mở rộng và công bố rõ rằng tệp không còn là JSON chuẩn.

Với YAML và PyYAML, dùng bộ nạp an toàn thay vì nạp các đối tượng Python tùy ý:

```python
# Cần cài và quản lý phụ thuộc PyYAML trong dự án.
import yaml

with open("app.yaml", "r", encoding="utf-8") as stream:
    raw = yaml.safe_load(stream)

if not isinstance(raw, dict):
    raise ValueError("Gốc cấu hình YAML phải là mapping")
```

`safe_load()` không phải bộ kiểm tra schema hay giới hạn tài nguyên toàn diện. Vẫn phải kiểm tra kiểu trường, khóa lạ, độ lớn tài liệu và chính sách khóa trùng của bộ phân tích. Một số cách viết giá trị có thể được YAML diễn giải thành kiểu khác với điều người sửa mong đợi; dùng dấu nháy cho chuỗi cần giữ nguyên và kiểm tra kết quả. Không lựa chọn YAML chỉ để tránh viết phần kiểm tra hợp đồng.

## 7. Sản phẩm mẫu: CLI nhập danh mục đầu-cuối

**Bối cảnh:** Một cửa hàng nhận CSV từ bộ phận danh mục và cần tạo JSON cho tác vụ nền. Đầu vào là `input.csv` UTF-8, dấu phân cách phẩy, có nội dung sau; thư mục hiện tại cho phép ghi và chỉ có một tiến trình xuất danh mục tại một thời điểm.

```csv
sku,name,price_vnd
0007,"Sổ tay, bìa cứng",35000
0012,Bút xanh,6000
```

**Lắp sản phẩm chạy được:** Tạo `catalog_io.py` bằng cách ghép nguyên các khối định nghĩa ở mục 3.2, 3.3, 4.1 và 5 theo thứ tự đó: `DataFileError`, `unique_object`, `reject_constant`, `read_json`, `validate_catalog`, `read_catalog_csv`, `atomic_write_json`, cùng các import đi kèm. Các import lặp có thể gộp lại; không chép đoạn mở `catalog.json` minh họa ở mục 3.1 vào phần chạy khi import. Bộ đọc không có thao tác I/O ở cấp mô-đun nên CLI và kiểm thử đều có thể import an toàn. Lưu khối hoàn chỉnh sau thành `catalog_cli.py` trong cùng thư mục:

```python
import argparse
import sys
from pathlib import Path
from catalog_io import DataFileError, read_catalog_csv, atomic_write_json


def main(argv=None):
    parser = argparse.ArgumentParser(description="Chuyển CSV danh mục thành JSON")
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.source.resolve() == args.destination.resolve():
            raise DataFileError("Tệp nguồn và tệp đích phải khác nhau")
        document = read_catalog_csv(args.source)
        atomic_write_json(args.destination, document)
    except (OSError, DataFileError) as exc:
        print(f"Không thể nhập danh mục: {exc}", file=sys.stderr)
        return 1
    print(f"Đã ghi {len(document['items'])} mặt hàng")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Điểm chạy ví dụ:

```bash
python -m catalog_cli input.csv output.json
```

Kết quả thành công là mã thoát `0`, dòng `Đã ghi 2 mặt hàng` trên stdout và toàn bộ `output.json` sau. Bộ ghi sắp khóa nên thứ tự khóa có thể khác thứ tự trong CSV, nhưng thứ tự mặt hàng được giữ nguyên.

```json
{
  "items": [
    {
      "name": "Sổ tay, bìa cứng",
      "price_vnd": 35000,
      "sku": "0007"
    },
    {
      "name": "Bút xanh",
      "price_vnd": 6000,
      "sku": "0012"
    }
  ],
  "schema_version": 1
}
```

**Phân tích thiết kế:**

1. `read_catalog_csv()` xác minh toàn bộ rồi mới trả kết quả, vì hợp đồng không cho phép nhập một nửa danh mục. Việc đổi từ CLI sang API không làm thay đổi quy tắc này.
2. `sku` được giữ dưới dạng chuỗi và giá được kiểm tra trước khi chuyển sang số nguyên, vì định danh `0007` và giá trị tiền có yêu cầu bảo toàn khác nhau.
3. Lớp CLI chỉ xử lý tham số, mã thoát và thông báo; các hàm dữ liệu không tự in lỗi. Nhờ vậy cùng bộ đọc dùng được trong kiểm thử và worker nền.
4. `atomic_write_json()` tạo toàn bộ payload rồi ghi tệp tạm cùng thư mục, giúp không công bố tài liệu JSON ghi dở. Thiết kế này vẫn giả định một writer và không thay thế cơ chế khóa.

**Nhánh ngoại lệ và biên:** Đổi giá của bản ghi thứ hai thành `abc`: CLI trả `1`, stderr nêu `price_vnd` và vị trí bản ghi, không in thông báo thành công; nếu `output.json` đã tồn tại thì byte của nó phải giữ nguyên vì hàm ghi chưa được gọi. Nếu nguồn và đích trùng đường dẫn đã resolve, CLI từ chối trước khi đọc. Nếu CSV chỉ có header, kết quả hợp lệ là `{"schema_version": 1, "items": []}` theo hợp đồng bài này; hệ thống có rủi ro xóa danh mục cần thêm bước duyệt riêng trước khi áp dụng danh mục rỗng.

Lệnh thay thế `output.json` nếu đã tồn tại, nên hành vi này cần ghi trong hướng dẫn sử dụng. Một công cụ tương tác có thể yêu cầu `--overwrite`; tác vụ tự động nên có chính sách đầu ra rõ ràng để không bị treo chờ hỏi.

Khi đưa cùng luồng vào hệ thống lớn hơn:

- **API:** chặn kích thước yêu cầu trước khi phân tích, không coi tên tệp upload là đường dẫn máy chủ, chuyển lỗi dữ liệu thành phản hồi khách hàng phù hợp và không trả traceback nội bộ.
- **Tác vụ nền:** lưu mã lần nhập, trạng thái thành công/thất bại và số bản ghi; chỉ công bố đầu ra sau khi hoàn tất. Thử lại phải có chính sách tránh nhập trùng.
- **Cơ sở dữ liệu:** parse và xác minh trước, sau đó ghi trong giao dịch phù hợp. Không ghi từng hàng vào dữ liệu chính rồi mới phát hiện hàng cuối sai nếu hợp đồng là tất cả hoặc không có gì.
- **Máy chủ ASGI:** việc đọc tệp đồng bộ và phân tích khối dữ liệu lớn có thể chặn event loop. Chuyển công việc chặn sang luồng/tác vụ phù hợp và áp dụng giới hạn tài nguyên, thay vì đổi mọi hàm thành `async def` mà không thay cách thực thi.
- **Nhiều tiến trình WSGI/ASGI:** mỗi tiến trình có bộ nhớ và cấu hình riêng. Thay một biến trong một worker không cập nhật tự động các worker khác.

Không ghi toàn bộ cấu hình hoặc bản ghi lỗi vào log. Mật khẩu, token, chuỗi kết nối và dữ liệu cá nhân có thể đi cùng đầu vào. Ưu tiên tên trường, vị trí bản ghi và mã lỗi; nếu cần hiển thị giá trị, phải có chính sách che và giới hạn độ dài.

## 8. Kiểm thử hành vi ở ranh giới tệp

Kiểm thử nên xác minh cả dữ liệu đúng lẫn cách thất bại, đặc biệt là việc tệp đích cũ không bị thay đổi khi đầu vào không hợp lệ.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| JSON có tiếng Việt và SKU `0007` | Đọc/ghi giữ nguyên chuỗi |
| JSON thiếu ngoặc | Lỗi có vị trí dòng/cột |
| JSON có khóa trùng hoặc token `NaN` | Bị từ chối khi đọc |
| `price_vnd` là `true`, `"35000"` hoặc số âm trong JSON | Bị từ chối bởi hợp đồng |
| CSV chứa dấu phẩy, dấu nháy, xuống dòng trong ô | Được đọc thành đúng một trường/bản ghi |
| CSV có BOM, header đúng | Được chấp nhận |
| CSV có header trùng, thừa ô hoặc thiếu ô | Bị từ chối |
| CSV có SKU trùng | Bị từ chối trước khi ghi kết quả |
| TOML dùng khóa `batchsize` thay vì `batch_size` | Báo khóa chưa hỗ trợ |
| Biến môi trường ghi đè tệp, CLI ghi đè môi trường | Đúng thứ tự ưu tiên đã công bố |
| Chạy từ thư mục làm việc khác | Đường dẫn tương đối vẫn giải theo tệp cấu hình |
| Không ghi được thư mục đích | Trả lỗi I/O, không thông báo thành công |

Ví dụ kiểm thử dùng `unittest` và thư mục tạm, giả sử đã tách các hàm dữ liệu vào `catalog_io.py`:

```python
import tempfile
import unittest
from pathlib import Path
from catalog_io import (
    DataFileError,
    atomic_write_json,
    read_catalog_csv,
    read_json,
    validate_catalog,
)


class CatalogFilesTests(unittest.TestCase):
    def test_round_trip_keeps_unicode_and_sku(self):
        document = {
            "schema_version": 1,
            "items": [{"sku": "0007", "name": "Sổ tay", "price_vnd": 35000}],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.json"
            atomic_write_json(path, document)
            self.assertEqual(validate_catalog(read_json(path)), document)

    def test_csv_quotes_and_bom(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as stream:
                stream.write('sku,name,price_vnd\n0007,"Sổ tay, bìa cứng",35000\n')
            document = read_catalog_csv(path)
            self.assertEqual(document["items"][0]["sku"], "0007")
            self.assertEqual(document["items"][0]["name"], "Sổ tay, bìa cứng")

    def test_failed_import_keeps_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "bad.csv"
            target = Path(directory) / "catalog.json"
            source.write_text("sku,name,price_vnd\n0007,Sổ tay,-1\n", encoding="utf-8")
            original = b'{"old": true}\n'
            target.write_bytes(original)
            with self.assertRaises(DataFileError):
                document = read_catalog_csv(source)
                atomic_write_json(target, document)
            self.assertEqual(target.read_bytes(), original)

    def test_duplicate_json_keys_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.json"
            path.write_text('{"items": [], "items": [1]}', encoding="utf-8")
            with self.assertRaises(DataFileError):
                read_json(path)


if __name__ == "__main__":
    unittest.main()
```

Kiểm thử round-trip chỉ chứng minh bộ đọc và bộ ghi đồng ý với nhau, chưa chứng minh tương thích với hệ thống khác. Cần thêm một số tệp mẫu đã biết kết quả từ đối tác hoặc công cụ đích. Với cấu hình, truyền `env={}` khi kiểm thử mặc định để môi trường thật của máy chạy kiểm thử không làm thay đổi kết quả.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng `json.loads()` thành công rồi coi `price_vnd: true` là giá hợp lệ | Bộ phân tích chỉ kiểm tra cú pháp; `bool` còn là lớp con của `int`, nên kiểm tra bằng `isinstance(price, int)` dễ lọt dữ liệu sai | Chạy `validate_catalog()` sau khi đọc; dùng `type(price) is int` và miền `0..1_000_000_000` trước khi xử lý |
| Tách dòng CSV bằng `split(",")`, tên `Sổ tay, bìa cứng` bị thành hai ô | Dấu phẩy và xuống dòng được phép nằm trong ô có nháy; dữ liệu lệch cột hoặc bản ghi bị cắt | Dùng `csv.DictReader` với `newline=""`, kiểm tra header và thừa/thiếu ô; xác nhận tên đọc lại đúng cả dấu phẩy |
| Header đầu thành `\ufeffsku` hoặc SKU `0007` thành số `7` | BOM bị coi là nội dung; ép toàn bộ cột thành số làm mất định danh | Đọc CSV bằng `utf-8-sig`; giữ `sku` là chuỗi, chỉ chuyển `price_vnd` sau kiểm tra chữ số |
| JSON có hai khóa `items` nhưng không báo lỗi | Bộ đọc mặc định giữ giá trị cuối; dữ liệu trước có thể bị che hoặc ghi đè âm thầm | Truyền `object_pairs_hook=unique_object` khi đọc; không chỉ kiểm tra trùng sau khi đã tạo `dict` |
| Tệp đích rỗng hoặc chỉ có nửa JSON khi nhập thất bại | Mở đích bằng `"w"` trước khi xác minh làm cắt dữ liệu cũ ngay; lỗi sau đó không khôi phục được | Parse và validate toàn bộ trước, tạo payload rồi ghi tệp tạm cùng thư mục và `os.replace()`; kiểm thử byte đầu ra cũ khi đầu vào sai |
| `bool("false")` bật tính năng hoặc `cli_value or file_value` âm thầm bỏ qua giá trị `0` | Truthiness không phải quy tắc chuyển kiểu hay kiểm tra sự hiện diện | Ánh xạ chuỗi boolean theo tập cho phép; phân biệt CLI không truyền bằng `None`, sau đó kiểm tra miền để từ chối `0` nếu không hợp lệ |
| Cùng cấu hình nhưng dịch vụ chạy ở thư mục khác lại đọc sai dữ liệu | Đường dẫn tương đối bị giải theo working directory thay vì nơi đặt cấu hình | Resolve tệp cấu hình trước, ghép `config_path.parent / data_dir` khi đường dẫn chưa tuyệt đối; thêm ca đổi working directory |

## Bài thực hành

Các bài 1–3 là nhiệm vụ độc lập, có thể dùng các hàm đã trình bày mà không cần hoàn thành bài trước. Bài 4 tổng hợp các ranh giới dữ liệu và cấu hình thành CLI vận hành được.

### Bài 1. Phân biệt JSON đúng cú pháp với đúng hợp đồng

Cho ba tệp UTF-8 độc lập:

```json
{"schema_version": 1, "items": [{"sku": "0007", "name": "Sổ tay", "price_vnd": 35000}]}
```

```json
{"schema_version": 1, "items": [{"sku": "0007", "name": "Sổ tay", "price_vnd": true}]}
```

```json
{"schema_version": 1, "items": [], "items": []}
```

Viết ba kiểm thử cho luồng `validate_catalog(read_json(path))`. Đầu ra cần có: tệp nào được chấp nhận, tệp nào phát sinh `DataFileError`, lỗi xảy ra ở lớp phân tích hay lớp hợp đồng; với tệp hợp lệ, xác nhận SKU còn nguyên `0007` và giá có kiểu `int` thực sự.

### Bài 2. Đọc CSV có bản ghi nhiều dòng và phát hiện ô thừa

Tệp A UTF-8 có BOM chứa:

```csv
sku,name,price_vnd
0008,"Sổ tay,
bìa mềm",12000
```

Tệp B độc lập không có BOM chứa:

```csv
sku,name,price_vnd
0009,Bút đỏ,6000,ghi chú
```

Dùng `read_catalog_csv()` và viết kiểm thử: A tạo đúng một mặt hàng, `name` chứa một ký tự xuống dòng và `price_vnd` bằng `12000`; B bị từ chối vì thừa ô. Ghi rõ vì sao bản ghi đầu của A kết thúc ở dòng vật lý thứ 3 mà vẫn là bản ghi số 1. Không sửa dữ liệu trước bằng cách xóa dấu nháy hoặc xuống dòng.

### Bài 3. Xác định cấu hình hiệu lực và lỗi bị ghi đè

Trong một môi trường POSIX giả định, `/work/catalog/app.toml` có `[app]` với `data_dir = "data"`, `batch_size = 2`, `log_level = "INFO"`. Truyền trực tiếp `env={"APP_BATCH_SIZE": "1", "APP_LOG_LEVEL": "debug"}` để không phụ thuộc môi trường máy. Xét độc lập ba lượt gọi `load_settings()`:

1. Không truyền `cli_batch_size`.
2. Truyền `cli_batch_size=3`.
3. Đổi riêng `batch_size` trong TOML thành chuỗi `"hai"`, giữ env trên và truyền `cli_batch_size=3`.

Đầu ra cần có: `Settings` hiệu lực cho hai lượt đầu, lỗi và thời điểm dừng cho lượt cuối; nêu việc chuyển working directory sang `/tmp` có làm đổi `data_dir` hay không. Không cần tạo đường dẫn POSIX đó để giải bài trên giấy.

### Bài 4. Nhập danh mục có thể vận hành

Tạo một CLI nhập danh mục từ CSV, lấy đường dẫn thư mục dữ liệu và kích thước lô từ TOML theo mô hình trên. Không cần dịch vụ web hay cơ sở dữ liệu để hoàn thành bài.

#### Đầu vào

Tệp cấu hình:

```toml
[app]
data_dir = "data"
batch_size = 2
log_level = "INFO"
```

Tệp CSV:

```csv
sku,name,price_vnd
0007,"Sổ tay, bìa cứng",35000
0012,Bút xanh,6000
0013,Túi giấy,5000
```

#### Yêu cầu

1. Nhận `--config`, đường dẫn CSV và tên JSON đầu ra từ CLI. Giải đường dẫn dữ liệu tương đối theo thư mục cấu hình.
2. Áp dụng đúng thứ tự mặc định, TOML, môi trường và CLI; lỗi cấu hình phải được phát hiện trước khi nhập.
3. Xác minh cả ba bản ghi trước khi thay thế đầu ra. Dùng `batch_size` để chia các phần việc sau khi đã xác minh, không hiểu lầm rằng lô đầu được phép công bố trước khi biết lô sau đúng.
4. Lưu JSON với `schema_version = 1`, UTF-8 dễ đọc và chính sách ghi không để lại nửa tài liệu.
5. Thêm kiểm thử CSV sai giá, SKU trùng, cột thừa, tên có dấu phẩy và cấu hình sai kiểu.
6. Chạy lại với cùng đầu vào phải tạo cùng dữ liệu nghiệp vụ; nêu rõ công cụ có thay thế đầu ra cũ hay không.

Đầu ra bàn giao là mã CLI, các kiểm thử ở yêu cầu 5 và JSON ba mặt hàng; kèm kết quả khi giá hàng cuối đổi thành `abc`. Tên JSON đầu ra chỉ được là tên tệp đơn có đuôi `.json`, không nhận đường dẫn tuyệt đối hoặc thành phần thư mục; tệp được đặt trong `Settings.data_dir`. Đây là giới hạn giao diện, không phải cơ chế chống mọi tấn công filesystem; thư mục dữ liệu phải do ứng dụng kiểm soát và không cho nguồn không tin cậy tạo symlink tùy ý.

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–4</summary>

### Bài 1

- Tệp thứ nhất qua cả hai hàm; `document["items"][0]["sku"] == "0007"` và `type(document["items"][0]["price_vnd"]) is int` đều đúng. SKU không bị ép kiểu vì hợp đồng coi đó là định danh.
- Tệp thứ hai qua `read_json()` vì `true` là token JSON hợp lệ, nhưng `validate_catalog()` phát sinh `DataFileError` tại `items[0].price_vnd`. `type(True) is int` là sai nên boolean không lọt thành giá tiền.
- Tệp thứ ba phát sinh `DataFileError` ngay trong `read_json()` qua `unique_object()`. Hai giá trị giống nhau vẫn là vi phạm chính sách khóa trùng; nếu đợi tới sau khi tạo `dict` thì bằng chứng trùng đã mất.

### Bài 2

A cho `{"schema_version": 1, "items": [{"sku": "0008", "name": "Sổ tay,\nbìa mềm", "price_vnd": 12000}]}`. `utf-8-sig` bỏ BOM ở đầu và bộ đọc CSV giữ dấu phẩy, xuống dòng trong ô có nháy. `reader.line_num` đếm cả header và dòng vật lý nên bằng `3`, trong khi `enumerate(reader, start=1)` mới đếm được một bản ghi dữ liệu. B phát sinh `DataFileError` với thông báo thừa hoặc thiếu ô tại bản ghi 1, dòng vật lý 2: ô `ghi chú` được `DictReader` gom vào khóa `None`, không được âm thầm bỏ qua.

### Bài 3

| Lượt | Kết quả | Vì sao |
| --- | --- | --- |
| 1 | `data_dir=Path("/work/catalog/data")`, `batch_size=1`, `log_level="DEBUG"` | Env ghi đè TOML; mức log được chuẩn hóa chữ hoa |
| 2 | Cùng thư mục và log, `batch_size=3` | Giá trị CLI được truyền rõ ràng có ưu tiên cao hơn env |
| 3 | `ConfigError` cho `app.batch_size`, không có `Settings` trả về | Chính sách kiểm tra nguồn TOML trước khi áp dụng ghi đè bắt được chuỗi `"hai"`; CLI hợp lệ không che lỗi cấu hình |

Đổi working directory sang `/tmp` không đổi thư mục dữ liệu vì đường dẫn cấu hình là tuyệt đối và `data_dir` được giải theo thư mục của tệp đó. Trong kiểm thử thật, dùng thư mục tạm và vẫn kiểm tra cùng quan hệ cha/con, không phụ thuộc `/work` có tồn tại.

### Bài 4

Đặt khối cấu hình độc lập của mục 6.1 vào `settings_io.py`; tái sử dụng `catalog_io.py` ở sản phẩm mẫu. CLI cần thêm `--config` kiểu `Path`, `--batch-size` kiểu `int` có mặc định `None`, đường dẫn CSV và tên đầu ra. Luồng đúng là:

1. Gọi `load_settings(config_path, cli_batch_size=args.batch_size)` trước khi đọc CSV, bắt cả `ConfigError` cùng lỗi dữ liệu/I/O ở lớp CLI. Đặt `None` giúp phân biệt tham số vắng mặt với giá trị sai như `0`.
2. Kiểm tra tên đầu ra: không rỗng, không chứa `/` hoặc dấu gạch chéo ngược, `Path(name).is_absolute()` là sai và `Path(name).suffix == ".json"`. Tạo thư mục dữ liệu do ứng dụng quản lý bằng `mkdir(parents=True, exist_ok=True)`, ghép `destination = settings.data_dir / name`; từ chối nếu nguồn và đích resolve thành cùng đường dẫn. Kiểm tra trước nhằm tránh ghi nhầm nguồn, không thay thế kiểm soát quyền thư mục.
3. Gọi `read_catalog_csv(source)` đúng một lần để xác minh toàn bộ; chia `document["items"]` theo bước `settings.batch_size` chỉ sau khi hàm trả về thành công. Không gọi bộ ghi trong vòng chia lô, vì như vậy có thể công bố danh mục thiếu hoặc ghi đè từng phần.
4. Sau các phần xử lý hợp lệ, gọi `atomic_write_json(destination, document)` một lần. Trả `0` và thông báo số mặt hàng chỉ sau khi thay thế hoàn tất; nếu lỗi, ghi stderr và trả `1`.
5. Mỗi kiểm thử tạo tệp và môi trường riêng, truyền `env={}` hoặc env cụ thể vào kiểm thử cấu hình. Ca giá sai/SKU trùng/cột thừa phải từ chối; tên có dấu phẩy phải được giữ nguyên; `batch_size = "hai"` phải gây `ConfigError`. Với ca từ chối trước khi ghi, so byte đích trước/sau thay vì chỉ kiểm tra ngoại lệ.

Tự đối chiếu sản phẩm:

- Có ba mặt hàng, SKU giữ nguyên `0007`, `0012`, `0013`; giá vẫn là số nguyên.
- Với `batch_size = 2`, các phần xử lý có lần lượt hai và một mặt hàng; đây không phải hai lần công bố danh mục độc lập.
- Đặt `APP_BATCH_SIZE=1` làm kích thước lô hiệu lực là 1, trừ khi CLI truyền giá trị ghi đè.
- Nếu sửa giá hàng cuối thành `abc`, lệnh thất bại và tệp JSON cũ không thay đổi.
- Nếu chuyển thư mục làm việc rồi chạy lại với cùng tệp cấu hình, thư mục dữ liệu đã giải không đổi.

JSON chứa `schema_version` bằng `1` và ba phần tử lần lượt là `{"sku":"0007","name":"Sổ tay, bìa cứng","price_vnd":35000}`, `{"sku":"0012","name":"Bút xanh","price_vnd":6000}`, `{"sku":"0013","name":"Túi giấy","price_vnd":5000}`. Với cùng dữ liệu đầu vào và cấu hình, bộ ghi sắp khóa tạo nội dung ổn định và thay thế tệp cũ; không nối thêm ba phần tử mỗi lần chạy. Khi giá cuối là `abc`, toàn bộ lần nhập bị từ chối trước bước công bố, dù hai bản ghi đầu đúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao JSON đúng cú pháp vẫn chưa đủ để tạo dữ liệu ứng dụng hợp lệ?
2. `json.load()` và `json.loads()` nhận loại đầu vào nào? Tại sao không nên dùng `default=str` cho mọi kiểu không hỗ trợ?
3. Vì sao `newline=""` và `utf-8-sig` giải quyết hai vấn đề khác nhau khi đọc CSV?
4. Quoting một ô CSV bắt đầu bằng `=` có bảo đảm người mở bảng tính không chạy công thức không?
5. Thay thế tệp nguyên tử khác với chống mất cập nhật giữa nhiều writer và bền vững sau mất điện như thế nào?
6. Nếu CLI không truyền `--batch-size`, vì sao mặc định `None` phù hợp hơn một số mặc định như `500`?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. Bộ phân tích không biết khóa bắt buộc, phiên bản schema, miền giá hoặc tính duy nhất của SKU. Phải xác minh dữ liệu Python sau parse, ví dụ từ chối `true` ở `price_vnd`, để các phần sau không phải tự đoán hợp đồng.
2. `load()` nhận đối tượng tệp hỗ trợ đọc; `loads()` nhận chuỗi, `bytes` hoặc `bytearray` đã có. `default=str` có thể che kiểu ngoài dự kiến và tạo biểu diễn không thống nhất; chuyển kiểu có chủ đích giúp người nhận diễn giải đúng dữ liệu.
3. `newline=""` để `csv` kiểm soát quy tắc xuống dòng, nhất là xuống dòng trong ô có nháy. `utf-8-sig` xử lý BOM ở đầu luồng giải mã; dùng một tham số không thay thế được chức năng của tham số kia.
4. Không. Quoting chỉ giữ ranh giới ô theo cú pháp CSV; phần mềm bảng tính có thể tiếp tục diễn giải giá trị ô thành công thức. Cần chính sách xuất dành riêng cho công cụ đích và kiểm thử, không tự sửa dữ liệu trao đổi máy-máy.
5. Nguyên tử nhằm tránh người đọc thấy tệp đang ghi dở trên filesystem hỗ trợ; hai writer vẫn có thể ghi đè cập nhật nhau nên cần khóa hoặc giao dịch. Bền vững sau mất điện còn tùy đồng bộ tệp, thư mục và nền tảng, không thể suy ra chỉ từ `os.replace()`.
6. `None` biểu diễn rõ sự vắng mặt nên TOML/env giữ được ưu tiên khi người dùng không yêu cầu ghi đè. Nếu mặc định CLI là `500`, chương trình dễ coi đó là lựa chọn chủ động và vô tình ghi đè cấu hình khác.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố encoding, dấu phân cách, bộ cột, đơn vị tiền và chính sách dữ liệu rỗng; tệp mẫu tuân đúng hợp đồng đó.
- [ ] Bộ đọc JSON từ chối khóa trùng và số đặc biệt; validator phát hiện `true` làm giá tiền, khóa lạ và phiên bản chưa hỗ trợ.
- [ ] CSV giữ SKU có số 0 ở đầu, xử lý được BOM, dấu phẩy, dấu nháy và xuống dòng trong ô.
- [ ] Header sai thứ tự, thừa/thiếu ô, SKU trùng và giá sai đều gây lỗi trước khi gọi bộ ghi.
- [ ] TOML được đọc ở chế độ nhị phân; khóa lạ, sai kiểu và giá trị ngoài miền bị từ chối theo chính sách kiểm tra từng nguồn.
- [ ] Kiểm thử ghi nhận đúng ưu tiên TOML < env < CLI; môi trường kiểm thử được truyền rõ để không lấy nhầm env của máy.
- [ ] Đổi working directory không đổi cách giải `data_dir`; CLI từ chối tên đầu ra chứa thành phần đường dẫn và nguồn trùng đích.
- [ ] Đầu vào sai giữ nguyên byte của tệp đích cũ; tệp tạm được đóng và dọn, chỉ thay thế sau khi ghi đầy đủ.
- [ ] Có giới hạn tài nguyên cho nguồn không tin cậy và chính sách một writer/khóa phù hợp; không coi atomic replace là giải pháp chống tranh chấp.
- [ ] Log chỉ nêu trường, vị trí và mã lỗi cần thiết; không in toàn bộ cấu hình hay bản ghi chứa bí mật.

## Kết luận

Một ranh giới tệp tốt luôn gắn bộ phân tích với hợp đồng dữ liệu rõ ràng. Dùng `json`, `csv` và `tomllib` để xử lý đúng cú pháp; kiểm tra cấu trúc, kiểu và quy tắc nghiệp vụ trước khi sử dụng; chọn encoding, đơn vị và chính sách ô rỗng có chủ đích. Khi ghi, tách tạo nội dung khỏi công bố đầu ra, đồng thời phân biệt thay thế nguyên tử với bảo đảm bền vững và kiểm soát nhiều writer. Những nguyên tắc đó giúp cùng một luồng dữ liệu hoạt động tin cậy từ lệnh CLI đến dịch vụ web và tác vụ nền.

## Tài liệu tham khảo

- [Python 3.11 — json](https://docs.python.org/3.11/library/json.html): Tra ánh xạ kiểu, `load`/`loads`, `object_pairs_hook`, `parse_constant` và lựa chọn tuần tự hóa nghiêm ngặt.
- [Python 3.11 — csv](https://docs.python.org/3.11/library/csv.html): Tra `DictReader`, `DictWriter`, `newline`, dialect, giới hạn trường và xử lý ô thừa/thiếu.
- [Python 3.11 — tomllib](https://docs.python.org/3.11/library/tomllib.html): Tra chế độ tệp nhị phân, kiểu dữ liệu sau parse và lỗi giải mã TOML; thư viện này chỉ cung cấp chức năng đọc.
- [Python 3.11 — os](https://docs.python.org/3.11/library/os.html): Tra `replace()` và `fsync()` để đối chiếu phạm vi bảo đảm khi công bố tệp đầu ra.
- [Python 3.11 — tempfile](https://docs.python.org/3.11/library/tempfile.html): Tra `NamedTemporaryFile` và `TemporaryDirectory` cho bộ ghi và kiểm thử tệp tạm.
- [PyYAML — Documentation](https://pyyaml.org/wiki/PyYAMLDocumentation): Tra bộ nạp `safe_load()` và kiểu dữ liệu trả về khi dự án dùng YAML làm cấu hình.
