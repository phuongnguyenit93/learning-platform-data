# Truy hồi chi phí phép nhân khi chia các toán hạng

Khi phân tích phép nhân số nguyên lớn, kích thước đầu vào cần đo bằng **độ dài bit**, không phải giá trị số của toán hạng. Hai số có giá trị rất lớn nhưng biểu diễn bằng \(n\) bit là hai đầu vào có kích thước \(n\). Các thuật toán nhân nhanh chia toán hạng thành những phần nhỏ, thực hiện một số phép nhân con rồi ghép kết quả. Số phép nhân con và chi phí cộng, trừ, dịch bit quyết định hệ thức truy hồi của thời gian chạy.

Ý tưởng này tạo ra một họ thuật toán với các truy hồi khác nhau: nhân kiểu phổ thông cần bốn phép nhân trên nửa độ dài; Karatsuba giảm còn ba; Toom-Cook chia thành nhiều phần hơn và tiếp tục giảm số phép nhân con tương đối. Giải đúng truy hồi giúp so sánh độ phức tạp theo bit và hiểu vì sao thư viện số nguyên lớn thường dùng nhiều thuật toán tùy kích thước toán hạng.

## 1. Mô hình kích thước và chi phí phép toán

Gọi \(n\) là số bit của mỗi toán hạng. Ta xét hai số nguyên không âm \(x,y\) có độ dài không quá \(n\) bit. Thời gian:

\[
T(n)
\]

là số thao tác bit cần để tính chính xác tích \(xy\).

Trong mô hình bit:

- Cộng hoặc trừ hai số có tối đa \(n\) bit tốn \(\Theta(n)\) thao tác bit.
- So sánh hai số có tối đa \(n\) bit tốn \(O(n)\) trong cách cài đặt tổng quát.
- Dịch trái \(k\) bit tương đương nhân với \(2^k\); nếu phải tạo biểu diễn kết quả tường minh, chi phí ghi kết quả bị chặn bởi \(O(n)\).
- Nhân hai số nhỏ hơn là bài toán con có chi phí phụ thuộc độ dài bit của chúng.

Giả sử phép cộng, trừ và ghép các khối trong một bước chia để trị có tổng chi phí \(\Theta(n)\). Đây là giả thiết chuẩn cho các truy hồi dưới đây. Nếu dùng mô hình từ máy với từ đủ lớn hoặc tính chi phí truy cập bộ nhớ riêng, cần nêu mô hình tương ứng.

Với toán hạng có độ dài khác nhau \(m\) và \(n\), thuật toán nhân phổ thông có chi phí \(O(mn)\). Để tập trung vào truy hồi chia đều, phần chính dưới đây xét hai toán hạng có độ dài cùng bậc \(n\). Có thể đệm thêm bit 0 để chia cân bằng; việc đệm không làm thay đổi bậc tiệm cận.

## 2. Chia toán hạng thành hai nửa

Chọn:

\[
B=2^m,\qquad m=\lceil n/2\rceil.
\]

Ta biểu diễn mỗi toán hạng thành hai khối:

\[
x=aB+b,\qquad y=cB+d,
\]

trong đó \(a,b,c,d\) có độ dài xấp xỉ \(n/2\) bit.

Khai triển tích:

\[
\begin{aligned}
xy
&=(aB+b)(cB+d)\\
&=acB^2+(ad+bc)B+bd.
\end{aligned}
\]

Sau khi tính các tích con, ta cần cộng và dịch các khối để tạo kết quả. Phép nhân đệ quy nằm trong các tích \(ac\), \(ad\), \(bc\), \(bd\); các thao tác còn lại tốn tuyến tính theo số bit.

## 3. Nhân chia để trị kiểu phổ thông

Nếu tính trực tiếp bốn tích con:

\[
ac,\quad ad,\quad bc,\quad bd,
\]

ta có bốn bài toán nhân với độ dài xấp xỉ \(n/2\). Cộng các kết quả và dịch khối tốn \(\Theta(n)\).

