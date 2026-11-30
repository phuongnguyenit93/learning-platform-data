# Bất biến dữ liệu và trách nhiệm giữ dữ liệu hợp lệ

> **Chương:** Mô hình dữ liệu  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và những bài toán thực tế.

Giả sử một cửa hàng có **5 sản phẩm** trong kho. Hai khách hàng cùng đặt mua **4 sản phẩm**. Cả hai yêu cầu đều đọc được số lượng tồn là 5, đều vượt qua điều kiện “tồn kho đủ” và đều trừ đi 4. Kết quả có thể là **tồn kho âm**, hoặc một yêu cầu bị ghi đè khiến hệ thống ghi nhận ít đơn hơn thực tế. Lỗi không nhất thiết nằm ở phép trừ: lỗi nằm ở việc **một tính chất dữ liệu cần luôn đúng đã không được bảo vệ tại ranh giới cập nhật đồng thời**.

Tính chất như “số lượng tồn kho không âm”, “mã sản phẩm là duy nhất” hoặc “tổng các dòng hóa đơn bằng tổng tiền đã ghi nhận” thường được gọi là **bất biến dữ liệu** (*data invariant*). Muốn hệ thống đáng tin cậy, ta không chỉ mô tả bất biến mà còn phải xác định **ai chịu trách nhiệm duy trì nó, kiểm tra ở thời điểm nào, và điều gì xảy ra khi có thao tác thất bại**.

Bài này xây dựng nền tảng để thiết kế và bảo vệ dữ liệu hợp lệ trong bộ nhớ, API, cấu trúc dữ liệu, cơ sở dữ liệu và hệ thống nhiều dịch vụ.

**Mục tiêu học tập:** Sau bài này, bạn có thể:

1. Phát biểu một bất biến dữ liệu dưới dạng điều kiện logic về trạng thái.
2. Phân biệt **kiểu dữ liệu, quy tắc kiểm tra đầu vào, tiền điều kiện, bất biến và hậu điều kiện**.
3. Nhận diện bất biến ở mức một trường, một đối tượng, quan hệ giữa nhiều đối tượng và toàn hệ thống.
4. Thiết kế phép cập nhật sao cho dữ liệu **hợp lệ trước và sau thao tác**; giải thích các trạng thái trung gian.
5. Phân chia trách nhiệm giữa người gọi, bộ tạo đối tượng, phương thức nghiệp vụ, API, CSDL và các thành phần đồng thời.
6. Dùng đóng gói, tính bất biến của đối tượng, giao dịch và ràng buộc CSDL để giảm nguy cơ phá bất biến.
7. Phát hiện lỗi do aliasing, cập nhật từng phần, race condition, dữ liệu cũ và thay đổi lược đồ.
8. Xây dựng kiểm thử theo tính chất và lập luận về việc bảo toàn bất biến.

## 1. Mô hình dữ liệu không chỉ là danh sách các trường

Một mô hình dữ liệu mô tả **những thực thể nào tồn tại**, **chúng có các thuộc tính gì**, **liên hệ với nhau ra sao** và **những trạng thái nào được phép**.

Ví dụ, một dòng đơn hàng có thể có các trường:

~~~text
OrderLine:
  sku: "BOOK-001"
  quantity: 3
  unit_price_cents: 12500
~~~

Chỉ ghi tên trường và kiểu `str, int, int` chưa đủ. Hai bản ghi dưới đây cũng có vẻ đúng kiểu nhưng không hợp lệ theo quy tắc bán hàng thông thường:

~~~text
sku = ""
quantity = -3
unit_price_cents = -100
~~~

Mô hình cần những điều kiện như:

\[
\begin{aligned}
&sku\ne\text{chuỗi rỗng},\\
&quantity\in\mathbb{Z},\quad quantity\ge1,\\
&unit\_price\_cents\in\mathbb{Z},\quad unit\_price\_cents\ge0.
\end{aligned}
\]

Tập tất cả các trạng thái có thể được biểu diễn gọi là **không gian trạng thái** \(S\). Bất biến \(I(s)\) là một mệnh đề cho biết trạng thái \(s\in S\) có thuộc **tập trạng thái hợp lệ** hay không:

\[
\boxed{S_{\text{valid}}=\{s\in S\mid I(s)\}.}
\]

Thiết kế dữ liệu tốt không chỉ làm rõ `S` mà còn diễn tả được **`S_valid`**.

### 1.1. Bất biến dữ liệu là gì?

Một **bất biến dữ liệu** là điều kiện được yêu cầu **duy trì tại những ranh giới quan sát được quy định** trong suốt vòng đời đối tượng hoặc hệ thống.

Ví dụ:

- **Trong đối tượng đơn hàng:** mỗi dòng có số lượng dương.
- **Trong bảng sản phẩm:** một mã sản phẩm không được dùng cho hai sản phẩm khác nhau nếu mã là khóa duy nhất.
- **Trong ví điện tử:** số dư khả dụng không âm, nếu nghiệp vụ không cho phép thấu chi.
- **Trong bộ đệm:** \(0\le size\le capacity\).
- **Trong cây tìm kiếm nhị phân:** các nút tuân thủ quan hệ thứ tự theo quy ước đối với khóa trùng.

Một bất biến là **khẳng định cần đúng**, chứ không phải lệnh thực thi để buộc nó đúng. Muốn duy trì bất biến cần **thiết kế cơ chế tạo và thay đổi trạng thái** thích hợp.

### 1.2. Phân biệt “luôn đúng” với “giữ nguyên giá trị”

Số lượng hàng còn trong kho có thể thay đổi 5 → 3 → 10, nhưng điều kiện **`quantity >= 0`** vẫn đúng. Vì vậy, bất biến không có nghĩa **mọi biến không được thay đổi**. Nó là **quan hệ phải còn đúng dù giá trị thay đổi**.

Ngược lại, nếu hệ thống cho phép số dư âm theo hợp đồng thấu chi, “số dư luôn không âm” **không phải** bất biến đúng của hệ thống đó. Bất biến phải đến từ **đặc tả thật**, không phải từ sở thích của người thiết kế.

## 2. Các nhóm bất biến dữ liệu

Có thể phân loại theo **phạm vi thông tin cần kiểm tra**:

| Phạm vi | Ví dụ điều kiện | Ai có thể kiểm tra? |
|---|---|---|
| **Trường đơn lẻ** | `quantity >= 0`; mã không rỗng | Constructor, API, `CHECK` trong CSDL |
| **Cấu trúc đối tượng** | `size == len(elements)` | Phương thức sở hữu đối tượng |
| **Quan hệ giữa các trường** | `start_time <= end_time` | Constructor hoặc lớp nghiệp vụ |
| **Quan hệ giữa bản ghi** | `order.customer_id` trỏ đến khách có thật | Khóa ngoại và logic nghiệp vụ |
| **Tính duy nhất** | `sku` là duy nhất trong tập sản phẩm | Constraint `UNIQUE`, miền khóa |
| **Bất biến tổng hợp** | Tổng tiền bằng tổng các dòng | Aggregate root, logic miền dữ liệu |
| **Bất biến toàn cục** | Không hai đơn cùng tiêu một mã ưu đãi một lần | Giao dịch và ràng buộc xuyên bản ghi |
| **Theo thời gian/quy trình** | Đơn đã thanh toán không tự quay lại trạng thái nháp | Máy trạng thái, quy tắc chuyển |

Các nhóm có thể giao nhau: một quy tắc nghiệp vụ đôi khi được mã hóa ở cả lớp ứng dụng và cơ sở dữ liệu. Điều quan trọng không phải **có bao nhiêu tầng kiểm tra**, mà là **tầng nào có đủ thông tin và quyền kiểm soát để bảo đảm điều kiện trong mọi đường cập nhật**.

### 2.1. Bất biến cấu trúc

Một danh sách liên kết có các con trỏ `next`, một cây có nút gốc và nút con, hay một hàng đợi vòng có hai chỉ số đọc/ghi. Tính đúng đắn của cấu trúc phụ thuộc vào quan hệ giữa những thành phần này.

Ví dụ hàng đợi có bộ nhớ `capacity=C` và biến `size`:

\[
0\le size\le C.
\]

Nếu `size>0` nhưng con trỏ đọc không trỏ tới phần tử hợp lệ thì cấu trúc có thể vẫn hỏng dù điều kiện trên đúng. Một bất biến cấu trúc thường cần **nhiều điều kiện kết hợp**, không chỉ chặn một biến.

### 2.2. Bất biến ngữ nghĩa

Mã giảm giá có thể đúng kiểu chuỗi và không rỗng nhưng đã **hết hạn**; một đơn hàng có thể có tổng tiền không âm nhưng vi phạm quy tắc thuế. Đây là các điều kiện ngữ nghĩa: chúng phụ thuộc vào ý nghĩa nghiệp vụ, không thể suy ra chỉ bằng kiểu dữ liệu.

Ví dụ, `paid_amount_cents <= amount_due_cents` có thể là quy tắc nếu hệ thống **cấm trả dư**, nhưng sẽ sai nếu hệ thống hỗ trợ **tiền ứng trước hoặc hoàn trả**. Mô hình phải nêu rõ điều kiện nghiệp vụ trước khi biến nó thành bất biến.

