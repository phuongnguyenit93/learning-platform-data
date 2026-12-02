# Điều kiện nhất quán giữa phép so sánh bằng nhau và hàm băm

## 1. Vì sao bảng băm cần hai quy tắc đồng ý với nhau?

Một hệ thống bán hàng nhận hai mã sản phẩm **SP-001** và **sp-001**. Theo quy tắc nghiệp vụ, mã không phân biệt chữ hoa/chữ thường, nên hai chuỗi đại diện cho **cùng một sản phẩm**. Nếu ứng dụng thêm tồn kho bằng khóa **SP-001** rồi tra cứu bằng **sp-001**, kết quả phải tìm được bản ghi đã lưu.

Điều gì xảy ra nếu phép so sánh bằng nhau coi hai mã là một, nhưng hàm băm lại tính giá trị khác nhau? Bảng băm có thể tìm kiếm tại một vùng khác vùng đã lưu bản ghi. Dữ liệu vẫn tồn tại nhưng **không được tra cứu đúng**; ứng dụng có thể tạo khóa trùng hoặc không xóa được khóa cũ.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**; quan tâm đến **bất biến, thao tác, độ phức tạp thời gian và bộ nhớ** để chọn cấu trúc phù hợp. Bài thuộc chương **Bảng băm** này tập trung vào bất biến quan trọng nhất giữa hai thao tác: **so sánh bằng nhau** và **tính hàm băm**.

Sau bài học, bạn có thể:

1. Phân biệt identity, equality theo giá trị và equality của khóa nghiệp vụ.
2. Phát biểu điều kiện **hai khóa bằng nhau phải có hash bằng nhau** và chứng minh chiều ngược lại không đúng.
3. Mô phỏng cách hash table dùng hash để xác định vị trí ứng viên và dùng equality để xác nhận khóa.
4. Thiết kế khóa bất biến, khóa nhiều trường và khóa cần chuẩn hóa ký tự.
5. Phát hiện lỗi cài đặt equality/hash trong Python, Java và các cấu trúc tương đương.
6. Kiểm tra hợp đồng bằng phép thử thuộc tính; phân tích tính đúng đắn, va chạm và chi phí.

## 2. Bảng băm dùng hash và equality như thế nào?

Một **hash map/dictionary** ánh xạ khóa tới giá trị; một **hash set** lưu tập các khóa duy nhất. Mô hình tra cứu đơn giản gồm:

1. Tính giá trị băm **h(k)** của khóa k.
2. Quy đổi hash thành **vùng lưu trữ ứng viên**; ví dụ trong mô hình đồ chơi có m bucket, chỉ số là \(h(k)\bmod m\).
3. So sánh các khóa ứng viên trong vùng ấy với k bằng **equality**.
4. Nếu có khóa bằng nhau thì trả giá trị; nếu không thì báo không tìm thấy.

~~~text
Khóa truy vấn k
      |
      v
  tính hash(k)
      |
      v
  bucketIndex
      |
      v
  bucket chứa các ứng viên
      |
      +--- key A -- equality(k, A) ? --> không
      |
      +--- key B -- equality(k, B) ? --> có --> trả value B
      |
      +--- ...
~~~

Sơ đồ minh họa **separate chaining**; nhiều thư viện dùng **open addressing**, probing hoặc các kỹ thuật khác. Tuy cách lưu khác nhau, ý tưởng vẫn là: **hash thu hẹp nơi phải xét, equality quyết định khóa có thực sự là một hay không**.

| Khái niệm | Câu hỏi trả lời | Vai trò |
| --- | --- | --- |
| **Equality** | Hai khóa có cùng ý nghĩa định danh? | Quyết định trùng khóa và kết quả tra cứu |
| **Hash** | Từ khóa, tạo giá trị dẫn tới vùng ứng viên nào? | Định hướng và giảm số ứng viên cần so |
| **Bucket/slot** | Ứng viên được lưu ở đâu? | Tổ chức vật lý hoặc logic của bảng |
| **Collision** | Các khóa khác nhau cùng hash hoặc cùng bucket? | Trường hợp phải xử lý mà không làm mất khóa |

**Hash không phải bằng chứng bằng nhau.** Nhiều khóa khác nhau có thể cho cùng hash; bảng băm vẫn phải so đúng equality khi xác nhận khóa.

## 3. Định nghĩa equality: đồng nhất hay cùng khóa?

### 3.1. Identity và value equality

**Identity** là hai tham chiếu cùng chỉ tới một đối tượng; **value equality** là hai đối tượng có nội dung bằng nhau theo quy tắc của kiểu.

~~~python
a = ["A", "B"]
b = ["A", "B"]
c = a

assert a == b       # Nội dung danh sách bằng nhau.
assert a is not b   # Hai đối tượng riêng.
assert a is c       # Hai tham chiếu cùng đối tượng.
~~~

Trong Python, **is** kiểm tra identity, còn **==** sử dụng phép equality của kiểu dữ liệu. Một lớp tùy biến có thể cho hai đối tượng khác identity bằng nhau dựa trên một phần các trường.

### 3.2. Equality theo khóa nghiệp vụ

Hai bản ghi có cùng **product_id** có thể có số lượng tồn kho khác nhau ở hai thời điểm. Nếu product_id là định danh, chúng vẫn là **một sản phẩm**. Ngược lại, hai sản phẩm trùng tên hiển thị không nhất thiết có cùng khóa.

Giả sử quy tắc định danh được biểu diễn bằng hàm khóa chuẩn:

\[
K(x)=(tenant\_id,\ normalized\_sku).
\]

Hai bản ghi a và b được xem là cùng khóa khi:

\[
a\sim b\iff K(a)=K(b).
\]

Việc chuẩn hóa SKU là một quyết định nghiệp vụ: có loại khoảng trắng biên không, có phân biệt hoa/thường không, dùng dạng chuẩn Unicode nào? Phải xác định **trước khi cài đặt hash**.

### 3.3. Equality cần có tính chất của quan hệ tương đương

| Tính chất | Phát biểu | Ý nghĩa |
| --- | --- | --- |
| **Phản xạ** | \(a\sim a\) | Khóa bằng chính nó |
| **Đối xứng** | \(a\sim b\Rightarrow b\sim a\) | Đổi vị trí toán hạng không đổi kết quả |
| **Bắc cầu** | \(a\sim b\) và \(b\sim c\Rightarrow a\sim c\) | Phân chia khóa thành những nhóm nhất quán |

**Phản ví dụ:** xem hai số bằng nhau nếu chênh lệch dưới 0,1. Khi đó 0,00 gần 0,09; 0,09 gần 0,18; nhưng 0,00 không gần 0,18. Quan hệ “gần bằng” theo epsilon **không bắc cầu**, không nên dùng trực tiếp làm equality của hash key.

## 4. Hợp đồng bắt buộc: bằng nhau thì hash bằng nhau

Với tập khóa hợp lệ D, quy tắc đúng là:

\[
\boxed{\forall a,b\in D:\quad a=b\ \Longrightarrow\ h(a)=h(b).}
\]

Đọc bằng lời: **Nếu hai khóa được coi là bằng nhau, hàm băm phải trả cùng giá trị cho chúng.**

Đây là quy tắc **một chiều**:

\[
a=b \Rightarrow h(a)=h(b)
\quad\text{nhưng}\quad
h(a)=h(b)\ \not\Rightarrow\ a=b.
\]

### 4.1. Ví dụ chiều bắt buộc

Hai khóa **Key(7, " SP-001 ")** và **Key(7, "sp-001")** được chuẩn hóa thành cùng bộ **(7, "sp-001")** theo chính sách giả định không phân biệt chữ hoa và bỏ khoảng trắng biên. Nếu equality coi chúng bằng nhau, hash của chúng bắt buộc bằng nhau.

~~~text
a = Key(7, " SP-001 ")
b = Key(7, "sp-001")

K(a) == K(b) là True.
a == b là True.
hash(a) == hash(b) bắt buộc là True.
~~~

### 4.2. Ví dụ chiều ngược sai: va chạm

Giả sử hàm băm đồ chơi:

\[
h(k)=k\bmod 4.
\]

Ta có h(5) = 1 và h(9) = 1, nhưng **5 khác 9**. Hai số có hash bằng nhau vẫn là hai khóa riêng.

~~~text
bucket 1:
    [5  -> "A"]
    [9  -> "B"]
    [13 -> "C"]

Tìm khóa 9:
    Chọn bucket 1.
    So 9 == 5 ? không.
    So 9 == 9 ? có -> trả "B".
~~~

Hàm mod 4 chỉ để minh họa, không phải đề xuất sản xuất. Điều quan trọng là collision không được làm các khóa khác nhau bị gộp.

### 4.3. Vì sao đây là điều kiện cần để tra cứu?

Trong mô hình \(index(k)=h(k)\bmod m\), nếu a bằng b nhưng h(a) khác h(b), chúng **có thể** đi tới hai vùng lưu trữ khác nhau. Tìm bằng b sẽ không kiểm tra vùng chứa a. Dù tình cờ hai hash rơi vào cùng một bucket với cấu hình hiện tại, lần **rehash/resize** hoặc đổi thuật toán phân vùng có thể làm lỗi xuất hiện.

### 4.4. Điều kiện bổ sung: ổn định khi đang lưu

Trong thời gian khóa nằm trong hash table, **giá trị và quy tắc dùng để tính equality/hash phải ổn định**. Nếu trường tham gia khóa thay đổi, nơi đã lưu mục và nơi tính lại khi tra cứu có thể không còn nhất quán.

> Khóa bằng nhau → cùng hash; khóa đã chèn → giữ nguyên ý nghĩa equality/hash trong suốt thời gian sử dụng trong bảng.

## 5. Phản ví dụ: equality không phân biệt hoa, hash lại phân biệt

Lớp Python dưới đây là một **cài đặt sai**, chỉ để quan sát lỗi hợp đồng:

~~~python
class BadSku:
    def __init__(self, raw):
        self.raw = raw

    def __eq__(self, other):
        return (
            isinstance(other, BadSku)
            and self.raw.casefold() == other.raw.casefold()
        )

    def __hash__(self):
        # SAI: dựa trên ký tự gốc, chưa chuẩn hóa.
        return ord(self.raw[0])


a = BadSku("ABC")
b = BadSku("abc")

assert a == b
assert hash(a) == ord("A")
assert hash(b) == ord("a")
assert hash(a) != hash(b)  # Vi phạm hợp đồng.
~~~

Hai khóa bằng nhau nhưng có hash là 65 và 97. Dùng lớp này trong dictionary/set có thể làm tra cứu hoặc phát hiện trùng khóa sai. **Không sử dụng mẫu cài đặt này cho sản phẩm.**

### 5.1. Sửa bằng một hàm khóa chuẩn

~~~text
Equality(a, b):
    return K(a) == K(b)

Hash(a):
    return hash(K(a))
~~~

Khi K(a) bằng K(b), hai hàm băm nhận cùng dạng chuẩn nên tự nhiên thỏa hợp đồng. Tuy nhiên K không được thay đổi tùy **locale**, cấu hình hay trạng thái của đối tượng trong lúc khóa đang lưu. Giải pháp mạnh hơn là **lưu khóa chuẩn dưới dạng bất biến**.

## 6. Va chạm bình thường khác lỗi hợp đồng

Một hash có đầu ra độ rộng hữu hạn, trong khi miền khóa có thể lớn hơn nhiều. Theo nguyên lý chuồng bồ câu, **phải tồn tại va chạm** nếu số khóa phân biệt lớn hơn số hash có thể trả.

Những mệnh đề đúng:

- Hai khóa bằng nhau **bắt buộc** có cùng hash.
- Hai khóa khác nhau **được phép** có cùng hash.
- Hai khóa có hash bằng nhau **chưa đủ** để xem là một khóa.
- Hash phân phối tốt giúp hiệu năng; equality đúng giúp tính đúng đắn.

### 6.1. Chaining và open addressing

Với **chaining**, các khóa khác nhau có thể chung bucket và được lưu thành nhiều phần tử. Khi tìm, bảng so equality trên từng ứng viên.

Với **open addressing**, các khóa có cùng vị trí đầu sẽ được tìm vị trí khác qua **chuỗi probing**. Tra cứu lại phải dùng quy tắc probing tương thích và equality để xác nhận khóa.

### 6.2. Hash luôn bằng 0: đúng nhưng rất chậm

Một hàm hash luôn trả 0 thỏa điều kiện **khóa bằng nhau → hash bằng nhau**, nhưng tất cả khóa tranh cùng vùng ứng viên, làm chi phí có thể tăng đáng kể.

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class CollisionKey:
    identifier: int

    def __hash__(self):
        return 0   # Hợp đồng đúng, phân phối rất kém.


cache = {
    CollisionKey(5): "five",
    CollisionKey(9): "nine",
}

assert CollisionKey(5) != CollisionKey(9)
assert hash(CollisionKey(5)) == hash(CollisionKey(9))
assert cache[CollisionKey(5)] == "five"
assert cache[CollisionKey(9)] == "nine"
~~~

**Kết luận:** Tính **đúng đắn** của cặp equality/hash và **chất lượng phân phối** của hàm băm là hai yêu cầu khác nhau. Một hàm băm có thể không vi phạm hợp đồng nhưng làm mất lợi thế hiệu năng kỳ vọng.

## 7. Khóa có thể sửa là một nguồn lỗi khác

Giả sử hàm hash dựa trên trường **product_id** có thể thay đổi. Ta chèn đối tượng khi ID = 10 rồi sửa thành 20. Lần tìm tiếp theo tính hash từ **20**, trong khi bảng đã tổ chức mục theo **10**.

~~~text
Thời điểm t0:
    key.id = 10
    hash(key) = hash(10)
    chèn key vào vùng ứng viên tương ứng

Thời điểm t1:
    key.id = 20
    hash(key) = hash(20)
    tra cứu có thể tìm vùng ứng viên khác

Hậu quả:
    không tìm thấy mục đã lưu;
    không xóa được khóa cũ;
    chèn thêm bản ghi trùng về mặt logic.
~~~

Đây là lỗi **thay đổi khóa sau khi chèn**, khác với collision hợp lệ. Không nên mong bảng băm tự biết mọi trường của đối tượng đã bị sửa để tái tổ chức các bucket.

### 7.1. Ví dụ khóa mutable không an toàn

~~~python
class MutableKey:
    def __init__(self, identifier):
        self.identifier = identifier

    def __eq__(self, other):
        return (
            isinstance(other, MutableKey)
            and self.identifier == other.identifier
        )

    def __hash__(self):
        return hash(self.identifier)


key = MutableKey(10)
table = {key: "stored"}
key.identifier = 20  # KHÔNG AN TOÀN khi key vẫn nằm trong table.

# Không dựa vào kết quả table.get(key) sau khi sửa.
# Hợp đồng ổn định của key đã bị phá vỡ.
~~~

Không cần khẳng định một phép tra cứu trong một runtime cụ thể **luôn** thất bại; một va chạm tình cờ có thể che lỗi. Điều chắc chắn là cấu trúc không còn có được sự bảo đảm về khóa mà nó dựa vào.

### 7.2. Phân tách key và value

Một thiết kế an toàn:

~~~text
Key bất biến:
    (tenant_id, normalized_sku)

Value có thể sửa:
    display_name
    price
    stock
    last_updated
~~~

Khi cập nhật **stock**, không thay key. Khi cần đổi chính **sku** hoặc **tenant_id**, thao tác phải:

1. Lấy bản ghi theo key cũ.
2. Xóa key cũ khỏi map bằng quy trình hợp lệ.
3. Tạo key mới theo chính sách chuẩn hóa.
4. Chèn lại; quyết định rõ cách xử lý nếu key mới đã tồn tại.
5. Cập nhật các chỉ mục phụ và tham chiếu khác nếu cần.

Quy tắc tương tự áp dụng với cây tìm kiếm: sửa trực tiếp trường quyết định thứ tự có thể phá bất biến BST, dù không dùng hàm băm.

