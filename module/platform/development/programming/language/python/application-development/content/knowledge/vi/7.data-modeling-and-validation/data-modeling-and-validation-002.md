# Biểu diễn dữ liệu bằng dataclass, TypedDict và mô hình xác thực

> **Trọng tâm bài học:** Phân biệt đối tượng dữ liệu nội bộ, hợp đồng dictionary và mô hình xác thực để đặt đúng lớp bảo vệ ở từng ranh giới ứng dụng Python. **Nguyên tắc cốt lõi:** Annotation không xác thực dữ liệu lúc chạy; phải kiểm tra dữ liệu bên ngoài trước khi ánh xạ sang dạng nội bộ và xuất dữ liệu có chủ đích.

## Mục tiêu học tập

- Phân biệt bảo đảm lúc chạy của `dataclass`, `TypedDict` và mô hình Pydantic 2.
- Thiết kế đối tượng nội bộ có bất biến đơn giản, mặc định độc lập và cách cập nhật phù hợp.
- Biểu diễn khóa có thể vắng mặt riêng với giá trị có thể là `None` trong hợp đồng dữ liệu.
- Xác thực đầu vào bằng ràng buộc trường, chuẩn hóa, kiểu strict và validator nhiều trường.
- Ánh xạ dữ liệu qua các lớp mà không mất độ chính xác của `Decimal` hoặc làm lộ trường nội bộ.
- Kiểm chứng đầu vào hợp lệ, đầu vào sai và trường hợp biên bằng kiểm thử có kết quả quan sát được.

Một ứng dụng Python thường nhận dữ liệu từ nhiều nơi: đối số dòng lệnh, biến môi trường, tệp cấu hình, JSON của API, hàng dữ liệu trong cơ sở dữ liệu hoặc thông điệp của tác vụ nền. Cùng một mặt hàng có thể xuất hiện dưới dạng `dict`, đối tượng Python và JSON, nhưng ba dạng đó không có cùng mức bảo đảm.

`dataclass`, `TypedDict` và mô hình xác thực giải quyết ba nhu cầu khác nhau:

- **`dataclass`** giúp xây dựng đối tượng dữ liệu với ít mã lặp.
- **`TypedDict`** mô tả hình dạng một dictionary cho công cụ kiểm tra kiểu tĩnh.
- **Mô hình xác thực** kiểm tra, và có thể chuyển đổi, dữ liệu trong lúc chương trình chạy.

Bài học dùng Python 3.11 trở lên. Các ví dụ `dataclass` và `TypedDict` chỉ cần thư viện chuẩn; phần xác thực dùng API của **Pydantic 2**, không dùng API Pydantic 1.

## 1. Phân biệt hình dạng, kiểu dữ liệu và tính hợp lệ

Xét dữ liệu tạo mặt hàng trong một công cụ quản trị:

```python
payload = {
    "sku": "BOOK-01",
    "name": "Sổ ghi chép",
    "unit_price": "49000.00",
    "stock": 12,
    "tags": ["stationery"],
}
```

Ta cần trả lời những câu hỏi khác nhau:

1. Có đủ các trường bắt buộc không? Có trường lạ không?
2. `stock` là số nguyên hay chuỗi? `unit_price` nên là `float`, `str` hay `Decimal`?
3. Số lượng tồn kho có âm không? Giá có lớn hơn 0 không và có đúng độ chính xác cho phép không?
4. Người gọi có quyền tạo mặt hàng không? SKU đã tồn tại chưa?

Ba câu đầu có thể xử lý phần lớn bằng mô hình dữ liệu và xác thực. Câu cuối cần ngữ cảnh ứng dụng, quyền truy cập và cơ sở dữ liệu. Một đối tượng đã qua xác thực không đồng nghĩa với một thao tác đã được phép thực hiện.

| Cơ chế | Kết quả khi chạy | Kiểm tra kiểu tự động lúc chạy | Phù hợp nhất |
|---|---|---|---|
| `dataclass` | Một instance của lớp | Không; chỉ có kiểm tra do bạn tự viết | Dữ liệu nội bộ, đối tượng giá trị, kết quả của dịch vụ |
| `TypedDict` | Một `dict` thông thường | Không | Hợp đồng dictionary, bản ghi, giao tiếp với mã đang dùng `dict` |
| Mô hình Pydantic | Một instance đã được xác thực theo mô hình | Có, khi đi qua cơ chế xác thực | Dữ liệu đầu vào/đầu ra ở ranh giới hệ thống |

Type hint hỗ trợ trình soạn thảo và công cụ kiểm tra kiểu. Nó không tự biến Python thành ngôn ngữ cưỡng chế mọi kiểu lúc chạy.

## 2. Dùng dataclass cho đối tượng dữ liệu nội bộ

### 2.1. Những phần mã được tạo tự động

Với một lớp thông thường, bạn thường phải tự viết hàm khởi tạo, biểu diễn chuỗi và so sánh giá trị. `@dataclass` tạo những phần đó từ các trường được khai báo:

```python
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Product:
    sku: str
    name: str
    unit_price: Decimal
    stock: int = 0
    tags: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if (
            not isinstance(self.unit_price, Decimal)
            or not self.unit_price.is_finite()
            or self.unit_price <= 0
        ):
            raise ValueError("Giá phải là Decimal hữu hạn và lớn hơn 0")
        if type(self.stock) is not int or self.stock < 0:
            raise ValueError("Tồn kho phải là số nguyên không âm")


product = Product(
    sku="BOOK-01",
    name="Sổ ghi chép",
    unit_price=Decimal("49000.00"),
    stock=12,
    tags=("stationery",),
)

print(product.sku)  # BOOK-01
print(product.stock)  # 12
```

Các lựa chọn trong ví dụ có ý nghĩa cụ thể:

- `frozen=True` ngăn việc gán lại thuộc tính bằng thao tác thông thường sau khi khởi tạo.
- `slots=True` giới hạn thuộc tính theo các slot được tạo và có thể giảm bộ nhớ cho nhiều instance. Không nên dựa vào nó như một cơ chế bảo mật.
- `field(default_factory=tuple)` tạo giá trị mặc định khi khởi tạo. Với tuple rỗng, có thể dùng trực tiếp `tags = ()`; ở đây cách viết cũng minh họa cơ chế factory.
- `__post_init__` chạy sau hàm khởi tạo do dataclass sinh ra. Đây là nơi có thể kiểm tra các bất biến đơn giản.

Ví dụ cố ý chỉ viết kiểm tra lúc chạy cho giá và tồn kho. Dataclass **không tự kiểm tra** `sku`, `name` hoặc từng phần tử của `tags` chỉ vì chúng có chú thích kiểu. Nếu một điều kiện phải luôn đúng với mọi đối tượng nghiệp vụ, hãy bảo vệ nó bằng mã rõ ràng hoặc một đường khởi tạo được kiểm soát, không dựa vào annotation.

Kiểm tra `type(self.stock) is int` loại cả `True` và `False`. Trong Python, `bool` là lớp con của `int`, nhưng `True` không phải một số lượng tồn kho có ý nghĩa trong hợp đồng này.

