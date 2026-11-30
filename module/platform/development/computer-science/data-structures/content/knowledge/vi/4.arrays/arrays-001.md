# Mảng như ánh xạ từ chỉ số sang phần tử

> **Chương:** Mảng  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Mảng (*array*) là một trong những cấu trúc dữ liệu cơ bản nhất: mỗi phần tử được **xác định bằng một chỉ số** (*index*). Khi viết `A[i]`, ta đang hỏi: “Trong mảng `A`, chỉ số `i` ánh xạ tới phần tử nào?”. Cách nhìn này giúp giải thích hành vi của mảng trước khi bàn đến cách cấp phát bộ nhớ hay cú pháp của từng ngôn ngữ.

Bài học thuộc nền tảng cấu trúc dữ liệu, nơi ta tìm hiểu mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời phân tích bất biến, thao tác và chi phí thời gian, bộ nhớ để chọn biểu diễn phù hợp với bài toán.

## 1. Mô hình trừu tượng: mảng là một ánh xạ

Cho một tập chỉ số hợp lệ `I` và tập các giá trị phần tử `V`. Một mảng được mô hình hóa bằng ánh xạ:

\[
A : I \to V
\]

Nghĩa là **với mỗi chỉ số hợp lệ `i` thuộc `I`, mảng xác định đúng một giá trị `A[i]` thuộc `V`**. Với mảng một chiều dài `n` và đánh số từ 0, miền chỉ số thường là:

\[
I_n = \{0,1,2,\ldots,n-1\}.
\]

Ví dụ, `A = [12, 7, 12, 30]` có:

| Chỉ số `i` | `0` | `1` | `2` | `3` |
|---|---:|---:|---:|---:|
| `A[i]` | `12` | `7` | `12` | `30` |

```text
          A: I → V

 Chỉ số          Giá trị
   0  ──────────▶  12
   1  ──────────▶   7
   2  ──────────▶  12
   3  ──────────▶  30
```

Các điểm quan trọng:

- **Chỉ số phân biệt vị trí, không phải giá trị.** Hai chỉ số `0` và `2` cùng ánh xạ tới `12` là hoàn toàn hợp lệ; phần tử không bắt buộc khác nhau.
- **Mỗi chỉ số hợp lệ xác định một phần tử** tại thời điểm xét. Chỉ số `4` không thuộc miền `I_4`, nên `A[4]` không có nghĩa theo hợp đồng của mảng này.
- **Thứ tự được quy định bởi chỉ số.** Dãy `[12, 7, 12, 30]` khác `[7, 12, 12, 30]` dù chứa cùng một đa tập giá trị.
- **Miền chỉ số có thể rỗng.** Mảng độ dài `0` có `I_0 = \varnothing`; không có vị trí nào được phép đọc.
- **Không có ánh xạ ngược duy nhất nói chung.** Vì giá trị `12` xuất hiện hai lần, chỉ biết giá trị `12` chưa đủ để xác định một chỉ số duy nhất.

Một mảng là ánh xạ *toàn phần trên miền chỉ số hợp lệ của nó*; nói `A[100]` không tồn tại khi `100\notin I` không có nghĩa rằng ánh xạ thiếu giá trị tại một chỉ số vốn được cho phép.

### 1.1. Chỉ số, độ dài và phần tử là ba khái niệm khác nhau

Với `A = [12, 7, 12, 30]`:

- **Độ dài** `n = 4`: có bốn vị trí logic.
- **Chỉ số** `i = 2`: vị trí thứ ba nếu đếm từ 1.
- **Giá trị** `A[2] = 12`: nội dung đang gắn với chỉ số đó.

Không nên đồng nhất “chỉ số thứ ba” với “giá trị bằng 3”, hay nhầm `n` là chỉ số lớn nhất. Khi đánh số từ 0, **chỉ số cuối là `n-1`**, miễn là `n>0`.

### 1.2. Đánh số từ 0 và các quy ước khác

Một số hệ thống dùng chỉ số bắt đầu từ 1; có ngôn ngữ hoặc thư viện cho phép chọn cận dưới tùy ý. Khi ấy mô hình vẫn là ánh xạ, chỉ khác miền `I`. Chẳng hạn:

```text
Đánh số từ 0:  I = {0, 1, 2}       A[0], A[1], A[2]
Đánh số từ 1:  I = {1, 2, 3}       A[1], A[2], A[3]
```

Trong bài này, các công thức và ví dụ chủ yếu dùng **chỉ số bắt đầu từ 0**. Luôn kiểm tra quy ước của API đang dùng thay vì giả định mọi ngôn ngữ đều như nhau.

## 2. Vì sao mảng truy cập theo chỉ số hiệu quả?

Đối với **mảng phần tử có kích thước cố định và lưu liên tiếp**, chỉ số `i` được đổi thành địa chỉ bằng một phép tính:

\[
\operatorname{address}(A[i]) = \operatorname{base} + i\times w
\]

trong đó `base` là địa chỉ phần tử đầu, `w` là số byte của một slot phần tử, và `0\le i<n`.

Ví dụ giả định `base = 1000`, mỗi phần tử chiếm `4` byte:

```text
  Chỉ số:         0        1        2        3
  Phần tử:      [12]      [7]      [12]     [30]
  Địa chỉ:       1000     1004     1008     1012

  A[2] = giá trị ở địa chỉ 1000 + 2 × 4 = 1008
```

Vì không phải duyệt từ `A[0]` đến `A[i]`, phép **đọc hoặc ghi một slot đã biết chỉ số** có thời gian `O(1)` trong mô hình RAM thông thường. Đây là tính chất **truy cập trực tiếp** (*random access*).

Tuy nhiên cần phân biệt **biểu diễn logic** và **vật lý**:

- Một mảng `int` thô trong C có thể chứa các số nguyên ngay trong các ô liên tiếp.
- Trong CPython, `list` thường chứa **các tham chiếu liên tiếp** tới đối tượng; bản thân đối tượng có thể nằm rải rác ở những nơi khác. Lấy một slot tham chiếu theo chỉ số vẫn là thao tác `O(1)` theo mô hình này.
- Mô hình trừu tượng `A:I\to V` không tự yêu cầu các giá trị nằm liên tiếp. Tính liên tiếp là **lựa chọn biểu diễn** giúp hiện thực hóa truy cập theo chỉ số với chi phí thấp.

Thời gian `O(1)` nói đến việc chọn và đọc/ghi **slot**. Nếu một phép gán còn sao chép một đối tượng lớn theo giá trị, chi phí sao chép phụ thuộc kích thước đối tượng và phải tính riêng. Tương tự, giới hạn cache và bộ nhớ thực tế không được mô tả đầy đủ chỉ bằng Big-O.

## 3. Hợp đồng của hai thao tác cơ bản: đọc và ghi

Giả sử `A` có độ dài `n`. Hai thao tác cơ bản nhất là:

```text
get(A, i)      → trả về A[i]
set(A, i, x)   → thay giá trị tại chỉ số i bằng x
```

**Tiền điều kiện chung** khi chỉ số bắt đầu từ 0:

\[
0\le i<n
\]

Hậu điều kiện của `get`: trả giá trị đang gắn với chỉ số `i`, không thay đổi nội dung logic của mảng. Hậu điều kiện của `set`: phần tử tại `i` trở thành `x`, còn những vị trí khác giữ nguyên.

Viết `A_{old}` cho ánh xạ trước thao tác và `A_{new}` cho ánh xạ sau `set(A,i,x)`, ta có:

\[
A_{new}[j] =
\begin{cases}
x, & j=i,\\
A_{old}[j], & j\neq i.
\end{cases}
\qquad \text{với mọi }j\in I_n.
\]

Điều kiện “mọi chỉ số khác `i` giữ nguyên” là **cam kết bảo toàn phần không bị tác động** (*frame condition*). Chỉ phát biểu “sau khi ghi, `A[i]=x`” là chưa đủ nếu cài đặt có thể vô tình làm hỏng các phần tử khác.

### 3.1. Ví dụ cập nhật một ánh xạ

```text
Trước: A = [12, 7, 12, 30]

set(A, 1, 99)

Sau:   A = [12, 99, 12, 30]
                ↑
          chỉ A[1] đổi
```

Độ dài vẫn bằng `4`, tập chỉ số vẫn là `\{0,1,2,3\}`. **Thay giá trị tại một vị trí** khác với **chèn phần tử mới**: phép thay thế không làm dịch các chỉ số phía sau.

