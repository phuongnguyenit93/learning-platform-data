# Giải hệ tuyến tính trong số học hữu hạn

Giải hệ tuyến tính là một phép tính nền tảng trong tối ưu hóa, mô phỏng, xử lý dữ liệu và đồ họa. Trên giấy, một hệ có nghiệm duy nhất khi ma trận hệ số khả nghịch. Trên máy tính, còn phải xét cách biểu diễn dữ liệu, sai số làm tròn và độ nhạy của nghiệm.

Trong bài này, **số học hữu hạn** được hiểu là số học có độ chính xác hữu hạn trên máy, chủ yếu số dấu phẩy động. Ta xét hệ thực `Ax = b`; không xét việc giải hệ trên trường hữu hạn hoặc theo modulo.

Mục tiêu là hiểu vì sao một thuật toán đúng trong số học chính xác có thể cho nghiệm kém trên máy, cách lựa chọn phép biến đổi phù hợp và cách đánh giá đầu ra bằng phần dư, sai số ngược và số điều kiện.

## 1. Bài toán toán học và bài toán thực thi

Cho:

\[
A\in\mathbb R^{n\times n},\qquad b\in\mathbb R^n,
\]

cần tìm:

\[
Ax=b.
\]

Nếu `A` khả nghịch, nghiệm duy nhất là \(x=A^{-1}b\). Đây là công thức mô tả nghiệm, không phải chỉ dẫn rằng chương trình nên tính toàn bộ ma trận nghịch đảo rồi nhân với `b`.

Trong thực thi, ta lưu các giá trị gần đúng \(\widetilde A\), \(\widetilde b\), rồi thuật toán tạo ra \(\widehat x\). Có ít nhất ba nguồn sai khác:

1. Dữ liệu đo hoặc tham số mô hình đã không chính xác.
2. Dữ liệu được làm tròn khi chuyển sang kiểu máy.
3. Các phép toán của thuật toán tiếp tục được làm tròn.

Ngay cả một phép giải hoàn hảo cho \(\widetilde A\widehat x=\widetilde b\) cũng không tự cho nghiệm chính xác của hệ ban đầu nếu dữ liệu đầu vào đã khác.

Nếu `A` suy biến, hệ có thể vô nghiệm hoặc có vô số nghiệm. Khi đó cần một đặc tả khác, chẳng hạn tìm nghiệm bình phương tối thiểu hoặc nghiệm có chuẩn nhỏ nhất; không thể tiếp tục dùng mọi kết luận dành cho hệ khả nghịch.

## 2. Sai số làm tròn xuất hiện như thế nào?

Trong mô hình số dấu phẩy động thường dùng, một phép toán cơ bản được mô tả gần đúng bởi:

\[
\operatorname{fl}(a\circ b)=(a\circ b)(1+\delta),
\qquad |\delta|\le u,
\]

với các giả thiết thích hợp về làm tròn và không tràn hoặc rơi vào vùng quá nhỏ gây mất mô hình sai số tương đối. `u` là đơn vị làm tròn. Với binary64 làm tròn gần nhất, \(u=2^{-53}\), khoảng \(1.11\times10^{-16}\).

Giá trị thường gọi là machine epsilon có thể dùng quy ước khác, chẳng hạn khoảng cách từ 1 đến số biểu diễn kế tiếp là \(2^{-52}\). Vì vậy, cần biết định nghĩa khi đọc tài liệu hoặc cấu hình dung sai.

Trong khử Gauss, các phép trừ giữa những số gần nhau có thể làm phần còn lại nhạy với sai số đã có. Chia cho một pivot rất nhỏ có thể tạo hệ số nhân lớn, làm khuếch đại sai số ở các bước sau.

Không phải mọi phép trừ hai số gần nhau đều sai. Vấn đề là sai số tương đối trong kết quả nhỏ có thể lớn do sai số của các toán hạng và chuỗi phép tính trước đó.

## 3. Khử Gauss: cần xét cách chọn pivot

Khử Gauss biến hệ thành hệ tam giác trên rồi thế lùi. Tại cột `k`, ta dùng pivot `a[k, k]` để loại các phần tử phía dưới:

\[
m_{ik}=\frac{a_{ik}}{a_{kk}},
\]

