# Điều kiện biên, chỉ số và lỗi lệch một đơn vị

Một chương trình tìm kiếm duyệt danh sách gồm 5 phần tử bằng các chỉ số từ 0 đến 5, thay vì từ 0 đến 4. Nó chỉ sai **một đơn vị**, nhưng lần truy cập cuối cùng có thể gây lỗi, đọc ngoài vùng nhớ hoặc tạo kết quả không đúng. Ngược lại, nếu dừng quá sớm, chương trình có thể **bỏ sót** phần tử cuối. Những sai sót tưởng nhỏ ấy được gọi chung là **lỗi lệch một đơn vị** (*off-by-one error*, OBOE).

Trong chương **Độ đúng chương trình** của nền tảng khoa học máy tính, hiểu điều kiện biên là yêu cầu nền tảng để chuyển đặc tả thành chương trình đáng tin: từ vòng lặp, mảng, chuỗi và tìm kiếm nhị phân đến thuật toán cửa sổ trượt, phân trang dữ liệu, bộ đệm và khoảng thời gian. Vấn đề không chỉ là nhớ dùng dấu `<` thay cho `<=`; điều quan trọng là **định nghĩa chính xác miền chỉ số, quy ước đoạn và bất biến của thuật toán**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định miền chỉ số hợp lệ cho cấu trúc dữ liệu có `n` phần tử và phân biệt **vị trí phần tử** với **ranh giới giữa các phần tử**.
2. Dùng nhất quán các khoảng **đóng**, **mở** và **nửa mở**; chuyển đổi quy ước chỉ số bắt đầu từ 0 và từ 1.
3. Phát hiện và sửa lỗi lệch một đơn vị trong vòng lặp, lát cắt, tìm kiếm nhị phân, mảng hai chiều và phân trang.
4. Giải thích vì sao đầu vào rỗng, một phần tử, phần tử đầu/cuối và giá trị đúng bằng ngưỡng là những trường hợp kiểm thử thiết yếu.
5. Phát biểu bất biến vòng lặp, điều kiện dừng và chứng minh ngắn gọn để bảo đảm chương trình không bỏ sót hay truy cập vượt phạm vi.
6. Liên hệ ranh giới chỉ số với kích thước bộ đệm, khoảng thời gian, truy vấn cơ sở dữ liệu và các lỗi tài nguyên trong hệ thống thực.

## 1. Điều kiện biên là gì, và tại sao «sai một» lại nghiêm trọng?

**Điều kiện biên** (*boundary condition*) mô tả hành vi của thuật toán tại các giá trị sát giới hạn miền đầu vào hoặc miền trạng thái. Ví dụ:

- Một danh sách có `0`, `1` hay `n` phần tử.
- Một chỉ số bằng `0`, bằng `n-1` hoặc bằng `n`.
- Một giá trị đúng bằng ngưỡng `50` thay vì `49` hay `51`.
- Một đoạn có độ dài `0`, `1` hoặc kết thúc ngay ở ranh giới dữ liệu.
- Một trang dữ liệu đầu tiên, trang cuối không đầy hoặc trang nằm ngoài phạm vi.

**Lỗi lệch một đơn vị** xảy ra khi số lần lặp, chỉ số đầu/cuối, độ dài hoặc điều kiện so sánh sai **đúng một bước hoặc một phần tử** so với yêu cầu. Một số dạng:

| Ý định | Lỗi có thể mắc | Hệ quả |
| --- | --- | --- |
| Duyệt `n` phần tử ở chỉ số `0..n-1` | Duyệt đến `i <= n` | Thêm một lần, có thể đọc `A[n]` |
| Xét cả phần tử cuối | Dừng ở `i < n-1` | Bỏ sót `A[n-1]` |
| Lấy `k` phần tử từ chỉ số `start` | Kết thúc tại `start+k-1` với slice loại trừ điểm cuối | Chỉ lấy `k-1` phần tử |
| Cho phép giá trị bằng ngưỡng | Dùng `>` thay cho `>=` | Sai đúng tại giá trị ngưỡng |
| Trả vị trí đầu tiên trong danh sách | Trộn số thứ tự bắt đầu từ 1 với chỉ số bắt đầu từ 0 | Hiển thị hoặc truy cập sai vị trí |

Tùy ngôn ngữ và môi trường, truy cập sai có thể gây **ngoại lệ được kiểm soát**, **hành vi không xác định**, **hỏng dữ liệu**, hoặc một lỗi khó nhận thấy vì vẫn tạo được kết quả. Vì vậy cần kiểm tra cả **tính hợp lệ của chỉ số** lẫn **tính đúng đắn của kết quả**.

## 2. Phần tử và ranh giới: ý tưởng quan trọng nhất

Xét một danh sách gồm bốn phần tử:

```text
Phần tử:       A       B       C       D
Chỉ số:        0       1       2       3
Ranh giới:  0      1       2       3       4
```

Danh sách có **4 phần tử** nhưng có **5 vị trí ranh giới**, từ 0 đến 4. Ranh giới 4 nằm **sau phần tử cuối cùng**, không phải chỉ số của một phần tử hợp lệ.

Với `n` phần tử trong cách đánh chỉ số từ 0:

- **Chỉ số phần tử hợp lệ:** `0 ≤ i < n`.
- **Chỉ số phần tử cuối:** `n - 1`, **chỉ khi `n > 0`**.
- **Ranh giới đoạn hợp lệ:** `0 ≤ b ≤ n`.
- **Ranh giới cuối:** `n`; nó được dùng làm điểm kết thúc **loại trừ** nhưng **không được truy cập như `A[n]`**.

Đây là lý do khoảng nửa mở `[0,n)` rất tự nhiên: nó chứa đúng các chỉ số `0,1,\ldots,n-1`; còn giá trị `n` biểu thị ranh giới ngay sau phần tử cuối.

### Trường hợp đặc biệt của `n = 0`

Khi danh sách rỗng:

```text
n = 0
Các chỉ số phần tử hợp lệ: không có.
Các ranh giới hợp lệ: chỉ có 0.
Khoảng chỉ số: [0,0), là khoảng rỗng.
```

Do đó không thể truy cập `A[0]`, cũng không thể dùng `A[n-1]` để lấy «phần tử cuối» nếu chưa kiểm tra `n > 0`. Trong Python, `A[-1]` cũng phát sinh `IndexError` khi `A` rỗng.

## 3. Khoảng đóng, khoảng mở và khoảng nửa mở

Ký hiệu toán học giúp nói chính xác điểm đầu/cuối có được bao gồm hay không.

| Ký hiệu | Điều kiện đối với `i` | Các số nguyên với `l=2, r=5` | Số phần tử |
| --- | --- | --- | --- |
| `[l,r]` | `l ≤ i ≤ r` | `2,3,4,5` | `r-l+1` nếu `l ≤ r` |
| `[l,r)` | `l ≤ i < r` | `2,3,4` | `r-l` nếu `l ≤ r` |
| `(l,r]` | `l < i ≤ r` | `3,4,5` | `r-l` nếu `l ≤ r` |
| `(l,r)` | `l < i < r` | `3,4` | `max(0,r-l-1)` trên miền số nguyên |

