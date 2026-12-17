# Kiểm chứng hành vi công khai của lõi nghiệp vụ bằng trường hợp thành công, lỗi, biên và hồi quy khi tái cấu trúc

> **Trọng tâm bài học:** Kiểm chứng kết quả và lỗi công khai của lõi nghiệp vụ bằng các ca thành công, lỗi, biên và hồi quy có đáp án xác định. **Nguyên tắc cốt lõi:** Giữ kiểm thử bám vào hợp đồng mà người gọi quan sát được, không khóa tên helper hay thứ tự xử lý nội bộ khi tái cấu trúc.

## Mục tiêu học tập

- Phân biệt hợp đồng công khai của lõi nghiệp vụ với chi tiết triển khai và hợp đồng của adapter CLI/API.
- Thiết kế dữ kiện ngoại tuyến cho các nhánh thành công, đầu vào lỗi và hai phía của từng giới hạn.
- Viết kiểm thử `pytest` xác minh đủ các trường tiền, kiểu lỗi và mã lỗi đã cam kết.
- Chọn ca hồi quy có thể phát hiện sai cơ sở tính ngưỡng giao hàng và giải thích giới hạn của bất biến.
- Đánh giá việc tái cấu trúc bằng hành vi giữ nguyên, không bằng tên hoặc số lần gọi hàm riêng tư.

Một ứng dụng Python có thể cung cấp cùng một nghiệp vụ qua lệnh CLI, API web và tác vụ nền. Nếu quy tắc tính tiền được kiểm tra chỉ bằng cách gọi một endpoint, mỗi lần kiểm thử phải đi qua nhiều thành phần không liên quan. Ngược lại, nếu bài kiểm thử chỉ kiểm tra các hàm nội bộ, một lần tách hàm cũng có thể làm cả bộ kiểm thử hỏng dù người dùng không thấy thay đổi nào.

Mục tiêu là kiểm chứng **hành vi công khai của lõi nghiệp vụ**: với đầu vào hợp lệ, hệ thống trả kết quả gì; với đầu vào không hợp lệ, nó từ chối theo hợp đồng nào. Các kiểm thử đó phải phát hiện được thay đổi sai trong quy tắc kinh doanh nhưng không cản trở việc tổ chức lại mã bên trong.

Bài này dùng một bộ tính báo giá thuần Python, hoàn toàn ngoại tuyến. Không cần cơ sở dữ liệu, API bên ngoài, worker nền hay máy chủ WSGI/ASGI. Các đoạn lệnh được cung cấp để người học dùng trong môi trường kiểm thử của mình, không phải kết quả đã chạy sẵn.

## 1. Chọn đúng ranh giới công khai để kiểm thử

Ranh giới công khai không nhất thiết là HTTP endpoint. Với lõi nghiệp vụ, đó có thể là hàm, phương thức hoặc dịch vụ mà các phần khác của ứng dụng được phép gọi.

```mermaid
flowchart TD
    A["CLI, API hoặc tác vụ nền"] --> B["Chuyển dữ liệu sang kiểu của nghiệp vụ"]
    B --> C["Điểm vào công khai quote_order"]
    C --> D{"Đầu vào đúng hợp đồng?"}
    D -->|Không| E["InvalidOrder với mã lỗi công khai"]
    D -->|Có| F["Tính tiền hàng, giảm giá và giao hàng"]
    F --> G["Quote với bốn trường tiền"]
    E --> H["Kiểm thử đối chiếu hành vi với hợp đồng"]
    G --> H
```

Trong bài này:

- `quote_order` là điểm vào công khai.
- `Quote` là kết quả công khai với bốn trường tiền có tên rõ ràng.
- `InvalidOrder` và thuộc tính `code` là hợp đồng lỗi công khai.
- Cách viết câu lệnh `if`, tên biến cục bộ, số hàm trợ giúp và thứ tự gọi các hàm trợ giúp không thuộc hợp đồng.

Ví dụ, đổi một biểu thức dài thành hai hàm `_discount_vnd` và `_shipping_vnd` là tái cấu trúc nếu kết quả và lỗi công khai không đổi. Đổi ngưỡng miễn phí giao hàng từ một triệu xuống chín trăm nghìn là thay đổi nghiệp vụ, không phải tái cấu trúc.

Một kiểm thử tốt nên có lý do thất bại mà người phụ trách nghiệp vụ hiểu được: “đơn thành viên đủ ngưỡng vẫn bị tính phí giao hàng”, thay vì “hàm riêng tư không còn được gọi đúng một lần”.

## 2. Hợp đồng nghiệp vụ của ví dụ

Giả sử một cửa hàng cần báo giá cho đơn có **một loại sản phẩm**, gồm đơn giá và số lượng. Đơn giá đã được lớp gọi lấy từ danh mục đáng tin cậy; ví dụ không cho phép khách tự quyết định giá mua. Việc xác thực quyền truy cập hay tra giá trong cơ sở dữ liệu nằm ngoài phạm vi bộ tính này.

### 2.1. Đầu vào và đầu ra

| Thành phần | Hợp đồng |
|---|---|
| `unit_price_vnd` | Số nguyên Python, từ `1` đến `10_000_000` đồng, bao gồm hai đầu |
| `quantity` | Số nguyên Python, từ `1` đến `100`, bao gồm hai đầu |
| `member` | Giá trị `bool`; mặc định là `False` |
| Tiền | Số nguyên đồng Việt Nam; không nhận số thực hay chuỗi để tự chuyển kiểu |
| Kết quả | `Quote(subtotal_vnd, discount_vnd, shipping_vnd, total_vnd)` |
| Lỗi đơn giá | `InvalidOrder` có `code == "INVALID_PRICE"` |
| Lỗi số lượng | `InvalidOrder` có `code == "INVALID_QUANTITY"` |
| Lỗi tư cách thành viên | `InvalidOrder` có `code == "INVALID_MEMBER"` |

Trong Python, `bool` là lớp con của `int`. Tuy nhiên, hợp đồng này **không** coi `True` là một đồng hay một sản phẩm. Vì vậy, kiểm tra kiểu số nguyên phải loại trừ giá trị boolean.

Mỗi mã lỗi ở trên được cam kết khi trường tương ứng là trường sai duy nhất. Nếu nhiều trường cùng sai, hợp đồng không cam kết lỗi nào được báo trước. Không nên khóa một thứ tự xác thực chưa có yêu cầu nghiệp vụ vào bộ kiểm thử.

