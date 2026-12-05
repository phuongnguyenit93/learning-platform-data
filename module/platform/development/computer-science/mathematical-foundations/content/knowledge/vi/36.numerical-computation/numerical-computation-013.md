# Kiểm tra hội tụ, độ chính xác và khả năng tái lập kết quả

Trong **Computer Science Mathematical Foundations**, nhiều bài toán chỉ có thể giải bằng thuật toán xấp xỉ: tìm nghiệm phương trình, giải hệ tuyến tính lớn, tính tích phân, mô phỏng hệ động lực hoặc tối ưu hàm mục tiêu. Kết quả máy tính thường là một giá trị gần đúng, nên ta cần biết thuật toán có tiến đến nghiệm mong muốn hay không, sai số còn lại lớn đến mức nào và người khác có thể lặp lại phép tính để nhận được kết quả tương đương hay không.

Ba yêu cầu này liên hệ với nhau nhưng trả lời các câu hỏi khác nhau:

- **Hội tụ** (convergence): dãy kết quả hoặc quá trình lặp có tiến đến giới hạn/nghiệm mà phương pháp nhắm tới không?
- **Độ chính xác** (accuracy): kết quả tính gần giá trị đúng hoặc giá trị tham chiếu đến mức nào?
- **Khả năng tái lập** (reproducibility): với dữ liệu, thuật toán và điều kiện được ghi nhận, người khác có thể lặp lại phép tính và xác nhận kết quả hay không?

Một thuật toán có thể hội tụ nhưng hội tụ đến nghiệm của mô hình sai; kết quả có thể có nhiều chữ số nhưng không chính xác; và một phép tính có thể chính xác trong một lần chạy nhưng khó tái lập vì thiếu thông tin về dữ liệu, môi trường hoặc nguồn ngẫu nhiên. Bài học này xây dựng cách kiểm tra cả ba khía cạnh trong tính toán số.

## 1. Giá trị đúng, giá trị gần đúng và nghiệm số

Giả sử một bài toán có nghiệm toán học \(x^*\), nhưng thuật toán chỉ trả về giá trị tính được \(\hat x\). Sai khác giữa hai giá trị là sai số:

\[
e=\hat x-x^*.
\]

Trong thực tế, \(x^*\) có thể không biết chính xác. Khi đó ta dùng một nghiệm tham chiếu \(x_{\mathrm{ref}}\), được tính bằng công thức giải tích, độ chính xác cao hơn, hoặc một phương pháp độc lập đã được kiểm chứng.

Cần phân biệt:

- **Nghiệm chính xác:** nghiệm theo mô hình toán học đã xác định.
- **Nghiệm số:** kết quả gần đúng do thuật toán và máy tính tạo ra.
- **Nghiệm tham chiếu:** giá trị dùng để đối chiếu khi nghiệm chính xác không có sẵn.

Một giá trị tham chiếu không tự động là chân lý tuyệt đối. Nếu nó được tính bằng một thuật toán khác, ta vẫn cần biết độ tin cậy và sai số của phương pháp tham chiếu.

## 2. Hội tụ của một dãy số

Một dãy \((x_k)\) hội tụ đến \(x^*\) nếu:

\[
\lim_{k\to\infty}x_k=x^*.
\]

Theo định nghĩa epsilon:

\[
\forall\varepsilon>0,\ \exists K:
k\geq K\implies |x_k-x^*|<\varepsilon.
\]

Nghĩa là với mọi mức sai số dương mong muốn, từ một chỉ số đủ lớn trở đi mọi phần tử của dãy đều nằm trong khoảng sai số đó quanh giới hạn.

Trong tính toán số, dãy \(x_0,x_1,\ldots\) thường là các xấp xỉ được tạo bởi một phương pháp lặp. Ta quan tâm đến việc:

1. Dãy có hội tụ không?
2. Nếu hội tụ, nó hội tụ đến nghiệm nào?
3. Tốc độ hội tụ nhanh hay chậm?
4. Điều kiện ban đầu nào bảo đảm hoặc làm mất hội tụ?

Không nên suy ra hội tụ chỉ từ việc vài giá trị đầu có vẻ tiến gần nhau. Cần một lập luận toán học, một định lý hội tụ hoặc bằng chứng số đủ mạnh trong phạm vi kiểm tra.

## 3. Hội tụ của phương pháp lặp

Một phương pháp lặp thường có dạng:

\[
x_{k+1}=G(x_k),
\]

trong đó \(G\) là ánh xạ cập nhật. Một điểm \(x^*\) là điểm bất động nếu:

\[
G(x^*)=x^*.
\]

Nếu dãy lặp tiến đến \(x^*\), ta nói phương pháp hội tụ đến điểm bất động đó.

Một điều kiện đủ quen thuộc là \(G\) là ánh xạ co trên một miền đóng thích hợp: tồn tại \(q\) với \(0\leq q<1\) sao cho:

\[
|G(x)-G(y)|\leq q|x-y|
\]

với mọi \(x,y\) trong miền. Khi \(G\) ánh xạ miền đó vào chính nó, định lý điểm bất động Banach bảo đảm có điểm bất động duy nhất và phép lặp từ điểm đầu trong miền sẽ hội tụ đến điểm đó.

Điều kiện co là điều kiện đủ, không phải điều kiện cần cho mọi phương pháp lặp. Một phương pháp có thể hội tụ dù không thỏa điều kiện co trên toàn miền.

## 4. Tốc độ hội tụ

Biết một phương pháp hội tụ chưa đủ để đánh giá hiệu quả. Ta còn cần biết sai số giảm nhanh đến mức nào.

Gọi:

\[
e_k=|x_k-x^*|.
\]

Một phương pháp có hội tụ tuyến tính nếu với \(k\) đủ lớn tồn tại \(q\in(0,1)\) sao cho:

\[
e_{k+1}\leq q e_k.
\]

Mỗi bước làm sai số giảm theo một tỷ lệ gần như cố định.

Hội tụ bậc \(p\) thường được mô tả bởi:

\[
e_{k+1}\approx C e_k^p,
\]

với \(C>0\). Khi \(p=2\), sai số có thể giảm rất nhanh khi đã ở đủ gần nghiệm; đây là hội tụ bậc hai.

