# Khai triển liên tiếp và xác định số mức

Khai triển liên tiếp (*repeated expansion* hoặc *unrolling*) là cách giải hệ thức truy hồi bằng cách thay một lời gọi đệ quy bằng biểu thức của nó, rồi tiếp tục thay thế cho đến khi chạm điều kiện cơ sở. Cách làm này biến một công thức đệ quy thành tổng các chi phí ở từng bước hoặc từng mức. Muốn tìm được nghiệm, ta cần xác định chính xác sau bao nhiêu lần khai triển thì kích thước bài toán đủ nhỏ để dừng.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, hệ thức truy hồi dùng để mô tả thời gian chạy của thuật toán đệ quy và chia để trị. Bài học này tập trung vào hai thao tác cốt lõi: khai triển truy hồi qua nhiều bước và giải điều kiện dừng để tìm số mức. Sau đó, ta cộng chi phí ở các mức để xác định tốc độ tăng trưởng.

## 1. Ý tưởng khai triển liên tiếp

Xét hệ thức đơn giản:

\[
T(n)=T(n-1)+c,\qquad n>0,
\]

với điều kiện cơ sở `T(0)=d` và `c,d` là các hằng số. Thay công thức cho `T(n-1)`:

\[
\begin{aligned}
T(n)&=T(n-1)+c\\
&=T(n-2)+2c\\
&=T(n-3)+3c\\
&=\cdots\\
&=T(n-k)+kc.
\end{aligned}
\]

Sau `k` lần khai triển, ta có biểu thức tổng quát `T(n)=T(n-k)+kc`. Để kết thúc, cần chọn `k` sao cho chỉ số `n-k` đạt điều kiện cơ sở `0`. Khi đó `k=n`, nên:

\[
T(n)=T(0)+nc=d+nc=\Theta(n)
\]

nếu `c>0`.

Khai triển liên tiếp luôn có ba phần cần theo dõi:

1. **Phần truy hồi còn lại:** Ví dụ `T(n-k)` sau `k` bước.
2. **Chi phí đã tích lũy:** Ví dụ `kc` hoặc tổng nhiều số hạng.
3. **Điều kiện dừng:** Giá trị `k` làm đối số của truy hồi đi vào miền cơ sở.

Nếu chỉ khai triển vài bước mà không tìm được `k`, ta chưa biết tổng có bao nhiêu số hạng và chưa thể kết luận độ phức tạp.

## 2. Xác định số mức khi kích thước giảm theo một lượng cố định

Nếu mỗi lời gọi làm kích thước giảm một lượng cố định `c>0`, ta có dạng:

\[
n_k=n-kc.
\]

Giả sử dừng khi `n_k≤n₀`, với `n₀` là ngưỡng cơ sở cố định. Điều kiện dừng là:

\[
n-kc\le n_0.
\]

Giải bất đẳng thức theo `k`:

\[
k\ge\frac{n-n_0}{c}.
\]

Số bước nhỏ nhất là:

\[
k=\left\lceil\frac{n-n_0}{c}\right\rceil.
\]

Với `c` và `n₀` cố định, số mức là `Θ(n)`. Đây là kiểu truy hồi giảm tuyến tính.

### 2.1. Ví dụ: truy hồi giảm một đơn vị

Xét:

\[
T(n)=T(n-1)+n,\qquad T(0)=d.
\]

Khai triển:

\[
\begin{aligned}
T(n)&=T(n-1)+n\\
&=T(n-2)+(n-1)+n\\
&=T(n-3)+(n-2)+(n-1)+n\\
&=\cdots\\
&=T(0)+\sum_{i=1}^{n}i.
\end{aligned}
\]

Do đó:

\[
T(n)=d+\frac{n(n+1)}2=\Theta(n^2).
\]

Ở đây có `n` mức khai triển, nhưng chi phí mỗi mức không phải hằng số: nó lần lượt là `n`, `n-1`, ..., `1`. Số mức tuyến tính kết hợp với chi phí giảm dần tạo ra tổng bậc hai.

