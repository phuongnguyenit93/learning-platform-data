# Ràng buộc dữ liệu, xác thực liên trường và chuyển đổi kiểu có kiểm soát

> **Trọng tâm bài học:** Thiết kế ranh giới dữ liệu cho ứng dụng Python bằng ràng buộc từng trường, kiểm tra liên trường và chuyển đổi kiểu được cho phép rõ ràng. **Nguyên tắc cốt lõi:** Không ép dữ liệu sai thành dữ liệu có vẻ đúng; xác thực nội tại của mô hình phải tách khỏi phân quyền, giá chính thức và bất biến của giao dịch.

## Mục tiêu học tập

- Phân loại quy tắc thành kiểm tra biểu diễn, ràng buộc trường, quan hệ liên trường và điều kiện phụ thuộc trạng thái bên ngoài.
- Thiết kế mô hình Pydantic v2 từ chối boolean cho số lượng, trường lạ và giá tiền ngoài hợp đồng.
- Áp dụng chuẩn hóa Unicode và chuyển đổi sang `Decimal` mà không âm thầm làm đổi ý nghĩa đầu vào.
- Xây dựng validator liên trường cho tiền tệ, giảm giá và địa chỉ có điều kiện.
- Kiểm chứng trường hợp hợp lệ, biên và ngoại lệ bằng kiểm thử; trả lỗi có cấu trúc mà không lộ dữ liệu nhạy cảm.

Dữ liệu đúng cú pháp chưa chắc hợp lệ với ứng dụng. Một đối tượng JSON có thể có đủ trường nhưng chứa số lượng bằng `0`, giá tiền là chuỗi `"NaN"`, hoặc yêu cầu giao hàng mà không có địa chỉ. Ngược lại, dữ liệu hợp lệ về nghiệp vụ có thể đến dưới nhiều biểu diễn: mã bưu chính có số `0` đầu, giá tiền truyền bằng chuỗi thập phân, hay văn bản tiếng Việt có các cách mã hóa Unicode tương đương.

Bài học này xây dựng một ranh giới dữ liệu rõ ràng cho ứng dụng Python: chấp nhận biểu diễn nào, chuyển đổi ra sao, kiểm tra điều kiện nào và từ chối ở đâu. Cách tổ chức này dùng được cho công cụ dòng lệnh, API web, nhập tệp và tác vụ nền. Ví dụ chính là yêu cầu tính tiền giỏ hàng, sử dụng Python 3.11 trở lên và API của **Pydantic v2**. Các đoạn mã `field_validator`, `model_validator` và `model_validate` trong bài không dùng trực tiếp cho Pydantic v1.

## 1. Bắt đầu bằng hợp đồng dữ liệu, không bắt đầu bằng ép kiểu

Một hợp đồng dữ liệu cần trả lời ít nhất bốn câu hỏi:

1. **Hình dạng:** trường nào bắt buộc, trường nào được bỏ qua, có cho phép trường lạ không?
2. **Miền giá trị:** một trường có kiểu, độ dài, khoảng giá trị và tập lựa chọn nào?
3. **Quan hệ:** các trường khi đặt cạnh nhau phải thỏa điều kiện gì?
4. **Biểu diễn đầu vào:** giá trị được truyền dưới dạng gì và những chuyển đổi nào được phép?

Ví dụ hợp đồng cho một giỏ hàng:

| Thành phần | Hợp đồng đã chọn |
|---|---|
| Số lượng | Số nguyên thật sự trong khoảng 1–1.000; không nhận chuỗi và boolean |
| Mã hàng | Chuỗi ASCII viết hoa, dài 3–32 ký tự, chỉ gồm chữ, số, `_` và `-` |
| Đơn giá | Chuỗi thập phân biểu diễn số dương, không ký pháp mũ, tối đa hai chữ số sau dấu chấm; sau đó chuyển thành `Decimal` |
| Tiền tệ | Chỉ `VND` hoặc `USD`; đây là hai lựa chọn của ứng dụng minh họa |
| Giảm giá | Không âm, không vượt quá tổng tiền hàng |
| Cách nhận hàng | `ship` hoặc `pickup` |
| Địa chỉ | Bắt buộc khi `ship`; không được gửi khi `pickup` |
| Trường không được khai báo | Từ chối thay vì âm thầm bỏ qua |

Quy tắc VND không có phần lẻ trong bài là **chính sách của ứng dụng minh họa**, không phải kết luận rằng mọi hệ thống kế toán đều phải lưu VND theo cách này. Tương tự, một ứng dụng quốc tế có thể cần nhiều loại tiền và số chữ số thập phân khác nhau.

Hợp đồng phải ghi rõ cả điều không làm. Chẳng hạn, hệ thống không tự sửa `"2.7"` thành số lượng `2`, không đoán `"1,500"` là một phẩy năm hay một nghìn năm trăm, không tự viết hoa mã hàng sai định dạng và không tự xóa địa chỉ chỉ vì khách chọn nhận tại cửa hàng.

## 2. Phân biệt các tầng xác thực

Không nên dồn mọi điều kiện vào một hàm `validate()` khổng lồ.

| Tầng | Ví dụ | Nơi phù hợp |
|---|---|---|
| Định dạng vận chuyển | JSON hỏng, tệp vượt kích thước, sai mã hóa | Bộ đọc tệp, HTTP adapter, giới hạn của máy chủ |
| Hình dạng và kiểu | Thiếu `lines`, `quantity` là danh sách, trường lạ | Mô hình dữ liệu đầu vào |
| Ràng buộc một trường | `quantity >= 1`, mã hàng dài tối đa 32 ký tự | Khai báo trường hoặc validator của trường |
| Quan hệ giữa trường | Giảm giá không vượt tổng tiền, giao hàng phải có địa chỉ | Validator của mô hình |
| Trạng thái bên ngoài | Mã hàng có tồn tại, khách được mua với giá nào, còn hàng không | Dịch vụ nghiệp vụ và kho dữ liệu |
| Bất biến khi lưu | Không trùng khóa, không bán vượt tồn kho khi có nhiều yêu cầu | Ràng buộc cơ sở dữ liệu và giao dịch |

Một mô hình hợp lệ không đồng nghĩa với giao dịch đã được chấp thuận. Đặc biệt, kiểm tra “còn một sản phẩm” ở đầu yêu cầu không ngăn được hai yêu cầu đồng thời cùng mua sản phẩm cuối cùng. Thao tác giữ hoặc trừ tồn kho cần cơ chế nguyên tử ở tầng lưu trữ.

Xác thực cũng không thay thế phân quyền. Một `customer_id` là số nguyên dương vẫn có thể thuộc về người khác. Danh tính và quyền hành động phải lấy từ ngữ cảnh xác thực của hệ thống, không suy ra từ việc dữ liệu đã qua kiểm tra kiểu.

## 3. Ràng buộc một trường: kiểu chỉ là điểm khởi đầu

### 3.1. Type hint không tự kiểm tra giá trị lúc chạy

Đoạn mã sau không chặn dữ liệu sai khi khởi tạo:

```python
from dataclasses import dataclass

@dataclass
class Line:
    quantity: int

line = Line(quantity="hai")
```

`dataclass` tạo các phương thức tiện ích; chú thích `int` không tự biến thành bộ xác thực. Bộ kiểm tra kiểu tĩnh có thể cảnh báo một số lời gọi trong mã nguồn, nhưng không bảo đảm dữ liệu đọc từ mạng, tệp hoặc hàng đợi hợp lệ.

Tương tự, `TypedDict` mô tả cấu trúc cho công cụ kiểm tra kiểu, không tự kiểm tra đối tượng JSON ở thời gian chạy.

