# Kiểm tra đầu vào bằng Pydantic hoặc thư viện phù hợp với framework

> **Trọng tâm bài học:** Thiết kế hợp đồng đầu vào có thể kiểm chứng và áp dụng cùng hợp đồng đó tại ranh giới API, CLI hoặc worker. **Nguyên tắc cốt lõi:** Chỉ đưa dữ liệu đã xác thực vào xử lý tiếp, nhưng không nhầm xác thực cấu trúc với kiểm tra quyền, nghiệp vụ hay tính toàn vẹn khi ghi dữ liệu.

## Mục tiêu học tập

- Phân biệt kiểm tra giao thức, cấu trúc, quan hệ liên trường, quyền và trạng thái nghiệp vụ.
- Thiết kế mô hình Pydantic 2.x có trường bắt buộc, trường nhận `null`, giới hạn giá trị và chính sách trường thừa rõ ràng.
- Áp dụng validator theo trường, validator toàn mô hình và union có discriminator cho đầu vào lồng nhau.
- Tích hợp cùng mô hình vào CLI và FastAPI, đồng thời trả lỗi không phản chiếu dữ liệu nhạy cảm.
- Kiểm chứng hợp đồng bằng các ca hợp lệ, sát biên, sai kiểu và cập nhật từng phần.

Một ứng dụng Python không chỉ nhận dữ liệu từ người dùng web. Đầu vào còn đến từ lệnh CLI, biến môi trường, tệp cấu hình, thông điệp trong hàng đợi hoặc phản hồi của một API khác. Dữ liệu có thể đúng JSON nhưng vẫn sai kiểu, thiếu trường, chứa giá trị ngoài giới hạn hoặc vi phạm quan hệ giữa các trường.

Kiểm tra đầu vào giúp biến dữ liệu chưa đáng tin cậy thành một đối tượng có hợp đồng rõ ràng trước khi xử lý nghiệp vụ. Bài này dùng Pydantic 2.x với cú pháp Python 3.11 trở lên làm ví dụ chính, sau đó chỉ ra khi nào nên dùng cơ chế có sẵn của framework. Các giới hạn trong ví dụ là quy ước của ứng dụng minh họa, không phải quy tắc chung cho mọi hệ thống đặt hàng.

## 1. Xác định ranh giới cần kiểm tra

Một luồng xử lý nên phân biệt các lớp sau:

```mermaid
flowchart TD
    A["Dữ liệu bên ngoài"] --> B["Giới hạn kích thước và giải mã giao thức"]
    B --> C["JSON, form hoặc tham số CLI đã đọc"]
    C --> D["Kiểm tra cấu trúc, kiểu và ràng buộc liên trường"]
    D -->|"Hợp lệ"| E["Đối tượng đầu vào đã xác thực"]
    D -->|"Không hợp lệ"| X["Trả mã lỗi và vị trí, không phản chiếu đầu vào"]
    E --> F["Kiểm tra quyền, tra cứu và nghiệp vụ"]
    F -->|"Được phép và đủ điều kiện"| G["Thao tác trong giao dịch"]
    F -->|"Bị từ chối"| Y["Lỗi quyền hoặc lỗi nghiệp vụ"]
    G --> H["Áp dụng ràng buộc cơ sở dữ liệu"]
    H --> I["Lọc kết quả theo hợp đồng đầu ra"]
```

Mỗi lớp trả lời một câu hỏi khác nhau:

| Lớp | Ví dụ cần kiểm tra | Nơi thực hiện thường gặp |
| --- | --- | --- |
| Giao thức và tài nguyên | Nội dung có quá lớn không? JSON có giải mã được không? | Reverse proxy, middleware, bộ đọc tệp hoặc CLI |
| Cấu trúc và giá trị | Có `items` không? `quantity` có phải số nguyên từ 1 đến 1.000 không? | Pydantic, serializer, form schema |
| Quan hệ giữa các trường | Một sản phẩm có bị lặp trong cùng đơn không? | Validator của mô hình đầu vào |
| Trạng thái nghiệp vụ | Sản phẩm có tồn tại, còn bán và còn tồn kho không? | Tầng dịch vụ, kho dữ liệu |
| Quyền truy cập | Người gọi có được đặt hàng cho khách hàng này không? | Cơ chế xác thực và phân quyền |
| Tính toàn vẹn khi ghi | Hai yêu cầu đồng thời có cùng sử dụng một mã duy nhất không? | Transaction, unique constraint, khóa hoặc cơ chế đồng thời phù hợp |

Không nên coi “đã qua Pydantic” là “an toàn để ghi vào cơ sở dữ liệu”. Một UUID hợp lệ chưa chứng minh sản phẩm tồn tại. Một `customer_code` đúng định dạng chưa chứng minh người gọi có quyền dùng mã đó.

## 2. Chọn công cụ theo nơi ứng dụng đang chạy

| Bối cảnh | Lựa chọn hợp lý | Điểm cần lưu ý |
| --- | --- | --- |
| FastAPI | Mô hình Pydantic cho request và response | Framework tự tích hợp mô hình, lỗi request và OpenAPI; vẫn phải bổ sung nghiệp vụ và quyền |
| Django phục vụ HTML form | Django Forms hoặc ModelForm | Dùng `is_valid()`, `cleaned_data`, `clean_<field>()` và `clean()` theo vòng đời của Django |
| Django REST Framework | Serializer hoặc ModelSerializer | Có `validated_data`, lỗi theo trường và luồng tạo/cập nhật; kiểm tra cả quy tắc `partial=True` |
| Flask hoặc framework không áp đặt schema | Pydantic, Marshmallow hoặc công cụ đã được dự án thống nhất | Tự nối bước đọc request, kiểm tra lỗi và trả response |
| CLI, worker hàng đợi, cấu hình | Pydantic hoặc thư viện xác thực độc lập | Tái sử dụng được hợp đồng mà không phụ thuộc HTTP |

Không cần đưa thêm Pydantic vào một ứng dụng Django chỉ để lặp lại toàn bộ serializer đang có. Khi hai lớp cùng kiểm tra một quy tắc nhưng chuyển kiểu khác nhau, người dùng có thể nhận kết quả không nhất quán.

`dataclass` và type hint thuần Python chủ yếu mô tả kiểu và hỗ trợ công cụ phát triển. Chúng không tự bảo đảm dữ liệu bên ngoài tuân thủ annotation tại thời điểm chạy. Chẳng hạn, một `dataclass` có trường `quantity: int` vẫn cần cơ chế kiểm tra nếu giá trị đến từ JSON.

Nếu chọn Pydantic, quản lý phiên bản trong tệp phụ thuộc hoặc lockfile của dự án. Ví dụ dưới đây dùng API của dòng 2.x như `model_validate()`, `field_validator()` và `model_validator()`, không trộn với cách viết validator của dòng 1.x.

```bash
python -m pip install 'pydantic>=2,<3'
```

Lệnh này chỉ nêu khoảng tương thích cho bài học. Bản phát hành ứng dụng nên chốt các phiên bản đã được kiểm thử thay vì để môi trường triển khai tự chọn mỗi lần.

## 3. Những quyết định phải có trong hợp đồng đầu vào

### Bắt buộc, có thể bỏ qua và nhận `null` là ba ý khác nhau

Trong Pydantic 2.x:

```python
from pydantic import BaseModel


class ExampleInput(BaseModel):
    title: str                    # Bắt buộc, không nhận None.
    comment: str | None           # Bắt buộc có khóa, nhưng nhận None.
    note: str | None = None       # Có thể bỏ khóa, mặc định là None.
    retries: int = 3              # Có thể bỏ khóa, dùng mặc định 3.
```

Annotation `str | None` không tự làm trường trở thành có thể bỏ qua. Đối với bản cập nhật từng phần, cần phân biệt “không gửi trường” với “gửi trường có giá trị `null`”. Có thể dùng `model_fields_set` hoặc `model_dump(exclude_unset=True)` để giữ khác biệt đó. Sau đó vẫn phải quyết định `null` có được phép xóa giá trị hiện tại hay không.

### Chuyển kiểu thuận tiện hay kiểm tra nghiêm ngặt?

Theo chế độ chuyển đổi thông thường, Pydantic có thể chuyển một số biểu diễn tương thích, chẳng hạn chuỗi `"2"` thành số nguyên. Điều này hữu ích với query string hoặc biến môi trường vì chúng vốn thường là chuỗi. Với JSON body, một hệ thống có thể muốn từ chối `"2"` và chỉ nhận số `2`.

```python
from typing import Annotated

from pydantic import BaseModel, Field


class QuantityInput(BaseModel):
    quantity: Annotated[int, Field(strict=True, ge=1, le=1000)]
```

Với trường trên, `2` hợp lệ, còn `"2"`, `2.0` và `True` không hợp lệ. Điều này cũng tránh nhầm lẫn do `bool` là một lớp con của `int` trong Python.

Có thể đặt chế độ strict ở cấp trường, cấp mô hình hoặc một lần gọi xác thực. Không nên bật strict toàn cục rồi giả định mọi loại đầu vào có cùng biểu diễn. Ví dụ, JSON không có kiểu UUID riêng nên UUID thường đi qua dây dưới dạng chuỗi. Quy tắc strict đối với dữ liệu Python và dữ liệu JSON cũng có thể khác nhau theo kiểu. Hãy kiểm thử đúng đường vào sẽ dùng, không suy từ kết quả của một đường khác.

### Trường không biết: bỏ qua hay báo lỗi?

Mặc định, Pydantic bỏ qua trường thừa. Đối với lệnh tạo đơn hàng, thường nên dùng `extra="forbid"` để phát hiện lỗi gõ tên trường và ngăn khách gửi những thuộc tính không thuộc hợp đồng, như `is_admin` hoặc `approved_by`.

Việc từ chối trường thừa cũng có đánh đổi tương thích: khách hàng mới gửi thêm trường có thể không hoạt động với máy chủ cũ. Với sự kiện hoặc API cần tương thích tiến, có thể có lý do để bỏ qua trường chưa biết. Phải chọn có chủ ý, không để mặc định quyết định thay thiết kế.

### Chuẩn hóa có làm đổi nghĩa dữ liệu không?

Cắt khoảng trắng ở hai đầu mã khách hàng có thể hợp lý. Tự cắt khoảng trắng mật khẩu, thay chữ hoa/thường của một mã phân biệt kiểu chữ hoặc chuyển chuỗi rỗng thành `None` lại có thể thay đổi nghĩa. Mỗi phép chuẩn hóa phải được hợp đồng chấp nhận và chạy trước những kiểm tra dựa trên giá trị đã chuẩn hóa.

Giới hạn độ dài theo ký tự không thay thế giới hạn kích thước byte của request. Hai giới hạn này giải quyết những vấn đề khác nhau.

## 4. Xây dựng mô hình Pydantic cho lệnh tạo đơn hàng

Giả sử ứng dụng nhận:

- Mã khách hàng từ 3 đến 20 ký tự, chỉ gồm chữ hoa ASCII, chữ số, `_` và `-`.
- Từ 1 đến 50 dòng hàng; mỗi dòng có UUID sản phẩm và số lượng nguyên từ 1 đến 1.000.
- Một trong hai cách nhận hàng: giao đến địa chỉ hoặc lấy tại cửa hàng.
- Ghi chú có thể vắng mặt hoặc là `null`, tối đa 500 ký tự nếu có.
- Một sản phẩm không được lặp ở hai dòng của cùng yêu cầu.

Giá bán, chủ sở hữu đơn và trạng thái thanh toán không nằm trong hợp đồng này. Máy chủ phải lấy giá từ nguồn tin cậy và xác định người thực hiện từ ngữ cảnh xác thực, không nhận những giá trị đó chỉ vì khách hàng gửi lên.

Đặt ví dụ sau trong `models.py` của một dự án thực hành:

```python
from typing import Annotated, Any, Literal, Self
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OrderLine(InputModel):
    product_id: UUID
    quantity: Annotated[int, Field(strict=True, ge=1, le=1000)]


class ShipDelivery(InputModel):
    method: Literal["ship"]
    address: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=5,
            max_length=300,
        ),
    ]
    # Mã bưu chính giả định của hệ thống minh họa: đúng 5 chữ số.
    postal_code: Annotated[str, Field(pattern=r"^[0-9]{5}$")]


class PickupDelivery(InputModel):
    method: Literal["pickup"]
    store_code: Annotated[
        str,
        Field(min_length=2, max_length=20, pattern=r"^[A-Z0-9_-]+$"),
    ]


Delivery = Annotated[
    ShipDelivery | PickupDelivery,
    Field(discriminator="method"),
]


class OrderInput(InputModel):
    customer_code: Annotated[
        str,
        Field(min_length=3, max_length=20, pattern=r"^[A-Z0-9_-]+$"),
    ]
    items: Annotated[list[OrderLine], Field(min_length=1, max_length=50)]
    delivery: Delivery
    note: Annotated[str, Field(max_length=500)] | None = None

    @field_validator("customer_code", mode="before")
    @classmethod
    def trim_customer_code(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def reject_duplicate_products(self) -> Self:
        product_ids = [item.product_id for item in self.items]
        if len(product_ids) != len(set(product_ids)):
            raise ValueError("Mỗi sản phẩm chỉ được xuất hiện ở một dòng.")
        return self
```

Một vài lựa chọn trong mô hình này đáng chú ý:

- `InputModel` áp dụng chính sách trường thừa cho từng mô hình con kế thừa nó. Chỉ đặt cấu hình ở mô hình ngoài cùng không làm mọi `BaseModel` độc lập bên trong tự có cùng cấu hình.
- `UUID` chuyển chuỗi UUID hợp lệ thành đối tượng `UUID`. Đây là chuyển đổi chủ ý để tầng nghiệp vụ không phải tự phân tích lại.
- `quantity` dùng strict riêng vì JSON của hợp đồng yêu cầu số nguyên thực sự.
- `postal_code` là chuỗi để giữ số `0` ở đầu. Không dùng số nguyên chỉ vì dữ liệu gồm toàn chữ số.
- `Literal` kết hợp discriminator giúp chọn đúng nhánh `delivery`. Khi `method="pickup"`, địa chỉ giao hàng không trở thành một nhóm trường tùy chọn lẫn lộn trong cùng đối tượng.
- Validator `before` nhận dữ liệu thô. Nó chỉ cắt khoảng trắng nếu giá trị là chuỗi, không ép mọi đối tượng thành chuỗi để vô tình che lỗi kiểu.
- Validator `after` của toàn mô hình kiểm tra quan hệ giữa các dòng khi các trường đã hợp lệ. Nó phải trả về `self`.
- Nên phát sinh `ValueError` với thông điệp do ứng dụng kiểm soát cho lỗi đầu vào tùy chỉnh. Không dùng `assert` để thực thi hợp đồng, vì Python có thể tắt assertion khi chạy tối ưu hóa. Không coi `TypeError` do lỗi lập trình trong validator là lỗi người dùng.