Các công thức trên áp dụng khi đầu/cuối và các phần tử được đếm theo **đơn vị nguyên**, với giả định thứ tự tương ứng. Với khoảng số thực, «độ dài» không phải số lượng phần tử — một đoạn có thể chứa vô số số thực.

### 3.1. Vì sao `[l,r)` thường thuận tiện trong lập trình?

Đối với khoảng nửa mở có `0 ≤ l ≤ r ≤ n`:

1. **Số phần tử bằng `r-l`** — không phải thêm 1.
2. **Khoảng rỗng** được viết `[l,l)`, không cần ranh giới đặc biệt.
3. **Hai khoảng kề nhau không chồng lắp:** `[a,b)` và `[b,c)`.
4. **Toàn bộ mảng** là `[0,n)`, dùng đúng ranh giới cuối `n`.
5. Có thể chia đoạn `[l,r)` tại `m` thành `[l,m)` và `[m,r)`.

```text
Đoạn gốc:   [0, 8)
Phần trái:  [0, 3)    -> các chỉ số 0,1,2
Phần phải:  [3, 8)    -> các chỉ số 3,4,5,6,7

Độ dài: 3 + 5 = 8.
Không bị thiếu và không đếm lặp phần tử ở ranh giới 3.
```

### 3.2. Chuyển từ khoảng đóng sang nửa mở

Nếu yêu cầu «lấy các chỉ số từ `l` **đến hết** `r`», thì khoảng đóng là `[l,r]`. Muốn dùng slice theo quy ước nửa mở, chuyển thành `[l,r+1)`, với điều kiện các ranh giới nằm trong phạm vi hợp lệ.

Ngược lại, một đoạn `[l,r)` không rỗng có các chỉ số từ `l` đến `r-1`. **Không được tự lấy `r-1` khi đoạn rỗng** rồi hiểu nó là phần tử cuối.

### 3.3. Đừng chuyển đổi một cách máy móc với mọi miền giá trị

Trên số nguyên giới hạn, cách viết `r+1` còn cần xét **tràn số** nếu `r` ở sát giá trị lớn nhất mà kiểu dữ liệu biểu diễn được. Trên **thời gian**, không có «đơn vị nhỏ nhất» chung áp dụng cho mọi hệ thống để cộng vào thời điểm cuối. Bởi vậy, khoảng nửa mở có lợi vì cho phép biểu diễn trực tiếp ranh giới mà không cần đoán «cộng 1» theo đơn vị nào.

## 4. Vòng lặp đúng phạm vi: từ `range` đến ranh giới C

### 4.1. Duyệt mọi phần tử trong Python

```python
def tong_danh_sach(a: list[int]) -> int:
    tong = 0
    for i in range(len(a)):
        tong += a[i]
    return tong


print(tong_danh_sach([]))          # 0
print(tong_danh_sach([7]))         # 7
print(tong_danh_sach([2, 5, 8]))   # 15
```

Với `n = len(a)`, `range(n)` sinh các chỉ số từ `0` đến `n-1`. Khi `n=0`, vòng lặp chạy **0 lần**, nên không xảy ra truy cập `a[0]`.

Hai đoạn sau khác nhau:

```python
n = 4
print(list(range(n)))       # [0, 1, 2, 3]
print(list(range(n + 1)))   # [0, 1, 2, 3, 4]
```

Đoạn thứ hai chạy **5 lần**, không phải 4 lần. `range(start, stop)` trong Python dùng **điểm dừng loại trừ** nếu bước tăng dương; với bước tùy chọn, quy tắc loại trừ điểm dừng vẫn được giữ theo hướng duyệt.

### 4.2. Lỗi `<=` khi chỉ số bắt đầu từ 0

Ví dụ **sai** trong mã giả:

```text
i ← 0
WHILE i ≤ n DO
    XỬ_LÝ A[i]
    i ← i + 1
END WHILE
```

Với `n` phần tử, vòng này cố truy cập `A[n]` ở lần cuối. Phiên bản đúng:

```text
i ← 0
WHILE i < n DO
    XỬ_LÝ A[i]
    i ← i + 1
END WHILE
```

Không phải `<=` luôn sai. Nếu một yêu cầu **đếm từ 1 đến `n`, gồm cả `n`**, thì `i ≤ n` có thể đúng — nhưng khi đó `i` đại diện cho **giá trị đếm**, không phải chỉ số truy cập mảng từ 0. Lỗi xảy ra khi **trộn hai quy ước**.

### 4.3. Duyệt ngược từ cuối về đầu

```python
def dao_nguoc_bang_chi_so(a: list[int]) -> list[int]:
    ket_qua = []
    for i in range(len(a) - 1, -1, -1):
        ket_qua.append(a[i])
    return ket_qua


print(dao_nguoc_bang_chi_so([4, 9, 2]))  # [2, 9, 4]
print(dao_nguoc_bang_chi_so([]))         # []
```

Trong `range(n-1,-1,-1)`:

- Bắt đầu tại `n-1`.
- Bước `-1` làm chỉ số giảm.
- Điểm dừng `-1` **không được đưa vào dãy**; vì vậy chỉ số cuối được duyệt là `0`.
- Với `n=0`, lời gọi thành `range(-1,-1,-1)`, một dãy rỗng.

Ngược lại, `range(n-1,0,-1)` bỏ qua **chỉ số 0**. Đây là lỗi lệch một đơn vị thường gặp khi duyệt ngược.

### 4.4. Khác biệt giữa chỉ số và số thứ tự

Một giao diện có thể đánh số mục là **1, 2, 3**, còn danh sách trong Python đánh chỉ số **0, 1, 2**. Nếu người dùng chọn mục thứ `k` (đánh số từ 1), chỉ số mảng là `k-1`, với điều kiện `1 ≤ k ≤ n`.

Ví dụ:

```python
def muc_theo_so_thu_tu(a: list[str], k: int) -> str:
    if type(k) is not int or not 1 <= k <= len(a):
        raise ValueError("Số thứ tự phải từ 1 đến số phần tử")
    return a[k - 1]


print(muc_theo_so_thu_tu(["A", "B", "C"], 1))  # A
print(muc_theo_so_thu_tu(["A", "B", "C"], 3))  # C
```

Đầu ra nên nói rõ là **chỉ số** hay **số thứ tự**. Trả chỉ số `0` rồi hiện trực tiếp thành «mục 0» có thể không phù hợp với quy ước của giao diện.

## 5. Chứng minh vòng lặp không lệch biên bằng bất biến

Một cách hiệu quả để vượt qua việc «chạy thử thấy đúng» là xác định **bất biến vòng lặp** (*loop invariant*) và **đại lượng tiến triển**.

Xét thuật toán tính tổng:

```text
n ← length(A)
i ← 0
tong ← 0

WHILE i < n DO
    tong ← tong + A[i]
    i ← i + 1
END WHILE

RETURN tong
```

Ta phát biểu bất biến tại **đầu mỗi lần kiểm tra điều kiện**:

> `0 ≤ i ≤ n`, và `tong` bằng tổng của những phần tử có chỉ số thuộc `[0,i)`.

### 5.1. Khởi tạo

Khi `i=0`, đoạn `[0,0)` rỗng và tổng các phần tử trong đoạn rỗng theo quy ước là 0. Do đó `tong=0` đúng; `0 ≤ i ≤ n` cũng đúng khi `n ≥ 0`.