### 2.3. Bất biến tham chiếu và duy nhất

Nếu một đơn hàng có `customer_id=17`, hệ thống cần quy định khi nào ID 17 hợp lệ:

- Phải tồn tại một khách hàng trong bảng khách hàng?
- Có chấp nhận khách hàng đã bị vô hiệu hóa?
- Có cho phép xóa khách hàng khi còn đơn?

**Khóa ngoại** có thể bảo đảm **bản ghi tham chiếu tồn tại** tại các thời điểm constraint được kiểm tra. Nó không tự bảo đảm quy tắc “khách hàng đang hoạt động” hoặc “khách có quyền đặt loại hàng này”; những yêu cầu ấy cần hợp đồng nghiệp vụ bổ sung.

## 3. Kiểu dữ liệu, kiểm tra dữ liệu và bất biến không phải một

Để thiết kế đúng trách nhiệm, cần phân biệt:

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Kiểu dữ liệu** | Giá trị được biểu diễn như thế nào? | `quantity: int` |
| **Kiểm tra đầu vào** (*validation*) | Dữ liệu ở cửa vào có thỏa quy tắc không? | `quantity` phải nguyên dương |
| **Tiền điều kiện** (*precondition*) | Điều kiện nào cần đúng trước khi thực hiện thao tác? | Kho còn đủ hàng để giữ chỗ |
| **Bất biến** (*invariant*) | Điều gì phải còn đúng ở ranh giới trạng thái hợp lệ? | Tồn kho khả dụng không âm |
| **Hậu điều kiện** (*postcondition*) | Thao tác thành công phải đạt điều gì? | Đã giảm tồn kho đúng số lượng |
| **Frame condition** | Những dữ liệu nào không được thay đổi? | Không sửa tồn kho của SKU khác |

Một giá trị có thể **đúng kiểu nhưng sai miền**: `quantity=-5` là một số nguyên, nhưng có thể không hợp lệ. Ngược lại, chuỗi `"5"` có thể được **chuyển đổi** thành số nguyên 5 ở biên API, nhưng không vì thế mà mọi hàm bên trong phải chấp nhận chuỗi.

### 3.1. Kiểm tra cú pháp khác kiểm tra nghiệp vụ

Giả sử API nhận:

~~~json
{
  "sku": "BOOK-001",
  "quantity": 3
}
~~~

Các bước kiểm tra có thể gồm:

1. JSON có đọc được không?
2. Có đủ các trường bắt buộc không?
3. `quantity` có đúng kiểu số nguyên mà API chấp nhận không?
4. `quantity > 0` không?
5. `sku` có tồn tại và được phép đặt không?
6. **Tại thời điểm giữ hàng**, kho có đủ số lượng không?

Bước 1–4 chủ yếu kiểm tra **định dạng và giá trị của yêu cầu**; bước 5–6 có thể cần tra cứu **trạng thái hiện tại** và bảo vệ bằng giao dịch. Kết quả “đầu vào hợp lệ lúc nhận” chưa bảo đảm “thao tác cập nhật sẽ hợp lệ lúc commit”.

### 3.2. Không lẫn dữ liệu nguồn và dữ liệu suy ra

Nếu tổng tiền được tính bởi:

\[
\text{total}=\sum_i (\text{quantity}_i\times\text{unit price}_i),
\]

thì `total` là **dữ liệu suy ra** từ các dòng hàng. Nếu lưu đồng thời cả dòng và tổng tiền, ta phải quyết định:

- Chỉ tính `total` khi cần, tránh hai bản sao có thể mâu thuẫn; hoặc
- Lưu `total` để phục vụ hiệu năng/kiểm toán, và bảo đảm nó được cập nhật nhất quán với các dòng.

Lưu dữ liệu suy ra là một **đánh đổi có chủ đích**. Đừng kỳ vọng phép lưu hai bản sao tự giữ được quan hệ toán học khi một bản sao thay đổi.

## 4. Trách nhiệm bảo vệ dữ liệu thuộc về ai?

Một bất biến phải có **ranh giới sở hữu**: thành phần nào cho phép tạo, sửa, xóa hoặc ghi nhận trạng thái liên quan?

| Tầng | Trách nhiệm điển hình | Điều không nên hứa quá mức |
|---|---|---|
| **Bên gọi / UI** | Hướng dẫn nhập đúng, phát hiện lỗi sớm | Không thể là tuyến phòng thủ duy nhất: dữ liệu UI có thể bị giả mạo |
| **API / biên hệ thống** | Parse, xác thực kiểu/miền, quyền truy cập, chuyển đổi đơn vị | Không tự bảo đảm trạng thái CSDL không đổi giữa kiểm tra và cập nhật |
| **Mô hình miền / đối tượng** | Ngăn tạo trạng thái không hợp lệ, cung cấp thao tác có nghĩa | Không kiểm soát được mọi writer khác nếu dữ liệu được lưu ngoài đối tượng |
| **Dịch vụ nghiệp vụ** | Điều phối nhiều đối tượng, tính toán quy tắc, chọn giao dịch | Không thể tự tạo tính nguyên tử phân tán chỉ bằng vài lệnh tuần tự |
| **Cơ sở dữ liệu** | Ràng buộc kiểu, khóa, tính duy nhất, tham chiếu và giao dịch | Không tự hiểu mọi chính sách nghiệp vụ hay dữ liệu từ dịch vụ khác |
| **Hạ tầng / hệ điều hành** | Cấp tài nguyên, lưu trữ và đồng bộ theo hợp đồng | Không sửa được đặc tả kinh doanh sai |

**Trách nhiệm cần được phân tầng nhưng không bị bỏ trống.** Nếu chỉ UI kiểm tra `quantity>=0` mà API hoặc tiến trình nền có thể ghi trực tiếp CSDL, bất biến có đường đi bị phá.

### 4.1. Một nguyên tắc thiết kế

> Thành phần nào **sở hữu trạng thái** nên cung cấp những thao tác giữ trạng thái hợp lệ; thành phần nào **đi qua ranh giới không tin cậy** phải kiểm tra hoặc chuyển đổi đầu vào theo hợp đồng.

Ví dụ một `BankAccount` không nên công khai phép gán `balance=-999` nếu quy tắc nghiệp vụ cấm âm; thay vào đó cung cấp `deposit`, `withdraw` với kiểm tra phù hợp. Nhưng nếu tài khoản còn được thay đổi bởi SQL trực tiếp hoặc một dịch vụ khác, lớp đối tượng không thể là cơ chế bảo vệ duy nhất.

### 4.2. Kiểm tra lặp có phải luôn lãng phí?

Không. Một số kiểm tra ở nhiều tầng có mục đích khác nhau:

- **API** trả thông báo lỗi thân thiện ngay khi nhận dữ liệu sai.
- **Đối tượng miền** ngăn lập trình viên nội bộ vô tình tạo dữ liệu không hợp lệ.
- **CSDL** chặn những đường ghi khác và bảo vệ trước cạnh tranh đồng thời.

Nhưng lặp một phép tính rất tốn kém ở mọi bước mà không tăng bảo đảm có thể gây chậm. Cần xác định **nguồn sự thật** của bất biến và các tầng kiểm tra bổ trợ, thay vì sao chép cùng một quy tắc mơ hồ ở nhiều nơi.

## 5. Tạo đối tượng hợp lệ ngay từ đầu

Một cách giảm số trạng thái sai là **kiểm tra ở lúc tạo đối tượng**, rồi hạn chế cách sửa tùy ý. Ví dụ trong Python 3, ta có thể dùng `dataclass(frozen=True)`:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price_cents: int

    def __post_init__(self):
        if type(self.sku) is not str or not self.sku.strip():
            raise ValueError("sku must be a non-empty string")
        if type(self.quantity) is not int or self.quantity <= 0:
            raise ValueError("quantity must be a positive integer")
        if (
            type(self.unit_price_cents) is not int
            or self.unit_price_cents < 0
        ):
            raise ValueError("unit price must be a non-negative integer")

    @property
    def subtotal_cents(self) -> int:
        return self.quantity * self.unit_price_cents
~~~

Hai bất biến số học quan trọng:

\[
\text{quantity}>0,\qquad
\text{unit\_price\_cents}\ge0,
\]

nên:

\[
\text{subtotal\_cents}
=\text{quantity}\cdot\text{unit\_price\_cents}
\ge0.
\]

**Vì sao dùng `unit_price_cents` thay số thực?** Ở ví dụ nhập môn, lưu giá bằng số nguyên đơn vị nhỏ nhất (như xu trong một loại tiền có hai chữ số thập phân) giúp tránh nhiều lỗi so sánh/làm tròn của số thực nhị phân. Trong sản phẩm thật phải quy định **loại tiền, đơn vị nhỏ nhất, thuế, làm tròn và giới hạn số**, vì không phải mọi loại tiền đều có cùng quy ước phần thập phân.

### 5.1. Kiểu `int` chưa đủ để phát biểu bất biến