Một JSON hợp lệ:

```json
{
  "customer_code": " KH_001 ",
  "items": [
    {
      "product_id": "11111111-1111-4111-8111-111111111111",
      "quantity": 2
    }
  ],
  "delivery": {
    "method": "ship",
    "address": "12 Đường Mẫu, phường A",
    "postal_code": "01234"
  },
  "note": null
}
```

Sau xác thực, `customer_code` là `"KH_001"`, `product_id` là đối tượng `UUID`, và `delivery` là một `ShipDelivery`. Mô hình chưa kiểm tra khách hàng, sản phẩm hoặc địa chỉ có thật hay không.

## 5. Gọi xác thực và xử lý kết quả

### Dữ liệu đã giải mã và dữ liệu JSON thô

```python
from pydantic import ValidationError

from models import OrderInput


def parse_order(payload: dict) -> OrderInput:
    return OrderInput.model_validate(payload)


raw_json = b'''{
  "customer_code": "KH_001",
  "items": [{
    "product_id": "11111111-1111-4111-8111-111111111111",
    "quantity": 2
  }],
  "delivery": {"method": "pickup", "store_code": "HN_01"}
}'''

try:
    order = OrderInput.model_validate_json(raw_json)
except ValidationError as exc:
    # Minh họa vị trí và loại lỗi, không in toàn bộ dữ liệu đã gửi.
    for error in exc.errors(include_input=False, include_context=False):
        print(error["loc"], error["type"])
else:
    print(order.customer_code)
    print(order.model_dump(mode="json"))
```

Dùng `model_validate()` khi đã có đối tượng Python. Dùng `model_validate_json()` khi nhận chuỗi hoặc byte JSON; lỗi JSON không hợp lệ cũng được biểu diễn thành `ValidationError` ở đường gọi này. Nếu framework đã giải mã request thì không cần giải mã lại.

`model_dump()` mặc định tạo dữ liệu theo chế độ Python, có thể vẫn chứa UUID hoặc các kiểu chuyên biệt khác. `model_dump(mode="json")` tạo biểu diễn tương thích JSON; `model_dump_json()` trả về chuỗi JSON. Chọn đúng phương thức cho bên nhận thay vì dựa vào `str(model)`.

Không dùng `model_construct()` để nhận dữ liệu bên ngoài: phương thức đó bỏ qua xác thực. Ngoài ra, đối tượng hợp lệ lúc tạo không đồng nghĩa mọi sửa đổi sau đó đều hợp lệ. Nếu mã ứng dụng cho phép gán lại trường, có thể cần `validate_assignment=True`; tuy vậy, sửa trực tiếp nội dung của một list lồng nhau không phải là phép gán lại trường để cơ chế này bắt được. Cách đơn giản là coi DTO đầu vào như ảnh chụp dùng một lần và không sửa nó trong quá trình xử lý.

### Đọc vị trí lỗi

Pydantic có thể trả về nhiều lỗi trong một lần gọi. Một lỗi số lượng ở dòng hàng đầu tiên có vị trí dạng:

```python
("items", 0, "quantity")
```

Chỉ số ở đây bắt đầu từ `0`. Lỗi liên trường phát sinh từ validator toàn mô hình có thể có vị trí rỗng `()`, vì nó không thuộc riêng một trường. Với union có discriminator, vị trí lỗi còn có thể chứa tên nhánh. Giao diện hiển thị lỗi cần xử lý những dạng này thay vì giả định mọi vị trí chỉ là một tên trường.

Không kiểm thử bằng cách so toàn bộ chuỗi `str(exc)`: nó dễ thay đổi và có thể chứa dữ liệu nhạy cảm. Nên kiểm tra mã loại lỗi, vị trí và hành vi. Khi xây hợp đồng lỗi công khai lâu dài, có thể ánh xạ các mã của thư viện sang mã do ứng dụng quản lý để việc nâng phiên bản thư viện không làm đổi API.

## 6. Tích hợp với FastAPI mà không lộ dữ liệu lỗi

Với FastAPI hỗ trợ Pydantic 2.x, khai báo kiểu mô hình ở tham số endpoint là đủ để kích hoạt xác thực request body. Không cần gọi lại `model_validate()` cho chính đối tượng đó.

Ví dụ `api.py` dưới đây chỉ kiểm tra dữ liệu, chưa tạo đơn và chưa kết nối cơ sở dữ liệu:

```python
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from models import OrderInput

app = FastAPI()


@app.exception_handler(RequestValidationError)
async def invalid_request_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    # Chỉ chọn các thuộc tính cần trả. Không phản chiếu input, body hay ctx.
    issues = [
        {
            "path": list(error["loc"]),
            "code": error["type"],
            "message": "Dữ liệu không đáp ứng hợp đồng đầu vào.",
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "invalid_input", "issues": issues}},
    )


@app.post("/orders/validate")
def validate_order(payload: OrderInput) -> dict[str, bool]:
    return {"valid": True}
```

Ví dụ dùng thông điệp công khai tổng quát để không đưa giá trị riêng tư từ validator vào response. Một sản phẩm thật có thể dùng bảng thông điệp đã dịch theo từng mã lỗi, có giới hạn số lỗi và quy tắc hiển thị cụ thể cho từng trường.

Trong lỗi request của FastAPI, vị trí thường được bổ sung nguồn như `"body"`, `"query"` hoặc `"path"`. Ví dụ một trường số lượng sai trong body có đường dẫn `['body', 'items', 0, 'quantity']`.

Các điểm triển khai cần giữ riêng:

- FastAPI thường dùng HTTP 422 cho lỗi xác thực request. Đây là hành vi framework, không phải quy tắc rằng mọi lỗi của mọi hệ thống đều phải trả 422. Lỗi giao thức, sai media type, thiếu quyền hoặc xung đột nghiệp vụ cần được thiết kế theo ngữ nghĩa riêng.
- Handler trên chỉ dành cho `RequestValidationError`. Không bắt mọi `Exception` rồi trả “đầu vào sai”, vì lỗi lập trình hoặc lỗi kiểm tra đầu ra phải được phát hiện và quan sát như lỗi máy chủ.
- Endpoint kiểm tra chỉ trả `valid`, không phản chiếu toàn bộ yêu cầu. Một endpoint tạo đơn thực sự nên trả mô hình đầu ra riêng, chẳng hạn mã đơn và trạng thái được phép xem, thay vì trả DTO đầu vào hoặc đối tượng ORM nguyên vẹn.
- Giới hạn số dòng hàng trong schema không ngăn máy chủ phải đọc một request quá lớn trước khi xác thực. Cần giới hạn body và tài nguyên ở hạ tầng hoặc lớp nhận request thích hợp.
- Không thực hiện truy vấn đồng bộ chậm trong validator rồi đặt mô hình đó vào một endpoint `async`. Tra cứu, giao dịch và mô hình đồng thời phải được thiết kế ở tầng dịch vụ phù hợp.

## 7. Dùng cùng hợp đồng trong CLI hoặc worker

CLI nhận tệp JSON hay dữ liệu từ stdin có thể dùng chính `OrderInput`. Điều này giúp tránh tình trạng CLI chấp nhận đơn mà API từ chối.

