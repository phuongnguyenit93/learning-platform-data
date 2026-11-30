# Hàm, tham số, đối số và kết quả trả về

Trong một nền tảng học tập, nhiều màn hình và dịch vụ cùng cần kiểm tra học viên đã hoàn thành bao nhiêu bài, tính tỷ lệ tiến độ hoặc xét điều kiện được cấp chứng nhận. Nếu mỗi nơi tự viết lại công thức, chỉ cần một nơi quên xử lý danh sách rỗng hoặc đếm trùng bài học là kết quả trở nên không nhất quán. **Hàm** giúp đóng gói một phép xử lý thành đơn vị có tên, có đầu vào rõ ràng và có kết quả để các phần khác sử dụng.

Ví dụ, thay vì rải công thức tính phần trăm hoàn thành khắp ứng dụng, ta có thể định nghĩa `tinh_phan_tram(da_hoan_thanh, tong_so_bai)` rồi gọi lại khi cần. Để làm đúng, phải phân biệt **tham số** trong định nghĩa hàm, **đối số** khi gọi hàm, **giá trị trả về** và những **tác động phụ** có thể xảy ra.

Bài học thuộc chương **Nền tảng lập trình** của nền tảng khoa học máy tính. Các khái niệm sẽ được liên hệ với tư duy trừu tượng hóa, logic điều kiện, thuật toán, cấu trúc dữ liệu, chi phí thực thi, kiểm thử và ranh giới hệ điều hành, mạng, cơ sở dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **định nghĩa hàm**, **lời gọi hàm**, **tham số hình thức**, **đối số thực tế**, **biến cục bộ** và **kết quả trả về**.
2. Đọc và viết hàm Python dùng đối số vị trí, đối số theo tên, tham số mặc định, `*args` và `**kwargs` theo một hợp đồng rõ ràng.
3. Giải thích sự khác nhau giữa `return`, `print`, `raise` và việc **không trả kết quả tường minh**.
4. Hiểu cơ chế gắn tên với đối tượng trong Python, phân biệt **gán lại tham số** với **thay đổi đối tượng có thể biến đổi**.
5. Áp dụng tiền điều kiện, hậu điều kiện, kiểm tra đầu vào, kiểu dữ liệu và trường hợp biên để xây dựng các hàm có thể kiểm chứng.
6. Tách xử lý thuần túy khỏi I/O và tác động phụ để tái sử dụng, kiểm thử và bảo trì mã tốt hơn.
7. Sử dụng hàm đệ quy, hàm như giá trị và hàm nhận hàm khác khi chúng phù hợp, đồng thời đánh giá chi phí thời gian/bộ nhớ.

## 1. Hàm là gì và vì sao cần hàm?

**Hàm trong lập trình** là một đơn vị xử lý có thể được gọi bằng tên hoặc tham chiếu. Hàm có thể nhận dữ liệu đầu vào qua tham số, thực hiện một quy trình và **trả một giá trị** cho nơi gọi; trong nhiều ngôn ngữ và mô hình, hàm cũng có thể tạo **tác động phụ** như thay đổi trạng thái hay ghi tệp.

Hãy phân biệt bốn thành phần:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Tên hàm** | Đang yêu cầu thực hiện công việc nào? | `tinh_tong` |
| **Tham số** (*parameter*) | Khi định nghĩa, hàm cần những dữ liệu nào? | `a`, `b` |
| **Thân hàm** (*body*) | Các bước xử lý và điều kiện là gì? | `tong = a + b` |
| **Giá trị trả về** (*return value*) | Lời gọi tạo ra kết quả nào để nơi gọi sử dụng? | `return tong` |

Ví dụ đầu tiên:

```python
def tinh_tong(a: int, b: int) -> int:
    tong = a + b
    return tong


ket_qua = tinh_tong(4, 7)
print(ket_qua)  # 11
```

Ở đây:

- `def tinh_tong(a: int, b: int) -> int:` **định nghĩa** hàm.
- `a` và `b` là **tham số**; `4` và `7` là **đối số** khi gọi.
- `tong` là biến được tạo trong lần thực hiện hàm.
- `return tong` chuyển giá trị `11` về cho biểu thức gọi.
- `print(ket_qua)` là một thao tác **hiển thị kết quả**, nằm ngoài hàm tính toán.

### 1.1. Sơ đồ luồng dữ liệu của một lời gọi

```mermaid
flowchart LR
    A["Nơi gọi: tinh_tong(4, 7)"] --> B["Gắn đối số: a=4, b=7"]
    B --> C["Thực hiện thân hàm: tong=a+b"]
    C --> D["return 11"]
    D --> E["Nơi gọi: ket_qua=11"]
```

Lời gọi không nhất thiết tạo ra kết quả bằng cách in ra màn hình. Giá trị `11` có thể được gán vào biến, truyền tiếp cho hàm khác, đặt vào một đối tượng hoặc trả trong phản hồi của API.

### 1.2. Tác dụng của việc chia chương trình thành hàm

Một hàm có **nhiệm vụ và hợp đồng rõ ràng** giúp:

- **Trừu tượng hóa:** nơi gọi cần biết hàm **làm gì**, chưa cần đọc từng phép xử lý bên trong.
- **Tái sử dụng:** nhiều nơi áp dụng cùng quy tắc mà không chép lại mã.
- **Kiểm thử:** có thể truyền đầu vào cụ thể và so sánh đầu ra kỳ vọng.
- **Khoanh vùng lỗi:** biết lỗi thuộc khâu lấy dữ liệu, tính toán hay hiển thị.
- **Thay đổi hiện thực:** tối ưu bên trong nếu vẫn giữ hợp đồng quan sát được ở bên ngoài.

Nhưng không phải cứ chia thành nhiều hàm nhỏ là tốt. Một hàm có tên mơ hồ, quá nhiều tham số hoặc phụ thuộc vào trạng thái toàn cục ẩn có thể khiến chương trình khó hiểu hơn.

## 2. Tham số và đối số: cùng dữ liệu, hai thời điểm khác nhau

**Tham số hình thức** (*formal parameter*) là tên được khai báo trong **định nghĩa hàm**. **Đối số thực tế** (*argument*) là giá trị hoặc biểu thức được cung cấp tại **lời gọi hàm**.

```python
def loi_chao(ten: str, loi_mo_dau: str) -> str:
    return f"{loi_mo_dau}, {ten}!"


thong_diep = loi_chao("Lan", "Xin chào")
print(thong_diep)  # Xin chào, Lan!
```

`ten` và `loi_mo_dau` là tham số; `"Lan"` và `"Xin chào"` là đối số. Khi hàm được gọi, các đối số được đánh giá và gắn vào các tên tham số tương ứng.

### 2.1. Đối số vị trí (*positional arguments*)

Với đối số vị trí, **thứ tự truyền** quyết định tham số nào nhận giá trị nào:

```python
def hieu(a: int, b: int) -> int:
    return a - b


print(hieu(10, 3))  # 7
print(hieu(3, 10))  # -7
```

Hai lời gọi không tương đương vì phép trừ **không có tính giao hoán**. Với các hàm có nhiều tham số cùng kiểu, việc đảo vị trí dễ trở thành lỗi khó nhận ra.