\[
a_{ij}\leftarrow a_{ij}-m_{ik}a_{kj},
\qquad
b_i\leftarrow b_i-m_{ik}b_k.
\]

Trong số học chính xác, các phép biến đổi hàng tương đương giữ nguyên tập nghiệm nếu pivot hợp lệ. Trong số học hữu hạn, các cách biến đổi tương đương có thể tạo sai số rất khác nhau.

### 3.1. Một hệ không khó nhưng khử không pivot vẫn thất bại

Xét:

\[
\begin{bmatrix}
10^{-4}&1\\
1&1
\end{bmatrix}
\begin{bmatrix}x_1\\x_2\end{bmatrix}
=
\begin{bmatrix}1\\2\end{bmatrix}.
\]

Nghiệm chính xác là:

\[
x_1=\frac1{1-10^{-4}}\approx1.0001,
\qquad
x_2\approx0.9999.
\]

Giả sử dùng số học thập phân chỉ giữ ba chữ số có nghĩa và làm tròn sau phép tính. Nếu dùng pivot đầu `10^-4`, hệ số nhân là `10^4`:

\[
a'_{22}=1-10^4=-9999\longrightarrow-1.00\times10^4,
\]

\[
b'_2=2-10^4=-9998\longrightarrow-1.00\times10^4.
\]

Thế lùi cho \(\widehat x_2=1\), rồi:

\[
\widehat x_1=\frac{1-1}{10^{-4}}=0.
\]

Đầu ra `(0, 1)` sai rõ rệt dù hệ ban đầu không gần suy biến. Lỗi nằm ở cách thực hiện phép khử trong số học hữu hạn.

Nếu đổi hai hàng trước, pivot bằng 1 và hệ số nhân bằng `10^-4`. Với cùng mô hình ba chữ số có nghĩa, có thể thu được nghiệm gần `(1, 1)`, phù hợp hơn nhiều với nghiệm thật.

### 3.2. Pivot từng phần

Một chiến lược phổ biến là chọn:

\[
p=\arg\max_{i\ge k}|a_{ik}|,
\]

rồi đổi hàng `p` với hàng `k`. Trong số học chính xác, cách này làm các hệ số nhân trong cột có trị tuyệt đối không vượt quá 1.

Pivot từng phần giúp tránh chia cho phần tử quá nhỏ so với các ứng viên trong cùng cột. Nó thường hiệu quả trong thực hành, nhưng không phải bảo đảm tuyệt đối rằng mọi ma trận đều có sai số nhỏ. Các phần tử trung gian vẫn có thể tăng mạnh; độ tăng đó ảnh hưởng đến phân tích sai số.

Khi đổi hàng, phải đổi cả vế phải hoặc lưu đúng phép hoán vị để áp dụng về sau. Đổi `A` mà quên đổi `b` nghĩa là đã thay bài toán.

## 4. Phân rã LU và giải nhiều vế phải

Với các hoán vị hàng, khử Gauss thường được tổ chức thành:

\[
PA=LU,
\]

trong đó:

- `P` là ma trận hoán vị.
- `L` là ma trận tam giác dưới với đường chéo bằng 1 theo quy ước thường dùng.
- `U` là ma trận tam giác trên.

Để giải `Ax = b`:

1. Giải \(Ly=Pb\) bằng thế tiến.
2. Giải \(Ux=y\) bằng thế lùi.

Với ma trận đặc `n × n`, phân rã LU có chi phí \(O(n^3)\); mỗi vế phải bổ sung cần \(O(n^2)\). Vì vậy, khi cùng `A` nhưng có nhiều `b`, nên tái sử dụng phân rã.

Nếu lưu `L` và `U` chung một mảng, khi hoán đổi hàng trong lúc phân rã cũng phải xử lý phần hệ số `L` đã tính theo đúng cách tổ chức thuật toán. Đây là một chi tiết cài đặt có thể làm sai phép phân rã dù ý tưởng pivot đúng.

### Vì sao thường không tính nghịch đảo?

Giải bằng phân rã trực tiếp:

- Tránh tạo toàn bộ `A^-1` khi chỉ cần một hoặc vài tích với nghịch đảo.
- Giảm công việc không cần thiết.
- Cho một đường phân tích sai số rõ ràng theo các bước giải.

