# Phạm vi tên, che khuất tên và thời gian sống của dữ liệu

> **Chương:** Nền tảng lập trình  
> **Trọng tâm:** Hiểu tên được định nghĩa và tra cứu ở đâu, vì sao các tên giống nhau có thể chỉ những giá trị khác nhau, cách hàm lồng nhau giữ trạng thái, và vì sao một đối tượng hoặc tài nguyên có thể sống lâu hơn tên biến xuất hiện trong mã nguồn. Các ví dụ chính sử dụng Python 3; những ngôn ngữ khác có quy tắc riêng.

Giả sử một chương trình quản lý thư viện có biến `so_sach = 10`. Một hàm cũng đặt tên `so_sach` cho một giá trị tạm:

```python
so_sach = 10


def in_ton_kho() -> int:
    so_sach = 3
    return so_sach


assert in_ton_kho() == 3
assert so_sach == 10
```

Vì sao hai tên cùng viết `so_sach` lại có giá trị khác nhau? Và nếu hàm trả về một danh sách thay vì một số nguyên, danh sách ấy có biến mất khi hàm kết thúc không?

Để trả lời, cần phân biệt **ba vấn đề**:

1. **Phạm vi tên** (*scope*): nơi trong chương trình có thể tham chiếu tên.
2. **Liên kết tên** (*binding*) và **che khuất tên** (*shadowing*): một tên được gắn với đối tượng nào, tên ở phạm vi gần hơn có thể làm tên ở phạm vi ngoài khó truy cập ra sao.
3. **Thời gian sống** (*lifetime*): đối tượng và tài nguyên còn tồn tại hoặc còn được sử dụng trong bao lâu.

Những vấn đề này liên quan nhau nhưng **không đồng nhất**. Tên cục bộ có thể hết phạm vi, trong khi đối tượng mà nó từng trỏ tới vẫn còn sống do được trả về hoặc được giữ trong một closure.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tên**, **giá trị**, **đối tượng**, **phạm vi**, **liên kết**, **thời gian sống** và **tác dụng phụ**.
2. Dự đoán cách Python tìm tên theo nguyên tắc **LEGB**: Local, Enclosing, Global, Builtins.
3. Giải thích khi nào một tên trong hàm là cục bộ và vì sao có thể phát sinh `UnboundLocalError`.
4. Nhận diện **che khuất tên**, đặc biệt khi tên cục bộ trùng với tên ở phạm vi ngoài hoặc tên hàm dựng sẵn.
5. Dùng `global` và `nonlocal` đúng ngữ nghĩa, hiểu các hệ quả đối với việc quản lý trạng thái.
6. Giải thích **closure**, hành vi **late binding**, và cách duy trì trạng thái mà không dùng biến toàn cục.
7. Phân biệt **gán lại tên** và **sửa đối tượng có thể biến đổi** khi nhiều tên cùng tham chiếu đối tượng.
8. Giải thích vì sao `del` không luôn hủy đối tượng ngay, và vì sao thời gian sống của **tệp, khóa, kết nối mạng** cần quản lý riêng với biến.
9. Phát hiện lỗi do trạng thái dùng chung trong hàm, lớp, chương trình nhiều luồng và tác vụ bất đồng bộ.
10. Đưa ra kiểm thử, bất biến và nguyên tắc thiết kế để giới hạn phạm vi trạng thái, giảm rò rỉ tài nguyên và làm chương trình dễ suy luận.

## 2. Tên, liên kết và đối tượng: ba lớp không nên trộn

Xét:

```python
ma_sach = "BK-127"
so_luong = 5
danh_sach = ["BK-127", "BK-128"]
```

Ở đây:

- `ma_sach`, `so_luong` và `danh_sach` là **tên** (*names*).
- `"BK-127"`, `5` và danh sách là những **đối tượng/giá trị** được xử lý.
- Phép `=` tạo hoặc thay đổi **liên kết giữa tên và đối tượng** tại phạm vi thích hợp.

Mô hình khái niệm:

```text
Môi trường tên:
    ma_sach   ──────> đối tượng str "BK-127"
    so_luong  ──────> đối tượng int 5
    danh_sach ──────> đối tượng list ["BK-127", "BK-128"]
```

Một tên **không phải** bản thân đối tượng. Đổi tên đang tham chiếu đối tượng nào cũng không mặc nhiên thay đổi đối tượng cũ.

### 2.1. Hai tên có thể chỉ cùng một đối tượng

```python
a = ["A", "B"]
b = a

assert b is a
assert b == ["A", "B"]

b.append("C")
assert a == ["A", "B", "C"]
```

Phép `b = a` không sao chép list. Cả hai tên cùng tham chiếu một list; `b.append` sửa list nên đọc qua `a` cũng thấy thay đổi.

### 2.2. Gán lại một tên không nhất thiết sửa đối tượng cũ

```python
a = ["A", "B"]
b = a
b = ["X"]

assert a == ["A", "B"]
assert b == ["X"]
assert a is not b
```

Hành động `b = ["X"]` gắn `b` với list mới; list cũ vẫn được `a` tham chiếu.

### 2.3. Phạm vi là quy tắc nhìn thấy tên, không phải vị trí bộ nhớ

Một tên có thể có phạm vi cục bộ của hàm, nhưng đối tượng nó trỏ tới có thể:

- Là đối tượng mới được tạo trong hàm.
- Là đối tượng đã tồn tại được truyền vào qua tham số.
- Là đối tượng được nhiều tên ở các phạm vi khác nhau cùng tham chiếu.

Vì vậy “biến cục bộ” không đồng nghĩa “dữ liệu mà nó trỏ tới chỉ có một bản, chỉ được một hàm sử dụng hoặc chắc chắn biến mất khi hàm kết thúc”.

## 3. Phạm vi tên là gì?

**Phạm vi** (*scope*) mô tả vùng chương trình mà một tên được tra cứu theo những quy tắc ngôn ngữ. **Không gian tên** (*namespace*) là ánh xạ từ tên tới các liên kết, chẳng hạn không gian tên của một module hoặc của một lần gọi hàm.

Trong ví dụ:

```python
nguong_mac_dinh = 5


def co_du_sach(so_ban: int) -> bool:
    nguong_tam = nguong_mac_dinh
    return so_ban >= nguong_tam


assert co_du_sach(7) is True
assert co_du_sach(3) is False
```

- `nguong_mac_dinh` được gán ở mức **module**.
- `so_ban` là **tham số**, đóng vai trò tên cục bộ cho mỗi lần gọi.
- `nguong_tam` là tên được gán **bên trong hàm**, nên là tên cục bộ của hàm.
- Hàm vẫn có thể đọc `nguong_mac_dinh` từ module vì không có tên cục bộ tương ứng che khuất nó.

### 3.1. Phạm vi từ vựng và phạm vi động

Trong phần lớn trường hợp Python, các hàm lồng nhau sử dụng **phạm vi từ vựng** (*lexical/static scoping*): vị trí hàm **được định nghĩa trong mã nguồn** quyết định những phạm vi ngoài nào nó có thể tham chiếu.

Ví dụ:

```python
ten = "module"


def tao_ham():
    ten = "bao quanh"

    def doc_ten():
        return ten

    return doc_ten


ham = tao_ham()
assert ham() == "bao quanh"
```

Khi gọi `ham()` ở bên ngoài `tao_ham`, nó vẫn đọc giá trị từ **phạm vi hàm bao quanh lúc định nghĩa**, không tự động đọc `ten="module"` tại vị trí gọi.

Ngược lại, ở một ngôn ngữ hoặc cơ chế dùng **phạm vi động**, việc tra tên có thể dựa vào chuỗi lời gọi hiện hành. Không nên áp dụng cách hiểu “hàm sẽ lấy biến gần nhất trên call stack” cho closure Python.

### 3.2. Thời gian sống không phải phạm vi

Một tên `x` bên trong hàm thường chỉ được tra trực tiếp trong hàm đó. Nhưng nếu hàm trả về đối tượng:

```python
def tao_danh_sach() -> list[int]:
    temp = [1, 2, 3]
    return temp


ket_qua = tao_danh_sach()
assert ket_qua == [1, 2, 3]
```

Sau khi `tao_danh_sach()` kết thúc, tên `temp` không còn được dùng như biến cục bộ của lời gọi đã xong; **list vẫn tồn tại** vì `ket_qua` giữ tham chiếu tới nó.

Đây là phân biệt xuyên suốt bài học: **phạm vi cho biết tên có thể được tra ở đâu; thời gian sống của đối tượng phụ thuộc cách đối tượng được giữ và quản lý**.

## 4. Quy tắc LEGB của Python

Để tra một tên trong biểu thức bên trong hàm, quy tắc nhập môn **LEGB** là:

1. **L — Local:** phạm vi cục bộ của hàm đang chạy.
2. **E — Enclosing:** các phạm vi hàm bao quanh theo định nghĩa từ vựng, từ trong ra ngoài.
3. **G — Global:** không gian tên của module nơi hàm được định nghĩa.
4. **B — Builtins:** những tên dựng sẵn như `len`, `sum`, `print`.

```mermaid
flowchart TD
    N["Tra một tên trong hàm"] --> L{"Tồn tại liên kết Local?"}
    L -- "Có" --> RL["Dùng tên cục bộ"]
    L -- "Không" --> E{"Có liên kết trong Enclosing?"}
    E -- "Có" --> RE["Dùng tên ở hàm bao quanh"]
    E -- "Không" --> G{"Có liên kết ở module?"}
    G -- "Có" --> RG["Dùng tên ở module"]
    G -- "Không" --> B{"Có tên dựng sẵn?"}
    B -- "Có" --> RB["Dùng builtin"]
    B -- "Không" --> ERR["NameError"]
```

Sơ đồ giúp nhớ **thứ tự tra cứu**. Tuy nhiên, việc Python xác định tên nào là *local* còn phụ thuộc cú pháp gán trong toàn bộ thân hàm; một tên đã được phân loại local nhưng chưa có giá trị có thể gây `UnboundLocalError` thay vì được tra tiếp ở phạm vi ngoài.

### 4.1. Minh họa bốn mức

```python
nguon = "global"


def ben_ngoai():
    nguon = "enclosing"

    def ben_trong():
        nguon = "local"
        return nguon

    return ben_trong()


assert ben_ngoai() == "local"
assert nguon == "global"
assert len([1, 2]) == 2  # len: tên dựng sẵn nếu không bị che khuất.
```

Nếu bỏ phép gán local trong `ben_trong`, hàm tìm `nguon` ở enclosing và nhận `"enclosing"`. Nếu bỏ cả liên kết enclosing, hàm tiếp tục tìm ở module và nhận `"global"`.

### 4.2. Không gian tên global là của **module định nghĩa hàm**

Trong Python, từ `global` không có nghĩa “mọi module trong ứng dụng dùng chung một biến”. Hàm tra tên ở không gian tên của **module chứa định nghĩa hàm**, không tự lấy các tên cùng cách viết trong module gọi nó.

Khi chia chương trình thành nhiều module, các module có thể có tên `config` khác nhau. Việc viết `global config` trong module A chỉ cho phép gán tên `config` của **module A**, không tự sửa mọi tên `config` trong các module khác.