Ví dụ `validate_order.py` nhận JSON từ stdin, giới hạn 64 KiB trước khi gọi Pydantic và dùng mã thoát khác nhau cho thành công, lỗi dữ liệu và lỗi đọc:

```python
import json
import sys

from pydantic import ValidationError

from models import OrderInput

MAX_BYTES = 64 * 1024


def main() -> int:
    try:
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    except OSError:
        print("Không đọc được đầu vào.", file=sys.stderr)
        return 1

    if len(raw) > MAX_BYTES:
        print("Đầu vào vượt quá 64 KiB.", file=sys.stderr)
        return 2

    try:
        OrderInput.model_validate_json(raw)
    except ValidationError as exc:
        issues = [
            {"path": list(error["loc"]), "code": error["type"]}
            for error in exc.errors(
                include_input=False,
                include_context=False,
                include_url=False,
            )
        ]
        print(
            json.dumps({"error": "invalid_input", "issues": issues}),
            file=sys.stderr,
        )
        return 2

    print(json.dumps({"valid": True}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Cách dùng từ một shell hỗ trợ chuyển hướng stdin:

```bash
python validate_order.py < order.json
```

Ngưỡng 64 KiB là lựa chọn của ví dụ, không phải ngưỡng mặc định của Pydantic. Với chương trình đọc theo mạng hoặc stream sống lâu, cần thêm timeout và cơ chế kiểm soát tốc độ ở lớp I/O.

Trong worker hàng đợi, giữ riêng lỗi dữ liệu không thể xử lý và lỗi tạm thời. Thông điệp sai schema thường không trở nên đúng sau khi thử lại nhiều lần. Có thể chuyển nó vào vùng cách ly hoặc dead-letter theo chính sách hệ thống; không tự động retry vô hạn. Lỗi kết nối cơ sở dữ liệu lại có thể cần chiến lược retry khác. Khi ghi nhận lỗi, dùng mã thông điệp hoặc mã truy vết thay vì log toàn bộ payload.

## 8. Khi framework đã có cơ chế xác thực riêng

Trong Django REST Framework, một serializer tối giản có thể như sau:

```python
from rest_framework import serializers


class TaskInputSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120, trim_whitespace=True)
    priority = serializers.ChoiceField(choices=["low", "normal", "high"])


def parse_task(data):
    serializer = TaskInputSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data
```

`validated_data` là dữ liệu đi tiếp vào nghiệp vụ. Không lấy lại `data` ban đầu sau khi serializer đã kiểm tra. Phương thức `.save()` còn cần cơ chế `create()` hoặc `update()` phù hợp; một `Serializer` như trên không tự biết cách lưu.

Trong Django Forms, nguyên tắc tương tự là chỉ dùng `cleaned_data` sau khi `is_valid()` thành công. `ModelForm` và `ModelSerializer` tiện khi dữ liệu gần với mô hình lưu trữ, nhưng cần khai báo rõ các trường được phép nhận. Không để thuộc tính nội bộ vô tình trở thành trường khách hàng có thể ghi.

Không giả định các công cụ có cùng chính sách chuyển kiểu, trường lạ, giá trị rỗng hoặc `null`. Nếu chuyển từ Pydantic sang serializer, hãy chuyển cả bộ kiểm thử hợp đồng. Với cập nhật từng phần, cần kiểm tra trạng thái sau khi ghép dữ liệu mới với dữ liệu hiện tại; một validator chỉ nhìn các trường vừa gửi có thể bỏ sót ràng buộc liên trường.

## 9. Tách xác thực cấu trúc khỏi nghiệp vụ và cơ sở dữ liệu

Mô hình đầu vào nên ưu tiên kiểm tra thuần, xác định được từ dữ liệu đã gửi. Điều đó giúp cùng một đầu vào có cùng kết quả, dễ kiểm thử và không phụ thuộc mạng.

Sau khi có `OrderInput`, tầng dịch vụ mới nên:

1. Xác định người gọi và quyền đặt hàng cho mã khách hàng.
2. Tra cứu sản phẩm và cửa hàng bằng một chiến lược truy vấn phù hợp.
3. Kiểm tra sản phẩm còn bán, cách giao nhận được hỗ trợ và số lượng có thể đáp ứng.
4. Tính giá từ dữ liệu phía máy chủ.
5. Ghi đơn trong giao dịch và xử lý xung đột đồng thời.

Một phép kiểm tra “mã này chưa tồn tại” trước khi ghi không thay thế được unique constraint. Hai yêu cầu có thể cùng vượt qua bước kiểm tra rồi cùng ghi. Tương tự, kiểm tra tồn kho mà không có chiến lược đồng thời phù hợp vẫn có thể bán vượt tồn. Cách xử lý cụ thể thuộc thiết kế giao dịch, không phải chỉ thêm một validator.

Các mô hình cần phục vụ mục đích riêng:

| Mô hình | Mục đích | Ví dụ không nên lẫn vào |
| --- | --- | --- |
| Đầu vào tạo mới | Những gì người gọi được phép cung cấp | ID nội bộ, trạng thái duyệt, giá tính từ hệ thống |
| Đầu vào cập nhật | Trường được sửa và ý nghĩa khi bỏ qua | Ghi đè toàn bộ bằng mặc định khi chỉ muốn sửa một trường |
| Thực thể nghiệp vụ hoặc ORM | Trạng thái và quy tắc lưu trữ | Trực tiếp công khai toàn bộ cột ra API |
| Đầu ra | Những gì người gọi được phép thấy | Mật khẩu băm, token, ghi chú nội bộ |

Một schema không thay thế câu SQL tham số hóa, cơ chế phân quyền hay escape khi hiển thị HTML. Ví dụ trường `note` có thể chứa dấu `<` hợp lệ; nơi hiển thị vẫn phải mã hóa theo ngữ cảnh thay vì tin rằng “đã qua validator” là không có XSS.

## 10. Xử lý một số kiểu dễ gây lỗi thiết kế

### Số tiền

Khi cần biểu diễn tiền, thường dùng `Decimal` và quy định rõ độ chính xác, số chữ số thập phân, đơn vị tiền tệ và cách làm tròn. Không dùng số thực nhị phân rồi kỳ vọng phép tính thập phân luôn chính xác.

```python
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field


class PriceInput(BaseModel):
    amount: Annotated[
        Decimal,
        Field(gt=0, max_digits=12, decimal_places=2, allow_inf_nan=False),
    ]
