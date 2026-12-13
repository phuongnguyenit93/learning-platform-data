# Giá trị đơn, bản ghi, danh sách, tập hợp và ánh xạ

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chọn kiểu biểu diễn phù hợp với ý nghĩa và các thao tác trên dữ liệu.
- Phân biệt giá trị đơn, bản ghi, danh sách, tập hợp và ánh xạ.
- Nêu rõ các quy tắc về kiểu, tính duy nhất, thứ tự, giá trị thiếu và khả năng thay đổi.
- Tổ chức dữ liệu để việc xử lý dễ kiểm tra, hạn chế trạng thái biến đổi và có cơ hội tận dụng tính cục bộ của bộ nhớ.

## 1. Biểu diễn dữ liệu là một phần của thiết kế

Một chương trình thường làm ba việc: nhận dữ liệu, biến đổi dữ liệu và tạo ra kết quả. Cách biểu diễn dữ liệu ảnh hưởng trực tiếp đến cả ba việc đó. Chọn sai cấu trúc có thể khiến mã nguồn phải liên tục kiểm tra trường hợp đặc biệt, đồng bộ nhiều biến hoặc tìm kiếm tuyến tính trong khi cần tra cứu nhanh.

Hãy xét một đơn hàng. Ta cần lưu mã đơn, các dòng hàng, nhãn của đơn và thông tin sản phẩm. Có nhiều cách biểu diễn:

- Một chuỗi duy nhất chứa toàn bộ thông tin sẽ khó phân tích và kiểm tra.
- Một danh sách các dòng hàng giữ được thứ tự và cho phép có nhiều dòng giống nhau.
- Một tập hợp phù hợp với nhãn nếu mỗi nhãn chỉ cần xuất hiện một lần.
- Một ánh xạ từ mã sản phẩm đến sản phẩm hỗ trợ tra cứu theo mã.
- Một bản ghi mô tả rõ các trường thuộc về đơn hàng hoặc sản phẩm.

Không có cấu trúc nào tốt nhất cho mọi trường hợp. Cấu trúc tốt là cấu trúc thể hiện đúng quy tắc của miền bài toán và hỗ trợ hiệu quả các thao tác mà chương trình thực sự cần.

Trong tư duy lập trình lấy dữ liệu làm trung tâm (Data-Oriented Programming), ta xem biểu diễn dữ liệu như một hợp đồng rõ ràng. Hợp đồng này nên trả lời được:

1. Giá trị thuộc kiểu nào và có miền giá trị hợp lệ nào?
2. Các trường nào luôn có mặt, trường nào có thể thiếu?
3. Thứ tự có ý nghĩa không?
4. Phần tử trùng lặp có được phép không?
5. Dữ liệu được định danh bằng vị trí, bằng khóa hay bằng một mã riêng?
6. Ai được phép thay đổi dữ liệu và thay đổi vào thời điểm nào?

Khi các quy tắc này được thể hiện trong cấu trúc dữ liệu, phần xử lý có thể đơn giản hơn và ít phải dựa vào những giả định ngầm.

## 2. Giá trị đơn

Giá trị đơn (scalar value) biểu diễn một thông tin độc lập, chẳng hạn:

| Loại | Ví dụ | Ý nghĩa thường gặp |
|---|---|---|
| Số nguyên | 42, -3 | Số lượng, tuổi, số lần thử |
| Số thực | 0.75 | Tỉ lệ, tọa độ, đại lượng đo |
| Boolean | True, False | Trạng thái đúng/sai |
| Chuỗi | SKU-104 | Tên, mã, nội dung văn bản |
| Giá trị liệt kê | pending | Một trạng thái trong tập trạng thái xác định |

Giá trị đơn phù hợp khi thông tin có một ý nghĩa rõ ràng và không cần chia thành các trường con. Một mã định danh có thể được biểu diễn bằng chuỗi; số lượng có thể là số nguyên; trạng thái có thể là một giá trị thuộc tập lựa chọn đã biết.

### 2.1. Chọn kiểu theo ý nghĩa

Đừng chọn kiểu chỉ vì nó tiện cho phép tính trước mắt. Hãy chọn kiểu thể hiện đúng ý nghĩa:

- Dùng số nguyên cho số lượng vật phẩm nếu không thể có phần lẻ.
- Dùng Boolean cho một điều kiện chỉ có hai trạng thái.
- Dùng chuỗi hoặc kiểu định danh riêng cho mã, kể cả khi mã chỉ gồm chữ số. Mã 00127 có thể cần giữ số 0 ở đầu và không mang ý nghĩa số học.
- Với tiền tệ, cân nhắc lưu số đơn vị nhỏ nhất bằng số nguyên, ví dụ 12.500 đồng là 12500 đơn vị theo quy ước của ứng dụng. Nếu dùng số thập phân, hãy chọn kiểu số thập phân chính xác phù hợp thay vì mặc định dùng số thực nhị phân.

Ví dụ, phép tính tiền bằng số nguyên:

~~~python
unit_price_vnd = 125_000
quantity = 3
total_vnd = unit_price_vnd * quantity
~~~

Ở đây, kiểu số nguyên phù hợp với quy tắc rằng số tiền được lưu theo đơn vị đồng nguyên. Nếu hệ thống hỗ trợ phần lẻ của một đơn vị tiền, hợp đồng cần chỉ rõ độ chính xác và cách làm tròn.

### 2.2. Giá trị thiếu, None và giá trị mặc định

Ba tình huống sau có thể mang ý nghĩa khác nhau:

- Trường không xuất hiện: người gửi không cung cấp thông tin.
- Trường có giá trị null/None: người gửi chủ động biểu thị rằng hiện chưa có giá trị.
- Trường có giá trị mặc định như 0, False hoặc chuỗi rỗng: đây là một giá trị cụ thể.

Ví dụ, quantity = 0 có nghĩa số lượng bằng không; quantity = None có thể có nghĩa chưa xác định số lượng. Không nên dùng 0 để đại diện cho “chưa biết” nếu nghiệp vụ phân biệt hai trường hợp này.

Khi nhận dữ liệu từ API hoặc tệp, hãy xác định rõ trường nào bắt buộc, trường nào tùy chọn và ý nghĩa của null. Kiểm tra dữ liệu tại ranh giới đầu vào giúp phần xử lý bên trong làm việc với các giả định ổn định hơn.

## 3. Bản ghi

Bản ghi (record) gom nhiều trường có tên thành một đơn vị có cấu trúc. Các trường thường mô tả những khía cạnh khác nhau của cùng một đối tượng hoặc sự kiện.

Ví dụ một sản phẩm:

~~~python
product = {
    "product_id": "P-102",
    "name": "Bàn phím",
    "price_vnd": 450_000,
    "is_active": True,
}
~~~

Đây là một bản ghi được biểu diễn bằng ánh xạ trong Python. Cách viết có trường tên giúp người đọc hiểu ý nghĩa từng giá trị. Trong một chương trình lớn, có thể dùng lớp dữ liệu hoặc kiểu bản ghi để khai báo cấu trúc rõ hơn:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Product:
    product_id: str
    name: str
    price_vnd: int
    is_active: bool
~~~

frozen=True khiến các thuộc tính của bản ghi không thể được gán lại sau khi tạo. Điều này hữu ích khi muốn dữ liệu đầu vào của một phép tính giữ ổn định. Nó không tự động làm bất biến mọi đối tượng lồng bên trong, vì vậy các trường lồng nhau cũng cần được chọn kiểu phù hợp.

### 3.1. Khi nào nên dùng bản ghi?

Dùng bản ghi khi:

- Nhiều giá trị cùng mô tả một thực thể hoặc một sự kiện.
- Mỗi giá trị có tên và vai trò riêng.
- Người đọc cần biết rõ trường nào thuộc về đối tượng.
- Các hàm thường nhận hoặc trả về cả nhóm trường đó.

Ví dụ, tọa độ hai chiều có thể là bản ghi gồm x và y; một giao dịch có thể gồm mã giao dịch, thời điểm, số tiền và trạng thái.

Một bản ghi tốt có cấu trúc vừa đủ. Nếu một bản ghi có hàng chục trường không liên quan, hãy xem xét tách thành các nhóm có ý nghĩa. Ngược lại, không cần tạo một kiểu mới cho từng cặp giá trị tạm thời nếu một cấu trúc đơn giản đã đủ rõ.

