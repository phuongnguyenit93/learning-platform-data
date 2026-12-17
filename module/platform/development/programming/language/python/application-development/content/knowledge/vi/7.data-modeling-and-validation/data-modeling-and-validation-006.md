# Tuần tự hóa số thập phân, UUID, enum, ngày giờ và cấu trúc lồng nhau

> **Trọng tâm bài học:** Thiết kế hợp đồng JSON giữ đúng ý nghĩa của tiền, định danh, trạng thái, thời điểm và dữ liệu lồng nhau khi đi qua CLI, API hoặc worker nền. **Nguyên tắc cốt lõi:** Chuyển đổi tường minh theo schema ở cả hai chiều, chỉ chuẩn hóa khi không đổi giá trị và từ chối dữ liệu vi phạm hợp đồng thay vì ép kiểu cho qua.

## Mục tiêu học tập

- Phân biệt chuyển mô hình sang cây dữ liệu JSON với mã hóa văn bản và khôi phục mô hình đã xác thực.
- Thiết kế biểu diễn công khai cho `Decimal`, `UUID`, enum và `datetime` có múi giờ.
- Xác thực từng cấp của đơn hàng lồng nhau, bao gồm kiểu số lượng, giới hạn mảng, khóa lạ và khóa lặp.
- Kiểm chứng khứ hồi mà không mất giá trị tiền hoặc thời điểm, đồng thời kiểm tra riêng cấu trúc wire.
- Xử lý thay đổi schema và phân biệt ngày theo lịch, thời điểm tuyệt đối, trường thiếu và giá trị `null`.

Một ứng dụng Python có thể tính tiền bằng `Decimal`, định danh đơn hàng bằng `UUID`, biểu diễn trạng thái bằng `Enum` và lưu thời điểm bằng `datetime`. Những đối tượng đó không tự trở thành dữ liệu JSON có ý nghĩa khi được đưa vào API, tệp cấu hình, kết quả CLI hoặc hàng đợi tác vụ nền.

Tuần tự hóa không chỉ là làm cho `json.dumps()` ngừng báo lỗi. Nó là việc chọn một biểu diễn bên ngoài đủ rõ để chương trình khác đọc được, không làm mất thông tin quan trọng và có thể khôi phục thành mô hình đã được xác thực.

Trong bài này, ta thiết kế hợp đồng JSON cho một đơn hàng, viết bộ chuyển đổi bằng thư viện chuẩn Python và phân tích những quyết định cần giữ nhất quán khi ứng dụng được đóng gói, kiểm thử và triển khai qua máy chủ WSGI hoặc ASGI. Ví dụ hoàn chỉnh dùng Python 3.11 trở lên, không cần cài thư viện ngoài.

## Hai bước chuyển đổi cần phân biệt

Có ba lớp dữ liệu:

```mermaid
flowchart LR
    M["Mô hình Order và Line có kiểu"] --> V["Kiểm tra từng trường và cấu trúc"]
    V --> W["Cây wire: dict, list và kiểu cơ bản"]
    W --> E["json.dumps và mã hóa UTF-8"]
    E --> T["Thông điệp qua CLI, API hoặc hàng đợi"]
    T --> P["Giới hạn đầu vào và json.loads"]
    P --> S["Kiểm tra schema và dạng chuẩn"]
    S --> R["Khôi phục UUID, Decimal, enum và thời điểm"]
    R --> M
    V --> X["Từ chối dữ liệu không hợp lệ"]
    P --> X
    S --> X
```

Hai nhánh chuyển mô hình và mã hóa văn bản có trách nhiệm riêng. Ở chiều về, phân tích JSON thành công mới chỉ đi đến cây dữ liệu cơ bản; vẫn phải xác thực schema trước khi tạo lại mô hình.

- **Chuyển mô hình thành dữ liệu ngoài**: quyết định `Decimal` thành chuỗi hay số, enum dùng tên hay giá trị, thời gian theo múi giờ nào.
- **Mã hóa JSON**: chuyển cây `dict`/`list` và các giá trị cơ bản thành văn bản JSON.
- **Đọc JSON**: `json.loads()` chỉ trả lại các kiểu cơ bản. Nó không biết chuỗi nào là UUID, chuỗi nào là tiền hay trạng thái đơn hàng.
- **Khôi phục mô hình**: kiểm tra hợp đồng rồi tạo lại `Decimal`, `UUID`, enum, `datetime` và các đối tượng lồng nhau.

JSON không có kiểu riêng cho số thập phân chính xác, UUID, ngày giờ hay enum. JSON cũng không lưu lớp Python, kiểu tuple hoặc chú thích kiểu của dataclass.

```python
import json
from decimal import Decimal

price = Decimal("19.90")
# json.dumps({"price": price})
# TypeError: Object of type Decimal is not JSON serializable

wire = {"price": "19.90"}
text = json.dumps(wire)
loaded = json.loads(text)
assert type(loaded["price"]) is str  # Chưa phải Decimal.
```

Một chu trình khứ hồi tốt không nhất thiết giữ nguyên mọi chi tiết nội bộ. Chẳng hạn, tuple có thể thành mảng JSON rồi được khôi phục thành tuple theo schema; thời điểm ở múi giờ khác có thể được chuẩn hóa về UTC. Điều cần giữ là ý nghĩa mà hợp đồng đã cam kết.

## Chọn biểu diễn trước khi viết bộ mã hóa

Với đơn hàng trong bài, ta dùng hợp đồng sau:

| Dữ liệu trong Python | Biểu diễn JSON | Quy tắc của ví dụ |
|---|---|---|
| `Decimal` cho đơn giá | Chuỗi, ví dụ `"19.90"` | Không âm, đúng hai chữ số sau dấu chấm, tối đa chín chữ số phần nguyên |
| `UUID` | Chuỗi | Chữ thường, có dấu gạch ngang theo dạng chuẩn của `str(UUID(...))` |
| `OrderStatus` | Chuỗi | Một trong `draft`, `confirmed`, `cancelled` |
| `datetime` của thời điểm tạo | Chuỗi | UTC, hậu tố `Z`, luôn có sáu chữ số phần giây lẻ |
| `tuple[Line, ...]` | Mảng các object | Từ 1 đến 100 dòng; thứ tự được giữ |
| Số lượng | Số nguyên JSON | Từ 1 đến 10.000; không chấp nhận boolean hoặc số thực |
| Phiên bản hợp đồng | Số nguyên JSON | `schema_version` bằng `1` |

Hai chữ số thập phân là lựa chọn của tình huống minh họa, không phải quy tắc cho mọi loại tiền hoặc mọi phép đo. API thực tế còn cần nêu rõ đơn vị tiền, đơn vị đo và cách xử lý thay đổi quy tắc.

Hợp đồng cũng phải làm rõ:

- Trường nào bắt buộc; có chấp nhận trường lạ hay không.
- `null` có ý nghĩa gì và có khác việc thiếu trường hay không.
- Chuỗi rỗng, mảng rỗng và giá trị mặc định có được chấp nhận không.
- Bên đọc có chấp nhận nhiều dạng tương đương rồi chuẩn hóa, hay chỉ nhận một dạng chuẩn duy nhất.

Ví dụ này dùng chế độ chặt: không thiếu/thừa trường và không nhận `null` ở các trường bắt buộc. Đây là lựa chọn hợp đồng, không phải hành vi bắt buộc của JSON.

## Số thập phân: giữ giá trị chính xác và xác định rõ scale

