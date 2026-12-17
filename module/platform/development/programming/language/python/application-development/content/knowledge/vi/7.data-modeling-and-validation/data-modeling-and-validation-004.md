# Phân biệt trường bắt buộc, giá trị mặc định, null và trường không được gửi

> **Trọng tâm bài học:** Phân biệt sự hiện diện của trường với miền giá trị được chấp nhận, rồi giữ đúng ý nghĩa đó từ JSON đến mô hình Python và thao tác cập nhật. **Nguyên tắc cốt lõi:** Chỉ áp dụng mặc định khi trường vắng mặt theo hợp đồng; không dùng `None`, truthiness hoặc giá trị bằng mặc định để suy đoán ý định của người gửi.

## Mục tiêu học tập

- Phân loại trường theo hai trục bắt buộc xuất hiện và cho phép null bằng bảng hợp đồng dữ liệu.
- Kiểm chứng sự khác nhau giữa thiếu khóa, `None`, chuỗi rỗng, `0` và `False` trong đầu vào Python.
- Viết bộ xác thực chỉ áp dụng mặc định cho trường vắng mặt, đồng thời trả lỗi riêng cho thiếu trường, null và sai kiểu.
- Thiết kế thao tác cập nhật một phần để phân biệt giữ nguyên, xóa và thay thế giá trị.
- Xây dựng kiểm thử chứng minh rằng tuần tự hóa và lưu dữ liệu không làm mất ý định cập nhật.

Một API nhận dữ liệu từ JSON, một lệnh CLI đọc tham số và một tác vụ nền đọc thông điệp đều phải trả lời hai câu hỏi riêng:

1. Trường này có phải xuất hiện trong đầu vào không?
2. Nếu xuất hiện, những giá trị nào của trường được chấp nhận?

Nhầm hai câu hỏi này thường tạo ra lỗi khó thấy: bỏ qua thông tin bắt buộc, ghi đè dữ liệu cũ khi cập nhật, hoặc biến `false` và `0` thành giá trị mặc định. Bài này xây dựng cách diễn giải nhất quán từ đầu vào đến mô hình Python và thao tác lưu dữ liệu.

## 1. Bốn khái niệm không thay thế cho nhau

### Trường bắt buộc: quy tắc về sự hiện diện

Một trường **bắt buộc** phải có mặt trong đầu vào. Với JSON object, điều đó có nghĩa là object có khóa tương ứng.

```json
{"phone": null}
```

Object trên **có trường `phone`**. Nó khác với:

```json
{}
```

Object thứ hai không có trường `phone`. Việc `phone` có được mang giá trị `null` hay không là quy tắc khác, không thể suy ra từ tính bắt buộc.

Một hợp đồng dữ liệu hoàn toàn có thể yêu cầu “phải gửi `phone`, nhưng được gửi `null`”. Quy tắc này buộc bên gửi phân biệt “đã xác nhận không có số điện thoại” với “chưa cung cấp thông tin”. Nếu nghiệp vụ không cần phân biệt như vậy, không nên đặt ra yêu cầu này chỉ vì mô hình Python thuận tiện hơn.

### Giá trị mặc định: cách xử lý khi không có đầu vào

Giá trị mặc định được áp dụng khi bên nhận **không nhận được trường**, tại tầng có trách nhiệm áp dụng mặc định.

Ví dụ, nếu `notifications_enabled` có mặc định là `false`:

- Không gửi trường: bên nhận có thể điền `false` theo hợp đồng.
- Gửi `false`: đây là lựa chọn rõ ràng của bên gửi, không phải dữ liệu bị thiếu.
- Gửi `null`: phải xét quy tắc cho phép null; không tự động chuyển thành `false`.

Trong bài này, “có mặc định” luôn mang nghĩa **điền khi trường vắng mặt**, không phải “thay thế mọi giá trị rỗng hoặc sai”. Một đầu vào không hợp lệ cần tạo lỗi thay vì âm thầm kích hoạt mặc định.

### Null: một giá trị được gửi tường minh

JSON có giá trị `null`; khi giải mã JSON bằng Python, giá trị đó trở thành `None`.

```python
import json

payload = json.loads('{"phone": null}')
assert "phone" in payload
assert payload["phone"] is None
```

`None` không nói được người gửi đã bỏ trường hay đã gửi `null` nếu bước xử lý trước đó làm mất dấu sự hiện diện của khóa. Nó cũng không tự có nghĩa là “xóa”, “không biết” hay “không áp dụng”. Ý nghĩa nghiệp vụ phải được hợp đồng quy định.

### Trường không được gửi: không có khóa trong đầu vào

“Không được gửi” trong bài này nghĩa là **bên gửi không gửi trường**, không phải “trường bị cấm gửi”. Đó là trạng thái vắng mặt, thường gọi là *missing*, *absent* hoặc *unset*.

Một object JSON không có giá trị `undefined`. Nếu cần biểu diễn trạng thái vắng mặt, bên gửi bỏ hẳn khóa. Nếu bên nhận cần giữ lại trạng thái này, không nên biến nó thành `None` quá sớm.

## 2. Tách sự hiện diện khỏi miền giá trị

Hai trục độc lập tạo ra bốn kiểu hợp đồng phổ biến:

| Phải xuất hiện? | Cho phép null? | Khi không gửi | Khi gửi `null` |
|---|---|---|---|
| Có | Không | Báo lỗi thiếu trường | Báo lỗi null không hợp lệ |
| Có | Có | Báo lỗi thiếu trường | Chấp nhận `None` |
| Không | Không | Để vắng mặt hoặc áp dụng mặc định đã công bố | Báo lỗi null không hợp lệ |
| Không | Có | Để vắng mặt hoặc áp dụng mặc định đã công bố | Chấp nhận `None` |

**Không bắt buộc** chưa đồng nghĩa với **có mặc định**. Ví dụ, một trường trong yêu cầu cập nhật có thể không bắt buộc, nhưng khi vắng mặt thì phải giữ nguyên dữ liệu hiện có, không điền một giá trị mới.

Một thiết kế cần chỉ rõ cả ba thông tin:

- Trường có bắt buộc xuất hiện ở thao tác này không?
- Nếu có mặt, trường có nhận null không, và còn ràng buộc giá trị nào khác?
- Nếu vắng mặt, hệ thống báo lỗi, điền mặc định hay giữ nguyên trạng thái?

