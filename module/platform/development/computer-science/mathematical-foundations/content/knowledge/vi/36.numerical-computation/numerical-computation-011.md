# Tích phân số và sự cân bằng giữa bước lưới với sai số

Tích phân xác định biểu diễn tổng tích lũy liên tục, nhưng nhiều hàm trong khoa học và kỹ thuật không có nguyên hàm dạng đóng hoặc việc tính tích phân giải tích quá khó. **Tích phân số** thay tích phân bằng một tổng hữu hạn các giá trị hàm tại những điểm được chọn. Độ chính xác phụ thuộc vào quy tắc lấy mẫu, kích thước bước lưới, độ trơn của hàm và sai số tính toán trên máy.

Giảm bước lưới thường làm sai số rời rạc nhỏ đi, nhưng số điểm cần tính tăng lên. Khi số phép toán tăng, chi phí tính toán và sai số làm tròn tích lũy cũng có thể tăng. Vì vậy, chọn bước nhỏ nhất có thể không phải lúc nào cũng cho kết quả tốt nhất. Ta cần cân bằng sai số cắt cụt, sai số làm tròn, chi phí và độ chính xác mục tiêu.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, chủ đề này kết nối giới hạn, xấp xỉ hàm, tổng Riemann và phân tích sai số. Bài học xây dựng các quy tắc hình chữ nhật, trung điểm, hình thang và Simpson; phân tích bậc hội tụ; ước lượng sai số; giải thích sự cân bằng giữa bước lưới và sai số; rồi trình bày cách chọn bước, tinh chỉnh thích nghi và kiểm tra kết quả.

## 1. Tích phân xác định và ý tưởng xấp xỉ

Cho hàm \(f\) khả tích trên đoạn \([a,b]\). Tích phân xác định:

\[
I=\int_a^b f(x)\,dx
\]

có thể được hiểu là giới hạn của các tổng Riemann khi độ rộng lớn nhất của các khoảng con tiến về 0.

Chia đoạn \([a,b]\) thành \(n\) khoảng con bằng nhau, bước lưới là:

\[
\boxed{h=\frac{b-a}{n}}
\]

Các nút lưới:

\[
x_i=a+ih,\qquad i=0,1,\ldots,n
\]

Một quy tắc tích phân số có dạng tổng có trọng số:

\[
\boxed{
Q_h=\sum_{i=0}^{n}w_i f(x_i)
}
\]

trong đó \(w_i\) là các trọng số phụ thuộc phương pháp và bước lưới. Một số phương pháp lấy mẫu tại nút lưới; phương pháp trung điểm lấy mẫu ở giữa mỗi khoảng con.

Sai số tuyệt đối của xấp xỉ:

\[
E=I-Q_h
\]

và độ lớn sai số:

\[
|E|=\left|I-Q_h\right|
\]

Nếu \(I\ne0\), sai số tương đối là:

\[
E_{rel}=\frac{|I-Q_h|}{|I|}
\]

Khi tích phân gần 0 do triệt tiêu giữa phần dương và âm, sai số tương đối có thể rất lớn dù sai số tuyệt đối nhỏ. Khi đó cần báo cáo sai số tuyệt đối hoặc một thang đo tham chiếu phù hợp.

## 2. Quy tắc hình chữ nhật

Ý tưởng đơn giản nhất là thay diện tích dưới đồ thị trên mỗi khoảng con bằng diện tích một hình chữ nhật.

### 2.1. Hình chữ nhật trái

Lấy giá trị hàm tại đầu trái mỗi khoảng:

\[
\boxed{
L_n=h\sum_{i=0}^{n-1}f(x_i)
}
\]

Với hàm tăng, các hình chữ nhật trái thường nằm dưới đồ thị; với hàm giảm, chúng thường nằm trên đồ thị. Đây là nhận xét về dấu sai số trong các điều kiện đơn điệu tương ứng, không phải kết luận cho mọi hàm.

### 2.2. Hình chữ nhật phải

Lấy giá trị tại đầu phải:

\[
\boxed{
R_n=h\sum_{i=1}^{n}f(x_i)
}
\]

Với hàm tăng, hình chữ nhật phải thường nằm trên đồ thị; với hàm giảm, chúng thường nằm dưới đồ thị.

### 2.3. Bậc sai số

Nếu \(f\) có đạo hàm bậc nhất bị chặn và đủ trơn, quy tắc trái/phải ghép có sai số toàn cục:

\[
|I-L_n|=O(h),\qquad |I-R_n|=O(h)
\]