### 4.3. LEGB là mô hình cơ bản, không bao trùm mọi cú pháp

Thân định nghĩa **lớp**, **comprehension**, **exception handler** và **biểu thức gán** có quy tắc chi tiết riêng. LEGB rất hữu ích để hiểu hàm lồng nhau, nhưng không nên thay thế việc kiểm tra ngữ nghĩa cú pháp cụ thể.

## 5. Biến cục bộ, tham số và lỗi `UnboundLocalError`

### 5.1. Mỗi lần gọi hàm có các liên kết cục bộ riêng

```python
def tinh_thue(gia: int, ty_le: float) -> float:
    tien_thue = gia * ty_le
    return tien_thue


assert tinh_thue(100, 0.1) == 10.0
assert tinh_thue(200, 0.1) == 20.0
```

`gia`, `ty_le` và `tien_thue` là tên cục bộ trong mỗi lần gọi. Hai lần gọi có thể tồn tại đồng thời trong những tình huống đệ quy/bất đồng bộ; không nên coi chúng là cùng một ô lưu trạng thái dùng chung chỉ vì cùng tên.

### 5.2. Gán trong hàm làm Python phân loại tên là local

Xét:

```python
so_ban = 10


def tang_sai():
    so_ban = so_ban + 1
    return so_ban
```

Nếu gọi `tang_sai()`, Python phát sinh `UnboundLocalError`. Tại sao?

- Trong thân hàm có phép gán `so_ban = ...`.
- Khi phân tích hàm, Python xem `so_ban` là **tên cục bộ**, trừ khi có khai báo phạm vi thích hợp.
- Nhưng lúc đánh giá vế phải `so_ban + 1`, tên cục bộ ấy **chưa được gán giá trị**.
- Vì vậy Python **không tự động quay ra tên global** cùng cách viết.

Vấn đề không phải global có tồn tại hay không; vấn đề là một tên local **được đọc trước khi có liên kết hợp lệ**.

### 5.3. Phép gán trong một nhánh cũng ảnh hưởng cả hàm

```python
x = 99


def doc_x(co_gan: bool) -> int:
    if co_gan:
        x = 5
    return x
```

`doc_x(True)` trả 5; nhưng `doc_x(False)` gây `UnboundLocalError`. Dù nhánh gán không chạy, **sự xuất hiện của phép gán trong thân hàm** khiến `x` được xem là local.

**Cách sửa** không nhất thiết là dùng `global`. Nếu `x` thực sự là trạng thái cục bộ, hãy đảm bảo mọi đường đi cần đọc nó đều đã gán:

```python
def doc_x_an_toan(co_gan: bool) -> int:
    x = 0
    if co_gan:
        x = 5
    return x


assert doc_x_an_toan(True) == 5
assert doc_x_an_toan(False) == 0
```

Nếu muốn đọc cấu hình module mà không sửa, tránh gán vào tên đó trong hàm; nếu muốn thay đổi trạng thái ngoài, hãy thiết kế rõ nơi sở hữu trạng thái.

### 5.4. Tham số không phải biến global

```python
nguong = 5


def du_quyen(nguong: int) -> bool:
    return nguong > 0


assert du_quyen(10) is True
assert du_quyen(0) is False
assert nguong == 5
```

Tham số `nguong` là local của lời gọi, **che khuất** tên `nguong` ở module. Truyền `10` không làm biến module đổi thành 10.

### 5.5. Khởi tạo trước khi sử dụng

Không nên dựa vào việc “có một biến cùng tên ở phía trên file” để khắc phục local chưa khởi tạo. Cần phân biệt rõ:

- Biến thật sự **cục bộ** thì khởi tạo trên mọi đường đi dẫn đến đọc.
- Biến thật sự **trạng thái chung** thì phải có cơ chế sở hữu và đồng bộ.
- Biến chỉ cần làm **đầu vào** thì truyền qua tham số.

Trong mã có nhiều nhánh, việc dùng tham số và trả giá trị mới thường làm luồng trạng thái dễ kiểm chứng hơn việc âm thầm sửa tên ở phạm vi khác.

## 6. Che khuất tên (*shadowing*)

**Che khuất tên** xảy ra khi một tên ở phạm vi gần hơn làm việc tra một tên ở phạm vi ngoài cùng cách viết không còn tới tên ngoài theo cách thông thường.

### 6.1. Che khuất giữa module và hàm

```python
ti_le_giam = 0.1


def tinh_tien(gia: float) -> float:
    ti_le_giam = 0.2
    return gia * (1 - ti_le_giam)


assert tinh_tien(100.0) == 80.0
assert ti_le_giam == 0.1
```

Tên `ti_le_giam` trong hàm không thay đổi giá trị ở module. Điều này có thể **đúng theo chủ đích** (mỗi hàm có thông số riêng) hoặc là bug nếu lập trình viên nghĩ đang cập nhật biến dùng chung.

### 6.2. Che khuất tên dựng sẵn

Một lỗi phổ biến là đặt tên biến trùng tên hàm dựng sẵn:

```python
def tong_sach(so_luong: list[int]) -> int:
    sum = 0
    for x in so_luong:
        sum += x
    return sum
```

Hàm này tự tính được tổng; nhưng bên trong, tên `sum` đã là một **biến số nguyên**. Nếu sau đó gọi `sum([1,2])` trong cùng phạm vi, chương trình gặp `TypeError` vì đang cố gọi số nguyên như hàm.

Tên nên dùng:

```python
def tong_sach_an_toan(so_luong: list[int]) -> int:
    tong = 0
    for x in so_luong:
        tong += x
    return tong


assert tong_sach_an_toan([2, 3, 4]) == 9
```

Một số tên dựng sẵn dễ vô tình che khuất: `list`, `dict`, `str`, `set`, `len`, `sum`, `max`, `min`, `id`, `input`, `type`.

### 6.3. Che khuất không giống gán lại

```python
status = "module"


def f():
    status = "local"  # Tạo liên kết local.
    return status


assert f() == "local"
assert status == "module"
```

Gán lại `status` **ở cùng phạm vi** sẽ thay đổi tên hiện có trong phạm vi đó. Nhưng khi hàm tạo local cùng tên với global, đó là **hai liên kết ở hai phạm vi khác nhau**.

### 6.4. Vì sao che khuất đôi khi có lợi?

Không phải lúc nào cũng phải đặt tên biến duy nhất trong toàn bộ dự án. Hàm độc lập có thể dùng tham số `index` hoặc `value` mà không cần nghĩ tới mọi tên ở module khác.

Phạm vi hẹp cho phép **tái sử dụng tên có ý nghĩa cục bộ**, giảm việc phải quản lý một không gian tên khổng lồ. Mục tiêu là tránh che khuất khiến người đọc hoặc công cụ **nhầm đối tượng đang được dùng**, đặc biệt khi trùng tên hàm dựng sẵn hay tên trạng thái quan trọng.

## 7. Từ khóa `global`: gán vào tên ở module

Thông thường, phép gán trong hàm tạo liên kết local. Nếu muốn **gán lại một tên trong không gian tên module nơi hàm được định nghĩa**, Python cho phép khai báo `global`.

```python
so_lan_truy_cap = 0


def ghi_nhan_truy_cap() -> None:
    global so_lan_truy_cap
    so_lan_truy_cap += 1


ghi_nhan_truy_cap()
ghi_nhan_truy_cap()
assert so_lan_truy_cap == 2
```

Khai báo `global so_lan_truy_cap` cho biết các phép đọc/gán tên này trong hàm tham chiếu **tên ở module**, không tạo local mới.

### 7.1. Đọc global không cần khai báo `global` nếu không gán lại tên

```python
THUE_SUAT = 0.1


def tinh_thue(gia: float) -> float:
    return gia * THUE_SUAT


assert tinh_thue(200.0) == 20.0
```

Hàm chỉ **đọc** tên module `THUE_SUAT`. Không có phép gán cùng tên trong hàm nên Python có thể tra ở G trong LEGB.

### 7.2. `global` không làm thao tác trở nên an toàn đồng thời

Đoạn `so_lan_truy_cap += 1` gồm logic đọc, tính và cập nhật; dấu `+=` không tự bảo đảm một thao tác **nguyên tử** khi nhiều tác nhân có thể thực hiện xen kẽ.

Nếu bộ đếm có ý nghĩa nghiệp vụ hoặc cần chính xác ở nhiều luồng/tiến trình, hãy chọn cơ chế đồng bộ hoặc lưu trữ phù hợp, ví dụ khóa trong một chương trình, bộ đếm trong cơ sở dữ liệu hay dịch vụ điều phối.

### 7.3. Vì sao trạng thái global khó kiểm thử?

Giả sử một bài kiểm thử gọi `ghi_nhan_truy_cap()` và mong bộ đếm bằng 1. Nếu bài kiểm thử khác đã gọi hàm trước đó, giá trị có thể là 5. Kết quả phụ thuộc **thứ tự chạy test**.

Một thiết kế tách trạng thái:

```python
def tang_bo_dem(hien_tai: int) -> int:
    return hien_tai + 1


assert tang_bo_dem(0) == 1
assert tang_bo_dem(5) == 6
```

Hàm `tang_bo_dem` không sửa trạng thái bên ngoài, nên dễ kiểm thử độc lập. Trong ứng dụng thật, việc **ghi lại kết quả** vẫn phải có người sở hữu và cơ chế đồng bộ tương ứng.

### 7.4. Một lưu ý khi chia module

Giả sử module A định nghĩa `counter`; module B thực hiện `from A import counter`. Tên `counter` trong B ban đầu được liên kết tới **đối tượng mà A.counter tham chiếu lúc import**. Nếu A về sau gán `counter` thành một số nguyên khác, tên đã import trong B không tự được gán lại theo.

Khi thật sự cần xem trạng thái module A hiện tại, truy cập qua **module object**, chẳng hạn `A.counter`, diễn đạt rõ hơn so với sao chép liên kết của một tên bằng `from ... import ...`.

Điều này không có nghĩa mọi module nên chứa biến thay đổi được. Với trạng thái nghiệp vụ phức tạp, một đối tượng quản lý riêng và API rõ ràng thường dễ kiểm soát hơn.

## 8. Từ khóa `nonlocal`: cập nhật tên của hàm bao quanh

Khi hàm được định nghĩa **bên trong một hàm khác**, Python cho phép sử dụng `nonlocal` để gán lại một tên thuộc **phạm vi hàm bao quanh** đã có liên kết.

### 8.1. Một bộ đếm dùng closure

```python
def tao_bo_dem():
    so_lan = 0

    def tang():
        nonlocal so_lan
        so_lan += 1
        return so_lan

    return tang


dem_a = tao_bo_dem()
dem_b = tao_bo_dem()

assert dem_a() == 1
assert dem_a() == 2
assert dem_b() == 1
assert dem_a() == 3
```

Mỗi lần gọi `tao_bo_dem()` tạo một trạng thái `so_lan` riêng. Hàm `tang` được trả về có thể tiếp tục đọc và gán tên `so_lan` của **lần gọi bên ngoài tương ứng**, ngay cả sau khi `tao_bo_dem` đã trả về.