Sơ đồ sau mô tả cách xử lý **một trường** tại ranh giới đầu vào. Chính sách vắng mặt được chọn theo từng thao tác, không dùng mặc định tạo mới cho bản vá.

```mermaid
flowchart TD
    A["Đọc object đầu vào"] --> B{"Có khóa của trường?"}
    B -->|Không| C{"Chính sách khi vắng mặt?"}
    C -->|Bắt buộc| D["Báo lỗi required"]
    C -->|Có mặc định| E["Điền mặc định đã công bố"]
    C -->|Cập nhật một phần| F["Giữ nguyên giá trị hiện tại"]
    B -->|Có| G{"Giá trị là null?"}
    G -->|Có| H{"Hợp đồng cho phép null?"}
    H -->|Không| I["Báo lỗi null_not_allowed"]
    H -->|Có| J["Chấp nhận None theo nghiệp vụ"]
    G -->|Không| K["Kiểm tra kiểu và ràng buộc giá trị"]
    E --> G
    K --> L{"Giá trị hợp lệ?"}
    L -->|Không| M["Báo lỗi kiểu hoặc giá trị"]
    L -->|Có| N["Đưa giá trị vào mô hình hoặc tập thay đổi"]
    J --> N
```

### Rỗng không phải null, và sai kiểu không phải thiếu

Các giá trị sau khác nhau:

```json
{
  "text": "",
  "items": [],
  "count": 0,
  "enabled": false,
  "other": null
}
```

Tất cả năm trường đều có mặt. Chuỗi rỗng, danh sách rỗng, số không và boolean `false` có thể là những giá trị hợp lệ. Nếu nghiệp vụ cấm chuỗi rỗng, đó là ràng buộc bổ sung, không phải phép kiểm tra trường bắt buộc.

Tương tự, chuỗi `"null"` là một chuỗi, không phải JSON `null`. Một chuỗi không biến thành số hoặc boolean chỉ vì nó trông giống giá trị mong đợi. Chính sách chuyển kiểu cần được quy định riêng.

## 3. Những phép kiểm tra Python dễ gây nhầm

### Dùng phép kiểm tra khóa khi cần biết trường có được gửi không

```python
payload = {"phone": None, "notifications_enabled": False}

assert "phone" in payload
assert payload["phone"] is None
assert "bio" not in payload
```

Hai cách viết sau không trả lời cùng một câu hỏi:

```python
if "phone" in payload:
    # Người gửi đã cung cấp trường, dù giá trị có thể là None.
    pass

if payload.get("phone") is not None:
    # Giá trị lấy được không phải None.
    # Không phân biệt được thiếu khóa với khóa có giá trị None.
    pass
```

`dict.get(key, default)` trả về `default` khi **thiếu khóa**, không phải khi giá trị tại khóa là `None`:

```python
assert {}.get("phone", "fallback") == "fallback"
assert {"phone": None}.get("phone", "fallback") is None
```

Vì vậy, `.get()` không xấu; vấn đề là có cần giữ lại sự khác biệt giữa thiếu trường và null hay không.

### Không dùng truthiness để quyết định áp dụng mặc định

```python
# Sai nếu 0, False hoặc chuỗi rỗng có ý nghĩa hợp lệ:
quantity = payload.get("quantity") or 10
```

Biểu thức trên đổi cả `0`, `None`, `False` và chuỗi rỗng thành `10`. Nếu `quantity` nhận số không hợp lệ hay boolean, nó còn che giấu lỗi kiểu dữ liệu.

Cách xử lý đúng tách hai bước:

```python
raw_quantity = payload["quantity"] if "quantity" in payload else 10

# bool là lớp con của int trong Python; phải loại riêng nếu hợp đồng chỉ nhận số nguyên.
if isinstance(raw_quantity, bool) or not isinstance(raw_quantity, int):
    raise ValueError("quantity phải là số nguyên")
if raw_quantity < 0:
    raise ValueError("quantity không được âm")

quantity = raw_quantity
```

### Khi cần, dùng sentinel để biểu diễn vắng mặt

Một *sentinel* là đối tượng riêng đại diện cho trạng thái đặc biệt:

```python
NOT_GIVEN = object()
data = {"bio": None}
raw = data.get("bio", NOT_GIVEN)

if raw is NOT_GIVEN:
    action = "giữ nguyên"
elif raw is None:
    action = "xóa nội dung"
else:
    action = "xác thực rồi thay thế"

assert action == "xóa nội dung"
```

So sánh sentinel bằng `is`, không dùng `==` và không dùng một chuỗi như `"MISSING"` mà người dùng cũng có thể nhập. Sentinel chỉ phục vụ xử lý nội bộ; không lưu nó vào cơ sở dữ liệu hoặc đưa trực tiếp vào JSON.

Với dictionary đầu vào, `"bio" in data` thường đã đủ. Sentinel hữu ích khi một hàm cần nhận cả ba trạng thái mà không mang theo nguyên dictionary.

## 4. Annotation và mặc định trong mô hình Python

Annotation mô tả kiểu, không thay thế việc xác thực dữ liệu không tin cậy. Đồng thời, annotation cho phép `None` không tự làm đối số trở thành không bắt buộc.

```python
def record_phone(phone: str | None):
    return phone

record_phone(None)  # Có đối số; giá trị là None.
# record_phone()    # TypeError: thiếu đối số bắt buộc.
```

Ngược lại, hàm sau có mặc định nên có thể gọi mà không truyền đối số:

```python
def record_phone_with_default(phone: str | None = None):
    return phone

assert record_phone_with_default() is None
assert record_phone_with_default(None) is None
```

Ở hàm thứ hai, nếu chỉ nhìn biến `phone` trong thân hàm thì không còn biết người gọi đã bỏ đối số hay truyền `None`. Điều này chấp nhận được khi hai trường hợp cùng ý nghĩa; nếu cần phân biệt thì phải dùng sentinel hoặc lưu thông tin hiện diện riêng.

Cách viết `Optional[str]` trong `typing` cũng mang nghĩa `str | None`, không có nghĩa “trường có thể bị bỏ khỏi đầu vào”.

### Dataclass: bắt buộc khi khởi tạo chưa phải xác thực đầu vào

