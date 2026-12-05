# Chỉ số, bộ có thứ tự và quy ước đánh số

Khi mô tả dữ liệu bằng toán học, ta thường cần nói đến một phần tử ở vị trí cụ thể, một cặp giá trị có thứ tự hoặc một phần tử nằm trong hàng và cột xác định. **Chỉ số** cho biết cách định vị phần tử; **bộ có thứ tự** giữ lại vị trí của từng thành phần; **quy ước đánh số** xác định vị trí đầu tiên được gọi là 0 hay 1 và cách biểu diễn khoảng chỉ số.

Trong module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, các quy ước này là nền tảng để đọc công thức, biểu diễn dãy và ma trận, mô hình hóa dữ liệu, cũng như tránh lỗi biên khi thiết kế thuật toán. Nội dung thuộc chương **Ngôn ngữ toán học** và tập trung vào cách đọc, viết, chuyển đổi và kiểm tra các biểu diễn có vị trí.

Sau bài học, bạn có thể:

- Phân biệt phần tử, vị trí và chỉ số dùng để truy cập phần tử.
- Đọc và viết bộ có thứ tự, dãy hữu hạn và họ phần tử được đánh chỉ số.
- Xác định miền chỉ số hợp lệ theo quy ước bắt đầu từ 0 hoặc từ 1.
- Chuyển đổi chỉ số và khoảng chỉ số giữa hai quy ước mà không thay đổi phần tử được chọn.
- Diễn giải chỉ số của mảng nhiều chiều và nhận diện các lỗi lệch một vị trí.

## 1. Chỉ số là gì?

Một **chỉ số** (index) là nhãn dùng để xác định một phần tử trong một cấu trúc có vị trí. Với một dãy, chỉ số thường là số nguyên chỉ vị trí của phần tử. Với ma trận, một phần tử cần hai chỉ số: một chỉ số hàng và một chỉ số cột.

Hãy phân biệt ba khái niệm:

- **Phần tử:** giá trị được lưu, chẳng hạn `42`.
- **Vị trí:** nơi phần tử đứng trong cấu trúc, chẳng hạn vị trí thứ ba.
- **Chỉ số:** ký hiệu dùng để gọi vị trí đó theo quy ước đang dùng, chẳng hạn `2` nếu đánh số từ 0 hoặc `3` nếu đánh số từ 1.

Ví dụ, xét dãy giá trị:

\[
12,\; 7,\; 7,\; 20.
\]

Nếu đánh số từ 0, phần tử đầu tiên là `a_0 = 12` và phần tử cuối là `a_3 = 20`. Nếu đánh số từ 1, ta viết `b_1 = 12` và `b_4 = 20`. Giá trị không đổi; nhãn dùng để truy cập thay đổi.

Chỉ số không phải là giá trị của phần tử. Một dãy có thể chứa giá trị trùng nhau, như hai số `7` ở ví dụ trên, nhưng hai lần xuất hiện đó vẫn có vị trí và chỉ số khác nhau. Ngược lại, cùng một giá trị có thể xuất hiện ở nhiều chỉ số.

## 2. Bộ có thứ tự và dãy

### Bộ có thứ tự

Một **bộ có thứ tự** (ordered tuple) là một danh sách hữu hạn các thành phần, trong đó vị trí của từng thành phần có ý nghĩa. Một bộ gồm n thành phần thường được viết:

\[
(x_1, x_2, \ldots, x_n).
\]

Hai bộ có thứ tự bằng nhau khi chúng có cùng số thành phần và các thành phần ở từng vị trí tương ứng bằng nhau:

\[
(x_1,\ldots,x_n)=(y_1,\ldots,y_n)
\quad\Longleftrightarrow\quad
x_i=y_i\;\text{ với mọi }i\in\{1,\ldots,n\}.
\]

Thứ tự và số lần xuất hiện đều được giữ lại. Chẳng hạn:

\[
(\text{đỏ},\text{xanh})\ne(\text{xanh},\text{đỏ}),
\qquad
(2,2,5)\ne(2,5).
\]

Điều này khác với tập hợp. Trong tập `{đỏ, xanh}`, thứ tự viết các phần tử không làm thay đổi tập; tập hợp cũng không ghi nhận một phần tử xuất hiện lặp lại bao nhiêu lần. Trong bộ có thứ tự, đổi chỗ hoặc thêm một thành phần có thể tạo ra bộ khác.

### Cặp có thứ tự và tích Descartes

Một cặp có thứ tự `(a,b)` ghi nhận thành phần thứ nhất và thành phần thứ hai. Với hai tập A và B, tích Descartes là:

