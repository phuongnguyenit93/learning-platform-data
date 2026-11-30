# Giá trị vô hướng, bản ghi, bộ giá trị và cấu trúc lồng nhau

Một ứng dụng bán hàng cần lưu một đơn hàng. Các dữ liệu như `quantity=2`, `unit_price=150000`, `product_id="P07"` là những **giá trị đơn**; thông tin của một mặt hàng gồm nhiều trường có tên là một **bản ghi**; cặp tọa độ `(10.5, 106.7)` thường là một **bộ giá trị** theo vị trí; và đơn hàng gồm thông tin khách, nhiều dòng hàng, địa chỉ và các lựa chọn giao hàng là một **cấu trúc lồng nhau**.

Bốn hình thức này không chỉ khác nhau ở cách viết dấu ngoặc. Chúng thể hiện các quyết định về **ý nghĩa, danh tính trường, quan hệ giữa các phần tử, số lượng phần tử, cách kiểm tra hợp lệ, cách truy cập và lưu trữ**. Nếu mô hình không phản ánh đúng nghiệp vụ, chương trình có thể chạy nhưng khó mở rộng, xử lý nhầm dữ liệu hoặc mất thông tin khi trao đổi qua API và cơ sở dữ liệu.

Bài học thuộc chương **Mô hình dữ liệu** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung kết nối tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp với cơ chế chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Nhận diện và phân biệt **giá trị vô hướng** (*scalar*), **bản ghi** (*record*), **bộ giá trị** (*tuple*) và **cấu trúc lồng nhau** (*nested structure*).
2. Giải thích sự khác nhau giữa **trường được nhận diện bằng tên** và **phần tử được nhận diện bằng vị trí**.
3. Chọn dạng dữ liệu thích hợp cho tọa độ, thông tin người dùng, kết quả của hàm, đơn hàng và dữ liệu có danh sách con.
4. Đọc và viết biểu diễn tương ứng bằng Python, JSON và bảng quan hệ, đồng thời nhận ra những khác biệt về kiểu và ý nghĩa.
5. Định nghĩa **schema**, miền giá trị, trường bắt buộc/tùy chọn, giá trị thiếu, `null` và các bất biến liên trường.
6. Xử lý cấu trúc lồng nhau bằng duyệt, biến đổi và kiểm tra hợp lệ, kèm phân tích kích thước dữ liệu, độ sâu và chi phí.
7. Tránh lỗi do nhầm thứ tự tuple, aliasing của đối tượng lồng nhau, mặc định mutable và giả định sai về tính bất biến.
8. Cân nhắc giữa nhúng dữ liệu và tham chiếu/chuẩn hóa khi thiết kế API, cơ sở dữ liệu và luồng dữ liệu.

## 2. Một cách nhìn chung: dữ liệu có giá trị và cấu trúc

Dữ liệu có thể được xét theo nhiều cấp:

~~~text
Giá trị vô hướng:      3             "P07"             true
                               |
Bản ghi:          { "code": "P07", "qty": 3 }
                               |
Bộ giá trị:            ("P07", 3)            # vị trí 0 và 1
                               |
Cấu trúc lồng nhau:
{
  "order_id": "O10",
  "customer": { "id": "C05", "name": "Lan" },
  "items": [
    { "code": "P07", "qty": 3 },
    { "code": "P21", "qty": 1 }
  ]
}
~~~

Trong các dạng trên:

- **Vô hướng** mô tả một đơn vị giá trị theo mô hình đang xét.
- **Bản ghi** tập hợp các trường có **tên** và ý nghĩa riêng.
- **Bộ giá trị** tập hợp một số thành phần có **vị trí và thứ tự** mang ý nghĩa.
- **Lồng nhau** là khi một phần tử/trường chứa thêm cấu trúc phức hợp: danh sách bản ghi, bản ghi trong bản ghi, danh sách trong danh sách, v.v.

**Không nhầm mô hình khái niệm với cú pháp ngôn ngữ.** Một đối tượng Python `dict` có thể đại diện bản ghi, nhưng cũng có thể là bảng ánh xạ bất kỳ. Một tuple Python có thể đại diện tọa độ, bản ghi theo vị trí, hoặc nhóm giá trị trả về. Trong JSON, `object` và `array` là cấu trúc cú pháp, còn “record” hay “tuple” là **ý nghĩa/schema** do ứng dụng đặt ra.

### 2.1. Giá trị đơn và giá trị phức hợp

Ta có thể phân loại một cách thực dụng:

| Dạng khái niệm | Ví dụ | Quan hệ giữa thành phần |
|---|---|---|
| Scalar | `42`, `false`, `"active"` | Được xem là một giá trị ở cấp mô hình |
| Record | `{name, age, status}` | Mỗi trường có tên và kiểu/ý nghĩa |
| Tuple | `(latitude, longitude)` | Thành phần theo vị trí cố định |
| Sequence/list | `[item1, item2, ...]` | Có thứ tự, số lượng có thể thay đổi |
| Map/dictionary | `key -> value` | Tra cứu bằng khóa, không nhất thiết schema cố định |
| Set | `{tag1, tag2, ...}` | Tập phần tử phân biệt, không dùng vị trí làm danh tính |
| Nested structure | Bản ghi chứa danh sách bản ghi | Cấu trúc chứa cấu trúc, có thể nhiều cấp |

Danh sách, ánh xạ và tập hợp là các thành phần thường xuất hiện trong cấu trúc lồng nhau, cần được phân biệt với record/tuple vì quy tắc số lượng, tính duy nhất, thứ tự và truy cập không giống nhau.

### 2.2. Chọn dạng dữ liệu là một quyết định về hợp đồng

Cùng thông tin “ngày giao hàng gồm năm, tháng, ngày” có thể biểu diễn:

~~~python
as_tuple = (2026, 12, 1)
as_record = {"year": 2026, "month": 12, "day": 1}
~~~

Tuple yêu cầu người sử dụng biết **vị trí** lần lượt là năm, tháng, ngày. Record cung cấp tên trường tự diễn giải. Cả hai còn cần kiểm tra lịch hợp lệ (ví dụ tháng từ 1 đến 12, số ngày phù hợp với tháng và năm nhuận). **Một cấu trúc biểu diễn được dữ liệu chưa đồng nghĩa dữ liệu đó hợp lệ.**

## 3. Giá trị vô hướng (*scalar*) là gì?

**Giá trị vô hướng** là giá trị được ứng dụng coi như **một đơn vị không cần truy cập vào các trường thành phần** ở cấp trừu tượng hiện tại. Ví dụ: số lượng, giá mỗi đơn vị, trạng thái, mã sản phẩm hoặc một cờ logic.

### 3.1. Các loại vô hướng thường gặp

| Loại khái niệm | Ví dụ | Đặc điểm cần chú ý |
|---|---|---|
| Số nguyên | `17`, `-2` | Phạm vi, dấu, tràn số, độ dài bit |
| Số thực dấu phẩy động | `3.14`, `0.1` | Sai số biểu diễn, `NaN`, vô cực theo định dạng |
| Boolean | `true`/`false` | Hai giá trị logic trong mô hình hai giá trị |
| Chuỗi | `"Hà Nội"` | Mã hóa, chuẩn hóa Unicode, độ dài |
| Giá trị thập phân | `Decimal("1.25")` | Quy tắc làm tròn và độ chính xác |
| Ngày/giờ | Ngày 2026-12-01 | Kiểu dữ liệu, múi giờ và quy tắc lịch |
| Mã định danh | `"P07"` | Là chuỗi về lưu trữ nhưng có ý nghĩa nghiệp vụ riêng |
| Enum | `"PENDING"` | Miền lựa chọn hữu hạn được đặc tả |

Từ “vô hướng” **phụ thuộc cấp nhìn**. Chuỗi là một giá trị đơn trong schema đơn hàng, dù ở cấp thuật toán xử lý văn bản nó là một dãy ký tự/code point. Ngày cũng có thể là một scalar trong cơ sở dữ liệu, dù nội bộ được cài bằng các trường năm, tháng, ngày. Vì vậy không nên dùng “scalar” để khẳng định giá trị luôn có **một bit hoặc không có cấu trúc nội bộ**.

### 3.2. Kiểu không đủ mô tả miền hợp lệ

Hai trường cùng kiểu `int` nhưng không nhất thiết hoán đổi được:

~~~python
quantity = 3                # số lượng: có thể yêu cầu >= 1
age = 3                     # tuổi: miền khác
customer_id = 3             # ID: không dùng để cộng trừ như số lượng
~~~

Ý nghĩa của trường do **kiểu và ràng buộc** cùng xác định. Ví dụ:

\[
quantity\in\mathbb{Z},\quad quantity\ge1,
\]

\[
discount\_percent\in\mathbb{Z},\quad 0\le discount\_percent\le100.
\]

Các quy tắc như `quantity >= 1` là phần của **đặc tả dữ liệu**. Chỉ có trường `quantity: int` không thể ngăn giá trị `-100` nếu không có kiểm tra hoặc cơ chế ràng buộc bổ sung.

### 3.3. Vô hướng và biểu diễn nhị phân

Một số nguyên trong Python có thể dùng độ chính xác tùy ý, còn một kiểu `int32` trong ngôn ngữ/hệ thống khác có phạm vi cố định. Một số thập phân như 0,1 thường không có biểu diễn chính xác trong IEEE 754 binary64. Một mã định danh số nguyên rất lớn có thể bị làm tròn nếu chuyển qua hệ thống chỉ lưu số dưới dạng binary64.

Vì vậy, khi chọn scalar cần hỏi:

1. **Miền hợp lệ** là gì?
2. Giá trị phải **chính xác** hay chấp nhận xấp xỉ?
3. Có cần phân biệt `0` với “thiếu dữ liệu” không?
4. Giá trị có được dùng làm **khóa hoặc ID** không?
5. Khi **truyền qua mạng**, bên nhận sẽ giải mã thành kiểu gì?

Một scalar đúng ở phía gửi chưa chắc giữ nguyên ngữ nghĩa khi được chuyển sang một kiểu không phù hợp ở phía nhận.

## 4. Bản ghi (*record*): các trường có tên tạo thành một thực thể

Một **bản ghi** là tập hợp các trường được nhận diện bằng **tên** (hoặc nhãn trường) và thường được ràng buộc bởi một schema.

Ví dụ bản ghi một dòng hàng:

~~~text
OrderItem
    product_id : String
    quantity   : Integer (>= 1)
    unit_price : Integer (VND, >= 0)
~~~

Một giá trị tương ứng:

~~~python
item = {
    "product_id": "P07",
    "quantity": 3,
    "unit_price": 150_000,
}
~~~