### 3.2. Ranh giới và chỉ số không hợp lệ

Một API an toàn thường kiểm tra cận hoặc cung cấp cơ chế báo lỗi khi `i\notin I`. Ví dụ, với `n=4`:

| Chỉ số | Hợp lệ? | Giải thích |
|---:|---|---|
| `0` | Có | Phần tử đầu tiên. |
| `3` | Có | Phần tử cuối cùng. |
| `4` | Không | Bằng `n`, vượt chỉ số cuối `n-1`. |
| `-1` | Không theo hợp đồng 0-based ở đây | Một số ngôn ngữ/thư viện có quy tắc chỉ số âm riêng. |

Trong Python, `a[-1]` thường có nghĩa là **phần tử cuối**, và `a[-2]` là phần tử kế cuối. Đây là một quy tắc dịch chỉ số do API cung cấp, không làm thay đổi mô hình chỉ số chuẩn `0..n-1` khi ta tự đặc tả mảng. Trong C/C++, một truy cập ngoài phạm vi bằng cú pháp chỉ số không được tự động bảo vệ giống Python; tính an toàn phụ thuộc ngôn ngữ, loại container và cách truy cập cụ thể.

### 3.3. Mã Python minh họa hợp đồng mảng có độ dài cố định

Để thấy rõ miền chỉ số, ví dụ dưới đây cố ý dùng một lớp mảng số nguyên đơn giản. Lớp giữ cố định độ dài và từ chối chỉ số âm, kể cả khi `list` nội bộ của Python hỗ trợ chỉ số âm.

```python
class IntArray:
    def __init__(self, length: int) -> None:
        if length < 0:
            raise ValueError("length must be non-negative")
        self._data = [0] * length

    def __len__(self) -> int:
        return len(self._data)

    def _check_index(self, index: int) -> None:
        if not isinstance(index, int) or not 0 <= index < len(self._data):
            raise IndexError("array index out of bounds")

    def get(self, index: int) -> int:
        self._check_index(index)
        return self._data[index]

    def set(self, index: int, value: int) -> None:
        self._check_index(index)
        self._data[index] = value


a = IntArray(4)
a.set(0, 12)
a.set(1, 7)
a.set(2, 12)
a.set(3, 30)
assert len(a) == 4
assert [a.get(i) for i in range(len(a))] == [12, 7, 12, 30]

a.set(1, 99)
assert [a.get(i) for i in range(len(a))] == [12, 99, 12, 30]

try:
    a.get(4)
except IndexError:
    pass  # đúng hợp đồng: chỉ số 4 nằm ngoài miền [0, 4)
else:
    raise AssertionError("phải từ chối chỉ số không hợp lệ")
```

Ví dụ dùng Python để minh họa rõ hợp đồng, không nhằm tái hiện nguyên vẹn quản lý bộ nhớ của mảng thô. Dấu `_` trong `_data` chỉ là quy ước báo trường nội bộ, không phải cơ chế chặn hoàn toàn việc sửa từ bên ngoài. Với mảng thực tế, API có thể dùng cách đặt tên, kiểu dữ liệu và chính sách lỗi khác.

## 4. Bất biến của biểu diễn mảng

Một kiểu dữ liệu chỉ đáng tin cậy khi các thao tác luôn duy trì trạng thái hợp lệ. Với mảng có độ dài cố định `n`, các bất biến thường gặp là:

```text
n ≥ 0
vùng lưu trữ đủ chỗ cho n slot hợp lệ
mỗi i trong [0, n) ánh xạ tới đúng một slot
không cho phép get/set ngoài miền [0, n)
```

Nếu mảng chứa giá trị chưa được khởi tạo trong một ngôn ngữ cho phép điều đó, cần bổ sung hợp đồng cho phép đọc **chỉ những phần tử đã được khởi tạo hợp lệ**. Việc một slot vật lý tồn tại không tự động có nghĩa có thể đọc nó một cách hợp lệ.

Với **mảng động**, phân biệt thêm:

```text
0 ≤ size ≤ capacity
Chỉ số logic hợp lệ: 0 ≤ i < size
Vùng đệm vật lý:    capacity slot đã cấp
```

