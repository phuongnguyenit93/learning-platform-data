# Lập trình hàm: hàm thuần, dữ liệu bất biến và hợp thành phép biến đổi

> **Chương:** Phong cách lập trình  
> **Trọng tâm:** Hiểu và thực hành ba ý tưởng cốt lõi của phong cách lập trình hàm (*functional programming*): **hàm thuần**, **dữ liệu bất biến** và **hợp thành những phép biến đổi nhỏ**. Ví dụ sử dụng Python 3, đồng thời giải thích giới hạn thực thi và kết nối tới thuật toán, cấu trúc dữ liệu, mạng, hệ điều hành và cơ sở dữ liệu.

Một chương trình thư viện cần tính tổng số bản sách đang có, lọc đầu sách còn cho mượn và lập báo cáo. Một cách tiếp cận là viết một hàm lớn, vừa đọc tệp, vừa thay đổi danh sách, vừa tính tổng, vừa ghi ra cơ sở dữ liệu. Khi kết quả sai, rất khó biết lỗi nằm ở việc đọc, tính, thay đổi trạng thái hay ghi.

Phong cách **lập trình hàm** đề xuất tách các bước:

```text
Dữ liệu đầu vào
     |
     v
Xác thực và chuẩn hóa
     |
     v
Lọc theo quy tắc nghiệp vụ
     |
     v
Chuyển đổi sang cấu trúc kết quả
     |
     v
Tổng hợp thành báo cáo
     |
     v
Ghi/hiển thị ở ranh giới hệ thống
```

Mỗi bước tính toán nên có đầu vào, đầu ra và quy tắc rõ ràng; dữ liệu đầu vào không bị sửa ngoài ý muốn. Nhờ vậy có thể kiểm tra từng bước độc lập, ghép các bước thành quy trình lớn và giảm phụ thuộc vào trạng thái dùng chung.

Tuy nhiên, **lập trình hàm không có nghĩa chương trình không bao giờ được đọc tệp, gọi API hay ghi cơ sở dữ liệu**. Một ứng dụng thực tế phải tương tác với thế giới bên ngoài. Vấn đề thiết kế là **đặt tác dụng phụ vào những ranh giới dễ quan sát và kiểm soát**, để phần tính toán cốt lõi có thể suy luận và kiểm thử tốt hơn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt phong cách **mệnh lệnh**, **hướng đối tượng** và **hàm**, và biết các phong cách có thể kết hợp trong cùng ứng dụng.
2. Định nghĩa **hàm thuần** (*pure function*) theo đầu ra phụ thuộc đầu vào và không có tác dụng phụ quan sát được.
3. Giải thích **tính thay thế tương đương** (*referential transparency*) và vì sao nó giúp suy luận, kiểm thử, ghi nhớ kết quả.
4. Phân biệt **gán lại tên**, **biến đổi tại chỗ** (*mutation*) và **tạo giá trị mới**, kể cả với đối tượng lồng nhau.
5. Dùng dữ liệu bất biến hoặc giao diện bất biến hợp lý trong Python; nhận ra giới hạn của `tuple` và `@dataclass(frozen=True)`.
6. Đọc và xây dựng pipeline bằng `map`, `filter`, `reduce`, comprehension và các hàm bậc cao.
7. Hợp thành những hàm đơn nhiệm thành phép biến đổi lớn, theo dõi kiểu và điều kiện đầu vào–đầu ra của từng bước.
8. Phân tích sự khác nhau giữa tính toán **eager** và **lazy**, đặc biệt với iterator/generator.
9. Tách **functional core** khỏi **imperative shell** khi làm việc với tệp, API, cơ sở dữ liệu, thời gian và ngẫu nhiên.
10. Phân tích trade-off về bộ nhớ, độ phức tạp, cấu trúc dữ liệu bền vững và đồng thời; viết bài kiểm thử theo bất biến và tính chất.

## 2. Phong cách lập trình là cách tổ chức suy luận

Một bài toán có thể được triển khai theo nhiều phong cách. Xét yêu cầu: “Với danh sách số lượng bản sách, tính tổng những giá trị dương”.

### 2.1. Viết theo bước thay đổi trạng thái

```python
so_ban = [0, 3, -1, 5]
tong = 0

for n in so_ban:
    if n > 0:
        tong += n

assert tong == 8
```

Đây là phong cách **mệnh lệnh**: ta diễn đạt các bước, dùng biến tích lũy `tong` và cập nhật biến trong vòng lặp. Cách viết này đơn giản, rõ ràng trong nhiều trường hợp và không tự động là thiết kế kém.

### 2.2. Biểu diễn như một phép biến đổi

```python
so_ban = [0, 3, -1, 5]
tong = sum(n for n in so_ban if n > 0)

assert tong == 8
```

Ở đây câu hỏi được diễn đạt gần với **ý nghĩa**: lấy những số dương rồi tính tổng. Biến tích lũy không xuất hiện trong mã người gọi, dù thư viện bên dưới vẫn thực hiện các bước tính toán.

### 2.3. Khác biệt cốt lõi không chỉ là cú pháp

| Cách tiếp cận | Câu hỏi nổi bật | Khả năng thích hợp |
| --- | --- | --- |
| Mệnh lệnh | Chương trình **làm những bước gì**, trạng thái thay đổi ra sao? | Tương tác hệ thống, thuật toán cần tối ưu tại chỗ, điều khiển luồng rõ. |
| Hướng đối tượng | **Đối tượng nào sở hữu dữ liệu** và cung cấp hành vi gì? | Mô hình đối tượng có vòng đời, quyền sở hữu và giao diện ổn định. |
| Hàm | **Dữ liệu được biến đổi như thế nào** từ đầu vào tới đầu ra? | Tính toán, xử lý dữ liệu, quy tắc nghiệp vụ, cấu phần dễ kết hợp và kiểm thử. |

Ba phong cách không loại trừ nhau. Một ứng dụng có thể dùng class để quản lý kết nối, hàm thuần để tính phí, và vòng lặp mệnh lệnh để đọc dữ liệu theo luồng. **Mục tiêu là giảm độ phức tạp và lỗi**, không phải gắn nhãn mọi câu lệnh là “thuần hàm”.

## 3. Hàm thuần (*pure function*) là gì?

Một hàm được coi là **thuần** khi, trong mô hình quan sát đang xét:

1. Với **cùng đầu vào và điều kiện được xác định**, nó tạo cùng kết quả.
2. Nó không gây **tác dụng phụ quan sát được** bên ngoài kết quả trả về: không sửa trạng thái được chia sẻ, không thực hiện I/O, không thay đổi tham số, không phụ thuộc ngầm vào đồng hồ, mạng hoặc bộ sinh số ngẫu nhiên.

Ví dụ:

```python
def thanh_tien(so_luong: int, don_gia: int) -> int:
    return so_luong * don_gia


assert thanh_tien(3, 120_000) == 360_000
assert thanh_tien(3, 120_000) == 360_000
```

Nếu hai đối số là số nguyên hợp lệ trong miền đã chọn, hàm chỉ tính kết quả và không thay đổi trạng thái ngoài. Ta có thể thay lời gọi `thanh_tien(3, 120_000)` bằng `360_000` khi suy luận về biểu thức, miễn là không làm thay đổi hành vi quan sát được.

### 3.1. Một hàm có vẻ thuần nhưng đọc trạng thái toàn cục

```python
TI_LE_GIAM = 0.10


def thanh_tien_phu_thuoc_global(gia: float) -> float:
    return gia * (1 - TI_LE_GIAM)
```

Nếu `TI_LE_GIAM` được phép gán lại, lời gọi với cùng `gia` có thể cho kết quả khác ở các thời điểm khác nhau. Hàm **phụ thuộc vào trạng thái ngoài** không được truyền tường minh.

Một thiết kế rõ ràng hơn:

```python
def thanh_tien_co_giam(
    gia: float,
    ti_le_giam: float,
) -> float:
    return gia * (1 - ti_le_giam)


assert thanh_tien_co_giam(100.0, 0.10) == 90.0
assert thanh_tien_co_giam(100.0, 0.20) == 80.0
```

Nếu cần xử lý tiền chính xác, nên dùng số nguyên biểu diễn đơn vị nhỏ nhất hoặc `Decimal` với quy tắc làm tròn rõ ràng. Ví dụ `float` chỉ nhằm minh họa quan hệ **đầu vào tường minh → kết quả**.

### 3.2. Hàm không thuần vì sửa tham số

```python
def them_ma_tai_cho(ds: list[str], ma: str) -> None:
    ds.append(ma)


ds = ["BK-127"]
them_ma_tai_cho(ds, "BK-128")
assert ds == ["BK-127", "BK-128"]
```

Hàm không chỉ trả kết quả; nó **sửa đối tượng mà người gọi đang giữ**. Đây là một tác dụng phụ quan sát được.

Cách trả giá trị mới:

```python
def them_ma_moi(ds: tuple[str, ...], ma: str) -> tuple[str, ...]:
    return (*ds, ma)


ban_dau = ("BK-127",)
cap_nhat = them_ma_moi(ban_dau, "BK-128")

assert ban_dau == ("BK-127",)
assert cap_nhat == ("BK-127", "BK-128")
```

Ở phiên bản này, dữ liệu cũ giữ nguyên. Tuy vậy, tạo tuple mới thường phải sao chép các tham chiếu trong dãy, nên chi phí thêm cuối có thể là \(O(n)\), không mặc nhiên nhanh hơn thao tác `list.append`.

### 3.3. Hàm không thuần vì đọc đồng hồ, ngẫu nhiên hoặc I/O

```python
from datetime import datetime, timezone


def nam_hien_tai() -> int:
    return datetime.now(timezone.utc).year
```

Không có tham số nhưng kết quả có thể thay đổi theo thời gian; `datetime.now` phụ thuộc đồng hồ hệ thống. Tương tự, `random.random()`, đọc tệp và gọi API là những nguồn phụ thuộc vào trạng thái bên ngoài.

Thay vì để phép tính ngầm đọc đồng hồ:

```python
from datetime import datetime


def da_qua_han(han_tra: datetime, thoi_diem: datetime) -> bool:
    return thoi_diem > han_tra
```

Người gọi cung cấp `thoi_diem` như một đầu vào tường minh; phần tính toán trở nên xác định hơn và dễ kiểm thử bằng những mốc thời gian cố định.

### 3.4. Hàm thuần vẫn được dùng biến cục bộ?

**Có.** Thuần không có nghĩa cấm mọi biến hoặc vòng lặp. Ví dụ:

```python
def tong_binh_phuong(a: tuple[int, ...]) -> int:
    tong = 0
    for x in a:
        tong += x * x
    return tong


assert tong_binh_phuong((1, 2, 3)) == 14
```

Biến `tong` được cập nhật **cục bộ**, không ai bên ngoài quan sát được trạng thái trung gian, và kết quả chỉ phụ thuộc đầu vào. Hàm vẫn có tính thuần theo ngữ nghĩa quan sát thông thường. Vì thế “không có phép gán” là một cách lập trình nghiêm ngặt hơn, **không phải định nghĩa bắt buộc của mọi hàm thuần**.

## 4. Tính thay thế tương đương (*referential transparency*)

Một biểu thức có **tính thay thế tương đương** nếu trong ngữ cảnh đang xét, thay biểu thức ấy bằng giá trị của nó **không làm thay đổi hành vi quan sát được** của chương trình.

Với:

```python
def double(x: int) -> int:
    return x * 2


result = double(4) + double(4)
assert result == 16
```

Ta có thể suy luận:

\[
\operatorname{double}(4)+\operatorname{double}(4)
=8+8=16.
\]

Nếu `double` là hàm thuần, việc tính riêng từng lời gọi, tính một lần rồi dùng lại hoặc thay bằng giá trị không đổi kết quả quan sát được.

### 4.1. Trường hợp có tác dụng phụ

```python
so_lan_goi = 0


def tang_bo_dem() -> int:
    global so_lan_goi
    so_lan_goi += 1
    return so_lan_goi


assert tang_bo_dem() + tang_bo_dem() == 3
assert so_lan_goi == 2
```

