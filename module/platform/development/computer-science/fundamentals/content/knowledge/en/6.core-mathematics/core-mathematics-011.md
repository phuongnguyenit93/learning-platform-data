# Số học modulo và ứng dụng trong chỉ mục vòng, băm, kiểm tra chia hết

Một bộ đệm gồm tám ô cần quay lại ô 0 sau khi ghi vào ô 7. Một bảng băm có 11 ngăn cần ánh xạ mã khóa thành chỉ số ngăn. Một chương trình nhận chuỗi số dài hàng nghìn chữ số cần kiểm tra chia hết cho 7 mà không giữ được cả số trong kiểu nguyên 64 bit. Ba vấn đề này đều có thể dùng **phép modulo**, tức phép lấy phần dư.

Trong chương *Toán học cốt lõi* của nền tảng khoa học máy tính, số học modulo là cầu nối giữa phép chia có dư, suy luận logic và cách xây dựng thuật toán, cấu trúc dữ liệu, hệ thống lưu trữ hoặc truyền dữ liệu. Để dùng đúng, ta phải hiểu không chỉ công thức mà cả **quy ước phần dư đối với số âm**, **những thông tin bị mất khi nhiều số cho cùng phần dư**, và **các điều kiện để phép biến đổi đồng dư hợp lệ**.

## 1. Định nghĩa modulo bằng phép chia Euclid

Với một số nguyên `a` và một số nguyên dương `m`, tồn tại duy nhất hai số nguyên `q` và `r` sao cho:

\[
a=qm+r,\qquad 0\le r<m.
\]

Số `r` là **phần dư Euclid** của `a` khi chia cho `m`, ký hiệu `a\bmod m`. Số `m` được gọi là **môđun (modulus)**.

Ví dụ:

\[
23=4\cdot5+3\quad\Longrightarrow\quad23\bmod5=3.
\]

Số 23 nằm trong cùng lớp phần dư modulo 5 với 3, 8, 13 hoặc 18.

### Tính phần dư khi số bị chia âm

Vì phần dư Euclid phải nằm trong `[0,m)` khi `m>0`:

\[
-7=(-2)\cdot5+3
\quad\Longrightarrow\quad(-7)\bmod5=3.
\]

Nếu dùng thương `-1` do cắt `-7/5=-1{,}4` về 0, ta nhận phần dư `-2`. Đó là **quy ước phần dư khác**, không phải phần dư Euclid của định nghĩa đang dùng.

| `a` | `m` | Cách phân tích thành `qm+r` | `a\bmod m` |
| ---: | ---: | --- | ---: |
| 23 | 5 | `23=4\cdot5+3` | 3 |
| 25 | 5 | `25=5\cdot5+0` | 0 |
| 4 | 7 | `4=0\cdot7+4` | 4 |
| −7 | 5 | `-7=(-2)\cdot5+3` | 3 |
| −1 | 8 | `-1=(-1)\cdot8+7` | 7 |
| 202 | 1 | `202=202\cdot1+0` | 0 |

**Giới hạn:** Phép modulo trong bài được định nghĩa với `m>0`. Phép chia cho 0 không xác định; các ngôn ngữ có thể có quy ước riêng với môđun âm, nên không dùng môđun âm trong các ví dụ.

### Toán tử `%` có giống modulo toán học không?

Trong Python, với `m` dương, `a % m` cho phần dư Euclid:

```python
print(23 % 5)    # 3
print(-7 % 5)    # 3
print(-1 % 8)    # 7
```

Trong Java, JavaScript, C và C++ hiện đại, phép `%` đối với số nguyên thường dùng thương **cắt về 0**, nên `-7 % 5` cho `-2`. Điều này đặc biệt quan trọng khi mã băm hoặc bước di chuyển có thể âm.

Để chuẩn hóa phần dư trên một ngôn ngữ có kiểu phần dư âm, với `m>0` ta có thể làm:

```text
r = a % m
if r < 0:
    r = r + m
// Bây giờ 0 <= r < m
```

Biểu thức `((a % m) + m) % m` cũng thường được sử dụng, nhưng trong kiểu nguyên có giới hạn, phép cộng trung gian có thể **tràn số** khi `m` gần giá trị tối đa. Java có phương thức `Math.floorMod(a, m)` cho các kiểu nguyên hỗ trợ. Cần xem ngữ nghĩa thực tế của ngôn ngữ và kiểu dữ liệu trước khi triển khai.

## 2. Đồng dư: nhiều số nguyên thuộc cùng một lớp

Ta nói `a` và `b` **đồng dư modulo `m`** nếu hiệu của chúng chia hết cho `m`:

\[
\boxed{a\equiv b\pmod m
\iff m\mid(a-b)}.
\]

Tương đương, chúng có cùng phần dư khi chia cho `m`.

Ví dụ:

\[
17\equiv2\pmod5,\qquad
-3\equiv2\pmod5,\qquad
102\equiv2\pmod5.
\]

