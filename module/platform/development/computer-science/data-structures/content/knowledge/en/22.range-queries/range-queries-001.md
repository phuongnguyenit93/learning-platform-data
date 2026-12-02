# Mô hình truy vấn trên đoạn và quy ước biên

> **Chương:** Truy vấn đoạn  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Một **truy vấn đoạn** (*range query*) yêu cầu tính một kết quả trên một phần liên tiếp của dãy, chẳng hạn tổng, giá trị nhỏ nhất, lớn nhất, số phần tử thỏa điều kiện hoặc phép kết hợp trên các phần tử trong khoảng chỉ số. Cùng một bài toán có thể được cài đặt bằng cách quét trực tiếp, prefix sum, Fenwick tree, segment tree hoặc sparse table; lựa chọn phụ thuộc vào loại phép tổng hợp và tần suất cập nhật dữ liệu.

Trước khi chọn cấu trúc dữ liệu, cần xác định chính xác **đoạn nào được truy vấn**. Khác biệt giữa đoạn đóng `[l,r]` và đoạn nửa mở `[l,r)` là nguồn phổ biến của lỗi lệch một đơn vị (*off-by-one*). Bài học này chọn đoạn nửa mở làm quy ước nội bộ: bao gồm chỉ số `l` và không bao gồm chỉ số `r`. Nhờ đó, độ dài đoạn luôn bằng `r-l`, đoạn rỗng biểu diễn tự nhiên bằng `[l,l)`, và biên phải có thể bằng `n` với mảng `n` phần tử.

Ta sẽ xây dựng mô hình truy vấn, chuyển đổi giữa các quy ước chỉ số, xử lý đoạn rỗng/đơn phần tử/toàn mảng, phân biệt truy vấn tĩnh và động, rồi liên hệ các mô hình với prefix sum, difference array, Fenwick tree và segment tree. Mục tiêu là tạo một hợp đồng biên rõ ràng trước khi viết thuật toán trong phạm vi `COMPUTER_SCIENCE_DATA_STRUCTURES`.

## 1. Mô hình truy vấn đoạn

Cho mảng:

\[
A=[A_0,A_1,\ldots,A_{n-1}]
\]

với `n` phần tử được đánh chỉ số từ `0` đến `n-1`. Một truy vấn trên đoạn nhận hai biên `l` và `r`, rồi tổng hợp các phần tử thuộc đoạn đó.

Với quy ước nửa mở:

\[
A[l:r]=\{A_i\mid l\le i<r\}.
\]

Một truy vấn tổng có thể viết:

\[
Q_{\mathrm{sum}}(l,r)=\sum_{i=l}^{r-1} A_i.
\]

Một truy vấn min:

\[
Q_{\min}(l,r)=\min_{l\le i<r} A_i.
\]

Các truy vấn khác có thể đếm số phần tử, tính max, gcd, XOR, nối chuỗi hoặc kết hợp một phép toán khác. Hai biên là một phần của **API truy vấn**; mọi cấu trúc dữ liệu bên dưới phải dùng cùng một cách hiểu.

### 1.1. Miền biên hợp lệ

Với mảng dài `n`, đoạn nửa mở hợp lệ khi:

\[
0\le l\le r\le n.
\]

Điều này cho phép:

- `l=0`: bắt đầu từ phần tử đầu tiên.
- `r=n`: kết thúc ngay sau phần tử cuối cùng.
- `l=r`: đoạn rỗng.
- `l=0,r=n`: toàn bộ mảng.

Độ dài đoạn:

\[
|[l,r)|=r-l.
\]

Không có phép cộng thêm 1. Đây là đặc điểm giúp đoạn nửa mở thuận tiện trong vòng lặp và API.

### 1.2. Ví dụ cụ thể

Cho:

```python
A = [4, 7, -2, 5, 9]
```

| Đoạn | Chỉ số được lấy | Phần tử | Độ dài |
|---|---|---|---:|
| `[0,5)` | 0, 1, 2, 3, 4 | 4, 7, -2, 5, 9 | 5 |
| `[1,4)` | 1, 2, 3 | 7, -2, 5 | 3 |
| `[2,3)` | 2 | -2 | 1 |
| `[3,3)` | không có | rỗng | 0 |
| `[4,5)` | 4 | 9 | 1 |
| `[5,5)` | không có | rỗng | 0 |

Với `[1,4)`:

\[
Q_{\mathrm{sum}}(1,4)=7+(-2)+5=10.
\]

Chỉ số 4 không được lấy vì biên phải bị loại trừ.

## 2. Đoạn nửa mở và đoạn đóng

Hai quy ước thường gặp là:

- **Đoạn đóng** `[l,r]`: lấy cả phần tử ở chỉ số `l` và `r`.
- **Đoạn nửa mở** `[l,r)`: lấy phần tử ở chỉ số `l` nhưng không lấy phần tử ở chỉ số `r`.

Với đoạn đóng hợp lệ trên mảng đánh chỉ số từ 0:

\[
0\le l\le r<n,\qquad length=r-l+1.
\]

Với đoạn nửa mở:

\[
0\le l\le r\le n,\qquad length=r-l.
\]

### 2.1. Chuyển đổi giữa các quy ước

| Cách gọi đầu vào | Đoạn nửa mở tương đương |
|---|---|
| Zero-based inclusive `[L,R]` | `[L,R+1)` |
| Zero-based half-open `[L,R)` | Giữ nguyên `[L,R)` |
| One-based inclusive `[L,R]` | `[L-1,R)` |
| Python slice `A[L:R]` | Đã là `[L,R)` |

Ví dụ, người dùng nhập chỉ số one-based inclusive `[2,4]` trên dãy `[10,20,30,40,50]`. Đổi sang zero-based half-open:

\[
[L-1,R)=[1,4),
\]

nên lấy `[20,30,40]`.

Với zero-based inclusive `[1,3]`, đổi thành `[1,4)`, cũng lấy ba phần tử đó.

### 2.2. Vì sao nên chuẩn hóa ngay ở biên API?

Nếu một chương trình dùng đoạn đóng ở giao diện nhưng dùng đoạn nửa mở trong cấu trúc dữ liệu, hãy chuyển đổi **một lần tại ranh giới API**. Không nên để mỗi hàm tự đoán quy ước của hàm gọi.

Ví dụ:

```python
def inclusive_to_half_open(left: int, right: int, n: int) -> tuple[int, int]:
    """Chuyển [left, right] zero-based thành [left, end) nếu hợp lệ."""
    if not (0 <= left <= right < n):
        raise IndexError("inclusive range is out of bounds")
    return left, right + 1
```

Sau chuyển đổi, mọi hàm nội bộ chỉ nhận `[l,r)`. Cách này giảm số nhánh đặc biệt và tránh cộng/trừ 1 nhiều lần ở các tầng thuật toán.

### 2.3. Đoạn đóng không biểu diễn đoạn rỗng tự nhiên

Đoạn đóng `[l,r]` với `l≤r` luôn chứa ít nhất một phần tử. Một số API quy ước `l>r` nghĩa là đoạn rỗng, nhưng đó là một quy tắc bổ sung và không thể áp dụng mặc định cho mọi thư viện.

Đoạn nửa mở có biểu diễn rỗng rõ ràng: `[l,l)`. Vì vậy, trong bài học này, truy vấn rỗng luôn dùng `l=r`.

## 3. Các trường hợp biên bắt buộc phải xác định

Các lỗi thường gặp nhất không nằm ở công thức tổng hợp mà ở cách xử lý biên.

| Trường hợp | Đoạn nửa mở | Ý nghĩa |
|---|---|---|
| Mảng rỗng | `[0,0)` khi `n=0` | Không có phần tử |
| Toàn mảng | `[0,n)` | Lấy mọi phần tử |
| Phần tử đầu | `[0,1)` nếu `n≥1` | Chỉ lấy `A[0]` |
| Phần tử cuối | `[n-1,n)` nếu `n≥1` | Chỉ lấy `A[n-1]` |
| Đoạn đơn phần tử | `[i,i+1)` | Chỉ lấy `A[i]` |
| Đoạn rỗng ở giữa | `[i,i)` | Không lấy phần tử nào |
| Biên phải cuối mảng | `r=n` | Hợp lệ |
| Biên trái vượt cuối | `l>n` | Không hợp lệ |
| Biên âm | `l<0` hoặc `r<0` | Không hợp lệ |
| Biên đảo ngược | `l>r` | Không hợp lệ |

### 3.1. Mảng rỗng

Với `n=0`, miền chỉ số phần tử không có giá trị hợp lệ nào, nhưng miền biên nửa mở vẫn có đúng một đoạn hợp lệ là `[0,0)`.

Không được cố truy cập `A[0]` khi `n=0`. Cũng không được tính chỉ số cuối `n-1` trước khi xác nhận mảng không rỗng, vì kết quả sẽ là `-1`.

### 3.2. Phần tử cuối cùng

Với mảng có `n=5`, chỉ số cuối là 4. Đoạn chứa phần tử cuối cùng là:

\[
[4,5),
\]

không phải `[4,4)`. Biên phải bằng độ dài mảng, không phải chỉ số cuối.

### 3.3. Đoạn rỗng và phép tổng hợp

Đoạn rỗng không có phần tử. Cách trả kết quả phụ thuộc phép tổng hợp:

- Tổng rỗng thường là 0.
- XOR rỗng thường là 0.
- Tích rỗng thường là 1.
- Đếm phần tử rỗng là 0.
- Min/max trên tập rỗng thường không có giá trị toán học; API có thể trả `None`/`optional`, hoặc dùng phần tử đơn vị phù hợp nếu miền giá trị cho phép.

Không nên trả 0 cho mọi truy vấn rỗng. Chẳng hạn, nếu mảng có thể chứa số âm, 0 không phải kết quả min hợp lệ của một đoạn không rỗng và có thể che giấu lỗi.

## 4. Hợp đồng kiểm tra biên

Một hàm truy vấn cần xác nhận:

1. Độ dài cấu trúc dữ liệu là `n`.
2. `l` và `r` là chỉ số biên theo đúng kiểu số nguyên mà API quy định.
3. `0≤l≤r≤n`.
4. Phép tổng hợp định nghĩa rõ kết quả khi `l=r`.

Ví dụ Python:

```python
def validate_range(n: int, left: int, right: int) -> None:
    if not (0 <= left <= right <= n):
        raise IndexError(
            f"invalid half-open range [{left}, {right}) for length {n}"
        )
```

Hàm này không tự động cắt biên về `0` hoặc `n`. Việc âm thầm clamp có thể biến một lỗi gọi hàm thành kết quả có vẻ hợp lệ nhưng sai ý định.

Nếu sản phẩm muốn hỗ trợ clamp, hãy tạo một API riêng với tên và tài liệu rõ ràng, ví dụ `clamped_range_query`. Đừng trộn hai hợp đồng “reject invalid range” và “clamp invalid range” trong cùng một hàm.

### 4.1. Kiểm tra trước khi chuyển đổi

Nếu API nhận đoạn đóng `[L,R]`, hãy kiểm tra `0≤L≤R<n` trước khi tính `R+1`. Điều này tránh chuyển đổi một biên không hợp lệ hoặc tràn số trong ngôn ngữ có kiểu số nguyên giới hạn.

Với C++, nên dùng kiểu chỉ số phù hợp, xác nhận đầu vào trước khi thực hiện phép trừ hoặc cộng, và tránh trộn số nguyên âm với `std::size_t` mà không kiểm tra. Một giá trị âm chuyển sang kiểu unsigned có thể trở thành số rất lớn.

### 4.2. Không dùng n - 1 để làm biên phải

Với đoạn nửa mở, toàn mảng luôn là `[0,n)`. Không cần tính `n-1`. Quy tắc này cũng hoạt động khi `n=0`, tránh trường hợp biên đặc biệt trong nhiều vòng lặp.

## 5. Mô hình workload: truy vấn và cập nhật

Cùng một mảng có thể phục vụ những workload rất khác nhau. Trước khi chọn cấu trúc, hãy xác định hai trục:

- **Truy vấn:** tính tổng/min/max/gcd/XOR/đếm trên một đoạn.
- **Cập nhật:** không đổi dữ liệu, đổi một phần tử, hay cộng/gán một giá trị cho cả đoạn.

Ba mô hình cơ bản:

| Mô hình | Thao tác chính | Ví dụ |
|---|---|---|
| Tĩnh | Nhiều truy vấn, không cập nhật | Mảng điểm số đã chốt, hỏi tổng theo khoảng |
| Động điểm | Truy vấn đoạn và cập nhật một vị trí | Cập nhật giá một sản phẩm rồi hỏi tổng một nhóm |
| Động đoạn | Cập nhật cả đoạn và truy vấn đoạn | Cộng phụ cấp cho một dải nhân viên, hỏi tổng dải |

Một cấu trúc tối ưu cho truy vấn tĩnh có thể không phù hợp khi cập nhật liên tục. Ví dụ, prefix sum cho phép tính tổng đoạn rất nhanh, nhưng thay một phần tử buộc phải điều chỉnh mọi prefix phía sau nếu vẫn giữ nguyên mảng prefix.

### 5.1. Phân biệt ba dạng thao tác

- **Range query:** đọc và tổng hợp các phần tử trong `[l,r)`.
- **Point update:** thay đổi phần tử `A[i]`.
- **Range update:** thay đổi tất cả phần tử `A[i]` với `l≤i<r`.

Một bài toán có thể kết hợp hai hoặc cả ba. Ví dụ “range add + range sum” cần cấu trúc hỗ trợ cập nhật đoạn và truy vấn tổng đoạn; chỉ dùng một prefix sum tĩnh là chưa đủ.

## 6. Phép tổng hợp và tính kết hợp

Một truy vấn đoạn thường kết hợp các phần tử theo một phép toán `\oplus`:

\[
Q(l,r)=A_l\oplus A_{l+1}\oplus\cdots\oplus A_{r-1}.
\]

Nhiều cấu trúc truy vấn đoạn dựa vào tính **kết hợp**:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c).
\]

Nếu có phần tử đơn vị `e` sao cho:

\[
e\oplus a=a\oplus e=a,
\]

thì phép toán cùng phần tử đơn vị tạo thành một *monoid*. Segment tree có thể xử lý các phép kết hợp kiểu này, kể cả khi phép toán không giao hoán, miễn là khi ghép kết quả vẫn giữ đúng thứ tự trái sang phải.

Ví dụ:

| Phép tổng hợp | Phép toán | Phần tử đơn vị |
|---|---|---|
| Tổng | Cộng | 0 |
| XOR | XOR | 0 |
| Tích | Nhân | 1 |
| Min | Lấy nhỏ hơn | +∞ |
| Max | Lấy lớn hơn | -∞ |
| GCD | Ước chung lớn nhất | 0 |
| Nối chuỗi | Ghép chuỗi | Chuỗi rỗng |

