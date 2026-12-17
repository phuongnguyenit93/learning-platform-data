# Tuần tự hóa dữ liệu cache và quản lý thay đổi cấu trúc

> **Trọng tâm bài học:** Thiết kế hợp đồng cache JSON có phiên bản, kiểm tra kiểu và giới hạn tài nguyên trước khi dùng dữ liệu. **Nguyên tắc cốt lõi:** Chuyển đổi cấu trúc chỉ thay cách biểu diễn, không làm mới tuổi bản chụp; dữ liệu không đạt hợp đồng trở thành cache miss để ứng dụng đọc lại nguồn sự thật.

## Mục tiêu học tập

- Phân biệt tuần tự hóa dữ liệu thuần, phân tích JSON và kiểm tra hợp đồng nghiệp vụ.
- Thiết kế envelope có schema, đơn vị tiền, mốc UTC và giới hạn bytes, độ sâu, số phần tử rõ ràng.
- Áp dụng bộ đọc v1/v2 và bộ ghi v2 mà không dựng đối tượng tùy ý từ nội dung cache.
- Tính hạn hiệu lực còn lại khi đọc hoặc chuyển đổi bản chụp, kể cả thời điểm vừa hết hạn.
- Lập kế hoạch triển khai cuốn chiếu và quay lui dựa trên khả năng đọc/ghi của từng phiên bản ứng dụng.

Một ứng dụng Python có thể ghi cache từ tác vụ nền, đọc cache trong dịch vụ ASGI và làm mới cache qua công cụ dòng lệnh. Những tiến trình này không nhất thiết chạy cùng phiên bản mã nguồn. Vì vậy, dữ liệu cache không chỉ là một đối tượng được giữ lại để dùng nhanh hơn: nó là một hợp đồng trao đổi dữ liệu có vòng đời.

Bài này xây dựng hợp đồng đó bằng dữ liệu thuần, giới hạn tài nguyên rõ ràng và quy tắc chuyển đổi cấu trúc. Tình huống xuyên suốt là danh sách sản phẩm giả lập cho một trang danh mục. Cơ sở dữ liệu vẫn là nguồn sự thật; mất cache chỉ làm phát sinh lần đọc lại. Các ví dụ chỉ dùng dữ liệu tổng hợp trong bộ nhớ, không kết nối máy chủ hay cơ sở dữ liệu.

## 1. Cache lưu giá trị, không lưu môi trường thực thi

Trong tiến trình Python, một sản phẩm có thể là ORM model với quan hệ lazy-load, phương thức, phiên làm việc cơ sở dữ liệu và nhiều thuộc tính nội bộ. Không nên đưa nguyên đối tượng đó vào cache dùng chung.

Luồng hợp lý là:

```mermaid
flowchart TD
    S["Bản ghi nguồn"] --> R["Read model có chọn lọc"]
    R --> W["Kiểm tra hợp đồng trước khi ghi"]
    W --> J["Mã hóa JSON UTF-8 thành bytes"]
    J --> C["Cache lưu một envelope hoàn chỉnh"]
    C --> L["Kiểm tra bytes và độ sâu"]
    L --> P["Phân tích JSON thành dữ liệu thuần"]
    P --> V{"Đúng schema và còn hiệu lực?"}
    V -->|Có| N["Chuẩn hóa v1 hoặc v2 về mô hình nội bộ"]
    N --> A["Trả bản chụp cho ứng dụng"]
    V -->|Không| M["Cache miss"]
    L -->|Vượt giới hạn| M
    P -->|Không phân tích được| M
    M --> S
```

Dữ liệu trình bày, hay read model, chỉ chứa những gì đường đọc cần. Ví dụ: mã sản phẩm, tên, giá và cờ còn hàng. Nó không chứa kết nối, đối tượng request, phiên đăng nhập, hàm hay tên lớp cần nạp động.

Phân biệt ba bước:

- **Tuần tự hóa:** đổi giá trị đã kiểm tra sang biểu diễn có thể lưu hoặc truyền.
- **Giải mã:** chuyển bytes thành cây dữ liệu như `dict`, `list`, `str`, `int`, `bool`.
- **Kiểm tra hợp đồng:** xác nhận cây dữ liệu thực sự mang nghĩa mà ứng dụng chấp nhận.

Phân tích JSON thành công không đồng nghĩa dữ liệu hợp lệ. Một danh sách nơi cần một object, một số tiền âm hoặc một phiên bản chưa được hỗ trợ đều phải bị từ chối ở lớp hợp đồng.

### Chọn định dạng theo nhu cầu

| Lựa chọn | Phù hợp khi | Điều cần quyết định trước |
|---|---|---|
| JSON UTF-8 | Cần dễ quan sát, chia sẻ giữa nhiều dịch vụ/ngôn ngữ, cấu trúc không quá lớn | Kiểu số, thời gian, trường bắt buộc, kích thước, phiên bản |
| Định dạng nhị phân dữ liệu thuần | Đã có nhu cầu đo được về kích thước hoặc chi phí mã hóa | Thư viện, cấu hình chỉ đọc dữ liệu, giới hạn bộ giải mã, cơ chế tương thích |
| Cache đối tượng nội bộ một tiến trình | Đối tượng không vượt ranh giới tiến trình và không cần bền qua khởi động lại | Thời gian sống, khả năng thay đổi đối tượng, đồng bộ truy cập |

Bài này chọn JSON. Không dùng `pickle`, cơ chế dựng lại đối tượng tùy ý hay tên lớp/hàm lấy từ nội dung cache. Việc dùng JSON cũng không thay thế kiểm tra quyền truy cập, bảo vệ kết nối đến cache hoặc cách ly dữ liệu giữa các phạm vi người dùng.

## 2. Đặt nghĩa chính xác cho từng trường

Một hợp đồng tốt cần trả lời được cả câu hỏi về kiểu lẫn câu hỏi về ý nghĩa.

| Trường mẫu | Quy ước |
|---|---|
| `sku` | Chuỗi ASCII gồm chữ hoa, chữ số, `_`, `-`; dài 1–32 ký tự |
| `name` | Chuỗi Unicode không rỗng sau khi bỏ khoảng trắng hai đầu; tối đa 120 mã điểm |
| `price.amount` | Số nguyên không âm, tối đa `1_000_000_000_000` |
| `price.currency` | Chính xác `"VND"`; `amount` ở đây là số đồng, không phải số xu |
| `available` | Boolean thực sự, không nhận `0`, `1` hoặc chuỗi |
| `generated_at`, `expires_at` | Số nguyên giây Unix UTC, không phải mili giây hay thời gian theo múi giờ máy |

Với loại tiền khác, cần định nghĩa đơn vị nhỏ nhất và số chữ số thập phân riêng, không đổi nhãn tiền tệ trên cùng một số rồi coi như đã chuyển đổi tiền. Với `Decimal`, có thể dùng chuỗi thập phân đã chuẩn hóa hoặc số nguyên theo đơn vị đã thống nhất. Không mặc định chuyển tiền sang `float`.

Trong Python, `bool` là lớp con của `int`. Vì vậy, `isinstance(True, int)` trả về đúng nhưng `True` không phải giá tiền hợp lệ. Kiểm tra số nguyên trong ví dụ dùng `type(value) is int` có chủ đích.