Với môđun 5, chỉ có năm lớp phần dư, đại diện bởi `0,1,2,3,4`. Mỗi lớp chứa **vô số số nguyên**. Quan hệ đồng dư có tính phản xạ, đối xứng và bắc cầu nên là một **quan hệ tương đương**.

Điều này giải thích lý do modulo hữu ích để đưa vô số giá trị đầu vào vào một tập vị trí hữu hạn. Nó cũng cho thấy **phần dư không đủ để khôi phục giá trị ban đầu**: biết `a\bmod5=2` không phân biệt được 2, 7, 12, 17 hay −3.

### Các phép tính bảo toàn đồng dư

Nếu `a\equiv b\pmod m` và `c\equiv d\pmod m` thì:

\[
\begin{aligned}
a+c&\equiv b+d\pmod m,\\
a-c&\equiv b-d\pmod m,\\
ac&\equiv bd\pmod m.
\end{aligned}
\]

Với số nguyên `k\ge0`, còn có `a^k\equiv b^k\pmod m`. Do đó:

\[
(a+b)\bmod m
=((a\bmod m)+(b\bmod m))\bmod m,
\]

\[
(ab)\bmod m
=((a\bmod m)(b\bmod m))\bmod m.
\]

Ví dụ, `12345\bmod7=4` và `98765\bmod7=2`, nên:

\[
(12345+98765)\bmod7=(4+2)\bmod7=6.
\]

Khi xử lý số rất lớn, ta có thể **giữ phần dư của kết quả trung gian** thay vì phải lưu toàn bộ số.

### Không thể chia hai vế tùy ý

Xét:

\[
2x\equiv2\pmod6.
\]

Cả `x=1` và `x=4` đều là nghiệm vì `2\cdot1=2` và `2\cdot4=8\equiv2\pmod6`. Nếu chia hai vế cho 2 rồi kết luận `x\equiv1\pmod6` thì sẽ bỏ mất nghiệm `x=4`.

Phép khử nhân tử `c` trong `ca\equiv cb\pmod m` chỉ giữ nguyên môđun `m` khi `\gcd(c,m)=1`. Khi đó `c` có **nghịch đảo nhân modulo `m`**.

Ví dụ, `3\cdot5=15\equiv1\pmod7`, nên nghịch đảo của 3 modulo 7 là 5. Ta giải:

\[
3x\equiv6\pmod7
\Longrightarrow
x\equiv5\cdot6\equiv2\pmod7.
\]

## 3. Đồng hồ và chu kỳ: trực giác về phép quay vòng

Với một vòng `N>0` vị trí đánh số từ `0` đến `N-1`, sau bước di chuyển `k` từ vị trí `i`:

\[
\boxed{j=(i+k)\bmod N}.
\]

Với đồng hồ 12 vị trí theo quy ước `0,\ldots,11`, bắt đầu ở 10 và đi thêm 5 giờ sẽ tới `(10+5)\bmod12=3`.

Nếu mặt đồng hồ hiển thị **1 đến 12**, công thức phải điều chỉnh:

\[
h_{\text{mới}}=1+((h-1+k)\bmod12).
\]

Ví dụ đi từ 12 thêm 1 giờ cho `1+((12-1+1)\bmod12)=1`.

Với ngày trong tuần, nếu chọn `0` là thứ Hai và `6` là Chủ nhật, sau `k` ngày sẽ có chỉ số `(day+k)\bmod7`. Đây là mô hình **đếm các bước theo chu kỳ**; phép tính thời gian thực tế còn phải xét múi giờ, lịch và việc một ngày địa phương có thể không kéo dài đúng 24 giờ.

| Vị trí `i` trên vòng 5 ô | Bước `k` | Kết quả `(i+k)\bmod5` |
| ---: | ---: | ---: |
| 0 | 1 | 1 |
| 3 | 1 | 4 |
| 4 | 1 | 0 |
| 0 | −1 | 4 |
| 2 | 12 | 4 |

Một số thứ tự tuyệt đối như 7, 15 và 23 đều trỏ đến ô 7 khi `N=8`. Vì vậy, modulo **giữ lại vị trí trên vòng nhưng làm mất số vòng đã đi qua**. Điều này sẽ quan trọng khi thiết kế bộ đệm vòng và xử lý gói tin có số thứ tự quay vòng.

## 4. Chỉ mục vòng trong mảng và bộ đệm

Với mảng `A` có `N>0` phần tử, chỉ số hợp lệ là `0,\ldots,N-1`. Nếu muốn đi sang phần tử kế tiếp rồi quay về đầu:

\[
i_{\text{kế tiếp}}=(i+1)\bmod N.
\]

Khi đi lùi một ô: `(i-1)\bmod N`. Với chỉ số 0 và mảng 5 phần tử, kết quả là 4 theo **phần dư Euclid**; một ngôn ngữ trả `-1 % 5 = -1` sẽ cần chuẩn hóa trước khi truy cập.

### Hàng đợi vòng (ring queue)