Truy hồi:

\[
\boxed{
T(n)=4T(\lceil n/2\rceil)+\Theta(n).
}
\]

Nếu bỏ qua làm tròn để giải tiệm cận:

\[
T(n)=4T(n/2)+\Theta(n).
\]

Theo định lý Master, \(a=4\), \(b=2\), nên:

\[
n^{\log_b a}=n^{\log_2 4}=n^2.
\]

Vì \(f(n)=\Theta(n)\) nhỏ hơn \(n^2\) một bậc đa thức, ta có:

\[
\boxed{T(n)\in\Theta(n^2).}
\]

Chia để trị ở đây chủ yếu tổ chức lại phép nhân. Nó chưa giảm số phép nhân con đủ nhiều để cải thiện bậc thời gian so với cách nhân phổ thông.

## 4. Karatsuba: giảm từ bốn phép nhân xuống ba

Karatsuba dùng một đẳng thức để tính \(ad+bc\) mà không cần thực hiện riêng cả hai tích chéo.

Tính ba tích:

\[
p=ac,\qquad q=bd,\qquad r=(a+b)(c+d).
\]

Khai triển \(r\):

\[
r=ac+ad+bc+bd.
\]

Suy ra:

\[
\boxed{ad+bc=r-p-q.}
\]

Thay vào công thức tích:

\[
\boxed{
xy=pB^2+(r-p-q)B+q.
}
\]

Ta chỉ cần ba phép nhân đệ quy:

- \(ac\).
- \(bd\).
- \((a+b)(c+d)\).

Các phép cộng và trừ để tạo \(a+b\), \(c+d\), \(r-p-q\), rồi ghép kết quả đều tốn \(O(n)\) thao tác bit. Dù \(a+b\) có thể cần thêm một bit so với mỗi nửa, kích thước của nó vẫn là \(O(n/2)\), không làm thay đổi bậc truy hồi.

### Truy hồi Karatsuba

Với ba phép nhân con có kích thước xấp xỉ \(n/2\):

\[
\boxed{
T(n)=3T(\lceil n/2\rceil)+\Theta(n).
}
\]

Bỏ qua làm tròn:

\[
T(n)=3T(n/2)+\Theta(n).
\]

Theo định lý Master:

\[
n^{\log_2 3}\approx n^{1.585}.
\]

Vì \(f(n)=\Theta(n)\) nhỏ hơn \(n^{\log_2 3}\) một bậc đa thức, suy ra:

\[
\boxed{T(n)\in\Theta(n^{\log_2 3}).}
\]

Karatsuba cải thiện bậc từ \(\Theta(n^2)\) xuống khoảng \(\Theta(n^{1.585})\) thao tác bit trong mô hình này.

## 5. Giải truy hồi bằng cây đệ quy

Với truy hồi:

\[
T(n)=aT(n/b)+cn,
\]

ở mỗi mức, mỗi bài toán sinh ra \(a\) bài toán con có kích thước \(n/b\). Ở mức \(i\):

- Có \(a^i\) bài toán con.
- Mỗi bài toán có kích thước \(n/b^i\).
- Chi phí không đệ quy trên mỗi bài toán là \(c(n/b^i)\).

Tổng chi phí mức \(i\):

\[
a^i\cdot c\frac{n}{b^i}
=cn\left(\frac ab\right)^i.
\]

Chiều sâu cây xấp xỉ \(\log_b n\), và số lá là:

\[
a^{\log_b n}=n^{\log_b a}.
\]

### Cây của nhân phổ thông

Với \(a=4,b=2\), chi phí mỗi mức là:

\[
cn(4/2)^i=cn2^i.
\]

Chi phí tăng theo cấp số nhân và mức cuối chi phối tổng:

\[
T(n)=\Theta(n^2).
\]

### Cây của Karatsuba

Với \(a=3,b=2\), chi phí mỗi mức là:

\[
cn(3/2)^i.
\]

Chi phí cũng tăng theo cấp số nhân, nhưng số lá chỉ là:

\[
n^{\log_2 3}.
\]

Do đó:

\[
T(n)=\Theta(n^{\log_2 3}).
\]

Hai thuật toán có cùng chi phí tuyến tính cho công việc ghép ở mỗi nút, nhưng số nhánh đệ quy khác nhau tạo ra số lượng lá khác nhau và quyết định bậc thời gian.

## 6. Toom-Cook: chia thành nhiều khối

Karatsuba chia mỗi toán hạng thành hai khối và dùng ba phép nhân con. Toom-Cook tổng quát hóa ý tưởng này: chia mỗi toán hạng thành \(k\) khối, xem các khối là hệ số của đa thức rồi dùng nội suy.

Chọn cơ số khối \(B=2^m\), biểu diễn:

\[
x=x_0+x_1B+\cdots+x_{k-1}B^{k-1},
\]

\[
y=y_0+y_1B+\cdots+y_{k-1}B^{k-1}.
\]

Đặt:

\[
P(t)=\sum_{i=0}^{k-1}x_it^i,\qquad
Q(t)=\sum_{i=0}^{k-1}y_it^i.
\]

Khi đó:

\[
xy=P(B)Q(B).
\]

Tích đa thức \(R(t)=P(t)Q(t)\) có bậc không quá \(2k-2\). Vì vậy, có thể xác định \(R\) từ \(2k-1\) giá trị tại các điểm phân biệt:

\[
R(t_j)=P(t_j)Q(t_j).
\]

Mỗi giá trị cần một phép nhân hai số có độ dài xấp xỉ \(n/k\) bit. Sau đó dùng nội suy để tìm hệ số của \(R\), rồi đánh giá tại \(B\) để thu được \(xy\).

Với \(k\) cố định, số phép cộng, trừ, nhân với hằng số và nội suy có chi phí tuyến tính theo \(n\). Do đó truy hồi có dạng:

\[
\boxed{
T(n)=(2k-1)T(\lceil n/k\rceil)+\Theta(n).
}
\]

Theo định lý Master:

\[
\boxed{
T(n)\in\Theta\left(n^{\log_k(2k-1)}\right)
}
\]

với \(k\) cố định và các phép toán trên hệ số được xử lý trong thời gian tuyến tính theo độ dài bit.

### Trường hợp Toom-3

Toom-3 chia mỗi toán hạng thành ba khối và cần năm phép nhân con:

\[
T(n)=5T(n/3)+\Theta(n).
\]

Vì:

\[
\log_3 5\approx1.465,
\]

nên:

\[
T(n)\in\Theta(n^{1.465}).
\]

Số phép nhân đệ quy ít hơn so với việc nhân mọi cặp khối trực tiếp, nhưng bước đánh giá và nội suy phức tạp hơn Karatsuba.

## 7. So sánh các truy hồi

| Phương pháp | Số phép nhân con | Kích thước mỗi phần con | Truy hồi | Bậc thời gian |
|---|---:|---:|---|---|
| Chia hai khối trực tiếp | 4 | \(n/2\) | \(4T(n/2)+\Theta(n)\) | \(\Theta(n^2)\) |
| Karatsuba | 3 | \(n/2\) | \(3T(n/2)+\Theta(n)\) | \(\Theta(n^{1.585})\) |
| Toom-3 | 5 | \(n/3\) | \(5T(n/3)+\Theta(n)\) | \(\Theta(n^{1.465})\) |
| Toom-\(k\) | \(2k-1\) | \(n/k\) | \((2k-1)T(n/k)+\Theta(n)\) | \(\Theta(n^{\log_k(2k-1)})\) |