Các ví dụ từ đây dùng Python 3.10 trở lên và thư viện chuẩn:

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Profile:
    display_name: str
    phone: str | None
    bio: str | None = None
    notifications_enabled: bool = False
```

Trong mô hình này:

- `display_name` không có mặc định nên phải truyền vào hàm khởi tạo.
- `phone` cũng phải truyền, dù annotation cho phép `None`.
- `bio` và `notifications_enabled` có thể không truyền vì đã có mặc định.

Dataclass không tự kiểm tra các kiểu annotation lúc chạy. `Profile(display_name=None, phone=123)` vẫn có thể được khởi tạo dù trái với hợp đồng mong muốn. Cần một ranh giới xác thực trước khi dữ liệu đi vào nghiệp vụ.

Các trường không có mặc định được đặt trước các trường có mặc định trong ví dụ. Với mặc định là collection có thể thay đổi, dùng factory thay vì dùng chung một đối tượng:

```python
from dataclasses import dataclass, field

@dataclass
class SubscriptionOptions:
    channels: list[str] = field(default_factory=list)
```

Factory tạo một danh sách mới cho mỗi instance. Nó không có nghĩa là đầu vào `channels: null` được phép hoặc tự trở thành danh sách rỗng. Quy tắc đầu vào vẫn phải được xử lý riêng.

## 5. Ví dụ hoàn chỉnh: tạo hồ sơ qua API hoặc tác vụ nền

Giả sử ứng dụng Python nhận object có hợp đồng sau:

| Trường | Bắt buộc khi tạo? | Cho phép null? | Khi vắng mặt | Ràng buộc khác |
|---|---|---|---|---|
| `display_name` | Có | Không | Báo lỗi | Chuỗi không rỗng sau khi bỏ khoảng trắng đầu/cuối |
| `phone` | Có | Có | Báo lỗi | Nếu khác null thì là chuỗi không rỗng |
| `bio` | Không | Có | Điền `None` | Nếu khác null thì là chuỗi không rỗng |
| `notifications_enabled` | Không | Không | Điền `False` | Phải là boolean thực sự |

`phone` bắt buộc nhưng cho phép null là quyết định có chủ ý: ứng dụng cần biết bên gửi đã xác nhận có hoặc không có số điện thoại. Bài này chưa kiểm tra định dạng số điện thoại; một chuỗi không rỗng chưa đủ để kết luận đó là số hợp lệ trong sản phẩm thực tế.

Hệ thống cũng từ chối khóa không được khai báo để lỗi gõ tên trường không bị bỏ qua. Chính sách này cần được công bố cho client.

### Xác thực trước, tạo mô hình sau

Đoạn mã dưới dùng lại lớp `Profile` ở phần trước. `InputError` mang tên trường và mã lỗi để tầng HTTP, CLI hoặc consumer thông điệp có thể trình bày lỗi theo cách phù hợp mà không lặp lại logic nghiệp vụ.

```python
class InputError(ValueError):
    def __init__(self, field: str, code: str):
        self.field = field
        self.code = code
        super().__init__(f"{field}: {code}")


ALLOWED_FIELDS = {"display_name", "phone", "bio", "notifications_enabled"}


def as_object(payload: object) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise InputError("$", "expected_object")
    if any(not isinstance(key, str) for key in payload):
        raise InputError("$", "invalid_key_type")
    unknown = set(payload) - ALLOWED_FIELDS
    if unknown:
        raise InputError(sorted(unknown)[0], "unknown_field")
    return payload


def required(data: dict[str, object], field: str) -> object:
    if field not in data:
        raise InputError(field, "required")
    return data[field]


def non_empty_text(value: object, field: str) -> str:
    if value is None:
        raise InputError(field, "null_not_allowed")
    if not isinstance(value, str):
        raise InputError(field, "expected_string")
    text = value.strip()
    if not text:
        raise InputError(field, "empty_string")
    return text


def nullable_text(value: object, field: str) -> str | None:
    if value is None:
        return None
    return non_empty_text(value, field)


def boolean(value: object, field: str) -> bool:
    if value is None:
        raise InputError(field, "null_not_allowed")
    if not isinstance(value, bool):
        raise InputError(field, "expected_boolean")
    return value


def parse_create_profile(payload: object) -> Profile:
    data = as_object(payload)

    display_name = non_empty_text(required(data, "display_name"), "display_name")
    phone = nullable_text(required(data, "phone"), "phone")

    raw_bio = data["bio"] if "bio" in data else None
    raw_notifications = (
        data["notifications_enabled"]
        if "notifications_enabled" in data
        else False
    )

    return Profile(
        display_name=display_name,
        phone=phone,
        bio=nullable_text(raw_bio, "bio"),
        notifications_enabled=boolean(raw_notifications, "notifications_enabled"),
    )
```

Điểm quan trọng không nằm ở số lượng hàm mà ở thứ tự xử lý:

1. Xác nhận đầu vào là object và tên trường được phép.
2. Kiểm tra sự hiện diện cho trường bắt buộc.
3. Chỉ áp dụng mặc định cho trường vắng mặt được phép có mặc định.
4. Kiểm tra null, kiểu và ràng buộc giá trị.
5. Tạo đối tượng để nghiệp vụ sử dụng.

Ví dụ này báo lỗi đầu tiên gặp được. Một ứng dụng có thể gom nhiều lỗi, nhưng vẫn phải giữ được khác biệt giữa `required`, `null_not_allowed` và lỗi kiểu. Không nên trả lại nguyên dữ liệu nhạy cảm trong thông báo lỗi.

### Kết quả của một số đầu vào

| Đầu vào | Kết quả |
|---|---|
| `{}` | Lỗi `display_name: required` |
| `{"display_name": "An"}` | Lỗi `phone: required` |
| `{"display_name": null, "phone": null}` | Lỗi `display_name: null_not_allowed` |
| `{"display_name": "An", "phone": null}` | Hợp lệ; `bio=None`, `notifications_enabled=False` |
| `{"display_name": "An", "phone": ""}` | Lỗi `phone: empty_string` |
| `{"display_name": "An", "phone": null, "notifications_enabled": false}` | Hợp lệ; giữ nguyên `False` |
| `{"display_name": "An", "phone": null, "notifications_enabled": null}` | Lỗi `notifications_enabled: null_not_allowed` |
| `{"display_name": "An", "phone": null, "notifications_enabled": "false"}` | Lỗi `notifications_enabled: expected_boolean` |

Ở ví dụ tạo mới, `bio` không gửi và `bio: null` cùng tạo ra `None`. Đây là sự gộp trạng thái **được thiết kế trước**, không phải một quy luật áp dụng cho mọi thao tác.

### Luồng đầu-cuối và sản phẩm đầu ra

Một consumer nhận thông điệp tạo hồ sơ của Minh. Sau khi đặt định nghĩa `Profile` ở mục 4 và các hàm xác thực ở mục 5 vào cùng file theo thứ tự xuất hiện, thêm đoạn sau để giải mã, xác thực và xuất kết quả JSON. Đây là phép chạy trong bộ nhớ, chưa thực hiện ghi cơ sở dữ liệu hay gửi thông báo.

```python
import json
from dataclasses import asdict