### Vì sao không chuyển `Decimal` thành `float` cho tiện?

`float` dùng biểu diễn nhị phân nên nhiều phân số thập phân không được lưu chính xác. Nếu đã đi qua float rồi mới tạo `Decimal`, sai số có thể đã đi vào dữ liệu:

```python
from decimal import Decimal

exact = Decimal("0.1")
from_binary = Decimal(0.1)
assert exact != from_binary
```

Với giá tiền lấy từ một biểu mẫu hoặc tệp văn bản, nên tạo `Decimal` từ chuỗi đã được xác thực. `Decimal(str(a_float))` có thể che bớt chi tiết biểu diễn nhị phân, nhưng không khôi phục được những chữ số đã mất trước đó.

Chuyển `Decimal` thành số JSON cũng chưa bảo đảm chính xác ở đầu bên kia: một bên đọc có thể dùng float cho mọi số. Khi cần giữ độ chính xác qua nhiều ngôn ngữ, chuỗi thập phân là lựa chọn dễ kiểm soát hơn.

Một lựa chọn khác là số nguyên theo đơn vị nhỏ nhất, ví dụ `1990` xu. Cách này cần công bố đơn vị, scale và giới hạn số nguyên. Không áp dụng mặc định “nhân 100” cho mọi đồng tiền. Các số nguyên rất lớn còn có thể vượt khoảng số nguyên chính xác của bên đọc dùng số nhị phân 64 bit như JavaScript `Number`.

### Độ chính xác khác với cách trình bày

`Decimal("19.9")` và `Decimal("19.90")` bằng nhau về giá trị, nhưng thể hiện scale khác nhau. `str(Decimal("1E+3"))` có thể chứa ký pháp mũ. Nếu hợp đồng yêu cầu giá tiền có đúng hai chữ số lẻ thì phải định dạng rõ, không chỉ gọi `str()`.

Làm tròn cũng là quyết định nghiệp vụ, không nên bị giấu trong bộ tuần tự hóa:

```python
from decimal import Decimal, ROUND_HALF_UP, localcontext

# Chỉ làm ở bước nghiệp vụ khi đã chọn chính sách làm tròn này.
with localcontext() as context:
    context.prec = 28
    payable = Decimal("2.675").quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

assert payable == Decimal("2.68")
```

Bộ mã hóa trong bài sẽ **từ chối** `Decimal("2.675")`, thay vì tự sửa thành `2.68`. Nó chỉ chuẩn hóa những biểu diễn không làm đổi giá trị, như `19.9` thành `"19.90"`.

Ngoài ra, `Decimal` có các giá trị không hữu hạn như `NaN` và `Infinity`. Chúng không phải giá tiền hợp lệ trong hợp đồng này. Phải kiểm tra `is_finite()` trước khi so sánh khoảng hoặc định dạng.

`json.loads(text, parse_float=Decimal)` hữu ích khi cần đọc các số JSON có phần thập phân thành `Decimal`. Tuy nhiên, nó tác động lên mọi số thực trong tài liệu, không xác định đâu là giá tiền, không kiểm tra scale và không giải quyết vấn đề bên nhận đọc lại bằng float. Nó cũng không chuyển chuỗi `"19.90"` thành `Decimal`; việc đó thuộc bộ khôi phục theo schema.

## UUID và enum: truyền định danh ổn định, không truyền cách cài đặt

### UUID

Dạng văn bản chuẩn thường phù hợp cho API và tệp JSON:

```python
from uuid import UUID

identifier = UUID("123e4567-e89b-12d3-a456-426614174000")
assert str(identifier) == "123e4567-e89b-12d3-a456-426614174000"
```

`UUID(...)` có thể đọc nhiều cách viết tương đương. Ứng dụng có thể chọn chấp nhận chúng rồi xuất lại dạng chuẩn; ví dụ hoàn chỉnh dưới đây chọn từ chối đầu vào không đúng dạng chuẩn để hợp đồng dễ dự đoán.

Không cần truyền `repr(identifier)` hoặc tên lớp. Chúng là chi tiết Python. Việc một chuỗi là UUID hợp lệ cũng không chứng minh bản ghi tồn tại hoặc người gọi có quyền truy cập bản ghi đó. Kiểm tra tồn tại và phân quyền là các bước riêng.

Nếu nghiệp vụ yêu cầu một phiên bản UUID cụ thể, phải kiểm tra thêm. Chỉ gọi `UUID(text)` không thay cho mọi yêu cầu nghiệp vụ về định danh.

### Enum

```python
from enum import Enum

class OrderStatus(Enum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"

assert OrderStatus.CONFIRMED.name == "CONFIRMED"
assert OrderStatus.CONFIRMED.value == "confirmed"
assert OrderStatus("confirmed") is OrderStatus.CONFIRMED
```

Có ba biểu diễn khác nhau: tên thành viên (`name`), giá trị (`value`) và chuỗi do `str()` tạo. Không nên chọn ngẫu nhiên một trong ba. Trong ví dụ, `value` là giao diện công khai; `name` có thể đổi khi refactor mà không buộc API đổi theo.

- Chọn giá trị wire rõ ràng và giữ ổn định qua các bản phát hành.
- Tránh dùng số thứ tự hoặc `auto()` cho giao thức nếu chưa có quy tắc tương thích.
- Không tự hạ chữ hoa, cắt khoảng trắng hoặc đổi trạng thái không biết thành một trạng thái hợp lệ, trừ khi hợp đồng cho phép.
- Thêm một thành viên enum mới có thể làm client cũ thất bại dù kiểu JSON vẫn là chuỗi. Cần xác định chính sách cho giá trị chưa biết.

Một số enum kế thừa `str` hoặc `int` có thể được bộ mã hóa xử lý như kiểu cơ bản. Vì vậy không thể giả định mọi enum đều đi qua hàm `default` của `json.dumps()`. Chuyển đổi tường minh giúp tránh phụ thuộc vào khác biệt đó.

## Ngày giờ: phân biệt thời điểm với ngày trên lịch

### `datetime` có múi giờ và không có múi giờ

Một giá trị như `2025-02-15T09:30:00` không cho biết đó là giờ ở đâu. Gắn hậu tố `Z` cho nó không phải là chuyển đổi sang UTC mà là tự thêm một giả định.

Với thời điểm của một sự kiện đã xảy ra, cách dễ trao đổi là:

1. Chỉ nhận `datetime` có thông tin múi giờ và `utcoffset()` xác định.
2. Dùng `astimezone(timezone.utc)` để chuyển cùng một thời điểm sang UTC.
3. Ghi ISO 8601 theo tập con mà hợp đồng quy định, với `Z` hoặc `+00:00` nhất quán.
4. Khi đọc, từ chối chuỗi không có múi giờ nếu trường yêu cầu một thời điểm tuyệt đối.

```python
from datetime import datetime, timezone

instant = datetime(2025, 2, 15, 9, 30, tzinfo=timezone.utc)
wire_time = instant.isoformat(timespec="microseconds")
assert wire_time == "2025-02-15T09:30:00.000000+00:00"
```

Ví dụ hoàn chỉnh sẽ xuất `Z` thay cho `+00:00`. Luôn giữ microsecond để không tự cắt phần giây lẻ. Nếu API chỉ hỗ trợ millisecond, cần chọn chính sách từ chối, cắt hoặc làm tròn rõ ràng, vì đó có thể là mất thông tin.

