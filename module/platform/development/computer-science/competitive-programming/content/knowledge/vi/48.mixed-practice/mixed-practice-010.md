# Xây dựng bộ kiểm thử cho bài hình học và số học có biên khó

Trong lập trình thi đấu, một lời giải có thể đúng trên hàng nghìn ca ngẫu nhiên nhưng vẫn sai ở một điểm thẳng hàng, một đoạn có độ dài bằng không hoặc một phép chia số âm. Mục tiêu của bài thực hành này là xây dựng bộ kiểm thử **có chủ đích**, giúp phân biệt lỗi mô hình, lỗi cài đặt và lỗi vượt giới hạn thời gian, bộ nhớ.

Ta dùng hai bài nhỏ làm đối tượng kiểm thử. Chúng đủ đơn giản để có lời giải đối chiếu đáng tin cậy, nhưng chứa nhiều biên thường gây Wrong Answer (WA). Không cần một hệ thống chấm thật để bắt đầu: có thể biên dịch lời giải, chạy dữ liệu tại máy và so sánh đầu ra.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Biến quy ước trong đề thành danh sách ca kiểm thử.
- Tạo ca hình học suy biến, gần thẳng hàng và có tọa độ lớn.
- Kiểm tra phép chia nguyên trên miền âm, số không và giới hạn kiểu dữ liệu.
- Kết hợp ca tính tay, vét cạn miền nhỏ, sinh ngẫu nhiên có cấu trúc và tính chất bất biến.
- Lưu ca phản ví dụ nhỏ nhất tìm được để chống tái phát lỗi.

Bộ kiểm thử tốt không chỉ có nhiều dữ liệu. Mỗi nhóm cần trả lời được: **nó nhắm tới lỗi nào, và vì sao đáp án kỳ vọng đáng tin?**

## 2. Hai đề bài dùng xuyên suốt

### 2.1. Bài G: Hai đoạn thẳng đóng có giao nhau không?

Cho bốn điểm nguyên `A, B, C, D`. Xác định hai đoạn thẳng **đóng** `AB` và `CD` có ít nhất một điểm chung hay không.

- Mỗi tọa độ thuộc đoạn `[-10^12, 10^12]`.
- Cho phép `A = B` hoặc `C = D`: một đoạn có thể chỉ là một điểm.
- Chạm tại đầu mút được tính là giao nhau.
- Hai đoạn thẳng hàng chồng lên nhau được tính là giao nhau.
- Kết quả chính xác, không có khái niệm “gần giao nhau”.

Định dạng vào:

```text
T
ax ay bx by cx cy dx dy
... T dòng
```

Với `1 <= T <= 200000`. Mỗi ca xuất một dòng `YES` hoặc `NO`.

### 2.2. Bài A: Đếm bội trong đoạn số nguyên

Cho ba số nguyên `L, R, d`. Đếm số nguyên `x` thỏa mãn:

```text
L <= x <= R
x chia hết cho d
```

Ràng buộc:

- `-10^18 <= L <= R <= 10^18`.
- `1 <= d <= 10^18`.
- `0` là bội của mọi `d` hợp lệ.
- Hai đầu mút đều được tính.

Định dạng vào:

```text
T
L R d
... T dòng
```

Với `1 <= T <= 200000`. Mỗi ca xuất một dòng chứa số lượng.

Hai bài có chương trình riêng. Đừng đưa dữ liệu bài A vào chương trình bài G hoặc ngược lại.

> Chỉ sinh dữ liệu nằm trong miền đề bài. `d = 0`, `L > R` hay tọa độ vượt giới hạn không phải ca bắt buộc của hệ thống chấm này.

## 3. Lập bản đồ lỗi trước khi sinh dữ liệu