Hai lời gọi **không tương đương** với việc lấy kết quả lần đầu rồi sử dụng lại hai lần; mỗi lời gọi vừa trả giá trị khác vừa thay đổi trạng thái.

### 4.2. Lợi ích cho suy luận và kiểm thử

Với hàm thuần, ta dễ:

- Tính kết quả dự kiến từ đầu vào cụ thể.
- Thử riêng từng hàm mà không cần reset trạng thái toàn cục.
- Lặp lại kiểm thử mà không phụ thuộc thứ tự test khác.
- Ghi nhớ kết quả (memoization) theo đầu vào khi bảo đảm đầu vào ổn định.
- Thay thế cách cài đặt mà vẫn bảo toàn hợp đồng đầu vào–đầu ra.
- Xây các tính chất toán học để kiểm tra nhiều trường hợp thay vì chỉ ví dụ rời rạc.

Tuy nhiên, “có vẻ cùng đầu vào” chưa đủ nếu hàm dùng đối tượng mutable có thể bị thay đổi giữa các lần gọi. Khi nói về tính thuần phải xác định **giá trị đầu vào, trạng thái quan sát được và miền phép toán**.

## 5. Dữ liệu bất biến: không sửa giá trị đã tạo

**Bất biến** (*immutability*) là đặc tính một giá trị/đối tượng **không thể bị sửa tại chỗ** sau khi tạo theo giao diện ngữ nghĩa được xét. Nếu cần một trạng thái khác, ta tạo **giá trị mới**.

### 5.1. Gán lại tên không phải sửa đối tượng

```python
x = 10
y = x
x = x + 1

assert x == 11
assert y == 10
```

`int` của Python là kiểu bất biến. Phép `x = x + 1` làm tên `x` tham chiếu một giá trị khác; nó không sửa số nguyên cũ mà `y` đang tham chiếu.

### 5.2. Đối tượng mutable và alias

```python
a = [1, 2]
b = a
b.append(3)

assert a == [1, 2, 3]
assert b is a
```

Hai tên chỉ cùng list; `append` sửa đối tượng, nên người dùng `a` cũng thấy thay đổi. Lỗi kiểu này thường xuất hiện khi nhiều hàm cùng thao tác một container mà không rõ ai sở hữu.

### 5.3. Sao chép nông chưa đảm bảo bất biến sâu

```python
original = [[1], [2]]
copied = original.copy()
copied[0].append(9)

assert original == [[1, 9], [2]]
assert copied[0] is original[0]
```

`copy()` chỉ tạo list **ngoài cùng** mới; các list con vẫn được tham chiếu chung. Muốn áp dụng phong cách bất biến với dữ liệu lồng nhau, phải hiểu **đối tượng nào thực sự được phép thay đổi**.

### 5.4. Tuple có thể chứa phần tử mutable

```python
items = ([1, 2], "BK-127")
items[0].append(3)

assert items == ([1, 2, 3], "BK-127")
```

Không thể thay trực tiếp `items[0]` bằng một phần tử mới thông qua phép gán chỉ số trên tuple, nhưng phần tử đó là list có thể sửa. Do đó **tuple bất biến ở cấu trúc liên kết phần tử, không đảm bảo mọi đối tượng lồng trong nó đều bất biến**.

### 5.5. `frozen=True` cũng chỉ bảo vệ một tầng

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Book:
    book_id: str
    tags: tuple[str, ...]


book = Book("BK-127", ("algorithm", "basic"))

# Không được gán lại trường như:
# book.book_id = "BK-128"
```

`@dataclass(frozen=True)` ngăn những phép gán thuộc tính thông thường, nhưng không chứng minh “mọi dữ liệu lồng bên trong bất biến”.

```python
@dataclass(frozen=True)
class UnsafeBook:
    tags: list[str]


book = UnsafeBook(["algorithm"])
book.tags.append("new")
assert book.tags == ["algorithm", "new"]
```

Nếu muốn giữ bất biến theo hợp đồng, chọn những kiểu trường thích hợp (chẳng hạn tuple chứa chuỗi) và kiểm soát dữ liệu vào. `frozen=True` không phải cơ chế chống sửa dữ liệu bởi mọi mã phản xạ hoặc can thiệp mức thấp.

### 5.6. Vì sao bất biến giúp suy luận?

Khi một giá trị đã được kiểm tra và không bị sửa, các hàm phía sau có thể dựa vào những tính chất ấy mà không phải đoán thành phần khác đã thay đổi dữ liệu lúc nào.

Trong hệ thống có nhiều luồng, dữ liệu thật sự bất biến cũng giảm nguy cơ **tranh chấp do ghi cùng đối tượng**. Nhưng nếu tác vụ còn thao tác tài nguyên chia sẻ như file, mạng hoặc DB, tính bất biến của một đối tượng **không tự khiến toàn bộ hệ thống an toàn đồng thời**.

## 6. Tạo trạng thái mới thay vì thay đổi trạng thái cũ

Ví dụ một bản ghi đầu sách với số bản còn có thể mượn:

```python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class BookStock:
    book_id: str
    available: int


def reserve_one(stock: BookStock) -> BookStock:
    if stock.available <= 0:
        raise ValueError("Không còn bản khả dụng")
    return replace(stock, available=stock.available - 1)


before = BookStock("BK-127", 3)
after = reserve_one(before)

assert before.available == 3
assert after.available == 2
assert before is not after
```

Hàm `reserve_one` trả về **bản ghi mới** mà không sửa `before`. Điều này có ích khi cần:

- So sánh trạng thái trước/sau.
- Kiểm thử tiền điều kiện và hậu điều kiện.
- Hoàn tác hoặc lưu lịch sử phiên bản.
- Tách quy tắc tính toán khỏi thao tác ghi cơ sở dữ liệu.

Nhưng có ba giới hạn quan trọng:

1. Dữ liệu `BookStock` chỉ là **ảnh chụp** tại một thời điểm. Hai request cùng lấy `available=1` vẫn có thể cùng tính ra `0`. Cần giao dịch/ràng buộc khi ghi để tránh mượn trùng.
2. `replace` tạo instance mới; nếu có trường chứa đối tượng mutable thì các trường ấy có thể được chia sẻ qua tham chiếu.
3. Tạo nhiều bản sao đối tượng có chi phí bộ nhớ/cấp phát; với dữ liệu lớn phải chọn cấu trúc phù hợp.

### 6.1. Một mô hình chuyển trạng thái thuần

Ta có thể xem hàm:

\[
f:S\times A\longrightarrow S'
\]

trong đó \(S\) là trạng thái, \(A\) là hành động và \(S'\) là trạng thái mới, chẳng hạn:

\[
\operatorname{reserveOne}(\operatorname{Stock}(3))
=\operatorname{Stock}(2).
\]

Ý tưởng không đồng nghĩa hệ thống đã **ghi bền vững** trạng thái mới. Hàm thuần mô tả **quy tắc chuyển trạng thái**; thao tác lưu trữ và đồng bộ trạng thái thuộc tầng khác.

## 7. Hàm bậc cao: truyền hàm như một giá trị

Một **hàm bậc cao** (*higher-order function*) nhận hàm làm đối số, trả một hàm, hoặc cả hai.

### 7.1. Truyền quy tắc biến đổi vào một hàm

```python
from collections.abc import Callable, Iterable
from typing import TypeVar

T = TypeVar("T")
U = TypeVar("U")


def transform(
    values: Iterable[T],
    f: Callable[[T], U],
) -> list[U]:
    return [f(value) for value in values]


def double(x: int) -> int:
    return x * 2


assert transform((1, 2, 3), double) == [2, 4, 6]
```

`transform` không biết cụ thể “tăng hai lần” nghĩa là gì; nó áp dụng một phép biến đổi được cung cấp như giá trị. Khi `f` thuần, thao tác có thể dễ suy luận từ quan hệ đầu vào–đầu ra.

### 7.2. Hàm tạo ra hàm

```python
from collections.abc import Callable


def add_by(amount: int) -> Callable[[int], int]:
    def add(x: int) -> int:
        return x + amount
    return add


add_five = add_by(5)
assert add_five(10) == 15
assert add_by(2)(10) == 12
```

Hàm `add_by` trả một **closure** tham chiếu `amount` từ phạm vi định nghĩa. Với số nguyên bất biến và không có trạng thái ngoài, phép biến đổi kết quả có thể được dùng như hàm thuần.

### 7.3. Hàm bậc cao không tự làm mọi thứ thuần

```python
log: list[int] = []


def record(x: int) -> int:
    log.append(x)
    return x * 2


result = transform((1, 2, 3), record)
assert result == [2, 4, 6]
assert log == [1, 2, 3]
```

`transform` nhận một hàm có tác dụng phụ nên lời gọi **cũng tạo tác dụng phụ**, dù `transform` không trực tiếp gọi API hay sửa biến global. Muốn phân tích độ thuần của một pipeline, phải xét **cả các hàm được truyền vào**.

## 8. `map`, `filter`, comprehension: các phép biến đổi thường gặp

Với một dãy số lượng:

```python
counts = [0, 3, -1, 4, 0, 2]
```

Ta có thể diễn đạt:

- **`filter`:** giữ phần tử thỏa điều kiện.
- **`map`:** biến đổi từng phần tử.
- **`reduce`/fold:** kết hợp nhiều phần tử thành một giá trị tích lũy.

### 8.1. Lọc bằng `filter` hoặc comprehension

```python
counts = [0, 3, -1, 4, 0, 2]

positive = list(filter(lambda n: n > 0, counts))
positive_again = [n for n in counts if n > 0]

assert positive == [3, 4, 2]
assert positive_again == positive
assert counts == [0, 3, -1, 4, 0, 2]
```

Hai cách đều tạo kết quả chứa những số dương. Trong Python, comprehension thường dễ đọc với biểu thức ngắn; `filter` có ích khi đã có một hàm vị từ đặt tên riêng.

### 8.2. Ánh xạ bằng `map` hoặc comprehension

```python
positive = [3, 4, 2]

doubled = list(map(lambda n: n * 2, positive))
doubled_again = [n * 2 for n in positive]

assert doubled == [6, 8, 4]
assert doubled_again == doubled
```

`map` giữ thứ tự tương ứng của các phần tử trong đầu vào được duyệt. Nó **không tự làm tăng tốc nhờ chạy song song** trong Python. Gọi `map` không đồng nghĩa “MapReduce phân tán”.

### 8.3. Pipeline lọc rồi ánh xạ

```python
counts = [0, 3, -1, 4, 0, 2]
result = [n * 2 for n in counts if n > 0]

assert result == [6, 8, 4]
```

Viết một comprehension tránh tạo list trung gian ở giữa nếu chỉ cần kết quả cuối. Nhưng với pipeline dài, đặt tên cho các bước có thể giúp kiểm chứng ý nghĩa và debug tốt hơn.

### 8.4. Dữ liệu có thứ tự và vấn đề thay đổi vị trí

`map` thông thường giữ số lượng và thứ tự phần tử đầu ra tương ứng; `filter` có thể **giảm số phần tử**. Điều này quan trọng nếu bản ghi có quan hệ với chỉ số ban đầu. Khi cần nối kết quả về lại nguồn, nên dùng **định danh ổn định** thay vì coi vị trí sau lọc vẫn là vị trí cũ.

### 8.5. Không nên che mất lỗi dữ liệu bằng lọc tùy tiện

Nếu `-1` đại diện cho giá trị tồn kho **không hợp lệ**, việc lọc `n > 0` có thể âm thầm bỏ dữ liệu lỗi. Cần phân biệt:

- “Lọc ra các đầu sách **còn bản khả dụng**” là một yêu cầu truy vấn.
- “Bỏ tất cả bản ghi tồn kho âm mà không báo lỗi” có thể che giấu sai phạm bất biến.

Một pipeline đúng cần có bước **xác thực dữ liệu** thích hợp trước khi lấy những bản ghi được phép xử lý.

## 9. Fold/reduce: gom dãy thành một kết quả

Phép **fold** xử lý dãy theo một quy tắc tích lũy. Với một hàm kết hợp `combine(acc, x)` và giá trị khởi tạo `initial`:

\[
acc_0=initial,\qquad
acc_{i+1}=\operatorname{combine}(acc_i,x_i).
\]

Kết quả sau \(n\) phần tử là \(acc_n\).

### 9.1. Tổng và `reduce`

```python
from functools import reduce