## 8. Python: thiết kế khóa bất biến từ một dạng chuẩn

Giả sử nghiệp vụ quy định một SKU được nhận dạng bởi **(tenant_id, sku)**; SKU không phân biệt hoa/thường, bỏ khoảng trắng biên và sử dụng chuẩn Unicode NFC. Đây là **lựa chọn cho ví dụ**, không phải chính sách mặc định cho mọi hệ thống mã.

~~~python
from dataclasses import dataclass
import unicodedata


def canonical_sku(raw: str) -> str:
    if type(raw) is not str:
        raise TypeError("SKU phải là chuỗi")
    normalized = unicodedata.normalize("NFC", raw.strip())
    return unicodedata.normalize("NFC", normalized.casefold())


@dataclass(frozen=True)
class ProductKey:
    tenant_id: int
    sku: str

    def __post_init__(self):
        if type(self.tenant_id) is not int:
            raise TypeError("tenant_id phải là số nguyên")
        object.__setattr__(self, "sku", canonical_sku(self.sku))


a = ProductKey(7, "  ÁO-01 ")
b = ProductKey(7, "áo-01")
c = ProductKey(8, "Áo-01")
d = ProductKey(7, "Áo-02")

assert a == b
assert hash(a) == hash(b)
assert a != c and a != d

stock = {a: 15}
assert stock[b] == 15
stock[b] = 20
assert len(stock) == 1
assert stock[a] == 20

stock[c] = 8
assert len(stock) == 2
~~~

### 8.1. Vì sao lớp trên nhất quán?

- **canonical_sku** tạo một dạng đại diện thống nhất cho những chuỗi được coi là cùng mã.
- **frozen=True** ngăn gán lại các trường của ProductKey bằng thao tác thông thường.
- **dataclass** với equality mặc định dùng các trường đã khai báo để so sánh; trong trường hợp frozen và các trường hashable, Python có thể sinh hàm hash nhất quán từ cùng các trường.
- Thành phần khóa gồm **int** và **str** bất biến nên không có một danh sách hoặc đối tượng mutable ẩn đang tham gia hash.
- **type(tenant_id) is int** loại trừ boolean. Trong Python, **True == 1** và **hash(True) == hash(1)**; nếu nghiệp vụ không muốn ID True trở thành ID 1 thì cần kiểm tra kiểu đầu vào.

**Đừng suy rằng frozen bảo vệ được mọi trường lồng bên trong.** Nếu một đối tượng có trường chứa dữ liệu mutable được dùng bởi custom equality/hash, đóng băng khả năng gán lại thuộc tính ngoài không tự làm nội dung bên trong bất biến.

### 8.2. Dạng chuẩn phải có quyết định nghiệp vụ

Một vài phép chuẩn hóa có thể vô tình gộp khóa:

- Bỏ khoảng trắng biên: hai mã có khoảng trắng đầu/cuối trở thành một.
- Casefold: một số chuỗi Unicode khác nhau ở dạng gốc có thể cùng dạng sau casefold.
- NFC: các biểu diễn Unicode tương đương được chuyển về dạng chung.
- NFKC: có thể gộp thêm các ký tự tương thích, thay đổi phân biệt nghiệp vụ.

Nếu mã kỹ thuật **phân biệt hoa/thường**, không được tự ý casefold. Nếu giá trị gốc cần hiển thị, lưu **display_sku** riêng và lưu **canonical_sku** để định danh; đừng hy sinh thông tin hiển thị chỉ vì nhu cầu hash.

## 9. Python: quan hệ giữa __eq__ và __hash__

Trong Python, các phương thức đặc biệt **__eq__** và **__hash__** biểu diễn hai phía của hợp đồng khóa.

### 9.1. Định nghĩa equality nhưng không định nghĩa hash

~~~python
class Ticket:
    def __init__(self, ticket_id):
        self.ticket_id = ticket_id

    def __eq__(self, other):
        return (
            isinstance(other, Ticket)
            and self.ticket_id == other.ticket_id
        )


x = Ticket(12)
y = Ticket(12)
assert x == y

try:
    hash(x)
except TypeError:
    print("Ticket không hashable")
~~~

Với một lớp Python tự định nghĩa **__eq__** nhưng không định nghĩa **__hash__**, Python thường đặt **__hash__ = None**, khiến đối tượng không thể dùng trực tiếp làm khóa dict/set. Điều này giúp tránh vô tình sử dụng **hash dựa trên identity** trong khi equality lại dựa trên giá trị.

**Không nên sửa bằng cách gán hàm hash của lớp gốc theo identity** nếu equality không dùng identity; khi ấy hai đối tượng cùng ticket_id có thể bằng nhau nhưng hash khác nhau.

### 9.2. Cài đặt equality và hash thủ công trên cùng khóa

~~~python
class StableTicketKey:
    __slots__ = ("_tenant_id", "_ticket_id")

    def __init__(self, tenant_id, ticket_id):
        if type(tenant_id) is not int or type(ticket_id) is not int:
            raise TypeError("ID phải là số nguyên")
        self._tenant_id = tenant_id
        self._ticket_id = ticket_id

    def _key(self):
        return (self._tenant_id, self._ticket_id)

    def __eq__(self, other):
        if type(other) is not StableTicketKey:
            return NotImplemented
        return self._key() == other._key()

    def __hash__(self):
        return hash(self._key())


p = StableTicketKey(3, 99)
q = StableTicketKey(3, 99)
r = StableTicketKey(4, 99)

assert p == q
assert hash(p) == hash(q)
assert p != r
assert {p: "ok"}[q] == "ok"
~~~

Đoạn mã biểu diễn đúng **hai phương thức dùng cùng tuple khóa**, nhưng chỉ dùng quy ước tên thuộc tính bắt đầu bằng dấu gạch dưới; nó **chưa chặn việc gán lại hai thuộc tính**. Vì vậy chưa phải một ví dụ bất biến hoàn chỉnh như ProductKey ở mục 8. Trong ứng dụng thật, ưu tiên kiểu dữ liệu bất biến được hỗ trợ rõ ràng hoặc thêm kiểm soát vòng đời đủ mạnh.

### 9.3. Những điều cần nhớ với dict và set

- Một phần tử **hashable** có thể dùng làm khóa nếu tuân hợp đồng.
- **list** và **dict** thông thường là mutable và unhashable; không dùng trực tiếp làm key.
- **tuple** chỉ hashable khi các thành phần tham gia cũng hashable.
- Một **tuple chứa list** vẫn không trở thành khóa hợp lệ chỉ vì lớp ngoài là tuple.
- Mọi khóa so bằng nhau phải có hash bằng nhau; không có yêu cầu mọi khóa khác nhau phải cho hash khác nhau.

## 10. Ca biên: số thực, kiểu dữ liệu và Unicode

### 10.1. NaN không có equality số học thông thường

NaN (Not a Number) trong số thực IEEE 754 không bằng chính nó theo toán tử số học thông thường:

~~~python
import math

x = float("nan")
assert x != x
assert not (x < 10.0)
assert math.isnan(x)
~~~

NaN không đáp ứng tính **phản xạ** của equality số học. Không nên dùng số thực tùy ý chứa NaN làm khóa nghiệp vụ nếu không có chính sách rõ ràng. Một số runtime/container có xử lý đặc biệt theo **identity** hoặc định nghĩa equality riêng cho NaN; không suy rằng mọi ngôn ngữ giống nhau.

Các lựa chọn an toàn: từ chối NaN khi tạo key, hoặc tạo **kiểu khóa chuẩn hóa** tự định nghĩa lớp NaN và dùng cùng quy tắc trong equality/hash. Phải kiểm tra cả việc serialize và đọc lại.

### 10.2. +0.0, -0.0 và sai số

Trong phép so sánh số học thông thường, **+0.0 == -0.0** dù biểu diễn bit khác nhau. Một hàm hash khóa số học phải cho **hash bằng nhau** nếu equality coi hai số đó bằng nhau. Hàm hash tự viết bằng byte thô có thể gây lỗi nếu không xử lý số 0 có dấu.