### 2.2. Đối số theo tên (*keyword arguments*)

Python cho phép chỉ rõ tham số nhận giá trị nào:

```python
print(hieu(a=10, b=3))  # 7
print(hieu(b=3, a=10))  # 7
```

Trong hai lời gọi trên, thứ tự viết tên không làm thay đổi cách gắn đối số vì mỗi tên đã được chỉ rõ. Điều này hữu ích với hàm có nhiều tham số dễ nhầm như `start`, `end` và `limit`.

### 2.3. Không được truyền một tham số hai lần

```python
def nhan(a: int, b: int) -> int:
    return a * b


print(nhan(2, b=4))  # 8

# Sai: tham số a nhận hai đối số.
# nhan(2, a=3, b=4)
# TypeError

# Sai: thiếu tham số b bắt buộc.
# nhan(2)
# TypeError
```

**Số lượng, cách gắn và kiểu đối số được chấp nhận** là một phần của giao diện hàm. Khi thiết kế một API nội bộ, nên tránh thay đổi tên tham số có thể được truyền theo keyword nếu chưa xét tác động lên nơi gọi.

## 3. Giá trị trả về: `return` không giống `print`

**`return`** chấm dứt **lần gọi hàm hiện tại** và trả một giá trị cho nơi gọi. **`print`** chỉ tạo tác động phụ là ghi văn bản ra đầu ra chuẩn (*standard output*) trong môi trường thông thường; nó không tự biến nội dung in thành kết quả của hàm.

```python
def tong_in_ra(a: int, b: int) -> None:
    print(a + b)


def tong_tra_ve(a: int, b: int) -> int:
    return a + b


x = tong_in_ra(2, 3)    # In 5 ra màn hình.
y = tong_tra_ve(2, 3)  # Không in gì; y nhận 5.

print(x)  # None
print(y)  # 5
```

Nếu một ứng dụng cần tính tiền học phí rồi đưa kết quả vào JSON hoặc lưu cơ sở dữ liệu, hàm tính toán nên **trả về dữ liệu**. Việc in ra chỉ phù hợp ở tầng giao diện dòng lệnh hoặc khi cố ý ghi thông tin chẩn đoán.

### 3.1. `return` kết thúc ngay lần gọi hàm

```python
def phan_loai_diem(diem: int) -> str:
    if diem >= 50:
        return "Đạt"
    return "Chưa đạt"


print(phan_loai_diem(49))  # Chưa đạt
print(phan_loai_diem(50))  # Đạt
```

Khi nhánh `return "Đạt"` chạy, câu lệnh `return "Chưa đạt"` sau đó **không thực hiện trong cùng lần gọi**.

Một hàm có thể có nhiều điểm `return`. Tuy nhiên, mỗi đường thực thi hợp lệ phải được xem xét xem **có trả đúng loại kết quả** hay không. Nhiều `return` không tự tạo lỗi; lỗi xảy ra khi một nhánh bỏ sót xử lý hoặc trả sai hợp đồng.

### 3.2. Không có `return` tường minh thì sao?

Trong Python:

```python
def khong_tra_ve():
    x = 5


def return_rong():
    return


print(khong_tra_ve())  # None
print(return_rong())   # None
```

Kết quả mặc định của hàm hoàn thành bình thường mà không có `return expression` là `None`. Điều này **không đồng nghĩa** với số `0`, chuỗi rỗng `""` hay Boolean `False`.

### 3.3. Trả nhiều giá trị bằng tuple

Một hàm Python có thể viết:

```python
def chia_lay_thuong_du(a: int, b: int) -> tuple[int, int]:
    if b == 0:
        raise ValueError("Số chia phải khác 0")
    return divmod(a, b)


thuong, du = chia_lay_thuong_du(17, 5)
print(thuong)  # 3
print(du)      # 2
```

`return divmod(a,b)` trả một **tuple chứa hai phần tử**. Phép gán `thuong, du = ...` tháo gói tuple thành hai biến. Không nên suy ra đây là hai kênh trả kết quả độc lập theo nghĩa mọi ngôn ngữ đều giống Python.

### 3.4. Giá trị trả về và ngoại lệ là hai đường điều khiển khác nhau

Một hàm có thể **trả kết quả hợp lệ**, **báo lỗi qua ngoại lệ** hoặc gặp lỗi khi chạy. Nếu `raise` làm ngoại lệ lan ra ngoài và không được bắt trong hàm, lời gọi **không hoàn thành theo đường `return` bình thường**.

```python
def chia(a: float, b: float) -> float:
    if b == 0:
        raise ZeroDivisionError("Không thể chia cho 0")
    return a / b


print(chia(10, 2))  # 5.0
# chia(10, 0) sẽ phát sinh ZeroDivisionError.
```

Chọn **trả một giá trị báo trạng thái** hay **ném ngoại lệ** phải dựa vào hợp đồng. Ví dụ «không tìm thấy học viên» có thể là tình huống bình thường và được biểu diễn bằng `None`; «tệp dữ liệu bị hỏng» có thể là lỗi cần nêu rõ. Không nên gộp mọi lỗi thành `None` nếu `None` cũng là một kết quả hợp lệ.

## 4. Chữ ký hàm và hợp đồng đầu vào/đầu ra

**Chữ ký hàm** (*function signature*) trong Python mô tả tên và các tham số, gồm cách nhận đối số, giá trị mặc định và chú thích kiểu khi có. **Hợp đồng hàm** rộng hơn chữ ký: mô tả miền đầu vào hợp lệ, ý nghĩa đầu ra, trường hợp biên, ngoại lệ và tác động phụ.

Một hợp đồng có thể viết:

```text
Hàm: tinh_ty_le_hoan_thanh

Đầu vào:
  - da_xong: số bài hoàn thành, số nguyên >= 0
  - tong_bai: tổng số bài, số nguyên >= 0
  - da_xong <= tong_bai

Đầu ra:
  - float trong [0.0, 1.0] nếu tong_bai > 0
  - 0.0 khi tong_bai = 0 theo quy ước sản phẩm

Lỗi:
  - ValueError/TypeError khi đầu vào vi phạm hợp đồng

Tác động phụ:
  - Không thay đổi đối số; không gọi mạng, đĩa hay CSDL
```

Với số bài đã hoàn thành `d` và tổng số bài `t` dương:

$$
\operatorname{ty\_le}(d,t)=\frac{d}{t}.
$$

Khi `t=0`, toán học không xác định thương `0/0`. Việc trả `0.0` là **quy ước nghiệp vụ minh họa**, không phải kết quả của phép chia. Một hệ thống khác có thể trả `None` nghĩa là «chưa có dữ liệu để tính», nhưng phải định nghĩa rõ.

### 4.1. Hiện thực có kiểm tra hợp đồng

```python
def tinh_ty_le_hoan_thanh(da_xong: int, tong_bai: int) -> float:
    if type(da_xong) is not int or type(tong_bai) is not int:
        raise TypeError("Hai đối số phải là số nguyên")
    if da_xong < 0 or tong_bai < 0:
        raise ValueError("Số bài không được âm")
    if da_xong > tong_bai:
        raise ValueError("Số bài hoàn thành không được vượt tổng")
    if tong_bai == 0:
        return 0.0
    return da_xong / tong_bai


print(tinh_ty_le_hoan_thanh(3, 4))  # 0.75
print(tinh_ty_le_hoan_thanh(0, 0))  # 0.0 theo quy ước
print(tinh_ty_le_hoan_thanh(4, 4))  # 1.0
```