Không dùng `replace(tzinfo=timezone.utc)` để “chuyển” một giờ địa phương sang UTC. `replace()` đổi nhãn mà không điều chỉnh giờ hiển thị. Chỉ gắn múi giờ theo cách đó khi đã biết chính xác các thành phần ban đầu thuộc múi giờ nào và đã xử lý các trường hợp giờ địa phương mơ hồ hoặc không tồn tại.

### Không phải dữ liệu lịch nào cũng nên biến thành UTC

| Ý nghĩa | Biểu diễn phù hợp thường gặp | Điều phải tránh |
|---|---|---|
| Thời điểm tạo đơn | `datetime` có múi giờ, chuẩn hóa UTC | Chuỗi không có offset |
| Ngày sinh, ngày giao hàng theo lịch | `date`, dạng `YYYY-MM-DD` | Tự thêm nửa đêm rồi đổi múi giờ làm lệch ngày |
| Giờ mở cửa hằng ngày | Giờ địa phương kèm quy tắc múi giờ nếu cần | Giả định chỉ một offset cố định đủ cho mọi ngày |
| Lịch hẹn tương lai theo giờ địa phương | Ngày giờ địa phương và tên vùng như `Asia/Ho_Chi_Minh` | Chỉ giữ offset rồi mất quy tắc của vùng |
| Khoảng thời gian chạy tác vụ | Đơn vị được công bố, ví dụ số nguyên millisecond | Chuỗi `str(timedelta)` không có hợp đồng liên ngôn ngữ |

Một timestamp UTC giữ thời điểm, nhưng không tự giữ tên vùng múi giờ gốc. Nếu tên vùng hoặc ý định “9 giờ địa phương” quan trọng thì lưu riêng. Tương tự, Unix timestamp phải công bố giây hay millisecond và chính sách độ chính xác; không để bên nhận đoán theo số chữ số.

## Cấu trúc lồng nhau: đệ quy theo schema, không theo mọi đối tượng

Đơn hàng chứa danh sách dòng hàng; mỗi dòng lại chứa giá tiền. Chỉ chuyển đổi các trường ở cấp ngoài cùng là chưa đủ.

Những quy tắc thường bị bỏ sót:

- JSON object có khóa chuỗi. Tốt nhất không dùng `UUID`, enum hoặc số làm khóa nếu chưa có biểu diễn khóa công khai.
- JSON array tương ứng với một dãy có thứ tự. Nó không ghi nhớ dãy đó từng là tuple hay list.
- `set` không có thứ tự ổn định để đưa thẳng vào JSON. Chỉ chuyển thành list khi hợp đồng nêu rõ cách sắp xếp và ý nghĩa của tập hợp.
- `dataclasses.asdict()` có thể mở các dataclass lồng nhau, nhưng không tự quyết định cách chuyển `Decimal`, `UUID` và `datetime` thành JSON.
- Quan hệ ORM không đồng nghĩa với dữ liệu nên trả ra API. Duyệt tự động có thể kéo thêm truy vấn, gặp vòng tham chiếu hoặc lộ trường không mong muốn.
- Không dùng `obj.__dict__` để xuất mọi thuộc tính. Chọn từng trường sẽ tạo được ranh giới rõ giữa mô hình bên trong và dữ liệu công khai.

Trong ứng dụng thực, nên có mô hình dữ liệu trao đổi riêng khi mô hình lưu trữ quá rộng. Đây cũng là chỗ để tránh đưa mật khẩu, token hoặc thông tin nội bộ vào phản hồi chỉ vì chúng có trên đối tượng Python.

## Ví dụ hoàn chỉnh: đơn hàng JSON có hợp đồng chặt

Một CLI tạo đơn `123e4567-e89b-12d3-a456-426614174000` ở trạng thái `confirmed`, lúc `2025-02-15T09:30:00.000000Z`, gồm hai cuốn `BOOK-PY` có đơn giá `19.90`. CLI cần gửi thông điệp cho worker; worker phải đọc lại đúng kiểu để tính toán tiếp mà không suy đoán từ chuỗi. Sản phẩm là một chương trình thư viện chuẩn: ghép các khối Python trong mục này theo thứ tự vào cùng một tệp, chạy bằng Python 3.11 trở lên để tạo JSON và kiểm chứng mô hình khôi phục.

Chương trình sau minh họa cả hai chiều. Các hàm tạo dữ liệu ngoài kiểm tra kiểu thay vì tin tuyệt đối vào type hint: dataclass không tự xác thực kiểu lúc chạy.

### Mô hình và bộ chuyển đổi các giá trị đơn

```python
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from enum import Enum
from uuid import UUID


class OrderStatus(Enum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Line:
    sku: str
    quantity: int
    unit_price: Decimal


@dataclass(frozen=True)
class Order:
    order_id: UUID
    status: OrderStatus
    created_at: datetime
    lines: tuple[Line, ...]


MONEY_PATTERN = re.compile(r"(?:0|[1-9][0-9]{0,8})\.[0-9]{2}")
MAX_PRICE = Decimal("999999999.99")
CENT = Decimal("0.01")


def money_to_text(value: Decimal) -> str:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError("unit_price phải là Decimal hữu hạn")
    if value < 0 or value > MAX_PRICE:
        raise ValueError("unit_price nằm ngoài khoảng cho phép")
    with localcontext() as context:
        context.prec = 28
        fixed = value.quantize(CENT)
    if fixed != value:
        raise ValueError("unit_price có phần lẻ nhỏ hơn một xu")
    # Không xuất dấu âm cho Decimal('-0.00').
    if fixed == 0:
        fixed = Decimal("0.00")
    return format(fixed, ".2f")


def money_from_text(value: object) -> Decimal:
    if not isinstance(value, str) or MONEY_PATTERN.fullmatch(value) is None:
        raise ValueError("unit_price phải là chuỗi thập phân dạng 19.90")
    return Decimal(value)


def uuid_from_text(value: object) -> UUID:
    if not isinstance(value, str):
        raise ValueError("order_id phải là chuỗi UUID")
    try:
        parsed = UUID(value)
    except ValueError as error:
        raise ValueError("order_id không phải UUID hợp lệ") from error
    if str(parsed) != value:
        raise ValueError("order_id phải dùng dạng chuẩn chữ thường có gạch ngang")
    return parsed


def utc_to_text(value: datetime) -> str:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("created_at phải là datetime có múi giờ")
    return (
        value.astimezone(timezone.utc)
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )


def utc_from_text(value: object) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise ValueError("created_at phải là chuỗi thời điểm UTC có hậu tố Z")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as error:
        raise ValueError("created_at không hợp lệ") from error
    if utc_to_text(parsed) != value:
        raise ValueError("created_at phải có dạng YYYY-MM-DDTHH:MM:SS.ffffffZ")
    return parsed
```

`utc_from_text()` cố ý chỉ nhận dạng chuẩn của ví dụ, dù thư viện có thể đọc các dạng ISO 8601 khác. Việc mã hóa có thể chuẩn hóa nhiều `datetime` có múi giờ về UTC, trong khi đầu vào wire chỉ có một dạng, không phải là mâu thuẫn: đó là hai ranh giới khác nhau.

Hàm tiền không làm tròn âm thầm. Nó cho phép `Decimal("19.900")` vì đổi sang `19.90` không làm đổi giá trị, nhưng từ chối `Decimal("19.901")`. Giá trị đọc từ wire phải khớp đúng mẫu, nên `"19.9"` không được chấp nhận ở chiều đọc của hợp đồng chặt này.