### 2.2. Quy tắc tính báo giá

1. Tiền hàng trước giảm giá: `subtotal_vnd = unit_price_vnd * quantity`.
2. Thành viên được giảm 10% nếu tiền hàng **từ 500.000 đồng trở lên**.
3. Tiền giảm giá được làm tròn xuống đến đồng nguyên. Ví dụ, 10% của 500.009 đồng là 50.000,9 đồng, nhưng khoản giảm được áp dụng là 50.000 đồng.
4. Miễn phí giao hàng nếu tiền hàng **trước giảm giá từ 1.000.000 đồng trở lên**. Các đơn còn lại chịu phí 30.000 đồng.
5. Thành tiền: tiền hàng trừ tiền giảm giá cộng phí giao hàng.

Cần phân biệt hai cơ sở tính: điều kiện miễn phí giao hàng dùng tiền hàng trước giảm giá, không dùng số còn lại sau giảm giá.

| Đơn giá × số lượng | Thành viên | Tiền hàng | Giảm giá | Giao hàng | Thành tiền |
|---|---:|---:|---:|---:|---:|
| 100.000 × 2 | Không | 200.000 | 0 | 30.000 | 230.000 |
| 200.000 × 3 | Có | 600.000 | 60.000 | 30.000 | 570.000 |
| 500.000 × 2 | Không | 1.000.000 | 0 | 0 | 1.000.000 |
| 500.000 × 2 | Có | 1.000.000 | 100.000 | 0 | 900.000 |
| 500.009 × 1 | Có | 500.009 | 50.000 | 30.000 | 480.009 |

Những con số trong bảng là kết quả kỳ vọng độc lập để đối chiếu. Không lấy đầu ra của chính hàm đang kiểm thử rồi chép lại thành đáp án mà không kiểm tra theo quy tắc.

## 3. Sản phẩm mẫu: lõi báo giá có thể kiểm thử độc lập

Kịch bản đầu-cuối: adapter đã lấy giá tin cậy `500_000` đồng, nhận số lượng `2` và tư cách thành viên `True`, rồi chuyển ba giá trị Python này cho lõi. Người gọi cần nhận báo giá đủ bốn khoản tiền; nếu số lượng bị đổi thành `101`, lõi phải từ chối bằng mã lỗi số lượng thay vì tạo báo giá. Toàn bộ dữ kiện mẫu nằm trong mã, không lấy từ dịch vụ thật.

Cấu trúc nhỏ nhất cho ví dụ:

```text
project/
├── pricing.py
└── tests/
    └── test_pricing.py
```

Nội dung `pricing.py`:

```python
from dataclasses import dataclass


class InvalidOrder(ValueError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class Quote:
    subtotal_vnd: int
    discount_vnd: int
    shipping_vnd: int
    total_vnd: int


def quote_order(
    unit_price_vnd: int,
    quantity: int,
    *,
    member: bool = False,
) -> Quote:
    if type(unit_price_vnd) is not int:
        raise InvalidOrder("INVALID_PRICE")
    if not 1 <= unit_price_vnd <= 10_000_000:
        raise InvalidOrder("INVALID_PRICE")

    if type(quantity) is not int:
        raise InvalidOrder("INVALID_QUANTITY")
    if not 1 <= quantity <= 100:
        raise InvalidOrder("INVALID_QUANTITY")

    if type(member) is not bool:
        raise InvalidOrder("INVALID_MEMBER")

    subtotal_vnd = unit_price_vnd * quantity

    discount_vnd = 0
    if member and subtotal_vnd >= 500_000:
        discount_vnd = subtotal_vnd // 10

    shipping_vnd = 30_000
    if subtotal_vnd >= 1_000_000:
        shipping_vnd = 0

    return Quote(
        subtotal_vnd=subtotal_vnd,
        discount_vnd=discount_vnd,
        shipping_vnd=shipping_vnd,
        total_vnd=subtotal_vnd - discount_vnd + shipping_vnd,
    )
```

Ở đây, việc dùng `type(value) is int` là lựa chọn có chủ ý theo hợp đồng chỉ nhận số nguyên Python chính xác, không phải quy tắc bắt buộc cho mọi ứng dụng. Nếu một ứng dụng muốn chấp nhận cả các kiểu số nguyên tương thích, cần định nghĩa và kiểm thử hợp đồng khác.

Hàm không đọc cấu hình toàn cục, không gọi mạng, không ghi cơ sở dữ liệu và không phụ thuộc đồng hồ. Cùng bộ tham số luôn cho cùng kết quả hoặc cùng loại lỗi. Điều đó làm các trường hợp kiểm thử nhanh, dễ lặp lại và dễ xác định nguyên nhân thất bại.

Lõi vẫn kiểm tra đầu vào dù CLI hay API có thể đã kiểm tra trước. Đây là ranh giới dùng chung; một tác vụ nền hoặc một adapter mới không được vô tình bỏ qua các giới hạn nghiệp vụ.

### Đi từ dữ kiện tới kết quả công khai

Sau khi lưu đầy đủ `pricing.py` ở trên, đoạn sử dụng sau tạo báo giá rồi minh họa nhánh lỗi. Đây là mã mẫu để người học tự dùng, không phải một lần thực thi đã được xác nhận:

```python
from pricing import InvalidOrder, quote_order


order = {"unit_price_vnd": 500_000, "quantity": 2, "member": True}
result = quote_order(**order)
print(result)

invalid_order = {**order, "quantity": 101}
try:
    quote_order(**invalid_order)
except InvalidOrder as error:
    print(error.code)
```

Đầu ra kỳ vọng theo hợp đồng:

```text
Quote(subtotal_vnd=1000000, discount_vnd=100000, shipping_vnd=0, total_vnd=900000)
INVALID_QUANTITY
```

Ba lựa chọn thiết kế cần giữ rõ:

1. **Một điểm vào công khai:** cùng dữ kiện được dùng từ CLI, API hoặc tác vụ nền mà không phải khởi động các lớp đó trong kiểm thử lõi.
2. **Kết quả có tên trường và không đổi sau khi tạo:** `Quote` giúp đối chiếu riêng tiền hàng, giảm giá, giao hàng và thành tiền; hai lỗi tiền tệ không dễ bù trừ để che nhau.
3. **Lỗi nghiệp vụ có mã ổn định:** lớp gọi phân biệt dữ liệu không hợp lệ với lỗi lập trình mà không phụ thuộc câu thông báo giao diện. Nhánh số lượng `101` chỉ làm sai một trường nên kết quả từ chối có ý nghĩa rõ ràng.