### 5.2. Duy trì

Nếu `i < n`, chỉ số `i` là hợp lệ. Thuật toán cộng `A[i]` vào tổng, rồi tăng `i` một đơn vị. Kết quả mới là tổng của đoạn `[0,i+1)`; vì thế bất biến tiếp tục đúng.

### 5.3. Kết thúc

Khi `i < n` sai, ta có `i ≥ n`. Kết hợp `i ≤ n` từ bất biến, suy ra `i=n`. Vì vậy `tong` là tổng của `[0,n)`, tức **toàn bộ danh sách, không thiếu không thừa**.

### 5.4. Tại sao dừng?

Ở mỗi vòng thực hiện, `n-i` là số nguyên không âm và giảm đi 1. Vì `n` hữu hạn và không thay đổi, vòng lặp không thể tiếp tục mãi.

Lập luận này chứng minh được cả **tính đúng đắn từng phần** khi vòng lặp kết thúc và **tính kết thúc** với các giả định đã nêu. Đó là một phương pháp kiểm tra ranh giới mạnh hơn việc chỉ nhìn giá trị `i` trong vài ví dụ.

## 6. Tìm kiếm tuyến tính: vị trí đầu, vị trí cuối và trường hợp không tìm thấy

**Yêu cầu:** cho danh sách `A` và giá trị `x`, trả chỉ số nhỏ nhất `i` sao cho `A[i] = x`; nếu không có, trả `-1`.

```python
def tim_dau_tien(a: list[int], x: int) -> int:
    for i in range(len(a)):
        if a[i] == x:
            return i
    return -1


print(tim_dau_tien([], 7))          # -1
print(tim_dau_tien([7], 7))         # 0
print(tim_dau_tien([4, 9, 2, 9], 9))  # 1
print(tim_dau_tien([4, 9, 2, 9], 8))  # -1
```

Nếu thay `range(len(a))` bằng `range(len(a)-1)`, thuật toán **bỏ sót phần tử cuối cùng**. Lỗi đôi khi không xuất hiện trong các ví dụ mà giá trị cần tìm nằm gần đầu; cần cố ý thử trường hợp chỉ khớp ở **vị trí cuối**.

### Các ca kiểm thử phân biệt rõ lỗi

| Danh sách | Giá trị tìm | Kết quả đúng | Lỗi có thể phát hiện |
| --- | ---: | ---: | --- |
| `[]` | 5 | -1 | Truy cập phần tử khi danh sách rỗng |
| `[5]` | 5 | 0 | Bỏ sót danh sách một phần tử |
| `[1,2,5]` | 5 | 2 | Không xét phần tử cuối |
| `[5,1,2]` | 5 | 0 | Bỏ sót phần tử đầu |
| `[1,5,5]` | 5 | 1 | Trả lần khớp cuối thay vì đầu |
| `[1,2,3]` | 5 | -1 | Truy cập `A[n]` sau khi duyệt hết |

Đừng gộp «không tìm thấy» với «đầu vào không hợp lệ»: nếu danh sách hoặc phép so sánh có hợp đồng riêng, cần xác thực và báo lỗi một cách rõ ràng trước khi trả vị trí.

## 7. Tìm kiếm nhị phân: ranh giới đóng/mở quyết định thuật toán

Tìm kiếm nhị phân đặc biệt dễ mắc lỗi lệch một vì mỗi lần lặp phải loại bỏ đúng một phần của **khoảng ứng viên**. Trước hết, giả sử `A` đã được **sắp xếp không giảm**.

Ta sẽ xây dựng một hàm **`lower_bound`**: tìm chỉ số đầu tiên có phần tử **lớn hơn hoặc bằng** `x`. Nếu không có phần tử nào như vậy, trả về `n` — **ranh giới sau phần tử cuối**, không phải chỉ số truy cập hợp lệ.

### 7.1. Quy ước khoảng nửa mở `[lo,hi)`

Khởi tạo:

```text
lo = 0
hi = n

Ứng viên đang xét: [lo, hi)
```

Mỗi lần chọn `mid = (lo + hi) // 2` trong ngữ cảnh Python (số nguyên không bị tràn theo kiểu cố định).

- Nếu `A[mid] < x`, mọi chỉ số `≤ mid` đều có giá trị **nhỏ hơn `x`** vì mảng đã sắp xếp. Loại chúng bằng `lo = mid + 1`.
- Nếu `A[mid] ≥ x`, `mid` có thể là vị trí đầu tiên phù hợp. Giữ `mid` trong khoảng ứng viên bằng `hi = mid`.

**Không** dùng `hi = mid - 1` trong phiên bản này, vì `hi` là **ranh giới loại trừ** và `mid` vẫn có thể là đáp án.

### 7.2. Cài đặt

```python
def lower_bound(a: list[int], x: int) -> int:
    """Chỉ số đầu tiên có a[i] >= x; trả len(a) nếu không có."""
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo


def tim_nhi_phan_dau_tien(a: list[int], x: int) -> int:
    i = lower_bound(a, x)
    return i if i < len(a) and a[i] == x else -1


print(lower_bound([], 3))                   # 0
print(lower_bound([1, 3, 3, 7], 3))         # 1
print(lower_bound([1, 3, 3, 7], 5))         # 3
print(lower_bound([1, 3, 3, 7], 8))         # 4
print(tim_nhi_phan_dau_tien([1, 3, 3, 7], 3))  # 1
print(tim_nhi_phan_dau_tien([1, 3, 3, 7], 8))  # -1
```

Đối với mảng rỗng, `lo=hi=0`, vòng lặp không chạy và `lower_bound` trả ranh giới `0` hợp lệ. Hàm tìm chính xác kiểm tra `i < len(a)` **trước khi đọc `a[i]`**, nên không truy cập ngoài mảng khi `i=n`.

### 7.3. Bảng lần vết khi có phần tử trùng

Cho `A = [1,3,3,7]` và `x=3`:

| Lần | `lo` | `hi` | `mid` | `A[mid]` | Điều kiện `A[mid] < 3` | Cập nhật |
| ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 | 0 | 4 | 2 | 3 | Sai | `hi = 2` |
| 2 | 0 | 2 | 1 | 3 | Sai | `hi = 1` |
| 3 | 0 | 1 | 0 | 1 | Đúng | `lo = 1` |
| Kết thúc | 1 | 1 | — | — | `lo < hi` sai | Trả `1` |

Hai phần tử bằng 3 nằm ở chỉ số 1 và 2, nhưng `lower_bound` trả **1**. Nếu dùng một bản tìm kiếm nhị phân «gặp bằng thì return ngay», chương trình có thể trả **2**, không thỏa đặc tả *vị trí đầu tiên*.

### 7.4. Bất biến và điều kiện dừng

Trong suốt vòng lặp, ta duy trì:

- `0 ≤ lo ≤ hi ≤ n`.
- Mọi chỉ số `i < lo` có `A[i] < x`.
- Mọi chỉ số `i ≥ hi` và `i < n` có `A[i] ≥ x`.