### Chuyển đổi từng cấp của cấu trúc

```python
def require_record(value: object, fields: set[str]) -> dict:
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError("Object thiếu trường bắt buộc hoặc chứa trường không biết")
    return value


def validate_sku(value: object) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= 40:
        raise ValueError("sku phải là chuỗi dài từ 1 đến 40 ký tự")
    return value


def validate_quantity(value: object) -> int:
    # bool là lớp con của int trong Python, nên dùng kiểm tra kiểu chính xác.
    if type(value) is not int or not 1 <= value <= 10_000:
        raise ValueError("quantity phải là số nguyên từ 1 đến 10000")
    return value


def line_to_wire(line: Line) -> dict:
    if not isinstance(line, Line):
        raise ValueError("Mỗi dòng phải là Line")
    return {
        "sku": validate_sku(line.sku),
        "quantity": validate_quantity(line.quantity),
        "unit_price": money_to_text(line.unit_price),
    }


def line_from_wire(value: object) -> Line:
    data = require_record(value, {"sku", "quantity", "unit_price"})
    return Line(
        sku=validate_sku(data["sku"]),
        quantity=validate_quantity(data["quantity"]),
        unit_price=money_from_text(data["unit_price"]),
    )


def order_to_wire(order: Order) -> dict:
    if not isinstance(order, Order):
        raise ValueError("Đầu vào phải là Order")
    if not isinstance(order.order_id, UUID):
        raise ValueError("order_id phải là UUID")
    if not isinstance(order.status, OrderStatus):
        raise ValueError("status phải là OrderStatus")
    if not isinstance(order.lines, tuple) or not 1 <= len(order.lines) <= 100:
        raise ValueError("lines phải là tuple chứa từ 1 đến 100 dòng")
    return {
        "schema_version": 1,
        "order_id": str(order.order_id),
        "status": order.status.value,
        "created_at": utc_to_text(order.created_at),
        "lines": [line_to_wire(line) for line in order.lines],
    }


def order_from_wire(value: object) -> Order:
    data = require_record(
        value, {"schema_version", "order_id", "status", "created_at", "lines"}
    )
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Không hỗ trợ schema_version này")
    if not isinstance(data["status"], str):
        raise ValueError("status phải là chuỗi")
    try:
        status = OrderStatus(data["status"])
    except ValueError as error:
        raise ValueError("status không thuộc tập giá trị cho phép") from error
    lines = data["lines"]
    if not isinstance(lines, list) or not 1 <= len(lines) <= 100:
        raise ValueError("lines phải là mảng chứa từ 1 đến 100 dòng")
    return Order(
        order_id=uuid_from_text(data["order_id"]),
        status=status,
        created_at=utc_from_text(data["created_at"]),
        lines=tuple(line_from_wire(line) for line in lines),
    )
```

Chiều đọc không chỉ thực hiện các phép ép kiểu. Ví dụ `int(True)` cho kết quả `1`, nhưng hợp đồng không cho boolean đóng vai số lượng. Tương tự, `str(None)` tạo ra chuỗi `"None"` chứ không sửa được một UUID đang bị thiếu.

### Mã hóa văn bản, đọc lại và dùng mô hình

```python
def reject_constant(token: str):
    raise ValueError(f"Hằng số {token} không thuộc hợp đồng JSON")


def reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Khóa JSON bị lặp: {key}")
        result[key] = value
    return result


def order_to_json(order: Order) -> str:
    return json.dumps(
        order_to_wire(order),
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )


def order_from_json(text: str) -> Order:
    if not isinstance(text, str):
        raise ValueError("Cần văn bản JSON đã giải mã UTF-8")
    if len(text.encode("utf-8")) > 64_000:
        raise ValueError("Thông điệp vượt giới hạn 64000 byte của ví dụ")
    data = json.loads(
        text,
        parse_constant=reject_constant,
        object_pairs_hook=reject_duplicate_keys,
    )
    return order_from_wire(data)


order = Order(
    order_id=UUID("123e4567-e89b-12d3-a456-426614174000"),
    status=OrderStatus.CONFIRMED,
    created_at=datetime(2025, 2, 15, 9, 30, tzinfo=timezone.utc),
    lines=(
        Line(sku="BOOK-PY", quantity=2, unit_price=Decimal("19.90")),
    ),
)

text = order_to_json(order)
restored = order_from_json(text)
assert restored == order
assert isinstance(restored.lines[0].unit_price, Decimal)
assert isinstance(restored.order_id, UUID)
assert restored.status is OrderStatus.CONFIRMED
assert restored.created_at.utcoffset().total_seconds() == 0

# Khi cần byte để ghi ra luồng nhị phân hoặc gửi qua hàng đợi:
payload = text.encode("utf-8")
```

Các khối mã trên là các phần nối tiếp của cùng một chương trình. JSON thu được có cấu trúc như sau, được xuống dòng ở đây để dễ đọc:

```json
{
  "schema_version": 1,
  "order_id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "confirmed",
  "created_at": "2025-02-15T09:30:00.000000Z",
  "lines": [
    {
      "sku": "BOOK-PY",
      "quantity": 2,
      "unit_price": "19.90"
    }
  ]
}
```

`allow_nan=False` chặn việc mã hóa các float không hữu hạn nếu chúng lọt vào cây JSON. Nó không thay cho kiểm tra `Decimal.is_finite()`. Ở chiều đọc, `parse_constant` từ chối các token không chuẩn `NaN`, `Infinity`, `-Infinity` mà bộ đọc mặc định của Python có thể chấp nhận.

Hook phát hiện khóa lặp được áp dụng cho cả object ngoài cùng và các object lồng nhau. Nếu không có chính sách này, nhiều bộ đọc sẽ giữ một giá trị và bỏ giá trị trước đó, khiến các thành phần trong hệ thống hiểu khác nhau về cùng thông điệp.

Giới hạn kích thước trong hàm minh họa chỉ kiểm tra văn bản đã nằm trong bộ nhớ. Dịch vụ thật vẫn cần giới hạn kích thước request ngay khi nhận, giới hạn cấu trúc/độ sâu ở lớp thích hợp và thời gian xử lý. Không xem một bộ chuyển đổi kiểu là toàn bộ cơ chế bảo vệ API.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Giá tiền là chuỗi có scale cố định:** worker nhận `"19.90"`, không phải float. Bộ ghi có thể chuẩn hóa `Decimal("19.9")` vì giá trị không đổi, nhưng việc làm tròn phải thuộc bước nghiệp vụ riêng.
2. **Chọn trường công khai theo từng cấp:** `order_to_wire()` và `line_to_wire()` không duyệt toàn bộ thuộc tính. Nhờ đó cấu trúc JSON có thể ổn định ngay cả khi mô hình Python có thêm trường nội bộ; chiều đọc kiểm tra trường chính xác để phát hiện sai hợp đồng.
3. **Thời điểm chuẩn hóa, định danh và trạng thái ổn định:** UTC có microsecond giữ cùng một thời điểm, UUID dùng dạng chuẩn và enum dùng `value`. Hợp đồng không lệ thuộc `repr()`, tên thành viên enum hoặc múi giờ của máy chạy worker.
4. **Phiên bản và kiểm tra wire độc lập:** `schema_version=1` giúp từ chối thông điệp chưa hỗ trợ trước khi dùng mô hình. Kiểm thử cấu trúc JSON bổ sung cho khứ hồi, vì hai bộ chuyển đổi có thể cùng mắc một lỗi đối xứng.