Đơn hợp lệ nằm đúng ngưỡng giao hàng: dù sau giảm chỉ còn `900_000` đồng, phí vẫn bằng `0` vì hợp đồng dùng tiền hàng trước giảm. Các bảng và kiểm thử tiếp theo phát triển sản phẩm mẫu này thành bộ bảo vệ cả thành công, lỗi, biên và hồi quy; các dữ kiện đều là fixture ngoại tuyến do từng ca tự chuẩn bị.

## 4. Thiết kế tập trường hợp trước khi viết nhiều kiểm thử

Không nên chỉ tạo một ca “mọi thứ hợp lệ” rồi tăng số lượng ca một cách ngẫu nhiên. Hãy phân chia miền đầu vào và ghi rõ điều mỗi nhóm bảo vệ.

| Nhóm | Câu hỏi cần trả lời | Trường hợp tiêu biểu |
|---|---|---|
| Thành công | Các nhánh nghiệp vụ chính có trả đúng từng khoản tiền không? | Khách thường; thành viên; có giảm giá; có miễn phí giao hàng |
| Lỗi | Đầu vào ngoài hợp đồng có bị từ chối đúng cách không? | Giá âm, số lượng quá lớn, boolean thay số nguyên, chuỗi thay boolean |
| Biên | Dấu so sánh và giới hạn có chính xác không? | Ngay dưới, đúng bằng, ngay trên các ngưỡng |
| Hồi quy | Một lỗi từng xảy ra có quay lại không? | Tính ngưỡng giao hàng trên số tiền sau giảm giá |
| Bất biến | Quan hệ phải đúng với nhiều tổ hợp có bị phá vỡ không? | Thành tiền bằng tiền hàng trừ giảm giá cộng giao hàng |

Một ca có thể thuộc nhiều nhóm. Chẳng hạn, đơn thành viên có tiền hàng đúng 1.000.000 đồng vừa là ca biên vừa có thể là ca hồi quy. Không cần nhân bản cùng một phép kiểm chỉ để gắn nhiều nhãn.

Với hợp đồng trên, các ranh giới quan trọng là:

- Đơn giá: `0`, `1`, `10_000_000`, `10_000_001`.
- Số lượng: `0`, `1`, `100`, `101`.
- Điều kiện giảm giá: `499_999`, `500_000`, `500_001` đồng tiền hàng.
- Điều kiện giao hàng: `999_999`, `1_000_000`, `1_000_001` đồng tiền hàng.
- Làm tròn khoản giảm: tiền hàng có phần chia 10 dư `9`, và số kế tiếp chia hết cho `10`.

Vì miền tiền là số nguyên, “ngay dưới” ngưỡng nghĩa là ít hơn đúng một đồng. Không dùng một giá trị xa ngưỡng rồi cho rằng đã kiểm tra đủ lỗi lệch dấu `>` và `>=`.

## 5. Kiểm thử các đường đi thành công

Các ví dụ dùng `pytest`. Giả định môi trường phát triển đã có thư viện này. Tạo phần đầu của `tests/test_pricing.py`:

```python
import pytest

from pricing import InvalidOrder, quote_order


@pytest.mark.parametrize(
    "price, quantity, member, expected",
    [
        pytest.param(
            100_000, 2, False,
            (200_000, 0, 30_000, 230_000),
            id="regular-with-shipping",
        ),
        pytest.param(
            200_000, 3, True,
            (600_000, 60_000, 30_000, 570_000),
            id="member-discount-with-shipping",
        ),
        pytest.param(
            500_000, 2, False,
            (1_000_000, 0, 0, 1_000_000),
            id="regular-free-shipping",
        ),
        pytest.param(
            500_000, 2, True,
            (1_000_000, 100_000, 0, 900_000),
            id="member-discount-and-free-shipping",
        ),
        pytest.param(
            500_009, 1, True,
            (500_009, 50_000, 30_000, 480_009),
            id="discount-rounded-down",
        ),
    ],
)
def test_quote_success(price, quantity, member, expected):
    result = quote_order(price, quantity, member=member)

    actual = (
        result.subtotal_vnd,
        result.discount_vnd,
        result.shipping_vnd,
        result.total_vnd,
    )
    assert actual == expected


def test_non_member_is_the_default():
    result = quote_order(600_000, 1)

    assert result.discount_vnd == 0
    assert result.total_vnd == 630_000
```

Mỗi dòng dữ liệu tương ứng một ví dụ có tên. Nếu một trường hợp thất bại, tên như `member-discount-with-shipping` giúp nhận diện quy tắc liên quan ngay trong báo cáo.

Phần chuẩn bị, hành động và xác minh cần nhìn ra được:

1. **Chuẩn bị:** giá, số lượng, tư cách thành viên và đáp án đã xác định.
2. **Hành động:** một lần gọi `quote_order`.
3. **Xác minh:** so sánh kết quả công khai với đáp án.

Một hành vi có thể cần nhiều `assert`; không có yêu cầu máy móc rằng mỗi kiểm thử chỉ có một phép xác minh. Tuy nhiên, không nên gộp nhiều câu chuyện nghiệp vụ không liên quan vào cùng một hàm kiểm thử dài.

### Vì sao không chỉ kiểm tra `total_vnd`?

Hai sai sót có thể bù trừ nhau. Chẳng hạn, khoản giảm giá bị tăng sai 30.000 đồng đồng thời phí giao hàng bị tăng sai 30.000 đồng thì thành tiền vẫn giống cũ. Vì người dùng của lõi cần cả các thành phần báo giá, hãy kiểm tra các thành phần đó, không chỉ con số cuối cùng.

Đây không phải kiểm tra chi tiết triển khai: các trường tiền là dữ liệu công khai được dùng để hiển thị hóa đơn và giải thích giá.

## 6. Kiểm thử lỗi như một phần của hợp đồng

Một kiểm thử chỉ chờ “có bất kỳ exception nào” có thể vượt qua dù hàm bị lỗi lập trình. Ví dụ, đầu vào chuỗi gây `TypeError` trong phép tính không có nghĩa là lõi đã thực hiện đúng hợp đồng `InvalidOrder`.