```

Ràng buộc trên kiểm tra giới hạn và số chữ số; nó không tự định nghĩa chính sách làm tròn của doanh nghiệp. Cần quyết định ứng dụng từ chối giá trị có quá nhiều chữ số thập phân hay làm tròn bằng một quy tắc công khai. Không tự làm tròn âm thầm khi người gọi chưa biết. Hợp đồng cũng nên xác định dùng chuỗi thập phân, số nguyên đơn vị nhỏ nhất hay một biểu diễn JSON khác, rồi kiểm thử chính xác biểu diễn đó.

### Ngày giờ

Một chuỗi ngày giờ phân tích được chưa chắc có múi giờ. Khi sự kiện đại diện cho một thời điểm toàn cục, có thể dùng `AwareDatetime` của Pydantic để yêu cầu thông tin múi giờ, rồi thống nhất cách lưu và hiển thị. Khi dữ liệu là ngày sinh hoặc ngày nghỉ, `date` có thể đúng hơn `datetime`.

Không đặt mặc định kiểu `created_at = datetime.now()` ở thời điểm khai báo lớp rồi kỳ vọng mỗi bản ghi có thời điểm mới. Với mặc định cần tính lại theo lần tạo, dùng cơ chế `default_factory` thích hợp. Trong các kiểm thử quy tắc “phải sau thời điểm hiện tại”, kiểm soát đồng hồ của tầng nghiệp vụ thay vì để kiểm thử phụ thuộc thời gian thực không ổn định.

### Email, URL và bí mật

Kiểu chuyên biệt như `EmailStr` hữu ích hơn một regex tự viết sơ sài, nhưng cần cài phụ thuộc hỗ trợ tương ứng. Email đúng định dạng không chứng minh người dùng sở hữu hộp thư; URL hợp lệ không chứng minh máy chủ được phép truy cập nó. Nếu máy chủ sẽ truy cập URL người dùng gửi, phải có chính sách đích truy cập và phòng ngừa SSRF riêng.

`SecretStr` hỗ trợ che giá trị trong một số cách biểu diễn, không mã hóa dữ liệu và không thay thế quản lý bí mật. Dữ liệu lỗi, request body gốc và các đường log khác vẫn cần được kiểm soát độc lập.

## 11. Kiểm thử hợp đồng ở cả mô hình và ranh giới ứng dụng

Kiểm thử nên bao phủ dữ liệu hợp lệ, dữ liệu sai và các giá trị ngay sát biên. Thay vì tạo dữ liệu dùng chung rồi sửa trực tiếp qua nhiều kiểm thử, hãy dùng fixture trả về một đối tượng mới mỗi lần. Ví dụ sau dành cho `models.py` ở trên, dùng pytest:

```python
import pytest
from pydantic import ValidationError

from models import OrderInput, PickupDelivery


@pytest.fixture
def payload():
    return {
        "customer_code": " KH_001 ",
        "items": [
            {
                "product_id": "11111111-1111-4111-8111-111111111111",
                "quantity": 2,
            }
        ],
        "delivery": {"method": "pickup", "store_code": "HN_01"},
    }


def test_valid_order(payload):
    order = OrderInput.model_validate(payload)
    assert order.customer_code == "KH_001"
    assert order.items[0].quantity == 2
    assert isinstance(order.delivery, PickupDelivery)
    assert order.note is None


@pytest.mark.parametrize("quantity", [1, 1000])
def test_quantity_boundaries_are_valid(payload, quantity):
    payload["items"][0]["quantity"] = quantity
    assert OrderInput.model_validate(payload).items[0].quantity == quantity


@pytest.mark.parametrize("quantity", [0, 1001, "2", 2.0, True])
def test_invalid_quantity(payload, quantity):
    payload["items"][0]["quantity"] = quantity
    with pytest.raises(ValidationError) as caught:
        OrderInput.model_validate(payload)
    assert any(
        error["loc"] == ("items", 0, "quantity")
        for error in caught.value.errors()
    )


def test_rejects_unknown_field(payload):
    payload["is_admin"] = True
    with pytest.raises(ValidationError) as caught:
        OrderInput.model_validate(payload)
    assert any(
        error["type"] == "extra_forbidden"
        and error["loc"] == ("is_admin",)
        for error in caught.value.errors()
    )


def test_rejects_duplicate_products(payload):
    payload["items"].append(dict(payload["items"][0]))
    with pytest.raises(ValidationError) as caught:
        OrderInput.model_validate(payload)
    assert any(
        error["type"] == "value_error" and error["loc"] == ()
        for error in caught.value.errors()
    )


def test_missing_is_not_the_same_as_null(payload):
    assert "note" not in OrderInput.model_validate(payload).model_fields_set
    payload["note"] = None
    assert "note" in OrderInput.model_validate(payload).model_fields_set
