# FPTAS và yêu cầu đa thức theo cả kích thước đầu vào lẫn 1/ε

Một thuật toán xấp xỉ có thể tạo lời giải gần tối ưu nhưng vẫn mất quá nhiều thời gian khi đầu vào lớn hoặc khi yêu cầu độ chính xác cao. Lược đồ xấp xỉ thời gian đa thức hoàn toàn (Fully Polynomial-Time Approximation Scheme, FPTAS) đặt ra hai yêu cầu cùng lúc: chất lượng lời giải được điều khiển bởi tham số \(\varepsilon\), và thời gian chạy là đa thức theo cả kích thước đầu vào lẫn \(1/\varepsilon\).

Với bài toán tối thiểu hóa, một FPTAS thường tạo lời giải có chi phí không vượt quá \((1+\varepsilon)OPT\). Với bài toán tối đa hóa, nó thường tạo lợi ích ít nhất \((1-\varepsilon)OPT\), trong miền mà giá trị tối ưu dương và các điều kiện của tỉ số xấp xỉ được thỏa mãn. Khi \(\varepsilon\) giảm, lời giải chính xác hơn nhưng thời gian chạy tăng theo một đa thức của \(1/\varepsilon\).

Điểm phân biệt quan trọng nằm ở cách đo kích thước đầu vào. Một số thuật toán có thời gian đa thức theo giá trị số như dung lượng hoặc tổng lợi nhuận, nhưng các giá trị này có thể rất lớn dù chỉ cần ít bit để biểu diễn. Đó là thời gian giả đa thức, chưa đủ để gọi là FPTAS. Một FPTAS phải kiểm soát kích thước bảng quy hoạch động hoặc số trạng thái sau chuẩn hóa bằng một đa thức theo số bit đầu vào và \(1/\varepsilon\).

Bài học này định nghĩa FPTAS, so sánh với PTAS và thuật toán giả đa thức, giải thích vai trò của mã hóa nhị phân, rồi xây dựng một FPTAS cho bài toán ba lô 0/1 bằng cách làm tròn lợi nhuận. Ta sẽ chứng minh cả bảo đảm xấp xỉ lẫn giới hạn thời gian chạy, sau đó xem xét điều kiện áp dụng, đánh đổi thực tế và các giới hạn lý thuyết.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phát biểu định nghĩa FPTAS cho bài toán tối thiểu hóa và tối đa hóa.
- Giải thích yêu cầu thời gian đa thức theo cả kích thước đầu vào và \(1/\varepsilon\).
- Phân biệt FPTAS, PTAS và thuật toán giả đa thức.
- Giải thích vì sao độ dài biểu diễn nhị phân khác với giá trị số được biểu diễn.
- Nhận diện một thuật toán có thời gian đa thức theo số lượng dữ liệu nhưng chưa chắc đa thức theo độ dài mã hóa.
- Mô tả quy trình chuẩn hóa hoặc làm tròn để giảm miền giá trị của quy hoạch động.
- Xây dựng FPTAS cho bài toán ba lô 0/1 bằng cách làm tròn lợi nhuận.
- Chứng minh sai số lợi nhuận không vượt quá \(\varepsilon OPT\).
- Phân tích thời gian và bộ nhớ theo \(n\) và \(1/\varepsilon\).
- Chọn tham số \(\varepsilon\) dựa trên ngân sách thời gian và yêu cầu chất lượng.
- Nhận biết khi nào một bài toán không có FPTAS trừ khi \(P=NP\), trong các điều kiện chuẩn.

## 2. FPTAS là gì?

### 2.1. Lược đồ xấp xỉ

Một lược đồ xấp xỉ (approximation scheme) là một họ thuật toán nhận thêm tham số chính xác \(\varepsilon>0\). Tham số này điều khiển mức sai lệch được cho phép so với nghiệm tối ưu.

Với bài toán tối thiểu hóa, một lược đồ thường bảo đảm:

\[
A_\varepsilon(I)\le(1+\varepsilon)OPT(I).
\]

Với bài toán tối đa hóa, một dạng bảo đảm phổ biến là:

\[
A_\varepsilon(I)\ge(1-\varepsilon)OPT(I),
\]

với \(0<\varepsilon<1\) và \(OPT(I)>0\).

Khi \(\varepsilon\) nhỏ, hệ số gần 1 hơn nên lời giải tốt hơn. Khi \(\varepsilon\) lớn, thuật toán có thể chạy nhanh hơn nhưng được phép trả về lời giải kém chính xác hơn.

### 2.2. Định nghĩa FPTAS

Một FPTAS là lược đồ xấp xỉ có thời gian chạy bị chặn bởi một đa thức theo:

1. Kích thước mã hóa của đầu vào.
2. Giá trị \(1/\varepsilon\).

Có thể viết tổng quát:

\[
\boxed{
T(I,\varepsilon)
\le
p\left(|I|,\frac{1}{\varepsilon}\right)
}
\]

với p là một đa thức cố định, không có số mũ phụ thuộc vào \(\varepsilon\).

Ở đây \(|I|\) là độ dài biểu diễn đầu vào, thường tính bằng số bit. Nếu đầu vào gồm n phần tử có trọng số hoặc lợi nhuận lớn, \(|I|\) bao gồm cả số bit cần để mã hóa các số đó.

Ví dụ, một cận thời gian:

\[
O\left(\frac{n^3}{\varepsilon}\right)
\]

là đa thức theo n và \(1/\varepsilon\).

Ngược lại, cận:

\[
O\left(n^{1/\varepsilon}\right)
\]

không phải cận FPTAS nói chung. Với mỗi \(\varepsilon\) cố định, nó là đa thức theo n, nhưng số mũ của n phụ thuộc vào \(\varepsilon\).

### 2.3. Thời gian chạy và độ chính xác

Giả sử một FPTAS có thời gian:

\[
T(n,\varepsilon)=O(n^2/\varepsilon).
\]

Nếu giảm \(\varepsilon\) từ 0,1 xuống 0,01, thành phần \(1/\varepsilon\) tăng từ 10 lên 100. Thời gian theo cận này tăng khoảng 10 lần, trong khi sai số tương đối được phép giảm 10 lần.

Đây là đánh đổi có kiểm soát. FPTAS không hứa thời gian không đổi khi đòi hỏi độ chính xác cao hơn; nó hứa rằng mức tăng được mô tả bằng một đa thức theo \(1/\varepsilon\).

## 3. Phân biệt FPTAS và PTAS

### 3.1. PTAS

Một PTAS (Polynomial-Time Approximation Scheme) có thời gian đa thức theo kích thước đầu vào khi \(\varepsilon\) được xem là hằng số cố định.

Cận thời gian có thể có dạng:

\[
T(n,\varepsilon)=n^{g(1/\varepsilon)}
\]

hoặc:

\[
T(n,\varepsilon)=2^{1/\varepsilon}n^3.
\]

Với một giá trị \(\varepsilon\) cố định, cả hai đều là đa thức theo n. Nhưng khi \(\varepsilon\) trở thành đầu vào và yêu cầu rất nhỏ, thời gian có thể tăng nhanh hơn bất kỳ đa thức cố định nào theo \(1/\varepsilon\).

### 3.2. FPTAS mạnh hơn

FPTAS yêu cầu tồn tại một đa thức chung theo cả hai đại lượng:

\[
T(n,\varepsilon)=poly(n,1/\varepsilon).
\]

Ví dụ:

| Cận thời gian | PTAS? | FPTAS? |
|---|---|---|
| \(n^3/\varepsilon^2\) | Có | Có |
| \(n^{1/\varepsilon}\) | Có, với \(\varepsilon\) cố định | Không theo cận này |
| \(2^{1/\varepsilon}n^2\) | Có, với \(\varepsilon\) cố định | Không theo cận này |
| \(n^4+\frac{n^2}{\varepsilon^3}\) | Có | Có |

Bảng xét tính chất của cận thời gian được nêu. Một thuật toán có thể có một phân tích khác tốt hơn; chỉ nhìn một cách cài đặt hoặc một cận lỏng chưa đủ kết luận rằng bài toán không có FPTAS.

### 3.3. Cách đọc đúng số mũ

Nếu thời gian là \(n^{2+1/\varepsilon}\), thì khi \(\varepsilon\) cố định, số mũ là một hằng số. Nhưng số mũ thay đổi theo yêu cầu chính xác, nên đây không phải đa thức cố định theo cặp \((n,1/\varepsilon)\).

Nếu thời gian là \(n^2(1/\varepsilon)^3\), số mũ của n và \(1/\varepsilon\) đều cố định. Đây là dạng phù hợp với FPTAS.

## 4. Kích thước đầu vào và mã hóa số

### 4.1. Giá trị số không phải độ dài biểu diễn

Một số nguyên dương W được mã hóa nhị phân cần khoảng:

\[
\lfloor\log_2 W\rfloor+1
\]

bit.

Ví dụ:

- Số 1.000 cần khoảng 10 bit.
- Số 1.000.000 cần khoảng 20 bit.
- Số \(2^{100}\) chỉ cần 101 bit.

Giá trị \(2^{100}\) rất lớn, nhưng biểu diễn của nó vẫn ngắn.

Vì vậy, một thuật toán chạy \(O(nW)\) có thể rất chậm dù độ dài đầu vào chỉ tăng thêm vài bit.

### 4.2. Thuật toán giả đa thức

Một thuật toán được gọi là giả đa thức (pseudo-polynomial) nếu thời gian chạy đa thức theo các giá trị số của dữ liệu, nhưng không nhất thiết đa thức theo độ dài mã hóa của chúng.

Ví dụ:

\[
O(nW)
\]

là đa thức theo n và W. Nhưng nếu W được mã hóa bằng \(\log W\) bit, thì W có thể tăng theo hàm mũ của độ dài mã hóa.

Do đó:

\[
O(nW)
\]

không tự động là thời gian đa thức theo kích thước đầu vào.

### 4.3. Vì sao FPTAS phải xử lý vấn đề này?

Một FPTAS cần tránh để kích thước trạng thái phụ thuộc trực tiếp vào một giá trị số có thể rất lớn.

Một kỹ thuật phổ biến là:

1. Xác định đại lượng số gây ra bảng trạng thái quá lớn.
2. Chọn bước làm tròn phụ thuộc vào \(\varepsilon\).
3. Thay giá trị gốc bằng giá trị nguyên đã chuẩn hóa.
4. Chứng minh tổng sai số làm tròn được kiểm soát.
5. Chứng minh số trạng thái sau chuẩn hóa chỉ đa thức theo n và \(1/\varepsilon\).

FPTAS đánh đổi một lượng sai số được kiểm soát để thu nhỏ không gian tính toán.

## 5. Khung thiết kế FPTAS bằng chuẩn hóa

Một cách thiết kế thường gặp gồm các bước sau.