Python xem `bool` là kiểu con của `int`; `isinstance(True,int)` trả `True`. Vì ví dụ muốn từ chối giá trị `True` làm số lượng, nó dùng **`type(x) is int`**. Đây là lựa chọn hợp đồng cụ thể, không phải yêu cầu chung cho mọi hệ thống.

### 5.2. `frozen=True` giúp gì, và không giúp gì?

Với `OrderLine` ở trên, sau khi tạo, cú pháp gán thông thường như `line.quantity = -1` bị từ chối. Điều này giảm nguy cơ phá bất biến thông qua cập nhật trực tiếp.

Nhưng cần hiểu giới hạn:

- `frozen=True` **không phải cơ chế bảo mật** chống mã cố ý can thiệp vào nội bộ Python.
- Nếu trường của đối tượng chứa **danh sách hoặc dict có thể thay đổi**, chỉ khóa thuộc tính bên ngoài **không làm các phần tử bên trong bất biến**.
- Bảo đảm hiện có phụ thuộc vào việc dữ liệu được tạo qua constructor và không bị phá bằng đường sửa khác.

Vì vậy, tính bất biến của đối tượng là **công cụ thiết kế**, không thay thế hoàn toàn các ranh giới kiểm soát dữ liệu bên ngoài.

## 6. Bất biến của đối tượng tổng hợp: một đơn hàng

Một đơn hàng chứa nhiều dòng. Với ví dụ này, ta chọn những quy tắc sau:

1. Đơn hàng phải có **ít nhất một** dòng.
2. Mỗi dòng là `OrderLine` hợp lệ.
3. Mỗi SKU xuất hiện **tối đa một lần** trong cùng đơn hàng.
4. Tổng tiền được **tính từ các dòng**, không lưu một trường độc lập có thể bị lệch.
5. Không cho phép sửa các dòng hiện có tại chỗ sau khi tạo đối tượng.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class Order:
    lines: tuple[OrderLine, ...]

    def __post_init__(self):
        if type(self.lines) is not tuple or not self.lines:
            raise ValueError("order requires a non-empty tuple of lines")
        if any(type(line) is not OrderLine for line in self.lines):
            raise TypeError("every line must be an OrderLine")
        skus = [line.sku for line in self.lines]
        if len(set(skus)) != len(skus):
            raise ValueError("duplicate SKUs are not allowed")

    @property
    def total_cents(self) -> int:
        return sum(line.subtotal_cents for line in self.lines)


order = Order((
    OrderLine("BOOK-001", 2, 12500),
    OrderLine("PEN-002", 3, 1500),
))
assert order.total_cents == 29500
~~~

**Bất biến aggregate:** với mọi `line` trong `order.lines`, lượng đặt là số nguyên dương, giá không âm và SKU không trùng. Tổng được định nghĩa là:

\[
\boxed{\text{total\_cents}
=\sum_{line\in order.lines}
line.quantity\times line.unit\_price\_cents.}
\]

Trong ví dụ, \(2\times12500+3\times1500=29500\). Bất biến không yêu cầu tổng tiền **không thay đổi giữa các đơn hàng khác nhau**; nó yêu cầu tổng tiền của **mỗi đơn** bằng tổng các dòng hiện tại của đơn ấy.

### 6.1. Vì sao chọn tuple?

`tuple` không hỗ trợ các thao tác thay đổi độ dài như `append` hoặc gán phần tử theo chỉ số. Mỗi `OrderLine` trong ví dụ cũng không sửa thuộc tính trực tiếp theo cú pháp thông thường. Kết hợp hai lựa chọn này giúp tránh trường hợp đối tượng `Order` được tạo hợp lệ nhưng sau đó có người sửa `lines` thành một danh sách có số lượng âm.

Nếu cần chỉnh đơn hàng, ta **tạo trạng thái mới** bằng thao tác nghiệp vụ đã định nghĩa, thay vì sửa từng trường tùy ý.

## 7. Chuyển trạng thái hợp lệ: từ một đơn hàng sang đơn hàng mới

Thiết kế an toàn cần xem không chỉ **trạng thái hiện tại** mà còn **quy tắc biến đổi trạng thái**.

Nếu \(I(s)\) là bất biến, một thao tác \(F\) giữ bất biến khi:

\[
\boxed{
I(s)\land Pre_F(s,x)
\ \Longrightarrow\
I(F(s,x)),
}
\]

với điều kiện \(F(s,x)\) hoàn tất thành công và có ngữ nghĩa xác định. Một quy tắc mạnh hơn còn yêu cầu các dữ liệu ngoài phạm vi được phép sửa **giữ nguyên**.

Ví dụ cập nhật số lượng của một SKU bằng cách trả về **đơn hàng mới**:

~~~python
def change_quantity(order: Order, sku: str, new_quantity: int) -> Order:
    if type(order) is not Order:
        raise TypeError("order must be an Order")
    if type(sku) is not str:
        raise TypeError("sku must be a string")
    if type(new_quantity) is not int or new_quantity <= 0:
        raise ValueError("new quantity must be positive")

    found = False
    updated = []
    for line in order.lines:
        if line.sku == sku:
            found = True
            updated.append(
                OrderLine(line.sku, new_quantity, line.unit_price_cents)
            )
        else:
            updated.append(line)
    if not found:
        raise KeyError(sku)
    return Order(tuple(updated))


original = Order((OrderLine("BOOK-001", 2, 12500),))
changed = change_quantity(original, "BOOK-001", 3)
assert original.total_cents == 25000
assert changed.total_cents == 37500
~~~

Thao tác này **không hỗ trợ số lượng 0** vì mô hình đã chọn mỗi dòng phải có số lượng dương. Để xóa một dòng, nên cung cấp **thao tác khác** và xác định phải làm gì nếu xóa dòng cuối cùng: từ chối vì đơn rỗng không hợp lệ, hoặc sửa đặc tả để cho phép đơn nháp rỗng.

### 7.1. Vì sao bảo toàn bất biến?

Giả sử `order` ban đầu hợp lệ:

1. Các dòng không đổi giữ nguyên bất biến vì tham chiếu tới `OrderLine` hợp lệ.
2. Dòng được thay có `new_quantity>0`, giá được giữ nguyên và SKU không đổi.
3. Không thêm hoặc nhân bản SKU, nên tính duy nhất vẫn đúng.
4. Số lượng dòng không thay đổi, nên đơn vẫn không rỗng.
5. Constructor `Order` kiểm tra lại các điều kiện của aggregate trước khi trả kết quả.

Như vậy, với tiền điều kiện đúng và một SKU có mặt, **đơn mới hợp lệ**. Đơn cũ không bị sửa qua thao tác này. Lập luận này đúng với mô hình đối tượng thuần, không tự bao gồm thao tác lưu đơn vào CSDL hay các cập nhật đồng thời.

### 7.2. Hai chiến lược cập nhật

| Chiến lược | Cách hoạt động | Điều cần chú ý |
|---|---|---|
| **Tạo bản mới** | Tạo trạng thái hợp lệ mới rồi thay tham chiếu | Chi phí sao chép; cập nhật nhiều nơi phải phối hợp |
| **Sửa tại chỗ** | Thay đổi các trường của đối tượng hiện có | Cần đóng gói, quyền sở hữu và bảo vệ các trạng thái trung gian |

Không có chiến lược nào luôn tối ưu. Dữ liệu lớn có thể sử dụng cấu trúc bất biến chia sẻ cấu trúc (*persistent data structures*) để tránh sao chép toàn bộ; nhưng đó là một thiết kế cấu trúc dữ liệu riêng, không tự có khi dùng `tuple` và copy thông thường.

## 8. Trạng thái trung gian có thể không hợp lệ: ranh giới quan sát

Một thao tác gồm nhiều bước có thể tạm thời vi phạm một quan hệ trong khi **chưa hoàn tất**. Ví dụ cập nhật hai số dư:

~~~text
Trước: A = 100, B = 50; tổng = 150
Trừ 30 khỏi A: A = 70, B = 50; tổng tạm = 120
Cộng 30 vào B: A = 70, B = 80; tổng = 150
~~~

Nếu bất biến hệ thống là “tổng tài sản của hai tài khoản không đổi qua một giao dịch chuyển tiền **không phí**”, thì trạng thái sau bước trừ nhưng trước bước cộng không thỏa công thức. Tùy mô hình, điều này có thể chấp nhận được **ở bên trong thao tác nguyên tử**, miễn là **không ai quan sát nó như một trạng thái đã commit** và nếu có lỗi thì hệ thống có cơ chế khôi phục hợp lệ.

### 8.1. Bất biến phải ghi rõ mốc hiệu lực

Có hai cách phát biểu khác nhau:

- **Bất biến sau mỗi lệnh gán:** mạnh, thường không cần thiết cho thao tác thay đổi nhiều trường.
- **Bất biến tại ranh giới phương thức/giao dịch:** đối tượng hoặc dữ liệu phải hợp lệ sau khi thao tác thành công hoặc sau commit, theo hợp đồng được xác định.

Không được tuyên bố “có transaction thì mọi kết quả đọc ở bất kỳ chế độ cách ly nào cũng luôn nhất quán theo mọi quy tắc nghiệp vụ”. Các bảo đảm quan sát và cách ly khác nhau theo hệ quản trị, mức isolation và cấu trúc thao tác.