message = '{"display_name": "  Minh  ", "phone": null, "notifications_enabled": false}'
profile = parse_create_profile(json.loads(message))
result = json.dumps(asdict(profile), ensure_ascii=False)
print(result)
assert profile == Profile("Minh", None, None, False)

try:
    parse_create_profile({"display_name": "Minh", "phone": None,
                          "notifications_enabled": None})
except InputError as exc:
    assert (exc.field, exc.code) == ("notifications_enabled", "null_not_allowed")
    print(json.dumps({"field": exc.field, "code": exc.code}))
else:
    raise AssertionError("Không được nhận null cho thông báo")
```

Đầu ra hoàn chỉnh gồm hồ sơ hợp lệ và lỗi của nhánh ngoại lệ, mỗi dòng là một object JSON riêng:

```text
{"display_name": "Minh", "phone": null, "bio": null, "notifications_enabled": false}
{"field": "notifications_enabled", "code": "null_not_allowed"}
```

Ba quyết định thiết kế cần đối chiếu khi tích hợp:

1. **Tách kiểm tra hiện diện khỏi kiểm tra giá trị:** `required()` vẫn buộc gửi `phone`, trong khi `nullable_text()` chấp nhận `None`. Nếu gộp hai bước bằng `.get()`, ứng dụng sẽ không biết người gửi đã xác nhận không có điện thoại hay chưa gửi thông tin.
2. **Chuẩn hóa có giới hạn, không đoán kiểu:** bỏ khoảng trắng ngoài tên là quy tắc đã công bố, nhưng không ép chuỗi `"false"` thành boolean. Nhờ vậy dữ liệu sai không âm thầm thay đổi hành vi thông báo.
3. **Chỉ tạo mô hình sau khi kiểm tra toàn bộ đầu vào:** dataclass bất biến chứa dữ liệu đã được xác thực, còn `InputError` chỉ mang tên trường và mã lỗi để các tầng API, CLI và consumer dùng lại mà không lộ giá trị nhạy cảm.

Nhánh ngoại lệ trên dừng trước khi trả `Profile`, nên tầng lưu trữ không được ghi hồ sơ từ đầu vào đó. Nếu thông điệp không phải JSON hợp lệ thì `json.loads()` phát sinh `json.JSONDecodeError` trước cả xác thực trường; tầng tiếp nhận cần bắt lỗi giải mã riêng và cũng không ghi dữ liệu. Khi tạo hồ sơ thành công, xuất `bio: null` là chủ ý của hợp đồng tạo mới, không phải định dạng bản vá để chuyển tiếp.

## 6. Cập nhật một phần: không gửi không có nghĩa là xóa

Trong API cập nhật một phần, điều quan trọng nhất là giữ được ý định của người gửi. Giả sử endpoint quy định:

| Trạng thái trong yêu cầu | Ý nghĩa |
|---|---|
| Không có khóa | Không thay đổi trường hiện tại |
| Có khóa, giá trị `null` | Xóa giá trị nếu trường cho phép null; nếu không thì báo lỗi |
| Có khóa, giá trị khác null | Xác thực rồi thay thế giá trị hiện tại |

Đây là **hợp đồng cụ thể của endpoint**, không phải điều tự động có được chỉ vì HTTP method là `PATCH`. Định dạng bản vá và ý nghĩa của null cần được tài liệu hóa. Một định dạng bản vá khác có thể quy định thao tác xóa riêng.

### Vì sao không dùng nguyên mô hình tạo mới cho bản vá?

Giả sử hồ sơ đang bật thông báo. Client chỉ gửi:

```json
{"display_name": "An Nguyễn"}
```

Nếu bộ xử lý cập nhật điền mặc định `notifications_enabled=False` rồi ghi toàn bộ đối tượng, nó sẽ tắt thông báo ngoài ý muốn. Client không yêu cầu thay đổi đó.

Tương tự, bộ xử lý tự điền `bio=None` sẽ xóa phần giới thiệu dù client chưa đụng đến trường này. Mặc định hợp lệ cho tạo mới không nhất thiết hợp lệ cho cập nhật.

### Chỉ xác thực và áp dụng những trường thực sự có mặt

Đoạn sau dùng lại các hàm xác thực ở phần trước:

```python
from dataclasses import replace


def apply_profile_patch(current: Profile, payload: object) -> Profile:
    data = as_object(payload)
    changes = {}

    if "display_name" in data:
        changes["display_name"] = non_empty_text(
            data["display_name"], "display_name"
        )
    if "phone" in data:
        changes["phone"] = nullable_text(data["phone"], "phone")
    if "bio" in data:
        changes["bio"] = nullable_text(data["bio"], "bio")
    if "notifications_enabled" in data:
        changes["notifications_enabled"] = boolean(
            data["notifications_enabled"], "notifications_enabled"
        )

    return replace(current, **changes)
```

Không có lời gọi `required()` trong bản vá: từng trường đều được phép vắng mặt. Tuy nhiên, khi trường có mặt, quy tắc kiểu và null vẫn được giữ nguyên.

```python
current = Profile(
    display_name="An",
    phone="0900000000",
    bio="Lập trình viên Python",
    notifications_enabled=True,
)

unchanged = apply_profile_patch(current, {})
assert unchanged == current