### 2.2. Giá trị mặc định có thể thay đổi

Khi một trường chứa `list`, `dict` hoặc `set`, cần một đối tượng mới cho mỗi instance:

```python
from dataclasses import dataclass, field


@dataclass
class ImportReport:
    source: str
    errors: list[str] = field(default_factory=list)


first = ImportReport(source="a.csv")
second = ImportReport(source="b.csv")
first.errors.append("Dòng 2 thiếu SKU")

assert second.errors == []
```

Không dùng một danh sách chung làm mặc định. Với các mặc định mutable thông dụng như `[]`, dataclass từ chối khai báo và yêu cầu dùng factory. Factory cũng hữu ích khi giá trị mặc định phải được tính riêng tại thời điểm khởi tạo.

### 2.3. Frozen không có nghĩa là bất biến sâu

`frozen=True` không tự đóng băng các đối tượng lồng bên trong:

```python
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Batch:
    items: list[str] = field(default_factory=list)


batch = Batch()
batch.items.append("BOOK-01")  # Vẫn thay đổi được danh sách bên trong
```

Nếu cần đối tượng giá trị khó bị sửa ngoài ý muốn, ưu tiên các trường có giá trị bất biến như `str`, `Decimal`, `tuple` và các đối tượng con phù hợp. Tuple chứa một dictionary vẫn không làm dictionary đó bất biến.

Để tạo một phiên bản mới từ đối tượng frozen, có thể dùng `replace`:

```python
from dataclasses import replace

restocked = replace(product, stock=20)
assert product.stock == 12
assert restocked.stock == 20
```

Với lớp trên, `replace` tạo một đối tượng mới và đi qua phần khởi tạo, bao gồm `__post_init__`. Đừng xem `frozen` là một thiết kế đầy đủ cho việc cập nhật tồn kho: cập nhật đồng thời vẫn cần xử lý giao dịch ở tầng lưu trữ.

### 2.4. Chuyển dataclass sang dict

```python
from dataclasses import asdict

record = asdict(product)
assert isinstance(record["unit_price"], Decimal)
```

`asdict` đệ quy qua các dataclass lồng nhau và các container được hỗ trợ; các giá trị khác được sao chép sâu. Nó không phải một bộ mã hóa JSON. Giá trị `Decimal` ở trên vẫn không thể được `json.dumps` xử lý mặc định.

Cũng không nên trả thẳng `asdict` của mọi đối tượng nội bộ cho API. Khi lớp được bổ sung trường như giá vốn hoặc ghi chú quản trị, cách xuất toàn bộ trường có thể vô tình làm lộ dữ liệu. Hợp đồng công khai nên được ánh xạ hoặc khai báo riêng.

## 3. Dùng TypedDict khi giao diện cần dictionary

### 3.1. Mô tả các khóa và kiểu giá trị

`TypedDict` phù hợp khi bạn cần giữ dạng `dict`, chẳng hạn một bản ghi chuẩn bị ghi vào kho dữ liệu hoặc thông điệp truyền cho thư viện khác:

```python
from typing import NotRequired, TypedDict


class ProductRecord(TypedDict):
    sku: str
    name: str
    unit_price: str
    stock: int
    tags: NotRequired[list[str]]


def product_to_record(product: Product) -> ProductRecord:
    return {
        "sku": product.sku,
        "name": product.name,
        "unit_price": str(product.unit_price),
        "stock": product.stock,
        "tags": list(product.tags),
    }
```

Ở đây, giá tiền được lưu thành chuỗi thập phân theo hợp đồng bản ghi. Không chuyển qua `float`, vì biểu diễn nhị phân có thể không giữ chính xác giá trị thập phân mong muốn.

Công cụ kiểm tra kiểu có thể phát hiện các lỗi như thiếu `sku`, ghi `stock` thành chuỗi hoặc truy cập một khóa không được khai báo trong ngữ cảnh nó phân tích được. Khi chạy, bản ghi vẫn chỉ là dictionary:

```python
record = product_to_record(product)
assert isinstance(record, dict)
print(record["unit_price"])  # 49000.00
```

Không dùng `isinstance(record, ProductRecord)` để xác thực: `TypedDict` không hỗ trợ kiểm tra instance theo cách đó.

### 3.2. Khóa không bắt buộc khác với giá trị có thể là None

```python
from typing import NotRequired, TypedDict


class ProductPatch(TypedDict):
    name: NotRequired[str]
    description: NotRequired[str | None]
```

Trong hợp đồng này:

- Không có khóa `name`: không yêu cầu đổi tên.
- Có `name` với một chuỗi: yêu cầu đổi tên.
- Không có khóa `description`: không thay đổi mô tả.
- Có `description: None`: yêu cầu xóa mô tả, nếu ứng dụng cho phép.

`NotRequired` nói về **sự hiện diện của khóa**. `str | None` nói về **giá trị được phép** khi khóa xuất hiện. Hai khái niệm không thay thế nhau.

Có thể dùng `TypedDict(total=False)` khi tất cả các khóa đều không bắt buộc, rồi dùng `Required` để chỉ ra ngoại lệ. Với một số ít khóa tùy chọn, `NotRequired` thường dễ đọc hơn.

### 3.3. TypedDict không xác thực dữ liệu JSON

Đoạn mã sau không tạo ra một bước kiểm tra dữ liệu:

```python
import json

raw = '{"sku": "BOOK-01", "stock": "nhiều"}'
data = json.loads(raw)
```

`json.loads` kiểm tra cú pháp JSON, không kiểm tra hợp đồng mặt hàng. Việc gán một annotation `ProductRecord`, hoặc dùng `typing.cast(ProductRecord, data)`, cũng không kiểm tra các khóa hay chuyển `stock` thành số nguyên. `cast` chỉ là thông tin cho công cụ kiểm tra kiểu.

Hệ quả thực tế: dùng TypedDict cho dictionary đã có nguồn đáng tin cậy hoặc đã đi qua bước xác thực. Đừng lấy annotation làm bằng chứng rằng dữ liệu từ mạng, tệp hay hàng đợi đã an toàn để sử dụng.

## 4. Dùng mô hình xác thực tại ranh giới ứng dụng

### 4.1. Cài đặt và khai báo hợp đồng

Trong môi trường ảo của dự án, ví dụ này cần Pydantic 2:

```bash
python -m pip install "pydantic>=2,<3"
```

Với một ứng dụng phát hành thực tế, khai báo phụ thuộc và khóa phiên bản theo quy trình của dự án, thay vì cài lại một cách tùy ý mỗi lần triển khai.

Mô hình dưới đây dành cho thao tác quản trị tạo mặt hàng, không phải dữ liệu đặt mua của khách hàng. Giá bán trong đơn hàng phải được lấy và kiểm tra ở phía máy chủ theo quy tắc kinh doanh, không tin giá do khách gửi lên.