### 8.2. `nonlocal` không giống `global`

| Từ khóa | Tên được gán lại ở đâu? | Điều kiện |
| --- | --- | --- |
| Không khai báo | Tên local của hàm nếu hàm có phép gán tên. | Không cần liên kết bên ngoài. |
| `global x` | Không gian tên của module định nghĩa hàm. | Có thể tạo/gán tên ở module theo quy tắc ngôn ngữ. |
| `nonlocal x` | Phạm vi hàm bao quanh gần nhất có liên kết `x` phù hợp. | Phải có liên kết ở một phạm vi hàm bao quanh; không dùng `nonlocal` để trỏ trực tiếp tới module. |

Ví dụ:

```python
x = "module"


def outer():
    x = "outer"

    def inner():
        nonlocal x
        x = "changed"

    inner()
    return x


assert outer() == "changed"
assert x == "module"
```

Ở đây `inner` sửa tên của `outer`, không sửa `x` ở module.

### 8.3. Khi không nên dùng `nonlocal`

Nếu closure có nhiều biến thay đổi, quy tắc thay đổi phức tạp và phải phối hợp nhiều tác nhân, việc che giấu trạng thái bên trong một hàm lồng nhau có thể khó quan sát và kiểm thử.

Trong trường hợp ấy, có thể dùng một đối tượng có giao diện rõ:

```python
class BoDem:
    def __init__(self) -> None:
        self.value = 0

    def tang(self) -> int:
        self.value += 1
        return self.value


dem = BoDem()
assert dem.tang() == 1
assert dem.value == 1
```

Cả closure và đối tượng đều có thể đóng gói trạng thái; chọn cách nào tùy **độ phức tạp, nhu cầu mở rộng và cách kiểm thử**, không phải quy tắc “cứ có trạng thái thì dùng class”.

## 9. Closure: hàm có thể giữ môi trường bao quanh

**Closure** là một hàm được dùng cùng với những liên kết từ **phạm vi từ vựng bao quanh** cần thiết cho nó. Trong Python, một hàm lồng nhau có thể giữ tham chiếu tới các giá trị qua **biến tự do** (*free variables*).

### 9.1. Tạo hàm dựa trên tham số đã nhận

```python
def tao_ham_giam_gia(ti_le: float):
    if not 0 <= ti_le <= 1:
        raise ValueError("Tỉ lệ phải trong [0,1]")

    def ap_dung(gia: float) -> float:
        return gia * (1 - ti_le)

    return ap_dung


giam_10 = tao_ham_giam_gia(0.10)
giam_20 = tao_ham_giam_gia(0.20)

assert giam_10(100.0) == 90.0
assert giam_20(100.0) == 80.0
```

Hàm `ap_dung` có thể được gọi sau khi `tao_ham_giam_gia` đã kết thúc. Nó vẫn tham chiếu tới `ti_le` của phạm vi bao quanh khi được tạo.

### 9.2. Closure không mặc nhiên sao chép giá trị tại thời điểm tạo

Một bẫy thường gặp là **late binding**: biến tự do được tra khi closure **thực thi**, không phải lúc hàm lồng nhau được định nghĩa.

```python
def tao_cac_ham_sai():
    ham: list = []
    for i in range(3):
        ham.append(lambda: i)
    return ham


cac_ham = tao_cac_ham_sai()
assert [f() for f in cac_ham] == [2, 2, 2]
```

Tại sao không phải `[0,1,2]`?

- Trong Python, vòng `for` ở trong hàm **không tạo phạm vi cục bộ mới cho mỗi lần lặp**.
- Các lambda cùng tham chiếu một liên kết `i` trong phạm vi hàm bao quanh.
- Sau vòng lặp, giá trị cuối của `i` là 2; các lambda đều đọc liên kết đó khi được gọi.

### 9.3. Cách sửa 1: cố định giá trị qua tham số mặc định

```python
def tao_cac_ham_dung():
    ham: list = []
    for i in range(3):
        ham.append(lambda i=i: i)
    return ham


assert [f() for f in tao_cac_ham_dung()] == [0, 1, 2]
```

Biểu thức mặc định `i=i` được đánh giá **khi tạo lambda**, gắn mỗi giá trị vào tham số mặc định của hàm tương ứng. Đây là cách ngắn gọn khi giá trị cần giữ là số, chuỗi hay một đối tượng bất biến đơn giản.

Nếu `i` là một đối tượng có thể thay đổi, tham số mặc định giữ **tham chiếu tới đối tượng ấy**, không tự sao chép sâu.

### 9.4. Cách sửa 2: tạo một phạm vi hàm mới cho mỗi lần lặp

```python
def tao_ham_cho_gia_tri(x: int):
    def lay():
        return x
    return lay


cac_ham = [
    tao_ham_cho_gia_tri(i)
    for i in range(3)
]

assert [f() for f in cac_ham] == [0, 1, 2]
```

Mỗi lời gọi `tao_ham_cho_gia_tri(i)` tạo một liên kết tham số `x` **riêng**, nên mỗi closure giữ giá trị đúng của lần gọi đó.

### 9.5. Một closure có thể kéo dài thời gian sống của dữ liệu

```python
def tao_bo_tim_kiem():
    cac_ma = ["BK-127", "BK-128"]

    def co_ma(ma: str) -> bool:
        return ma in cac_ma

    return co_ma


kiem_tra = tao_bo_tim_kiem()
assert kiem_tra("BK-127") is True
assert kiem_tra("BK-999") is False
```

List `cac_ma` tiếp tục còn **có thể truy cập thông qua closure**, nên đối tượng không bị bỏ đi chỉ vì hàm ngoài đã kết thúc. Nếu closure giữ một tập dữ liệu rất lớn, nó có thể khiến bộ nhớ được giữ lâu hơn dự kiến.

Điểm mấu chốt: **thời gian sống của đối tượng được quyết định bởi đường tham chiếu còn tồn tại**, không phải việc tên `cac_ma` có thể được gọi trực tiếp từ bên ngoài hay không.

## 10. Vòng lặp, comprehension, lớp và exception có phạm vi riêng

Quy tắc LEGB giúp hiểu hàm lồng nhau, nhưng một số cấu trúc Python có hành vi riêng. Đặc biệt, không nên đem mô hình khối `{ ... }` của ngôn ngữ khác áp dụng thẳng cho Python.

### 10.1. `if` và `for` không tạo phạm vi khối local mới

```python
def vi_du_vong_lap() -> int:
    for i in range(3):
        ket_qua = i * 2

    return ket_qua


assert vi_du_vong_lap() == 4
```

Tên `i` và `ket_qua` vẫn có thể được dùng **trong phần còn lại của hàm**, vì Python không tạo một phạm vi khối mới cho mỗi `for` hay `if`.

Tuy nhiên, có một bẫy: nếu vòng lặp **không chạy lần nào**, tên chỉ được gán trong vòng có thể chưa có giá trị:

```python
def gia_tri_cuoi(a: list[int]) -> int:
    for x in a:
        cuoi = x
    return cuoi
```

Gọi `gia_tri_cuoi([])` gây `UnboundLocalError` do `cuoi` chưa được gán. Một cách thiết kế rõ hơn:

```python
def gia_tri_cuoi_an_toan(a: list[int]) -> int | None:
    if not a:
        return None
    return a[-1]


assert gia_tri_cuoi_an_toan([]) is None
assert gia_tri_cuoi_an_toan([4, 7]) == 7
```

Nếu `None` có thể là giá trị dữ liệu hợp lệ, một API thực tế cần quy tắc khác để phân biệt “danh sách rỗng” với “phần tử cuối là None”.

### 10.2. Biến vòng của comprehension không rò ra phạm vi chứa

Trong Python 3:

```python
i = 100
binh_phuong = [i * i for i in range(3)]

assert binh_phuong == [0, 1, 4]
assert i == 100
```

Biến lặp `i` của list comprehension có phạm vi riêng theo ngữ nghĩa Python 3, không gán lại `i=100` của phạm vi chứa. Điều này **khác** một vòng `for` thông thường trong cùng phạm vi.

Các cú pháp comprehension và biểu thức gán `:=` có những quy tắc tương tác riêng; khi sử dụng kết hợp chúng, nên đọc đặc tả Python thay vì suy luận đơn giản từ vòng `for`.

### 10.3. Tên exception được xóa sau khối `except`

```python
try:
    int("khong-phai-so")
except ValueError as err:
    thong_bao = str(err)

assert "invalid literal" in thong_bao
```

Trong Python 3, tên được gán qua `except ... as err` **được xóa sau khối except** để tránh giữ các tham chiếu không cần thiết tới exception và traceback. Vì thế không nên dựa vào việc `err` vẫn tồn tại sau khối.

Nếu cần thông tin để ghi log hoặc trả thông báo, hãy **tạo giá trị cần dùng ngay trong khối** như `thong_bao = str(err)`. Không nên giữ toàn bộ traceback hoặc đối tượng exception vô hạn khi chỉ cần một mô tả ngắn.

### 10.4. Thân lớp không phải enclosing scope thông thường của phương thức

```python
ten = "module"


class Hop:
    ten = "class"

    def doc_ten(self) -> str:
        return ten

    def doc_ten_lop(self) -> str:
        return self.ten


hop = Hop()
assert hop.doc_ten() == "module"
assert hop.doc_ten_lop() == "class"
```

Tên `ten` không được khai báo cục bộ trong `doc_ten`, và phương thức **không tự tra tên trong namespace của lớp** như một enclosing function. Vì vậy `doc_ten()` lấy `ten` ở module. Muốn đọc thuộc tính lớp hoặc đối tượng, dùng `self.ten` hoặc tham chiếu lớp phù hợp.

Có các quy tắc chi tiết cho các lớp lồng nhau, comprehension trong lớp và các tính năng mới của ngôn ngữ; ví dụ này chỉ nhằm phân biệt **tên local/global** với **thuộc tính class/instance**.

## 11. Che khuất tên không giống thay đổi đối tượng dùng chung

Một lỗi suy luận khác là coi “tên ở phạm vi khác” đồng nghĩa “đối tượng độc lập”.

### 11.1. Hàm sửa list được truyền vào

```python
ma_sach = ["BK-127"]


def them_ma(ds: list[str], ma: str) -> None:
    ds.append(ma)


them_ma(ma_sach, "BK-128")
assert ma_sach == ["BK-127", "BK-128"]
```

Tên `ds` là **tham số local**; tên `ma_sach` ở module. Nhưng cả hai **tham chiếu cùng một list**, nên sửa qua `ds` làm thay đổi dữ liệu quan sát được qua `ma_sach`.

### 11.2. Gán lại tham số không gán lại tên ở phía gọi

```python
ma_sach = ["BK-127"]


def gan_danh_sach_khac(ds: list[str]) -> None:
    ds = ["BK-999"]


gan_danh_sach_khac(ma_sach)
assert ma_sach == ["BK-127"]
```