Khi `lo=hi`, vị trí `lo` chính là ranh giới đầu tiên giữa các phần tử nhỏ hơn `x` và phần tử lớn hơn hoặc bằng `x`. Mỗi vòng khi `lo<hi` đều giảm độ dài `hi-lo`: nếu `A[mid]<x` thì `lo` tăng, ngược lại `hi` giảm vì `mid<hi`. Do đó thuật toán kết thúc.

Số lần lặp tăng theo `O(log(n+1))`; bộ nhớ phụ `O(1)` với giả định so sánh và truy cập phần tử có chi phí hằng số. Điều kiện **mảng đã sắp xếp** là thiết yếu; nếu bỏ giả định đó, bất biến «các phần tử nằm trước/sau ranh giới có quan hệ thứ tự» không còn đúng.

### 7.5. Một quy ước khác: đoạn đóng `[lo,hi]`

Có thể viết tìm kiếm nhị phân với `lo=0`, `hi=n-1`, điều kiện lặp `lo <= hi`, cập nhật `hi = mid - 1` hoặc `lo = mid + 1` tùy nhánh. Đó là **quy ước đóng** và cũng có thể đúng.

Điểm mấu chốt: **không trộn** các thành phần của hai quy ước. Ví dụ dùng `hi=n` (nửa mở) nhưng xét `lo <= hi` (đóng) có nguy cơ truy cập `A[n]`; còn dùng `hi=mid-1` trong một thuật toán `lower_bound` nửa mở có thể bỏ qua vị trí đang là đáp án.

Trong ngôn ngữ có số nguyên cố định, biểu thức `lo + (hi-lo)//2` thường được ưu tiên so với `(lo+hi)//2` để tránh tràn ở phép cộng hai cận lớn; vẫn cần xác định phạm vi của kiểu số và phép trừ theo ngôn ngữ đang dùng.

## 8. Lát cắt, độ dài đoạn và mảng tổng tiền tố

### 8.1. Lấy đúng `k` phần tử

Python slice `a[l:r]` lấy các phần tử trong khoảng `[l,r)`. Muốn lấy đúng `k` phần tử bắt đầu từ `start`:

```python
def cat_dung_k(a: list[int], start: int, k: int) -> list[int]:
    if type(start) is not int or type(k) is not int:
        raise TypeError("start và k phải là số nguyên")
    if not (0 <= start <= len(a) and 0 <= k <= len(a) - start):
        raise ValueError("Đoạn yêu cầu nằm ngoài danh sách")
    return a[start : start + k]


a = [10, 20, 30, 40, 50]
print(cat_dung_k(a, 1, 3))  # [20, 30, 40]
print(cat_dung_k(a, 5, 0))  # []
```

Hàm kiểm tra ranh giới rõ ràng vì Python slice mặc định **không báo lỗi nếu ranh giới vượt danh sách**; nó có thể âm thầm trả ít phần tử hơn dự định. Ví dụ `a[3:999]` không ném lỗi chỉ vì `999` lớn hơn `len(a)`. Trong API cần «lấy đúng 3 phần tử», cách cắt âm thầm này có thể che mất lỗi của bên gọi.

Với `[start,start+k)`, độ dài bằng `k`. Nếu dùng `a[start:start+k-1]`, ta lấy `k-1` phần tử trong tình huống thông thường.

### 8.2. Tổng tiền tố (*prefix sum*)

Cho mảng số nguyên `a` có `n` phần tử. Định nghĩa `prefix` dài `n+1`:

$$
prefix[0]=0,\qquad prefix[i+1]=prefix[i]+a[i]
\quad(0\le i<n).
$$

Khi đó tổng các phần tử thuộc khoảng **nửa mở** `[l,r)` là:

$$
\operatorname{sum}(a[l:r])=prefix[r]-prefix[l].
$$

```python
def tao_prefix(a: list[int]) -> list[int]:
    prefix = [0]
    for x in a:
        prefix.append(prefix[-1] + x)
    return prefix


def tong_doan(prefix: list[int], l: int, r: int) -> int:
    n = len(prefix) - 1
    if type(l) is not int or type(r) is not int:
        raise TypeError("Hai ranh giới phải là số nguyên")
    if not 0 <= l <= r <= n:
        raise ValueError("Yêu cầu 0 <= l <= r <= n")
    return prefix[r] - prefix[l]


a = [2, 5, 8, 1]
p = tao_prefix(a)          # [0, 2, 7, 15, 16]
print(tong_doan(p, 1, 3)) # 5 + 8 = 13
print(tong_doan(p, 2, 2)) # 0 (đoạn rỗng)
print(tong_doan(p, 0, 4)) # 16 (cả mảng)
```

**Vì sao có `n+1` ô?** `prefix[i]` biểu diễn tổng của **`i` phần tử đầu**, nên ngoài `n` ranh giới phần tử còn cần giá trị ở ranh giới 0. Chỉ số `prefix[n]` hợp lệ dù `a[n]` không hợp lệ. Đây là ví dụ quan trọng cho thấy **giới hạn chỉ số phụ thuộc cấu trúc đang được truy cập**, không chỉ phụ thuộc vào `n` gốc.

### 8.3. Độ dài cửa sổ và sai sót khi cập nhật

Với cửa sổ nửa mở `[l,r)`, số phần tử đang nằm trong cửa sổ là `r-l`. Nếu cần cửa sổ **độ dài chính xác `k`**, điều kiện là `r-l=k`.

Khi chuyển từ `[l,r)` sang `[l+1,r+1)`, ta **loại `a[l]`** và **thêm `a[r]`**. Đối với cửa sổ cuối cùng kết thúc ở `n`, không được cố thêm `a[n]`.

```python
def tong_tung_cua_so(a: list[int], k: int) -> list[int]:
    if type(k) is not int or not 1 <= k <= len(a):
        raise ValueError("k phải từ 1 đến độ dài danh sách")

    tong = sum(a[:k])
    ket_qua = [tong]
    for r in range(k, len(a)):
        tong += a[r] - a[r - k]
        ket_qua.append(tong)
    return ket_qua


print(tong_tung_cua_so([2, 5, 8, 1], 2))  # [7, 13, 9]
```

Với `n` phần tử và `1 ≤ k ≤ n`, số cửa sổ độ dài `k` là **`n-k+1`**. Trường hợp `k=n` có đúng **một** cửa sổ, `k=1` có `n` cửa sổ. Công thức `n-k` sẽ thiếu cửa sổ cuối.

## 9. Mảng hai chiều: hàng và cột có ranh giới riêng

Một lưới có `R` hàng và `C` cột, đánh chỉ số từ 0, có miền tọa độ:

$$
0\le r<R,\qquad 0\le c<C.
$$

Với ma trận:

```text
      c=0  c=1  c=2
r=0    1    2    3
r=1    4    5    6
```

Ta có `R=2`, `C=3`. Ô cuối là `(1,2)`; không tồn tại ô hàng `2` hay cột `3`. Nhầm `R` với `C` có thể không bị phát hiện khi chỉ thử **ma trận vuông**, nên cần kiểm thử cả trường hợp **2×3** và **3×2**.

### 9.1. Duyệt tất cả ô