Các phân biệt khác cần giữ:

- Trường vắng mặt không tự động có cùng nghĩa với `null`.
- Danh sách rỗng là kết quả hợp lệ và có thể là cache hit.
- `set`, `datetime`, `UUID`, đối tượng ORM cần được ánh xạ sang dữ liệu thuần theo hợp đồng; không để bộ mã hóa tự đoán.
- Không đổi tên trường rồi bỏ qua thay đổi đơn vị, cách làm tròn hoặc ý nghĩa nghiệp vụ của nó.

## 3. Bao dữ liệu bằng một envelope có phiên bản

Một giá trị cache phiên bản 2 có dạng:

```json
{
  "kind": "product-list",
  "schema": 2,
  "generated_at": 1700000000,
  "expires_at": 1700000300,
  "data": {
    "products": [
      {
        "sku": "BOOK-001",
        "name": "Sổ tay mẫu",
        "price": {"amount": 129000, "currency": "VND"},
        "available": true
      }
    ]
  }
}
```

Các mốc thời gian là dữ kiện học tập cố định, không đại diện cho độ mới của sản phẩm ngoài thực tế.

Envelope là object bao ngoài, tách siêu dữ liệu khỏi dữ liệu nghiệp vụ:

- `kind` giúp tránh đọc nhầm loại tài nguyên.
- `schema` chọn bộ kiểm tra và đường chuyển đổi. Đây không phải số phiên bản Python hay phiên bản triển khai.
- `generated_at` xác định tuổi bản chụp theo chính sách của ứng dụng.
- `expires_at` là hạn tuyệt đối; dữ liệu chuyển đổi vẫn giữ hạn này.
- `data` chứa read model, không chứa chỉ dẫn thực thi.

TTL tại máy chủ cache và `expires_at` có vai trò bổ sung nhau. TTL giúp thu hồi tài nguyên và tránh đọc dữ liệu hết hạn theo cơ chế lưu trữ. Kiểm tra `expires_at` ở ứng dụng giữ hợp đồng độ mới khi bytes được chuyển qua lớp cache khác hoặc được đọc sau thao tác sao chép nội bộ. Hai giá trị không phải lý do để kéo dài tuổi dữ liệu mỗi lần đọc.

### Ba loại phiên bản không nên nhập làm một

| Loại | Ví dụ | Dùng để làm gì |
|---|---|---|
| Thế hệ khóa/namespace | `catalog:contract2:scope7:list42` | Tách các nhóm tiến trình không tương thích hoặc thay đổi nghĩa của truy vấn |
| Phiên bản cấu trúc giá trị | `schema: 2` | Chọn cách đọc trường bên trong giá trị |
| Phiên bản dữ liệu nguồn | Số sửa đổi bản ghi, nếu nguồn cung cấp | Phát hiện bản chụp cũ hoặc phục vụ kiểm soát đồng thời |

`contract2` trong ví dụ khóa là nhãn thế hệ hợp đồng của ứng dụng, không bắt buộc luôn bằng `schema`. Nếu dùng khóa gồm phạm vi cửa hàng, bộ lọc, phân trang hoặc ngôn ngữ, phải chuẩn hóa tất cả thành phần ảnh hưởng kết quả. Không đưa bí mật hay thông tin cá nhân trực tiếp vào tên khóa. Kiểm tra quyền vẫn diễn ra độc lập với việc tạo khóa.

## 4. Chọn ngân sách giải mã trước khi viết bộ đọc

Cache có thể chứa giá trị cũ, ghi dang dở từ một phiên bản ứng dụng khác hoặc dữ liệu không đúng hợp đồng. Bộ đọc nên có chi phí hữu hạn và phản ứng dự đoán được, không cố sửa mọi đầu vào.

Các giới hạn trong ví dụ là chính sách minh họa, không phải giá trị mặc định phù hợp cho mọi ứng dụng:

| Giới hạn | Giá trị mẫu | Ý nghĩa |
|---|---:|---|
| Kích thước mỗi giá trị | 16.384 bytes | Kiểm tra trước khi giải mã UTF-8 và JSON |
| Độ sâu container JSON | 8 | Chặn cấu trúc quá sâu trước khi gọi bộ phân tích |
| Số sản phẩm | 50 | Giới hạn công việc kiểm tra nghiệp vụ |
| Độ dài tên | 120 mã điểm Unicode | Giới hạn từng trường; không đồng nghĩa 120 bytes |
| TTL tối đa | 300 giây | Chặn bản chụp có hạn sống ngoài chính sách |
| Số nguyên JSON | Trong khoảng số nguyên an toàn `±(2^53 − 1)` | Hợp đồng chung thuận lợi khi trao đổi với hệ thống dùng số IEEE 754 |

Ở các trường cụ thể, giới hạn còn chặt hơn giới hạn số nguyên JSON chung. Ví dụ giá không âm, TTL nhỏ và mốc thời gian có trần riêng.

Ví dụ không nén dữ liệu, do đó không có tầng giải nén. Nếu bổ sung nén, phải giới hạn riêng kích thước nén, kích thước sau giải nén và chi phí xử lý; giới hạn bytes đầu vào không tự bảo vệ tầng giải nén. Tương tự, giới hạn ở codec diễn ra sau khi cache client đã nhận bytes: ứng dụng vẫn cần giới hạn giá trị khi ghi và ngân sách mạng/bộ nhớ ở lớp client, dịch vụ cache.

## 5. Bộ đọc và bộ ghi tham chiếu bằng thư viện chuẩn

Đoạn mã dưới đây dành cho Python 3.10 trở lên, dùng hoàn toàn thư viện chuẩn. Có thể xem nó như một module codec độc lập với Flask, Django, WSGI, ASGI hoặc cache client cụ thể. Không có truy cập mạng, dữ liệu thực hay thao tác với cơ sở dữ liệu trong mã.

Chính sách được chọn là **đóng tập trường**: object phải có đúng các trường đã công bố. Điều này bắt lỗi sai tên và hợp đồng không khớp, nhưng cũng khiến việc thêm trường cần được triển khai có kế hoạch. Không được vừa kiểm tra chặt như vậy vừa tuyên bố mọi thay đổi thêm trường đều tương thích ngược.

### 5.1. Phân tích bytes thành dữ liệu thuần có giới hạn