### 3.2. Chọn kiểu nghiêm ngặt theo từng trường

Trong Python, `bool` là lớp con của `int`:

```python
assert isinstance(True, int)
assert int(True) == 1
```

Vì thế, chỉ kiểm tra `isinstance(value, int)` không đủ nếu trường số lượng phải từ chối boolean. Với Pydantic v2 có thể dùng `StrictInt`. Cũng cần quyết định riêng về chuỗi số: một API JSON có thể yêu cầu số nguyên thật, trong khi tham số dòng lệnh ban đầu luôn là chuỗi.

Không nên dùng cùng một phép ép kiểu rộng cho mọi nguồn. Bộ chuyển đổi dòng lệnh có thể chấp nhận chuỗi `"12"` rồi tạo số nguyên `12`; mô hình lõi vẫn giữ yêu cầu số nguyên nghiêm ngặt. Nhờ đó, chính sách nhập liệu thân thiện của CLI không vô tình làm API nhận thêm các dạng dữ liệu ngoài hợp đồng.

### 3.3. Kết hợp kiểu với giới hạn

Một số ràng buộc thường gặp trong Pydantic v2:

| Loại dữ liệu | Ràng buộc điển hình | Điều cần quyết định thêm |
|---|---|---|
| Số | `gt`, `ge`, `lt`, `le` | Có cho `NaN`, vô cực hoặc boolean không? |
| Chuỗi | `min_length`, `max_length`, `pattern` | Chuẩn hóa trước hay sau khi đo độ dài? |
| Danh sách | `min_length`, `max_length` | Có cấm phần tử trùng hay yêu cầu thứ tự không? |
| Giá trị lựa chọn | `Literal`, `Enum` | Sai chữ hoa/thường có bị từ chối không? |
| Giá tiền | `Decimal`, số chữ số, số chữ số thập phân | Đơn vị tiền, quy tắc làm tròn, giới hạn tổng là gì? |
| Thời gian | `date`, `datetime`, kiểu có múi giờ | Định dạng nhập, múi giờ và ý nghĩa thời điểm là gì? |

Không dùng `assert` để xác thực đầu vào. Python có thể bỏ câu lệnh `assert` khi chạy với tùy chọn tối ưu hóa. Validator nên phát sinh lỗi phù hợp, chẳng hạn `ValueError`, còn `assert` dành cho kiểm tra nội bộ và các bài kiểm thử.

## 4. Chuẩn hóa, chuyển đổi và xác thực là ba thao tác khác nhau

### 4.1. Chuẩn hóa không được âm thầm đổi ý nghĩa

Chuẩn hóa đưa các biểu diễn được coi là tương đương về một dạng chung. Ví dụ:

- Bỏ khoảng trắng ở hai đầu địa chỉ, nếu hợp đồng cho phép.
- Chuẩn hóa văn bản Unicode về NFC trước khi đo độ dài hoặc lưu.
- Đưa thời điểm có múi giờ về UTC sau khi đã xác định chính xác thời điểm đó.

Ngược lại, bỏ mọi khoảng trắng trong tên người, xóa dấu tiếng Việt, viết thường mọi mã định danh hoặc xóa số `0` đầu có thể làm đổi ý nghĩa. Mã `"00125"` có thể là một định danh chứ không phải số lượng `125`.

Cần quyết định rõ thứ tự. Nếu địa chỉ chỉ có khoảng trắng, thao tác `strip()` phải diễn ra trước kiểm tra độ dài tối thiểu; kiểm tra trước rồi cắt sau có thể biến một chuỗi từng đạt yêu cầu thành giá trị rỗng.

### 4.2. Chuyển đổi có kiểm soát cần một danh sách cho phép

Một bộ chuyển đổi tốt định nghĩa đầu vào được chấp nhận, thay vì thử mọi cách rồi chọn cách “có vẻ chạy được”. Ví dụ bộ chuyển đổi số lượng cho CLI:

```python
import re

_QUANTITY_TEXT = re.compile(r"[1-9][0-9]{0,3}")

def parse_cli_quantity(text: str) -> int:
    # Chính sách: không nhận dấu +, khoảng trắng hoặc số 0 ở đầu.
    if _QUANTITY_TEXT.fullmatch(text) is None:
        raise ValueError("Số lượng phải là chuỗi chữ số nguyên dương")
    quantity = int(text)
    if quantity > 1000:
        raise ValueError("Số lượng không được vượt quá 1000")
    return quantity
```

Hàm này chỉ nhận chuỗi theo hợp đồng của adapter CLI. Nó không phải hàm xử lý mọi đối tượng Python. Kết quả có thể được truyền tiếp vào trường `StrictInt` trong mô hình chung.

Các dạng `"2.0"`, `"1e2"`, `" 2 "`, `"02"` đều bị từ chối theo chính sách đã chọn. Một sản phẩm khác có thể chủ động cho phép một số dạng này, nhưng phải nêu và kiểm thử riêng, không dựa vào hành vi ép kiểu ngầm của thư viện.

### 4.3. Giá tiền không đi qua `float`

Các số thập phân như `0.1` không có biểu diễn nhị phân hữu hạn trong `float`. Chuyển sang `Decimal` sau khi đã đọc thành `float` không khôi phục được nguyên văn dữ liệu ban đầu. Ngay cả `Decimal(str(value))` cũng không chứng minh được biểu diễn gốc đã tuân thủ hợp đồng.

Với ví dụ trong bài, biên JSON yêu cầu giá tiền là **chuỗi thập phân**, còn bên trong dùng `Decimal`. Đầu vào `79.90` dưới dạng JSON number bị từ chối; `"79.90"` được chấp nhận. Đây là một lựa chọn hợp đồng, không phải hạn chế bắt buộc của JSON.

Phải từ chối `NaN`, vô cực và số vượt giới hạn. Chỉ kiểm tra “không âm” chưa đủ để định nghĩa miền giá tiền an toàn. Cũng không tự làm tròn `"12.345"` thành `"12.35"` nếu người gửi chưa được thông báo về quy tắc đó.

## 5. Xác thực liên trường cần nhìn thấy mô hình đã có kiểu

Giả sử giỏ hàng chứa các trường `currency`, `lines`, `discount`, `fulfillment` và `shipping_address`.

- `quantity >= 1` là điều kiện của một trường.
- `discount <= sum(quantity × unit_price)` là điều kiện liên trường.
- `fulfillment == "ship"` kéo theo có `shipping_address` là điều kiện phụ thuộc.
- Tiền tệ `VND` kéo theo đơn giá và giảm giá không có phần lẻ là điều kiện liên trường, dù lỗi có vẻ nằm tại một con số.

Trong Pydantic v2:

- `field_validator(..., mode="before")` thích hợp để kiểm tra biểu diễn đầu vào hoặc chuẩn hóa trước khi thư viện phân tích kiểu.
- `field_validator(..., mode="after")` phù hợp với kiểm tra tùy biến trên giá trị đã được phân tích kiểu của một trường.
- `model_validator(mode="after")` phù hợp với quan hệ giữa nhiều trường đã hợp lệ.

Validator `before` có thể nhận bất kỳ đối tượng nào, không được giả định đầu vào đã là chuỗi. Validator phải trả lại giá trị đã xử lý. Validator mô hình `after` phải trả lại đối tượng mô hình.

Không nên dựa vào thứ tự khai báo các trường để kiểm tra quan hệ bằng `info.data` nếu điều kiện thực sự thuộc toàn mô hình. Một trường được khai báo sau chưa chắc đã có trong dữ liệu mà validator của trường trước nhìn thấy. Validator mô hình thể hiện quan hệ rõ ràng hơn và tránh phụ thuộc đó.