```python
def tong_ma_tran(grid: list[list[int]]) -> int:
    if not grid:
        return 0
    cols = len(grid[0])
    if any(len(row) != cols for row in grid):
        raise ValueError("Ma trận phải có số cột bằng nhau")

    tong = 0
    for r in range(len(grid)):
        for c in range(cols):
            tong += grid[r][c]
    return tong


print(tong_ma_tran([[1, 2, 3], [4, 5, 6]]))  # 21
print(tong_ma_tran([]))                      # 0
```

Trường hợp `grid=[]` không có hàng nào. Trường hợp `grid=[[],[]]` có hai hàng nhưng **không có cột**, nên hai vòng lặp bên trong cũng không truy cập ô nào. Kiểm tra hình chữ nhật giúp tránh lỗi khi một hàng ngắn hơn các hàng khác.

### 9.2. Kiểm tra ô láng giềng

Khi duyệt lưới hay đồ thị ô, cần kiểm tra cả hai tọa độ:

```python
def lang_gieng_bon_huong(
    r: int, c: int, rows: int, cols: int
) -> list[tuple[int, int]]:
    if not (0 <= r < rows and 0 <= c < cols):
        raise ValueError("Ô gốc phải nằm trong lưới không rỗng")

    ket_qua = []
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nr, nc = r + dr, c + dc
        if 0 <= nr < rows and 0 <= nc < cols:
            ket_qua.append((nr, nc))
    return ket_qua


print(lang_gieng_bon_huong(0, 0, 2, 3))  # [(1, 0), (0, 1)]
```

Ở góc trên bên trái, hai hướng **trên** và **trái** vượt biên, vì thế chỉ có hai láng giềng. Nếu thay `nr < rows` bằng `nr <= rows`, chương trình có thể tạo tọa độ hàng `rows` không tồn tại.

## 10. Chỉ số, byte và ký tự: ranh giới không phải lúc nào cũng trùng nhau

Với văn bản Unicode, phải phân biệt:

- **Byte:** đơn vị lưu hoặc truyền dữ liệu.
- **Unicode code point:** điểm mã trừu tượng, ví dụ ký tự `A` là U+0041.
- **Grapheme cluster:** đơn vị ký tự được người dùng cảm nhận, có thể gồm nhiều code point.

Ví dụ trong Python:

```python
chu = "é"     # U+00E9, một code point
print(len(chu))                  # 1
print(len(chu.encode("utf-8")))  # 2 byte

to_hop = "e\u0301"  # chữ e và dấu sắc kết hợp
print(len(to_hop))               # 2 code point
print(len(to_hop.encode("utf-8")))  # 3 byte
```

Hai chuỗi có thể hiển thị rất giống nhau nhưng độ dài theo **code point** và theo **byte** khác nhau. Python `len(str)` đếm code point của chuỗi, không phải số byte UTF-8 hay số grapheme cluster hiển thị. Vì vậy, một yêu cầu «cắt 10 ký tự người dùng nhìn thấy» cần quy tắc phân đoạn khác với «lấy 10 byte» hoặc «lấy 10 code point».

Lỗi lệch một đơn vị ở ranh giới byte có thể cắt **giữa chuỗi byte UTF-8** của một ký tự, khiến bộ giải mã không thể phân tích đoạn đó thành văn bản hợp lệ. Trên những ngôn ngữ hoặc API dùng **UTF-16 code units**, ranh giới lại khác; cần tìm hiểu rõ đơn vị mà API đang đánh chỉ số.

### Chỉ số âm trong Python là quy tắc riêng

Python cho phép `a[-1]` lấy phần tử cuối **khi danh sách không rỗng**. Nhưng không nên dùng điều đó để suy ra `-1` là chỉ số hợp lệ phổ quát trong mọi ngôn ngữ, hoặc rằng một công thức truy cập ngoài miền `[0,n)` là an toàn. Nếu tài liệu thuật toán quy ước chỉ số không âm, cần giữ đúng quy ước đó khi chứng minh.

## 11. Phân trang dữ liệu: số trang và offset là hai quy ước khác nhau

Nhiều API hoặc giao diện đánh số trang **từ 1**, còn bộ lọc dữ liệu và SQL `OFFSET` lại đếm số bản ghi bỏ qua **từ 0**.

Nếu:

- `page` là số trang bắt đầu từ 1;
- `size` là số phần tử tối đa mỗi trang, phải `size>0`;
- `n` là tổng số phần tử;

thì:

$$
offset=(page-1)\cdot size.
$$

Trong mảng đánh chỉ số từ 0, trang `page` ứng với khoảng:

$$
[\,offset,\ \min(offset+size,n)\,).
$$

Khi `offset\ge n`, trang không có phần tử. Theo một quy ước phổ biến, tổng số trang với `n>0` là:

$$
pages=\left\lceil\frac{n}{size}\right\rceil
=\left\lfloor\frac{n+size-1}{size}\right\rfloor.
$$

Khi `n=0`, có thể định nghĩa `pages=0`; một số giao diện vẫn hiển thị «trang 1 trống», nhưng đó là **quy tắc trình bày**, không phải có một trang dữ liệu chứa phần tử.

### 11.1. Ví dụ 23 phần tử, mỗi trang 10 phần tử

| Trang người dùng | `offset` | Khoảng chỉ số | Số phần tử |
| ---: | ---: | --- | ---: |
| 1 | 0 | `[0,10)` | 10 |
| 2 | 10 | `[10,20)` | 10 |
| 3 | 20 | `[20,23)` | 3 |
| 4 | 30 | Rỗng vì bắt đầu sau dữ liệu | 0 |

Số trang dữ liệu là **3**. Nếu tính `offset = page*size`, «trang 1» sẽ bắt đầu ở chỉ số 10 và **bỏ mất 10 bản ghi đầu tiên**.

### 11.2. Hiện thực Python

```python
def lay_trang(a: list[int], page: int, size: int) -> list[int]:
    if type(page) is not int or page < 1:
        raise ValueError("page phải là số nguyên từ 1")
    if type(size) is not int or size <= 0:
        raise ValueError("size phải là số nguyên dương")

    start = (page - 1) * size
    end = min(start + size, len(a))
    return a[start:end]


a = list(range(23))
print(lay_trang(a, 1, 10))  # [0, 1, ..., 9]
print(lay_trang(a, 3, 10))  # [20, 21, 22]
print(lay_trang(a, 4, 10))  # []
```

Trong SQL, logic tương tự có thể là:

```sql
SELECT id, title
FROM lessons
ORDER BY id
LIMIT 10 OFFSET 20;
```

Truy vấn minh họa lấy tối đa 10 bản ghi sau khi bỏ qua 20 bản ghi đầu tiên theo thứ tự `id`. **`ORDER BY` cần thiết** nếu muốn các trang có thứ tự ổn định theo một quy tắc xác định; trong ứng dụng thực, nên chọn khóa sắp xếp đủ duy nhất để tránh thứ tự không xác định khi các giá trị bằng nhau.

**Ranh giới thực tế:** khi dữ liệu bị thêm/xóa giữa hai lần lấy trang, phân trang bằng `OFFSET` vẫn có thể tạo bản ghi bị lặp hoặc bỏ sót do tập kết quả thay đổi. Đây không còn đơn thuần là lỗi `+1/-1` trong công thức mà là vấn đề **ảnh chụp dữ liệu, tính nhất quán và lựa chọn chiến lược phân trang** (ví dụ phân trang theo khóa/cursor khi phù hợp).