renamed = apply_profile_patch(current, {"display_name": "An Nguyễn"})
assert renamed.display_name == "An Nguyễn"
assert renamed.bio == current.bio
assert renamed.notifications_enabled is True

cleared = apply_profile_patch(current, {"bio": None})
assert cleared.bio is None
assert cleared.phone == current.phone

muted = apply_profile_patch(current, {"notifications_enabled": False})
assert muted.notifications_enabled is False
```

Trong ví dụ, `replace()` tạo một đối tượng mới trong bộ nhớ và chỉ thay các thuộc tính đã chỉ định. Khi nối với cơ sở dữ liệu, nên giữ tập `changes` đã xác thực để câu lệnh cập nhật cũng chỉ tác động đến các cột tương ứng. Không nên đọc một bản ghi cũ rồi ghi đè toàn bộ cột nếu việc đó có thể làm mất cập nhật đồng thời của người khác. Khóa phiên bản hoặc giao dịch là lớp xử lý bổ sung, không thay thế việc phân biệt trường vắng mặt.

Một bản vá rỗng có thể được chấp nhận như thao tác không làm gì, như ví dụ này, hoặc bị từ chối theo nghiệp vụ. Đó là quyết định riêng cần được ghi rõ.

## 7. Giữ nguyên ý nghĩa qua các tầng ứng dụng

### API, CLI và tác vụ nền có cách biểu diễn khác nhau

- **JSON API:** khóa không có và khóa có giá trị `null` phân biệt rõ ở dictionary sau giải mã.
- **CLI:** không truyền tùy chọn khác với truyền chuỗi rỗng. Tùy chọn xóa giá trị thường cần cú pháp rõ ràng, chẳng hạn một cờ xóa riêng. Chuỗi `"None"` không tự trở thành Python `None`.
- **Biến môi trường:** biến không tồn tại khác biến có giá trị `""`. Chuỗi `"false"` cũng không thể được kiểm tra bằng `bool(value)` vì chuỗi không rỗng là truthy.
- **Thông điệp tác vụ nền:** consumer nên xác thực hợp đồng như đầu vào API. Đừng mặc định rằng mọi producer đều có cùng phiên bản và luôn gửi đủ trường.

Có thể tái sử dụng hàm xác thực nghiệp vụ, nhưng tầng tiếp nhận cần chuyển đầu vào sang biểu diễn trung gian theo quy tắc được công bố. Không nên để mỗi endpoint, lệnh CLI và worker tự chọn một ý nghĩa khác cho cùng một trường.

### Giá trị mặc định ở Python khác mặc định ở cơ sở dữ liệu

Một cột có mặc định không có nghĩa là mọi dữ liệu thiếu hoặc null đều tự được sửa:

- Mặc định trong bộ xác thực chạy trước khi gửi lệnh lưu dữ liệu.
- Mặc định trong mô hình Python chạy khi khởi tạo theo cơ chế của mô hình đó.
- Mặc định ở cơ sở dữ liệu thường được dùng khi lệnh chèn bỏ qua cột hoặc yêu cầu dùng mặc định theo cú pháp của hệ quản trị.
- Gửi `NULL` tường minh không nên được coi là cách yêu cầu mặc định. Cần kiểm tra hành vi của hệ quản trị và ORM đang dùng.
- Ràng buộc `NOT NULL` không kiểm tra rằng client đã gửi trường; một mặc định có thể làm cho giá trị được lưu luôn khác null dù đầu vào không có khóa.

Nếu cả API và cơ sở dữ liệu cùng đặt mặc định, phải bảo đảm hai tầng không mâu thuẫn. Ví dụ, API mặc định tắt thông báo nhưng cơ sở dữ liệu mặc định bật sẽ cho kết quả khác nhau giữa những đường ghi khác nhau.

### Tuần tự hóa có thể làm mất thông tin hiện diện

Sau bước tạo `Profile`, trạng thái `bio` bị bỏ khỏi đầu vào và trạng thái `bio: null` đã được gộp thành `None`. Chỉ nhìn đối tượng đó thì không thể khôi phục ý định ban đầu.

Nếu cần giữ thông tin cho bản vá, kiểm toán hoặc chuyển tiếp thông điệp, lưu tập trường thực sự được gửi, dùng một mô hình đầu vào riêng hoặc giữ dictionary đã xác thực. Không cố suy ngược bằng cách so sánh giá trị với mặc định: client có thể đã chủ động gửi đúng giá trị mặc định.

Ba chính sách xuất dữ liệu sau cũng khác nhau:

- Bỏ trường không được thiết lập tường minh.
- Bỏ trường có giá trị `None`.
- Bỏ trường có giá trị bằng mặc định.

Ví dụ, với yêu cầu `{"bio": null}`, bỏ mọi trường có `None` sẽ làm mất yêu cầu xóa. Với `{"notifications_enabled": false}`, bỏ mọi trường bằng mặc định sẽ làm mất yêu cầu tắt thông báo. Khi dùng một thư viện mô hình hóa dữ liệu, cần kiểm tra chính xác chính sách xuất nào đang được bật thay vì coi chúng là tương đương.

## 8. Kiểm thử bằng những cặp đầu vào gần giống nhau

Không chỉ kiểm thử trường hợp hợp lệ. Với mỗi trường, cần có các ca: vắng mặt, null, giá trị hợp lệ, giá trị biên và sai kiểu. Riêng bản vá phải kiểm tra cả dữ liệu sau cập nhật lẫn các trường **không được phép thay đổi**.

Có thể dùng các hàm đã viết để kiểm tra một số điều kiện cốt lõi:

```python
def expect_error(operation, field: str, code: str):
    try:
        operation()
    except InputError as exc:
        assert (exc.field, exc.code) == (field, code)
    else:
        raise AssertionError("Đầu vào đáng lẽ phải bị từ chối")


expect_error(
    lambda: parse_create_profile({"display_name": "An"}),
    "phone",
    "required",
)
expect_error(
    lambda: parse_create_profile({"display_name": None, "phone": None}),
    "display_name",
    "null_not_allowed",
)
expect_error(
    lambda: parse_create_profile({
        "display_name": "An",
        "phone": None,
        "notifications_enabled": None,
    }),
    "notifications_enabled",
    "null_not_allowed",
)

created = parse_create_profile({"display_name": "An", "phone": None})
assert created.phone is None
assert created.bio is None
assert created.notifications_enabled is False