Một số bài toán có lý do cần các phần tử của nghịch đảo, nhưng đó là yêu cầu khác. Công thức `x = A^-1 b` không tự tạo lý do này.

## 5. Mã giả của khử Gauss có pivot từng phần

Mã giả sau cập nhật trực tiếp `A` và `b`; không phải cách lưu LU để tái sử dụng:

```text
for k from 0 to n - 2:
    p = index of largest abs(A[i, k]) for i in k..n-1
    if A[p, k] == 0 in working arithmetic:
        report zero pivot
    swap rows k and p in A
    swap b[k] and b[p]

    for i from k + 1 to n - 1:
        multiplier = A[i, k] / A[k, k]
        A[i, k] = 0
        for j from k + 1 to n - 1:
            A[i, j] -= multiplier * A[k, j]
        b[i] -= multiplier * b[k]

check final diagonal pivot
solve the upper triangular system by back substitution
```

Cần xử lý riêng kích thước rỗng nếu giao diện cho phép, kiểm tra dữ liệu hữu hạn và phát hiện các phép tính tạo `NaN` hoặc vô cực.

Một pivot bằng 0 trong số học đang dùng cho biết thuật toán không thể tiếp tục theo nhánh chia đó. Nó không tự chứng minh ma trận lý tưởng trước mọi phép làm tròn là suy biến. Ngược lại, một pivot khác 0 chưa chứng minh nghiệm tính được đáng tin.

Không nên áp dụng duy nhất quy tắc `abs(pivot) < 10^-12` để kết luận suy biến cho mọi bài toán. Nếu nhân cả `A` và `b` với một hằng số, hệ có cùng nghiệm nhưng trị tuyệt đối pivot thay đổi. Đánh giá hạng số và độ tin cậy cần xét thang đo, độ chính xác dữ liệu và số điều kiện.

## 6. Điều kiện bài toán khác với ổn định thuật toán

### 6.1. Điều kiện: nghiệm nhạy đến mức nào?

Với một chuẩn ma trận cảm sinh tương ứng với chuẩn vector, số điều kiện là:

\[
\kappa(A)=\|A\|\,\|A^{-1}\|.
\]

Số điều kiện lớn cho biết có hướng nhiễu đầu vào mà nghiệm có thể thay đổi mạnh. Đây là tính chất của bài toán và cách đo, không chỉ của thuật toán giải.

Nếu `b` bị thay bởi \(b+\Delta b\), với `A` giữ nguyên:

\[
\frac{\|\Delta x\|}{\|x\|}
\le\kappa(A)\frac{\|\Delta b\|}{\|b\|},
\]

khi các đại lượng tương đối được xác định. Khi cả `A` bị nhiễu, đánh giá cần thêm điều kiện để nhiễu chưa làm mất tính khả nghịch; một dạng cận chứa mẫu số \(1-\kappa(A)\|\Delta A\|/\|A\|\).

### 6.2. Ổn định: thuật toán giải có làm phát sinh nhiễu nhỏ không?

Một cách đánh giá là hỏi liệu đầu ra \(\widehat x\) có giải đúng một hệ gần hệ ban đầu:

\[
(A+\Delta A)\widehat x=b+\Delta b,
\]

với các nhiễu nhỏ so với dữ liệu hay không. Đây là ý tưởng của **sai số ngược**.

Một thuật toán ổn định ngược vẫn có thể có sai số nghiệm lớn nếu hệ rất nhạy. Ngược lại, hệ điều kiện tốt vẫn có thể bị giải tệ bởi một thuật toán không phù hợp, như ví dụ pivot nhỏ ở trên.

| | Hệ điều kiện tốt | Hệ điều kiện xấu |
| --- | --- | --- |
| Thuật toán ổn định | Thường có nghiệm đáng tin nếu dữ liệu đủ chính xác | Cần xem kỹ sai số nghiệm và dữ liệu đầu vào |
| Thuật toán không ổn định | Có thể làm hỏng một bài toán vốn dễ | Cả độ nhạy và thuật toán đều gây khó khăn |

Tăng độ chính xác số học có thể giảm sai số tính toán. Nó không tự làm dữ liệu đo chính xác hơn hoặc thay đổi độ nhạy nội tại của mô hình.