```python
from decimal import Decimal
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    field_validator,
)


Price = Annotated[
    Decimal,
    Field(gt=0, max_digits=12, decimal_places=2, allow_inf_nan=False),
]
Tag = Annotated[str, Field(min_length=1, max_length=32)]


class ProductCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    sku: str = Field(
        min_length=3,
        max_length=24,
        pattern=r"^[A-Z0-9-]+$",
    )
    name: str = Field(min_length=1, max_length=120)
    unit_price: Price
    stock: Annotated[StrictInt, Field(ge=0)] = 0
    tags: list[Tag] = Field(default_factory=list, max_length=10)

    @field_validator("sku", mode="before")
    @classmethod
    def normalize_sku(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("tags")
    @classmethod
    def require_unique_tags(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("Các nhãn không được trùng nhau")
        return value
```

Hợp đồng thể hiện rõ các quyết định:

- Chỉ nhận các trường được khai báo. `extra="forbid"` bắt cả lỗi gõ sai tên trường, thay vì âm thầm bỏ qua.
- SKU được chuẩn hóa trước khi kiểm tra chiều dài và mẫu ký tự.
- Chuỗi tên và nhãn được bỏ khoảng trắng đầu cuối; chuỗi rỗng sau chuẩn hóa không hợp lệ.
- Giá là số thập phân hữu hạn, dương, với giới hạn chữ số theo mô hình. Chuỗi như `"49000.00"` được chấp nhận và phân tích thành `Decimal`.
- Tồn kho phải thực sự là `int` không âm. `StrictInt` không nhận `"12"`, `12.0` hoặc `True` thay cho số nguyên.
- Danh sách nhãn có tối đa mười phần tử và không có nhãn trùng nhau sau khi xác thực chuỗi.

Giới hạn `max_length` trên chuỗi không thay thế giới hạn dung lượng request. Web server hoặc lớp nhập tệp vẫn cần giới hạn số byte được nhận, kích thước tệp và số bản ghi theo khả năng hệ thống.

### 4.2. Xác thực và quan sát kết quả

```python
incoming = {
    "sku": " book-01 ",
    "name": " Sổ ghi chép ",
    "unit_price": "49000.00",
    "stock": 12,
    "tags": ["stationery"],
}

command = ProductCreate.model_validate(incoming)

assert command.sku == "BOOK-01"
assert command.name == "Sổ ghi chép"
assert command.unit_price == Decimal("49000.00")
assert command.stock == 12
```

Sau bước này, code xử lý có thể dùng thuộc tính đã được kiểm tra theo hợp đồng thay vì lặp lại truy cập dictionary và chuyển kiểu ở từng nơi.

Cần phân biệt **xác thực** với **chuyển đổi ngầm**. Pydantic có thể chuyển một số đầu vào sang kiểu đích trong chế độ thông thường. Điều đó hữu ích với dữ liệu từ CLI hoặc biểu mẫu, nhưng cũng có thể che lỗi tích hợp nếu hợp đồng cần kiểu chính xác. Ví dụ này chủ động cho phép giá dạng chuỗi và chủ động không cho phép tồn kho dạng chuỗi.

Không bật strict một cách máy móc cho mọi trường rồi vẫn kỳ vọng mọi đầu vào cũ được nhận. Chế độ strict có thể có hành vi khác giữa đối tượng Python và dữ liệu JSON, nhất là với những kiểu JSON không biểu diễn trực tiếp như `Decimal` hoặc ngày giờ. Hãy kiểm thử đúng đường nhập dữ liệu mà ứng dụng sử dụng.

### 4.3. Xử lý lỗi mà không che mất thông tin cần thiết

```python
from pydantic import ValidationError

bad_payload = {
    "sku": "BOOK-01",
    "name": "Sổ ghi chép",
    "unit_price": "49000.00",
    "stock": "12",
    "internal_note": "Trường không được nhận",
}

try:
    ProductCreate.model_validate(bad_payload)
except ValidationError as exc:
    public_errors = [
        {"field": list(error["loc"]), "code": error["type"]}
        for error in exc.errors()
    ]
    print(public_errors)
```

Đầu vào này vi phạm cả kiểu `stock` và quy tắc không nhận trường lạ. `loc` cho biết vị trí lỗi; với mô hình lồng nhau, nó có thể gồm tên trường và chỉ số phần tử trong danh sách.

Thông báo lỗi công khai có thể ánh xạ mã lỗi sang tiếng Việt. Không nên trả nguyên văn toàn bộ lỗi hoặc ghi toàn bộ payload vào log khi dữ liệu có mật khẩu, token, thông tin cá nhân hay trường nội bộ. Cũng không nên bắt mọi `Exception` rồi quy về “dữ liệu sai”: lỗi cơ sở dữ liệu hoặc lỗi lập trình cần đường xử lý riêng.

Nếu nhận chuỗi JSON trực tiếp, có thể dùng `ProductCreate.model_validate_json(raw_json)`. Không nhầm phương thức này với `model_validate`, vốn nhận đối tượng Python. Kiểm thử dữ liệu và chính sách chuyển đổi của từng đường nhập, thay vì giả định hai đường luôn hoàn toàn giống nhau.

## 5. Tách mô hình đầu vào, đối tượng nội bộ và bản ghi xuất ra

Một luồng đơn giản có thể được tổ chức như sau:

```mermaid
flowchart TD
    A["JSON, CLI hoặc thông điệp hàng đợi"] --> B["Mô hình đầu vào: kiểu, giới hạn và chuẩn hóa"]
    B --> C{"Hợp lệ theo hợp đồng?"}
    C -- "Không" --> D["Trả vị trí trường và mã lỗi, không trả payload"]
    C -- "Có" --> E["Dịch vụ: kiểm tra quyền, SKU trùng và nghiệp vụ"]
    E --> F["Đối tượng nội bộ và thao tác lưu trong giao dịch"]
    F --> G["Mô hình đầu ra hoặc ánh xạ bản ghi có chủ đích"]
    G --> H["Dictionary hoặc JSON theo hợp đồng công khai"]
```

Với các lớp đã khai báo, phần chuyển từ đầu vào hợp lệ sang đối tượng nội bộ rất rõ:

```python
def to_product(command: ProductCreate) -> Product:
    return Product(
        sku=command.sku,
        name=command.name,
        unit_price=command.unit_price,
        stock=command.stock,
        tags=tuple(command.tags),
    )


product = to_product(command)
record: ProductRecord = product_to_record(product)
```

Việc ánh xạ tường minh có vài lợi ích:

- Không để cấu trúc API chi phối hoàn toàn đối tượng nội bộ hoặc bảng dữ liệu.
- Thấy rõ nơi đổi `list` thành `tuple` và `Decimal` thành chuỗi.
- Không tự động truyền thêm trường nhạy cảm khi lớp nguồn thay đổi.
- Có một điểm dễ kiểm thử khi hợp đồng API và lưu trữ tiến hóa khác nhau.