values = [3, 4, 2]
total = reduce(lambda acc, x: acc + x, values, 0)

assert total == 9
assert sum(values) == 9
```

Với phép cộng số nguyên, `sum` thường ngắn gọn và phù hợp hơn `reduce`. Mục tiêu dùng `reduce` ở đây là thấy **mô hình tích lũy**, có thể áp dụng cho nhiều loại kết quả.

### 9.2. Giá trị khởi tạo là một phần của đặc tả

```python
assert reduce(lambda acc, x: acc + x, [], 0) == 0
assert reduce(lambda acc, x: acc * x, [], 1) == 1
```

Tổng của dãy rỗng thường có giá trị đơn vị 0; tích của dãy rỗng có giá trị đơn vị 1. Nếu không truyền initial cho `reduce` trên dãy rỗng, Python phát sinh `TypeError` vì không có phần tử đầu để bắt đầu tích lũy.

### 9.3. Không phải mọi phép gộp đều giao hoán hoặc kết hợp

Với phép trừ:

\[
(10-3)-2=5,\qquad 10-(3-2)=9.
\]

Vì vậy thay đổi dấu ngoặc hoặc thứ tự của phép trừ có thể thay đổi kết quả. Những phép fold **phụ thuộc thứ tự** không được tùy tiện chia nhỏ, sắp xếp lại hay tính song song.

Ngay cả phép cộng số thực cũng không kết hợp chính xác tuyệt đối do làm tròn:

```python
a, b, c = 1e16, -1e16, 1.0
assert (a + b) + c == 1.0
assert a + (b + c) == 0.0
```

### 9.4. Khi nào có thể gộp song song?

Nếu phép toán có **tính kết hợp** và **phần tử đơn vị** phù hợp, ta thường có cấu trúc đại số thuận tiện để chia dữ liệu thành nhiều khối rồi gộp kết quả. Đây là ý tưởng liên quan tới *monoid*.

Ví dụ nối các danh sách **theo đúng thứ tự**:

\[
(A+B)+C=A+(B+C)
\]

theo phép nối dãy, với dãy rỗng làm phần tử đơn vị. Nối dãy không **giao hoán**: `A+B` thường khác `B+A`, nên vẫn phải bảo toàn thứ tự các khối.

Lưu ý tính kết hợp nói về **giá trị kết quả**, không đảm bảo các cách cài đặt có cùng chi phí cấp phát/sao chép.

## 10. Hợp thành hàm: từ bước nhỏ đến quy trình lớn

Cho hai hàm:

\[
g:A\to B,\qquad f:B\to C,
\]

ta có thể **hợp thành**:

\[
(f\circ g)(x)=f(g(x)).
\]

Điều kiện quan trọng là **đầu ra của \(g\)** phải phù hợp với **đầu vào của \(f\)**.

### 10.1. Ví dụ đơn giản

```python
def tang_hai(x: int) -> int:
    return x + 2


def binh_phuong(x: int) -> int:
    return x * x


assert binh_phuong(tang_hai(3)) == 25
assert tang_hai(binh_phuong(3)) == 11
```

**Thứ tự hợp thành quan trọng.** Nói chung \(f\circ g\neq g\circ f\). Phép biến đổi “tăng 2 rồi bình phương” khác “bình phương rồi tăng 2”.

### 10.2. Tạo hàm hợp thành

```python
from collections.abc import Callable
from typing import TypeVar

A = TypeVar("A")
B = TypeVar("B")
C = TypeVar("C")


def compose(
    f: Callable[[B], C],
    g: Callable[[A], B],
) -> Callable[[A], C]:
    def combined(x: A) -> C:
        return f(g(x))
    return combined


def tang_hai(x: int) -> int:
    return x + 2


def binh_phuong(x: int) -> int:
    return x * x


tang_roi_binh_phuong = compose(binh_phuong, tang_hai)
assert tang_roi_binh_phuong(3) == 25
```

Hàm `compose` là một **hàm bậc cao**. Các biến kiểu `A`, `B`, `C` diễn đạt quan hệ giữa những bước trong công cụ kiểm tra kiểu Python. Chú thích kiểu Python **không tự kiểm tra toàn bộ quan hệ ấy tại runtime**; cần checker nếu muốn chẩn đoán tĩnh.

### 10.3. Một cách đọc theo thứ tự trái–phải

Với các pipeline dữ liệu, nhiều người thích đọc:

```text
raw
  -> normalize
  -> validate
  -> transform
  -> summarize
```

Trong Python, có thể viết bằng tên trung gian:

```python
def chuan_hoa(ma: str) -> str:
    return ma.strip().upper()


def co_tien_to_bk(ma: str) -> bool:
    return ma.startswith("BK-")


raw = "  bk-127  "
normalized = chuan_hoa(raw)
valid = co_tien_to_bk(normalized)

assert normalized == "BK-127"
assert valid is True
```

Tên trung gian không làm phép biến đổi bớt “hàm”. Ngược lại, chúng giúp debug khi pipeline dài và tạo chỗ để kiểm tra **hậu điều kiện của mỗi bước**.

### 10.4. Khớp kiểu chưa đủ: phải khớp ý nghĩa

Hai bước đều có kiểu `str -> str` vẫn có thể không hợp thành hợp lệ về nghiệp vụ. Ví dụ:

- Một hàm trả mã ISBN dưới dạng chuỗi.
- Hàm khác nhận chuỗi nhưng hiểu đó là ID người dùng.

Kiểu `str` phù hợp nhưng **ngữ nghĩa định danh** không phù hợp. Trong hệ thống lớn, có thể dùng kiểu bọc `BookId`/`UserId` và kiểm tra điều kiện trước–sau để tránh ghép nhầm hai bước.

### 10.5. Hợp thành có thể tăng khả năng thay thế

Nếu bước chuẩn hóa ID thay đổi, nhưng vẫn bảo toàn hợp đồng đầu ra, những bước sau không cần biết chi tiết cài đặt:

```python
def normalize_book_id(raw: str) -> str:
    return raw.strip().upper()


def is_book_id(value: str) -> bool:
    return value.startswith("BK-") and len(value) > 3
```

Từng hàm nhỏ dễ được kiểm thử; tuy nhiên việc hợp thành phải kiểm tra toàn bộ pipeline trên **dữ liệu thật**, nhất là khi chính sách chuẩn hóa có thể làm hai mã khác nhau trở thành một mã.

## 11. Biến đổi dữ liệu có cấu trúc, không chỉ các con số

Để minh họa phong cách hàm trong nghiệp vụ, ta định nghĩa bản ghi đầu sách:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Book:
    book_id: str
    title: str
    category: str
    available: int
    unit_price_vnd: int


catalog: tuple[Book, ...] = (
    Book("BK-101", "Tư duy tính toán", "CS", 3, 100_000),
    Book("BK-102", "Lịch sử toán học", "MATH", 0, 150_000),
    Book("BK-103", "Cấu trúc dữ liệu", "CS", 2, 120_000),
)
```

Hàm lọc:

```python
def books_available(books: tuple[Book, ...]) -> tuple[Book, ...]:
    return tuple(book for book in books if book.available > 0)


assert tuple(
    book.book_id for book in books_available(catalog)
) == ("BK-101", "BK-103")
```

Hàm chuyển đổi:

```python
def to_display(book: Book) -> str:
    return f"{book.title} ({book.available} bản)"


visible = tuple(to_display(book) for book in books_available(catalog))
assert visible == (
    "Tư duy tính toán (3 bản)",
    "Cấu trúc dữ liệu (2 bản)",
)
```

Hàm tổng hợp:

```python
def total_available(books: tuple[Book, ...]) -> int:
    return sum(book.available for book in books)


assert total_available(catalog) == 5
```

Mỗi hàm diễn đạt **một phép biến đổi** và không sửa `catalog`. Điều này làm kết quả dễ dự đoán và kiểm thử, nhưng không có nghĩa rằng `catalog` tự động là dữ liệu hợp lệ: nếu có `available=-2`, hàm tổng hợp vẫn cộng -2. Quy tắc xác thực là một bước riêng cần được thực hiện tại ranh giới dữ liệu.

### 11.1. Biểu diễn kết quả bằng record thay vì tuple thiếu ngữ nghĩa

Để truyền kết quả qua nhiều bước, một cấu trúc có tên trường có thể rõ hơn một tuple dài:

```python
@dataclass(frozen=True)
class CatalogSummary:
    available_titles: int
    available_copies: int


def summarize(books: tuple[Book, ...]) -> CatalogSummary:
    available = books_available(books)
    return CatalogSummary(
        available_titles=len(available),
        available_copies=total_available(available),
    )


assert summarize(catalog) == CatalogSummary(2, 5)
```

Lớp `CatalogSummary` là một **kiểu dữ liệu cho kết quả**, không mâu thuẫn với phong cách hàm. **Lập trình hàm không cấm định nghĩa class hoặc kiểu bản ghi**; điều quan trọng là ai được thay đổi trạng thái và các phép biến đổi có phụ thuộc ngầm hay không.

### 11.2. Tiền điều kiện và hậu điều kiện

Hàm `summarize` có thể được đặc tả:

- Tiền điều kiện: tất cả bản ghi có `available >= 0` và danh tính đầu sách hợp lệ.
- Hậu điều kiện: `available_titles` bằng số bản ghi có `available > 0`; `available_copies` bằng tổng `available` của các bản ghi ấy.
- Tính bất biến: dữ liệu đầu vào không thay đổi.

Định nghĩa rõ điều kiện giúp xây kiểm thử và xác định đâu là **bước xác thực** phải thực hiện trước khi cho phép ghi dữ liệu.

## 12. Lười (*lazy*) và tính ngay (*eager*)

Trong Python, `map` và `filter` trả về iterator; generator expression cũng tạo iterator. Chúng có thể **chưa thực hiện phép biến đổi ngay** khi được tạo.

### 12.1. Khi nào hàm được gọi?

```python
events: list[int] = []


def double_and_log(x: int) -> int:
    events.append(x)
    return x * 2


iterator = map(double_and_log, [1, 2, 3])
assert events == []           # Chưa tiêu thụ iterator.

first = next(iterator)
assert first == 2
assert events == [1]

rest = list(iterator)
assert rest == [4, 6]
assert events == [1, 2, 3]
```

Ví dụ dùng một hàm có tác dụng phụ để **quan sát thời điểm** biến đổi. Trong pipeline mong muốn thuần, hàm truyền vào `map` nên không phụ thuộc log hay trạng thái global như vậy.

### 12.2. Một iterator có thể chỉ đi qua một lần

```python
items = (x * 2 for x in (1, 2, 3))

assert list(items) == [2, 4, 6]
assert list(items) == []      # Iterator đã bị tiêu thụ.
```

Đừng coi iterator như một danh sách bất biến có thể duyệt đi duyệt lại mãi. Việc tiêu thụ nó **thay đổi trạng thái của iterator**, dù phép toán bên trong có thể là hàm thuần.

### 12.3. Đầu vào mutable có thể đổi trước lúc tiêu thụ

```python
numbers = [1, 2]
result = map(lambda x: x * 2, numbers)

numbers.append(3)
assert list(result) == [2, 4, 6]
```

Iterator chưa xử lý list lúc được tạo. Sau đó list được thêm phần tử trước khi tiêu thụ, nên kết quả phản ánh nội dung tại lúc duyệt trong ví dụ này. Hành vi cụ thể khi **thay đổi container trong lúc đang duyệt** phụ thuộc kiểu container và thường không nên dựa vào nếu chưa có hợp đồng rõ.