Ký hiệu \(O(h)\) có nghĩa tồn tại hằng số \(C\), không phụ thuộc \(h\) đủ nhỏ, sao cho sai số không vượt quá \(Ch\).

Muốn giảm sai số xấp xỉ 10 lần bằng cách giảm bước lưới, quy tắc bậc một thường cần tăng số khoảng con xấp xỉ 10 lần.

## 3. Quy tắc trung điểm

Trên mỗi khoảng \([x_i,x_{i+1}]\), quy tắc trung điểm lấy giá trị tại:

\[
m_i=\frac{x_i+x_{i+1}}2
\]

Tổng ghép:

\[
\boxed{
M_n=h\sum_{i=0}^{n-1}f\left(x_i+\frac h2\right)
}
\]

Phương pháp dùng một điểm ở giữa mỗi khoảng con. Với hàm đủ trơn, sai số bậc hai:

\[
|I-M_n|=O(h^2)
\]

Nếu \(f''\) liên tục và:

\[
|f''(x)|\le M_2,\qquad a\le x\le b
\]

thì có cận:

\[
\boxed{
|I-M_n|
\le
\frac{(b-a)h^2}{24}M_2
}
\]

Trung điểm thường chính xác hơn hình chữ nhật trái/phải với cùng số khoảng con khi hàm trơn, vì các sai số bậc nhất được triệt tiêu trong xấp xỉ đối xứng.

## 4. Quy tắc hình thang

Trên mỗi khoảng con, quy tắc hình thang thay đồ thị bằng đoạn thẳng nối hai đầu mút. Diện tích hình thang trên khoảng thứ \(i\):

\[
\frac h2[f(x_i)+f(x_{i+1})]
\]

Cộng các khoảng:

\[
\boxed{
T_n=
h\left[
\frac12f(x_0)
+\sum_{i=1}^{n-1}f(x_i)
+\frac12f(x_n)
\right]
}
\]

Nếu \(f\) có đạo hàm bậc hai liên tục và:

\[
|f''(x)|\le M_2
\]

thì sai số toàn cục thỏa:

\[
\boxed{
|I-T_n|
\le
\frac{(b-a)h^2}{12}M_2
}
\]

Do đó:

\[
|I-T_n|=O(h^2)
\]

Quy tắc hình thang cũng là công thức Newton–Cotes ghép. Với hàm lồi, đoạn dây cung nằm phía trên đồ thị; với hàm lõm, nó nằm phía dưới, nên dấu sai số có thể suy ra trong trường hợp hàm có tính lồi/lõm trên toàn đoạn.

## 5. Quy tắc Simpson

Quy tắc Simpson xấp xỉ hàm bằng đa thức bậc hai đi qua ba điểm liên tiếp. Trên một cặp khoảng con có độ rộng \(h\), công thức là:

\[
\int_{x_0}^{x_2}f(x)\,dx
\approx
\frac h3[f(x_0)+4f(x_1)+f(x_2)]
\]

Với quy tắc Simpson ghép, số khoảng con \(n\) phải là số chẵn. Công thức:

\[
\boxed{
S_n=
\frac h3
\left[
f(x_0)+f(x_n)
+4\sum_{\substack{i=1\\i\text{ lẻ}}}^{n-1}f(x_i)
+2\sum_{\substack{i=2\\i\text{ chẵn}}}^{n-2}f(x_i)
\right]
}
\]

Nếu \(f\) có đạo hàm bậc bốn liên tục và:

\[
|f^{(4)}(x)|\le M_4
\]

thì sai số ghép có cận:

\[
\boxed{
|I-S_n|
\le
\frac{(b-a)h^4}{180}M_4
}
\]

Vì vậy:

\[
|I-S_n|=O(h^4)
\]

Simpson có bậc hội tụ cao hơn trung điểm và hình thang khi hàm đủ trơn. Tuy nhiên, nếu hàm có điểm gãy, đạo hàm bậc cao không tồn tại hoặc có kỳ dị, lợi thế bậc bốn có thể mất đi.

### 5.1. Vì sao Simpson chính xác với đa thức bậc ba?

Quy tắc Simpson trên một cặp khoảng con có độ chính xác đại số đến bậc ba: nó tính đúng tích phân của mọi đa thức có bậc không quá 3. Dù công thức nội suy dùng đa thức bậc hai, tính đối xứng làm sai số của thành phần bậc ba triệt tiêu.

Tính chất này giải thích vì sao sai số đầu tiên phụ thuộc đạo hàm bậc bốn.

## 6. Ví dụ so sánh các quy tắc