### 8.2. Tính nguyên tử và tính bền vững không đồng nghĩa

- **Nguyên tử** (*atomicity*): nhóm thay đổi được xem như một đơn vị thành công/thất bại theo hợp đồng giao dịch.
- **Nhất quán** (*consistency*): các ràng buộc được định nghĩa và được thực thi vẫn được bảo vệ tại ranh giới áp dụng.
- **Cách ly** (*isolation*): điều gì các giao dịch đồng thời có thể quan sát và tác động lên nhau.
- **Bền vững** (*durability*): kết quả đã commit được duy trì theo bảo đảm của hệ thống.

Đây là các ý trong **ACID**, nhưng để giữ đúng một bất biến xuyên nhiều bản ghi còn cần **thiết kế các ràng buộc và cơ chế đồng thời phù hợp**, không chỉ có từ khóa `transaction` trong mã.

## 9. Tồn kho: bảo toàn số lượng khi chuyển giữa hai kho

Xét một mô hình đơn giản có các kho A, B với lượng hàng nguyên không âm. Thao tác **chuyển hàng** từ A sang B với số lượng \(q>0\). Đặc tả:

**Tiền điều kiện:**

\[
A\ne B,\qquad q>0,\qquad stock[A]\ge q.
\]

**Hậu điều kiện khi thành công:**

\[
\begin{aligned}
stock'[A]&=stock[A]-q,\\
stock'[B]&=stock[B]+q,\\
stock'[K]&=stock[K]\quad(K\notin\{A,B\}).
\end{aligned}
\]

Từ đó suy ra hai bất biến:

1. **Tồn kho mỗi kho không âm.**
2. **Tổng lượng hàng không đổi qua thao tác chuyển**, nếu không có hao hụt, nhập/xuất ngoài mô hình.

### 9.1. Hàm thuần tạo trạng thái mới

~~~python
def transfer_stock(
    stocks: dict[str, int], source: str, destination: str, quantity: int
) -> dict[str, int]:
    """Chuyển q đơn vị giữa hai kho trong một snapshot dict.

    Không sửa stocks đầu vào. Chỉ áp dụng cho dữ liệu có số lượng nguyên
    không âm, mã kho dạng str và có đủ source, destination.
    """
    if type(stocks) is not dict:
        raise TypeError("stocks must be a dictionary")
    if any(
        type(code) is not str or type(value) is not int or value < 0
        for code, value in stocks.items()
    ):
        raise ValueError("invalid warehouse data")
    if type(source) is not str or type(destination) is not str:
        raise TypeError("warehouse codes must be strings")
    if source == destination:
        raise ValueError("source and destination must differ")
    if source not in stocks or destination not in stocks:
        raise KeyError("unknown warehouse")
    if type(quantity) is not int or quantity <= 0:
        raise ValueError("quantity must be positive")
    if stocks[source] < quantity:
        raise ValueError("insufficient stock")

    updated = stocks.copy()
    updated[source] -= quantity
    updated[destination] += quantity
    return updated


before = {"A": 5, "B": 7}
after = transfer_stock(before, "A", "B", 3)
assert before == {"A": 5, "B": 7}
assert after == {"A": 2, "B": 10}
assert sum(before.values()) == sum(after.values()) == 12
~~~

Hàm này phân tích được vì ta đã cố định **một snapshot từ điển trong bộ nhớ**. Nếu một hệ thống có hàng trăm tiến trình cùng thay đổi hai kho lưu trong CSDL, việc gọi hàm thuần rồi ghi từng kết quả **không tự tạo tính nguyên tử hoặc cách ly**. Để chuyển hàng ở CSDL phải thiết kế giao dịch thích hợp.

### 9.2. Không nhầm bất biến cục bộ với bất biến toàn cục

Điều kiện `stock[A]>=0` là bất biến **cục bộ** của một bản ghi kho. Điều kiện:

\[
\sum_{k\in warehouses} stock[k]=\text{một tổng đã định}
\]

là bất biến **toàn cục** trong phạm vi những thao tác **chỉ chuyển giữa kho**. Nó không thể giữ nguyên khi hệ thống cho phép **nhập thêm hàng, bán hàng hoặc hủy hàng**. Với hệ thống thật, nên mô hình hóa cả các luồng nhập/xuất hoặc sổ biến động, thay vì cố áp đặt tổng tồn kho bất biến trong mọi nghiệp vụ.

## 10. Tại sao kiểm tra trước rồi cập nhật sau có thể sai?

Xét một kho đang có **5** sản phẩm; hai yêu cầu đồng thời cùng đặt **4** sản phẩm.

~~~text
Thời điểm       Yêu cầu A                 Yêu cầu B
----------      --------------------      --------------------
1               Đọc tồn kho = 5
2                                         Đọc tồn kho = 5
3               Kiểm tra 5 >= 4: đạt
4                                         Kiểm tra 5 >= 4: đạt
5               Trừ 4; ghi kết quả
6                                         Trừ 4; ghi kết quả
~~~

Tùy cách ghi, ta có thể gặp:

- **Lost update:** cả hai cùng ghi giá trị 1; hệ thống ghi nhận hai giao dịch đặt hàng nhưng tồn kho chỉ giảm một lần.
- **Oversell/tồn âm:** cả hai lần trừ được áp dụng nối tiếp dựa trên những điều kiện kiểm tra cũ, khiến kết quả không thỏa bất biến.

Việc dùng `if stock >= quantity` ở ứng dụng **không đủ** nếu đọc và cập nhật không được bảo vệ như một thao tác nhất quán.

### 10.1. Cập nhật có điều kiện trong cơ sở dữ liệu

Một cách tiếp cận là đưa **điều kiện và phép trừ** vào cùng một thao tác cập nhật có điều kiện:

~~~sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE sku = :sku
  AND quantity >= :requested;
~~~

Trong hợp đồng ứng dụng:

- `:requested` phải là số nguyên **dương**, được xác thực trước khi chạy.
- `sku` phải xác định đúng một bản ghi theo khóa.
- Chỉ xem cập nhật thành công nếu số hàng được sửa là **1** (theo ngữ nghĩa hàng bị ảnh hưởng của hệ quản trị đang dùng).
- Nếu không sửa được hàng nào, xử lý là **không tồn tại SKU hoặc không đủ tồn**, theo quy tắc API đã định.

Một câu `UPDATE` có điều kiện là công cụ quan trọng để tránh tách “kiểm tra” và “ghi” thành hai quyết định dựa trên dữ liệu cũ. Nhưng nếu thao tác còn phải **tạo bản ghi đơn hàng, giữ chỗ hoặc cập nhật kho khác**, các cập nhật liên quan phải được điều phối trong một giao dịch có bảo đảm phù hợp.

### 10.2. Khi cần bảo vệ quan hệ giữa nhiều bản ghi

Ví dụ chuyển \(q\) sản phẩm từ kho A sang B:

~~~text
BEGIN TRANSACTION
  Kiểm tra và trừ q khỏi kho A (có điều kiện)
  Nếu không đủ: ROLLBACK
  Cộng q vào kho B
  Nếu bước hai thất bại: ROLLBACK
COMMIT
~~~

Đây là **mô tả thuật toán giao dịch**, không phải mã SQL đầy đủ cho mọi hệ quản trị. Để hiện thực chính xác cần xem **khóa, mức cách ly, xử lý deadlock, chính sách thử lại, khóa duy nhất, hàng đợi thao tác và quy tắc lỗi** của hệ cụ thể.

## 11. Ràng buộc CSDL: bất biến nào có thể đưa xuống tầng lưu trữ?

CSDL quan hệ cung cấp nhiều ràng buộc để bảo vệ dữ liệu kể cả khi có nhiều ứng dụng cùng ghi.

~~~sql
CREATE TABLE products (
    sku VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    unit_price_cents BIGINT NOT NULL
        CHECK (unit_price_cents >= 0)
);

CREATE TABLE inventory (
    sku VARCHAR(64) PRIMARY KEY,
    quantity BIGINT NOT NULL
        CHECK (quantity >= 0),
    FOREIGN KEY (sku) REFERENCES products(sku)
);

CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity BIGINT NOT NULL
        CHECK (quantity > 0),
    unit_price_cents BIGINT NOT NULL
        CHECK (unit_price_cents >= 0),
    PRIMARY KEY (order_id, sku),
    FOREIGN KEY (sku) REFERENCES products(sku)
);
~~~

Ý nghĩa:

- `PRIMARY KEY` ngăn hai bản ghi có cùng khóa theo ngữ nghĩa của hệ quản trị.
- `NOT NULL` loại giá trị null ở các trường bắt buộc.
- `CHECK` bảo vệ điều kiện trên giá trị của một hàng.
- `FOREIGN KEY` bảo vệ quan hệ tham chiếu giữa bản ghi.
- Khóa ghép `(order_id, sku)` buộc mỗi SKU xuất hiện tối đa một lần trong một đơn, theo mô hình đã chọn.