Một hàng đợi FIFO (vào trước, ra trước) có thể được triển khai trên mảng `data` với dung lượng cố định `N`, giữ:

- `head`: chỉ số của phần tử đầu tiên;
- `size`: số phần tử hiện đang lưu, từ 0 đến `N`;
- `tail=(head+size)\bmod N`: vị trí sẽ ghi phần tử mới nếu còn chỗ.

Các bất biến:

\[
N>0,\quad 0\le head<N,\quad0\le size\le N.
\]

Khi thêm phần tử, chương trình ghi tại `tail` và tăng `size`. Khi lấy phần tử, chương trình đọc tại `head`, tăng `head` theo modulo và giảm `size`. Không cần dịch toàn bộ các phần tử về đầu mảng.

### Cài đặt Python

```python
class RingQueue:
    def __init__(self, capacity: int):
        if capacity <= 0:
            raise ValueError("capacity phải dương")
        self.data = [None] * capacity
        self.head = 0
        self.size = 0

    def push(self, value):
        if self.size == len(self.data):
            raise OverflowError("Hàng đợi đầy")
        tail = (self.head + self.size) % len(self.data)
        self.data[tail] = value
        self.size += 1

    def pop(self):
        if self.size == 0:
            raise IndexError("Hàng đợi rỗng")
        value = self.data[self.head]
        self.data[self.head] = None
        self.head = (self.head + 1) % len(self.data)
        self.size -= 1
        return value


q = RingQueue(3)
q.push("A")
q.push("B")
q.push("C")
print(q.pop())                    # A
q.push("D")                       # D dùng lại ô vừa trống
print(q.pop(), q.pop(), q.pop())  # B C D
```

Mảng `data` có `N` ô, nên dùng `O(N)` bộ nhớ. Các thao tác `push` và `pop` tốn `O(1)` thời gian trong mô hình truy cập mảng theo chỉ số và phép tính trên số nguyên kích thước cố định.

### Vì sao cần `size` hoặc cờ đầy?

Nếu chỉ lưu hai chỉ số `head` và `tail` với quy tắc vòng đơn giản, trường hợp **rỗng** và **đầy** có thể có cùng `head=tail`. Ví dụ, lúc hàng đợi rỗng `head=tail=0`; sau đúng `N` lần thêm, vị trí ghi cũng trở về 0. Không thể suy ra trạng thái đầy/rỗng chỉ từ hai vị trí mà thiếu quy ước bổ sung.

Có các cách thiết kế phổ biến: lưu `size` như ví dụ, lưu cờ đầy, dùng bộ đếm tăng tuyệt đối hoặc dành một ô không bao giờ chứa dữ liệu để phân biệt hai trạng thái. Mỗi cách có đánh đổi về dung lượng sử dụng và đồng bộ.

**Chính sách khi đầy** phải được công bố: hàng đợi ở trên **báo lỗi**, còn bộ đệm log “chỉ giữ `N` bản ghi gần nhất” có thể **ghi đè bản ghi cũ nhất**. Modulo tính ra cùng một chỉ số cho cả hai trường hợp, nhưng không quyết định được hành vi nghiệp vụ.

```mermaid
flowchart TD
    A["Đã có head, size, capacity"] --> B{"size < capacity?"}
    B -- "Có" --> C["tail = (head + size) mod capacity"]
    C --> D["Ghi data[tail], tăng size"]
    B -- "Không" --> E["Báo đầy hoặc dùng chính sách ghi đè"]
    D --> F["Dữ liệu theo thứ tự FIFO"]
```

### Bộ đệm vòng trong hệ thống thực tế

- **Âm thanh/video:** dữ liệu mẫu được nhận liên tục, lưu tạm để tiến trình phát hoặc xử lý tiêu thụ.
- **Log sự kiện:** chỉ giữ một số lượng bản ghi gần nhất để điều tra sự cố.
- **Mạng:** đệm gói đến và gói chờ xử lý trong phạm vi dung lượng hữu hạn.
- **Bộ lập lịch:** dùng vòng chỉ mục để luân phiên qua danh sách tác vụ.

Modulo chỉ giúp quản lý vị trí lưu trữ; nó **không tự xử lý truy cập đồng thời**. Trong nhiều luồng, tăng `size` và cập nhật `head` có thể cần khóa, thao tác nguyên tử hoặc giao thức đồng bộ. Hệ điều hành còn có thể làm một tiến trình chạy chậm khiến bộ đệm đầy: khi đó cần chính sách chờ, bỏ dữ liệu hoặc điều chỉnh tốc độ.

## 5. Băm: ánh xạ khóa vào ngăn hữu hạn

**Hàm băm (hash function)** ánh xạ một khóa `k` thành một mã băm `h(k)`. Với bảng có `m>0` ngăn, một công thức xác định ngăn thường dùng là:

\[
\boxed{\operatorname{bucket}(k)=h(k)\bmod m}.
\]