Không bắt buộc mỗi ứng dụng đều phải có ba lớp giống hệt nhau. Với một chương trình nhỏ, một mô hình xác thực có thể đủ. Khi dữ liệu có vòng đời khác nhau, quyền khác nhau hoặc hợp đồng công khai ổn định hơn cấu trúc nội bộ, việc tách lớp thường đáng giá.

Quy tắc liên quan đến dữ liệu hiện có, như SKU duy nhất, không thể được bảo đảm chỉ bằng kiểm tra trước khi lưu. Hai request có thể cùng vượt qua bước “chưa tồn tại”. Cần ràng buộc duy nhất trong cơ sở dữ liệu và xử lý lỗi cạnh tranh phù hợp.

## 6. Tuần tự hóa và các bẫy sau khi xác thực

### 6.1. Dictionary Python khác JSON

```python
python_data = command.model_dump()
json_data = command.model_dump(mode="json")
json_text = command.model_dump_json()

assert isinstance(python_data["unit_price"], Decimal)
assert isinstance(json_data["unit_price"], str)
assert isinstance(json_text, str)
```

Trong mô hình này, chế độ Python giữ `Decimal`, còn chế độ JSON chuyển giá thành chuỗi phù hợp với JSON. `model_dump_json` trả chuỗi JSON đã mã hóa; đừng đưa chuỗi đó qua một bộ mã hóa JSON khác nếu bạn muốn một object JSON, vì có thể biến nó thành chuỗi bị mã hóa hai lần.

Cần công bố rõ giá trong API là chuỗi thập phân hay đơn vị tiền nhỏ nhất dưới dạng số nguyên. Với hệ thống nhiều loại tiền, còn phải biểu diễn mã tiền tệ và quy tắc độ chính xác; hai chữ số thập phân không phải quy tắc đúng cho mọi loại tiền.

### 6.2. Trường có thể là None chưa chắc được bỏ qua

Trong Pydantic 2:

```python
from pydantic import BaseModel


class Example(BaseModel):
    note: str | None
    optional_note: str | None = None
```

`note` phải xuất hiện nhưng có thể mang giá trị `None`. `optional_note` có thể vắng mặt vì có mặc định. Đây là cách phân biệt tương tự giữa khả năng vắng khóa và giá trị null khi thiết kế TypedDict, nhưng cú pháp khai báo khác nhau.

Với cập nhật từng phần, cần giữ được sự khác biệt giữa “không gửi trường” và “gửi null”. Ví dụ một mô hình patch có thể dùng `model_dump(exclude_unset=True)` để chỉ lấy các trường đã được người gọi cung cấp. Nếu null có ý nghĩa xóa dữ liệu, không dùng `exclude_none=True` một cách tùy tiện vì nó có thể làm mất ý định đó. Mô hình patch cũng cần quy tắc riêng để từ chối null ở những trường không được phép xóa.

### 6.3. Đối tượng có thể bị thay đổi sau khi tạo

Theo cấu hình mặc định, việc gán thuộc tính sau khởi tạo không tự động được xác thực lại. Nếu cần kiểm tra lúc gán, cân nhắc `ConfigDict(validate_assignment=True)`. Nếu muốn ngăn gán lại thuộc tính, có thể dùng cấu hình frozen phù hợp.

Cả hai lựa chọn đều không tự giải quyết mọi thay đổi lồng nhau. Một thao tác như `model.tags.append(...)` thay đổi danh sách tại chỗ, không phải phép gán thuộc tính để kiểm tra lại. Đối tượng đi qua xác thực một lần không phải giấy bảo đảm cho mọi trạng thái tương lai.

Ngoài ra, `model_construct()` bỏ qua xác thực. `model_copy(update=...)` không tự xác thực các giá trị cập nhật. Chỉ dùng các đường đó khi dữ liệu đã đáng tin và bạn hiểu rõ điều kiện của chúng; không dùng làm lối tắt xử lý payload từ bên ngoài.

## 7. Mô hình lồng nhau và quy tắc nhiều trường

Không phải mọi hợp đồng đều phẳng. Ví dụ một lịch khuyến mại cần thời điểm kết thúc sau thời điểm bắt đầu:

```python
from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, model_validator


class PromotionWindow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @model_validator(mode="after")
    def check_time_order(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("Thời điểm kết thúc phải sau thời điểm bắt đầu")
        return self


class ProductSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product: ProductCreate
    promotion: PromotionWindow | None = None
```

`AwareDatetime` yêu cầu datetime có thông tin múi giờ để tránh so sánh mơ hồ giữa thời điểm có và không có múi giờ. Kiểm tra quan hệ giữa các trường nằm ở `model_validator`; nó chạy sau khi các trường của mô hình đã được xác thực thành công.

Không nên dùng validator để gửi email, trừ tồn kho, gọi dịch vụ thanh toán hoặc ghi cơ sở dữ liệu. Xác thực nên dễ lặp lại và không tạo tác dụng phụ. Các thao tác phụ thuộc quyền, giao dịch và dịch vụ bên ngoài thuộc tầng xử lý ứng dụng.

Một lớp con không tự thừa hưởng cấu hình từ lớp chứa nó chỉ vì được khai báo thành trường. Nếu mọi mô hình ở ranh giới đều cần từ chối trường lạ, hãy cấu hình nhất quán bằng lớp cơ sở dùng chung hoặc khai báo rõ trên từng mô hình cần thiết.

## 8. Kiểm thử hợp đồng dữ liệu

Kiểm thử không chỉ hỏi “đầu vào tốt có chạy không”, mà còn hỏi “đầu vào sai có bị từ chối đúng cách không” và “đầu ra sau chuẩn hóa có đúng không”.

Ví dụ dưới đây dùng `pytest`, với giả định `ProductCreate` đã được import từ mã ứng dụng:

```python
from decimal import Decimal

import pytest
from pydantic import ValidationError


def valid_payload() -> dict[str, object]:
    return {
        "sku": " book-01 ",
        "name": " Sổ ghi chép ",
        "unit_price": "49000.00",
        "stock": 12,
        "tags": ["stationery"],
    }


def test_normalizes_valid_payload() -> None:
    result = ProductCreate.model_validate(valid_payload())
    assert result.sku == "BOOK-01"
    assert result.name == "Sổ ghi chép"
    assert result.unit_price == Decimal("49000.00")


@pytest.mark.parametrize("stock", [-1, "12", 12.5, True])
def test_rejects_invalid_stock(stock: object) -> None:
    data = valid_payload()
    data["stock"] = stock
    with pytest.raises(ValidationError):
        ProductCreate.model_validate(data)


def test_rejects_unknown_field() -> None:
    data = valid_payload()
    data["admin_only"] = True
    with pytest.raises(ValidationError):
        ProductCreate.model_validate(data)


def test_serializes_decimal_as_json_string() -> None:
    result = ProductCreate.model_validate(valid_payload())
    assert result.model_dump(mode="json")["unit_price"] == "49000.00"
```

Các nhóm ca còn nên có:

| Nhóm | Ví dụ cần thử | Mục đích |
|---|---|---|
| Thiếu dữ liệu | Không gửi `sku`, `name` hoặc `unit_price` | Phân biệt bắt buộc với mặc định |
| Biên giá trị | Giá bằng 0, âm, nhiều chữ số thập phân hoặc không hữu hạn | Kiểm tra ràng buộc số thập phân |
| Chuỗi | SKU sai ký tự, tên chỉ có khoảng trắng | Kiểm tra thứ tự chuẩn hóa và xác thực |
| Container | Nhãn rỗng, nhãn trùng, quá mười nhãn | Kiểm tra từng phần tử và toàn danh sách |
| Mô hình lồng nhau | Khuyến mại kết thúc trước khi bắt đầu | Kiểm tra quan hệ nhiều trường và vị trí lỗi |
| Cập nhật | Không gửi trường, gửi null, gửi giá trị mới | Không đánh đồng ba ý nghĩa cập nhật |
| Đường tích hợp | JSON qua API, chuỗi qua CLI, thông điệp từ worker | Không giả định mọi nguồn có cùng kiểu đầu vào |

Kiểm tra kiểu tĩnh bổ sung một lớp bảo vệ khác: nó có thể phát hiện việc truyền sai dạng `ProductRecord` trước khi chạy. Nhưng các ca kiểm thử lúc chạy vẫn cần thiết cho dữ liệu không được biết trước khi triển khai.

## 9. Cách lựa chọn trong ứng dụng Python

- **Dùng dataclass** khi muốn đối tượng Python nhẹ, có tên trường rõ ràng và hành vi dữ liệu nội bộ. Tự thiết kế bất biến nếu cần.
- **Dùng TypedDict** khi hợp đồng thực sự là dictionary và bạn muốn công cụ kiểm tra kiểu hiểu các khóa. Không dùng nó làm bộ xác thực.
- **Dùng mô hình xác thực** khi dữ liệu đi vào hoặc đi ra một ranh giới không thể tin cậy hoàn toàn. Quyết định rõ trường nào được chuyển kiểu, trường nào cần strict và trường lạ bị xử lý ra sao.
- **Kết hợp chúng** khi mỗi dạng phục vụ một trách nhiệm khác nhau. Không chuyển đổi qua nhiều lớp chỉ để làm kiến trúc có vẻ đầy đủ.

Trong dịch vụ WSGI hoặc ASGI, mô hình đầu vào thường nằm sát bộ xử lý request. Trong CLI, nó có thể nằm sau bộ phân tích đối số. Trong tác vụ nền, xác thực vẫn cần ở phía consumer, vì thông điệp có thể đến từ phiên bản ứng dụng cũ hoặc một nhà sản xuất khác. Chỉ việc web API đã xác thực trước đó không đủ bảo đảm cho mọi đường nhập dữ liệu.

## 10. Sản phẩm mẫu: công cụ nhập một mặt hàng từ JSON

### Bối cảnh và hợp đồng đầu-cuối

Một nhân viên quản trị xuất một bản ghi từ công cụ nhập liệu và đưa vào CLI qua stdin. Dữ liệu có SKU `" book-01 "`, tên `" Sổ ghi chép "`, giá `"49000.00"`, tồn kho `12` và nhãn `"stationery"`. CLI phải chuẩn hóa chuỗi, xác thực hợp đồng, tạo đối tượng nội bộ và xuất một object JSON chứa bản ghi đã chọn trường. Khi dữ liệu sai, CLI chỉ xuất vị trí và mã lỗi, trả mã thoát `2`, không in lại nội dung đã nhập.

Đây là công cụ minh họa xử lý **một bản ghi**, không lưu cơ sở dữ liệu và không thay cho kiểm tra quyền quản trị. Dùng Python 3.11+ và Pydantic 2 như phần cài đặt; lưu toàn bộ mã sau thành `import_product.py`. Các tên lớp riêng giúp ví dụ chạy độc lập, không phụ thuộc những biến đã tạo ở các đoạn trước.