**Phạm vi ví dụ:** phần DDL này chỉ minh họa một số quy tắc; chưa tạo bảng `orders` hoặc khóa ngoại `order_id`, chưa định nghĩa thuế, tiền tệ hay toàn bộ ràng buộc nghiệp vụ. Nếu dùng trong sản phẩm, phải bổ sung lược đồ và cơ chế migration phù hợp.

### 11.1. Hai chi tiết SQL dễ bị bỏ qua

**Thứ nhất, `CHECK` không luôn thay `NOT NULL`.** Trong logic ba giá trị của SQL, biểu thức kiểm tra cho kết quả **UNKNOWN** do `NULL` thường không bị xem là thất bại của `CHECK`. Vì thế, trường số lượng cần `NOT NULL` **và** `CHECK (quantity >= 0)` nếu muốn loại cả NULL và số âm.

**Thứ hai, ràng buộc chỉ bảo vệ điều nó phát biểu.** `FOREIGN KEY (sku)` chứng minh sản phẩm được tham chiếu tồn tại theo ngữ nghĩa của CSDL; không chứng minh sản phẩm đang bán, kho đủ hàng, khách được phép mua hay tổng tiền phù hợp.

### 11.2. Quy tắc xuyên nhiều hàng khó hơn ràng buộc từng hàng

Ràng buộc:

\[
\text{order.total}=\sum_{\text{dòng thuộc order}}\text{line.subtotal}
\]

liên quan đến **nhiều hàng**. Thường không thể bảo vệ đầy đủ chỉ bằng một `CHECK` đơn giản trên mỗi hàng. Có thể lựa chọn:

- **Không lưu tổng riêng**, tính tổng từ các dòng khi cần.
- **Dùng logic giao dịch** để cập nhật tổng và dòng đồng thời.
- **Dùng trigger hoặc cơ chế CSDL** phù hợp, với kiểm soát đồng thời và thử nghiệm cẩn thận.
- **Lưu tổng đã chốt như dữ liệu lịch sử** và quy định không sửa dòng sau khi chốt, hoặc ghi bút toán điều chỉnh thay vì sửa quá khứ.

Lựa chọn phụ thuộc vào yêu cầu truy vấn, tính bất biến lịch sử và đặc điểm hệ quản trị. Không có một giải pháp duy nhất cho mọi mô hình dữ liệu.

## 12. Dữ liệu dùng chung, aliasing và quyền sở hữu

Một đối tượng có thể được tham chiếu ở nhiều nơi. Nếu một thành phần sửa nó, thành phần khác có thể quan sát trạng thái không còn thỏa những giả định trước đó.

~~~python
original = {"sku": "BOOK-001", "quantity": 5}
alias = original
alias["quantity"] = -3

assert original["quantity"] == -3
~~~

`alias` không tạo bản sao; nó chỉ là **một tên khác của cùng dict**. Nếu một dịch vụ cho đối tác giữ tham chiếu trực tiếp tới cấu trúc nội bộ, đối tác có thể sửa dữ liệu mà không đi qua thao tác kiểm tra bất biến.

### 12.1. Sao chép nông không đồng nghĩa độc lập hoàn toàn

~~~python
order_data = {"lines": [{"sku": "BOOK-001", "quantity": 2}]}
copy_data = order_data.copy()
copy_data["lines"][0]["quantity"] = -1

assert order_data["lines"][0]["quantity"] == -1
~~~

`dict.copy()` tạo dict ngoài mới nhưng **giữ tham chiếu tới danh sách `lines` cũ**. Muốn cách ly hoàn toàn những phần tử có thể sửa, cần một thiết kế sao chép sâu, đối tượng bất biến hoặc quy tắc quyền sở hữu. Sao chép sâu cũng phải được xem xét về chi phí và ý nghĩa với đối tượng kết nối/tài nguyên.

### 12.2. Đóng gói thao tác thay vì mở đường sửa tùy ý

Một API tốt có thể cho phép:

~~~text
increase_quantity(sku, delta)
reserve_stock(sku, requested)
release_reservation(reservation_id)
~~~

thay vì cho mọi nơi ghi trực tiếp:

~~~text
inventory[sku].quantity = some_value
~~~

Các thao tác có tên gọi nghiệp vụ giúp kiểm tra **điều kiện trước**, cập nhật **đúng phạm vi** và đưa ra **bảo đảm sau**. Nhưng nếu vẫn còn một đường ghi CSDL trực tiếp không bị kiểm soát, bất biến có thể bị phá từ đường đó; cần nhất quán về quyền truy cập và cơ chế bảo vệ dữ liệu.

## 13. Bất biến theo vòng đời: máy trạng thái đơn hàng

Nhiều điều kiện không chỉ phụ thuộc vào các giá trị hiện tại mà còn phụ thuộc **lịch sử chuyển trạng thái**.

Ví dụ quy tắc đơn hàng:

~~~text
DRAFT ───────→ PLACED ───────→ PAID ───────→ FULFILLED
  │               │              │
  └─→ CANCELLED ←─┘              └─→ REFUND_PENDING
                                     │
                                     └─→ REFUNDED
~~~

Đây là **một thiết kế minh họa**, không phải luồng chuẩn cho mọi hệ thống thương mại điện tử.

Có thể nêu bất biến hoặc quy tắc chuyển:

- Một đơn ở trạng thái `PAID` phải có bằng chứng thanh toán thành công theo hệ thống thanh toán đã tích hợp.
- Đơn `FULFILLED` không được quay về `DRAFT` bằng một cập nhật trạng thái tùy ý.
- Một giao dịch hoàn tiền phải có **định danh và số tiền hợp lệ**, tránh hoàn tiền nhiều lần cho cùng yêu cầu.

### 13.1. Bất biến trạng thái khác luật chuyển trạng thái

Điều kiện “đơn ở trạng thái `PAID` có mã giao dịch thanh toán” là **ràng buộc trên trạng thái hiện tại**.

Điều kiện “không chuyển trực tiếp từ `FULFILLED` về `DRAFT`” là **ràng buộc trên cặp trạng thái trước–sau**. Nó không thể được chứng minh chỉ từ một bản ghi trạng thái cuối nếu không biết trạng thái trước hoặc lịch sử chuyển.

Nếu quy tắc cần phụ thuộc lịch sử, có thể phải sử dụng **nhật ký sự kiện, bản ghi giao dịch hoặc máy trạng thái có kiểm soát chuyển**.

### 13.2. Bất biến lịch sử và dữ liệu thời gian

Một đơn đã chốt có thể cần giữ nguyên **đơn giá tại thời điểm mua**, ngay cả khi giá sản phẩm trong danh mục thay đổi sau đó. Nếu chỉ truy xuất giá hiện tại từ bảng sản phẩm, tổng tiền lịch sử có thể bị thay đổi theo thời gian.

Mô hình thường lưu một **bản chụp đơn giá trên dòng đơn hàng**, cùng loại tiền và quy tắc thuế áp dụng ở thời điểm chốt. Trách nhiệm bất biến “hóa đơn lịch sử không tự đổi” nằm ở mô hình nghiệp vụ và đường cập nhật, không chỉ ở phép cộng tổng tiền.

## 14. Bất biến và đồng thời: tình huống nào cần cách ly?

Trong chương trình tuần tự, ta có thể chứng minh:

\[
I(S_t)\land Pre\Longrightarrow I(S_{t+1}).
\]

Trong hệ nhiều luồng hoặc nhiều tiến trình, một thao tác có thể bị **xen kẽ** với thao tác khác. Nếu hai thao tác đều đọc cùng một trạng thái cũ và cập nhật độc lập, lập luận “mỗi thao tác đúng khi chạy riêng” chưa chứng minh kết quả hợp lệ dưới mọi lịch xen kẽ.

### 14.1. Lỗi write skew

Giả sử quy tắc hệ thống là **phải luôn có ít nhất một nhân viên trực**. Hai nhân viên A, B đều đang trực. Hai giao dịch:

1. Giao dịch 1 kiểm tra B đang trực, nên cho A nghỉ.
2. Giao dịch 2 kiểm tra A đang trực, nên cho B nghỉ.
3. Mỗi giao dịch cập nhật **một bản ghi khác nhau**.

Nếu cơ chế cách ly cho phép cả hai giao dịch cùng commit từ các snapshot cũ, kết quả có thể là **không còn ai trực**, vi phạm bất biến toàn cục. Mỗi bản ghi riêng vẫn có giá trị hợp lệ.

Do đó, `CHECK (on_duty IN (...))` ở từng hàng không đủ bảo vệ quy tắc “ít nhất một người trực”. Cần cơ chế đồng thời hoặc cách tổ chức dữ liệu/giao dịch bảo đảm quan hệ toàn cục trong môi trường thực tế, ví dụ dùng mức cách ly thích hợp, khóa phối hợp, hoặc chuyển bài toán về cập nhật có điều kiện trên một bản ghi sở hữu chung.

### 14.2. Bất biến đòi hỏi “cửa sổ nhất quán”

Một bản ghi A đúng lúc \(t_1\), bản ghi B đúng lúc \(t_2\) **không chứng minh** quan hệ giữa A và B đúng tại một thời điểm chung. Muốn kiểm tra ràng buộc liên bảng, cần snapshot hoặc giao dịch có **ngữ nghĩa nhất quán** đủ mạnh cho bất biến đó.

