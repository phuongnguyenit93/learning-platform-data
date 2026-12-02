# Biểu thức, toán tử, thứ tự tính và phép gán

> **Chương:** Nền tảng lập trình  
> **Trọng tâm:** Cách chương trình tạo giá trị bằng biểu thức, kết hợp toán tử, quyết định thứ tự tính toán và cập nhật trạng thái bằng phép gán. Ví dụ chính sử dụng Python 3; khi chuyển sang ngôn ngữ khác phải đối chiếu quy tắc của ngôn ngữ đó.

Giả sử thư viện có 3 quyển sách, mỗi quyển giá 120.000 đồng và được giảm 10% khi mua đủ số lượng. Một biểu thức có thể tính số tiền; một điều kiện có thể quyết định có giảm giá hay không; một phép gán có thể ghi giá trị mới vào biến `tong_tien`.

```python
so_luong = 3
don_gia = 120_000
duoc_giam = so_luong >= 3

tam_tinh = so_luong * don_gia
tong_tien = tam_tinh * 0.9 if duoc_giam else tam_tinh

assert tam_tinh == 360_000
assert tong_tien == 324_000.0
```

Đoạn mã ngắn này chứa nhiều ý tưởng nền tảng:

- `so_luong * don_gia` là **biểu thức** tạo giá trị.
- `*` và `>=` là **toán tử** thực hiện phép tính hoặc so sánh.
- `so_luong >= 3` tạo giá trị logic được dùng để chọn nhánh.
- `a if dieu_kien else b` là **biểu thức điều kiện**.
- `tong_tien = ...` là **câu lệnh gán**, liên kết tên biến với kết quả biểu thức.
- `0.9` là số dấu phẩy động: phù hợp để giải thích cú pháp, nhưng tính tiền chính xác thường nên dùng **đơn vị nguyên nhỏ nhất** hoặc kiểu thập phân có chính sách làm tròn rõ ràng.

Một thay đổi nhỏ như bỏ dấu ngoặc, đổi `=` thành `==`, hoặc cập nhật biến không đúng thời điểm có thể khiến chương trình trả kết quả khác hẳn. Bài này xây dựng cách đọc, viết và kiểm chứng những thao tác ấy một cách có hệ thống.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **giá trị**, **biến**, **biểu thức** (*expression*), **toán tử** (*operator*) và **câu lệnh** (*statement*).
2. Xác định kiểu dữ liệu và ý nghĩa của các nhóm toán tử số học, so sánh, logic, bit, gán và kiểm tra tư cách thành viên.
3. Đọc biểu thức bằng **độ ưu tiên** (*precedence*) và **tính kết hợp** (*associativity*), không suy đoán theo thứ tự xuất hiện.
4. Phân biệt **cách nhóm toán tử** với **thứ tự thực tế các toán hạng được đánh giá**, đặc biệt khi hàm có tác dụng phụ.
5. Giải thích phép gán làm thay đổi môi trường tên biến như thế nào, và phân biệt **đổi liên kết tên** với **sửa đối tượng có thể biến đổi**.
6. Sử dụng phép gán tăng cường, gán nhiều biến, hoán đổi, và toán tử gán trong biểu thức một cách an toàn.
7. Phân tích short-circuit, số thực, chia lấy phần nguyên, giá trị thiếu, điều kiện biên và các lỗi thường gặp.
8. Áp dụng biểu thức và phép gán để đặc tả các bất biến trong vòng lặp, xử lý dữ liệu và ứng dụng thực tế.

## 2. Giá trị, tên biến, biểu thức và câu lệnh

### 2.1. Giá trị và kiểu dữ liệu

**Giá trị** là dữ liệu mà chương trình có thể thao tác, chẳng hạn:

| Giá trị Python | Kiểu | Ý nghĩa minh họa |
| --- | --- | --- |
| `42` | `int` | Số nguyên. |
| `3.5` | `float` | Số dấu phẩy động. |
| `True`, `False` | `bool` | Giá trị logic. |
| `"BK-127"` | `str` | Mã sách dạng chuỗi. |
| `[1, 2, 3]` | `list` | Dãy phần tử có thể thay đổi. |
| `(1, 2, 3)` | `tuple` | Bộ giá trị, cấu trúc bất biến. |
| `{"BK-127": 3}` | `dict` | Ánh xạ từ khóa tới giá trị. |
| `None` | `NoneType` | Không có giá trị theo quy ước của API. |

Một biến trong Python là **tên tham chiếu tới đối tượng** theo ngữ nghĩa của ngôn ngữ, không nhất thiết là một ô nhớ chứa trực tiếp toàn bộ giá trị như trong mô hình máy đơn giản.

```python
so_ban = 3
ma_sach = "BK-127"
hop_le = so_ban >= 0

assert isinstance(so_ban, int)
assert isinstance(ma_sach, str)
assert hop_le is True
```

Tên `so_ban`, `ma_sach` và `hop_le` giúp chương trình sử dụng giá trị theo **ý nghĩa nghiệp vụ**. Tên tốt làm cho biểu thức dễ đọc hơn, nhưng **tên biến không tự kiểm tra dữ liệu đúng nghiệp vụ**.

### 2.2. Biểu thức là gì?

**Biểu thức** là cấu trúc ngôn ngữ được đánh giá để tạo một giá trị (và đôi khi còn có tác dụng phụ). Ví dụ:

```python
2 + 3                       # Giá trị 5
so_ban * 2                  # Giá trị 6 nếu so_ban = 3
so_ban > 0                  # True
len(ma_sach)                # 6 đối với "BK-127"
"BK" in ma_sach             # True
[x * x for x in (1, 2, 3)]  # [1, 4, 9]
```

Các thành phần của biểu thức có thể là **literal** (giá trị viết trực tiếp), tên biến, lời gọi hàm, phép toán hoặc các biểu thức con.

### 2.3. Câu lệnh thực hiện một hành động

**Câu lệnh** quy định một hành động trong luồng chương trình. Ví dụ:

```python
so_ban = 3          # Câu lệnh gán.
so_ban += 1         # Câu lệnh gán tăng cường.
print(so_ban)       # Câu lệnh biểu thức: gọi hàm print.

if so_ban > 0:      # Câu lệnh điều kiện.
    print("Còn sách")
```

Trong Python, phép gán thường dùng `=` là **câu lệnh**, không phải một toán tử có giá trị có thể lồng tùy ý trong biểu thức. Python còn có **biểu thức gán** `:=` với cú pháp và phạm vi sử dụng riêng, sẽ học ở phần sau.

Không được suy từ cú pháp Python rằng mọi ngôn ngữ đều phân biệt gán và biểu thức theo cách giống nhau: ví dụ một số ngôn ngữ cho phép gán trở thành giá trị của một biểu thức.

### 2.4. Phép tính thuần túy và tác dụng phụ

Hai biểu thức có cùng giá trị trả về có thể **khác hành vi** nếu một biểu thức thay đổi trạng thái:

```python
def binh_phuong(x: int) -> int:
    return x * x


lich_su: list[int] = []

def tinh_va_ghi_log(x: int) -> int:
    lich_su.append(x)
    return x * x


assert binh_phuong(4) == 16
assert tinh_va_ghi_log(4) == 16
assert lich_su == [4]
```

Hàm `tinh_va_ghi_log` còn sửa `lich_su` ngoài giá trị trả về. Tác dụng phụ làm **thứ tự đánh giá** và **số lần gọi** trở nên quan trọng khi đọc biểu thức.

## 3. Toán tử và toán hạng

**Toán tử** là ký hiệu hoặc từ khóa biểu thị một phép xử lý; **toán hạng** là giá trị hoặc biểu thức mà toán tử tác động lên.

Trong `a + b`, toán tử `+` có hai toán hạng `a` và `b`. Trong `-a`, dấu `-` là toán tử **một ngôi** (*unary*). Trong `a if cond else b`, điều kiện điều khiển việc chọn một trong hai nhánh kết quả.

### 3.1. Phân nhóm theo công dụng

| Nhóm | Cú pháp Python tiêu biểu | Công dụng |
| --- | --- | --- |
| Số học | `+`, `-`, `*`, `/`, `//`, `%`, `**` | Tính toán số. |
| So sánh | `==`, `!=`, `<`, `<=`, `>`, `>=` | Tạo điều kiện dựa trên quan hệ giá trị. |
| Logic | `not`, `and`, `or` | Kết hợp/đảo điều kiện, có short-circuit. |
| Bit | `&`, `|`, `^`, `~`, `<<`, `>>` | Xử lý bit của số nguyên hoặc các kiểu hỗ trợ. |
| Tư cách thành viên | `in`, `not in` | Kiểm tra giá trị trong tập/dãy/ánh xạ. |
| Đồng nhất đối tượng | `is`, `is not` | Kiểm tra hai tên/tham chiếu chỉ cùng đối tượng. |
| Gán | `=`, `+=`, `-=`, v.v. | Cập nhật liên kết tên hoặc một vị trí dữ liệu. |
| Biểu thức điều kiện | `a if cond else b` | Chọn giá trị theo điều kiện. |

**Một ký hiệu có thể có ý nghĩa khác tùy kiểu toán hạng.** Ví dụ `+` cộng số, nhưng cũng có thể nối hai chuỗi hoặc ghép hai danh sách. Một toán tử có cùng ký hiệu không có nghĩa cùng loại kết quả hoặc cùng chi phí.

```python
assert 2 + 3 == 5
assert "CS" + "101" == "CS101"
assert [1, 2] + [3] == [1, 2, 3]
```

Với chuỗi hoặc danh sách, phép `+` thường tạo cấu trúc kết quả mới; chi phí phụ thuộc chiều dài, không mặc nhiên là \(O(1)\) như mô hình cộng các số máy có độ rộng cố định.

## 4. Toán tử số học và các trường hợp dễ nhầm

### 4.1. Sáu phép toán cơ bản

```python
a, b = 17, 5

assert a + b == 22
assert a - b == 12
assert a * b == 85
assert a / b == 3.4
assert a // b == 3
assert a % b == 2
assert 2 ** 5 == 32
```