Phép `ds = ...` chỉ gán lại tên local `ds` trong hàm, không thay tên `ma_sach` ở module.

### 11.3. Sửa đối tượng bao quanh không cần `nonlocal`

```python
def tao_bo_ghi():
    lich_su: list[str] = []

    def ghi(su_kien: str) -> None:
        lich_su.append(su_kien)

    def doc() -> list[str]:
        return list(lich_su)

    return ghi, doc


ghi, doc = tao_bo_ghi()
ghi("MƯỢN")
ghi("TRẢ")
assert doc() == ["MƯỢN", "TRẢ"]
```

`ghi` chỉ **đọc tên** `lich_su` từ enclosing và **sửa đối tượng list**. Nó **không gán lại tên `lich_su`**, nên không cần `nonlocal`.

Ngược lại, nếu viết `lich_su = lich_su + [su_kien]` trong `ghi` mà không có `nonlocal`, Python sẽ xem `lich_su` là local và báo `UnboundLocalError` khi đọc vế phải.

### 11.4. Cẩn thận khi trả thẳng tham chiếu nội bộ

```python
def tao_bo_ghi_khong_an_toan():
    lich_su = []

    def doc():
        return lich_su  # Trả thẳng list nội bộ.

    return doc


doc = tao_bo_ghi_khong_an_toan()
ds = doc()
ds.append("SỬA TỪ BÊN NGOÀI")
assert doc() == ["SỬA TỪ BÊN NGOÀI"]
```

Nếu API muốn bảo vệ bất biến, có thể trả **bản sao**, **tuple** hoặc cung cấp những phương thức thao tác có kiểm tra phù hợp. “Ẩn tên trong closure” không tự biến dữ liệu mutable thành bất biến.

## 12. Tham số mặc định cũng có thời gian sống

Trong Python, biểu thức **giá trị mặc định của tham số** được đánh giá khi câu lệnh `def` tạo đối tượng hàm, **không đánh giá lại mỗi lần hàm được gọi**.

### 12.1. Bẫy mặc định là một list

```python
def them_sach_sai(ma: str, ds: list[str] = []) -> list[str]:
    ds.append(ma)
    return ds


assert them_sach_sai("BK-127") == ["BK-127"]
assert them_sach_sai("BK-128") == ["BK-127", "BK-128"]
```

Lần gọi thứ hai **không nhận một list rỗng mới**. Hai lần gọi không truyền `ds` cùng sử dụng đối tượng mặc định được tạo từ lúc định nghĩa hàm.

Điều này có thể là một **nguồn chia sẻ trạng thái ngoài ý muốn**. Hàm tưởng là độc lập theo từng lần gọi nhưng lại giữ dữ liệu qua nhiều lần.

### 12.2. Cách sửa thường dùng: mặc định `None`

```python
def them_sach(
    ma: str,
    ds: list[str] | None = None,
) -> list[str]:
    if ds is None:
        ds = []
    ds.append(ma)
    return ds


a = them_sach("BK-127")
b = them_sach("BK-128")
assert a == ["BK-127"]
assert b == ["BK-128"]
assert a is not b
```

Mỗi lần không truyền `ds`, thân hàm tạo list riêng. Nếu người gọi **chủ động truyền một list**, hàm vẫn sửa chính list ấy, như hợp đồng ví dụ quy định.

### 12.3. Dữ liệu mặc định bất biến thường an toàn hơn

```python
def tinh_phi(so_ngay: int, muc_phi: int = 2000) -> int:
    return so_ngay * muc_phi


assert tinh_phi(3) == 6000
```

Ở đây mặc định là số nguyên bất biến, nên không có lỗi list mặc định giữ các phần tử từ lần gọi trước. Tuy nhiên, nếu `muc_phi` là **biểu phí thay đổi theo thời gian**, mã hóa mặc định cứng trong hàm vẫn có thể gây lỗi nghiệp vụ dù không có alias mutable.

### 12.4. Khi trạng thái mặc định được giữ có chủ đích

Một hàm có thể cố ý dùng mặc định mutable làm cache hoặc lưu trạng thái, nhưng điều đó cần hợp đồng rõ và kiểm soát đồng thời. Trong hầu hết API dành cho người học hoặc xử lý request, cách này dễ gây bất ngờ hơn lợi ích.

**Quy tắc:** hãy chọn vòng đời của trạng thái một cách **tường minh**, thay vì vô tình dựa vào thời điểm Python đánh giá tham số mặc định.

## 13. Thời gian sống của tên và thời gian sống của đối tượng

**Phạm vi tên** trả lời câu hỏi “tại đâu tôi có thể tham chiếu tên này?”. **Thời gian sống của đối tượng** trả lời câu hỏi “đối tượng còn tồn tại và được hệ thống giữ lại trong bao lâu?”.

Hai câu hỏi có liên hệ nhưng không cùng đáp án.

### 13.1. Trả về đối tượng từ hàm

```python
def tao_phieu() -> dict[str, str]:
    phieu = {
        "ma": "LN-101",
        "trang_thai": "OPEN",
    }
    return phieu


ket_qua = tao_phieu()
assert ket_qua["ma"] == "LN-101"
```

Tên local `phieu` thuộc một lần gọi hàm đã kết thúc, nhưng đối tượng `dict` vẫn được `ket_qua` giữ tham chiếu. Không có lý do để dữ liệu biến mất ngay sau `return`.

### 13.2. Đối tượng có thể sống thông qua cấu trúc chứa nó

```python
def tao_danh_muc() -> dict[str, list[str]]:
    sach = ["BK-127", "BK-128"]
    return {"ma_sach": sach}


danh_muc = tao_danh_muc()
assert danh_muc["ma_sach"] == ["BK-127", "BK-128"]
```

Đường tham chiếu:

```text
danh_muc ──> dict
              |
              +-- "ma_sach" ──> list ["BK-127", "BK-128"]
```

List vẫn có thể được truy cập **gián tiếp qua dict**, dù tên local `sach` không còn khả dụng từ nơi gọi.

### 13.3. Closure giữ dữ liệu trong môi trường hàm

```python
def tao_ham_doc():
    du_lieu = [10, 20, 30]

    def doc_tong():
        return sum(du_lieu)

    return doc_tong


ham_doc = tao_ham_doc()
assert ham_doc() == 60
```

Hàm `doc_tong` giữ đường tham chiếu tới `du_lieu` của hàm bao quanh. Dù kết thúc lời gọi `tao_ham_doc`, list vẫn có thể tiếp tục tồn tại vì closure còn sử dụng nó.

### 13.4. Đối tượng tồn tại không đồng nghĩa vẫn có tên truy cập được

Trong một chương trình phức tạp, đối tượng có thể được giữ bởi:

- Container như list, dict, set, hoặc thuộc tính của một đối tượng khác.
- Closure hoặc coroutine đang tạm dừng.
- Một tác vụ, callback, bộ nhớ đệm hoặc đăng ký sự kiện.
- Cấu trúc nội bộ của runtime hoặc thư viện.

Một đối tượng có thể còn tồn tại dù **không có tên biến đơn giản** trong phần mã đang xem. Ngược lại, cùng một tên ở một lần gọi hàm mới có thể tham chiếu tới một đối tượng hoàn toàn khác.

## 14. `del`, bộ gom rác và khả năng giữ bộ nhớ ngoài ý muốn

### 14.1. `del` không phải lệnh “hủy ngay đối tượng”

`del name` xóa **liên kết tên** trong namespace thích hợp; nếu đối tượng vẫn còn tham chiếu khác, nó chưa mất khả năng được sử dụng.

```python
a = ["BK-127"]
b = a

del a
b.append("BK-128")

assert b == ["BK-127", "BK-128"]
```

Tên `a` không còn được dùng, nhưng list vẫn tồn tại thông qua `b`.

Tương tự, `del ds[0]` là thao tác **xóa một phần tử khỏi container**, không có nghĩa buộc đối tượng được tham chiếu bởi phần tử đó phải được giải phóng ngay. Nó có thể còn được tham chiếu ở chỗ khác.

### 14.2. Khi nào bộ nhớ có thể được thu hồi?

Python quản lý bộ nhớ tự động. Khi một đối tượng **không còn đường tham chiếu có thể tiếp cận** từ những phần được runtime giữ, nó có thể đủ điều kiện để được thu hồi.

Một số triển khai như CPython sử dụng **đếm tham chiếu** cùng cơ chế thu gom chu trình, nên nhiều đối tượng được giải phóng khá sớm khi không còn tham chiếu. Nhưng không nên viết ứng dụng dựa vào giả định:

> “Sau câu lệnh `del x`, bộ nhớ và mọi tài nguyên phải được giải phóng ngay tại dòng tiếp theo.”

Thời điểm thu gom không phải hợp đồng chung bảo đảm giống nhau trên mọi trình thực thi Python. Ngay cả khi một đối tượng được thu hồi, vùng nhớ vật lý mà tiến trình giữ cũng **không nhất thiết được trả ngay cho hệ điều hành**.

### 14.3. Chu trình tham chiếu

Hai đối tượng có thể tham chiếu lẫn nhau:

```python
class Nut:
    def __init__(self, ten: str) -> None:
        self.ten = ten
        self.next: Nut | None = None


a = Nut("A")
b = Nut("B")
a.next = b
b.next = a
```

Cấu trúc:

```text
 a --> b
 ^     |
 +-----+
```

Ngay cả nếu xóa các tên `a` và `b` trong đoạn mã khác, hai đối tượng có thể vẫn tham chiếu nhau. Bộ gom rác có cơ chế xử lý nhiều loại chu trình không còn tiếp cận được; tuy vậy, không nên giả định thứ tự hoặc thời điểm thu hồi chính xác.

**Chu trình có chủ đích** cũng có thể xuất hiện ở danh sách liên kết vòng hoặc cấu trúc đồ thị. Chu trình không tự động là rò rỉ nếu nó không còn được giữ từ hệ thống đang hoạt động, nhưng có thể làm việc quản lý thời gian sống phức tạp hơn.

### 14.4. Một closure có thể giữ dữ liệu lớn

```python
def tao_bao_cao():
    du_lieu = [i for i in range(100_000)]

    def bao_cao() -> int:
        return len(du_lieu)

    return bao_cao


fn = tao_bao_cao()
assert fn() == 100_000
```

`fn` cần tới `du_lieu` và giữ một tham chiếu tới list lớn. Nếu hàng nghìn callback kiểu này được lưu trong một danh sách đăng ký sự kiện nhưng không bao giờ gỡ bỏ, bộ nhớ có thể tăng theo số callback.

Một cách thiết kế có thể là giữ **số lượng đã tính** thay vì cả list:

```python
def tao_bao_cao_gon():
    du_lieu = [i for i in range(100_000)]
    so_luong = len(du_lieu)

    def bao_cao() -> int:
        return so_luong

    return bao_cao
```

Khi callback chỉ cần số lượng, việc không giữ tham chiếu tới list lớn giúp giảm dữ liệu phải duy trì. Nhưng nếu sau này cần tra chi tiết các phần tử, cách rút gọn ấy **không đủ thông tin**. Tối ưu thời gian sống phải giữ đúng đặc tả nghiệp vụ.