```python
import json
import re
from dataclasses import dataclass
from typing import Any

MAX_BYTES = 16_384
MAX_DEPTH = 8
MAX_PRODUCTS = 50
MAX_TTL = 300
MAX_SAFE_INT = 9_007_199_254_740_991
MAX_TIME = 4_102_444_800  # Trần giây Unix do hợp đồng mẫu quy định.
MAX_PRICE = 1_000_000_000_000
SKU_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9_-]{0,31}")


class CacheFormatError(Exception):
    """Giá trị cache không dùng được theo hợp đồng hiện tại."""


class UnsupportedSchema(CacheFormatError):
    """Bộ đọc chưa hỗ trợ phiên bản được khai báo."""


def _check_depth(text: str) -> None:
    # Chỉ đếm container ngoài chuỗi; json.loads kiểm tra cú pháp đầy đủ.
    depth = 0
    in_string = False
    escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > MAX_DEPTH:
                raise CacheFormatError("depth_limit")
        elif char in "]}":
            depth -= 1
            if depth < 0:
                raise CacheFormatError("invalid_container")


def _integer_token(token: str) -> int:
    # Chặn token quá dài trước khi chuyển thành số nguyên Python.
    digits = token[1:] if token.startswith("-") else token
    if len(digits) > 16:
        raise CacheFormatError("integer_token_limit")
    value = int(token)
    if abs(value) > MAX_SAFE_INT:
        raise CacheFormatError("integer_range")
    return value


def _reject_float(token: str) -> Any:
    raise CacheFormatError("decimal_number_not_allowed")


def _reject_constant(token: str) -> Any:
    raise CacheFormatError("non_finite_number_not_allowed")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise CacheFormatError("duplicate_field")
        result[key] = value
    return result


def _decode_json(raw: bytes) -> dict[str, Any]:
    if type(raw) is not bytes:
        raise CacheFormatError("expected_bytes")
    if not 1 <= len(raw) <= MAX_BYTES:
        raise CacheFormatError("byte_limit")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise CacheFormatError("invalid_utf8") from exc

    _check_depth(text)
    try:
        value = json.loads(
            text,
            parse_int=_integer_token,
            parse_float=_reject_float,
            parse_constant=_reject_constant,
            object_pairs_hook=_unique_object,
        )
    except (json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise CacheFormatError("invalid_json") from exc
    if type(value) is not dict:
        raise CacheFormatError("expected_root_object")
    return value
```

`_check_depth` không phải bộ phân tích JSON thay thế: nó chỉ đặt trần độ sâu trước bước phân tích thật. Dấu ngoặc trong chuỗi không làm tăng độ sâu. Giới hạn kích thước được kiểm tra trước vòng quét này nên cả bước quét lẫn dữ liệu gửi vào bộ phân tích đều có trần đầu vào.

Các callback của `json.loads` ở đây chỉ kiểm tra token số hoặc tạo `dict` thông thường. Không callback nào tìm lớp, nạp module hay dựng đối tượng nghiệp vụ theo nội dung cache. Tên trường trùng bị từ chối thay vì âm thầm giữ giá trị cuối. Số thập phân, `NaN` và vô cực không thuộc hợp đồng số nguyên của bài này.

### 5.2. Kiểm tra schema và chuẩn hóa về một mô hình nội bộ

Giả sử phiên bản 1 từng lưu `price_vnd` trực tiếp trong mỗi sản phẩm. Phiên bản 2 chuyển sang object `price` có đơn vị rõ ràng. Bộ đọc hiện tại hỗ trợ cả hai nhưng chỉ trả ra một mô hình nội bộ.

```python
@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    price_vnd: int
    available: bool


@dataclass(frozen=True)
class CachedProducts:
    products: tuple[Product, ...]
    generated_at: int
    expires_at: int
    source_schema: int


def _object(value: Any, fields: set[str]) -> dict[str, Any]:
    if type(value) is not dict or set(value) != fields:
        raise CacheFormatError("object_fields")
    return value


def _integer(value: Any, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise CacheFormatError("integer_field")
    return value


def _text(value: Any, maximum: int) -> str:
    if type(value) is not str or not 1 <= len(value) <= maximum:
        raise CacheFormatError("text_length")
    if not value.strip():
        raise CacheFormatError("blank_text")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise CacheFormatError("invalid_unicode_text") from exc
    return value


def _product_v2(value: Any) -> Product:
    item = _object(value, {"sku", "name", "price", "available"})
    sku = _text(item["sku"], 32)
    if SKU_PATTERN.fullmatch(sku) is None:
        raise CacheFormatError("sku_format")
    name = _text(item["name"], 120)
    price = _object(item["price"], {"amount", "currency"})
    if price["currency"] != "VND":
        raise CacheFormatError("currency")
    amount = _integer(price["amount"], 0, MAX_PRICE)
    if type(item["available"]) is not bool:
        raise CacheFormatError("boolean_field")
    return Product(sku, name, amount, item["available"])


def _migrate_item_v1(value: Any) -> dict[str, Any]:
    old = _object(value, {"sku", "name", "price_vnd", "available"})
    amount = _integer(old["price_vnd"], 0, MAX_PRICE)
    return {
        "sku": old["sku"],
        "name": old["name"],
        "price": {"amount": amount, "currency": "VND"},
        "available": old["available"],
    }


def _products(data: Any, schema: int) -> tuple[Product, ...]:
    obj = _object(data, {"products"})
    items = obj["products"]
    if type(items) is not list or len(items) > MAX_PRODUCTS:
        raise CacheFormatError("product_count")
    normalized = items if schema == 2 else [
        _migrate_item_v1(item) for item in items
    ]
    products = tuple(_product_v2(item) for item in normalized)
    if len({product.sku for product in products}) != len(products):
        raise CacheFormatError("duplicate_sku")
    return products


def _check_clock(now: int) -> None:
    # now do ứng dụng cung cấp, không lấy từ bản ghi cache.
    if type(now) is not int or not 0 <= now <= MAX_TIME:
        raise ValueError("now must be integer Unix seconds within policy")


def decode_products(raw: bytes, *, now: int) -> CachedProducts:
    _check_clock(now)
    envelope = _object(
        _decode_json(raw),
        {"kind", "schema", "generated_at", "expires_at", "data"},
    )
    if envelope["kind"] != "product-list":
        raise CacheFormatError("kind")
    schema = _integer(envelope["schema"], 1, MAX_SAFE_INT)
    if schema not in (1, 2):
        raise UnsupportedSchema("unsupported_schema")
    generated = _integer(envelope["generated_at"], 0, MAX_TIME)
    expires = _integer(envelope["expires_at"], 0, MAX_TIME)
    if not 1 <= expires - generated <= MAX_TTL:
        raise CacheFormatError("ttl_policy")
    if not generated <= now < expires:
        raise CacheFormatError("outside_validity_window")
    products = _products(envelope["data"], schema)
    return CachedProducts(products, generated, expires, schema)


def read_cache_value(raw: bytes | None, *, now: int) -> CachedProducts | None:
    _check_clock(now)
    if raw is None:
        return None
    try:
        return decode_products(raw, now=now)
    except CacheFormatError:
        return None
```

Mô hình đầu ra là dataclass bất biến và tuple, giúp hạn chế sửa nhầm bản chụp sau khi đọc. Type annotation không tự kiểm tra dữ liệu ở thời gian chạy; các hàm kiểm tra ở trên mới thực hiện việc đó.

Có ba điểm đáng chú ý:

1. Bộ đọc không coi mọi phiên bản khác 2 là phiên bản 1. Phiên bản phải nằm trong tập hỗ trợ trước khi gọi `_products`.
2. Chuyển đổi v1 chỉ ánh xạ dữ kiện đã có. Nó không tra cơ sở dữ liệu, không tự chọn tiền tệ từ môi trường và không sửa hạn hết hiệu lực.
3. `None` nghĩa là không dùng được cache. `CachedProducts(products=(), ...)` nghĩa là đã có danh sách rỗng hợp lệ. Khi tích hợp, kiểm tra `is not None`, không kiểm tra độ dài danh sách để quyết định hit/miss.