\[
A\times B=\{(a,b)\mid a\in A,\;b\in B\}.
\]

Ví dụ, nếu `A = {1,2}` và `B = {x,y}`, thì:

\[
A\times B=\{(1,x),(1,y),(2,x),(2,y)\}.
\]

Nói chung, `A_1 × A_2 × ... × A_n` chứa các bộ `(x_1,...,x_n)` sao cho thành phần thứ i thuộc `A_i`. Nếu mọi thành phần đều lấy từ cùng một tập A, ký hiệu `A^n` thường được dùng cho tập tất cả các bộ có n thành phần lấy từ A.

### Dãy như một họ phần tử được đánh chỉ số

Một dãy có thể được mô tả chính xác bằng một hàm từ tập chỉ số đến tập giá trị. Với tập chỉ số I và tập giá trị A, ta viết:

\[
a:I\to A,\qquad i\mapsto a_i.
\]

Ký hiệu `(a_i)_{i\in I}` biểu diễn họ phần tử được đánh chỉ số. Khi `I` là một tập số nguyên liên tiếp hữu hạn, họ này là một dãy hữu hạn. Cách nhìn bằng hàm làm rõ rằng chỉ số xác định đầu vào, còn `a_i` là giá trị được gán cho chỉ số đó.

Với dãy có n phần tử (`n ≥ 1`), hai cách đánh số phổ biến là:

\[
\begin{aligned}
I_n^{(0)}&=\{0,1,\ldots,n-1\}, & (a_0,a_1,\ldots,a_{n-1}),\\
I_n^{(1)}&=\{1,2,\ldots,n\}, & (a_1,a_2,\ldots,a_n).
\end{aligned}
\]

Chỉ số có thể là những nhãn khác ngoài các số nguyên liên tiếp. Ví dụ, một họ dữ liệu có thể được đánh chỉ số bằng mã quốc gia hoặc tên thuộc tính. Tuy nhiên, khi nói về dãy theo vị trí, chỉ số nguyên liên tiếp là quy ước thường gặp nhất.

Nếu `n=0`, dãy là dãy rỗng và tập chỉ số là `∅`; khi đó không có phần tử đầu tiên hoặc cuối cùng. Quy ước này giúp mô tả thống nhất cả trường hợp danh sách không có phần tử.

Với dãy vô hạn, miền chỉ số cũng phải được nêu rõ. Có tài liệu dùng `\mathbb{N}` bắt đầu từ 1, có tài liệu dùng `\mathbb{N}` bao gồm 0. Để tránh mơ hồ, có thể ghi rõ `\mathbb{N}_0={0,1,2,...}` cho tập số tự nhiên có chứa 0.

## 3. Hai quy ước đánh số thường gặp

### Đánh số từ 0 (zero-based indexing)

Với dãy có n phần tử (`n ≥ 0`), chỉ số hợp lệ là:

\[
0\le i<n,\qquad i\in\mathbb{Z}.
\]

Khi `n ≥ 1`, phần tử đầu tiên có chỉ số 0 và phần tử cuối có chỉ số `n-1`. Nếu `n=0`, không có chỉ số hợp lệ. Quy ước này phổ biến trong nhiều ngôn ngữ lập trình và phù hợp với cách tính độ lệch so với địa chỉ bắt đầu của một vùng nhớ.

### Đánh số từ 1 (one-based indexing)

Với dãy có n phần tử (`n ≥ 0`), chỉ số hợp lệ là:

\[
1\le i\le n,\qquad i\in\mathbb{Z}.
\]

Khi `n ≥ 1`, phần tử đầu tiên có chỉ số 1 và phần tử cuối có chỉ số n. Nếu `n=0`, không có chỉ số hợp lệ. Cách đánh số này thường xuất hiện trong sách giáo khoa, công thức toán học và một số môi trường tính toán.

| Nội dung | Bắt đầu từ 0 | Bắt đầu từ 1 |
|---|---:|---:|
| Chỉ số đầu tiên | `0` | `1` |
| Chỉ số cuối cùng nếu `n ≥ 1` | `n-1` | `n` |
| Điều kiện chỉ số hợp lệ | `0 ≤ i < n` | `1 ≤ i ≤ n` |
| Phần tử đầu tiên | `a_0` | `a_1` |
| Phần tử cuối cùng | `a_{n-1}` | `a_n` |

Hai quy ước đều hợp lệ. Điều quan trọng là phải giữ nhất quán trong một biểu thức, thuật toán hoặc tài liệu. Không được lấy chỉ số cuối theo quy ước này nhưng lại dùng điều kiện dừng theo quy ước kia.