Các bậc trên giả sử \(k\) cố định và chi phí ngoài các phép nhân con là tuyến tính theo số bit. Khi thay đổi \(k\), hằng số ẩn và chi phí nội suy cũng thay đổi; số mũ nhỏ hơn không tự động đồng nghĩa chạy nhanh hơn trên mọi kích thước đầu vào.

## 8. Xử lý kích thước lẻ và trường hợp cơ sở

Trong cài đặt, \(n\) có thể không chia hết cho \(2\) hoặc \(k\). Khi đó, kích thước các khối chênh nhau tối đa một vài bit. Có thể đệm thêm bit 0 để đạt kích thước chia đều hoặc dùng:

\[
T(n)=aT(\lceil n/b\rceil)+O(n).
\]

Việc thay \(n/b\) bằng \(\lceil n/b\rceil\) không làm thay đổi bậc tiệm cận.

Đệ quy phải dừng ở một ngưỡng \(n_0\). Khi \(n\le n_0\), thuật toán dùng nhân phổ thông hoặc một phép nhân máy có chi phí phù hợp:

\[
T(n)=
\begin{cases}
\Theta(n^2),&n\le n_0\text{ theo nhân phổ thông},\\
aT(\lceil n/b\rceil)+\Theta(n),&n>n_0.
\end{cases}
\]

Ngưỡng \(n_0\) ảnh hưởng hằng số thực tế nhưng không thay đổi bậc tiệm cận khi \(n_0\) là hằng số.

## 9. Khi chi phí cộng không còn tuyến tính

Các truy hồi trên giả định phép cộng, trừ, dịch và ghép khối tốn \(O(n)\). Nếu thuật toán con làm việc trên các biểu diễn khác hoặc cần chuẩn hóa hệ số có độ dài lớn hơn, phải cập nhật chi phí ngoài đệ quy.

Dạng tổng quát:

\[
T(n)=aT(n/b)+g(n),
\]

trong đó \(g(n)\) là tổng chi phí không đệ quy. Định lý Master phải được áp dụng với đúng \(g(n)\), không nên mặc định luôn là \(\Theta(n)\).

Ví dụ, nếu \(g(n)=\Theta(n\log n)\), ta so sánh nó với:

\[
n^{\log_b a}.
\]

Nếu \(a=b\), số mũ đệ quy là 1 và chi phí \(n\log n\) lớn hơn \(n\) một thừa số logarit. Khi đó:

\[
T(n)=\Theta(n\log^2 n)
\]

theo trường hợp tương ứng của định lý Master.

## 10. Từ truy hồi đến lựa chọn thuật toán thực tế

Một thư viện số nguyên lớn thường dùng thuật toán lai:

1. Với toán hạng ngắn, nhân phổ thông có hằng số nhỏ và ít cấp phát.
2. Khi toán hạng lớn hơn một ngưỡng, chuyển sang Karatsuba.
3. Với số rất lớn, có thể chuyển sang Toom-Cook hoặc phương pháp dựa trên biến đổi Fourier.

Lý do là mỗi phương pháp có chi phí cố định khác nhau. Karatsuba có số mũ tốt hơn nhân phổ thông nhưng phải tạo các tổng trung gian. Toom-Cook giảm số mũ thêm nữa nhưng nội suy tốn nhiều phép toán và bộ nhớ tạm. Trên đầu vào nhỏ, hằng số chi phí có thể lấn át lợi ích của số mũ.

Khi đánh giá một cài đặt thực tế, cần đo:

- Ngưỡng chuyển thuật toán.
- Số bit của toán hạng, không chỉ số chữ số thập phân hiển thị.
- Chi phí cấp phát và sao chép vùng nhớ.
- Bộ nhớ tạm của từng tầng đệ quy.
- Chi phí chuẩn hóa dấu và kết quả.

## 11. Bộ nhớ và độ sâu đệ quy

Truy hồi thời gian không tự động cho biết bộ nhớ. Nếu mỗi lời gọi giữ các khối đầu vào và kết quả trung gian cho đến khi các lời gọi con kết thúc, bộ nhớ phụ có thể lớn hơn mức cần thiết.