Mốc thời gian trong tương lai so với `now` bị coi là miss theo chính sách chặt của ví dụ. Hệ thống nhiều máy cần đồng bộ đồng hồ và thống nhất dung sai nếu cho phép lệch. Không thay giây Unix bằng đồng hồ monotonic trong dữ liệu dùng chung: mốc gốc của đồng hồ monotonic không có nghĩa chung giữa các tiến trình/máy. Đồng hồ monotonic vẫn thích hợp để đo khoảng thời gian xử lý trong một tiến trình.

### 5.3. Bộ ghi chỉ phát hành phiên bản hiện tại

```python
def encode_products(
    products: list[Product], *, now: int, ttl: int = 60
) -> bytes:
    _check_clock(now)
    ttl = _integer(ttl, 1, MAX_TTL)
    expires = _integer(now + ttl, 0, MAX_TIME)
    if type(products) is not list or len(products) > MAX_PRODUCTS:
        raise CacheFormatError("product_count")
    items: list[dict[str, Any]] = []
    for product in products:
        if type(product) is not Product:
            raise CacheFormatError("expected_product")
        items.append({
            "sku": product.sku,
            "name": product.name,
            "price": {"amount": product.price_vnd, "currency": "VND"},
            "available": product.available,
        })
    data = {"products": items}
    _products(data, schema=2)  # Kiểm tra trước khi ghi, kể cả trùng SKU.
    envelope = {
        "kind": "product-list",
        "schema": 2,
        "generated_at": now,
        "expires_at": expires,
        "data": data,
    }
    raw = json.dumps(
        envelope,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    if len(raw) > MAX_BYTES:
        raise CacheFormatError("byte_limit")
    return raw
```

Bộ ghi kiểm tra đầu vào của chính ứng dụng, vì annotation của `Product` không ngăn một nơi gọi hàm truyền nhầm kiểu. Bộ mã hóa chỉ tạo ra các trường và kiểu đã biết; người gọi không được đưa tùy ý một cây object vào envelope.

Giới hạn số phần tử và độ dài từng trường hạn chế cây dữ liệu được dựng trước `json.dumps`. Kiểm tra bytes sau mã hóa vẫn cần thiết vì Unicode nhiều byte và ký tự cần escape làm kích thước đầu ra khác tổng độ dài chuỗi Python. Một danh sách hợp lệ từng trường vẫn có thể vượt 16.384 bytes và bị bỏ qua ở bước ghi cache; không cắt bỏ âm thầm một phần sản phẩm.

`ensure_ascii=False` giữ tiếng Việt trong UTF-8; `separators` bỏ khoảng trắng không cần thiết. Các tùy chọn đó không tạo chữ ký, không mã hóa bí mật và không bảo đảm một dạng JSON chuẩn hóa dùng được cho mọi cơ chế băm. Nếu cần khóa từ bộ lọc truy vấn, hãy xây quy tắc chuẩn hóa khóa riêng.

## 6. Sản phẩm mẫu: codec danh mục có chuyển đổi v1 sang v2

**Kịch bản đầu-cuối:** Một tác vụ tạo bản chụp danh mục có một sản phẩm `BOOK-001`, giá 129.000 VND, còn hàng, tại `T0 = 1_700_000_000`. Bộ ghi phát hành bytes v2 với TTL 60 giây; bộ đọc lấy lại cùng giá trị sau 10 giây. Một bản ghi v1 của cùng sản phẩm vẫn được đọc trong cửa sổ chuyển tiếp, nhưng không được kéo dài hạn sống.

**Sản phẩm hoàn chỉnh** là module `catalog_codec.py` gồm các khối Python ở mục 5.1–5.3 theo đúng thứ tự, tiếp theo là hai khối minh họa dưới đây. Các định nghĩa và import đều có trong bài; không cần thư viện ngoài. Các khối mô tả đối chiếu cục bộ với thời gian được tiêm qua tham số, không cần ngủ chờ TTL hoặc mở dịch vụ cache.

### Ghi và đọc phiên bản hiện tại

```python
T0 = 1_700_000_000
sample = [Product("BOOK-001", "Sổ tay mẫu", 129_000, True)]
blob = encode_products(sample, now=T0, ttl=60)
entry = decode_products(blob, now=T0 + 10)

assert entry.products == tuple(sample)
assert entry.source_schema == 2
assert entry.generated_at == T0
assert entry.expires_at == T0 + 60
assert read_cache_value(blob, now=T0 + 60) is None

empty_blob = encode_products([], now=T0, ttl=60)
empty_entry = read_cache_value(empty_blob, now=T0 + 1)
assert empty_entry is not None
assert empty_entry.products == ()
```

Đầu ra mong đợi ở lần đọc đầu là `CachedProducts` chứa đúng một `Product("BOOK-001", "Sổ tay mẫu", 129000, True)`, `source_schema=2`, `generated_at=1700000000`, `expires_at=1700000060`. Các lệnh `assert` không in gì khi các điều kiện đúng. Nhánh biên danh sách rỗng vẫn là hit, còn ở thời điểm đúng bằng `expires_at`, giá trị đã hết hạn. Cửa sổ hợp lệ là nửa mở: `generated_at <= now < expires_at`.

### Đọc phiên bản cũ mà không gia hạn dữ liệu

```python
legacy_document = {
    "kind": "product-list",
    "schema": 1,
    "generated_at": T0,
    "expires_at": T0 + 300,
    "data": {
        "products": [{
            "sku": "BOOK-001",
            "name": "Sổ tay mẫu",
            "price_vnd": 129_000,
            "available": True,
        }]
    },
}
legacy_blob = json.dumps(legacy_document, ensure_ascii=False).encode("utf-8")
legacy_entry = decode_products(legacy_blob, now=T0 + 250)

assert legacy_entry.products == tuple(sample)
assert legacy_entry.source_schema == 1
assert legacy_entry.generated_at == T0
assert legacy_entry.expires_at == T0 + 300
assert legacy_entry.expires_at - (T0 + 250) == 50
```

Chuyển đổi cấu trúc ở lần đọc thứ hai không biến bản chụp 250 giây tuổi thành bản chụp mới. Nếu có chủ trương ghi lại sau chuyển đổi, thời hạn tuyệt đối vẫn phải là `T0 + 300`, tức chỉ còn 50 giây tại thời điểm ví dụ. Không dùng `encode_products(..., now=T0 + 250, ttl=300)` cho chính dữ liệu cũ: thao tác đó sẽ tuyên bố sai tuổi dữ liệu.

Ví dụ chủ động **không ghi lại khi đọc**. Một lần làm mới từ nguồn sự thật mới tạo bản chụp mới qua bộ ghi v2. Cách này giảm số nhánh xử lý và tránh đụng độ với tiến trình vẫn còn ghi v1.

### Phân tích thiết kế của sản phẩm mẫu