Không nên hứa “đọc có transaction thì sẽ thấy mọi bảng khớp nhau” nếu chưa xác định mức cách ly và cơ chế đọc/ghi của hệ quản trị đang dùng.

## 15. Bất biến cục bộ và tính nhất quán cuối cùng trong hệ phân tán

Nếu dữ liệu nằm trên nhiều dịch vụ hoặc nhiều cơ sở dữ liệu, không phải lúc nào cũng có một giao dịch nguyên tử bao trùm tất cả.

Ví dụ:

~~~text
Order Service ── phát sự kiện ──→ Inventory Service
       │                              │
    tạo đơn                       giữ tồn kho
       │                              │
       └──────── trạng thái được đồng bộ dần ────────┘
~~~

Một dịch vụ có thể đã ghi đơn nhưng dịch vụ kho **chưa xử lý sự kiện**. Nếu yêu cầu sản phẩm cho phép **nhất quán cuối cùng** (*eventual consistency*), hợp đồng phải nêu các trạng thái như `PENDING_RESERVATION`, `RESERVED`, `REJECTED` và cách xử lý lỗi.

### 15.1. Không giả vờ có bất biến tức thời khi hệ thống chỉ cam kết cuối cùng

Một ràng buộc:

> “Mọi đơn ở trạng thái `CONFIRMED` đều đã được giữ hàng thành công”

có thể được bảo vệ bằng cách **chỉ chuyển sang `CONFIRMED` khi đã nhận bằng chứng giữ hàng**. Trước đó, đơn ở trạng thái chờ. Cách mô hình hóa trạng thái làm cho bất biến **cục bộ có ý nghĩa** ngay cả khi các dịch vụ hoàn thành ở những thời điểm khác nhau.

Nếu hệ thống chỉ cam kết một phép đối soát sẽ sửa dữ liệu sau, không nên khẳng định “dữ liệu liên dịch vụ luôn khớp tại mọi thời điểm”.

### 15.2. Thử lại và xử lý trùng

Sự kiện mạng có thể được gửi lại; một hành động giữ hàng bị xử lý hai lần có thể trừ tồn kho hai lần. Cần hợp đồng về **idempotency**, ví dụ mỗi `reservation_id` chỉ được áp dụng một lần tại dịch vụ sở hữu kho.

Nhưng gắn một ID vào thông điệp **chưa đủ** nếu dịch vụ không lưu và kiểm tra ID bằng thao tác nhất quán với cập nhật tồn kho. Phần bảo vệ chống trùng phải được thiết kế ở **nơi có quyền thay đổi trạng thái**.

### 15.3. Bù trừ không phải quay ngược thời gian

Trong mô hình *saga*, một bước thất bại có thể kích hoạt **hành động bù trừ**: ví dụ hủy đặt hàng hoặc trả lại phần giữ kho. Hành động bù là **một thao tác nghiệp vụ mới** và cũng có thể thất bại, bị thử lại hoặc cần kiểm soát đồng thời. Không nên xem nó đồng nhất với rollback ACID tức thời qua nhiều cơ sở dữ liệu độc lập.

## 16. Kiểm thử bất biến: từ ca biên đến kiểm thử theo tính chất

Một bất biến có thể được kiểm tra sau **mọi thao tác công khai** trên một đối tượng trong môi trường thử nghiệm.

### 16.1. Ca kiểm thử có hệ thống

Với `OrderLine`:

| Ca | Đầu vào | Kỳ vọng |
|---|---|---|
| Hợp lệ | `("A", 2, 100)` | Tạo thành công, subtotal = 200 |
| Số lượng 0 | `("A", 0, 100)` | Từ chối |
| Số lượng âm | `("A", -1, 100)` | Từ chối |
| Giá âm | `("A", 2, -100)` | Từ chối |
| SKU rỗng | `("", 2, 100)` | Từ chối |
| Sai kiểu | `("A", True, 100)` | Từ chối theo hợp đồng nghiêm ngặt |

Với `Order`:

- Tuple rỗng bị từ chối.
- Hai dòng có cùng SKU bị từ chối.
- Tổng tiền bằng tổng các subtotal.
- Sau `change_quantity`, đối tượng cũ không đổi, đối tượng mới hợp lệ.

### 16.2. Ví dụ kiểm thử bằng Python

~~~python
def test_order_invariants():
    line = OrderLine("A", 2, 100)
    assert line.subtotal_cents == 200

    order = Order((line, OrderLine("B", 1, 50)))
    assert order.total_cents == 250

    changed = change_quantity(order, "A", 3)
    assert changed.total_cents == 350
    assert order.total_cents == 250

    try:
        OrderLine("A", 0, 100)
    except ValueError:
        pass
    else:
        raise AssertionError("zero quantity should be rejected")

    try:
        Order((OrderLine("A", 1, 100), OrderLine("A", 2, 100)))
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate SKU should be rejected")
~~~

Đây là **mã minh họa** đặt cùng các lớp và hàm ở trên, không phải kết quả chạy kiểm thử trong quá trình biên soạn bài.

### 16.3. Kiểm thử theo tính chất (*property-based testing*)

Thay vì chỉ kiểm tra vài giá trị cụ thể, ta có thể phát biểu tính chất cho mọi đầu vào hợp lệ:

> Với mọi trạng thái `stocks` có số lượng không âm, mọi cặp kho khác nhau tồn tại và mọi `q` thỏa \(0<q\le stocks[source]\), sau `transfer_stock`, mọi số lượng vẫn không âm, tổng không đổi và trạng thái đầu vào không bị sửa.

Một framework kiểm thử có thể sinh nhiều `stocks`, `source`, `destination`, `q` rồi kiểm tra những tính chất này. Những ca được sinh tự động cung cấp **bằng chứng thực nghiệm rộng hơn** ví dụ thủ công, nhưng chưa phải chứng minh toán học trên **mọi** trạng thái có thể xảy ra.

### 16.4. Kiểm thử đồng thời

Để kiểm tra bất biến tồn kho, cần thử các lịch thực thi có nhiều yêu cầu cùng giữ hoặc chuyển hàng. Những ca này phải kiểm tra:

- Có tồn âm hoặc cấp phát vượt tồn không?
- Có mất cập nhật không?
- Một yêu cầu gửi lại có bị thực hiện hai lần không?
- Nếu bước giữa thất bại, transaction có rollback đúng không?
- Khi đọc giữa các giao dịch, người dùng có quan sát trạng thái hợp lệ theo hợp đồng không?

Kiểm thử thông thường khó bao phủ **mọi lịch xen kẽ**. Với yêu cầu nghiêm ngặt, cần kết hợp phân tích thiết kế đồng thời, ràng buộc CSDL và phương pháp kiểm chứng phù hợp.

## 17. Di trú dữ liệu và thay đổi hợp đồng theo thời gian

Bất biến không đứng yên mãi: sản phẩm có thể thay đổi yêu cầu. Ví dụ từ “một đơn không được có SKU trùng” sang “cho phép nhiều dòng cùng SKU nhưng khác đợt giao hàng”.

Nếu đổi quy tắc:

1. Xác định **bất biến cũ** và **bất biến mới**.
2. Kiểm tra dữ liệu hiện có có hợp lệ theo bất biến mới không.
3. Thiết kế chuyển đổi/migration khi cần.
4. Điều chỉnh API, validation, lớp miền, ràng buộc CSDL và các thao tác cập nhật.
5. Xem xét thứ tự triển khai khi phiên bản cũ và mới cùng chạy.
6. Kiểm tra đường đọc/ghi cũ có thể tạo dữ liệu phá quy tắc mới không.

### 17.1. Mở rộng miền và thu hẹp miền

Nếu quy tắc mới **nghiêm hơn**, dữ liệu cũ có thể bị coi là không hợp lệ. Ví dụ thêm `NOT NULL` vào trường trước đây được phép null: cần xử lý các bản ghi hiện có trước khi áp dụng ràng buộc.

Nếu quy tắc mới **rộng hơn**, một phiên bản dịch vụ cũ có thể không biết xử lý giá trị mới. Ví dụ, API trạng thái đơn bổ sung `PARTIALLY_REFUNDED` nhưng các client cũ chỉ biết `PAID` và `REFUNDED`; cần chiến lược tương thích và xử lý giá trị không biết.

### 17.2. Dữ liệu lịch sử có thể cần giữ nguyên

Một thay đổi giá sản phẩm hôm nay không được tự làm thay đổi giá trên hóa đơn đã phát hành hôm trước nếu hợp đồng quy định hóa đơn là bản ghi lịch sử. Bởi vậy, nên phân biệt **thông tin tham chiếu hiện tại** với **giá trị đã chốt tại thời điểm giao dịch**.

## 18. Bất biến, bảo mật và độ tin cậy

Dữ liệu “hợp lệ” theo hình dạng không đồng nghĩa “được phép sử dụng”. Một yêu cầu có `quantity=3`, `sku` tồn tại, JSON đúng dạng vẫn có thể đến từ người **không được quyền** đặt hàng.