| Đối tượng | Biên phải chủ động tạo | Lỗi muốn phát hiện |
|---|---|---|
| Giao thông thường | Hai đoạn cắt nhau ở phần trong | Nhầm dấu, nhầm thứ tự điểm |
| Đầu mút | Cùng một đầu mút, điểm nằm trên đoạn | Dùng bất đẳng thức nghiêm ngặt |
| Thẳng hàng | Rời nhau, chạm một điểm, chồng một phần | Coi mọi tích có hướng bằng không là giao |
| Đoạn điểm | Một hoặc cả hai đoạn suy biến | Chia cho độ dài bằng không, bỏ sót điểm |
| Số lớn | Tọa độ ở hai biên âm, dương | Tràn số ở phép nhân trung gian |
| Gần thẳng hàng | Tích có hướng chỉ bằng `1` hoặc `-1` | Mất chính xác khi dùng số thực |
| Đếm bội | Đoạn âm, qua số không, một phần tử | Nhầm chia làm tròn xuống với chia về không |
| Đầu mút là bội | `L % d = 0`, `R % d = 0` | Sai lệch một đơn vị |
| Kết quả lớn | `d = 1`, đoạn dài nhất | Dùng kiểu 32 bit hoặc chuyển sang số thực |

Đối với mỗi nhánh điều kiện trong lời giải, hãy tự hỏi: “Đã có ca làm nhánh này xảy ra chưa?”. Sau đó hỏi thêm: “Đã có ca mà chỉ thay một đầu mút là nhánh đổi kết quả chưa?”.

Ví dụ, `[1, 5]` với `d = 3` có một bội; `[1, 6]` có hai bội. Cặp này kiểm tra trực tiếp việc tính đầu mút phải.

## 4. Tự thiết kế ca cố định trước khi xem đáp án

Hãy tạm dừng ở đây và tự tạo:

1. Một ca hai đoạn thẳng hàng nhưng không giao.
2. Một ca đoạn điểm nằm trên phần trong của đoạn còn lại.
3. Một ca hộp bao trục tọa độ chồng nhau nhưng hai đoạn không giao.
4. Một đoạn số hoàn toàn âm mà phép chia về không cho kết quả đếm sai.
5. Một ca đáp án lớn hơn giới hạn số nguyên 32 bit.

Ghi đáp án và giải thích bằng hình vẽ nhỏ hoặc liệt kê bội. Phần dưới là dữ liệu tự đối chiếu; không nên dùng chính lời giải đang kiểm tra để tự sinh đáp án cho các ca này.

## 5. Bộ ca hình học và đáp án tự đối chiếu

Ký hiệu `(x,y) -> (u,v)` là đoạn thẳng đóng. Trong bảng này, đặt `N = 1000000000000`, tức `10^12`.

| Mã | AB | CD | Kết quả | Mục đích |
|---|---|---|---|---|
| G01 | (0,0) -> (4,4) | (0,4) -> (4,0) | YES | Cắt nhau thông thường |
| G02 | (0,0) -> (1,1) | (2,2) -> (3,3) | NO | Thẳng hàng nhưng rời nhau |
| G03 | (0,0) -> (4,0) | (4,0) -> (7,3) | YES | Chạm đầu mút |
| G04 | (0,0) -> (4,0) | (1,0) -> (3,0) | YES | Một đoạn nằm trong đoạn kia |
| G05 | (0,0) -> (4,0) | (5,0) -> (7,0) | NO | Cùng đường thẳng, có khoảng hở |
| G06 | (2,2) -> (2,2) | (0,0) -> (4,4) | YES | Đoạn điểm nằm trên đoạn |
| G07 | (2,3) -> (2,3) | (0,0) -> (4,4) | NO | Đoạn điểm nằm ngoài đường thẳng |
| G08 | (1,1) -> (1,1) | (1,1) -> (1,1) | YES | Hai điểm trùng nhau |
| G09 | (1,1) -> (1,1) | (1,2) -> (1,2) | NO | Hai điểm khác nhau |
| G10 | (2,-3) -> (2,3) | (-1,0) -> (5,0) | YES | Đứng và ngang |
| G11 | (0,0) -> (2,2) | (0,2) -> (1,3) | NO | Hộp bao chồng nhưng đoạn không giao |
| G12 | (-N,-N) -> (N,N) | (-N,N) -> (N,-N) | YES | Tích trung gian rất lớn |
| G13 | (0,0) -> (N,N-1) | (N-1,N-2) -> (1,1) | YES | Hai phía chỉ cách đường theo định thức ±1 |
| G14 | (0,0) -> (N,N-1) | (1,1) -> (N,N) | NO | Rất gần đường nhưng cùng một phía |

Khi đưa G12–G14 vào input, phải thay `N`, `N-1`, `N-2` bằng số nguyên cụ thể. Chương trình bài G không đọc biểu thức.

### 5.1. Vì sao G13 là một ca đáng giá?