Đừng lấy điều kiện **abs(a-b) < epsilon** làm equality của hash key: phép gần bằng có thể không bắc cầu. Nếu cần nhóm giá trị đo theo độ chính xác cố định, hãy **lượng tử hóa xác định** rồi dùng giá trị lượng tử hóa làm khóa, kèm quy tắc làm tròn/điểm biên.

### 10.3. Các kiểu khác nhau nhưng bằng nhau

Trong Python:

~~~python
assert True == 1
assert hash(True) == hash(1)

mapping = {True: "yes"}
assert mapping[1] == "yes"
~~~

Đây là hành vi hợp đồng của các giá trị số tương thích, không phải bug của dict. Nếu nghiệp vụ định danh cần phân biệt **kiểu ID**, hãy từ chối kiểu sai hoặc đưa thông tin loại ID vào **khóa chuẩn**.

### 10.4. Unicode và chuỗi hiển thị giống nhau

~~~python
import unicodedata

composed = "\u00e9"       # é dựng sẵn
decomposed = "e\u0301"    # e + dấu kết hợp

assert composed != decomposed
assert (
    unicodedata.normalize("NFC", composed)
    == unicodedata.normalize("NFC", decomposed)
)
~~~

Hai chuỗi có thể hiển thị giống nhau nhưng không bằng nhau ở cấp dãy code point. Nếu dùng Unicode chuẩn hóa cho equality, phải **dùng chính dạng chuẩn đó để băm**. Không viết một hàm chuẩn hóa cho lookup và một hàm khác cho hash nếu không chứng minh được hai hàm luôn nhất quán.

## 11. Khóa hợp thành và biểu diễn dữ liệu

Một product_id có thể chỉ duy nhất **trong phạm vi tenant**. Nếu bỏ tenant khỏi hash nhưng vẫn dùng trong equality, hợp đồng **không sai** (vì hash trùng được phép), nhưng phân phối kém và có thể gây quá nhiều collision. Nếu bỏ tenant khỏi equality, mới là lỗi **trùng định danh**.

### 11.1. Dùng cùng tuple khóa để giảm sai sót

~~~python
def business_key(tenant_id, sku):
    return (tenant_id, canonical_sku(sku))

first = business_key(7, " SP-01 ")
second = business_key(7, "sp-01")
third = business_key(8, "sp-01")

assert first == second
assert hash(first) == hash(second)
assert first != third
~~~

Tuple giúp làm rõ thứ tự và ranh giới trường. Trái lại, tự ghép chuỗi không có ranh giới có thể gây collision ở **mức định danh**, nghiêm trọng hơn collision hash:

~~~text
("ab", "c")  -> "abc"
("a", "bc")  -> "abc"
~~~

Hai cặp trường khác nhau đã biến thành cùng một chuỗi **trước khi tính hash**, nên không có cách nào để hàm hash phân biệt nữa. Hãy dùng cấu trúc dữ liệu có trường riêng hoặc serialization có quy tắc độ dài/escaping rõ ràng.

### 11.2. Hash không phải mã định danh bền vững

Hàm hash mặc định của một runtime có thể thay đổi theo **seed, tiến trình hoặc phiên bản**. Chẳng hạn, hash của chuỗi trong Python có cơ chế ngẫu nhiên hóa để tăng khả năng chống những tình huống va chạm có chủ đích. Vì vậy:

- Dùng **khóa chuẩn** hoặc ID nghiệp vụ để lưu lâu dài.
- Dùng hash của container để tra cứu trong bộ nhớ theo hợp đồng của runtime.
- Nếu cần phân vùng ổn định giữa máy chủ, đặc tả **encoding, thuật toán hash và phiên bản**; đừng dùng bừa hash của đối tượng trong một tiến trình.

Hash cho bảng băm cũng **không tự là cơ chế mật mã hay xác thực**. Chống giả mạo, xác nhận tính toàn vẹn và lưu mật khẩu cần thiết kế bảo mật riêng.

## 12. Java: hợp đồng equals và hashCode

Trong Java, **HashMap** và **HashSet** sử dụng các khái niệm tương ứng qua phương thức **equals** và **hashCode** của đối tượng khóa. Hợp đồng quan trọng:

- Nếu **a.equals(b)** trả true thì **a.hashCode()** và **b.hashCode()** phải bằng nhau.
- Nếu hai hashCode bằng nhau, hai đối tượng **không bắt buộc** equals.
- Trong lúc đối tượng đang dùng làm khóa, không được thay đổi những thuộc tính tham gia equals/hashCode.

### 12.1. Dùng Java record cho khóa bất biến

Với Java hiện đại hỗ trợ **record** (Java 16 trở lên), có thể lưu hai trường định danh và dựa vào phương thức equals/hashCode được sinh từ cùng tập trường. Ví dụ này dùng chính sách **trim + NFC + lowercase với Locale.ROOT**; đó là chính sách cụ thể của Java, **không hoàn toàn tương đương Unicode casefold** của Python ở mục 8:

~~~java
import java.text.Normalizer;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

record ProductKey(int tenantId, String sku) {
    ProductKey {
        Objects.requireNonNull(sku, "sku");
        String normalized = Normalizer.normalize(
            sku.strip(), Normalizer.Form.NFC
        );
        sku = Normalizer.normalize(
            normalized.toLowerCase(Locale.ROOT),
            Normalizer.Form.NFC
        );
    }
}

public class Main {
    public static void main(String[] args) {
        ProductKey a = new ProductKey(7, " SP-001 ");
        ProductKey b = new ProductKey(7, "sp-001");
        ProductKey c = new ProductKey(8, "sp-001");

        assert a.equals(b);
        assert a.hashCode() == b.hashCode();
        assert !a.equals(c);

        Map<ProductKey, Integer> stock = new HashMap<>();
        stock.put(a, 15);
        assert stock.get(b) == 15;
        stock.put(b, 20);
        assert stock.size() == 1;
        assert stock.get(a) == 20;
    }
}
~~~

**Chú ý:** Java chỉ chạy các biểu thức **assert** nếu assertion được bật, ví dụ qua tùy chọn **-ea** của JVM. Ví dụ này dùng assert để minh họa; trong bài kiểm thử thật cần framework kiểm thử hoặc lời gọi kiểm tra luôn thực thi.

### 12.2. Tại sao không chỉ ghi đè equals?

Nếu một lớp Java tự ghi đè equals nhưng dùng hashCode kế thừa từ Object dựa trên identity, hai đối tượng khác nhau nhưng cùng giá trị có thể **equals true mà hashCode khác nhau**, vi phạm hợp đồng.

Một cách sửa là ghi đè **cả equals và hashCode từ cùng bộ trường**. Khi dùng record, các phương thức được sinh sẵn từ các thành phần của record, giúp giảm khả năng sai sót. Tuy nhiên, nếu một thành phần tham gia equals/hashCode là **đối tượng mutable**, phải đảm bảo giá trị logic của nó vẫn bất biến khi dùng làm khóa.

### 12.3. Không phụ thuộc giá trị số chính xác

Đừng kiểm thử rằng hashCode của một khóa phải là **một số cố định do ta đo được** nếu API không cam kết con số đó. Đa số kiểm thử nên tập trung vào tính chất **a equals b thì hashCode bằng nhau**, đồng thời kiểm tra hành vi HashMap/HashSet.

## 13. C++: KeyEqual và Hash trong unordered_map

**std::unordered_map** và **std::unordered_set** cho phép cung cấp **hàm băm** và **phép so sánh khóa**. Tiêu chuẩn yêu cầu nếu hai khóa được coi là tương đương bởi phép so sánh khóa thì hàm băm phải cho cùng giá trị.

Ví dụ C++20 sau dùng một **khóa gồm hai số nguyên**, so bằng nhau theo cả hai trường và băm cùng hai trường đó:

~~~cpp
#include <cassert>
#include <cstddef>
#include <functional>
#include <string>
#include <unordered_map>

struct ProductKey {
    int tenant_id;
    int product_id;

    bool operator==(const ProductKey&) const = default;
};