Ví dụ `size=3, capacity=8`: chỉ các chỉ số `0,1,2` thuộc ánh xạ mảng đang sử dụng. Các slot `3..7` là dung lượng dự trữ, **không phải** năm phần tử logic bổ sung.

```text
Vùng đệm: [ A | B | C | _ | _ | _ | _ | _ ]
             3 phần tử       5 slot dự trữ
            size = 3         capacity = 8
```

Nếu chỉ thay `A[1]`, `size` và `capacity` không đổi. Nếu `append(D)` thành công, ánh xạ được mở rộng từ `I_3` sang `I_4` và `A[3]=D`. Khi đầy, mảng động có thể cấp một bộ đệm mới lớn hơn rồi sao chép/chuyển các slot trước khi hoàn thành thao tác.

## 5. Vì sao chèn và xóa làm thay đổi ánh xạ chỉ số?

**Thay thế** là phép gán tại một chỉ số có sẵn; **chèn** và **xóa** làm thay đổi tập chỉ số, đồng thời có thể làm đổi vị trí logic của nhiều phần tử.

Giả sử `A=[10,20,30,40]`. Chèn `15` tại chỉ số `1` cho:

```text
Chỉ số trước:  0    1    2    3
Giá trị:      10   20   30   40

Chèn 15 vào chỉ số 1

Chỉ số sau:    0    1    2    3    4
Giá trị:      10   15   20   30   40
                   ↑    └──── các phần tử cũ đổi chỉ số
```

Với `0\le k\le n`, chèn `x` vào chỉ số `k` của mảng dài `n` tạo mảng dài `n+1`:

\[
A' [j] =
\begin{cases}
A[j], & 0\le j<k,\\
x, & j=k,\\
A[j-1], & k<j\le n.
\end{cases}
\]

Vì các giá trị từ `k` trở đi phải được dời để bảo toàn thứ tự khi biểu diễn bằng vùng liên tiếp, chèn đầu hoặc giữa thường mất `O(n)` thời gian trong trường hợp xấu nhất, kể cả khi còn dung lượng trống.

Khi **xóa tại chỉ số `k`** (`0\le k<n`), các giá trị sau `k` phải dịch sang trái; chiều dài mới là `n-1`:

\[
A'[j] =
\begin{cases}
A[j], & 0\le j<k,\\
A[j+1], & k\le j<n-1.
\end{cases}
\]

Xóa ở cuối không phải dịch các phần tử khác, thường là `O(1)` nếu không có bước thu nhỏ bộ đệm hay hủy phần tử tốn nhiều thời gian. **Chỉ số là định danh vị trí tại một thời điểm**, không mặc nhiên là định danh bền vững của một đối tượng khi mảng cho phép chèn/xóa.

### 5.1. Thêm cuối và chi phí khấu hao

Thêm phần tử vào cuối mảng động có hai trường hợp:

1. **Còn dung lượng:** ghi vào slot `size`, tăng `size`; thời gian `O(1)`.
2. **Hết dung lượng:** cấp bộ đệm mới và sao chép/chuyển `n` phần tử hiện có trước khi thêm; lần đó có thể tốn `O(n)`.

Nếu dung lượng tăng theo cấp số nhân (ví dụ gần gấp đôi), tổng chi phí của `n` lần thêm từ mảng rỗng là `O(n)` theo mô hình chuẩn. Do đó mỗi lần `append` có chi phí **khấu hao** `O(1)`, dù một lần riêng lẻ có thể là `O(n)`. Kết luận khấu hao phụ thuộc chính sách tăng dung lượng, không tự đúng cho mọi cách mở rộng.

## 6. Bảng chi phí các thao tác trên mảng

Bảng dưới giả định mảng lưu theo thứ tự trong vùng liên tiếp; `n` là số phần tử logic, và thao tác trên một slot có chi phí hằng số.