Với ba điểm, tích có hướng được định nghĩa:

```text
orient(A, B, P)
    = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
```

Trong G13:

```text
orient(A, B, C)
    = N*(N-2) - (N-1)*(N-1)
    = -1

orient(A, B, D)
    = N*1 - (N-1)*1
    = 1
```

C và D ở hai phía khác nhau của đường AB. Đồng thời:

```text
orient(C, D, A) = 1
orient(C, D, B) = -1
```

Vì vậy hai đoạn cắt nhau thực sự. Các phép nhân có độ lớn xấp xỉ `10^24`, nhưng hiệu cần phân biệt chỉ bằng một. Chuyển tọa độ sang `double` có thể làm mất thông tin quan trọng này.

G14 lại cho hai định thức đối với đường AB là `1` và `N`, đều dương, nên không giao. Hai ca đi cùng nhau giúp bắt lỗi “coi rất gần thẳng hàng là thẳng hàng”.

### 5.2. Kiểu dữ liệu cần được kiểm tra ở đâu?

Với tọa độ trong `[-10^12, 10^12]`:

- Hiệu hai tọa độ có trị tuyệt đối không quá `2 * 10^12`.
- Mỗi tích trong công thức có trị tuyệt đối không quá `4 * 10^24`.
- Chặn trên an toàn cho trị tuyệt đối của hiệu hai tích là `8 * 10^24`.

Số nguyên có dấu 64 bit không đủ cho biểu thức này. Trong môi trường C++ hỗ trợ `__int128`, cần nâng kiểu **trước phép nhân**, không phải sau khi nhân xong.

```cpp
using i128 = __int128_t;

i128 orient(long long ax, long long ay,
            long long bx, long long by,
            long long px, long long py) {
    return (i128(bx) - ax) * (i128(py) - ay)
         - (i128(by) - ay) * (i128(px) - ax);
}
```

Kể cả khi định thức đã dùng 128 bit, không nên kiểm tra khác dấu bằng `o1 * o2 < 0`: tích của hai định thức có thể vượt cả 128 bit ở miền này. Hãy so sánh dấu trực tiếp, chẳng hạn `(o1 < 0 && o2 > 0) || (o1 > 0 && o2 < 0)`.

Các ca suy biến còn cần kiểm tra nằm trong hộp bao với dấu `<=`. Đúng kiểu dữ liệu không thay thế cho đúng quy ước đoạn đóng.

## 6. Bộ ca số học và đáp án tự đối chiếu

Trong bảng này, đặt `M = 1000000000000000000`, tức `10^18`.

| Mã | L | R | d | Đáp án | Mục đích |
|---|---:|---:|---:|---:|---|
| A01 | 0 | 0 | 7 | 1 | Số không là một bội |
| A02 | 1 | 1 | 2 | 0 | Đoạn một phần tử không phải bội |
| A03 | -1 | -1 | 2 | 0 | Phân biệt chia âm |
| A04 | -6 | -1 | 3 | 2 | Đầu trái âm là bội |
| A05 | -5 | -1 | 3 | 1 | Đầu trái âm không phải bội |
| A06 | -5 | 5 | 3 | 3 | Có bội âm, không và dương |
| A07 | -3 | 3 | 3 | 3 | Cả hai đầu đều là bội |
| A08 | 1 | 6 | 3 | 2 | Tính đầu phải |
| A09 | 2 | 2 | 1 | 1 | d nhỏ nhất |
| A10 | -M | -M | M | 1 | Một bội âm lớn |
| A11 | -M | M | M | 3 | Đếm -M, 0, M |
| A12 | -M | M | 1 | 2000000000000000001 | Kết quả lớn nhất |
| A13 | M-1 | M | M | 1 | Sát biên dương |
| A14 | -M+1 | M-1 | M | 1 | Chỉ còn bội 0 |

### 6.1. Công thức và điểm dễ sai

Mọi bội của `d > 0` có dạng `x = k*d`. Các chỉ số nguyên hợp lệ là:

```text
ceil(L/d) <= k <= floor(R/d)
```

Số lượng tương đương:

```text
floor(R/d) - floor((L-1)/d)
```

Đây là công thức từ hai mốc chỉ số, không phải “đếm bội từ âm vô cùng” bằng hai số lượng hữu hạn.