Phần tử đơn vị cho min/max giả định miền giá trị có thể biểu diễn các giá trị vô cực hoặc dùng kiểu kết quả phù hợp. Trong code thực tế, `None`/`optional` có thể an toàn hơn sentinel nếu không có giá trị đơn vị biểu diễn được.

### 6.1. Prefix query cần điều kiện mạnh hơn

Prefix sum dùng tính chất:

\[
P[r]-P[l]=\sum_{i=l}^{r-1}A_i.
\]

Đây là phép “loại bỏ phần prefix trước `l`” bằng phép trừ. Không phải phép tổng hợp nào cũng có thao tác loại bỏ như vậy.

- Sum: dùng phép trừ.
- XOR: dùng XOR lần nữa để khử prefix.
- Min/max: không thể lấy min của đoạn bằng cách trừ hai prefix min.
- GCD: không thể khử prefix chỉ bằng một phép toán ngược đơn giản.

Vì vậy, không nên chọn prefix array chỉ vì bài toán có từ “range”. Hãy kiểm tra phép tổng hợp có hỗ trợ khử prefix hay không.

## 7. Prefix sum cho truy vấn tổng tĩnh

Với mảng `A`, định nghĩa prefix sum có `n+1` phần tử:

\[
P[0]=0,\qquad P[i+1]=P[i]+A[i].
\]

Khi đó:

\[
\boxed{sum(l,r)=P[r]-P[l]}
\]

cho đoạn nửa mở `[l,r)`.

Lý do: `P[r]` chứa tổng từ chỉ số 0 đến `r-1`; `P[l]` chứa tổng từ 0 đến `l-1`. Lấy hiệu sẽ loại bỏ phần nằm trước `l`.

### 7.1. Ví dụ từng bước

Cho:

```python
A = [3, -2, 5, 1, 4]
```

Prefix sum:

```text
Chỉ số biên i:  0   1   2   3   4   5
P[i]:           0   3   1   6   7  11
```

Truy vấn `[1,4)`:

\[
P[4]-P[1]=7-3=4.
\]

Kết quả đúng với `A[1]+A[2]+A[3]=-2+5+1=4`.

### 7.2. Cài đặt Python

```python
def build_prefix_sum(values: list[int]) -> list[int]:
    prefix = [0]
    for value in values:
        prefix.append(prefix[-1] + value)
    return prefix


def range_sum(prefix: list[int], left: int, right: int) -> int:
    n = len(prefix) - 1
    validate_range(n, left, right)
    return prefix[right] - prefix[left]


values = [3, -2, 5, 1, 4]
prefix = build_prefix_sum(values)

assert prefix == [0, 3, 1, 6, 7, 11]
assert range_sum(prefix, 1, 4) == 4
assert range_sum(prefix, 0, 5) == 11
assert range_sum(prefix, 3, 3) == 0
```

### 7.3. Độ phức tạp và giới hạn

| Thao tác | Chi phí |
|---|---:|
| Xây prefix sum | `O(n)` |
| Một truy vấn tổng `[l,r)` | `O(1)` |
| Bộ nhớ prefix | `O(n)` |
| Cập nhật một phần tử nếu giữ prefix trực tiếp | `O(n)` trong trường hợp tổng quát |

Prefix sum phù hợp khi dữ liệu không đổi sau khi xây dựng và có nhiều truy vấn tổng. Nếu cần cập nhật điểm thường xuyên, Fenwick tree hoặc segment tree thường phù hợp hơn.

### 7.4. C++: prefix sum với biên nửa mở

```cpp
#include <cstddef>
#include <stdexcept>
#include <vector>

std::vector<long long> build_prefix_sum(
    const std::vector<long long>& values
) {
    std::vector<long long> prefix(values.size() + 1, 0);

    for (std::size_t i = 0; i < values.size(); ++i) {
        prefix[i + 1] = prefix[i] + values[i];
    }

    return prefix;
}

long long range_sum(
    const std::vector<long long>& prefix,
    std::size_t left,
    std::size_t right
) {
    if (prefix.empty()) {
        throw std::invalid_argument("prefix array must contain P[0]");
    }

    const std::size_t n = prefix.size() - 1;

    if (left > right || right > n) {
        throw std::out_of_range("invalid half-open range");
    }

    return prefix[right] - prefix[left];
}
```

Hàm nhận `std::size_t` nên không thể biểu diễn biên âm. Nếu dữ liệu đầu vào ban đầu là kiểu signed, cần kiểm tra giá trị âm trước khi chuyển sang unsigned. `long long` giảm nguy cơ tràn so với `int`, nhưng vẫn phải bảo đảm tổng thực tế nằm trong miền biểu diễn.

## 8. Difference array cho cập nhật cộng trên đoạn

Prefix sum hỗ trợ truy vấn tổng tĩnh. Một kỹ thuật liên quan là **difference array** (*mảng hiệu*), thường dùng khi có nhiều cập nhật dạng cộng một giá trị vào cả đoạn.

Định nghĩa với mảng hiệu mở rộng có `n+1` ô:

\[
D[0]=A[0],\qquad D[i]=A[i]-A[i-1]\quad(0<i<n),\qquad D[n]=0.
\]