```python
import json
import sys
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated, TypedDict

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    ValidationError,
    field_validator,
)


Price = Annotated[
    Decimal,
    Field(gt=0, max_digits=12, decimal_places=2, allow_inf_nan=False),
]
Tag = Annotated[str, Field(min_length=1, max_length=32)]
MAX_INPUT_BYTES = 16_384


class CatalogInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    sku: str = Field(min_length=3, max_length=24, pattern=r"^[A-Z0-9-]+$")
    name: str = Field(min_length=1, max_length=120)
    unit_price: Price
    stock: Annotated[StrictInt, Field(ge=0)] = 0
    tags: list[Tag] = Field(default_factory=list, max_length=10)

    @field_validator("sku", mode="before")
    @classmethod
    def normalize_sku(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("tags")
    @classmethod
    def require_unique_tags(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("Các nhãn không được trùng nhau")
        return value


@dataclass(frozen=True, slots=True)
class CatalogItem:
    sku: str
    name: str
    unit_price: Decimal
    stock: int
    tags: tuple[str, ...]


class CatalogRecord(TypedDict):
    sku: str
    name: str
    unit_price: str
    stock: int
    tags: list[str]


def import_one(raw_json: bytes) -> CatalogRecord:
    command = CatalogInput.model_validate_json(raw_json)
    item = CatalogItem(
        sku=command.sku,
        name=command.name,
        unit_price=command.unit_price,
        stock=command.stock,
        tags=tuple(command.tags),
    )
    return {
        "sku": item.sku,
        "name": item.name,
        "unit_price": str(item.unit_price),
        "stock": item.stock,
        "tags": list(item.tags),
    }


def main() -> int:
    raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
    if len(raw) > MAX_INPUT_BYTES:
        print(json.dumps({
            "ok": False,
            "errors": [{"field": [], "code": "payload_too_large"}],
        }))
        return 2

    try:
        record = import_one(raw)
    except ValidationError as exc:
        errors = [
            {"field": list(error["loc"]), "code": error["type"]}
            for error in exc.errors()
        ]
        print(json.dumps({"ok": False, "errors": errors}, ensure_ascii=False))
        return 2

    print(json.dumps({"ok": True, "product": record}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Đưa bản ghi hợp lệ vào CLI:

```bash
python import_product.py <<'JSON'
{"sku":" book-01 ","name":" Sổ ghi chép ","unit_price":"49000.00","stock":12,"tags":["stationery"]}
JSON
```

Kết quả đầu ra, với mã thoát `0`:

```json
{"ok": true, "product": {"sku": "BOOK-01", "name": "Sổ ghi chép", "unit_price": "49000.00", "stock": 12, "tags": ["stationery"]}}
```

### Phân tích thiết kế và nhánh ngoại lệ

1. **Xác thực tại cửa vào:** `model_validate_json` xử lý cả cú pháp JSON và hợp đồng bản ghi. `StrictInt` cố ý từ chối tồn kho dạng chuỗi hoặc boolean, còn giá dạng chuỗi được chuyển thành `Decimal`; đây là hai chính sách khác nhau, không phải lỗi thiếu nhất quán.
2. **Giữ chính xác và giới hạn quyền sửa:** `CatalogItem` dùng `Decimal` và tuple nhãn; không có phép chuyển qua `float`, không giữ lại danh sách mutable của mô hình đầu vào. Dataclass này chỉ được dựng sau xác thực trong luồng mẫu; tự khởi tạo trực tiếp vẫn không có bảo đảm kiểu lúc chạy.
3. **Hợp đồng xuất có chủ đích:** `CatalogRecord` liệt kê từng trường công khai. Giá trở lại chuỗi trước khi gọi `json.dumps`, nên không gặp lỗi mã hóa `Decimal` và không tự lộ trường khi lớp nội bộ mở rộng.
4. **Lỗi có cấu trúc và giới hạn đầu vào:** CLI giới hạn byte trước khi phân tích, chỉ công khai `field` và `code`. Lỗi lập trình không bị bắt chung thành lỗi dữ liệu; lỗi quyền và lỗi lưu trữ phải được bổ sung ở tầng ứng dụng khi tích hợp thật.

Nhánh ngoại lệ cụ thể: thay `"stock":12` bằng `"stock":true` trong đầu vào trên thì không có `product`, mã thoát là `2` và đầu ra là:

```json
{"ok": false, "errors": [{"field": ["stock"], "code": "int_type"}]}
```

JSON sai cú pháp cũng đi vào nhánh `ValidationError`. Nhãn `['stationery', ' stationery ']` bị từ chối sau khi bỏ khoảng trắng vì hai giá trị đã trùng nhau; tên chỉ chứa khoảng trắng bị từ chối vì rỗng sau chuẩn hóa. Đầu vào vượt `16_384` byte bị chặn trước khi tạo mô hình. Nếu mở rộng để lưu mặt hàng, phải kiểm tra quyền và xử lý ràng buộc SKU duy nhất trong giao dịch, không thêm tác dụng phụ vào validator.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Gán dữ liệu từ `json.loads` vào biến có kiểu `ProductRecord` rồi coi là hợp lệ | Annotation và `cast` không kiểm tra lúc chạy; `stock="nhiều"` vẫn lọt vào xử lý | Sai: chỉ chú thích kiểu cho dữ liệu ngoài. Đúng: `ProductCreate.model_validate(data)` rồi ánh xạ kết quả đã kiểm tra sang bản ghi. |
| Dùng `isinstance(record, ProductRecord)` để kiểm tra dictionary | `TypedDict` mô tả hợp đồng tĩnh, không hỗ trợ phép kiểm tra instance này và có thể gây `TypeError` | Dùng công cụ kiểm tra kiểu cho mã đã biết; dùng mô hình xác thực để kiểm tra đầu vào động. |
| Khai báo `errors: list[str] = []` hoặc tin rằng `frozen=True` chặn `items.append` | Dataclass từ chối mặc định mutable phổ biến; frozen chỉ chặn gán thuộc tính, không đóng băng danh sách con | Dùng `field(default_factory=list)` khi cần danh sách riêng; dùng tuple nếu đối tượng nội bộ cần tránh thay đổi tại chỗ. |
| Dùng `isinstance(stock, int)` để loại mọi giá trị không phải số lượng | `bool` là lớp con của `int`, nên `True` qua được kiểm tra và có thể bị hiểu là tồn kho một đơn vị | Ở mô hình biên dùng `StrictInt` với `ge=0`; ở kiểm tra thủ công dùng `type(stock) is int` cùng giới hạn giá trị. |
| Đổi giá qua `float`, hoặc gọi thẳng `json.dumps(asdict(product))` | Float có thể mất độ chính xác thập phân; `asdict` vẫn giữ `Decimal` mà JSON mặc định không mã hóa được | Nhận giá thành `Decimal` từ chuỗi; xuất bằng ánh xạ `str(price)` hoặc `model_dump(mode="json")` theo hợp đồng đã công bố. |
| Cho rằng `note: str \| None` có thể vắng mặt, hoặc luôn dùng `exclude_none=True` cho patch | Trong Pydantic 2, nullable chưa có mặc định vẫn bắt buộc; bỏ mọi `None` làm mất yêu cầu xóa dữ liệu | Khai báo mặc định khi thực sự cho phép vắng; dùng `exclude_unset=True` để phân biệt không gửi và gửi null, rồi kiểm tra quyền xóa từng trường. |
| Dùng `model_copy(update=payload)` để cập nhật dữ liệu từ người gọi | Giá trị cập nhật không được xác thực, nên đối tượng có thể mang tồn kho âm hoặc sai kiểu | Gộp dữ liệu theo chính sách patch, sau đó đưa dictionary kết quả qua `model_validate`; không coi copy là bước xác thực. |
| Trả nguyên `exc.errors()` hoặc ghi toàn bộ payload vào log | Lỗi có thể chứa đầu vào nhạy cảm; log và phản hồi vô tình tiết lộ dữ liệu | Chọn `loc` và `type` như ví dụ; dùng mã tương quan thay vì payload, và có chính sách che dữ liệu trước khi ghi log. |

## Bài thực hành

### Bài 1. Giá trị mặc định và cập nhật đối tượng nội bộ

Dùng `ImportReport` ở phần 2.2, tạo hai báo cáo có `source` lần lượt là `a.csv` và `b.csv`; chỉ thêm lỗi `"Dòng 2 thiếu SKU"` vào báo cáo thứ nhất. Với `Product` ở phần 2.1, tạo mặt hàng `BOOK-01`, tên `Sổ ghi chép`, giá `Decimal("49000.00")`, tồn kho `12`, nhãn tuple `("stationery",)`; tạo bản mới có tồn kho `20` mà không sửa bản cũ. Đầu ra cần là hai danh sách lỗi và hai giá trị tồn kho, kèm các assertion chứng minh không có trạng thái dùng chung ngoài ý muốn.

### Bài 2. Diễn giải cập nhật dictionary

Dùng `ProductPatch` ở phần 3.2 và ba đầu vào `{}`, `{"description": None}`, `{"description": "Bản bìa cứng"}`. Viết `describe_patch(patch: ProductPatch) -> str`, trả lần lượt `"giữ nguyên"`, `"xóa mô tả"`, `"đặt mô tả: Bản bìa cứng"`. Phải kiểm tra sự hiện diện của khóa trước khi đọc giá trị; giải thích vì sao chỉ dùng `patch.get("description")` không phân biệt được hai đầu vào đầu tiên. Giả định dictionary đã được xác thực ở ranh giới trước khi gọi hàm này.

### Bài 3. Từ chối dữ liệu sai và kiểm tra biên

Dùng `ProductCreate` trong bài. Bản chuẩn là `{"sku":"BOOK-01","name":"Sổ ghi chép","unit_price":"49000.00","stock":12,"tags":["stationery"]}`. Tạo **sáu bản sao độc lập**, mỗi bản chỉ áp dụng một thay đổi dưới đây:

1. Đổi `stock` thành `"12"`.
2. Đổi `stock` thành `True`.
3. Đổi `unit_price` thành `"0.00"`.
4. Đổi `tags` thành `["stationery", " stationery "]`.
5. Thêm trường `internal_note="riêng tư"`.
6. Đổi `stock` thành `0` và giữ các trường còn lại của bản chuẩn.

Xác thực từng bản, lập bảng nhận/từ chối và vị trí trường lỗi cho bản bị từ chối. Với bản được nhận, xuất giá qua `model_dump(mode="json")` và nêu kiểu giá trị `unit_price`. Không đưa nội dung `internal_note` vào kết quả lỗi công khai.

### Bài 4. Tổng hợp luồng nhập mặt hàng

Thiết kế luồng nhập mặt hàng từ một bản ghi có các trường `sku`, `name`, `unit_price`, `stock` và `tags` theo hợp đồng trong bài.

Đầu vào tốt cụ thể là `{"sku":" book-01 ","name":" Sổ ghi chép ","unit_price":"49000.00","stock":12,"tags":["stationery"]}`. Đầu ra tốt phải có SKU `BOOK-01`, tên đã bỏ khoảng trắng, giá chuỗi `"49000.00"`, tồn kho `12` và danh sách nhãn không đổi.

1. Viết mô hình xác thực đầu vào. Chấp nhận giá dạng chuỗi thập phân nhưng từ chối tồn kho dạng chuỗi.
2. Chuyển kết quả sang `Product` bằng ánh xạ tường minh. Không chuyển giá qua `float`.
3. Viết hàm trả `ProductRecord` để đưa vào thông điệp nền, giữ giá thành chuỗi.
4. Viết kiểm thử cho thiếu SKU, tồn kho âm, tồn kho là `True`, nhãn trùng và trường lạ. Mỗi ca bắt đầu từ một bản sao mới của đầu vào tốt; đầu ra lỗi chỉ chứa vị trí trường và mã lỗi.
5. Giải thích tại sao SKU duy nhất và quyền tạo mặt hàng không thể được bảo đảm chỉ bằng mô hình xác thực.

Đầu ra nộp gồm hàm nhập bản ghi, kiểm thử cho bản hợp lệ và năm ca sai, cùng mô tả ranh giới giữa xác thực và lưu trữ. Có thể dùng lại các lớp đã khai báo nhưng không bỏ qua bước xác thực bằng `cast` hay `model_construct`.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `default_factory` tạo danh sách riêng; `replace` dựng đối tượng mới và chạy lại phần khởi tạo, nên không cần phá tính frozen của đối tượng cũ.

```python
from dataclasses import replace
from decimal import Decimal