Trong Python, `//` với số nguyên và số chia dương thực hiện làm tròn xuống. Trong C++, phép chia nguyên có dấu bỏ phần lẻ về phía số không. Ví dụ:

```text
floor(-1/2) = -1
C++: -1 / 2 = 0
```

Vì vậy thay thẳng `floor` bằng `/` có thể làm A03 sai. Hàm sau áp dụng cho số chia dương:

```cpp
long long floor_div(long long a, long long d) {
    long long q = a / d;
    if (a % d < 0) --q;
    return q;
}
```

Trong **miền đề bài này**, `L-1 >= -1000000000000000001`, còn nằm trong số nguyên có dấu 64 bit. Đáp án lớn nhất là `2*10^18+1`, cũng vừa 64 bit nhưng không vừa 32 bit. Nếu một đề khác cho phép `L` bằng giá trị nhỏ nhất của kiểu 64 bit, phải phân tích lại biểu thức `L-1`; đừng suy rộng kết luận này ra ngoài ràng buộc.

Không dùng `floor(double(R) / d)` để tránh viết chia âm: số thực có thể làm tròn mất đơn vị ở gần `10^18`.

## 7. Xây dựng lời giải đối chiếu độc lập

Một lời giải đối chiếu, thường gọi là **oracle**, phải ưu tiên sự đơn giản và độ tin cậy hơn tốc độ. Nếu chép lại đúng thuật toán của lời giải chính, bạn có thể chép luôn cùng một lỗi.

### 7.1. Oracle hình học bằng tham số và phân số chính xác

Với hai đoạn không song song, viết giao điểm theo:

```text
A + t*(B-A) = C + u*(D-C)
```

Chúng giao khi và chỉ khi `0 <= t <= 1` và `0 <= u <= 1`. Đoạn mã Python dưới đây dùng số nguyên độ chính xác tùy ý và `Fraction`, không chuyển sang số thực. Nó là cách đối chiếu khác với việc ghép các điều kiện dấu của bốn định thức.

```python
from fractions import Fraction

def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])

def cross(v, w):
    return v[0] * w[1] - v[1] * w[0]

def point_on_segment(p, a, b):
    return (
        cross(sub(b, a), sub(p, a)) == 0
        and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
        and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])
    )

def oracle_segment(case):
    a, b, c, d = case
    if a == b:
        return point_on_segment(a, c, d)
    if c == d:
        return point_on_segment(c, a, b)

    r = sub(b, a)
    s = sub(d, c)
    ca = sub(c, a)
    den = cross(r, s)

    if den != 0:
        t = Fraction(cross(ca, s), den)
        u = Fraction(cross(ca, r), den)
        return 0 <= t <= 1 and 0 <= u <= 1

    if cross(ca, r) != 0:
        return False  # Song song, không cùng đường thẳng.

    # Cùng đường thẳng: chiếu lên một trục mà AB không suy biến.
    axis = 0 if r[0] != 0 else 1
    left = max(min(a[axis], b[axis]), min(c[axis], d[axis]))
    right = min(max(a[axis], b[axis]), max(c[axis], d[axis]))
    return left <= right
```

Các trường hợp đoạn điểm được xử lý trước để tránh suy luận sai từ một vector không. Oracle vẫn cần được kiểm tra bằng các ca cố định ở mục 5, đặc biệt là thẳng hàng, đoạn điểm và G13.

### 7.2. Oracle số học: vét cạn nhỏ, số nguyên chính xác lớn

```python
def oracle_count_small(case):
    left, right, divisor = case
    assert -50 <= left <= right <= 50
    assert divisor > 0
    return sum(x % divisor == 0 for x in range(left, right + 1))

def oracle_count_exact(case):
    left, right, divisor = case
    assert left <= right and divisor > 0
    return right // divisor - (left - 1) // divisor
```

Trên miền nhỏ, dùng vòng lặp độc lập với công thức của lời giải tối ưu. Trên miền lớn, không thể duyệt từng số: dùng công thức với số nguyên chính xác, kết hợp ca tính tay và các tính chất ở mục 9.

Trước khi tin `oracle_count_exact`, đối chiếu nó với `oracle_count_small` trên toàn bộ miền nhỏ đã chọn. Việc này không chứng minh mọi chương trình đều đúng, nhưng giảm nguy cơ chính bộ kiểm thử bị sai.

## 8. Vét cạn và sinh dữ liệu có cấu trúc