Xét tích phân:

\[
I=\int_0^1x^2\,dx=\frac13
\]

Chọn \(n=2\) khoảng con, nên \(h=1/2\).

Các giá trị hàm:

\[
f(0)=0,\quad f(1/4)=1/16,\quad
f(1/2)=1/4,\quad f(3/4)=9/16,\quad f(1)=1
\]

Với hình thang ghép:

\[
T_2=\frac12
\left[
\frac12f(0)+f(1/2)+\frac12f(1)
\right]
=\frac38
\]

Sai số tuyệt đối:

\[
|I-T_2|=\left|\frac13-\frac38\right|=\frac1{24}
\]

Với trung điểm ghép:

\[
M_2=\frac12
\left[
f(1/4)+f(3/4)
\right]
=\frac5{16}
\]

Sai số tuyệt đối:

\[
|I-M_2|=\left|\frac13-\frac5{16}\right|=\frac1{48}
\]

Với Simpson, \(n=2\) là số khoảng con chẵn hợp lệ:

\[
S_2=\frac{1/2}{3}
\left[
f(0)+4f(1/2)+f(1)
\right]
=\frac13
\]

Simpson cho kết quả chính xác vì hàm \(x^2\) là đa thức bậc hai.

Ví dụ này minh họa bậc chính xác của từng phương pháp. Nó không có nghĩa Simpson luôn chính xác với mọi hàm hoặc mọi lưới.

## 7. Bậc hội tụ và tác động của bước lưới

Với hàm đủ trơn, sai số rời rạc toàn cục thường có dạng:

\[
\boxed{|E_{disc}(h)|\approx C h^p}
\]

Trong đó:

- \(h\) là bước lưới.
- \(p\) là bậc hội tụ của phương pháp.
- \(C\) phụ thuộc hàm, đoạn tích phân và phương pháp.

Các bậc điển hình:

| Phương pháp ghép | Bậc sai số toàn cục |
|---|---:|
| Hình chữ nhật trái/phải | \(O(h)\) |
| Trung điểm | \(O(h^2)\) |
| Hình thang | \(O(h^2)\) |
| Simpson ghép | \(O(h^4)\) |

Nếu giảm \(h\) một nửa, sai số rời rạc kỳ vọng giảm xấp xỉ:

- Một nửa với phương pháp bậc 1.
- Một phần tư với phương pháp bậc 2.
- Một phần mười sáu với phương pháp bậc 4.

Các tỷ lệ này mô tả miền tiệm cận khi \(h\) đủ nhỏ và giả thiết trơn được thỏa mãn. Ở lưới quá thô, sai số có thể chưa tuân theo tỷ lệ dự đoán.

## 8. Phân rã các nguồn sai số

Kết quả tính toán số không chỉ chịu sai số do quy tắc tích phân. Có thể phân biệt một số nguồn:

### 8.1. Sai số rời rạc hoặc sai số cắt cụt

Đây là sai khác giữa tích phân chính xác và quy tắc tích phân được tính bằng số học chính xác:

\[
E_{disc}=I-Q_h
\]

Nó xuất hiện vì ta thay tích phân liên tục bằng một số hữu hạn điểm lấy mẫu. Với phương pháp bậc \(p\), sai số thường giảm theo \(h^p\).

### 8.2. Sai số làm tròn

Máy tính biểu diễn số thực bằng số hữu hạn bit. Nhiều phép toán không thể biểu diễn chính xác, nên kết quả được làm tròn.

Nếu có \(N\) phép cộng tuần tự, sai số tích lũy trong trường hợp xấu có thể tăng theo số phép cộng. Vì \(N\approx(b-a)/h\), giảm \(h\) làm số phép toán tăng.

### 8.3. Sai số đánh giá hàm

Giá trị \(f(x_i)\) cũng có thể được tính gần đúng. Nếu hàm được tính qua thuật toán phức tạp, sai số của hàm có thể truyền vào tổng tích phân.

### 8.4. Sai số dữ liệu và mô hình

Các tham số đầu vào, dữ liệu đo hoặc mô hình hàm có thể không chính xác. Giảm bước lưới không sửa được sai lệch của dữ liệu hoặc mô hình.

### 8.5. Sai số tổng

Một mô hình khái niệm:

\[
\boxed{
E_{total}
=
E_{disc}+E_{round}+E_{eval}+E_{data}
}
\]

Đây là tổng sai số có dấu theo phân rã đã chọn. Khi chỉ cần cận độ lớn, có thể dùng bất đẳng thức tam giác:

\[
|E_{total}|
\le
|E_{disc}|+|E_{round}|+|E_{eval}|+|E_{data}|
\]

Các thành phần có thể tương tác và không nhất thiết độc lập. Mô hình này dùng để tổ chức phân tích, không phải lúc nào cũng cho một công thức chính xác duy nhất.

## 9. Vì sao giảm bước lưới không luôn tốt hơn?

Với \(h=(b-a)/n\), giảm \(h\) làm tăng số khoảng con \(n\). Điều này có hai tác động trái chiều:

1. Sai số rời rạc thường giảm vì quy tắc xấp xỉ đồ thị bằng các đoạn hoặc đa thức trên khoảng nhỏ hơn.
2. Số lần đánh giá hàm và số phép cộng tăng, làm tăng thời gian, bộ nhớ (nếu lưu mẫu) và nguy cơ tích lũy sai số làm tròn.

Trong số học dấu phẩy động, mô hình gần đúng cho sai số tổng đôi khi được biểu diễn:

\[
\boxed{
E(h)\approx C_1h^p+C_2\frac{\varepsilon_{mach}}h
}
\]

Trong đó:

- \(C_1h^p\) đại diện sai số rời rạc.
- \(\varepsilon_{mach}\) là độ chính xác máy.
- \(C_2\varepsilon_{mach}/h\) là mô hình bảo thủ cho sai số tích lũy khi số phép toán tăng theo \(1/h\).

Đây là mô hình phân tích đơn giản, không phải cận phổ quát cho mọi cách cài đặt. Cách cộng, tính trọng số, đánh giá hàm và cấu trúc dữ liệu có thể làm thành phần làm tròn thay đổi. Cộng bù hoặc cộng theo cặp thường giảm sai số cộng dồn so với cộng tuần tự đơn giản.

Mô hình cho thấy khi \(h\) giảm, thành phần thứ nhất đi xuống còn thành phần thứ hai có thể đi lên. Vì vậy có thể tồn tại một bước lưới tối ưu cân bằng hai nguồn sai số.

## 10. Ước lượng bước lưới cân bằng

Xét mô hình:

\[
E(h)\approx C_1h^p+C_2\frac{\varepsilon_{mach}}h
\]

với \(C_1,C_2>0\), \(p>0\). Để tìm điểm cực tiểu của mô hình, lấy đạo hàm theo \(h\):

\[
E'(h)=pC_1h^{p-1}
-C_2\varepsilon_{mach}h^{-2}
\]