Khi cộng `x` vào đoạn nửa mở `[l,r)`:

\[
D[l]\mathrel{+}=x,\qquad D[r]\mathrel{-}=x.
\]

Vì `0≤l≤r≤n`, cả hai vị trí đều nằm trong mảng hiệu dài `n+1`; khi `r=n`, ô sentinel `D[n]` ghi nhận điểm kết thúc ngay sau phần tử cuối.

Sau khi áp dụng nhiều cập nhật, khôi phục mảng bằng prefix sum của `D`:

\[
A[i]=\sum_{j=0}^{i}D[j].
\]

### 8.1. Ví dụ

Ban đầu:

```text
A = [2, 2, 2, 2, 2]
D = [2, 0, 0, 0, 0, 0]
```

Cộng 3 vào `[1,4)`:

```text
D[1] += 3
D[4] -= 3

D = [2, 3, 0, 0, -3, 0]
Prefix(D) = [2, 5, 5, 5, 2]
```

Mảng sau cập nhật là `[2,5,5,5,2]`.

### 8.2. Khi nào difference array phù hợp?

Nếu có nhiều range update nhưng chỉ cần dựng lại mảng một lần sau cùng:

- Mỗi cập nhật cộng đoạn mất `O(1)`.
- Khôi phục toàn mảng mất `O(n)`.
- Bộ nhớ phụ mất `O(n)`.

Nếu cần truy vấn ngay giữa các lần cập nhật, difference array đơn giản không đủ; có thể dùng Fenwick tree hoặc segment tree tùy thao tác.

## 9. Fenwick tree và segment tree cho dữ liệu động

Khi dữ liệu thay đổi, cấu trúc cần cập nhật thông tin tổng hợp thay vì dựng lại toàn bộ prefix.

### 9.1. Fenwick tree (Binary Indexed Tree)

Fenwick tree hỗ trợ:

- Cập nhật điểm: cộng `delta` vào `A[i]`.
- Prefix sum: tính tổng `[0,r)`.
- Range sum: lấy hiệu hai prefix.

Với `n` phần tử:

| Thao tác | Chi phí |
|---|---:|
| Cập nhật điểm | `O(log n)` |
| Prefix sum `[0,r)` | `O(log n)` |
| Range sum `[l,r)` | `O(log n)` |
| Bộ nhớ | `O(n)` |

Một Fenwick tree chuẩn phù hợp với phép cộng và cập nhật điểm. Có biến thể cho các phép toán khác, nhưng không thể mặc định mọi aggregate đều thay được vào cùng một công thức.

Ví dụ cài đặt Python:

```python
class FenwickTree:
    def __init__(self, values: list[int]):
        self.n = len(values)
        self.bit = [0] * (self.n + 1)

        for index, value in enumerate(values):
            self.add(index, value)

    def add(self, index: int, delta: int) -> None:
        if not 0 <= index < self.n:
            raise IndexError("point index out of bounds")

        i = index + 1
        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def prefix_sum(self, end: int) -> int:
        """Tổng trên [0, end)."""
        if not 0 <= end <= self.n:
            raise IndexError("prefix boundary out of bounds")

        result = 0
        i = end
        while i > 0:
            result += self.bit[i]
            i -= i & -i
        return result

    def range_sum(self, left: int, right: int) -> int:
        validate_range(self.n, left, right)
        return self.prefix_sum(right) - self.prefix_sum(left)


fenwick = FenwickTree([3, -2, 5, 1, 4])
assert fenwick.range_sum(1, 4) == 4
fenwick.add(2, 3)  # A[2] tăng từ 5 lên 8
assert fenwick.range_sum(1, 4) == 7
```

Constructor trên thêm từng phần tử bằng `add`, nên thời gian dựng là `O(n log n)`. Có cách dựng Fenwick tree tuyến tính `O(n)` bằng cách truyền phần đóng góp lên node cha; cách khởi tạo không thay đổi độ phức tạp truy vấn/cập nhật sau đó.

Lưu ý `add(index, delta)` nhận **mức thay đổi**, không nhận giá trị mới. Nếu muốn gán `A[index]=new_value`, caller phải biết giá trị cũ và gọi `add(index, new_value - old_value)`.

### 9.2. Segment tree

Segment tree chia mảng thành các đoạn con, lưu kết quả tổng hợp tại mỗi nút. Nút cha lưu kết quả ghép từ nút con trái và phải.

Với mảng dài `n`, segment tree hỗ trợ truy vấn đoạn và cập nhật điểm trong `O(log n)`. Phiên bản lazy propagation còn hỗ trợ một số loại cập nhật đoạn trong `O(log n)` mỗi thao tác.

Một cài đặt iterative cho tổng:

```python
class SumSegmentTree:
    def __init__(self, values: list[int]):
        self.n = len(values)
        self.size = 1
        while self.size < self.n:
            self.size *= 2

        self.tree = [0] * (2 * self.size)

        for i, value in enumerate(values):
            self.tree[self.size + i] = value

        for node in range(self.size - 1, 0, -1):
            self.tree[node] = (
                self.tree[2 * node] + self.tree[2 * node + 1]
            )

    def range_sum(self, left: int, right: int) -> int:
        validate_range(self.n, left, right)

        left += self.size
        right += self.size
        result = 0

        while left < right:
            if left & 1:
                result += self.tree[left]
                left += 1

            if right & 1:
                right -= 1
                result += self.tree[right]

            left //= 2
            right //= 2

        return result

    def set_value(self, index: int, value: int) -> None:
        if not 0 <= index < self.n:
            raise IndexError("point index out of bounds")

        node = self.size + index
        self.tree[node] = value
        node //= 2

        while node:
            self.tree[node] = (
                self.tree[2 * node] + self.tree[2 * node + 1]
            )
            node //= 2


segment = SumSegmentTree([3, -2, 5, 1, 4])
assert segment.range_sum(1, 4) == 4
segment.set_value(2, 8)
assert segment.range_sum(1, 4) == 7
assert segment.range_sum(3, 3) == 0
```

Cây dùng phần tử đơn vị 0 cho phép cộng, vì thế truy vấn rỗng trả 0. Nếu đổi sang min, max hoặc một phép toán khác, cần đổi giá trị khởi tạo và phép ghép tương ứng.

### 9.3. So sánh Fenwick và segment tree

| Tiêu chí | Fenwick tree | Segment tree |
|---|---|---|
| Prefix sum | `O(log n)` | `O(log n)` |
| Range sum | `O(log n)` qua hiệu prefix | `O(log n)` trực tiếp |
| Point update | `O(log n)` | `O(log n)` |
| Min/max đoạn tổng quát | Không phải lựa chọn chuẩn đơn giản | Hỗ trợ trực tiếp |
| Range update | Có biến thể, ví dụ hai Fenwick cho range add + range sum | Lazy propagation |
| Bộ nhớ | `O(n)` với hằng số nhỏ | Thường `O(n)` với hằng số lớn hơn |
| Cài đặt | Gọn cho sum/prefix | Linh hoạt hơn, nhiều chi tiết hơn |

Chọn Fenwick khi workload chủ yếu là cộng điểm và truy vấn tổng/prefix. Chọn segment tree khi phép tổng hợp đa dạng, cần truy vấn đoạn tổng quát hoặc cần cập nhật đoạn với lazy propagation.

## 10. Sparse table cho truy vấn tĩnh

Nếu mảng không thay đổi và cần truy vấn min/max/gcd nhiều lần, sparse table là lựa chọn đáng cân nhắc.

- Xây dựng: `O(n log n)`.
- Truy vấn min/max/gcd trên đoạn: thường `O(1)` sau khi tiền xử lý.
- Cập nhật phần tử: không phù hợp; thay đổi dữ liệu thường cần xây lại.

Với phép min, sparse table khai thác tính lặp/idempotent:

\[
\min(x,x)=x.
\]

Một đoạn có thể được phủ bằng hai khối có độ dài là lũy thừa của 2, có thể chồng lấn; phần giao bị lấy hai lần nhưng phép min không thay đổi kết quả. Không thể áp dụng mẹo chồng lấn này cho tổng vì phần giao sẽ bị cộng hai lần.

## 11. Quy ước biên trong vòng lặp và API

Đoạn nửa mở giúp vòng lặp có điều kiện tự nhiên:

```python
for i in range(left, right):
    process(A[i])
```

Số vòng lặp chính xác là `right-left`. Khi `left=right`, vòng lặp không chạy; khi `right=n`, phần tử cuối cùng được xử lý ở chỉ số `n-1`.

### 11.1. Cắt mảng và iterator

Trong Python, `A[left:right]` dùng đoạn nửa mở. Trong C++, iterator range thường có dạng `[first,last)`, trong đó `last` trỏ ngay sau phần tử cuối được lấy.

Sự nhất quán này giúp kết hợp API truy vấn với slicing, iterator và vòng lặp mà không cần cộng 1 ở mọi chỗ.

### 11.2. Truy vấn đoạn hai chiều

Với ma trận `A` có `rows` hàng và `cols` cột, hình chữ nhật có thể biểu diễn bằng:

\[
[row_1,row_2)\times[col_1,col_2).
\]

Điều kiện hợp lệ:

\[
0\le row_1\le row_2\le rows,
\]
\[
0\le col_1\le col_2\le cols.
\]

Số ô trong hình chữ nhật là:

\[
(row_2-row_1)(col_2-col_1).
\]

Quy ước nửa mở mở rộng trực tiếp từ một chiều sang nhiều chiều.