### 8.1. Vét cạn miền nhỏ

Với hình học, lấy tập 9 điểm trên lưới `{-1, 0, 1} x {-1, 0, 1}`. Mọi bộ có thứ tự `(A,B,C,D)` tạo thành `9^4 = 6561` ca, gồm cả điểm trùng và đoạn suy biến.

Với số học, lấy mọi `-8 <= L <= R <= 8` và `1 <= d <= 8`. Có `17*18/2*8 = 1224` ca.

```python
from itertools import product

points = list(product(range(-1, 2), repeat=2))
geometry_small = list(product(points, repeat=4))

arithmetic_small = [
    (left, right, divisor)
    for left in range(-8, 9)
    for right in range(left, 9)
    for divisor in range(1, 9)
]

for case in arithmetic_small:
    assert oracle_count_small(case) == oracle_count_exact(case)
```

Vét cạn lưới nhỏ bắt tốt lỗi logic nhưng không bắt đủ tràn số hay mất chính xác. Không được dùng nó thay cho nhóm tọa độ lớn.

### 8.2. Sinh ngẫu nhiên không chỉ là chọn đều

Nếu chọn bốn điểm đều trong một hình vuông rất lớn, xác suất gặp điểm trùng hoặc thẳng hàng chính xác thường thấp. Hãy trộn các họ dữ liệu:

- Điểm tự do, có cả tọa độ âm và dương.
- Một đoạn được cố ý gán hai đầu trùng nhau.
- Các điểm cùng nằm trên đường ngang hoặc đường thẳng có vector nguyên.
- Ca sát biên `-10^12`, `10^12`.
- Các cấu hình gần thẳng hàng như G13 và G14.

Với bài A, cố ý chọn `d = 1`, `d` lớn, đoạn một phần tử, đoạn đối xứng và đầu mút sát bội. Để tạo đầu mút sát bội, chọn `k, d`, rồi thử `k*d-1`, `k*d`, `k*d+1`, chỉ giữ các giá trị còn trong miền hợp lệ.

Ví dụ bộ sinh hình học có thể tái lập:

```python
import random

rng = random.Random(20250308)
BOUND = 10**12

def random_point():
    return (
        rng.randint(-BOUND, BOUND),
        rng.randint(-BOUND, BOUND),
    )

def random_geometry_case():
    mode = rng.randrange(5)

    if mode == 0:
        return tuple(random_point() for _ in range(4))

    if mode == 1:
        a = random_point()
        return (a, a, random_point(), random_point())

    if mode == 2:
        y = rng.randint(-BOUND, BOUND)
        return tuple((rng.randint(-BOUND, BOUND), y) for _ in range(4))

    if mode == 3:
        values = [-BOUND, -BOUND + 1, -1, 0, 1, BOUND - 1, BOUND]
        return tuple((rng.choice(values), rng.choice(values)) for _ in range(4))

    n = rng.randint(2, BOUND)
    if rng.randrange(2):
        return ((0, 0), (n, n - 1), (n - 1, n - 2), (1, 1))
    return ((0, 0), (n, n - 1), (1, 1), (n, n))
```

Mỗi nhánh trên tạo dữ liệu hợp lệ theo đúng ràng buộc. Với đường thẳng tổng quát dạng `P + k*v`, phải kiểm tra tọa độ sau phép sinh; không âm thầm cắt từng tọa độ về biên, vì thao tác đó có thể phá tính thẳng hàng đang muốn kiểm thử.

Giữ seed để chạy lại, nhưng cũng lưu input cụ thể khi phát hiện lỗi. Seed không đủ nếu sau đó thay đổi bộ sinh hoặc thứ tự gọi hàm ngẫu nhiên.

## 9. Kiểm thử bằng tính chất bất biến

Khi chưa biết ngay đáp án của một ca lớn, có thể biến đổi nó thành ca khác có quan hệ kết quả đã biết. Đây là kiểm thử theo quan hệ, không thay thế hoàn toàn cho oracle.

### 9.1. Các biến đổi giữ kết quả bài G

Nếu ca gốc là `(A,B,C,D)`, kết quả không đổi khi:

- Đảo hai đầu đoạn AB: `(B,A,C,D)`.
- Đảo hai đầu đoạn CD: `(A,B,D,C)`.
- Đổi vai trò hai đoạn: `(C,D,A,B)`.
- Đổi mọi điểm `(x,y)` thành `(y,x)`.
- Phản chiếu mọi điểm qua trục, chẳng hạn `(x,y) -> (-x,y)`.
- Tịnh tiến mọi điểm cùng một vector nguyên.
- Nhân mọi tọa độ với cùng một số nguyên dương.

Hai phép cuối chỉ được dùng khi mọi tọa độ mới còn trong giới hạn. Chẳng hạn biến đổi một ca gần biên bằng hệ số 2 có thể tạo input sai miền.

Nếu đảo đầu đoạn mà kết quả thay đổi, rất có thể lời giải phụ thuộc sai vào hướng. Nếu phản chiếu làm kết quả thay đổi, hãy kiểm tra dấu và trường hợp bằng không.

### 9.2. Các quan hệ bài A

Gọi `F(L,R,d)` là đáp án:

1. **Đối xứng qua số không**
   `F(L,R,d) = F(-R,-L,d)`.

2. **Chia đoạn**
   Với `L <= m < R`:
   `F(L,R,d) = F(L,m,d) + F(m+1,R,d)`.

3. **Mở rộng một đơn vị**
   Nếu `R+1` còn hợp lệ:
   `F(L,R+1,d) - F(L,R,d)` bằng 1 khi `R+1` chia hết cho d, ngược lại bằng 0.

4. **Tịnh tiến theo bội**
   `F(L+k*d,R+k*d,d) = F(L,R,d)`, miễn hai đầu mới còn hợp lệ.

5. **Giới hạn hiển nhiên**
   `0 <= F(L,R,d) <= R-L+1`; riêng `d=1` thì đạt cận trên.

Một chương trình luôn trả `NO` sẽ vượt qua mọi phép đảo đầu đoạn của bài G. Một chương trình đếm luôn bằng 0 vượt qua nhiều quan hệ cộng của bài A. Vì thế phải kết hợp tính chất với các ca có đáp án chắc chắn, không chỉ dựa vào tính nhất quán nội bộ.

## 10. Khung chạy so sánh với chương trình đã biên dịch

Ghép các hàm oracle và phần tạo danh sách ở trên với đoạn mã sau. Giả sử bạn có hai chương trình riêng `geometry.exe` và `arithmetic.exe` trong thư mục đang chạy, cùng giao thức vào/ra đã nêu ở mục 2.

```python
import subprocess

def encode_geometry(case):
    return " ".join(str(value) for point in case for value in point)

def encode_arithmetic(case):
    return " ".join(map(str, case))

def check_program(command, cases, encode, expected_token,
                  timeout_seconds=5):
    # Gọi theo lô để không khởi động một process cho từng ca.
    batch_size = 5000
    for start in range(0, len(cases), batch_size):
        batch = cases[start:start + batch_size]
        data = str(len(batch)) + "\n"
        data += "\n".join(encode(case) for case in batch) + "\n"

        try:
            completed = subprocess.run(
                command,
                input=data,
                text=True,
                capture_output=True,
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise AssertionError(
                f"Vuot timeout cuc bo tai lo bat dau {start}"
            )

        if completed.returncode != 0:
            raise AssertionError(
                f"Chuong trinh dung bat thuong: {completed.returncode}\n"
                f"{completed.stderr[:2000]}"
            )

        tokens = completed.stdout.split()
        if len(tokens) != len(batch):
            raise AssertionError(
                f"Sai so ket qua: can {len(batch)}, nhan {len(tokens)}"
            )

        for offset, (case, got) in enumerate(zip(batch, tokens)):
            want = expected_token(case)
            if got != want:
                raise AssertionError(
                    f"Case {start + offset}: {encode(case)}\n"
                    f"Expected: {want}\nActual: {got}"
                )

check_program(
    ["./geometry.exe"],
    geometry_small,
    encode_geometry,
    lambda case: "YES" if oracle_segment(case) else "NO",
)

check_program(
    ["./arithmetic.exe"],
    arithmetic_small,
    encode_arithmetic,
    lambda case: str(oracle_count_small(case)),
)
```

Trên hệ điều hành khác, thay đường dẫn chương trình, chẳng hạn `./geometry`. Để chạy thêm ca lớn, tạo danh sách tương ứng rồi gọi lại `check_program`; bài A phải chuyển sang `oracle_count_exact`.