## 12. Khoảng thời gian: nên xác định ranh giới nửa mở

Giả sử tính số yêu cầu API xảy ra trong một ngày theo **múi giờ đã xác định**. Nếu dùng khoảng:

```text
[2026-11-29 00:00, 2026-11-30 00:00)
```

thì sự kiện đúng vào **đầu ngày 29** được tính; sự kiện đúng vào **đầu ngày 30** không được tính. Khoảng của ngày tiếp theo bắt đầu tại đúng ranh giới đó, vì thế không bị đếm trùng.

Viết truy vấn minh họa:

```sql
SELECT COUNT(*)
FROM request_log
WHERE observed_at >= :from_time
  AND observed_at < :to_time;
```

Hai tham số phải cùng quy ước biểu diễn thời điểm (ví dụ UTC) và có giá trị cụ thể phù hợp miền dữ liệu. Nếu báo cáo dựa trên ngày địa phương, cần chuyển **hai ranh giới đầu ngày địa phương** sang thời điểm UTC tương ứng; không phải ngày nào ở mọi múi giờ cũng dài đúng 24 giờ do quy tắc đổi giờ mùa hè ở một số nơi.

### Vì sao không nên kết thúc ở «23:59:59»?

Một hệ thống có thể lưu thời điểm chính xác tới mili giây, micro giây hoặc đơn vị khác. Nếu dùng `<= 23:59:59`, các sự kiện như `23:59:59.500` có thể bị **bỏ sót**. Thay bằng `< 00:00` của ngày hôm sau giúp tránh phải đoán **đơn vị thời gian nhỏ nhất** của hệ thống.

### Khi nào cần biên đóng?

Nếu quy định nghiệp vụ nói «nộp bài **đến đúng 17:00:00 vẫn hợp lệ**», điều kiện có thể là `submitted_at <= deadline`. Dùng `< deadline` sẽ từ chối trường hợp đúng bằng hạn chót. **Không có toán tử nào luôn đúng trong mọi bài toán**: cần dựa vào ý nghĩa «trước», «trước hoặc bằng», «từ», «đến hết» trong đặc tả.

## 13. Độ dài bộ đệm, ranh giới lưu trữ và nguy cơ vượt phạm vi

Với bộ đệm chứa `n` byte, miền địa chỉ hợp lệ để truy cập **các byte dữ liệu** thường được mô tả tương đối là `[0,n)`. Ghi hoặc đọc phần tử tại độ lệch `n` nằm **ngoài vùng `n` byte**, trừ khi vùng thực sự được cấp phát lớn hơn và hợp đồng cho phép truy cập.

### 13.1. Chuỗi kết thúc bằng byte 0

Trong C, một chuỗi theo quy ước **NUL-terminated** có `n` byte nội dung cần thêm **một byte `'\0'`** để đánh dấu kết thúc. Vì vậy vùng chứa tối thiểu phải có `n+1` byte:

```c
/* Ví dụ ý tưởng: "cat" có 3 byte nội dung ASCII
   cộng 1 byte kết thúc. */
char word[4] = {'c', 'a', 't', '\0'};
```

Kích thước của bộ đệm `word` là 4; chỉ số `0,1,2,3` đều nằm trong bộ đệm. Chỉ số `3` là byte kết thúc chứ **không phải một chữ cái của từ**. Nếu chỉ cấp phát 3 byte mà vẫn ghi `'\0'` vào `word[3]`, chương trình ghi ngoài phạm vi.

**Cần phân biệt:** số byte nội dung, số ô nhớ đã cấp phát và chỉ số ranh giới cuối không phải luôn bằng nhau. Các API hệ thống có thể dùng những quy ước khác nhau về **kích thước dung lượng**, **số byte thực đọc/ghi** và **có bao gồm byte kết thúc hay không**; phải đọc đúng hợp đồng API.

### 13.2. Sai biên có thể là lỗi bảo mật

Trong các ngôn ngữ cho phép thao tác bộ nhớ trực tiếp, vượt ranh giới có thể dẫn đến hỏng dữ liệu hoặc nguy cơ an toàn thông tin. Một số ngôn ngữ quản lý kiểm tra biên và phát sinh ngoại lệ thay vì đọc/ghi ngoài vùng được phép. Cả hai trường hợp đều là **vi phạm đặc tả**, chỉ khác cơ chế phát hiện và hậu quả.

Trong tính toán kích thước cần cấp phát, còn phải xét **tràn số nguyên**: phép tính `n+1` hoặc `count*element_size` có thể không biểu diễn được trong kiểu số hữu hạn. Kiểm tra `0 ≤ index < capacity` chỉ an toàn khi `capacity` thực sự là dung lượng đã cấp phát và các phép tính chỉ số/kích thước được thực hiện đúng quy tắc kiểu dữ liệu.

## 14. Kiểm thử điều kiện biên có hệ thống

Kiểm thử chỉ bằng vài dữ liệu «bình thường» có thể không phát hiện lỗi lệch một. Phương pháp hiệu quả là **phân hoạch lớp tương đương** rồi **chọn giá trị ở sát biên**.

### 14.1. Bộ mẫu cho miền giá trị

Nếu điều kiện đầu vào là `0 ≤ x ≤ 100`, chọn:

| Nhóm | Giá trị minh họa | Mục đích |
| --- | --- | --- |
| Ngay dưới biên dưới | `-1` | Phải bị từ chối |
| Đúng biên dưới | `0` | Phải được chấp nhận |
| Ngay trên biên dưới | `1` | Giá trị hợp lệ |
| Bên trong miền | `50` | Trường hợp thông thường |
| Ngay dưới biên trên | `99` | Giá trị hợp lệ |
| Đúng biên trên | `100` | Phải được chấp nhận |
| Ngay trên biên trên | `101` | Phải bị từ chối |

Nếu quy tắc lại là **`x > 50`** thì bộ ba cần thử là `49,50,51`. Giá trị `50` là ca phân biệt giữa `>` và `>=`.

### 14.2. Bộ mẫu cho cấu trúc dữ liệu

Đối với thuật toán có mảng và chỉ số:

- **Độ dài `n`:** thử 0, 1, 2 và một kích thước lớn hơn.
- **Vị trí mục tiêu:** phần tử đầu, phần tử cuối, ở giữa, không có.
- **Trùng lặp:** nhiều phần tử cùng giá trị; yêu cầu vị trí **đầu** hay **cuối**?
- **Đoạn:** `[0,0)`, `[0,1)`, `[0,n)`, `[n,n)`, `[n-1,n)` khi `n>0`.
- **Biến thể hai chiều:** lưới 1×1, 1×N, N×1, N×M không vuông và các ô ở góc.
- **Phân trang:** trang 1, trang cuối đầy, trang cuối không đầy, trang ngay sau cuối.

### 14.3. Kiểm thử theo đặc tính (*property-based thinking*)

Ngoài so sánh từng đầu ra cụ thể, ta còn có thể kiểm tra **tính chất phải luôn đúng**.

Ví dụ với hàm `lower_bound` trên mảng đã sắp xếp:

1. Kết quả `i` phải thỏa `0 ≤ i ≤ n`.
2. Mọi phần tử trước `i` phải nhỏ hơn `x`.
3. Nếu `i < n`, phần tử tại `i` phải lớn hơn hoặc bằng `x`.

Đây là những thuộc tính đủ để nhận diện **ranh giới đầu tiên**; chúng phản ánh bất biến của thuật toán. Ta có thể dùng công cụ sinh dữ liệu kiểm thử hoặc viết vòng kiểm tra nhỏ, nhưng phải bảo đảm **đầu vào sinh ra thỏa tiền điều kiện sắp xếp**.

### 14.4. Thí dụ kiểm thử Python với thư viện chuẩn

```python
from bisect import bisect_left


def kiem_tra_lower_bound():
    cac_mang = [
        [],
        [3],
        [1, 3, 3, 7],
        [2, 2, 2],
        [-5, -1, 0, 4],
    ]

    for a in cac_mang:
        for x in range(-6, 10):
            i = lower_bound(a, x)
            assert i == bisect_left(a, x)
            assert 0 <= i <= len(a)
            assert all(v < x for v in a[:i])
            assert all(v >= x for v in a[i:])


# Sau khi định nghĩa lower_bound, có thể gọi kiem_tra_lower_bound().
```

`bisect_left` là hàm chuẩn của Python để tìm điểm chèn phía trái trong dãy đã sắp xếp, nên có thể dùng làm **nguồn đối chiếu trong kiểm thử** cho hàm tự viết. Nhưng việc kết quả khớp trên tập dữ liệu kiểm thử hữu hạn **không thay thế** chứng minh bất biến và điều kiện dừng cho mọi đầu vào hợp lệ.

### 14.5. Bảng quyết định và đánh giá tự động

Đôi khi cần kiểm tra một ranh giới không liên quan đến mảng. Ví dụ chính sách chấm điểm minh họa:

```text
Nếu điểm >= 60: Đạt.
Ngược lại: Không đạt.
```

Bảng kiểm thử tối thiểu nên có `59`, `60`, `61`, cùng dữ liệu không hợp lệ nếu hệ thống giới hạn điểm. Việc chỉ thử `40` và `80` không phân biệt được triển khai dùng `>=60` hay `>60`.

## 15. Quy trình phát hiện và sửa một lỗi lệch một đơn vị

Khi nghi có sai số lượng phần tử, vòng lặp hoặc ranh giới, hãy làm theo quy trình:

1. **Viết lại hợp đồng:** hàm cần xử lý bao nhiêu phần tử, có bao gồm đầu/cuối không, trả chỉ số hay số thứ tự?
2. **Chọn một quy ước đoạn:** `[l,r)` hoặc `[l,r]`; ghi rõ nghĩa của `l,r,n`.
3. **Viết bất biến:** sau mỗi bước, những phần tử nào đã xử lý, những phần tử nào chưa?
4. **Kiểm tra khởi tạo:** giá trị đầu tiên của chỉ số có nằm đúng tại ranh giới bắt đầu không?
5. **Kiểm tra điều kiện lặp:** có đi đúng tới ranh giới cuối và dừng trước truy cập không hợp lệ không?
6. **Kiểm tra cập nhật:** sau mỗi lần lặp, trạng thái tiến đúng một bước hay đúng độ dài cửa sổ cần thiết không?
7. **Lần vết ba loại đầu vào:** rỗng, một phần tử và đầu vào có phần tử kết quả ở cuối.
8. **Kiểm thử cả hai phía ngưỡng:** `b-1,b,b+1` với miền số nguyên; với thời gian dùng các thời điểm ngay trước, đúng bằng và sau ngưỡng theo độ chính xác hệ thống.
9. **Kiểm tra hậu điều kiện:** trả về có nằm trong miền kết quả, mọi phần tử cần xét đã xét đủ, các đoạn ghép có thiếu/trùng không?

### Sơ đồ kiểm tra ranh giới

```mermaid
flowchart TD
    S["Phát hiện nghi vấn lệch biên"] --> A["Định nghĩa miền và quy ước khoảng"]
    A --> B["Ghi rõ giá trị khởi tạo, điều kiện, cập nhật"]
    B --> C{"Mọi truy cập đều thuộc [0,n)?"}
    C -- "Không" --> F["Sửa chỉ số hoặc thứ tự kiểm tra"]
    C -- "Có" --> D{"Có xét đủ các phần tử cần xử lý?"}
    D -- "Không" --> F
    D -- "Có" --> E["Lần vết rỗng, một phần tử, cuối mảng và ngưỡng"]
    E --> G{"Hậu điều kiện và bất biến đúng?"}
    G -- "Không" --> F
    F --> B
    G -- "Có" --> H["Kiểm thử thêm và hoàn tất"]
```

Đôi khi lỗi đến từ việc mô hình hóa sai yêu cầu chứ không phải từ toán tử. Ví dụ một đặc tả nói «10 bản ghi gần nhất» nhưng mã lại dùng ngày bắt đầu/kết thúc không đúng múi giờ; lúc này cần sửa **định nghĩa ranh giới dữ liệu**, không chỉ thay `<` bằng `<=`.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| «Mảng có `n` phần tử thì `A[n]` là phần tử cuối» | Chỉ số từ 0 chỉ đi tới `n-1` | `n` là ranh giới sau cuối |
| «Luôn dùng `<=` để không bỏ sót phần tử cuối» | Có thể tạo thêm lần lặp với `i=n` | Đặt điều kiện theo quy ước chỉ số |
| «Khoảng `[l,r)` có `r-l+1` phần tử» | Đầu cuối `r` bị loại trừ | Độ dài là `r-l` |
| «Đoạn rỗng luôn là lỗi» | `[l,l)` có nghĩa hợp lệ trong nhiều thuật toán | Phân biệt khoảng rỗng với truy cập sai |
| «Slice Python vượt biên sẽ luôn báo lỗi» | Slice thường được cắt về miền hợp lệ | Tự xác thực nếu hợp đồng yêu cầu đúng số phần tử |
| «Tìm nhị phân gặp bằng thì chắc chắn là vị trí đầu» | Có thể gặp một phần tử trùng ở giữa | Dùng lower_bound nếu yêu cầu phần tử đầu tiên |
| «`hi=mid-1` đúng cho mọi tìm kiếm nhị phân» | Phụ thuộc khoảng đóng hay nửa mở | Giữ nhất quán quy ước đầu/cuối |
| «Số trang và offset đều bắt đầu từ 1» | Offset là số bản ghi bỏ qua từ 0 | `offset=(page-1)*size` với page từ 1 |
| «Một ngày luôn kết thúc ở 23:59:59» | Có độ chính xác dưới giây; múi giờ có quy tắc riêng | Dùng ranh giới đầu ngày kế tiếp, khoảng nửa mở |
| «Số byte luôn bằng số ký tự» | UTF-8 và grapheme cluster có độ dài khác nhau | Chỉ rõ đơn vị đang được đánh chỉ số |
| «Thử vài dữ liệu đủ để chứng minh không có lỗi biên» | Lỗi có thể chỉ xuất hiện ở rỗng/đầu/cuối | Dùng ca biên và bất biến vòng lặp |

## 17. Bài tập tự luyện có gợi ý