Nhánh ngoại lệ cụ thể dưới đây thuộc cùng chương trình. Một dòng hàng có `quantity=true` phải bị từ chối, không biến thành số lượng `1`; thay đổi xảy ra ở object wire nên không làm hỏng đơn mẫu hợp lệ:

```python
invalid_wire = order_to_wire(order)
invalid_wire["lines"][0]["quantity"] = True
try:
    order_from_json(json.dumps(invalid_wire))
except ValueError as error:
    assert "quantity" in str(error)
else:
    raise AssertionError("Phải từ chối số lượng boolean")

assert order_from_json(order_to_json(order)) == order
```

Giá trị biên hợp lệ như giá bằng `0.00`, số lượng `1` và đúng một dòng vẫn được chấp nhận. Không nên gộp “giá trị falsy” thành lỗi bằng một phép `if not value`, vì số không hợp lệ hay hợp lệ phụ thuộc từng trường.

## Vì sao không dùng một hàm `default=str` cho tất cả?

```python
# Ngắn, nhưng làm mờ hợp đồng dữ liệu:
# json.dumps(order, default=str)
```

Cách này có thể khiến đối tượng không được hỗ trợ biến thành một chuỗi biểu diễn tùy ý. Với toàn bộ dataclass, kết quả có thể là một chuỗi như `Order(...)` thay vì object JSON. Với enum, nó có thể xuất tên lớp/thành viên thay vì giá trị wire. Với thời gian, nó không tự quyết định offset, độ chính xác hoặc có cho phép giá trị không có múi giờ hay không.

`default` hoặc lớp kế thừa `json.JSONEncoder` vẫn hữu ích khi có chính sách chuyển đổi chung, nhưng cần nhớ:

- Hook được gọi cho những đối tượng chưa được bộ mã hóa xử lý, không phải cho mọi giá trị.
- Nó không tự tạo ra bộ giải mã ngược. Chuỗi UUID vẫn có cùng kiểu JSON với một chuỗi mô tả thông thường.
- Nó không thay schema, xác thực trường hay quy tắc chỉ xuất dữ liệu công khai.
- Trường hợp không hỗ trợ nên báo lỗi, không âm thầm gọi `str()` làm phương án cuối.

Khi cần biểu diễn nhiều loại trong cùng một trường, có thể dùng object có nhãn rõ như `{"kind": "money", "value": "19.90"}`. Bộ đọc chỉ nên xử lý tập nhãn được cho phép. Không nhận tên lớp hoặc đường dẫn module từ payload rồi tự import, tạo đối tượng hay gọi hàm tương ứng. Cũng không dùng `eval()` hoặc `pickle` để đọc dữ liệu không tin cậy nhằm “giữ nguyên đối tượng Python”.

## Đưa quy tắc vào CLI, API và tác vụ nền

Giữ `order_to_wire()` và `order_from_wire()` độc lập với framework giúp dùng cùng hợp đồng ở nhiều cửa vào:

- **CLI**: ghi đúng một tài liệu JSON ra `stdout`; đưa log và thông báo chẩn đoán sang `stderr`. Không trộn log vào luồng JSON cho chương trình khác đọc.
- **API**: trả cây dữ liệu tương thích JSON cho lớp phản hồi JSON của framework, hoặc trả văn bản đã mã hóa qua phản hồi thô với loại nội dung phù hợp. Không đưa một chuỗi đã `json.dumps()` vào bộ mã hóa JSON lần nữa, vì khi đó client sẽ nhận chuỗi JSON chứa JSON thay vì object.
- **Tác vụ nền**: gửi byte UTF-8 theo hợp đồng, kèm phiên bản schema. Worker đọc JSON, xác thực rồi mới dùng mô hình để thực hiện nghiệp vụ. Không giả định producer và consumer luôn chạy cùng bản mã.
- **Cơ sở dữ liệu**: bộ tuần tự hóa cho API không thay cho ánh xạ kiểu của driver hoặc ORM. Cột numeric, UUID và timestamp có thể có cơ chế riêng; khi dữ liệu trở lại Python, ranh giới xuất API vẫn cần được kiểm soát.

Các thư viện mô hình có thể cung cấp sẵn chuyển đổi JSON cho `Decimal`, enum, UUID và ngày giờ. Khi dùng chúng, cần kiểm tra cấu hình và phiên bản đang khóa trong phụ thuộc thay vì mặc định đầu ra giống ví dụ này. Phân biệt chế độ xuất đối tượng Python với chế độ xuất JSON; thử trực tiếp giá trị ở mọi cấp lồng nhau, không chỉ đối tượng ngoài cùng.

WSGI và ASGI không tự giải quyết chính sách số thập phân hay múi giờ. Chúng là giao diện phục vụ ứng dụng; hợp đồng dữ liệu vẫn thuộc trách nhiệm của ứng dụng và lớp mã hóa phản hồi.

Khi báo lỗi cho người gọi, nên cung cấp đường dẫn trường như `lines[0].unit_price` và lý do dễ sửa. Bộ mã minh họa dùng thông báo ngắn; trong hệ thống thật có thể bọc lỗi theo từng cấp để thêm đường dẫn. Không trả nguyên traceback hoặc ghi toàn bộ payload nhạy cảm vào log chỉ để chẩn đoán lỗi kiểu.

## Kiểm thử những chỗ dễ mất ý nghĩa

Chỉ kiểm tra “`json.dumps()` chạy thành công” là chưa đủ. Có thể mã hóa thành công nhưng làm tròn tiền, bỏ múi giờ hoặc trả sai cấu trúc.

| Ca kiểm tra | Kết quả mong đợi theo hợp đồng trong bài |
|---|---|
| `Decimal("19.9")` ở mô hình | Xuất chuỗi `"19.90"` |
| `Decimal("19.901")` ở mô hình | Từ chối, không tự làm tròn |
| Chuỗi giá `"19.9"`, `"1e2"`, `"NaN"` từ JSON | Từ chối |
| Giá JSON là số `19.90` thay vì chuỗi | Từ chối, không tự đổi kiểu |
| UUID viết hoa hoặc không có gạch ngang | Từ chối theo lựa chọn dạng chuẩn |
| Trạng thái `"CONFIRMED"` hoặc `"shipped"` | Từ chối, không đổi về giá trị mặc định |
| `datetime` không có múi giờ | Từ chối ở chiều mã hóa |
| `datetime` có offset khác UTC | Xuất cùng thời điểm ở UTC |
| Chuỗi thời gian thiếu `Z` hoặc thiếu sáu chữ số lẻ | Từ chối ở chiều đọc của ví dụ |
| Số lượng `true`, `2.0`, `0` hoặc lớn hơn giới hạn | Từ chối |
| Dòng hàng có trường lạ, thiếu `unit_price` hoặc giá là `null` | Từ chối |
| Khóa JSON bị lặp ở dòng hàng | Từ chối, không âm thầm lấy giá trị cuối |
| Đơn hàng hợp lệ có nhiều dòng | Giữ đúng thứ tự và khôi phục từng kiểu con |
| `schema_version` không được hỗ trợ | Từ chối trước khi giả định cấu trúc |

Một phép tự kiểm tra thời điểm có offset khác UTC:

```python
from datetime import timedelta

local_time = datetime(
    2025, 2, 15, 16, 30,
    tzinfo=timezone(timedelta(hours=7)),
)
assert utc_to_text(local_time) == "2025-02-15T09:30:00.000000Z"
assert utc_from_text(utc_to_text(local_time)) == local_time
```

Hai đối tượng ở phép so sánh cuối có offset khác nhau nhưng biểu diễn cùng một thời điểm. Phép khứ hồi ở đây không cam kết giữ nguyên múi giờ gốc.

Ngoài khứ hồi mô hình, nên có kiểm thử ảnh chụp cấu trúc wire: khóa nào tồn tại, giá tiền có phải chuỗi, enum có đúng giá trị và thời gian có đúng hậu tố. Nếu cả bộ mã hóa lẫn bộ giải mã cùng mắc một lỗi, kiểm thử khứ hồi đơn lẻ vẫn có thể qua.

Không so sánh văn bản JSON từng byte nếu thứ tự khóa hoặc khoảng trắng không thuộc hợp đồng. Ngược lại, nếu cần chữ ký số hoặc khóa bộ nhớ đệm ổn định theo byte, `sort_keys=True` riêng lẻ chưa phải một quy tắc JSON chuẩn hóa đầy đủ; cần công bố cả cách chuẩn hóa số, chuỗi và mã hóa ký tự theo một đặc tả thích hợp.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Xuất `float(Decimal("19.90"))` cho mọi bên nhận | Float có thể mất độ chính xác; bên nhận cũng không biết scale tiền | Giữ `Decimal` từ chuỗi ở trong mô hình và xuất `"19.90"` theo hợp đồng; không đi vòng qua float |
| Dùng `str()` cho mọi giá trị hoặc `default=str` | Có thể tạo `"OrderStatus.CONFIRMED"`, mất cấu trúc dataclass hoặc xuất thời gian không thống nhất | Chọn trường tường minh; dùng `status.value`, `str(uuid)` và `utc_to_text()` thay cho biểu diễn gỡ lỗi |
| Gắn `Z` hoặc dùng `replace(tzinfo=UTC)` cho giờ địa phương | Đổi nhãn chứ không đổi thời điểm, làm sai giờ thực tế | Từ chối thời gian không có múi giờ; với thời gian đã có offset, dùng `astimezone(timezone.utc)` |
| Chỉ chuyển đổi object đơn hàng, bỏ qua các dòng hàng | `Decimal` nằm sâu vẫn gây `TypeError` hoặc bị chuyển kiểu khác quy tắc | Duyệt `lines` bằng `line_to_wire()` và khôi phục từng dòng bằng `line_from_wire()` |
| Dùng `isinstance(quantity, int)` hoặc `int(quantity)` để nhận dữ liệu | `True` là một `int` theo quan hệ lớp; số thực/chuỗi có thể bị ép thành số lượng không được cho phép | Kiểm tra `type(quantity) is int` và khoảng `1..10000`; không ép kiểu đầu vào thay cho xác thực |
| Cho qua khóa lặp, trường lạ hoặc phiên bản schema không biết | Các thành phần có thể đọc khác nhau hoặc hiểu nhầm cấu trúc mới như cấu trúc cũ | Dùng `object_pairs_hook` phát hiện khóa lặp, tập trường chính xác và kiểm tra phiên bản trước khi tạo mô hình |
| Kiểm thử mỗi khứ hồi rồi đưa chuỗi JSON vào lớp phản hồi JSON của API | Hai bộ chuyển đổi có thể cùng sai; mã hóa lần hai biến object mong muốn thành một chuỗi | Kiểm tra kiểu/cấu trúc wire riêng; đưa `dict` vào lớp phản hồi JSON hoặc gửi chuỗi qua phản hồi thô với loại nội dung JSON, không trộn hai cách |

## Bài thực hành

Bốn bài dưới đây dùng các hàm đã định nghĩa trong sản phẩm mẫu, nhưng có dữ kiện và kết quả cần kiểm chứng riêng. Mỗi ca biến thể phải chạy độc lập, không mang lỗi của ca trước sang ca sau.

### Bài 1 — Chuẩn hóa tiền mà không làm tròn

Đầu vào mô hình lần lượt là `Decimal("19.9")`, `Decimal("19.901")`, `Decimal("-0.00")`, `Decimal("999999999.99")` và `Decimal("NaN")`. Đầu vào wire độc lập là chuỗi `"19.90"`, chuỗi `"19.9"` và số Python `19.90` nhận từ một số JSON.

Lập bảng đầu ra của `money_to_text()` hoặc `money_from_text()` cho từng ca: chuỗi/giá trị được trả về hay lỗi. Giải thích ca nào chỉ thay đổi cách trình bày và ca nào sẽ làm đổi giá trị nếu chấp nhận bằng cách làm tròn.

### Bài 2 — Giữ thời điểm nhưng không suy đoán múi giờ

Cho `datetime(2025, 2, 15, 16, 30, tzinfo=timezone(timedelta(hours=7)))`, một `datetime(2025, 2, 15, 16, 30)` không có múi giờ và hai chuỗi độc lập `"2025-02-15T09:30:00.000000Z"`, `"2025-02-15T09:30:00Z"`.

Viết kiểm tra xác định chuỗi UTC của giá trị đầu tiên; chứng minh đọc lại vẫn là cùng thời điểm. Nêu kết quả của ba ca còn lại theo đúng hợp đồng và giải thích vì sao không được tự coi thời gian không có múi giờ là UTC.

### Bài 3 — Phát hiện lỗi ở cấu trúc lồng nhau

Dùng thông điệp gốc sau; mỗi ca biến thể lấy lại bản gốc chưa sửa:

```json
{
  "schema_version": 1,
  "order_id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "draft",
  "created_at": "2025-02-15T09:30:00.000000Z",
  "lines": [
    {"sku": "PEN", "quantity": 1, "unit_price": "0.00"},
    {"sku": "BOOK", "quantity": 3, "unit_price": "10.50"}
  ]
}
```

Kiểm tra ca gốc được khôi phục thành hai `Line` đúng thứ tự. Tạo bốn ca từ chối: `lines[1].quantity=true`, thiếu `lines[1].unit_price`, `schema_version=2` và văn bản có hai khóa `status` cùng trong object ngoài cùng. Đầu ra cần là bảng năm kết quả chấp nhận/từ chối, chỉ rõ trường hoặc khóa gây lỗi và lý do. Với ca khóa lặp, phải sửa văn bản JSON trước khi phân tích, không tạo bằng `dict` vì khóa trùng đã bị ghi đè trong `dict`.

### Bài 4 — Mở rộng hợp đồng cho ngày giao hàng và ghi chú

Mở rộng mô hình bằng trường `delivery_date` có kiểu `date | None` và trường `note` có kiểu `str | None`. Dữ liệu mới hợp lệ có ngày giao `2025-02-20`, ghi chú `""`; một ca độc lập có cả hai trường bằng `null`.

Yêu cầu:

1. `delivery_date` là ngày theo lịch, xuất `YYYY-MM-DD`, không đổi sang UTC.
2. `note` cho phép chuỗi rỗng và `null`; mô tả rõ hai giá trị đó có khác ý nghĩa hay không.
3. Quyết định trường luôn phải xuất hiện hay được phép vắng mặt. Nếu thay đổi hợp đồng hiện có, xác định cách xử lý phiên bản schema và client cũ.
4. Giữ nguyên kiểu tiền, UUID, enum và cấu trúc dòng hàng.
5. Viết ca hợp lệ, ca `delivery_date` không tồn tại trong lịch, ca truyền `datetime` nhầm vào trường ngày và ca phân biệt thiếu trường với `null`.