```

Ngoài những kiểm thử trên, cần có các ca:

- `items` vắng mặt, rỗng, có 50 dòng và có 51 dòng.
- UUID sai, `customer_code` chỉ có khoảng trắng, mã quá dài hoặc chứa ký tự ngoài tập được phép.
- `delivery.method` thiếu, không được hỗ trợ, hoặc đúng nhánh nhưng thiếu trường bắt buộc.
- Mã bưu chính bắt đầu bằng `0` được giữ nguyên; trường không phù hợp với nhánh bị từ chối.
- Ghi chú vắng mặt, `null`, chuỗi rỗng và chuỗi dài hơn giới hạn.
- JSON hỏng, body quá lớn, mã thoát CLI và định dạng lỗi HTTP đúng hợp đồng.
- Response và log không chứa giá trị đầu vào nhạy cảm, kể cả khi kiểm tra thất bại.
- Yêu cầu đúng schema nhưng sai quyền, sản phẩm không tồn tại hoặc bị xung đột khi ghi vẫn bị xử lý đúng tại tầng thích hợp.

Kiểm thử mô hình không thay thế kiểm thử endpoint. Request thực còn đi qua giải mã, dependency, handler lỗi và serialization. Ngược lại, chỉ có kiểm thử endpoint sẽ khiến một quy tắc thuần khó chẩn đoán hơn khi bị sai.

JSON Schema từ `OrderInput.model_json_schema()` và tài liệu OpenAPI giúp mô tả hợp đồng cho bên tích hợp. Tuy nhiên, validator tùy chỉnh như “không lặp sản phẩm” không tự trở thành một ràng buộc JSON Schema đầy đủ. Cần ghi quy tắc đó trong tài liệu và giữ kiểm thử hành vi làm bằng chứng.

## 12. Sản phẩm mẫu: kiểm tra tệp đặt hàng trước khi tiếp nhận

**Kịch bản đầu-cuối:** Bộ phận vận hành nhận tệp đặt hàng và cần phát hiện lỗi trước khi chuyển sang tầng tạo đơn. Khách `KH_001` đặt hai đơn vị của sản phẩm UUID dưới đây, nhận tại cửa hàng `HN_01`. Công cụ chỉ xác nhận hợp đồng đầu vào, không cam kết có hàng hoặc đã tạo đơn.

Sản phẩm gồm `models.py` đầy đủ ở mục 4 và `validate_order.py` đầy đủ ở mục 7, đặt trong cùng một thư mục. Trong môi trường đã cài Pydantic 2.x, lưu tệp `order.json` với nội dung sau:

```json
{
  "customer_code": " KH_001 ",
  "items": [{
    "product_id": "11111111-1111-4111-8111-111111111111",
    "quantity": 2
  }],
  "delivery": {"method": "pickup", "store_code": "HN_01"}
}
```

Chạy từ shell hỗ trợ chuyển hướng stdin; `echo $?` dưới đây là cách xem mã thoát trong shell POSIX:

```bash
python validate_order.py < order.json
echo $?
```

Kết quả mong đợi trên stdout:

```text
{"valid": true}
0
```

Trong đối tượng đã xác thực, mã khách hàng được cắt khoảng trắng, UUID trở thành đối tượng `UUID`, `delivery` là `PickupDelivery` và `note` nhận mặc định `None`. Chương trình không in các dữ liệu đó vì bên nhận chỉ cần kết quả kiểm tra; mã thoát `0` mới là tín hiệu để bước tiếp theo tiếp nhận tệp.

**Nhánh ngoại lệ:** Lưu riêng tệp `order-invalid.json` có số lượng là chuỗi:

```json
{
  "customer_code": "KH_001",
  "items": [{
    "product_id": "11111111-1111-4111-8111-111111111111",
    "quantity": "2"
  }],
  "delivery": {"method": "pickup", "store_code": "HN_01"}
}
```

```bash
python validate_order.py < order-invalid.json
echo $?
```

Lần này công cụ không in thông báo thành công. Stderr chứa lỗi có cấu trúc sau, còn mã thoát là `2`:

```json
{"error": "invalid_input", "issues": [{"path": ["items", 0, "quantity"], "code": "int_type"}]}
```

Nếu số lượng là `1` hoặc `1000` thì hợp đồng chấp nhận; `0`, `1001`, `true` và `"2"` bị từ chối. Nếu lặp UUID thành hai dòng, validator toàn mô hình báo lỗi tại đường dẫn rỗng. Nếu tệp vượt 64 KiB, CLI từ chối trước khi phân tích JSON thay vì chờ schema phát hiện.

**Phân tích thiết kế:**

1. **Một mô hình, nhiều ranh giới:** CLI dùng cùng `OrderInput` với API để không duy trì hai bản quy tắc. Giới hạn byte và mã thoát vẫn thuộc CLI vì đây là trách nhiệm I/O, không phải quy tắc trường dữ liệu.
2. **Chuyển kiểu có chọn lọc:** UUID dạng chuỗi được chấp nhận có chủ đích, còn số lượng chuỗi bị từ chối. Bật strict toàn cục mà không kiểm thử đường JSON có thể làm sai hợp đồng mong muốn.
3. **Tách nhánh giao nhận:** Discriminator buộc chọn đúng cấu trúc `pickup` hoặc `ship`; không tạo một đối tượng đầy trường tùy chọn khiến địa chỉ và cửa hàng lẫn nhau.
4. **Kết quả tối thiểu và ranh giới nghiệp vụ:** Chỉ trả `valid` hoặc vị trí/mã lỗi, không log payload. Dữ liệu qua schema vẫn phải được tầng dịch vụ kiểm tra quyền, sản phẩm, cửa hàng và giao dịch trước khi ghi đơn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Khai báo `note: str \| None` rồi cho rằng được bỏ khóa | Kiểu nhận `None` không tạo giá trị mặc định; request thiếu `note` vẫn lỗi | Nếu được phép bỏ qua, khai báo `note: str \| None = None`; kiểm thử riêng thiếu khóa và `null` |
| Nhận `quantity=True` hoặc `"2"` dù hợp đồng yêu cầu số nguyên JSON | Chuyển kiểu mặc định có thể chấp nhận biểu diễn không mong muốn | Dùng `Field(strict=True, ge=1, le=1000)` cho số lượng; thử cả số, chuỗi, float và boolean |
| Đặt `extra="forbid"` ở mô hình ngoài rồi để mô hình con nhận trường lạ | Các `BaseModel` độc lập không tự kế thừa cấu hình của mô hình chứa chúng | Cho `OrderLine`, `ShipDelivery`, `PickupDelivery` cùng kế thừa `InputModel`; thử `is_admin` cả ở gốc lẫn trong dòng hàng |
| Dùng `patch.model_dump()` để cập nhật từng phần | Mặc định của trường không gửi có thể ghi đè dữ liệu hiện tại | Dùng `model_dump(exclude_unset=True)`; vẫn giữ `null` được gửi rõ ràng nếu hợp đồng cho phép xóa |
| Trả `exc.errors()` hoặc log cả body trực tiếp | Lỗi có thể chứa `input`, `ctx` hoặc thông điệp chứa giá trị riêng tư | Tạo envelope chỉ lấy đường dẫn và mã lỗi đã cho phép; không phản chiếu body, kiểm thử cả response lẫn log |
| Kiểm tra tồn kho trong validator rồi coi là đủ để ghi | Dữ liệu trạng thái có thể thay đổi sau kiểm tra; hai yêu cầu đồng thời vẫn vượt qua | Giữ validator thuần; tầng dịch vụ kiểm tra trạng thái và ghi bằng giao dịch cùng cơ chế đồng thời thích hợp |
| Dùng `assert` để báo dữ liệu sai hoặc bắt mọi `Exception` thành lỗi 422 | Assertion có thể bị tắt; lỗi lập trình bị che thành lỗi người dùng | Phát sinh `ValueError` cho ràng buộc tùy chỉnh; chỉ bắt đúng `ValidationError` hoặc `RequestValidationError` ở ranh giới tương ứng |

## Bài thực hành

Các bài dưới đây dùng dữ liệu giả định riêng, không cần kết nối cơ sở dữ liệu. Mỗi bài có thể giải độc lập trong một tệp Python dùng Pydantic 2.x.

### Bài 1. Phân biệt kiểu và giá trị biên

Tạo `LineInput` có duy nhất trường `quantity`, yêu cầu số nguyên thực sự từ 1 đến 1000 và không nhận trường thừa. Xét độc lập các payload `{"quantity": 1}`, `{"quantity": 1000}`, `{"quantity": 0}`, `{"quantity": "2"}` và `{"quantity": true}` dưới dạng JSON.

**Đầu ra cần nộp:** Mô hình, bảng chấp nhận/từ chối cho năm đầu vào và mã loại lỗi tương ứng cho ba ca bị từ chối. Giải thích vì sao số dương chưa đủ để kết luận hợp lệ.

### Bài 2. Cập nhật một phần mà không xóa nhầm

Bản ghi hiện tại là `{"title": "Mua giấy"}`. Hợp đồng `TaskPatch` cho phép không gửi `title`, cho phép gửi `null` để xóa, hoặc gửi chuỗi từ 1 đến 120 ký tự để thay thế. Không chấp nhận trường thừa.

Xử lý độc lập ba yêu cầu `{}`, `{"title": null}` và `{"title": "Gửi báo cáo"}` trên cùng bản ghi ban đầu.

**Đầu ra cần nộp:** Mô hình, hàm áp dụng bản vá và ba bản ghi kết quả. Phải phân biệt được trường không gửi với trường gửi `null`; không dùng điều kiện chân trị để quyết định có cập nhật hay không.

### Bài 3. Tạo lỗi có cấu trúc mà không lộ đầu vào

Một công cụ nhập cấu hình nhận `token` kiểu `SecretStr` bắt buộc và `retries` là số nguyên strict từ 1 đến 3; không nhận trường thừa. Payload kiểm tra là `{"token": "demo-secret-123", "retries": "2", "debug": true}`. Chuỗi token này chỉ là dữ liệu giả định.

**Đầu ra cần nộp:** Mô hình và hàm trả `{"valid": true}` khi hợp lệ, hoặc envelope có `error="invalid_input"` cùng danh sách `issues` khi không hợp lệ. Mỗi issue chỉ có `path` và `code`; chỉ ra hai lỗi mong đợi và chứng minh envelope không chứa giá trị token, trường `input` hay `ctx`. Không bắt lỗi lập trình thành lỗi đầu vào.

### Bài 4. Nhận yêu cầu đặt lịch qua CLI và API

Thiết kế một mô hình `BookingInput` cho một ứng dụng Python có cả CLI và API. Hợp đồng giả định:

- `resource_id` là UUID bắt buộc.
- `starts_at` và `ends_at` là thời điểm có múi giờ; kết thúc phải sau bắt đầu.
- `attendees` là số nguyên thực sự, từ 1 đến 20, không nhận chuỗi số hay boolean.
- `note` có thể bỏ qua hoặc nhận `null`; nếu là chuỗi thì tối đa 300 ký tự.
- Không nhận trường thừa.

Đầu vào hợp lệ dùng để bắt đầu: `resource_id="22222222-2222-4222-8222-222222222222"`, `starts_at="2030-06-15T09:00:00+07:00"`, `ends_at="2030-06-15T10:00:00+07:00"`, `attendees=2`, không gửi `note`. Đây là bài kiểm tra hợp đồng, không đặt thêm quy tắc phải ở tương lai.

Thực hiện các phần sau mà không đưa truy vấn cơ sở dữ liệu vào validator:

1. Viết mô hình, chọn kiểu và đặt validator liên trường phù hợp.
2. Dùng cùng mô hình để đọc JSON từ stdin và nhận body ở endpoint.
3. Thiết kế response lỗi không phản chiếu giá trị đã gửi.
4. Viết ca hợp lệ và các ca kết thúc bằng/trước bắt đầu, thiếu múi giờ, `attendees=true`, thiếu trường và trường thừa.
5. Nêu lớp nào kiểm tra tài nguyên tồn tại, quyền đặt lịch và xung đột lịch khi có hai yêu cầu đồng thời.

**Đầu ra cần nộp:** Mô hình, hai đường tích hợp, hợp đồng lỗi và bộ ca kiểm thử có kết quả mong đợi, cùng phân công trách nhiệm kiểm tra nghiệp vụ.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

#### Bài 1

```python
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class LineInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quantity: Annotated[int, Field(strict=True, ge=1, le=1000)]
```

| Giá trị `quantity` | Kết quả | Lý do hoặc mã lỗi |
| --- | --- | --- |
| `1` | Chấp nhận | Đúng kiểu và bằng biên dưới |
| `1000` | Chấp nhận | Đúng kiểu và bằng biên trên |
| `0` | Từ chối | `greater_than_equal`, thấp hơn biên dưới |
| `"2"` | Từ chối | `int_type`, chuỗi không phải số nguyên strict |
| `true` | Từ chối | `int_type`, boolean không đáp ứng hợp đồng số nguyên strict |

Giá trị dương nhưng sai kiểu, hoặc số nguyên lớn hơn 1000, vẫn không hợp lệ. Kiểm tra kiểu và kiểm tra miền giá trị là hai bước khác nhau.

#### Bài 2

```python
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class TaskPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Annotated[str, Field(min_length=1, max_length=120)] | None = None