## 12. Các lỗi off-by-one thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Dùng `right` như chỉ số phần tử cuối trong `[l,r)` | Phần tử ở `r` bị lấy thừa | Xem `r` là biên sau phần tử cuối |
| Dùng `r-l+1` cho đoạn nửa mở | Độ dài tăng một | Dùng `r-l` |
| Dùng `P[r+1]-P[l]` với prefix nửa mở | Lấy thừa `A[r]` | Dùng `P[r]-P[l]` |
| Bỏ phần tử cuối khi truy vấn toàn mảng | Dùng `r=n-1` | Dùng `r=n` |
| Tạo đoạn đơn phần tử `[i,i)` | Đây là đoạn rỗng | Dùng `[i,i+1)` |
| Cho phép `l>r` không có quy tắc | Có thể tạo vòng lặp hoặc chỉ số sai | Từ chối hoặc định nghĩa empty riêng |
| Tự động clamp biên | Che giấu lỗi caller | Chọn hợp đồng reject/clamp rõ ràng |
| Cộng 1 trước khi kiểm tra biên inclusive | Có thể tràn hoặc chuyển sai | Validate rồi mới chuyển |
| Trộn zero-based và one-based | Lệch mọi truy vấn | Chuẩn hóa tại API đầu vào |
| Dùng sentinel không phù hợp cho min/max | Kết quả rỗng có thể sai | Dùng identity đúng hoặc optional |

### 12.1. Checklist trước khi triển khai

- [ ] Mảng được đánh chỉ số từ 0 hay 1?
- [ ] Biên phải inclusive hay exclusive?
- [ ] Đoạn rỗng có được cho phép không?
- [ ] Biên phải có thể bằng `n` không?
- [ ] Đầu vào ngoài miền được reject hay clamp?
- [ ] Kết quả truy vấn rỗng là identity hay lỗi/optional?
- [ ] Dữ liệu có cập nhật điểm hoặc cập nhật đoạn không?
- [ ] Phép tổng hợp có tính kết hợp và phần tử đơn vị không?
- [ ] Prefix có phép khử prefix phù hợp không?
- [ ] Kiểu số có đủ rộng cho kết quả tổng hợp không?

## 13. Chọn cấu trúc theo bài toán

| Workload | Cấu trúc gợi ý | Chi phí chính |
|---|---|---|
| Mảng tĩnh, nhiều truy vấn tổng | Prefix sum | Build `O(n)`, query `O(1)` |
| Nhiều cập nhật cộng đoạn, chỉ dựng kết quả cuối | Difference array | Update `O(1)`, materialize `O(n)` |
| Cập nhật điểm + truy vấn tổng | Fenwick tree | Mỗi thao tác `O(log n)` |
| Cập nhật điểm + aggregate đoạn tổng quát | Segment tree | Mỗi thao tác `O(log n)` |
| Cập nhật đoạn + truy vấn đoạn | Segment tree lazy hoặc cấu trúc chuyên biệt | Thường `O(log n)` |
| Mảng tĩnh, nhiều truy vấn min/max/gcd | Sparse table | Build `O(n log n)`, query `O(1)` |
| Ít truy vấn, dữ liệu nhỏ | Quét trực tiếp | Mỗi truy vấn `O(r-l)`, code đơn giản |

Đừng chọn cấu trúc chỉ dựa trên cận của một thao tác. Cần cân nhắc tổng số truy vấn, số cập nhật, loại aggregate, bộ nhớ và yêu cầu thứ tự.

## 14. Ví dụ kiểm thử biên

Một bộ kiểm thử nhỏ nên bao gồm cả đoạn hợp lệ và không hợp lệ:

```python
def test_range_contract():
    values = [4, 7, -2, 5, 9]
    prefix = build_prefix_sum(values)

    # Toàn mảng.
    assert range_sum(prefix, 0, 5) == 23

    # Một phần tử đầu và cuối.
    assert range_sum(prefix, 0, 1) == 4
    assert range_sum(prefix, 4, 5) == 9

    # Một đoạn giữa.
    assert range_sum(prefix, 1, 4) == 10

    # Đoạn rỗng ở đầu, giữa và cuối.
    assert range_sum(prefix, 0, 0) == 0
    assert range_sum(prefix, 2, 2) == 0
    assert range_sum(prefix, 5, 5) == 0

    # Mảng rỗng có đúng một đoạn hợp lệ.
    empty_prefix = build_prefix_sum([])
    assert range_sum(empty_prefix, 0, 0) == 0

    # Biên sai phải bị từ chối.
    for left, right in [(-1, 0), (0, 6), (3, 2), (6, 6)]:
        try:
            range_sum(prefix, left, right)
        except IndexError:
            pass
        else:
            raise AssertionError("invalid range was accepted")
```

Kiểm thử biên đặc biệt hữu ích cho prefix sum và segment tree vì hai cấu trúc này thường dùng chỉ số biên thay vì chỉ số phần tử. Hãy kiểm tra cùng một bộ case trên mọi implementation để bảo đảm chúng thực hiện cùng hợp đồng.

## 15. Bài tập tự luyện và gợi ý

**Bài 1 — Đọc đoạn nửa mở.** Với `A=[8,3,6,2,9]`, đoạn `[1,4)` chứa những phần tử nào và có độ dài bao nhiêu?

*Gợi ý:* Lấy chỉ số 1, 2, 3: `[3,6,2]`; độ dài `4-1=3`.

**Bài 2 — Phần tử cuối.** Với mảng 12 phần tử đánh chỉ số từ 0, đoạn chứa phần tử cuối cùng là gì?

*Gợi ý:* `[11,12)`.