1. **Một mô hình nội bộ cho hai schema:** Cả hai lần đọc đều trả cùng tuple sản phẩm, nên mã hiển thị không phải phân nhánh theo cấu trúc giá cũ/mới. `source_schema` được giữ riêng để quan sát quá trình chuyển tiếp.
2. **Đồng hồ truyền từ ngoài vào:** Các mốc `T0 + 10`, `T0 + 60`, `T0 + 250` khiến kết quả xác định được bằng dữ kiện, thay vì phụ thuộc thời gian thực hoặc chờ TTL.
3. **Giữ ranh giới hợp đồng:** Bộ ghi kiểm tra trước khi phát hành v2, bộ đọc kiểm tra lại bytes nhận được. Dataclass bất biến và tuple chỉ được tạo sau kiểm tra, không dùng JSON làm chỉ dẫn nạp lớp hay hàm.
4. **Ngoại lệ là miss có chủ đích:** Hết hạn trả `None`, trong khi danh sách rỗng trả `CachedProducts`. Nhánh v1 giữ nguyên hạn `1700000300`, nên tại `1700000250` chỉ còn 50 giây, không phải một TTL mới 300 giây.

### Ma trận kiểm tra hợp đồng nên bổ sung trong dự án

| Ca kiểm tra | Kết quả mong đợi |
|---|---|
| Danh sách v2 bình thường | Đọc được và không thay đổi giá trị |
| Danh sách v1 bình thường | Chuẩn hóa về mô hình hiện tại, giữ thời gian cũ |
| Danh sách rỗng | Hit hợp lệ, không đọc lại nguồn chỉ vì rỗng |
| Bản chụp vừa hết hạn | Miss và đọc nguồn |
| Phiên bản hợp lệ về kiểu nhưng chưa hỗ trợ | Miss với lý do `unsupported_schema` |
| Thêm một trường ngoài tập trường công bố | Miss theo chính sách đóng tập trường |
| Giá, cờ còn hàng hoặc thời gian không đúng kiểu | Miss, không tự ép kiểu |
| Vượt số sản phẩm, bytes hoặc độ dài trường | Không ghi/không nhận giá trị đó |
| Không có khóa trong cache | Miss thông thường, không tính là lỗi giải mã |

Đối với chuyển đổi, kiểm tra tính thuần: dữ liệu đầu vào không bị sửa và kết quả không phụ thuộc mạng, đồng hồ bên trong hay biến môi trường. Với bộ ghi/bộ đọc, bất biến quan trọng là đọc lại dữ liệu do chính bộ ghi phát hành sẽ cho cùng mô hình tại một thời điểm còn hiệu lực. Đây là tương đương về giá trị, không bắt buộc JSON phải giống từng byte qua mọi lần mã hóa.

## 7. Khi đổi cấu trúc, chọn bỏ cache hay chuyển đổi?

Không phải mọi cache đều đáng được chuyển đổi. Cache có thể tái tạo nhanh thường đơn giản hơn nếu đổi namespace rồi để dữ liệu cũ hết TTL.

| Thay đổi | Lựa chọn thường hợp lý | Điều kiện cần kiểm tra |
|---|---|---|
| Đổi tên trường nhưng giữ nguyên nghĩa | Bộ đọc hỗ trợ cũ và mới trong giai đoạn chuyển tiếp | Ánh xạ đầy đủ, giới hạn giống nhau, không mất dữ kiện |
| Chuyển giá từ số sang object có đơn vị đã biết | Chuyển đổi thuần như ví dụ v1 → v2 | Đơn vị cũ thật sự đã xác định, không cần đoán |
| Thêm dữ kiện bắt buộc chỉ có ở nguồn | Bỏ giá trị cũ và đọc lại nguồn | Không tạo mặc định làm sai nghiệp vụ |
| Thay đổi quyền xem, cách tính hoặc phạm vi truy vấn | Đổi thế hệ khóa và tính lại | Cách ly phiên bản hợp đồng, đánh giá lại chính sách độ mới |
| Thay đổi quá lớn, dữ liệu cũ sắp hết TTL | Không duy trì bộ chuyển đổi dài hạn | Nguồn chịu được làn sóng miss dự kiến |

Ví dụ, nếu v1 chỉ lưu `price` mà không biết đơn vị tiền, bộ chuyển đổi không được mặc định rằng mọi bản ghi đều là VND. Cần đọc lại từ nguồn có nghĩa rõ ràng hoặc làm rõ hợp đồng dữ liệu lịch sử trước khi chuyển đổi.

Mỗi bộ chuyển đổi nên có:

- Phiên bản nguồn và đích rõ ràng.
- Kiểm tra cấu trúc nguồn trước khi truy cập trường.
- Biến đổi tất định, không có tác dụng phụ.
- Kiểm tra lại mô hình đích.
- Giữ nguyên hạn hiệu lực và dữ kiện nguồn còn áp dụng.
- Ngày hoặc điều kiện ngừng hỗ trợ, được theo dõi bằng số liệu đọc thực tế.

Đừng xếp vô hạn các nhánh `if version ...` trong đường xử lý request. Nếu phiên bản rất cũ đã hết cửa sổ tương thích, xử lý như miss có thể tốt hơn bảo trì chuỗi chuyển đổi dài.

## 8. Triển khai cuốn chiếu và quay lui

Tình huống khó thường không phải một lần `json.dumps`, mà là hai phiên bản ứng dụng cùng tồn tại. Tác vụ nền hoặc CLI cũ cũng là một bên ghi, dù đường HTTP đã được cập nhật.

Một ma trận nhỏ làm rõ kế hoạch:

| Bản ứng dụng | Đọc v1 | Đọc v2 | Ghi |
|---|---|---|---|
| A, bản cũ | Có | Không | v1 |
| B, bản cầu nối | Có | Có | v1 |
| C, bản mới | Có | Có | v2 |

Mã tham chiếu trong bài tương ứng với bộ ghi của C. B là một giai đoạn phát hành riêng: bộ đọc đã hiểu v2 nhưng bộ ghi vẫn theo hợp đồng v1. Không cần công bố v2 sớm chỉ để kiểm tra bộ đọc mới.

Với namespace dùng chung, thứ tự triển khai an toàn về tương thích là:

1. Phát hành B tới **tất cả** bên đọc, gồm web worker, tác vụ nền và công cụ vận hành.
2. Xác nhận không còn bên đọc A trong phạm vi dùng chung.
3. Chuyển bên ghi sang C để bắt đầu phát hành v2.
4. Sau khi bên ghi v1 cuối cùng ngừng hoạt động, chờ qua TTL tối đa và khoảng dự phòng cần thiết cho hàng đợi/tác vụ trì hoãn.
5. Dựa trên số liệu, cân nhắc bỏ bộ đọc v1 trong bản phát hành sau.

Nếu không thể đảm bảo mọi bên đọc đều nâng cấp trước, dùng namespace riêng cho nhóm hợp đồng mới. Đổi namespace khiến cache mới ban đầu lạnh; cần giới hạn đồng thời khi làm mới và dự trù tải đọc nguồn. Không xóa hàng loạt khóa chỉ để làm quy trình trông sạch hơn.

### Quay lui phải xét cả dữ liệu đã phát hành