Nếu `h(k)` là mã số nguyên có thể âm, ta phải chuẩn hóa phần dư theo hợp đồng chỉ số từ `0` đến `m-1`.

### Ví dụ: khóa nguyên và năm ngăn

Để minh họa, giả sử `h(k)=k` và `m=5`:

| Khóa | `h(k)\bmod5` | Ngăn |
| ---: | ---: | ---: |
| 12 | 2 | 2 |
| 17 | 2 | 2 |
| 23 | 3 | 3 |
| 31 | 1 | 1 |
| 42 | 2 | 2 |

Ba khóa `12`, `17` và `42` có cùng phần dư 2. Đây là **va chạm băm (collision)**. Các khóa không trở thành bằng nhau chỉ vì ánh xạ đến cùng một ngăn.

Theo **nguyên lý Dirichlet (pigeonhole principle)**, nếu có nhiều hơn `m` khóa phân biệt thì ít nhất hai khóa phải được ánh xạ vào cùng một trong `m` ngăn. Nhưng ngay khi số khóa chưa vượt `m`, va chạm vẫn **có thể** xảy ra nếu hàm băm hoặc phân bố khóa không đều.

### Hai cách xử lý va chạm

**Liên kết theo ngăn (separate chaining).** Mỗi ngăn lưu nhiều phần tử bằng danh sách hoặc cấu trúc khác. Khi tra cứu, chương trình chọn ngăn theo modulo rồi so sánh **khóa gốc** với các phần tử trong ngăn.

**Địa chỉ mở (open addressing).** Mỗi ngăn chỉ giữ một phần tử. Khi ngăn đã bị chiếm, chương trình thử vị trí khác theo quy tắc. Ví dụ, **thăm dò tuyến tính (linear probing)**:

\[
\operatorname{probe}(k,j)=(h(k)+j)\bmod m,\qquad j=0,1,\ldots,m-1.
\]

Với `h(k)=12,m=5`, chuỗi thử là `2,3,4,0,1`. Khi không còn ngăn trống, chiến lược địa chỉ mở phải xử lý trường hợp bảng đầy, thường bằng mở rộng bảng và băm lại các khóa.

Thời gian thêm/tra cứu trong bảng băm có thể là `O(1)` **trung bình hoặc kỳ vọng** khi hàm băm phân bố tốt và hệ số tải được kiểm soát. Trường hợp xấu có thể tốn `O(n)` nếu xảy ra quá nhiều va chạm hoặc chuỗi thăm dò rất dài.

### Hệ số tải và việc chọn số ngăn

Hệ số tải thường ký hiệu:

\[
\alpha=\frac{n}{m},
\]

trong đó `n` là số phần tử và `m` là số ngăn. Khi `n` tăng trong khi `m` giữ nguyên, chi phí xử lý va chạm thường tăng. Thư viện bảng băm có thể mở rộng mảng ngăn và **phân phối lại khóa**.

Không có quy tắc “số ngăn luôn phải là số nguyên tố” cho mọi thiết kế. Môđun nguyên tố có ích cho một số dạng hàm băm và thăm dò; kích thước lũy thừa 2 cũng có thể hiệu quả nếu mã băm được trộn bit phù hợp. Độ đều thực tế phụ thuộc khóa, hàm băm, quy tắc chọn ngăn và tải hệ thống.

**Phân biệt:** Bảng băm phục vụ tra cứu không phải cơ chế mã hóa bảo mật. Phép `h(k)\bmod m` không bảo đảm tính duy nhất, không che giấu khóa, không tạo chữ ký số và không thay thế hàm băm mật mã.

## 6. Chia dữ liệu thành các phân vùng

Trong hệ thống lưu trữ hoặc truyền sự kiện, có thể chia dữ liệu vào `p` phân vùng và sử dụng:

\[
\operatorname{partition}(k)=h(k)\bmod p.
\]

Ví dụ `h(k)=25`:

\[
25\bmod4=1,\qquad25\bmod5=0.
\]

Khi số phân vùng thay đổi từ 4 sang 5, khóa này chuyển từ phân vùng 1 sang 0. **Nhiều khóa khác cũng có thể đổi phân vùng**, khiến hệ thống phải điều phối hoặc di chuyển dữ liệu.

Các hệ thống cần thêm/bớt nút linh hoạt có thể chọn ánh xạ qua phân vùng logic, bảng điều phối hoặc **consistent hashing** thay vì dùng trực tiếp modulo theo số nút vật lý. Modulo là một thành phần toán học hữu ích, nhưng riêng nó không giải quyết độ cân bằng dữ liệu, tính nhất quán, thứ tự gói tin hay tránh xử lý trùng.

Trong một luồng sự kiện, các yêu cầu có cùng khóa thường đi cùng phân vùng nếu hàm băm và số phân vùng giữ nguyên. Điều này có thể hỗ trợ xử lý theo khóa, nhưng cam kết về thứ tự còn phụ thuộc giao thức và nền tảng xử lý sự kiện.

## 7. Kiểm tra chia hết bằng phần dư bằng 0