### 14.5. Tham chiếu yếu (*weak reference*)

Một **weak reference** cho phép tham chiếu một số loại đối tượng **mà không giữ chúng sống chỉ vì tham chiếu yếu đó**. Trong Python có module `weakref`, thường hữu ích cho cache hoặc bảng quan sát đối tượng.

Không phải mọi kiểu dựng sẵn đều hỗ trợ weak reference theo cùng cách; ví dụ list thông thường không thể trực tiếp được weak-reference như một instance lớp Python cơ bản.

Một weak reference **có thể không còn trả đối tượng** sau khi đối tượng được thu gom. Vì vậy code sử dụng nó phải kiểm tra kết quả, không coi tham chiếu yếu là bảo đảm đối tượng luôn tồn tại.

Tham chiếu yếu không thay thế thiết kế quyền sở hữu: nếu đối tượng phải còn sống đến hết một thao tác nghiệp vụ, thao tác đó cần giữ tham chiếu mạnh thích hợp trong suốt quá trình sử dụng.

## 15. Thời gian sống của tài nguyên khác với thời gian sống của đối tượng

Một chương trình có thể làm việc với các **tài nguyên hệ điều hành**:

- Tệp đang mở.
- Socket hoặc kết nối mạng.
- Khóa đồng bộ.
- Giao dịch cơ sở dữ liệu.
- Bộ đệm ngoài, tiến trình con hoặc thiết bị.

Đối tượng Python đại diện cho tài nguyên có thể còn tồn tại trong bộ nhớ, nhưng **tài nguyên phải được đóng hoặc giải phóng vào thời điểm thích hợp**. Chờ bộ gom rác tự xử lý có thể dẫn tới giữ tệp/khóa/kết nối quá lâu.

### 15.1. `with` kiểm soát thời gian sử dụng tài nguyên

```python
from io import StringIO

with StringIO("BK-127\nBK-128\n") as stream:
    noi_dung = stream.read()
    assert stream.closed is False

assert noi_dung == "BK-127\nBK-128\n"
assert stream.closed is True
```

Sau khi rời khối `with`, đối tượng `stream` vẫn **có thể được tham chiếu bởi tên cùng cách viết** theo quy tắc phạm vi Python, nhưng tài nguyên luồng đã được **đóng** nhờ context manager.

Điểm này chứng minh: **hết thời gian sử dụng tài nguyên không nhất thiết là hết phạm vi tên**.

### 15.2. Tệp thật và xử lý ngoại lệ

```python
def doc_du_lieu(path: str) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read()
```

Nếu thao tác đọc thành công, hàm trả nội dung. Nếu đọc lỗi, cơ chế `with` vẫn gọi bước thoát context để đóng tệp đã mở, theo hợp đồng của context manager.

Đây là mã minh họa, **không tự đọc tệp nào** khi chỉ xuất hiện trong tài liệu. Trong ứng dụng thật còn cần kiểm tra đường dẫn, phân quyền truy cập, kích thước dữ liệu và lỗi I/O.

### 15.3. Phạm vi khối `with` không tự tạo local scope riêng

```python
from io import StringIO

with StringIO("A") as f:
    data = f.read()

assert data == "A"
assert f.closed
```

Tên `f` và `data` vẫn hiện diện trong phạm vi chứa của chúng sau khối. Điều thay đổi là **trạng thái tài nguyên** do context manager quản lý, không phải việc Python tạo một namespace local mới cho `with`.

### 15.4. `with` không có một hành vi cố định cho mọi đối tượng

Một context manager có thể đóng tệp, nhả khóa, ghi log, chốt giao dịch hoặc khôi phục cấu hình. Phải đọc hợp đồng của nó.

Ví dụ, trong một số thư viện cơ sở dữ liệu, context manager quanh **kết nối** có thể tự **commit/rollback giao dịch** nhưng **không tự đóng kết nối**. Không được suy từ cú pháp `with` rằng đối tượng nào cũng sẽ được đóng.

### 15.5. Quản lý khóa và giao dịch

Một khóa đồng bộ nên được nhả kể cả khi công việc trong vùng bảo vệ phát sinh ngoại lệ. Một transaction cũng cần có quy tắc hoàn tất hoặc rollback khi thất bại.

Những cơ chế này liên quan tới **vòng đời tài nguyên**, không chỉ phạm vi tên. Giới hạn thời gian sử dụng khóa/giao dịch giúp tránh deadlock, giữ tài nguyên vô hạn hoặc cho các thao tác khác thấy trạng thái trung gian không mong muốn.

## 16. Generator, callback và thời gian sống của khung thực thi

### 16.1. Generator có thể tạm dừng thay vì kết thúc hoàn toàn

Một hàm chứa `yield` tạo generator: mỗi lần lặp có thể tiếp tục thực thi từ trạng thái tạm dừng.

```python
def day_so():
    tong = 0
    for x in (2, 3, 5):
        tong += x
        yield tong


g = day_so()
assert next(g) == 2
assert next(g) == 5
assert next(g) == 10
```

Biến local `tong` vẫn giữ trạng thái qua các lần `next(g)` vì **khung thực thi generator chưa kết thúc** giữa các lần yield.

### 16.2. Generator có thể giữ tài nguyên trong lúc bị tạm dừng

```python
da_don_dep: list[str] = []


def sinh_gia_tri():
    try:
        yield 1
        yield 2
    finally:
        da_don_dep.append("closed")


g = sinh_gia_tri()
assert next(g) == 1
g.close()
assert da_don_dep == ["closed"]
```

Khi gọi `g.close()` sau khi generator đã bắt đầu, generator thực hiện xử lý kết thúc phù hợp và đi qua `finally` trong ví dụ này.

Nếu một generator hoặc iterator giữ tệp, kết nối hoặc khóa trong lúc bị tạm dừng, phải đảm bảo **đóng đúng lúc**, không chỉ hy vọng nó được thu gom.

### 16.3. Callback giữ dữ liệu đến khi được gỡ đăng ký

Giả sử một hệ thống lưu callback để thông báo mỗi khi có sách mới. Callback có thể là closure giữ ID người dùng, cấu hình hoặc danh sách theo dõi.

Nếu callback được giữ trong bảng đăng ký lâu dài, các đối tượng mà closure tham chiếu cũng có thể được giữ lâu dài. Một thiết kế đúng cần quy định:

- Khi nào callback được đăng ký và gỡ bỏ?
- Callback có giữ dữ liệu nhạy cảm hoặc tài nguyên lớn không?
- Điều gì xảy ra khi người dùng đăng xuất hoặc một request kết thúc?
- Có cần weak reference hoặc cơ chế hủy đăng ký tường minh không?

Việc “hàm định nghĩa trong một request” không tự bảo đảm nó chỉ sống trong request đó nếu một bộ đăng ký toàn cục giữ hàm.

## 17. Call stack, frame, heap và phạm vi: không nên đồng nhất

Khi một hàm được gọi, trình chạy cần lưu thông tin như tham số, vị trí tiếp tục và các liên kết cục bộ. Ta thường gọi một đơn vị thực thi như vậy là **khung lời gọi** (*call frame*).

```text
main()
  └─ xu_ly_request()
       └─ tinh_phi()
            └─ kiem_tra_dieu_kien()
```

Mô hình **call stack** giúp hiểu chuỗi lời gọi hiện hành: hàm gọi có thể chờ hàm con trả về. Nhưng **không nên suy rằng mọi đối tượng mà biến cục bộ tham chiếu đều được cấp phát trực tiếp trên call stack**.

### 17.1. Khung thực thi và đối tượng

```python
def tao_mang(n: int) -> list[int]:
    ket_qua = [0] * n
    return ket_qua


a = tao_mang(4)
assert a == [0, 0, 0, 0]
```

Tên `ket_qua` là local của một lần gọi. Đối tượng list được trả về có thể tiếp tục tồn tại, không phụ thuộc vào việc khung lời gọi thông thường đã hoàn tất.

Trong triển khai Python phổ biến, nhiều đối tượng được runtime quản lý ở vùng bộ nhớ cấp phát động; nhưng cấu trúc vật lý chính xác của khung gọi, tối ưu hóa và heap là **chi tiết của triển khai**, không phải quy tắc phạm vi nguồn đơn giản.

### 17.2. Closure làm trạng thái vượt qua một lời gọi

```text
tao_bo_dem():
  tạo so_lan = 0
  tạo hàm tang tham chiếu so_lan
  return tang

Sau khi tao_bo_dem kết thúc:
  biến cục bộ không còn là biến của lời gọi đang chạy
  nhưng closure tang vẫn có quyền truy cập liên kết cần thiết
```

Nếu cố giải thích closure bằng mệnh đề “mọi biến local luôn chết khi hàm return” thì mâu thuẫn với hành vi đã thấy. Cần tách **vòng đời lời gọi**, **vòng đời liên kết được closure giữ** và **vòng đời đối tượng**.

### 17.3. Đệ quy và các tên local cùng cách viết

```python
def giai_thua(n: int) -> int:
    if n < 0:
        raise ValueError("n phải không âm")
    if n <= 1:
        return 1
    ket_qua_con = giai_thua(n - 1)
    return n * ket_qua_con


assert giai_thua(4) == 24
```

Các lần gọi `giai_thua(4)`, `giai_thua(3)`, `giai_thua(2)` ... đều có tên tham số `n` nhưng có **các liên kết cục bộ riêng**.

Độ sâu đệ quy có thể làm tăng bộ nhớ cho những khung gọi đang hoạt động và đạt giới hạn của môi trường. Tên cục bộ trùng nhau **không có nghĩa các lời gọi chia sẻ một biến `n` duy nhất**.

### 17.4. “Stack và heap” trong các ngôn ngữ khác

Trong C hoặc C++, biến cục bộ có **thời hạn lưu trữ tự động** thường kết thúc khi phạm vi thực thi tương ứng kết thúc; đối tượng cấp phát động có cơ chế quản lý khác. Một con trỏ được trả về tới biến cục bộ có thời hạn tự động có thể trở thành **con trỏ treo** (*dangling pointer*).

Trong Rust, hệ thống **quyền sở hữu và mượn** (*ownership/borrowing*) kiểm tra nhiều quy tắc để ngăn tham chiếu sống lâu hơn dữ liệu mà nó trỏ tới. Nhưng phạm vi tên, lifetime của tham chiếu và thời gian sống thực tế của đối tượng vẫn là các khái niệm cần phân biệt.

**Không suy rằng Python, C và Rust có cùng cơ chế giải phóng bộ nhớ chỉ vì cùng viết biến local trong một hàm.**

## 18. Trạng thái theo request, luồng và tác vụ bất đồng bộ

Một máy chủ web có thể xử lý nhiều yêu cầu gần nhau về thời gian. Nếu lưu thông tin request hiện tại trong một biến global, hai yêu cầu có thể **ghi đè trạng thái của nhau**.

### 18.1. Ví dụ mô hình lỗi do dùng global

Giả sử:

```python
request_id_hien_tai = None


def bat_dau_request(request_id: str) -> None:
    global request_id_hien_tai
    request_id_hien_tai = request_id
```