### 3.2. Hợp đồng của bản ghi

Ngoài tên và kiểu của trường, hợp đồng nên mô tả các bất biến (invariant). Ví dụ:

- product_id không được rỗng.
- price_vnd không âm.
- is_active chỉ nhận giá trị đúng hoặc sai.
- created_at phải có múi giờ hoặc phải theo một quy ước thời gian thống nhất.

Có thể kiểm tra bất biến khi tạo bản ghi:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price_vnd: int

    def __post_init__(self):
        if not self.sku:
            raise ValueError("sku không được rỗng")
        if self.quantity <= 0:
            raise ValueError("quantity phải lớn hơn 0")
        if self.unit_price_vnd < 0:
            raise ValueError("unit_price_vnd không được âm")
~~~

Kiểm tra ở ranh giới tạo dữ liệu giúp các hàm sau đó không phải lặp lại cùng một loạt điều kiện. Trong hệ thống thực tế, cần quyết định rõ lỗi được báo cho người gọi, được ghi nhận hay được chuyển thành kết quả xác thực.

## 4. Danh sách

Danh sách (list) là một dãy phần tử có thứ tự. Danh sách có thể chứa phần tử trùng lặp và thường cho phép thêm, xóa hoặc thay thế phần tử.

~~~python
steps = ["nhận đơn", "xác nhận", "đóng gói", "giao hàng"]
recent_scores = [8, 9, 8, 10]
~~~

Danh sách phù hợp khi:

- Thứ tự phần tử có ý nghĩa.
- Có thể có nhiều phần tử giống nhau.
- Chương trình cần duyệt lần lượt hoặc truy cập theo vị trí.
- Số lượng phần tử có thể thay đổi theo thời gian.

Ví dụ, các dòng hàng trong đơn là một danh sách vì thứ tự hiển thị có thể quan trọng và cùng một SKU có thể xuất hiện ở nhiều dòng với ghi chú hoặc mức giá khác nhau.

### 4.1. Các thao tác và chi phí thường gặp

Với danh sách dạng mảng động phổ biến:

- Truy cập theo chỉ số thường có chi phí O(1).
- Duyệt toàn bộ hoặc tìm một phần tử thường có chi phí O(n).
- Thêm phần tử vào cuối thường có chi phí trung bình khấu hao O(1).
- Chèn hoặc xóa ở giữa thường cần dịch chuyển phần tử, có chi phí O(n).

Đây là mô tả độ phức tạp thường gặp, không phải cam kết cho mọi ngôn ngữ hoặc mọi cách cài đặt. Khi hiệu năng quan trọng, hãy kiểm tra cấu trúc cụ thể của ngôn ngữ đang dùng.

### 4.2. Giữ thứ tự và kiểm soát thay đổi

Không nên dùng vị trí trong danh sách làm định danh lâu dài nếu danh sách có thể được sắp xếp, chèn hoặc xóa. Chỉ số 2 có thể trỏ đến một phần tử khác sau khi danh sách thay đổi. Hãy dùng mã định danh ổn định nếu cần tham chiếu đến cùng một thực thể.

Danh sách có thể bị thay đổi tại chỗ. Nếu nhiều phần xử lý cùng giữ tham chiếu đến một danh sách, một nơi sửa danh sách có thể làm nơi khác quan sát thấy trạng thái mới ngoài dự kiến. Để giảm tác dụng phụ, có thể:

- Truyền danh sách chỉ đọc theo quy ước.
- Tạo danh sách kết quả mới thay vì sửa đầu vào.
- Dùng tuple hoặc kiểu bất biến khi thứ tự cố định và không cần cập nhật.
- Giới hạn nơi có quyền sở hữu và thay đổi dữ liệu.

Ví dụ tạo kết quả mới:

~~~python
def active_products(products):
    return [product for product in products if product.is_active]
~~~

Hàm trên không xóa sản phẩm khỏi danh sách đầu vào; nó tạo ra một danh sách kết quả riêng.

## 5. Tập hợp

Tập hợp (set) lưu các phần tử duy nhất. Hai phần tử được xem là trùng nhau theo quy tắc so sánh của kiểu dữ liệu; một tập hợp chỉ giữ một đại diện cho mỗi giá trị tương đương.