Hàm này từ chối `True` dù trong Python `bool` là kiểu con của `int`. Việc kiểm tra `type(x) is int` là một quyết định **phục vụ hợp đồng yêu cầu số nguyên thật**, không phải cách kiểm tra duy nhất dùng được cho mọi API.

### 4.2. Tiền điều kiện, hậu điều kiện và bất biến

- **Tiền điều kiện** (*precondition*): điều gì phải đúng khi hàm bắt đầu, ví dụ `0 ≤ da_xong ≤ tong_bai`.
- **Hậu điều kiện** (*postcondition*): điều gì phải đúng khi hàm hoàn thành bình thường, ví dụ `0.0 ≤ result ≤ 1.0` theo quy ước ở trên.
- **Bất biến** (*invariant*): một tính chất được giữ trong quá trình xử lý, đặc biệt hữu ích với vòng lặp.

Ta có thể viết một đặc tả Hoare đơn giản:

$$
\{0\le d\le t,\ t>0\}\quad
r\gets d/t
\quad\{0\le r\le 1\}.
$$

Ví dụ không thay thế kiểm thử hoặc chứng minh cho toàn bộ hiện thực số thực, nhưng làm rõ lý do của điều kiện đầu vào và giá trị đầu ra.

### 4.3. Chú thích kiểu không tự cưỡng chế kiểu khi chạy

`def f(x: int) -> int` là thông tin cho người đọc và công cụ kiểm tra tĩnh; **Python không tự từ chối mọi đối số sai kiểu chỉ vì có chú thích**. Để bảo vệ ranh giới API nhận JSON, HTTP hoặc dữ liệu không tin cậy, vẫn cần **xác thực trong lúc chạy** hoặc dùng cơ chế validation phù hợp.

## 5. Đối số mặc định: tiện lợi nhưng phải hiểu thời điểm tạo giá trị

Một **tham số mặc định** có giá trị được sử dụng khi nơi gọi không cung cấp đối số tương ứng:

```python
def xep_loai(diem: int, nguong_dat: int = 50) -> str:
    if not 0 <= diem <= 100:
        raise ValueError("Điểm phải trong [0, 100]")
    if not 0 <= nguong_dat <= 100:
        raise ValueError("Ngưỡng phải trong [0, 100]")
    return "Đạt" if diem >= nguong_dat else "Chưa đạt"


print(xep_loai(55))             # Đạt (ngưỡng mặc định 50)
print(xep_loai(55, 60))         # Chưa đạt
print(xep_loai(55, nguong_dat=50))  # Đạt
```

Tham số mặc định giúp người gọi không phải lặp lại giá trị phổ biến. Tuy nhiên, mặc định là **một phần giao diện**: thay `nguong_dat=50` thành 60 có thể thay đổi hành vi của tất cả lời gọi không truyền ngưỡng.

### 5.1. Cạm bẫy: giá trị mặc định có thể biến đổi

Trong Python, biểu thức tạo giá trị mặc định được đánh giá **khi định nghĩa hàm**, không được tạo mới mỗi lần gọi. Vì vậy, dùng một list làm giá trị mặc định có thể giữ lại trạng thái từ lời gọi trước:

```python
# Ví dụ SAI nếu mong mỗi lần gọi có danh sách độc lập:
def them_sai(x, items=[]):
    items.append(x)
    return items


print(them_sai(1))  # [1]
print(them_sai(2))  # [1, 2] - vẫn là cùng list mặc định.
```

Phiên bản đúng nếu cần tạo list mới khi không truyền:

```python
def them_dung(x: int, items: list[int] | None = None) -> list[int]:
    if items is None:
        items = []
    items.append(x)
    return items


print(them_dung(1))  # [1]
print(them_dung(2))  # [2]
```

Ở bản đúng, `None` được dùng làm **dấu hiệu chưa cung cấp list**. Nhưng nếu hợp đồng cho phép truyền `None` với ý nghĩa riêng, cần một sentinel khác để phân biệt **thiếu đối số** và **truyền tường minh None**.

### 5.2. Mặc định an toàn không có nghĩa mọi giá trị đều bất biến

Các giá trị bất biến như `0`, `False`, `None` hoặc một chuỗi thông thường không tạo lỗi chia sẻ trạng thái kiểu `items=[]`. Dẫu vậy, **giá trị mặc định có thể là một đối tượng** và có thể trỏ tới một cấu trúc chia sẻ; phải xem xét tính biến đổi của đối tượng và hành vi trong thân hàm, không chỉ nhìn tên kiểu.

## 6. Cơ chế truyền đối số trong Python: gắn tên với đối tượng

Một nhầm lẫn phổ biến là «Python luôn truyền tham trị» hoặc «Python luôn truyền tham chiếu giống con trỏ trong C++». Cách mô tả dễ kiểm chứng hơn là: **đối số là các đối tượng được gắn vào tên tham số trong lần gọi hàm** (*call by sharing/object reference passing*).

Hàm nhận tham chiếu tới **cùng đối tượng** mà nơi gọi đang giữ. Việc **gán lại tên tham số** không thay thế biến của nơi gọi; nhưng việc **thay đổi đối tượng mutable** có thể được nơi gọi quan sát.

### 6.1. Gán lại tham số không gán lại biến của nơi gọi

```python
def tang_so(x: int) -> None:
    x = x + 1


n = 10
tang_so(n)
print(n)  # 10
```

Trong thân hàm, `x = x + 1` gắn tên `x` với một số nguyên mới. Biến `n` bên ngoài vẫn gắn với đối tượng số nguyên ban đầu. Điều này không có nghĩa lời gọi bỏ qua đối số; nó có nghĩa **phép gán tên trong hàm là cục bộ**.

### 6.2. Thay đổi một list được chia sẻ có thể thấy ở nơi gọi

```python
def them_hoc_vien(ds: list[int], hoc_vien_id: int) -> None:
    ds.append(hoc_vien_id)


ids = [101]
them_hoc_vien(ids, 102)
print(ids)  # [101, 102]
```

`ds` và `ids` cùng trỏ tới một list; `append` **thay đổi chính list đó**. Đây là một **tác động phụ quan sát được qua đối số**, dù hàm không trả giá trị nào.

### 6.3. Gán lại list không thay đổi list bên ngoài

```python
def thay_list(ds: list[int]) -> None:
    ds = [999]  # Tên ds trỏ tới list mới trong phạm vi hàm.


ids = [101, 102]
thay_list(ids)
print(ids)  # [101, 102]
```

So sánh:

| Thao tác trong hàm | Hành vi |
| --- | --- |
| `ds.append(x)` | Thay đổi list mà cả nơi gọi và hàm cùng tham chiếu |
| `ds[0] = x` | Thay đổi phần tử trong list gốc nếu hợp lệ |
| `ds = [x]` | Gán tên tham số `ds` sang list khác; không thay biến nơi gọi |
| `return ds + [x]` | Tạo list mới rồi trả nó; nơi gọi quyết định có gán lại không |