**Bài 3 — Toàn mảng rỗng.** Với `n=0`, đoạn nửa mở hợp lệ nào biểu diễn toàn mảng?

*Gợi ý:* `[0,0)`; không truy cập `A[0]`.

**Bài 4 — Chuyển inclusive.** Đổi đoạn zero-based inclusive `[2,5]` thành half-open.

*Gợi ý:* `[2,6)`.

**Bài 5 — Chuyển one-based.** Một API nhận đoạn one-based inclusive `[3,7]`. Đổi thành zero-based half-open.

*Gợi ý:* `[2,7)`.

**Bài 6 — Độ dài.** Vì sao độ dài của `[l,r)` là `r-l`, còn `[l,r]` là `r-l+1`?

*Gợi ý:* Nửa mở loại biên phải; đoạn đóng lấy cả hai đầu mút.

**Bài 7 — Prefix sum.** Cho `A=[2,5,-1,4]`, hãy xây mảng prefix và tính tổng `[1,4)`.

*Gợi ý:* `P=[0,2,7,6,10]`; kết quả `P[4]-P[1]=8`.

**Bài 8 — Đoạn rỗng.** Vì sao `sum(l,l)=0` với prefix sum, nhưng `min(l,l)` không nhất thiết trả về một phần tử mảng?

*Gợi ý:* Tổng rỗng có identity 0; min của tập rỗng không có giá trị nếu chưa quy định identity/optional.

**Bài 9 — Cập nhật điểm.** Prefix sum đã xây từ mảng. Nếu thay `A[i]`, những prefix nào có thể phải thay đổi?

*Gợi ý:* Mọi `P[j]` với `j>i`; có thể có O(n) prefix.

**Bài 10 — Difference array.** Cộng 4 vào `[2,5)`. Hai vị trí nào trong mảng hiệu được cập nhật?

*Gợi ý:* `D[2]+=4`, `D[5]-=4`; cần mảng hiệu đủ chỗ cho biên `r`.

**Bài 11 — Fenwick tree.** `add(i, delta)` nhận giá trị mới hay mức thay đổi?

*Gợi ý:* Nhận mức thay đổi; để gán giá trị mới phải dùng `new-old`.

**Bài 12 — Segment tree.** Vì sao một node cha có thể ghép kết quả của hai node con?

*Gợi ý:* Phép aggregate cần tính kết hợp và cây con trái/phải đại diện hai đoạn liên tiếp.

**Bài 13 — Sparse table.** Vì sao truy vấn min có thể dùng hai khối lũy thừa của 2 chồng lấn mà không đếm phần giao hai lần?

*Gợi ý:* Phép min idempotent: `min(x,x)=x`; mẹo này không đúng cho tổng.

**Bài 14 — Chọn cấu trúc.** Mảng tĩnh có hàng triệu truy vấn tổng và không có cập nhật. Cấu trúc nào hợp lý?

*Gợi ý:* Prefix sum, build `O(n)`, mỗi query `O(1)`.

**Bài 15 — Chọn cấu trúc động.** Mảng có cập nhật điểm thường xuyên và truy vấn tổng đoạn. Nêu hai lựa chọn và khác biệt chính.

*Gợi ý:* Fenwick tree gọn cho sum; segment tree linh hoạt hơn cho aggregate khác.

**Bài 16 — Kiểm tra hợp đồng.** Hàm nhận `[l,r)` nhưng cho phép `r=n`. Vì sao điều này không làm truy cập `A[n]`?

*Gợi ý:* Vòng lặp chỉ xử lý `i<r`; phần tử cuối được truy cập ở `n-1`.

**Bài 17 — Lỗi unsigned.** Trong C++, điều gì có thể xảy ra nếu `left=-1` được chuyển sang `std::size_t` trước khi validate?

*Gợi ý:* Giá trị âm chuyển thành số unsigned rất lớn; kiểm tra sau chuyển đổi không còn phản ánh ý định ban đầu.

**Bài 18 — Mở rộng 2D.** Với ma trận 8 hàng, 10 cột, viết đoạn chữ nhật lấy hàng 2 đến 5 và cột 3 đến 7 theo half-open.

*Gợi ý:* `[2,6) × [3,8)`.

---

**Điểm cần nắm:** Một truy vấn đoạn cần một hợp đồng biên duy nhất. Dùng zero-based half-open `[l,r)` giúp điều kiện hợp lệ là `0≤l≤r≤n`, độ dài là `r-l`, đoạn rỗng là `[l,l)` và toàn mảng là `[0,n)`. Chuyển inclusive/one-based ngay tại biên API rồi giữ quy ước này bên trong. Chọn prefix sum cho truy vấn tổng tĩnh, difference array cho nhiều cập nhật cộng đoạn trước khi dựng lại, Fenwick cho cập nhật điểm + tổng, segment tree cho aggregate linh hoạt và sparse table cho truy vấn tĩnh phù hợp. Luôn kiểm thử đoạn rỗng, phần tử đầu/cuối, toàn mảng, biên `n`, biên đảo và dữ liệu rỗng trước khi tin vào kết quả.