Khung này so sánh các token chuẩn: `YES`, `NO` hoặc biểu diễn số nguyên như oracle. Nó bỏ qua khác biệt khoảng trắng, nhưng vẫn phát hiện thiếu hoặc thừa kết quả, bao gồm nhiều dòng debug không mong muốn. Nó không thay thế bộ kiểm tra định dạng riêng nếu đề yêu cầu chính xác từng dòng.

Timeout trong khung là giới hạn thực dụng tại máy của bạn, không phải chứng nhận TLE theo hệ thống chấm. Hiệu năng còn phụ thuộc phần cứng, cách biên dịch và môi trường chạy.

### 10.1. Đừng chỉ chạy từng ca riêng lẻ

Một lỗi có thể đến từ việc không xóa biến trạng thái giữa các test. Sau khi chạy các ca riêng:

- Ghép YES, NO, YES liên tiếp ở bài G.
- Trộn ca số nhỏ, số lớn, rồi quay về số nhỏ ở bài A.
- Đảo thứ tự danh sách ca và so sánh kết quả tương ứng.
- Lặp lại cùng một ca nhiều lần trong một input.

Nếu chạy riêng đúng nhưng chạy theo lô sai, hãy kiểm tra dữ liệu còn sót, đọc thiếu token hoặc ghi đè biến vòng lặp.

## 11. Khi tìm được lỗi: thu nhỏ nhưng giữ nguyên thất bại

Một ca lớn khó đọc chưa phải báo cáo lỗi tốt. Mục tiêu là giảm dữ liệu trong khi vẫn có:

```text
kết quả chương trình != kết quả oracle
```

Quy trình:

1. Lưu input gốc, đáp án kỳ vọng, đầu ra thực tế và seed.
2. Xóa các ca không liên quan trong lô; nếu lỗi phụ thuộc thứ tự, giữ cả chuỗi gây lỗi.
3. Với hình học, thử đưa tọa độ về 0 hoặc giảm trị tuyệt đối.
4. Với số học, thử rút ngắn đoạn, giảm `d`, đưa đầu mút sát một bội.
5. Sau mỗi thay đổi, kiểm tra lại tính hợp lệ và chạy lại so sánh.
6. Chỉ giữ thay đổi nếu lỗi vẫn còn; không giả định việc thu nhỏ luôn giữ nguyên bản chất lỗi.

Ví dụ lỗi tràn số có thể biến mất khi giảm tọa độ. Lỗi số thực ở G13 cũng có thể biến mất nếu giảm N quá nhiều. Khi đó, “ca nhỏ” nên hiểu là mô tả và cấu trúc đơn giản, không nhất thiết mọi con số đều nhỏ.

Mẫu ghi nhận:

```text
Nhom: chia nguyen am
Input mot ca:
1
-1 -1 2

Expected:
0

Actual:
1

Gia thuyet:
Cong thuc dung phep chia ve 0 thay vi floor.
```

Sau khi sửa, thêm ca này vào bộ hồi quy, rồi chạy lại cả nhóm liên quan. Việc một phản ví dụ đã hết sai không có nghĩa tất cả nhánh đã đúng.

## 12. Tách đúng đắn khỏi thời gian và bộ nhớ

Hai bài trên đều có lời giải xử lý mỗi ca trong O(1) phép toán số học với miền giá trị cố định. Tổng thời gian kỳ vọng theo số ca là O(T).

Sau kiểm thử tính đúng đắn:

- Tạo một input đúng `T = 200000`, thay vì chia thành nhiều process nhỏ.
- Trộn ca suy biến, ca lớn và ca thông thường để đi qua nhiều nhánh.
- Đo riêng chương trình lời giải, không tính thời gian Python tạo dữ liệu hoặc tính oracle.
- Kiểm tra tổng số token đầu ra, mã thoát và mức bộ nhớ nếu môi trường có công cụ đo.
- Thử nhiều lần; xem một lần chạy nhanh là tín hiệu, không phải bảo đảm vượt giới hạn chấm.

Oracle dùng phân số chính xác không nhất thiết phù hợp để chạy toàn bộ dữ liệu cực đại trong cuộc thi. Nó phục vụ kiểm tra đúng đắn; phép đo tốc độ phải nhắm vào chương trình sẽ nộp.

Khi nhận phản hồi từ hệ thống chấm:

| Phản hồi | Hướng kiểm tra ưu tiên |
|---|---|
| WA | Quy ước biên, phép chia âm, suy biến, tràn số, đầu ra thừa |
| Runtime Error | Đọc input, chia cho 0 ngoài ý muốn, truy cập bộ nhớ, tài nguyên |
| TLE | Độ phức tạp, vòng lặp vét cạn còn sót, I/O, khởi tạo lặp lại |
| Memory Limit Exceeded | Lưu toàn bộ dữ liệu/đầu ra không cần thiết, cấp phát tăng dần |

Tên lỗi chỉ là dấu hiệu để điều tra. Không suy ra chắc chắn “WA là do độ chính xác” hoặc “RE là do tràn số”: cần tái hiện bằng dữ liệu.

## 13. Bài thực hành tổng hợp

Hãy tạo một bộ kiểm thử cho mỗi bài với bốn tầng:

1. **Ca cố định:** toàn bộ các nhóm biên ở mục 5 và 6, có đáp án được kiểm tra độc lập.
2. **Vét cạn nhỏ:** 6561 ca hình học và 1224 ca số học đã nêu.
3. **Ngẫu nhiên có cấu trúc:** ít nhất 1000 ca mỗi bài, giữ seed và ghi rõ tỷ lệ các họ dữ liệu.
4. **Quan hệ và tải lớn:** ít nhất ba quan hệ bất biến mỗi bài; một input đạt T cực đại để đo riêng hiệu năng.

Để đánh giá bộ test, có thể cố ý tạo các phiên bản sai trong bản sao luyện tập:

- G bỏ trường hợp chạm đầu mút.
- G coi mọi cặp đoạn thẳng hàng là giao.
- G dùng `long long` cho tích có hướng ở miền tọa độ đã cho.
- A thay `floor_div` bằng phép chia nguyên C++ thông thường.
- A quên đếm số không hoặc dùng kiểu 32 bit cho đáp án.

Với lỗi tràn số có dấu trong C++, hành vi không được bảo đảm; không yêu cầu một đầu ra sai cụ thể trên mọi trình biên dịch. Nếu môi trường hỗ trợ, một bản chạy kiểm tra hành vi không xác định có thể bổ sung bằng chứng. Vẫn cần chứng minh bằng chặn giá trị rằng kiểu đang dùng không đủ.

### Tiêu chí tự đối chiếu

Bộ kiểm thử đạt mục tiêu thực hành khi bạn trả lời được:

- Mỗi nhóm biên có ít nhất một ca cụ thể và đáp án đáng tin không?
- Đã kiểm tra oracle bằng ca tính tay và một cách khác trên miền nhỏ chưa?
- Đã có cặp gần giống nhau nhưng đáp án khác nhau để bắt sai dấu biên chưa?
- Dữ liệu lớn có thực sự chạm tới biểu thức trung gian dễ tràn không?
- Ca ngẫu nhiên có thể chạy lại và được giữ lại khi phát hiện lỗi không?
- Có phân biệt lỗi đúng đắn, lỗi định dạng và lỗi tài nguyên không?
- Các bản sao cố ý sai bị phát hiện bởi ca nào, thay vì chỉ “chạy nhiều thấy ổn”?

## 14. Checklist trước khi nộp bài

- [ ] Đúng quy ước đoạn đóng, đầu mút, điểm trùng và bội của số không.
- [ ] Kiểu dữ liệu được chọn theo giá trị trung gian, không chỉ theo input.
- [ ] Phép chia số âm đúng cách làm tròn đề bài cần.
- [ ] Có ca số lớn và gần thẳng hàng, không chỉ lưới nhỏ.
- [ ] Chạy đúng khi nhiều test liên tiếp và khi đảo thứ tự.
- [ ] Không còn in debug, không đọc hoặc xuất thừa dữ liệu.
- [ ] Những phản ví dụ đã tìm được đều nằm trong bộ hồi quy.
- [ ] Đã đo riêng chương trình lời giải trên dữ liệu cực đại.

**Nguyên tắc cốt lõi:** hãy thử những nơi mà ý nghĩa của bài toán hoặc biểu thức tính toán thay đổi. Biên không chỉ là số nhỏ nhất và lớn nhất; đó còn là dấu bằng, số không, sự suy biến và khoảng cách một đơn vị giữa đúng với sai.

