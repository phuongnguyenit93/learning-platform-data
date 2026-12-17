# Dùng type hint cho lõi nghiệp vụ, giao diện công khai và dữ liệu trao đổi giữa adapter

> **Trọng tâm bài học:** Nối hợp đồng kiểu từ lõi nghiệp vụ qua giao diện công khai đến dữ liệu trao đổi giữa adapter, thay vì chỉ thêm annotation cho từng hàm rời rạc. **Nguyên tắc cốt lõi:** Kiểm tra và chuyển đổi dữ liệu chưa tin cậy tại ranh giới, giữ kiểu miền độc lập framework, rồi dùng cả kiểm tra tĩnh lẫn kiểm thử hành vi để bảo vệ hợp đồng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn giữa kiểu dựng sẵn, `NewType`, dataclass, `TypedDict` và `Protocol` dựa trên trách nhiệm của dữ liệu.
- Chú thích đầy đủ tham số, kết quả và trường dữ liệu ở các điểm nối quan trọng; diễn đạt rõ trường hợp không tìm thấy.
- Chặn sự lan truyền của `Any` từ adapter, phân biệt kiểm tra tĩnh với xác thực khi chạy.
- Thay adapter bằng một fixture ngoại tuyến mà vẫn giữ nguyên giao diện của dịch vụ.
- Thiết lập một cổng kiểm tra kiểu riêng với kiểm thử hành vi, đồng thời biết kiểm tra kiểu không chứng minh điều gì.

## Bối cảnh và giả định

Một hàm có chú thích kiểu chưa tạo thành một ứng dụng có hợp đồng kiểu rõ ràng. Lỗi vẫn có thể đi từ JSON, hàng dữ liệu trong cơ sở dữ liệu hoặc thông điệp tác vụ nền vào hàm đó qua một biến `Any`. Ngược lại, dùng một đối tượng HTTP request hoặc ORM model làm tham số cho mọi hàm khiến mã có type hint nhưng lõi nghiệp vụ vẫn phụ thuộc chặt vào framework.

Trong phát triển ứng dụng Python, cần nối liền ba vùng: **lõi nghiệp vụ có kiểu có ý nghĩa**, **giao diện công khai có hợp đồng ổn định**, và **adapter chuyển đổi, kiểm tra dữ liệu trước khi vượt ranh giới**. Bài này xây dựng một luồng báo giá văn phòng phẩm nhỏ, chạy hoàn toàn bằng dữ liệu giả trong bộ nhớ. Cùng một lõi có thể được gọi từ CLI, dịch vụ web WSGI/ASGI hoặc worker mà không phải nhận kiểu dữ liệu riêng của từng môi trường.