### 6.4. Thiết kế hàm không làm thay đổi đầu vào khi phù hợp

```python
def them_id_khong_mutate(
    ids: list[int], hoc_vien_id: int
) -> list[int]:
    return ids + [hoc_vien_id]


cu = [101]
moi = them_id_khong_mutate(cu, 102)
print(cu)   # [101]
print(moi)  # [101, 102]
```

Đổi lại, tạo list mới tốn **`O(n)` thời gian và bộ nhớ** để sao chép `n` phần tử tham chiếu theo mô hình list Python, còn `append` thường có chi phí khấu hao `O(1)`. Đây là một **đánh đổi** giữa tránh tác động phụ và tài nguyên; không có một lựa chọn đúng cho mọi bài toán.

## 7. Phạm vi biến: cục bộ, bao ngoài và toàn cục

**Phạm vi** (*scope*) cho biết một tên được tra cứu ở đâu khi chương trình chạy. Một hàm nên có ranh giới rõ giữa **dữ liệu nhận vào** và **những giá trị tạm thời** trong thân hàm.

### 7.1. Biến cục bộ (*local*)

```python
def tinh_diem_cong(diem_goc: int) -> int:
    diem_thuong = 5
    ket_qua = diem_goc + diem_thuong
    return ket_qua


print(tinh_diem_cong(40))  # 45
# print(diem_thuong)       # NameError ngoài hàm.
```

`diem_thuong` thuộc phạm vi hàm, không tự trở thành biến của nơi gọi. Việc giữ dữ liệu tạm cục bộ giúp giảm phụ thuộc ẩn và nguy cơ ghi đè tên biến ở nơi khác.

### 7.2. Quy tắc tìm tên LEGB trong Python

Với nhiều trường hợp tra cứu tên, Python tìm lần lượt:

1. **Local:** phạm vi cục bộ hiện tại.
2. **Enclosing:** các phạm vi của hàm bao ngoài, từ gần ra xa.
3. **Global:** phạm vi của module.
4. **Builtins:** các tên tích hợp sẵn như `len`, `sum`.

Ví dụ:

```python
nguong_toan_cuc = 50


def tao_bo_kiem_tra(nguong: int):
    def dat(diem: int) -> bool:
        return diem >= nguong
    return dat


kiem_tra_60 = tao_bo_kiem_tra(60)
print(kiem_tra_60(55))  # False
print(kiem_tra_60(65))  # True
```

Hàm `dat` sử dụng `nguong` từ phạm vi bao ngoài. Đây là một **closure**: hàm được trả về vẫn truy cập được liên kết cần thiết từ môi trường nơi nó được tạo.

### 7.3. `global` và `nonlocal` không nên là lối tắt mặc định

Nếu một hàm cần **gán lại tên** ở phạm vi module, nó có thể dùng `global`; nếu cần gán lại tên ở hàm bao ngoài gần nhất phù hợp, có thể dùng `nonlocal`.

```python
def tao_bo_dem():
    count = 0

    def tang() -> int:
        nonlocal count
        count += 1
        return count

    return tang


next_value = tao_bo_dem()
print(next_value())  # 1
print(next_value())  # 2
```

Ví dụ dùng `nonlocal` để thể hiện một trạng thái được giữ qua nhiều lần gọi. Trong thực tế, nếu trạng thái phức tạp hoặc cần đồng thời, ta có thể chọn đối tượng/lớp hay cơ chế quản lý trạng thái rõ ràng hơn.

**Ưu tiên truyền dữ liệu qua tham số và trả kết quả** thay vì để hàm đọc/ghi nhiều biến toàn cục không được công bố trong hợp đồng. Trạng thái toàn cục khiến kiểm thử, chạy song song và tái sử dụng trở nên khó hơn.

## 8. Hàm thuần, tác động phụ và tính xác định

Một **hàm thuần** (*pure function*) có kết quả chỉ phụ thuộc vào đối số và **không gây tác động phụ quan sát được**. Với cùng đầu vào và cùng ý nghĩa phép tính, nó luôn trả cùng kết quả.

```python
def tinh_tong_hoc_phi(hoc_phi: list[int]) -> int:
    return sum(hoc_phi)
```

Trong mô hình sử dụng list số nguyên không bị thay đổi đồng thời, hàm trên không ghi ra bên ngoài, không thay list và chỉ tính tổng. Nó thuận tiện cho kiểm thử và lập luận.

Ngược lại:

```python
so_lan_goi = 0


def dem_lan_goi() -> int:
    global so_lan_goi
    so_lan_goi += 1
    return so_lan_goi


print(dem_lan_goi())  # 1
print(dem_lan_goi())  # 2
```

Hàm `dem_lan_goi` có kết quả phụ thuộc trạng thái ngoài và thay đổi trạng thái đó. Đây là **hàm có tác động phụ**; điều này không mặc nhiên sai, nhưng hợp đồng phải nói rõ.

### 8.1. Những tác động phụ điển hình

- In ra màn hình, ghi log, gửi email.
- Thay đổi list/dict hay đối tượng nhận qua đối số.
- Ghi tệp hoặc thay đổi biến toàn cục.
- Gửi HTTP request, đọc/ghi cơ sở dữ liệu.
- Đọc giờ hiện tại hoặc lấy số ngẫu nhiên từ nguồn bên ngoài.

Một hàm có thể vừa trả giá trị vừa tạo tác động phụ. Ví dụ `ghi_dang_ky(...)` có thể trả định danh bản ghi sau khi ghi vào CSDL. **Có `return` không đồng nghĩa hàm thuần**.

### 8.2. Tách xử lý khỏi I/O để dễ kiểm thử

Giả sử yêu cầu: nhận số bài hoàn thành, tính tỷ lệ và gửi phản hồi API. Có thể tách:

```mermaid
flowchart LR
    A["HTTP / CLI / đọc CSDL"] --> B["Kiểm tra dữ liệu đầu vào"]
    B --> C["Hàm tính toán thuần: tính tỷ lệ"]
    C --> D["Định dạng dữ liệu trả về"]
    D --> E["HTTP response / giao diện"]
```

Đoạn logic tính toán được viết thành hàm độc lập, không tự gọi mạng:

```python
def xay_dung_tien_do(da_xong: int, tong_bai: int) -> dict[str, object]:
    ty_le = tinh_ty_le_hoan_thanh(da_xong, tong_bai)
    return {
        "completed": da_xong,
        "total": tong_bai,
        "ratio": ty_le,
        "is_complete": tong_bai > 0 and da_xong == tong_bai,
    }


print(xay_dung_tien_do(3, 4))
# {'completed': 3, 'total': 4, 'ratio': 0.75, 'is_complete': False}
```

Hàm sử dụng `tinh_ty_le_hoan_thanh` đã định nghĩa ở phần 4, đồng thời đặt quy tắc **chưa có bài học thì chưa được xem là hoàn thành khóa**. Đây là lựa chọn nghiệp vụ minh họa; các sản phẩm khác có thể chọn cách diễn giải khác.

API có thể lấy dữ liệu từ CSDL, gọi hàm này rồi serialize thành JSON. Nếu mạng lỗi hoặc CSDL không sẵn sàng, đó là **vấn đề của tầng I/O**, không phải bằng chứng rằng công thức tỷ lệ sai.