Với chia đôi đệ quy sâu \(\Theta(\log n)\), ngăn xếp lời gọi cần \(\Theta(\log n)\) khung. Tuy nhiên, mỗi khung có thể giữ các vùng dữ liệu \(O(n)\) nếu không giải phóng hoặc tái sử dụng bộ nhớ đúng cách. Cách tổ chức bộ nhớ ảnh hưởng đến đỉnh sử dụng thực tế.

Karatsuba thường cần các vùng tạm cho \(a+b\), \(c+d\), các tích con và kết quả ghép. Một cài đặt có thể tái sử dụng bộ đệm để giảm cấp phát. Vì vậy, khi báo cáo độ phức tạp, nên nêu riêng:

- Thời gian bit.
- Bộ nhớ phụ theo bit.
- Độ sâu đệ quy.
- Chi phí cấp phát và sao chép nếu mô hình yêu cầu.

## 12. Quy trình lập và giải truy hồi cho phép nhân

Khi phân tích một thuật toán nhân chia để trị, thực hiện theo các bước:

1. Đặt \(n\) là độ dài bit của toán hạng.
2. Viết biểu diễn chia khối của từng toán hạng.
3. Đếm số phép nhân đệ quy \(a\).
4. Xác định kích thước mỗi toán hạng con \(n/b\).
5. Đếm chi phí cộng, trừ, dịch, nội suy và ghép kết quả thành \(g(n)\).
6. Lập truy hồi \(T(n)=aT(n/b)+g(n)\).
7. Xác định trường hợp cơ sở và cách xử lý kích thước không chia hết.
8. Dùng định lý Master hoặc cây đệ quy để giải.
9. Nêu rõ kết quả là độ phức tạp theo bit và kiểm tra riêng bộ nhớ.

## 13. Những lỗi thường gặp

- **Dùng giá trị số thay cho độ dài bit:** đầu vào \(2^n\) có giá trị rất lớn nhưng chỉ cần \(n+1\) bit.
- **Đếm sai số phép nhân con:** Karatsuba dùng ba phép nhân, không phải bốn tích trực tiếp.
- **Bỏ chi phí cộng và ghép:** chúng tạo thành số hạng ngoài đệ quy \(g(n)\).
- **Coi phép cộng số nguyên lớn là \(O(1)\):** trong mô hình bit, cộng hai số \(n\) bit tốn \(O(n)\).
- **Áp dụng Master với sai kích thước phần con:** Toom-\(k\) có phần con cỡ \(n/k\), không phải \(n/2\).
- **Bỏ qua ngưỡng cơ sở:** công thức truy hồi chỉ có ý nghĩa khi có trường hợp dừng.
- **Nhầm số mũ thấp hơn với luôn nhanh hơn:** hằng số và chi phí nội suy quyết định điểm chuyển trong thực tế.
- **Suy ra bộ nhớ từ thời gian:** phải phân tích riêng vùng tạm và ngăn xếp đệ quy.
- **Không nêu giả thiết \(k\) cố định:** công thức Toom-\(k\) ở trên giả sử số khối không tăng theo \(n\).

Truy hồi chi phí phép nhân xuất phát từ hai câu hỏi: mỗi lần chia sinh ra bao nhiêu phép nhân con và phần công việc còn lại tốn bao nhiêu bit operations. Nhân trực tiếp chia hai khối tạo bốn lời gọi; Karatsuba dùng một đẳng thức để giảm còn ba; Toom-Cook tổng quát hóa bằng nội suy trên nhiều khối. Khi mô hình hóa đúng độ dài bit và giải đúng truy hồi, ta thu được các cận \(\Theta(n^2)\), \(\Theta(n^{\log_2 3})\) và \(\Theta(n^{\log_k(2k-1)})\), đồng thời thấy rõ đánh đổi giữa số mũ, hằng số và bộ nhớ.