first = ImportReport(source="a.csv")
second = ImportReport(source="b.csv")
first.errors.append("Dòng 2 thiếu SKU")
original = Product(
    sku="BOOK-01",
    name="Sổ ghi chép",
    unit_price=Decimal("49000.00"),
    stock=12,
    tags=("stationery",),
)
updated = replace(original, stock=20)
assert first.errors == ["Dòng 2 thiếu SKU"]
assert second.errors == []
assert first.errors is not second.errors
assert (original.stock, updated.stock) == (12, 20)
```

Hai danh sách đầu ra là `["Dòng 2 thiếu SKU"]` và `[]`; hai tồn kho là `12` và `20`. Các assertion kiểm tra cả giá trị và việc không chia sẻ danh sách.

**Bài 2.** Kiểm tra khóa bằng `in` giữ được ý định cập nhật; `get` không có giá trị mặc định riêng sẽ trả `None` cho cả khóa vắng và khóa hiện diện với null.

```python
def describe_patch(patch: ProductPatch) -> str:
    if "description" not in patch:
        return "giữ nguyên"
    description = patch["description"]
    if description is None:
        return "xóa mô tả"
    return f"đặt mô tả: {description}"


assert describe_patch({}) == "giữ nguyên"
assert describe_patch({"description": None}) == "xóa mô tả"
assert describe_patch({"description": "Bản bìa cứng"}) == "đặt mô tả: Bản bìa cứng"
```

**Bài 3.** Không tái sử dụng một payload đã bị sửa giữa các ca: nếu dồn thay đổi, lỗi quan sát được không còn chứng minh đúng điều kiện đang thử.

| Ca | Kết quả | Vị trí lỗi và giải thích |
|---|---|---|
| 1 | Từ chối | `["stock"]`: `StrictInt` không chuyển chuỗi thành số nguyên. |
| 2 | Từ chối | `["stock"]`: boolean không được coi là số lượng hợp lệ. |
| 3 | Từ chối | `["unit_price"]`: ràng buộc `gt=0` không nhận giá bằng không. |
| 4 | Từ chối | `["tags"]`: validator danh sách phát hiện trùng sau khi chuỗi được bỏ khoảng trắng. |
| 5 | Từ chối | `["internal_note"]`: `extra="forbid"` từ chối trường ngoài hợp đồng. |
| 6 | Nhận | Không có lỗi: tồn kho bằng không thỏa `ge=0`; giá trong `model_dump(mode="json")` là chuỗi `"49000.00"`. |

Với lỗi, chỉ lấy `{"field": list(error["loc"]), "code": error["type"]}` từ từng phần tử của `exc.errors()`. Cách này vẫn chỉ ra trường hỏng mà không in lại giá trị riêng tư.

**Bài 4.** Dùng `ProductCreate`, `Product`, `ProductRecord`, `to_product` và `product_to_record` ở các phần trước. Hàm lõi ngắn vì các trách nhiệm đã được đặt đúng chỗ:

```python
def import_record(payload: object) -> ProductRecord:
    command = ProductCreate.model_validate(payload)
    return product_to_record(to_product(command))
```

Ví dụ kiểm thử, với các lớp và hàm trên được import từ mã ứng dụng:

```python
import pytest
from pydantic import ValidationError


def base_payload() -> dict[str, object]:
    return {
        "sku": " book-01 ",
        "name": " Sổ ghi chép ",
        "unit_price": "49000.00",
        "stock": 12,
        "tags": ["stationery"],
    }


def test_import_record() -> None:
    assert import_record(base_payload()) == {
        "sku": "BOOK-01",
        "name": "Sổ ghi chép",
        "unit_price": "49000.00",
        "stock": 12,
        "tags": ["stationery"],
    }


@pytest.mark.parametrize("case, expected_field", [
    ("missing_sku", "sku"),
    ("negative_stock", "stock"),
    ("boolean_stock", "stock"),
    ("duplicate_tags", "tags"),
    ("extra_field", "internal_note"),
])
def test_rejects_bad_record(case: str, expected_field: str) -> None:
    data = base_payload()
    if case == "missing_sku":
        del data["sku"]
    elif case == "negative_stock":
        data["stock"] = -1
    elif case == "boolean_stock":
        data["stock"] = True
    elif case == "duplicate_tags":
        data["tags"] = ["stationery", " stationery "]
    else:
        data["internal_note"] = "riêng tư"

    with pytest.raises(ValidationError) as caught:
        import_record(data)

    public_errors = [
        {"field": list(error["loc"]), "code": error["type"]}
        for error in caught.value.errors()
    ]
    assert any(error["field"] == [expected_field] for error in public_errors)
    assert all(set(error) == {"field", "code"} for error in public_errors)