### 5.1. Chọn đại lượng cần chuẩn hóa

Trong bài toán ba lô, quy hoạch động theo trọng lượng có số trạng thái phụ thuộc dung lượng W. Thay vào đó, ta có thể quy hoạch động theo lợi nhuận.

Tuy nhiên, tổng lợi nhuận vẫn có thể rất lớn. Vì vậy, ta cần làm tròn lợi nhuận trước khi tạo bảng.

### 5.2. Chọn bước làm tròn

Gọi K là kích thước một đơn vị làm tròn. Với mỗi lợi nhuận \(p_i\), định nghĩa:

\[
\widehat p_i=\left\lfloor\frac{p_i}{K}\right\rfloor.
\]

Giá trị mới là số nguyên nhỏ hơn hoặc bằng lợi nhuận đã chia K.

Sai lệch của mỗi phần tử nhỏ hơn K:

\[
0\le p_i-K\widehat p_i<K.
\]

### 5.3. Giới hạn số trạng thái

Nếu mỗi giá trị đã làm tròn không vượt quá một giới hạn đa thức theo n và \(1/\varepsilon\), tổng của chúng cũng bị chặn bởi một đa thức.

Khi đó quy hoạch động trên tổng lợi nhuận chuẩn hóa có thể chạy trong thời gian FPTAS.

### 5.4. Kiểm soát tổng sai số

Nếu một lời giải chứa tối đa n phần tử và mỗi phần tử mất ít hơn K do làm tròn, tổng sai lệch nhỏ hơn nK.

Ta chọn K sao cho:

\[
nK\le\varepsilon OPT
\]

hoặc được chặn bởi một đại lượng không vượt quá \(\varepsilon OPT\).

Đây là bước quan trọng nhất: giảm kích thước trạng thái không đủ; phải chứng minh sai số tổng vẫn nằm trong ngân sách cho phép.

## 6. Ví dụ đầy đủ: FPTAS cho bài toán ba lô 0/1

### 6.1. Mô hình bài toán

Có n vật phẩm. Vật phẩm i có:

- Trọng lượng \(w_i>0\).
- Lợi nhuận \(p_i\ge0\).

Ba lô có dung lượng W. Mỗi vật phẩm chỉ được chọn hoặc không chọn.

Mục tiêu:

\[
\max \sum_{i=1}^{n}p_ix_i
\]

với các ràng buộc:

\[
\sum_{i=1}^{n}w_ix_i\le W,
\qquad
x_i\in\{0,1\}.
\]

Gọi:

\[
OPT=\max\left\{
\sum_i p_ix_i:
\sum_i w_ix_i\le W,\ x_i\in\{0,1\}
\right\}.
\]

Ta giả sử trọng lượng, lợi nhuận và dung lượng là số nguyên không âm được mã hóa nhị phân.

### 6.2. Tiền xử lý

Loại mọi vật phẩm có:

\[
w_i>W
\]

vì chúng không thể xuất hiện trong bất kỳ lời giải khả thi nào.

Có thể bỏ vật phẩm có lợi nhuận bằng 0 nếu mục tiêu chỉ là tối đa hóa lợi nhuận và không có yêu cầu phụ buộc phải chọn chúng.

Sau tiền xử lý, gọi n là số vật phẩm còn lại. Đặt:

\[
p_{\max}=\max_i p_i.
\]

Nếu không còn vật phẩm nào có lợi nhuận dương, nghiệm rỗng có lợi nhuận 0 là tối ưu; thuật toán trả ngay nghiệm này.

Trong phần còn lại, giả sử \(p_{\max}>0\).

### 6.3. Chọn hệ số làm tròn

Cho \(0<\varepsilon<1\). Đặt:

\[
\boxed{
K=\frac{\varepsilon p_{\max}}{n}.
}
\]

Với từng vật phẩm, định nghĩa lợi nhuận chuẩn hóa:

\[
\boxed{
\widehat p_i=
\left\lfloor\frac{p_i}{K}\right\rfloor
=
\left\lfloor
\frac{n p_i}{\varepsilon p_{\max}}
\right\rfloor.
}
\]

Các \(\widehat p_i\) là số nguyên không âm.

Vì \(p_i\le p_{\max}\):

\[
\widehat p_i
\le
\frac{p_i}{K}
\le
\frac{p_{\max}}{\varepsilon p_{\max}/n}
=
\frac{n}{\varepsilon}.
\]

Do đó:

\[
\sum_i\widehat p_i
\le
\frac{n^2}{\varepsilon}.
\]

Tổng lợi nhuận chuẩn hóa bị chặn bởi một đa thức theo n và \(1/\varepsilon\), bất kể các lợi nhuận gốc lớn đến đâu.

### 6.4. Quy hoạch động theo lợi nhuận chuẩn hóa

Định nghĩa:

\[
DP[j]
=
\text{trọng lượng nhỏ nhất để đạt tổng lợi nhuận chuẩn hóa đúng bằng }j.
\]

Khởi tạo:

\[
DP[0]=0,
\qquad
DP[j]=+\infty\quad(j>0).
\]

Với mỗi vật phẩm i, cập nhật theo thứ tự j giảm dần:

\[
DP[j+\widehat p_i]
=
\min\left(
DP[j+\widehat p_i],
DP[j]+w_i
\right).
\]

Cập nhật giảm dần bảo đảm mỗi vật phẩm chỉ được sử dụng tối đa một lần.

Sau khi xử lý hết vật phẩm, chọn giá trị j lớn nhất thỏa:

\[
DP[j]\le W.
\]

Truy vết các lựa chọn tạo ra j để thu được tập vật phẩm S.

Đây là lời giải khả thi có tổng lợi nhuận chuẩn hóa lớn nhất.

### 6.5. Mã giả

~~~text
FPTAS-Knapsack(items, W, epsilon):
    bỏ các vật phẩm có weight > W
    bỏ các vật phẩm có profit = 0

    nếu không còn vật phẩm:
        trả về tập rỗng

    n = số vật phẩm còn lại
    p_max = lợi nhuận lớn nhất
    K = epsilon * p_max / n

    với mỗi vật phẩm i:
        scaled_profit[i] = floor(profit[i] / K)

    S = tổng scaled_profit[i]
    DP[0..S] = infinity
    DP[0] = 0

    với mỗi vật phẩm i:
        với j từ S xuống scaled_profit[i]:
            DP[j] = min(
                DP[j],
                DP[j - scaled_profit[i]] + weight[i]
            )

    j_star = j lớn nhất sao cho DP[j] <= W
    truy vết tập vật phẩm đạt j_star
    trả về tập đó
~~~

Trong cài đặt, cần lưu đủ thông tin truy vết để khôi phục tập vật phẩm. Có thể dùng bảng hai chiều hoặc cấu trúc tiền nhiệm; cả hai vẫn có kích thước đa thức theo n và \(1/\varepsilon\).

## 7. Chứng minh bảo đảm xấp xỉ

Ta chứng minh lời giải S do thuật toán tạo ra có lợi nhuận ít nhất \((1-\varepsilon)OPT\).

### 7.1. Sai lệch của một vật phẩm

Từ định nghĩa làm tròn xuống:

\[
\widehat p_i
=
\left\lfloor\frac{p_i}{K}\right\rfloor.
\]

Suy ra:

\[
K\widehat p_i\le p_i
<
K\widehat p_i+K.
\]

Hay:

\[
0\le p_i-K\widehat p_i<K.
\]

Mỗi vật phẩm mất ít hơn K đơn vị lợi nhuận khi chuyển sang thang đo chuẩn hóa.

### 7.2. Sai lệch của nghiệm tối ưu

Gọi \(S^*\) là một tập vật phẩm tối ưu. Tập này chứa không quá n vật phẩm.

Cộng bất đẳng thức cho các vật phẩm trong \(S^*\):

\[
\sum_{i\in S^*}p_i
<
K\sum_{i\in S^*}\widehat p_i+nK.
\]

Vì tổng lợi nhuận của \(S^*\) bằng OPT:

\[
OPT
<
K\widehat P(S^*)+nK,
\]

trong đó:

\[
\widehat P(S^*)=\sum_{i\in S^*}\widehat p_i.
\]

Do đó:

\[
K\widehat P(S^*)>OPT-nK.
\]

### 7.3. Thuật toán tối ưu trên thang đo đã làm tròn

Thuật toán chọn tập khả thi S có tổng lợi nhuận chuẩn hóa lớn nhất. Vì \(S^*\) cũng khả thi:

\[
\widehat P(S)\ge\widehat P(S^*).
\]

Mặt khác, với mọi vật phẩm:

\[
p_i\ge K\widehat p_i.
\]

Do đó:

\[
P(S)
=
\sum_{i\in S}p_i
\ge
K\widehat P(S).
\]

Kết hợp các bất đẳng thức:

\[
P(S)
\ge
K\widehat P(S)
\ge
K\widehat P(S^*)
>
OPT-nK.
\]

### 7.4. Thay K bằng giá trị đã chọn

Theo cách chọn:

\[
K=\frac{\varepsilon p_{\max}}{n}.
\]

Suy ra:

\[
nK=\varepsilon p_{\max}.
\]

Một vật phẩm có lợi nhuận \(p_{\max}\) sau tiền xử lý là khả thi khi đứng riêng, nên nghiệm tối ưu có lợi nhuận ít nhất bằng lợi nhuận vật phẩm đó:

\[
p_{\max}\le OPT.
\]

Vì vậy:

\[
nK=\varepsilon p_{\max}
\le\varepsilon OPT.
\]

Thay vào cận trên sai lệch:

\[
P(S)>OPT-\varepsilon OPT.
\]

Do đó:

\[
\boxed{
P(S)\ge(1-\varepsilon)OPT.
}
\]

Thuật toán trả về lời giải khả thi và đạt ít nhất \(1-\varepsilon\) giá trị tối ưu. Đây là bảo đảm xấp xỉ cần thiết cho bài toán tối đa hóa.

## 8. Phân tích thời gian chạy

### 8.1. Số trạng thái

Ta đã chứng minh:

\[
\sum_i\widehat p_i\le\frac{n^2}{\varepsilon}.
\]

Gọi:

\[
P'=\sum_i\widehat p_i.
\]