Ví dụ, phương pháp Newton có thể hội tụ bậc hai gần nghiệm đơn \(r\) nếu hàm đủ trơn, \(f'(r)\ne0\) và điểm đầu nằm đủ gần nghiệm. Điều kiện ban đầu quan trọng: Newton không bảo đảm hội tụ toàn cục chỉ vì công thức cập nhật được xác định.

## 5. Kiểm tra hội tụ bằng số liệu

Trong một phép tính thực nghiệm, ta có thể theo dõi một số đại lượng:

- Sai số so với nghiệm tham chiếu nếu có.
- Độ lớn residual của bài toán.
- Hiệu giữa hai lần lặp liên tiếp.
- Thay đổi của hàm mục tiêu.
- Số bước lặp và tốc độ giảm của các đại lượng trên.

Một bảng lịch sử lặp có thể giúp phát hiện:

- Sai số giảm đều.
- Sai số giảm chậm dần.
- Dao động quanh nghiệm.
- Phân kỳ, tức sai số tăng lên.
- Hội tụ đến một giá trị không thỏa bài toán gốc.
- Dừng cải thiện do giới hạn độ chính xác máy.

Dữ liệu quan sát được chỉ cho biết hành vi trong lần chạy đó. Nó không thay thế chứng minh hội tụ, nhưng rất hữu ích để phát hiện lỗi triển khai hoặc giả định không phù hợp.

## 6. Tiêu chuẩn dừng

Không thể thực hiện vô hạn bước lặp. Ta cần một tiêu chuẩn dừng có ý nghĩa.

### Dừng theo thay đổi của nghiệm

\[
\|x_{k+1}-x_k\|\leq
\text{atol}+\text{rtol}\|x_{k+1}\|.
\]

Trong đó **atol** là dung sai tuyệt đối, còn **rtol** là dung sai tương đối. Tiêu chuẩn kết hợp một ngưỡng tuyệt đối với một ngưỡng tỷ lệ theo độ lớn nghiệm.

### Dừng theo residual

Với bài toán \(F(x)=0\), residual là:

\[
r_k=F(x_k).
\]

Có thể dừng khi:

\[
\|r_k\|\leq
\text{atol}+\text{rtol}\,s,
\]

trong đó \(s\) là thang đo phù hợp với bài toán, chẳng hạn chuẩn của vế phải hoặc một đại lượng chuẩn hóa.

### Dừng theo số bước tối đa

Luôn đặt giới hạn số bước để tránh vòng lặp không kết thúc. Tuy nhiên, đạt giới hạn bước không có nghĩa là đã hội tụ; chương trình phải báo trạng thái dừng do hết bước.

Một tiêu chuẩn thực tế thường kết hợp residual, thay đổi nghiệm, số bước tối đa và kiểm tra giá trị hữu hạn. Không nên chỉ dựa vào \(|x_{k+1}-x_k|\): hai lần lặp có thể gần nhau vì thuật toán bị đình trệ dù residual vẫn lớn.

## 7. Sai số tuyệt đối và sai số tương đối

Với giá trị đúng \(x^*\) và giá trị tính \(\hat x\), **sai số tuyệt đối** là:

\[
\boxed{E_{\mathrm{abs}}=|\hat x-x^*|}.
\]

Nếu \(x^*\ne0\), **sai số tương đối** là:

\[
\boxed{
E_{\mathrm{rel}}=
\frac{|\hat x-x^*|}{|x^*|}
}.
\]

Sai số tuyệt đối có cùng đơn vị với đại lượng đang đo. Sai số tương đối không có đơn vị và cho biết sai số lớn đến mức nào so với độ lớn giá trị thật.

Ví dụ, nếu giá trị đúng là 1000 và kết quả là 999, sai số tuyệt đối bằng 1 và sai số tương đối bằng 0.001, tức 0.1%. Nếu giá trị đúng là 0.001 và kết quả là 0.002, sai số tuyệt đối vẫn bằng 0.001 nhưng sai số tương đối bằng 100%.

Khi \(x^*=0\), sai số tương đối không xác định. Khi giá trị thật rất gần 0, sai số tương đối có thể rất lớn và không phải thước đo hữu ích duy nhất. Khi đó nên báo cáo sai số tuyệt đối hoặc một thang chuẩn phù hợp.

## 8. Residual và sai số nghiệm

Residual đo mức độ kết quả tính thỏa phương trình đã cho. Với hệ tuyến tính:

\[
Ax=b,
\]

nghiệm số \(\hat x\) có residual:

\[
\boxed{r=b-A\hat x}.
\]

Nếu \(r=0\), \(\hat x\) thỏa hệ phương trình trong số học chính xác. Trong máy tính, ta thường chỉ đạt residual nhỏ.

Tuy nhiên, residual nhỏ không luôn đồng nghĩa nghiệm gần nghiệm đúng. Nếu ma trận \(A\) có điều kiện xấu, một residual nhỏ vẫn có thể tương ứng với sai số nghiệm đáng kể.

Với chuẩn vectơ và chuẩn ma trận tương thích (chuẩn cảm sinh), \(A\) khả nghịch và \(b\ne0\), có chặn:

\[
\frac{\|\hat x-x^*\|}{\|x^*\|}
\leq
\kappa(A)\frac{\|r\|}{\|b\|},
\]

trong đó \(\kappa(A)=\|A\|\|A^{-1}\|\) là số điều kiện của ma trận theo chuẩn đang dùng. Chặn này cho thấy cần xem residual cùng với điều kiện bài toán.

## 9. Độ chính xác và độ phân giải số

**Độ chính xác** mô tả mức gần giá trị đúng. **Độ phân giải** mô tả khả năng biểu diễn hoặc phân biệt các giá trị gần nhau. Máy tính dùng số dấu phẩy động hữu hạn bit, nên không thể biểu diễn mọi số thực chính xác.

Ví dụ, số thập phân \(0.1\) không có biểu diễn nhị phân hữu hạn. Khi lưu trong kiểu dấu phẩy động nhị phân, nó được thay bằng một giá trị gần nhất có thể biểu diễn. Các phép tính tiếp theo tiếp tục chịu ảnh hưởng của việc làm tròn.

Nhiều chữ số hiển thị không bảo đảm nhiều chữ số đúng. Nếu sai số vào hoặc sai số thuật toán lớn, in thêm chữ số chỉ tạo cảm giác chính xác giả.

## 10. Mô hình sai số dấu phẩy động

Với một phép toán cơ bản trong điều kiện bình thường, mô hình dấu phẩy động thường được viết:

\[
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),
\qquad |\delta|\leq u,
\]

trong đó \(\circ\) là phép toán, \(u\) là **unit roundoff** (mức làm tròn đơn vị), và mô hình giả định kết quả không bị tràn số hoặc rơi vào vùng dưới chuẩn gây sai khác với giả thiết.

Mỗi phép toán có thể đưa vào một sai số làm tròn nhỏ. Qua nhiều phép toán, các sai số có thể tích lũy, triệt tiêu một phần hoặc khuếch đại tùy cấu trúc thuật toán.

Cần phân biệt:

- **Machine epsilon:** khoảng cách giữa 1 và số dấu phẩy động kế tiếp lớn hơn 1 theo định dạng đang dùng.
- **Unit roundoff:** mức sai số tương đối làm tròn tối đa trong mô hình chuẩn; với làm tròn về số gần nhất, nó thường bằng một nửa machine epsilon theo định nghĩa phổ biến.

Hai thuật ngữ đôi khi bị dùng lẫn trong tài liệu hoặc thư viện. Khi báo cáo độ chính xác máy, cần ghi rõ định dạng và quy ước.

## 11. Mất mát chữ số do triệt tiêu

Khi trừ hai số gần bằng nhau, các chữ số có nghĩa đầu có thể triệt tiêu, làm sai số tương đối của kết quả tăng mạnh. Hiện tượng này gọi là **triệt tiêu số học** (catastrophic cancellation).

Ví dụ, với \(x\) lớn:

\[
\sqrt{x+1}-\sqrt{x}
\]

là hiệu của hai số gần nhau. Biến đổi đại số bằng cách nhân liên hợp:

\[
\sqrt{x+1}-\sqrt{x}
=
\frac{1}{\sqrt{x+1}+\sqrt{x}}.
\]

Dạng thứ hai tránh phép trừ trực tiếp hai số gần bằng nhau và thường ổn định hơn về số học.

Đây là một ví dụ quan trọng: hai biểu thức tương đương về đại số có thể khác nhau đáng kể về độ ổn định khi tính trên máy.

## 12. Thứ tự phép tính và cộng dồn

Phép cộng số thực trong toán học có tính kết hợp, nhưng phép cộng dấu phẩy động có thể không cho cùng kết quả khi đổi thứ tự:

\[
\operatorname{fl}(\operatorname{fl}(a+b)+c)
\ne
\operatorname{fl}(a+\operatorname{fl}(b+c)).
\]

Nếu cộng một số rất lớn với một số rất nhỏ, phần nhỏ có thể bị làm tròn mất. Vì vậy, thứ tự cộng có thể ảnh hưởng kết quả, đặc biệt khi tổng có nhiều phần tử với độ lớn khác nhau.

Các kỹ thuật giảm sai số gồm:

- Cộng các số theo thứ tự độ lớn phù hợp.
- Dùng thuật toán cộng bù (compensated summation), chẳng hạn Kahan summation.
- Dùng kiểu số có độ chính xác cao hơn khi cần.
- Chia bài toán thành các phần và kết hợp theo cây cân bằng nếu phù hợp.

Những cách này giảm một số dạng sai số làm tròn, nhưng không bảo đảm loại bỏ mọi sai số hoặc làm thuật toán chính xác tuyệt đối.

## 13. Điều kiện bài toán và độ ổn định thuật toán

**Số điều kiện** (condition number) mô tả độ nhạy của bài toán: đầu vào thay đổi nhỏ có thể làm đầu ra thay đổi bao nhiêu. Một bài toán có điều kiện xấu vốn đã nhạy, kể cả khi thuật toán được triển khai tốt.

**Độ ổn định số** (numerical stability) mô tả thuật toán có kiểm soát tác động của sai số làm tròn như thế nào. Một thuật toán ổn định thường cho kết quả chính xác đối với một bài toán gần với bài toán ban đầu.

Cần phân biệt ba khái niệm:

- Conditioning thuộc về bài toán và cách biểu diễn đầu vào.
- Stability thuộc về thuật toán dùng để giải bài toán.
- Accuracy là chất lượng kết quả cuối cùng so với nghiệm đúng hoặc tham chiếu.

Một thuật toán ổn định không thể biến một bài toán cực kỳ nhạy thành bài toán không nhạy. Ngược lại, bài toán có điều kiện tốt vẫn có thể cho kết quả kém nếu thuật toán không ổn định hoặc cài đặt sai.

## 14. Sai số tiến và sai số lùi

**Sai số tiến** (forward error) đo khoảng cách giữa kết quả tính và nghiệm đúng:

\[
\|\hat x-x^*\|.
\]

**Sai số lùi** (backward error) đo mức thay đổi nhỏ nhất của dữ liệu đầu vào để \(\hat x\) trở thành nghiệm chính xác của một bài toán đã bị nhiễu.

Một thuật toán được gọi là ổn định lùi (backward stable) nếu kết quả tính có thể được xem là nghiệm chính xác của một bài toán chỉ khác bài toán ban đầu một lượng nhỏ, theo thước đo phù hợp.