Nếu cần một **ảnh chụp ổn định**, có thể tạo tuple từ dữ liệu đầu vào trước khi lập iterator:

```python
numbers = [1, 2]
snapshot = tuple(numbers)
result = (x * 2 for x in snapshot)
numbers.append(3)

assert list(result) == [2, 4]
```

### 12.4. Lazy giúp gì và gây khó gì?

Lợi ích:

- Không cần giữ toàn bộ kết quả trung gian trong bộ nhớ.
- Có thể **dừng sớm** khi đã tìm được phần tử cần thiết.
- Có thể xử lý dữ liệu lớn theo luồng.

Đánh đổi:

- Thời điểm lỗi và tác dụng phụ xảy ra **khi tiêu thụ**, không phải khi định nghĩa pipeline.
- Iterator có thể bị tiêu thụ chỉ một lần.
- Tài nguyên như file/socket có thể phải giữ mở trong suốt quá trình duyệt.
- Việc debug nhiều tầng iterator đôi khi khó hơn các bước đã tính sẵn.

### 12.5. `any` và dừng sớm

```python
def contains_negative(numbers: tuple[int, ...]) -> bool:
    return any(x < 0 for x in numbers)


assert contains_negative((2, 5, -1, 9)) is True
assert contains_negative((2, 5, 9)) is False
```

`any` dừng khi gặp một giá trị truthy. Nếu điều kiện có tác dụng phụ, những phần tử sau có thể **không được xử lý**. Vì vậy hãy dùng các hàm duyệt dừng sớm khi mục tiêu là **xác định một điều kiện**, không phải “bắt buộc chạy một hành động cho mọi phần tử”.

## 13. Hàm thuần và xử lý lỗi: đừng giấu thất bại

Một pipeline dữ liệu thực tế phải phân biệt **giá trị hợp lệ** với **dữ liệu không phù hợp**. Không nên âm thầm lọc bỏ lỗi rồi coi kết quả là đầy đủ.

### 13.1. Hàm xác thực như phép biến đổi có hợp đồng

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ValidQuantity:
    value: int


def validate_quantity(raw: object) -> ValidQuantity:
    if type(raw) is not int:
        raise TypeError("Số lượng phải là số nguyên, không phải bool/chuỗi")
    if not 1 <= raw <= 5:
        raise ValueError("Số lượng phải nằm trong [1,5]")
    return ValidQuantity(raw)


assert validate_quantity(3) == ValidQuantity(3)
```

Hàm chỉ tính từ đầu vào và không sửa trạng thái ngoài. Trong một số cách diễn giải, **ném ngoại lệ** được coi là hiệu ứng điều khiển luồng cần mô hình hóa riêng; dù không sửa trạng thái, nó không còn là một **hàm tổng** trả giá trị bình thường với mọi đầu vào. Nếu muốn hợp thành lỗi như dữ liệu, có thể trả một kiểu kết quả tường minh.

### 13.2. Mô hình hóa thành công/thất bại như giá trị

```python
from dataclasses import dataclass
from typing import TypeAlias


@dataclass(frozen=True)
class Ok:
    quantity: int


@dataclass(frozen=True)
class Err:
    message: str


QuantityResult: TypeAlias = Ok | Err


def parse_quantity(raw: object) -> QuantityResult:
    if type(raw) is not int:
        return Err("quantity phải là int")
    if not 1 <= raw <= 5:
        return Err("quantity nằm ngoài [1,5]")
    return Ok(raw)


assert parse_quantity(3) == Ok(3)
assert parse_quantity("3") == Err("quantity phải là int")
assert parse_quantity(0) == Err("quantity nằm ngoài [1,5]")
```

Ở đây `parse_quantity` biểu diễn **một kết quả có hai nhánh**, thay vì truyền dữ liệu lỗi xuống bước sau rồi để phép toán bất ngờ thất bại.

### 13.3. Chỉ đi tiếp nếu bước trước thành công

```python
def double_checked(raw: object) -> QuantityResult:
    result = parse_quantity(raw)
    if isinstance(result, Err):
        return result
    return Ok(result.quantity * 2)


assert double_checked(3) == Ok(6)
assert double_checked("3") == Err("quantity phải là int")
```

Ý tưởng này thường xuất hiện dưới dạng **Result/Either** trong những thư viện hoặc ngôn ngữ lập trình hàm. Có thể tạo các toán tử `map`, `bind/flatMap` để hợp thành những bước chỉ chạy khi bước trước đã thành công.

**Chú ý:** kiểu trả `Ok/Err` không thay thế tự động việc kiểm tra quyền, tồn kho hoặc giao dịch DB. Nó làm **luồng thất bại tường minh** hơn trong phần tính toán.

### 13.4. Phải xác định ngữ nghĩa của lỗi

Một lỗi có thể thuộc các nhóm:

- Dữ liệu đầu vào không đúng hợp đồng.
- Trạng thái nghiệp vụ không cho phép.
- Lỗi I/O hoặc dịch vụ ngoài tạm thời.
- Bug trong mã nguồn.

Không nên bắt mọi `Exception` rồi chuyển thành `Err("Có lỗi")` như nhau, vì sẽ che giấu bug và làm khó việc thử lại. Những hiệu ứng bên ngoài có thể cần chính sách retry, rollback hoặc báo lỗi riêng.

## 14. Functional core, imperative shell: kiến trúc hòa giải với thế giới thực

Mô hình **functional core / imperative shell** chia chương trình thành:

- **Functional core:** phần lõi thực hiện các phép tính quy tắc nghiệp vụ từ dữ liệu đầu vào và trả giá trị; cố gắng giữ hàm thuần.
- **Imperative shell:** phần vỏ tương tác với HTTP, thời gian, ngẫu nhiên, file, database, log và tài nguyên khác; đưa dữ liệu đã đọc vào lõi, rồi thực thi các kết quả/ý định ghi cần thiết.

```mermaid
flowchart LR
    A["HTTP / file / database"] --> B["Shell: đọc, xác thực, cấp dữ liệu"]
    B --> C["Core: hàm thuần tính kết quả"]
    C --> D["Shell: giao dịch, ghi, phản hồi"]
    D --> E["Hệ thống bên ngoài"]
```

### 14.1. Ví dụ kiểm tra một lượt mượn

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class BorrowDecision:
    allowed: bool
    reason: str
    remaining: int


def decide_borrow(
    available: int,
    quantity: int,
    user_active: bool,
) -> BorrowDecision:
    if available < 0 or quantity <= 0:
        return BorrowDecision(False, "Dữ liệu không hợp lệ", available)
    if not user_active:
        return BorrowDecision(False, "Tài khoản bị khóa", available)
    if quantity > available:
        return BorrowDecision(False, "Không đủ bản sách", available)
    return BorrowDecision(True, "Được phép", available - quantity)


assert decide_borrow(3, 2, True) == BorrowDecision(True, "Được phép", 1)
assert decide_borrow(1, 2, True).allowed is False
```

Hàm lõi **không đọc cơ sở dữ liệu** và không tạo phiếu mượn thật. Nó nhận ảnh chụp trạng thái và trả quyết định dự kiến.

### 14.2. Vỏ thực hiện những bước có tác dụng phụ

Pseudocode:

```text
BEGIN TRANSACTION
    Đọc số bản khả dụng và trạng thái người dùng
    decision = decide_borrow(available, quantity, user_active)
    Nếu decision.allowed == false:
        ROLLBACK / trả lỗi nghiệp vụ
    Nếu được phép:
        Thực hiện cập nhật có điều kiện và bảo vệ bất biến
        Tạo phiếu mượn trong cùng giao dịch
        COMMIT
END
```

**Điểm quan trọng:** quyết định thuần dựa trên **ảnh chụp** không đủ để ngăn hai request cùng mượn bản cuối. Khi shell ghi, cơ sở dữ liệu vẫn phải giữ ràng buộc và phối hợp giao dịch phù hợp. Thiết kế đúng là **tính toán rõ ràng + bảo vệ cập nhật**, không phải chỉ tính xong rồi ghi tùy ý.

### 14.3. Vì sao tách như vậy giúp kiểm thử?

Ta có thể kiểm tra `decide_borrow` với những đầu vào cố định mà **không cần DB**, không có thông tin đăng nhập và không chờ mạng. Phần shell được kiểm thử tích hợp cho các tình huống transaction, lỗi kết nối, race và rollback.

Nếu mã trộn đọc DB, gửi email và tính phí trong một hàm lớn, unit test thường phải tạo quá nhiều tài nguyên giả hoặc phụ thuộc trạng thái môi trường.

### 14.4. Lõi thuần vẫn có thể là module hoặc class

“Functional core” không bắt buộc phải là một tệp chỉ có hàm top-level. Nó có thể chứa class bất biến, mô hình trạng thái và các phép chuyển trạng thái. Điều quan trọng là **hành vi quan sát được của phép tính cốt lõi không phụ thuộc trạng thái ẩn**.

## 15. Thời gian, ngẫu nhiên và phụ thuộc ngoài như tham số

Một lỗi phổ biến là trộn nguồn không xác định vào chính hàm tính quy tắc.

### 15.1. Thời gian

Không thuần:

```python
from datetime import datetime, timezone


def overdue_hidden(due_at: datetime) -> bool:
    return datetime.now(timezone.utc) > due_at
```

Tách ra:

```python
from datetime import datetime, timezone


def is_overdue(due_at: datetime, now: datetime) -> bool:
    if due_at.tzinfo is None or now.tzinfo is None:
        raise ValueError("Thời gian phải có thông tin múi giờ")
    return now > due_at


due = datetime(2026, 11, 29, 9, tzinfo=timezone.utc)
now = datetime(2026, 11, 29, 10, tzinfo=timezone.utc)
assert is_overdue(due, now) is True
```

Shell đọc đồng hồ một lần, rồi truyền `now` vào các phép tính. Điều này giúp mọi bước dùng **cùng một mốc thời gian**, thuận tiện cho test và tránh một quy trình dài tự đọc đồng hồ ở những thời điểm khác nhau không chủ đích.

### 15.2. Ngẫu nhiên

Nếu một hàm ngầm gọi `random`, cùng đầu vào có thể tạo kết quả khác mỗi lần. Có thể tách:

```python
def choose_index(length: int, random_index: int) -> int:
    if length <= 0:
        raise ValueError("Danh sách rỗng")
    if not 0 <= random_index < length:
        raise ValueError("Chỉ số ngoài phạm vi")
    return random_index
```

Shell hoặc một thành phần chuyên biệt sinh số ngẫu nhiên, còn hàm lõi **kiểm tra và dùng giá trị đã có**. Trong hệ thống bảo mật cần bộ sinh ngẫu nhiên có đặc tính bảo mật phù hợp; tách phụ thuộc không có nghĩa được thay bằng số ngẫu nhiên dự đoán được.

### 15.3. Cấu hình và phiên bản chính sách

Một hàm tính phí nên nhận **biểu phí đã được xác định** thay vì ngầm đọc biến global mutable. Nếu biểu phí thay đổi, cùng một giao dịch lịch sử có thể cần giữ phiên bản chính sách đã áp dụng để tái hiện quyết định đúng.

Ví dụ:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class PricingPolicy:
    daily_fee_vnd: int
    maximum_fee_vnd: int


def fine_vnd(overdue_days: int, policy: PricingPolicy) -> int:
    if overdue_days < 0:
        raise ValueError("Số ngày quá hạn không được âm")
    if policy.daily_fee_vnd < 0 or policy.maximum_fee_vnd < 0:
        raise ValueError("Biểu phí không hợp lệ")
    return min(overdue_days * policy.daily_fee_vnd, policy.maximum_fee_vnd)