Nếu trường con đã sai kiểu hoặc thiếu dữ liệu bắt buộc, validator mô hình `after` không chạy trên một mô hình hoàn chỉnh. Vì thế một lần kiểm tra có thể chưa liệt kê tất cả lỗi nghiệp vụ. Đây không phải lý do để tính tổng từ dữ liệu thô chưa hợp lệ.

## 6. Ví dụ hoàn chỉnh: mô hình giỏ hàng có hợp đồng chặt chẽ

Có thể đặt mã dưới đây trong `checkout.py` của một ứng dụng minh họa. Bài học không yêu cầu máy chủ web; cùng mô hình có thể được gọi từ CLI, HTTP handler hoặc worker xử lý thông điệp.

**Kịch bản đầu-cuối:** Một khách gửi giỏ hàng USD gồm hai quyển `BOOK-01`, đơn giá `"79.90"`, giảm giá `"10.00"` và chọn giao hàng. Đầu ra cần giữ tiền dưới dạng `Decimal`, chuẩn hóa địa chỉ, tính tổng hàng `159.80` và số tiền sau giảm giá `149.80`; chưa thực hiện thanh toán hay ghi đơn hàng. Nếu giảm giá vượt tổng hàng, mô hình phải từ chối thay vì trả tổng âm.

Môi trường ví dụ dùng Python 3.11+ và Pydantic v2. Cài phụ thuộc trong môi trường ảo của ứng dụng, lưu khối mô hình vào `checkout.py`, rồi lưu khối sử dụng ở mục 6.2 vào `demo_checkout.py` cùng thư mục:

```bash
python -m pip install "pydantic>=2,<3"
python demo_checkout.py
```

```python
from decimal import Decimal
import re
from typing import Annotated, Literal, Self
import unicodedata

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictInt,
    StringConstraints,
    model_validator,
)


_MONEY_TEXT = re.compile(r"(?:0|[1-9][0-9]*)(?:\.[0-9]{1,2})?")


def parse_money(value: object) -> Decimal:
    # Decimal được phép cho lời gọi nội bộ; JSON không có kiểu Decimal.
    if isinstance(value, Decimal):
        amount = value
    elif isinstance(value, str):
        # Chặn chuỗi quá dài trước khi tạo Decimal.
        if len(value) > 20 or _MONEY_TEXT.fullmatch(value) is None:
            raise ValueError(
                "Tiền phải là chuỗi thập phân không âm, tối đa hai số lẻ"
            )
        amount = Decimal(value)
    else:
        # Không nhận float, int hoặc bool tại biên tiền tệ này.
        raise ValueError("Tiền phải được truyền bằng chuỗi thập phân")

    if not amount.is_finite():
        raise ValueError("Tiền phải là một số hữu hạn")
    return amount


def normalize_address(value: object) -> object:
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value).strip()
    return value


Money = Annotated[
    Decimal,
    Field(
        ge=Decimal("0"),
        le=Decimal("1000000000"),
        max_digits=12,
        decimal_places=2,
    ),
    BeforeValidator(parse_money),
]

Sku = Annotated[
    str,
    StringConstraints(
        strict=True,
        min_length=3,
        max_length=32,
        pattern=r"^[A-Z0-9][A-Z0-9_-]*$",
    ),
]

Address = Annotated[
    str,
    StringConstraints(strict=True, min_length=10, max_length=300),
    BeforeValidator(normalize_address),
]


class InputModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        validate_default=True,
    )


class LineInput(InputModel):
    sku: Sku
    quantity: StrictInt = Field(ge=1, le=1000)
    unit_price: Money = Field(gt=Decimal("0"))


class CheckoutInput(InputModel):
    currency: Literal["VND", "USD"]
    lines: list[LineInput] = Field(min_length=1, max_length=50)
    discount: Money = Decimal("0.00")
    fulfillment: Literal["ship", "pickup"]
    shipping_address: Address | None = None

    def subtotal(self) -> Decimal:
        return sum(
            (line.unit_price * line.quantity for line in self.lines),
            start=Decimal("0"),
        )

    def total(self) -> Decimal:
        return self.subtotal() - self.discount

    @model_validator(mode="after")
    def check_relations(self) -> Self:
        if self.fulfillment == "ship" and self.shipping_address is None:
            raise ValueError("Giao hàng cần có địa chỉ nhận")

        if self.fulfillment == "pickup" and self.shipping_address is not None:
            raise ValueError("Nhận tại cửa hàng không được gửi địa chỉ giao")

        if self.currency == "VND":
            amounts = [self.discount]
            amounts.extend(line.unit_price for line in self.lines)
            if any(amount != amount.to_integral_value() for amount in amounts):
                raise ValueError("Giá và giảm giá VND phải là số nguyên")

        if self.discount > self.subtotal():
            raise ValueError("Giảm giá không được vượt tổng tiền hàng")

        return self
```

### 6.1. Những lựa chọn quan trọng trong mô hình

**Đầu vào tiền và giá trị tiền là hai vấn đề khác nhau.** `parse_money` kiểm soát biểu diễn; `Field` tiếp tục kiểm tra miền giá trị sau chuyển đổi. Chuỗi `"1000000001"` đúng cú pháp nhưng vẫn vượt giới hạn. Chuỗi `"12.345"` sai ngay ở hợp đồng biểu diễn. `Decimal("NaN")` từ lời gọi nội bộ bị chặn bởi kiểm tra hữu hạn.

**Giới hạn của một trường không tự giới hạn mọi phép tính.** Ví dụ cho tối đa 50 dòng, mỗi dòng tối đa 1.000 đơn vị và đơn giá tối đa một tỷ. Tổng tiền có thể lớn hơn một tỷ. Các giới hạn này giúp phép tính trong ví dụ nằm trong độ chính xác mặc định thông thường của `Decimal`; một ứng dụng có giới hạn lớn hơn hoặc có phép chia, thuế, lãi phải thiết kế thêm độ chính xác và làm tròn. Nếu sản phẩm yêu cầu trần tổng đơn hàng, phải bổ sung điều kiện riêng cho tổng.

**Mặc định cũng đi qua xác thực.** `validate_default=True` khiến giá trị mặc định được kiểm tra thay vì mặc nhiên coi là đúng. Với Pydantic v2, viết `Address | None` chỉ cho phép giá trị `None`; phần `= None` mới làm cho trường có thể được bỏ khỏi đầu vào trong ví dụ này.

**Trường lạ bị từ chối ở cả hai cấp.** `LineInput` và `CheckoutInput` cùng kế thừa cấu hình `extra="forbid"`. Nếu chỉ cấu hình mô hình ngoài, không nên suy rằng mọi mô hình lồng bên trong tự động nhận cấu hình đó.

**Không lấy tổng tiền do người gửi khai báo.** Tổng được tính từ các dòng đã hợp lệ. Tuy vậy, ví dụ vẫn cho người gửi cung cấp đơn giá và giảm giá nhằm minh họa xác thực. Trong luồng mua hàng thật, máy chủ phải lấy giá và quyền giảm giá từ nguồn đáng tin cậy rồi tính lại. Một đơn giá hợp lệ về hình dạng không phải là đơn giá được phép bán.

**Không có truy vấn hoặc tác dụng phụ trong validator.** Tính hợp lệ của cùng một đối tượng không nên phụ thuộc ngầm vào mạng, việc gửi email hay trạng thái một API thanh toán tại thời điểm gọi. Các thao tác đó thuộc dịch vụ nghiệp vụ với quy tắc lỗi và thử lại riêng.

### 6.2. Sử dụng mô hình