existing = Profile("An", "0900000000", "Nội dung cũ", True)
assert apply_profile_patch(existing, {}).bio == "Nội dung cũ"
assert apply_profile_patch(existing, {"bio": None}).bio is None
assert apply_profile_patch(existing, {"notifications_enabled": False}).notifications_enabled is False

expect_error(
    lambda: apply_profile_patch(existing, {"notifications_enabled": 0}),
    "notifications_enabled",
    "expected_boolean",
)
```

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `payload.get("bio") is None` để nhận diện trường bị bỏ qua | `.get()` trả `None` cả khi thiếu khóa lẫn khi gửi null; yêu cầu xóa có thể bị hiểu thành giữ nguyên | Kiểm tra `"bio" in payload`, hoặc dùng `payload.get("bio", NOT_GIVEN)` rồi so sánh sentinel bằng `is` |
| Dùng `value or default` cho `stock` hoặc cờ thông báo | `0` và `False` là falsy nhưng có thể hợp lệ; lựa chọn của client bị thay đổi | Dùng `payload["stock"] if "stock" in payload else 0`, rồi xác thực kiểu và miền giá trị |
| Cho rằng `phone: Optional[str]` khiến tham số được phép không truyền | Annotation mô tả miền kiểu, không cung cấp mặc định; lời gọi thiếu đối số vẫn lỗi, dataclass cũng không tự xác thực kiểu | Giữ `phone: Optional[str]` nếu bắt buộc nhưng nullable; chỉ thêm `= None` khi hợp đồng cho phép bỏ đối số và bổ sung xác thực ở ranh giới |
| Dùng bộ tạo hồ sơ để xử lý bản vá rồi ghi tất cả cột | Mặc định tạo mới xóa `bio` hoặc tắt thông báo mà client không yêu cầu | Tách bộ xử lý bản vá, chỉ thêm khóa thực sự có mặt vào `changes`; kiểm thử rằng bản vá rỗng không đổi bản ghi |
| Bỏ mọi `None` hoặc mọi giá trị bằng mặc định khi xuất bản vá | `bio: null` và `notifications_enabled: false` có ý nghĩa tường minh nhưng bị loại; bên nhận không thực hiện thao tác mong muốn | Xuất từ tập khóa đã được gửi và đã xác thực; không lọc theo giá trị nếu hợp đồng bản vá cần giữ null hoặc `False` |
| Chấp nhận boolean làm số nguyên vì `isinstance(False, int)` đúng | Trong Python, `bool` là lớp con của `int`; số lượng `false` bị nhận như `0` dù sai hợp đồng | Từ chối `isinstance(value, bool)` trước khi nhận `int`; kiểm thử cả `0` hợp lệ và `False` không hợp lệ |
| Gửi `NULL` xuống cơ sở dữ liệu để yêu cầu mặc định | Giá trị null tường minh không tương đương bỏ cột; có thể vi phạm `NOT NULL` hoặc lưu null thay vì mặc định | Khi hợp đồng yêu cầu dùng mặc định cơ sở dữ liệu, bỏ cột khỏi lệnh chèn hoặc dùng cú pháp mặc định phù hợp; kiểm thử hành vi ORM và hệ quản trị đang triển khai |

## Bài thực hành

### Bài 1. Đọc hợp đồng tạo hồ sơ

Dùng đúng hợp đồng `Profile` ở mục 5. Với bốn đầu vào độc lập dưới đây, ghi kết quả là các giá trị của `Profile` sau chuẩn hóa, hoặc cặp `(field, code)` của lỗi đầu tiên. Giải thích vì sao thiếu trường và null có thể cho kết quả khác nhau.

1. `{"display_name": "  Lan  ", "phone": null}`
2. `{"display_name": "Lan"}`
3. `{"display_name": "Lan", "phone": null, "notifications_enabled": null}`
4. `{"display_name": "Lan", "phone": "  ", "bio": null}`

### Bài 2. Mặc định số lượng không che lỗi kiểu

Viết `parse_limit(payload)` nhận dictionary chỉ chứa tối đa khóa `limit`; mặc định là `10` khi thiếu khóa. Nếu được gửi, `limit` phải là số nguyên không âm, không nhận boolean, null, chuỗi hoặc số thực. Khóa lạ và đầu vào không phải dictionary phải bị từ chối bằng `ValueError`. Đầu ra là số nguyên hợp lệ; bổ sung kiểm thử cho `{}`, `{"limit": 0}`, `{"limit": false}`, `{"limit": null}`, `{"limit": -1}` và `{"limti": 3}`. Trong mã Python, đổi JSON `false`/`null` thành `False`/`None`.

### Bài 3. Giữ ba trạng thái của ghi chú

Viết `note_action(payload)` nhận dictionary chỉ chứa tối đa khóa `note`. Thiếu `note` trả `("keep", None)`; null trả `("clear", None)`; chuỗi không rỗng sau `strip()` trả `("replace", chuỗi_đã_chuẩn_hóa)`. Từ chối kiểu khác, chuỗi trắng, khóa lạ và đầu vào không phải dictionary bằng `ValueError`. Dùng sentinel để giữ trạng thái thiếu khóa; kiểm thử độc lập `{}`, `{"note": null}`, `{"note": "  Gọi lại  "}` và `{"note": "  "}`. Kết quả hành động phải được quyết định trước khi xuất sang JSON để không làm mất trạng thái thiếu.

### Bài 4. Thiết kế tạo mới và cập nhật sản phẩm

Thiết kế đầu vào tạo mới và cập nhật một sản phẩm với các yêu cầu sau:

- `name` bắt buộc khi tạo, không được null hoặc rỗng sau khi loại khoảng trắng.
- `stock` không bắt buộc khi tạo, mặc định `0`, chỉ chấp nhận số nguyên không âm và không nhận boolean.
- `description` không bắt buộc, cho phép null. Khi tạo mà không gửi thì lưu `None`.
- Khi cập nhật, không gửi trường nào thì giữ nguyên trường đó; `description: null` xóa mô tả; `stock: null` là lỗi.

Hãy lập bảng hợp đồng trước khi viết mã. Sau đó viết kiểm thử phân biệt `stock` vắng mặt, `stock: 0`, `stock: false` và `stock: null`; phân biệt `description` vắng mặt với `description: null` khi bản ghi đang có mô tả.

Đầu ra gồm bảng hợp đồng, hai hàm `parse_create_product(payload)` và `apply_product_patch(current, payload)` trả dictionary đã xác thực, cùng các assertion. `description` khác null phải là chuỗi không rỗng sau `strip()`; từ chối khóa lạ ở cả hai thao tác. Dùng bản ghi hiện tại `{"name": "Bút", "stock": 7, "description": "Mực xanh"}` để chứng minh bản vá chỉ đổi trường đã gửi và không sửa trực tiếp dictionary gốc.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

1. `Profile("Lan", None, None, False)`: tên được `strip()`, `phone` có mặt và nhận null, hai trường tùy chọn dùng mặc định.
2. `("phone", "required")`: nullable không loại bỏ yêu cầu phải có khóa.
3. `("notifications_enabled", "null_not_allowed")`: mặc định `False` chỉ dùng khi vắng mặt, không sửa null.
4. `("phone", "empty_string")`: chuỗi trắng được chuẩn hóa thành rỗng, khác null và không hợp lệ theo hợp đồng.

**Bài 2.** Dùng phép kiểm tra khóa trước khi xác thực để chỉ điền mặc định khi thiếu. Loại boolean riêng vì `bool` kế thừa `int`.

```python
def parse_limit(payload):
    if not isinstance(payload, dict) or set(payload) - {"limit"}:
        raise ValueError("object hoặc khóa không hợp lệ")
    value = payload["limit"] if "limit" in payload else 10
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("limit phải là số nguyên không âm, không nhận bool")
    return value