Tên trường mang ý nghĩa. Việc đổi vị trí hiển thị của `product_id` và `quantity` trong biểu diễn JSON object thường không làm thay đổi **ý nghĩa ánh xạ khóa–giá trị**; truy cập vẫn thông qua tên trường.

### 4.1. Những câu hỏi của schema record

Một schema record tốt phải nêu:

- Trường nào **bắt buộc**, trường nào có thể vắng mặt?
- Trường nào có thể có giá trị `null`?
- Kiểu và giới hạn của từng trường?
- Có quy tắc liên trường không, ví dụ `discount <= subtotal`?
- Các trường thừa có được chấp nhận hay phải bị từ chối?
- Có khóa định danh, phiên bản hoặc bất biến trạng thái không?
- Dữ liệu có thể cập nhật không; cập nhật một trường có kéo theo trường khác không?

Một record không đơn giản là “gom nhiều biến lại”. Nó là nơi gắn các **ràng buộc liên quan đến cùng một đối tượng**.

### 4.2. Record trong Python: dict, TypedDict và dataclass

Dùng `dict` linh hoạt, nhưng một từ điển bất kỳ không tự có schema cứng. Ví dụ `{"qty": -4}` vẫn là một `dict` hợp lệ ở cấp Python dù không phải một `OrderItem` hợp lệ.

Có thể mô tả cấu trúc dự kiến bằng `TypedDict` cho kiểm tra kiểu tĩnh:

~~~python
from typing import TypedDict

class OrderItemData(TypedDict):
    product_id: str
    quantity: int
    unit_price: int

item: OrderItemData = {
    "product_id": "P07",
    "quantity": 3,
    "unit_price": 150_000,
}
~~~

**Lưu ý:** `TypedDict` chủ yếu hỗ trợ các công cụ kiểm tra kiểu **tĩnh**; chỉ khai báo lớp không tự kiểm tra dữ liệu JSON tại thời gian chạy và không tự bảo đảm `quantity >= 1`.

Khi muốn đối tượng có tên trường và phương thức/kiểm tra khởi tạo:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class OrderItem:
    product_id: str
    quantity: int
    unit_price: int

    def __post_init__(self) -> None:
        if type(self.product_id) is not str or not self.product_id:
            raise ValueError("product_id phải là chuỗi không rỗng")
        if type(self.quantity) is not int or self.quantity < 1:
            raise ValueError("quantity phải là số nguyên >= 1")
        if type(self.unit_price) is not int or self.unit_price < 0:
            raise ValueError("unit_price phải là số nguyên không âm")

    @property
    def subtotal(self) -> int:
        return self.quantity * self.unit_price


x = OrderItem("P07", 3, 150_000)
print(x.subtotal)  # 450000
~~~

`frozen=True` ngăn việc gán lại các trường của instance theo cơ chế `dataclass`, nhưng không phải bảo đảm **bất biến sâu** cho mọi đối tượng lồng nhau. Đây là điều quan trọng khi record có trường chứa danh sách hoặc dictionary.

### 4.3. Record và danh tính đối tượng

Hai bản ghi có cùng giá trị trường có thể vẫn biểu diễn **hai thực thể khác nhau** (hai đơn đặt hàng riêng, hai người trùng tên). Vì vậy cần phân biệt:

- **Đẳng trị** (*value equality*): các trường quan trọng bằng nhau.
- **Đồng nhất danh tính** (*identity*): có phải cùng một thực thể/đối tượng không?
- **Khóa nghiệp vụ**: mã để định danh thực thể trong tập dữ liệu, thường cần quy tắc duy nhất.

Đặt `id` không đồng nghĩa mọi trường khác được phép thay đổi tùy ý. Một record vẫn cần quy tắc cập nhật và tính toàn vẹn.

## 5. Bộ giá trị (*tuple*): ý nghĩa gắn với vị trí

Một **tuple** trong mô hình dữ liệu thường là một tập hợp hữu hạn các thành phần theo **thứ tự/vị trí**; kiểu của từng vị trí có thể được quy định riêng.

Ví dụ tọa độ hai chiều:

\[
Point=(x,y)\in\mathbb{R}\times\mathbb{R}.
\]

Hoặc kết quả chia có dư:

\[
(q,r),\qquad a=bq+r,\quad 0\le r<b.
\]

Vị trí 0 và 1 có ý nghĩa khác nhau. Việc đổi chỗ hai thành phần thường tạo ra **giá trị khác**:

\[
(2,5)\ne(5,2).
\]

### 5.1. Tuple trong Python

~~~python
point = (10.5, 106.7)
latitude = point[0]
longitude = point[1]

quotient_and_remainder = divmod(17, 5)
q, r = quotient_and_remainder
print(q, r)  # 3 2
~~~

Dùng tuple phù hợp khi:

- Số thành phần **cố định** hoặc được định nghĩa chặt chẽ.
- Vị trí các thành phần có ý nghĩa ổn định và quen thuộc.
- Cần một giá trị ngắn gọn cho kết quả của hàm, khóa ghép hoặc cặp tọa độ.

Nhưng `(10.5, 106.7)` có thể bị hiểu nhầm là `(longitude, latitude)`. Hai giá trị đều là số thực, nên bộ kiểm tra kiểu thông thường có thể không phát hiện việc đổi vị trí. Trong API công khai, record có tên trường rõ thường an toàn hơn khi hai thành phần dễ bị tráo.

### 5.2. Tuple cố định và danh sách biến độ dài

| Khía cạnh | Tuple theo nghĩa dữ liệu | Danh sách/sequence |
|---|---|---|
| Số thành phần | Thường cố định theo schema | Có thể thay đổi |
| Vai trò vị trí | Vị trí 0, 1, 2 có ý nghĩa riêng | Thường các phần tử cùng vai trò |
| Kiểu phần tử | Có thể khác theo từng vị trí | Thường cùng một loại, nhưng tùy ngôn ngữ |
| Ví dụ | `(year, month, day)` | Danh sách các ngày giao hàng |
| Thao tác chính | Giải cấu trúc, truy cập vị trí | Duyệt, thêm/bớt, lọc, sắp xếp |

Trong Python, `tuple` là **container bất biến về số phần tử và tham chiếu ở từng vị trí**, không phải bảo đảm mọi giá trị bên trong bất biến.

~~~python
outer = ([1, 2], "tag")
outer[0].append(3)
print(outer)  # ([1, 2, 3], 'tag')

# outer[1] = "new"  # TypeError: không được gán lại vị trí của tuple
~~~

Tương tự, tuple chứa một danh sách không thể dùng làm khóa dictionary chỉ vì container bên ngoài là tuple, vì danh sách là thành phần không hash được.

### 5.3. NamedTuple: tuple có nhãn truy cập

Có thể bổ sung tên trường cho tuple:

~~~python
from typing import NamedTuple

class Point(NamedTuple):
    latitude: float
    longitude: float

p = Point(10.5, 106.7)
print(p.latitude, p[0])  # 10.5 10.5
~~~

`NamedTuple` vẫn mang ngữ nghĩa của tuple theo vị trí, đồng thời cung cấp tên thuộc tính để mã dễ đọc hơn. Nhưng nếu API về sau phải thêm/bỏ trường, việc thay đổi cấu trúc tuple có thể làm hỏng mã dựa trên giải cấu trúc theo số lượng thành phần; cần có chính sách tương thích.

### 5.4. “Tuple” có thể có nghĩa khác theo ngữ cảnh

Trong **cơ sở dữ liệu quan hệ**, tuple thường là một hàng/record của quan hệ, được diễn giải thông qua **tập thuộc tính và schema**, chứ không đơn giản đồng nghĩa với tuple theo vị trí của Python. Một **tuple** trong toán học cũng được hiểu là dãy có thứ tự; còn **record** trong hệ kiểu dùng nhãn trường.

Vì vậy, khi đọc tài liệu thuật toán, SQL hoặc lập trình, hãy kiểm tra định nghĩa cụ thể của từ “tuple” thay vì mặc định mọi ngữ cảnh đều dùng cùng một kiểu dữ liệu.

## 6. Cấu trúc lồng nhau: dữ liệu chứa dữ liệu

Một **cấu trúc lồng nhau** được xây dựng khi giá trị của một trường hoặc một phần tử lại là một cấu trúc khác: record chứa record, record chứa list, list chứa record, tuple chứa list, v.v.

Ví dụ một đơn hàng có nhiều dòng:

~~~json
{
  "order_id": "O10",
  "customer": {
    "id": "C05",
    "name": "Lan"
  },
  "shipping": {
    "city": "Da Nang",
    "postal_code": null
  },
  "items": [
    {"product_id": "P07", "quantity": 3, "unit_price": 150000},
    {"product_id": "P21", "quantity": 1, "unit_price": 70000}
  ],
  "paid": false
}
~~~

Ở đây:

- `order_id` và `paid` là scalar ở cấp đơn hàng.
- `customer` và `shipping` là **record lồng trong record**.
- `items` là **danh sách** gồm nhiều record `OrderItem`.
- Mỗi `quantity` và `unit_price` là một scalar trong record con.
- `postal_code` đang hiện diện với giá trị `null`; tình huống này **khác** một record không có khóa `postal_code`.

Có thể mô tả kiểu dữ liệu bằng cú pháp khái niệm:

~~~text
Order = {
    order_id : String,
    customer : Customer,
    shipping : ShippingAddress,
    items    : List<OrderItem>,
    paid     : Boolean
}

Customer = { id: String, name: String }
ShippingAddress = { city: String, postal_code: String | Null }

OrderItem = {
    product_id: String,
    quantity: Integer,
    unit_price: Integer
}
~~~

Cách viết này mới mô tả **hình dạng**. Để thành một đặc tả đầy đủ, còn cần giới hạn giá trị (ví dụ số lượng ít nhất 1), quy tắc bảo toàn tính nhất quán và số lượng phần tử (ví dụ đơn hàng phải có ít nhất một dòng hàng).

### 6.1. Cây cấu trúc và đường dẫn truy cập

Nếu bỏ qua các liên kết tham chiếu/chia sẻ, một tài liệu JSON hợp lệ có thể được xem như một cây các giá trị: object và array là nút chứa, scalar và `null` là nút lá.

~~~text
Order
├── order_id: "O10"
├── customer: Object
│   ├── id: "C05"
│   └── name: "Lan"
├── shipping: Object
│   ├── city: "Da Nang"
│   └── postal_code: null
├── items: Array
│   ├── [0]: Object
│   │   ├── product_id: "P07"
│   │   ├── quantity: 3
│   │   └── unit_price: 150000
│   └── [1]: Object
│       ├── product_id: "P21"
│       ├── quantity: 1
│       └── unit_price: 70000
└── paid: false
~~~