struct ProductKeyHash {
    std::size_t operator()(const ProductKey& key) const noexcept {
        std::size_t a = std::hash<int>{}(key.tenant_id);
        std::size_t b = std::hash<int>{}(key.product_id);
        // Kết hợp cả hai hash; không yêu cầu không va chạm.
        return a ^ (b + std::size_t{0x9e3779b9}
                    + (a << 6) + (a >> 2));
    }
};

int main() {
    using Map = std::unordered_map<
        ProductKey, std::string, ProductKeyHash>;

    Map products;
    products[ProductKey{7, 101}] = "Áo";

    assert(products.at(ProductKey{7, 101}) == "Áo");
    assert(products.find(ProductKey{8, 101}) == products.end());
    assert(products.size() == 1);
}
~~~

Ở đây:

- **operator==** so cả tenant_id và product_id.
- **ProductKeyHash** dùng cùng hai trường, nên hai khóa bằng nhau luôn đưa cùng cặp giá trị vào phép kết hợp hash.
- Các khóa **khác nhau** vẫn có thể va chạm sau khi kết hợp.
- **unordered_map không bảo đảm thứ tự duyệt tăng dần của khóa**. Muốn thứ tự có cấu trúc, cân nhắc **std::map** hay một chỉ mục sắp xếp riêng.

**Điều kiện bổ sung:** không sửa trường key đang được unordered_map quản lý. Với API chuẩn C++, phần key bên trong mục thường được xem là bất biến qua iterator thông thường; điều đó giúp bảo vệ bất biến cấu trúc. Một ví dụ tự tạo con trỏ ngoại lai để thay đổi nội dung đối tượng khóa sẽ không trở thành cách cập nhật hợp lệ.

### 13.1. Custom equality phải khớp custom hash

Nếu C++ KeyEqual được thiết kế để coi hai chuỗi SKU không phân biệt hoa thường nhưng hàm Hash lại băm nguyên chuỗi, lỗi vẫn giống phản ví dụ Python. Việc chuyển ngôn ngữ không thay đổi quy tắc toán học:

\[
KeyEqual(a,b)=true\Rightarrow Hash(a)=Hash(b).
\]

Thiết kế tối ưu thường là **chuẩn hóa khóa khi tạo** rồi giữ một biểu diễn bất biến dùng chung cho mọi container.

## 14. Độ phức tạp: tính đúng đắn chưa đủ để nhanh

Gọi n là số khóa đang lưu, m là số bucket, **hệ số tải (load factor)**:

\[
\alpha=\frac{n}{m}.
\]

Nếu hash phân phối tốt, kích thước bảng được quản lý phù hợp, và thao tác hash/equality trên khóa được coi O(1), các thao tác **lookup/insert/delete** của bảng băm thường được mô hình là **O(1) kỳ vọng hoặc trung bình**.

Nhưng hiệu năng có thể suy giảm vì:

1. Nhiều khóa băm vào cùng vùng ứng viên (collision).
2. Hệ số tải quá cao, dẫn tới nhiều bước kiểm tra/probing.
3. Hash/equality của khóa quá đắt, ví dụ so chuỗi rất dài.
4. Bảng cần **resize/rehash**, một thao tác có thể phải xử lý nhiều mục.
5. Các trường hợp đối nghịch tạo nhiều va chạm có chủ đích.

### 14.1. Chaining: phân biệt trung bình và xấu nhất

Trong mô hình chaining đơn giản, nếu hash phân bố gần đều, chi phí tìm có thể gần **O(1 + alpha)**, không tính riêng độ dài khóa. Khi m tỷ lệ với n và alpha được khống chế bởi một ngưỡng cố định, đó là O(1) theo n.

Nếu tất cả n khóa chung một bucket và danh sách ứng viên được duyệt tuần tự, việc tìm có thể cần **O(n)** lần so sánh. Một số cài đặt thương mại có cách tổ chức bucket tốt hơn trong trường hợp nhiều collision; không nên áp dụng một khẳng định xấu nhất duy nhất cho mọi thư viện khi chưa biết cài đặt.

### 14.2. Open addressing và hệ số tải

Với open addressing, các ô bận gây chuỗi probing dài hơn khi bảng gần đầy. Chính sách giới hạn load factor và kiểu probing ảnh hưởng đáng kể tới số bước kiểm tra.

**Điểm chung:** hash/equality đúng giúp **kết quả đúng**; hash phân phối tốt và kiểm soát load factor giúp **chi phí thấp**.

### 14.3. Rehash vẫn phải duy trì hợp đồng

Khi số phần tử tăng, bảng có thể cấp mảng bucket mới và **phân phối lại các mục** theo số bucket mới. Đó là rehash/resize, không phải đổi ý nghĩa equality của khóa.

~~~text
Trước:  m = 4, index = hash(k) mod 4
Sau:    m = 8, index = hash(k) mod 8

Các mục được tổ chức lại theo m mới.
Nhưng hai khóa bằng nhau phải có cùng hash như trước.
~~~

Một lần rehash có thể tốn **O(n)** công việc. Với chiến lược tăng dung lượng thích hợp, chi phí được phân bổ để các thao tác thêm liên tiếp có **O(1) khấu hao/kỳ vọng** theo mô hình phù hợp. Không được nói **mọi lần insert luôn O(1)**.

### 14.4. Kích thước khóa cũng là chi phí

Nếu khóa là số nguyên kích thước cố định, hash và equality có thể coi O(1). Nhưng với chuỗi dài L:

- Tạo dạng chuẩn có thể tốn **O(L)**.
- Tính hash một chuỗi mới có thể phải đọc O(L) ký tự.
- So sánh hai chuỗi có thể mất O(L) trong trường hợp xấu nhất.

Do đó “hash table tra cứu O(1)” thường ngầm giả định **chi phí thao tác trên khóa là hằng số hoặc đã được tính riêng**. Với khóa lớn, cần xét cả thời gian chuẩn hóa, bộ nhớ giữ khóa và chiến lược cache hash nếu phù hợp.

## 15. So sánh hash map với cây và danh sách khi chọn khóa

| Cấu trúc | Cần equality/hash? | Cần thứ tự? | Tra cứu thông thường |
| --- | --- | --- | --- |
| **Mảng/danh sách chưa sắp xếp** | Cần equality đúng khi tìm | Không nhất thiết | O(n) tìm tuyến tính |
| **Hash map/hash set** | Equality tương đương, hash nhất quán | Không yêu cầu tổng thứ tự | O(1) kỳ vọng với giả định hợp lý |
| **BST cân bằng / ordered map** | Cần comparator nhất quán; có thể định nghĩa khóa bằng compare = 0 | Có | O(log n) theo chiều cao cây cân bằng |
| **Mảng đã sắp xếp + binary search** | Comparator tìm phải tương thích comparator sắp | Có | O(log n) lần so sánh |
| **Heap** | Cần quan hệ ưu tiên phù hợp | Thứ tự ưu tiên, không nhất thiết phân biệt ID | Lấy cực trị O(1), tìm ID bất kỳ thường O(n) |

**Không phải mọi comparator dùng để sort đều cần trùng với equality nghiệp vụ.** Hai sản phẩm ID khác nhau có thể cùng giá và ngang hạng khi sắp theo giá. Tuy nhiên, nếu một **ordered set/map** xem comparator trả 0 là cùng khóa, còn hash map xem equality theo ID là khác khóa, hai container có thể biểu diễn **hai tập khóa logic khác nhau**.

Nếu cùng một kiểu khóa phải có cùng định danh trong cả hash map và ordered map, quy tắc thiết kế dễ kiểm chứng là:

\[
compare(a,b)=0\iff a=b.
\]

Muốn duyệt theo giá/tên nhưng giữ định danh theo ID, hãy dùng **chỉ mục sắp xếp riêng có tiêu chí phụ là ID** thay vì âm thầm thay equality của khóa.

## 16. Kiểm thử hợp đồng equality/hash theo thuộc tính

Không chỉ kiểm tra dictionary trả đúng một giá trị cụ thể. Hãy kiểm các **tính chất chung** mà mọi khóa phải thỏa. Với ProductKey ở mục 8, ta có thể tạo một tập đầu vào đại diện:

~~~python
from itertools import product