## 7. Phần dư nhỏ chưa đủ để kết luận nghiệm gần đúng

Phần dư của một nghiệm tính được là:

\[
r=b-A\widehat x.
\]

Nếu tính trong số học chính xác và `A` khả nghịch:

\[
\widehat x-x=-A^{-1}r.
\]

Với \(b\ne0\), suy ra cận:

\[
\boxed{
\frac{\|\widehat x-x\|}{\|x\|}
\le\kappa(A)\frac{\|r\|}{\|b\|}
}.
\]

Cận này giải thích vai trò của số điều kiện: phần dư tương đối nhỏ có thể bị nhân với một hệ số rất lớn.

### Ví dụ một nghiệm xa nhưng phần dư nhỏ

Cho:

\[
A=\begin{bmatrix}1&1\\1&1+\delta\end{bmatrix},
\qquad
b=\begin{bmatrix}2\\2+\delta\end{bmatrix},
\qquad\delta=10^{-8}.
\]

Nghiệm chính xác là \(x=(1,1)^\top\). Xét ứng viên \(\widehat x=(2,0)^\top\):

\[
r=\begin{bmatrix}0\\\delta\end{bmatrix}.
\]

Trong chuẩn vô cực:

\[
\frac{\|r\|_\infty}{\|b\|_\infty}
=\frac{\delta}{2+\delta}\approx5\times10^{-9},
\]

nhưng:

\[
\frac{\|\widehat x-x\|_\infty}{\|x\|_\infty}=1.
\]

Phần dư rất nhỏ nhưng sai số nghiệm tương đối bằng 100%. Ta có:

\[
\kappa_\infty(A)=\frac{(2+\delta)^2}{\delta}
\approx4\times10^8,
\]

nên điều đó phù hợp với độ nhạy của hệ.

Nếu `δ` còn nhỏ hơn khả năng biểu diễn quanh 1, giá trị `1 + δ` có thể được lưu thành đúng 1. Ma trận được lưu khi ấy đã suy biến dù ma trận lý tưởng với `δ > 0` khả nghịch. Không thuật toán nào khôi phục phần thông tin đã mất nếu không có thêm dữ liệu đầu vào chính xác hơn.

## 8. Chuẩn hóa phần dư và đánh giá sai số ngược

Chỉ báo cáo \(\|r\|\) khó so sánh giữa các bài toán có thang đo khác nhau. Một chỉ số thường dùng là:

\[
\eta=
\frac{\|r\|}{\|A\|\|\widehat x\|+\|b\|}.
\]

Đây là phần dư được chuẩn hóa theo thang dữ liệu và liên quan trực tiếp đến đánh giá sai số ngược theo chuẩn. Cần dùng các chuẩn tương thích và xử lý rõ trường hợp mẫu số bằng 0.

Với dữ liệu có các hàng hoặc thành phần chênh lệch rất lớn, có thể xem xét chỉ số theo thành phần:

\[
\eta_{\mathrm{comp}}=
\max_i\frac{|r_i|}{(|A||\widehat x|+|b|)_i}.
\]

Ở đây trị tuyệt đối của ma trận và vector được lấy theo từng phần tử. Khi mẫu số ở một thành phần bằng 0, cần xử lý quy ước riêng: tử số cũng bằng 0 không tạo vi phạm; tử số khác 0 biểu thị không thể giải thích bằng một nhiễu tương đối hữu hạn theo thang đó.

Hai cách đo có thể đưa ra góc nhìn khác nhau. Chuẩn hóa toàn cục có thể che khuất một hàng nhỏ nhưng quan trọng nếu hàng khác có độ lớn vượt trội.

### Phần dư cũng là một phép tính hữu hạn

Khi nghiệm đã khá chính xác, phép trừ `b - A*xhat` có thể mất chữ số do các số gần nhau. Nếu cần đánh giá rất chặt, có thể tính phần dư bằng độ chính xác cao hơn hoặc kỹ thuật tích lũy phù hợp.

Nếu thuật toán ghi đè `A`, `b` trong lúc khử, cần giữ hoặc có khả năng truy cập dữ liệu gốc để tính phần dư của **hệ ban đầu**, không chỉ hệ tam giác sau biến đổi.

## 9. Co giãn dữ liệu và hiệu chỉnh lặp