assert parse_limit({}) == 10
assert parse_limit({"limit": 0}) == 0
for bad in ({"limit": False}, {"limit": None}, {"limit": -1}, {"limti": 3}):
    try:
        parse_limit(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"Đáng lẽ phải từ chối {bad!r}")
```

**Bài 3.** Sentinel khác `None` nên phân biệt thiếu với yêu cầu xóa. Kiểm tra chuỗi riêng tránh biến `0` hoặc boolean thành nội dung ghi chú.

```python
NOTE_NOT_GIVEN = object()


def note_action(payload):
    if not isinstance(payload, dict) or set(payload) - {"note"}:
        raise ValueError("object hoặc khóa không hợp lệ")
    raw = payload.get("note", NOTE_NOT_GIVEN)
    if raw is NOTE_NOT_GIVEN:
        return ("keep", None)
    if raw is None:
        return ("clear", None)
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("note phải là chuỗi không rỗng hoặc null")
    return ("replace", raw.strip())


assert note_action({}) == ("keep", None)
assert note_action({"note": None}) == ("clear", None)
assert note_action({"note": "  Gọi lại  "}) == ("replace", "Gọi lại")
try:
    note_action({"note": "  "})
except ValueError:
    pass
else:
    raise AssertionError("Không nhận chuỗi trắng")
```

**Bài 4.** Bảng sau tách chính sách hiện diện khỏi chính sách giá trị. Mã dùng lại `InputError`, `required()`, `non_empty_text()` và `nullable_text()` ở mục 5 cùng `expect_error()` ở mục 8, nhưng không dùng `as_object()` vì tập khóa sản phẩm khác hồ sơ.

| Trường | Tạo mới khi thiếu | Cập nhật khi thiếu | Khi được gửi |
|---|---|---|---|
| `name` | Lỗi `required` | Giữ nguyên | Chuỗi không rỗng sau `strip()`, không null |
| `stock` | Điền `0` | Giữ nguyên | Số nguyên không âm, không boolean, không null |
| `description` | Điền `None` | Giữ nguyên | Null hoặc chuỗi không rỗng sau `strip()` |

```python
def product_object(payload):
    if not isinstance(payload, dict):
        raise InputError("$", "expected_object")
    if any(not isinstance(key, str) for key in payload):
        raise InputError("$", "invalid_key_type")
    unknown = set(payload) - {"name", "stock", "description"}
    if unknown:
        raise InputError(sorted(unknown)[0], "unknown_field")
    return payload


def stock_value(value):
    if value is None:
        raise InputError("stock", "null_not_allowed")
    if isinstance(value, bool) or not isinstance(value, int):
        raise InputError("stock", "expected_integer")
    if value < 0:
        raise InputError("stock", "negative_value")
    return value


def parse_create_product(payload):
    data = product_object(payload)
    return {
        "name": non_empty_text(required(data, "name"), "name"),
        "stock": stock_value(data["stock"] if "stock" in data else 0),
        "description": nullable_text(
            data["description"] if "description" in data else None, "description"
        ),
    }


def apply_product_patch(current, payload):
    data = product_object(payload)
    changes = {}
    if "name" in data:
        changes["name"] = non_empty_text(data["name"], "name")
    if "stock" in data:
        changes["stock"] = stock_value(data["stock"])
    if "description" in data:
        changes["description"] = nullable_text(data["description"], "description")
    return {**current, **changes}


assert parse_create_product({"name": "Bút"}) == {
    "name": "Bút", "stock": 0, "description": None
}
assert parse_create_product({"name": "Bút", "stock": 0})["stock"] == 0
current_product = {"name": "Bút", "stock": 7, "description": "Mực xanh"}
assert apply_product_patch(current_product, {}) == current_product
assert apply_product_patch(current_product, {"stock": 0})["stock"] == 0
assert apply_product_patch(current_product, {"description": None}) == {
    "name": "Bút", "stock": 7, "description": None
}
assert current_product["description"] == "Mực xanh"
for invalid, code in ((False, "expected_integer"), (None, "null_not_allowed")):
    expect_error(
        lambda: parse_create_product({"name": "Bút", "stock": invalid}),
        "stock", code,
    )
    expect_error(
        lambda: apply_product_patch(current_product, {"stock": invalid}),
        "stock", code,
    )