## 9. Hàm với số lượng đối số linh hoạt

Không phải hàm nào cũng có số lượng đối số cố định. Python có cú pháp `*args` và `**kwargs` để nhận các đối số bổ sung.

### 9.1. `*args`: tập hợp đối số vị trí vào tuple

```python
def tinh_tong_nhieu(*numbers: int) -> int:
    return sum(numbers)


print(tinh_tong_nhieu())         # 0
print(tinh_tong_nhieu(1, 2, 3))  # 6
```

`numbers` là tuple trong thân hàm. Tên `args` chỉ là **quy ước đặt tên**, còn dấu `*` trong định nghĩa mới là cú pháp quyết định cách nhận đối số.

### 9.2. `**kwargs`: tập hợp đối số theo tên vào dict

```python
def tao_thong_tin(**fields: object) -> dict[str, object]:
    return dict(fields)


record = tao_thong_tin(course_id=7, title="CS", active=True)
print(record["course_id"])  # 7
```

`fields` là dict có **khóa chuỗi** từ tên đối số keyword. Cấu trúc này tiện cho việc truyền lựa chọn linh hoạt, nhưng dễ che đi những tên trường gõ sai và khiến hợp đồng khó kiểm tra tĩnh. Với dữ liệu nghiệp vụ có lược đồ cố định, **tham số tường minh hoặc lớp dữ liệu có cấu trúc** thường rõ ràng hơn.

### 9.3. Truyền trải rộng đối số

```python
def toa_do(x: int, y: int) -> tuple[int, int]:
    return x, y


point = [3, 5]
print(toa_do(*point))  # (3, 5)

params = {"x": 3, "y": 5}
print(toa_do(**params))  # (3, 5)
```

Ở lời gọi:

- `*sequence` trải các phần tử thành **đối số vị trí**.
- `**mapping` trải các cặp **tên → giá trị** thành đối số keyword.

Nếu tên keyword không khớp tham số hoặc một tham số được truyền trùng, lời gọi có thể phát sinh `TypeError`.

## 10. Tham số chỉ nhận vị trí và chỉ nhận tên

Python có thể dùng `/` và `*` để công bố **cách đối số được phép truyền**:

```python
def cat_doan(
    data: list[int],
    start: int = 0,
    /,
    *,
    end: int | None = None,
) -> list[int]:
    if end is None:
        end = len(data)
    if not 0 <= start <= end <= len(data):
        raise ValueError("Yêu cầu 0 <= start <= end <= len(data)")
    return data[start:end]


print(cat_doan([10, 20, 30], 1, end=3))  # [20, 30]

# Sai: data, start chỉ nhận theo vị trí.
# cat_doan(data=[10, 20, 30], start=1, end=3)

# Sai: end chỉ nhận theo tên.
# cat_doan([10, 20, 30], 1, 3)
```

Ý nghĩa:

- Những tham số **trước `/`** chỉ nhận bằng **vị trí**.
- Những tham số **sau `*` đơn lẻ** chỉ nhận bằng **tên**.
- Các tham số nằm giữa hai dấu (nếu có) có thể được truyền theo vị trí hoặc theo tên.

Trong ví dụ, `start` được phép bỏ qua vì có mặc định 0, nhưng nếu muốn truyền nó, phải dùng vị trí. Kiểm tra ranh giới trước khi slice giúp hàm giữ hợp đồng **không âm thầm cắt bớt** khi `end` vượt dữ liệu.

Không phải mọi hàm đều cần hai dấu đặc biệt này. Chúng hữu ích khi tác giả muốn **ổn định giao diện**, tăng khả năng đọc hoặc tránh truyền nhầm lựa chọn quan trọng.

## 11. Hàm là giá trị: truyền, lưu và trả một hàm khác

Trong Python, hàm là **đối tượng bậc nhất** (*first-class object*): có thể gán cho biến, lưu trong cấu trúc dữ liệu, truyền làm đối số và trả từ hàm khác.

### 11.1. Truyền hàm để xác định tiêu chí sắp xếp

```python
courses = [
    {"id": 8, "title": "Algorithms", "lessons": 12},
    {"id": 7, "title": "Data Models", "lessons": 6},
    {"id": 9, "title": "Logic", "lessons": 12},
]


def khoa_sap_xep(course: dict) -> tuple[int, int]:
    return (-course["lessons"], course["id"])


result = sorted(courses, key=khoa_sap_xep)
print([c["id"] for c in result])  # [8, 9, 7]
```

`sorted` nhận hàm `khoa_sap_xep` làm đối số `key`, gọi nó để lấy khóa sắp xếp. Bản thân `khoa_sap_xep` **không tự sắp xếp dữ liệu**; nó chỉ trả tiêu chí.

Ở đây, `-course["lessons"]` làm số bài giảm dần, còn `course["id"]` dùng ID tăng dần để phá hòa. Vì vậy khi hai khóa có cùng 12 bài, khóa ID 8 đứng trước ID 9.

### 11.2. `lambda` cho hàm đơn giản

Có thể viết:

```python
result = sorted(
    courses,
    key=lambda c: (-c["lessons"], c["id"]),
)
```

`lambda` tạo hàm ẩn danh phù hợp với biểu thức ngắn. Nếu logic dài, có nhiều điều kiện, cần tài liệu hoặc kiểm thử riêng, **`def` với tên có ý nghĩa** thường dễ bảo trì hơn.

### 11.3. Phân biệt truyền hàm với gọi hàm

```python
def binh_phuong(x: int) -> int:
    return x * x


f = binh_phuong      # f là tham chiếu tới hàm.
print(f(4))          # 16 - lời gọi qua f.
print(binh_phuong(4))  # 16 - gọi trực tiếp.
```

`binh_phuong` là **đối tượng hàm**, còn `binh_phuong(4)` là **kết quả của việc gọi hàm với đối số 4**. Nhầm hai dạng này thường gây lỗi khi truyền callback hoặc hàm `key` cho thư viện.

## 12. Đệ quy: hàm gọi chính nó và giới hạn của lời gọi

**Đệ quy** (*recursion*) là kỹ thuật một hàm giải bài toán bằng cách gọi chính nó trên **bài toán con**. Để đúng và dừng, cần:

1. **Trường hợp cơ sở:** có thể trả ngay không gọi tiếp.
2. **Bước đệ quy:** chuyển sang bài toán con phù hợp.
3. **Đại lượng tiến triển:** các lời gọi tiến về trường hợp cơ sở.

Ví dụ tính giai thừa:

$$
0!=1,\qquad n!=n\cdot(n-1)!\quad(n\ge1).
$$

```python
def giai_thua(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if n == 0:
        return 1
    return n * giai_thua(n - 1)


print(giai_thua(0))  # 1
print(giai_thua(4))  # 24
```

### 12.1. Lần vết `giai_thua(3)`

```text
giai_thua(3)
  gọi giai_thua(2)
    gọi giai_thua(1)
      gọi giai_thua(0) -> 1
    trả 1 * 1 = 1
  trả 2 * 1 = 2
trả 3 * 2 = 6
```