Bảng quy hoạch động có tối đa \(P'+1\) trạng thái.

### 8.2. Chi phí cập nhật

Với mỗi vật phẩm, thuật toán duyệt qua tối đa \(P'+1\) trạng thái.

Có n vật phẩm, nên số phép cập nhật là:

\[
O(nP').
\]

Thay cận của \(P'\):

\[
O\left(n\cdot\frac{n^2}{\varepsilon}\right)
=
\boxed{O(n^3/\varepsilon)}.
\]

Đây là số phép toán số học cơ bản trong mô hình phân tích thông thường.

### 8.3. Bộ nhớ

Nếu chỉ lưu mảng DP một chiều:

\[
O(P')=O(n^2/\varepsilon)
\]

giá trị.

Nếu cần truy vết lời giải, có thể lưu thêm bảng quyết định hoặc thông tin tiền nhiệm. Cách lưu đơn giản bằng bảng theo từng vật phẩm có thể dùng:

\[
O(nP')=O(n^3/\varepsilon)
\]

ô nhớ. Vẫn là đa thức theo n và \(1/\varepsilon\).

Có thể tối ưu bộ nhớ truy vết bằng kỹ thuật chia đôi hoặc lưu checkpoint, nhưng điều đó không làm thay đổi bản chất của bảo đảm FPTAS.

## 9. Phân tích theo số bit đầu vào

Cận \(O(n^3/\varepsilon)\) cho thấy số trạng thái không phụ thuộc trực tiếp vào dung lượng W hay lợi nhuận lớn nhất \(p_{\max}\). Nhưng để kết luận FPTAS, ta còn phải xét chi phí số học.

### 9.1. Độ dài mã hóa

Giả sử đầu vào chứa trọng lượng, lợi nhuận và dung lượng dưới dạng nhị phân. Gọi L là tổng số bit của các số và cấu trúc đầu vào.

Một số như \(p_{\max}=2^{1000}\) chỉ cần khoảng 1001 bit để biểu diễn. Không nên tạo một bảng có kích thước tỷ lệ với \(2^{1000}\).

Trong thuật toán chuẩn hóa, lợi nhuận mới được chặn bởi \(n/\varepsilon\). Bảng DP vì vậy có kích thước đa thức theo n và \(1/\varepsilon\).

### 9.2. Phép tính hệ số K

Ta không nhất thiết phải biểu diễn K dưới dạng số thực dấu phẩy động. Nếu \(\varepsilon=a/b\) là số hữu tỉ dương, có thể tính:

\[
\widehat p_i
=
\left\lfloor
\frac{n b p_i}{a p_{\max}}
\right\rfloor
\]

bằng số học nguyên và phép chia nguyên.

Các số trung gian có độ dài bit đa thức theo L và độ dài biểu diễn của \(\varepsilon\). Việc dùng số học nguyên chính xác tránh sai lệch do làm tròn dấu phẩy động ở ranh giới floor.

### 9.3. Kết luận về độ phức tạp bit

Số phép toán DP là \(O(n^3/\varepsilon)\). Mỗi phép toán trên trọng lượng hoặc số trung gian dùng số bit đa thức theo đầu vào.

Vì vậy, thời gian theo mô hình bit là đa thức theo:

\[
L,\quad n,\quad 1/\varepsilon.
\]

Đây là điểm làm cho thuật toán trở thành FPTAS. Nếu chỉ chứng minh đa thức theo số trạng thái mà bỏ qua độ dài bit của phép toán số học, phân tích có thể chưa đầy đủ.

## 10. Vì sao thuật toán chính xác giả đa thức chưa phải FPTAS?

Một quy hoạch động chính xác cho ba lô có thể dùng bảng theo dung lượng:

\[
O(nW).
\]

Nếu W có giá trị rất lớn, bảng có thể không thể lưu hoặc cập nhật trong thực tế. Mặc dù công thức là tuyến tính theo W, W có thể lớn theo hàm mũ của số bit cần để biểu diễn W.

Ví dụ, nếu:

\[
W=2^{100},
\]

thì mã hóa W chỉ cần khoảng 101 bit, nhưng bảng có \(2^{100}\) mức dung lượng.

FPTAS làm tròn lợi nhuận và chuyển sang bảng có kích thước \(O(n^2/\varepsilon)\). Bảng này phụ thuộc vào số vật phẩm và yêu cầu xấp xỉ, không phụ thuộc trực tiếp vào độ lớn của các lợi nhuận ban đầu.

Sự khác biệt là:

| Thuật toán | Kích thước trạng thái | Tính chất |
|---|---|---|
| DP theo dung lượng | Phụ thuộc W | Giả đa thức |
| DP theo lợi nhuận gốc | Phụ thuộc tổng lợi nhuận | Giả đa thức |
| DP theo lợi nhuận đã làm tròn | \(O(n^2/\varepsilon)\) | Đa thức theo n và \(1/\varepsilon\) |

## 11. Ví dụ số về chọn ε

Giả sử có n = 100 vật phẩm, lợi nhuận lớn nhất là 10.000.

### 11.1. Chọn \(\varepsilon=0.1\)

\[
K=\frac{0.1\cdot10\,000}{100}=10.
\]

Mỗi lợi nhuận được chia cho 10 rồi lấy phần nguyên.

Mỗi vật phẩm mất ít hơn 10 đơn vị lợi nhuận do làm tròn. Với tối đa 100 vật phẩm, tổng mất mát nhỏ hơn:

\[
100\cdot10=1000.
\]

Vì \(p_{\max}\le OPT\), ta có:

\[
1000=0.1p_{\max}\le0.1OPT.
\]

Thuật toán đạt ít nhất 90% OPT.

Tổng lợi nhuận chuẩn hóa không vượt:

\[
100\cdot\frac{100}{0.1}=100\,000.
\]

### 11.2. Chọn \(\varepsilon=0.01\)

\[
K=\frac{0.01\cdot10\,000}{100}=1.
\]

Mức làm tròn nhỏ hơn nên sai số tổng giảm xuống dưới:

\[
100\cdot1=100
\le0.01OPT.
\]

Thuật toán đạt ít nhất 99% OPT.

Tuy nhiên, cận số trạng thái tăng từ \(n^2/0.1\) lên \(n^2/0.01\), tức tăng 10 lần. Đây là đánh đổi trực tiếp giữa độ chính xác và chi phí tính toán.

## 12. Chọn tham số ε trong thực tế

### 12.1. Từ yêu cầu chất lượng

Nếu yêu cầu lợi nhuận đạt ít nhất 95% tối ưu, chọn:

\[
\varepsilon=0.05.
\]

Nếu yêu cầu chi phí không vượt quá 1,02 lần tối ưu trong bài toán tối thiểu hóa, chọn tham số tương ứng theo bảo đảm:

\[
A_\varepsilon\le(1+\varepsilon)OPT
\]

với \(\varepsilon=0.02\).

### 12.2. Từ ngân sách thời gian

Nếu cận thời gian là:

\[
T(n,\varepsilon)=O(n^3/\varepsilon),
\]

thì giảm \(\varepsilon\) 10 lần có thể làm phần phụ thuộc \(\varepsilon\) tăng 10 lần.

Một cách chọn thực tế:

1. Xác định thời gian tối đa được phép.
2. Ước lượng n và chi phí một lần cập nhật DP.
3. Tính số trạng thái với các giá trị \(\varepsilon\) ứng viên.
4. Chọn \(\varepsilon\) nhỏ nhất vẫn nằm trong ngân sách.
5. Đo thực nghiệm và kiểm tra chất lượng lời giải trên dữ liệu đại diện.

Cận tiệm cận giúp định hướng, nhưng hằng số thực tế và bộ nhớ cũng cần được đo.

### 12.3. Không nên đặt ε quá nhỏ một cách máy móc

Khi \(\varepsilon\) rất nhỏ:

- Số trạng thái tăng.
- Bộ nhớ tăng.
- Thời gian cập nhật tăng.
- Phép tính số học có thể xử lý các số trung gian lớn hơn.
- Cải thiện chất lượng có thể không đáng kể so với chi phí tăng.

Nếu yêu cầu là lời giải chính xác, một thuật toán chính xác có thể phù hợp hơn, tùy cấu trúc bài toán và kích thước đầu vào.

## 13. FPTAS và giới hạn do độ khó tính toán

### 13.1. Vì sao không phải bài toán nào cũng có FPTAS?

Một FPTAS là kết quả mạnh. Với một số bài toán NP-khó, vẫn có thể tồn tại PTAS nhưng không có FPTAS trừ khi \(P=NP\), theo các điều kiện của bài toán.

Một nguyên nhân thường gặp là giá trị mục tiêu nguyên có thể bị chặn bởi một đa thức trong kích thước đầu vào đối với lớp bài toán mạnh NP-khó. Nếu FPTAS tồn tại, ta có thể chọn \(\varepsilon\) đủ nhỏ để buộc lời giải xấp xỉ phải đạt giá trị tối ưu chính xác.

### 13.2. Lập luận khoảng cách nguyên

Giả sử giá trị tối ưu là số nguyên và bị chặn trên bởi một đa thức Q(n). Với bài toán tối đa hóa, nếu thuật toán bảo đảm:

\[
A_\varepsilon\ge(1-\varepsilon)OPT,
\]

chọn:

\[
\varepsilon<\frac{1}{2Q(n)}.
\]

Khi đó:

\[
A_\varepsilon>OPT-\frac12.
\]

Vì A có giá trị nguyên và không thể vượt OPT, nó phải bằng OPT. Một FPTAS chạy đa thức theo \(1/\varepsilon\), mà \(1/\varepsilon\) ở đây là đa thức theo n. Ta sẽ có thuật toán đa thức giải chính xác bài toán NP-khó.

Do đó, trong các bài toán thỏa các giả định về giá trị nguyên, cận mục tiêu và khoảng cách, FPTAS sẽ kéo theo \(P=NP\).

Với bài toán tối thiểu hóa có giá trị nguyên, có thể dùng lập luận tương tự: chọn \(\varepsilon\) sao cho \(\varepsilon OPT<1\). Khi:

\[
A_\varepsilon\le(1+\varepsilon)OPT<OPT+1,
\]

và A là số nguyên không nhỏ hơn OPT, ta buộc phải có A = OPT.

### 13.3. Hệ quả khi thiết kế thuật toán

Nếu một bài toán được biết là mạnh NP-khó, cần kiểm tra kết quả lý thuyết trước khi tìm FPTAS. Có thể mục tiêu phù hợp hơn là:

- PTAS.
- Thuật toán xấp xỉ với hệ số cố định.
- Thuật toán tham số hóa.
- Thuật toán heuristic có đánh giá thực nghiệm.
- FPTAS cho một trường hợp đặc biệt hoặc một lớp đầu vào hạn chế.

Không nên khẳng định “không có FPTAS” chỉ từ việc bài toán NP-khó. Kết luận cần dựa trên định lý không tồn tại phù hợp và các giả định của nó.

## 14. Những kỹ thuật thường dùng để xây dựng FPTAS

### 14.1. Làm tròn xuống

Làm tròn xuống bảo đảm giá trị chuẩn hóa không vượt giá trị gốc. Với bài toán tối đa hóa, điều này thuận tiện vì ta có thể chứng minh tổng lợi nhuận bị mất có giới hạn.

### 14.2. Làm tròn lên

Trong bài toán tối thiểu hóa, có thể làm tròn chi phí lên để tránh đánh giá thấp chi phí của một phương án. Cần chứng minh tổng chi phí tăng thêm bị chặn bởi \(\varepsilon OPT\) hoặc một sai số cộng cho phép.

### 14.3. Chia nhóm giá trị

Có thể nhóm các giá trị có quy mô gần nhau vào cùng một khoảng, dùng đại diện cho mỗi nhóm rồi giải bài toán trên tập đại diện nhỏ hơn.

Cần kiểm soát số nhóm và sai số do thay đại diện.

### 14.4. Cắt tỉa trạng thái

Trong một số quy hoạch động, nhiều trạng thái gần như tương đương. Có thể loại trạng thái bị trội hoặc giữ lại một tập đại diện thưa hơn.

Ví dụ, nếu hai trạng thái có cùng số tài nguyên đã dùng nhưng một trạng thái có lợi nhuận không lớn hơn trạng thái kia, trạng thái kém hơn có thể bị loại.

### 14.5. Chia khoảng theo cấp số nhân

Một kỹ thuật khác là gom các giá trị vào khoảng:

\[
[(1+\delta)^j,(1+\delta)^{j+1}).
\]

Số khoảng có thể được kiểm soát bằng \(\log\) của tỷ số giá trị lớn nhất và nhỏ nhất. Cần chọn \(\delta\) sao cho tích lũy sai số qua các quyết định vẫn không vượt \(\varepsilon\).

Không phải mọi kỹ thuật chuẩn hóa đều tự động tạo FPTAS. Cả số trạng thái lẫn sai số tổng phải được chứng minh.

## 15. Kiểm tra một thuật toán có thực sự là FPTAS

Khi đọc hoặc thiết kế một thuật toán, hãy đặt các câu hỏi:

| Câu hỏi | Điều cần xác minh |
|---|---|
| Bảo đảm chất lượng là gì? | Nêu bất đẳng thức theo OPT và ε |
| ε thuộc miền nào? | Thường \(0<\varepsilon<1\) |
| Kích thước đầu vào đo thế nào? | Theo số bit mã hóa |
| Thời gian có đa thức theo n? | Số mũ cố định |
| Thời gian có đa thức theo \(1/\varepsilon\)? | Không có \(1/\varepsilon\) trong số mũ của n |
| Trạng thái DP phụ thuộc đại lượng nào? | Tránh phụ thuộc trực tiếp vào số lớn chưa chuẩn hóa |
| Phép tính số học có độ dài bit kiểm soát được? | Không bỏ qua chi phí số học lớn |
| Sai số làm tròn tích lũy bao nhiêu? | Chứng minh không vượt ngân sách |
| Bộ nhớ có đa thức không? | Đếm số trạng thái và dữ liệu truy vết |
| Có trường hợp biên? | OPT bằng 0, không có vật phẩm khả thi, ε gần 1 |

Nếu chỉ có thời gian đa thức theo n khi ε cố định, đó có thể là PTAS. Nếu thời gian phụ thuộc đa thức vào W hoặc tổng lợi nhuận gốc, đó có thể chỉ là giả đa thức. Cần đủ các điều kiện mới kết luận FPTAS.

## 16. Những lỗi thường gặp

- **Gọi mọi PTAS là FPTAS.** FPTAS cần đa thức theo cả kích thước đầu vào và \(1/\varepsilon\).
- **Để số mũ phụ thuộc ε.** Cận \(n^{1/\varepsilon}\) không phải đa thức chung theo hai tham số.
- **Nhầm giá trị số với độ dài mã hóa.** Một số lớn có thể chỉ cần ít bit.
- **Coi thuật toán giả đa thức là đa thức theo đầu vào.** Thời gian \(O(nW)\) có thể là hàm mũ theo số bit của W.
- **Chuẩn hóa mà không chứng minh sai số.** Bảng nhỏ hơn không đảm bảo lời giải vẫn gần tối ưu.
- **Chỉ chặn từng sai số mà quên số phần tử.** Sai số nhỏ trên mỗi phần tử có thể cộng dồn thành sai số lớn.
- **Bỏ qua trường hợp \(p_{\max}=0\).** Cần xử lý riêng trước khi chia cho \(p_{\max}\).
- **Không loại vật phẩm không khả thi.** Một vật phẩm nặng hơn dung lượng không thể dùng làm mốc \(p_{\max}\).
- **Dùng số thực không kiểm soát cho phép floor.** Sai số dấu phẩy động có thể làm thay đổi giá trị chuẩn hóa ở biên.
- **Chỉ đếm phép toán mà bỏ qua số bit.** Cần xét độ dài toán hạng và phép toán số học.
- **Đặt ε quá nhỏ mà không tính bộ nhớ.** FPTAS có thể đa thức nhưng vẫn vượt ngân sách tài nguyên.
- **Suy ra không có FPTAS chỉ vì bài toán NP-khó.** Cần điều kiện mạnh hơn và định lý phù hợp.
- **Coi bảo đảm xấp xỉ là bảo đảm thời gian thực tế.** Cận lý thuyết cần được đối chiếu với hằng số và dữ liệu thực.

## 17. Bài tập tự kiểm tra

### Bài 1: Nhận diện FPTAS

Một thuật toán có thời gian \(O(n^2/\varepsilon^3)\). Cận này có phù hợp với FPTAS không?

**Lời giải.** Có. Đây là đa thức theo n và \(1/\varepsilon\), với số mũ cố định.

### Bài 2: PTAS nhưng không phải FPTAS

Một thuật toán có thời gian \(O(n^{1/\varepsilon})\). Với ε cố định, nó có đa thức theo n không? Có phải FPTAS không?

**Lời giải.** Với ε cố định, số mũ \(1/\varepsilon\) là hằng số nên thời gian đa thức theo n. Nhưng số mũ phụ thuộc ε, nên cận này không phải đa thức chung theo n và \(1/\varepsilon\). Đây là dạng có thể gặp ở PTAS.

### Bài 3: Giá trị số và số bit

Một dung lượng W bằng \(2^{80}\) cần khoảng bao nhiêu bit để mã hóa nhị phân? Vì sao DP \(O(nW)\) không phải đa thức theo độ dài mã hóa?

**Lời giải.** \(2^{80}\) cần 81 bit. Tuy nhiên, DP cần số trạng thái tỷ lệ \(2^{80}\), là hàm mũ theo 81 bit, nên chỉ là giả đa thức.

### Bài 4: Bước làm tròn

Với \(n=50\), \(p_{\max}=500\), \(\varepsilon=0.1\), K bằng bao nhiêu?

**Lời giải.**

\[
K=\frac{0.1\cdot500}{50}=1.
\]

Mỗi lợi nhuận được chia cho 1 rồi lấy phần nguyên.

### Bài 5: Cận tổng trạng thái

Với n = 50 và ε = 0,1, tổng lợi nhuận chuẩn hóa bị chặn trên bởi bao nhiêu?

**Lời giải.**

\[
\sum_i\widehat p_i
\le\frac{n^2}{\varepsilon}
=
\frac{2500}{0.1}
=25\,000.
\]

### Bài 6: Bảo đảm lợi nhuận

Một FPTAS cho bài toán tối đa hóa có ε = 0,05. Bảo đảm lợi nhuận tối thiểu là bao nhiêu phần trăm OPT?

**Lời giải.**

\[
(1-\varepsilon)OPT=0.95OPT.
\]

Thuật toán đạt ít nhất 95% OPT.

### Bài 7: Sai số tích lũy

Mỗi vật phẩm có sai lệch làm tròn nhỏ hơn K. Một lời giải có tối đa n vật phẩm. Tổng sai lệch nhỏ hơn bao nhiêu?

**Lời giải.** Tổng sai lệch nhỏ hơn nK.

### Bài 8: Vì sao \(p_{\max}\le OPT\)?

**Lời giải.** Vật phẩm có lợi nhuận lớn nhất đã được lọc là khả thi khi đứng riêng vì trọng lượng không vượt W. Nghiệm tối ưu có thể chọn riêng vật phẩm đó, nên OPT ít nhất bằng lợi nhuận vật phẩm đó.

### Bài 9: Chuyển cận sai số

Với \(K=\varepsilon p_{\max}/n\) và \(p_{\max}\le OPT\), chứng minh \(nK\le\varepsilon OPT\).

**Lời giải.**

\[
nK
=
n\frac{\varepsilon p_{\max}}{n}
=
\varepsilon p_{\max}
\le\varepsilon OPT.
\]

### Bài 10: Tác động của ε

Nếu giảm ε từ 0,2 xuống 0,02 trong cận \(O(n^3/\varepsilon)\), thành phần phụ thuộc ε thay đổi thế nào?

**Lời giải.** \(1/\varepsilon\) tăng từ 5 lên 50, tức tăng 10 lần. Cận thời gian theo công thức tăng 10 lần, còn sai số cho phép giảm 10 lần.

### Bài 11: Kiểm tra kết luận

Một thuật toán chạy \(O(nW)\) và cho nghiệm chính xác. Có thể gọi nó là FPTAS không?

**Lời giải.** Không thể chỉ từ thông tin đó. Đây là thuật toán giả đa thức theo W. FPTAS cần thời gian đa thức theo kích thước mã hóa và \(1/\varepsilon\), đồng thời có tham số ε điều khiển chất lượng.

## 18. Kết luận

FPTAS là lược đồ xấp xỉ có thời gian chạy đa thức theo cả kích thước mã hóa đầu vào và \(1/\varepsilon\). Điều này mạnh hơn PTAS, vốn chỉ yêu cầu đa thức theo kích thước đầu vào khi ε được giữ cố định. Nó cũng khác thuật toán giả đa thức, vốn có thể phụ thuộc trực tiếp vào giá trị số lớn như dung lượng hoặc tổng lợi nhuận.

Trong ví dụ ba lô 0/1, ta làm tròn lợi nhuận theo:

\[
K=\frac{\varepsilon p_{\max}}{n}.
\]

Tổng lợi nhuận chuẩn hóa không vượt \(n^2/\varepsilon\), nên quy hoạch động chạy trong \(O(n^3/\varepsilon)\) phép cập nhật. Sai lệch do làm tròn trên tối đa n vật phẩm nhỏ hơn nK, và vì \(p_{\max}\le OPT\), tổng sai lệch không vượt \(\varepsilon OPT\). Do đó lời giải đạt ít nhất:

\[
\boxed{(1-\varepsilon)OPT.}
\]

Một chứng minh FPTAS phải hoàn thành cả hai phần: chứng minh chất lượng xấp xỉ và chứng minh thời gian chạy đa thức theo hai tham số. Cần tính cả số bit của dữ liệu, số trạng thái, phép toán số học và bộ nhớ truy vết. Khi chọn ε, hãy cân bằng chất lượng lời giải với ngân sách thời gian và bộ nhớ của hệ thống.