policy = PricingPolicy(2000, 20_000)
assert fine_vnd(3, policy) == 6000
assert fine_vnd(20, policy) == 20_000
```

Khi cần thay biểu phí, đổi **giá trị đầu vào** chính sách; không làm hàm `fine_vnd` phải tự đọc trạng thái ẩn.

## 16. Memoization và cache: chỉ an toàn khi hiểu đầu vào

**Memoization** lưu kết quả của những lời gọi đã tính để tránh tính lại khi gặp cùng đầu vào.

### 16.1. Ví dụ Fibonacci

```python
from functools import lru_cache


@lru_cache(maxsize=None)
def fibonacci(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    if n < 2:
        return n
    return fibonacci(n - 1) + fibonacci(n - 2)


assert fibonacci(10) == 55
assert fibonacci(20) == 6765
```

Đệ quy Fibonacci đơn giản không cache tính lặp lại rất nhiều bài toán con; cache giúp mỗi `fibonacci(k)` được tính ít lần hơn, đổi lại tốn bộ nhớ. Đây là ví dụ hữu ích về **hàm cho kết quả xác định theo đầu vào**.

### 16.2. Cache một hàm phụ thuộc thời gian có thể sai

```python
from functools import lru_cache
from datetime import datetime, timezone


@lru_cache(maxsize=None)
def current_year_cached() -> int:
    return datetime.now(timezone.utc).year
```

Hàm không nhận tham số nhưng phụ thuộc đồng hồ. Cache có thể giữ kết quả quá lâu và **không tự cập nhật** khi năm thay đổi. Một cách rõ hơn là truyền thời điểm đã chọn vào hàm tính `year` hoặc xác định chính sách hết hạn cache ở tầng ngoài.

### 16.3. Đầu vào mutable và bộ nhớ đệm

`lru_cache` cần khóa có thể băm theo yêu cầu của API. Một list không hashable theo mặc định, và việc một đối tượng có thể bị thay đổi trong khi dùng làm khóa có thể phá các giả định của cấu trúc băm.

Không nên cố ép toàn bộ cấu trúc mutable thành khóa cache mà chưa hiểu vòng đời và quan hệ bằng nhau. Có thể dùng một biểu diễn bất biến của **giá trị** như tuple chứa các phần tử hashable phù hợp.

### 16.4. Cache là một dạng trạng thái nằm ở rìa

Một hàm tính toán có thể thuần **về kết quả**, nhưng wrapper cache nội bộ có lưu trạng thái về mặt triển khai. Điều này không nhất thiết phá tính thay thế tương đương nếu trạng thái cache chỉ ảnh hưởng hiệu năng, không ảnh hưởng kết quả/hành vi quan sát được.

Tuy vậy, cache có thể ảnh hưởng:

- Bộ nhớ và giới hạn lưu giữ.
- Thời điểm lỗi xảy ra nếu kết quả được giữ.
- Việc ghi log/đếm số lần tính.
- Dữ liệu nhạy cảm còn tồn tại bao lâu.

Trong thiết kế hệ thống, hãy tách **ngữ nghĩa hàm thuần** với **chính sách tối ưu và lưu trữ kết quả**.

## 17. Dữ liệu bất biến, cấu trúc bền vững và chia sẻ cấu trúc

Nếu mỗi lần cập nhật phải sao chép một cấu trúc rất lớn, bất biến có thể tốn thời gian và bộ nhớ. Các ngôn ngữ/thư viện thiên về lập trình hàm thường dùng **cấu trúc dữ liệu bền vững** (*persistent data structures*) để giảm chi phí.

**Persistent** ở đây có nghĩa là sau khi “cập nhật”, những **phiên bản cũ vẫn còn dùng được**. Thuật ngữ không đồng nghĩa “ghi bền vững xuống ổ đĩa” của cơ sở dữ liệu.

### 17.1. Cách tạo bản sao toàn bộ

```python
def replace_at(
    items: tuple[int, ...],
    index: int,
    value: int,
) -> tuple[int, ...]:
    if not 0 <= index < len(items):
        raise IndexError("Chỉ số ngoài phạm vi")
    return items[:index] + (value,) + items[index + 1:]


old = (10, 20, 30, 40)
new = replace_at(old, 2, 99)

assert old == (10, 20, 30, 40)
assert new == (10, 20, 99, 40)
```

Với tuple có \(n\) phần tử, cách này phải tạo một tuple mới chứa khoảng \(n\) tham chiếu, nên chi phí thường \(O(n)\) thời gian và bộ nhớ cho cấu trúc kết quả.

### 17.2. Chia sẻ cấu trúc thay vì sao chép mọi nút

Ví dụ một **danh sách liên kết đơn bất biến** có thể được mở rộng ở đầu bằng nút mới trỏ tới phiên bản cũ:

```text
old -> [B] -> [C] -> None
        ^
        |
new -> [A] --+
```

Hai phiên bản cùng dùng chung đoạn đuôi `[B] -> [C]`. Vì các nút cũ **không bị sửa**, việc chia sẻ không làm phiên bản cũ đổi nội dung.

Một minh họa nhỏ trong Python:

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class Cons(Generic[T]):
    value: T
    tail: Cons[T] | None = None


old = Cons("B", Cons("C"))
new = Cons("A", old)

assert old.value == "B"
assert new.tail is old
```

Với danh sách đơn kiểu này, **thêm vào đầu** chỉ tạo một nút và dùng lại đuôi, nên có thể \(O(1)\) trong mô hình số thao tác cấp phát nút hằng số.

### 17.3. Cấu trúc cây bền vững

Nhiều cấu trúc cây hoặc vector bền vững có thể tạo **những nút mới dọc đường đi tới vị trí thay đổi**, chia sẻ các nhánh còn lại. Nếu cây cân bằng và mỗi nút có số nhánh phù hợp, một cập nhật có thể cần \(O(\log n)\) nút mới thay vì sao chép cả \(n\) phần tử.

```text
Phiên bản 1:                 Phiên bản 2:
           Root1                        Root2*
          /     \                       /     \
        Left    Right                 Left   Right*
               /    \                       /    \
             R1      R2                   R1     R2*

Nút Left và R1 được chia sẻ; các nút có dấu * là bản mới.
```

Độ phức tạp thực tế phụ thuộc cấu trúc cụ thể, độ cao cây và thao tác; không phải mọi container “immutable” tự động đạt \(O(\log n)\).

### 17.4. Chia sẻ cấu trúc cần phần được chia sẻ bất biến

Nếu một nhánh được **cả hai phiên bản** tham chiếu mà một phía được phép sửa tại chỗ, phiên bản cũ có thể thay đổi ngoài ý muốn. Vì vậy nguyên tắc chia sẻ cấu trúc hiệu quả phụ thuộc vào việc những nút chung **không bị sửa sau khi xuất bản**.

Điều này liên hệ với **aliasing** trong lập trình nói chung: chia sẻ tham chiếu an toàn hơn khi những đối tượng được chia sẻ không cho phép thay đổi.

## 18. Đệ quy, fold và vòng lặp: quan hệ nhưng không đồng nhất

Lập trình hàm thường được giới thiệu cùng **đệ quy**, bởi một bài toán có thể được mô tả bằng kết quả của bài toán nhỏ hơn. Tuy nhiên, **một hàm thuần không bắt buộc phải đệ quy**.

### 18.1. Tính tổng bằng đệ quy

```python
def sum_recursive(values: tuple[int, ...]) -> int:
    if not values:
        return 0
    return values[0] + sum_recursive(values[1:])


assert sum_recursive((1, 2, 3)) == 6
```

Hàm dễ đọc về mặt định nghĩa, nhưng cách cài này tạo tuple lát cắt `values[1:]` ở mỗi bước, dẫn đến tổng chi phí sao chép khoảng \(O(n^2)\) phần tử, cùng với chi phí đệ quy và bộ nhớ ngăn xếp. Với dãy dài, nó có thể gặp giới hạn đệ quy của Python.

### 18.2. Đệ quy dùng chỉ số tránh sao chép lát cắt

```python
def sum_recursive_index(values: tuple[int, ...]) -> int:
    def go(i: int) -> int:
        if i == len(values):
            return 0
        return values[i] + go(i + 1)

    return go(0)


assert sum_recursive_index((1, 2, 3)) == 6
```

Không tạo bản sao tuple mỗi bước, nên số phép cộng là \(O(n)\), nhưng vẫn có \(O(n)\) mức lời gọi đệ quy trong trường hợp không có tối ưu phù hợp.

### 18.3. Vòng lặp trong hàm thuần

```python
def sum_iterative(values: tuple[int, ...]) -> int:
    total = 0
    for value in values:
        total += value
    return total


assert sum_iterative((1, 2, 3)) == 6
```

Hàm dùng biến local `total` nhưng không sửa đối tượng ngoài và trả kết quả dựa trên đầu vào. Nó có thời gian \(O(n)\) và bộ nhớ phụ trợ \(O(1)\) trong mô hình cộng số nguyên chi phí hằng. Với số nguyên có độ rộng tùy ý, chi phí số học còn phụ thuộc độ dài biểu diễn số.

**Python không cam kết tối ưu hóa đệ quy đuôi** (*tail-call optimization*), nên không nên dùng đệ quy rất sâu chỉ vì các ngôn ngữ hàm khác có thể tối ưu trường hợp đó.

### 18.4. Fold là dạng trừu tượng hóa của tích lũy

`sum_iterative` thực hiện một fold cho phép cộng với giá trị đơn vị 0. Khi bài toán có phép gộp đơn giản, dùng `sum`/`any`/`all` hoặc `reduce` có thể làm ý nghĩa rõ hơn tự viết nhiều vòng.

Nhưng khi một vòng lặp phải duy trì nhiều trạng thái hoặc điều kiện dừng phức tạp, mã mệnh lệnh tường minh có thể dễ hiểu và tối ưu hơn cố ép vào một `reduce` với accumulator quá nhiều trường.

## 19. Hiệu năng: biểu thức ngắn không tự động nhanh hơn

Một chương trình viết theo phong cách hàm có thể dễ suy luận, nhưng hiệu năng phụ thuộc **thuật toán và cấu trúc dữ liệu cụ thể**.

### 19.1. Nhiều list trung gian

```python
values = list(range(100_000))

positive = [x for x in values if x > 0]
doubled = [x * 2 for x in positive]
total = sum(doubled)
```

Đoạn trên tạo hai list trung gian `positive` và `doubled`. Với dữ liệu lớn, có thể dùng generator để tránh giữ toàn bộ dãy trung gian:

```python
total_streamed = sum(x * 2 for x in values if x > 0)
assert total_streamed == total
```

Đây là lựa chọn **tiết kiệm bộ nhớ cho giá trị trung gian**, nhưng vẫn giữ list gốc `values` vì nó đã được tạo. Nếu nguồn dữ liệu là luồng có thể duyệt, có thể giảm thêm bộ nhớ bằng cách không tải toàn bộ nguồn vào RAM.

### 19.2. Dừng sớm giúp giảm công việc

```python
def first_large(values, threshold):
    return next((x for x in values if x > threshold), None)


assert first_large((1, 5, 9, 3), 7) == 9
assert first_large((1, 5, 3), 7) is None
```

`next` chỉ tiêu thụ đủ phần tử để tìm giá trị đầu tiên thỏa điều kiện. Cần bảo đảm `None` không phải một giá trị hợp lệ cần phân biệt; nếu có thể, dùng kết quả có nhãn hoặc sentinel riêng.

### 19.3. Nối chuỗi/dãy nhiều lần có thể tốn \(O(n^2)\)

```python
def build_slow(parts: tuple[str, ...]) -> str:
    result = ""
    for part in parts:
        result = result + part
    return result
```

Trong mô hình chung nếu mỗi phép nối tạo lại toàn bộ chuỗi tích lũy, tổng chi phí có thể tăng bậc hai theo số ký tự, đặc biệt khi mỗi phần có kích thước tương tự nhau. Một số runtime có tối ưu đặc thù, nhưng không nên dựa vào điều đó cho mọi trường hợp.

```python
def build_join(parts: tuple[str, ...]) -> str:
    return "".join(parts)


assert build_join(("BK-", "127")) == "BK-127"
```

`join` biểu diễn rõ ý định nối nhiều phần và thường tránh việc tạo quá nhiều chuỗi trung gian.

### 19.4. Đánh đổi bất biến với cập nhật tại chỗ

| Cách cập nhật | Lợi thế | Đánh đổi |
| --- | --- | --- |
| Sửa một list/dict tại chỗ | Có thể ít cấp phát và thao tác hiệu quả. | Dễ gây alias, phụ thuộc thứ tự sửa và lỗi đồng thời. |
| Tạo tuple hoặc dict bản sao | Phiên bản cũ được giữ nguyên nếu các phần tử lồng không bị sửa. | Chi phí sao chép có thể \(O(n)\). |
| Cấu trúc bền vững có chia sẻ | Giữ phiên bản cũ, giảm sao chép ở một số thao tác. | Metadata, thuật toán và thư viện phức tạp hơn. |
| Iterator/generator | Tránh lưu nhiều kết quả trung gian, có thể dừng sớm. | Có trạng thái tiêu thụ, lỗi/tác dụng phụ xảy ra muộn. |

Big O chỉ là một phần quyết định: với dữ liệu nhỏ, chi phí gọi hàm, cấp phát, cache CPU và sự sẵn có của thư viện chuẩn cũng quan trọng. Nên **đo với workload thật** trước khi kết luận phong cách nào nhanh hơn.

## 20. Phong cách hàm và lập trình đồng thời

Một lợi ích thực tế của hàm thuần là nhiều lời gọi **không cần chia sẻ trạng thái có thể thay đổi**.

```python
def square(x: int) -> int:
    return x * x
```

Hai tác vụ gọi `square(3)` và `square(4)` không tranh chấp vì hàm không sửa dữ liệu dùng chung. Điều đó giảm độ phức tạp đồng bộ đối với **phần tính toán thuần**.

### 20.1. Không có shared mutation không có nghĩa tự chạy song song

`map(square, values)` trong Python thông thường **không tự chạy trên nhiều lõi CPU**. Muốn song song phải có cơ chế cụ thể như process pool, thread pool hoặc thư viện tính toán song song, đồng thời cân nhắc overhead truyền dữ liệu và giới hạn runtime.

### 20.2. Kết quả còn phải gộp đúng

Nếu chia dữ liệu thành nhiều khối, mỗi tác vụ tạo kết quả riêng, ta phải gộp kết quả theo phép kết hợp thích hợp.

Với tổng số nguyên không tràn và không có tác dụng phụ, phép cộng có tính kết hợp toán học; chia khối và gộp kết quả thường dễ diễn đạt. Nhưng với số thực, thứ tự cộng khác có thể dẫn đến sai khác làm tròn. Với các phép phụ thuộc thứ tự như nối chuỗi, phải bảo đảm thứ tự khối không bị đảo.

### 20.3. Ghi cơ sở dữ liệu vẫn cần bảo vệ bất biến

Giả sử hàm thuần:

```python
def new_available(old: int, borrowed: int) -> int:
    if old < borrowed or borrowed <= 0:
        raise ValueError("Không thể mượn")
    return old - borrowed
```

Hai request cùng đọc `old=1` có thể đều tính `new_available(1,1)==0`. Nếu cả hai cùng tạo phiếu, hệ thống sai.

Vì thế:

\[
\text{Hàm thuần}\ \not\Rightarrow\
\text{Giao dịch phân tán tự an toàn}.
\]

Tầng ghi phải phối hợp bằng **ràng buộc, cập nhật có điều kiện, giao dịch, khóa hoặc chiến lược nhất quán** phù hợp với thiết kế.

### 20.4. Trạng thái bất biến không tự động đảm bảo an toàn dữ liệu nhạy cảm

Một object bất biến chứa token truy cập vẫn là thông tin nhạy cảm. Nếu object bị cache hoặc log không đúng, dữ liệu vẫn có thể lộ. Bất biến là đặc tính **khả năng sửa**, không phải chính sách **bảo mật, thời hạn lưu giữ hay quyền đọc**.

## 21. Kiểm thử hàm thuần bằng ví dụ và tính chất

Một ưu điểm của hàm thuần là kiểm thử không phải dựng lại toàn bộ môi trường. Ngoài các ví dụ cụ thể, ta có thể phát biểu **tính chất** (*property*) cần đúng trên một miền đầu vào.

### 21.1. Kiểm thử bằng bảng đầu vào–đầu ra

```python
def clamp(value: int, low: int, high: int) -> int:
    if low > high:
        raise ValueError("low không được lớn hơn high")
    return min(max(value, low), high)


assert clamp(-4, 0, 10) == 0
assert clamp(3, 0, 10) == 3
assert clamp(14, 0, 10) == 10
```

Hàm không có tác dụng phụ ngoài và đầu ra chỉ phụ thuộc tham số. Ta có thể kiểm tra tính chất:

\[
low\le\operatorname{clamp}(x,low,high)\le high
\quad\text{khi }low\le high.
\]

### 21.2. Tính chất idempotent

Một phép biến đổi **idempotent** nếu áp dụng hai lần cho kết quả như một lần:

\[
f(f(x))=f(x).
\]

Ví dụ chuẩn hóa khoảng trắng đơn giản:

```python
def normalize_spaces(text: str) -> str:
    return " ".join(text.split())


sample = "  Nhập   môn   thuật toán  "
once = normalize_spaces(sample)
twice = normalize_spaces(once)

assert once == "Nhập môn thuật toán"
assert twice == once
```

Không phải mọi hàm thuần đều idempotent: `double(double(2))=8` khác `double(2)=4`. **Thuần** và **idempotent** là hai tính chất khác nhau.

### 21.3. Tính chất không sửa đầu vào

```python
def sorted_copy(values: tuple[int, ...]) -> tuple[int, ...]:
    return tuple(sorted(values))


before = (4, 1, 3)
after = sorted_copy(before)

assert before == (4, 1, 3)
assert after == (1, 3, 4)
```

Kiểm thử có thể đối chiếu giá trị đầu vào trước/sau, nhưng với cấu trúc lồng mutable phải kiểm tra sâu hơn vì **bản sao nông** có thể giữ alias.

### 21.4. Tính chất bảo toàn đa tập

Hàm sắp xếp không được làm mất hoặc tạo thêm phần tử. Ta có thể kiểm tra:

```python
from collections import Counter


values = (3, 1, 3, 2)
ordered = sorted_copy(values)

assert Counter(ordered) == Counter(values)
```

Đây là tính chất **bảo toàn số lần xuất hiện**. Nó mạnh hơn chỉ kiểm tra `ordered` có thứ tự tăng, vì một hàm trả `()` cũng có thể “được sắp tăng” theo nghĩa rỗng nhưng không còn dữ liệu.

### 21.5. Kiểm thử theo tính chất không phải chứng minh toàn bộ

Chạy nhiều bộ dữ liệu sinh ngẫu nhiên có thể phát hiện phản ví dụ, nhưng không đảm bảo bao phủ **mọi** trường hợp. Với các bất biến quan trọng, nên kết hợp kiểm thử, ràng buộc kiểu, suy luận thuật toán và phân tích điều kiện biên.

### 21.6. Kiểm tra phép hợp thành

Với `normalize_spaces` và một hàm chuyển chữ thường, ta có thể kiểm tra:

```python
def lower(text: str) -> str:
    return text.lower()


def normalize_label(text: str) -> str:
    return lower(normalize_spaces(text))


assert normalize_label("  CẤU   TRÚC  ") == "cấu trúc"
```

Mỗi hàm con có thể kiểm thử riêng; kết quả hợp thành vẫn cần test để xác nhận **thứ tự và hợp đồng giữa các bước**.

## 22. Bài toán tổng hợp: từ JSON đầu vào đến báo cáo danh mục

Xét yêu cầu:

> “Nhận danh mục đầu sách, xác thực mỗi bản ghi, lấy những đầu sách còn bản khả dụng, sắp theo mã và tạo báo cáo số đầu sách cùng tổng số bản.”

Đây là cơ hội thực hành đủ ba ý tưởng:

1. Hàm **xác thực dữ liệu** có đầu vào/đầu ra rõ.
2. Dữ liệu hợp lệ được chuyển sang các **bản ghi bất biến**.
3. Những hàm **lọc, sắp xếp, tổng hợp, trình bày** được hợp thành mà không sửa dữ liệu nguồn.

### 22.1. Bước A — Chọn kiểu dữ liệu đích

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogBook:
    book_id: str
    title: str
    available: int
```

Trong ví dụ, `book_id` và `title` là chuỗi, `available` là số nguyên không âm. Ta chọn kiểu bất biến ở mức ba trường để các phép biến đổi không âm thầm thay đổi bản ghi sau khi đã xác thực.

### 22.2. Bước B — Xác thực một bản ghi

```python
def parse_book(value: object) -> CatalogBook:
    if not isinstance(value, dict):
        raise TypeError("Mỗi bản ghi phải là object")

    book_id = value.get("book_id")
    title = value.get("title")
    available = value.get("available")

    if not isinstance(book_id, str) or not book_id.strip():
        raise ValueError("book_id phải là chuỗi không rỗng")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title phải là chuỗi không rỗng")
    if type(available) is not int or available < 0:
        raise ValueError("available phải là số nguyên không âm")

    return CatalogBook(
        book_id=book_id.strip(),
        title=title.strip(),
        available=available,
    )
```

Kiểm tra `type(available) is int` cố ý không coi `True` là một số lượng hợp lệ, vì `bool` là lớp con của `int` trong Python. Trong hệ thống thực tế, còn có thể cần giới hạn độ dài, quy tắc mã và kiểm tra danh tính với dữ liệu có thẩm quyền.

### 22.3. Bước C — Xác thực toàn bộ danh mục

```python
def parse_catalog(value: object) -> tuple[CatalogBook, ...]:
    if not isinstance(value, list):
        raise TypeError("Danh mục phải là JSON array")

    books = tuple(parse_book(item) for item in value)
    ids = [book.book_id for book in books]

    if len(set(ids)) != len(ids):
        raise ValueError("book_id không được trùng")

    return books
```

Hàm tạo **tuple bản ghi đã kiểm tra**. Nếu một bản ghi không hợp lệ, hàm phát sinh ngoại lệ trước khi trả kết quả; nó không ghi dữ liệu nửa chừng vào cơ sở dữ liệu.

Trong một pipeline thuần ở quy mô lớn, ta cũng có thể trả kiểu kết quả `Ok/Err` hoặc danh sách lỗi có cấu trúc thay cho ngoại lệ. Quyết định phụ thuộc hợp đồng lỗi của hệ thống.

### 22.4. Bước D — Những phép biến đổi đơn nhiệm

```python
@dataclass(frozen=True)
class Report:
    titles: int
    copies: int
    lines: tuple[str, ...]


def only_available(
    books: tuple[CatalogBook, ...],
) -> tuple[CatalogBook, ...]:
    return tuple(book for book in books if book.available > 0)


def order_by_id(
    books: tuple[CatalogBook, ...],
) -> tuple[CatalogBook, ...]:
    return tuple(sorted(books, key=lambda book: book.book_id))


def make_report(
    books: tuple[CatalogBook, ...],
) -> Report:
    lines = tuple(
        f"{book.book_id}: {book.title} — {book.available} bản"
        for book in books
    )
    return Report(
        titles=len(books),
        copies=sum(book.available for book in books),
        lines=lines,
    )


def catalog_report(
    books: tuple[CatalogBook, ...],
) -> Report:
    selected = only_available(books)
    ordered = order_by_id(selected)
    return make_report(ordered)
```

Các bước đều có hợp đồng rõ:

| Bước | Nhận vào | Trả về | Bất biến quan trọng |
| --- | --- | --- | --- |
| `parse_catalog` | Dữ liệu chưa tin cậy. | Tuple các bản ghi hợp lệ. | Các mã không trùng, số bản không âm. |
| `only_available` | Tuple bản ghi. | Tuple các bản ghi `available>0`. | Không sửa đầu vào, giữ thứ tự tương đối. |
| `order_by_id` | Tuple bản ghi. | Tuple sắp tăng theo `book_id`. | Không tạo/xóa nội dung bản ghi. |
| `make_report` | Tuple bản ghi. | Bản ghi Report. | `titles` là số bản ghi; `copies` là tổng số bản. |

### 22.5. Bước E — Thử pipeline bằng dữ liệu mẫu

```python
import json


payload = """
[
  {"book_id": "BK-103", "title": "Cấu trúc dữ liệu", "available": 2},
  {"book_id": "BK-102", "title": "Lý thuyết thuật toán", "available": 0},
  {"book_id": "BK-101", "title": "Tư duy tính toán", "available": 3}
]
"""

raw_data: object = json.loads(payload)
books = parse_catalog(raw_data)
report = catalog_report(books)

assert report.titles == 2
assert report.copies == 5
assert report.lines == (
    "BK-101: Tư duy tính toán — 3 bản",
    "BK-103: Cấu trúc dữ liệu — 2 bản",
)

assert len(books) == 3             # Dữ liệu gốc sau xác thực không bị lọc tại chỗ.
assert books[0].book_id == "BK-103" # Thứ tự gốc cũng không bị sắp lại.
```

Các đoạn mã trong mục 22 được thiết kế để **đọc và chạy theo thứ tự từ 22.1 đến 22.5**. Nếu đưa vào một tệp hoàn chỉnh, đặt import và định nghĩa kiểu/hàm trước đoạn dùng chúng.

### 22.6. Bước F — Đặt I/O ở shell

Trong server thực tế, `payload` có thể đến từ HTTP, message queue hoặc một tệp. Shell phải:

1. Đọc dữ liệu theo giao thức phù hợp.
2. Giới hạn kích thước và xác thực quyền truy cập.
3. Parse và kiểm tra hợp đồng dữ liệu.
4. Gọi `catalog_report` hoặc những hàm lõi tương đương.
5. Ghi log, gửi HTTP response, xuất báo cáo hoặc lưu DB.

Hàm `catalog_report` không cần biết HTTP status, thông tin xác thực, socket hoặc định dạng báo cáo được giao tới người dùng bằng cách nào.

### 22.7. Các giả định phải nêu rõ

Ví dụ trên **không** tự giải quyết:

- Danh mục đủ lớn để không nên tải toàn bộ vào bộ nhớ.
- Cập nhật kho đồng thời từ nhiều dịch vụ.
- Quyền đọc thông tin từng đầu sách.
- Trạng thái sách hỏng, đặt trước hay ngừng khai thác.
- Chính sách sắp xếp theo locale khi tên chứa ký tự đặc biệt.
- Mã đầu sách có yêu cầu chuẩn hóa và chống trùng sau chuẩn hóa.

Đó là những yêu cầu mới có thể thay đổi cách xác thực, mô hình dữ liệu hoặc kiến trúc shell. Sự rõ ràng của pipeline giúp **xác định nơi sửa**, chứ không có nghĩa một ví dụ ngắn đã bao phủ mọi yêu cầu sản xuất.

## 23. Những lỗi và ngộ nhận thường gặp

| Ngộ nhận / cách viết rủi ro | Vì sao sai hoặc có hạn chế | Hướng cải tiến |
| --- | --- | --- |
| “Lập trình hàm nghĩa là không được dùng vòng lặp.” | Một hàm dùng biến local vẫn có thể thuần về hành vi quan sát. | Chọn vòng lặp hoặc phép fold nào dễ đọc và đủ hiệu quả. |
| “Dùng `map` là đang chạy song song.” | `map` Python thông thường là iterator tuần tự. | Dùng công cụ song song thật nếu cần và đánh giá overhead. |
| “Mọi lambda đều là hàm thuần.” | Lambda có thể đọc global mutable hoặc gọi hàm có tác dụng phụ. | Kiểm tra toàn bộ phụ thuộc của hàm. |
| “Hàm không gán global thì chắc chắn thuần.” | Nó vẫn có thể đọc thời gian, dữ liệu ngoài hoặc sửa tham số. | Xem cả đầu vào ngầm và tác dụng phụ. |
| “Hàm thuần phải trả kết quả giống nhau dù input object bị sửa.” | Đầu vào thực tế đã khác khi object mutable thay đổi. | Làm rõ giá trị đầu vào, snapshot và quyền sở hữu. |
| “Tuple đảm bảo mọi thứ bên trong bất biến.” | Tuple có thể chứa list mutable. | Dùng cấu trúc bất biến ở những lớp cần thiết. |
| “`frozen=True` làm toàn bộ object bất biến sâu.” | Trường chứa list vẫn có thể bị sửa. | Chọn kiểu trường bất biến hoặc phòng vệ bằng bản sao. |
| “Copy list một lần là không còn alias.” | Sao chép nông vẫn chia sẻ đối tượng con. | Kiểm soát cấu trúc lồng và hợp đồng chia sẻ. |
| “Bất biến luôn hiệu quả bộ nhớ hơn.” | Sao chép tuple/dict lớn có thể tốn \(O(n)\). | Cân nhắc structural sharing, iterator hoặc thao tác tại chỗ có kiểm soát. |
| “Cứ gọi `reduce` là code tốt hơn.” | Accumulator phức tạp có thể làm logic khó đọc. | Dùng `sum`, `any`, comprehension hoặc vòng lặp khi rõ hơn. |
| “Có thể đổi thứ tự mọi phép reduce.” | Nhiều phép toán không kết hợp/giao hoán. | Phân tích phép gộp và thứ tự cần bảo toàn. |
| “Cộng float hoàn toàn kết hợp như số thực.” | Làm tròn có thể làm thay đổi kết quả khi nhóm khác. | Chọn chính sách độ chính xác và test. |
| “Iterator giống list, có thể duyệt đi duyệt lại.” | Generator/map/filter thường bị tiêu thụ một lần. | Chọn container khi cần truy cập lặp nhiều lần. |
| “Tạo iterator là đã chạy mọi phép biến đổi.” | Phép tính và lỗi có thể xảy ra lúc tiêu thụ. | Xác định điểm tiêu thụ và vòng đời tài nguyên. |
| “Chỉ dùng pure core là không cần transaction.” | Hai request vẫn có thể tranh chấp nguồn trạng thái. | Bảo vệ cập nhật ở DB/tầng phối hợp. |
| “Đối tượng bất biến tự an toàn về quyền truy cập.” | Dữ liệu nhạy cảm vẫn có thể bị đọc/lộ. | Phân quyền và chính sách lưu giữ độc lập. |
| “Memoization dùng được cho mọi hàm.” | Hàm phụ thuộc đồng hồ, random hoặc mutable state có thể trả kết quả cũ sai. | Cache những phép tính đủ xác định và có chính sách hết hạn. |
| “Chia nhiều khối rồi gộp bằng bất kỳ toán tử nào cũng đúng.” | Cần tính kết hợp phù hợp; thứ tự có thể quan trọng. | Chứng minh điều kiện gộp và bảo toàn thứ tự. |
| “Dữ liệu đầu vào sai thì chỉ cần lọc bỏ.” | Có thể che lỗi bất biến như tồn kho âm. | Xác thực trước, rồi lọc theo quy tắc truy vấn. |
| “Viết ít dòng hơn là dễ bảo trì hơn.” | Pipeline lồng nhiều lambda có thể khó debug và hiểu. | Đặt tên bước và kiểu dữ liệu trung gian. |
| “Hàm thuần không cần kiểm thử.” | Công thức vẫn có thể sai, dù không có side effect. | Kiểm thử giá trị, tính chất và điều kiện biên. |

## 24. Bài tập thực hành và hướng giải

### Bài 1 — Phân loại hàm thuần

Hãy phân loại:

```python
def a(x: int) -> int:
    return x * 2


count = 0


def b(x: int) -> int:
    global count
    count += 1
    return x * 2
```

**Đáp án:** `a` là hàm thuần với đối số số nguyên hợp lệ theo mô hình. `b` không thuần vì sửa `count`; dù cùng đầu vào trả cùng giá trị số học, lời gọi còn có tác dụng phụ quan sát được.

### Bài 2 — Hàm đọc global mutable

```python
discount = 0.10


def price_after_discount(price: float) -> float:
    return price * (1 - discount)
```

**Câu hỏi:** vì sao phụ thuộc ngầm gây khó kiểm thử?

**Hướng giải:** có thể gán lại `discount` giữa các lần gọi, khiến kết quả thay đổi dù `price` giống nhau. Truyền `discount` thành tham số hoặc cung cấp đối tượng chính sách bất biến tại đầu vào.

### Bài 3 — Sửa list và tạo list mới

```python
a = [1, 2]
b = a

c = a + [3]
b.append(4)
```

**Đáp án:** `a == [1,2,4]`, `b is a`, `c == [1,2,3]`. `+` tạo list mới, `append` sửa list cũ được chia sẻ.

### Bài 4 — Tuple chứa list

```python
x = ([1], "ID")
x[0].append(2)
```

**Đáp án:** hợp lệ; `x == ([1,2],"ID")`. Tuple không cho gán lại vị trí phần tử nhưng list bên trong vẫn mutable. Muốn bất biến sâu cần kiểm soát kiểu của từng phần tử.

### Bài 5 — Hợp thành hai hàm

Cho \(f(x)=x^2\) và \(g(x)=x+3\). Tính \(f(g(2))\) và \(g(f(2))\).

**Đáp án:** \(f(g(2))=25\), \(g(f(2))=7\). Hợp thành không thường giao hoán; thứ tự phép biến đổi là một phần của đặc tả.

### Bài 6 — Lọc rồi ánh xạ

Cho `values=(-2,0,3,5)`. Viết biểu thức tạo tuple chứa **bình phương những số dương** mà không sửa `values`.

**Hướng giải:**

```python
values = (-2, 0, 3, 5)
result = tuple(x * x for x in values if x > 0)
assert result == (9, 25)
assert values == (-2, 0, 3, 5)
```

### Bài 7 — Khác biệt giữa map và filter

Với dãy `(1, 2, 3, 4)`, hãy nêu tác động lên số phần tử khi:

- `map(lambda x: x*2, values)`
- `filter(lambda x: x%2==0, values)`

**Đáp án:** map thông thường tạo một kết quả cho mỗi đầu vào được tiêu thụ, nên có 4 giá trị `(2,4,6,8)`; filter chọn những giá trị đạt điều kiện, nên có 2 giá trị `(2,4)`. Trong Python, kết quả trực tiếp là iterator, cần tiêu thụ để có tuple/list.

### Bài 8 — Giá trị khởi tạo của fold

Với dãy rỗng, tính:

```python
from functools import reduce

a = reduce(lambda acc, x: acc + x, [], 0)
b = reduce(lambda acc, x: acc * x, [], 1)
```

**Đáp án:** `a==0`, `b==1`. Chúng là phần tử đơn vị của cộng và nhân trên miền số phù hợp.

### Bài 9 — Có được đổi thứ tự reduce không?

Cho `values=(10,3,2)` và phép gộp trừ `acc-x`. So sánh `((10-3)-2)` với `(10-(3-2))`.

**Đáp án:** 5 và 9. Phép trừ không kết hợp; không được chia khối và gộp theo dấu ngoặc tùy ý.

### Bài 10 — Iterator tiêu thụ một lần

```python
it = (x + 1 for x in (1, 2))
a = list(it)
b = list(it)
```

**Đáp án:** `a == [2,3]` và `b == []`. Generator đã bị tiêu thụ. Muốn dùng nhiều lần, tạo iterator mới từ nguồn hoặc lưu kết quả vào container.

### Bài 11 — Thời điểm tác dụng phụ trong map

```python
log = []


def f(x):
    log.append(x)
    return x + 1


it = map(f, (1, 2, 3))
```

**Câu hỏi:** `log` chứa gì ngay sau lệnh tạo `it`, và sau `next(it)`?

**Đáp án:** ban đầu `[]`; sau `next(it)` là `[1]`. `map` Python đánh giá lười; tác dụng phụ của `f` xảy ra khi tiêu thụ phần tử.

### Bài 12 — Late binding của closure

```python
funcs = [lambda: i for i in range(3)]
values = [f() for f in funcs]
```

**Đáp án:** thường `values == [2,2,2]` theo ngữ nghĩa Python vì các lambda cùng đọc liên kết `i` từ phạm vi comprehension. Để cố định theo lần tạo, dùng `lambda i=i: i`. Không nên nhầm việc tạo một hàm với việc đóng băng mọi đối tượng nó có thể tham chiếu.

### Bài 13 — Thay cấu trúc cũ bằng cấu trúc mới

Một trạng thái `BookStock("BK-127",3)` cần cập nhật còn 2 bản. Vì sao trả một `BookStock` mới giúp kiểm thử dễ hơn?

**Hướng giải:** giữ được trạng thái trước và sau để so sánh; hàm không sửa đối tượng mà code khác đang giữ. Nhưng nếu nhiều request cùng dựa vào trạng thái trước, tầng DB vẫn phải bảo đảm cập nhật không tranh chấp.

### Bài 14 — Thiết kế hàm xử lý thời gian

Một hàm kiểm tra quá hạn gọi `datetime.now()` bên trong. Hãy thay đổi giao diện để dễ kiểm thử.

**Hướng giải:** truyền `now` như tham số: `is_overdue(due_at, now)`. Shell chịu trách nhiệm lấy đồng hồ theo múi giờ/hợp đồng thống nhất. Test có thể dùng những thời điểm cố định.

### Bài 15 — Trạng thái lỗi như dữ liệu

Một API nhận `quantity="3"` nhưng hợp đồng chỉ chấp nhận số nguyên JSON. Có nên âm thầm nhân chuỗi hai lần rồi trả `"33"`?

**Đáp án:** không. Hãy xác thực trước khi tính và trả kết quả lỗi như `Err("quantity phải là int")`, hoặc lỗi có cấu trúc tương ứng với giao thức. Việc cho phép chuyển kiểu phải là chính sách được xác định rõ, không dựa vào hành vi ngẫu nhiên của toán tử.

### Bài 16 — Structural sharing

Với chuỗi nút bất biến `B -> C`, làm cách nào tạo phiên bản `A -> B -> C` mà không sao chép B và C?

**Đáp án:** tạo nút A mới với `tail` trỏ tới nút B hiện có. Vì B và C không bị sửa, phiên bản cũ vẫn dùng được. Chi phí thêm đầu có thể \(O(1)\) theo số nút mới.

### Bài 17 — Vì sao đệ quy có thể chậm?

Hàm tính tổng tuple đệ quy dùng `values[1:]` mỗi bước. Vì sao có thể \(O(n^2)\) dù chỉ cộng \(n\) lần?

**Đáp án:** mỗi phép lấy lát cắt tạo tuple chứa phần đuôi, sao chép khoảng \(n-1,n-2,\dots,1\) tham chiếu. Tổng khoảng \(n(n-1)/2\), tức \(O(n^2)\) cho việc sao chép, chưa tính chi phí lời gọi.

### Bài 18 — Hai request và một bản sách

Hai request đọc tồn kho 1, mỗi request gọi hàm thuần trả tồn kho 0, rồi cùng tạo phiếu. Vì sao có hai phiếu dù hàm thuần hoạt động đúng?

**Đáp án:** tính toán đúng theo mỗi ảnh chụp không thay thế phối hợp thao tác ghi. DB cần bảo vệ bất biến “tối đa một lượt mượn đang mở cho một bản” bằng ràng buộc và giao dịch phù hợp.

### Bài 19 — Tính chất của chuẩn hóa

Cho `normalize_spaces` ở mục 21. Hãy phát biểu và thử tính chất idempotent.

**Hướng giải:** với mọi chuỗi thuộc miền xử lý, kiểm tra `normalize_spaces(normalize_spaces(s)) == normalize_spaces(s)`. Dùng các chuỗi có khoảng trắng ở đầu, cuối và nhiều khoảng trắng liên tiếp. Tính chất không chứng minh hàm giữ đúng mọi quy ước Unicode/ngôn ngữ tự nhiên, nên vẫn cần đặc tả cụ thể.

### Bài 20 — Kiểm thử sắp xếp

Với một hàm sắp xếp trả tuple mới, ngoài “dãy kết quả tăng dần”, cần kiểm tra tính chất nào?

**Đáp án:** giữ nguyên số lượng mỗi giá trị (đa tập), không sửa đầu vào và có hành vi rõ cho dãy rỗng/trùng phần tử. Có thể dùng `collections.Counter` để so sánh đa tập.

### Bài 21 — Chọn bước nào thuộc core, bước nào thuộc shell

Phân loại:

- Nhận HTTP request.
- Kiểm tra `quantity` có trong khoảng 1–5.
- Tính số tiền dựa trên đơn giá và số lượng.
- Đọc tồn kho hiện tại từ DB.
- Ghi phiếu mượn và gửi email xác nhận.

**Đáp án:** nhận HTTP, đọc DB, ghi DB/gửi email thuộc shell. Kiểm tra miền giá trị và tính tiền có thể thuộc core thuần nếu chỉ phụ thuộc dữ liệu được truyền vào. Shell vẫn phải đưa dữ liệu từ nguồn có thẩm quyền và phối hợp giao dịch khi cần.

### Bài 22 — Hạn chế của một API chỉ trả list

Một hàm trả thẳng list nội bộ cho người gọi. Nó có thể giữ invariant “danh sách luôn sắp tăng” không nếu người gọi được phép `append` bất kỳ?

**Đáp án:** không đảm bảo, vì người gọi có thể sửa list ngoài kiểm soát. Trả tuple/bản sao hoặc cung cấp giao diện đọc và thao tác cập nhật có kiểm tra; lựa chọn phụ thuộc hiệu năng và quyền sửa dữ liệu.

### Bài 23 — Cấu trúc nào thích hợp hơn?

Một dịch vụ phải tra cứu ID theo khóa hàng triệu lần, hiếm khi cần duyệt tuần tự, và cần cập nhật nhanh. Có nhất thiết dùng tuple bất biến cho toàn bộ dữ liệu không?

**Hướng giải:** không. Một dict hoặc cấu trúc bảng băm phù hợp có thể tốt hơn cho tra cứu chính xác; nếu cần snapshot nhiều phiên bản có thể cân nhắc persistent map. Hãy chọn theo mẫu truy vấn/cập nhật và giới hạn tài nguyên, không theo khẩu quyết “mọi dữ liệu phải bất biến”.

### Bài 24 — Pipeline có còn thuần khi hàm callback ghi log?

```python
log = []


def log_and_double(x):
    log.append(x)
    return x * 2


result = list(map(log_and_double, (1, 2)))
```

**Đáp án:** không thuần về hành vi quan sát được vì callback sửa `log`. Kết quả `[2,4]` đúng không làm tác dụng phụ biến mất. Có thể tách biến đổi thuần `double` khỏi việc ghi log ở shell nếu cần.

## 25. Bảng kiểm trước khi áp dụng phong cách lập trình hàm

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Quy tắc nghiệp vụ có thể biểu diễn bằng đầu vào–đầu ra không? | Hàm có hợp đồng rõ và không phụ thuộc ngầm trạng thái ngoài. |
| Hàm có tác dụng phụ không? | Đã phân biệt phần tính toán với ghi log, mạng, file, DB. |
| Dữ liệu đầu vào có bị sửa không? | Có chính sách immutable/copy phù hợp; chú ý alias và dữ liệu lồng. |
| Sử dụng `tuple`/`frozen` có bảo vệ đủ sâu không? | Đã kiểm tra các trường chứa list/dict mutable. |
| Các bước có khớp kiểu và ngữ nghĩa không? | Hậu điều kiện bước trước phù hợp tiền điều kiện bước sau. |
| Có cần lọc, map hoặc fold không? | Chọn cú pháp rõ; không lạm dụng lambda/reduce. |
| Có dữ liệu lỗi không? | Xác thực trước khi lọc; xử lý `Err`/ngoại lệ theo hợp đồng. |
| Có iterator lazy không? | Biết thời điểm tiêu thụ, số lần duyệt và vòng đời tài nguyên. |
| Có phép gộp chia khối không? | Chứng minh tính kết hợp/thứ tự cần bảo toàn. |
| Có memoization không? | Chỉ cache theo dữ liệu đủ xác định; quản lý bộ nhớ và thời hạn. |
| Có chi phí sao chép bất biến lớn không? | Cân nhắc structural sharing, generator và benchmark. |
| Có đệ quy sâu không? | Kiểm tra giới hạn runtime và chi phí stack/lát cắt. |
| Có cập nhật trạng thái có thẩm quyền không? | Shell dùng giao dịch/ràng buộc, không chỉ ảnh chụp thuần. |
| Có nhiều request/luồng không? | Tránh mutable shared state ngoài ý muốn; đồng bộ nơi cần. |
| Có dữ liệu nhạy cảm không? | Đảm bảo quyền truy cập và thời hạn lưu trữ độc lập với bất biến. |
| Có kiểm thử theo tính chất không? | Kiểm tra đầu vào không đổi, tính chất đại số và trường hợp biên. |
| Mã có dễ bảo trì không? | Bước có tên ý nghĩa, không giấu lỗi/tác dụng phụ trong pipeline dài. |

## 26. Tổng kết

Phong cách lập trình hàm coi chương trình như **sự hợp thành những phép biến đổi dữ liệu** với hợp đồng đầu vào–đầu ra rõ ràng. Ba ý tưởng nền tảng gắn chặt nhau:

- **Hàm thuần** giảm phụ thuộc ngầm và tác dụng phụ: cùng đầu vào hợp lệ cho cùng kết quả, không sửa trạng thái mà thành phần khác có thể quan sát.
- **Dữ liệu bất biến** làm trạng thái cũ không bị sửa ngoài ý muốn; khi cần cập nhật, tạo giá trị/phiên bản mới. Phải chú ý alias, đối tượng mutable lồng trong tuple/frozen dataclass và chi phí sao chép.
- **Hợp thành phép biến đổi** giúp xây chương trình lớn từ các bước nhỏ như chuẩn hóa, xác thực, lọc, ánh xạ, sắp xếp và tổng hợp. Kiểu và **ngữ nghĩa** của đầu ra bước trước phải phù hợp với đầu vào bước sau.

Hàm bậc cao, `map`, `filter`, `reduce`, closure và generator là những **công cụ** thường dùng, không tự làm mã trở nên thuần hoặc chính xác. Đệ quy cũng không bắt buộc: một hàm dùng vòng lặp và biến cục bộ có thể thuần nếu không tạo tác dụng phụ quan sát được.

Trong hệ thống thực tế, hãy đặt **I/O, thời gian, ngẫu nhiên và giao dịch** ở những ranh giới kiểm soát được. Lõi thuần có thể tính quyết định hoặc trạng thái dự kiến, còn tầng ghi phải bảo đảm **bất biến dữ liệu khi có đồng thời**. Phần mềm tốt không phải phần mềm tuyệt đối không có trạng thái, mà là phần mềm có **trạng thái và tác dụng phụ được biểu diễn, sở hữu, kiểm thử và quản lý rõ ràng**.

Khi thiết kế một hàm hoặc pipeline, hãy hỏi: **“Đầu ra phụ thuộc những đầu vào nào? Có đối tượng hay tài nguyên nào bị sửa ngoài kết quả trả về? Dữ liệu cũ có còn đáng tin sau bước này? Các phép biến đổi có được hợp thành đúng thứ tự và đúng hợp đồng không? Tầng nào chịu trách nhiệm những tác dụng phụ còn lại?”**. Trả lời được những câu hỏi ấy giúp áp dụng lập trình hàm như một phương pháp thiết kế thực dụng, kết hợp tốt với thuật toán, cấu trúc dữ liệu và kiến trúc phần mềm tin cậy.