### Bài 1 — Đếm số lần lặp

Với `n=5`, các vòng sau chạy bao nhiêu lần? Chỉ số nào được sinh ra?

```python
for i in range(n):        # A
    pass

for i in range(1, n + 1): # B
    pass

for i in range(n - 1):    # C
    pass
```

**Đáp án:** A sinh `0,1,2,3,4` (5 lần); B sinh `1,2,3,4,5` (5 lần, phù hợp số thứ tự từ 1 nhưng không phải chỉ số mảng 0-based); C sinh `0,1,2,3` (4 lần).

### Bài 2 — Chuyển khoảng

Cho mảng dài 10 và yêu cầu lấy các phần tử có chỉ số từ 3 **đến hết** 7. Hãy viết khoảng đóng, khoảng nửa mở và slice Python; tính số phần tử.

**Đáp án:** `[3,7]` tương đương `[3,8)`, slice `a[3:8]`; có `8-3=5` phần tử.

### Bài 3 — Phát hiện lỗi tìm kiếm

Cho:

```python
def sai(a, x):
    for i in range(len(a) - 1):
        if a[i] == x:
            return i
    return -1
```

Hãy đưa ra một phản ví dụ ngắn nhất chứng minh hàm sai, rồi sửa.

**Gợi ý:** `a=[7]`, `x=7`. Vòng lặp `range(0)` không chạy nên trả `-1` thay vì `0`. Sửa thành `range(len(a))`; thử thêm `a=[]` và `a=[3,7]`.

### Bài 4 — Lần vết tìm kiếm nhị phân

Với `a=[1,3,3,7]`, hãy lần vết hàm `lower_bound` ở phần 7 cho `x=5` và `x=8`. Kết quả trả về có luôn là chỉ số phần tử hợp lệ không?

**Đáp án đối chiếu:** `lower_bound(a,5)=3`; `lower_bound(a,8)=4`. Giá trị 4 bằng độ dài mảng là **ranh giới hợp lệ**, nhưng **không phải chỉ số được phép truy cập**. Khi kiểm tra sự tồn tại của giá trị, phải xác nhận `i < len(a)` trước khi đọc `a[i]`.

### Bài 5 — Cửa sổ có độ dài cố định

Cho `a=[2,5,8,1]` và `k=3`. Có bao nhiêu cửa sổ con liên tiếp độ dài 3? Liệt kê chúng và tính tổng.

**Đáp án:** có `4-3+1=2` cửa sổ: `[2,5,8]` có tổng 15 và `[5,8,1]` có tổng 14. Nếu lặp `range(n-k)` sẽ chỉ có một lần, làm mất cửa sổ thứ hai.

### Bài 6 — Phân trang

Có 25 bản ghi, `size=10`, số trang bắt đầu từ 1. Tính `offset` và khoảng chỉ số cho các trang 1, 2, 3 và 4; tổng số trang có dữ liệu là bao nhiêu?

**Đáp án:** các offset lần lượt `0,10,20,30`; khoảng có dữ liệu lần lượt `[0,10),[10,20),[20,25)` và rỗng; có **3** trang dữ liệu.

### Bài 7 — Đoạn thời gian

Một sự kiện được ghi lúc `2026-11-30T00:00:00Z`. Nó có thuộc báo cáo ngày `2026-11-29` theo khoảng `[2026-11-29T00:00:00Z,2026-11-30T00:00:00Z)` không? Nếu dùng `<=` cho ranh giới cuối thì điều gì xảy ra?

**Đáp án:** sự kiện **không thuộc** ngày 29. Nếu cả hai ngày dùng ranh giới cuối `<=`, sự kiện đúng 00:00 có nguy cơ bị **đếm ở cả hai ngày**. Khoảng nửa mở giúp các kỳ báo cáo liền nhau không chồng lắp.

### Bài 8 — Chứng minh bất biến

Với vòng lặp tính tổng ở phần 5, hãy chứng minh ba bước **khởi tạo–duy trì–kết thúc** cho bất biến «`tong` là tổng các phần tử thuộc `[0,i)`». Vì sao chỉ kiểm tra `i<n` mà **không tăng `i`** khiến chứng minh kết thúc thất bại?

**Gợi ý:** không có bước tăng, đại lượng `n-i` không giảm sau mỗi vòng; chương trình có thể lặp vô hạn dù mỗi lần truy cập `A[i]` đều nằm trong phạm vi hợp lệ.

### Bài 9 — Phạm vi ở mảng hai chiều

Cho lưới 2 hàng, 3 cột. Hãy liệt kê mọi cặp chỉ số hợp lệ; nêu các láng giềng bốn hướng của ô `(1,2)` và giải thích tại sao cần kiểm tra `rows` và `cols` riêng.

**Đáp án:** các ô `(0,0),(0,1),(0,2),(1,0),(1,1),(1,2)`. Ô `(1,2)` có láng giềng hợp lệ `(0,2)` và `(1,1)`. Hàng 2 và cột 3 không tồn tại.

## 18. Bảng kiểm trước khi kết luận chương trình đúng

1. **Miền dữ liệu:** danh sách có `n` phần tử hay số thứ tự từ 1 đến `n`? Có thể rỗng không?
2. **Quy ước đoạn:** đầu/cuối được bao gồm hay loại trừ? Độ dài đoạn tính bằng công thức nào?
3. **Truy cập an toàn:** mọi lần đọc/ghi `A[i]` có chứng minh được `0 ≤ i < n` không?
4. **Khởi tạo:** chỉ số ban đầu và ranh giới cuối có đúng với quy ước đã chọn không?
5. **Điều kiện lặp:** có kiểm tra đúng dấu `<,≤,>,≥` và đúng thời điểm không?
6. **Cập nhật:** vòng lặp có tiến triển và có dừng trước lần truy cập ngoài phạm vi không?
7. **Trường hợp biên:** đã xét 0, 1, phần tử đầu/cuối, giá trị đúng ngưỡng và không có kết quả chưa?
8. **Đơn vị:** chỉ số đang đếm phần tử, byte, code point, grapheme, bản ghi hay mốc thời gian?
9. **Chuyển quy ước:** khi nối với API, SQL hoặc giao diện, đã chuyển đổi 0-based/1-based và đóng/mở đúng chưa?
10. **Bất biến và hậu điều kiện:** khi thuật toán dừng, có chắc đã xử lý đủ và không xử lý thừa không?
11. **Giới hạn thực tế:** bộ đệm, kiểu số, phép cấp phát, độ chính xác thời gian và dữ liệu đồng thời có được xét không?

**Ghi nhớ:** lỗi lệch một đơn vị hiếm khi được giải quyết bền vững chỉ bằng cách «thêm hoặc bớt 1 cho đến khi hết lỗi». Hãy **định nghĩa đúng miền chỉ số**, tách **phần tử** khỏi **ranh giới**, chọn một quy ước khoảng nhất quán và chứng minh **khởi tạo–duy trì–kết thúc**. Với những cơ sở ấy, các bài toán vòng lặp, tìm kiếm, phân trang, xử lý chuỗi và dữ liệu hệ thống trở nên dễ kiểm tra hơn, kể cả khi kích thước đầu vào hoặc môi trường thực thi thay đổi.