Nối các kiểm thử sau vào cùng `tests/test_pricing.py`:

```python
@pytest.mark.parametrize(
    "price",
    [0, -1, 10_000_001, True, 1.5, "100000", None],
)
def test_rejects_invalid_price(price):
    with pytest.raises(InvalidOrder) as caught:
        quote_order(price, 1, member=False)

    assert caught.value.code == "INVALID_PRICE"


@pytest.mark.parametrize(
    "quantity",
    [0, -1, 101, True, 1.5, "2", None],
)
def test_rejects_invalid_quantity(quantity):
    with pytest.raises(InvalidOrder) as caught:
        quote_order(100_000, quantity, member=False)

    assert caught.value.code == "INVALID_QUANTITY"


@pytest.mark.parametrize("member", [0, 1, "yes", None])
def test_rejects_non_boolean_membership(member):
    with pytest.raises(InvalidOrder) as caught:
        quote_order(100_000, 1, member=member)

    assert caught.value.code == "INVALID_MEMBER"
```

Các ca giữ những trường còn lại hợp lệ để cô lập một nguyên nhân. Nếu truyền đồng thời giá âm và số lượng quá lớn, việc nhận mã lỗi giá không chứng minh nhánh kiểm tra số lượng hoạt động.

Những điểm đáng chú ý:

- `True` dùng thay giá hoặc số lượng phải bị từ chối theo hợp đồng, dù Python có thể dùng nó trong phép nhân.
- `0` và `1` dùng thay `member` cũng bị từ chối; hàm không tự diễn giải giá trị “truthy/falsy”.
- Lỗi có kiểu cụ thể và mã ổn định. Không so sánh nguyên văn thông báo dành cho giao diện nếu thông báo đó không thuộc hợp đồng.
- Chỉ đặt lệnh cần phát sinh lỗi trong khối `pytest.raises`. Nếu cả khâu chuẩn bị cũng nằm trong đó, lỗi chuẩn bị có thể che khuất điều đang kiểm chứng.

Nếu sau này API ánh xạ `INVALID_QUANTITY` thành HTTP 422, đó là một hợp đồng khác ở adapter. Kiểm thử lõi không cần biết mã HTTP, JSON hay framework web nào đang được dùng.

## 7. Kiểm thử biên để bảo vệ ngưỡng và quy tắc làm tròn

Những kiểm thử ở giữa miền hợp lệ không đủ phân biệt `>` với `>=`. Nối bảng biên sau vào tệp kiểm thử:

```python
@pytest.mark.parametrize(
    "subtotal, member, discount, shipping, total",
    [
        (499_999, True, 0, 30_000, 529_999),
        (500_000, True, 50_000, 30_000, 480_000),
        (500_001, True, 50_000, 30_000, 480_001),
        (500_009, True, 50_000, 30_000, 480_009),
        (500_010, True, 50_001, 30_000, 480_009),
        (999_999, True, 99_999, 30_000, 930_000),
        (1_000_000, True, 100_000, 0, 900_000),
        (1_000_001, True, 100_000, 0, 900_001),
        (500_000, False, 0, 30_000, 530_000),
        (1_000_000, False, 0, 0, 1_000_000),
    ],
)
def test_discount_and_shipping_boundaries(
    subtotal, member, discount, shipping, total
):
    # quantity=1 làm cho đơn giá bằng tiền hàng trong bảng biên.
    result = quote_order(subtotal, 1, member=member)

    assert result.subtotal_vnd == subtotal
    assert result.discount_vnd == discount
    assert result.shipping_vnd == shipping
    assert result.total_vnd == total


@pytest.mark.parametrize(
    "price, quantity, expected_subtotal, expected_total",
    [
        (1, 1, 1, 30_001),
        (1, 100, 100, 30_100),
        (10_000_000, 1, 10_000_000, 10_000_000),
        (10_000_000, 100, 1_000_000_000, 1_000_000_000),
    ],
)
def test_accepts_inclusive_input_limits(
    price, quantity, expected_subtotal, expected_total
):
    result = quote_order(price, quantity, member=False)

    assert result.subtotal_vnd == expected_subtotal
    assert result.discount_vnd == 0
    assert result.total_vnd == expected_total
```

Các ca lỗi đã bảo vệ phía ngoài giới hạn; bảng thứ hai bảo vệ phía trong. Nếu chỉ kiểm tra `101` bị từ chối mà không kiểm tra `100` được nhận, một cài đặt sai từ chối luôn `100` vẫn có thể vượt qua kiểm thử lỗi.

Hai dòng `500_009` và `500_010` chỉ chênh một đồng nhưng làm khoản giảm tăng từ `50_000` lên `50_001`. Chúng bảo vệ quy tắc làm tròn xuống tốt hơn một ví dụ mà phép chia vốn đã ra số nguyên.

Không suy luận rằng tổng tiền luôn tăng khi tiền hàng tăng. Trong chính hợp đồng này, khách thường trả `1_029_999` đồng khi tiền hàng là `999_999`, nhưng chỉ trả `1_000_000` đồng khi chạm ngưỡng miễn phí giao hàng. Đây là tính chất của chính sách giá, không tự động là lỗi tính toán.

## 8. Dùng bất biến bổ sung cho ví dụ cụ thể

Ví dụ cụ thể trả lời “trường hợp này phải ra bao nhiêu”. Bất biến trả lời “quan hệ nào luôn phải được giữ trong miền hợp lệ”. Hai cách bổ sung cho nhau, không thay thế nhau.

Một tập kiểm tra hữu hạn, có chủ đích và xác định được:

```python
@pytest.mark.parametrize(
    "price",
    [1, 249_999, 499_999, 500_000, 999_999, 10_000_000],
)
@pytest.mark.parametrize("quantity", [1, 2, 3, 100])
@pytest.mark.parametrize("member", [False, True])
def test_quote_preserves_money_invariants(price, quantity, member):
    result = quote_order(price, quantity, member=member)

    assert result.subtotal_vnd == price * quantity
    assert 0 <= result.discount_vnd <= result.subtotal_vnd
    assert result.shipping_vnd in (0, 30_000)
    assert result.total_vnd == (
        result.subtotal_vnd - result.discount_vnd + result.shipping_vnd
    )
    assert result.total_vnd >= 0

    for value in (
        result.subtotal_vnd,
        result.discount_vnd,
        result.shipping_vnd,
        result.total_vnd,
    ):
        assert type(value) is int
```