```

SKU duy nhất phụ thuộc các bản ghi đã tồn tại và có thể bị tranh chấp giữa hai request, nên phải có ràng buộc duy nhất ở cơ sở dữ liệu. Quyền tạo mặt hàng phụ thuộc danh tính người gọi; mô hình có đúng các trường không chứng minh được người gọi có quyền. Khi bắt `ValidationError` ở bộ xử lý CLI/API/worker, áp dụng ánh xạ lỗi công khai như trên, rồi để lỗi quyền và lỗi lưu trữ đi qua đường xử lý riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `typing.cast(ProductRecord, data)` không làm dữ liệu từ mạng trở nên hợp lệ?
2. `frozen=True` có bảo đảm một trường kiểu `list[str]` không bị thêm phần tử không? Tại sao?
3. Phân biệt `NotRequired[str | None]` trong TypedDict với `note: str | None` không có mặc định trong Pydantic 2.
4. Vì sao hợp đồng có thể chấp nhận giá `"49000.00"` nhưng từ chối tồn kho `"12"` và `True`?
5. Điều gì xảy ra nếu đưa kết quả `model_dump_json()` qua `json.dumps` lần nữa khi bên nhận mong một object JSON?
6. Tại sao kiểm tra SKU chưa tồn tại trong validator không đủ ngăn hai request tạo trùng SKU?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `cast` chỉ cung cấp thông tin cho công cụ kiểm tra kiểu; nó trả lại đối tượng mà không kiểm tra khóa, kiểu hay giới hạn giá trị. Phải dùng bước xác thực lúc chạy cho dữ liệu bên ngoài.
2. Không. Frozen chặn gán lại thuộc tính bằng thao tác thông thường, nhưng `list.append` sửa đối tượng con tại chỗ; dùng tuple hoặc kiểm soát đường cập nhật nếu cần tránh thay đổi đó.
3. `NotRequired[str | None]` cho phép khóa vắng mặt hoặc hiện diện với chuỗi/null. Trong Pydantic 2, `note: str | None` không có mặc định vẫn bắt buộc xuất hiện, chỉ cho phép giá trị null; thêm mặc định mới làm trường có thể vắng.
4. Đây là chính sách theo ý nghĩa từng trường: giá chuỗi giữ biểu diễn thập phân và được phân tích thành `Decimal`, còn tồn kho cần số nguyên thật. `StrictInt` tránh chuyển đổi không mong muốn và loại cả boolean dù `bool` là lớp con của `int` trong Python.
5. JSON bị mã hóa hai lần: bên nhận nhận một chuỗi chứa văn bản JSON thay vì một object. Dùng trực tiếp chuỗi từ `model_dump_json`, hoặc đưa dictionary từ `model_dump(mode="json")` cho bộ mã hóa JSON đúng một lần.
6. Hai request có thể cùng thấy SKU chưa tồn tại trước khi một request ghi dữ liệu. Kiểm tra trước chỉ giúp phản hồi sớm; ràng buộc duy nhất của cơ sở dữ liệu và xử lý lỗi giao dịch mới bảo vệ được cuộc đua này.

</details>

## Checklist trước khi xuất bản

- [ ] Chạy ví dụ với Python 3.11+ và Pydantic 2; không trộn phương thức của Pydantic 1 vào mã.
- [ ] Kiểm tra mỗi đường nhập từ JSON, CLI và worker đều đi qua xác thực, không chỉ qua annotation hoặc `cast`.
- [ ] Xác nhận tồn kho `0` được nhận, còn giá trị âm, chuỗi, số thực và boolean bị từ chối theo hợp đồng.
- [ ] Kiểm tra giá bằng không, không hữu hạn và vượt độ chính xác bị từ chối; giá hợp lệ không đi qua `float`.
- [ ] Thử SKU có khoảng trắng, ký tự cấm và thiếu trường; thử tên rỗng sau chuẩn hóa.
- [ ] Thử nhãn rỗng, trùng sau chuẩn hóa và quá mười nhãn; kiểm tra đúng vị trí lỗi.
- [ ] Xác nhận mặc định mutable được tạo riêng và trường frozen không bị hiểu nhầm là bất biến sâu.
- [ ] Kiểm tra riêng ba trường hợp cập nhật: vắng khóa, null và giá trị mới, không làm mất ý định xóa.
- [ ] Đối chiếu JSON đầu ra với hợp đồng công khai: giá dạng chuỗi, đúng các trường cho phép và không mã hóa hai lần.
- [ ] Kiểm tra phản hồi lỗi và log không chứa payload, token hoặc trường nội bộ; xác nhận giới hạn byte được áp dụng trước khi phân tích.
- [ ] Khi bổ sung lưu trữ, đặt kiểm tra quyền ngoài validator và thử xung đột SKU dưới ràng buộc duy nhất của cơ sở dữ liệu.

## Tổng kết

Một lời giải đúng không chỉ khai báo kiểu cho dictionary. Nó phải có một bước kiểm tra thực sự ở thời điểm nhận bản ghi, tạo lỗi có vị trí trường, và giữ nguyên giá trị thập phân qua quá trình chuyển đổi. `TypedDict` mô tả bản ghi xuất ra; dataclass tổ chức dữ liệu nội bộ; mô hình xác thực bảo vệ ranh giới. Quyền truy cập và ràng buộc lưu trữ được xử lý ở tầng ứng dụng và cơ sở dữ liệu, không bị nhét vào annotation.

Điểm cốt lõi là xác định **mỗi dạng dữ liệu bảo đảm điều gì, ở thời điểm nào và bằng cơ chế nào**. Một annotation không thay cho xác thực, một lần xác thực không thay cho bất biến lâu dài, và một đối tượng hợp lệ không thay cho một thao tác nghiệp vụ được phép.

## Tài liệu tham khảo

- [Python: dataclasses](https://docs.python.org/3/library/dataclasses.html) — Tra cứu `field`, `default_factory`, `frozen`, `slots`, `replace` và hành vi của `asdict`.
- [Python: typing.TypedDict](https://docs.python.org/3/library/typing.html#typing.TypedDict) — Tra cứu hợp đồng dictionary, khóa bắt buộc/tùy chọn và giới hạn kiểm tra lúc chạy.
- [Pydantic: Models](https://docs.pydantic.dev/latest/concepts/models/) — Tra cứu tạo mô hình, `model_validate`, xử lý dữ liệu thừa và các đường tạo/copy bỏ qua xác thực.
- [Pydantic: Validators](https://docs.pydantic.dev/latest/concepts/validators/) — Tra cứu thứ tự và trách nhiệm của field validator, model validator trong Pydantic 2.
- [Pydantic: Serialization](https://docs.pydantic.dev/latest/concepts/serialization/) — Tra cứu chế độ Python/JSON, `model_dump`, `model_dump_json` và các tùy chọn xuất trường.