~~~python
required_permissions = {"read", "write", "export"}
visited_ids = {101, 102, 105}
~~~

Tập hợp phù hợp khi tính duy nhất là một phần của ý nghĩa dữ liệu, chẳng hạn:

- Danh sách mã đã xử lý để tránh xử lý lặp.
- Các quyền mà một vai trò đang có.
- Những thẻ gắn vào một bài viết, trong đó thứ tự không quan trọng.
- Tập các phần tử cần so sánh giao, hợp hoặc hiệu.

### 5.1. Kiểm tra thành viên

Với tập hợp dựa trên bảng băm, kiểm tra một phần tử có tồn tại thường có chi phí trung bình O(1). Khi cần kiểm tra lặp lại nhiều lần, chuyển các giá trị sang tập hợp có thể hiệu quả hơn việc tìm kiếm trong danh sách:

~~~python
processed_ids = {101, 102, 105}

if 102 in processed_ids:
    print("Đã xử lý")
~~~

Độ phức tạp trung bình phụ thuộc vào chất lượng hàm băm và cách xử lý va chạm. Không nên xem O(1) là bảo đảm tuyệt đối trong mọi trường hợp.

### 5.2. Tập hợp không thay thế danh sách

Tập hợp không biểu diễn thứ tự nghiệp vụ. Nếu cần giữ thứ tự xuất hiện đầu tiên đồng thời loại bỏ phần tử trùng, có thể dùng một danh sách kết hợp với một tập hợp hỗ trợ kiểm tra:

~~~python
def unique_in_order(values):
    seen = set()
    result = []
    for value in values:
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result

print(unique_in_order(["a", "b", "a", "c", "b"]))
# ["a", "b", "c"]
~~~

Ở đây, result giữ thứ tự; seen phục vụ kiểm tra trùng lặp. Hai cấu trúc có vai trò khác nhau và phải được cập nhật đồng bộ trong cùng một thao tác.

Phần tử của tập hợp dựa trên băm cần có quy tắc băm và so sánh ổn định trong thời gian nằm trong tập hợp. Trong Python, các kiểu có thể thay đổi như list và dict không thể làm phần tử của set; chuỗi, số nguyên và tuple gồm các phần tử có thể băm thường dùng được.

## 6. Ánh xạ

Ánh xạ (map, dictionary hoặc associative array) liên kết mỗi khóa với một giá trị. Khóa phải duy nhất trong cùng một ánh xạ. Nhiều khóa có thể trỏ đến những giá trị giống nhau.

~~~python
stock_by_sku = {
    "KB-01": 12,
    "MS-02": 7,
    "HD-03": 0,
}
~~~

Ánh xạ phù hợp khi câu hỏi chính là “với khóa này, giá trị tương ứng là gì?”. Ví dụ:

- Mã người dùng → hồ sơ người dùng.
- Mã sản phẩm → thông tin sản phẩm.
- Tên cấu hình → giá trị cấu hình.
- Mã lỗi → thông điệp giải thích.

### 6.1. Tra cứu theo khóa

Với ánh xạ dựa trên bảng băm, tra cứu, thêm và xóa thường có chi phí trung bình O(1). Nếu dùng danh sách để tìm một mã trong hàng nghìn bản ghi, chương trình có thể phải duyệt nhiều phần tử:

~~~python
product_by_id = {
    "P-101": {"name": "Bàn phím", "price_vnd": 450_000},
    "P-102": {"name": "Chuột", "price_vnd": 180_000},
}

product = product_by_id.get("P-102")
if product is not None:
    print(product["name"])
~~~

Phương thức get cho phép xử lý trường hợp khóa không tồn tại mà không phát sinh lỗi tra cứu. Tuy nhiên, cần phân biệt “không có khóa” với “có khóa nhưng giá trị là None” nếu None là một giá trị hợp lệ trong miền dữ liệu.

### 6.2. Chọn khóa ổn định

Khóa nên có ý nghĩa rõ ràng và ổn định. Mã định danh thường phù hợp hơn tên hiển thị vì tên có thể đổi hoặc trùng. Tránh dùng một trường có thể thay đổi làm khóa nếu thay đổi đó làm mất khả năng tra cứu bản ghi.