Ba bảng tham số tạo `6 × 4 × 2 = 48` tổ hợp. Chúng đều nhỏ, hợp lệ, không dùng ngẫu nhiên, không tạo tải lên dịch vụ thật và không phụ thuộc môi trường bên ngoài.

Những bất biến trên có giới hạn: một cài đặt luôn giảm giá bằng không vẫn có thể giữ nguyên công thức cân đối tiền. Bảng đáp án ở phần thành công và phần biên mới phát hiện việc thiếu ưu đãi thành viên. Ngược lại, các bất biến dễ phát hiện lỗi cộng/trừ tổng hoặc việc vô tình trả về số thực trong nhiều tổ hợp khác nhau.

Nếu dùng kiểm thử sinh dữ liệu trong dự án lớn hơn, vẫn phải giới hạn miền, thời gian và khả năng tái hiện. Không cần sinh hàng triệu đơn để kiểm chứng một hàm số học nhỏ. Không biến kiểm thử lõi thành kiểm thử tải hay một vòng lặp gọi API sản xuất.

## 9. Viết kiểm thử hồi quy từ lỗi quan sát được

Giả sử một phiên bản cũ tính phí giao hàng bằng số tiền sau giảm giá:

```python
# Ví dụ lỗi, không dùng thay cho cài đặt đúng.
shipping_vnd = (
    0 if subtotal_vnd - discount_vnd >= 1_000_000 else 30_000
)
```

Đơn thành viên có tiền hàng đúng 1.000.000 đồng được giảm 100.000 đồng. Cài đặt sai nhìn vào 900.000 đồng nên thu thêm 30.000 đồng giao hàng, làm thành tiền thành 930.000 thay vì 900.000 đồng.

Một kiểm thử hồi quy tập trung vào tình huống đó:

```python
def test_member_keeps_free_shipping_when_discount_drops_net_below_threshold():
    result = quote_order(500_000, 2, member=True)

    assert result.subtotal_vnd == 1_000_000
    assert result.discount_vnd == 100_000
    assert result.shipping_vnd == 0
    assert result.total_vnd == 900_000
```

Quy trình sửa lỗi:

1. Thu nhỏ dữ kiện lỗi thành ví dụ nhỏ nhất vẫn thể hiện đúng vấn đề.
2. Xác nhận đáp án với hợp đồng nghiệp vụ, không mặc định hành vi hiện tại là đúng.
3. Thêm kiểm thử trước khi sửa mã. Khi chạy với phiên bản lỗi, kiểm thử phải thất bại vì phí giao hàng sai.
4. Sửa cơ sở tính ngưỡng giao hàng thành tiền hàng trước giảm giá.
5. Chạy lại ca hồi quy và toàn bộ kiểm thử lõi; sau đó chạy các kiểm thử tích hợp liên quan nếu dự án có.
6. Giữ ca này để bảo vệ lần thay đổi tiếp theo.

Đây là diễn giải kết quả phải có khi thực hiện quy trình, không phải một báo cáo đã chạy. Nếu kiểm thử mới vẫn vượt qua với phiên bản lỗi, chưa thể coi nó là hàng rào hồi quy.

Dòng tương đương đã xuất hiện trong bảng tham số của ví dụ. Trong bộ kiểm thử thật, có thể gắn tên hồi quy cho dòng đó hoặc dùng hàm riêng có tên dài để lưu lại ý nghĩa. Không bắt buộc giữ cả hai nếu chúng kiểm tra chính xác cùng một điều và việc lặp lại không đem thêm giá trị.

## 10. Giữ kiểm thử ổn định khi tái cấu trúc

Sau khi có các ví dụ bảo vệ hợp đồng, có thể tách phần tính toán bên trong `pricing.py`:

```python
# Các hàm trợ giúp riêng tư, đặt trong pricing.py.
def _discount_vnd(subtotal_vnd: int, member: bool) -> int:
    if member and subtotal_vnd >= 500_000:
        return subtotal_vnd // 10
    return 0


def _shipping_vnd(subtotal_vnd: int) -> int:
    if subtotal_vnd >= 1_000_000:
        return 0
    return 30_000
```

Sau phần kiểm tra đầu vào trong `quote_order`, thay khối tính giảm giá và giao hàng bằng:

```python
subtotal_vnd = unit_price_vnd * quantity

discount_vnd = _discount_vnd(subtotal_vnd, member)
shipping_vnd = _shipping_vnd(subtotal_vnd)

return Quote(
    subtotal_vnd=subtotal_vnd,
    discount_vnd=discount_vnd,
    shipping_vnd=shipping_vnd,
    total_vnd=subtotal_vnd - discount_vnd + shipping_vnd,
)
```

Đây là đoạn thay thế trong thân hàm, không phải tệp hoàn chỉnh thứ hai. Các bước kiểm tra kiểu và giới hạn ở đầu hàm vẫn được giữ lại.

Bộ kiểm thử công khai tiếp tục chỉ nhập `quote_order` và `InvalidOrder`. Không cần sửa đáp án vì việc trích xuất hàm không thay đổi chính sách giá.

### Các kiểm thử nên tránh

```python
# Không nên: buộc kiểm thử phụ thuộc một cách chia hàm cụ thể.
# assert pricing._discount_vnd(600_000, True) == 60_000

# Không nên: buộc thuật toán thuần phải gọi helper đúng một số lần.
# helper.assert_called_once_with(600_000, True)
```

Một helper thuần có thể được nhập lại vào hàm chính, đổi tên hoặc được thay bằng cấu trúc khác mà hành vi vẫn giữ nguyên. Nếu kiểm thử thất bại chỉ vì các thay đổi đó, nó đang bảo vệ cấu trúc mã thay vì hợp đồng.

Không phải mọi kiểm tra tương tác đều sai. Với cổng thanh toán, kho dữ liệu hay hàng đợi, số lần gọi có thể liên quan đến việc trừ tiền hoặc gửi thông báo lặp. Nhưng bài này kiểm tra một phép tính thuần không có các tác dụng phụ đó; dùng mock chỉ làm tăng ràng buộc không cần thiết.

### Nhịp thay đổi an toàn