| Thao tác | Thời gian | Bộ nhớ phụ tại thao tác | Giải thích |
|---|---|---|---|
| Đọc `A[i]` với `i` hợp lệ | `O(1)` | `O(1)` | Định vị từ chỉ số. |
| Ghi `A[i]=x` với `i` hợp lệ | `O(1)` | `O(1)` | Thay một slot. |
| Độ dài `len(A)` khi có trường `size` | `O(1)` | `O(1)` | Trả số phần tử đã lưu. |
| Duyệt tất cả `n` phần tử | `O(n)` | `O(1)` nếu không tạo bản sao | Phải đọc lần lượt `n` slot. |
| Tìm giá trị trong mảng chưa sắp xếp | `O(n)` trường hợp xấu nhất | `O(1)` | Có thể phải xem hết `n` phần tử. |
| Tìm kiếm nhị phân trong mảng đã sắp xếp | `O(\log n)` | `O(1)` với triển khai lặp | Mỗi lần loại khoảng một nửa miền chỉ số. |
| Chèn tại một chỉ số trong mảng động | `O(n)` trường hợp xấu nhất | `O(1)` nếu còn chỗ; có thể `O(n)` khi cấp lại | Dịch phần tử hoặc mở rộng bộ đệm. |
| Xóa tại một chỉ số, giữ thứ tự | `O(n)` trường hợp xấu nhất | `O(1)` nếu không cấp lại | Dịch các phần tử phía sau. |
| Thêm cuối mảng động | `O(1)` khấu hao; `O(n)` tại lần mở rộng | `O(1)` nếu còn chỗ; `O(n)` khi mở rộng | Phụ thuộc capacity. |
| Xóa cuối mà không thu nhỏ bộ đệm | `O(1)` | `O(1)` | Chỉ giảm số phần tử logic. |

Mảng chứa `n` giá trị dùng `O(n)` bộ nhớ tổng thể trong biểu diễn thông thường, nhưng **mảng động** có thể dự trữ capacity lớn hơn size nên tiêu thụ thêm các slot chưa dùng. Việc thao tác đọc một slot `O(1)` không biến một phép xử lý tất cả phần tử thành `O(1)`: độ phức tạp phụ thuộc lượng công việc thực sự thực hiện.

### 6.1. Một lưu ý về mảng đã sắp xếp

Nếu `A` đã sắp xếp, **tìm giá trị** có thể dùng tìm kiếm nhị phân `O(\log n)` nhờ truy cập trực tiếp đến chỉ số giữa. Nhưng **chèn** giá trị mới đúng vị trí vẫn cần dịch phần tử `O(n)` trong trường hợp xấu nhất. Vì vậy, “tìm nhanh” và “cập nhật nhanh” là hai yêu cầu khác nhau.

## 7. Mảng nhiều chiều cũng là ánh xạ

Mảng hai chiều kích thước `R\times C` được mô tả như ánh xạ từ **cặp chỉ số**:

\[
A : I_R\times I_C \to V.
\]

Ví dụ ma trận `2 × 3`:

```text
          c=0   c=1   c=2
    r=0   [ 5 |  8 |  1 ]
    r=1   [ 9 |  2 |  7 ]
```

`A[1][2]=7` theo cách viết truy cập hai chiều, và cặp `(1,2)` khác chỉ số `2` của một mảng một chiều.

Khi dữ liệu được lưu **theo hàng** (*row-major*) trong một vùng phẳng liên tiếp, cặp `(r,c)` ánh xạ tới chỉ số tuyến tính:

\[
\operatorname{offset}(r,c) = r\times C+c.
\]

Ví dụ `R=2, C=3`: `(1,2)` có offset `1×3+2=5`, tức phần tử thứ sáu trong vùng phẳng `[5,8,1,9,2,7]`. Nếu mỗi phần tử chiếm `w` byte, địa chỉ là `base + (r×C+c)×w`.

Một số hệ thống dùng **column-major** hoặc cho phép `stride` tùy chỉnh; công thức bố trí phải theo lựa chọn thực tế. Trong Python, `[[5,8,1], [9,2,7]]` là danh sách chứa tham chiếu tới các danh sách con; cách biểu diễn này không tự bảo đảm toàn bộ các số nằm trong một khối `2×3` liên tiếp. Nó còn có thể cho phép các hàng có độ dài khác nhau, khi đó miền cột hợp lệ phụ thuộc hàng.

### 7.1. Mảng chiều cao và ràng buộc chỉ số

Với mảng ba chiều kích thước `D_1×D_2×D_3`, một miền chỉ số hình hộp có dạng:

\[
I_{D_1}\times I_{D_2}\times I_{D_3}.
\]

Để kiểm tra truy cập `A[i][j][k]`, phải kiểm tra **từng tọa độ**: `0≤i<D_1`, `0≤j<D_2`, `0≤k<D_3`. Cách nhìn “ánh xạ từ bộ chỉ số tới giá trị” mở rộng tự nhiên từ một chiều sang nhiều chiều mà không phụ thuộc vào cú pháp `[][]` hay `[i,j]` của ngôn ngữ.

## 8. Phân biệt mảng với bảng băm và danh sách liên kết

Mảng là ánh xạ chỉ số sang phần tử, nhưng **không phải mọi ánh xạ đều nên cài bằng mảng**.

| Cấu trúc | Cách xác định phần tử | Tính chất đáng chú ý |
|---|---|---|
| **Mảng** | Chỉ số nguyên trong miền có cấu trúc, ví dụ `0..n-1` | Truy cập slot theo chỉ số `O(1)` khi biểu diễn liên tiếp. |
| **Bảng băm** | Khóa thuộc tập khóa tổng quát, qua hàm băm và cơ chế xử lý va chạm | Tra cứu kỳ vọng thường `O(1)` với giả định thích hợp; không bảo đảm trật tự tuyến tính theo chỉ số. |
| **Danh sách liên kết** | Đi theo các liên kết từ nút đầu để tìm vị trí | Truy cập phần tử theo vị trí thường `O(n)`; đổi liên kết tại nút đã biết có thể `O(1)`. |

Ví dụ, nếu cần lưu điểm của học sinh theo mã số từ `0` đến `999` và phần lớn mã đều được sử dụng, mảng có thể phù hợp: mã số được dùng trực tiếp như chỉ số. Nếu mã số là số nguyên rất lớn, phân tán như `10`, `1000000`, `987654321` nhưng chỉ có vài học sinh, tạo mảng dài gần một tỷ slot chỉ để lưu ba giá trị sẽ lãng phí bộ nhớ. Bảng băm hoặc cấu trúc ánh xạ thưa thường hợp lý hơn.

Một lưu ý: “mảng thưa” (*sparse array*) có thể được biểu diễn bằng một bảng băm hoặc cặp danh sách chỉ số và giá trị. Khi đó tính chất `O(1)` của **truy cập mảng liên tiếp** không tự chuyển nguyên vẹn sang mọi biểu diễn thưa.

### 8.1. Vai trò của ánh xạ chỉ số trong các cấu trúc khác

- **Stack bằng mảng:** vị trí đỉnh thường là `A[size-1]`; `push` thêm vào cuối, `pop` bỏ phần tử cuối. Khi mảng có chính sách tăng dung lượng phù hợp, `push` khấu hao `O(1)`.
- **Queue bằng mảng vòng:** vị trí logic thứ `i` được ánh xạ tới slot vật lý `(head+i) mod capacity`; nhờ đó thêm/lấy đầu không cần dịch toàn bộ phần tử.
- **Binary heap bằng mảng:** với chỉ số bắt đầu từ 0, nút `i` có hai con tại `2i+1`, `2i+2` nếu các chỉ số đó còn nhỏ hơn `size`; cha của `i>0` là `(i-1)//2`. Biểu diễn mảng tận dụng dạng gần hoàn chỉnh của heap.
- **Đồ thị bằng ma trận kề:** ô `M[u][v]` biểu diễn quan hệ giữa hai đỉnh `u,v`; đây là ánh xạ từ **cặp chỉ số đỉnh** sang giá trị như `true/false` hoặc trọng số. Ma trận `V×V` thường cần `O(V^2)` bộ nhớ ngay cả khi có ít cạnh.
- **Danh sách kề của đồ thị:** các láng giềng của một đỉnh có thể được lưu bằng mảng động; “list” trong tên không bắt buộc là linked list. Cách chọn lưu trữ tác động đến chi phí duyệt và cập nhật cạnh.

Vì vậy, hiểu mảng ở mức ánh xạ chỉ số không chỉ giúp thao tác đúng với mảng mà còn giúp giải thích nhiều cấu trúc dữ liệu phức tạp hơn.

## 9. Ví dụ bài toán: thống kê điểm theo ngày