Đường dẫn truy cập thể hiện ý nghĩa:

- `order["customer"]["id"]` lấy mã khách hàng.
- `order["items"][0]["quantity"]` lấy số lượng ở dòng đầu.
- `order["shipping"]["postal_code"]` lấy giá trị đang là `null`/`None` sau khi giải mã sang Python.

Trong JSON, **array có thứ tự**, nên việc đảo hai dòng hàng thay đổi vị trí của chúng. Một JSON object có các trường mang tên, nên ứng dụng không nên phụ thuộc vào thứ tự xuất hiện các khóa để xác định `quantity` hay `product_id`.

### 6.2. Độ sâu và kích thước không giống nhau

Với một cấu trúc lồng nhau, cần phân biệt:

- **Kích thước \(N\):** số nút, số trường, số phần tử hoặc tổng byte được biểu diễn, tùy phép phân tích.
- **Độ sâu \(d\):** số tầng lồng nhau dài nhất tính từ gốc theo quy ước cụ thể.
- **Độ rộng:** số thành phần trực tiếp ở một nút, ví dụ một array có 10.000 phần tử.

Một JSON có một triệu phần tử trong một array có thể **rất rộng nhưng nông**. Một JSON chỉ có một nhánh `{"next": {"next": ...}}` có thể **rất sâu** nhưng ít phần tử. Chi phí duyệt thường phụ thuộc tổng số phần tử; chi phí ngăn xếp khi dùng đệ quy thường phụ thuộc độ sâu.

### 6.3. Lồng nhau không đồng nghĩa dữ liệu có quan hệ định danh

Một record con có thể là:

1. **Giá trị sở hữu bởi record cha**, ví dụ địa chỉ giao hàng được chụp tại thời điểm đặt hàng.
2. **Bản mô tả tạm của một thực thể độc lập**, ví dụ thông tin khách hàng có mã định danh và dữ liệu gốc được quản lý ở nơi khác.
3. **Tham chiếu đến thực thể khác**, ví dụ `customer_id` thay cho sao chép toàn bộ khách hàng.

Ba cách có ý nghĩa khác nhau khi bản ghi nguồn thay đổi. Nếu chỉ nhúng địa chỉ đã được khách chọn tại thời điểm giao dịch, dữ liệu đơn hàng có thể cần giữ **ảnh chụp lịch sử** ngay cả khi khách sửa địa chỉ mặc định về sau.

## 7. JSON, Python và SQL: cùng hình dạng khái niệm, khác ngữ nghĩa cụ thể

### 7.1. Bảng ánh xạ giữa các hệ thống

| Khái niệm | Python phổ biến | JSON | SQL quan hệ |
|---|---|---|---|
| Số nguyên | `int` | `number` cú pháp | `INTEGER`/kiểu số nguyên |
| Số thập phân cần chính xác | `Decimal` | Thường chuỗi hoặc number kèm hợp đồng | `DECIMAL`/`NUMERIC` |
| Boolean | `bool` | `true`/`false` | `BOOLEAN` hoặc quy ước tương ứng |
| Chuỗi | `str` | `string` | `VARCHAR`/`TEXT` |
| Giá trị null | `None` | `null` | `NULL`, nhưng có logic ba giá trị |
| Record có tên trường | `dict`, `dataclass` | `object` | Hàng có tên cột |
| Tuple theo vị trí | `tuple` | Không có loại tuple riêng; thường mã hóa array | Row/tuple theo quan hệ, không hẳn cùng nghĩa |
| Danh sách | `list` | `array` | Thường dùng nhiều hàng liên quan hoặc kiểu array tùy DB |
| Lồng nhau | dict/list/tuple phối hợp | object/array phối hợp | Chuẩn hóa bằng quan hệ, JSON column hoặc cấu trúc khác tùy DB |

Bảng chỉ ra cách **liên hệ khái niệm**, không có nghĩa các loại dữ liệu ở ba hệ thống hoàn toàn tương đương.

### 7.2. JSON có những giới hạn cần tôn trọng

JSON chuẩn có: object, array, string, number, boolean và `null`. JSON **không có** một kiểu tuple riêng, không biểu diễn trực tiếp `set`, `bytes` hoặc một đối tượng Python tùy ý. Một số quy tắc quan trọng:

- Khóa của JSON object là **chuỗi**; không thể trực tiếp xuất dictionary Python có khóa tuple thành JSON object chuẩn.
- Literal `NaN`, `Infinity` không thuộc JSON chuẩn.
- JSON number không tự bảo đảm cách giải mã giữ nguyên số nguyên lớn giữa các ngôn ngữ.
- JSON không tự ghi kiểu ngày tháng, Decimal, tiền tệ hoặc đơn vị đo; các quy ước này phải nằm trong schema/hợp đồng.
- Tên khóa trùng lặp trong cùng object nên bị **tránh**. Hệ thống giải mã có thể xử lý khác nhau; không dựa vào một khóa trùng để mang hai giá trị riêng.

Trong Python:

~~~python
import json

order = {
    "order_id": "O10",
    "customer": {"id": "C05", "name": "Lan"},
    "items": [
        {"product_id": "P07", "quantity": 3, "unit_price": 150_000}
    ],
    "paid": False,
}

wire = json.dumps(order, ensure_ascii=False, allow_nan=False)
restored = json.loads(wire)

print(type(restored))              # <class 'dict'>
print(restored["items"][0]["quantity"])  # 3
~~~

**Lưu ý:** `json.loads` tạo các cấu trúc Python theo cú pháp JSON, **không tự xác minh** đây là một record `Order` hợp lệ về nghiệp vụ.

### 7.3. Khi tuple đi qua JSON, kiểu có thể thay đổi

~~~python
import json

point = (10.5, 106.7)
wire = json.dumps(point)
restored = json.loads(wire)

print(wire)             # [10.5, 106.7]
print(type(restored))   # <class 'list'>
~~~

Cấu trúc JSON array giữ **thứ tự và giá trị số**, nhưng không giữ danh tính kiểu Python `tuple`. Nếu API muốn truyền tọa độ, cần quy định rõ array luôn có **đúng hai phần tử** theo thứ tự nào, hoặc dùng object:

~~~json
{"latitude": 10.5, "longitude": 106.7}
~~~

Record có tên trường thường làm hợp đồng rõ ràng hơn đối với dữ liệu giao tiếp giữa các nhóm phát triển.

### 7.4. SQL: một thực thể có thể nằm trong nhiều bảng

Một mô hình quan hệ điển hình cho ví dụ đơn hàng:

~~~sql
CREATE TABLE orders (
    order_id VARCHAR(40) PRIMARY KEY,
    customer_id VARCHAR(40) NOT NULL,
    paid BOOLEAN NOT NULL
);

CREATE TABLE order_items (
    order_id VARCHAR(40) NOT NULL,
    line_no INTEGER NOT NULL,
    product_id VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 1),
    unit_price INTEGER NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);
~~~

Cú pháp chi tiết và mức hỗ trợ `BOOLEAN`, `CHECK` hay ràng buộc khác tùy DBMS. Ý tưởng là: record đơn hàng chính ở một bảng, các dòng hàng ở bảng khác, nối bằng `order_id`. Một **danh sách lồng nhau** trong API được diễn giải thành **nhiều hàng** ở cơ sở dữ liệu.

- `PRIMARY KEY` giúp nhận diện duy nhất đơn hàng và dòng hàng.
- `FOREIGN KEY` giúp ràng buộc mỗi dòng hàng tham chiếu một đơn hàng có thật.
- `CHECK` mô tả một phần điều kiện miền hợp lệ.
- `line_no` có thể dùng bảo toàn thứ tự dòng nếu thứ tự là yêu cầu nghiệp vụ.

**Quan trọng:** Một bảng SQL không có thứ tự hàng được bảo đảm nếu không có `ORDER BY`. Nếu API cần trả các dòng theo `line_no`, truy vấn phải chỉ định thứ tự đó; không được suy từ vị trí lưu vật lý.

### 7.5. Tuple/hàng trong đại số quan hệ

Trong mô hình quan hệ, một **quan hệ** là tập các tuple theo các thuộc tính của schema, và thao tác `JOIN` ghép những hàng có điều kiện liên kết. Ở mức logic, thứ tự hàng không có vai trò như thứ tự phần tử của list. Đây là lý do “danh sách đơn hàng theo thứ tự” trong API có thể cần một cột vị trí và thao tác sắp xếp khi được tái dựng từ các hàng quan hệ.

## 8. Schema và tính hợp lệ: hình dạng đúng chưa đủ

Một đối tượng có đủ trường `product_id`, `quantity`, `unit_price` chưa chắc là một dòng hàng hợp lệ:

~~~json
{"product_id": "", "quantity": -3, "unit_price": 150000}
~~~

Hình dạng trông như record `OrderItem`, nhưng mã sản phẩm rỗng và số lượng âm có thể vi phạm hợp đồng. Vì vậy cần phân biệt:

1. **Kiểm tra hình dạng (*shape*):** là object/list/scalar? Có những trường nào?
2. **Kiểm tra kiểu (*type*):** mỗi trường có đúng kiểu dự kiến?
3. **Kiểm tra miền (*domain*):** số lượng ít nhất 1, giá không âm, chuỗi không rỗng…
4. **Kiểm tra quan hệ (*cross-field invariant*):** ví dụ giảm giá không vượt tổng, ngày giao không trước ngày tạo theo chính sách.
5. **Kiểm tra tham chiếu (*referential integrity*):** mã khách, mã sản phẩm có tồn tại và được phép dùng không?
6. **Kiểm tra ngữ cảnh:** người gọi có quyền truy cập, trạng thái đơn hàng cho phép hành động này không?

### 8.1. Ví dụ xác thực record lồng nhau ở ranh giới API

Giả sử hợp đồng cho phép một đơn hàng gồm:

- `order_id`: chuỗi không rỗng.
- `customer`: object chứa `id` và `name` là chuỗi không rỗng.
- `items`: danh sách **không rỗng** các object; mỗi dòng chứa mã sản phẩm không rỗng, số lượng nguyên ít nhất 1 và đơn giá VND nguyên không âm.
- `paid`: Boolean; không chấp nhận chuỗi `"false"` thay cho `false`.
- Không cho phép thiếu các trường nêu trên.

Mã minh họa kiểm tra một số điều kiện cốt lõi:

~~~python
from typing import Any

def nonempty_string(value: Any) -> bool:
    return type(value) is str and bool(value.strip())