Sản phẩm nộp là bảng hợp đồng bổ sung, hàm chuyển đổi hai chiều và các ca kiểm thử có kết quả mong đợi. Gợi ý tự đối chiếu: `datetime` là lớp con của `date`, nên `isinstance(value, date)` riêng lẻ có thể nhận cả thứ không đúng ý định. Không chữa bằng cách tự cắt phần ngày trừ khi hợp đồng cho phép. Ở chiều đọc, tạo ngày từ chuỗi rồi đối chiếu lại dạng chuẩn giúp tránh nhận những cách viết mà hợp đồng không công bố.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1.** Kết quả theo từng ranh giới:

| Hàm và đầu vào | Kết quả | Lý do |
|---|---|---|
| `money_to_text(Decimal("19.9"))` | `"19.90"` | Thêm số không không đổi giá trị |
| `money_to_text(Decimal("19.901"))` | `ValueError` | Bỏ phần nghìn sẽ đổi giá trị, không phải chỉ định dạng |
| `money_to_text(Decimal("-0.00"))` | `"0.00"` | Chuẩn hóa dấu của số không |
| `money_to_text(Decimal("999999999.99"))` | `"999999999.99"` | Đúng giới hạn lớn nhất và scale |
| `money_to_text(Decimal("NaN"))` | `ValueError` | Không hữu hạn, không phải giá hợp lệ |
| `money_from_text("19.90")` | `Decimal("19.90")` | Chuỗi khớp dạng chuẩn |
| `money_from_text("19.9")` | `ValueError` | Wire bắt buộc đúng hai chữ số lẻ |
| `money_from_text(19.90)` | `ValueError` | Số JSON không phải chuỗi tiền theo schema |

Không sửa ca thứ hai bằng `quantize()` rồi bỏ qua phép so sánh: chính phép so sánh sau lượng tử hóa mới ngăn làm tròn âm thầm.

**Bài 2.** Kiểm tra chính:

```python
from datetime import timedelta

source = datetime(
    2025, 2, 15, 16, 30,
    tzinfo=timezone(timedelta(hours=7)),
)
encoded = utc_to_text(source)
assert encoded == "2025-02-15T09:30:00.000000Z"
decoded = utc_from_text(encoded)
assert decoded == source
assert decoded.utcoffset() == timedelta(0)
```

Thời gian không có múi giờ bị `utc_to_text()` từ chối vì chưa xác định được thời điểm tuyệt đối. Chuỗi có sáu chữ số lẻ và `Z` được nhận; chuỗi không có phần giây lẻ bị từ chối theo dạng chuẩn của bài, dù về ý nghĩa nó có thể biểu diễn cùng thời điểm. Phép khứ hồi giữ thời điểm chứ không giữ offset `+07:00` ban đầu.

**Bài 3.** Bảng kết quả:

| Ca | Kết quả | Trường/khóa và giải thích |
|---|---|---|
| Thông điệp gốc | Chấp nhận | `lines` trở thành tuple hai `Line`, thứ tự `PEN`, `BOOK`; giá trở thành `Decimal` |
| Số lượng dòng hai là `true` | Từ chối | `lines[1].quantity`: boolean không được làm số nguyên nghiệp vụ |
| Dòng hai thiếu giá | Từ chối | `lines[1].unit_price`: tập trường không đầy đủ |
| Phiên bản bằng `2` | Từ chối | `schema_version`: bộ đọc v1 chưa công bố hỗ trợ v2 |
| Hai khóa `status` | Từ chối | `status`: hook phát hiện lặp ngay khi đọc JSON, trước khi khôi phục mô hình |

Ví dụ văn bản cho ca cuối là thay dòng `"status": "draft",` trong đề bằng `"status": "draft", "status": "confirmed",`. Không gọi `json.loads()` mặc định trước rồi mới chuyển qua bộ đọc của bài, vì như vậy dấu vết khóa trùng đã mất. Đường dẫn trong bảng giúp người học định vị lỗi; thông báo ngắn của chương trình mẫu chưa tự thêm toàn bộ đường dẫn lồng nhau.

**Bài 4.** Một phương án là schema v2 luôn yêu cầu hai trường mới. `delivery_date=null` nghĩa là chưa ấn định ngày; `note=null` nghĩa là chưa có ghi chú, còn `note=""` là người dùng đã để ghi chú trống. Thiếu một trong hai trường là lỗi cấu trúc, không tự đồng nhất với `null`. Client chỉ hỗ trợ v1 tiếp tục nhận/gửi v1 qua tuyến phiên bản thích hợp; không gửi v2 cho nó rồi kỳ vọng nó bỏ qua trường lạ.

Đoạn mở rộng sau dùng lại mô hình và các hàm của sản phẩm mẫu, nhưng giữ bộ đọc v1 nguyên vẹn:

```python
from datetime import date


@dataclass(frozen=True)
class OrderV2(Order):
    delivery_date: date | None
    note: str | None


def date_to_wire(value: date | None) -> str | None:
    if value is None:
        return None
    if type(value) is not date:
        raise ValueError("delivery_date phải là date, không phải datetime")
    return value.isoformat()


def date_from_wire(value: object) -> date | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("delivery_date phải là chuỗi hoặc null")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        raise ValueError("delivery_date không tồn tại trong lịch") from error
    if parsed.isoformat() != value:
        raise ValueError("delivery_date phải theo dạng YYYY-MM-DD")
    return parsed


def note_value(value: object) -> str | None:
    if value is not None and not isinstance(value, str):
        raise ValueError("note phải là chuỗi hoặc null")
    return value


def order_v2_to_wire(order: OrderV2) -> dict:
    if not isinstance(order, OrderV2):
        raise ValueError("Đầu vào phải là OrderV2")
    data = order_to_wire(order)
    data["schema_version"] = 2
    data["delivery_date"] = date_to_wire(order.delivery_date)
    data["note"] = note_value(order.note)
    return data


def order_v2_from_wire(value: object) -> OrderV2:
    base_fields = {"schema_version", "order_id", "status", "created_at", "lines"}
    data = require_record(value, base_fields | {"delivery_date", "note"})
    if type(data["schema_version"]) is not int or data["schema_version"] != 2:
        raise ValueError("Cần schema_version bằng 2")
    # Tái sử dụng quy tắc các trường nền, không sửa object đầu vào.
    base_wire = {key: data[key] for key in base_fields}
    base_wire["schema_version"] = 1
    base = order_from_wire(base_wire)
    return OrderV2(
        order_id=base.order_id,
        status=base.status,
        created_at=base.created_at,
        lines=base.lines,
        delivery_date=date_from_wire(data["delivery_date"]),
        note=note_value(data["note"]),
    )
```

Việc đặt phiên bản `1` trong bản sao `base_wire` chỉ là chi tiết tái sử dụng bộ kiểm tra nền đã biết; trước đó bộ đọc v2 đã kiểm tra phiên bản và đủ bảy trường. Không đổi phiên bản của payload chưa biết để “cố đọc” nó.