```python
from decimal import Decimal

from pydantic import ValidationError

from checkout import CheckoutInput

payload = {
    "currency": "USD",
    "lines": [
        {"sku": "BOOK-01", "quantity": 2, "unit_price": "79.90"},
    ],
    "discount": "10.00",
    "fulfillment": "ship",
    "shipping_address": "  12 Nguyễn Trãi, Quận 1  ",
}

checkout = CheckoutInput.model_validate(payload)

assert checkout.lines[0].unit_price == Decimal("79.90")
assert checkout.shipping_address == "12 Nguyễn Trãi, Quận 1"
assert checkout.subtotal() == Decimal("159.80")
assert checkout.total() == Decimal("149.80")

print(f"Tổng hàng: {checkout.subtotal()} {checkout.currency}")
print(f"Sau giảm giá: {checkout.total()} {checkout.currency}")
print(f"Địa chỉ: {checkout.shipping_address}")

invalid_payload = {**payload, "discount": "159.81"}
try:
    CheckoutInput.model_validate(invalid_payload)
except ValidationError:
    print("TỪ CHỐI: giảm giá vượt tổng tiền hàng")
else:
    raise RuntimeError("Mô hình đã chấp nhận giảm giá không hợp lệ")
```

Đầu ra dự kiến của `demo_checkout.py`:

```text
Tổng hàng: 159.80 USD
Sau giảm giá: 149.80 USD
Địa chỉ: 12 Nguyễn Trãi, Quận 1
TỪ CHỐI: giảm giá vượt tổng tiền hàng
```

Những đầu vào dưới đây phải bị từ chối theo hợp đồng:

| Đầu vào | Lý do |
|---|---|
| `quantity: "2"` | Chuỗi không phải số nguyên nghiêm ngặt |
| `quantity: true` trong JSON | Boolean không phải số lượng |
| `unit_price: 79.9` trong JSON | Giá tiền không đi qua `float` |
| `unit_price: "079.90"` | Không nhận số `0` thừa ở đầu theo chính sách đã chọn |
| `unit_price: "1e2"` | Không nhận ký pháp mũ ở biên nhập |
| `unit_price: "10,50"` | Dấu phân cách thập phân phải là dấu chấm |
| `discount` lớn hơn tổng tiền | Vi phạm quan hệ giữa các trường |
| `currency: "VND"`, giá `"100.25"` | Vi phạm chính sách phần lẻ theo tiền tệ |
| `fulfillment: "ship"`, thiếu địa chỉ | Thiếu dữ liệu có điều kiện |
| `fulfillment: "pickup"`, có địa chỉ | Gửi dữ liệu không phù hợp lựa chọn nhận hàng |
| `lines: []` | Không có dòng hàng |
| Có thêm `approved: true` | Trường ngoài hợp đồng bị từ chối |

## 7. Trả lỗi có cấu trúc mà không làm lộ đầu vào

Một hàm xác thực không nên trả về `True` hoặc `False` rồi bỏ mất nguyên nhân. Người gọi cần phân biệt JSON không đọc được, sai trường nào và điều kiện nào bị vi phạm.

Pydantic cung cấp `ValidationError` và danh sách lỗi qua `errors()`. Đường dẫn của lỗi trường có thể gồm tên trường và chỉ số phần tử, chẳng hạn `("lines", 0, "quantity")`. Lỗi phát sinh trong validator toàn mô hình thường có vị trí ở cấp mô hình, không tự động gắn vào trường `discount` hoặc `shipping_address`.

Ví dụ adapter đọc JSON và chỉ trả mã lỗi cùng đường dẫn:

```python
import json
from typing import Any

from pydantic import ValidationError

from checkout import CheckoutInput


def read_checkout(raw: str) -> tuple[CheckoutInput | None, list[dict[str, Any]]]:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None, [{"path": [], "code": "invalid_json"}]

    try:
        return CheckoutInput.model_validate(payload), []
    except ValidationError as exc:
        errors = [
            {"path": list(error["loc"]), "code": error["type"]}
            for error in exc.errors(
                include_input=False,
                include_context=False,
                include_url=False,
            )
        ]
        return None, errors
```

Cách tách này tránh gửi nguyên địa chỉ hoặc dữ liệu nhạy cảm trở lại trong phản hồi lỗi. Trong một sản phẩm, nên ánh xạ mã của thư viện sang mã lỗi ổn định do ứng dụng sở hữu và thông điệp tiếng Việt phù hợp. Nếu cần phân biệt nhiều lỗi liên trường, có thể dùng mã lỗi tùy biến, ví dụ qua `PydanticCustomError`, thay vì phân tích chuỗi thông báo của `ValueError`.

Không hứa giao diện lỗi của thư viện là hợp đồng API vĩnh viễn. Việc đổi phiên bản hoặc thay cách viết validator có thể đổi mã lỗi, vị trí hoặc thứ tự lỗi. Kiểm thử hợp đồng phản hồi ở tầng adapter sẽ giúp phát hiện thay đổi đó.

Bộ đọc JSON cũng cần chính sách riêng cho các chi tiết như khóa trùng. Bộ đọc chuẩn của Python có thể giữ giá trị cuối của một khóa lặp, khiến mô hình không còn nhìn thấy việc trùng khóa. Nếu hợp đồng yêu cầu từ chối trường hợp này, phải xử lý ngay khi giải mã, không chờ validator mô hình.

Ở HTTP, giới hạn dung lượng thân yêu cầu nên được áp dụng trước khi giải mã JSON. `max_length=50` cho danh sách không ngăn được bộ đọc nhận một khối JSON khổng lồ trước đó. Tương tự, không ghi toàn bộ thân yêu cầu vào log chỉ để tìm lỗi xác thực; thường chỉ cần mã lỗi, đường dẫn và mã theo dõi yêu cầu.

## 8. Các điểm dễ sai ngoài kiểu và giá trị cơ bản

### 8.1. Rỗng, thiếu và `null` không nhất thiết giống nhau

Cần phân biệt:

- Không có khóa `shipping_address`.
- Có khóa với giá trị `null`.
- Có khóa với chuỗi rỗng `""`.
- Có khóa với chuỗi toàn khoảng trắng.

Trong mô hình trên, thiếu khóa và `null` cùng dẫn đến `None`; chuỗi rỗng hoặc toàn khoảng trắng bị từ chối bởi giới hạn độ dài. Đây là lựa chọn cho thao tác tạo yêu cầu mới.

Với API cập nhật một phần, thiếu trường thường có nghĩa “giữ nguyên”, còn `null` có thể là “xóa giá trị”. Không được dùng `payload.get("field")` rồi làm mất khác biệt này. Có thể thiết kế mô hình cập nhật riêng và dựa vào `model_fields_set` để biết trường nào thực sự được gửi.

### 8.2. Thời gian cần quy tắc rõ ràng hơn “là datetime”

Một khoảng thời gian đặt chỗ thường cần ít nhất:

- Hai mốc đều có múi giờ hoặc đều theo một quy ước đã công bố.
- Mốc kết thúc lớn hơn mốc bắt đầu.
- Thời lượng nằm trong giới hạn nghiệp vụ.
- Không diễn giải một ngày không có giờ thành một thời điểm UTC ngoài ý muốn.

Pydantic v2 có các kiểu như `AwareDatetime` để yêu cầu thông tin múi giờ. Tuy nhiên, kiểu thời gian không tự quy định mọi biểu diễn đầu vào. Nếu chỉ cho phép chuỗi thời gian theo định dạng đã công bố, phải chặn các loại đầu vào khác trước bước phân tích kiểu.

