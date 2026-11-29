# Tìm nghiệm gần đúng và tiêu chí kiểm tra phần dư

Khi giải phương trình \(f(x)=0\) bằng máy tính, kết quả thường là một số gần đúng \(\widehat x\). Thay số đó vào phương trình cho ta phần dư \(f(\widehat x)\). Phần dư nhỏ là dấu hiệu quan trọng, nhưng không tự bảo đảm rằng \(\widehat x\) gần nghiệm cần tìm.

Trong chương **Tính toán số** của nền tảng toán học cho khoa học máy tính, bài này kết nối logic về sự tồn tại nghiệm, giải tích và số học hữu hạn để xây dựng tiêu chí kiểm tra kết quả. Ta sẽ phân biệt phần dư với sai số nghiệm, dùng khoảng kẹp để có giới hạn sai số, và hiểu vì sao một thuật toán phải báo rõ lý do dừng.

## 1. Bài toán nghiệm cần có miền và mục tiêu rõ ràng

Xét:

\[
f(x)=0,\qquad x\in D.
\]

Miền \(D\) là một phần của bài toán. Với \(f(x)=x^2-2\), có hai nghiệm thực, nhưng yêu cầu “tìm căn bậc hai dương của 2” chỉ quan tâm nghiệm trong \((0,\infty)\).

Trước khi chọn thuật toán, cần xác định:

- Hàm có xác định trên miền đang xét không?
- Cần một nghiệm bất kỳ hay một nghiệm cụ thể?
- Đã biết có nghiệm chưa; có thể có nhiều nghiệm không?
- Độ chính xác mong muốn được đo theo \(x\), theo giá trị \(f(x)\), hay theo cả hai?
- Giá trị hàm được tính chính xác đến mức nào?

Một thuật toán tìm được nghiệm khác với nghiệm mục tiêu không phải là thành công chỉ vì phần dư bằng 0. Ví dụ, phương trình \(x(x-1)=0\) có nghiệm 0 và 1; nếu cần nghiệm gần 1 thì kết quả 0 không đáp ứng mục đích đó.

Trong các ví dụ chính, ta dùng:

\[
f(x)=x^2-2,\qquad x\in[1,2],
\]

với nghiệm duy nhất trong khoảng là \(x^*=\sqrt2\).

## 2. Ba đại lượng không được đánh đồng

### 2.1. Sai số nghiệm

Nếu \(x^*\) là nghiệm mục tiêu, sai số tuyệt đối là:

\[
e=|\widehat x-x^*|.
\]

Đây thường là điều ta thật sự muốn kiểm soát. Khó khăn là chưa biết \(x^*\), nên không thể tính \(e\) trực tiếp trong một bài toán mới.

Sai số tương đối \(|\widehat x-x^*|/|x^*|\) chỉ có ý nghĩa theo công thức này khi \(x^*\neq0\). Với nghiệm gần 0, dung sai tuyệt đối thường là thành phần cần thiết.

### 2.2. Phần dư

Phần dư tại một ứng viên là:

\[
r=f(\widehat x).
\]

Ta có thể đánh giá \(r\) mà không biết nghiệm thật. Nó đo mức độ phương trình được thỏa tại ứng viên, theo đơn vị và thang đo của \(f\).

Ví dụ, với \(\widehat x=1{,}4142\):

\[
r=1{,}4142^2-2=-0{,}00003836.
\]

Đây là phần dư, không phải sai số \(\widehat x-\sqrt2\).

### 2.3. Bước lặp

Trong thuật toán lặp, đặt:

\[
s_k=|x_{k+1}-x_k|.
\]

Bước nhỏ nói rằng hai ứng viên liên tiếp gần nhau. Nó có thể xuất hiện vì đã gần nghiệm, nhưng cũng có thể do thuật toán tiến rất chậm, phép tính bị làm tròn hoặc cơ chế cập nhật không hiệu quả.