Quay lui từ C về B vẫn đọc được v2 đã ghi. Quay lui thẳng về A trên cùng namespace thì không có bảo đảm đó. Phương án quay lui phải xác định rõ một trong các cách: giữ bộ đọc tương thích, quay về namespace cũ còn dùng được hoặc chấp nhận cache miss trên namespace khác với tải nguồn đã dự trù.

TTL 300 giây không có nghĩa có thể bỏ hỗ trợ v1 sau 300 giây kể từ lúc bắt đầu rollout. Đồng hồ chờ phải bắt đầu khi bên ghi v1 cuối cùng ngừng tạo dữ liệu. Một tác vụ cũ khởi động muộn hoặc một bản quay lui có thể làm điều kiện đó không còn đúng.

## 9. Tích hợp vào đường đọc mà không làm sai độ mới

Với cache-aside, ứng dụng tự đọc cache, rồi đọc nguồn khi miss và tùy chọn ghi lại cache. Codec không chịu trách nhiệm kết nối hay retry.

```text
Nhận yêu cầu đã xác định phạm vi và quyền
  → tạo khóa theo hợp đồng truy vấn
  → đọc bytes từ cache với thời gian chờ hữu hạn
  → giải mã và kiểm tra hợp đồng
      → hợp lệ: dùng bản chụp
      → miss/không hợp lệ: đọc nguồn sự thật
          → dựng read model có giới hạn
          → mã hóa v2
          → ghi cache với TTL còn lại
          → trả kết quả nguồn
```

Khi truy vấn nguồn tốn thời gian, tránh cộng thêm toàn bộ TTL tính từ lúc ghi cache nếu bản chụp đã được xem là bắt đầu già đi trước đó. Một chính sách thận trọng là ghi nhận `generated_at` trước khi truy vấn nguồn, rồi tính TTL còn lại khi chuẩn bị lưu:

```text
generated_at = thời gian bắt đầu đọc nguồn
expires_at = generated_at + TTL được chọn
remaining = expires_at - thời gian ngay trước khi ghi cache

nếu remaining > 0:
    ghi bytes với thời hạn còn lại, không gia hạn mốc expires_at
nếu remaining <= 0:
    bỏ qua ghi cache; kết quả nguồn vẫn có thể được trả theo hợp đồng của nguồn
```

Cách này không tạo ra một giao dịch nhất quán với cơ sở dữ liệu; nó chỉ tránh tuyên bố bản chụp mới hơn thực tế theo chính sách đã chọn. Nếu nguồn cung cấp phiên bản bản ghi hoặc thời điểm snapshot đáng tin cậy, thiết kế có thể dựa vào dữ kiện đó để định nghĩa độ mới chính xác hơn.

Nên ghi envelope như một giá trị hoàn chỉnh qua thao tác lưu có tính nguyên tử của cache backend đã chọn, đồng thời thiết lập hết hạn nếu API hỗ trợ. Không chia `schema`, `data` và thời gian thành các lần ghi độc lập rồi giả định người đọc sẽ luôn thấy cùng một thế hệ.

### Tách lỗi dữ liệu khỏi lỗi hạ tầng

- Khóa không có: miss thông thường.
- Giá trị hết hạn, sai schema hoặc không đạt hợp đồng: miss có phân loại lý do.
- Cache timeout hoặc mất kết nối: xử lý theo chính sách khả dụng và giới hạn chờ, không gắn nhãn là lỗi JSON.
- Lỗi cơ sở dữ liệu: không tự che bằng dữ liệu hết hạn nếu sản phẩm chưa có chính sách trả dữ liệu cũ.
- Lỗi lập trình hoặc đồng hồ ứng dụng không hợp lệ: không bắt bằng một `except Exception` bao toàn bộ đường request.

Trong bộ đọc mẫu, `read_cache_value` chỉ bắt `CacheFormatError`. Đối số `now` không hợp lệ gây `ValueError` thay vì bị giấu thành miss. Mã tích hợp thực tế có thể giữ mã lý do trước khi chuyển lỗi dữ liệu thành miss để phục vụ quan sát.

Nếu một giá trị không dùng được, không nhất thiết xóa khóa ngay từ bên đọc. Một tiến trình khác có thể vừa ghi bản mới sau lần đọc của mình. Bỏ qua giá trị rồi làm mới theo chính sách thường đơn giản hơn; nếu cần xóa có điều kiện, phải dùng khả năng phù hợp của backend và so sánh đúng thế hệ đã đọc.

## 10. Cache và trạng thái có thẩm quyền là hai vấn đề khác nhau

Tuần tự hóa đúng không làm cho một snapshot trở thành nguồn sự thật. Trong ví dụ danh mục, `available=True` chỉ phản ánh bản chụp. Không thể dùng nó làm điều kiện duy nhất để trừ tồn kho hoặc xác nhận đơn hàng.

| Dữ liệu | Có thể làm gì với cache | Điều không nên suy ra |
|---|---|---|
| Danh sách sản phẩm để hiển thị | Chấp nhận độ trễ trong TTL đã thống nhất | Giá và tồn kho chắc chắn còn đúng lúc thanh toán |
| Kết quả tính toán tái tạo được | Bỏ cache khi không tương thích, tính lại | Cache là bản sao lưu duy nhất |
| Giỏ hàng, tiến trình công việc cần bền vững | Dùng cache như bản đọc nhanh nếu đã có lưu trữ phù hợp | Có thể mất trạng thái tùy ý mà không ảnh hưởng người dùng |
| Quyết định quyền truy cập | Kiểm tra theo mô hình bảo mật và chính sách vô hiệu hóa riêng | TTL ngắn tự giải quyết mọi thay đổi quyền |

Nếu một kho khóa–giá trị đang là nơi duy nhất giữ dữ liệu nghiệp vụ, cần đánh giá độ bền, sao lưu, giao dịch và cách nâng schema như một kho dữ liệu, không đối xử với nó như cache có thể bỏ. Cùng một công nghệ lưu trữ có thể đảm nhiệm các vai trò khác nhau; tên sản phẩm không quyết định mức độ được phép mất dữ liệu.

Đối với tác vụ nền lâu dài, đừng coi message hoặc trạng thái công việc là cache tạm chỉ vì nó được mã hóa JSON. Vòng đời và yêu cầu tương thích phải theo thời gian tồn tại thực tế của công việc, có thể dài hơn TTL của danh mục rất nhiều.

## 11. Quan sát hợp đồng sau khi phát hành

Một triển khai có chuyển đổi dữ liệu cần cho biết đang dùng phiên bản nào, không chỉ tổng hit ratio.

Các phép đo hữu ích:

- Lượt đọc phân theo schema được hỗ trợ.
- Số lần chuyển đổi v1 → mô hình hiện tại.
- Miss do vắng khóa, hết hạn, phiên bản chưa hỗ trợ, giới hạn kích thước và lỗi cấu trúc.
- Phân bố kích thước bytes, thời gian mã hóa/giải mã và tuổi snapshot lúc đọc.
- Lỗi ghi cache, lỗi kết nối, tải đọc nguồn sau khi đổi namespace.