- Bắt đầu khi bộ kiểm thử hiện có đang xanh, hoặc ghi rõ lỗi có sẵn cần tách khỏi thay đổi.
- Tái cấu trúc từng bước nhỏ và chạy lại kiểm thử sau mỗi bước hợp lý.
- Không vừa tách cấu trúc vừa thay ngưỡng khuyến mại trong cùng một bước khó phân biệt.
- Nếu kiểm thử thất bại, đọc sự khác biệt của dữ liệu công khai trước khi sửa kiểm thử.
- Chỉ cập nhật đáp án khi yêu cầu nghiệp vụ thực sự đã thay đổi và được xác nhận.

So sánh phiên bản cũ với mới trên một tập đầu vào có thể bổ sung độ tin cậy, nhưng phiên bản cũ không phải nguồn chân lý tuyệt đối. Một lỗi có sẵn vẫn là lỗi dù hai phiên bản cùng trả một kết quả.

## 11. Gắn kiểm thử lõi vào vòng phát triển ứng dụng

Trong thư mục gốc của ví dụ, khi môi trường đã có `pytest`, người học có thể dùng:

```bash
python -m pytest -q
```

Khi đang xử lý một lỗi giao hàng, có thể tập trung vào nhóm liên quan:

```bash
python -m pytest tests/test_pricing.py -k shipping -q
```

Lệnh lọc giúp phản hồi nhanh nhưng không thay thế lần chạy đầy đủ trước khi hợp nhất thay đổi. Trong quy trình phát hành ứng dụng Python, nhóm kiểm thử lõi thường được chạy trong CI trước các kiểm thử tích hợp tốn thời gian hơn và trước khâu đóng gói/phát hành.

Bộ tính đúng chưa có nghĩa toàn bộ ứng dụng đúng. Cần các lớp kiểm tra khác cho các rủi ro khác nhau:

| Lớp kiểm thử | Điều cần chứng minh | Điều không nên đưa vào kiểm thử lõi |
|---|---|---|
| Lõi nghiệp vụ | Tính tiền, giới hạn, mã lỗi, ngưỡng | Khởi động web server hay cơ sở dữ liệu |
| Adapter CLI | Đọc tham số, hiển thị kết quả, mã thoát | Lặp lại toàn bộ bảng tổ hợp tính tiền |
| Adapter HTTP | Chuyển dữ liệu yêu cầu, mã trạng thái, cấu trúc phản hồi | Mock các helper số học riêng tư |
| Tích hợp dữ liệu | Lấy đúng đơn giá và chuyển đúng kiểu cho lõi | Dựa vào dữ liệu sản xuất có thể thay đổi |
| Tác vụ nền | Truyền đúng dữ liệu, ghi nhận kết quả, xử lý việc chạy lại theo hợp đồng riêng | Đưa thử nghiệm hàng đợi thật vào mọi ca tính giảm giá |

Mỗi lớp nên dùng môi trường và dữ liệu thử được phép. Ví dụ trong bài không cần tạo đơn hàng thật, gửi email thật, gọi thanh toán, truy cập Internet hay sửa dữ liệu của người dùng.

Nếu chuyển từ CLI sang ASGI, các kiểm thử lõi vẫn giữ được. Chỉ nhóm kiểm thử adapter thay đổi theo giao diện mới. Đây là lợi ích trực tiếp của việc đặt quy tắc dùng chung sau một ranh giới nhỏ, rõ ràng.

## 12. Đánh giá sức bảo vệ của bộ kiểm thử

Số lượng kiểm thử và tỷ lệ dòng mã được đi qua không tự chứng minh chất lượng. Một bộ có thể đi qua nhánh giảm giá nhưng không xác minh khoản giảm, hoặc gọi hàm với giá sai mà không kiểm tra mã lỗi.

Dùng các câu hỏi phản chứng cụ thể:

| Nếu cài đặt bị sửa sai thành… | Kiểm thử nào phải báo lỗi? |
|---|---|
| Điều kiện giảm giá dùng `> 500_000` | Thành viên có tiền hàng đúng `500_000` |
| Bỏ điều kiện `member` khi giảm giá | Khách thường có tiền hàng `500_000` hoặc `1_000_000` |
| Điều kiện giao hàng dùng `> 1_000_000` | Tiền hàng đúng `1_000_000` |
| Xét giao hàng sau khi trừ giảm giá | Ca hồi quy thành viên có tiền hàng `1_000_000` |
| Làm tròn khoản giảm lên đồng kế tiếp | Ca tiền hàng `500_009` |
| Cho phép `True` làm số lượng | Nhóm lỗi số lượng với `True` |
| Chấp nhận số lượng `101` | Ca vượt giới hạn số lượng |
| Từ chối luôn số lượng `100` | Ca chấp nhận giới hạn bao gồm hai đầu |
| Cộng khoản giảm vào thành tiền | Các đáp án thành công có giảm giá và bất biến cân đối tiền |