| Đại lượng | Đo điều gì? | Có tính trực tiếp được không? |
|---|---|---|
| \(|\widehat x-x^*|\) | Khoảng cách đến nghiệm mục tiêu | Thường chưa biết |
| \(|f(\widehat x)|\) | Mức vi phạm phương trình | Có thể đánh giá, nhưng có sai số tính hàm |
| \(|x_{k+1}-x_k|\) | Mức thay đổi giữa hai bước | Có |
| Độ rộng khoảng kẹp | Miền còn chứa ít nhất một nghiệm theo giả thiết | Có nếu duy trì được khoảng |

Một tiêu chí dừng tốt cần biết mình đang dùng đại lượng nào và kết luận được đến đâu.

## 3. Khi nào phần dư kiểm soát được sai số nghiệm?

### 3.1. Dùng định lý giá trị trung bình

Giả sử \(f\) khả vi trên một khoảng chứa cả \(\widehat x\) và \(x^*\), \(f(x^*)=0\), đồng thời có hằng số \(\mu>0\) sao cho:

\[
|f'(x)|\geq\mu
\]

trên toàn khoảng liên quan. Theo định lý giá trị trung bình, tồn tại \(\xi\) giữa \(\widehat x\) và \(x^*\) thỏa:

\[
f(\widehat x)-f(x^*)=f'(\xi)(\widehat x-x^*).
\]

Do đó:

\[
|\widehat x-x^*|
=\frac{|f(\widehat x)|}{|f'(\xi)|}
\leq\frac{|r|}{\mu}.
\]

Như vậy, phần dư chỉ chuyển thành giới hạn sai số khi có thêm thông tin về độ dốc và vị trí nghiệm.

Với \(f(x)=x^2-2\) trên \([1,2]\), \(f'(x)=2x\geq2\). Tại \(\widehat x=1{,}4142\):

\[
|\widehat x-\sqrt2|
\leq\frac{0{,}00003836}{2}
=0{,}00001918.
\]

Đây là một giới hạn có cơ sở toán học, miễn ứng viên và nghiệm đều nằm trong khoảng đã dùng.

### 3.2. Khi hàm phẳng, phần dư có thể nhỏ dù nghiệm còn xa

Xét:

\[
f(x)=10^{-12}(x-1).
\]

Nghiệm là 1. Với \(\widehat x=100\):

\[
|r|=9{,}9\times10^{-11},
\qquad
|\widehat x-1|=99.
\]

Tiêu chí \(|r|<10^{-8}\) sẽ chấp nhận một ứng viên rất xa nghiệm. Độ dốc chỉ bằng \(10^{-12}\), nên một thay đổi lớn của \(x\) vẫn tạo thay đổi rất nhỏ của \(f(x)\).

Ví dụ khác:

\[
f(x)=(x-1)^8.
\]

Tại \(\widehat x=1{,}01\), phần dư bằng \(10^{-16}\), nhưng sai số nghiệm bằng \(10^{-2}\). Đạo hàm bằng 0 tại nghiệm, nên không có giới hạn dưới dương cho \(|f'|\) trên một khoảng chứa nghiệm đó.

Vì thế không thể chọn một ngưỡng phần dư tuyệt đối rồi áp dụng cho mọi phương trình.

### 3.3. Ước lượng cục bộ bằng đạo hàm

Gần một nghiệm đơn, nơi \(f'(x^*)\neq0\), tuyến tính hóa cho:

\[
\widehat x-x^*\approx\frac{f(\widehat x)}{f'(\widehat x)}.
\]

Độ lớn \(|f(\widehat x)/f'(\widehat x)|\) là một ước lượng hữu ích nếu ứng viên đã ở vùng phù hợp. Nó không tự là giới hạn sai số: đạo hàm tại một điểm không thay thế việc biết đạo hàm trên cả khoảng giữa ứng viên và nghiệm.

Nếu \(f'(\widehat x)\) rất nhỏ, phép chia còn có thể tạo một hiệu chỉnh cực lớn hoặc không ổn định.

## 4. Thang đo của phần dư và ý nghĩa sai số ngược

### 4.1. Nhân phương trình với hằng số không đổi nghiệm

Hai phương trình:

\[
f(x)=0
\quad\text{và}\quad
g(x)=10^6f(x)=0
\]

có cùng tập nghiệm, nhưng phần dư của \(g\) lớn gấp một triệu lần. Nếu dùng cùng ngưỡng tuyệt đối cho cả hai, quyết định chấp nhận có thể khác nhau dù ứng viên không đổi.

Vì vậy, ngưỡng phần dư cần gắn với thang đo có ý nghĩa. Một dạng tiêu chí là:

\[
|f(\widehat x)|
\leq f_{\text{atol}}+f_{\text{rtol}}\,S(\widehat x),
\]

trong đó \(S\) có cùng đơn vị với \(f\), \(f_{\text{atol}}\) có đơn vị của phần dư và \(f_{\text{rtol}}\) không thứ nguyên.

Với đa thức \(f(x)=ax^2+bx+c\), một thang có thể cân nhắc là:

\[
S(x)=|a||x|^2+|b||x|+|c|.
\]

Các số hạng đo độ lớn trước khi triệt tiêu trong phép cộng. Nếu \(S(x)>0\), tỷ số \(|f(x)|/S(x)\) cung cấp một phần dư được chuẩn hóa theo thang đó.

Việc chọn thang cần theo cấu trúc và dữ liệu của bài toán. Chuẩn hóa giúp so sánh mức vi phạm phương trình, nhưng chưa giải quyết được tính nhạy của vị trí nghiệm.

### 4.2. Phần dư nhỏ có thể hiểu là giải đúng một bài toán gần đó

Với \(r=f(\widehat x)\), định nghĩa:

\[
\widetilde f(x)=f(x)-r.
\]

Ta có \(\widetilde f(\widehat x)=0\). Như vậy, \(\widehat x\) là nghiệm chính xác của phương trình đã dịch giá trị hàm đi một lượng \(r\).

Đây là một cách nhìn về **sai số ngược**: phải thay đổi bài toán bao nhiêu để kết quả trở thành nghiệm đúng? Nó khác với **sai số tiến** \(|\widehat x-x^*|\), tức nghiệm thay đổi bao nhiêu.

Nếu bài toán nhạy, thay đổi nhỏ ở phương trình có thể làm nghiệm đổi nhiều. Phần dư nhỏ và sai số nghiệm nhỏ vì thế là hai phát biểu cần liên hệ bằng thông tin về điều kiện của bài toán.

## 5. Chia đôi: dùng khoảng kẹp để kiểm soát vị trí nghiệm

### 5.1. Điều kiện tồn tại nghiệm trong khoảng

Nếu \(f\) liên tục trên \([a,b]\) và \(f(a),f(b)\) trái dấu, định lý giá trị trung gian bảo đảm có ít nhất một nghiệm trong khoảng.

Điều kiện liên tục không được bỏ qua. Hàm \(f(x)=1/x\) có giá trị trái dấu tại −1 và 1 nhưng không có nghiệm; nó không liên tục và không xác định tại 0.

Trái dấu cũng không phải điều kiện cần để có nghiệm. Hàm \((x-1)^2\) có nghiệm trong \([0,2]\), nhưng giá trị ở hai đầu đều dương. Chia đôi dựa trên đổi dấu không phát hiện được mọi kiểu nghiệm từ một khoảng tùy ý.

### 5.2. Bất biến của thuật toán

Với một khoảng trái dấu hợp lệ:

1. Lấy trung điểm \(m=(a+b)/2\).
2. Nếu \(f(m)=0\) trong số học chính xác, đã tìm được nghiệm.
3. Nếu \(f(m)\) cùng dấu với \(f(a)\), thay \(a\) bằng \(m\).
4. Ngược lại, thay \(b\) bằng \(m\).

Bất biến là hai đầu vẫn kẹp ít nhất một nghiệm theo giả thiết liên tục. Mỗi bước làm độ rộng khoảng giảm một nửa.

Sau \(k\) lần thu hẹp từ độ rộng ban đầu \(L=b_0-a_0\), khoảng còn rộng \(L/2^k\). Trung điểm của khoảng đó cách một nghiệm trong khoảng không quá:

\[
\frac{L}{2^{k+1}}.
\]

Muốn sai số trung điểm không quá \(\varepsilon_x>0\), chỉ cần độ rộng còn lại không quá \(2\varepsilon_x\).

Với khoảng ban đầu \([1,2]\) và \(\varepsilon_x=10^{-6}\), 19 lần thu hẹp cho độ rộng \(2^{-19}\); trung điểm cách nghiệm không quá \(2^{-20}<10^{-6}\).

Giới hạn này không cần đạo hàm. Nếu có nhiều nghiệm trong khoảng, nó bảo đảm gần ít nhất một nghiệm được kẹp, chưa tự xác định đó là nghiệm nào theo một yêu cầu bổ sung.

### 5.3. Điều số học hữu hạn làm thay đổi

Trong máy tính, dấu của giá trị hàm có thể sai nếu phép tính hàm không đủ chính xác. Khi đó một quyết định cập nhật khoảng có thể loại mất nghiệm. Bảo đảm toán học của khoảng kẹp cần dấu được đánh giá đáng tin cậy.

Ngoài ra, nếu khoảng đã quá hẹp so với độ phân giải số, trung điểm tính được có thể trùng một đầu mút. Thuật toán cần phát hiện tình trạng không thể thu hẹp tiếp thay vì lặp vô hạn.

Không nên kiểm tra trái dấu bằng phép nhân `fa * fb < 0` một cách máy móc: tích có thể tràn hoặc hụt về 0. Sau khi xử lý giá trị 0 và không hữu hạn, có thể so sánh dấu trực tiếp:

```java
boolean oppositeSigns = (fa < 0.0 && fb > 0.0)
                     || (fa > 0.0 && fb < 0.0);
```

## 6. Newton: dùng độ dốc để tiến nhanh

Phương pháp Newton cập nhật:

\[
x_{k+1}=x_k-\frac{f(x_k)}{f'(x_k)}.
\]

Về hình học, ta thay hàm bằng tiếp tuyến tại \(x_k\), rồi lấy giao điểm của tiếp tuyến với trục hoành.

Với \(f(x)=x^2-2\):

\[
x_{k+1}=\frac12\left(x_k+\frac2{x_k}\right).
\]

Từ \(x_0=1{,}5\), các giá trị xấp xỉ trong số học chính xác là:

| Bước | \(x_k\) | \(|f(x_k)|\), xấp xỉ |
|---:|---:|---:|
| 0 | 1,5 | 0,25 |
| 1 | 1,416666666667 | \(6{,}9444\times10^{-3}\) |
| 2 | 1,414215686275 | \(6{,}0073\times10^{-6}\) |
| 3 | 1,414213562375 | \(4{,}5106\times10^{-12}\) |

Các phần dư trong bảng dựa trên giá trị lặp trước khi làm tròn để hiển thị. Nếu thay lại số đã làm tròn, chữ số cuối có thể khác.

Gần nghiệm đơn, với hàm đủ trơn và điểm bắt đầu đủ gần, Newton hội tụ bậc hai trong số học chính xác. Tuy nhiên, thuật toán có thể gặp:

- Đạo hàm bằng 0 hoặc quá nhỏ.
- Bước nhảy ra ngoài miền xác định.
- Phân kỳ hoặc đi vào chu kỳ.
- Hội tụ đến một nghiệm khác với mục tiêu.
- Chững do độ chính xác hữu hạn hoặc sai số tính hàm.

Với nghiệm bội, tốc độ có thể giảm. Ví dụ, Newton cho \(f(x)=(x-1)^2\), khi \(x\neq1\), cho:

\[
x_{k+1}=\frac{x_k+1}{2}.
\]

Sai số chỉ giảm một nửa mỗi bước, dù phần dư là bình phương của sai số. Không nên dùng cùng kỳ vọng về tốc độ cho mọi phương trình.

Một cách kết hợp là duy trì khoảng kẹp và chỉ nhận bước Newton khi nó phù hợp với các điều kiện bảo vệ; nếu không, dùng bước chia đôi. Khoảng kẹp cung cấp kiểm soát vị trí, còn Newton có thể giúp giảm số lần lặp khi ở vùng thuận lợi.

## 7. Xây dựng tiêu chí dừng có ý nghĩa

### 7.1. Tiêu chí theo vị trí

Nếu có khoảng kẹp \([a_k,b_k]\), trung điểm \(m_k\) có giới hạn sai số:

\[
E_x\leq\frac{b_k-a_k}{2}.
\]

Có thể yêu cầu:

\[
\frac{b_k-a_k}{2}
\leq x_{\text{atol}}+x_{\text{rtol}}|m_k|.
\]

Đây là quy ước dung sai dùng thang của giá trị xấp xỉ. Thành phần tuyệt đối giúp xử lý nghiệm gần 0. Các dung sai theo \(x\) mang ý nghĩa khác với dung sai theo \(f\).

### 7.2. Tiêu chí theo phần dư

Dùng:

\[
|f(x_k)|\leq f_{\text{atol}}+f_{\text{rtol}}S(x_k)
\]

để kiểm tra mức thỏa phương trình. Nếu còn có giới hạn dưới \(\mu\) cho độ lớn đạo hàm trên khoảng cần thiết, có thể chuyển nó thành giới hạn sai số nghiệm.

Phần dư nhỏ đặc biệt hữu ích để kiểm tra chéo một kết quả do thuật toán khác trả về. Tuy vậy, ứng viên phải thuộc miền bài toán và cần đánh giá phần dư bằng một biểu thức đủ ổn định.

### 7.3. Tiêu chí theo bước lặp

Một điều kiện thường gặp là:

\[
|x_{k+1}-x_k|
\leq x_{\text{atol}}+x_{\text{rtol}}|x_{k+1}|.
\]

Nó phát hiện thay đổi nhỏ. Nếu bước đã nhỏ nhưng phần dư còn lớn theo thang hợp lý, nên báo chững hoặc chưa hội tụ, thay vì xem đó là kết quả đạt yêu cầu.

Khi `xNext == x` trong số dấu phẩy động, máy không biểu diễn được thay đổi của bước đó. Đây là trạng thái cần xử lý, không phải một chứng minh rằng \(f(x)=0\).

### 7.4. Phân biệt lý do dừng

Một bộ giải nên báo rõ những trạng thái như:

| Trạng thái | Ý nghĩa |
|---|---|
| Khoảng kẹp đạt dung sai | Có giới hạn vị trí theo khoảng và giả thiết dấu |
| Phần dư đạt dung sai | Phương trình được thỏa ở mức đã chọn |
| Giá trị hàm tính được bằng 0 | Phép đánh giá trả 0; cần hiểu độ chính xác của phép đánh giá |
| Chững số học | Không thể tạo bước hoặc trung điểm mới có ý nghĩa |
| Hết ngân sách | Đã đạt giới hạn số vòng hoặc số lần tính hàm |
| Gặp giá trị không hữu hạn | Có lỗi miền hoặc vấn đề số học cần xem lại |

Các trạng thái này không có cùng mức bảo đảm. Hết số vòng lặp không được đổi nhãn thành hội tụ chỉ vì thuật toán đã phải dừng.

## 8. Quy trình chia đôi có thể kiểm tra được

Mã giả sau nhấn mạnh dữ liệu cần trả về, thay vì chỉ trả một số:

```text
Đầu vào: f, a < b, dung sai vị trí, số vòng tối đa
Kiểm tra đầu vào và tính fa = f(a), fb = f(b)
Xử lý đầu mút có giá trị hàm bằng 0
Yêu cầu fa và fb trái dấu, mọi giá trị đánh giá hữu hạn

Lặp trong ngân sách:
    m = trung điểm tính an toàn của [a, b]
    nếu m trùng a hoặc b:
        trả ứng viên, khoảng hiện tại, trạng thái CHỮNG

    fm = f(m)
    nếu fm không hữu hạn:
        trả trạng thái LỖI ĐÁNH GIÁ

    nếu fm bằng 0:
        trả m, fm, khoảng hiện tại, trạng thái GIÁ TRỊ HÀM BẰNG 0

    nếu nửa độ rộng khoảng đạt dung sai vị trí:
        trả m, fm, khoảng hiện tại, trạng thái ĐẠT DUNG SAI KHOẢNG

    nếu fm cùng dấu với fa:
        a = m; fa = fm
    ngược lại:
        b = m; fb = fm

Trả khoảng hiện tại và trạng thái HẾT NGÂN SÁCH
```

“Trung điểm tính an toàn” cần theo miền biểu diễn. Biểu thức `(a + b) / 2` có thể tràn dù trung điểm hữu hạn; `a + (b - a) / 2` tránh một kiểu tràn nhưng hiệu `b - a` cũng có thể tràn với hai đầu rất xa nhau. Cài đặt cần xử lý thang số mà nó cam kết hỗ trợ, thay vì coi một công thức là an toàn trên mọi đầu vào hữu hạn.

Nếu dùng kết quả trong hệ thống khác, nên lưu cả khoảng cuối, phần dư, số lần tính hàm và trạng thái. Các thông tin này giúp người gọi quyết định có đủ bằng chứng cho mục đích của mình không.

## 9. Phần dư tính trên máy cũng có sai số

Giả sử máy tính trả:

\[
\widehat r=\widehat f(\widehat x),
\]

và biết giới hạn sai số đánh giá:

\[
|\widehat f(\widehat x)-f(\widehat x)|\leq\eta.
\]

Khi đó:

\[
|f(\widehat x)|\leq|\widehat r|+\eta.
\]

Nếu áp dụng được giới hạn đạo hàm \(\mu>0\), ta có:

\[
|\widehat x-x^*|
\leq\frac{|\widehat r|+\eta}{\mu}.
\]

Khi \(|\widehat r|\) nhỏ hơn nhiều so với \(\eta\), tiếp tục ép phần dư tính được giảm không tạo cùng mức cải thiện về bằng chứng sai số thật. Một giá trị 0 có thể xuất hiện vì làm tròn hoặc hụt số.

Với \(x^2-2\) gần nghiệm, hai số gần nhau bị trừ. Đây là điều tự nhiên khi kiểm tra phần dư, nhưng phải xét độ chính xác của cả phép bình phương lẫn phép trừ. Tính lại cùng một biểu thức ở cùng độ chính xác không tạo ra một phép kiểm chứng độc lập.

Có thể cần độ chính xác cao hơn, biểu thức khác ổn định hơn hoặc một kỹ thuật tính khoảng có bảo đảm, tùy mức độ chắc chắn cần đạt. Không nên yêu cầu dung sai vượt quá khả năng đáng tin cậy của phép đánh giá hàm mà không thay đổi cách tính.

## 10. Độ chính xác của nghiệm phải phù hợp dữ liệu đầu vào

Giả sử bài toán là:

\[
x^2-c=0,\qquad x>0,
\]

với \(c\) là dữ liệu đo. Nghiệm là \(x=\sqrt c\), và với thay đổi nhỏ:

\[
\Delta x\approx\frac{\Delta c}{2\sqrt c}.
\]

Nếu \(c\approx2\) nhưng chưa chắc chắn ở mức \(10^{-6}\), vị trí nghiệm đã có độ bất định cỡ \(3{,}5\times10^{-7}\) theo tuyến tính hóa. Giải phương trình của giá trị \(c\) đã ghi đến hàng chục chữ số vẫn không làm mất độ bất định đó.

Ở đây cần phân biệt:

- Sai số của bộ giải đối với phương trình đã cho.
- Độ bất định của phương trình do dữ liệu hoặc mô hình.

Một bộ giải chính xác vẫn có ích, nhưng báo cáo kết quả cần tránh trình bày mọi chữ số tính được như thể đều phản ánh thông tin thực của đầu vào.

## 11. Một mẫu báo cáo nghiệm gần đúng

Với \(f(x)=x^2-2\) trên \([1,2]\), một báo cáo có thể gồm:

> Ứng viên thuộc khoảng tìm kiếm và có phần dư tính được ở mức đã ghi. Khoảng kẹp cuối có nửa độ rộng không quá dung sai vị trí. Hàm liên tục và tăng trên khoảng; giả sử dấu được đánh giá đúng, khoảng chứa đúng một nghiệm. Thuật toán dừng vì đạt dung sai khoảng, không phải vì hết số vòng lặp.

Trong một kết quả cụ thể, cần điền các giá trị số cho ứng viên, phần dư, khoảng và dung sai. Nếu chỉ có phần dư đạt ngưỡng nhưng chưa có giới hạn sai số vị trí, hãy báo đúng mức kết luận đó.

Một danh sách kiểm tra ngắn trước khi nhận kết quả:

1. Ứng viên có thuộc miền và đúng nhánh nghiệm mục tiêu không?
2. Phần dư có nhỏ theo thang phù hợp không?
3. Có giới hạn vị trí từ khoảng kẹp hoặc từ đạo hàm không?
4. Sai số đánh giá hàm có thể lớn hơn phần dư đang báo không?
5. Thuật toán dừng vì hội tụ, chững hay hết ngân sách?
6. Độ chính xác đang yêu cầu có phù hợp dữ liệu đầu vào không?

## 12. Bài tập tự thực hành

### Bài 1: Chuyển phần dư thành giới hạn sai số

Với \(f(x)=x^2-2\), ứng viên thuộc \([1,2]\) có \(|f(\widehat x)|\leq10^{-8}\). Hãy cho một giới hạn sai số vị trí dùng thông tin trên toàn khoảng.

**Gợi ý:** \(|f'(x)|\geq2\), nên \(|\widehat x-\sqrt2|\leq5\times10^{-9}\), nếu phần dư được đánh giá đúng hoặc đã bao gồm sai số đánh giá.

### Bài 2: Phần dư nhỏ nhưng nghiệm chưa đủ gần

Với \(f(x)=(x-1)^4\) và \(\widehat x=1{,}001\), tính phần dư và sai số nghiệm. Ngưỡng phần dư \(10^{-10}\) có bảo đảm sai số vị trí \(10^{-6}\) trong trường hợp này không?

**Gợi ý:** phần dư là \(10^{-12}\), sai số vị trí là \(10^{-3}\). Ứng viên đạt ngưỡng phần dư nhưng không đạt yêu cầu vị trí.

### Bài 3: Kiểm tra điều kiện của chia đôi

Vì sao trái dấu tại hai đầu không đủ để áp dụng lập luận tồn tại nghiệm cho \(f(x)=1/x\) trên \([-1,1]\)? Vì sao không trái dấu cũng chưa đủ để kết luận không có nghiệm cho \((x-1)^2\) trên \([0,2]\)?

**Gợi ý:** bài thứ nhất vi phạm tính liên tục trên cả khoảng; bài thứ hai có nghiệm tiếp xúc trục hoành mà không đổi dấu.

### Bài 4: Đọc trạng thái dừng

Một bộ giải báo `xNext == x` nhưng phần dư chuẩn hóa vẫn lớn. Hãy nêu cách diễn giải phù hợp và thông tin nên trả cho người gọi.

**Gợi ý:** có dấu hiệu chững số học hoặc cập nhật không hiệu quả; chưa đủ cơ sở báo đạt nghiệm. Nên trả ứng viên, phần dư, khoảng nếu có, số vòng và lý do dừng để có thể thay đổi phương pháp hoặc độ chính xác.

Tìm nghiệm gần đúng không kết thúc ở việc tạo ra một số. Cần xác định số đó thỏa phương trình đến mức nào, gần nghiệm mục tiêu đến đâu và những giả thiết nào làm cho kết luận ấy đáng tin cậy.