def apply_patch(current: dict, payload: dict) -> dict:
    patch = TaskPatch.model_validate(payload)
    return {**current, **patch.model_dump(exclude_unset=True)}
```

Kết quả lần lượt là `{"title": "Mua giấy"}`, `{"title": null}` và `{"title": "Gửi báo cáo"}` khi biểu diễn bằng JSON. `exclude_unset=True` chỉ loại trường chưa gửi; nó không loại `None` được gửi rõ ràng. Dùng `exclude_none=True` sẽ làm mất yêu cầu xóa của bài này. Hàm trả bản ghi mới nên ba ca độc lập không làm thay đổi đầu vào dùng chung.

#### Bài 3

```python
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError


class ImportConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: SecretStr
    retries: Annotated[int, Field(strict=True, ge=1, le=3)]


def validate_config(payload: dict) -> dict:
    try:
        ImportConfig.model_validate(payload)
    except ValidationError as exc:
        issues = [
            {"path": list(error["loc"]), "code": error["type"]}
            for error in exc.errors(
                include_input=False,
                include_context=False,
                include_url=False,
            )
        ]
        return {"error": "invalid_input", "issues": issues}
    return {"valid": True}
```

Hai issue mong đợi là `{"path": ["retries"], "code": "int_type"}` và `{"path": ["debug"], "code": "extra_forbidden"}`; không phụ thuộc thứ tự issue khi kiểm thử. Envelope được tạo mới từ hai thuộc tính cho phép, không chứa token, `input` hay `ctx`. `SecretStr` chỉ hỗ trợ che một số biểu diễn; chính bước chọn thuộc tính trả về và việc không log payload mới bảo vệ đường lỗi này. Khi kiểm thử, kiểm tra tập khóa của từng issue và xác nhận `"demo-secret-123"` không có trong JSON kết quả.

#### Bài 4

**1. Mô hình:** Lưu thành `booking_models.py`:

```python
from typing import Annotated, Self
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class BookingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource_id: UUID
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    attendees: Annotated[int, Field(strict=True, ge=1, le=20)]
    note: Annotated[str, Field(max_length=300)] | None = None

    @model_validator(mode="after")
    def check_interval(self) -> Self:
        if self.ends_at <= self.starts_at:
            raise ValueError("Kết thúc phải sau bắt đầu.")
        return self
```

**2–3. Hai đường tích hợp và lỗi:** Với CLI mục 7, thay import bằng `from booking_models import BookingInput` và lời gọi xác thực bằng `BookingInput.model_validate_json(raw)`. Giữ bước đọc tối đa 64 KiB, chỉ xuất `path`/`code` khi lỗi, trả mã thoát `2` cho dữ liệu sai và `0` khi hợp lệ; không in DTO đã phân tích. Đây là cùng cách xử lý I/O, chỉ thay hợp đồng được áp dụng.

Với `api.py` mục 6, giữ handler `RequestValidationError`, đổi import sang `BookingInput` và thay endpoint bằng:

```python
@app.post("/bookings/validate")
def validate_booking(payload: BookingInput) -> dict[str, bool]:
    return {"valid": True}