| Ca kiểm thử bổ sung | Kết quả mong đợi và lý do |
|---|---|
| Mô hình có `date(2025, 2, 20)` và `note=""` | Xuất `"delivery_date":"2025-02-20"`, `"note":""`; đọc lại giữ nguyên hai giá trị |
| Hai trường là `None` trong mô hình hoặc `null` ở wire | Chấp nhận, vì schema cho phép giá trị rỗng tường minh |
| Wire có `"delivery_date":"2025-02-30"` | `ValueError`, vì không có ngày đó trong lịch |
| Mô hình có `delivery_date=datetime(2025, 2, 20, 9, 0)` | `ValueError`, vì cần đúng kiểu `date`, không nhận lớp con `datetime` |
| Xóa hẳn `note` khỏi object v2 | `ValueError` do thiếu trường; khác với `"note":null` |
| Wire có `"delivery_date":"20250220"` | `ValueError` do khác dạng chuẩn, kể cả khi thư viện đọc được |

Khi mã hóa/đọc văn bản cho v2, giữ nguyên chính sách UTF-8, giới hạn kích thước, từ chối hằng số không chuẩn và hook khóa lặp của v1; chỉ thay hàm chuyển đổi mô hình ở ranh giới tương ứng. Như vậy việc thêm ngày giao không làm yếu quy tắc tiền, UUID, enum hoặc dòng hàng.

</details>

## Câu hỏi tự kiểm tra

1. Sau `json.loads()` thành công, điều gì còn thiếu để khẳng định một chuỗi là UUID của đơn hàng?
2. Vì sao `parse_float=Decimal` không thay được quy tắc tiền là chuỗi trong hợp đồng này?
3. Khi đổi tên `OrderStatus.CONFIRMED` trong mã mà giữ `value="confirmed"`, giao thức công khai có nhất thiết phải thay đổi không?
4. Khi nào dùng `date` thay vì một `datetime` được chuẩn hóa UTC? Điều gì có thể sai nếu tự thêm nửa đêm?
5. Vì sao `dataclasses.asdict()` và type hint chưa đủ để xuất dữ liệu lồng nhau an toàn?
6. Kiểm thử khứ hồi qua được nhưng client vẫn nhận một chuỗi chứa JSON thay vì object. Hai kiểm tra nào giúp phát hiện vấn đề này?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Cần biết schema gán ý nghĩa UUID cho trường, kiểm tra kiểu chuỗi, phân tích bằng `UUID` và đối chiếu dạng chuẩn theo hợp đồng. UUID đúng cú pháp chưa chứng minh đơn hàng tồn tại hoặc người gọi có quyền đọc.
2. Hook đó chỉ tác động lên số JSON có phần thập phân, không chuyển chuỗi tiền thành `Decimal`, không kiểm tra scale hay giới hạn. Nó cũng không buộc bên nhận khác dùng cùng kiểu số, nên không thay chính sách biểu diễn công khai.
3. Không nhất thiết: wire dùng `value` nên chuỗi công khai vẫn giữ nguyên. Mã Python sử dụng tên cũ phải được cập nhật, nhưng đó là tương thích nội bộ; thay đổi `value` mới trực tiếp tác động client theo hợp đồng này.
4. Dùng `date` cho một ngày trên lịch như ngày sinh hoặc ngày giao hàng không gắn giờ. Tự thêm nửa đêm rồi đổi múi giờ có thể làm ngày dịch sang hôm trước hoặc hôm sau, tạo ra thời điểm không thuộc ý nghĩa ban đầu.
5. `asdict()` mở dataclass nhưng vẫn để lại các kiểu đặc biệt; type hint không tự kiểm tra dữ liệu lúc chạy. Cần bộ chuyển đổi chọn trường và xác thực từng cấp, tránh lộ trường nội bộ hoặc nhận sai kiểu như boolean cho số lượng.
6. Kiểm tra riêng cây wire có đúng `dict`, giá tiền là `str` và các trường đúng hợp đồng; sau đó kiểm thử phản hồi API bằng cách giải mã JSON đúng một lần và xác nhận nhận được object, không phải `str`. Hai bước này bắt cả lỗi chuyển đổi đối xứng và lỗi mã hóa hai lần ở framework.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố kiểu wire, giá trị bắt buộc và chính sách `null`/thiếu trường cho từng trường của schema.
- [ ] Giá tiền xuất đúng hai chữ số lẻ; kiểm tra giá âm, vượt giới hạn, `NaN` và giá cần làm tròn đều bị từ chối.
- [ ] UUID và enum dùng dạng công khai đã chọn; có kiểm thử UUID không chuẩn và trạng thái chưa biết.
- [ ] Thời điểm không có múi giờ bị từ chối; ca offset khác UTC khôi phục đúng cùng thời điểm và đủ microsecond.
- [ ] Ngày theo lịch không bị ép thành thời điểm UTC; trường ngày từ chối `datetime` khi hợp đồng yêu cầu đúng `date`.
- [ ] Tất cả dòng lồng nhau được kiểm tra; số lượng boolean, mảng rỗng và mảng quá 100 dòng đều có ca từ chối.
- [ ] Khóa lặp ở ngoài cùng và trong dòng hàng bị chặn khi phân tích văn bản; trường thiếu/thừa bị chặn khi kiểm tra schema.
- [ ] Chỉ các trường được phép mới xuất ra wire; không xuất toàn bộ `__dict__` hoặc quan hệ ORM ngoài chủ đích.
- [ ] Có kiểm thử cấu trúc wire ngoài kiểm thử khứ hồi; mỗi ca lỗi dùng một bản dữ liệu gốc độc lập.
- [ ] CLI không trộn log vào `stdout`; API không mã hóa JSON hai lần; worker từ chối phiên bản chưa hỗ trợ.
- [ ] Có giới hạn thông điệp ở đầu vào dịch vụ; không ghi nguyên payload nhạy cảm hoặc traceback ra phản hồi công khai.

## Tổng kết

Khi hoàn thành, người học cần giải thích được không chỉ “dùng hàm nào” mà cả vì sao tiền là chuỗi, vì sao enum dùng giá trị ổn định, vì sao thời điểm cần múi giờ và vì sao mỗi cấp lồng nhau đều phải đi qua cùng một hợp đồng. Đó là nền tảng để dữ liệu đi qua CLI, API, cơ sở dữ liệu và worker nền mà không âm thầm đổi nghĩa.

## Tài liệu tham khảo

- [Python — `json`](https://docs.python.org/3/library/json.html): Tra cứu kiểu được hỗ trợ, `default`, `allow_nan`, `parse_float`, `parse_constant` và `object_pairs_hook` để mã hóa/đọc JSON có chính sách rõ ràng.
- [Python — `decimal`](https://docs.python.org/3/library/decimal.html): Tra cứu số thập phân chính xác, `quantize()`, ngữ cảnh tính toán và cách kiểm tra giá trị hữu hạn.
- [Python — `datetime`](https://docs.python.org/3/library/datetime.html): Tra cứu phân biệt aware/naive, `astimezone()`, `isoformat()`, `fromisoformat()` và kiểu `date`.
- [Python — `uuid`](https://docs.python.org/3/library/uuid.html): Tra cứu cách tạo/đọc UUID và các biểu diễn văn bản của định danh.
- [Python — `enum`](https://docs.python.org/3/library/enum.html): Tra cứu `name`, `value` và hành vi của enum để chọn biểu diễn wire ổn định.
- [Python — `dataclasses`](https://docs.python.org/3/library/dataclasses.html): Tra cứu hành vi dataclass và `asdict()` để phân biệt mở cấu trúc với xác thực hoặc tuần tự hóa các kiểu đặc biệt.