### 18.1. Phân biệt tính hợp lệ và quyền hạn

- **Validation:** dữ liệu có đúng kiểu/miền/quy tắc không?
- **Authentication:** bên gọi là ai theo cơ chế xác thực?
- **Authorization:** bên gọi có được phép thực hiện thao tác trên tài nguyên cụ thể không?

Một hệ thống phải làm rõ cả ba. Không nên dùng bất biến dữ liệu làm lý do bỏ kiểm soát quyền truy cập, hoặc ngược lại.

### 18.2. Không dùng dữ liệu không tin cậy để “chứng minh” tính hợp lệ

Ví dụ client gửi:

~~~json
{
  "order_id": 17,
  "quantity": 4,
  "stock_verified": true
}
~~~

Trường `stock_verified: true` từ client **không chứng minh** kho còn đủ hàng tại thời điểm server đặt chỗ. Phần tử sở hữu kho phải kiểm tra trên trạng thái được bảo vệ của nó. Tương tự, tổng tiền do client gửi không nên được tin như giá trị cuối nếu server cần áp dụng bảng giá, thuế, chính sách giảm giá có thẩm quyền.

### 18.3. Sự cố phần cứng và hỏng dữ liệu

Một chứng minh rằng phép cập nhật **bảo toàn bất biến theo chương trình** dựa trên giả định rằng môi trường thực thi và lưu trữ hoạt động theo mô hình. Trong vận hành thực, còn cần cân nhắc sao lưu, kiểm tra toàn vẹn, phục hồi, giám sát lỗi và quản lý quyền truy cập. Không có bất biến ứng dụng nào tự bảo đảm dữ liệu an toàn trước mọi lỗi thiết bị hoặc mọi tác nhân độc hại.

## 19. Chi phí duy trì bất biến và đánh đổi thiết kế

Bảo vệ bất biến cũng có chi phí tính toán và vận hành:

| Cách bảo vệ | Chi phí/đánh đổi có thể có | Lợi ích |
|---|---|---|
| Kiểm tra lúc tạo đối tượng | Tăng chi phí tạo và xử lý lỗi | Ngăn trạng thái sai xuất hiện từ constructor |
| Không cho sửa trực tiếp | Có thể cần tạo bản mới | Giảm đường cập nhật không kiểm soát |
| Tính tổng khi đọc | Phải duyệt các dòng | Tránh lệch tổng lưu dư thừa |
| Lưu tổng có kiểm soát | Cần cập nhật nhất quán khi ghi | Truy vấn tổng nhanh hơn trong một số trường hợp |
| Constraint CSDL | Tăng chi phí kiểm tra/duy trì chỉ mục | Chặn nhiều đường ghi không hợp lệ |
| Giao dịch/khóa | Có thể tăng chờ đợi và tranh chấp | Bảo vệ cập nhật nhiều bước hoặc cạnh tranh |
| Snapshot hoặc copy | Chi phí bộ nhớ và sao chép | Cách ly trạng thái trong lúc xử lý |

Không nên loại bỏ kiểm tra quan trọng chỉ vì nó tốn chi phí. Thay vào đó:

1. Xác định **bất biến nào thực sự bắt buộc**.
2. Chọn **ranh giới kiểm soát nhỏ nhất đủ bảo đảm** nó.
3. Giảm dữ liệu dư thừa hoặc thiết kế kiểu dữ liệu khiến trạng thái sai **khó biểu diễn**.
4. Đo chi phí trên khối lượng dữ liệu và mức đồng thời thực tế.
5. Nếu tối ưu, chứng minh tối ưu không mở thêm đường phá bất biến.

## 20. Các ngộ nhận thường gặp

| Ngộ nhận | Vì sao không đúng | Cách sửa |
|---|---|---|
| “Đúng kiểu là dữ liệu hợp lệ.” | Số âm vẫn có kiểu int | Thêm ràng buộc miền/quan hệ |
| “Bất biến nghĩa là giá trị không đổi.” | Giá trị có thể thay đổi mà quan hệ vẫn đúng | Phát biểu điều kiện logic thay vì cố định biến |
| “Kiểm tra ở UI là đủ.” | API, batch job, SQL trực tiếp vẫn có thể ghi | Kiểm tra tại ranh giới sở hữu và lưu trữ |
| “`frozen=True` làm mọi thứ bất biến.” | Trường lồng nhau vẫn có thể sửa | Dùng dữ liệu con bất biến/đóng gói phù hợp |
| “Copy dict là độc lập hoàn toàn.” | Copy nông chia sẻ đối tượng lồng nhau | Phân tích aliasing và sao chép |
| “Đặt `CHECK >= 0` là tự loại NULL.” | `CHECK` với UNKNOWN có thể không thất bại | Kết hợp `NOT NULL` khi cần |
| “Một transaction luôn giải mọi vấn đề đồng thời.” | Mức cách ly và đường ghi quyết định bảo đảm | Thiết kế ràng buộc và cơ chế cách ly cụ thể |
| “Hai giao dịch riêng lẻ đúng thì chạy đồng thời cũng đúng.” | Có thể xảy ra lost update, write skew | Kiểm tra lịch xen kẽ và tính nguyên tử |
| “Giao dịch phân tán giống một câu UPDATE.” | Nhiều dịch vụ có lỗi mạng và thời điểm riêng | Dùng trạng thái chờ, idempotency, bù trừ theo hợp đồng |
| “Dữ liệu có trường verified=true là đã được xác minh.” | Trường có thể do client tự gửi | Kiểm chứng ở thành phần có thẩm quyền |
| “Lưu total giúp luôn đúng và nhanh.” | Total có thể lệch khi một dòng đổi | Tính từ nguồn hoặc cập nhật giao dịch nhất quán |
| “Hợp lệ hôm nay nghĩa là hợp lệ với mọi phiên bản.” | Lược đồ và quy tắc có thể đổi | Migration, phiên bản hóa và kiểm tra tương thích |

## 21. Quy trình thiết kế và bảo vệ bất biến

Khi tạo một cấu trúc dữ liệu hay chức năng mới, hãy làm theo trình tự:

**Bước 1 — Xác định nguồn sự thật.** Dữ liệu được sở hữu bởi đối tượng, bảng CSDL hay một dịch vụ? Có bao nhiêu đường ghi?

**Bước 2 — Định nghĩa tập trạng thái hợp lệ.** Viết các điều kiện đơn trường, liên trường, duy nhất, tham chiếu và theo vòng đời.

**Bước 3 — Ghi rõ mốc phải đúng.** Bất biến đúng sau constructor, sau phương thức công khai, sau commit hay ngay cả trong các trạng thái trung gian?

**Bước 4 — Liệt kê thao tác được phép.** Tạo, sửa, xóa, chuyển, đặt chỗ, hoàn tiền… Mỗi thao tác có tiền/hậu điều kiện nào?

**Bước 5 — Kiểm tra bảo toàn.** Với mọi thao tác \(F\), xem \(I(s)\land Pre_F\Rightarrow I(F(s))\) có đúng không; những thành phần nào được phép sửa?

**Bước 6 — Bảo vệ các đường đồng thời.** Xem xét giao dịch, khóa, cập nhật có điều kiện, version check và cách ly đủ cho bất biến xuyên bản ghi.

**Bước 7 — Xác định đường lỗi.** Nếu thất bại ở giữa, dữ liệu có rollback, còn hợp lệ hay cần trạng thái chờ và phục hồi?

**Bước 8 — Đưa ràng buộc xuống tầng thích hợp.** Constructor cho đối tượng; API cho dữ liệu không tin cậy; CSDL cho ràng buộc lưu trữ; máy trạng thái cho vòng đời.

**Bước 9 — Kiểm thử.** Ca rỗng, biên, sai kiểu, số âm, bản ghi trùng, đồng thời, thử lại và migration.

**Bước 10 — Giám sát và cải tiến.** Có cảnh báo khi vi phạm, cơ chế đối soát và đường khôi phục phù hợp; cập nhật hợp đồng khi nghiệp vụ đổi.

## 22. Bài tập vận dụng

**Bài 1 — Đúng kiểu nhưng sai miền.** Một trường `quantity` có kiểu int và nhận giá trị −2. Nó có thỏa bất biến `quantity>=0` không? Kiểu int đã đủ chưa?

**Bài 2 — Viết bất biến.** Một cuộc đặt phòng có `start_date`, `end_date`, `guest_count`. Hãy nêu hai điều kiện bất biến và một điều kiện có thể cần kiểm tra theo trạng thái phòng hiện tại.

**Bài 3 — Tổng đơn hàng.** Với hai dòng `(quantity=2, price=12500)` và `(quantity=3, price=1500)`, tính tổng. Nếu sửa số lượng dòng đầu thành 3 nhưng không cập nhật trường tổng lưu sẵn, điều gì bị phá?

**Bài 4 — Hợp lệ khi tạo nhưng bị phá sau.** Vì sao đối tượng được constructor kiểm tra vẫn có thể trở nên không hợp lệ nếu một danh sách lồng được chia sẻ ra ngoài?