def validate_order(data: Any) -> dict[str, Any]:
    if type(data) is not dict:
        raise ValueError("Đơn hàng phải là một object")

    required = {"order_id", "customer", "items", "paid"}
    if not required <= data.keys():
        raise ValueError("Thiếu trường bắt buộc")

    if not nonempty_string(data["order_id"]):
        raise ValueError("order_id không hợp lệ")

    if type(data["paid"]) is not bool:
        raise ValueError("paid phải là Boolean")

    customer = data["customer"]
    if type(customer) is not dict:
        raise ValueError("customer phải là object")
    if not nonempty_string(customer.get("id")):
        raise ValueError("customer.id không hợp lệ")
    if not nonempty_string(customer.get("name")):
        raise ValueError("customer.name không hợp lệ")

    items = data["items"]
    if type(items) is not list or not items:
        raise ValueError("items phải là danh sách không rỗng")

    for index, item in enumerate(items):
        if type(item) is not dict:
            raise ValueError(f"items[{index}] phải là object")
        if not nonempty_string(item.get("product_id")):
            raise ValueError(f"items[{index}].product_id không hợp lệ")
        if type(item.get("quantity")) is not int or item["quantity"] < 1:
            raise ValueError(f"items[{index}].quantity không hợp lệ")
        if type(item.get("unit_price")) is not int or item["unit_price"] < 0:
            raise ValueError(f"items[{index}].unit_price không hợp lệ")

    return data


order = {
    "order_id": "O10",
    "customer": {"id": "C05", "name": "Lan"},
    "items": [{"product_id": "P07", "quantity": 3, "unit_price": 150000}],
    "paid": False,
}

validated = validate_order(order)
print(validated["items"][0]["quantity"])  # 3
~~~

Đây chỉ là **bộ kiểm tra minh họa**, không phải thư viện xác thực sản phẩm hoàn chỉnh. Nó chưa cấm trường thừa, chưa chuẩn hóa dữ liệu, chưa giới hạn số dòng/độ dài chuỗi, chưa kiểm tra mã sản phẩm tồn tại và chưa xác định khả năng cập nhật đồng thời. Ngoài ra, hàm trả về **chính đối tượng dictionary đầu vào**, nên người gọi có thể tiếp tục sửa dữ liệu sau khi kiểm tra; nếu cần một giá trị tin cậy không thay đổi, nên sao chép/chuẩn hóa sang mô hình bất biến phù hợp và kiểm soát các tham chiếu lồng nhau.

### 8.2. Vì sao kiểm tra Boolean phải cẩn thận trong Python?

Trong Python:

~~~python
print(isinstance(True, int))  # True
print(True == 1)              # True
~~~

Do `bool` là lớp con của `int`, kiểm tra `isinstance(value, int)` có thể chấp nhận nhầm `True` làm số lượng 1. Nếu đặc tả tách **số lượng nguyên** khỏi **cờ logic**, cần kiểm tra chặt hơn, ví dụ `type(value) is int` như mã trên, hoặc dùng cơ chế schema có quy tắc riêng.

Điều này nhắc rằng **ngữ nghĩa kiểu của ngôn ngữ** không luôn đồng nhất với ngữ nghĩa nghiệp vụ.

### 8.3. Kiểu dữ liệu không tự bảo đảm mọi điều kiện logic

Ngay cả khi dùng static typing, một đối tượng có kiểu đúng vẫn có thể vi phạm:

\[
\sum_{item\in items} item.quantity \times item.unit\_price\le MaxOrderValue.
\]

Ràng buộc này cần **tính toán trên cấu trúc lồng nhau**. Các điều kiện như “ít nhất một dòng”, “tổng giá không vượt giới hạn” hoặc “không có hai dòng trùng mã nếu quy định cấm” phải được viết trong đặc tả và kiểm tra ở nơi thích hợp.

## 9. Trường thiếu, null, giá trị rỗng và giá trị 0

Bốn trường hợp sau có thể mang ý nghĩa khác nhau:

~~~json
{}
~~~

~~~json
{"phone": null}
~~~

~~~json
{"phone": ""}
~~~

~~~json
{"phone": "0"}
~~~

Và với số lượng:

~~~json
{"quantity": 0}
~~~

- **Thiếu trường:** bản ghi không chứa khóa `phone` hoặc `quantity`.
- **Null:** có khóa nhưng giá trị được biểu diễn là không có giá trị cụ thể.
- **Chuỗi rỗng:** có một chuỗi hợp lệ về kiểu, độ dài 0.
- **Số 0:** có một giá trị số cụ thể, không giống null hay thiếu.

Các trường hợp này **không mặc nhiên tương đương**. Một API cập nhật một phần (*PATCH*) có thể quy định:

- **Thiếu trường:** giữ nguyên giá trị cũ.
- **Trường có `null`:** xóa giá trị nếu được phép.
- **Trường có giá trị:** đặt giá trị mới, kể cả số 0 hoặc chuỗi rỗng nếu hợp lệ.

Nếu chỉ kiểm tra `if data.get("quantity")`, thì 0, `None` và thiếu khóa đều bị coi là false, dễ làm mất ý nghĩa.

### 9.1. Phân biệt bằng điều kiện cụ thể

~~~python
payload = {"quantity": 0}

if "quantity" not in payload:
    print("Không có cập nhật quantity")
elif payload["quantity"] is None:
    print("Yêu cầu xóa quantity")
else:
    print("Giá trị cụ thể:", payload["quantity"])  # 0
~~~

Dùng `data.get("field")` một cách thuận tiện khi bạn **chủ động** muốn gộp “vắng mặt” và “có mặt nhưng là None”; không dùng nếu hợp đồng cần phân biệt.

### 9.2. SQL NULL không phải giá trị số 0

Trong SQL, `NULL` thường biểu thị không biết/không có giá trị theo mô hình DBMS và ảnh hưởng logic ba giá trị:

~~~sql
-- Đúng cách tìm các hàng có email NULL:
SELECT user_id
FROM users
WHERE email IS NULL;
~~~

So sánh `email = NULL` không làm việc như so sánh với một chuỗi bình thường; trong SQL chuẩn, kết quả là UNKNOWN, không phải TRUE. Dùng `IS NULL` và `IS NOT NULL` cho mục đích này.

Cần lưu ý `NULL` trong SQL và `null` trong JSON không hoàn toàn đồng nhất trong mọi hợp đồng, đặc biệt khi dữ liệu được ánh xạ qua nhiều hệ thống.

### 9.3. Optional không có nghĩa được phép mọi kiểu sai

Nếu schema cho phép `postal_code: String | Null`, điều đó không có nghĩa `postal_code` có thể là số 123, danh sách, hoặc thiếu trường mà vẫn hợp lệ. **Tùy chọn về sự có mặt** (*optional property*) khác **kiểu cho phép null** (*nullable type*).

Ví dụ có ba thiết kế riêng:

- Trường **bắt buộc, không null**: mọi record phải có `name: String`.
- Trường **bắt buộc, cho null**: phải có `postal_code`, giá trị là chuỗi hoặc null.
- Trường **không bắt buộc**: record có thể bỏ qua `nickname` hoàn toàn; nếu có, kiểu phải đúng.

Hãy quy định cả **hiện diện** và **kiểu giá trị** trong đặc tả, không chỉ đánh dấu “có thể null”.

## 10. Tính bất biến, aliasing và sao chép cấu trúc lồng nhau

Khi một cấu trúc phức hợp nằm trong bộ nhớ, nhiều biến có thể trỏ đến **cùng một đối tượng**. Khi đó thao tác sửa từ một vị trí có thể ảnh hưởng vị trí khác mà người lập trình không ngờ tới.

### 10.1. Gán không nhất thiết tạo bản sao

~~~python
order = {"items": [{"quantity": 1}]}
alias = order

alias["items"][0]["quantity"] = 10

print(order["items"][0]["quantity"])  # 10
print(alias is order)                 # True
~~~

Hai biến trỏ cùng đối tượng dictionary. Nếu cần độc lập, phải xác định **mức độ sao chép**.

### 10.2. Sao chép nông khác sao chép sâu

~~~python
import copy

original = {"items": [{"quantity": 1}]}

shallow = original.copy()
deep = copy.deepcopy(original)

shallow["items"][0]["quantity"] = 5
print(original["items"][0]["quantity"])  # 5: chia sẻ list con

deep["items"][0]["quantity"] = 8
print(original["items"][0]["quantity"])  # 5: deep copy tách các nút con ở ví dụ này
~~~

- **Sao chép nông** (*shallow copy*) tạo container ngoài mới nhưng **giữ tham chiếu** đến các giá trị con.
- **Sao chép sâu** (*deep copy*) cố gắng sao chép đệ quy các cấu trúc con theo quy tắc của ngôn ngữ và đối tượng.

Không nên coi `deepcopy` là phép sao chép “an toàn tuyệt đối” trong mọi tình huống: đối tượng chứa tài nguyên hệ điều hành, kết nối, khóa, lớp tùy biến hoặc tham chiếu đặc biệt có thể không sao chép được hoặc không nên sao chép. Với dữ liệu API chỉ gồm kiểu JSON, sao chép sâu thường dễ hiểu hơn nhưng vẫn có chi phí thời gian/bộ nhớ tỷ lệ cấu trúc được đi qua.

### 10.3. Giá trị mặc định mutable bị chia sẻ

Ví dụ nguy hiểm:

~~~python
class Basket:
    def __init__(self, items=[]):
        self.items = items

a = Basket()
b = Basket()
a.items.append("P07")

print(b.items)  # ['P07']: hai instance chia sẻ list mặc định
~~~

Cách sửa:

~~~python
class Basket:
    def __init__(self, items=None):
        self.items = [] if items is None else list(items)
~~~

Hoặc với `dataclasses`:

~~~python
from dataclasses import dataclass, field

@dataclass
class Basket:
    items: list[str] = field(default_factory=list)
~~~

Đây là vấn đề về **danh tính và tính thay đổi của cấu trúc**, không chỉ cú pháp. Tạo container đúng kiểu chưa đủ nếu các đối tượng vô tình chia sẻ trạng thái.

### 10.4. Immutable ở lớp ngoài không có nghĩa immutable toàn bộ

Một `tuple` hoặc `dataclass(frozen=True)` có thể chứa list hoặc dictionary. Container ngoài cấm gán lại vị trí/trường nhưng không tự chặn thay đổi đối tượng bên trong.

Nếu hệ thống cần một **giá trị bất biến sâu** (*deep immutability*), có thể phải chọn toàn bộ các thành phần bất biến, tránh chia sẻ tham chiếu thay đổi được hoặc dùng một thư viện/mô hình dữ liệu có cam kết rõ ràng.

## 11. Duyệt và biến đổi dữ liệu lồng nhau