Không tự gắn UTC vào một `datetime` không múi giờ rồi coi như đã chuyển đổi đúng. Gắn múi giờ và chuyển đổi múi giờ là hai thao tác khác nhau. Điều kiện phụ thuộc “hiện tại”, chẳng hạn đặt chỗ không nằm trong quá khứ, nên nhận thời điểm kiểm tra một cách tường minh ở dịch vụ nghiệp vụ để kiểm thử ổn định.

### 8.3. Làm tròn là nghiệp vụ, không phải mẹo sửa lỗi

Khi có thuế hoặc phân bổ giảm giá, phải trả lời:

- Làm tròn từng dòng hay làm tròn tổng?
- Làm tròn theo bao nhiêu chữ số và chế độ nào?
- Phần chênh lệch được phân bổ cho dòng nào?

`Decimal.quantize()` có thể thực hiện quy tắc đã chọn, nhưng không tự quyết định quy tắc đúng. Trong mô hình của bài, đầu vào quá hai chữ số thập phân bị từ chối; không làm tròn tự động để “giúp” nó qua kiểm tra.

### 8.4. Một mô hình đã tạo không phải tấm vé hợp lệ vĩnh viễn

Đối tượng Python có thể thay đổi sau khi được xác thực. Cấu hình kiểm tra khi gán, nếu được bật, cũng không có nghĩa mọi thay đổi sâu trong danh sách con đều được kiểm soát như một lần tạo mới. Tương tự, mô hình đóng băng không làm mọi cấu trúc lồng bên trong tự động bất biến.

Nên giới hạn việc sửa trực tiếp dữ liệu đầu vào đã xác thực. Khi tạo một phiên bản thay đổi, hãy đưa dữ liệu qua ranh giới xác thực phù hợp. Trong Pydantic v2, `model_copy(update=...)` không tự xác thực các giá trị cập nhật như `model_validate`; không dùng nó như một lối tắt để nhận dữ liệu không tin cậy. `model_construct()` cũng dành cho dữ liệu đã được tin cậy và không phải đường nhập thông thường từ người dùng.

## 9. Kiểm thử hợp đồng, không chỉ kiểm thử trường hợp đẹp

Các kiểm thử cần chứng minh cả hai chiều: dữ liệu đúng được giữ đúng ý nghĩa và dữ liệu sai không bị tự sửa thành dữ liệu có vẻ hợp lệ.

Ví dụ với `pytest`, giả sử mô hình đã đặt trong `checkout.py`:

```python
from decimal import Decimal

import pytest
from pydantic import ValidationError

from checkout import CheckoutInput


def valid_payload():
    # Trả đối tượng mới để mỗi kiểm thử được độc lập.
    return {
        "currency": "USD",
        "lines": [
            {"sku": "BOOK-01", "quantity": 2, "unit_price": "100.00"},
        ],
        "discount": "10.00",
        "fulfillment": "ship",
        "shipping_address": "  12 Nguyễn Trãi, Quận 1  ",
    }


def test_valid_checkout_preserves_decimal_and_normalizes_address():
    model = CheckoutInput.model_validate(valid_payload())
    assert model.total() == Decimal("190.00")
    assert isinstance(model.lines[0].unit_price, Decimal)
    assert model.shipping_address == "12 Nguyễn Trãi, Quận 1"


@pytest.mark.parametrize(
    "field, value",
    [
        ("quantity", "2"),
        ("quantity", True),
        ("quantity", 0),
        ("quantity", 1001),
        ("unit_price", 100.0),
        ("unit_price", False),
        ("unit_price", "NaN"),
        ("unit_price", "1e2"),
        ("unit_price", "100.001"),
        ("unit_price", "1000000001"),
    ],
)
def test_rejects_bad_line_values(field, value):
    payload = valid_payload()
    payload["lines"][0][field] = value
    with pytest.raises(ValidationError):
        CheckoutInput.model_validate(payload)


@pytest.mark.parametrize("discount", ["0", "200.00"])
def test_discount_accepts_both_boundaries(discount):
    payload = valid_payload()
    payload["discount"] = discount
    model = CheckoutInput.model_validate(payload)
    assert model.total() >= Decimal("0")


def test_discount_cannot_exceed_subtotal():
    payload = valid_payload()
    payload["discount"] = "200.01"
    with pytest.raises(ValidationError):
        CheckoutInput.model_validate(payload)


def test_vnd_rejects_fractional_unit_price():
    payload = valid_payload()
    payload["currency"] = "VND"
    payload["lines"][0]["unit_price"] = "100.25"
    with pytest.raises(ValidationError):
        CheckoutInput.model_validate(payload)


@pytest.mark.parametrize("address", [None, "", "   "])
def test_shipping_requires_nonblank_address(address):
    payload = valid_payload()
    payload["shipping_address"] = address
    with pytest.raises(ValidationError):
        CheckoutInput.model_validate(payload)


def test_pickup_rejects_address_instead_of_silently_removing_it():
    payload = valid_payload()
    payload["fulfillment"] = "pickup"
    with pytest.raises(ValidationError):
        CheckoutInput.model_validate(payload)


def test_pickup_without_address_is_valid():
    payload = valid_payload()
    payload["fulfillment"] = "pickup"
    del payload["shipping_address"]
    assert CheckoutInput.model_validate(payload).shipping_address is None


def test_unknown_nested_field_is_rejected():
    payload = valid_payload()
    payload["lines"][0]["approved"] = True
    with pytest.raises(ValidationError):
        CheckoutInput.model_validate(payload)


def test_field_error_contains_nested_location():
    payload = valid_payload()
    payload["lines"][0]["quantity"] = "2"
    with pytest.raises(ValidationError) as captured:
        CheckoutInput.model_validate(payload)
    assert any(
        error["loc"] == ("lines", 0, "quantity")
        for error in captured.value.errors()
    )
```

Không cần khóa cứng toàn bộ chuỗi thông báo tiếng Anh của thư viện. Với kiểm thử mô hình, có thể kiểm tra loại lỗi và đường dẫn cần thiết. Với API công khai, kiểm tra mã lỗi mà ứng dụng đã ánh xạ và hình dạng phản hồi.

Ngoài các ca trên, cần có bảng kiểm thử biên cho `quantity` bằng 1 và 1.000, danh sách có 0/1/50/51 phần tử, mã hàng quá ngắn hoặc có ký tự không cho phép, địa chỉ ở giới hạn độ dài, `Decimal` không hữu hạn từ lời gọi nội bộ, trường bắt buộc bị thiếu và trường lạ ở cấp ngoài. Với Unicode, thử hai chuỗi tương đương sau NFC để bảo đảm thứ tự chuẩn hóa và đo độ dài đúng ý định.

Nếu dùng kiểm thử sinh dữ liệu, những tính chất đáng kiểm tra là: mọi mô hình được chấp nhận đều có tổng không âm; tiền VND không có phần lẻ; chuyển đổi hợp lệ không làm mất độ chính xác; chuẩn hóa địa chỉ hai lần cho cùng kết quả như một lần. Bộ sinh dữ liệu phải phản ánh miền giá trị của hợp đồng, không chỉ tạo ngẫu nhiên vài số nhỏ.

## 10. Tích hợp vào ứng dụng và cơ sở dữ liệu

Một luồng xử lý rõ ràng có thể tổ chức như sau:

```mermaid
flowchart TD
    A["HTTP / CLI / tệp / hàng đợi"] --> B["Giới hạn kích thước và giải mã"]
    B -->|Hợp lệ| C["Adapter của nguồn nhập"]
    B -->|Sai định dạng hoặc quá lớn| H["Ánh xạ lỗi an toàn cho người gọi"]
    C -->|Chuyển đổi được phép| D["Mô hình: kiểu, ràng buộc và quan hệ nội tại"]
    C -->|Sai biểu diễn| H
    D -->|Hợp lệ| E["Dịch vụ: phân quyền, giá chính thức và tồn kho"]
    D -->|Vi phạm hợp đồng| H
    E -->|Đủ điều kiện| F["Giao dịch và ràng buộc cơ sở dữ liệu"]
    E -->|Không được phép hoặc thiếu hàng| H
    F -->|Ghi thành công| G["Kết quả cho người gọi"]
    F -->|Xung đột bất biến| H
```

Một số hệ quả thực hành:

- **Không sao chép quy tắc quan trọng vào từng endpoint.** Dùng cùng mô hình hoặc cùng kiểu giá trị cho các lối nhập có cùng hợp đồng; adapter nguồn nhập chỉ xử lý khác biệt biểu diễn đã được cho phép.
- **Không đặt truy vấn chậm vào vòng lặp validator từng dòng.** Thu thập mã hàng rồi truy vấn theo lô ở dịch vụ, sau đó kiểm tra từng dòng bằng dữ liệu đáng tin cậy.
- **Không bỏ ràng buộc ở cơ sở dữ liệu chỉ vì Python đã kiểm tra.** `NOT NULL`, khóa ngoại, tính duy nhất và điều kiện kiểm tra thích hợp bảo vệ dữ liệu từ các luồng ghi khác. Các quan hệ tổng hợp như giảm giá so với tổng các dòng không nhất thiết biểu diễn được bằng một `CHECK` đơn giản trên một hàng.
- **Không coi lỗi dữ liệu là lỗi tạm thời của tác vụ nền.** Thử lại vô hạn cùng một thông điệp sai hợp đồng không làm nó hợp lệ. Luồng worker cần tách lỗi dữ liệu khỏi lỗi mạng và có cách lưu dấu vết để xử lý thông điệp không hợp lệ.
- **Không để môi trường chạy thay đổi hợp đồng ngầm.** Khai báo và khóa phiên bản phụ thuộc phù hợp, chạy kiểm thử khi nâng Pydantic, và kiểm tra các thay đổi về ép kiểu hoặc lược đồ.

Lược đồ JSON được sinh từ mô hình rất hữu ích để mô tả cấu trúc và nhiều giới hạn trường. Tuy nhiên, một validator Python tùy biến hoặc quan hệ liên trường không nhất thiết hiện đầy đủ thành ràng buộc tương ứng trong JSON Schema. Cần viết rõ các điều kiện đó trong tài liệu API và kiểm thử thực thi ở máy chủ.

Cũng nên kiểm tra lược đồ nhập/xuất của các kiểu có bộ chuyển đổi `before`. Ví dụ, hợp đồng nhận tiền bằng chuỗi là quyết định của bài; không nên chỉ nhìn kiểu bên trong là `Decimal` rồi suy rằng tài liệu công khai đã mô tả chính xác mọi biểu diễn được nhận.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `int(value)` cho mọi nguồn, khiến `True` thành `1` hoặc `"2"` được API chấp nhận | Ép kiểu rộng làm mất dấu biểu diễn sai và nới hợp đồng ngoài ý muốn | Giữ `quantity: StrictInt`; chỉ chuyển chuỗi hợp lệ tại adapter CLI/CSV. Kiểm thử riêng `True`, `"2"`, `0`, `1`, `1000`, `1001` |
| Đọc tiền bằng `float`, rồi gọi `Decimal(value)` hoặc tự làm tròn đầu vào | Mất biểu diễn gốc và có thể thay đổi số tiền mà người gửi chưa đồng ý | Nhận chuỗi theo mẫu cho phép, tạo `Decimal` trực tiếp; từ chối `"NaN"`, `"1e2"`, `"12.345"` thay vì sửa chúng |
| Kiểm tra độ dài địa chỉ trước khi `strip()` | Chuỗi toàn khoảng trắng có thể vượt kiểm tra rồi biến thành rỗng sau đó | Chuẩn hóa NFC và cắt hai đầu trong `BeforeValidator`, sau đó áp dụng `min_length` và `max_length` |
| Dùng validator của `discount` để đọc các trường khai báo sau qua `info.data` | Dữ liệu phụ thuộc thứ tự khai báo; quan hệ có thể bị kiểm tra khi chưa đủ trường | Đặt điều kiện `discount <= subtotal()` trong `model_validator(mode="after")`, tính từ các dòng đã hợp lệ và trả lại `self` |
| Dựa vào `extra="forbid"` của mô hình ngoài để cấm trường lạ trong mọi đối tượng con | Cấu hình không tự lan qua mọi mô hình lồng; trường như `approved` có thể bị bỏ qua | Cho cả mô hình dòng hàng và mô hình giỏ kế thừa `InputModel`; kiểm thử trường lạ ở cả hai cấp |
| Gọi API giá/tồn kho trong validator từng dòng | Tăng số truy vấn, kết quả phụ thuộc mạng và vẫn không ngăn được cạnh tranh khi ghi | Thu thập SKU để đọc theo lô trong dịch vụ; dùng giá đáng tin cậy, kiểm tra quyền và bảo vệ tồn kho bằng giao dịch nguyên tử |
| Trả nguyên `exc.errors()` hoặc log toàn bộ thân yêu cầu | Đầu vào nhạy cảm có thể xuất hiện trong lỗi và log | Chỉ trả đường dẫn cùng mã lỗi đã ánh xạ; loại `input`, ngữ cảnh và URL như adapter ở mục 7; không ghi địa chỉ vào log |
| Dùng `model_copy(update=...)` để nhận bản cập nhật không tin cậy | Các giá trị cập nhật không được xác thực như khi tạo mô hình; dữ liệu sai có thể đi qua | Tạo dữ liệu ứng viên bằng `candidate = model.model_dump(); candidate.update(changes)`, rồi gọi `CheckoutInput.model_validate(candidate)`; với PATCH cần mô hình riêng để giữ khác biệt thiếu và `null` |

## Bài thực hành

Mỗi bài bắt đầu độc lập từ mô hình gốc của mục 6, không tự cộng dồn các chính sách mở rộng. Không thay đổi đồng thời nhiều quy tắc để làm một mẫu dữ liệu đi qua. Với mỗi thay đổi mã, viết ít nhất một kiểm thử chấp nhận và một kiểm thử từ chối.

### Bài 1. Adapter CSV không nới hợp đồng API

**Đầu vào:** Một dòng CSV đã được đọc thành `{"sku": "PEN-01", "quantity": "2", "unit_price": "3.50"}`. Adapter chỉ chấp nhận đúng ba cột này. Chính sách số lượng giống mục 4.2: không nhận khoảng trắng, dấu cộng hay số `0` đầu. Các biến thể của cột số lượng là `"02"`, `" 2 "`, `"0"` và `"1001"`.

**Đầu ra cần nộp:** Hàm `parse_csv_line` tạo `LineInput` với số lượng nguyên `2`, giá `Decimal("3.50")`; cả bốn biến thể phải bị từ chối. Giữ nguyên `StrictInt` để gọi trực tiếp `LineInput` với `quantity="2"` vẫn thất bại. Nêu cách adapter báo thiếu hoặc thừa cột.

### Bài 2. Từ chối SKU trùng thay vì tự gộp

**Đầu vào:** Giỏ `USD`, `fulfillment="pickup"`, không gửi địa chỉ, bỏ qua `discount` để dùng mặc định. Danh sách dòng ban đầu là:

```json
[
  {"sku": "BOOK-01", "quantity": 1, "unit_price": "10.00"},
  {"sku": "BOOK-01", "quantity": 2, "unit_price": "10.00"}
]
```