Trong nhiều ngôn ngữ, khóa của ánh xạ dựa trên băm phải có quy tắc băm và so sánh ổn định. Trong Python, chuỗi và số nguyên là khóa phổ biến; một đối tượng tùy chỉnh chỉ nên dùng làm khóa khi ngữ nghĩa bằng nhau và giá trị băm được thiết kế đúng.

Ánh xạ cũng thường được dùng để tạo chỉ mục tra cứu từ một tập bản ghi:

~~~python
products = [
    Product("P-101", "Bàn phím", 450_000, True),
    Product("P-102", "Chuột", 180_000, True),
]

product_by_id = {product.product_id: product for product in products}
~~~

Danh sách có thể là nguồn dữ liệu chính nếu thứ tự cần được giữ; ánh xạ là chỉ mục dẫn xuất để tra cứu nhanh. Khi dữ liệu nguồn thay đổi, chỉ mục cần được xây dựng lại hoặc cập nhật theo một quy tắc rõ ràng. Nếu không, hai cấu trúc có thể lệch nhau.

## 7. So sánh năm cách biểu diễn

| Cấu trúc | Ý nghĩa chính | Có thứ tự theo hợp đồng? | Phần tử trùng? | Thao tác thường gặp |
|---|---|---|---|---|
| Giá trị đơn | Một thông tin độc lập | Không áp dụng | Không áp dụng | Đọc, so sánh, tính toán |
| Bản ghi | Nhóm trường có tên | Theo tên trường | Không áp dụng | Đọc hoặc cập nhật trường |
| Danh sách | Dãy phần tử | Có | Có | Duyệt, truy cập chỉ số, thêm cuối |
| Tập hợp | Các phần tử duy nhất | Không nên dựa vào thứ tự | Không | Kiểm tra thành viên, giao, hợp, hiệu |
| Ánh xạ | Khóa liên kết với giá trị | Phụ thuộc hợp đồng/cài đặt | Khóa không trùng | Tra cứu, thêm, xóa theo khóa |

Các cấu trúc có thể kết hợp. Một bản ghi có thể chứa danh sách; danh sách có thể chứa các bản ghi; một ánh xạ có thể trỏ đến các bản ghi; một tập hợp có thể lưu mã định danh. Điều quan trọng là mỗi cấu trúc phải có một vai trò được hiểu thống nhất.

## 8. Ví dụ tổng hợp: biểu diễn một đơn hàng

Ta mô hình hóa đơn hàng bằng bản ghi, các dòng hàng bằng tuple có thứ tự, nhãn bằng tập hợp và chỉ mục sản phẩm bằng ánh xạ. Ví dụ dùng dataclass để trường dữ liệu có tên và dùng các cấu trúc bất biến ở những nơi không cần thay đổi tại chỗ.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price_vnd: int

@dataclass(frozen=True)
class Order:
    order_id: str
    lines: tuple[OrderLine, ...]
    tags: frozenset[str]

def order_total_vnd(order: Order) -> int:
    return sum(
        line.quantity * line.unit_price_vnd
        for line in order.lines
    )

order = Order(
    order_id="ORD-2026-001",
    lines=(
        OrderLine("KB-01", 1, 450_000),
        OrderLine("MS-02", 2, 180_000),
    ),
    tags=frozenset({"online", "priority"}),
)

print(order_total_vnd(order))  # 810000
~~~

Mỗi phần biểu diễn có một lý do:

- Order là bản ghi vì các trường thuộc cùng một đơn hàng.
- lines là tuple vì thứ tự dòng hàng được giữ và hàm tính tổng chỉ cần đọc dữ liệu.
- tags là frozenset vì nhãn không cần trùng và không cần thứ tự.
- order_total_vnd nhận dữ liệu rồi trả về kết quả; hàm không sửa đơn hàng.

Nếu nghiệp vụ cần thêm hoặc xóa dòng hàng, có thể tạo một Order mới với tuple mới. Cách này làm rõ thời điểm trạng thái thay đổi và giúp các phép tính dựa trên cùng một phiên bản dữ liệu. Với dữ liệu lớn hoặc cập nhật liên tục, cần cân nhắc chi phí sao chép và chọn cấu trúc khác phù hợp.