Ví dụ dùng **Python 3.11 trở lên**, chọn cú pháp tương thích với 3.11: `list[T]`, `T | None`, `Protocol`, `TypedDict`, `NewType`, `Literal`. Phần minh họa bổ sung dùng `NotRequired` và `assert_type`, đều có trong thư viện chuẩn 3.11. Không cần cú pháp khai báo alias bằng từ khóa `type` của các phiên bản mới hơn. Mốc này là lựa chọn cho ví dụ, không phải khẳng định môi trường dự án đã cài đúng phiên bản. [Tài liệu `typing` của Python 3.11](https://docs.python.org/3.11/library/typing.html).

Cần biết hàm, lớp, exception, module và kiểm thử cơ bản. Tên file trong các đoạn mã dưới đây là cấu trúc gợi ý để người học dựng ví dụ, không phải yêu cầu truy cập hệ thống thật.

## Hợp đồng kiểu khác với xác thực dữ liệu

Hãy tách ba câu hỏi:

| Câu hỏi | Cơ chế chính | Ví dụ trong bài |
|---|---|---|
| Các thành phần đang dùng kiểu tương thích không? | Type checker | Adapter không được trả `str` khi port yêu cầu `Vnd` |
| Dữ liệu thực tế có đúng hình dạng không? | Parser/validator khi chạy | `quantity` phải là số nguyên, không phải chuỗi hoặc boolean |
| Giá trị có hợp lệ theo nghiệp vụ không? | Bất biến miền nghiệp vụ và kiểm thử | Số lượng từ 1 đến 100; đơn giá không âm |

Annotation không tự chặn một lời gọi sai khi chương trình đang chạy. Vì thế `def process(quantity: int) -> int` không thay thế việc kiểm tra một payload bên ngoài. Đây là giới hạn được nêu rõ trong [tài liệu Python về type hint](https://docs.python.org/3.11/library/typing.html).

Ví dụ chống mẫu, **không ghép vào phần triển khai hợp lệ**:

```python
from typing import Any


def total(payload: Any) -> int:
    return payload["quantity"] * payload["unit_price"]
```

Chữ `-> int` trông có vẻ chắc chắn, nhưng `Any` cho phép nhiều phép toán mà checker không thể kiểm chứng hữu ích. Nếu một giá trị và các phép truy cập tiếp theo đều là `Any`, lỗi có thể đi xuyên qua nhiều lớp. `object` diễn đạt điều khác: có một giá trị nhưng chưa biết kiểu cụ thể, phải thu hẹp kiểu trước khi thao tác chuyên biệt. Đây là lý do bài này dùng `object` ở điểm nhận dữ liệu chưa tin cậy, không dùng `Any` làm hợp đồng của lõi. [Mypy: dynamically typed code](https://mypy.readthedocs.io/en/stable/dynamic_typing.html).

Không cần chú thích lại mọi biến cục bộ hiển nhiên. Chú thích hữu ích nhất ở tham số, kiểu trả về, thuộc tính, collection rỗng và ranh giới nơi kiểu suy luận quá rộng. Giữ phần thân hàm đọc được, nhưng không bỏ kiểu của hàm chỉ vì biến bên trong có vẻ dễ đoán. [Mypy: type inference and annotations](https://mypy.readthedocs.io/en/stable/type_inference_and_annotations.html).

## Chọn biểu diễn theo trách nhiệm

| Nhu cầu | Biểu diễn phù hợp | Điều không nên suy diễn |
|---|---|---|
| Số lượng, tên hiển thị đơn giản | `int`, `str` | `int` không tự có điều kiện dương |
| Phân biệt mã hàng với chuỗi tùy ý, tiền với số đếm | `NewType` | Không tự kiểm tra định dạng, đơn vị hoặc giá trị |
| Yêu cầu/kết quả dùng trong lõi | Dataclass có tên trường rõ | Dataclass không tự xác thực mọi annotation |
| Dictionary có tên khóa và kiểu từng trường ổn định | `TypedDict` | Không phải bộ giải mã JSON hoặc validator |
| Phụ thuộc mà dịch vụ cần gọi | `Protocol` | Đủ chữ ký chưa bảo đảm đúng hành vi |
| Kết quả tra cứu có thể vắng mặt | `T \| None` | Không nên gộp lỗi hạ tầng vào cùng ý nghĩa với không tìm thấy |
| Chỉ đọc tập hợp đầu vào | `Mapping[K, V]`, `Sequence[T]` khi phù hợp | Giao diện chỉ đọc không làm đối tượng gốc bất biến |

Chọn kiểu nhỏ nhất thể hiện đúng điều người gọi cần biết. Một port đọc giá không cần phơi bày transaction, session, cursor hoặc HTTP response. Một kết quả tính toán không cần mang theo object kết nối cơ sở dữ liệu.

## Luồng xuyên suốt: báo giá ngoại tuyến

Quy ước học tập:

- `NOTE-A5` là mã sổ tay giả, đơn giá **12.000 VND/cuốn**.
- `GIFT-CARD` là mã thiệp giả, đơn giá **0 VND/tấm** để kiểm tra trường hợp giá bằng không.
- Một yêu cầu chỉ báo giá một mã hàng, số lượng trong khoảng **1 đến 100**, kể cả hai đầu.
- Mã hàng phân biệt hoa thường. Adapter bỏ khoảng trắng ở hai đầu trước khi tạo yêu cầu miền nghiệp vụ.
- Tiền trong ví dụ luôn là số nguyên VND. Không có thanh toán, thuế, giảm giá, làm tròn hoặc đổi tiền.
- Không tìm thấy mã hàng khác với dữ liệu đầu vào sai và khác với lỗi đọc kho lưu trữ.

Luồng dữ liệu:

```text
chuỗi JSON do CLI / HTTP / worker nhận được
                 |
                 v
       adapter JSON: giải mã -> object
                 |
          kiểm tra + chuyển đổi
                 v
       QuoteRequest có kiểu miền
                 |
                 v
       QuoteService -> Catalog (port)
                 |             ^
                 |             |
                 |       InMemoryCatalog
                 v
     calculate_quote -> Quote có kiểu miền
                 |
                 v
       ánh xạ -> QuoteResponseWire -> JSON
```

Sơ đồ dưới đây bổ sung các nhánh lỗi và vị trí adapter đáp ứng port:

```mermaid
flowchart TD
    A["Chuỗi JSON từ CLI, HTTP hoặc worker"] --> B["Giải mã thành object"]
    B --> C{"Đúng hình dạng và bất biến?"}
    B -->|Sai cú pháp| E["InvalidRequest"]
    C -->|Không| E
    C -->|Có| D["QuoteRequest có kiểu miền"]
    D --> F["QuoteService gọi Catalog"]
    M["InMemoryCatalog và fixture giá"] -->|Đáp ứng port Catalog| F
    F --> G{"Đơn giá có phải None?"}
    G -->|Có| H["UnknownSku"]
    G -->|Không, kể cả giá 0| I["calculate_quote tạo Quote"]
    I --> J["to_wire tạo QuoteResponseWire"]
    J --> K["JSON phản hồi công khai"]
```

Cấu trúc ví dụ:

```text
quote_app/
    __init__.py
    domain.py
    ports.py
    service.py
    memory.py
    wire.py
    public.py
tests/
    test_quote.py
pyproject.toml
```

`__init__.py` có thể để trống. Các phần triển khai dưới đây ghép thành cùng một ví dụ; những đoạn được đánh dấu chống mẫu hoặc mở rộng không phải phần thay thế âm thầm cho chúng.

## Lõi nghiệp vụ: tên kiểu phải mang ý nghĩa

### Mã miền, đơn vị và bất biến

**`quote_app/domain.py`**:

```python
from dataclasses import dataclass
from typing import NewType

Sku = NewType("Sku", str)
Vnd = NewType("Vnd", int)


@dataclass(frozen=True)
class QuoteRequest:
    sku: Sku
    quantity: int

    def __post_init__(self) -> None:
        if not self.sku or self.sku != self.sku.strip():
            raise ValueError("sku phải khác rỗng và không có khoảng trắng hai đầu")
        if type(self.quantity) is not int:
            raise ValueError("quantity phải là số nguyên, không phải boolean")
        if not 1 <= self.quantity <= 100:
            raise ValueError("quantity phải nằm trong khoảng 1..100")


@dataclass(frozen=True)
class Quote:
    sku: Sku
    quantity: int
    total_vnd: Vnd


def calculate_quote(
    request: QuoteRequest,
    *,
    unit_price: Vnd,
) -> Quote:
    if type(unit_price) is not int or unit_price < 0:
        raise ValueError("unit_price phải là số nguyên VND không âm")
    return Quote(
        sku=request.sku,
        quantity=request.quantity,
        total_vnd=Vnd(request.quantity * unit_price),
    )
```

`Sku` giúp checker phân biệt mã hàng với chuỗi thường. `Vnd` làm đơn vị tiền xuất hiện ngay trong chữ ký. Nếu chỉ gán `Vnd = int` như một alias, hai tên vẫn là cùng một kiểu đối với checker; không đạt mục tiêu phân biệt đơn vị.

`NewType` không phải một lớp xác thực giá trị khi chạy. Bọc `Vnd(-1)` không tự báo lỗi. Quy tắc không âm nằm trong `calculate_quote`; quy tắc số lượng nằm trong `QuoteRequest`. Các ví dụ này không biến mọi constructor thành bộ kiểm tra dữ liệu tùy ý: đầu vào không rõ kiểu vẫn phải qua adapter. [Đặc tả Python typing: `NewType`](https://typing.python.org/en/latest/spec/aliases.html#newtype).

`frozen=True` ngăn cách gán lại trường thông thường và giúp các thành phần chia sẻ kết quả mà không vô tình sửa nó. Nó không tự kiểm tra kiểu dữ liệu, cũng không đóng băng sâu một `list` nếu sau này thêm trường chứa list. Ở đây các trường là giá trị đơn giản; nếu bổ sung nhiều dòng báo giá, cân nhắc `tuple[QuoteLine, ...]` thay vì công bố một list có thể sửa. [Python: dataclasses và frozen instances](https://docs.python.org/3.11/library/dataclasses.html#frozen-instances).

`calculate_quote` không biết JSON, web server hay driver cơ sở dữ liệu. Với cùng yêu cầu và đơn giá, nó tạo cùng kết quả. Nhờ đó có thể kiểm thử phép tính tách khỏi I/O. `Quote` ở đây là kết quả do hàm tính tạo ra, không phải chứng nhận rằng bất kỳ ai khởi tạo trực tiếp nó cũng đã dùng đúng công thức.

### Dùng collection vừa đủ quyền

Khi mở rộng hàm sang nhiều yêu cầu, chọn `Sequence[QuoteRequest]` nếu cần đọc nhiều lần và truy cập theo vị trí; chọn `Iterable[QuoteRequest]` nếu chỉ duyệt một lần. Chỉ yêu cầu `list[QuoteRequest]` khi chính hợp đồng cho phép hoặc cần thao tác riêng của list.

Ví dụ bổ sung độc lập:

```python
from collections.abc import Sequence

from quote_app.domain import QuoteRequest


def count_units(requests: Sequence[QuoteRequest]) -> int:
    return sum(request.quantity for request in requests)
```

Đừng dùng `list[object]` với ý nghĩ đó là tham số chung cho mọi list. Với collection có thể ghi, cho phép như vậy có thể mở đường để hàm thêm một phần tử sai kiểu vào list của người gọi. Khi chỉ cần đọc, chọn giao diện đọc và kiểu phần tử cần thiết. [Mypy: compatibility of container types](https://mypy.readthedocs.io/en/stable/type_inference_and_annotations.html#compatibility-of-container-types).

## Giao diện công khai và port: hợp đồng cho người gọi, không cho framework

### Định nghĩa điều dịch vụ thực sự cần

**`quote_app/ports.py`**:

```python
from typing import Protocol

from quote_app.domain import Sku, Vnd


class Catalog(Protocol):
    def price_of(self, sku: Sku, /) -> Vnd | None:
        """Trả đơn giá VND; None nghĩa là không có mã hàng."""
        ...
```

Dấu `/` quy định `sku` được truyền theo vị trí. Adapter triển khai có thể đặt tên tham số khác mà không phải cung cấp cùng tên cho lời gọi bằng keyword. Nếu muốn cho người dùng gọi bằng `sku=...`, bỏ `/` và xem tên đó là một phần giao diện cần duy trì.

Một lớp có các thành viên và chữ ký tương thích có thể đáp ứng `Protocol` mà không cần kế thừa trực tiếp. Hợp đồng này vẫn cần được kiểm tra tại nơi gán hoặc truyền adapter cho tham số có kiểu `Catalog`; chỉ viết lớp Protocol mà không nối nó vào luồng mã thì ít giá trị. Không cần `@runtime_checkable` vì bài này không dùng `isinstance` để nhận diện port. [Đặc tả Python typing: Protocols](https://typing.python.org/en/latest/spec/protocol.html).

### Dịch vụ công khai trả đúng kiểu, xử lý rõ sự vắng mặt

**`quote_app/service.py`**:

```python
from quote_app.domain import Quote, QuoteRequest, calculate_quote
from quote_app.ports import Catalog


class UnknownSku(LookupError):
    pass


class QuoteService:
    def __init__(self, catalog: Catalog) -> None:
        self._catalog: Catalog = catalog

    def quote(self, request: QuoteRequest) -> Quote:
        """Báo giá; phát sinh UnknownSku nếu danh mục không chứa mã hàng."""
        unit_price = self._catalog.price_of(request.sku)
        if unit_price is None:
            raise UnknownSku(str(request.sku))
        return calculate_quote(request, unit_price=unit_price)
```

Nhánh `is None` vừa diễn đạt ý nghĩa nghiệp vụ vừa thu hẹp từ `Vnd | None` thành `Vnd`. Không dùng `if not unit_price`: giá bằng không là hợp lệ. Không dùng `cast(Vnd, unit_price)` để bỏ nhánh thiếu hàng; thao tác đó không tạo thêm dữ kiện thật.

`-> Quote` mô tả kết quả khi hàm trả về bình thường, không có nghĩa hàm không thể phát sinh exception. Với giao diện công khai, cần tài liệu hóa exception có ý nghĩa cho người gọi. Ở đây:

- `None` của port chỉ có nghĩa **không có mã hàng**.
- `UnknownSku` của dịch vụ có nghĩa **không thể báo giá cho mã đã yêu cầu**.
- Đơn giá âm là vi phạm hợp đồng dữ liệu nội bộ, không được đổi thành lỗi “không tìm thấy”.

Trong adapter lưu trữ thật, lỗi kết nối nên được biểu diễn bằng lỗi hạ tầng rõ ràng theo chính sách ứng dụng, không phải bằng `None`. Người gọi cần biết khi nào sửa yêu cầu, khi nào thử lại và khi nào phải sửa cấu hình hoặc dữ liệu hệ thống.

## Adapter đầu ra: triển khai nhỏ, kiểm tra được tại điểm lắp ráp

**`quote_app/memory.py`**:

```python
from collections.abc import Mapping

from quote_app.domain import Sku, Vnd


class InMemoryCatalog:
    def __init__(self, prices: Mapping[Sku, Vnd]) -> None:
        self._prices: dict[Sku, Vnd] = dict(prices)

    def price_of(self, sku: Sku, /) -> Vnd | None:
        return self._prices.get(sku)
```

Constructor nhận một `Mapping` vì chỉ cần đọc dữ liệu cung cấp vào. Adapter tạo bản sao `dict`, tránh bị thay đổi gián tiếp khi người dựng fixture sửa mapping gốc. Đây là một quyết định về quyền sở hữu dữ liệu, không chỉ là cách viết annotation.

Nếu thay bằng adapter SQL, giữ nguyên port nhưng đặt logic chuyển đổi tại adapter: hàng truy vấn chưa chuẩn hóa phải thành `Sku` và `Vnd` đã được kiểm tra trước khi trả cho dịch vụ. Không đổi hợp đồng thành `ORMProduct | None` để tiện cho driver, cũng không trả chuỗi `"12000"` rồi bắt lõi tự đổi kiểu.

Đối với tiền trong ví dụ, adapter thật cần xác thực rằng giá lưu trữ là số nguyên VND không âm. Nếu nguồn lưu bằng đơn vị khác, việc đổi đơn vị phải có quy tắc công khai. Đặt tên `Vnd` mà trả dữ liệu theo nghìn đồng vẫn là lỗi nghiệp vụ dù checker không thể nhìn thấy sự sai lệch đó.

## Adapter đầu vào và đầu ra dữ liệu: không ép kiểu JSON để lấy sự yên tâm

### Schema trên đường truyền không phải mô hình miền

**`quote_app/wire.py`**:

```python
import json
from typing import Literal, TypedDict

from quote_app.domain import Quote, QuoteRequest, Sku


class QuoteRequestWire(TypedDict):
    sku: str
    quantity: int


class QuoteResponseWire(TypedDict):
    schema_version: Literal[1]
    sku: str
    quantity: int
    total_vnd: int


class InvalidRequest(ValueError):
    pass


def parse_request(payload: object) -> QuoteRequest:
    if not isinstance(payload, dict):
        raise InvalidRequest("payload phải là một JSON object")

    raw_sku: object = payload.get("sku")
    raw_quantity: object = payload.get("quantity")

    if not isinstance(raw_sku, str):
        raise InvalidRequest("sku phải là chuỗi")
    if not isinstance(raw_quantity, int) or isinstance(raw_quantity, bool):
        raise InvalidRequest("quantity phải là số nguyên, không phải boolean")

    try:
        return QuoteRequest(
            sku=Sku(raw_sku.strip()),
            quantity=raw_quantity,
        )
    except ValueError as exc:
        raise InvalidRequest(str(exc)) from exc


def request_from_json(text: str) -> QuoteRequest:
    try:
        payload: object = json.loads(text)
    except json.JSONDecodeError as exc:
        raise InvalidRequest("JSON không hợp lệ") from exc
    return parse_request(payload)


def to_wire(quote: Quote) -> QuoteResponseWire:
    return {
        "schema_version": 1,
        "sku": str(quote.sku),
        "quantity": quote.quantity,
        "total_vnd": int(quote.total_vnd),
    }


def quote_to_json(quote: Quote) -> str:
    return json.dumps(to_wire(quote), ensure_ascii=False)
```

Ở mức schema tĩnh, `TypedDict` mô tả tên khóa và kiểu của từng giá trị. Nó phù hợp cho dữ liệu dictionary giao tiếp với thành phần khác, nhưng không tự kiểm tra đối tượng sau khi giải mã. Bài này cố ý xây lại kết quả qua `to_wire`, thay vì gửi toàn bộ thuộc tính nội bộ của dataclass ra ngoài. [Đặc tả Python typing: Typed dictionaries](https://typing.python.org/en/latest/spec/typeddict.html).

`QuoteRequestWire` giúp các đoạn mã Python **tạo** yêu cầu đúng hình dạng khi đã biết dữ liệu. Parser không nhận `QuoteRequestWire`, vì dữ liệu ngoài chương trình chưa có căn cứ để mang kiểu đó. Giới hạn trách nhiệm như sau:

1. `json.loads` giải mã cú pháp JSON thành giá trị Python; kết quả không mặc nhiên là object có đúng trường.
2. Biến `payload: object` giữ trạng thái “chưa biết”. Sau kiểm tra `dict`, từng trường được gán vào biến `object` trước khi xử lý, không chuyển giá trị động trực tiếp vào lõi.
3. Kiểm tra `str` và `int` xác định hình dạng. Boolean phải bị loại riêng vì nó có quan hệ kế thừa với `int` trong Python.
4. Adapter chuẩn hóa mã và tạo `QuoteRequest`; constructor kiểm tra quy tắc số lượng và mã rỗng.
5. Lỗi miền phát hiện trong bước dựng yêu cầu được chuyển thành `InvalidRequest`. Phạm vi `try` nhỏ để không vô tình che lỗi ở bước lấy giá hoặc tính toán.

Thiếu khóa và khóa có giá trị `null` đều bị báo không hợp lệ ở parser này. Trường phụ được **bỏ qua có chủ đích**, không truyền vào lõi; chính sách này cho phép một producer thêm metadata mà không thay đổi phép tính. Nếu hợp đồng cần từ chối trường lạ, thêm kiểm tra tên khóa và kiểm thử tương ứng, không trông chờ `TypedDict` làm thay lúc chạy.

Thư viện `json` có quy tắc giải mã, mã hóa riêng; annotation không thay đổi các quy tắc đó. Khi dùng luồng này trong dịch vụ thật, giới hạn kích thước request trước khi giải mã. Ví dụ bài học chỉ nhận fixture nhỏ, không minh họa tải dữ liệu tùy ý từ mạng. [Python: JSON encoder and decoder](https://docs.python.org/3.11/library/json.html).

### Tránh đường tắt làm mất kiểm chứng

Chống mẫu, **không dùng làm parser**:

```python
import json
from typing import cast

from quote_app.wire import QuoteRequestWire


def unsafe_decode(text: str) -> QuoteRequestWire:
    return cast(QuoteRequestWire, json.loads(text))
```

`cast` không kiểm tra khóa hoặc biến đổi `"3"` thành `3`; nó nói với checker hãy tin lời người viết. Ngay cả cách gán `request: QuoteRequestWire = json.loads(text)` cũng không phải xác thực nếu vế phải đi vào với kiểu `Any`. Chỉ dùng ép kiểu ở một ranh giới nhỏ có lý do xác minh độc lập, không dùng thay parser. [Đặc tả Python typing: `cast`](https://typing.python.org/en/latest/spec/directives.html#cast).

### Khóa có thể thiếu khác với giá trị có thể null

Đây là ví dụ schema bổ sung, **không thay đổi parser chính**:

```python
from typing import NotRequired, TypedDict


class RequestMetadata(TypedDict):
    source: str | None
    trace_id: NotRequired[str]
```

`source` phải có mặt nhưng được phép mang `None`. `trace_id` có thể vắng mặt; nếu có thì phải là chuỗi, không phải `None`. Cả hai điều kiện đều cần được validator thực tế bảo vệ ở đường nhận dữ liệu. Thêm `NotRequired` không tự cập nhật parser của ứng dụng. [Đặc tả TypedDict về required và non-required items](https://typing.python.org/en/latest/spec/typeddict.html#required-and-non-required-items).

## Ví dụ hoàn chỉnh: lắp ráp giao diện độc lập cách chạy

Kịch bản đầu-cuối dùng các file `domain.py`, `ports.py`, `service.py`, `memory.py`, `wire.py` ở trên và điểm vào `public.py` dưới đây. Đầu vào là chuỗi `{"sku":"NOTE-A5","quantity":3}` cùng fixture đơn giá `12_000` VND; đầu ra là JSON phiên bản 1 với tổng `36_000` VND. Toàn bộ tra cứu nằm trong bộ nhớ, không có thao tác đặt hàng hay kết nối ngoài.

**`quote_app/public.py`**:

```python
from quote_app.service import QuoteService
from quote_app.wire import quote_to_json, request_from_json


def quote_json(text: str, *, service: QuoteService) -> str:
    """Nhận/trả JSON; có thể phát sinh InvalidRequest hoặc UnknownSku."""
    request = request_from_json(text)
    quote = service.quote(request)
    return quote_to_json(quote)
```

Hàm này là điểm vào ổn định cho một chuỗi JSON. `QuoteService.quote` là giao diện cho các thành phần Python đã có yêu cầu miền. Chọn đúng tầng cho đúng người gọi, không bắt tác vụ nội bộ mã hóa JSON rồi giải mã trở lại chỉ để gọi cùng nghiệp vụ.

Ví dụ lắp ráp bằng fixture, không kết nối dịch vụ ngoài:

```python
from quote_app.domain import Sku, Vnd
from quote_app.memory import InMemoryCatalog
from quote_app.ports import Catalog
from quote_app.public import quote_json
from quote_app.service import QuoteService

catalog: Catalog = InMemoryCatalog(
    {
        Sku("NOTE-A5"): Vnd(12_000),
        Sku("GIFT-CARD"): Vnd(0),
    }
)
service = QuoteService(catalog)
response = quote_json('{"sku":"NOTE-A5","quantity":3}', service=service)
```

Kết quả mong đợi có nội dung tương đương JSON sau; khoảng trắng không phải hợp đồng nghiệp vụ:

```json
{
  "schema_version": 1,
  "sku": "NOTE-A5",
  "quantity": 3,
  "total_vnd": 36000
}
```

Dòng `catalog: Catalog = ...` là điểm kiểm tra tương thích cấu trúc rõ ràng. Nếu adapter đổi `price_of` sang trả `str`, checker có cơ hội chặn ngay trước khi adapter đi vào dịch vụ.

Khi đưa vào ứng dụng web, handler chuyển `InvalidRequest` sang phản hồi yêu cầu sai và `UnknownSku` sang phản hồi không có tài nguyên theo hợp đồng API đã chọn. CLI có thể chuyển chúng thành thông báo ngắn và mã thoát khác không. Worker có thể phân biệt lỗi dữ liệu không nên thử lại với lỗi hạ tầng có chính sách thử lại. Không đưa status HTTP vào `Quote`, không bắt mọi exception thành cùng một lỗi đầu vào.

Ba quyết định thiết kế cần giữ khi thay cách chạy:

1. **Tách parser khỏi dịch vụ:** `quote_json` nhận dữ liệu chưa kiểm chứng qua `request_from_json`, còn người gọi Python nội bộ dùng thẳng `QuoteService.quote`. Điều này vừa chặn dữ liệu sai tại cửa vào vừa tránh mã hóa JSON vòng quanh trong lõi.
2. **Lắp ráp qua port nhỏ:** `catalog: Catalog` kiểm tra tương thích của adapter tại một điểm rõ ràng. Thay nguồn giá không đòi sửa phép tính hoặc đưa kiểu ORM vào yêu cầu miền.
3. **Ánh xạ kết quả có chủ đích:** `to_wire` chỉ xuất bốn trường đã công bố và `Literal[1]` mô tả phiên bản. Thêm thuộc tính nội bộ vào `Quote` không tự làm lộ thuộc tính đó trong JSON.

Các nhánh đối chiếu cùng fixture, không phải kết quả đã chạy:

| Đầu vào | Kết quả mong đợi | Vì sao |
|---|---|---|
| `{"sku":"GIFT-CARD","quantity":2}` | JSON có `total_vnd: 0` | `0` là đơn giá hợp lệ, không phải `None` |
| `{"sku":"UNKNOWN","quantity":1}` | `UnknownSku` | Tra cứu không thấy mã; không sinh báo giá giả với giá 0 |
| `{"sku":"NOTE-A5","quantity":true}` | `InvalidRequest` | Boolean không được coi là số lượng nguyên hợp lệ |

## Kiểm thử hành vi và kiểm tra kiểu là hai cổng khác nhau

### Fixture và kiểm thử ngoại tuyến

**`tests/test_quote.py`**:

```python
import json
import unittest

from quote_app.domain import QuoteRequest, Sku, Vnd
from quote_app.memory import InMemoryCatalog
from quote_app.ports import Catalog
from quote_app.public import quote_json
from quote_app.service import QuoteService, UnknownSku
from quote_app.wire import InvalidRequest, parse_request, request_from_json


def make_service() -> QuoteService:
    catalog: Catalog = InMemoryCatalog(
        {
            Sku("NOTE-A5"): Vnd(12_000),
            Sku("GIFT-CARD"): Vnd(0),
        }
    )
    return QuoteService(catalog)


class QuoteTests(unittest.TestCase):
    def test_json_success(self) -> None:
        text = quote_json(
            '{"sku":" NOTE-A5 ","quantity":3}',
            service=make_service(),
        )
        actual: object = json.loads(text)
        self.assertEqual(
            actual,
            {
                "schema_version": 1,
                "sku": "NOTE-A5",
                "quantity": 3,
                "total_vnd": 36_000,
            },
        )

    def test_zero_price_is_not_missing(self) -> None:
        quote = make_service().quote(QuoteRequest(Sku("GIFT-CARD"), 2))
        self.assertEqual(quote.total_vnd, Vnd(0))

    def test_unknown_sku(self) -> None:
        with self.assertRaises(UnknownSku):
            make_service().quote(QuoteRequest(Sku("UNKNOWN"), 1))

    def test_reject_invalid_quantity(self) -> None:
        for quantity in (True, "3", 0, 101, None):
            with self.subTest(quantity=quantity):
                with self.assertRaises(InvalidRequest):
                    parse_request({"sku": "NOTE-A5", "quantity": quantity})

    def test_reject_non_object_or_missing_sku(self) -> None:
        for payload in ([], None, {"quantity": 3}):
            with self.subTest(payload=payload):
                with self.assertRaises(InvalidRequest):
                    parse_request(payload)

    def test_reject_broken_json(self) -> None:
        with self.assertRaises(InvalidRequest):
            request_from_json("{")

    def test_domain_quantity_guard(self) -> None:
        with self.assertRaises(ValueError):
            QuoteRequest(Sku("NOTE-A5"), 0)
```

Các kiểm thử trên không cần server, database, tài khoản hoặc thông tin khách hàng. Chúng kiểm tra phép tính, chuẩn hóa, giá bằng không, trường vắng mặt, kiểu sai và bất biến. Đây là kiểm thử hành vi mong đợi, không phải nhật ký khẳng định các ví dụ đã được chạy ở một môi trường cụ thể.

`Catalog` chỉ mô tả chữ ký. Một adapter trả đúng kiểu nhưng luôn trả `Vnd(1)` vẫn có thể được checker chấp nhận. Khi bổ sung adapter thật, dùng lại các ca hợp đồng: mã có tồn tại, mã không tồn tại, giá bằng không, giá sai đơn vị hoặc giá không hợp lệ và lỗi hạ tầng không bị biến thành `None`. Kiểm thử riêng từng adapter bổ sung vào, không lấy kết quả của adapter bộ nhớ để kết luận adapter cơ sở dữ liệu đúng.

### Cổng kiểm tra tĩnh

Phần cấu hình sau là **cấu hình mypy**, không phải toàn bộ thông tin đóng gói của `pyproject.toml`:

```toml
[tool.mypy]
python_version = "3.11"
files = ["quote_app", "tests"]
strict = true
warn_unreachable = true
show_error_codes = true
```

`python_version` chọn phiên bản Python đích để phân tích, không cài hoặc đổi interpreter. `files` chọn phạm vi kiểm tra khi không truyền danh sách file qua dòng lệnh. Dùng cùng cấu hình ở máy phát triển và CI để tránh việc IDE kiểm tra một phạm vi còn CI kiểm tra phạm vi khác. [Mypy: configuration file](https://mypy.readthedocs.io/en/stable/config_file.html).

Trong môi trường phát triển đã có mypy và phụ thuộc được khóa phiên bản, người học có thể thực hiện hai cổng độc lập từ thư mục dự án:

```bash
python -m mypy --config-file pyproject.toml
python -m unittest discover -s tests
```

Đây là lệnh hướng dẫn cho người học, không phải kết quả thực thi trong tài liệu. Đầu ra mong đợi về mặt kiểm tra là: các file hợp lệ không có lỗi kiểu và các kiểm thử hành vi thành công. Không ghép các đoạn cố ý sai bên dưới vào bộ mã đạt yêu cầu.

`strict` là nhóm tùy chọn của mypy, không phải chuẩn ngôn ngữ Python và không có nghĩa cấm mọi `Any`. Tập tùy chọn có thể thay đổi theo phiên bản công cụ; `warn_unreachable` được bật riêng trong cấu hình trên. Khóa phiên bản checker cùng phụ thuộc phát triển và xem lại thay đổi khi nâng cấp. [Mypy: command line và strictness flags](https://mypy.readthedocs.io/en/stable/command_line.html#miscellaneous-strictness-flags).

### Các lỗi nên thử ở dạng kiểm tra âm

Bảng này mô tả lỗi tĩnh dự kiến, không cam kết nguyên văn thông báo của một phiên bản checker:

| Thay đổi cố ý sai | Hợp đồng bị vi phạm |
|---|---|
| `QuoteRequest(sku="NOTE-A5", quantity=3)` | Chuỗi thường không phải giá trị đã được gắn kiểu `Sku` |
| `calculate_quote(request, unit_price=12_000)` | Cần `Vnd`, không phải số nguyên chưa chỉ rõ đơn vị |
| `calculate_quote(request, unit_price="12000")` | Đơn giá không phải chuỗi |
| `price_of(...) -> str` trong adapter rồi truyền cho `QuoteService` | Không đáp ứng `Catalog` |
| Bỏ nhánh `is None`, nhân trực tiếp kết quả tra cứu | Kết quả có thể là `None` |
| Viết khóa `total_vdn` thay `total_vnd` trong `to_wire` | Sai schema `QuoteResponseWire` |

Ngược lại, `QuoteRequest(Sku("NOTE-A5"), -2)` có thể không có lỗi tĩnh vì `-2` vẫn là `int`. Quy tắc này phải bị chặn khi chạy. `Vnd(12)` trong khi người viết định nhập `12_000` cũng không phải điều checker có thể suy ra từ đơn vị đã khai báo.

Có thể kiểm tra kiểu suy luận tại các điểm nối bằng đoạn bổ sung sau:

```python
from typing import assert_type

from quote_app.domain import Quote, QuoteRequest, Vnd
from quote_app.ports import Catalog
from quote_app.service import QuoteService


def inspect_contract(catalog: Catalog, request: QuoteRequest) -> None:
    assert_type(catalog.price_of(request.sku), Vnd | None)
    assert_type(QuoteService(catalog).quote(request), Quote)
```

`assert_type` phục vụ checker, không phải một kiểm thử kiểm tra kiểu của giá trị lúc chạy. Nó không thay cho các assertion về tổng tiền hoặc exception trong bộ kiểm thử. [Đặc tả Python typing: `assert_type`](https://typing.python.org/en/latest/spec/directives.html#assert-type).

## Duy trì hợp đồng khi tích hợp và phát hành ứng dụng

### API công khai cần ổn định hơn chi tiết nội bộ

Xem type hint công khai như một phần của giao diện mà người dùng Python dựa vào:

- Đổi đầu vào từ `Mapping` sang `dict` có thể thu hẹp các đối tượng được nhận, dù phần thân hàm vẫn hoạt động với dữ liệu thử nghiệm cũ.
- Đổi `Quote` thành `Quote | None` buộc người gọi xử lý nhánh mới. Không âm thầm thêm `None` để né một exception chưa được thiết kế.
- Đổi tham số keyword-only, tên keyword hoặc kiểu trả về của port có thể làm hỏng adapter và người gọi.
- Đổi tên trường JSON không được giải quyết chỉ bằng cách đổi tên thuộc tính dataclass. Schema bên ngoài có nhịp tiến hóa riêng.
- Chuyển từ `int` sang `Decimal`, đổi đơn vị hoặc hỗ trợ nhiều tiền tệ là thay đổi mô hình dữ liệu, cần mapper và kiểm thử tương ứng; không chỉ thay annotation.

`schema_version: Literal[1]` trong ví dụ giúp mã tạo phản hồi không vô tình phát ra phiên bản khác. Nó không tự tổ chức việc nâng cấp schema. Khi có phiên bản mới, cần quyết định producer phát gì, consumer còn chấp nhận gì, adapter nào chịu trách nhiệm chuyển đổi và bao giờ kết thúc tương thích cũ. `Literal` cũng không xác thực một thông điệp bên ngoài chưa được parse.

### Async không chỉ là đổi tên hàm

Nếu port thực sự thực hiện I/O bất đồng bộ, có thể định nghĩa giao diện riêng:

```python
from typing import Protocol

from quote_app.domain import Sku, Vnd


class AsyncCatalog(Protocol):
    async def price_of(self, sku: Sku, /) -> Vnd | None:
        ...
```

Đây là **phác thảo mở rộng**, không thay thế `Catalog` đồng bộ trong ví dụ. Với `async def`, annotation sau `->` mô tả giá trị nhận được sau khi `await`; lời gọi tạo đối tượng coroutine. Dịch vụ dùng port này phải có luồng `await` phù hợp, không truyền nó vào `QuoteService` đồng bộ hiện tại. [Đặc tả Python typing: annotating generator functions and coroutines](https://typing.python.org/en/latest/spec/annotations.html#annotating-generator-functions-and-coroutines).

Một handler ASGI có annotation đúng vẫn có thể bị chặn nếu gọi driver đồng bộ chậm ngay trên event loop. Type hint kiểm tra tính tương thích của luồng giá trị, không chứng minh đặc tính không chặn, timeout, khả năng hủy hoặc an toàn đồng thời. Cần xem thiết kế I/O và kiểm thử tích hợp riêng.

### Đóng gói phải mang theo thông tin kiểu

Khi phát hành một package cho ứng dụng Python khác sử dụng, annotation trong source chưa đủ để kết luận người cài đặt nhìn thấy kiểu. Với package chứa inline type hint, dùng marker `py.typed` theo quy tắc phân phối thông tin kiểu và bảo đảm marker thật sự có trong artifact đã build. Stub `.pyi` là lựa chọn khác khi tách thông tin kiểu khỏi triển khai. Kiểm tra với một consumer mẫu dùng package đã cài, không chỉ import trực tiếp source tree. [Đặc tả Python typing: distributing type information](https://typing.python.org/en/latest/spec/distributing.html).

Đối với ứng dụng web hoặc CLI không phát hành thư viện công khai, vẫn cần kiểm tra kiểu của mã nguồn trong quy trình build. Không đưa mypy vào vòng xử lý mỗi request; đây là một công cụ trong quá trình phát triển và kiểm tra trước phát hành.

## Đưa type hint vào một ứng dụng hiện hữu

Không cần bắt đầu bằng việc chú thích toàn bộ codebase hoặc thêm generic vào mọi helper. Một trình tự có ích:

1. Chọn một luồng nghiệp vụ có đầu vào và đầu ra rõ, chẳng hạn tạo báo giá. Liệt kê các nguồn dữ liệu động trước khi sửa annotation.
2. Viết kiểu yêu cầu và kết quả miền. Ghi rõ đơn vị, trường bắt buộc, trường vắng mặt, giá trị mặc định và lỗi có ý nghĩa.
3. Chú thích các hàm lõi, bảo vệ bất biến, thêm kiểm thử cho các giá trị biên.
4. Đặt port ở phía dịch vụ cần dùng, rồi chuyển adapter sang đáp ứng port. Không tạo một port khổng lồ bao trùm toàn bộ driver.
5. Thêm parser và mapper ở đường vào/ra. Giữ `Any` do thư viện hoặc SDK cung cấp ở ranh giới nhỏ; không để nó trở thành kiểu trả về công khai của miền.
6. Mở phạm vi checker từ lõi sang dịch vụ, adapter và kiểm thử. Ghi cụ thể phần chưa được kiểm tra, thay vì gọi toàn bộ ứng dụng là “đã có kiểu”.
7. Chỉ bỏ qua lỗi tại đúng điểm có lý do và kế hoạch xử lý. Không bật bỏ qua import toàn cục để có một báo cáo xanh nhưng mất kiểu của mọi thư viện.
8. Khi thay đổi schema hoặc adapter, chạy cả cổng kiểu lẫn kiểm thử hành vi; khi phát hành package, kiểm tra thêm phía consumer.

Annotation sai làm người đọc và công cụ tin vào hợp đồng không tồn tại. Khi checker báo lỗi, trước hết hỏi hợp đồng đang sai, triển khai đang sai hay thông tin kiểu của phụ thuộc đang thiếu. Đừng bắt đầu bằng `cast`, `Any` hoặc `# type: ignore`.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Nhận `Any` ở `QuoteService.quote` hoặc trả thẳng kết quả `json.loads` | Kiểu động đi xuyên lõi; checker bỏ qua nhiều thao tác sai | Nhận `object` ở parser, thu hẹp từng trường rồi tạo `QuoteRequest`; giữ chữ ký dịch vụ nhận kiểu miền |
| Dùng `cast(QuoteRequestWire, payload)` để xác thực JSON | `cast` không kiểm tra khóa hoặc giá trị khi chạy; chuỗi số có thể lọt qua | Thay ép kiểu bằng `parse_request`; bổ sung ca thiếu khóa, `null`, chuỗi và boolean |
| Viết `if not unit_price` khi tra cứu | Giá 0 bị hiểu nhầm là thiếu hàng, làm sai báo giá thiệp | Dùng `if unit_price is None`; giữ ca `GIFT-CARD` cho tổng 0 |
| Tin rằng `NewType` hoặc dataclass chặn số âm | Annotation không thực thi bất biến; dữ liệu đúng kiểu vẫn sai nghiệp vụ | Kiểm tra khoảng 1..100 trong yêu cầu, giá nguyên không âm trong bộ bảo vệ và adapter; thử cả hai đầu biên |
| Trả ORM model hoặc chuỗi `"12000"` từ `price_of` | Port bị lệ thuộc driver hoặc sai đơn vị/kiểu; thay adapter kéo theo sửa lõi | Chuyển đổi và xác thực tại adapter, trả đúng `Vnd \| None`, gán adapter vào biến `Catalog` |
| Bắt mọi lỗi đọc kho rồi trả `None` | Mất phân biệt không có mã với lỗi nguồn; người gọi không biết có nên thử lại | Dành `None` cho mã không tồn tại; để lỗi dữ liệu/hạ tầng đi theo loại lỗi riêng và kiểm thử riêng nhánh này |

## Bài thực hành

Các bài dùng fixture ngoại tuyến, không cần server hoặc cơ sở dữ liệu. Có thể giải bằng đọc mã và lập bảng kết quả; các lệnh kiểm tra trong bài không phải yêu cầu thực thi tại đây.

### Bài 1 — Tổng hợp kiểu miền

Cho hai kết quả `Quote(Sku("NOTE-A5"), 2, Vnd(24_000))` và `Quote(Sku("GIFT-CARD"), 1, Vnd(0))`. Viết `sum_quotes` nhận một `Sequence[Quote]` chỉ đọc và trả `Vnd`, không sửa đầu vào hoặc truy cập I/O. Đầu ra cần nêu tổng cho hai kết quả trên và cho sequence rỗng, đồng thời chỉ rõ vì sao `-> int` chưa diễn đạt đủ hợp đồng đơn vị.

### Bài 2 — Phân loại dữ liệu tại cửa vào

Với parser chính, xét độc lập năm payload: `{"sku":" NOTE-A5 ","quantity":1}`, `{"sku":"NOTE-A5","quantity":true}`, `{"sku":"NOTE-A5","quantity":"2"}`, `{"sku":"NOTE-A5","quantity":101}` và `{"sku":"GIFT-CARD","quantity":2,"source":"fixture"}`. Đây là JSON; `true` ứng với `True` sau giải mã. Lập bảng đầu ra `QuoteRequest` hoặc `InvalidRequest`, ghi giá trị sau chuẩn hóa và điều kiện chặn từng ca. Không ép chuỗi thành số và không đổi chính sách bỏ qua trường phụ.

### Bài 3 — Schema công khai cho worker

Một worker cần xuất sự kiện từ `Quote(Sku("NOTE-A5"), 2, Vnd(24_000))`. Định nghĩa `QuoteEvent` bằng `TypedDict` với ba khóa bắt buộc: `schema_version: Literal[1]`, `event_type: Literal["quote.created"]`, `data: QuoteResponseWire`. Viết `to_event(quote: Quote) -> QuoteEvent`, tái sử dụng `to_wire` và đưa ra dictionary đầu ra đầy đủ. Không dùng `__dict__`, không đưa HTTP status vào miền, không sửa schema phản hồi JSON hiện tại. Giải thích vì sao kiểu sự kiện không xác thực thông điệp nhận từ bên ngoài.

### Bài 4 — Thêm adapter hàng dữ liệu mà không làm đổi lõi

**Đề bài**

Tạo một adapter đọc từ các hàng dữ liệu giả dưới đây, không kết nối cơ sở dữ liệu thật và không sửa `Catalog`, `QuoteService` hoặc `calculate_quote`:

```python
ROW_FIXTURES: tuple[dict[str, object], ...] = (
    {"sku": "NOTE-A5", "price_vnd": 12_000},
    {"sku": "GIFT-CARD", "price_vnd": 0},
)
```

Yêu cầu:

- Đầu vào của mapper là `object` hoặc một giao diện hàng có giá trị `object`, không phải `Any`.
- Kiểm tra hình dạng và kiểu nguyên thủy, từ chối giá âm, giá boolean và chuỗi giá `"12000"`; không chuyển đổi ngầm chuỗi thành số.
- Mã hàng sau chuẩn hóa phải khác rỗng. Quy định rõ cách xử lý hai hàng trùng mã; trong bài tập này phải báo lỗi, không ghi đè âm thầm.
- Sau khi nạp thành công, adapter trả `Vnd | None` theo đúng port. Không thấy mã trả `None`; dữ liệu nguồn hỏng phải được phát hiện riêng.
- Giữ toàn bộ dữ liệu trong bộ nhớ. Không thêm driver, tài khoản, endpoint hoặc thông tin thật.
- Dùng cùng ca báo giá `NOTE-A5`, số lượng 3 và `GIFT-CARD`, số lượng 2. Bổ sung ca nguồn hỏng và mã không tồn tại.

Trước khi xem phần tự đối chiếu, viết ra điểm nào do checker bảo vệ và điểm nào chỉ kiểm tra được lúc chạy. Thêm một phiên bản cố ý sai trả `str` ở `price_of` để quan sát ý nghĩa của điểm gán có kiểu `Catalog`; không giữ phiên bản sai trong mã hợp lệ.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Một cách tổng hợp giữ nguyên đơn vị:

```python
from collections.abc import Sequence

from quote_app.domain import Quote, Vnd


def sum_quotes(quotes: Sequence[Quote]) -> Vnd:
    return Vnd(sum(quote.total_vnd for quote in quotes))
```

Tổng hai kết quả là `Vnd(24_000)`; sequence rỗng cho `Vnd(0)` vì `sum` dùng giá trị khởi đầu 0. `Sequence` chỉ đòi quyền đọc, còn `Vnd` giữ ý nghĩa đơn vị cho người gọi và checker; một `int` thông thường không phân biệt được tiền với số lượng. Hàm giả định nhận các `Quote` miền hợp lệ, không thay parser dữ liệu ngoài.

**Bài 2.** Bảng phân loại:

| Ca theo thứ tự đề | Đầu ra | Giải thích |
|---|---|---|
| 1 | `QuoteRequest(Sku("NOTE-A5"), 1)` | Chuỗi mã được bỏ khoảng trắng; số lượng ở biên dưới hợp lệ |
| 2 | `InvalidRequest` | Parser loại boolean dù `bool` là lớp con của `int` |
| 3 | `InvalidRequest` | `"2"` là chuỗi; không chuyển kiểu ngầm |
| 4 | `InvalidRequest` | `QuoteRequest` chặn 101 ngoài khoảng, parser chuyển lỗi miền thành lỗi yêu cầu |
| 5 | `QuoteRequest(Sku("GIFT-CARD"), 2)` | Trường `source` bị bỏ qua có chủ đích; parser không tra cứu giá |

**Bài 3.** Mapper chỉ dựng schema sự kiện, không đổi lõi:

```python
from typing import Literal, TypedDict

from quote_app.domain import Quote
from quote_app.wire import QuoteResponseWire, to_wire


class QuoteEvent(TypedDict):
    schema_version: Literal[1]
    event_type: Literal["quote.created"]
    data: QuoteResponseWire


def to_event(quote: Quote) -> QuoteEvent:
    return {
        "schema_version": 1,
        "event_type": "quote.created",
        "data": to_wire(quote),
    }
```

Đầu ra đầy đủ:

```json
{
  "schema_version": 1,
  "event_type": "quote.created",
  "data": {
    "schema_version": 1,
    "sku": "NOTE-A5",
    "quantity": 2,
    "total_vnd": 24000
  }
}
```

Mapper dùng schema phản hồi có sẵn nên không làm lộ trường nội bộ mới. `TypedDict` và `Literal` hỗ trợ kiểm tra mã tạo sự kiện; consumer vẫn phải xác thực hình dạng và giá trị của dữ liệu nhận về vì annotation không thực thi validator.

**Bài 4 — Tự đối chiếu sau khi làm.** Một triển khai tham khảo cho adapter:

```python
from collections.abc import Iterable

from quote_app.domain import Sku, Vnd


class InvalidCatalogData(ValueError):
    pass


def parse_price_row(row: object) -> tuple[Sku, Vnd]:
    if not isinstance(row, dict):
        raise InvalidCatalogData("hàng phải là dictionary")
    raw_sku: object = row.get("sku")
    raw_price: object = row.get("price_vnd")
    if not isinstance(raw_sku, str) or not raw_sku.strip():
        raise InvalidCatalogData("sku phải là chuỗi khác rỗng")
    if (
        not isinstance(raw_price, int)
        or isinstance(raw_price, bool)
        or raw_price < 0
    ):
        raise InvalidCatalogData("price_vnd phải là số nguyên không âm")
    return Sku(raw_sku.strip()), Vnd(raw_price)


class RowCatalog:
    def __init__(self, rows: Iterable[object]) -> None:
        self._prices: dict[Sku, Vnd] = {}
        for row in rows:
            sku, price = parse_price_row(row)
            if sku in self._prices:
                raise InvalidCatalogData("sku bị trùng sau chuẩn hóa")
            self._prices[sku] = price

    def price_of(self, sku: Sku, /) -> Vnd | None:
        return self._prices.get(sku)
```

Tại nơi lắp ráp, dùng `catalog: Catalog = RowCatalog(ROW_FIXTURES)` rồi truyền vào `QuoteService`. Việc nạp dừng ngay khi hàng sai hoặc mã trùng; không có adapter nạp thành công một phần được trả cho người gọi. Bộ dữ liệu hai hàng `NOTE-A5` và ` NOTE-A5 ` phải bị từ chối sau chuẩn hóa, kể cả khi hai giá giống nhau.

Một lời giải đạt mục tiêu phải cho thấy:

- Luồng hợp lệ tạo tổng **36.000 VND** cho ba sổ tay, và **0 VND** cho hai thiệp; giá không không bị coi là thiếu hàng.
- Hàng có `price_vnd=True`, `price_vnd=-1` hoặc `price_vnd="12000"` bị từ chối trước khi trở thành dữ liệu mà dịch vụ tin dùng.
- Hai mã giống nhau sau chuẩn hóa bị từ chối trong giai đoạn nạp fixture, không phụ thuộc thứ tự ghi đè của dictionary.
- Các hàm nghiệp vụ không import kiểu hàng, JSON, framework hoặc chi tiết lưu trữ.
- Adapter hợp lệ được gán cho `Catalog` mà không cần ép kiểu; adapter trả `str` bị checker chỉ ra là không tương thích.
- Kiểm thử kiểm tra cả giá trị và nhánh lỗi; báo cáo không có lỗi kiểu không được dùng thay cho bằng chứng hành vi.

Không đánh giá bằng số lượng annotation. Đánh giá bằng việc một thay đổi sai có bị chặn ở đúng ranh giới, một thay đổi adapter có buộc sửa lõi hay không và người gọi có hiểu hợp đồng qua chữ ký cùng tài liệu lỗi hay không.

</details>

## Câu hỏi tự kiểm tra

1. `Any` và `object` khác nhau thế nào khi đọc một trường từ dữ liệu chưa tin cậy?
2. Vì sao `NewType("Vnd", int)` hữu ích hơn alias `Vnd = int` nhưng vẫn không chặn được giá âm?
3. Một adapter đáp ứng `Catalog` có chắc trả đúng đơn giá theo nghiệp vụ không? Cần bằng chứng nào ngoài checker?
4. Trong `RequestMetadata`, `source: str | None` khác `trace_id: NotRequired[str]` ở điểm nào?
5. Khi chuyển port sang `async def price_of(...) -> Vnd | None`, annotation trả về mô tả giá trị nào và tại sao không cắm trực tiếp vào `QuoteService` hiện tại?
6. Vì sao kiểm tra kiểu thành công trong source tree chưa đủ kết luận người cài package nhận được thông tin kiểu?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. `Any` cho phép thao tác mà không buộc chứng minh hình dạng nên lỗi có thể đi xuyên nhiều lớp. `object` yêu cầu thu hẹp bằng kiểm tra kiểu trước khi đọc khóa hoặc gọi phương thức chuyên biệt; cách này làm ranh giới kiểm chứng xuất hiện rõ trong mã.
2. `NewType` tạo sự phân biệt tĩnh giữa tiền và số nguyên khác; alias chỉ đổi tên cùng một kiểu. Cả hai không tự thực thi điều kiện không âm, vì vậy vẫn cần bộ bảo vệ giá trị khi chạy.
3. Không. Adapter luôn trả `Vnd(1)` vẫn có thể đúng chữ ký nhưng sai giá; cần các ca kiểm thử hợp đồng với fixture có giá đã biết, giá 0, mã vắng mặt và lỗi nguồn để kiểm tra hành vi.
4. `source` bắt buộc có khóa nhưng chấp nhận `None`; `trace_id` được phép vắng khóa nhưng nếu có phải là chuỗi. Hai chiều này độc lập và phải được bảo vệ riêng bởi parser thực tế.
5. `Vnd | None` là giá trị nhận sau `await`, còn lời gọi hàm tạo coroutine. Dịch vụ đồng bộ chưa `await` nên không nhận được đơn giá như port hiện tại; phải thiết kế luồng bất đồng bộ tương ứng chứ không chỉ đổi annotation.
6. Artifact có thể thiếu marker `py.typed` hoặc file thông tin kiểu dù source có annotation. Cần kiểm tra nội dung package và một consumer dùng bản đã cài để phát hiện sai sót phân phối mà kiểm tra source không thấy.

</details>

## Checklist trước khi xuất bản

- [ ] Tham số, kiểu trả về và thuộc tính của lõi, dịch vụ công khai, parser và mapper đều có hợp đồng kiểu rõ; không để `Any` thành giao diện miền.
- [ ] `Sku` và `Vnd` được dùng đúng vị trí, tài liệu ghi đơn vị VND và không chuyển đổi ngầm chuỗi giá hoặc đơn vị.
- [ ] Parser kiểm tra object, khóa cần thiết, chuỗi mã, kiểu số lượng và loại boolean trước khi tạo yêu cầu miền.
- [ ] Các ca số lượng 1, 100 được chấp nhận; 0, 101, mã rỗng sau chuẩn hóa và JSON hỏng bị từ chối theo đúng loại lỗi.
- [ ] Port chỉ trả `None` cho mã không tồn tại; giá 0 hợp lệ và lỗi nguồn không bị đổi thành không tìm thấy.
- [ ] Mỗi adapter được nối vào biến hoặc tham số có kiểu `Catalog`; không cần `cast` hay bỏ qua lỗi để lắp ráp adapter hợp lệ.
- [ ] Schema đầu ra có đúng tên khóa, kiểu trường và phiên bản; mapper không xuất toàn bộ thuộc tính nội bộ.
- [ ] Kiểm thử hành vi dùng fixture ngoại tuyến, kiểm tra tổng tiền, giá 0, mã vắng mặt và các nhánh dữ liệu sai của từng adapter.
- [ ] Cổng checker và cổng kiểm thử hành vi có phạm vi rõ, dùng cùng cấu hình ở máy phát triển và CI; ghi nhận kết quả thực tế riêng, không coi đầu ra mong đợi là bằng chứng đã chạy.
- [ ] Nếu phát hành package cho consumer Python, artifact chứa thông tin kiểu cần thiết và có bước kiểm tra consumer dùng bản đã cài, không chỉ source tree.

## Kết luận

Type hint đem lại giá trị khi nó nối được đường đi của dữ liệu: dữ liệu ngoài được kiểm tra, giá trị miền có tên và đơn vị, dịch vụ nhận phụ thuộc qua port nhỏ, kết quả được ánh xạ ra schema công khai rõ ràng. Không để kiểu framework và `Any` đi xuyên vào lõi; cũng không bắt checker gánh trách nhiệm xác thực dữ liệu hoặc chứng minh tính đúng nghiệp vụ.

Với ứng dụng Python từ CLI đến web và tác vụ nền, mục tiêu không phải “mọi dòng đều có kiểu”, mà là **mọi ranh giới quan trọng đều có hợp đồng kiểm tra được, và các giả định khi chạy có kiểm thử bảo vệ**.

## Tài liệu tham khảo

- [Python 3.11 — typing](https://docs.python.org/3.11/library/typing.html): Tra cứu `NewType`, `Literal`, `NotRequired`, `assert_type` và giới hạn xác thực khi chạy của type hint.
- [Python 3.11 — dataclasses](https://docs.python.org/3.11/library/dataclasses.html): Tra cứu trường dữ liệu, `__post_init__` và giới hạn của `frozen=True` khi thiết kế mô hình miền.
- [Python typing specification — Protocols](https://typing.python.org/en/latest/spec/protocol.html): Đối chiếu tương thích cấu trúc, chữ ký phương thức và port giữa dịch vụ với adapter.
- [Python typing specification — Typed dictionaries](https://typing.python.org/en/latest/spec/typeddict.html): Tra cứu schema dictionary, khóa bắt buộc và khóa có thể thiếu cho dữ liệu trao đổi.
- [Python typing specification — Distributing type information](https://typing.python.org/en/latest/spec/distributing.html): Tra cứu marker `py.typed`, stub và cách phân phối thông tin kiểu cho consumer.
- [Mypy — Configuration file](https://mypy.readthedocs.io/en/stable/config_file.html): Tra cứu phạm vi file, phiên bản Python đích và các tùy chọn cổng kiểm tra kiểu trong dự án ứng dụng.