**Đầu ra cần nộp:** Validator liên trường từ chối giỏ trên mà không tự cộng số lượng. Khi đổi SKU dòng thứ hai thành `PEN-01`, giỏ phải hợp lệ, giữ hai dòng và tổng `30.00`. Viết hai kiểm thử tương ứng và giải thích độ phức tạp của cách phát hiện trùng.

### Bài 3. Trần tổng hàng theo tiền tệ

**Đầu vào:** Mỗi hàng trong bảng tạo một giỏ độc lập với `fulfillment="pickup"`, không địa chỉ, `discount="100"` và đúng một dòng `sku="BOOK-01"`, `quantity=2`. Trần tổng hàng **trước giảm giá** là `500000.00` cho USD và `100000000` cho VND.

| Tiền tệ | `unit_price` của dòng | Yêu cầu kiểm tra |
|---|---|---|
| USD | `"250000.00"` | Đúng bằng trần |
| USD | `"250000.01"` | Vượt trần |
| VND | `"50000000"` | Đúng bằng trần |
| VND | `"50000001"` | Vượt trần |

**Đầu ra cần nộp:** Validator chọn trần theo `currency`, chấp nhận đúng bằng trần và từ chối vượt trần trong cả hai loại tiền. Giữ nguyên mọi giới hạn một trường. Ghi kết quả chấp nhận/từ chối và số tiền sau giảm giá cho hai ca hợp lệ; chứng minh không dùng nhầm `total()` để xét trần.

### Bài 4. Thiết kế xác thực nội tại và dịch vụ nghiệp vụ

**Đầu vào:** Bốn yêu cầu độc lập đều qua được mô hình gốc, dùng USD, nhận tại cửa hàng, không địa chỉ, không giảm giá và một dòng số lượng `1`. Dữ liệu từ kho hàng/giá là dữ liệu minh họa đáng tin cậy tại thời điểm kiểm tra:

| Ca | Dòng hàng do khách gửi | Kết quả đọc nguồn giá/tồn kho |
|---|---|---|
| A | `BOOK-01`, giá `"79.90"` | Có SKU, giá chính thức `"80.00"`, tồn `5` |
| B | `GHOST-01`, giá `"10.00"` | Không có SKU |
| C | `BOOK-01`, giá `"80.00"` | Có SKU, giá chính thức `"80.00"`, tồn `0` |
| D | `BOOK-01`, giá `"80.00"` | Nguồn dữ liệu hết thời gian chờ, chưa biết giá hoặc tồn |

Chính sách của bài: nếu giá khách gửi lệch giá chính thức, từ chối và yêu cầu xác nhận lại, không âm thầm đổi giá.

**Đầu ra cần nộp:** Sơ đồ bước hoặc giả mã tách mô hình khỏi dịch vụ, cùng bảng quyết định cho A–D với mã lỗi đề xuất và việc có được thử lại không. Giải thích vì sao không đặt truy vấn “SKU tồn tại” và “giá khớp giá hiện tại” trong `check_relations`; nêu nơi bảo vệ tồn kho khi nhiều yêu cầu chạy đồng thời.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài 1–4</summary>

**Bài 1.** Dùng `parse_cli_quantity` ở mục 4.2 tại adapter, sau đó mới đưa số nguyên vào mô hình. Ví dụ dưới đây giả định hàm chuyển đổi ấy đã được khai báo hoặc nhập vào cùng module với `LineInput`:

```python
def parse_csv_line(row: dict[str, str]) -> LineInput:
    if set(row) != {"sku", "quantity", "unit_price"}:
        raise ValueError("CSV phải có đúng các cột sku, quantity, unit_price")
    return LineInput.model_validate({
        "sku": row["sku"],
        "quantity": parse_cli_quantity(row["quantity"]),
        "unit_price": row["unit_price"],
    })
```

`"2"` tạo số nguyên `2`; `"02"`, `" 2 "`, `"0"` sai mẫu cho phép và `"1001"` vượt giới hạn. `LineInput` vẫn không nhận chuỗi số khi được gọi trực tiếp vì không thay `StrictInt`. Kiểm tra tập khóa giúp báo thiếu/thừa cột trước khi truy cập khóa; adapter nhập tệp có thể bổ sung số dòng vào lỗi mà không lộ nguyên dữ liệu. Đây là chính sách của CSV, không phải thay đổi hợp đồng API.

**Bài 2.** Thêm validator sau bên trong `CheckoutInput`:

```python
    @model_validator(mode="after")
    def reject_duplicate_skus(self) -> Self:
        seen: set[str] = set()
        for line in self.lines:
            if line.sku in seen:
                raise ValueError("Mỗi mã hàng chỉ được xuất hiện một lần")
            seen.add(line.sku)
        return self
```

Với hai `BOOK-01`, lần gặp thứ hai phát sinh lỗi; thay dòng thứ hai thành `PEN-01` thì có hai khóa khác nhau và tổng `1 × 10.00 + 2 × 10.00 = 30.00`. Kiểm thử đầu dùng `pytest.raises(ValidationError)`, kiểm thử sau kiểm tra `len(model.lines) == 2` và `model.total() == Decimal("30.00")`. Cách dùng tập có thời gian trung bình tuyến tính theo số dòng và không sửa nội dung giỏ hàng; bộ nhớ phụ tăng theo số SKU khác nhau.

**Bài 3.** Thêm validator sau bên trong mô hình gốc, độc lập với bài 2:

```python
    @model_validator(mode="after")
    def check_subtotal_cap(self) -> Self:
        caps = {
            "USD": Decimal("500000.00"),
            "VND": Decimal("100000000"),
        }
        if self.subtotal() > caps[self.currency]:
            raise ValueError("Tổng tiền hàng vượt trần theo tiền tệ")
        return self
```

Ca USD đầu được nhận: tổng hàng `500000.00`, sau giảm giá `499900.00`; ca USD thứ hai bị từ chối vì tổng hàng `500000.02`. Ca VND đầu được nhận: tổng hàng `100000000`, sau giảm giá `99999900`; ca VND thứ hai bị từ chối vì tổng hàng `100000002`. So sánh `>` giữ đúng biên bằng trần. Hai ca vượt trần vẫn có `total()` dưới trần sau giảm giá `100`, nên nếu dùng `total()` thì kiểm thử từ chối sẽ bắt được lỗi thiết kế. Tính `subtotal()` từ dữ liệu đã có kiểu; không áp trần lên số tiền sau giảm giá vì đó là quy tắc khác.

**Bài 4.** Luồng đề xuất: giải mã/adapter → mô hình kiểm tra nội tại → dịch vụ thu thập SKU và đọc giá/tồn kho theo lô → kiểm tra quyền, tồn tại, giá và lượng hàng → nếu đạt thì tính lại từ giá chính thức và ghi trong giao dịch có bảo vệ tồn kho. Validator mô hình không truy vấn mạng và không gửi email hay thanh toán.

| Ca | Quyết định / mã lỗi đề xuất | Thử lại |
|---|---|---|
| A | Từ chối `price_mismatch`; khách phải xác nhận lại giá `80.00` | Không tự gửi lại nguyên yêu cầu; cần xác nhận dữ liệu mới |
| B | Từ chối `unknown_sku`; không tự bỏ dòng hàng | Không thử lại tự động cùng dữ liệu; cần sửa SKU |
| C | Từ chối `out_of_stock`; không tạo đơn vượt tồn | Không thử lại vô hạn; chỉ đánh giá lại khi có thông tin tồn mới |
| D | Báo `temporary_unavailable`, không kết luận SKU hoặc giá sai | Có thể thử lại có giới hạn với khoảng chờ, theo chính sách dịch vụ |