samples = [
    ProductKey(1, " SP-01 "),
    ProductKey(1, "sp-01"),
    ProductKey(1, "SP-02"),
    ProductKey(2, "SP-01"),
    ProductKey(1, "é"),
    ProductKey(1, "e\u0301"),
]

# Phản xạ, đối xứng và hợp đồng hash.
for a, b in product(samples, repeat=2):
    assert a == a
    assert (a == b) == (b == a)
    if a == b:
        assert hash(a) == hash(b)

# Bắc cầu của equality.
for a, b, c in product(samples, repeat=3):
    if a == b and b == c:
        assert a == c

# Kiểm tra tra cứu thực sự bằng đối tượng khóa mới.
stock = {samples[0]: 42}
assert stock[samples[1]] == 42
assert samples[4] == samples[5]
assert hash(samples[4]) == hash(samples[5])
~~~

**Không viết** một kiểm thử khẳng định nếu a khác b thì hash(a) phải khác hash(b): đây **không phải yêu cầu** của hàm băm, sẽ báo sai với collision hợp lệ.

### 16.1. Kiểm thử collision cố tình

Lớp CollisionKey ở mục 6 cho phép ép **mọi khóa có hash 0**. Dùng nó để kiểm tra một bảng băm hoặc cấu trúc tùy biến có thực sự so equality khi collision hay không:

~~~python
entries = {
    CollisionKey(i): i * 10
    for i in range(100)
}

assert len(entries) == 100
for i in range(100):
    assert entries[CollisionKey(i)] == i * 10
~~~

Test này kiểm tra **tính đúng đắn khi va chạm**, không chứng minh hiệu năng tốt. Mục tiêu là phát hiện cài đặt sai kiểu “hash giống nhau thì xem là cùng khóa”.

### 16.2. Kiểm thử cập nhật giá trị nhưng giữ khóa

~~~python
key = ProductKey(3, "B-7")
new_equal_key = ProductKey(3, " b-7 ")
stock = {key: {"count": 2}}

stock[key]["count"] = 5
assert stock[new_equal_key]["count"] == 5
assert len(stock) == 1

# Cập nhật count không làm thay đổi equality/hash của ProductKey.
assert key == new_equal_key
assert hash(key) == hash(new_equal_key)
~~~

Không cần và không nên sửa **key.sku** để cập nhật tồn kho. Nếu đổi mã định danh, hãy xóa–chèn lại theo quy trình nghiệp vụ.

### 16.3. Hạn chế của kiểm thử hữu hạn

Một tập mẫu vài giá trị **không chứng minh** hợp đồng đúng với mọi đầu vào. Khi có thể, hãy bổ sung **property-based testing** sinh dữ liệu đa dạng:

- SKU khác chữ hoa/thường, có khoảng trắng đầu/cuối.
- Unicode dạng dựng sẵn và dạng dấu kết hợp.
- Chuỗi rỗng, chuỗi rất dài, emoji và ký tự nhiều code point.
- Hai tenant khác nhau cùng SKU.
- Giá trị kiểu sai, boolean khi chờ số nguyên, null.
- Các giá trị số đặc biệt nếu miền khóa cho phép float.
- Khóa serialize rồi đọc lại.
- Nhiều khóa collision có chủ đích.

Một bài test còn phải đối chiếu **hành vi container**, không chỉ gọi trực tiếp hai phương thức. Hash map/set có thể có các tối ưu nội bộ như kiểm tra identity của cùng một object; những tối ưu đó **không làm một hợp đồng equality/hash sai trở thành đúng**.

## 17. Xây đặc tả khóa trước khi viết code

Một lớp khóa đáng tin cậy thường xuất phát từ **đặc tả định danh**, không phải từ việc tìm một hàm hash nhanh trước tiên.

### 17.1. Bảy câu hỏi thiết kế

1. **Miền khóa là gì?** Ví dụ cặp tenant_id nguyên và SKU chuỗi, hay chỉ product_id số nguyên?
2. **Khi nào hai khóa bằng nhau?** Quy định chính xác trường nào tham gia.
3. **Dữ liệu được chuẩn hóa thế nào?** Unicode, chữ hoa/thường, khoảng trắng, kiểu và giá trị thiếu.
4. **Các trường khóa có bất biến không?** Nếu bản ghi thay đổi, phần nào được phép đổi?
5. **Hash có dùng cùng biểu diễn?** Mọi trường tạo equality có được băm nhất quán?
6. **Bản ghi trùng khóa xử lý ra sao?** Từ chối, cập nhật, hợp nhất hay ghi đè?
7. **Có chia sẻ khóa giữa hệ thống không?** Quy định encoding, phiên bản và quy trình migration.

### 17.2. Luồng tạo khóa chuẩn

~~~mermaid
flowchart TD
    A["Dữ liệu nhập: tenant và SKU"] --> B["Kiểm tra kiểu / miền hợp lệ"]
    B --> C["Chuẩn hóa theo quy tắc nghiệp vụ"]
    C --> D["Tạo giá trị Key bất biến"]
    D --> E["Equality trên Key"]
    D --> F["Hash trên cùng Key"]
    E --> G["Hash map / hash set"]
    F --> G
    D --> H["Serialization có phiên bản"]
~~~

Một **điểm duy nhất tạo khóa chuẩn** giúp tránh tình huống tra cứu dùng Unicode NFC, hash dùng chuỗi gốc, còn bước nhập liệu dùng NFKC. Nếu chính sách thay đổi, cần đánh giá những khóa trước đây **khác nhau nay trở thành bằng nhau**, hoặc ngược lại.

### 17.3. Thay đổi quy tắc khóa là thay đổi dữ liệu

Giả sử phiên bản 1 xem **ABC** và **abc** là hai SKU khác nhau; phiên bản 2 gộp chúng. Nếu cơ sở dữ liệu đang có **hai bản ghi riêng**, nâng cấp hàm canonicalization có thể khiến chúng **va chạm định danh**.

Cần có kế hoạch:

1. Thống kê các nhóm khóa sẽ bị gộp hoặc tách.
2. Quy định cách giải quyết bản ghi trùng sau chuẩn hóa.
3. Chuyển đổi dữ liệu hoặc gắn **phiên bản quy tắc khóa**.
4. Xây lại các chỉ mục có dùng hash, equality hoặc comparator tương ứng.
5. Đối chiếu mọi thành phần tạo khóa: API, cache, database, batch, thông điệp.

Chỉ thay code tính hash trong một service mà không cập nhật dữ liệu/chỉ mục liên quan là không đủ khi bản chất equality đã đổi.

## 18. Mini project: chỉ mục sản phẩm nhiều tenant

**Bối cảnh:** Một kho hàng có nhiều tenant. Mỗi tenant được phép dùng SKU trùng tenant khác. SKU không phân biệt hoa/thường và bỏ khoảng trắng biên; thông tin tồn kho có thể đổi. Hệ thống cần:

- Chèn sản phẩm mới.
- Tra cứu bằng một chuỗi mã nhập lại từ bên ngoài.
- Cập nhật tồn kho nhưng **không đổi định danh**.
- Từ chối tạo bản ghi thứ hai có cùng khóa logic.
- Cho phép đổi SKU thông qua một thao tác cập nhật định danh riêng.
- Đảm bảo cache trong bộ nhớ và dữ liệu lưu trữ thống nhất.

### 18.1. Thiết kế dữ liệu

~~~text
ProductKey (bất biến):
    tenant_id: int
    sku: canonical_string

ProductRecord (có thể cập nhật):
    display_sku: string
    name: string
    stock: int
    updated_at: timestamp

Hash map:
    ProductKey -> ProductRecord
~~~

Lớp ProductKey có thể dùng lại từ mục 8. Giả sử chính sách nghiệp vụ **không cho stock âm** và **không cho hai bản ghi cùng ProductKey**, ta có thể viết một lớp quản lý nhỏ:

~~~python
class Catalog:
    def __init__(self):
        self._items = {}

    def add(self, tenant_id, raw_sku, name, stock):
        if type(stock) is not int or stock < 0:
            raise ValueError("stock phải là số nguyên không âm")
        key = ProductKey(tenant_id, raw_sku)
        if key in self._items:
            raise ValueError("SKU đã tồn tại trong tenant")
        self._items[key] = {
            "display_sku": raw_sku,
            "name": name,
            "stock": stock,
        }

    def get(self, tenant_id, raw_sku):
        key = ProductKey(tenant_id, raw_sku)
        return self._items.get(key)

    def update_stock(self, tenant_id, raw_sku, new_stock):
        if type(new_stock) is not int or new_stock < 0:
            raise ValueError("stock không hợp lệ")
        key = ProductKey(tenant_id, raw_sku)
        if key not in self._items:
            raise KeyError(key)
        self._items[key]["stock"] = new_stock

    def rename_sku(self, tenant_id, old_raw, new_raw):
        old_key = ProductKey(tenant_id, old_raw)
        new_key = ProductKey(tenant_id, new_raw)
        if old_key not in self._items:
            raise KeyError(old_key)
        if new_key != old_key and new_key in self._items:
            raise ValueError("SKU đích đã tồn tại")

        record = self._items.pop(old_key)
        record["display_sku"] = new_raw
        self._items[new_key] = record


catalog = Catalog()
catalog.add(7, " SP-01 ", "Áo", 10)
assert catalog.get(7, "sp-01")["stock"] == 10
catalog.update_stock(7, "Sp-01", 12)
assert catalog.get(7, "SP-01")["stock"] == 12
assert catalog.get(8, "SP-01") is None

catalog.rename_sku(7, "SP-01", "SP-02")
assert catalog.get(7, "sp-01") is None
assert catalog.get(7, "sp-02")["stock"] == 12
~~~

### 18.2. Phạm vi của ví dụ

Ví dụ chỉ chạy trong bộ nhớ, **không có nhiều luồng**, không có database transaction và không bảo đảm tính nguyên tử khi có lỗi bất thường giữa các bước. Với hệ thống thực tế, đổi SKU có thể cần **giao dịch** và cập nhật các bản ghi có tham chiếu khóa, các cache/chỉ mục phụ, lịch sử audit và chính sách xử lý trùng.

Nếu muốn cho caller đọc giá trị nhưng **không tự sửa record**, không nên trả trực tiếp dict nội bộ có thể sửa như trong ví dụ; hãy trả bản sao/kiểu dữ liệu chỉ đọc hoặc cung cấp phương thức cập nhật có kiểm tra. Quy tắc này không làm thay đổi hợp đồng equality/hash nhưng ảnh hưởng bất biến nghiệp vụ.

### 18.3. Bộ kiểm thử cho mini project

Hãy tự bổ sung:

1. Thêm cùng SKU với chữ hoa khác nhau trong **cùng tenant** phải báo trùng.
2. Thêm cùng SKU ở **tenant khác** phải được nhận.
3. Hai chuỗi Unicode tương đương phải tra được cùng mục theo chính sách.
4. Đổi stock không làm tăng số lượng khóa.
5. Đổi SKU sang một SKU khác đã tồn tại phải **không làm mất bản ghi cũ**.
6. Lưu dạng chuẩn rồi đọc lại phải giữ đúng định danh.
7. Khi đổi phiên bản chuẩn hóa, phải phát hiện các khóa có nguy cơ bị gộp.

### 18.4. Đánh giá độ phức tạp

Giả sử các khóa có kích thước cố định hoặc chi phí hash/equality được tính O(1), số phần tử n và hash phân bố tốt:

- **add/get/update_stock:** O(1) kỳ vọng cho mỗi tra cứu/chèn.
- **rename_sku:** gồm số lượng hữu hạn thao tác tra cứu, xóa và chèn nên cũng O(1) kỳ vọng trong mô hình này.
- **Bộ nhớ hash map:** O(n), chưa tính dung lượng đối tượng ProductRecord và nội dung chuỗi.

Nếu SKU có độ dài L, tạo khóa mới và chuẩn hóa mỗi lần có thể tốn O(L); kết luận về tổng thời gian cần cộng thêm chi phí ấy. Khi rehash hoặc collision xấu, thao tác có thể đắt hơn O(1).

## 19. Các lỗi thiết kế thường gặp

| Lỗi | Tại sao sai? | Cách phòng tránh |
| --- | --- | --- |
| **Equals không phân biệt hoa, hash phân biệt hoa** | Hai khóa bằng nhau có hash khác nhau | Cả hai dùng cùng chuỗi chuẩn |
| **Dùng identity hash cho value equality** | Hai đối tượng khác identity nhưng cùng định danh có thể băm khác | Băm trường quyết định equality |
| **Hash và equality dùng những trường khác không nhất quán** | Trường ngoài equality có thể làm hai khóa bằng nhau khác hash | Hash dựa trên cùng khóa chuẩn của equality |
| **Sửa key đang nằm trong map** | Vị trí cũ không còn phù hợp với hash mới | Khóa bất biến; đổi key qua xóa–chèn |
| **Dùng so sánh gần bằng epsilon** | Quan hệ không bắc cầu | Lượng tử hóa rõ ràng rồi so giá trị chuẩn |
| **Dùng hash giống nhau làm dấu hiệu trùng** | Collision có thể xảy ra giữa khóa khác nhau | Luôn kiểm tra equality |
| **Đòi khóa khác phải có hash khác** | Đặt yêu cầu bất khả thi cho miền khóa đủ lớn | Kiểm tính đúng khi collision và chất lượng phân phối riêng |
| **Khóa nhiều trường ghép chuỗi thiếu ranh giới** | Hai bộ trường khác nhau có thể thành một chuỗi | Dùng tuple/record hoặc serialization có độ dài |
| **Hash cố định nhưng phân phối quá kém** | Bảng đúng logic nhưng có thể tra cứu rất chậm | Đánh giá collision và load factor |
| **Dùng hash runtime làm mã lưu bền** | Giá trị có thể đổi giữa các tiến trình/phiên bản | Lưu key/ID chuẩn, định nghĩa giao thức riêng |
| **Đổi chuẩn hóa không migration** | Khóa cũ và mới có thể bị gộp/tách | Kiểm dữ liệu, xây lại chỉ mục, có phiên bản |
| **Dùng dữ liệu mutable lồng trong khóa** | Giá trị logic có thể đổi dù thuộc tính ngoài được đóng băng | Bất biến sâu cho mọi trường tham gia hash |

### 19.1. Một lỗi có thể xuất hiện muộn

Ứng dụng thử với 10 khóa, mọi truy vấn đều đúng; sau đó sản phẩm tăng lên 100.000 mục hoặc hash table bắt đầu rehash. Những khóa vốn bằng nhau nhưng hash khác nhau có thể được tổ chức sang các bucket khác, và lỗi lúc này mới thấy.

**Bài học:** Không lấy việc một vài lần tra cứu tình cờ thành công làm bằng chứng rằng hợp đồng hash/equality đúng. Cần **kiểm tra bất biến ngay trên định nghĩa kiểu khóa**, rồi mới đánh giá hiệu năng và tải thực tế.

## 20. Bài tập vận dụng

### Bài 1 — Xác định chiều kéo theo

Cho ba mệnh đề:

1. Nếu hai khóa bằng nhau thì hash phải bằng nhau.
2. Nếu hai khóa khác nhau thì hash phải khác nhau.
3. Nếu hash bằng nhau thì hai khóa phải bằng nhau.

**Yêu cầu:** Mệnh đề nào là điều kiện bắt buộc của hash table? Hai mệnh đề còn lại sai vì sao?

**Gợi ý:** Chỉ mệnh đề 1 là hợp đồng. Mệnh đề 2 và 3 phủ nhận collision giữa các khóa khác nhau.

### Bài 2 — Truy vết bucket

Một bảng đồ chơi có m = 5 và hàm h(k) = k mod 5. Lần lượt thêm khóa 2, 7, 12 với các giá trị khác nhau.

**Yêu cầu:** Chúng vào bucket nào? Khi tìm 7, có được trả ngay giá trị của 2 vì cùng bucket không?

**Gợi ý:** Cả ba cùng bucket 2. Phải so equality với khóa ứng viên để tìm đúng 7.