Trong chương trình tuần tự đơn giản, hàm có thể chạy như mong đợi. Nhưng nếu request A đặt `request_id_hien_tai="A"` rồi tạm dừng, request B đặt thành `"B"`, khi A tiếp tục, nó có thể đọc nhầm `"B"`.

Một biến global chung **không phải** vùng lưu trạng thái độc lập cho mỗi request.

### 18.2. Cách dễ hiểu nhất: truyền ngữ cảnh tường minh

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class RequestContext:
    request_id: str
    user_id: str


def tao_log(ctx: RequestContext, message: str) -> str:
    return f"[{ctx.request_id}][{ctx.user_id}] {message}"


ctx_a = RequestContext("REQ-A", "U-01")
ctx_b = RequestContext("REQ-B", "U-02")

assert tao_log(ctx_a, "started") == "[REQ-A][U-01] started"
assert tao_log(ctx_b, "started") == "[REQ-B][U-02] started"
```

Mỗi lời gọi nhận ngữ cảnh cụ thể nên ít phải suy đoán “request hiện tại” từ một biến dùng chung. Điều này hữu ích cho test, logging và kiểm tra quyền.

### 18.3. `threading.local` và `contextvars`

Python có những cơ chế lưu dữ liệu theo **ngữ cảnh thực thi** khác nhau:

- `threading.local`: các thuộc tính được gắn riêng với từng **luồng** theo cơ chế của module.
- `contextvars.ContextVar`: hỗ trợ giá trị theo **context**, thích hợp cho nhiều ứng dụng bất đồng bộ dựa trên task.

Ví dụ `ContextVar`:

```python
from contextvars import ContextVar

request_id: ContextVar[str | None] = ContextVar(
    "request_id",
    default=None,
)


def xu_ly_mot_request(ma: str) -> str:
    token = request_id.set(ma)
    try:
        hien_tai = request_id.get()
        assert hien_tai is not None
        return hien_tai
    finally:
        request_id.reset(token)


assert xu_ly_mot_request("REQ-A") == "REQ-A"
assert request_id.get() is None
```

`reset(token)` khôi phục giá trị trước khi `set` trong context tương ứng, kể cả nếu khối xử lý phát sinh ngoại lệ.

**Cẩn trọng:** `ContextVar` không tự làm mọi đối tượng trở nên an toàn khi nhiều tác vụ sửa **cùng một list/dict mutable**. Nó giúp quản lý liên kết **theo context**, nhưng nếu nhiều context cùng giữ một đối tượng có thể thay đổi, việc chia sẻ vẫn có thể tạo lỗi.

### 18.4. Ngữ cảnh và thời gian sống khi tạo task

Trong `asyncio`, các task có thể giữ trạng thái qua nhiều lần `await`. Một tên local trong coroutine vẫn có thể được giữ khi coroutine đang tạm dừng. Việc tạo task và sao chép context có quy tắc riêng, nên phải cân nhắc:

- Khi nào task được tạo, chạy và kết thúc?
- Task có giữ tham chiếu tới đối tượng lớn hay kết nối không?
- Khi task bị hủy, logic dọn dẹp có chạy không?
- Request đã kết thúc nhưng background task có còn sử dụng dữ liệu request không?

Không nên chỉ dùng `del local_name` rồi coi dữ liệu request hoặc tài nguyên trong task đã được dọn.

### 18.5. Khi đồng thời, phạm vi nhỏ giúp nhưng không giải quyết hết

Truyền một `RequestContext` bất biến thường giúp giảm lỗi dùng nhầm dữ liệu, nhưng nếu hai request cùng cập nhật **một bản sách còn duy nhất**, vẫn cần cơ chế giao dịch hoặc đồng bộ để tránh cho mượn trùng.

**Phạm vi tên** giảm sự phụ thuộc ngầm; **bất biến hệ thống** và **phối hợp đồng thời** bảo vệ điều kiện đúng khi trạng thái dùng chung bị sửa.

## 19. Ứng dụng trong hệ điều hành, mạng và cơ sở dữ liệu

### 19.1. Hệ điều hành: vòng đời của tài nguyên ngoài bộ nhớ

Một tên local `file` có thể tham chiếu tới một đối tượng quản lý tệp; tệp đang mở còn liên quan đến **file descriptor** hoặc handle do hệ điều hành quản lý.

Nếu người dùng giữ quá nhiều tệp mở, chương trình có thể chạm giới hạn handle ngay cả khi nhiều biến local đã hết phạm vi. Vì vậy API quản lý tài nguyên cần **đóng tệp rõ ràng**, thường dùng context manager.

Tương tự, việc giữ khóa quá lâu có thể cản trở các luồng khác; việc trả về một đối tượng giữ khóa nhưng không có chính sách giải phóng rõ ràng có thể gây deadlock hoặc nghẽn tài nguyên.

### 19.2. Mạng: vòng đời của một request khác vòng đời ứng dụng

Một tiến trình web có thể tồn tại trong nhiều giờ, trong khi từng request chỉ kéo dài thời gian ngắn. Biến module hoặc cache dùng chung có vòng đời **gần với tiến trình**, không phải request.

Ví dụ, nếu ghi `current_user` vào global, yêu cầu sau có thể nhìn thấy danh tính của yêu cầu trước. Ngoài tính đúng, đó còn là nguy cơ **lộ dữ liệu giữa người dùng**.

Một thiết kế tốt thường:

- Truyền thông tin người dùng đã xác thực vào đúng lời gọi cần thiết.
- Chỉ dùng cache dùng chung cho dữ liệu được phép chia sẻ.
- Không giữ trực tiếp đối tượng request lớn trong callback lâu dài nếu không cần.
- Dọn kết nối và callback khi vòng đời request kết thúc.

### 19.3. Cơ sở dữ liệu: transaction không phải biến cục bộ

Giả sử:

```python
def xu_ly_muon_sach(repository, user_id: str, copy_id: str):
    phieu = repository.tao_phieu(user_id, copy_id)
    return phieu
```

Tên local `phieu` không nói gì về việc:

- Giao dịch đã **commit** hay chưa.
- Kết nối đã được **đóng** hay trả về pool.
- Ràng buộc “một bản có tối đa một lượt mượn đang mở” đã được bảo vệ chưa.
- Phiếu đã thực sự được lưu bền vững hay mới chỉ là đối tượng trong bộ nhớ.

Đó là các quy tắc thuộc **vòng đời giao dịch và dữ liệu có thẩm quyền**, phải được quản lý bằng API repository/transaction và cơ chế cơ sở dữ liệu thích hợp.

### 19.4. Cache và callback: tên cục bộ có thể giữ tài nguyên lâu

Một cache toàn cục có thể tham chiếu các object chứa socket, dữ liệu người dùng hoặc callback closure. Khi hàm tạo các object ấy kết thúc, cache vẫn giữ chúng.

Do đó một hệ thống cần xác định:

- Cache có giới hạn dung lượng và TTL không?
- Tham chiếu tới dữ liệu cá nhân được gỡ khi hết thời hạn lưu giữ chưa?
- Callback có thể tạo chu trình tham chiếu hoặc giữ object lớn không?
- Tài nguyên nào cần được dọn **trước khi** object mất đường tham chiếu?

Thiết kế thời gian sống không chỉ là bài toán tiết kiệm RAM mà còn liên quan tới **bảo mật, tính nhất quán và khả năng phục hồi**.

## 20. Kiểm chứng phạm vi và thời gian sống bằng kiểm thử

Để kiểm tra một đoạn mã liên quan tới phạm vi, không chỉ nhìn giá trị trả về. Cần quan sát **tên nào được gán, đối tượng nào bị sửa, tác dụng phụ nào tồn tại sau khi hàm kết thúc và tài nguyên nào đã đóng**.

### 20.1. Kiểm thử độc lập giữa các lần gọi

```python
def tao_gio_hang() -> list[str]:
    return []


gio_a = tao_gio_hang()
gio_b = tao_gio_hang()

gio_a.append("BK-127")
assert gio_a == ["BK-127"]
assert gio_b == []
assert gio_a is not gio_b
```

Kiểm thử này phát hiện kiểu lỗi hai giỏ hàng vô tình dùng chung list.

### 20.2. Kiểm thử hai closure có trạng thái độc lập

```python
def tao_counter():
    count = 0

    def inc():
        nonlocal count
        count += 1
        return count

    return inc


a = tao_counter()
b = tao_counter()
assert a() == 1
assert a() == 2
assert b() == 1
```

Nếu `a()` và `b()` ảnh hưởng lẫn nhau, thiết kế có thể đang vô tình dùng trạng thái module hoặc một mutable default dùng chung.

### 20.3. Kiểm thử tài nguyên được dọn sau lỗi

```python
from contextlib import contextmanager

su_kien: list[str] = []


@contextmanager
def tai_nguyen_minh_hoa():
    su_kien.append("open")
    try:
        yield "resource"
    finally:
        su_kien.append("close")


try:
    with tai_nguyen_minh_hoa() as resource:
        assert resource == "resource"
        raise RuntimeError("Lỗi mô phỏng")
except RuntimeError:
    pass

assert su_kien == ["open", "close"]
```

Ví dụ không mở tài nguyên hệ điều hành thật; nó mô phỏng hợp đồng **mở–dùng–dọn**. Kiểm thử chứng minh nhánh `finally` chạy trong tình huống lỗi được kiểm tra, không tự chứng minh mọi context manager thực tế luôn dọn mọi loại tài nguyên thành công.

### 20.4. Đo bộ nhớ phải có kịch bản và giới hạn rõ

Nếu nghi một callback giữ object lớn, hãy kiểm tra:

1. Số callback đang được đăng ký trước/sau mỗi request.
2. Có thực hiện hủy đăng ký khi request/session kết thúc không?
3. Cache hoặc container nào vẫn giữ tham chiếu mạnh?
4. Có vòng đời tài nguyên như socket/tệp chưa được kết thúc không?

Đừng kết luận “rò rỉ” chỉ vì bộ nhớ tiến trình chưa giảm ngay sau `del`. Bộ cấp phát có thể giữ vùng nhớ cho lần dùng sau dù object đã được thu hồi. Phải tách **object còn được tham chiếu** với **bộ nhớ mà tiến trình giữ để tái sử dụng**.

### 20.5. Cần cả kiểm thử lẫn bất biến thiết kế

Một bất biến hữu ích cho request:

> “Mọi dữ liệu người dùng chỉ được gắn với đúng context của request, không được dùng từ một request khác trừ khi có chức năng chia sẻ được phép.”

Một bất biến về tài nguyên:

> “Mỗi lần mở thành công một tài nguyên sở hữu bởi một thao tác phải có một đường hoàn tất hoặc dọn dẹp thích hợp, kể cả đường có ngoại lệ.”

Kiểm thử có thể phát hiện **phản ví dụ cụ thể**; lập luận bất biến giúp giải thích vì sao kiến trúc giới hạn những trạng thái không hợp lệ.

## 21. Nhìn sang ngôn ngữ khác để tránh hiểu sai

Tên `scope` xuất hiện trong nhiều ngôn ngữ nhưng quy tắc không giống hoàn toàn.

| Khái niệm | Python | JavaScript hiện đại | C/C++ (mô hình điển hình) |
| --- | --- | --- | --- |
| Phạm vi hàm | Hàm tạo phạm vi local. | Hàm tạo phạm vi; `let`/`const` còn có phạm vi khối. | Có phạm vi khối/hàm theo cú pháp và loại khai báo. |
| `if`/`for` tạo phạm vi khối cho tên thông thường? | Không, với tên gán kiểu thường trong hàm. | `let`/`const` có phạm vi khối; `var` có quy tắc khác. | Khối `{...}` thường tạo phạm vi khối. |
| Closure | Có; biến tự do được giữ theo ngữ nghĩa hàm lồng. | Có; hàm có thể giữ môi trường từ vựng. | Không phải cơ chế hàm lồng chuẩn tương đương trong C; C++ có lambda capture với nhiều dạng. |
| Quản lý bộ nhớ đối tượng | Tự động bằng runtime; thời điểm thu gom không nên được giả định. | Thường được quản lý tự động bởi runtime. | Có nhiều thời hạn lưu trữ và cơ chế quản lý cụ thể; dùng sai có thể gây con trỏ treo. |
| Tài nguyên bên ngoài | `with`/context manager phổ biến. | Các API và cơ chế quản lý tài nguyên tùy môi trường. | RAII trong C++ giúp gắn vòng đời tài nguyên với đối tượng; C thường cần thao tác đóng tường minh. |

### 21.1. JavaScript: `let` và phạm vi khối

```javascript
let x = 10;