Mô hình dữ liệu tốt không chỉ dễ lưu; nó còn làm **thuật toán xử lý dữ liệu** rõ ràng. Với đơn hàng có một danh sách `items`, các thao tác phổ biến là tính tổng, lọc theo điều kiện, biến đổi từng dòng hoặc duyệt tất cả nút trong một tài liệu.

### 11.1. Ví dụ tính tổng một danh sách record

~~~python
def total_vnd(order: dict) -> int:
    # Tiền điều kiện: order đã được validate theo schema bài học.
    return sum(
        item["quantity"] * item["unit_price"]
        for item in order["items"]
    )


order = {
    "order_id": "O10",
    "items": [
        {"product_id": "P07", "quantity": 3, "unit_price": 150_000},
        {"product_id": "P21", "quantity": 1, "unit_price": 70_000},
    ],
}

print(total_vnd(order))  # 520000
~~~

Với \(n\) dòng hàng, nếu truy cập trường và phép nhân/cộng trên số nguyên máy được xem là thao tác hằng số, thời gian là \(\Theta(n)\), bộ nhớ phụ vòng duyệt có thể là \(O(1)\). Với số nguyên nhiều bit, chi phí phép nhân/cộng tăng theo độ dài bit; đây là **giả định mô hình tính toán**, không phải một bảo đảm tuyệt đối của mọi runtime.

**Quan trọng:** Hàm giả định dữ liệu đã được xác thực. Nếu `quantity` là chuỗi, giá trị âm, `items` không phải list hoặc có trường thiếu, hành vi sẽ không thỏa hợp đồng mong muốn. Việc truyền vào đúng **hình dạng bên ngoài** chưa tự bảo đảm các giá trị con hợp lệ.

### 11.2. Lọc và ánh xạ (*filter/map*)

Ví dụ chỉ lấy mã của những mặt hàng có số lượng từ 2 trở lên:

~~~python
def products_with_quantity_at_least_2(order: dict) -> list[str]:
    return [
        item["product_id"]
        for item in order["items"]
        if item["quantity"] >= 2
    ]
~~~

Với dữ liệu hợp lệ, mỗi dòng được kiểm tra một lần. Nếu có \(n\) dòng hàng và \(k\) dòng phù hợp:

- Thời gian là \(O(n)\) theo số dòng, chưa tính chi phí tạo chuỗi hoặc xử lý khóa phức tạp.
- Danh sách kết quả chứa \(k\) mã, cần không gian \(O(k)\) cho các tham chiếu hoặc dữ liệu tương ứng.
- Mô hình record có trường tên rõ làm mã dễ hiểu hơn so với tuple mà phải nhớ `item[1]` là quantity và `item[0]` là product_id.

### 11.3. Duyệt cấu trúc không biết trước hình dạng

Một tài liệu JSON có thể chứa object, array hoặc scalar ở nhiều tầng. Với mục tiêu đếm số **nút** của cây giá trị JSON, có thể định nghĩa:

\[
size(v)=
\begin{cases}
1,&v\text{ là nút scalar/null},\\
1+\sum_i size(v_i),&v\text{ là array hoặc object}.
\end{cases}
\]

Mỗi container được tính một nút và mỗi phần tử/giá trị con lại được đếm đệ quy. Với object, **khóa không được tính là nút riêng** theo quy ước này; nếu muốn tính cả khóa, phải định nghĩa kích thước khác.

~~~python
def count_nodes_json(value) -> int:
    if isinstance(value, dict):
        return 1 + sum(count_nodes_json(v) for v in value.values())
    if isinstance(value, list):
        return 1 + sum(count_nodes_json(v) for v in value)
    return 1


document = {
    "a": 1,
    "b": [True, None],
}
print(count_nodes_json(document))  # 5
~~~

Có các nút: object gốc, giá trị 1, array, true, null — **tổng cộng 5 nút**, đúng với kết quả in ra. Cần **thống nhất phép đếm** trước khi kiểm tra công thức hoặc lời giải; chẳng hạn không nhầm số trường/khóa với số nút giá trị.

Với cây JSON có \(N\) nút và độ sâu tối đa \(d\), thuật toán duyệt mỗi nút một lần có thời gian \(O(N)\) trong mô hình chi phí truy cập/điều khiển hằng số; ngăn xếp đệ quy dùng \(O(d)\) không gian phụ, chưa tính chi phí của generator và kiểu số đếm. Với dữ liệu cực sâu, lời gọi đệ quy trong Python có thể chạm giới hạn ngăn xếp; có thể dùng ngăn xếp tường minh hoặc giới hạn độ sâu được kiểm tra từ đầu.

### 11.4. Khi có tham chiếu hoặc chu trình

JSON như cú pháp trao đổi dữ liệu là cấu trúc cây giá trị; nhưng một đồ thị đối tượng Python có thể có **tham chiếu chia sẻ** hoặc **chu trình**:

~~~python
a: list = []
a.append(a)  # a[0] trỏ lại chính a
~~~

Dùng hàm đệ quy ở trên với `a` sẽ lặp vô hạn ở mức logic và thường gây lỗi độ sâu trong runtime. Một thuật toán duyệt **đồ thị đối tượng** có thể cần tập `visited` dựa trên danh tính đối tượng, cùng quy tắc “đếm mỗi đối tượng một lần” hay “đếm mỗi lần xuất hiện của tham chiếu”. Hai quy tắc này cho kết quả khác nhau khi có chia sẻ tham chiếu.

Vì vậy, “dữ liệu lồng nhau” có thể mô tả một **cây giá trị** hoặc một **đồ thị đối tượng**, tùy mô hình lưu trữ. Không tự giả định mọi cấu trúc có thể duyệt như cây không chu trình.

## 12. Chọn cách mô hình hóa: nhúng dữ liệu, dùng tham chiếu hay tách bảng?

Cùng quan hệ “đơn hàng có nhiều dòng hàng” có ít nhất ba cách lưu trữ phổ biến:

1. Nhúng danh sách dòng hàng trực tiếp trong một tài liệu đơn hàng.
2. Lưu mã tham chiếu đến các bản ghi riêng biệt.
3. Dùng các bảng quan hệ `orders` và `order_items` với khóa ngoại.

Không có cách nào tốt nhất cho mọi hệ thống; lựa chọn phụ thuộc **tính nhất quán, kích thước, truy vấn và vòng đời dữ liệu**.

### 12.1. Nhúng record con

~~~json
{
  "order_id": "O10",
  "items": [
    {"product_id": "P07", "quantity": 3},
    {"product_id": "P21", "quantity": 1}
  ]
}
~~~

**Phù hợp khi:** dữ liệu con thường được đọc cùng dữ liệu cha, kích thước giới hạn và vòng đời phụ thuộc vào cha.

**Đánh đổi:** cập nhật một phần tử có thể cần thao tác trên tài liệu lớn hơn tùy hệ lưu trữ; sao chép nhiều lần có thể gây dư thừa; tài liệu quá lớn có thể vượt giới hạn lưu trữ hoặc truyền mạng.

### 12.2. Tham chiếu tới record độc lập

~~~json
{
  "order_id": "O10",
  "customer_id": "C05",
  "item_ids": ["L01", "L02"]
}
~~~

**Phù hợp khi:** bản ghi con cần vòng đời độc lập, được tham chiếu nhiều nơi, hoặc cập nhật thường xuyên.

**Đánh đổi:** cần truy xuất thêm dữ liệu, bảo đảm tham chiếu hợp lệ và quyết định hành vi khi đối tượng nguồn bị đổi hoặc xóa.

### 12.3. Chuẩn hóa trong mô hình quan hệ

Bảng `orders` lưu đơn hàng, bảng `order_items` lưu từng dòng, khóa ngoại bảo đảm quan hệ. Khi cần dựng lại response lồng nhau, ứng dụng thực hiện truy vấn và **gom nhóm** dòng theo `order_id`.

Điều này giúp tách các loại dữ liệu và sử dụng ràng buộc quan hệ, nhưng có thể phát sinh chi phí JOIN, số lượt truy vấn và logic dựng lại cấu trúc. Một chiến lược truy vấn kém có thể tạo vấn đề **N+1 queries**: lấy danh sách \(N\) đơn hàng rồi gửi thêm một truy vấn riêng cho từng đơn để lấy dòng hàng, gây nhiều round-trip. Có thể dùng truy vấn JOIN hoặc lấy theo lô khi phù hợp.

### 12.4. Bảng đối chiếu quyết định

| Câu hỏi thiết kế | Thiên về nhúng | Thiên về tham chiếu/tách bảng |
|---|---|---|
| Dữ liệu con được đọc cùng cha? | Thường xuyên | Ít thường xuyên |
| Dữ liệu con có vòng đời độc lập? | Ít | Có |
| Nhiều thực thể cùng tham chiếu một dữ liệu? | Hiếm | Thường xuyên |
| Kích thước danh sách con có thể cực lớn? | Cần giới hạn chặt | Dễ phân tách/phân trang hơn |
| Cần cập nhật/kiểm tra ràng buộc quan hệ? | Phụ thuộc khả năng hệ lưu trữ | DB quan hệ có nhiều công cụ |
| Cần snapshot lịch sử tại thời điểm giao dịch? | Nhúng bản sao có thể phù hợp | Cần quy tắc version/snapshot |

Không nên chọn chỉ vì “JSON là hiện đại” hoặc “SQL là chuẩn”. **Ý nghĩa và thao tác thực tế** mới là cơ sở chọn mô hình.

## 13. Phát triển schema theo thời gian

Dữ liệu hiếm khi đứng yên. Phiên bản đầu của ứng dụng chỉ có `name`; phiên bản sau có thêm `nickname` hoặc `locale`. Nếu schema thay đổi, chương trình cũ và mới có thể cùng tồn tại trong thời gian triển khai.

### 13.1. Thay đổi nào thường an toàn hơn?

| Thay đổi | Rủi ro |
|---|---|
| Thêm một trường tùy chọn, quy định rõ mặc định | Thường dễ tương thích hơn nếu bên nhận cho phép trường lạ |
| Đổi tên trường bắt buộc | Bên nhận cũ có thể không tìm thấy trường |
| Đổi kiểu `quantity` từ integer sang string | Bên nhận có thể tính toán sai hoặc từ chối |
| Đổi thứ tự tuple `(lat, lon)` thành `(lon, lat)` | Nguy hiểm: kiểu vẫn đúng nhưng nghĩa bị đảo |
| Đổi `null` thành thiếu trường hoặc ngược lại | Có thể thay đổi logic cập nhật và kiểm tra hợp lệ |
| Thêm enum value mới | Bên nhận có exhaustive switch có thể không xử lý được |
| Thay đổi đơn vị tiền hoặc thời gian | Có thể gây lỗi nghiệp vụ dù dữ liệu vẫn giải mã được |