Ổn định lùi là một tiêu chí mạnh và hữu ích trong đại số tuyến tính số. Nếu bài toán gốc có điều kiện tốt, một thuật toán ổn định lùi thường dẫn đến sai số tiến nhỏ. Nếu bài toán có điều kiện xấu, sai số tiến vẫn có thể lớn dù sai số lùi nhỏ.

## 15. Ví dụ kiểm tra hội tụ: phương pháp chia đôi

Giả sử \(f\) liên tục trên \([a,b]\) và:

\[
f(a)f(b)<0.
\]

Theo định lý giá trị trung gian, có ít nhất một nghiệm trong \((a,b)\). Phương pháp chia đôi lấy trung điểm:

\[
m_k=\frac{a_k+b_k}{2}
\]

rồi chọn nửa đoạn vẫn giữ dấu trái ngược ở hai đầu.

Sau \(k\) lần chia đôi, độ dài đoạn là:

\[
b_k-a_k=\frac{b_0-a_0}{2^k}.
\]

Nếu dùng trung điểm làm nghiệm gần đúng, sai số không vượt quá nửa độ dài đoạn:

\[
|m_k-r|\leq\frac{b_0-a_0}{2^{k+1}}
\]

với \(r\) là nghiệm nằm trong đoạn hiện tại.

Với dung sai \(\tau>0\), muốn sai số không vượt \(\tau\), có thể chọn số lần chia đôi:

\[
k\geq
\max\left(0,
\left\lceil
\log_2\frac{b_0-a_0}{2\tau}
\right\rceil\right).
\]

Chia đôi có tốc độ hội tụ tuyến tính theo độ rộng đoạn, nhưng có tính tin cậy cao nếu điều kiện đổi dấu và tính liên tục được thỏa. Nó không yêu cầu đạo hàm.

## 16. Ví dụ kiểm tra hội tụ: phương pháp Newton

Để giải \(f(x)=0\), Newton cập nhật:

\[
x_{k+1}=x_k-\frac{f(x_k)}{f'(x_k)}.
\]

Gần một nghiệm đơn \(r\), nếu \(f\) đủ trơn, \(f'(r)\ne0\) và \(x_0\) đủ gần \(r\), sai số thường giảm theo bậc hai:

\[
|e_{k+1}|\approx C|e_k|^2.
\]

Tuy nhiên, Newton có thể thất bại nếu \(f'(x_k)\) bằng 0 hoặc rất nhỏ, nếu điểm đầu không phù hợp, hoặc nếu bước lặp đi ra khỏi vùng hội tụ.

Khi triển khai, nên theo dõi cả residual \(|f(x_k)|\), bước cập nhật \(|x_{k+1}-x_k|\), giá trị hữu hạn và số bước tối đa. Bước cập nhật nhỏ nhưng residual lớn có thể là dấu hiệu thuật toán bị đình trệ.

## 17. Kiểm tra hội tụ trong phương pháp rời rạc hóa

Một số bài toán liên tục được giải bằng cách thay thế bằng bài toán rời rạc, chẳng hạn xấp xỉ tích phân hoặc giải phương trình vi phân trên lưới.

Gọi \(h\) là kích thước bước hoặc lưới và \(Q_h\) là kết quả tính. Ta quan sát:

\[
Q_h,\quad Q_{h/2},\quad Q_{h/4},\ldots
\]

Nếu phương pháp hội tụ, các kết quả thường tiến đến cùng một giới hạn khi \(h\to0\). Với sai số có dạng:

\[
E(h)\approx Ch^p,
\]

ta gọi \(p\) là bậc hội tụ. Nếu giảm \(h\) một nửa, sai số lý thuyết giảm xấp xỉ \(2^p\) lần trong miền tiệm cận.

Có thể ước lượng bậc hội tụ quan sát khi có ba mức lưới:

\[
p_{\mathrm{obs}}
\approx
\log_2
\left|
\frac{Q_h-Q_{h/2}}
{Q_{h/2}-Q_{h/4}}
\right|.
\]

Công thức cần các hiệu đủ lớn so với nhiễu làm tròn và dữ liệu đã đi vào miền hội tụ tiệm cận. Nếu hiệu gần 0 do làm tròn, ước lượng bậc có thể mất ý nghĩa.

## 18. Ngân sách sai số

Kết quả số thường chịu nhiều nguồn sai số:

1. **Sai số dữ liệu đầu vào:** phép đo hoặc tham số đầu vào không chính xác.
2. **Sai số mô hình:** mô hình toán học chỉ xấp xỉ hệ thống thật.
3. **Sai số rời rạc hóa hoặc cắt cụt:** thay bài toán liên tục hoặc chuỗi vô hạn bằng xấp xỉ hữu hạn.
4. **Sai số làm tròn:** do biểu diễn số hữu hạn và phép toán dấu phẩy động.
5. **Sai số lặp:** thuật toán dừng trước khi đạt nghiệm của bài toán rời rạc.

Có thể hình dung tổng sai số là kết quả tương tác của các thành phần này; trong một số phân tích, ta chặn tổng bằng tổng các chặn thành phần, nhưng các sai số có thể tương quan và không nhất thiết cộng tuyến tính trong mọi tình huống.

Tăng số bước lặp nhằm giảm sai số lặp khi phương pháp hội tụ, nhưng không bảo đảm sai số giảm đơn điệu ở mọi bước. Việc lặp thêm không tự động giảm sai số mô hình, sai số dữ liệu hoặc sai số rời rạc hóa; đôi khi còn làm sai số làm tròn tích lũy nhiều hơn.

## 19. Kiểm chứng độ chính xác

Khi nghiệm chính xác không biết, có thể kiểm tra kết quả qua nhiều nguồn bằng chứng:

- **Bài toán có nghiệm đã biết:** tạo trường hợp mà kết quả giải tích có thể tính chính xác để kiểm tra thuật toán.
- **Residual:** kiểm tra mức thỏa phương trình hoặc điều kiện tối ưu.
- **Tinh chỉnh lưới hoặc bước:** so sánh kết quả khi giảm kích thước bước.
- **Định luật bảo toàn hoặc bất biến:** kiểm tra tổng khối lượng, năng lượng, xác suất hoặc đại lượng phải được bảo toàn theo mô hình.
- **Phương pháp độc lập:** đối chiếu với một thuật toán khác có đặc tính sai số khác.
- **Độ chính xác cao hơn:** tính lại bằng kiểu số hoặc thư viện có độ chính xác cao hơn để làm tham chiếu.

Không một phép kiểm tra riêng lẻ nào chứng minh tuyệt đối tính đúng đắn trong mọi trường hợp. Các kiểm tra độc lập và giả định được ghi rõ giúp tăng mức tin cậy.

## 20. Khả năng tái lập kết quả

Một kết quả có thể tái lập khi người khác có đủ thông tin để chạy lại quy trình và xác nhận kết quả theo tiêu chí đã công bố.

Có thể phân biệt ba mức:

- **Tái lập từng bit (bitwise reproducibility):** kết quả nhị phân giống hệt.
- **Tái lập số học:** kết quả có thể khác vài bit nhưng nằm trong dung sai số đã quy định.
- **Tái lập thống kê:** các lần chạy ngẫu nhiên cho phân phối hoặc chỉ số tổng hợp tương đương trong sai số thống kê chấp nhận được.

Mức cần thiết tùy mục tiêu. Một thuật toán mô phỏng ngẫu nhiên có thể không cho cùng chuỗi kết quả ở mọi môi trường, nhưng vẫn có thể tái lập thống kê nếu quy trình và bộ sinh số được quản lý tốt.

## 21. Nguồn gây khác biệt giữa các lần chạy

Kết quả số có thể khác nhau giữa máy, phiên bản thư viện hoặc lần chạy vì:

- Bộ sinh số giả ngẫu nhiên và trạng thái của bộ sinh.
- Thứ tự phép cộng trong tính toán song song.
- Số luồng và lịch thực thi.
- Thứ tự giảm tổng trên GPU hoặc CPU.
- Lệnh fused multiply-add (FMA) làm tròn một lần thay vì nhiều lần.
- Thư viện BLAS, LAPACK, compiler hoặc tùy chọn tối ưu khác nhau.
- Kiến trúc phần cứng, định dạng số và chế độ làm tròn.
- Dữ liệu đầu vào hoặc tiền xử lý không giống nhau.

Đặt cùng một seed là cần thiết trong nhiều thí nghiệm ngẫu nhiên, nhưng không luôn đủ để bảo đảm bitwise reproducibility giữa các thư viện, thiết bị hoặc phiên bản khác nhau. Cần lưu cả thuật toán bộ sinh, trạng thái hoặc seed, cách chia dữ liệu và môi trường chạy.

## 22. Hồ sơ để tái lập một phép tính

Một báo cáo tính toán nên lưu các thông tin có thể ảnh hưởng đến kết quả:

| Nhóm | Thông tin cần ghi |
|---|---|
| Dữ liệu | Nguồn, phiên bản, checksum, bước làm sạch và tiền xử lý |
| Bài toán | Công thức, giả định, điều kiện biên và đơn vị |
| Thuật toán | Phương pháp, phiên bản triển khai và tiêu chuẩn dừng |
| Tham số | Dung sai tuyệt đối/tương đối, số bước tối đa, độ chính xác số |
| Ngẫu nhiên | Seed, bộ sinh số, trạng thái và cách chia mẫu |
| Môi trường | Hệ điều hành, phần cứng, compiler, thư viện và phiên bản |
| Song song | Số luồng, thiết bị, chế độ thực thi xác định hay không xác định |
| Kết quả | Giá trị đầu ra, residual, sai số ước lượng, log và trạng thái kết thúc |

Cũng cần ghi rõ kết quả được làm tròn thế nào và đơn vị đo. Một bảng kết quả không có thông tin về dung sai hoặc phiên bản dữ liệu thường khó kiểm tra độc lập.

## 23. Cách báo cáo kết quả có trách nhiệm

Một báo cáo tốt không chỉ đưa ra một con số. Nó cần cho người đọc biết:

1. Đại lượng nào được tính và đơn vị là gì.
2. Thuật toán nào được sử dụng.
3. Điều kiện hội tụ hoặc tiêu chuẩn dừng nào đã áp dụng.
4. Residual hoặc sai số ước lượng tại thời điểm dừng.
5. Số bước lặp và trạng thái kết thúc.
6. Độ chính xác máy hoặc kiểu số quan trọng.
7. Các giả định, điều kiện dữ liệu và giới hạn.
8. Thông tin môi trường cần thiết để tái lập.

Không nên báo cáo nhiều chữ số thập phân hơn mức sai số hỗ trợ. Nếu chỉ biết kết quả đúng trong khoảng \(10^{-4}\), việc hiển thị 12 chữ số sau dấu phẩy không làm kết quả chính xác hơn.

Nếu thuật toán dừng do đạt số bước tối đa, cần ghi rõ chưa xác nhận hội tụ. Nếu residual nhỏ nhưng bài toán có điều kiện xấu, cần nêu rằng sai số nghiệm có thể vẫn lớn.

## 24. Quy trình kiểm tra một phép tính số

Có thể dùng quy trình sau cho một thuật toán mới hoặc một thí nghiệm:

1. **Định nghĩa bài toán:** ghi phương trình, miền, dữ liệu, đơn vị và giả định.
2. **Chọn đại lượng kiểm tra:** nghiệm tham chiếu, residual, sai số, bất biến hoặc chỉ số hội tụ.
3. **Phân tích điều kiện:** đánh giá độ nhạy của bài toán với sai số đầu vào.
4. **Chọn thuật toán:** xem xét chứng minh hội tụ, độ ổn định và chi phí.
5. **Đặt tiêu chuẩn dừng:** kết hợp residual, bước cập nhật, dung sai và giới hạn bước.
6. **Chạy kiểm thử có nghiệm biết trước:** kiểm tra trường hợp đơn giản, biên và trường hợp khó.
7. **Theo dõi lịch sử:** lưu residual, sai số ước lượng, số bước và cảnh báo số học.
8. **Thử độ phân giải:** thay đổi độ chính xác hoặc kích thước lưới để xem kết quả có ổn định.
9. **Lặp lại thí nghiệm:** thay seed hoặc môi trường khi mục tiêu yêu cầu kiểm tra tính tái lập.
10. **Lưu hồ sơ:** dữ liệu, mã, cấu hình, phiên bản, seed, log và kết quả.
11. **Báo cáo giới hạn:** nêu rõ điều gì đã được kiểm tra và điều gì chưa được bảo đảm.

## 25. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Nghĩ vài bước lặp ổn định chứng minh thuật toán hội tụ | Cần định lý, điều kiện hội tụ hoặc bằng chứng thực nghiệm được giới hạn rõ. |
| Dừng chỉ vì hai lần lặp gần nhau | Cần kiểm tra residual và khả năng đình trệ. |
| Nhầm residual nhỏ với sai số nghiệm nhỏ | Phải xét thêm số điều kiện của bài toán. |
| Coi nhiều chữ số in ra là độ chính xác cao | Chữ số hiển thị không chứng minh chữ số có nghĩa là đúng. |
| Dùng sai số tương đối khi nghiệm gần 0 | Bổ sung sai số tuyệt đối hoặc thang đo thích hợp. |
| Tăng số bước luôn làm kết quả tốt hơn | Có thể giảm sai số lặp nhưng tăng ảnh hưởng của làm tròn hoặc không sửa được sai số mô hình. |
| Nhầm conditioning với stability | Conditioning thuộc bài toán; stability thuộc thuật toán. |
| Coi seed giống nhau bảo đảm kết quả giống từng bit | Còn phụ thuộc RNG, thứ tự tính song song, thư viện và phần cứng. |
| So sánh hai lần chạy nhưng dùng dữ liệu hoặc phiên bản khác | Cần khóa và ghi lại nguồn dữ liệu, cấu hình và môi trường. |
| Chọn dung sai nhỏ hơn độ phân giải máy | Thuật toán có thể không đạt dung sai và lặp vô ích. |
| Không lưu trạng thái dừng | Cần phân biệt hội tụ, dừng do ngưỡng, hết bước, lỗi số học và phân kỳ. |
| Ước lượng bậc hội tụ khi sai khác bị chi phối bởi làm tròn | Chỉ diễn giải bậc quan sát trong miền tiệm cận và khi hiệu đủ lớn. |

## 26. Tự kiểm tra

**Câu 1.** Dãy \(x_k\) hội tụ đến \(x^*\) có nghĩa gì?

**Gợi ý:** Với mọi \(\varepsilon>0\), từ một chỉ số đủ lớn, sai khác \(|x_k-x^*|\) nhỏ hơn \(\varepsilon\).

**Câu 2.** Hội tụ tuyến tính khác hội tụ bậc hai như thế nào?

**Gợi ý:** Tuyến tính giảm sai số theo một tỷ lệ cố định nhỏ hơn 1; bậc hai có sai số bước sau tỷ lệ với bình phương sai số bước trước khi đủ gần nghiệm.

**Câu 3.** Vì sao chỉ dùng \(|x_{k+1}-x_k|\) làm tiêu chuẩn dừng có thể nguy hiểm?

**Gợi ý:** Thuật toán có thể đình trệ với bước cập nhật nhỏ nhưng residual vẫn lớn.

**Câu 4.** Sai số tuyệt đối và tương đối được tính ra sao?

**Gợi ý:** Lần lượt là \(|\hat x-x^*|\) và \(|\hat x-x^*|/|x^*|\) khi \(x^*\ne0\).

**Câu 5.** Residual của hệ \(Ax=b\) là gì?

**Gợi ý:** \(r=b-A\hat x\).

**Câu 6.** Residual nhỏ có luôn bảo đảm sai số nghiệm nhỏ không?

**Gợi ý:** Không; cần xem số điều kiện của ma trận \(A\).

**Câu 7.** Conditioning và numerical stability khác nhau ở đâu?

**Gợi ý:** Conditioning mô tả độ nhạy của bài toán; stability mô tả cách thuật toán xử lý sai số số học.

**Câu 8.** Vì sao phép trừ hai số gần nhau có thể mất chữ số có nghĩa?

**Gợi ý:** Các chữ số đầu triệt tiêu, làm sai số làm tròn còn lại chiếm tỷ lệ lớn hơn trong kết quả.

**Câu 9.** Những thông tin nào cần lưu để tái lập một phép tính số?

**Gợi ý:** Dữ liệu và checksum, thuật toán, dung sai, seed/RNG, phiên bản thư viện, phần cứng, cấu hình song song và log.

**Câu 10.** Đặt cùng seed có luôn bảo đảm kết quả giống hệt giữa hai máy không?

**Gợi ý:** Không; thứ tự phép toán, phần cứng, thư viện và cách thực thi song song cũng có thể làm kết quả khác.

## 27. Kết nối với các chủ đề tiếp theo

Kiểm tra hội tụ cho biết một phương pháp có tiến đến nghiệm mục tiêu hay không và tốc độ tiến đến đó. Phân tích sai số giúp đánh giá độ gần của kết quả, còn conditioning và stability giải thích vì sao cùng một dữ liệu có thể tạo ra kết quả nhạy hoặc đáng tin cậy khác nhau. Khả năng tái lập bổ sung thông tin về dữ liệu, thuật toán và môi trường để người khác có thể kiểm tra kết quả.

Trong khoa học máy tính, các nguyên tắc này áp dụng cho giải hệ tuyến tính, tối ưu số, mô phỏng, xử lý tín hiệu, học máy và thuật toán ngẫu nhiên. Một kết quả tính toán đáng tin cậy cần có tiêu chuẩn dừng rõ ràng, bằng chứng về sai số và hội tụ, cùng hồ sơ đủ chi tiết để lặp lại hoặc giải thích những khác biệt giữa các lần chạy.