| Toán tử | Ví dụ | Ý nghĩa đối với số nguyên Python |
| --- | --- | --- |
| `+` | `17 + 5` | Tổng. |
| `-` | `17 - 5` | Hiệu. |
| `*` | `17 * 5` | Tích. |
| `/` | `17 / 5` | Chia thực; trả `float` trong trường hợp số học nguyên thông thường. |
| `//` | `17 // 5` | Chia lấy phần nguyên theo **floor**. |
| `%` | `17 % 5` | Số dư tương thích với phép chia floor. |
| `**` | `2 ** 5` | Lũy thừa. |

Chia cho 0 bằng các toán tử chia thông thường gây `ZeroDivisionError`; đây là điều kiện cần xử lý trong đặc tả của những chương trình nhận dữ liệu đầu vào bên ngoài.

### 4.2. Chia floor không đồng nghĩa cắt phần thập phân về 0

Trong Python, với số nguyên và \(b\neq0\):

\[
a = (a//b)\cdot b + (a\bmod b).
\]

Phép `//` làm tròn thương theo **âm vô cùng**, không phải luôn bỏ phần lẻ theo hướng về 0.

```python
assert  7 // 3 == 2
assert -7 // 3 == -3     # floor(-2.333...) = -3
assert -7 % 3 == 2
assert  7 % -3 == -2
assert -7 == (-7 // 3) * 3 + (-7 % 3)
```

Trong nhiều ngôn ngữ, phép chia số nguyên âm và dấu của số dư có quy tắc khác. Khi chuyển thuật toán giữa ngôn ngữ, **không được giả định `//` hoặc `%` luôn có cùng ngữ nghĩa**.

### 4.3. Lũy thừa và dấu trừ một ngôi

Python có quy tắc đáng chú ý:

```python
assert -3 ** 2 == -9       # Tương đương -(3 ** 2)
assert (-3) ** 2 == 9
assert 2 ** -2 == 0.25     # Số mũ âm: 2 ** (-2)
assert 2 ** 3 ** 2 == 512  # 2 ** (3 ** 2)
```

Toán tử `**` **kết hợp từ phải sang trái** trong chuỗi các phép lũy thừa. Dấu trừ một ngôi phía **trái** được áp dụng sau lũy thừa, nhưng biểu thức số mũ phía **phải** có thể chứa toán tử một ngôi. Vì vậy khi có dấu âm và lũy thừa, **dùng dấu ngoặc để nói rõ ý định**.

### 4.4. Phép toán và kiểu kết quả

```python
assert 7 / 2 == 3.5
assert isinstance(7 / 2, float)
assert 7 // 2 == 3
assert isinstance(7 // 2, int)
assert 7 + 2.0 == 9.0
```

Sự phối hợp kiểu toán hạng ảnh hưởng đến kiểu kết quả. Không nên coi mọi biểu thức số học như những phép toán trên số nguyên toán học vô hạn: số thực có sai số biểu diễn, số nguyên của một số ngôn ngữ có giới hạn độ rộng và một số kiểu miền nghiệp vụ cần quy tắc riêng.

## 5. Toán tử so sánh: giá trị, đồng nhất và quan hệ

### 5.1. So sánh giá trị

```python
so_luong = 5

assert (so_luong == 5) is True
assert (so_luong != 0) is True
assert (so_luong >= 3) is True
assert (so_luong < 5) is False
```

**`==` kiểm tra bằng nhau; `=` là phép gán.** Đây là khác biệt cú pháp rất quan trọng ở Python:

```python
so_luong = 5        # Gán tên với giá trị 5.
la_nam = so_luong == 5  # Tạo giá trị bool.
assert la_nam is True
```

Thử dùng `if so_luong = 5:` sẽ là lỗi cú pháp Python. Trong một số ngôn ngữ khác, phép gán bên trong điều kiện lại hợp lệ nhưng dễ gây lỗi logic; phải tuân theo quy tắc ngôn ngữ đang dùng.

### 5.2. `==` khác với `is`

`==` thường kiểm tra **bằng nhau về giá trị** theo cách kiểu dữ liệu định nghĩa; `is` kiểm tra **đồng nhất đối tượng** (*identity*).

```python
a = [1, 2]
b = [1, 2]
c = a

assert a == b       # Nội dung bằng nhau.
assert a is not b   # Hai đối tượng list khác nhau.
assert c is a       # Cùng một đối tượng.

x = None
assert x is None    # Cách kiểm tra None được khuyến nghị.
```

Không nên dùng `is` để kiểm tra hai số hoặc hai chuỗi có **giá trị bằng nhau**, vì một số tối ưu hóa nội bộ có thể làm các đối tượng bất biến được dùng chung trong vài trường hợp. Dùng `==` cho so sánh giá trị và `is None` cho kiểm tra đối tượng duy nhất `None`.

### 5.3. So sánh nối chuỗi

Python cho phép:

```python
x = 5
assert 0 <= x < 10
assert (0 <= x) and (x < 10)
```

Biểu thức `0 <= x < 10` là **so sánh nối chuỗi**; nó tương đương về điều kiện logic với hai phép so sánh nối bằng `and`, và toán hạng giữa được **đánh giá một lần** trong phép so sánh nối chuỗi.

Điểm này quan trọng nếu toán hạng giữa là lời gọi hàm có tác dụng phụ. Không nên thay chuỗi so sánh bằng biểu thức gọi hàm hai lần mà không xem tác dụng phụ.

### 5.4. Tư cách thành viên

```python
ma_sach = "BK-127"
danh_sach_ma = ["BK-127", "BK-128"]
so_luong_theo_ma = {"BK-127": 3}

assert ma_sach in danh_sach_ma
assert "BK-129" not in danh_sach_ma
assert ma_sach in so_luong_theo_ma  # Kiểm tra khóa dict.
```

`x in dict` kiểm tra **khóa** của từ điển, không tìm giá trị. Nếu cần kiểm tra giá trị có xuất hiện, phải dùng một quy trình khác, ví dụ `x in dict.values()`, với chi phí có thể khác.

Độ phức tạp của `in` phụ thuộc cấu trúc dữ liệu: tìm trong `list` có thể \(O(n)\), trong `set` hoặc `dict` thường \(O(1)\) kỳ vọng theo những giả định bảng băm thông thường.

## 6. Toán tử logic và short-circuit

### 6.1. Logic phủ định, hội và tuyển

Với \(P,Q\) là giá trị logic:

| \(P\) | \(Q\) | `not P` | `P and Q` | `P or Q` |
| --- | --- | --- | --- | --- |
| False | False | True | False | False |
| False | True | True | False | True |
| True | False | False | False | True |
| True | True | False | True | True |

Trong điều kiện nghiệp vụ:

```python
da_dang_nhap = True
con_sach = True
bi_khoa = False

co_the_muon = da_dang_nhap and con_sach and not bi_khoa
assert co_the_muon is True
```

### 6.2. Đánh giá ngắn mạch

Python dùng **short-circuit evaluation** cho `and` và `or`:

- Với `A and B`, nếu `A` có giá trị logic sai, `B` **không được đánh giá**.
- Với `A or B`, nếu `A` có giá trị logic đúng, `B` **không được đánh giá**.

```python
def co_phan_tu_dau(a: list[int]) -> bool:
    return len(a) > 0 and a[0] > 0


assert co_phan_tu_dau([]) is False
assert co_phan_tu_dau([7]) is True
```

Nếu `a` rỗng, toán hạng `a[0]` không bị truy cập, nên không gây `IndexError`. Đảo thứ tự hai vế sẽ không còn an toàn:

```python
# Không an toàn cho danh sách rỗng:
# return a[0] > 0 and len(a) > 0
```

Hai biểu thức có thể tương đương khi chỉ xét các giá trị Boolean hợp lệ, nhưng **không tương đương về hành vi thực thi** khi một vế có thể lỗi hoặc có tác dụng phụ.

### 6.3. `and` và `or` không bắt buộc trả `bool`

Trong Python, `and` và `or` trả về **một trong các toán hạng**, không luôn chuyển kết quả thành `True` hoặc `False`:

```python
assert ("" or "Mặc định") == "Mặc định"
assert ([1, 2] and [3]) == [3]
assert (0 and 99) == 0
assert (5 or 99) == 5
```

Điều này hữu ích cho giá trị dự phòng, nhưng cũng dễ gây lỗi:

```python
so_luong = 0
gia_tri = so_luong or 10
assert gia_tri == 10  # Không giữ số lượng 0 hợp lệ.
```

Nếu `0` là giá trị hợp lệ và chỉ `None` nghĩa là chưa có số lượng, hãy kiểm tra **tường minh**:

```python
def lay_so_luong(value: int | None) -> int:
    return 10 if value is None else value


assert lay_so_luong(0) == 0
assert lay_so_luong(None) == 10
```

### 6.4. Truthiness

Trong ngữ cảnh điều kiện, một số giá trị được coi là **falsy**, ví dụ `False`, `None`, số 0, chuỗi rỗng và các container rỗng. Những giá trị khác thường là **truthy**, theo quy tắc của kiểu.

```python
assert bool([]) is False
assert bool("") is False
assert bool(0) is False
assert bool([0]) is True
```

Điều kiện `if items:` thường diễn đạt “container có phần tử” tốt hơn `if len(items) > 0:` trong Python. Nhưng không nên dùng truthiness khi nghiệp vụ cần phân biệt **0, rỗng, None và False**.

## 7. Độ ưu tiên toán tử: cách nhóm biểu thức

Khi một biểu thức có nhiều toán tử, **độ ưu tiên** xác định những phép toán nào được **gắn kết về mặt cú pháp** với những toán hạng nào. Ví dụ:

```python
assert 2 + 3 * 4 == 14
assert (2 + 3) * 4 == 20
```

`*` có độ ưu tiên cao hơn `+`, nên `2 + 3 * 4` được nhóm thành `2 + (3 * 4)`. Dấu ngoặc làm thay đổi nhóm khi muốn diễn đạt ý định khác.

### 7.1. Bảng độ ưu tiên Python ở mức nhập môn

Bảng đi từ **ưu tiên cao xuống thấp**. Nó tóm tắt những nhóm thường gặp; tài liệu ngữ pháp của Python còn có các trường hợp cụ thể khác.

| Mức tương đối | Toán tử/cấu trúc | Ví dụ |
| --- | --- | --- |
| Cao | Lời gọi, truy cập thuộc tính, chỉ số, lát cắt | `f(x)`, `a[i]`, `obj.name` |
| | `**` | `2 ** 3` |
| | `+x`, `-x`, `~x` | `-n` |
| | `*`, `@`, `/`, `//`, `%` | `a * b` |
| | `+`, `-` | `a + b` |
| | `<<`, `>>` | `n << 2` |
| | `&` | `a & mask` |
| | `^` | `a ^ b` |
| | `\|` | `a \| b` |
| | So sánh, `in`, `not in`, `is`, `is not` | `0 <= x < 10` |
| | `not` | `not ready` |
| | `and` | `ready and valid` |
| | `or` | `ready or fallback` |
| | `a if cond else b` | `x if ok else y` |
| Thấp | `lambda`, `:=` theo các quy tắc cú pháp riêng | `lambda x: x + 1`, `(n := len(a))` |

**Lưu ý hai ngoại lệ dễ nhầm:** trong chuỗi lũy thừa, `**` kết hợp từ phải sang trái; và toán tử dấu âm phía trái số được xử lý khác với dấu âm trong phần **số mũ phía phải**, như ví dụ `-3 ** 2` và `2 ** -2` ở mục 4.

### 7.2. Tính kết hợp khi có nhiều toán tử cùng mức

**Tính kết hợp** (*associativity*) quy định cách nhóm một chuỗi toán tử có cùng độ ưu tiên:

```python
assert 20 - 5 - 3 == 12       # (20 - 5) - 3
assert 20 / 5 / 2 == 2.0    # (20 / 5) / 2
assert 2 ** 3 ** 2 == 512   # 2 ** (3 ** 2)
```

Trừ và chia nhị phân thường kết hợp **từ trái sang phải**, lũy thừa `**` kết hợp **từ phải sang trái**. Không nên biến đổi `a - (b - c)` thành `a - b - c` nếu muốn giữ kết quả.

### 7.3. Logic kết hợp với so sánh

```python
n = 6
co_quyen = True

assert (n > 0 and n < 10) is True
assert (n > 0 and n < 10 or co_quyen) is True
```

Do `and` ưu tiên cao hơn `or`, biểu thức:

```python
da_xac_thuc or la_quan_tri and con_quyen
```

được nhóm thành:

```python
da_xac_thuc or (la_quan_tri and con_quyen)
```

Nếu ý định là “**đã xác thực hoặc là quản trị viên, đồng thời phải còn quyền**”, cần viết:

```python
(da_xac_thuc or la_quan_tri) and con_quyen
```

Hai biểu thức khác nhau về bảo mật: với `da_xac_thuc=True`, `con_quyen=False`, biểu thức thứ nhất vẫn có thể trả True, còn biểu thức thứ hai trả False.

### 7.4. Dấu ngoặc là công cụ diễn đạt ý định

Dù thuộc bảng ưu tiên, nên dùng dấu ngoặc ở những điều kiện dài hoặc dễ đọc nhầm:

```python
can_kiem_tra = (
    (so_luong > 0)
    and (da_xac_thuc or la_quan_tri)
    and (not bi_khoa)
)
```

Dấu ngoặc không làm mọi đoạn mã “đúng tự động”. Chúng giúp người đọc kiểm chứng **cấu trúc ý định**; cần kết hợp đặc tả, kiểm thử và kiểm soát tác dụng phụ.

## 8. Thứ tự ưu tiên khác với thứ tự đánh giá

Đây là phân biệt quan trọng bậc nhất của bài:

- **Độ ưu tiên và tính kết hợp** quy định một biểu thức được **nhóm về mặt cú pháp** như thế nào.
- **Thứ tự đánh giá** (*evaluation order*) quy định những biểu thức con được **thực thi ở thời điểm nào**, bao gồm gọi hàm và tác dụng phụ.
- **Phép gán và thay đổi đối tượng** quyết định trạng thái nào được cập nhật **sau khi đánh giá**.

Ví dụ `f() + g() * h()` được nhóm thành `f() + (g() * h())` vì `*` ưu tiên hơn `+`. Điều này **không có nghĩa** máy phải chạy `g()` trước `f()`.

### 8.1. Python thường đánh giá các toán hạng từ trái sang phải

```python
thu_tu: list[str] = []


def lay_so(ten: str, gia_tri: int) -> int:
    thu_tu.append(ten)
    return gia_tri


ket_qua = (
    lay_so("A", 2)
    + lay_so("B", 3) * lay_so("C", 4)
)

assert ket_qua == 14
assert thu_tu == ["A", "B", "C"]
```

Trong ví dụ Python, lời gọi A được đánh giá trước B và C theo quy tắc thứ tự toán hạng, dù phép nhân giữa B và C được nhóm **bên trong** phép cộng.

Các phép toán thuần túy có thể khiến thứ tự thực thi khó quan sát. Nhưng khi hàm ghi log, cập nhật danh sách hoặc truy cập tài nguyên ngoài, thứ tự này trở thành một phần của hành vi chương trình.

**Không suy rộng quy tắc Python sang mọi ngôn ngữ.** Những ngôn ngữ khác có quy định thứ tự toán hạng và tác dụng phụ khác nhau; cần đọc đặc tả tương ứng trước khi dựa vào thứ tự.

### 8.2. Toán tử logic có thể bỏ qua một biểu thức con

```python
lan_goi: list[str] = []


def kiem_tra(ten: str, ket_qua: bool) -> bool:
    lan_goi.append(ten)
    return ket_qua


ket_qua = kiem_tra("A", False) and kiem_tra("B", True)
assert ket_qua is False
assert lan_goi == ["A"]

lan_goi.clear()
ket_qua = kiem_tra("A", True) or kiem_tra("B", False)
assert ket_qua is True
assert lan_goi == ["A"]
```

Như vậy `and` và `or` vừa có quy tắc ưu tiên, vừa có quy tắc **đánh giá có điều kiện**. Việc một toán hạng không được đánh giá cũng có nghĩa tác dụng phụ của nó không xảy ra.

### 8.3. So sánh nối chuỗi không đánh giá toán hạng giữa hai lần

```python
dem = 0


def doc_so() -> int:
    global dem
    dem += 1
    return 5


assert 0 < doc_so() < 10
assert dem == 1
```

Nếu chuyển thành `0 < doc_so() and doc_so() < 10`, trong trường hợp vế đầu True, `doc_so()` sẽ chạy **hai lần**. Với hàm lấy dữ liệu từ mạng hoặc trạng thái thay đổi, hai lần gọi có thể cho hai kết quả khác nhau.

### 8.4. Biểu thức điều kiện đánh giá đúng một nhánh kết quả

```python
thu_tu: list[str] = []


def chon(ten: str) -> str:
    thu_tu.append(ten)
    return ten


ket_qua = chon("nhanh") if True else chon("cham")
assert ket_qua == "nhanh"
assert thu_tu == ["nhanh"]
```

Điều kiện được đánh giá trước; chỉ biểu thức kết quả của nhánh được chọn mới được đánh giá. Một câu lệnh `if/else` có thể rõ ràng hơn nếu mỗi nhánh chứa nhiều thao tác hoặc tác dụng phụ.

### 8.5. Quy tắc thực hành

Đối với biểu thức có tác dụng phụ:

1. Ghi rõ thứ tự gọi các hàm.
2. Kiểm tra toán tử có short-circuit không.
3. Tránh dựa vào biến đổi đại số nếu chúng làm **thay đổi số lần gọi hàm**.
4. Nếu ý định khó đọc, tách thành **nhiều câu lệnh gán trung gian**.

Ví dụ thay:

```python
ket_qua = lay_gia() * lay_so_luong() - tinh_giam_gia()
```

bằng:

```python
don_gia = lay_gia()
so_luong = lay_so_luong()
giam_gia = tinh_giam_gia()
ket_qua = don_gia * so_luong - giam_gia
```

Đây là mã minh họa giả định các hàm đã được định nghĩa. Cách tách giúp diễn đạt **thứ tự mong muốn**, dễ ghi log và kiểm tra các giá trị trung gian. Nó có thể thay đổi hành vi nếu những hàm trước đó dựa vào tác dụng phụ xảy ra theo thứ tự khác, nên việc tái cấu trúc cần giữ đúng yêu cầu.

## 9. Phép gán: cập nhật liên kết tên với giá trị

Trong Python:

```python
so_ban = 3
so_ban = so_ban + 2
assert so_ban == 5
```

Ở lần gán thứ hai, chương trình:

1. **Đánh giá vế phải** `so_ban + 2` bằng giá trị hiện tại của `so_ban`, nhận 5.
2. **Gán lại tên** `so_ban` để nó tham chiếu tới kết quả.

Đây không phải phương trình toán học \(x=x+2\) cần thỏa đồng thời. Trong toán học, phương trình đó không có nghiệm trên số nguyên; trong chương trình, nó diễn tả **chuyển trạng thái theo thời gian**.

### 9.1. Mô hình trạng thái đơn giản

Ta có thể mô tả biến bằng một **môi trường** ánh xạ tên tới giá trị:

\[
\sigma=\{\texttt{so\_ban}\mapsto3\}.
\]

Sau `so_ban = so_ban + 2`, trạng thái mới:

\[
\sigma'=\{\texttt{so\_ban}\mapsto5\}.
\]

Phép gán thực hiện sự thay đổi trạng thái:

\[
\boxed{\sigma \xrightarrow{\texttt{so\_ban=so\_ban+2}}\sigma'.}
\]

Mô hình này hữu ích khi suy luận về chương trình. Với Python thực tế, cần thêm lớp tham chiếu tới **đối tượng** để giải thích những trường hợp hai biến cùng trỏ tới một danh sách có thể thay đổi.

### 9.2. Gán không nhất thiết sao chép đối tượng

```python
danh_sach_a = [1, 2]
danh_sach_b = danh_sach_a

danh_sach_b.append(3)

assert danh_sach_a == [1, 2, 3]
assert danh_sach_b is danh_sach_a
```

Hai tên `danh_sach_a` và `danh_sach_b` cùng tham chiếu tới **một đối tượng list**. Phép `append` **sửa đối tượng**, nên đọc qua cả hai tên đều thấy thay đổi.

```text
Trước:
  danh_sach_a ─┐
               ├──> list [1, 2]
  danh_sach_b ─┘

Sau danh_sach_b.append(3):
  danh_sach_a ─┐
               ├──> list [1, 2, 3]
  danh_sach_b ─┘
```

### 9.3. Gán lại tên khác với sửa đối tượng

```python
a = [1, 2]
b = a

b = b + [3]

assert a == [1, 2]
assert b == [1, 2, 3]
assert b is not a
```

Với `list`, `b + [3]` tạo **danh sách mới**, rồi tên `b` được gán lại. `a` vẫn tham chiếu danh sách cũ.

Ngược lại:

```python
a = [1, 2]
b = a

b += [3]

assert a == [1, 2, 3]
assert b is a
```

Với đối tượng `list` thông thường, `+=` thực hiện mở rộng **tại chỗ**, nên hai tên cùng thấy thay đổi. Sự khác biệt này sẽ được giải thích ở mục phép gán tăng cường.

### 9.4. Bản sao nông và phần tử lồng nhau

Muốn danh sách mới **không bị chia sẻ ở lớp ngoài cùng**, có thể dùng:

```python
a = [1, 2]
b = a.copy()
b.append(3)

assert a == [1, 2]
assert b == [1, 2, 3]
assert b is not a
```

Nhưng `copy()` của list tạo **bản sao nông** (*shallow copy*). Các đối tượng con vẫn có thể được chia sẻ:

```python
a = [[1], [2]]
b = a.copy()

b[0].append(99)

assert a == [[1, 99], [2]]
assert b == [[1, 99], [2]]
assert b is not a
assert b[0] is a[0]
```

Nếu cần tách cả đối tượng con, có thể cân nhắc sao chép sâu với chính sách phù hợp. Nhưng **không phải mọi đối tượng đều nên hoặc có thể sao chép sâu**; kết nối mạng, tệp đang mở hoặc tài nguyên hệ điều hành cần quy tắc vòng đời riêng.

## 10. Phép gán tăng cường và cập nhật tại chỗ

Các cú pháp:

```python
x += 1
x -= 2
x *= 3
x //= 2
x %= 5
```

được gọi là **phép gán tăng cường** (*augmented assignment*).

### 10.1. Với số nguyên bất biến

```python
x = 10
x += 5
assert x == 15

y = x
x += 1
assert x == 16
assert y == 15
```

Với `int`, phép cập nhật tạo hoặc nhận kết quả số nguyên rồi gán lại tên `x`. Giá trị mà `y` tham chiếu không bị sửa.

### 10.2. Với danh sách có thể thay đổi

```python
a = [1, 2]
b = a

a += [3, 4]

assert a == [1, 2, 3, 4]
assert b == [1, 2, 3, 4]
assert a is b
```

Với `list`, `+=` dùng hành vi mở rộng tại chỗ. Ngược lại, `a = a + [3, 4]` thường tạo danh sách mới rồi gán lại tên.

**Không nên coi `x += y` hoàn toàn tương đương về mọi mặt với `x = x + y`.** Các kiểu tùy biến có thể định nghĩa `__iadd__` (*in-place addition*) khác với `__add__`; với vị trí gán phức tạp như thuộc tính hoặc phần tử container, số lần đánh giá vế đích cũng có thể khác.

### 10.3. Thao tác có thể biến đổi và thao tác tạo mới

| Cú pháp với Python `list` | Hành vi thường gặp | Tác động tới alias |
| --- | --- | --- |
| `a.append(x)` | Sửa đối tượng list. | Mọi tên cùng trỏ tới list đều thấy thay đổi. |
| `a.extend(xs)` | Sửa đối tượng list. | Alias thấy thay đổi. |
| `a += xs` | Mở rộng list tại chỗ. | Alias thấy thay đổi. |
| `a = a + xs` | Tạo list mới rồi gán lại tên. | Alias cũ không tự đổi. |
| `a = a.copy()` | Tạo bản sao nông. | Không chia sẻ list ngoài, nhưng có thể chia sẻ phần tử con. |

Những quy tắc này là cụ thể cho **list của Python**. Không được suy rằng `+=` trên mọi kiểu dữ liệu luôn sửa tại chỗ, hay `+` trên mọi kiểu luôn tạo đối tượng mới.

### 10.4. Gán tăng cường trên phần tử hoặc thuộc tính

```python
diem = {"A": 7}
diem["A"] += 1
assert diem["A"] == 8
```

Với đối tượng đích là `diem["A"]`, có hai ý tưởng: lấy giá trị cũ, tính kết quả tăng cường rồi gán kết quả vào vị trí đó. Trong trường hợp đích phức tạp, quy tắc ngôn ngữ chi phối việc biểu thức vị trí được đánh giá bao nhiêu lần; hãy tránh viết mã dựa trên tác dụng phụ khó đọc ở biểu thức vị trí.

**Một phép `+=` không tự động là nguyên tử khi nhiều luồng cùng sửa dữ liệu.** Đồng thời cần cơ chế đồng bộ phù hợp, không thể dựa vào ký hiệu ngắn để kết luận tránh được mất cập nhật.

## 11. Gán nhiều biến, gán dây chuyền và giải cấu trúc

### 11.1. Gán nhiều giá trị (*unpacking*)

```python
ma_sach, so_luong = "BK-127", 3
assert ma_sach == "BK-127"
assert so_luong == 3
```

Vế phải tạo hoặc cung cấp một dãy giá trị, rồi các tên ở vế trái nhận các phần tương ứng. Số lượng phần tử phải khớp với cấu trúc đích, trừ khi có cú pháp thu gom bằng dấu sao.

```python
dau, *giua, cuoi = [10, 20, 30, 40]

assert dau == 10
assert giua == [20, 30]
assert cuoi == 40
```

Nếu số lượng phần tử không phù hợp, Python thường phát sinh `ValueError` khi unpacking. Đây là một dạng kiểm tra cấu trúc dữ liệu ngay tại điểm gán.

### 11.2. Hoán đổi hai biến không cần biến tạm hiển thị

```python
a = 7
b = 9
a, b = b, a

assert a == 9
assert b == 7
```

Trước khi gán các đích, Python đánh giá các biểu thức vế phải `b, a` bằng giá trị **cũ** của chúng. Kết quả trung gian được dùng để gán sang `a` và `b` tương ứng.

Không viết:

```python
# SAI nếu muốn hoán đổi:
# a = b
# b = a
```

vì sau lệnh đầu, `a` đã trỏ tới giá trị cũ của `b`; lệnh sau không còn lấy được giá trị cũ của `a`.

### 11.3. Gán dây chuyền và nguy cơ chia sẻ đối tượng

```python
x = y = 0
x += 1
assert x == 1
assert y == 0
```

Với `int` bất biến, tăng `x` không sửa giá trị mà `y` tham chiếu. Nhưng:

```python
a = b = []
a.append(7)
assert a == [7]
assert b == [7]
assert a is b
```

Biểu thức tạo danh sách `[]` chỉ được đánh giá **một lần**, sau đó **hai tên cùng nhận một đối tượng**. Nếu cần hai danh sách độc lập:

```python
a = []
b = []
assert a == b
assert a is not b
```

Một lỗi tương tự xảy ra với cấu trúc lồng:

```python
rows = [[0] * 3] * 2
rows[0][0] = 9
assert rows == [[9, 0, 0], [9, 0, 0]]
```

Cách tạo các hàng độc lập:

```python
rows = [[0] * 3 for _ in range(2)]
rows[0][0] = 9
assert rows == [[9, 0, 0], [0, 0, 0]]
```

Lỗi không nằm ở phép nhân số học thông thường; đó là **nhân danh sách chứa tham chiếu tới cùng đối tượng con**.

### 11.4. Thứ tự gán của nhiều đích cũng quan trọng

Với phép gán dạng `a, a[0] = ...` hoặc những đích có tác dụng phụ, thứ tự gán các đích từ trái sang phải có thể dẫn đến hành vi khó đọc. Hãy tránh gán lồng nhau phức tạp trong mã nghiệp vụ; tách thành nhiều câu lệnh và biến trung gian khi cần.

**Quy tắc an toàn:** cú pháp gán nhiều biến rất tốt khi gán các tên độc lập hoặc hoán đổi đơn giản, nhưng không nên dùng để che giấu những lần sửa một đối tượng từ nhiều hướng.

## 12. Biểu thức gán `:=`: tính một lần và dùng ngay

Python còn có **biểu thức gán** (*assignment expression*, thường gọi là *walrus operator*) viết bằng `:=`. Nó liên kết tên với kết quả và đồng thời dùng kết quả ấy trong một biểu thức lớn hơn.

```python
ma_sach = ["BK-127", "BK-128", "BK-129"]

if (n := len(ma_sach)) > 2:
    thong_bao = f"Có {n} mã sách"
else:
    thong_bao = "Danh sách ngắn"

assert n == 3
assert thong_bao == "Có 3 mã sách"
```

Lợi ích là tránh tính một kết quả **hai lần** trong trường hợp hợp lý. Nhưng `:=` có quy tắc cú pháp riêng, không thay thế trực tiếp cho mọi phép `=`.

### 12.1. Ví dụ đọc từng dòng từ một nguồn

```python
from io import StringIO

nguon = StringIO("A\nB\n")
ket_qua: list[str] = []

while (line := nguon.readline()) != "":
    ket_qua.append(line.rstrip("\n"))

assert ket_qua == ["A", "B"]
```

Điều kiện đánh giá `nguon.readline()` **một lần mỗi vòng**, gán kết quả vào `line`, rồi kiểm tra kết thúc bằng chuỗi rỗng. Với tệp văn bản thật, cần sử dụng cơ chế quản lý tài nguyên như `with open(...)` và chính sách xử lý lỗi thích hợp.

### 12.2. Tránh lạm dụng

So sánh:

```python
# Ngắn nhưng có thể khó đọc nếu lồng nhiều tầng:
# result = process(x) if (x := transform(raw)) and check(x) else fallback()
```

Nếu một biểu thức gán khiến luồng trạng thái khó theo dõi, tách thành các lệnh:

```python
x = transform(raw)
if x and check(x):
    result = process(x)
else:
    result = fallback()
```

Ví dụ là pseudocode theo cú pháp Python, giả định các hàm và `raw` đã tồn tại. Ý nghĩa chính: **dễ chứng minh và kiểm thử** quan trọng hơn dùng ít dòng mã.

## 13. Toán tử bit: đừng nhầm với toán tử logic

Các toán tử `&`, `|`, `^`, `~`, `<<`, `>>` tác động lên **biểu diễn bit** đối với số nguyên (hoặc dùng ngữ nghĩa do kiểu cụ thể định nghĩa).

### 13.1. Ví dụ mặt nạ quyền

```python
READ = 1 << 0    # 001
WRITE = 1 << 1   # 010
DELETE = 1 << 2  # 100

permissions = READ | WRITE

assert permissions == 0b011
assert (permissions & READ) != 0
assert (permissions & DELETE) == 0

permissions |= DELETE
assert permissions == 0b111

permissions &= ~WRITE
assert permissions == 0b101
```

Với `int` Python, toán tử `~x` tương đương `-x-1` theo mô hình số nguyên có dấu không giới hạn độ rộng của Python. Đừng áp dụng quy tắc bù bit theo “một byte” mà không có mặt nạ độ rộng:

```python
assert ~5 == -6
assert (~5 & 0xFF) == 250
```

### 13.2. `&` không tương đương `and` về đánh giá

```python
def fail_if_called() -> bool:
    raise RuntimeError("Hàm đã được gọi")


assert (False and fail_if_called()) is False
```

Nếu thay `and` bằng `&` khi cả hai toán hạng là `bool`, vế phải vẫn được đánh giá và ví dụ sẽ phát sinh ngoại lệ.

`&` trên Boolean có thể trả giá trị logic phù hợp với phép hội bit, nhưng **không short-circuit**. Với các kiểu khác như mảng số, toán tử bit có thể được định nghĩa cho phép tính **từng phần tử**, hoàn toàn không giống `and` trong Python.

### 13.3. Ưu tiên giữa toán tử bit và so sánh

Toán tử `&` có độ ưu tiên **cao hơn so sánh** trong Python. Để tránh đọc nhầm và phù hợp với những kiểu dữ liệu có luật riêng, nên viết:

```python
if (permissions & READ) == READ:
    duoc_doc = True
else:
    duoc_doc = False

assert duoc_doc is True
```

Mặt nạ bit thích hợp khi tập quyền là các **cờ độc lập**, nhưng nó không thay thế kiểm tra điều kiện theo người dùng, đối tượng và thời điểm. Ví dụ quyền đọc tài liệu có thể còn phụ thuộc vào trạng thái chia sẻ hoặc quyền sở hữu.

## 14. Kết quả toán học và kết quả trên máy có thể khác nhau

Phân tích chương trình cần xét **kiểu dữ liệu và cách máy tính biểu diễn số**, không chỉ áp dụng đại số trên số thực vô hạn chính xác.

### 14.1. Số dấu phẩy động và sai số biểu diễn

```python
assert 0.1 + 0.2 != 0.3
print(0.1 + 0.2)   # Thông thường hiển thị 0.30000000000000004.
```

Phần lớn kiểu `float` phổ biến của Python dựa trên dấu phẩy động nhị phân, không biểu diễn chính xác mọi phân số thập phân. Khi thực hiện phép cộng, kết quả được làm tròn theo khả năng biểu diễn.

Do đó, không nên so sánh hai kết quả tính toán dấu phẩy động theo `==` trong mọi bài toán đo đạc. Có thể dùng tiêu chí **gần bằng** theo sai số tương đối/tuyệt đối phù hợp:

```python
import math

assert math.isclose(0.1 + 0.2, 0.3, rel_tol=1e-9, abs_tol=0.0)
assert math.isclose(1e-12, 0.0, rel_tol=0.0, abs_tol=1e-9)
```

**Không chọn sai số một cách tùy tiện.** Ngưỡng phù hợp phụ thuộc đơn vị, phạm vi dữ liệu, độ chính xác thiết bị và hậu quả của sai lệch. Với kiểm toán tiền, nhiều hệ thống cần biểu diễn số thập phân có kiểm soát hoặc dùng đơn vị nguyên nhỏ nhất.

### 14.2. Phép cộng số thực không có tính kết hợp tuyệt đối

Trên số thực toán học:

\[
(a+b)+c=a+(b+c).
\]

Nhưng trong tính toán dấu phẩy động có làm tròn, hai thứ tự có thể cho kết quả khác nhau:

```python
a = 1e16
b = -1e16
c = 1.0

assert (a + b) + c == 1.0
assert a + (b + c) == 0.0
```

Ở `b + c`, phần cộng 1 quá nhỏ so với độ lớn của `b` để được giữ chính xác ở biểu diễn đã dùng. Khi cộng `a` vào sau, kết quả có thể bằng 0.

Điều này chứng minh rằng **đổi vị trí dấu ngoặc để “tối ưu”** có thể làm đổi kết quả máy tính, dù tương đương trong đại số số thực.

### 14.3. Phép chia, vô cực và NaN

Một số hệ thống tính số thực có giá trị đặc biệt `inf` và `nan`:

```python
import math

nan = float("nan")
inf = float("inf")

assert nan != nan
assert math.isnan(nan)
assert math.isinf(inf)
assert not math.isfinite(inf)
```

**NaN không bằng chính nó**, vì vậy điều kiện `x == x` không nên dùng làm phép kiểm tra dữ liệu đầu vào hợp lệ. Dùng `math.isnan`, `math.isfinite` hoặc cơ chế xác thực tương ứng.

Trong Python, `1.0 / 0.0` vẫn phát sinh `ZeroDivisionError`; không suy từ việc `float("inf")` tồn tại rằng mọi phép chia cho 0 đều tự trả vô cực.

### 14.4. Số nguyên và tràn số

Python `int` có thể mở rộng số chữ số theo bộ nhớ khả dụng, nên không tràn theo quy tắc “32 bit” ở phép cộng số nguyên thông thường:

```python
lon = 2 ** 100
assert lon + 1 > lon
```

Nhưng nhiều kiểu số nguyên trong ngôn ngữ khác, trong thư viện tính toán mảng hoặc trong trường dữ liệu cơ sở dữ liệu có **độ rộng cố định** và giới hạn rõ ràng. Khi chuyển thuật toán, phải xem:

- Phạm vi số nguyên hợp lệ.
- Hành vi khi vượt giới hạn: lỗi, cuộn vòng, bị cắt hoặc hành vi khác theo ngôn ngữ/kiểu.
- Quy tắc chuyển kiểu và phép chia.

Một thuật toán đúng với số nguyên toán học vẫn có thể sai trong triển khai nếu **kiểu dữ liệu không đủ miền**.

### 14.5. Dùng `Decimal` cho ví dụ tiền

```python
from decimal import Decimal

don_gia = Decimal("120000")
so_luong = 3
giam = Decimal("0.10")

tam_tinh = don_gia * so_luong
tong = tam_tinh * (Decimal("1") - giam)

assert tong == Decimal("324000.00")
```

Chuỗi `"0.10"` được chuyển thành số thập phân đúng theo những chữ số đã khai báo, khác với đi qua biểu diễn nhị phân không chính xác của `float`. Khi tính tiền thật, vẫn cần **chính sách làm tròn, đơn vị tiền và thời điểm áp dụng ưu đãi**, không chỉ đổi kiểu dữ liệu là đủ.

## 15. Biểu thức điều kiện và logic nghiệp vụ

Biểu thức không chỉ tạo ra con số. Chúng còn thực thi các **quy tắc ra quyết định**. Lỗi trong việc nhóm điều kiện có thể làm thay đổi quyền truy cập, tồn kho hoặc cách tính phí.

### 15.1. Điều kiện mượn sách

Một thư viện quy định người dùng được mượn khi:

1. Tài khoản **đang hoạt động**.
2. Chưa bị khóa mượn.
3. Chưa vượt hạn mức số lượt đang mượn.
4. Còn ít nhất một bản sách đủ điều kiện cho mượn.

Viết tường minh:

```python
def co_du_quyen_muon(
    tai_khoan_hoat_dong: bool,
    bi_khoa: bool,
    dang_muon: int,
    han_muc: int,
    so_ban_kha_dung: int,
) -> bool:
    if dang_muon < 0 or han_muc < 0 or so_ban_kha_dung < 0:
        raise ValueError("Các bộ đếm không được âm")

    return (
        tai_khoan_hoat_dong
        and (not bi_khoa)
        and (dang_muon < han_muc)
        and (so_ban_kha_dung > 0)
    )


assert co_du_quyen_muon(True, False, 2, 5, 1) is True
assert co_du_quyen_muon(True, True, 2, 5, 1) is False
assert co_du_quyen_muon(True, False, 5, 5, 1) is False
assert co_du_quyen_muon(True, False, 2, 5, 0) is False
```

Việc viết **mỗi điều kiện thành một dòng** giúp người đọc so với yêu cầu bằng ngôn ngữ tự nhiên. Tuy nhiên, quy tắc trên chỉ kiểm tra các giá trị **đã nhận**; trong ứng dụng thật, chúng còn cần được lấy từ **nguồn có thẩm quyền** và kiểm soát trạng thái thay đổi đồng thời.

### 15.2. Sai một dấu ngoặc có thể tạo lỗ hổng logic

Giả sử quy tắc cho phép truy cập:

> “(Là nhân viên **hoặc** là quản trị viên) **và** tài khoản chưa bị vô hiệu hóa.”

Đúng:

```python
def duoc_truy_cap(la_nhan_vien: bool,
                  la_quan_tri: bool,
                  bi_vo_hieu: bool) -> bool:
    return (la_nhan_vien or la_quan_tri) and not bi_vo_hieu
```

Sai:

```python
def duoc_truy_cap_sai(la_nhan_vien: bool,
                      la_quan_tri: bool,
                      bi_vo_hieu: bool) -> bool:
    return la_nhan_vien or la_quan_tri and not bi_vo_hieu
```

Phản ví dụ:

```python
assert duoc_truy_cap(True, False, True) is False
assert duoc_truy_cap_sai(True, False, True) is True
```

Vì `and` ưu tiên hơn `or`, phiên bản sai cho phép **nhân viên đã bị vô hiệu hóa** vượt qua điều kiện khi `la_nhan_vien=True`.

**Phép kiểm tra quyền phải đặt tại tầng thực thi tin cậy**, không chỉ ở giao diện người dùng. Một biểu thức đúng cũng không hữu ích nếu chương trình nhận cờ “là quản trị viên” từ đầu vào không đáng tin cậy mà không xác thực.

### 15.3. Quy tắc De Morgan khi phủ định điều kiện

Với hai điều kiện Boolean:

\[
\neg(P\land Q)\equiv(\neg P)\lor(\neg Q),
\]

\[
\neg(P\lor Q)\equiv(\neg P)\land(\neg Q).
\]

Ví dụ:

```python
duoc_muon = co_the_muon and con_sach
phai_tu_choi = not duoc_muon

assert phai_tu_choi == ((not co_the_muon) or (not con_sach))
```

Trong ngữ cảnh **giá trị Boolean thuần**, công thức đúng. Nhưng với các biểu thức có tác dụng phụ hoặc khác kiểu Boolean, việc biến đổi và đổi thứ tự toán hạng có thể thay đổi hành vi thực thi; vẫn cần chú ý short-circuit.

### 15.4. Viết điều kiện bảo vệ sớm

Một cách viết thực tế là kiểm tra các điều kiện loại trừ trước:

```python
def tinh_phi_muon(so_ngay: int, muc_phi_moi_ngay: int | None) -> int:
    if so_ngay < 0:
        raise ValueError("so_ngay không âm")
    if muc_phi_moi_ngay is None:
        raise ValueError("Chưa có biểu phí")
    if muc_phi_moi_ngay < 0:
        raise ValueError("Phí không âm")

    return so_ngay * muc_phi_moi_ngay


assert tinh_phi_muon(4, 2000) == 8000
assert tinh_phi_muon(0, 2000) == 0
```

Cách này tách **kiểm tra dữ liệu** khỏi **phép tính**, tránh biểu thức dài chứa nhiều nhánh kiểm soát lỗi. Chú ý `None` nghĩa là “chưa có biểu phí”, còn 0 có thể là **biểu phí miễn phí hợp lệ**.

## 16. Phép gán và bất biến vòng lặp

Lặp và đệ quy thường được hiểu qua **trạng thái thay đổi theo bước**. Phép gán chính là thao tác quan trọng để mô tả chuyển trạng thái trong vòng lặp.

### 16.1. Ví dụ tính tổng bằng biến tích lũy

```python
def tong_cac_so(a: list[int]) -> int:
    tong = 0
    i = 0

    while i < len(a):
        tong += a[i]
        i += 1

    return tong


assert tong_cac_so([]) == 0
assert tong_cac_so([4, -1, 7]) == 10
```

Trước mỗi vòng, ta có bất biến:

\[
\boxed{\texttt{tong}=\sum_{j=0}^{i-1}a_j,\qquad
0\le i\le |a|.}
\]

**Khởi tạo:** với `i=0`, chưa có phần tử nào được cộng; tổng rỗng bằng 0, nên bất biến đúng.

**Duy trì:** mỗi vòng cộng `a[i]` vào `tong` rồi tăng `i` lên 1. Do đó sau vòng, `tong` bằng tổng của chính xác `i` phần tử đầu, theo giá trị `i` mới.

**Kết thúc:** vòng dừng khi `i==len(a)` (do bắt đầu từ 0 và tăng một đơn vị). Bất biến cho biết `tong` bằng tổng toàn bộ danh sách.

**Tính dừng:** đại lượng `len(a)-i` giảm 1 mỗi vòng và không thể giảm mãi khi `i < len(a)`, với giả định danh sách không bị tác nhân khác thay đổi kích thước trong lúc chạy.

### 16.2. Thứ tự gán trong vòng lặp có thể đổi thuật toán

Đúng:

```python
tong = 0
i = 0
while i < len(a):
    tong += a[i]
    i += 1
```

Nếu đổi thành:

```python
# SAI khi ý định là cộng từ a[0]:
# i += 1
# tong += a[i]
```

ta có thể bỏ sót phần tử đầu và truy cập ngoài biên ở cuối. Phép gán thay đổi trạng thái **ngay khi nó được thực hiện**, nên thứ tự các câu lệnh liên quan tới bất biến.

### 16.3. Khi nào phép gán nhiều biến giúp giữ trạng thái cũ?

Xét dãy Fibonacci:

```python
def fibonacci(n: int) -> int:
    if n < 0:
        raise ValueError("n không được âm")

    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


assert [fibonacci(i) for i in range(7)] == [0, 1, 1, 2, 3, 5, 8]
```

Ở đầu vòng thứ \(k\):

\[
a=F(k),\qquad b=F(k+1).
\]

Phép gán `a, b = b, a + b` **đánh giá cả hai vế phải dựa trên giá trị cũ**; kết quả là \(a'=F(k+1)\), \(b'=F(k+2)\).

Nếu viết:

```python
# KHÔNG TƯƠNG ĐƯƠNG:
# a = b
# b = a + b
```

thì khi tính `b`, `a` đã bị đổi. Trạng thái mới sẽ không còn giống công thức Fibonacci.

Đây là ví dụ cho thấy **gán đồng thời theo cấu trúc** có thể làm mã gần với phương trình chuyển trạng thái, tránh cần tạo biến tạm riêng.

## 17. Phép gán trong chương trình đồng thời và hệ thống lưu trữ

Một câu lệnh gán trong một hàm không tự bảo đảm kết quả đúng khi nhiều luồng, tiến trình hoặc dịch vụ cùng cập nhật dữ liệu.

### 17.1. “Đọc – tính – ghi” là một chuỗi bước

Giả sử biến chung biểu diễn số lượng sách còn lại, ban đầu bằng 1. Hai luồng cùng muốn mượn một bản:

```text
Luồng A: đọc available = 1
Luồng B: đọc available = 1
Luồng A: kiểm tra available > 0 => True
Luồng B: kiểm tra available > 0 => True
Luồng A: ghi available = 0 và tạo phiếu A
Luồng B: ghi available = 0 và tạo phiếu B
```

Kết quả có thể là **hai phiếu thành công cho một bản sách**, dù giá trị tồn kho cuối cùng vẫn bằng 0.

Biểu thức `available > 0` đúng tại **thời điểm đọc**, nhưng không bảo đảm điều kiện vẫn đúng lúc ghi. Phép `available -= 1` trong mã ứng dụng không tự biến toàn bộ chuỗi “kiểm tra + trừ + tạo phiếu” thành một giao dịch nguyên tử.

### 17.2. Cập nhật có điều kiện trong cơ sở dữ liệu

Một hướng giải là thực hiện thao tác cập nhật số lượng có điều kiện trong cơ sở dữ liệu có khả năng phối hợp giao dịch:

```sql
UPDATE books
SET available_copies = available_copies - 1
WHERE book_id = 'BK-127'
  AND available_copies > 0;
```

Ứng dụng phải kiểm tra **số hàng thực sự được cập nhật**, đồng thời tạo phiếu mượn theo cơ chế giao dịch có mức cô lập phù hợp. Một câu SQL đơn lẻ không giải quyết mọi tình huống của hệ phân tán hoặc một mô hình có nhiều bản vật lý; tính đúng còn phụ thuộc vào **bất biến dữ liệu và quy trình nghiệp vụ**.

### 17.3. Thay đổi trạng thái phải có nguồn sự thật

Nếu nhiều dịch vụ cùng giữ biến `available_copies` trong bộ nhớ, mỗi bản sao có thể bị lỗi thời. Một biến được gán `available_copies = 1` trong dịch vụ A không tự đồng bộ vào dịch vụ B.

Đây là ranh giới giữa **phép gán trong một chương trình** và **cập nhật trạng thái hệ thống**:

| Phạm vi | Điều cần quan tâm |
| --- | --- |
| Biến cục bộ trong một hàm tuần tự | Thứ tự câu lệnh, kiểu dữ liệu, bất biến. |
| Đối tượng dùng chung trong nhiều hàm | Alias, tác dụng phụ, quyền sở hữu dữ liệu. |
| Đối tượng được nhiều luồng cập nhật | Đồng bộ, thao tác nguyên tử, thứ tự bộ nhớ. |
| Cơ sở dữ liệu | Giao dịch, mức cô lập, ràng buộc và khóa. |
| Nhiều dịch vụ qua mạng | Độ trễ, thử lại, tính nhất quán và idempotency. |

Không nên suy ra chính sách giao dịch chỉ từ một biểu thức ngắn gọn trong mã.

## 18. Chi phí tính toán cũng phụ thuộc biểu thức và kiểu dữ liệu

Một phép toán thường được gán chi phí \(O(1)\) trong mô hình thuật toán **chỉ khi giả định kích thước toán hạng và thao tác tương ứng có chi phí cố định**.

### 18.1. Cộng số và nối dãy

```python
assert 3 + 4 == 7
assert "CS" + "101" == "CS101"
```

Ở mô hình số nguyên máy cố định, phép cộng có thể xem \(O(1)\). Nhưng phép nối chuỗi thường phải tạo kết quả chứa các ký tự, có chi phí phụ thuộc độ dài.

Nếu ghép rất nhiều đoạn:

```python
parts = ["Cấu trúc", "dữ liệu", "và", "thuật toán"]
text = " ".join(parts)
assert text == "Cấu trúc dữ liệu và thuật toán"
```

`" ".join(parts)` diễn đạt rõ một lần kết hợp các đoạn. Với chuỗi lớn, cách tạo kết quả từ danh sách đoạn thường phù hợp hơn lặp lại thao tác nối chuỗi tạo trung gian không cần thiết; chi phí chính xác còn phụ thuộc trình chạy và chiến lược tối ưu.

### 18.2. Truy cập theo chỉ số khác với tra theo khóa

```python
items = [10, 20, 30]
counts = {"BK-127": 3}

assert items[2] == 30
assert counts["BK-127"] == 3
```

Hai biểu thức đều trông giống `[...]` nhưng truy cập **mảng động theo chỉ số** và truy cập **bảng băm theo khóa** có cấu trúc và giả định độ phức tạp khác nhau. Với container tùy biến, toán tử lấy phần tử còn có thể gọi logic nghiệp vụ, truy vấn mạng hoặc tính toán tốn kém.

Vì vậy khi phân tích thuật toán, cần biết **kiểu đối tượng và cách toán tử được cài đặt**, không chỉ nhìn ký hiệu.

### 18.3. Biểu thức có thể gọi tác vụ I/O

```python
# Minh họa ý tưởng, giả định api đã được tạo:
# total = api.get_price(book_id) * count
```

Một toán hạng `api.get_price(book_id)` có thể gọi dịch vụ ngoài và chờ mạng. Thứ tự đánh giá, timeout và việc gọi lặp lại hàm đó tác động trực tiếp tới hiệu năng và độ tin cậy.

Thực hành tốt là **tách I/O khỏi tính toán thuần túy** khi có thể:

```python
# Giá trị được đọc một lần; sau đó tính thuần:
# price = api.get_price(book_id)
# total = price * count
```

Lời gọi I/O có thể thất bại hoặc trả kết quả đã lỗi thời; một phép gán lưu kết quả không tự bảo đảm dữ liệu luôn đúng sau đó.

## 19. Những sai lầm thường gặp

| Sai lầm | Vì sao sai hoặc nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Nhầm `=` với `==`. | Gán khác kiểm tra bằng nhau; cú pháp còn tùy ngôn ngữ. | Tách rõ câu lệnh cập nhật và biểu thức so sánh. |
| Cho rằng toán tử mạnh hơn **phải thực thi trước** toán hạng bên trái. | Độ ưu tiên là **cách nhóm**, không phải toàn bộ thứ tự đánh giá. | Kiểm tra quy tắc của ngôn ngữ và tác dụng phụ. |
| Bỏ dấu ngoặc ở điều kiện `and`/`or` dài. | Điều kiện có thể được nhóm khác với ý định. | Viết điều kiện theo từng hàng và nhóm tường minh. |
| Dùng `x is y` để kiểm tra giá trị số/chuỗi bằng nhau. | `is` kiểm tra danh tính đối tượng. | Dùng `==` cho giá trị, `is None` cho `None`. |
| Dùng `x or default` khi 0 là giá trị hợp lệ. | 0 là falsy và sẽ bị thay bằng mặc định. | Kiểm tra `x is None` hoặc trạng thái thiếu cụ thể. |
| Quên short-circuit và gọi hàm hai lần. | Thứ tự tác dụng phụ và số lần gọi thay đổi. | Lưu kết quả trung gian hoặc giữ thứ tự rõ. |
| Viết `a = b = []` rồi tưởng hai danh sách độc lập. | Hai tên cùng tham chiếu tới một list. | Tạo từng list riêng. |
| Nhầm `a += xs` với `a = a + xs` trên list. | Một thao tác sửa tại chỗ, một thao tác tạo list mới. | Xem kiểu dữ liệu và alias. |
| Dùng `[[0]*m]*n` cho ma trận cần hàng độc lập. | Mọi hàng có thể cùng trỏ tới một list con. | Dùng comprehension tạo từng hàng. |
| Nghĩ `//` với số âm luôn cắt về 0. | Python dùng floor cho phép chia nguyên. | Kiểm tra định nghĩa phép chia và số dư. |
| Nghĩ `-3 ** 2` là \((-3)^2\). | Python nhóm dấu âm và lũy thừa khác trực giác đó. | Dùng `(-3) ** 2` nếu muốn bình phương số âm. |
| Dùng `==` để đòi số float khớp tuyệt đối. | Có sai số biểu diễn và làm tròn. | Chọn độ chính xác/kiểu hoặc so sánh theo dung sai. |
| Cho rằng gán tăng cường là thao tác nguyên tử đa luồng. | Có thể có bước đọc, tính, ghi và tác dụng phụ. | Dùng đồng bộ/giao dịch theo phạm vi. |
| Đổi vị trí phép cộng số thực vì cho rằng hoàn toàn kết hợp. | Làm tròn khiến kết quả có thể khác. | Giữ ý nghĩa yêu cầu, kiểm thử độ chính xác. |
| Quên loại trừ dữ liệu đầu vào không hợp lệ. | Chia cho 0, chỉ số ngoài biên, kiểu sai. | Nêu tiền điều kiện và kiểm tra tại ranh giới dữ liệu. |
| Cho rằng ký hiệu `+` hoặc `[]` luôn tốn \(O(1)\). | Chi phí phụ thuộc kiểu và kích thước toán hạng. | Phân tích theo cấu trúc dữ liệu thực tế. |

## 20. Kiểm thử biểu thức và phép gán theo đặc tả

Thay vì chỉ chạy chương trình rồi xem “có vẻ đúng”, hãy thiết kế kiểm thử theo ba câu hỏi:

1. **Giá trị:** biểu thức cho đúng kết quả trên những đầu vào đại diện không?
2. **Trạng thái:** những biến và đối tượng nào thay đổi sau khi thực hiện?
3. **Thứ tự/tác dụng phụ:** các hàm được gọi bao nhiêu lần, điều kiện nào không được đánh giá, và có lỗi bất thường không?

### 20.1. Lập bảng dự đoán

Với:

```python
x = 6
y = 4
```

Hãy tính trước khi chạy:

| Biểu thức | Cách nhóm | Giá trị |
| --- | --- | --- |
| `x + y * 2` | `x + (y * 2)` | 14 |
| `(x + y) * 2` | `(x + y) * 2` | 20 |
| `x // y` | Chia floor | 1 |
| `x % y` | Số dư | 2 |
| `x > 3 and y < 2` | `(x > 3) and (y < 2)` | False |
| `not x == y` | `not (x == y)` | True |
| `x ** 2 + y` | `(x ** 2) + y` | 40 |
| `x if x > y else y` | Chọn x vì điều kiện đúng | 6 |

### 20.2. Kiểm thử trường hợp biên

Với hàm xử lý số lượng, cần thử:

- `0`: hợp lệ hay bị xem như “chưa cung cấp”?
- Số âm: có bị từ chối nếu miền không cho phép?
- `None`: có bị xử lý riêng với `0` không?
- Giá trị lớn: có gây tràn kiểu trong môi trường không?
- Số thực không hữu hạn: có thể đi vào phép tính không?
- Giá trị sai kiểu: chương trình có báo lỗi có kiểm soát không?

Với container, thử danh sách rỗng, một phần tử và dữ liệu lồng nhau. Với logic quyền, thử tất cả các tổ hợp Boolean nhỏ có thể có để tìm phản ví dụ cho cách nhóm điều kiện.

### 20.3. Kiểm thử tính độc lập của đối tượng

```python
def tao_hai_gio_hang_doc_lap() -> tuple[list[str], list[str]]:
    return [], []


a, b = tao_hai_gio_hang_doc_lap()
a.append("BK-127")

assert a == ["BK-127"]
assert b == []
assert a is not b
```

Kiểm tra **giá trị** của `a` thôi chưa đủ để phát hiện chia sẻ không mong muốn. Ta còn phải kiểm tra `b` không bị đổi.

### 20.4. Kiểm thử tác dụng phụ theo thứ tự

```python
log: list[str] = []


def danh_dau(ten: str, ket_qua: bool) -> bool:
    log.append(ten)
    return ket_qua


ket_qua = (
    danh_dau("quyen", False)
    and danh_dau("ton_kho", True)
)

assert ket_qua is False
assert log == ["quyen"]
```

Kiểm thử này xác nhận vế `ton_kho` không được gọi khi vế `quyen` đã False. Tuy vậy, không nên dựa vào short-circuit như cơ chế bảo mật duy nhất: dữ liệu quyền phải được xác thực từ nguồn tin cậy.

### 20.5. Kiểm chứng bằng bất biến và phản ví dụ

Một test có thể chứng minh **một trường hợp sai** nếu đầu vào hợp lệ và kết quả trái đặc tả. Nhưng việc hàng nghìn test đều vượt qua không tự chứng minh chương trình đúng với **mọi** đầu vào.

Đối với vòng lặp, hãy viết bất biến; đối với biểu thức có số thực, nêu miền giá trị và độ chính xác; đối với cập nhật dữ liệu, xác định điều kiện trước/sau và bất biến hệ thống. Những lập luận này bổ sung cho kiểm thử, không thay thế kiểm thử hiện thực.

## 21. Bài tập tự luyện và hướng giải

### Bài 1 — Ưu tiên phép cộng và nhân

Cho biểu thức:

```python
result = 8 + 4 * 3 - 2
```

Hãy tính giá trị và viết lại bằng dấu ngoặc để làm rõ cách nhóm.

**Đáp án:** phép nhân thực hiện trong nhóm trước:

\[
8+(4\cdot3)-2=18.
\]

Viết `(8 + (4 * 3)) - 2`, kết quả 18. Nếu viết `(8+4)*(3-2)`, kết quả thành 12 — một biểu thức khác.

### Bài 2 — Dấu âm và lũy thừa

Dự đoán kết quả:

```python
a = -4 ** 2
b = (-4) ** 2
c = 2 ** 3 ** 2
d = 2 ** -3
```

**Đáp án:**

- `a = -16` vì `-(4 ** 2)`.
- `b = 16` vì cơ số là `-4`.
- `c = 512` vì `2 ** (3 ** 2) = 2 ** 9`.
- `d = 0.125` vì số mũ là `-3`.

Dấu ngoặc nên được dùng khi ý định về cơ số/số mũ không hiển nhiên.

### Bài 3 — Phép chia số âm

Cho:

```python
a = -11 // 4
b = -11 % 4
c = 11 % -4
```

Hãy tính và kiểm tra đẳng thức thương–dư.

**Đáp án:**

`a=-3`, `b=1`, vì \(-11=(-3)\cdot4+1\). Với `c`, ta có `11 // -4 == -3` và `11 % -4 == -1`, vì \(11=(-3)\cdot(-4)+(-1)\).

Nếu lấy thương bằng cách cắt phần thập phân về 0, bạn sẽ dự đoán sai ngữ nghĩa `//` của Python.

### Bài 4 — Điều kiện với `and` và `or`

Quy tắc:

> “Người dùng **đã xác thực**, và (**còn quyền đọc** hoặc **là người quản trị**).”

Viết biểu thức đúng, sau đó tìm một phản ví dụ cho biểu thức sai:

```python
da_xac_thuc and con_quyen_doc or la_quan_tri
```

**Đáp án đúng:**

```python
da_xac_thuc and (con_quyen_doc or la_quan_tri)
```

**Phản ví dụ:** `da_xac_thuc=False`, `con_quyen_doc=False`, `la_quan_tri=True`. Biểu thức sai trả True vì `or la_quan_tri` nằm ngoài yêu cầu xác thực; biểu thức đúng trả False.

### Bài 5 — Short-circuit và chia cho 0

Chương trình:

```python
x = 0
result = (x != 0) and (10 / x > 2)
```

Hỏi có phát sinh lỗi chia cho 0 không?

**Đáp án:** không. Vế `x != 0` là False nên Python không đánh giá `10 / x > 2`; kết quả `result=False`. Nếu đổi thứ tự hoặc dùng một toán tử không short-circuit, chương trình có thể lỗi.

### Bài 6 — Toán tử logic trả toán hạng

Dự đoán:

```python
x = 0 or 5
y = [] or [1, 2]
z = "hello" and ""
```

**Đáp án:** `x=5`, `y=[1,2]`, `z=""`. Toán tử `or` lấy toán hạng truthy đầu tiên hoặc toán hạng cuối; `and` lấy toán hạng falsy đầu tiên hoặc toán hạng cuối. Đây là hành vi cụ thể của Python, không phải phép biến đổi tất cả giá trị thành `bool`.

### Bài 7 — Đối tượng dùng chung

Cho:

```python
a = [10, 20]
b = a
b.append(30)
b = b + [40]
```

Giá trị cuối của `a` và `b` là gì?

**Đáp án:** sau `append`, đối tượng dùng chung thành `[10,20,30]`. Tiếp theo, `b + [40]` tạo danh sách mới và tên `b` được gán lại:

```python
assert a == [10, 20, 30]
assert b == [10, 20, 30, 40]
assert a is not b
```

### Bài 8 — Gán tăng cường khác gán thông thường

Xét hai đoạn:

```python
# Đoạn A
a = [1]
b = a
a += [2]

# Đoạn B
x = [1]
y = x
x = x + [2]
```

**Đáp án:** ở đoạn A, `a is b` vẫn True và cả hai thành `[1,2]`. Ở đoạn B, `x is y` thành False: `x=[1,2]`, `y=[1]`.

Giải thích dựa trên **thay đổi tại chỗ** của list đối với `+=` và tạo list mới đối với `+`.

### Bài 9 — Hoán đổi và cập nhật Fibonacci

Cho:

```python
a, b = 2, 3
a, b = b, a + b
```

Hỏi giá trị sau lệnh thứ hai.

**Đáp án:** `a=3` và `b=5`, vì hai biểu thức vế phải đều đọc trạng thái cũ `a=2`, `b=3`. Nếu viết hai câu gán tuần tự, kết quả có thể khác.

### Bài 10 — Ma trận bị chia sẻ hàng

Cho:

```python
m = [[0] * 2] * 3
m[1][0] = 7
```

Hãy dự đoán `m` và sửa cách khởi tạo.

**Đáp án:** `m == [[7,0],[7,0],[7,0]]` vì ba hàng cùng tham chiếu một list con. Dùng:

```python
m = [[0] * 2 for _ in range(3)]
m[1][0] = 7
assert m == [[0, 0], [7, 0], [0, 0]]
```

### Bài 11 — Sai số số thực

Tại sao câu sau có thể sai?

```python
assert 0.1 + 0.2 == 0.3
```

**Đáp án:** các số thập phân này không được biểu diễn chính xác trong kiểu float nhị phân, nên kết quả phép cộng bị làm tròn và có thể khác biểu diễn của `0.3`. Với phép tính đo đạc, dùng dung sai phù hợp; với tiền chính xác, cân nhắc số thập phân hoặc đơn vị nguyên nhỏ nhất.

### Bài 12 — Đếm số lần gọi hàm

Cho:

```python
log = []


def f(name, result):
    log.append(name)
    return result


value = f("A", True) or f("B", True) and f("C", False)
```

Hỏi `value` là gì và `log` có những gì?

**Đáp án:** biểu thức được nhóm thành `f("A",True) or (f("B",True) and f("C",False))`. Vì A trả True, `or` short-circuit, nên B và C **không được gọi**; `value=True` và `log == ["A"]`.

### Bài 13 — Biểu thức điều kiện và giá trị 0

Một API trả số bản còn trong kho, hoặc `None` nếu chưa kiểm kê. Đoạn mã:

```python
def gia_tri_mac_dinh(x: int | None) -> int:
    return x or 10
```

Sai ở đâu và sửa như thế nào?

**Đáp án:** nếu `x=0` đã được kiểm kê, hàm trả 10, làm sai dữ liệu. Dùng `return 10 if x is None else x`. Giá trị 0 và giá trị chưa biết là hai khái niệm khác nhau.

### Bài 14 — Tự chứng minh bất biến tổng tiền tố

Cho thuật toán:

```python
p = [0]
for x in a:
    p.append(p[-1] + x)
```

Hãy phát biểu bất biến.

**Hướng giải:** sau khi xử lý \(k\) phần tử:

\[
|p|=k+1,\qquad
p_k=\sum_{i=0}^{k-1}a_i.
\]

Khởi tạo \(k=0\) có `p=[0]`. Mỗi bước thêm tổng cũ cộng phần tử tiếp theo. Từ đó có thể tính tổng đoạn nửa mở \([l,r)\) bằng \(p_r-p_l\), nếu \(0\le l\le r\le n\).

### Bài 15 — Cập nhật tồn kho khi có đồng thời

Một chương trình xử lý yêu cầu mượn như sau:

```python
# Pseudocode:
# if available > 0:
#     available -= 1
#     create_loan()
```

Hỏi vì sao đoạn mã có thể sai khi hai yêu cầu chạy đồng thời, dù mỗi điều kiện và toán tử đều đúng?

**Hướng giải:** việc đọc `available`, kiểm tra, giảm biến và tạo phiếu là nhiều bước có thể bị xen kẽ. Hai yêu cầu có thể cùng thấy một bản khả dụng trước khi cập nhật, rồi cùng tạo phiếu. Cần **cơ chế phối hợp đồng thời/giao dịch** phù hợp để bảo vệ bất biến “không cho mượn quá số bản”.

### Bài 16 — Phân biệt ưu tiên và thứ tự đánh giá

Giả sử có các hàm `A()`, `B()`, `C()` không nhận tham số, mỗi hàm ghi tên vào log rồi trả số. Trong Python, với:

```python
result = A() + B() * C()
```

hãy trả lời hai câu khác nhau:

1. Cấu trúc toán tử được nhóm thế nào?
2. Các lời gọi hàm có thứ tự nào?

**Đáp án:** nhóm thành `A() + (B() * C())`; các lời gọi được đánh giá theo thứ tự **A, B, C** trong Python. Độ ưu tiên toán tử chỉ giải thích cách nhóm, không tự quy định “B phải chạy trước A”.

## 22. Bảng kiểm khi đọc hoặc viết biểu thức

Trước khi xác nhận một đoạn mã dùng biểu thức/phép gán là đúng, hãy tự kiểm tra:

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Đầu vào và miền hợp lệ là gì? | Biết kiểu, giá trị biên, dữ liệu có thể thiếu. |
| Biểu thức đang tính đại lượng gì? | Có ý nghĩa, đơn vị và kiểu kết quả rõ. |
| Có nhầm gán với so sánh không? | Phân biệt `=`, `==` và `is`. |
| Toán tử được nhóm đúng ý định chưa? | Dùng dấu ngoặc ở nơi dễ hiểu nhầm. |
| Thứ tự đánh giá có quan trọng không? | Ghi rõ tác dụng phụ và số lần gọi hàm. |
| Có short-circuit không? | Không vô tình bỏ qua thao tác bắt buộc hoặc truy cập trước khi kiểm tra. |
| `and`/`or` trả kiểu gì? | Không tự giả định kết quả luôn là Boolean nếu toán hạng không phải bool. |
| Phép gán có tạo đối tượng mới không? | Biết khi nào chỉ đổi tên tham chiếu và khi nào sửa đối tượng chung. |
| Có alias hoặc bản sao nông không? | Đã kiểm tra đối tượng lồng nhau và chia sẻ ngoài ý muốn. |
| Phép toán số có chính xác theo yêu cầu không? | Xem float, tràn số, phép chia và làm tròn. |
| Điều kiện có dùng dữ liệu có thẩm quyền không? | Không tin đầu vào chưa xác thực cho quyền/hạn mức. |
| Cập nhật có thể bị đồng thời không? | Có đồng bộ, bất biến hoặc giao dịch khi cần. |
| Chi phí toán tử có phù hợp không? | Phân tích theo kiểu dữ liệu, không chỉ ký hiệu. |
| Có phản ví dụ nhỏ không? | Thử dữ liệu rỗng, 0, âm, None, trùng, số lớn, giá trị biên. |
| Kết quả có được kiểm chứng không? | Có test giá trị, trạng thái và bất biến sau mỗi bước cần thiết. |

## 23. Tổng kết

**Biểu thức** tạo giá trị; **toán tử** kết hợp hoặc biến đổi những giá trị ấy; **phép gán** gắn kết quả với một tên hoặc vị trí dữ liệu, làm thay đổi trạng thái chương trình. Muốn đọc đúng một dòng mã, phải hiểu cả ba mặt:

- **Cách nhóm biểu thức:** phụ thuộc độ ưu tiên, tính kết hợp và dấu ngoặc. Ví dụ `2 + 3 * 4` khác `(2+3)*4`.
- **Cách đánh giá biểu thức:** trong Python, những toán hạng thông thường được đánh giá theo quy tắc của ngôn ngữ, còn `and`, `or` và biểu thức điều kiện có thể bỏ qua một nhánh. Độ ưu tiên **không đồng nghĩa** thứ tự gọi hàm.
- **Cách thay đổi trạng thái:** `x = x + 1` là chuyển trạng thái, không phải phương trình đại số; hai biến có thể cùng tham chiếu một đối tượng có thể thay đổi; `+=` không phải lúc nào cũng tương đương với `x = x + y`.

Khi dùng số học, phải xét ngữ nghĩa thực thi của **chia lấy phần nguyên, số dư, lũy thừa, dấu âm, số thực và độ rộng kiểu**. Khi dùng điều kiện nghiệp vụ, cần tách quy tắc quyền, kiểm tra giá trị thiếu và bảo vệ bất biến dữ liệu. Khi cập nhật trạng thái được nhiều thành phần chia sẻ, phép gán ngắn gọn không thay thế **đồng bộ và giao dịch**.

Một thói quen giúp giảm lỗi là tự hỏi trước mỗi biểu thức: **“Những giá trị nào được đọc? Chúng được kết hợp theo thứ tự nào? Có thao tác nào bị bỏ qua? Và sau dòng này, chính xác tên hoặc đối tượng nào đã đổi?”**. Trả lời rõ các câu hỏi đó tạo nền tảng để học hàm, cấu trúc điều khiển, thuật toán, cấu trúc dữ liệu và tính đúng đắn của chương trình ở các mức phức tạp hơn.