```

Không xác thực lại đối tượng tại endpoint vì FastAPI đã làm bước đó. Lỗi CLI có đường dẫn không mang tiền tố nguồn; lỗi body qua FastAPI thường có tiền tố `body`. Hai envelope đều không trả `input`, `ctx` hay nội dung body gốc.

**4. Ma trận kiểm thử:** Tạo một bản sao mới của đầu vào hợp lệ cho mỗi ca, rồi thay duy nhất dữ kiện được nêu. Với mô hình, các ca sai phải phát sinh `ValidationError`; với API, chúng được handler chuyển thành 422; với CLI là mã thoát `2`.

| Ca kiểm thử | Dữ kiện thay đổi | Kết quả mong đợi |
| --- | --- | --- |
| Hợp lệ | Không thay đổi | Mô hình hợp lệ, CLI `0`, API 200 cùng `{"valid": true}` |
| Kết thúc bằng bắt đầu | `ends_at` bằng `starts_at` | Từ chối bởi validator toàn mô hình |
| Kết thúc trước bắt đầu | `ends_at="2030-06-15T08:59:00+07:00"` | Từ chối vì khoảng thời gian không dương |
| Thiếu múi giờ | `starts_at="2030-06-15T09:00:00"` | Từ chối vì không phải thời điểm có múi giờ |
| Boolean thay số | `attendees=true` trong JSON | Từ chối bởi strict integer |
| Thiếu trường bắt buộc | Bỏ `resource_id` | Từ chối, lỗi thuộc trường thiếu |
| Trường thừa | Thêm `approved_by="admin"` | Từ chối bởi `extra="forbid"` |

**5. Trách nhiệm nghiệp vụ:** Tầng dịch vụ tra cứu tài nguyên và kiểm tra quyền, sau đó bảo vệ việc đặt lịch bằng giao dịch và cơ chế chống xung đột của hệ thống lưu trữ. Không đưa truy vấn đó vào validator vì kết quả có thể thay đổi theo trạng thái bên ngoài và không bảo vệ được cạnh tranh đồng thời.

Hướng tự đối chiếu cho bài đặt lịch:

Có thể dùng `AwareDatetime` cho hai mốc thời gian và `Field(strict=True, ge=1, le=20)` cho số người. Validator toàn mô hình chạy sau khi các trường hợp lệ kiểm tra `ends_at > starts_at`. Hai thời điểm có múi giờ cần được so theo thời điểm thực, không so chuỗi hiển thị. Việc chuyển UTC và quy ước hiển thị phải được thống nhất trong ứng dụng.

Các kiểm tra tồn tại, quyền và chống đặt trùng thuộc tầng dịch vụ cùng cơ chế giao dịch phù hợp. Việc xác nhận “chưa có lịch trùng” ở một validator đơn lẻ không đủ bảo vệ trước cạnh tranh đồng thời. Nếu hợp đồng sau này yêu cầu lịch phải ở tương lai, bổ sung riêng chính sách về thời điểm kiểm tra và cách kiểm soát đồng hồ trong kiểm thử.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao annotation `quantity: int` trong một `dataclass` không đủ bảo đảm dữ liệu JSON đúng hợp đồng tại thời điểm chạy?
2. Trường `comment: str | None` khác `comment: str | None = None` ở yêu cầu hiện diện của khóa như thế nào?
3. Vì sao không nên suy kết quả xác thực strict của `model_validate_json()` chỉ từ kết quả `model_validate()` với đối tượng Python?
4. Union có discriminator giúp gì so với một mô hình giao nhận chứa cả địa chỉ và cửa hàng dưới dạng trường tùy chọn?
5. Vì sao không dùng `model_construct()` cho đầu vào bên ngoài, dù việc bỏ xác thực có thể trông thuận tiện?
6. Một yêu cầu có UUID hợp lệ và số lượng trong giới hạn vẫn có thể bị từ chối ở những lớp nào? Tại sao schema không bảo vệ được hai lần ghi đồng thời?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Annotation và `dataclass` thông thường không tự chạy kiểm tra hay chuyển kiểu từ dữ liệu bên ngoài. Cần bước xác thực runtime ở ranh giới; nếu không, một chuỗi hoặc boolean có thể được đưa vào thuộc tính dù annotation ghi `int`.
2. Cả hai đều nhận `None`, nhưng khai báo thứ nhất vẫn bắt buộc có khóa. Khai báo thứ hai có mặc định `None` nên được bỏ khóa; khi xử lý PATCH vẫn cần theo dõi trường thực sự được gửi thay vì nhìn riêng giá trị sau xác thực.
3. JSON không biểu diễn trực tiếp một số kiểu Python như UUID, nên quy tắc chấp nhận biểu diễn chuỗi trong chế độ strict có thể khác theo đường vào và kiểu trường. Phải kiểm thử đúng API xác thực mà ranh giới sử dụng, không coi mọi dữ liệu đầu vào là tương đương.
4. Discriminator chọn một nhánh theo `method`, sau đó áp dụng đầy đủ các trường và chính sách của nhánh đó. Cách này loại bớt trạng thái mơ hồ như chọn giao tận nơi nhưng không có địa chỉ hoặc gửi cả hai nhóm trường không tương thích.
5. `model_construct()` bỏ qua xác thực nên không thiết lập được bằng chứng rằng dữ liệu bên ngoài đáp ứng hợp đồng. Chỉ một lỗi kiểu hoặc trường thừa bị bỏ qua cũng có thể khiến tầng nghiệp vụ xử lý dữ liệu chưa đáng tin; tối ưu hóa phải dựa trên đo đạc và không loại bước kiểm tra bắt buộc.
6. Yêu cầu vẫn có thể sai quyền, tham chiếu sản phẩm không tồn tại, hết tồn kho hoặc xung đột khi ghi. Schema chỉ kiểm tra dữ liệu được cung cấp; trạng thái có thể thay đổi giữa hai yêu cầu, nên tầng dịch vụ và cơ sở dữ liệu phải bảo vệ tính toàn vẹn bằng giao dịch, constraint và chiến lược đồng thời thích hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Chốt phiên bản Pydantic và framework trong bộ phụ thuộc đã kiểm thử; không trộn API validator 1.x và 2.x.
- [ ] Khai báo và kiểm thử riêng trường bắt buộc, trường có mặc định và trường được nhận `null`.
- [ ] Ghi rõ chính sách strict/chuyển kiểu; có ca chuỗi số, float và boolean trên đúng đường Python hoặc JSON được dùng.
- [ ] Áp dụng chính sách trường thừa cho cả mô hình gốc và các mô hình con, kiểm thử trường lạ ở từng tầng.
- [ ] Có ca hợp lệ và sai cho mỗi nhánh discriminator, cùng ca thiếu hoặc không hỗ trợ `method`.
- [ ] Kiểm thử biên số lượng, độ dài, danh sách rỗng/quá dài và sản phẩm lặp; xác nhận validator toàn mô hình hoạt động.
- [ ] Dùng dữ liệu đã xác thực thay vì payload gốc; với PATCH, giữ được khác biệt giữa không gửi và gửi `null`.
- [ ] Giới hạn kích thước body hoặc tệp trước phân tích; xác nhận CLI trả đúng mã thoát và API trả đúng hợp đồng lỗi.
- [ ] Kiểm tra response và log không phản chiếu token, body, `input`, `ctx` hoặc thông điệp riêng tư của validator.
- [ ] Đặt kiểm tra quyền, dữ liệu tồn tại và chống xung đột tại tầng dịch vụ/cơ sở dữ liệu; không coi schema là cơ chế phân quyền hay giao dịch.

## Kết luận

Một hợp đồng đầu vào tốt nói rõ trường nào được nhận, biểu diễn nào được chấp nhận, dữ liệu được chuẩn hóa ra sao và lỗi được trả thế nào. Pydantic hoặc công cụ xác thực của framework giúp thực thi hợp đồng đó, nhưng không thay thế phân quyền, nghiệp vụ, giới hạn tài nguyên và ràng buộc cơ sở dữ liệu. Hãy kiểm tra dữ liệu tại ranh giới, xử lý trên đối tượng đã xác thực, giữ mô hình đầu vào tách khỏi đầu ra và kiểm thử cả đường hợp lệ lẫn các điểm sát biên.

## Tài liệu tham khảo

1. [Tài liệu chính thức Pydantic](https://docs.pydantic.dev/)
   - Tra cứu các mục Models, Fields, Strict Mode, Validators, Unions và Error Handling của dòng 2.x để kiểm chứng kiểu, chuyển đổi, ràng buộc và cấu trúc lỗi trong ví dụ.
2. [Tài liệu chính thức FastAPI](https://fastapi.tiangolo.com/)
   - Tra cứu Request Body và Handling Errors để khai báo mô hình request, xử lý `RequestValidationError` và tách lỗi request khỏi lỗi máy chủ.
3. [Tài liệu chính thức Django REST Framework](https://www.django-rest-framework.org/)
   - Tra cứu Serializers, Serializer Fields và Validators để dùng `is_valid()`, `validated_data` và quy tắc cập nhật từng phần theo vòng đời serializer.
4. [Tài liệu chính thức Django](https://docs.djangoproject.com/)
   - Tra cứu Forms và Form and field validation để áp dụng `cleaned_data`, `clean_<field>()`, `clean()` và giới hạn trường của ModelForm.