Có thể phân tích bảng này bằng cách đọc, không cần sửa mã ngoài phạm vi bài hay chạy thêm công cụ. Nếu thực hành thay đổi có kiểm soát, chỉ thực hiện trên bản thử riêng, chạy kiểm thử cục bộ và hoàn tác thay đổi sai trước khi tiếp tục.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tính đáp án bằng cùng chuỗi `if` như mã sản phẩm | Một hiểu nhầm về ngưỡng hoặc cơ sở tính bị sao chép sang cả hai phía nên kiểm thử vẫn xanh | Tính tay các ví dụ theo hợp đồng và ghi đáp án literal; chẳng hạn đơn thành viên `500_000 × 2` phải có phí `0`, tổng `900_000` |
| Chỉ kiểm tra `result is not None` hoặc chỉ kiểm tra tổng tiền | Chưa xác minh giá trị nghiệp vụ; hai khoản tiền sai có thể bù trừ nhau | So sánh đủ bốn trường công khai với bộ đáp án, như `(600_000, 60_000, 30_000, 570_000)` cho thành viên mua `200_000 × 3` |
| Dùng `except Exception: pass` để coi mọi lỗi là ca từ chối đúng | `TypeError` hoặc lỗi lập trình cũng làm kiểm thử vượt qua | Dùng `pytest.raises(InvalidOrder)` bao quanh đúng lời gọi, rồi xác minh `caught.value.code`; giữ các trường không xét ở giá trị hợp lệ |
| So sánh nguyên văn thông báo giao diện trong kiểm thử lõi | Đổi ngôn ngữ hoặc câu chữ làm kiểm thử hỏng dù mã nghiệp vụ không đổi | Kiểm tra mã như `INVALID_QUANTITY`; kiểm tra chuỗi hiển thị ở adapter chỉ khi chuỗi đó thực sự thuộc hợp đồng của adapter |
| Sinh số liệu ngẫu nhiên nhưng không lưu đầu vào thất bại | Lần sau không tái hiện được lỗi; ca ngẫu nhiên cũng có thể bỏ lỡ đúng ngưỡng | Dùng bảng fixture ngoại tuyến với `499_999`, `500_000`, `500_001` và các biên giao hàng; nếu bổ sung sinh dữ liệu, giữ khả năng tái hiện và lưu ví dụ gây lỗi |
| Một ca tạo trạng thái để ca sau dùng tiếp | Kết quả phụ thuộc thứ tự; chạy riêng hoặc song song có thể hỏng | Mỗi ca tạo mới dữ kiện literal hoặc dùng fixture mặc định phạm vi hàm; không để ca khác sửa chung danh sách hay dictionary của mình |
| Sửa hàng loạt đáp án cho khớp đầu ra hiện tại sau khi tái cấu trúc | Hành vi sai trở thành chuẩn mới và ca hồi quy mất tác dụng | Đối chiếu yêu cầu trước; nếu hợp đồng không đổi, sửa mã thay vì đáp án. Chỉ cập nhật đáp án khi thay đổi nghiệp vụ đã được xác nhận |

Với lõi thuần trong bài, mỗi ca tự cung cấp toàn bộ dữ kiện. Không cần fixture cơ sở dữ liệu, không cần `sleep`, không cần mock đồng hồ và không cần thứ tự thực thi đặc biệt.

## Bài thực hành

Giữ nguyên hợp đồng nghiệp vụ đã nêu. Chỉ làm việc với bộ tính ngoại tuyến và dữ liệu nhỏ của bài.

1. **Thành công:** với giá `250_000`, số lượng `2`, thành viên `True`, viết một kiểm thử gọi `quote_order` và so sánh đủ bốn trường tiền với đáp án tính độc lập. Đầu ra cần nộp là hàm kiểm thử và phép tính giải thích khoản giảm.
2. **Lỗi cô lập:** với giá `100_000`, số lượng `101`, thành viên `True`, viết một kiểm thử chỉ chấp nhận đúng loại lỗi và mã lỗi đã cam kết. Giải thích vì sao không so sánh tổng tiền trong ca này.
3. **Biên:** viết bảng tham số cho hai đơn khách thường, số lượng đều bằng `1`, giá lần lượt `999_999` và `1_000_000`. So sánh đủ bốn trường cho mỗi đơn và giải thích vì sao không áp dụng bất biến “tiền hàng tăng thì thành tiền luôn tăng”.
4. **Hồi quy và tái cấu trúc:** một bản sửa dùng số tiền sau giảm giá để xét miễn phí giao hàng; sau đó nhóm định tách `_discount_vnd` và `_shipping_vnd`. Chọn một đơn thành viên hợp lệ làm cả hai việc: phát hiện bản sửa sai và tiếp tục bảo vệ hành vi sau khi tách helper. Nộp dữ kiện, đủ bốn giá trị kỳ vọng, một hàm kiểm thử và hai ràng buộc công khai phải giữ nguyên; không kiểm tra tên hay số lần gọi helper.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

Các hàm dưới đây dùng chung `import pytest` và `from pricing import InvalidOrder, quote_order` như tệp kiểm thử đã trình bày.

1. Tiền hàng `250_000 × 2 = 500_000`, chạm ngưỡng thành viên nên giảm `50_000`; phí `30_000` làm tổng bằng `480_000` đồng. Ngưỡng dùng tiền hàng của đơn, không dùng đơn giá từng sản phẩm.

   ```python
   def test_member_order_at_discount_threshold():
       result = quote_order(250_000, 2, member=True)
       assert (
           result.subtotal_vnd, result.discount_vnd,
           result.shipping_vnd, result.total_vnd,
       ) == (500_000, 50_000, 30_000, 480_000)
   ```

2. Số lượng vượt giới hạn trên `100`, nên phải phát sinh `InvalidOrder` với `code == "INVALID_QUANTITY"`. Không có báo giá hợp lệ được trả về để so sánh tổng tiền; các trường còn lại hợp lệ giúp cô lập đúng nguyên nhân.

   ```python
   def test_quantity_above_limit_has_public_error():
       with pytest.raises(InvalidOrder) as caught:
           quote_order(100_000, 101, member=True)
       assert caught.value.code == "INVALID_QUANTITY"
   ```

3. Hai bộ kỳ vọng lần lượt là `(999_999, 0, 30_000, 1_029_999)` và `(1_000_000, 0, 0, 1_000_000)`. Tiền hàng tăng một đồng nhưng tổng giảm do phí giao hàng bị loại bỏ đúng tại ngưỡng; tính đơn điệu không phải bất biến của chính sách này.

   ```python
   @pytest.mark.parametrize(
       "price, expected",
       [
           (999_999, (999_999, 0, 30_000, 1_029_999)),
           (1_000_000, (1_000_000, 0, 0, 1_000_000)),
       ],
   )
   def test_regular_shipping_threshold(price, expected):
       result = quote_order(price, 1, member=False)
       assert (
           result.subtotal_vnd, result.discount_vnd,
           result.shipping_vnd, result.total_vnd,
       ) == expected
   ```

4. Chọn giá `500_000`, số lượng `2`, thành viên `True`. Kỳ vọng là `(1_000_000, 100_000, 0, 900_000)`; bản lỗi xét `900_000` sau giảm sẽ thu phí `30_000` và bị phép so sánh phát hiện. Sau khi tách helper, giữ nguyên hợp đồng đầu vào, bao gồm giới hạn và lỗi công khai, cùng hợp đồng kết quả bốn trường; đó là những gì người gọi dựa vào.

   ```python
   def test_member_shipping_uses_subtotal_before_discount():
       result = quote_order(500_000, 2, member=True)
       assert (
           result.subtotal_vnd, result.discount_vnd,
           result.shipping_vnd, result.total_vnd,
       ) == (1_000_000, 100_000, 0, 900_000)
   ```

   Nếu ca tương đương đã có trong bộ kiểm thử, giữ một phiên bản có tên và lý do rõ ràng, không cần nhân đôi để đổi nhãn. Không sửa đáp án chỉ vì mã bên trong được chia lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kiểm thử `quote_order` không cần khởi động HTTP server dù API web cũng dùng quy tắc báo giá này?