“Thêm một trường tùy chọn” **không tự động tương thích** nếu phía nhận cũ từ chối mọi trường lạ. Tính tương thích phụ thuộc hợp đồng parser, validation và hệ thống đang được triển khai.

### 13.2. Phiên bản hóa và chuyển đổi dữ liệu

Một số lựa chọn:

- Gắn trường `schema_version` và định nghĩa bộ chuyển đổi từ phiên bản cũ sang phiên bản mới.
- Cho trường mới giá trị mặc định rõ nghĩa nếu **thiếu** trong dữ liệu cũ.
- Duy trì một giai đoạn **đọc được cả hai phiên bản** trước khi bỏ định dạng cũ.
- Thực hiện migration dữ liệu trong cơ sở dữ liệu với khả năng kiểm tra và rollback phù hợp.
- Kiểm thử các trường hợp dữ liệu cũ: thiếu trường, null, giá trị enum cũ, các quan hệ được thay đổi.

Ví dụ record có thể chuyển đổi:

~~~python
def migrate_profile(record: dict) -> dict:
    version = record.get("schema_version", 1)

    if version == 1:
        return {
            "schema_version": 2,
            "name": record["name"],
            "nickname": None,  # quy định: phiên bản cũ chưa có nickname
        }

    if version == 2:
        return dict(record)

    raise ValueError("Phiên bản schema chưa được hỗ trợ")
~~~

Mã chỉ minh họa cách **tách bước chuyển đổi**; chưa xác thực tên, kiểu, trường thừa, giá trị null và quy tắc dữ liệu khác. Quan trọng là chuyển đổi không được âm thầm đoán ý nghĩa khi dữ liệu cũ không đủ thông tin.

### 13.3. Tại sao record dễ mở rộng hơn tuple theo vị trí trong API?

Với record:

~~~json
{"latitude": 10.5, "longitude": 106.7}
~~~

thêm `altitude` có thể được diễn đạt bằng trường tên mới, và bên nhận cũ có thể bỏ qua nếu hợp đồng cho phép. Với tuple:

~~~json
[10.5, 106.7]
~~~

thêm phần tử thứ ba tạo:

~~~json
[10.5, 106.7, 42]
~~~

Một bên nhận dùng giải cấu trúc đúng 2 phần tử có thể lỗi; một bên nhận không kiểm tra độ dài có thể bỏ qua dữ liệu mới. Cả hai phương án đều cần **quy ước version**, nhưng record gắn tên thường làm quá trình mở rộng ít mơ hồ hơn.

## 14. Hình dạng dữ liệu ảnh hưởng chi phí thuật toán và bộ nhớ

Một thiết kế dữ liệu có thể rất dễ đọc nhưng chưa chắc phù hợp với thao tác được thực hiện hàng triệu lần. Khi đánh giá, cần phân biệt **ý nghĩa của dữ liệu**, **bố cục bộ nhớ**, **cách lưu trữ** và **chi phí theo mô hình**.

### 14.1. Chi phí truy cập theo loại cấu trúc

| Thao tác | Mô hình chi phí điển hình | Điều kiện |
|---|---|---|
| Lấy `tuple[i]` hoặc `list[i]` | \(O(1)\) | Chỉ số hợp lệ, truy cập mảng trong RAM |
| Lấy `record.field` trên object có bố cục cố định | Thường \(O(1)\) | Mô hình truy cập trường cố định |
| Lấy `dict[key]` | Kỳ vọng \(O(1)\) | Mô hình băm phù hợp, chi phí băm/so sánh khóa được xét |
| Duyệt `list` dài \(n\) | \(\Theta(n)\) | Xử lý mỗi phần tử với chi phí hằng số |
| Tìm record theo khóa trong danh sách \(n\) phần tử | \(O(n)\) trường hợp xấu | Chưa có chỉ mục khác |
| Tìm record qua bản đồ `id -> record` | Kỳ vọng \(O(1)\) cho tra cứu trong RAM | Cần xây bản đồ, quản lý cập nhật và va chạm |
| Duyệt tài liệu cây có \(N\) nút | \(O(N)\) | Mỗi nút được xử lý một lần |
| Sao chép sâu cây giá trị có \(N\) nút | Thường \(O(N)\) | Không xét chi phí tùy biến và nội dung scalar dài |
| Mã hóa/giải mã JSON dài \(B\) byte | Thường kỳ vọng/điển hình tuyến tính theo \(B\) | Phụ thuộc parser, độ sâu, kiểm tra và cấp phát |

**Không đánh đồng** số thao tác truy cập với số byte phải đọc. Lấy một trường chứa chuỗi dài có thể rẻ nếu chỉ lấy tham chiếu; **mã hóa hoặc sao chép nội dung** chuỗi ấy lại phải xử lý nhiều byte.

### 14.2. Độ rộng và độ sâu tạo những rủi ro khác nhau

Xét hai tài liệu:

- A: một array chứa một triệu số.
- B: một chuỗi record lồng nhau sâu hàng chục nghìn tầng.

Cả hai có thể lớn, nhưng A chủ yếu gây chi phí **tổng phần tử và bộ nhớ**, trong khi B đặc biệt gây rủi ro **độ sâu đệ quy và giới hạn parser**. Khi đọc dữ liệu từ nguồn không tin cậy, cần xem xét giới hạn:

- Kích thước payload tính bằng byte.
- Độ sâu cấu trúc lồng nhau.
- Số phần tử array và số thuộc tính object.
- Độ dài của chuỗi/khóa.
- Số lượng đối tượng được tạo khi giải mã.
- Thời gian dành cho giải mã và kiểm tra hợp lệ.

Bộ kiểm tra được viết đúng về mặt logic vẫn có thể bị **cạn tài nguyên** nếu cho phép cấu trúc quá lớn hoặc quá sâu. Giới hạn này nên thuộc đặc tả đầu vào của API, không chỉ dựa vào mặc định của thư viện.

### 14.3. Array of Structures (AoS) và Structure of Arrays (SoA)

Hai cách lưu cùng một tập điểm trong RAM:

**AoS — danh sách các bản ghi:**

~~~python
points_aos = [
    {"x": 1.0, "y": 2.0},
    {"x": 3.0, "y": 4.0},
    {"x": 5.0, "y": 6.0},
]
~~~

**SoA — bản ghi gồm các cột/danh sách:**

~~~python
points_soa = {
    "x": [1.0, 3.0, 5.0],
    "y": [2.0, 4.0, 6.0],
}
~~~

Cả hai có thể biểu diễn cùng các điểm, **nếu** có bất biến `len(x) == len(y)` và phần tử cùng chỉ số thuộc cùng một điểm.

- AoS dễ xử lý **một điểm đầy đủ**: record nào có `x` và `y` của điểm đó.
- SoA có thể thuận lợi khi **xử lý một trường cho nhiều điểm** và sử dụng mảng số liên tục, SIMD hoặc xử lý theo cột trong các hệ thống hỗ trợ.

Tuy nhiên, ví dụ Python dùng các `dict` và `list` thông thường **không tự bảo đảm** bố cục nhớ tối ưu cho SIMD; lợi ích SoA phụ thuộc thư viện, phần cứng và cách biểu diễn số. Mục tiêu chính là hiểu rằng **mô hình logic giống nhau có thể có bố cục vật lý và hiệu năng khác nhau**.

### 14.4. Dữ liệu lặp lại và chi phí lưu trữ

Giả sử có một triệu đơn hàng; mỗi đơn nhúng toàn bộ thông tin hồ sơ khách. Nếu cùng khách hàng có hàng nghìn đơn, việc nhúng toàn bộ dữ liệu thay đổi thường xuyên có thể lặp rất nhiều byte.

Ngược lại, chỉ lưu `customer_id` giúp giảm trùng dữ liệu, nhưng lúc đọc đơn hàng phải lấy thêm thông tin khách. Đôi khi sản phẩm cố ý lưu cả **mã tham chiếu** và **bản chụp thông tin giao hàng** vì cần biết dữ liệu tại thời điểm tạo đơn.

Phân tích cần trả lời: dữ liệu nào là **sự thật hiện tại**, dữ liệu nào là **lịch sử bất biến**, dữ liệu nào cần cập nhật cùng nhau và dữ liệu nào thường được truy vấn cùng nhau.

## 15. Quy trình chọn mô hình dữ liệu theo bài toán

Có thể áp dụng quy trình sau khi thiết kế một API, một hàm hoặc một tập dữ liệu:

1. **Xác định thực thể và giá trị:** đơn hàng, dòng hàng, khách hàng, tọa độ, trạng thái…
2. **Tách thuộc tính vô hướng:** kiểu, đơn vị, miền hợp lệ, quy tắc làm tròn và tính chính xác.
3. **Phân biệt nhãn với vị trí:** các trường có tên riêng phù hợp record; vài thành phần theo vị trí cố định có thể phù hợp tuple.
4. **Xác định số lượng:** một record con, danh sách nhiều record, tập giá trị duy nhất hay bản đồ theo khóa?
5. **Định nghĩa quan hệ và vòng đời:** con sở hữu bởi cha, tham chiếu đến thực thể khác, hay dữ liệu snapshot?
6. **Viết schema:** trường bắt buộc, tùy chọn, nullable, kiểu, giá trị biên, quy tắc liên trường.
7. **Xem các thao tác chủ đạo:** tìm theo mã, đọc toàn bộ record, duyệt mọi phần tử, lọc theo thuộc tính, cập nhật từng dòng?
8. **Chọn biểu diễn và cách lưu:** object/array JSON, class Python, bảng quan hệ, tài liệu lồng nhau, chỉ mục.
9. **Xét vòng đời schema:** thêm trường mới, tương thích phiên bản, dữ liệu cũ, chính sách xóa/thay đổi tham chiếu.
10. **Kiểm tra tài nguyên và bảo mật:** giới hạn byte/độ sâu, nguồn dữ liệu đáng tin, phân quyền và dữ liệu nhạy cảm.
11. **Viết kiểm thử dựa trên schema:** trường thiếu, null, sai kiểu, chuỗi rỗng, số âm, danh sách rỗng, cấu trúc rất sâu và dữ liệu cũ.

### 15.1. Ví dụ chọn mô hình cho kết quả geocoding

Một dịch vụ trả tọa độ địa lý. Hai thiết kế:

~~~json
[10.5, 106.7]
~~~

~~~json
{"latitude": 10.5, "longitude": 106.7}
~~~

Nếu giao thức được dùng nội bộ, hai thành phần luôn cố định và đã có hợp đồng chặt, tuple/array có thể ngắn gọn. Nếu là API công khai cho nhiều nhóm, record có nhãn tránh nhầm thứ tự và dễ thêm trường như `accuracy_meters`.