### 9.1. Co giãn hàng và cột

Có thể biến đổi:

\[
D_r A D_c y=D_r b,
\qquad x=D_c y,
\]

với `Dr`, `Dc` là các ma trận đường chéo khả nghịch. Mục tiêu là đưa các hàng hoặc cột về thang hợp lý, giảm chênh lệch cực đoan và hỗ trợ tính toán.

Co giãn có thể cải thiện hành vi số và số điều kiện theo chuẩn đang dùng. Nó không phải phép chữa mọi độ nhạy nội tại. Khi đánh giá kết quả, cần đưa nghiệm về biến gốc và kiểm tra phần dư cùng yêu cầu sai số trong đơn vị gốc.

### 9.2. Hiệu chỉnh lặp

Sau khi có nghiệm ban đầu \(\widehat x\), thực hiện:

1. Tính phần dư \(r=b-A\widehat x\).
2. Dùng phân rã đã có để giải gần đúng \(Ad=r\).
3. Cập nhật \(\widehat x\leftarrow\widehat x+d\).
4. Đánh giá lại phần dư và điều kiện dừng.

Trong số học chính xác, nếu giải hệ hiệu chỉnh chính xác, `d` chính là phần cần bổ sung để đi đến nghiệm thật. Trong thực tế, các bước đều có sai số, nên hiệu quả phụ thuộc chất lượng phân rã, độ nhạy của hệ và độ chính xác dùng để tính phần dư, giải hiệu chỉnh và cập nhật.

Tính phần dư bằng độ chính xác cao hơn thường có ích. Tuy nhiên, hiệu chỉnh lặp có thể đình trệ hoặc không hội tụ nếu điều kiện không phù hợp. Không nên lặp vô hạn chỉ vì phần dư chưa đạt một ngưỡng phi thực tế.

Quy tắc dừng có thể kết hợp phần dư chuẩn hóa, kích thước hiệu chỉnh, số vòng tối đa và tín hiệu không còn cải thiện. Một hiệu chỉnh quá nhỏ để thay đổi biểu diễn của `xhat` là dấu hiệu đã chạm giới hạn của độ chính xác đang dùng.

## 10. Chọn phương pháp theo cấu trúc ma trận

| Cấu trúc hoặc yêu cầu | Phương pháp thường cân nhắc | Điểm cần chú ý |
| --- | --- | --- |
| Ma trận vuông đặc tổng quát | LU có pivot | Hoán vị, độ tăng phần tử và số điều kiện |
| Đối xứng xác định dương | Cholesky | Cần đúng giả thiết; phép tính hữu hạn có thể bộc lộ dữ liệu không còn xác định dương |
| Bình phương tối thiểu | QR | Tránh tạo phương trình chuẩn khi cần độ ổn định tốt |
| Gần thiếu hạng hoặc cần nghiệm chuẩn nhỏ nhất | SVD hoặc phương pháp có phát hiện hạng phù hợp | Ngưỡng hạng phải gắn với thang đo và độ chính xác dữ liệu |
| Ma trận lớn và thưa | Phân rã thưa hoặc phương pháp lặp phù hợp | Điền thêm phần tử, tiền điều kiện, chi phí nhân ma trận–vector |

Với bài toán bình phương tối thiểu và `A` có hạng cột đầy đủ:

\[
\kappa_2(A^\top A)=\kappa_2(A)^2.
\]

Vì vậy, chuyển sang phương trình chuẩn có thể làm độ nhạy trong tính toán xấu hơn đáng kể. Công thức đại số ngắn không nhất thiết là đường tính tốt nhất.

Không cần dùng một phương pháp tổng quát đắt nếu cấu trúc đã cho phép cách giải đơn giản, chẳng hạn hệ tam giác. Ngược lại, không nên giả sử đối xứng hoặc xác định dương chỉ vì điều đó làm thuật toán nhanh hơn.

## 11. Một quy trình đánh giá nghiệm có căn cứ