### Chuyển đổi giữa hai quy ước

Gọi `i_0` là chỉ số theo quy ước bắt đầu từ 0 và `i_1` là chỉ số của cùng phần tử theo quy ước bắt đầu từ 1. Khi đó:

\[
i_1=i_0+1,\qquad i_0=i_1-1.
\]

Ví dụ, phần tử ở chỉ số 4 theo quy ước từ 0 chính là phần tử ở chỉ số 5 theo quy ước từ 1. Khi đổi quy ước, cần đổi cả cận của miền chỉ số, không chỉ thay nhãn của một phần tử.

## 4. Khoảng chỉ số: cận đóng và cận mở

Một nguồn gây nhầm lẫn thường gặp là cách viết khoảng. Ký hiệu khoảng đóng `[l,r]` bao gồm cả hai đầu mút; khoảng nửa mở `[l,r)` bao gồm l nhưng không bao gồm r.

Khi nói về chỉ số nguyên, nên ghi rõ tập chỉ số để không nhầm khoảng số thực với tập số nguyên:

\[
\{i\in\mathbb{Z}\mid l\le i\le r\}
\quad\text{(đóng)},
\]

\[
\{i\in\mathbb{Z}\mid l\le i<r\}
\quad\text{(nửa mở)}.
\]

Với `l,r\in\mathbb{Z}` và `l ≤ r`, số nguyên trong khoảng đóng `[l,r]` là `r-l+1`. Số nguyên trong khoảng nửa mở `[l,r)` là `r-l`. Nếu `l=r`, khoảng nửa mở không chứa chỉ số nào; đây là cách biểu diễn gọn một đoạn rỗng.

Ví dụ, với dãy đánh số từ 0 có 8 phần tử, tập chỉ số là `{0,1,2,3,4,5,6,7}`. Khoảng chỉ số `[2,5)` chọn đúng các vị trí `2,3,4`, có độ dài `5-2=3`. Khoảng đóng `[2,5]` chọn các vị trí `2,3,4,5`, có độ dài `5-2+1=4`.

### Vì sao khoảng nửa mở hữu ích?

Khoảng nửa mở `[l,r)` có một số tính chất thuận tiện:

- Độ dài bằng hiệu hai cận: `r-l`.
- Với `l ≤ m ≤ r`, hai đoạn liên tiếp `[l,m)` và `[m,r)` ghép lại thành `[l,r)` mà không lặp hoặc bỏ sót mốc m.
- Đoạn rỗng được biểu diễn tự nhiên khi `l=r`.
- Khi dãy bắt đầu từ 0, toàn bộ dãy có thể biểu diễn bằng `[0,n)`.

Trong nhiều ngôn ngữ lập trình, phép lấy lát cắt (slice) dùng cận trái bao gồm và cận phải loại trừ. Cần đọc quy ước cụ thể của ngôn ngữ hoặc API trước khi dùng; không phải mọi hàm cắt dữ liệu đều có cùng quy tắc.

### Bảng chuyển đổi khoảng

Với cùng một nhóm phần tử liên tiếp:

| Cách biểu diễn | Khoảng chỉ số | Số phần tử |
|---|---|---:|
| Từ 0, nửa mở | `[l_0,r_0)` | `r_0-l_0` |
| Từ 0, đóng | `[l_0,r_0]` | `r_0-l_0+1` |
| Từ 1, đóng | `[l_1,r_1]` | `r_1-l_1+1` |

Một đoạn từ 0 dạng `[l_0,r_0)` tương ứng với đoạn từ 1 dạng `[l_0+1,r_0]`. Chẳng hạn `[2,5)` theo chỉ số từ 0 tương ứng `[3,5]` theo chỉ số từ 1; cả hai đều chọn ba phần tử tương ứng.

## 5. Chỉ số trong mảng và ma trận

### Mảng một chiều

Mảng một chiều có thể được xem như một dãy hữu hạn. Nếu mảng có n phần tử và dùng chỉ số từ 0, biểu thức `A[i]` chỉ hợp lệ khi `i` là số nguyên thỏa `0 ≤ i < n`. Với quy ước từ 1, điều kiện là `1 ≤ i ≤ n`.

Ví dụ, với `A = [12, 7, 7, 20]` theo chỉ số từ 0:

| Biểu thức | Kết quả |
|---|---:|
| `A[0]` | `12` |
| `A[1]` | `7` |
| `A[3]` | `20` |
| `A[4]` | Không hợp lệ vì ngoài miền chỉ số |