if (true) {
  let x = 20;
  console.log(x); // 20
}

console.log(x); // 10
```

`let x` bên trong khối có phạm vi khối và che khuất `x` bên ngoài. Đây là khác biệt quan trọng so với ví dụ Python `if`, nơi phép gán tên thông thường không tạo block scope mới.

JavaScript còn có **temporal dead zone** với `let`/`const` trước khi khởi tạo trong phạm vi liên quan, nên không thể hiểu mọi lỗi “đọc trước khi gán” của JavaScript giống hệt `UnboundLocalError` của Python.

### 21.2. Python không đảm bảo mọi kiểu khai báo tên đều giống nhau

Trong Python, `def` và `class` cũng liên kết tên, nhưng đồng thời tạo **đối tượng hàm/lớp** với ngữ nghĩa riêng. Import gắn tên tới module hoặc thuộc tính của module. Comprehension, handler và biểu thức gán có những quy tắc cú pháp chi tiết.

**Bài học cốt lõi không phải học thuộc một bảng chung cho mọi ngôn ngữ**, mà là biết đặt các câu hỏi:

1. Tên này thuộc phạm vi nào?
2. Phạm vi đó được xác định từ vựng hay từ ngữ cảnh chạy?
3. Gán lại tên có làm thay đổi một liên kết dùng chung không?
4. Có đối tượng hoặc tài nguyên nào tiếp tục sống sau khi rời khối hay hàm không?

## 22. Những ngộ nhận và lỗi thường gặp

| Ngộ nhận hoặc lỗi | Điều thực sự xảy ra | Cách phòng tránh |
| --- | --- | --- |
| “Tên local trùng global sẽ tự sửa global.” | Gán trong hàm thường tạo local che khuất global. | Truyền trạng thái qua tham số/giá trị trả về hoặc khai báo phạm vi rõ. |
| “Nếu global tồn tại thì local chưa gán sẽ lấy global.” | Tên local có thể gây `UnboundLocalError` khi đọc trước khi được gán. | Bảo đảm khởi tạo trên mọi đường đi, không dùng global làm lối thoát tùy tiện. |
| “Một vòng `for` tạo local scope riêng mỗi lần chạy.” | Vòng `for` thông thường của Python không tạo scope hàm/khối mới. | Chú ý biến vòng khi tạo closure và khi vòng có thể không chạy. |
| “Lambda trong vòng lặp tự nhớ giá trị `i` từng lần.” | Closure có thể đọc **một liên kết `i` chung** sau khi vòng kết thúc. | Dùng tham số mặc định hoặc hàm factory tạo liên kết riêng. |
| “Muốn sửa list bao quanh phải dùng `nonlocal`.” | `append` sửa đối tượng; không gán lại tên nên không cần `nonlocal`. | Phân biệt mutate với rebind. |
| “Gán `b = a` sẽ sao chép list.” | Hai tên có thể tham chiếu cùng list. | Tạo bản sao phù hợp khi cần độc lập. |
| “Trả về list nội bộ từ closure vẫn giữ dữ liệu kín.” | Người gọi có thể sửa list nếu nhận tham chiếu trực tiếp. | Trả bản sao/giá trị bất biến hoặc API kiểm soát thay đổi. |
| “`def f(items=[])` tạo list mới mỗi lần gọi.” | List mặc định thường được tạo lúc định nghĩa hàm và giữ qua nhiều lần gọi. | Dùng `None` rồi tạo mới trong thân hàm. |
| “`del x` hủy ngay đối tượng.” | Nó xóa liên kết tên, nhưng đối tượng có thể còn tham chiếu khác. | Phân tích đường tham chiếu; không dựa vào thời điểm thu gom. |
| “Hàm kết thúc thì đối tượng local được tạo phải biến mất.” | Đối tượng có thể được trả về, giữ trong container, closure hoặc callback. | Xác định người đang giữ tham chiếu và vòng đời mong muốn. |
| “Có vòng tham chiếu là chắc chắn rò rỉ.” | Runtime có thể thu gom nhiều chu trình không còn tiếp cận; cũng có thể có cache giữ chu trình sống. | Kiểm tra đường tham chiếu từ nguồn sống; không suy từ hình dạng chu trình. |
| “Ra khỏi `with` thì tên biến cũng hết scope.” | `with` không tạo local scope mới; context manager xử lý vòng đời tài nguyên. | Phân biệt trạng thái tài nguyên với khả năng tra tên. |
| “Bất kỳ `with` nào cũng đóng connection.” | Hành vi tùy context manager; có loại chỉ quản lý giao dịch. | Đọc hợp đồng mở/đóng, commit/rollback và kiểm thử đường lỗi. |
| “`ContextVar` làm mọi object được lưu trong đó an toàn đồng thời.” | Context tách liên kết theo ngữ cảnh nhưng không tự tách một object mutable dùng chung. | Dùng dữ liệu bất biến hoặc đồng bộ khi chia sẻ object. |
| “Biến global `current_user` là tiện cho web request.” | Nhiều request có thể ghi đè, lộ danh tính hoặc quyền. | Truyền request context hoặc dùng cơ chế context có vòng đời rõ. |
| “Tên biến `file` nằm trong hàm nên file descriptor tự được đóng khi return.” | Vòng đời tài nguyên phụ thuộc việc đóng/tạo context thích hợp. | Sử dụng context manager hoặc API đóng tường minh. |
| “Một phương thức trong class sẽ đọc tên thuộc tính lớp nếu viết trần.” | Tên trần trong phương thức không tự tra vào namespace class. | Dùng `self.attr` hoặc tham chiếu lớp thích hợp. |
| “Chỉ cần chạy `del` là RAM của tiến trình phải giảm ngay.” | Bộ cấp phát có thể giữ vùng nhớ để tái sử dụng. | Đo object retention và bộ nhớ theo kịch bản, không kết luận vội. |

## 23. Bài tập thực hành và lời giải định hướng

### Bài 1 — Local che khuất global

Dự đoán kết quả:

```python
value = 10


def f():
    value = 20
    return value


result = f()
```

**Đáp án:** `result == 20` và `value == 10` ở module. Tên `value` trong hàm là local; phép gán không thay global.

### Bài 2 — Đọc trước khi gán

Đoạn sau xảy ra điều gì?

```python
count = 5


def add_one():
    count += 1
    return count
```

**Đáp án:** gọi `add_one()` gây `UnboundLocalError`. Sự xuất hiện của phép gán tăng cường làm `count` được xem là local; nhưng trước khi tăng, tên local chưa có giá trị.

**Cách cải tiến:** nếu đầu vào là một số đếm, viết:

```python
def add_one(current: int) -> int:
    return current + 1


assert add_one(5) == 6
```

Nếu thực sự cần cập nhật global, có thể dùng `global count`, nhưng cần cân nhắc trạng thái dùng chung và kiểm thử.

### Bài 3 — Tên dựng sẵn bị che khuất

Cho:

```python
def f(items: list[int]) -> int:
    len = 100
    return len(items)
```

Hàm có trả về số phần tử không?

**Đáp án:** không. Tên local `len` được liên kết với số nguyên 100, nên `len(items)` cố gọi một số nguyên, gây `TypeError`.

Sửa bằng cách đặt tên local khác, ví dụ `expected_length`; để hàm dùng builtin `len` đúng ý định.

### Bài 4 — `nonlocal` khác `global`

Dự đoán giá trị:

```python
x = 1


def outer():
    x = 2

    def inner():
        nonlocal x
        x += 10

    inner()
    return x


y = outer()
```

**Đáp án:** `y == 12` và `x == 1` ở module. `nonlocal` sửa liên kết `x` của `outer`, không sửa global.

### Bài 5 — Closure tạo trong vòng lặp

Cho:

```python
def build():
    result = []
    for i in range(4):
        result.append(lambda: i * 2)
    return result


funcs = build()
values = [f() for f in funcs]
```

**Đáp án:** `values == [6, 6, 6, 6]`, vì tất cả closure tham chiếu một liên kết `i` có giá trị cuối là 3.

Để có `[0,2,4,6]`:

```python
def build_fixed():
    return [lambda i=i: i * 2 for i in range(4)]


assert [f() for f in build_fixed()] == [0, 2, 4, 6]
```

### Bài 6 — Hàm trả về đối tượng vẫn còn sống

Cho:

```python
def create():
    items = ["A", "B"]
    return items


x = create()
```

Giải thích vì sao `x[0]` vẫn hợp lệ sau khi `create` đã return.

**Đáp án:** `items` là tên cục bộ; đối tượng list được trả về và có liên kết `x` ở nơi gọi. Vòng đời đối tượng không phụ thuộc việc tên `items` còn được tra trực tiếp hay không.

### Bài 7 — Hai tên cùng một list

Dự đoán:

```python
data = [1]


def change(x: list[int]) -> None:
    x.append(2)
    x = [3]


change(data)
```

**Đáp án:** `data == [1,2]`. Lệnh `append` sửa list được chia sẻ giữa tham số local `x` và tên `data`. Lệnh `x = [3]` sau đó chỉ gán lại tham số local, không sửa `data`.

### Bài 8 — Mặc định mutable

Cho:

```python
def push(x, xs=[]):
    xs.append(x)
    return xs