Một số nguyên `a` **chia hết cho** số nguyên dương `d` khi tồn tại số nguyên `q` sao cho `a=qd`. Theo định nghĩa phép chia có dư:

\[
\boxed{d\mid a\iff a\bmod d=0}.
\]

Ví dụ:

- `42\bmod7=0`: 42 chia hết cho 7;
- `43\bmod7=1`: 43 không chia hết cho 7;
- `(-42)\bmod7=0`: −42 vẫn chia hết cho 7.

Ta thường dùng `a % d == 0` để kiểm tra số chẵn, quyết định thực hiện một việc sau mỗi `d` lượt, hoặc loại bỏ các ước trong thuật toán tìm số nguyên tố.

```python
def divisible(a: int, d: int) -> bool:
    if d <= 0:
        raise ValueError("d phải là số nguyên dương")
    return a % d == 0


print(divisible(42, 7))   # True
print(divisible(-42, 7))  # True
print(divisible(43, 7))   # False
```

Lưu ý `a\bmod d=0` là tính chất của **quan hệ chia hết**. Nó đúng khi `a` âm dù quy ước phần dư với số âm có thể khác nhau giữa các ngôn ngữ; điều kiện là phép chia được xác định và `d\ne0`.

## 8. Giải thích các dấu hiệu chia hết từ cơ số 10

Với số tự nhiên có các chữ số `d_t\cdots d_1d_0`, tính từ phải sang trái:

\[
N=d_0+10d_1+10^2d_2+\cdots+10^td_t.
\]

Khi lấy modulo `m`, ta có thể thay `10,10^2,\ldots` bằng các phần dư tương ứng. Đây chính là lý do toán học của nhiều **dấu hiệu chia hết** đã học ở trường.

### Chia hết cho 2 và 5

Vì `10\equiv0\pmod2` và `10\equiv0\pmod5`, mọi hạng tử có `10^i` với `i\ge1` đều chia hết cho 2 hoặc 5. Chỉ **chữ số cuối** có ảnh hưởng đến phần dư:

- Chia hết cho 2 khi chữ số cuối thuộc `0,2,4,6,8`.
- Chia hết cho 5 khi chữ số cuối là `0` hoặc `5`.

### Chia hết cho 3 và 9

Vì `10\equiv1\pmod3` và `10\equiv1\pmod9` nên `10^i\equiv1` đối với cả hai môđun:

\[
N\equiv d_0+d_1+\cdots+d_t\pmod3
\]

và tương tự modulo 9. Vì vậy, **số chia hết cho 3 hoặc 9 khi tổng chữ số chia hết cho 3 hoặc 9**.

Ví dụ `5724` có tổng chữ số `5+7+2+4=18`. Vì 18 chia hết cho 3 và 9 nên 5724 cũng chia hết cho cả 3 và 9.

### Chia hết cho 4 và 8

Vì `100\equiv0\pmod4`, chỉ cần kiểm tra **hai chữ số cuối** để xác định một số thập phân có chia hết cho 4.

Tương tự, `1000\equiv0\pmod8` nên chỉ cần kiểm tra **ba chữ số cuối** khi xét chia hết cho 8.

Ví dụ `5724` có hai chữ số cuối là 24, chia hết cho 4. Ba chữ số cuối là 724; vì `724=8\cdot90+4` nên không chia hết cho 8.

### Chia hết cho 11

Vì `10\equiv-1\pmod{11}`, các lũy thừa của 10 luân phiên đồng dư `1,-1,1,-1,\ldots`. Suy ra:

\[
N\equiv d_0-d_1+d_2-d_3+\cdots\pmod{11}.
\]

Ví dụ số 121 có tổng xen kẽ `1-2+1=0` nên chia hết cho 11.

| Ước số | Cách kiểm tra trong hệ thập phân | Cơ sở đồng dư |
| ---: | --- | --- |
| 2 | Chữ số cuối chẵn | `10\equiv0\pmod2` |
| 3 | Tổng chữ số chia hết cho 3 | `10\equiv1\pmod3` |
| 4 | Hai chữ số cuối chia hết cho 4 | `100\equiv0\pmod4` |
| 5 | Chữ số cuối là 0 hoặc 5 | `10\equiv0\pmod5` |
| 8 | Ba chữ số cuối chia hết cho 8 | `1000\equiv0\pmod8` |
| 9 | Tổng chữ số chia hết cho 9 | `10\equiv1\pmod9` |
| 11 | Tổng chữ số có dấu cộng/trừ xen kẽ chia hết cho 11 | `10\equiv-1\pmod{11}` |

Những quy tắc này phụ thuộc vào **cơ số 10**. Nếu chuyển sang biểu diễn nhị phân hoặc hệ cơ số khác, phải xét lũy thừa của **cơ số mới** theo môđun đang quan tâm.

## 9. Kiểm tra số rất dài bằng cách cập nhật phần dư