Một chỉ mục sản phẩm có thể được tạo riêng:

~~~python
product_by_sku = {
    "KB-01": Product("KB-01", "Bàn phím", 450_000, True),
    "MS-02": Product("MS-02", "Chuột", 180_000, True),
}

def line_description(line: OrderLine, products_by_sku):
    product = products_by_sku.get(line.sku)
    if product is None:
        return f"Sản phẩm không còn trong danh mục: {line.sku}"
    return f"{product.name} x {line.quantity}"
~~~

Trong ví dụ này, hàm xử lý nhận ánh xạ như một phụ thuộc tường minh. Nó không cần biết ánh xạ được tải từ cơ sở dữ liệu, tạo từ tệp hay dựng trong bộ nhớ. Điều đó giúp tách logic nghiệp vụ khỏi cách lưu trữ cụ thể.

## 9. Biểu diễn dữ liệu và hiệu năng bộ nhớ

Ngoài ý nghĩa logic, cấu trúc dữ liệu còn ảnh hưởng đến cách dữ liệu được đặt trong bộ nhớ. CPU thường xử lý hiệu quả hơn khi các giá trị cần dùng nằm gần nhau và được truy cập theo mẫu có thể dự đoán. Đặc tính này gọi là tính cục bộ (locality).

Hai cách tổ chức thường được so sánh:

- **Array of Structures (AoS):** mỗi phần tử là một bản ghi chứa nhiều trường. Ví dụ, danh sách các đối tượng có x, y, vx, vy.
- **Structure of Arrays (SoA):** mỗi trường có một mảng riêng. Ví dụ, x[], y[], vx[], vy[].

Với AoS, một đối tượng gom các trường liên quan vào cùng một đơn vị. Cách này dễ đọc khi thao tác thường xuyên cần nhiều trường của một đối tượng.

Với SoA, dữ liệu cùng loại được đặt thành một dãy. Nếu một phép tính chỉ cần x và vx của hàng nghìn phần tử, chương trình có thể duyệt hai dãy đó mà không phải tải các trường không cần thiết. Cách tổ chức này có thể cải thiện tính cục bộ và tạo điều kiện cho xử lý theo lô hoặc SIMD.

Ví dụ minh họa SoA bằng các mảng:

~~~python
positions_x = [1.0, 2.0, 3.0]
velocities_x = [0.5, 0.0, -0.5]
delta_time = 2.0

for index in range(len(positions_x)):
    positions_x[index] += velocities_x[index] * delta_time
~~~

Các mảng song song phải luôn căn chỉnh cùng chỉ số: positions_x[i] và velocities_x[i] phải thuộc cùng một thực thể. Nếu thêm hoặc xóa phần tử ở một mảng mà quên mảng còn lại, dữ liệu sẽ bị ghép sai. Vì vậy, SoA có thể cải thiện cách truy cập nhưng đòi hỏi hợp đồng đồng bộ rõ ràng.

Trong Python, list thường lưu tham chiếu đến đối tượng; các đối tượng bản ghi riêng lẻ không nhất thiết nằm liền nhau trong bộ nhớ. Ví dụ trên giải thích cách tổ chức dữ liệu theo khái niệm. Muốn có mảng số đồng nhất, liên tục và hỗ trợ vector hóa thực sự, thường cần kiểu mảng chuyên dụng hoặc thư viện số học phù hợp.

### 9.1. Liên hệ với ECS, xử lý theo lô và SIMD

Trong kiến trúc Entity-Component-System (ECS), entity thường là định danh; component chứa dữ liệu theo từng nhóm; system thực hiện phép biến đổi trên các component cần thiết. Cách tổ chức này khuyến khích tách dữ liệu khỏi hành vi và gom những dữ liệu được xử lý cùng nhau.

Ví dụ, một system cập nhật chuyển động chỉ cần các component vị trí và vận tốc. Nếu các giá trị này được lưu thành các vùng dữ liệu phù hợp, system có thể duyệt một nhóm lớn phần tử theo cùng một quy tắc.