Một ứng dụng ghi doanh số của `7` ngày trong tuần, theo thứ tự từ ngày 0 đến ngày 6:

```python
sales = [120, 80, 150, 100, 90, 180, 130]

# Miền chỉ số hợp lệ là 0..6
assert len(sales) == 7
assert sales[0] == 120
assert sales[6] == 130

sales[3] = 110             # sửa doanh số ngày thứ tư
weekly_total = sum(sales)  # phải duyệt 7 phần tử
```

Ta có thể nhìn dữ liệu như ánh xạ:

```text
0 → 120    1 → 80     2 → 150    3 → 110
4 → 90     5 → 180    6 → 130
```

Vì chỉ số ngày là nguyên, liên tục và có giới hạn rõ, biểu diễn mảng là tự nhiên. Việc lấy doanh số ngày `i` với `i` hợp lệ có thể thực hiện `O(1)`; tính tổng cả tuần cần `O(n)` với `n` ngày.

Nếu yêu cầu thay đổi thành “lưu doanh số theo mã cửa hàng là chuỗi bất kỳ”, thì **bảng băm** có thể phù hợp hơn một mảng phải tự quy đổi mã chuỗi sang chỉ số. Nếu thêm khả năng **chèn một ngày vào giữa** và giữ thứ tự, cần tính đến chi phí dịch vị trí `O(n)` của mảng động.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mảng có `n` phần tử thì chỉ số cuối bằng `n`.” | Khi đếm từ 0, chỉ số cuối là `n-1`; `A[n]` vượt giới hạn. |
| “Hai chỉ số khác nhau phải chứa hai giá trị khác nhau.” | Ánh xạ không đòi giá trị là duy nhất; `A[0]` có thể bằng `A[2]`. |
| “Một slot đã cấp phát chắc chắn là phần tử logic hợp lệ.” | Mảng động có thể có `capacity>size`; chỉ `0≤i<size` thuộc miền chỉ số logic. |
| “Ghi `A[i]=x` giống chèn `x` vào vị trí `i`.” | Ghi thay thế giữ nguyên độ dài; chèn làm tăng độ dài và có thể đổi chỉ số các phần tử sau. |
| “`A[i]` luôn là một phép đọc có độ phức tạp `O(i)`.” | Mảng liên tiếp định vị slot trực tiếp `O(1)`; duyệt `O(i)` phù hợp hơn với danh sách liên kết. |
| “Một lần `append` vào mảng động luôn `O(1)`.” | Một lần cấp lại bộ đệm có thể `O(n)`; `O(1)` là kết quả **khấu hao** với chính sách mở rộng thích hợp. |
| “Các giá trị của Python `list` đều nằm liền nhau trong bộ nhớ.” | CPython `list` lưu các **tham chiếu** liên tiếp; đối tượng được trỏ tới có thể ở vị trí khác. |
| “Mảng nhiều chiều nhất định lưu dưới dạng một khối phẳng liên tiếp.” | Cách bố trí phụ thuộc ngôn ngữ và biểu diễn; danh sách lồng nhau có thể gồm nhiều vùng riêng. |
| “Chỉ số lúc nào cũng xác định cùng một phần tử qua mọi lần chèn/xóa.” | Chèn/xóa có thể dịch các vị trí; chỉ số xác định vị trí **trong trạng thái hiện tại**. |

### 10.1. Lỗi lập trình điển hình: lệch một đơn vị

```python
values = [4, 8, 12]

# Sai: range(len(values) + 1) tạo thêm i = 3, gây IndexError.
# for i in range(len(values) + 1):
#     print(values[i])

# Đúng: range(3) tạo các chỉ số 0, 1, 2.
for i in range(len(values)):
    print(values[i])
```

Lỗi *off-by-one* xuất hiện khi nhầm khoảng **nửa mở** `[0,n)` với khoảng đóng `[0,n]`. Quy ước `[0,n)` rất hữu ích vì số lượng chỉ số đúng bằng `n`, và mảng rỗng có miền `[0,0)`.

### 10.2. Giá trị và tham chiếu có thể khác nhau

Nếu mỗi slot lưu một **tham chiếu tới đối tượng có thể thay đổi**, hai chỉ số có thể trỏ tới **cùng một đối tượng**:

```python
rows = [[] for _ in range(3)]  # ba danh sách con độc lập
rows[0].append("A")
assert rows == [["A"], [], []]

shared = [[]] * 3              # lặp lại ba tham chiếu tới cùng một list
shared[0].append("A")
assert shared == [["A"], ["A"], ["A"]]
```

Trong trường hợp `shared`, mỗi chỉ số vẫn ánh xạ tới đúng **một tham chiếu**; điều bất ngờ nằm ở việc các tham chiếu đó cùng trỏ tới một đối tượng có thể thay đổi. Phân biệt này đặc biệt hữu ích khi lưu cây, đồ thị hoặc các đối tượng lồng nhau trong mảng.

## 11. Tự luyện tập

**Bài 1 — Miền chỉ số.** Cho `A=[5,10,15,20,25]`. Xác định `I`, `A[0]`, `A[4]` và giải thích vì sao `A[5]` không hợp lệ theo quy ước bắt đầu từ 0.

*Gợi ý:* `I={0,1,2,3,4}`; hai giá trị lần lượt là `5` và `25`; `5\notin I`.

**Bài 2 — Cập nhật ánh xạ.** Từ `A=[2,4,6,8]`, thực hiện `set(A,2,99)`. Viết ánh xạ mới và nêu điều kiện bảo toàn các phần tử không bị sửa.

*Gợi ý:* `A'=[2,4,99,8]`; `A'[j]=A[j]` với mọi `j≠2`.

**Bài 3 — Địa chỉ.** Một vùng mảng liên tiếp có địa chỉ bắt đầu `2048`, mỗi slot dài `8` byte. Tính địa chỉ `A[5]` và điều kiện về chiều dài để chỉ số này hợp lệ.

*Gợi ý:* `2048 + 5×8 = 2088`; cần `n≥6`.

**Bài 4 — Thay thế hay chèn?** Cho `A=[10,20,30]`. So sánh kết quả của `A[1]=15` và chèn `15` tại chỉ số `1` vào một mảng động.

*Gợi ý:* Thay thế cho `[10,15,30]` (dài 3); chèn cho `[10,15,20,30]` (dài 4), `20` và `30` dịch vị trí.

**Bài 5 — Mảng nhiều chiều.** Một ma trận phẳng lưu theo hàng có `4` hàng, `6` cột. Tính offset của `A[2][4]`, và cho biết cặp chỉ số `(4,2)` có hợp lệ không.

*Gợi ý:* `offset=2×6+4=16`; `(4,2)` không hợp lệ vì chỉ số hàng phải nhỏ hơn `4`.

**Bài 6 — Phân tích chi phí.** Một hệ thống lưu hàng triệu số nguyên theo thứ tự, thường xuyên truy cập theo chỉ số, chỉ thêm ở cuối. Vì sao mảng động thường phù hợp hơn danh sách liên kết đơn?

*Gợi ý:* Truy cập chỉ số mảng là `O(1)` thay vì duyệt `O(n)` trong trường hợp xấu nhất; thêm cuối `O(1)` khấu hao với chính sách mở rộng phù hợp; duyệt mảng cũng thường tận dụng locality tốt.

**Bài 7 — Lựa chọn cấu trúc.** Cần ánh xạ một số ít khóa nguyên rất lớn, không liên tiếp, sang hồ sơ khách hàng. Có nên cấp một mảng độ dài bằng khóa lớn nhất cộng một?

*Gợi ý:* Không nên mặc định làm vậy: miền chỉ số quá rộng và thưa gây lãng phí bộ nhớ. Có thể dùng bảng băm hoặc cấu trúc ánh xạ thưa.

---

**Điểm cần nắm:** Mảng được hiểu trước hết là **ánh xạ từ miền chỉ số hợp lệ sang các phần tử**. Biểu diễn liên tiếp cho phép định vị slot theo chỉ số trong `O(1)`; thao tác thay thế giữ nguyên miền chỉ số, còn chèn/xóa thay đổi ánh xạ vị trí và thường đòi dịch phần tử. Hiểu rõ miền chỉ số, độ dài, dung lượng, bất biến và chi phí thực thi là cơ sở để sử dụng mảng đúng và quyết định khi nào nên chọn các cấu trúc dữ liệu khác.