**Bài 5 — Cập nhật trạng thái hợp lệ.** Nêu tiền điều kiện và hậu điều kiện của thao tác `transfer_stock({"A":5,"B":7},"A","B",3)`. Tổng tồn kho thay đổi không?

**Bài 6 — Race condition.** Hai yêu cầu cùng đọc tồn 5, mỗi yêu cầu muốn đặt 4. Vì sao `if stock >= 4` trước `UPDATE` chưa đủ? Nêu một cách cập nhật an toàn hơn.

**Bài 7 — SQL `NULL`.** Vì sao `CHECK (quantity >= 0)` có thể không cấm một giá trị `NULL`? Thêm ràng buộc nào?

**Bài 8 — Khóa ngoại.** Một `order.customer_id` tham chiếu khách hàng tồn tại. Điều đó có chứng minh khách hàng được phép mua một sản phẩm bị hạn chế không? Vì sao?

**Bài 9 — Dữ liệu lịch sử.** Tại sao hóa đơn đã chốt nên lưu đơn giá tại thời điểm mua thay vì chỉ tham chiếu giá bán hiện tại?

**Bài 10 — Write skew.** Hai bác sĩ đều đang trực và quy tắc là phải còn ít nhất một người trực. Hai giao dịch đồng thời mỗi giao dịch cho một người nghỉ. Bất biến nào có thể bị phá?

**Bài 11 — Trạng thái đơn hàng.** Hãy phân biệt hai yêu cầu: “đơn `PAID` có mã thanh toán” và “đơn `FULFILLED` không được chuyển về `DRAFT`”.

**Bài 12 — Hệ phân tán.** Đơn hàng được ghi thành công nhưng dịch vụ kho chưa nhận sự kiện giữ hàng. Nên biểu diễn trạng thái đơn là gì nếu hợp đồng yêu cầu chỉ xác nhận khi giữ hàng đã thành công?

**Bài 13 — Kiểm thử theo tính chất.** Với thao tác chuyển tồn kho trong bộ nhớ, hãy nêu ít nhất ba tính chất có thể kiểm tra tự động trên nhiều đầu vào hợp lệ.

**Bài 14 — Thay đổi lược đồ.** CSDL trước đây cho phép `phone=NULL`, phiên bản mới buộc `phone NOT NULL`. Cần xem xét những điều gì trước khi triển khai ràng buộc mới?

**Bài 15 — Tin dữ liệu từ client.** API nhận `stock_verified=true` từ điện thoại. Có nên coi đó là đủ bằng chứng còn hàng không? Ai có trách nhiệm kiểm tra?

**Bài 16 — Chọn nguồn sự thật.** Vì sao tính `total` từ các dòng đơn hàng mỗi lần đọc có thể an toàn hơn lưu hai giá trị có thể được cập nhật riêng? Đổi lại phải trả chi phí gì?

### Gợi ý đáp án

1. **Không**: −2 vi phạm `quantity>=0` dù đúng kiểu int. Kiểu dữ liệu và bất biến miền là hai điều kiện khác nhau.
2. Ví dụ `start_date < end_date` và `guest_count > 0` nếu hợp đồng dùng khoảng thời gian không rỗng. Điều kiện phụ thuộc trạng thái: phòng còn trống trong khoảng đặt và khách được phép đặt, phải kiểm tra/cập nhật phù hợp với yêu cầu đồng thời.
3. Tổng là \(2\times12500+3\times1500=\mathbf{29500}\). Nếu lượng dòng đầu tăng thành 3, tổng đúng phải là \(3\times12500+3\times1500=\mathbf{42000}\); trường tổng cũ 29500 không còn bằng tổng chi tiết.
4. Nếu phần tử bên trong có thể sửa và bên ngoài giữ tham chiếu đến nó, dữ liệu có thể thay đổi mà không đi qua bộ kiểm tra của constructor; tính bất biến của **lớp ngoài** không tự khóa các đối tượng lồng.
5. Tiền điều kiện: hai kho tồn tại, khác nhau, số lượng chuyển là số nguyên dương và A có ít nhất 3. Hậu điều kiện: A còn **2**, B thành **10**, các kho khác không đổi. Tổng vẫn **12**.
6. Hai yêu cầu có thể cùng thấy dữ liệu cũ và cùng được cho phép, tạo lost update hoặc cấp quá tồn. Có thể dùng **UPDATE có điều kiện và kiểm tra số hàng ảnh hưởng** trong giao dịch thích hợp, cùng cơ chế bảo vệ các bản ghi đơn hàng liên quan.
7. Trong SQL, `NULL >= 0` có thể cho **UNKNOWN**, mà `CHECK` không nhất thiết bác bỏ UNKNOWN. Thêm **`NOT NULL`**.
8. **Không.** Khóa ngoại chủ yếu bảo đảm tham chiếu tồn tại, không kiểm tra quyền mua theo vai trò, tuổi, khu vực hay điều kiện nghiệp vụ.
9. Giá sản phẩm hiện tại có thể thay đổi; hóa đơn cần ghi lại **sự thật tại thời điểm giao dịch**. Lưu snapshot đơn giá, loại tiền và quy tắc tính giúp kết quả lịch sử không tự thay đổi.
10. Bất biến **ít nhất một bác sĩ đang trực** có thể bị phá nếu cả hai giao dịch cùng commit dựa trên snapshot cũ.
11. Yêu cầu đầu là **bất biến trạng thái**: kiểm tra dữ liệu của một trạng thái. Yêu cầu sau là **luật chuyển trạng thái**: liên hệ trạng thái trước–sau.
12. Dùng trạng thái chờ như **`PENDING_RESERVATION`**; chỉ chuyển sang `CONFIRMED` sau khi có xác nhận giữ hàng theo hợp đồng.
13. Ví dụ: mọi số lượng **không âm**, **tổng tồn kho không đổi**, **từ điển đầu vào không bị sửa**, các kho khác nguồn/đích giữ nguyên, nguồn giảm đúng q và đích tăng đúng q.
14. Phải tìm/xử lý các bản ghi đang NULL, quyết định quy tắc bổ sung số, kiểm tra API/client cũ có gửi dữ liệu thiếu không, thiết kế migration và thứ tự triển khai tương thích.
15. **Không.** Client không phải chủ sở hữu trạng thái kho và thông tin có thể bị giả hoặc lỗi thời. **Dịch vụ sở hữu kho/CSDL** phải kiểm tra và cập nhật trên trạng thái được bảo vệ.
16. Tính từ các dòng tạo ra **một nguồn sự thật**, tránh `total` lưu riêng bị lệch. Đổi lại, mỗi lần truy vấn tổng có thể phải duyệt các dòng hoặc thực hiện phép tổng hợp tốn chi phí.

## 23. Checklist tự đánh giá

- [ ] Tôi định nghĩa được tập trạng thái hợp lệ bằng điều kiện \(I(s)\).
- [ ] Tôi phân biệt **kiểu**, **validation**, **tiền điều kiện**, **bất biến** và **hậu điều kiện**.
- [ ] Tôi tìm được bất biến một trường, liên trường, liên bản ghi và theo vòng đời.
- [ ] Tôi ghi rõ **ranh giới nào bất biến phải đúng**: sau constructor, sau thao tác hay sau commit.
- [ ] Tôi biết những **đường ghi** nào có thể thay đổi dữ liệu và ai sở hữu các đường đó.
- [ ] Tôi thiết kế thao tác giữ trạng thái hợp lệ, thay vì để mọi nơi sửa các trường tùy ý.
- [ ] Tôi hiểu tính bất biến của đối tượng và sao chép nông không loại bỏ mọi nguy cơ aliasing.
- [ ] Tôi nhận diện được dữ liệu suy ra có thể lệch khỏi nguồn sự thật.
- [ ] Tôi biết dùng `NOT NULL`, `CHECK`, khóa duy nhất và khóa ngoại cho đúng phạm vi.
- [ ] Tôi hiểu vì sao kiểm tra rồi cập nhật rời nhau dễ tạo race condition.
- [ ] Tôi xem xét tính nguyên tử, cách ly và ranh giới quan sát khi thao tác nhiều bước.
- [ ] Tôi phân biệt bất biến cục bộ với ràng buộc toàn cục trong hệ phân tán.
- [ ] Tôi nêu rõ hành vi thử lại, idempotency, trạng thái chờ và bù trừ khi cần.
- [ ] Tôi có thể viết kiểm thử theo tính chất bảo toàn bất biến sau các thao tác.
- [ ] Tôi nghĩ đến dữ liệu cũ, migration, quyền truy cập và khả năng phục hồi khi bất biến thay đổi.

**Điểm cốt lõi:** bất biến dữ liệu xác định **những trạng thái nào hệ thống được phép coi là hợp lệ**. Việc kiểm tra đầu vào chỉ là bước đầu; trách nhiệm quan trọng hơn là thiết kế **mọi đường cập nhật** để các trạng thái được công bố hoặc commit vẫn thỏa bất biến, kể cả khi có lỗi, tham chiếu dùng chung hoặc thao tác đồng thời. Đó là cầu nối giữa mô hình dữ liệu và tính đúng đắn của thuật toán, chương trình, cơ sở dữ liệu và hệ thống phân tán.