Ở cả hai dạng, cần xác định:

- Đơn vị và hệ tọa độ (ví dụ độ trong hệ WGS84 nếu đó là hợp đồng).
- Miền latitude/longitude phù hợp.
- Giá trị thiếu, null hoặc lỗi khi không định vị được.
- Độ chính xác của kết quả.
- Quy tắc làm tròn/chuẩn hóa và dữ liệu phiên bản cũ.

Chỉ thay ngoặc vuông bằng ngoặc nhọn **không giải quyết** những vấn đề này.

### 15.2. Ví dụ chọn mô hình cho kết quả hàm

Một hàm phân tích một dòng văn bản trả cả số từ và số ký tự:

~~~python
def analyze_text(text: str) -> tuple[int, int]:
    return len(text.split()), len(text)
~~~

Một tuple hai phần tử là ngắn gọn khi người gọi giải cấu trúc ngay:

~~~python
word_count, codepoint_count = analyze_text("Xin chào")
~~~

Nhưng trong API lớn, nếu dữ liệu sẽ có thêm số byte UTF-8, số câu hoặc thống kê khác, một record:

~~~python
{
    "word_count": 2,
    "codepoint_count": 8,
    "utf8_byte_count": 9
}
~~~

sẽ diễn đạt rõ hơn từng thuộc tính. Các con số trong ví dụ phụ thuộc quy ước tách từ và Unicode; đừng gọi số code point hay số byte là “số ký tự người dùng nhìn thấy” nếu chưa định nghĩa tiêu chí.

### 15.3. Phân chia trách nhiệm kiểm tra dữ liệu

Trong một ứng dụng nhiều tầng, các phép kiểm tra có thể nằm ở:

- **Lớp tiếp nhận API:** xác thực cú pháp, kiểu, kích thước, trường bắt buộc.
- **Lớp nghiệp vụ:** kiểm tra quy tắc liên trường, trạng thái đơn hàng, quyền thực hiện.
- **Lớp lưu trữ:** ràng buộc khóa, uniqueness, khóa ngoại, điều kiện toàn vẹn và giao dịch.

Không phải quy tắc nào cũng chỉ cần kiểm tra một lần ở đầu luồng. Ví dụ số lượng tồn kho có thể thay đổi giữa lúc API kiểm tra và lúc ghi dữ liệu; ràng buộc quan trọng cần được bảo đảm **tại thời điểm cập nhật trong giao dịch phù hợp**.

## 16. Những lỗi mô hình hóa thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Xem mọi giá trị đều là scalar đơn giản | Bỏ qua chuỗi dài, tiền chính xác hoặc miền giá trị | Nêu cấp trừu tượng, kiểu và đơn vị |
| Dùng tuple nhưng không ghi thứ tự | Nhầm latitude/longitude hoặc năm/tháng/ngày | Tạo type/record có tên hoặc hợp đồng vị trí rõ |
| Xem mọi `dict` là record hợp lệ | Thiếu trường, sai kiểu hoặc sai miền | Xác thực schema và bất biến |
| Nhầm record với map tùy ý | Giả định tập khóa cố định trong khi map thay đổi | Quy định schema cố định hay ánh xạ động |
| Nhầm tuple Python với SQL tuple | Hiểu sai ý nghĩa thứ tự và schema | Dựa vào định nghĩa của từng mô hình |
| Coi mọi array là danh sách thuần nhất | Không phát hiện array hỗn hợp sai quy tắc | Quy định kiểu và số lượng phần tử |
| Đồng nhất trường thiếu với null | PATCH vô tình xóa hoặc giữ dữ liệu sai | Kiểm tra hiện diện và giá trị riêng |
| Đồng nhất 0 với dữ liệu rỗng | Mất thông tin số lượng/tiền bằng 0 | So sánh theo kiểu và ý nghĩa |
| Tin `TypedDict` tự kiểm tra JSON | Dữ liệu sai đi qua ranh giới tin cậy | Thêm validation thời gian chạy |
| Tin `frozen=True` là bất biến sâu | Danh sách con vẫn bị sửa | Chọn thành phần bất biến hoặc sao chép đúng |
| Sao chép nông mà nghĩ đã tách toàn bộ | Sửa record con ảnh hưởng bản gốc | Dùng sao chép sâu hoặc tạo lại cấu trúc theo ý đồ |
| Dùng list mặc định trong tham số | Các lần gọi chia sẻ cùng list | Tạo list mới mỗi lần |
| Đệ quy trên dữ liệu có chu trình | Duyệt vô hạn hoặc tràn ngăn xếp | Định nghĩa đồ thị và quy tắc visited |
| Duyệt tài liệu cực sâu không có giới hạn | Cạn tài nguyên hoặc lỗi parser | Giới hạn độ sâu/kích thước |
| Chỉ tính số record, bỏ độ dài byte | Đánh giá thấp chi phí giải mã/truyền | Nêu \(N\), \(B\), độ sâu và kích thước khóa |
| Nhúng bản ghi thay đổi thường xuyên vào nhiều nơi | Cập nhật không đồng nhất | Tham chiếu hoặc chính sách snapshot/version |
| Chuyển tuple thành JSON rồi mong còn tuple | Bên nhận nhận list/array | Quy định schema và chuyển đổi rõ |
| Giả định hàng SQL có thứ tự | Dữ liệu hiển thị thay đổi thứ tự | Dùng cột vị trí và `ORDER BY` |
| Thêm trường nhưng không xét client cũ | Client từ chối hoặc giải mã sai | Phiên bản hóa và kiểm thử tương thích |

## 17. Bài luyện tập có lời giải định hướng

Các bài dưới đây yêu cầu nhận diện **hình dạng dữ liệu** và diễn giải **ý nghĩa của nó**, không chỉ nhớ tên kiểu. Khi giải, hãy nêu rõ giả định về schema, các điều kiện hợp lệ và phần việc hệ thống phải thực hiện.

### Bài 1 — Phân loại dữ liệu

Cho các giá trị sau:

~~~python
a = 7
b = "P07"
c = (2026, 12, 1)
d = {"name": "Lan", "age": 20}
e = [{"name": "Lan"}, {"name": "Minh"}]
f = {"tags": ["new", "sale"], "profile": {"active": True}}
~~~

**Yêu cầu:** Chỉ ra scalar, tuple, record và cấu trúc lồng nhau.

**Hướng giải:** `a` và `b` là scalar ở cấp mô hình; `c` là tuple ba thành phần theo vị trí; `d` là một record có tên trường; `e` là danh sách các record, tức cấu trúc lồng nhau; `f` là record có list và record con nên cũng là cấu trúc lồng nhau. Dù `b` là chuỗi gồm nhiều ký tự, ở cấp schema mã sản phẩm nó có thể được coi là một scalar.

### Bài 2 — Thứ tự tuple và tính rõ nghĩa

Một API trả:

~~~json
[10.5, 106.7]
~~~

Client A hiểu `[latitude, longitude]`, client B hiểu `[longitude, latitude]`.

**Yêu cầu:** Vì sao kiểm tra “array có hai số thực” chưa đủ? Đề xuất định dạng ít mơ hồ hơn.

**Hướng giải:** Hai client đều có dữ liệu hợp lệ về **hình dạng**, nhưng diễn giải khác nhau về **ý nghĩa từng vị trí**. Có thể đổi sang record:

~~~json
{"latitude": 10.5, "longitude": 106.7}
~~~

Dù vậy vẫn cần đặc tả đơn vị, hệ tọa độ và miền giá trị, không chỉ thêm tên trường.

### Bài 3 — Schema không tự xác thực số lượng

Cho record:

~~~json
{"product_id": "P07", "quantity": -2, "unit_price": 10000}
~~~

**Yêu cầu:** Record có đúng hình dạng `OrderItem` không? Có hợp lệ về nghiệp vụ nếu số lượng phải ít nhất 1 không?

**Hướng giải:** Record có ba trường và các giá trị đúng loại cơ bản (chuỗi, số, số), nhưng `quantity=-2` vi phạm điều kiện miền `quantity>=1`. Kiểm tra **schema hình dạng** và **ràng buộc nghiệp vụ** là hai bước liên quan nhưng khác nhau.

### Bài 4 — Trường thiếu hay null?

Một API `PATCH` cho phép cập nhật biệt danh; đặc tả yêu cầu:

- Không gửi `nickname`: không thay đổi.
- Gửi `nickname: null`: xóa biệt danh.
- Gửi `nickname: "Lan"`: đặt giá trị “Lan”.

**Yêu cầu:** Vì sao chỉ dùng `payload.get("nickname") is None` là sai?

**Hướng giải:** `get` mặc định trả `None` khi khóa thiếu **và** khi có khóa nhưng giá trị `None`. Vì hai trường hợp có ý nghĩa khác nhau nên phải dùng `"nickname" in payload` trước khi xem giá trị. Có thể kiểm tra thứ tự: thiếu khóa, rồi `is None`, sau đó kiểm tra kiểu chuỗi/độ dài.

### Bài 5 — Danh sách có phần tử và danh sách rỗng

Đơn hàng có trường `items` là danh sách các dòng hàng. Đặc tả yêu cầu “ít nhất một dòng và mỗi dòng có số lượng ít nhất 1”.

**Yêu cầu:** Viết điều kiện logic cơ bản và giải thích vì sao kiểm tra “mọi dòng đều hợp lệ” chưa đủ.

**Hướng giải:** Với danh sách \(L\):

\[
|L|\ge1
\quad\land\quad
\forall item\in L,\ item.quantity\ge1.
\]

Chỉ dùng `all(item["quantity"] >= 1 for item in items)` sẽ trả `True` khi `items=[]` vì mệnh đề phổ quát đúng trên tập rỗng. Cần kết hợp điều kiện **không rỗng**.

### Bài 6 — Tuple bất biến nhưng phần tử thay đổi

~~~python
x = ([1, 2], "A")
x[0].append(3)
~~~

**Yêu cầu:** Đoạn mã trên có thể thực hiện được không? `x` còn bất biến không?

**Hướng giải:** Có thể thực hiện: `tuple` không cho gán lại vị trí, nhưng phần tử ở vị trí 0 là một list có thể thay đổi. Kết quả thành `([1,2,3], "A")`. Bất biến của container **không phải bất biến sâu**.

### Bài 7 — Sao chép nông có tách dữ liệu con không?

~~~python
original = {"items": [{"quantity": 1}]}
copy_1 = original.copy()
copy_1["items"][0]["quantity"] = 4
~~~

**Yêu cầu:** `original["items"][0]["quantity"]` bằng bao nhiêu? Đề xuất cách tránh chia sẻ.