Giả sử một số nguyên không âm có 100.000 chữ số thập phân. Ta không cần chuyển cả chuỗi thành số nguyên 64 bit (vốn không chứa được) chỉ để hỏi nó có chia hết cho `d` hay không.

Nếu tiền tố đã đọc có phần dư `r` khi chia cho `d`, việc thêm chữ số mới `c` vào bên phải biến giá trị tiền tố `P` thành `10P+c`. Vì `P\equiv r\pmod d`:

\[
10P+c\equiv10r+c\pmod d.
\]

Do đó, chỉ cần cập nhật:

\[
\boxed{r_{\text{mới}}=(10r+c)\bmod d}.
\]

### Ví dụ đọc lần lượt các chữ số của 5724 modulo 9

| Chữ số mới | Tiền tố đã đọc | Cập nhật phần dư | Phần dư |
| ---: | --- | --- | ---: |
| 5 | 5 | `(10\cdot0+5)\bmod9` | 5 |
| 7 | 57 | `(10\cdot5+7)\bmod9` | 3 |
| 2 | 572 | `(10\cdot3+2)\bmod9` | 5 |
| 4 | 5724 | `(10\cdot5+4)\bmod9` | 0 |

Kết quả 0 khẳng định 5724 chia hết cho 9, không cần giữ giá trị nguyên 5724 nếu đầu vào vốn đang đến dưới dạng chuỗi.

### Cài đặt bằng Python

```python
def divisible_decimal(number: str, divisor: int) -> bool:
    """number gồm các chữ số 0-9, không dấu; divisor phải dương."""
    if divisor <= 0:
        raise ValueError("divisor phải dương")
    if not number or any(ch not in "0123456789" for ch in number):
        raise ValueError("number phải là chuỗi chữ số không rỗng")

    r = 0
    for ch in number:
        digit = ord(ch) - ord("0")
        r = (10 * r + digit) % divisor
    return r == 0


print(divisible_decimal("5724", 9))       # True
print(divisible_decimal("5724", 8))       # False
print(divisible_decimal("000121", 11))    # True
```

Hàm chấp nhận chữ số 0 ở đầu nhưng không nhận dấu âm, khoảng trắng, dấu cộng hoặc dấu phân cách; việc mở rộng định dạng thuộc về **hợp đồng xử lý đầu vào**.

### Chứng minh bằng bất biến

Gọi `P_k` là giá trị của `k` chữ số đầu tiên, với `P_0=0`. Bất biến sau `k` chữ số là:

\[
0\le r_k<d,\qquad r_k\equiv P_k\pmod d.
\]

Ban đầu `r_0=0` nên bất biến đúng. Khi thêm chữ số `c`, ta có `P_{k+1}=10P_k+c`; việc cập nhật `r_{k+1}=(10r_k+c)\bmod d` giữ đồng dư và phần dư trong `[0,d)`. Khi xử lý hết chuỗi, `r=0` **khi và chỉ khi** toàn bộ số chia hết cho `d`.

Với `L` chữ số và `d` cố định vừa một kiểu số, chương trình thực hiện `O(L)` phép cập nhật và dùng `O(1)` biến trạng thái phụ. Nếu kiểu số có giới hạn, `10r+c` có thể tràn khi `d` quá lớn; cần chọn kiểu đủ rộng hoặc phép nhân modulo an toàn. Python dùng số nguyên có độ chính xác tùy ý, nhưng khi `d` rất lớn thì thời gian phép toán còn phụ thuộc số bit của `d`.

## 10. Chữ số kiểm tra và giới hạn phát hiện lỗi

Modulo còn được dùng trong các **chữ số kiểm tra (check digits)**. Một ví dụ đơn giản: gửi dãy chữ số `d_1,\ldots,d_k` kèm một chữ số `c\in\{0,\ldots,9\}` sao cho:

\[
(d_1+\cdots+d_k+c)\bmod10=0.
\]

Với dãy `5724`, tổng chữ số là 18, nên chọn `c=2` để tổng trở thành 20. Bên nhận có thể cộng toàn bộ chữ số `57242`, kiểm tra phần dư 0 rồi chấp nhận theo quy tắc.

Nhưng nếu hoán đổi hai chữ số, tổng không thay đổi. Ví dụ dãy `75242` vẫn có tổng các chữ số là 20, nên quy tắc **không phát hiện** phép hoán đổi đó. Nó cũng có thể bỏ sót nhiều lỗi bù trừ nhau.

Các chuẩn thực tế có thể dùng **trọng số theo vị trí**, phép tính đa thức modulo hoặc CRC để phát hiện những dạng lỗi được nhắm tới. Một checksum đơn giản không bảo đảm phát hiện mọi sai lệch và **không phải phương pháp xác thực chống giả mạo**. Cần phân biệt mục tiêu phát hiện lỗi ngẫu nhiên với yêu cầu bảo mật.

## 11. Liên hệ với thuật toán Euclid và ước chung lớn nhất

Phép chia có dư là nền tảng của thuật toán Euclid tìm **ước chung lớn nhất (GCD)**:

\[
\gcd(a,b)=\gcd(b,a\bmod b)
\]

với các giá trị `a,b>0` khi dùng dạng viết trên. Ví dụ:

\[
\begin{aligned}
48&=2\cdot18+12,\\
18&=1\cdot12+6,\\
12&=2\cdot6+0.
\end{aligned}
\]

Phần dư cuối cùng khác 0 là 6, do đó `\gcd(48,18)=6`.

```python
def gcd_euclid(a: int, b: int) -> int:
    a, b = abs(a), abs(b)
    while b != 0:
        a, b = b, a % b
    return a


print(gcd_euclid(48, 18))   # 6
print(gcd_euclid(-48, 18))  # 6
```

GCD lý giải điều kiện tồn tại **nghịch đảo modulo**: một số nguyên `c` có nghịch đảo nhân modulo `m>1` nếu và chỉ nếu `\gcd(c,m)=1`. Đây là cơ sở quan trọng của phương trình đồng dư và một số thuật toán mã hóa, ngoài ba ứng dụng chính của bài.

## 12. Những lỗi dễ mắc khi dùng modulo

| Lỗi thường gặp | Vì sao sai? | Cách kiểm tra |
| --- | --- | --- |
| Lấy `a % m` với `m=0` | Phép chia cho 0 không xác định | Kiểm tra `m>0` trước khi tính |
| Dùng `-1 % 8` trực tiếp làm chỉ số trong ngôn ngữ trả phần dư âm | Có thể nhận −1 thay vì 7 | Chuẩn hóa theo phần dư Euclid |
| Nhầm chỉ số vòng với số thứ tự sự kiện | Nhiều vòng khác nhau dùng cùng một ô | Lưu thêm thế hệ, bộ đếm tuyệt đối hoặc thời điểm |
| Chỉ dùng `head=tail` để xác định rỗng | Đầy và rỗng có thể cùng chỉ số | Dùng `size`, cờ hoặc quy ước bỏ trống một ô |
| Tưởng `hash % m` là duy nhất | Va chạm băm không tránh khỏi | Lưu khóa thật và xử lý va chạm |
| Thay số ngăn mà không phân bố lại khóa | Kết quả modulo có thể thay đổi | Rehash/migrate khi đổi số ngăn |
| Chia hai vế của đồng dư bất kỳ | Hệ số có thể không khả nghịch | Kiểm tra `\gcd(c,m)=1` trước khi khử |
| Dùng kiểm tra tổng chữ số như chữ ký an toàn | Nhiều thay đổi cho cùng phần dư | Chọn mã kiểm tra hoặc cơ chế xác thực thích hợp |
| Không xét tràn số ở `10r+c` | Kết quả trung gian có thể vượt kiểu nguyên | Kiểu đủ rộng hoặc nhân modulo an toàn |
| Đồng nhất phép chia hết với ngữ nghĩa dữ liệu | Mã khách hàng cùng phần dư không phải cùng khách hàng | Phân biệt ánh xạ và định danh thật |

### Một vài thuộc tính để tự kiểm

Với `a,k\in\mathbb{Z}` và `m>0`:

\[
0\le a\bmod m<m,
\]

\[
(a+km)\bmod m=a\bmod m,
\]

\[
((a\bmod m)+b)\bmod m=(a+b)\bmod m.
\]

Các thuộc tính này có thể được dùng để tạo **kiểm thử dựa trên thuộc tính**. Tuy nhiên, việc mọi chỉ số nằm trong `[0,m)` chưa chứng minh hàng đợi giữ đúng thứ tự FIFO hoặc bảng băm truy xuất đúng khóa: những tính chất cấu trúc và nghiệp vụ phải được kiểm tra riêng.

## 13. Bài tập thực hành

Hãy thử tự giải, ghi rõ môđun dương và quy ước đánh số trước khi xem gợi ý.

**Bài 1 — Phần dư âm.** Tính `(-14)\bmod5` bằng cách viết `a=qm+r` với `0\le r<5`.

**Bài 2 — Đồng dư.** Kiểm tra `134\equiv8\pmod7` bằng định nghĩa chia hết của hiệu.

**Bài 3 — Vòng chỉ mục.** Một bộ đệm có 8 ô đánh số 0–7. Bắt đầu từ ô 6, tiến 19 vị trí rồi lùi 5 vị trí. Chỉ số cuối cùng là bao nhiêu?

**Bài 4 — Hàng đợi vòng.** Hàng đợi có `capacity=4`, ban đầu `head=0,size=0`. Thực hiện `push(A),push(B),push(C),pop(),push(D),push(E)`. Tính `head,size` và chỉ số ghi E; nêu thứ tự phần tử theo FIFO.

**Bài 5 — Va chạm băm.** Với `h(k)=k` và `m=7`, tính ngăn của 15, 22, 29, 30. Những khóa nào va chạm?

**Bài 6 — Chia hết.** Kiểm tra 5724 có chia hết cho 2, 3, 4, 5, 8, 9 và 11 không. Giải thích qua các quy tắc chữ số.