SKU tồn tại và giá hiện tại là dữ kiện bên ngoài: chúng thay đổi, truy vấn có thể thất bại và cần nhất quán với lúc ghi. Dịch vụ nghiệp vụ có đủ ngữ cảnh để xử lý; validator nội tại thì không. Kiểm tra tồn trước giao dịch chỉ là bước sơ bộ: thao tác giữ/trừ tồn phải nguyên tử, chẳng hạn cập nhật có điều kiện trong giao dịch, và phải xử lý trường hợp hàng vừa hết giữa lúc đọc và ghi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chú thích `quantity: int` trong `dataclass` không tương đương với trường `StrictInt` được Pydantic xác thực, đặc biệt với `True`?
2. Khi nào nên dùng validator `before`, validator trường `after` và validator mô hình `after`? Vì sao validator mô hình có thể chưa chạy khi một dòng hàng sai kiểu?
3. `shipping_address: Address | None` khác gì với `shipping_address: Address | None = None`? Khi cập nhật một phần, vì sao thiếu khóa và `null` cần được phân biệt?
4. Vì sao `Decimal(str(value))` sau khi đã đọc tiền thành `float` không chứng minh được đầu vào tuân thủ hợp đồng chuỗi thập phân?
5. Nếu đã xuất JSON Schema từ mô hình, có thể bỏ kiểm tra quan hệ giảm giá và địa chỉ tại máy chủ không? Vì sao?
6. Một mô hình từng hợp lệ có bảo đảm vẫn hợp lệ sau khi sửa danh sách con hoặc dùng `model_copy(update=...)` không?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. Type hint của `dataclass` không tự kiểm tra lúc chạy. Pydantic thực thi kiểm tra khi xác thực mô hình; `StrictInt` chặn cả chuỗi số lẫn boolean. Điểm dễ nhầm là `bool` kế thừa `int`, nên `isinstance(True, int)` vẫn đúng nhưng số lượng boolean không thuộc hợp đồng.
2. `before` kiểm tra biểu diễn thô hoặc chuẩn hóa trước phân tích kiểu; trường `after` kiểm tra giá trị đã có kiểu của một trường; mô hình `after` kiểm tra quan hệ giữa các trường. Nếu trường con thất bại, chưa có mô hình hoàn chỉnh để kiểm tra quan hệ; không nên tính tiền từ dữ liệu thô để cố gom thêm lỗi.
3. Dạng không có mặc định vẫn yêu cầu trường được gửi nhưng cho phép giá trị `None`; thêm `= None` cho phép bỏ trường và dùng mặc định. Với PATCH, thiếu thường là giữ nguyên còn `null` có thể là xóa, nên cần mô hình cập nhật riêng và theo dõi `model_fields_set` thay vì chỉ dùng `.get()`.
4. Chuyển thành `float` đã làm mất nguyên văn biểu diễn và có thể mất độ chính xác. Tạo chuỗi từ `float` không cho biết dữ liệu gốc có dùng ký pháp mũ, dạng JSON number hay bao nhiêu chữ số; phải kiểm tra chuỗi ban đầu trước khi tạo `Decimal`.
5. Không. Lược đồ mô tả cấu trúc và nhiều giới hạn trường nhưng validator Python tùy biến không nhất thiết được biểu diễn đầy đủ. Máy chủ vẫn phải thực thi quan hệ liên trường và kiểm thử nó; lược đồ không thay thế kiểm tra nghiệp vụ.
6. Không. Sửa sâu cấu trúc lồng có thể bỏ qua kiểm tra khi gán, còn `model_copy(update=...)` không xác thực bản cập nhật như tạo mới. Với dữ liệu không tin cậy, dựng dữ liệu ứng viên rồi xác thực lại qua mô hình thích hợp; việc đóng băng mô hình cũng không tự đóng băng mọi danh sách bên trong.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng liệt kê trường bắt buộc, mặc định, `null`, biểu diễn được phép và chính sách trường lạ.
- [ ] Số lượng chấp nhận `1` và `1000`, từ chối `0`, `1001`, `True` và chuỗi tại biên API; adapter CSV được kiểm thử riêng.
- [ ] Tiền được tạo từ chuỗi/`Decimal` theo hợp đồng, không đi qua `float`; kiểm thử `NaN`, vô cực, quá hai chữ số lẻ và vượt giới hạn.
- [ ] Địa chỉ được NFC/`strip()` trước kiểm tra độ dài; chuỗi rỗng và toàn khoảng trắng bị từ chối.
- [ ] Cả mô hình ngoài và mô hình dòng hàng đều từ chối trường không khai báo; danh sách được thử ở 0/1/50/51 phần tử.
- [ ] Quan hệ `ship`/`pickup` với địa chỉ, phần lẻ VND và giảm giá bằng/vượt tổng đều có kiểm thử độc lập.
- [ ] Tổng được tính từ các dòng hợp lệ; nếu có trần tổng thì kiểm tra rõ trước hay sau giảm giá và thử đúng bằng trần.
- [ ] Giá chính thức, quyền giảm giá và tồn kho được kiểm tra ở dịch vụ; thao tác trừ tồn được bảo vệ nguyên tử khi ghi.
- [ ] Phản hồi lỗi chỉ chứa đường dẫn/mã đã ánh xạ, không chứa địa chỉ hoặc toàn bộ đầu vào; lỗi mô hình và lỗi tạm thời được phân loại riêng.
- [ ] Không dùng `model_construct()` hay `model_copy(update=...)` để bỏ qua xác thực dữ liệu ngoài; bộ kiểm thử hợp đồng được chạy khi nâng phiên bản phụ thuộc.

## Kết luận

Một ranh giới dữ liệu tốt không chỉ phát hiện “sai kiểu”. Nó công bố biểu diễn được nhận, chuẩn hóa những gì thật sự tương đương, chuyển đổi không làm mất ý nghĩa, rồi kiểm tra ràng buộc trường và quan hệ giữa các trường. Những điều phụ thuộc người dùng hiện tại, dữ liệu bên ngoài hoặc cạnh tranh đồng thời được giữ ở dịch vụ nghiệp vụ và tầng lưu trữ.

Khi thêm một trường mới, hãy trả lời ba câu hỏi trước khi viết validator: **giá trị hợp lệ là gì, biểu diễn nào được chấp nhận, và quy tắc này thuộc phạm vi của một trường, một mô hình hay cả giao dịch?** Câu trả lời rõ ràng sẽ giúp API, CLI, tác vụ nền và dữ liệu lưu trữ cùng tuân thủ một hợp đồng có thể kiểm thử.

## Tài liệu tham khảo

1. [Pydantic v2 — Validators](https://docs.pydantic.dev/latest/concepts/validators/)
   Tra cứu validator trước/sau phân tích kiểu, validator mô hình, thứ tự thực thi và yêu cầu trả lại giá trị.
2. [Pydantic v2 — Strict Mode](https://docs.pydantic.dev/latest/concepts/strict_mode/)
   Đối chiếu xác thực nghiêm ngặt với chuyển đổi kiểu mặc định; kiểm tra khác biệt giữa nguồn dữ liệu Python và JSON khi thiết kế hợp đồng.
3. [Pydantic v2 — Error Handling](https://docs.pydantic.dev/latest/errors/errors/)
   Tra cứu `ValidationError`, cấu trúc lỗi và cách tùy biến phản hồi lỗi của ứng dụng.
4. [Python — decimal: Decimal fixed-point and floating-point arithmetic](https://docs.python.org/3/library/decimal.html)
   Tra cứu cách tạo `Decimal`, kiểm tra hữu hạn, ngữ cảnh độ chính xác và quy tắc làm tròn với `quantize()`.