Việc truy cập `A[4]` không có nghĩa là lấy một giá trị mặc định. Trong mô hình mảng có kích thước cố định, đây là truy cập ngoài biên; cách chương trình phản ứng phụ thuộc ngôn ngữ và môi trường thực thi.

### Ma trận hai chiều

Ma trận có m hàng và n cột có thể viết `A=(a_{i,j})`. Chỉ số thứ nhất xác định hàng; chỉ số thứ hai xác định cột. Nếu đánh số từ 1:

\[
1\le i\le m,\qquad 1\le j\le n.
\]

Nếu đánh số từ 0:

\[
0\le i<m,\qquad 0\le j<n.
\]

Ví dụ, ma trận:

\[
A=\begin{bmatrix}
4&8&2\\
6&1&9
\end{bmatrix}
\]

có 2 hàng và 3 cột. Theo quy ước toán học từ 1, `a_{2,3}=9`; theo quy ước từ 0, phần tử tương ứng được truy cập bằng `A[1,2]` trong cách viết kiểu mảng.

Với cấu trúc nhiều chiều hơn, chỉ số là một bộ có thứ tự. Ví dụ `T[i,j,k]` dùng ba tọa độ để xác định một phần tử trong mảng ba chiều. Đổi vị trí các chỉ số có thể dẫn đến một phần tử khác, cũng như đổi hàng và cột làm thay đổi tọa độ của phần tử trong ma trận.

## 6. Áp dụng trong thuật toán và mã nguồn

Quy ước chỉ số ảnh hưởng trực tiếp đến điều kiện vòng lặp, phép chia đoạn và việc kiểm tra biên. Hãy xác định số phần tử và miền chỉ số trước khi viết vòng lặp.

### Cùng một thao tác theo hai cách đánh số

Giả sử cần duyệt qua mọi phần tử của dãy có n phần tử.

```text
// Quy ước bắt đầu từ 0
for i = 0; i < n; i = i + 1:
    process(a[i])

// Quy ước bắt đầu từ 1
for i = 1; i <= n; i = i + 1:
    process(a[i])
```

Đoạn thứ hai chỉ đúng với một cấu trúc truy cập được đánh số từ 1. Nếu ngôn ngữ lập trình dùng mảng từ 0, biểu thức `a[n]` sẽ nằm ngoài miền hợp lệ khi mảng có n phần tử.

Trong Python, ví dụ sau minh họa cách dùng chỉ số từ 0 và lát cắt nửa mở:

```python
values = [12, 7, 7, 20]

first = values[0]       # 12
last = values[len(values) - 1]  # 20
middle = values[1:3]    # [7, 7], lấy chỉ số 1 và 2
```

Python còn hỗ trợ chỉ số âm như `values[-1]` để truy cập từ cuối dãy. Đây là quy ước bổ sung của ngôn ngữ; trong mô hình toán học cơ bản của một dãy đánh số từ 0, miền chỉ số vẫn là `{0,...,n-1}` trừ khi ta định nghĩa một cách đánh nhãn khác.

### Lỗi lệch một vị trí (off-by-one)

Lỗi lệch một vị trí xảy ra khi điều kiện hoặc cận vòng lặp làm xử lý thiếu một phần tử hoặc truy cập thừa một phần tử. Ví dụ, với mảng có n phần tử đánh số từ 0, điều kiện `i ≤ n` cho phép cả chỉ số n, trong khi chỉ số cuối hợp lệ là `n-1`. Điều kiện đúng để duyệt toàn bộ mảng là `i < n`.

Một số câu hỏi giúp kiểm tra thuật toán:

1. Dãy có bao nhiêu phần tử? Nếu không có phần tử nào thì miền chỉ số là gì?
2. Chỉ số đầu tiên và cuối cùng là bao nhiêu theo quy ước đã chọn?
3. Cận phải của đoạn là đóng hay mở?
4. Khi chia một đoạn thành hai đoạn con, hai đoạn có bị trùng hoặc bỏ sót phần tử ở ranh giới không?
5. Mọi lần truy cập đều nằm trong miền chỉ số hợp lệ chứ?

### Ví dụ chia một dãy thành hai nửa

Với dãy đánh số từ 0 có n phần tử, chọn điểm giữa `m` sao cho `0 ≤ m ≤ n`. Ta có thể chia dãy thành hai đoạn:

\[
[0,m)\qquad\text{và}\qquad[m,n).
\]