2. Vì sao kiểm tra `isinstance(True, int)` không đủ để bảo vệ hợp đồng đơn giá của bài?
3. Nếu đơn giá và số lượng cùng sai, có nên yêu cầu luôn nhận `INVALID_PRICE` trước không? Vì sao?
4. Ca nào phân biệt phép so sánh miễn phí giao hàng `>=` với `>`? Vì sao một ca ngay trên ngưỡng không đủ?
5. Khi chỉ chuyển tính toán sang hai helper riêng tư, những phần kiểm thử nào phải giữ nguyên và vì sao?
6. Vì sao bất biến “thành tiền không âm” chưa đủ phát hiện việc bỏ hoàn toàn giảm giá thành viên?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Điểm vào công khai của lõi nhận các kiểu Python và trả kết quả nghiệp vụ mà không gọi server. Khởi động HTTP chỉ thêm phụ thuộc không liên quan; ánh xạ yêu cầu và phản hồi thuộc kiểm thử adapter riêng.
2. `bool` là lớp con của `int`, nên phép kiểm tra đó chấp nhận `True`. Hợp đồng yêu cầu số nguyên Python chính xác và loại trừ boolean; dùng `type(value) is int` trong cài đặt mẫu và ca lỗi với `True` để bảo vệ quyết định này.
3. Không. Hợp đồng chỉ cam kết mã lỗi khi trường tương ứng sai duy nhất, nên ràng buộc thứ tự khi nhiều trường cùng sai sẽ khóa một chi tiết chưa được yêu cầu. Các ca lỗi cần giữ những trường khác hợp lệ.
4. Ca có tiền hàng đúng `1_000_000` đồng và phí kỳ vọng bằng `0`. Cả `>` lẫn `>=` đều đúng với tiền hàng lớn hơn ngưỡng, nên ca ngay trên ngưỡng không bắt được việc dùng sai dấu.
5. Các đầu vào, đáp án, loại lỗi và mã lỗi công khai giữ nguyên vì hợp đồng không đổi. Không thêm kiểm tra tên hoặc số lần gọi helper; việc chia hàm bên trong không phải cam kết cho người gọi.
6. Không giảm giá vẫn có thể cho tổng tiền dương và công thức cộng trừ cân đối. Cần ít nhất một ví dụ thành viên đủ ngưỡng với khoản giảm kỳ vọng lớn hơn không để phát hiện việc bỏ ưu đãi.

</details>

## Checklist trước khi xuất bản

- [ ] Các kiểm thử lõi chỉ gọi ranh giới công khai và đọc trường kết quả hoặc mã lỗi được cam kết.
- [ ] Bảng thành công phủ khách thường, thành viên, có/không giảm giá và có/không phí giao hàng.
- [ ] Đáp án tiền được đối chiếu độc lập và xác minh đủ bốn trường, không chỉ `total_vnd`.
- [ ] Ca lỗi kiểm tra đúng `InvalidOrder` và `code`, mỗi ca chỉ làm sai một trường để cô lập nguyên nhân.
- [ ] Biên đơn giá và số lượng có ca nhận cả hai đầu hợp lệ và ca từ chối ngay ngoài giới hạn.
- [ ] Ca kiểu dữ liệu loại trừ boolean thay số nguyên và giá trị không phải boolean thay tư cách thành viên.
- [ ] Các ngưỡng `500_000`, `1_000_000` có ca ngay dưới, bằng và ngay trên; làm tròn có ca dư khi chia 10.
- [ ] Ca hồi quy thành viên tại ngưỡng giao hàng bảo vệ cơ sở tính trước giảm giá.
- [ ] Bất biến được dùng bổ sung, không thay thế ví dụ có đáp án và không giả định tổng tiền luôn tăng.
- [ ] Dữ kiện/fixture ngoại tuyến được tạo độc lập cho từng ca, không có mạng, dữ liệu sản xuất hoặc tác dụng phụ thật.
- [ ] Sau khi tách helper, bộ kiểm thử không bị sửa đáp án chỉ để xanh; khi thực thi trong dự án, kết quả chạy đầy đủ được kiểm tra riêng với kết quả chạy lọc.

## Kết luận

Một bộ kiểm thử lõi nghiệp vụ đáng tin cậy bắt đầu từ hợp đồng có thể quan sát được. Các ca thành công bảo vệ kết quả chính; các ca lỗi bảo vệ cách từ chối đầu vào; các ca biên bảo vệ dấu so sánh và giới hạn; các ca hồi quy giữ lại bài học từ lỗi đã sửa. Bất biến mở rộng sức kiểm tra nhưng không thay thế đáp án nghiệp vụ cụ thể.

Khi các kiểm thử chỉ phụ thuộc vào ranh giới công khai, người phát triển có thể đổi cấu trúc bên trong mà không phải viết lại toàn bộ bộ kiểm thử. Điều cần ổn định là hành vi mà CLI, API và tác vụ nền đang dựa vào, không phải hình dạng tạm thời của mã nguồn.

## Tài liệu tham khảo

- [pytest: Parametrizing fixtures and test functions](https://docs.pytest.org/en/stable/how-to/parametrize.html)  
  Tra cứu `pytest.mark.parametrize`, bảng dữ kiện và cách đặt ID cho từng trường hợp.
- [pytest: How to write and report assertions in tests](https://docs.pytest.org/en/stable/how-to/assert.html)  
  Tra cứu phép xác minh, chẩn đoán khi so sánh thất bại và kiểm tra ngoại lệ bằng `pytest.raises`.
- [pytest: How to use fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html)  
  Tra cứu vòng đời, phạm vi fixture và cách chuẩn bị dữ kiện để các ca không phụ thuộc trạng thái của nhau.
- [Python: Built-in Types, Boolean Type](https://docs.python.org/3/library/stdtypes.html#boolean-type-bool)  
  Đối chiếu quan hệ giữa `bool` và `int`, từ đó giải thích vì sao hợp đồng số nguyên của bài cần loại trừ boolean.