### 2.2. Ví dụ: mỗi bước chỉ thêm chi phí hằng

Với:

\[
T(n)=T(n-1)+c,\qquad T(0)=d,
\]

ta có `n` mức và mỗi mức thêm `c`. Vì vậy:

\[
T(n)=d+\underbrace{c+c+\cdots+c}_{n\text{ số hạng}}
=d+cn=\Theta(n).
\]

Hai truy hồi đều có số mức `Θ(n)`, nhưng nghiệm khác nhau vì chi phí ở mỗi mức khác nhau. Khi giải truy hồi, phải tính cả số mức lẫn chi phí tích lũy.

## 3. Xác định số mức khi kích thước giảm theo tỷ lệ

Nhiều thuật toán chia để trị giảm kích thước bài toán theo một tỷ lệ cố định. Giả sử mỗi lần gọi, kích thước được nhân với `1/b`, trong đó `b>1` là hằng số:

\[
n_k=\frac{n}{b^k}.
\]

Thuật toán dừng khi:

\[
\frac{n}{b^k}\le n_0.
\]

Nhân hai vế với `b^k` và lấy logarit cơ số `b`:

\[
k\ge\log_b\frac{n}{n_0}.
\]

Do đó số bước nhỏ nhất là:

\[
k=\left\lceil\log_b\frac{n}{n_0}\right\rceil.
\]

Với `b` và `n₀` cố định, số mức là `Θ(log n)`. Đây là lý do việc giảm một nửa kích thước thường dẫn đến độ sâu đệ quy logarit.

Để công thức `n/b^k` được viết chính xác, có thể giả sử kích thước chia hết qua các mức, chẳng hạn `n` là lũy thừa của `b` và ngưỡng cơ sở là `1`. Với kích thước nguyên bất kỳ, phép chia thường có `floor` hoặc `ceil`; số mức vẫn có bậc `Θ(log n)`.

### 3.1. Ví dụ: tìm kiếm nhị phân

Trong tìm kiếm nhị phân, sau mỗi bước, phạm vi cần tìm giảm còn khoảng một nửa. Nếu kích thước ban đầu là `n`, sau `k` bước kích thước còn nhiều nhất khoảng:

\[
n_k\le\frac{n}{2^k}.
\]

Điều kiện dừng là phạm vi có kích thước không quá `1`:

\[
\frac{n}{2^k}\le1
\quad\Longrightarrow\quad
k\ge\log_2 n.
\]

Vì vậy số bước là `Θ(log n)`. Nếu mỗi bước thực hiện một số phép so sánh và tính chỉ số có chi phí `Θ(1)`, ta có:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1)=\Theta(\log n).
\]

Phần `floor` xử lý kích thước nguyên không làm thay đổi bậc tiệm cận. Tuy nhiên, khi cần công thức chính xác cho mọi `n`, phải theo dõi phép làm tròn và điều kiện cơ sở cụ thể.

### 3.2. Công thức tổng quát cho tỷ lệ giảm

Nếu kích thước mỗi bước là `αn`, với `0<α<1`, ta có:

\[
n_k=\alpha^k n.
\]

Dừng khi `α^k n≤n₀`. Vì `ln α<0`, giải bất đẳng thức cho `k` cho ta:

\[
k\ge\frac{\ln(n/n_0)}{\ln(1/\alpha)}.
\]

Mẫu số là hằng số dương, nên `k=Θ(log n)`. Việc giảm còn `1/2`, `1/3` hoặc `3/4` đều cho số mức logarit nếu tỷ lệ giảm là hằng số.

## 4. Truy hồi một nhánh và tổng chi phí qua các mức

Xét truy hồi tổng quát:

\[
T(n)=T(n/b)+f(n),\qquad T(n_0)=\Theta(1),
\]

với `b>1` cố định. Sau `k` lần khai triển:

\[
T(n)=T(n/b^k)+\sum_{i=0}^{k-1}f(n/b^i).
\]

Khi `k≈log_b(n/n₀)`, đối số của truy hồi còn lại chạm cơ sở. Vì vậy:

\[
T(n)=\Theta(1)+\sum_{i=0}^{k-1}f(n/b^i).
\]

Ta đã chuyển bài toán giải truy hồi thành bài toán tính tổng chi phí ở các mức. Một số trường hợp thường gặp:

| Chi phí mỗi mức `f(m)` | Tổng qua các mức | Bậc của `T(n)` |
|---|---|---|
| `Θ(1)` | Có `Θ(log n)` số hạng hằng | `Θ(log n)` |
| `Θ(m)` | `n+n/b+n/b²+...` | `Θ(n)` |
| `Θ(m²)` | `n²+n²/b²+n²/b⁴+...` | `Θ(n²)` |
| `Θ(log m)` | Tổng logarit giảm dần theo mức | `Θ((log n)²)` |

Ở dòng cuối, với `m=n/b^i`, ta có `log m=log n-i log b`. Cộng trên khoảng `Θ(log n)` mức tạo ra tổng của một cấp số cộng có `Θ(log n)` số hạng, nên tổng là `Θ((log n)^2)`.

### 4.1. Tổng hình học giảm dần

Với `r` là hằng số và `0<r<1`:

\[
1+r+r^2+\cdots+r^k
=\frac{1-r^{k+1}}{1-r}=\Theta(1).
\]

Do đó:

\[
n+\frac nb+\frac n{b^2}+\cdots
=n\left(1+\frac1b+\frac1{b^2}+\cdots\right)
=\Theta(n).
\]

Đây là lý do truy hồi `T(n)=T(n/b)+cn` có nghiệm `Θ(n)`, dù có `Θ(log n)` mức. Chi phí mức đầu lớn nhất và tổng các mức sau bị chặn bởi một bội hằng số của `n`.

### 4.2. Tổng hình học với chi phí bình phương

Với `f(m)=m²`:

\[
T(n)=\Theta(1)+n^2+\frac{n^2}{b^2}+\frac{n^2}{b^4}+\cdots.
\]

Tổng trong ngoặc là cấp số nhân có công bội `1/b²<1`, nên:

\[
T(n)=\Theta(n^2).
\]

Chi phí ở mức đầu đã có bậc `n²`, còn toàn bộ các mức sau chỉ cộng thêm một hệ số hằng.

## 5. Truy hồi có nhiều bài toán con

Khi một lời gọi tạo ra nhiều lời gọi con, khai triển phải tính cả số nhánh. Xét:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó `a≥1` là số nguyên cố định biểu thị số bài toán con, còn `b>1` là hằng số chia kích thước. Sau `k` mức:

\[
T(n)=a^kT(n/b^k)
+\sum_{i=0}^{k-1}a^i f(n/b^i).
\]

Số bài toán con ở mức `i` là `a^i`; kích thước mỗi bài toán ở mức đó là `n/b^i`. Vì vậy, tổng chi phí của một mức là số lời gọi nhân với chi phí ngoài đệ quy của một lời gọi.

Điều kiện dừng `n/b^k≤n₀` vẫn cho `k=Θ(log_b n)`. Số lá là:

\[
a^k=\Theta\left(n^{\log_b a}\right).
\]

Số mức và số lá là hai đại lượng khác nhau: số mức là `Θ(log n)`, còn số lá có thể là đa thức `Θ(n^{log_b a})`.

### 5.1. Ví dụ: `T(n)=2T(n/2)+1`

Ở mức `i` có `2^i` lời gọi, mỗi lời gọi thêm chi phí hằng `1`. Số mức là `log₂ n`, và tổng chi phí ngoài lời gọi ở các mức là:

\[
1+2+4+\cdots+2^{\log_2 n-1}=n-1.
\]

Ở mức lá có `n` bài toán cơ sở. Nếu mỗi lá tốn chi phí hằng dương, tổng chi phí lá là `Θ(n)`. Do đó:

\[
T(n)=\Theta(n).
\]

### 5.2. Ví dụ: `T(n)=2T(n/2)+n`

Ở mức `i` có `2^i` bài toán kích thước `n/2^i`. Mỗi bài toán thực hiện chi phí ngoài đệ quy tỷ lệ với kích thước của nó, nên tổng chi phí mức đó là:

\[
2^i\cdot c\frac{n}{2^i}=cn.
\]

Mỗi mức tốn `Θ(n)` và có `Θ(log n)` mức trước lá. Chi phí lá cũng có tổng `Θ(n)`. Vì vậy:

\[
T(n)=\Theta(n\log n).
\]

Đây là cách khai triển cây đệ quy để giải truy hồi của Merge Sort.

### 5.3. Tổng quát khi chi phí mỗi lời gọi là lũy thừa

Nếu `f(n)=Θ(n^d)` với `d≥0`, tổng chi phí ngoài đệ quy ở mức `i` là:

\[
a^i\left(\frac{n}{b^i}\right)^d
=n^d\left(\frac{a}{b^d}\right)^i.
\]

Do đó, ta cần xét công bội `r=a/b^d`:

| Điều kiện | Tổng chi phí các mức | Nghiệm tổng thể |
|---|---|---|
| `a < b^d` | Giảm theo cấp số nhân, bị chặn bởi `Θ(n^d)` | `Θ(n^d)` |
| `a = b^d` | Mỗi mức có chi phí `Θ(n^d)`, có `Θ(log n)` mức | `Θ(n^d log n)` |
| `a > b^d` | Tăng theo cấp số nhân về các mức sâu; lá cùng bậc | `Θ(n^{log_b a})` |

Bảng này giả sử các bài toán con có kích thước cân bằng theo `n/b`, chi phí cơ sở dương và `f(n)=Θ(n^d)` trên miền đang xét. Đây là một trường hợp quan trọng của phân tích cây đệ quy và định lý Master.

## 6. Xác định số mức khi kích thước giảm theo căn bậc hai

Không phải phép giảm nào cũng tạo ra `Θ(log n)` mức. Xét truy hồi:

\[
T(n)=T(\sqrt n)+1,
\]

với điều kiện dừng khi kích thước không vượt quá một hằng số lớn hơn `1`, chẳng hạn `n≤2`.

Sau `k` lần khai triển, kích thước còn:

\[
n_k=n^{1/2^k}.
\]

Điều kiện dừng là:

\[
n^{1/2^k}\le2.
\]

Lấy logarit tự nhiên:

\[
\frac{\ln n}{2^k}\le\ln2
\quad\Longrightarrow\quad
2^k\ge\frac{\ln n}{\ln2}.
\]

Lấy logarit cơ số `2` lần nữa:

\[
k\ge\log_2\log_2 n.
\]

Vì vậy số mức là `Θ(log log n)`. Mỗi mức thêm chi phí hằng số nên:

\[
T(n)=\Theta(\log\log n).
\]

Ví dụ này nhấn mạnh rằng phải giải điều kiện dừng từ công thức kích thước sau `k` bước, thay vì mặc định mọi thuật toán đệ quy đều có độ sâu `log n`.

## 7. Truy hồi có kích thước con không bằng nhau

Một lời gọi có thể tạo các bài toán con kích thước khác nhau. Ví dụ:

\[
T(n)=T(n/3)+T(2n/3)+cn.
\]

Ta bỏ qua phép làm tròn để tập trung vào cách phân tích; với các kích thước nguyên dùng `floor` và `ceil` phù hợp, kết quả tiệm cận không đổi.

Không thể mô tả mọi nhánh bằng cùng một kích thước `n/b`. Ta có thể phân tích cây đệ quy:

- Nhánh lớn nhất giảm từ `n` xuống `2n/3`, rồi xuống `(2/3)^2n`, ...
- Độ sâu lớn nhất là `Θ(log n)` vì cần `Θ(log n)` lần nhân với `2/3` để xuống kích thước hằng số.
- Ở mỗi mức, tổng kích thước các bài toán con không vượt quá tổng kích thước của cha; với truy hồi này, tổng kích thước hai con bằng `n`.
- Vì chi phí ngoài đệ quy tỷ lệ với kích thước, tổng chi phí của một mức là `O(n)`.

Có `O(log n)` mức và chi phí mỗi mức không vượt quá `O(n)`, nên tổng chi phí các nút trong là `O(n log n)`. Nếu các bài toán con không rỗng và các lá phân hoạch đầu vào, số lá là `O(n)` vì mỗi lá chứa ít nhất một phần tử. Chi phí cơ sở mỗi lá là `O(1)`, nên tổng chi phí lá là `O(n)`. Để có cận dưới, xét các mức `k<log_3(n/n_0)`: ngay cả khi đi theo nhánh nhỏ nhất, kích thước một nút ở mức `k` vẫn lớn hơn `n/3^k>n_0`. Vì vậy, trong `Θ(log n)` mức đầu này chưa có nút nào chạm cơ sở. Các bài toán ở mỗi mức phân hoạch toàn bộ kích thước `n`, nên tổng chi phí tuyến tính ở mức đó là `cn=Θ(n)`. Cộng `Θ(n)` trên `Θ(log n)` mức cho cận dưới `Ω(n log n)`. Do đó:

\[
T(n)=\Theta(n\log n).
\]

Với cây không cân bằng hơn, không nên chỉ lấy độ sâu nhân với chi phí gốc; cần đánh giá tổng kích thước và chi phí thực tế ở từng mức.

## 8. Cách tính số mức cho các dạng giảm thường gặp

| Kích thước sau `k` bước | Điều kiện dừng | Số mức điển hình |
|---|---|---|
| `n-kc` | `n-kc≤n₀` | `Θ(n)` nếu `c,n₀` cố định |
| `n/b^k` | `n/b^k≤n₀` | `Θ(log n)` nếu `b>1` cố định |
| `α^k n` | `α^k n≤n₀`, `0<α<1` | `Θ(log n)` |
| `n^{1/2^k}` | `n^{1/2^k}≤n₀`, `n₀>1` cố định | `Θ(log log n)` |
| `log^{(k)} n` | Logarit lặp đến ngưỡng hằng | `Θ(log* n)` |

Ở dòng cuối, `log^{(k)} n` biểu thị lấy logarit lặp `k` lần, không phải lũy thừa của logarit. Số lần lấy logarit cần thiết để xuống một hằng số là hàm logarit lặp, thường ký hiệu `log* n` trong một số ngữ cảnh. Đây là tốc độ tăng rất chậm và xuất hiện trong một số thuật toán và cấu trúc dữ liệu chuyên biệt.

## 9. Các tổng thường gặp sau khi khai triển

Sau khi tìm được số mức, ta thường gặp một trong các dạng tổng sau:

| Dạng tổng | Kết quả | Khi xuất hiện |
|---|---|---|
| `1+1+...+1` có `k` số hạng | `Θ(k)` | Mỗi mức thêm chi phí hằng |
| `1+2+...+k` | `Θ(k²)` | Chi phí mức tăng tuyến tính |
| `1+r+r²+...+r^k`, `0<r<1` | `Θ(1)` | Chi phí giảm theo cấp số nhân |
| `1+2+4+...+2^k` | `Θ(2^k)` | Số lời gọi tăng gấp đôi mỗi mức |
| `n+n/b+n/b²+...` | `Θ(n)` | Một nhánh, kích thước giảm theo tỷ lệ |
| `n+n+...+n` có `Θ(log n)` số hạng | `Θ(n log n)` | Mỗi mức của cây có tổng chi phí tuyến tính |

Việc nhận dạng đúng dạng tổng giúp tránh cộng nhầm chi phí theo số mức hoặc nhầm chi phí một nút với chi phí toàn mức.