Đặt \(E'(h)=0\):

\[
pC_1h^{p-1}
=
C_2\varepsilon_{mach}h^{-2}
\]

Suy ra:

\[
pC_1h^{p+1}=C_2\varepsilon_{mach}
\]

Do đó:

\[
\boxed{
h_{opt}
=
\left(
\frac{C_2\varepsilon_{mach}}{pC_1}
\right)^{1/(p+1)}
}
\]

Công thức cho thấy bước cân bằng phụ thuộc vào bậc phương pháp, độ chính xác máy và hằng số sai số của bài toán.

### 10.1. Ý nghĩa theo bậc phương pháp

Bỏ qua các hằng số phụ thuộc bài toán:

\[
h_{opt}=O\left(
\varepsilon_{mach}^{1/(p+1)}
\right)
\]

Ví dụ:

- Phương pháp bậc 1: \(h_{opt}\) có tỷ lệ theo \(\varepsilon_{mach}^{1/2}\).
- Phương pháp bậc 2: tỷ lệ theo \(\varepsilon_{mach}^{1/3}\).
- Phương pháp bậc 4: tỷ lệ theo \(\varepsilon_{mach}^{1/5}\).

Đây là quy luật từ mô hình sai số đơn giản. Trong thực hành, không nên lấy công thức này làm bước lưới cố định nếu chưa ước lượng \(C_1,C_2\) và kiểm tra sai số thực tế.

### 10.2. Vì sao phương pháp bậc cao có thể dùng lưới thô hơn?

Với cùng một mức sai số rời rạc, phương pháp bậc cao thường cần ít khoảng con hơn khi hàm đủ trơn. Điều này giảm số lần đánh giá hàm và có thể giảm chi phí.

Nhưng phương pháp bậc cao thường yêu cầu nhiều giá trị hàm hơn trên mỗi quy tắc, điều kiện trơn mạnh hơn và có thể nhạy hơn với kỳ dị hoặc dao động. Chọn phương pháp phải dựa trên cả cấu trúc hàm lẫn chi phí đánh giá.

## 11. Sai số làm tròn trong tổng tích phân

Một quy tắc tích phân ghép thường có dạng:

\[
Q_h=h\sum_{i=0}^{n}w_i f(x_i)
\]

với các trọng số \(w_i\) có độ lớn hữu hạn. Nếu tính tổng tuần tự, mỗi phép cộng có thể tạo ra một sai số làm tròn. Khi số hạng lớn, các sai số có thể tích lũy.

Mô hình số học dấu phẩy động chuẩn cho một phép toán:

\[
fl(a\circ b)=(a\circ b)(1+\delta),
\qquad |\delta|\le\varepsilon_{mach}
\]

với \(\circ\) là phép toán được hỗ trợ và bỏ qua các trường hợp tràn, hụt dưới hoặc số không chuẩn.

Đối với tổng \(s=\sum_{i=1}^{N}y_i\), cận sai số tương đối của cộng tuần tự thường có hệ số:

\[
\gamma_{N-1}
=
\frac{(N-1)\varepsilon_{mach}}
{1-(N-1)\varepsilon_{mach}}
\]

khi \((N-1)\varepsilon_{mach}<1\). Sai số tuyệt đối được chặn theo cỡ:

\[
|\widehat s-s|
\lesssim
\gamma_{N-1}\sum_{i=1}^{N}|y_i|
\]

Với \(N\) tỷ lệ \(1/h\), hệ số này có thể tăng theo \(1/h\). Đây là một cơ sở cho thành phần \(C_2\varepsilon_{mach}/h\) trong mô hình cân bằng ở phần trước.

Nếu các số hạng dương và âm triệt tiêu mạnh, tổng điều kiện kém: tổng trị tuyệt đối có thể lớn hơn nhiều so với trị tuyệt đối của tổng. Khi đó sai số tương đối của kết quả có thể lớn dù sai số tuyệt đối của phép cộng nhỏ.

### 11.1. Cộng bù Kahan

Cộng bù Kahan theo dõi một biến hiệu chỉnh để giữ lại phần nhỏ bị mất khi cộng:

~~~text
sum = 0
correction = 0

for each value y:
    adjusted = y - correction
    temporary = sum + adjusted
    correction = (temporary - sum) - adjusted
    sum = temporary
~~~

Phương pháp này thường giảm sai số tích lũy trong tổng dài, dù không loại bỏ mọi nguồn sai số và không thay thế việc phân tích điều kiện của bài toán.

### 11.2. Cộng theo cặp

Cộng theo cặp (pairwise summation) chia dãy số thành hai nửa, tính tổng mỗi nửa rồi cộng hai kết quả. Độ sâu cộng giảm từ \(O(N)\) xuống \(O(\log N)\), thường cải thiện độ chính xác so với cộng tuần tự.

Đối với tích phân số, có thể dùng cộng bù hoặc cộng theo cặp để kiểm soát sai số tổng khi số điểm lưới lớn.

## 12. Ước lượng sai số bằng tinh chỉnh lưới

Trong nhiều bài toán, ta không biết tích phân chính xác hoặc đạo hàm bậc cao để dùng cận lý thuyết. Có thể ước lượng sai số bằng cách tính trên hai lưới có độ phân giải khác nhau.

Giả sử một phương pháp có khai triển sai số:

\[
Q_h=I+Ch^p+O(h^{p+1})
\]

và tính thêm trên lưới có bước \(h/2\):

\[
Q_{h/2}=I+C(h/2)^p+O(h^{p+1})
\]

Lấy hiệu:

\[
Q_{h/2}-Q_h
\approx
Ch^p(2^{-p}-1)
\]

Suy ra ước lượng sai số của kết quả mịn:

\[
\boxed{
|I-Q_{h/2}|
\approx
\frac{|Q_{h/2}-Q_h|}{2^p-1}
}
\]

Công thức đúng trong miền tiệm cận khi số hạng sai số chính chi phối và tỷ lệ hội tụ đã ổn định.

### 12.1. Richardson extrapolation

Từ hai xấp xỉ:

\[
Q_h=I+Ch^p+\cdots
\]

\[
Q_{h/2}=I+C\frac{h^p}{2^p}+\cdots
\]

ta loại thành phần sai số chính để thu được:

\[
\boxed{
Q_{R}
=
\frac{2^pQ_{h/2}-Q_h}{2^p-1}
}
\]

Xấp xỉ Richardson có thể đạt bậc cao hơn nếu khai triển sai số đủ trơn và các giả thiết được thỏa mãn.

### 12.2. Ví dụ với hình thang

Với quy tắc hình thang ghép, \(p=2\). Do đó:

\[
|I-T_{h/2}|
\approx
\frac{|T_{h/2}-T_h|}{3}
\]

và:

\[
T_R=\frac{4T_{h/2}-T_h}{3}
\]

Cách này giúp ước lượng sai số mà không cần biết giá trị tích phân chính xác.

## 13. Tích phân thích nghi

Lưới đều dùng cùng bước trên toàn đoạn. Tuy nhiên, có vùng hàm thay đổi chậm và vùng thay đổi nhanh. Dùng bước nhỏ ở mọi nơi có thể lãng phí; dùng bước lớn ở vùng biến thiên mạnh có thể tạo sai số lớn.

**Tích phân thích nghi** điều chỉnh bước theo ước lượng sai số cục bộ:

1. Tính xấp xỉ trên một khoảng.
2. Chia khoảng thành các phần nhỏ hơn và tính lại.
3. Ước lượng sai số từ chênh lệch giữa các xấp xỉ.
4. Nếu sai số vượt dung sai, tiếp tục chia khoảng.
5. Nếu sai số đủ nhỏ, chấp nhận kết quả.
6. Cộng các kết quả trên các khoảng đã chấp nhận.

### 13.1. Chia đôi thích nghi với Simpson

Với một khoảng \([a,b]\), tính xấp xỉ Simpson \(S\). Chia đôi tại \(m=(a+b)/2\), tính Simpson trên hai nửa và gọi tổng là \(S_2\).

Với sai số chính bậc bốn, ước lượng:

\[
\boxed{
E_{local}\approx\frac{|S_2-S|}{15}
}
\]

Một hiệu chỉnh thường dùng:

\[
S_{corrected}
=
S_2+\frac{S_2-S}{15}
\]

Nếu ước lượng sai số nhỏ hơn dung sai cục bộ, chấp nhận kết quả; nếu không, tiếp tục chia hai nửa.

Hệ số 15 xuất phát từ tỷ lệ \(2^4-1\) khi giảm bước một nửa. Ước lượng này giả định miền đang ở vùng hội tụ tiệm cận và hàm đủ trơn. Nếu hàm có kỳ dị, điểm gián đoạn hoặc dao động mạnh, cần điều chỉnh phương pháp hoặc chia đoạn tại các điểm đặc biệt.

### 13.2. Phân bổ dung sai

Nếu toàn đoạn được chia thành các khoảng \(I_j\), có thể đặt dung sai cục bộ \(\tau_j\) sao cho:

\[
\sum_j\tau_j\le\tau
\]

với \(\tau\) là dung sai toàn cục mong muốn. Cách phân bổ dung sai cần cân nhắc độ dài khoảng, độ lớn hàm và ước lượng sai số từng vùng.

## 14. Gauss quadrature và số điểm lấy mẫu

Các quy tắc Newton–Cotes như hình thang và Simpson dùng các điểm đều hoặc gần đều. Gauss quadrature chọn cả vị trí nút và trọng số để tích phân chính xác các đa thức bậc cao nhất có thể với số điểm cho trước.

Trên đoạn chuẩn \([-1,1]\), Gauss–Legendre \(n\) điểm có dạng:

\[
\boxed{
\int_{-1}^{1}f(x)\,dx
\approx
\sum_{i=1}^{n}w_if(x_i)
}
\]

và chính xác với mọi đa thức có bậc không quá \(2n-1\).

Với đoạn \([a,b]\), đổi biến:

\[
x=\frac{a+b}{2}+\frac{b-a}{2}t
\]

suy ra:

\[
\int_a^b f(x)\,dx
=
\frac{b-a}{2}
\int_{-1}^{1}
f\left(
\frac{a+b}{2}+\frac{b-a}{2}t
\right)dt
\]

Gauss quadrature thường đạt độ chính xác cao với ít lần đánh giá hàm nếu hàm trơn. Tuy nhiên, vị trí nút không đều và việc triển khai phức tạp hơn; với hàm có kỳ dị hoặc gián đoạn, cần chia đoạn hoặc biến đổi phù hợp.

## 15. Tích phân suy rộng và điểm kỳ dị

Nếu khoảng tích phân vô hạn hoặc hàm không bị chặn tại đầu mút, không thể áp dụng máy móc công thức lưới đều trên toàn miền.

Ví dụ:

\[
\int_0^1\frac1{\sqrt{x}}\,dx
\]

là tích phân suy rộng nhưng hội tụ. Có thể đổi biến \(x=t^2\), \(dx=2t\,dt\), thu được:

\[
\int_0^1\frac1{\sqrt{x}}\,dx
=
\int_0^1 2\,dt=2
\]

Đổi biến đã loại bỏ kỳ dị ở đầu mút trong biểu thức mới.

Với tích phân trên miền vô hạn, có thể dùng phép đổi biến đưa miền về một đoạn hữu hạn, hoặc chia miền và kiểm soát phần đuôi. Trước khi chọn bước lưới, cần xác định tích phân có hội tụ và hàm có đủ trơn trên các khoảng đang tính hay không.

Nếu hàm có điểm gián đoạn hoặc kỳ dị bên trong đoạn, nên chia khoảng tại điểm đó và dùng quy tắc phù hợp trên từng phần.

## 16. Cách chọn bước lưới trong thực hành

Không có một công thức bước \(h\) tối ưu áp dụng cho mọi hàm. Một quy trình thực tế:

1. **Xác định dung sai:** yêu cầu sai số tuyệt đối hoặc tương đối là bao nhiêu?
2. **Xem độ trơn:** hàm có đạo hàm bậc nào và có kỳ dị, gián đoạn hoặc dao động nhanh không?
3. **Chọn quy tắc:** hình thang, trung điểm, Simpson, Gauss hoặc thích nghi.
4. **Ước lượng sai số rời rạc:** dùng cận đạo hàm nếu có hoặc so sánh hai lưới.
5. **Kiểm tra chi phí:** số lần đánh giá hàm, thời gian và bộ nhớ.
6. **Kiểm tra sai số làm tròn:** đặc biệt khi số khoảng rất lớn, tổng có triệt tiêu hoặc hàm được tính không ổn định.
7. **Tinh chỉnh có kiểm soát:** giảm \(h\) và quan sát sai số ước lượng có giảm theo bậc dự kiến không.
8. **Dừng khi đạt dung sai:** không tiếp tục tinh chỉnh nếu sai số đã chạm sàn do làm tròn hoặc nhiễu dữ liệu.
9. **Báo cáo:** nêu phương pháp, \(n\), \(h\), ước lượng sai số và tiêu chuẩn dừng.

### 16.1. Bảng chọn phương pháp

| Tình huống | Phương pháp gợi ý |
|---|---|
| Hàm đơn giản, cần triển khai nhanh | Hình thang ghép |
| Hàm trơn và cần độ chính xác bậc hai | Trung điểm hoặc hình thang |
| Hàm có đạo hàm bậc bốn tốt | Simpson ghép |
| Hàm trơn, cần nhiều chữ số với ít điểm | Gauss quadrature |
| Độ biến thiên khác nhau theo từng vùng | Tích phân thích nghi |
| Có kỳ dị hoặc gián đoạn | Chia đoạn hoặc đổi biến trước |
| Số điểm rất lớn | Kết hợp quy tắc phù hợp với cộng bù/cộng theo cặp |

## 17. Những lỗi thường gặp

1. **Cho rằng giảm \(h\) luôn cải thiện kết quả:** sai số rời rạc giảm nhưng sai số làm tròn và chi phí có thể tăng.
2. **Nhầm số khoảng với số nút:** \(n\) khoảng đều có \(n+1\) nút.
3. **Dùng sai trọng số ở hai đầu quy tắc hình thang:** hai đầu có hệ số \(1/2\).
4. **Dùng Simpson với số khoảng con lẻ:** Simpson ghép chuẩn yêu cầu \(n\) chẵn.
5. **Nhầm bậc sai số:** hình chữ nhật trái/phải thường bậc 1; trung điểm và hình thang bậc 2; Simpson bậc 4 khi đủ trơn.
6. **Áp dụng cận đạo hàm khi đạo hàm không bị chặn:** cần kiểm tra giả thiết trước.
7. **Dùng sai số tương đối khi tích phân gần 0:** mẫu số nhỏ khiến chỉ số không ổn định; nên xem sai số tuyệt đối.
8. **Coi ước lượng từ hai lưới là bảo đảm tuyệt đối:** Richardson và hiệu giữa hai lưới dựa trên hành vi tiệm cận, có thể sai khi hàm không trơn.
9. **Bỏ qua sai số đánh giá hàm:** quy tắc tích phân không thể chính xác hơn dữ liệu hàm một cách tùy ý.
10. **Cộng tuần tự một tổng rất dài mà không cân nhắc làm tròn:** dùng cộng bù hoặc cộng theo cặp khi cần.
11. **Dùng lưới đều cho hàm có kỳ dị:** cần chia đoạn hoặc đổi biến.
12. **Dừng chỉ vì hai xấp xỉ gần nhau:** cần kiểm tra bậc hội tụ, dung sai và khả năng cả hai cùng bị ảnh hưởng bởi sai số mô hình.
13. **Nhầm độ chính xác lý thuyết với độ chính xác thực tế:** cận sai số rời rạc không bao gồm mọi nguồn sai số máy và dữ liệu.

## 18. Bài tập tự kiểm tra

**Bài 1.** Bước lưới đều trên đoạn \([a,b]\) với \(n\) khoảng con là bao nhiêu?

**Đáp án:**

\[
h=\frac{b-a}{n}
\]

**Bài 2.** Công thức hình thang ghép là gì?

**Đáp án:**

\[
T_n=h\left[
\frac12f(x_0)+
\sum_{i=1}^{n-1}f(x_i)+
\frac12f(x_n)
\right]
\]

**Bài 3.** Quy tắc trung điểm và hình thang có bậc sai số toàn cục nào khi hàm đủ trơn?

**Đáp án:** Bậc hai, \(O(h^2)\).

**Bài 4.** Simpson ghép yêu cầu số khoảng con có tính chất gì?

**Đáp án:** Số khoảng con phải chẵn.

**Bài 5.** Nếu giảm bước \(h\) một nửa, sai số rời rạc bậc bốn thường thay đổi thế nào?

**Đáp án:** Giảm xấp xỉ \(2^4=16\) lần trong miền tiệm cận.

**Bài 6.** Vì sao số phép tính tăng khi giảm bước lưới?

**Đáp án:** Vì số khoảng con \(n=(b-a)/h\) tăng tỷ lệ nghịch với \(h\).

**Bài 7.** Trong mô hình \(E(h)\approx C_1h^p+C_2\varepsilon_{mach}/h\), hai thành phần biểu diễn điều gì?

**Đáp án:** Thành phần đầu mô tả sai số rời rạc; thành phần sau mô tả mô hình bảo thủ cho sai số làm tròn tích lũy tăng theo số phép toán.

**Bài 8.** Công thức Richardson cho hai lưới có bước \(h\) và \(h/2\) là gì?

**Đáp án:**

\[
Q_R=\frac{2^pQ_{h/2}-Q_h}{2^p-1}
\]

**Bài 9.** Khi nào nên dùng tích phân thích nghi?

**Đáp án:** Khi độ biến thiên hoặc sai số cục bộ thay đổi đáng kể trên miền, để dùng lưới mịn ở vùng khó và lưới thô ở vùng dễ.

**Bài 10.** Vì sao không nên áp dụng Simpson trực tiếp qua một điểm gián đoạn?

**Đáp án:** Giả thiết trơn dùng để suy ra sai số bậc bốn không được thỏa; nên chia miền tại điểm gián đoạn và xử lý từng phần.

**Bài 11.** Cộng bù Kahan giúp gì cho tích phân số?

**Đáp án:** Giảm sai số tích lũy khi cộng nhiều số hạng bằng cách theo dõi phần hiệu chỉnh bị mất do làm tròn.

## Kết luận

Tích phân số thay tích phân xác định bằng tổng có trọng số của các giá trị hàm. Hình chữ nhật trái/phải có sai số toàn cục bậc một; trung điểm và hình thang bậc hai; Simpson ghép bậc bốn khi hàm đủ trơn và số khoảng con chẵn. Gauss quadrature và tích phân thích nghi cung cấp lựa chọn hiệu quả trong các tình huống phù hợp.

Bước lưới nhỏ làm sai số rời rạc giảm, nhưng làm tăng số lần đánh giá hàm và phép cộng. Trong số học dấu phẩy động, sai số làm tròn có thể tích lũy, nên tổng sai số không nhất thiết tiếp tục giảm khi \(h\) tiến quá nhỏ. Mô hình cân bằng giữa \(C_1h^p\) và \(C_2\varepsilon_{mach}/h\) giải thích vì sao có thể tồn tại bước lưới tối ưu, dù hằng số trong mô hình cần được ước lượng cho từng bài toán.

Khi triển khai, hãy chọn quy tắc theo độ trơn của hàm, ước lượng sai số bằng cận lý thuyết hoặc tinh chỉnh lưới, kiểm tra chi phí và sai số làm tròn, rồi dừng khi đạt dung sai thực tế. Cân bằng các nguồn sai số giúp kết quả tích phân đáng tin cậy mà không tiêu tốn tính toán không cần thiết.