1. **Kiểm tra dữ liệu:** kích thước, giá trị hữu hạn, đơn vị và giả thiết về cấu trúc.
2. **Chọn phép giải:** tận dụng cấu trúc nhưng giữ các cơ chế ổn định phù hợp.
3. **Giữ dữ liệu tham chiếu cần thiết:** để đánh giá lại hệ gốc sau khi thuật toán ghi đè dữ liệu.
4. **Kiểm tra trạng thái thuật toán:** pivot, hội tụ, giá trị không hữu hạn và cảnh báo thiếu hạng.
5. **Tính phần dư chuẩn hóa:** dùng độ chính xác phù hợp với độ chặt cần đánh giá.
6. **Ước lượng số điều kiện:** không cần tạo toàn bộ nghịch đảo chỉ để làm việc này; có các phương pháp ước lượng từ phân rã.
7. **Diễn giải sai số nghiệm:** kết hợp phần dư hoặc sai số ngược với độ nhạy của hệ.
8. **Hiệu chỉnh hoặc tăng độ chính xác khi có căn cứ:** phân biệt giới hạn số học với dữ liệu đầu vào thiếu chính xác.
9. **Báo cáo giới hạn:** số chữ số in ra không đồng nghĩa số chữ số đáng tin.

Có thể dùng quy tắc kinh nghiệm \(\kappa u\) để nhận biết mức độ khó do làm tròn. Nếu tích này không nhỏ, khó kỳ vọng bảo đảm sai số tương đối nhỏ chỉ từ một phép giải ổn định ở độ chính xác đó. Đây là chỉ báo theo phân tích sai số, không phải phép đếm chữ số đúng tuyệt đối cho mọi vế phải.

## 12. Những kết luận dễ nhầm

- **“Định thức khác 0 nên nghiệm đáng tin.”** Khả nghịch không đồng nghĩa điều kiện tốt; định thức cũng phụ thuộc mạnh vào co giãn.
- **“Phần dư nhỏ nên nghiệm chính xác.”** Cần xét số điều kiện và thang đo.
- **“Pivot lớn nhất luôn bảo đảm chính xác.”** Pivot từng phần hỗ trợ ổn định nhưng không loại bỏ mọi độ tăng phần tử hoặc độ nhạy.
- **“Đổi sang độ chính xác cao sửa được mọi vấn đề.”** Nó không phục hồi dữ liệu gốc đã mất hoặc sửa mô hình sai.
- **“Sai số ngược nhỏ là thuật toán vô dụng vì không phải hệ gốc.”** Sai số ngược là thước đo hữu ích; hệ điều kiện tốt biến nó thành sai số tiến nhỏ.
- **“Tính nghịch đảo là cách giải tự nhiên nhất.”** Phân rã và thế thường phù hợp hơn khi mục tiêu là giải hệ.

## 13. Bài tập tự kiểm tra

1. Tự thực hiện ví dụ ma trận có phần tử `10^-4` bằng khử không pivot và có pivot, với mô hình ba chữ số có nghĩa. Sai số lớn xuất hiện ở bước nào?
2. Với ma trận chứa tham số `δ`, hãy tính `A^-1` bằng tay và suy ra công thức số điều kiện chuẩn vô cực đã nêu.
3. Một nghiệm có phần dư tương đối `10^-10`, còn số điều kiện khoảng `10^8`. Cận sai số nghiệm tương đối từ công thức phần dư là bao nhiêu? Cận đó có khẳng định sai số thực phải bằng giá trị ấy không?
4. Nếu nhân cả `A` và `b` với `10^9`, nghiệm có thay đổi không? Phần dư tuyệt đối và phần dư chuẩn hóa thay đổi thế nào?
5. Vì sao giải 100 hệ có cùng `A` nhưng khác `b` nên tái sử dụng phân rã? So sánh số bậc chi phí với việc phân rã lại 100 lần.
6. Hãy viết quy tắc dừng cho hiệu chỉnh lặp có cả giới hạn vòng lặp và kiểm tra không còn cải thiện.
7. Nếu `b = 0`, tại sao biểu thức phần dư tương đối chia cho `||b||` không dùng trực tiếp được? Cần chuyển sang thước đo nào theo mục tiêu đánh giá?

Giải hệ tuyến tính trên máy cần cả đại số lẫn phân tích sai số. Một nghiệm đáng tin phải được xem trong quan hệ với dữ liệu đầu vào, cách thực hiện phép giải, phần dư và độ nhạy của bài toán. Chỉ nhìn một vector có nhiều chữ số thập phân chưa đủ để đánh giá chất lượng phép tính.