## 10. Quy trình giải bằng khai triển liên tiếp

Khi gặp một hệ thức truy hồi, hãy thực hiện theo thứ tự:

1. **Xác định miền và cơ sở:** Ghi rõ truy hồi áp dụng khi nào và dừng ở kích thước nào.
2. **Khai triển vài bước:** Thay `T(n)` bằng biểu thức có `T` ở kích thước nhỏ hơn để nhận ra quy luật.
3. **Viết sau `k` bước:** Không dừng ở ví dụ vài bước; tìm công thức tổng quát theo `k`.
4. **Giải điều kiện dừng:** Đặt kích thước còn lại không vượt ngưỡng cơ sở và giải bất đẳng thức theo `k`.
5. **Thay `k` vào biểu thức:** Xác định số lời gọi, chi phí tích lũy và chi phí tại lá.
6. **Tính tổng:** Nhận diện tổng số học, tổng hình học hoặc tổng có nhiều nhánh.
7. **Rút gọn tiệm cận:** Xác định số hạng chi phối và chứng minh cận cần thiết.
8. **Kiểm tra giả định:** Xem có dùng `n` là lũy thừa của `b`, bỏ `floor/ceil`, hoặc giả định chi phí cơ sở dương không.

## 11. Những lỗi thường gặp

- **Không giải điều kiện dừng:** Biết số hạng sau mỗi lần khai triển nhưng không biết cần bao nhiêu mức.
- **Nhầm giảm một đơn vị với giảm một tỷ lệ:** `n-k` cho số mức tuyến tính, còn `n/b^k` cho số mức logarit.
- **Quên chi phí từng mức:** Số mức `Θ(log n)` không có nghĩa tổng thời gian luôn là `Θ(log n)`.
- **Nhầm số mức với số nút:** Cây có thể có độ sâu `Θ(log n)` nhưng số lá là `Θ(n)` hoặc lớn hơn.
- **Không nhân số lời gọi với chi phí mỗi lời gọi:** Với nhiều nhánh, phải tính toàn bộ chi phí ở một mức.
- **Cộng tổng hình học sai chiều:** Công bội nhỏ hơn `1` thường bị mức đầu chi phối; công bội lớn hơn `1` thường bị mức cuối chi phối.
- **Bỏ qua điều kiện cơ sở:** Chi phí lá có thể đóng góp một số hạng quan trọng.
- **Dùng công thức chia đều cho bài toán con không đều:** Cần xét kích thước từng nhánh và tổng chi phí từng mức.
- **Coi `floor` và `ceil` luôn có thể bỏ trong mọi phép tính:** Chúng thường không đổi bậc tiệm cận nhưng có thể ảnh hưởng công thức chính xác và điều kiện dừng.
- **Dùng độ sâu nhân chi phí gốc cho mọi cây:** Chỉ hợp lệ khi đã chứng minh cận chi phí mỗi mức phù hợp.

## 12. Kết luận

Khai triển liên tiếp biến một hệ thức truy hồi thành biểu thức sau `k` bước, trong đó có phần truy hồi còn lại và tổng chi phí đã tích lũy. Số mức được xác định bằng cách giải điều kiện để kích thước sau `k` lần giảm đi vào miền cơ sở. Giảm một lượng cố định thường tạo `Θ(n)` mức; giảm theo một tỷ lệ cố định tạo `Θ(log n)` mức; giảm theo căn bậc hai có thể chỉ tạo `Θ(log log n)` mức.

Sau khi tìm số mức, cần tính chi phí của từng mức và cộng lại. Với một nhánh, tổng thường là tổng các chi phí theo kích thước giảm dần; với nhiều nhánh, phải tính số lời gọi ở mỗi mức và chi phí mỗi lời gọi. Phân biệt số mức, số nút và tổng công việc là điều kiện để giải truy hồi chính xác và suy ra đúng độ phức tạp của thuật toán.