**Xử lý theo lô (batch processing)** áp dụng cùng một thao tác cho nhiều bản ghi hoặc phần tử trong một lần chạy. Việc gom dữ liệu cần thiết giúp giảm chi phí gọi hàm, truy cập lặp lại hoặc trao đổi với hệ thống bên ngoài.

**SIMD (Single Instruction, Multiple Data)** cho phép một lệnh thực hiện cùng phép toán trên nhiều giá trị dữ liệu. Các dãy số đồng nhất, liên tục thường thuận lợi cho SIMD hơn cấu trúc gồm nhiều đối tượng rời rạc và con trỏ. Tuy vậy, việc dùng SIMD phụ thuộc ngôn ngữ, trình biên dịch, thư viện và phần cứng; chỉ chuyển dữ liệu sang SoA không tự động bảo đảm chương trình được vector hóa.

Hãy chọn AoS hay SoA dựa trên cách truy cập chủ yếu:

- Nếu thường đọc hoặc cập nhật nhiều trường của một đối tượng cùng lúc, AoS có thể dễ hiểu và phù hợp.
- Nếu thường áp dụng một phép tính cho một trường trên rất nhiều đối tượng, SoA có thể có lợi.
- Nếu cần tra cứu theo mã, ánh xạ có thể phù hợp hơn việc quét danh sách.
- Nếu cần loại bỏ trùng lặp, tập hợp thể hiện quy tắc rõ hơn một danh sách phải tự kiểm tra.

Đừng tối ưu cấu trúc chỉ dựa trên suy đoán. Hãy đo trên dữ liệu và tải công việc đại diện, sau khi đã xác định hợp đồng đúng.

## 10. Những lỗi thiết kế thường gặp

### Dùng danh sách cho một bài toán tra cứu theo mã

Nếu mỗi lần cần tìm sản phẩm lại duyệt toàn bộ danh sách, chi phí tăng theo số sản phẩm. Khi tra cứu theo mã là thao tác thường xuyên, hãy cân nhắc ánh xạ hoặc chỉ mục.

### Dùng tập hợp khi thứ tự là một phần của nghiệp vụ

Tập hợp không nên được dùng để lưu thứ tự ưu tiên, thứ tự bước thực hiện hoặc thứ tự hiển thị. Hãy dùng danh sách nếu thứ tự có ý nghĩa.

### Dùng ánh xạ không có hợp đồng trường

Một ánh xạ lồng nhiều cấp có thể tiện khi dữ liệu linh hoạt, nhưng lỗi chính tả tên trường hoặc giá trị sai kiểu thường chỉ xuất hiện lúc chạy. Với cấu trúc ổn định, bản ghi có khai báo trường và xác thực rõ ràng thường dễ bảo trì hơn.

### Dùng giá trị đặc biệt thay cho trạng thái rõ ràng

Không dùng -1, chuỗi N/A hoặc 0 để biểu thị nhiều ý nghĩa khác nhau nếu miền dữ liệu có thể chứa các giá trị đó. Hãy mô hình hóa trạng thái thiếu hoặc không hợp lệ một cách tường minh.

### Duy trì nhiều bản sao dữ liệu mà không có quy tắc đồng bộ

Ví dụ, lưu danh sách sản phẩm và một ánh xạ tra cứu được tạo từ danh sách. Nếu một nơi cập nhật mà nơi kia không cập nhật, hai nguồn sẽ mâu thuẫn. Hãy xác định đâu là dữ liệu gốc, đâu là chỉ mục dẫn xuất và khi nào chỉ mục được làm mới.

### Chia nhỏ cấu trúc quá mức

Tách mỗi giá trị thành một cấu trúc riêng có thể khiến mã nguồn khó theo dõi. Chỉ nên tách khi có ranh giới ý nghĩa, vòng đời hoặc quy tắc thay đổi riêng.

## 11. Quy trình chọn cấu trúc

Khi thiết kế một mô hình dữ liệu mới, hãy đi qua các câu hỏi sau:

1. **Đây là một giá trị hay một nhóm trường?** Nếu là một giá trị độc lập, dùng kiểu đơn. Nếu nhiều trường cùng mô tả một thực thể, cân nhắc bản ghi.
2. **Thứ tự có quan trọng không?** Nếu có, dùng danh sách hoặc một cấu trúc có thứ tự được cam kết rõ.
3. **Có cho phép trùng lặp không?** Nếu không, tập hợp có thể diễn đạt quy tắc này trực tiếp.
4. **Tra cứu chủ yếu bằng khóa nào?** Nếu thường xuyên tìm theo mã, dùng ánh xạ hoặc tạo chỉ mục.
5. **Dữ liệu có cần thay đổi không?** Nếu không, cân nhắc kiểu bất biến để hạn chế trạng thái biến đổi ngoài dự kiến.
6. **Mẫu truy cập bộ nhớ là gì?** Nếu xử lý hàng loạt cùng một trường, cân nhắc cách tổ chức theo mảng và đo hiệu năng.
7. **Bất biến được kiểm tra ở đâu?** Hãy xác thực khi dữ liệu đi vào hệ thống để các bước xử lý có hợp đồng đáng tin cậy.

Sau khi chọn cấu trúc, hãy ghi lại những quy tắc không thể suy ra từ kiểu dữ liệu, chẳng hạn đơn vị tiền, múi giờ, cách chuẩn hóa mã hoặc ý nghĩa của giá trị thiếu.

## 12. Bài tập tự kiểm tra

### Bài 1: Chọn cấu trúc

Một ứng dụng cần lưu:

- Các bước trong quy trình phê duyệt theo đúng thứ tự.
- Các quyền mà một người dùng sở hữu, không có quyền trùng.
- Hồ sơ người dùng được tìm bằng user_id.
- Số lần một tác vụ đã thử chạy.

Hãy chọn cấu trúc phù hợp cho từng mục và giải thích lý do.

**Gợi ý:** Danh sách phù hợp với các bước có thứ tự; tập hợp phù hợp với quyền duy nhất; ánh xạ phù hợp với tra cứu hồ sơ theo user_id; số lần thử là giá trị số nguyên.

### Bài 2: Phân biệt thiếu và bằng không

Một trường discount_percent có thể bằng 0, hoặc chưa được người dùng nhập. Hãy mô tả hai trạng thái này bằng một hợp đồng dữ liệu rõ ràng. Giải thích vì sao dùng 0 cho cả hai trường hợp sẽ gây lỗi nghiệp vụ.

### Bài 3: Tạo chỉ mục

Cho danh sách các bản ghi sản phẩm. Viết đoạn mã tạo ánh xạ product_by_id từ mã sản phẩm đến bản ghi, sau đó tra cứu một mã. Hãy xác định điều gì xảy ra nếu hai sản phẩm có cùng mã và hệ thống cần phát hiện lỗi trùng.

**Gợi ý:** Một phép tạo dict trực tiếp có thể ghi đè giá trị của khóa trùng. Nếu trùng mã là lỗi, hãy kiểm tra khóa đã tồn tại trước khi thêm hoặc xác thực tính duy nhất ở bước nạp dữ liệu.

### Bài 4: Chọn AoS hay SoA

Một chương trình mô phỏng có hàng triệu phần tử. Mỗi vòng lặp chỉ cập nhật tọa độ x từ vận tốc vx. Hãy giải thích vì sao SoA có thể phù hợp hơn AoS trong trường hợp này, và nêu một rủi ro khi duy trì các mảng song song.

**Gợi ý:** SoA gom các giá trị x và vx thành các dãy dễ truy cập liên tục; rủi ro là các mảng mất đồng bộ chỉ số khi thêm hoặc xóa phần tử.

## Kết luận

Giá trị đơn biểu diễn một thông tin; bản ghi gom các trường có tên; danh sách giữ một dãy có thứ tự; tập hợp biểu diễn các phần tử duy nhất; ánh xạ liên kết khóa với giá trị. Khi lựa chọn đúng theo ngữ nghĩa và cách truy cập, dữ liệu trở thành một hợp đồng dễ hiểu, phần xử lý ít phải đoán và trạng thái có thể được kiểm soát tốt hơn. Với yêu cầu hiệu năng, hãy xem xét thêm cách dữ liệu được bố trí trong bộ nhớ, mẫu truy cập, xử lý theo lô và khả năng vector hóa, rồi đo trên tình huống thực tế.