**Bài 7 — Khử hệ số.** Giải `2x\equiv2\pmod6` với đại diện `x\in\{0,1,2,3,4,5\}`; giải thích vì sao không được chia hai vế cho 2 theo cách thông thường.

**Bài 8 — Chuỗi số dài.** Chuỗi `"123456789123456789"` có chia hết cho 9 không? Khi nối thêm chữ số `c`, viết công thức cập nhật phần dư mà không tạo toàn bộ số nguyên.

**Bài 9 — Check digit.** Dùng quy tắc `(\sum d_i+c)\bmod10=0` để tìm `c` cho dãy `8642`. Việc đổi chỗ 8 và 6 có bị phát hiện không?

**Bài 10 — Đổi số phân vùng.** Tính `25\bmod4` và `25\bmod5`. Hệ quả đối với vị trí khóa trong hệ phân vùng là gì?

### Đáp án và cách suy luận

**Bài 1.** `-14=(-3)\cdot5+1`, nên phần dư Euclid là **1**.

**Bài 2.** `134-8=126=18\cdot7`, nên khẳng định **đúng**.

**Bài 3.** `(6+19)\bmod8=1`, rồi `(1-5)\bmod8=(-4)\bmod8=4`. Chỉ số cuối là **4**.

**Bài 4.** Sau A, B, C: các ô 0, 1, 2 có dữ liệu. `pop()` lấy A nên `head=1,size=2`. D ghi ô 3; E ghi `(1+3)\bmod4=0`. Kết quả `head=1,size=4`, FIFO gồm **B,C,D,E**.

**Bài 5.** Các ngăn lần lượt là **1,1,1,2**; các khóa 15, 22, 29 va chạm ở ngăn 1.

**Bài 6.** 5724 chia hết cho **2, 3, 4, 9**. Nó không chia hết cho 5 (chữ số cuối 4), 8 (724 chia 8 dư 4) hay 11 (tổng xen kẽ `4-2+7-5=4`).

**Bài 7.** `x=1` và `x=4` là hai nghiệm theo modulo 6. Vì `\gcd(2,6)=2`, 2 không có nghịch đảo modulo 6; phép khử 2 mà giữ nguyên môđun là không hợp lệ.

**Bài 8.** Mỗi cụm `123456789` có tổng chữ số 45, nên toàn chuỗi có tổng 90 và **chia hết cho 9**. Sau chữ số `c`, cập nhật `r\leftarrow(10r+c)\bmod9`.

**Bài 9.** Tổng chữ số `8+6+4+2=20`, nên `c=0`. Hoán đổi 8 và 6 không đổi tổng chữ số, vì vậy cơ chế này **không phát hiện** thay đổi đó.

**Bài 10.** `25\bmod4=1` còn `25\bmod5=0`. Khi đổi môđun, một khóa có thể chuyển phân vùng, nên hệ thống phải có phương án phân phối lại hoặc định tuyến phù hợp.

## 14. Tự kiểm trước khi đưa modulo vào phần mềm

1. **Chu kỳ hoặc số ngăn cần chia là bao nhiêu?** Giá trị môđun có luôn dương không?
2. **Có số âm không?** Toán tử `%` của ngôn ngữ trả phần dư theo quy ước nào?
3. **Chỉ số bắt đầu từ 0 hay 1?** Có cần dịch chỉ số trước/sau phép modulo không?
4. **Đang giữ lại thông tin nào?** Chỉ vị trí trên vòng hay cả số vòng, thời điểm và thứ tự tuyệt đối?
5. **Nhiều giá trị cùng phần dư có được phép không?** Nếu là băm, cơ chế xử lý va chạm ở đâu?
6. **Có đổi kích thước vòng hoặc số phân vùng không?** Dữ liệu và khóa cũ sẽ được định tuyến lại thế nào?
7. **Cần kiểm tra chia hết hay cần biết cả giá trị gốc?** Nếu chỉ cần phần dư, có thể xử lý theo từng chữ số/khối không?
8. **Có thao tác đồng thời hoặc kiểu số giới hạn không?** Modulo không tự giải quyết đồng bộ và tràn số.
9. **Đã thử các ca biên chưa?** Môđun 1, môđun 0, số âm, vòng đầy/rỗng, khóa va chạm, số rất lớn.

**Số học modulo** gom những số nguyên khác nhau vào các lớp có cùng phần dư. Từ ý tưởng ấy, một chỉ số có thể quay về đầu mảng, một hàm băm ánh xạ khóa vào ngăn, một bộ phân vùng định tuyến bản ghi và một thuật toán kiểm tra chia hết xử lý cả chuỗi số rất dài. Muốn ứng dụng đúng, cần biết **phần dư biểu diễn điều gì**, **thông tin nào đã bị lược bỏ**, và **những bảo đảm bổ sung** mà cấu trúc dữ liệu hay hệ thống phải tự thực hiện.