Nhãn metric nên thuộc tập hữu hạn như `schema=1|2|unknown` hoặc mã lý do cố định. Không dùng toàn bộ khóa, SKU, nội dung bản ghi hay mọi số schema nhận được làm nhãn không giới hạn. Log chẩn đoán chỉ cần loại cache, phiên bản trong tập được chuẩn hóa, mã lý do và kích thước; không ghi toàn bộ dữ liệu người dùng chỉ để tìm một lỗi hợp đồng.

Điều kiện gỡ bộ đọc v1 nên gồm cả bằng chứng bên ghi cũ đã ngừng, thời gian sống tối đa đã trôi qua và số lượt đọc v1 không còn trong cửa sổ theo dõi phù hợp. Chỉ thấy ít lượt chuyển đổi không chứng minh không còn phiên bản cũ nếu một nhóm worker hiếm khi chạy.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng thẳng kết quả `json.loads` làm dữ liệu danh mục | Phân tích cú pháp không kiểm tra loại tài nguyên, trường bắt buộc hay đơn vị tiền; lỗi có thể lộ ra muộn ở mã hiển thị | Đi qua kiểm tra envelope, tập schema hỗ trợ và `_products` trước khi tạo mô hình nội bộ |
| Kiểm tra giá bằng `isinstance(value, int)` rồi nhận cả boolean | `bool` là lớp con của `int`; cờ đúng/sai có thể bị hiểu nhầm thành số tiền | Dùng `type(value) is int` cùng miền giá trị; kiểm tra `available` bằng kiểu `bool` riêng |
| Xem `if not entry.products` là cache miss | Danh sách rỗng hợp lệ bị đọc lại từ nguồn ở mọi request | Sai: kiểm tra độ dài để xác định hit. Đúng: `entry is not None`; chỉ `None` mới là miss trong API mẫu |
| Mã hóa lại bản chụp cũ với `now` mới và toàn bộ TTL | Đổi schema bị nhầm thành làm mới dữ liệu; giá trị có thể sống quá hạn nghiệp vụ | Giữ `generated_at` và `expires_at` cũ; nếu có ghi lại, dùng thời hạn còn lại, hoặc chỉ chuyển đổi trong bộ nhớ như bài mẫu |
| Cho C ghi v2 khi A vẫn đọc cùng namespace | A chỉ hiểu v1, làm tăng miss và tải nguồn trong rollout hoặc rollback | Nâng toàn bộ bên đọc lên B trước khi ghi v2; nếu không bảo đảm được, tách namespace và dự trù tải nguồn |
| Bắt `Exception` rồi biến mọi lỗi thành miss | Che cả lỗi đồng hồ, lỗi lập trình hoặc lỗi nguồn, khiến chẩn đoán sai nguyên nhân | Chỉ bắt `CacheFormatError` tại ranh giới dữ liệu; xử lý timeout cache riêng và để lỗi đối số `now` nổi lên để sửa |

## Bài thực hành

Các bài độc lập dùng dữ kiện tổng hợp, chỉ yêu cầu xây dựng dữ liệu hoặc phân tích kết quả trong bộ nhớ; không truy cập dịch vụ thật.

### Bài 1. Phát hành envelope hiện tại

Đầu vào là `[Product("PEN-01", "Bút mẫu", 12000, True)]`, `now=1_700_010_000`, `ttl=90`. Dùng hợp đồng bộ ghi trong bài, viết JSON tương ứng với bytes đầu ra. Nêu rõ `schema`, hai mốc thời gian, giá và đơn vị tiền; không cần bảo toàn khoảng trắng hay thứ tự khóa JSON.

### Bài 2. Phân biệt danh sách rỗng và hết hạn

Một bytes v2 được tạo từ danh sách rỗng tại `T1=1_700_015_000`, TTL 60 giây. Xét độc lập ba lần gọi `read_cache_value`: đọc bytes đó tại `T1+59`, tại `T1+60`, và đọc `raw=None` tại `T1+10`. Lập bảng kết quả trả về, hit/miss và có cần đi nhánh đọc nguồn theo cache-aside hay không.

### Bài 3. Ánh xạ v1 không làm thay đổi tuổi dữ liệu

Đầu vào là JSON UTF-8 của document sau; thời điểm đọc là `1_700_020_120`:

```json
{
  "kind": "product-list",
  "schema": 1,
  "generated_at": 1700020000,
  "expires_at": 1700020300,
  "data": {
    "products": [
      {"sku": "MUG-01", "name": "Cốc mẫu", "price_vnd": 45000, "available": false}
    ]
  }
}
```

Viết mô hình `CachedProducts` mong đợi, số giây hiệu lực còn lại và object `price` trung gian của bước chuyển đổi. Nêu dữ kiện nào phải được giữ nguyên để việc chuyển đổi là thuần và không làm mới snapshot.

### Bài 4. Thiết kế phát hành và quay lui

Một dịch vụ danh mục dùng cùng cache cho web worker và tác vụ nền. Dữ kiện giả lập:

- A đọc/ghi v1; B đọc v1 và v2 nhưng vẫn ghi v1; C đọc cả hai và ghi v2.
- TTL tối đa là 300 giây, không có cơ chế kéo dài TTL khi đọc.
- Một bản ghi v1 được tạo tại `T0`, hết hạn tại `T0 + 300`.
- C đọc bản ghi đó tại `T0 + 280`.
- Mỗi giá trị vẫn bị giới hạn 16.384 bytes và tối đa 50 sản phẩm.

Hãy quyết định:

1. Nếu chuyển đổi bản ghi trên, nó còn được dùng tối đa bao lâu ở thời điểm C đọc? Có nên mã hóa lại bằng TTL 300 giây kể từ lúc đọc không?
2. Có thể cho C ghi v2 khi vẫn còn A đọc cùng namespace không? Chọn một kế hoạch triển khai.
3. Nếu v3 yêu cầu `warehouse_id` nhưng cả v1 lẫn v2 đều không có trường này, có nên tự điền `0` để giữ cache hit không?
4. Nếu truy vấn mới trả về 80 sản phẩm, có nên giữ 50 sản phẩm đầu để đạt giới hạn cache không?
5. Sau khi quay lui từ C về A, cần xét điều gì ngoài việc mã nguồn đã chạy lại?

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Envelope hợp lệ là:

```json
{
  "kind": "product-list",
  "schema": 2,
  "generated_at": 1700010000,
  "expires_at": 1700010090,
  "data": {
    "products": [
      {
        "sku": "PEN-01",
        "name": "Bút mẫu",
        "price": {"amount": 12000, "currency": "VND"},
        "available": true
      }
    ]
  }
}
```

Bộ ghi chỉ phát hành v2; `expires_at` bằng `now + ttl`. Số 12000 là số đồng VND nguyên theo hợp đồng, không qua phép đổi sang số thực.

**Bài 2.**

| Lần đọc | Kết quả | Hit/miss | Nhánh đọc nguồn |
|---|---|---|---|
| Bytes danh sách rỗng tại `T1+59` | `CachedProducts(products=(), generated_at=T1, expires_at=T1+60, source_schema=2)` | Hit | Không, vì danh sách rỗng vẫn là kết quả hợp lệ |
| Cùng bytes tại `T1+60` | `None` | Miss | Có, vì mốc hết hạn không nằm trong cửa sổ hợp lệ |
| `raw=None` tại `T1+10` | `None` | Miss | Có, vì chưa có giá trị cache để dùng |