Mỗi lần gọi có **bộ liên kết tham số và trạng thái cục bộ** tương ứng. Lời gọi `giai_thua(3)` không bị thay tham số `n` thành 0 khi hàm con chạy; nó chờ kết quả của lời gọi con rồi nhân với 3.

### 12.2. Đệ quy so với vòng lặp

Một phiên bản lặp:

```python
def giai_thua_lap(n: int) -> int:
    if type(n) is not int or n < 0:
        raise ValueError("n phải là số nguyên không âm")

    result = 1
    for k in range(2, n + 1):
        result *= k
    return result
```

Hai hàm có cùng đầu ra trên miền đã định. Theo mô hình coi phép nhân là chi phí hằng, cả hai dùng **`O(n)` thời gian**. Bản đệ quy dùng **`O(n)` ngăn xếp lời gọi**; bản lặp dùng **`O(1)` biến điều khiển**, không tính bộ nhớ để biểu diễn số nguyên kết quả tăng rất lớn.

Trong Python, độ sâu đệ quy bị giới hạn và **không nên trông chờ tối ưu đệ quy đuôi**. Với `n` lớn, bản lặp thường thích hợp hơn. Nếu tính chi phí số học chính xác trên các số nguyên lớn, phép nhân không thể được coi là hằng số; Big-O đơn giản ở trên chỉ là mô hình thao tác cơ bản.

## 13. Ghép các hàm để xây dựng một quy trình nhỏ

Một quy trình không nên nhồi vào một hàm duy nhất nếu các bước có **trách nhiệm khác nhau**. Ví dụ, tính tiến độ một học viên từ các ID bài bắt buộc và ID bài đã hoàn thành.

**Hợp đồng minh họa:** mỗi ID bài học được xem là một phần tử phân biệt; bài học không thuộc tập yêu cầu **không làm tăng tiến độ**; khóa chưa có bài học có tỷ lệ 0 và chưa được xem là hoàn thành.

### 13.1. Tách hàm nhỏ có kết quả rõ

```python
def dem_bai_da_xong(
    bai_bat_buoc: set[int],
    bai_da_xong: set[int],
) -> int:
    return len(bai_bat_buoc & bai_da_xong)


def tinh_tien_do_tu_tap(
    bai_bat_buoc: set[int],
    bai_da_xong: set[int],
) -> dict[str, object]:
    total = len(bai_bat_buoc)
    done = dem_bai_da_xong(bai_bat_buoc, bai_da_xong)
    return xay_dung_tien_do(done, total)


required = {71, 72, 73}
completed = {71, 73, 99}

print(tinh_tien_do_tu_tap(required, completed))
# {'completed': 2, 'total': 3, 'ratio': 0.6666666666666666,
#  'is_complete': False}
```

Ví dụ gọi hai hàm `dem_bai_da_xong` và `xay_dung_tien_do`, trong đó `xay_dung_tien_do` lại gọi `tinh_ty_le_hoan_thanh` ở phần trước. Luồng dữ liệu có thể mô tả:

```mermaid
flowchart TD
    A["required và completed"] --> B["dem_bai_da_xong()"]
    A --> C["total = len(required)"]
    B --> D["done = số bài bắt buộc đã xong"]
    C --> E["xay_dung_tien_do(done, total)"]
    D --> E
    E --> F["tinh_ty_le_hoan_thanh()"]
    F --> G["dict tiến độ trả về"]
```

### 13.2. Tại sao dùng `set` trong ví dụ?

Nếu nguồn chứa nhiều sự kiện «hoàn thành bài 71», việc đếm từng sự kiện có thể làm tiến độ vượt tổng. Với yêu cầu **đếm bài học phân biệt**, dùng set biểu diễn đúng **tính duy nhất của ID**.

Nhưng nếu nghiệp vụ cần tính **số lần học lại** hoặc **lịch sử làm bài**, phải lưu dữ liệu sự kiện khác; set không thay thế bản ghi lịch sử.

### 13.3. Giới hạn ở ranh giới hệ thống

Hàm ví dụ không xác thực ID có tồn tại trong CSDL hay không. Nó giả định hai tập ID được xây dựng từ dữ liệu đáng tin cậy theo chính sách hệ thống. Nếu đầu vào đi từ JSON ngoài mạng, tầng API cần **kiểm tra kiểu, kích thước, quyền truy cập và nội dung** trước khi xây dựng set và gọi logic.

Thao tác đọc CSDL, xử lý timeout, xác thực người dùng và ghi phản hồi HTTP nên có **lớp điều phối** thích hợp, tránh trộn quá nhiều lý do thay đổi vào một hàm tính tiến độ.

## 14. Chi phí một lời gọi hàm không chỉ là «một phép toán»

Khi phân tích thuật toán, một hàm được gọi nhiều lần có thể **tổng hợp chi phí lớn**, ngay cả khi phần thân nhìn ngắn.

Ví dụ:

```python
def tong_ds(values: list[int]) -> int:
    return sum(values)


data = list(range(1000))
result = tong_ds(data)
```

Với danh sách dài `n`, `sum(values)` phải đọc và cộng các phần tử, nên chi phí thời gian **`O(n)`** trong mô hình phép cộng/truy cập hằng số. Không thể xem `tong_ds(data)` là `O(1)` chỉ vì hàm có một dòng.

### 14.1. Khi hàm được gọi trong vòng lặp

```python
def tong_tat_ca_tien_to(a: list[int]) -> list[int]:
    result = []
    for end in range(1, len(a) + 1):
        result.append(sum(a[:end]))
    return result
```

Nếu danh sách dài `n`, mỗi vòng tạo slice tiền tố dài `end` và cộng nó. Tổng công việc:

$$
1+2+\cdots+n=\frac{n(n+1)}2=\Theta(n^2).
$$

Một cách tốt hơn là giữ tổng tích lũy:

```python
def tong_tien_to_tuyen_tinh(a: list[int]) -> list[int]:
    result = []
    running = 0
    for x in a:
        running += x
        result.append(running)
    return result


print(tong_tien_to_tuyen_tinh([2, 3, 5]))  # [2, 5, 10]
```

Hàm thứ hai dùng **`O(n)` thời gian** và `O(n)` bộ nhớ cho danh sách kết quả. Bài học: **tên hàm che chi tiết hiện thực**, nhưng người phân tích chi phí vẫn phải tính công việc bên trong khi xét hiệu năng.

### 14.2. Khi nào cần đo hiệu năng?

Big-O nói về tốc độ tăng chi phí theo `n` trong một mô hình. Thời gian thực còn chịu ảnh hưởng của interpreter, bộ nhớ, I/O, cache và các hoạt động hệ thống. Với hàm gọi CSDL hoặc mạng, **độ trễ bên ngoài** có thể lớn hơn hẳn chi phí vài câu lệnh Python. Cần vừa phân tích thuật toán vừa đo trên môi trường đích, không suy ra mili giây từ số dòng mã.

## 15. Thiết kế hàm dễ kiểm thử và bảo trì

### 15.1. Một hàm nên có trách nhiệm rõ

Những tên sau gợi ý công việc:

| Tên | Hợp đồng cần mô tả |
| --- | --- |
| `kiem_tra_du_dieu_kien(diem, nguong)` | Trả Boolean; miền điểm và ngưỡng |
| `tinh_ty_le_hoan_thanh(done, total)` | Trả tỷ lệ; xử lý `total=0` |
| `lay_hoc_vien_theo_id(id)` | Có truy vấn CSDL? Không tìm thấy thì sao? |
| `luu_dang_ky(enrollment)` | Có tác động phụ? Cần giao dịch? |
| `sap_xep_bai_hoc(rows)` | Trả list mới hay sửa tại chỗ? Thứ tự theo cột nào? |

Một hàm tên `xu_ly_du_lieu` không nói rõ gì về kết quả hoặc tác động phụ. Chọn tên để người đọc có thể **dự đoán ý nghĩa**, rồi dùng tài liệu và kiểm thử để xác nhận.

### 15.2. Docstring mô tả hành vi quan trọng

```python
def gioi_han_diem(diem: int, min_diem: int, max_diem: int) -> int:
    """Giữ điểm trong khoảng đóng [min_diem, max_diem].

    Yêu cầu: min_diem <= max_diem.
    Không thay đổi đối số; trả một số nguyên.
    """
    if min_diem > max_diem:
        raise ValueError("Khoảng không hợp lệ")
    return min(max(diem, min_diem), max_diem)


print(gioi_han_diem(120, 0, 100))  # 100
print(gioi_han_diem(-5, 0, 100))   # 0
```

Docstring trên mô tả **ý nghĩa của hai biên** và trường hợp lỗi; đây là thông tin đáng giá hơn việc lặp lại đúng cú pháp của thân hàm bằng văn xuôi.

### 15.3. Kiểm thử độc lập các hàm thuần

```python
def kiem_thu_ty_le() -> None:
    assert tinh_ty_le_hoan_thanh(0, 0) == 0.0
    assert tinh_ty_le_hoan_thanh(0, 4) == 0.0
    assert tinh_ty_le_hoan_thanh(2, 4) == 0.5
    assert tinh_ty_le_hoan_thanh(4, 4) == 1.0

    try:
        tinh_ty_le_hoan_thanh(5, 4)
    except ValueError:
        pass
    else:
        raise AssertionError("Thiếu lỗi khi số bài xong vượt tổng")
```

Ví dụ dùng `assert` để minh họa các điều kiện kiểm thử. Khi chạy Python với chế độ tối ưu, câu lệnh `assert` có thể bị vô hiệu hóa; **không dùng assert thay cho validation bắt buộc trong ứng dụng sản xuất**.

### 15.4. Chọn trường hợp biên

Một bộ kiểm thử nên gồm:

- **Đầu vào rỗng** hoặc tổng bằng 0.
- **Một phần tử**, giá trị nhỏ nhất/lớn nhất hợp lệ.
- Giá trị **ngay dưới, đúng bằng và ngay trên ngưỡng**.
- **Sai kiểu**, giá trị âm, vượt giới hạn.
- Đối tượng mutable **truyền lại trong nhiều lần gọi**.
- Một chuỗi gọi hàm liên tiếp để phát hiện **trạng thái ngoài ý muốn**.

Kiểm thử hữu hạn giúp phát hiện lỗi; còn **lập luận tiền điều kiện–hậu điều kiện** giải thích vì sao thuật toán đúng trên toàn miền đã định.

## 16. Một số lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhầm tham số với đối số | Giải thích sai dữ liệu nhận tại lời gọi | Phân biệt định nghĩa với lời gọi |
| Nhầm `print` và `return` | Hàm in ra nhưng nơi gọi nhận `None` | Trả dữ liệu bằng `return`; in ở tầng giao diện |
| Quên một nhánh `return` | Một số trường hợp trả `None` không mong muốn | Xét mọi đường điều khiển và hậu điều kiện |
| Đảo vị trí hai đối số cùng kiểu | Phép tính đúng cú pháp nhưng sai ý nghĩa | Dùng keyword argument hoặc kiểu/đối tượng rõ |
| Lặp mutable default `[]` | Dữ liệu của lần gọi trước xuất hiện ở lần sau | Dùng `None`/sentinel và tạo mới trong hàm |
| Tưởng gán `x = ...` thay đổi biến nơi gọi | Kết quả bên ngoài không đổi | Phân biệt gán tên cục bộ với thay đối tượng |
| Vô tình sửa list/dict đầu vào | Hàm có tác động phụ ngoài hợp đồng | Trả đối tượng mới hoặc ghi rõ mutation |
| Dùng `.get(key) is None` để kết luận không có khóa | Không phân biệt giá trị `None` với khóa vắng | Dùng `key in mapping` hoặc sentinel |
| Coi chú thích kiểu là kiểm tra kiểu chạy | Dữ liệu sai có thể đi vào logic | Validation ở ranh giới |
| Hàm đọc biến toàn cục ẩn | Khó tái hiện kết quả và kiểm thử | Truyền phụ thuộc qua tham số nếu phù hợp |
| Đệ quy thiếu trường hợp cơ sở | Có thể lặp vô hạn hoặc chạm giới hạn stack | Xác định đại lượng tiến triển |
| Coi lời gọi hàm luôn `O(1)` | Đánh giá thiếu chi phí vòng lặp/I/O bên trong | Phân tích chi phí thân hàm và các hàm con |
| Bắt mọi ngoại lệ rồi trả giá trị bình thường | Che lỗi dữ liệu hoặc hạ tầng | Chỉ xử lý những lỗi có chính sách rõ ràng |
| Tên hàm không phản ánh tác động phụ | Nơi gọi không biết hàm thay đổi trạng thái | Đặt tên/ghi hợp đồng và phân lớp xử lý |

## 17. Bài tập tự luyện có đáp án gợi ý

### Bài 1 — Nhận diện tham số và đối số

Cho:

```python
def tinh_tich(a, b):
    return a * b

ket_qua = tinh_tich(6, 7)
```

Hãy chỉ ra tên hàm, tham số, đối số và giá trị của `ket_qua`.

**Đáp án:** tên hàm `tinh_tich`; tham số `a` và `b`; đối số `6` và `7`; kết quả trả về `42`, được gán vào `ket_qua`.

### Bài 2 — `print` khác `return`

Hai hàm:

```python
def f(x):
    print(x + 1)


def g(x):
    return x + 1
```

Điều gì xảy ra khi chạy `a=f(4)` và `b=g(4)`?

**Đáp án:** `f(4)` in `5` nhưng trả `None`, nên `a is None`. `g(4)` không tự in, nhưng `b=5`.

### Bài 3 — Đối số vị trí và theo tên

Với `def hieu(a, b): return a-b`, hãy cho biết kết quả của `hieu(10,3)` và `hieu(b=3,a=10)`. Trường hợp `hieu(10,a=4,b=2)` có hợp lệ không?

**Đáp án:** hai lời gọi đầu cùng trả `7`. Lời gọi cuối không hợp lệ do tham số `a` nhận hai đối số.

### Bài 4 — Giá trị mặc định mutable

Giải thích vì sao hai lời gọi `them_sai("A")` và `them_sai("B")` của hàm phần 5 có thể trả các list không độc lập. Hãy viết lại bằng `None`.

**Gợi ý:** list mặc định được tạo khi định nghĩa hàm, rồi được dùng lại. Phiên bản đúng tạo list mới bên trong hàm khi `items is None`.