Đoạn thứ nhất chứa các chỉ số từ 0 đến `m-1`; đoạn thứ hai chứa các chỉ số từ m đến `n-1`. Hai đoạn không giao nhau và hợp của chúng là toàn bộ `[0,n)`. Số phần tử lần lượt là m và `n-m`, tổng cộng đúng n phần tử. Lập luận này cũng đúng khi một trong hai đoạn rỗng, chẳng hạn `m=0` hoặc `m=n`.

## 7. Quy trình đọc và kiểm tra một biểu thức có chỉ số

Khi gặp biểu thức như `a_{i+1}`, `A[i,j]` hoặc `(x_1,...,x_n)`, hãy đọc theo thứ tự:

1. **Xác định cấu trúc:** đây là dãy, bộ có thứ tự, mảng hay ma trận?
2. **Xác định vai trò của chỉ số:** chỉ số là vị trí, hàng, cột hay nhãn thuộc một tập chỉ số tổng quát?
3. **Xác định miền chỉ số:** những giá trị nào được phép? Có bắt đầu từ 0 hay 1?
4. **Xác định quy ước cận:** khoảng đóng, nửa mở hay một quy ước riêng của API?
5. **Kiểm tra số phần tử:** tính độ dài từ cận và đối chiếu với kích thước đã khai báo.
6. **Thử trường hợp biên:** cấu trúc rỗng, một phần tử, phần tử đầu và phần tử cuối.

| Dấu hiệu trong ký hiệu | Cách diễn giải cần kiểm tra |
|---|---|
| `a_i` | Giá trị tại chỉ số i trong một họ hoặc dãy |
| `(a_1,...,a_n)` | Bộ có thứ tự gồm n thành phần |
| `A × B` | Tập các cặp có thứ tự với thành phần đầu thuộc A, thành phần sau thuộc B |
| `A[i]` | Phần tử tại chỉ số i theo quy ước của cấu trúc hoặc ngôn ngữ |
| `a_{i,j}` | Thành phần có tọa độ (i,j), thường là hàng và cột |
| `[l,r)` | Các giá trị từ l đến trước r; nếu xét chỉ số thì cần giới hạn thêm vào số nguyên |

## 8. Bài tập tự kiểm tra

**Bài 1 – Phân biệt bộ và tập hợp.** Cho hai biểu thức `(3,5)` và `(5,3)`. Chúng có bằng nhau không? So sánh với `{3,5}` và giải thích thông tin nào được giữ lại trong mỗi cách biểu diễn.

**Bài 2 – Miền chỉ số.** Một dãy có 6 phần tử. Hãy viết tập chỉ số hợp lệ theo quy ước từ 0 và từ 1; chỉ ra chỉ số của phần tử cuối trong từng quy ước.

**Bài 3 – Đổi quy ước.** Phần tử có chỉ số 4 theo quy ước từ 0 tương ứng với chỉ số nào theo quy ước từ 1? Viết công thức tổng quát chuyển đổi hai chiều.

**Bài 4 – Độ dài đoạn.** Đoạn chỉ số nguyên `[2,7)` có bao nhiêu phần tử? Liệt kê các chỉ số. Nếu đổi sang đoạn đóng theo quy ước từ 1 để chỉ đúng các phần tử đó, hai cận là gì?

**Bài 5 – Ma trận.** Ma trận có 3 hàng và 4 cột. Viết miền chỉ số hợp lệ cho hàng và cột theo cả hai quy ước bắt đầu từ 0 và bắt đầu từ 1.

**Bài 6 – Tìm lỗi biên.** Một mảng có n phần tử và được đánh số từ 0. Vòng lặp `for i = 0; i <= n; i = i + 1` có điểm sai ở đâu? Hãy sửa điều kiện và giải thích vì sao.

**Bài tập tổng hợp:** Một danh sách có 10 bản ghi, được đánh số từ 0. Bạn cần xử lý 4 bản ghi bắt đầu tại chỉ số 3. Hãy viết khoảng nửa mở biểu diễn các bản ghi cần xử lý, liệt kê các chỉ số, xác định chỉ số cuối cùng và chuyển khoảng đó sang quy ước từ 1 với hai cận đóng. Sau đó giải thích vì sao dùng cận phải mở giúp xác định số phần tử bằng phép trừ hai cận.

Khi hoàn thành, bạn nên có thể nhìn vào một bộ có thứ tự hoặc biểu thức chỉ số và xác định ngay thành phần nào đang được chọn, miền chỉ số nào hợp lệ, và quy ước đánh số nào đang được sử dụng. Đây là nền tảng để đọc các công thức về dãy, ma trận và thuật toán mà không nhầm vị trí với giá trị hoặc bỏ sót phần tử ở biên.