**Hướng giải:** Bằng `4` vì bản sao nông vẫn tham chiếu đến list và record con. Có thể dùng `copy.deepcopy` cho cấu trúc JSON-like trong phạm vi thích hợp, hoặc xây dựng bản sao có chủ đích (ví dụ tạo lại list và từng record), cân nhắc hiệu năng.

### Bài 8 — Lỗi tham số mặc định mutable

~~~python
def collect(x, values=[]):
    values.append(x)
    return values

print(collect(1))
print(collect(2))
~~~

**Yêu cầu:** Hai lần gọi trả gì? Sửa để mỗi lần gọi không truyền `values` có một danh sách mới.

**Hướng giải:** Kết quả lần một `[1]`, lần hai `[1,2]` vì cả hai lần dùng cùng list mặc định. Sửa:

~~~python
def collect(x, values=None):
    if values is None:
        values = []
    values.append(x)
    return values
~~~

Nếu hàm cần bảo đảm không sửa danh sách người gọi truyền vào, phải sao chép riêng và ghi rõ hợp đồng khác với mã trên.

### Bài 9 — JSON có giữ nguyên tuple không?

~~~python
import json

before = (1, "A")
after = json.loads(json.dumps(before))
~~~

**Yêu cầu:** Kiểu của `after` là gì? Việc kiểm tra `before == after` cho kết quả nào?

**Hướng giải:** `after` là `list` chứa `[1, "A"]`; JSON array không có nhãn kiểu tuple. Trong Python, `(1, "A") == [1, "A"]` là `False` vì kiểu container khác nhau. Nếu cần giữ ý nghĩa tuple, phải chuyển đổi theo schema sau khi giải mã, kèm kiểm tra số lượng/kiểu/vị trí.

### Bài 10 — Tính tổng từ danh sách bản ghi

Cho:

~~~json
{
  "items": [
    {"quantity": 2, "unit_price": 50000},
    {"quantity": 3, "unit_price": 20000}
  ]
}
~~~

**Yêu cầu:** Tính tổng tiền; xác định cấu trúc từng cấp và số lượt cần để duyệt tất cả dòng hàng.

**Hướng giải:** Record ngoài có trường `items` là list, mỗi phần tử là record chứa hai scalar. Tổng:

\[
2\times50000+3\times20000=160000\text{ VND}.
\]

Có 2 dòng; tổng quát với \(n\) dòng, duyệt một lượt dùng \(n\) lần nhân và khoảng \(n\) lần cộng theo mô hình cộng số nguyên máy. Thời gian \(\Theta(n)\), bộ nhớ phụ có thể \(O(1)\).

### Bài 11 — Cấu trúc cây và chi phí duyệt

Giả sử tài liệu:

~~~json
{"a": 1, "b": [true, null]}
~~~

Quy ước **mỗi object, mỗi array và mỗi giá trị scalar/null tính là một nút; khóa object không tính thành nút**.

**Yêu cầu:** Có bao nhiêu nút và độ sâu của tài liệu theo quy ước gốc ở độ sâu 0?

**Hướng giải:** Có **5 nút**: object gốc, scalar 1, array, scalar true, null. Độ sâu lớn nhất là **2**: object gốc ở mức 0, array ở mức 1, các phần tử trong array ở mức 2. Thuật toán đệ quy duyệt mỗi nút một lần có công việc \(O(N)\), dùng ngăn xếp \(O(d)\) theo độ sâu, trong mô hình thông thường.

### Bài 12 — Từ JSON lồng nhau sang bảng quan hệ

Một đơn hàng có `order_id="O10"` và ba dòng hàng theo thứ tự.

**Yêu cầu:** Gợi ý hai bảng SQL và cách tái dựng đúng thứ tự dòng hàng trong API.

**Hướng giải:** Bảng `orders(order_id, ...)` có khóa chính `order_id`; bảng `order_items(order_id, line_no, product_id, quantity, ...)` có khóa ghép `(order_id,line_no)` và khóa ngoại `order_id`. Khi đọc cần truy vấn các dòng của đơn và `ORDER BY line_no`, sau đó dựng list record. Không dựa vào thứ tự hàng SQL không có `ORDER BY`.

### Bài 13 — Phiên bản schema

API v1 trả:

~~~json
{"name": "Lan"}
~~~

API v2 thêm trường `nickname` có thể null:

~~~json
{"name": "Lan", "nickname": null}
~~~

**Yêu cầu:** Vì sao có thể cần chuyển đổi dữ liệu? Thêm trường mới có chắc tương thích mọi client cũ không?

**Hướng giải:** Record v1 **thiếu** `nickname` còn v2 có trường và giá trị null; bên nhận cần quy định cách hiểu dữ liệu cũ. Nếu client cũ từ chối trường lạ, thêm trường có thể phá tương thích. Có thể quy định version, mặc định, chấp nhận/tránh trường thừa hoặc có bộ chuyển đổi giữa hai dạng.

### Bài 14 — Mảng đối tượng hay đối tượng các mảng?

Có \(n\) điểm, mỗi điểm có `x` và `y`. Hai cách lưu: `[{"x":..,"y":..}, ...]` và `{"x":[...], "y":[...]}`.

**Yêu cầu:** Nêu một lợi thế, một ràng buộc và một rủi ro của mỗi dạng.

**Hướng giải:** AoS giúp các trường của một điểm đi cùng nhau; SoA thuận tiện cho xử lý theo cột và có thể phù hợp bố cục mảng số liên tục. Với SoA cần bất biến hai mảng cùng độ dài và cùng vị trí mô tả cùng điểm. AoS có thể có overhead nhiều object khi dùng dictionary; hiệu năng thật tùy runtime và thư viện, không suy ra tuyệt đối từ cú pháp.

### Bài 15 — Record hay map tùy ý?

Một cấu trúc được dùng để đếm số lần xuất hiện của mỗi từ:

~~~python
counts = {"red": 5, "blue": 2, "green": 1}
~~~

**Yêu cầu:** Vì sao gọi đây là **map** phù hợp hơn coi nó là một record có schema gồm đúng ba trường `red`, `blue`, `green`?

**Hướng giải:** Tập từ khóa thay đổi theo văn bản đầu vào; đây là ánh xạ động **từ -> số đếm**. Một record theo schema cố định có danh sách tên trường được xác định bởi loại đối tượng; ở đây không có lý do giả định chỉ có ba từ. Có thể dùng `dict[str,int]` với bất biến số đếm không âm.

### Bài 16 — Dữ liệu có chu trình

~~~python
node = {}
node["next"] = node
~~~

**Yêu cầu:** Vì sao không nên dùng đệ quy thuần để duyệt cho đến khi gặp giá trị scalar? Có thể tuần tự hóa trực tiếp cấu trúc này bằng JSON chuẩn không?

**Hướng giải:** `node["next"]` tham chiếu chính `node`, nên duyệt đệ quy không có cơ chế phát hiện đã thăm có thể lặp vô hạn. JSON chuẩn không biểu diễn trực tiếp chu trình tham chiếu. Cần quy tắc biểu diễn riêng, ví dụ chuyển liên kết thành ID của nút và danh sách nút, hoặc loại bỏ chu trình tùy hợp đồng.

## 18. Tổng kết và checklist

Có thể ghi nhớ bốn câu hỏi khi chọn một mô hình dữ liệu:

1. **Giá trị có những thành phần gì?** Một scalar, record gồm trường có tên, tuple có thứ tự hay một cấu trúc nhiều tầng?
2. **Ý nghĩa của thành phần là gì?** Tên trường, vị trí, đơn vị, khóa định danh, trường bắt buộc, trường tùy chọn?
3. **Ràng buộc nào phải được giữ?** Miền scalar, độ dài list, tính đồng nhất của mảng, tham chiếu hợp lệ, giá trị thiếu/null, bất biến liên trường?
4. **Dữ liệu sẽ được dùng và biến đổi thế nào?** Truy vấn, duyệt, cập nhật, chia sẻ, lưu trữ, trao đổi mạng, nâng phiên bản và xử lý đồng thời?

Checklist thực hành:

- [ ] Đã định nghĩa rõ **scalar**, đơn vị và giới hạn giá trị?
- [ ] Những trường có tên và ý nghĩa độc lập đã được biểu diễn bằng **record** khi thích hợp?
- [ ] Những tuple theo vị trí đã ghi rõ **thứ tự, số phần tử và kiểu từng vị trí**?
- [ ] Đã phân biệt **record có schema cố định** với **map có khóa động**?
- [ ] Danh sách/set/map đã có quy tắc về **thứ tự, số lượng và tính duy nhất**?
- [ ] Dữ liệu lồng nhau có **độ sâu, kích thước và ràng buộc hợp lệ** được kiểm soát?
- [ ] Đã phân biệt **trường vắng mặt**, **null**, **rỗng** và **giá trị 0**?
- [ ] Trước khi đưa dữ liệu vào nghiệp vụ, đã xác thực **schema và bất biến liên trường**?
- [ ] Khi dữ liệu có thể thay đổi, đã xem xét **aliasing**, sao chép nông/sâu và tính bất biến?
- [ ] Khi trao đổi giữa Python, JSON và SQL, đã làm rõ **mapping kiểu, độ chính xác số, thứ tự dữ liệu**?
- [ ] Nếu có tham chiếu hoặc chu trình, thuật toán duyệt có chính sách xử lý **visited**?
- [ ] Thiết kế nhúng/tham chiếu có phù hợp **cách đọc, cách cập nhật, lịch sử và tính toàn vẹn**?
- [ ] Schema đã có cách xử lý **phiên bản mới/cũ** và kiểm thử tương thích?
- [ ] Khi phân tích hiệu năng, đã tính đến **số phần tử \(N\), số byte \(B\), độ sâu \(d\), số truy vấn và dữ liệu đầu ra**?

**Kết luận:** Scalar, record, tuple và cấu trúc lồng nhau là những cách tổ chức ý nghĩa dữ liệu theo các mức độ khác nhau. Scalar tạo các giá trị cơ bản; record dùng tên trường; tuple dùng vị trí; cấu trúc lồng nhau kết hợp chúng thành mô hình cho những đối tượng phức tạp. Lựa chọn đúng dạng biểu diễn giúp thuật toán dễ hiểu và dễ chứng minh, giảm lỗi trao đổi dữ liệu, bảo vệ tính toàn vẹn và tạo cơ sở phân tích chi phí trong bộ nhớ, mạng và cơ sở dữ liệu. **Dữ liệu có hình dạng đúng chỉ là điểm bắt đầu; dữ liệu còn phải đúng kiểu, đúng miền, đúng quan hệ và đúng ngữ nghĩa của bài toán.**