### Bài 5 — Gán lại hay mutation?

Dự đoán kết quả:

```python
def a(ds):
    ds.append(4)


def b(ds):
    ds = [9]


x = [1, 2]
a(x)
b(x)
print(x)
```

**Đáp án:** `[1,2,4]`. Hàm `a` sửa list chung; hàm `b` chỉ gán lại tên tham số cục bộ.

### Bài 6 — Phạm vi và closure

Với `kiem_tra_60 = tao_bo_kiem_tra(60)` ở phần 7, hãy tính `kiem_tra_60(60)` và `kiem_tra_60(59)`. Vì sao giá trị ngưỡng vẫn được dùng sau khi `tao_bo_kiem_tra` kết thúc?

**Đáp án:** kết quả lần lượt `True` và `False`. Hàm được trả về giữ liên kết cần thiết với phạm vi bao ngoài thông qua **closure**.

### Bài 7 — Thiết kế hợp đồng cho tỷ lệ

Một hàm nhận số bài đã hoàn thành và tổng bài học. Hãy nêu tiền điều kiện, hậu điều kiện, xử lý khi tổng bằng 0, và ví dụ phản hồi khi `da_xong > tong_bai`.

**Gợi ý:** đặt `0 ≤ da_xong ≤ tong_bai`; nếu `tong_bai>0` trả `da_xong/tong_bai` trong `[0,1]`. Với tổng 0 phải chọn quy tắc nghiệp vụ rõ; bản trong bài trả 0.0. Khi hoàn thành vượt tổng, báo `ValueError`.

### Bài 8 — Hàm nhận hàm

Viết lời gọi `sorted` để sắp xếp các số nguyên theo **giá trị tuyệt đối tăng dần**, dùng `abs` làm đối số `key`. Ví dụ dữ liệu `[-7, 2, -1]` cho kết quả nào?

**Đáp án:**

```python
print(sorted([-7, 2, -1], key=abs))  # [-1, 2, -7]
```

`abs` là đối tượng hàm được truyền vào, không phải lời gọi `abs()` không có đối số.

### Bài 9 — Đệ quy và kết thúc

Hãy lần vết `giai_thua(3)` và chỉ ra đại lượng bảo đảm đệ quy kết thúc. Điều gì xảy ra nếu bỏ trường hợp `n==0`?

**Đáp án:** `giai_thua(3)` gọi các giá trị 2, 1, 0 rồi trả ngược `1,1,2,6`. Với `n≥0`, tham số giảm 1 và cuối cùng đạt 0. Nếu không có cơ sở, các lời gọi có thể tiếp tục không dừng theo công thức, tới khi chạm giới hạn đệ quy hoặc lỗi khác.

### Bài 10 — Chi phí các lần gọi hàm lồng

Hàm `tong_tat_ca_tien_to` ở phần 14 gọi `sum(a[:end])` với `end` tăng từ 1 đến `n`. Hãy tính tổng số phần tử được cộng trong mô hình đơn giản và so với bản tích lũy.

**Đáp án:** bản đầu cộng tổng cộng `n(n+1)/2=\Theta(n^2)` phần tử qua các lần gọi; bản tích lũy xét mỗi phần tử một lần nên `\Theta(n)` thời gian trong mô hình cơ bản.

### Bài 11 — Tách logic khỏi cơ sở dữ liệu

Một endpoint vừa đọc học viên từ CSDL, tính tiến độ, in log và trả JSON. Hãy đề xuất hai hoặc ba hàm có trách nhiệm tách biệt để kiểm thử phần tính mà không cần CSDL thật.

**Gợi ý:** hàm `lay_du_lieu_tien_do(hoc_vien_id)` thực hiện I/O; hàm `tinh_tien_do_tu_tap(required, completed)` tính thuần và trả dict; tầng endpoint xác thực, phối hợp I/O và serialize phản hồi. Các lỗi truy vấn và quyền truy cập phải được xử lý ở ranh giới phù hợp.

### Bài 12 — Thiết kế tham số keyword-only

Định nghĩa hàm nhận `price` và ngưỡng giảm `discount_percent` sao cho phần trăm giảm **bắt buộc truyền theo tên**. Viết một lời gọi hợp lệ và một lời gọi không hợp lệ.

**Gợi ý:**

```python
def tinh_gia_sau_giam(price: float, *, discount_percent: float) -> float:
    if price < 0 or not 0 <= discount_percent <= 100:
        raise ValueError("Giá hoặc phần trăm giảm không hợp lệ")
    return price * (1 - discount_percent / 100)


print(tinh_gia_sau_giam(100, discount_percent=20))  # 80.0
# tinh_gia_sau_giam(100, 20)  # TypeError
```

## 18. Bảng kiểm trước khi đưa hàm vào chương trình thật

1. **Nhiệm vụ:** tên hàm có phản ánh đúng công việc và giới hạn trách nhiệm không?
2. **Tham số:** mỗi tham số mang ý nghĩa gì, kiểu nào, có bắt buộc không, có mặc định không?
3. **Đối số:** thứ tự truyền và tên keyword có rõ, tránh trùng/thiếu đối số không?
4. **Đầu ra:** hàm **trả giá trị** hay chỉ tạo tác động phụ? Có phân biệt `None` với 0/rỗng/không tồn tại không?
5. **Nhánh điều khiển:** mọi đường thực hiện bình thường có trả đúng hậu điều kiện không?
6. **Dữ liệu mutable:** hàm có được phép sửa list/dict/đối tượng đầu vào không; nơi gọi có hiểu điều đó không?
7. **Mặc định:** có tránh dùng đối tượng mutable làm giá trị mặc định khi không muốn dùng chung không?
8. **Phạm vi:** có phụ thuộc toàn cục, closure hoặc trạng thái ẩn cần được công bố không?
9. **Hợp đồng:** tiền điều kiện, hậu điều kiện, ngoại lệ và trường hợp biên đã được định nghĩa chưa?
10. **I/O:** phần tính toán có tách khỏi truy vấn, mạng, tệp và log khi cần kiểm thử độc lập không?
11. **Chi phí:** đã tính công việc bên trong các hàm con và số lần gọi, không chỉ đếm dòng mã chưa?
12. **Kiểm thử:** đã thử rỗng, một phần tử, đúng ngưỡng, sai kiểu, lỗi và nhiều lần gọi liên tiếp chưa?
13. **Tương thích:** nếu đổi tên tham số, mặc định hoặc kiểu trả về, các nơi đang gọi có bị ảnh hưởng không?

**Ghi nhớ:** **tham số** là tên đầu vào trong định nghĩa hàm; **đối số** là dữ liệu được cung cấp lúc gọi; **`return`** đưa kết quả về nơi gọi, khác với `print` và khác với tác động phụ. Một hàm hữu ích không chỉ «chạy được», mà còn có **hợp đồng rõ**, xử lý đúng các ranh giới, minh bạch về mutation và I/O, có thể tái sử dụng và kiểm thử. Tách các quy tắc xử lý thành hàm là nền tảng để xây dựng thuật toán, cấu trúc dữ liệu và chương trình hoạt động đáng tin cậy trên hệ điều hành, mạng và cơ sở dữ liệu.