expect_error(
    lambda: parse_create_product({"name": "Bút", "stok": 1}),
    "stok", "unknown_field",
)
expect_error(
    lambda: apply_product_patch(current_product, {"stok": 1}),
    "stok", "unknown_field",
)
```

Ở thao tác tạo, thiếu `stock` và gửi `stock: 0` đều cho số lượng bằng `0`, nhưng `false` và `null` phải bị từ chối. Với cập nhật, thiếu `stock` không được đặt lại số lượng về `0`. Thiếu `description` giữ mô tả cũ, còn gửi null xóa mô tả. Bộ xử lý cập nhật chỉ thêm các trường có trong đầu vào vào tập thay đổi; không tự điền các mặc định của thao tác tạo.

Hàm cập nhật dùng bản sao kết hợp `changes` nên không sửa dictionary gốc. Ở đây giả định `current` là bản ghi nội bộ hợp lệ; không dùng hàm cập nhật này để hợp thức hóa bản ghi cũ chưa xác thực.

</details>

## Câu hỏi tự kiểm tra

1. Một trường vừa bắt buộc vừa nullable có mâu thuẫn không? Cho một tình huống nghiệp vụ cần cách thiết kế này.
2. Vì sao `.get("phone") is None` không đủ để quyết định giữ hay xóa điện thoại trong bản vá?
3. `Optional[str]` bảo đảm điều gì về kiểu và không bảo đảm điều gì về việc truyền đối số hoặc xác thực lúc chạy?
4. Điều gì có thể xảy ra nếu một bộ xuất bản vá bỏ các trường bằng mặc định, khi client gửi `notifications_enabled: false`?
5. Tại sao không dùng cùng quy tắc điền mặc định của tạo mới cho cập nhật một phần, dù cả hai đều trả về `Profile`?
6. Một cột có `NOT NULL` và mặc định trong cơ sở dữ liệu có chứng minh rằng client đã gửi trường tương ứng không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không mâu thuẫn: bắt buộc xét sự hiện diện, nullable xét giá trị. Yêu cầu gửi `phone` dù là null giúp ghi nhận rằng người gửi đã xác nhận không có số thay vì còn thiếu thông tin.
2. Thiếu khóa và khóa có giá trị `None` cùng cho kết quả đó, nhưng bản vá quy định hai ý định khác nhau. Dùng phép kiểm tra khóa hoặc sentinel để giữ đủ thông tin trước khi quyết định.
3. Nó mô tả giá trị thuộc `str` hoặc `None`; không tự cấp mặc định để bỏ đối số và không thực hiện kiểm tra kiểu lúc chạy. Cần mặc định trong chữ ký nếu cho phép bỏ đối số, và bộ xác thực riêng cho đầu vào không tin cậy.
4. Yêu cầu tắt thông báo có thể biến mất khỏi bản vá, khiến bên nhận giữ nguyên trạng thái đang bật. Giá trị bằng mặc định vẫn có thể là lựa chọn tường minh, nên xuất theo tập trường đã gửi.
5. Tạo mới cần điền đủ trạng thái ban đầu; cập nhật cần giữ những trường không được nhắc tới. Dùng mặc định tạo mới sẽ ghi đè dữ liệu hiện có ngoài ý muốn, dù kiểu đối tượng kết quả giống nhau.
6. Không: cơ sở dữ liệu có thể điền mặc định khi bỏ cột nên bản ghi vẫn thỏa `NOT NULL`. Chỉ ranh giới đầu vào còn giữ thông tin sự hiện diện mới kiểm tra được việc client đã gửi khóa.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi trường có quy định riêng về bắt buộc xuất hiện, chấp nhận null và hành vi khi vắng mặt cho từng thao tác.
- [ ] Bộ tạo hồ sơ từ chối thiếu `phone` nhưng chấp nhận `phone: null` theo đúng hợp đồng.
- [ ] Bộ xác thực chỉ điền mặc định khi thiếu khóa; null và sai kiểu được báo lỗi thay vì thay bằng mặc định.
- [ ] Kiểm thử xác nhận `0` và `False` hợp lệ ở trường tương ứng, nhưng boolean không lọt vào trường số nguyên.
- [ ] Chuỗi rỗng, chuỗi trắng và chuỗi `"null"` được xử lý theo quy tắc riêng, không bị coi là thiếu khóa.
- [ ] Bản vá rỗng giữ nguyên dữ liệu và bản vá chỉ có một trường không làm đổi các trường khác.
- [ ] Kiểm thử chứng minh `bio: null` xóa nội dung còn thiếu `bio` giữ nội dung cũ.
- [ ] Tập trường đã gửi được bảo toàn khi cần xuất bản vá; không loại null hoặc giá trị bằng mặc định làm mất ý định.
- [ ] Đầu vào không phải object và khóa lạ bị xử lý rõ ràng; lỗi trả về không chứa nguyên dữ liệu nhạy cảm.
- [ ] Khi tích hợp lưu trữ, mặc định Python và cơ sở dữ liệu đã được đối chiếu, lệnh cập nhật chỉ tác động cột được yêu cầu và có phương án xử lý cập nhật đồng thời.

## Kết luận

Trường bắt buộc là quy tắc về **sự hiện diện**; cho phép null là quy tắc về **giá trị**; mặc định là quy tắc xử lý **khi vắng mặt**. Trường không được gửi là một trạng thái cần giữ lại nếu nghiệp vụ còn sử dụng nó, đặc biệt trong cập nhật một phần.

Khi xây dựng ứng dụng Python, hãy xác định rõ ba quy tắc đó tại ranh giới đầu vào, tránh phép kiểm tra truthiness để phát hiện dữ liệu thiếu, và không để tuần tự hóa hoặc lưu dữ liệu âm thầm đổi ý định của người gửi.

## Tài liệu tham khảo

- [Python: Mapping Types — dict](https://docs.python.org/3/library/stdtypes.html#mapping-types-dict) — Tra cứu phép kiểm tra khóa, truy cập theo khóa và `dict.get()` để phân biệt khóa vắng mặt với giá trị `None`.
- [Python: typing.Optional](https://docs.python.org/3/library/typing.html#typing.Optional) — Đối chiếu kiểu cho phép `None` với đối số có thể được bỏ qua nhờ có mặc định.
- [Python: dataclasses](https://docs.python.org/3/library/dataclasses.html) — Tra cứu trường không có mặc định, `default_factory`, `asdict()` và `replace()` được dùng trong mô hình và bản vá.
- [RFC 8259: The JavaScript Object Notation Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259) — Tra cứu các kiểu giá trị JSON, đặc biệt `null`, boolean và cấu trúc object; không nhầm chuỗi `"null"` với giá trị null.