Phân biệt này tránh làm mới liên tục một danh mục thực sự đang trống; không suy ra miss từ độ dài của tuple.

**Bài 3.** Kết quả là `CachedProducts(products=(Product("MUG-01", "Cốc mẫu", 45000, False),), generated_at=1700020000, expires_at=1700020300, source_schema=1)`. `price` trung gian là `{"amount": 45000, "currency": "VND"}` vì đơn vị của `price_vnd` đã xác định từ schema cũ. Còn `1700020300 - 1700020120 = 180` giây. Không sửa document gốc, các thuộc tính sản phẩm, hai mốc thời gian hoặc tra thêm dữ kiện từ mạng; mô hình nội bộ đã chuẩn hóa nhưng `source_schema` vẫn ghi nhận đầu vào là v1.

**Bài 4.** Năm quyết định tương ứng:

1. Còn tối đa 20 giây. Phải giữ hạn tuyệt đối ban đầu; TTL mới 300 giây sẽ làm sai tuổi dữ liệu. Có thể chỉ chuyển đổi trong bộ nhớ như mã mẫu và chờ lần làm mới từ nguồn.
2. Không có bảo đảm A đọc được v2. Nâng toàn bộ bên đọc lên B trước, rồi chuyển bên ghi sang C; hoặc dùng namespace riêng và dự trù tải làm nóng cache.
3. Không nếu `0` không phải dữ kiện đúng có thể suy ra từ hợp đồng cũ. Đọc lại nguồn và tạo bản ghi mới theo schema mới, hoặc thay thiết kế nếu nguồn không cung cấp dữ kiện cần thiết.
4. Không được âm thầm đổi nghĩa kết quả. Chọn phân trang có khóa tương ứng, thay hợp đồng với giới hạn mới đã đánh giá, hoặc bỏ ghi cache cho kết quả đó.
5. Bytes v2 có thể vẫn còn. Cần giữ một bộ đọc tương thích trong phương án quay lui hoặc chuyển sang namespace phù hợp, đồng thời kiểm tra sức chịu tải của nguồn khi cache miss tăng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao JSON phân tích thành công vẫn chưa đủ để trả dữ liệu cho ứng dụng?
2. `schema` bên trong envelope khác thế hệ namespace trong tên khóa như thế nào?
3. Vì sao kiểm tra kiểu giá bằng `type(value) is int` thay vì chỉ dùng `isinstance(value, int)` trong hợp đồng này?
4. Thêm trường tùy chọn có luôn tương thích ngược với một bộ đọc đóng tập trường không? Vì sao?
5. Vì sao dùng giây Unix UTC cho thời gian trong envelope nhưng có thể dùng đồng hồ monotonic để đo thời gian giải mã?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–5</summary>

1. Bộ phân tích chỉ dựng cây dữ liệu theo cú pháp; nó không xác nhận `kind`, schema hỗ trợ, đơn vị tiền, giới hạn nghiệp vụ hay hiệu lực. Các điều kiện đó phải được kiểm tra trước khi dùng.
2. `schema` mô tả cấu trúc giá trị; namespace cách ly nhóm khóa theo hợp đồng truy vấn hoặc nhóm ứng dụng. Hai giá trị không bắt buộc trùng nhau, và cả hai đều khác phiên bản bản ghi nguồn.
3. `bool` kế thừa `int` trong Python nên `isinstance` nhận cả boolean. Kiểm tra kiểu chính xác giữ tiền nguyên khác với cờ đúng/sai, rồi kiểm tra miền giá trị riêng.
4. Không. Bộ đọc dùng tập trường chính xác sẽ từ chối trường mới dù người viết xem nó là tùy chọn; cần cập nhật bộ đọc trước hoặc đổi namespace/hợp đồng phù hợp.
5. Envelope dùng chung cần mốc gốc thống nhất giữa các tiến trình và máy. Đồng hồ monotonic không có mốc gốc chung nhưng phù hợp đo khoảng thời gian trong một tiến trình, không dùng để so trực tiếp với `expires_at` UTC.

</details>

## Checklist trước khi xuất bản

- [ ] Read model chỉ có dữ liệu thuần cần cho đường đọc; không có đối tượng ORM, request, hàm hoặc chỉ dẫn nạp lớp từ nội dung cache.
- [ ] Envelope kiểm tra đúng `kind`, tập schema hỗ trợ và tập trường công bố trước khi tạo mô hình nội bộ.
- [ ] Kiểu số nguyên, boolean, đơn vị VND, SKU và tên đều được kiểm tra; không ép kiểu ngầm để giữ cache hit.
- [ ] Có giới hạn bytes trước phân tích, độ sâu trước `json.loads`, số sản phẩm và độ dài từng trường; bộ ghi cũng kiểm tra kích thước sau mã hóa UTF-8.
- [ ] Hạn sống nằm trong 1–300 giây, dùng giây Unix UTC và xử lý `now == expires_at` thành miss.
- [ ] Danh sách rỗng được coi là hit; vắng khóa, hết hạn hoặc không đạt hợp đồng được phân biệt bằng nhánh xử lý rõ ràng.
- [ ] Chuyển đổi v1 kiểm tra cấu trúc nguồn và đích, không sửa đầu vào, không đoán dữ kiện thiếu và không gia hạn snapshot.
- [ ] Ma trận đọc/ghi bao gồm web, CLI và tác vụ nền; kế hoạch quay lui xử lý được bytes v2 còn tồn tại và tải nguồn khi miss.
- [ ] Chỉ bắt lỗi hợp đồng ở codec; lỗi hạ tầng/đồng hồ được xử lý riêng, metric dùng nhãn hữu hạn và log không lộ toàn bộ dữ liệu.
- [ ] Cache có thể tái tạo từ nguồn sự thật; snapshot tồn kho không được dùng thay kiểm tra nghiệp vụ lúc xác nhận đơn hàng.

## Tổng kết

Một hợp đồng cache tốt cho phép ứng dụng trả lời rõ ràng: đây là dữ liệu gì, ai đọc được, còn dùng đến khi nào, chi phí đọc tối đa là bao nhiêu và có thể làm gì khi không đọc được. Khi các câu hỏi đó đã có đáp án, thay đổi cấu trúc trở thành quy trình phát hành có kiểm soát thay vì một chuỗi ngoại lệ phát sinh trong lúc chạy.

## Tài liệu tham khảo

- [Python: json — JSON encoder and decoder](https://docs.python.org/3/library/json.html): Tra cứu `dumps`, `loads`, các callback kiểm tra token/object và lưu ý giới hạn tài nguyên khi phân tích JSON.
- [Python: dataclasses — Data Classes](https://docs.python.org/3/library/dataclasses.html): Tra cứu `frozen=True`, các phương thức được sinh và lý do annotation không thay thế việc kiểm tra kiểu giá trị ở thời gian chạy.
- [RFC 8259: The JavaScript Object Notation Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html): Đối chiếu kiểu dữ liệu JSON, UTF-8, tên trường và các lưu ý tương tác về biểu diễn số; các ngưỡng cache cụ thể trong bài là chính sách minh họa của ứng dụng.