### Bài 3 — Tìm lỗi trong một lớp

Một lớp định nghĩa hai user bằng nhau nếu cùng email sau khi lowercase, nhưng hashCode/hash được tính trên chuỗi email gốc.

**Yêu cầu:** Nêu cặp dữ liệu vi phạm, điều kiện nào sai, và cách sửa.

**Gợi ý:** Email khác chữ hoa/thường có thể bằng nhau nhưng hash khác nhau. Dùng cùng dạng email chuẩn trong cả hai phép toán. Cân nhắc liệu lowercase có đúng đặc tả nghiệp vụ không.

### Bài 4 — Khóa bất biến

Một đối tượng Product có ID và stock; hash và equality cùng phụ thuộc cả ID và stock. Sau khi thêm Product vào set, chương trình tăng stock.

**Yêu cầu:** Tại sao lookup có thể sai dù hash và equality **ban đầu** nhất quán? Đề xuất thiết kế tốt hơn.

**Gợi ý:** Hash của đối tượng thay đổi do stock đổi. Tách **ProductKey(ID)** bất biến khỏi ProductRecord(stock) có thể sửa.

### Bài 5 — So sánh gần bằng số thực

Giả sử equality của khóa số thực là chênh lệch dưới 0,1. Xét 0,00; 0,09; 0,18.

**Yêu cầu:** Kiểm phản xạ, đối xứng, bắc cầu; giải thích vì sao không nên dùng quan hệ này cho hash key.

**Gợi ý:** 0,00 gần 0,09; 0,09 gần 0,18; nhưng 0,00 không gần 0,18. Nên chuẩn hóa bằng quy tắc lượng tử hóa được công bố.

### Bài 6 — Chất lượng hash và tính đúng đắn

Một lập trình viên tạo hàm hash luôn trả 0, nhưng viết equality đúng và cơ chế xử lý collision đầy đủ.

**Yêu cầu:** Bảng có thể trả kết quả đúng không? Tại sao hiệu năng vẫn có thể xấu?

**Gợi ý:** Có thể đúng logic. Khi nhiều khóa cùng vùng ứng viên, mỗi truy vấn có thể phải so nhiều khóa.

### Bài 7 — Khóa hợp thành

Hai tenant 7 và 8 cùng có SKU **SP-01**. Một bản ghi khác có các trường chuỗi ("ab", "c"), một bản ghi nữa có ("a", "bc").

**Yêu cầu:** Đề xuất khóa không gộp nhầm hai tenant và không nhập nhằng cặp chuỗi.

**Gợi ý:** Dùng tuple hoặc record gồm từng trường và phiên bản quy tắc chuẩn hóa; tránh nối chuỗi trực tiếp.

### Bài 8 — Java equals và hashCode

Một class Java chỉ ghi đè equals dựa trên user_id, giữ hashCode kế thừa từ Object.

**Yêu cầu:** Nêu khả năng vi phạm hợp đồng và viết hướng sửa. Record giúp gì?

**Gợi ý:** Hash dựa trên identity có thể khác với equality theo user_id. Ghi đè cả hai dựa trên cùng key hoặc dùng record có các thành phần bất biến.

### Bài 9 — C++ unordered_map

Một unordered_map sử dụng **KeyEqual** không phân biệt chữ hoa nhưng **Hash** băm byte gốc. Khi chèn hai chuỗi khác hoa/thường, kết quả có thể sai thế nào?

**Gợi ý:** KeyEqual trả true mà Hash cho hash khác nhau, vi phạm điều kiện tương đương của khóa. Cả hai phải dựa trên một dạng chuẩn chung.

### Bài 10 — Kiểm thử thuộc tính

Với kiểu ProductKey có tenant_id và SKU chuẩn, hãy xây các tập dữ liệu gồm chữ hoa/thường, Unicode kết hợp, hai tenant, chuỗi rỗng, nhiều khóa collision và cập nhật value.

**Yêu cầu:** Kiểm các quan hệ **phản xạ, đối xứng, bắc cầu**, điều kiện equality ⇒ hash, và việc tra cứu bằng **đối tượng khóa tương đương khác identity**.

**Gợi ý:** Dùng cặp, bộ ba sinh từ tập mẫu; không yêu cầu hash khác nhau khi key khác nhau. Kết hợp test thuộc tính với test dict/set.

### Bài 11 — Chuyển phiên bản chuẩn hóa

Phiên bản cũ xem **ABC** và **abc** là hai SKU; phiên bản mới coi là một. Hệ thống đang có cả hai bản ghi.

**Yêu cầu:** Nếu chỉ sửa code hash/equality rồi khởi động lại, những rủi ro nào xuất hiện? Lập kế hoạch migration ngắn.

**Gợi ý:** Có trùng khóa logic mới, khó xác định bản ghi cần giữ và chỉ mục cũ không còn phù hợp. Phải phân loại, xử lý gộp, đổi biểu diễn, xây lại chỉ mục và kiểm tra dữ liệu.

### Bài 12 — Phân tích chi phí đầy đủ

Tra cứu hash map có n mục, key là chuỗi dài L, hệ số tải được khống chế. Trong mô hình hash và equality trên chuỗi chưa cache có chi phí O(L), tại sao không nên báo tổng truy vấn luôn O(1)?

**Gợi ý:** O(1) kỳ vọng theo **số ứng viên** không đồng nghĩa hash/so sánh key miễn phí. Cần cộng O(L) cho việc tạo/đọc khóa và các phép so sánh khi cần.

## 21. Checklist và tổng kết

Trước khi dùng một kiểu dữ liệu làm khóa bảng băm, hãy kiểm:

1. **Định nghĩa khóa:** Đã phát biểu rõ khi nào hai bản ghi là cùng một định danh?
2. **Equality:** Có phản xạ, đối xứng và bắc cầu trên miền khóa hợp lệ?
3. **Hash:** Mọi cặp khóa được equality coi bằng nhau có cùng hash?
4. **Collision:** Bảng có giữ được hai khóa khác nhau dù hash giống nhau?
5. **Bất biến:** Mọi trường tham gia equality/hash đều ổn định khi khóa nằm trong bảng?
6. **Chuẩn hóa:** Unicode, hoa/thường, khoảng trắng, null và kiểu dữ liệu có chính sách rõ?
7. **Khóa nhiều trường:** Có phân biệt từng trường, từng tenant và tránh serialization nhập nhằng?
8. **Ca biên:** Đã cân nhắc NaN, ±0.0, boolean so với số nguyên và giá trị không hợp lệ?
9. **Hiệu năng:** Có kiểm load factor, collision, chi phí hash và độ dài khóa?
10. **Vòng đời:** Khi đổi định danh, có xóa/chèn lại và đồng bộ những chỉ mục liên quan?
11. **Lưu bền:** Có dùng khóa hoặc ID thực thay vì hash runtime làm định danh lâu dài?
12. **Kiểm thử:** Có test thuộc tính equality/hash, tra cứu bằng khóa tương đương, và nhiều collision?
13. **Thay đổi chính sách:** Có kế hoạch versioning/migration nếu quy tắc định danh thay đổi?

**Tổng kết:** Bảng băm cần **hai cơ chế làm việc cùng nhau**. Equality trả lời **“hai khóa có phải là một?”**; hash giúp tìm **“nên bắt đầu tìm ở đâu?”**. Điều kiện bắt buộc là:

\[
\boxed{a=b\Rightarrow h(a)=h(b).}
\]

**Chiều ngược lại không đúng** vì collision là hợp lệ. Bên cạnh đó, khóa phải **ổn định khi nằm trong bảng** và equality nên là **quan hệ tương đương**. Thiết kế một dạng khóa chuẩn, bất biến, dùng chung cho equality/hash; kiểm thử bằng khóa khác identity, dữ liệu Unicode, nhiều tenant và va chạm có chủ đích; đồng thời tách **tính đúng đắn** khỏi **chất lượng phân phối hash**. Đó là nền tảng để bảng băm có thể vừa tra cứu chính xác vừa đạt hiệu năng kỳ vọng trong mô hình dữ liệu thích hợp.