a = push(1)
b = push(2)
```

Hãy dự đoán `a`, `b` và danh tính của chúng.

**Đáp án:** `a == [1,2]`, `b == [1,2]` và `a is b` là True, vì cả hai lời gọi dùng cùng list mặc định. Kết quả đầu tiên `a` cũng thay đổi sau lời gọi thứ hai.

Sửa bằng `xs=None` và tạo list mới mỗi lần không được truyền đối số.

### Bài 9 — Vòng lặp và biến chưa có giá trị

```python
def last(a: list[int]) -> int:
    for item in a:
        result = item
    return result
```

Nếu `a=[]` thì sao?

**Đáp án:** vòng `for` không chạy, `result` chưa được gán trong lời gọi, nên đọc nó gây `UnboundLocalError`. Cần xác định hợp đồng cho dãy rỗng: trả `None`, ném ngoại lệ cụ thể hoặc giá trị mặc định hợp lệ.

### Bài 10 — Comprehension và biến vòng

```python
i = 99
result = [i for i in range(3)]
```

**Đáp án:** `result == [0,1,2]` và `i == 99`. Biến vòng của list comprehension Python 3 không làm thay tên `i` ở phạm vi ngoài.

### Bài 11 — Phạm vi tên trong class

```python
label = "global"


class Example:
    label = "class"

    def get_label(self):
        return label


result = Example().get_label()
```

**Đáp án:** `result == "global"`. Tên trần trong phương thức được tra theo ngữ nghĩa phạm vi của hàm, không tự tham chiếu `Example.label`. Đổi thành `return self.label` nếu muốn đọc thuộc tính tương ứng.

### Bài 12 — Xóa một tên và giữ đối tượng

```python
a = ["X"]
b = a
del a
b.append("Y")
```

**Đáp án:** `b == ["X","Y"]`. `del a` xóa liên kết tên `a`, không hủy list vì `b` vẫn giữ tham chiếu.

### Bài 13 — Tên còn tồn tại sau `with`?

```python
from io import StringIO

with StringIO("hello") as f:
    text = f.read()

status = f.closed
```

**Đáp án:** `text == "hello"`, `status is True`. Tên `f` vẫn có thể tra ở phạm vi chứa; **đối tượng stream đã đóng** nhờ context manager. Đây là ví dụ thời gian sống tài nguyên khác phạm vi tên.

### Bài 14 — Request A và B dùng một biến global

Hai yêu cầu web có lịch:

```text
A: current_user = "U-A"
A: tạm dừng chờ I/O
B: current_user = "U-B"
A: đọc current_user
```

Yêu cầu A có thể nhận được giá trị nào?

**Đáp án:** nếu cùng dùng một tên global và lịch xen kẽ như trên, A có thể đọc `"U-B"`. Đây là dữ liệu **sai request** và có thể gây lỗi phân quyền. Cách tránh là truyền context cho từng request hoặc dùng cơ chế ngữ cảnh phù hợp; quyền phải được xác thực ở thành phần có thẩm quyền.

### Bài 15 — Closure giữ bộ nhớ

Một hàm tạo list gồm một triệu bản ghi, rồi trả về callback chỉ trả `len(list)`. Callback được lưu trong bảng đăng ký toàn cục. Dù hàm tạo đã kết thúc, vì sao list có thể còn sống?

**Hướng giải:** callback closure có thể giữ tham chiếu tới list; bảng đăng ký giữ callback; do đó tồn tại đường tham chiếu từ một thành phần sống lâu tới list. Nếu chỉ cần số lượng, tính trước `count=len(list)` rồi cho callback giữ `count` có thể tiết kiệm bộ nhớ, miễn là hợp đồng không cần giá trị cập nhật về sau.

### Bài 16 — Dọn tài nguyên khi có ngoại lệ

Một chương trình mở tệp rồi xử lý 100 bản ghi. Tại bản ghi thứ 20, hàm xử lý ném ngoại lệ. Hãy đề xuất cách bảo đảm tệp được đóng.

**Hướng giải:** dùng context manager `with open(...) as f:` để bước thoát context xử lý đóng tệp ngay cả khi exception xảy ra trong khối. Với thư viện tài nguyên khác, phải xác nhận context manager cụ thể có thực sự đóng tài nguyên hay chỉ quản lý giao dịch.

### Bài 17 — Đệ quy và các biến local

Hàm `giai_thua(4)` gọi `giai_thua(3)` và `giai_thua(2)`. Các biến tham số `n` có chung một liên kết không?

**Đáp án:** không. Mỗi lời gọi có các liên kết cục bộ riêng; giá trị `n` lần lượt khác nhau. Việc cùng tên không làm các frame chia sẻ một biến local. Đệ quy sâu có chi phí khung thực thi và giới hạn môi trường.

### Bài 18 — Trả list nội bộ qua API

Một closure giữ list `items` và trả thẳng nó:

```python
def make_store():
    items = []

    def read():
        return items

    def write(x):
        items.append(x)

    return read, write
```

Tại sao người dùng API có thể sửa dữ liệu mà không gọi `write`?

**Đáp án:** `read()` trả chính list nội bộ. Người gọi có thể thực hiện `read().append(...)`. Muốn kiểm soát thay đổi, nên trả bản sao/tuple hoặc giao diện chỉ đọc thích hợp, tùy yêu cầu.

### Bài 19 — Vòng đời của generator

```python
def gen():
    x = [1, 2, 3]
    yield len(x)
    yield x[0]


g = gen()
first = next(g)
```

Giá trị `x` có còn cần thiết khi generator đang tạm dừng sau lần `next(g)` đầu không?

**Đáp án:** có. Generator sẽ tiếp tục dùng `x[0]` khi được gọi `next` lần nữa, nên trạng thái liên quan được giữ giữa các lần yield. Không nên xem một lần `yield` như lời gọi hàm đã hoàn tất toàn bộ.

### Bài 20 — So sánh vòng đời và phạm vi

Hãy điền “phạm vi tên”, “thời gian sống đối tượng” hoặc “thời gian sử dụng tài nguyên” cho các câu:

1. Có thể viết `x` ở đâu trong chương trình?
2. List được trả về còn được một biến khác tham chiếu bao lâu?
3. Socket phải đóng khi kết thúc request hay khi hết thời gian chờ?
4. `nonlocal` thay đổi liên kết ở lớp hàm nào?
5. Callback được cache giữ dữ liệu lớn lâu bao nhiêu?

**Đáp án:** (1) phạm vi tên; (2) thời gian sống đối tượng; (3) thời gian sử dụng tài nguyên; (4) phạm vi và liên kết tên; (5) thời gian sống đối tượng qua đường tham chiếu.

## 24. Bảng kiểm trước khi chấp nhận một thiết kế có trạng thái

| Câu hỏi | Tiêu chí thiết kế rõ ràng |
| --- | --- |
| Tên được tra ở đâu? | Biết local, enclosing, module hay builtin; không giả định “gần nhất trên call stack”. |
| Tên có bị che khuất không? | Tránh nhầm với global, tên tham số hoặc builtin. |
| Có đường đi đọc local trước khi gán không? | Mọi đường đi cần đọc đã khởi tạo hoặc chủ động báo lỗi. |
| Có dùng `global`/`nonlocal` không? | Hiểu chính xác liên kết được cập nhật và lý do cần dùng. |
| Closure có đọc biến khi chạy sau không? | Không nhầm late binding với sao chép giá trị tại lúc tạo. |
| Trạng thái có thuộc riêng từng lần gọi không? | Không dùng chung mutable default ngoài ý muốn. |
| Đối tượng có bị nhiều tên cùng tham chiếu không? | Phân biệt rebind và mutate; xét alias và bản sao nông. |
| API có làm lộ mutable nội bộ không? | Trả bản sao/giá trị bất biến hoặc định nghĩa quyền sửa rõ. |
| Đối tượng nào có thể giữ object lâu? | Kiểm tra container, callback, closure, generator, cache và task. |
| `del` có được dùng như biện pháp đóng tài nguyên không? | Không; quản lý vòng đời tài nguyên bằng hợp đồng riêng. |
| Có vòng đời mở–đóng tệp/socket/khóa/giao dịch không? | Có đường dọn dẹp cả khi thành công và thất bại. |
| Có chạy đồng thời hay bất đồng bộ không? | Trạng thái theo request/context và dữ liệu dùng chung có cơ chế an toàn. |
| Có dữ liệu nhạy cảm giữ quá lâu không? | Chỉ giữ đủ dùng, xóa đăng ký/cache theo chính sách. |
| Có thể kiểm thử độc lập không? | Ít phụ thuộc global mutable; có kiểm thử alias, scope và lifecycle. |
| Kết luận về bộ nhớ có bằng chứng không? | Phân biệt object retention, GC và vùng nhớ allocator giữ lại. |

## 25. Tổng kết

Phạm vi tên, che khuất tên và thời gian sống dữ liệu là nền tảng để giải thích **chương trình đang đọc hoặc sửa điều gì**, chứ không chỉ là quy tắc đặt tên biến.

- **Scope** quyết định nơi một tên được tra cứu. Trong hàm Python, quy tắc **LEGB** giúp xác định tên local, enclosing, global và builtin.
- **Shadowing** xảy ra khi tên ở phạm vi gần hơn che khuất tên cùng cách viết ở phạm vi ngoài. Gán một local không tự đổi global; một local chưa có giá trị có thể gây `UnboundLocalError`.
- **`global` và `nonlocal`** chỉ rõ phạm vi tên được gán lại. Chúng không tự quản lý đồng thời hay bảo vệ dữ liệu.
- **Closure** có thể giữ liên kết từ hàm bao quanh và tồn tại sau khi hàm ngoài trả về. Các closure tạo trong vòng lặp dễ gặp **late binding** nếu cùng tham chiếu một biến vòng.
- **Tên và đối tượng khác nhau.** Gán lại một tên không nhất thiết sửa đối tượng; hai tên khác nhau có thể cùng trỏ tới list mutable; tham số mặc định mutable có thể được chia sẻ giữa các lần gọi.
- **Thời gian sống của đối tượng** có thể kéo dài qua lời gọi hàm nhờ tham chiếu từ container, closure, task, callback hoặc cache. `del` xóa liên kết chứ không phải lệnh bảo đảm hủy object ngay.
- **Tài nguyên hệ điều hành** có vòng đời riêng: nên đóng tệp, nhả khóa, kết thúc giao dịch và xử lý socket theo hợp đồng, thường thông qua context manager, thay vì chờ bộ gom rác.
- **Trạng thái trong hệ thống nhiều request/luồng** cần sở hữu và ngữ cảnh rõ. Phạm vi hẹp làm phụ thuộc dễ hiểu hơn, còn đồng bộ và giao dịch bảo vệ các bất biến khi có thay đổi đồng thời.

Khi một chương trình dùng sai dữ liệu hoặc giữ bộ nhớ quá lâu, hãy lần theo bốn câu hỏi: **“Tên này được tìm ở phạm vi nào? Nó đang tham chiếu đối tượng nào? Còn ai đang giữ đối tượng đó? Và tài nguyên liên quan phải được giải phóng vào thời điểm nào?”**. Trả lời chính xác giúp tránh nhiều lỗi tinh vi, từ một lambda trong vòng lặp tới rò rỉ callback, nhầm người dùng giữa các request hoặc giao dịch chưa được đóng đúng cách.
