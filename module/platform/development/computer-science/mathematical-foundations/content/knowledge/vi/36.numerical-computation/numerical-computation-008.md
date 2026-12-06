# Tìm nghiệm gần đúng và tiêu chí kiểm tra phần dư

Trong tính toán số, nghiệm chính xác thường không thể biểu diễn hoặc tìm được bằng một công thức đóng. Ta thay nó bằng một giá trị gần đúng do thuật toán tạo ra, rồi cần quyết định khi nào kết quả đủ tốt để dừng. Một con số gần đúng chỉ có ý nghĩa khi ta biết nó thỏa phương trình đến mức nào và sai số có thể lớn đến đâu.

**Phần dư** (*residual*) đo mức độ một nghiệm gần đúng không thỏa phương trình đã cho. Tuy nhiên, phần dư nhỏ không phải lúc nào cũng đồng nghĩa với sai số nghiệm nhỏ: mối liên hệ này còn phụ thuộc độ nhạy và điều kiện của bài toán. Bài học thuộc chương **Tính toán số** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, nơi các công cụ toán học được dùng để phân tích độ chính xác, độ ổn định và hành vi của thuật toán. Ta sẽ xây dựng phần dư cho phương trình vô hướng, hệ phương trình tuyến tính và hệ phi tuyến; so sánh các tiêu chí dừng; rồi thực hành với phương pháp chia đôi, Newton và Python.

## 1. Nghiệm chính xác và nghiệm gần đúng

Xét bài toán tìm nghiệm của phương trình:

\[
f(x)=0.
\]

Nghiệm chính xác \(x^*\) thỏa:

\[
f(x^*)=0.
\]

Một thuật toán số thường trả về một giá trị gần đúng \(\widehat{x}\). Nói chung:

\[
f(\widehat{x})\ne0.
\]

Ta quan tâm ít nhất hai đại lượng:

- **Sai số nghiệm** (*error*): độ lệch giữa nghiệm gần đúng và nghiệm chính xác,

\[
e=\widehat{x}-x^*,\qquad |e|=|\widehat{x}-x^*|.
\]

- **Phần dư** (*residual*): mức vi phạm phương trình tại nghiệm gần đúng,

\[
\boxed{r=f(\widehat{x}).}
\]

Sai số đo khoảng cách đến nghiệm thật; phần dư đo mức độ phương trình chưa được thỏa. Khi chưa biết \(x^*\), ta thường không thể tính trực tiếp sai số, nhưng có thể tính phần dư vì biết hàm \(f\).

Với hệ phương trình tuyến tính \(Ax=b\), nghiệm chính xác \(x^*\) thỏa \(Ax^*=b\). Với nghiệm gần đúng \(\widehat{x}\), phần dư thường được định nghĩa:

\[
\boxed{r=b-A\widehat{x}.}
\]

Một số tài liệu dùng \(A\widehat{x}-b\); hai quy ước chỉ khác dấu và có cùng chuẩn. Trong bài này, ta dùng \(r=b-A\widehat{x}\).

## 2. Phần dư của phương trình vô hướng

Với phương trình \(f(x)=0\), phần dư tại \(\widehat{x}\) là:

\[
r=f(\widehat{x}).
\]

Độ lớn:

\[
|r|=|f(\widehat{x})|
\]

cho biết giá trị hàm tại điểm gần đúng còn cách 0 bao xa.

### Ví dụ

Ta cần tìm nghiệm dương của:

\[
f(x)=x^2-2=0.
\]

Nghiệm chính xác là \(x^*=\sqrt2\). Nếu thuật toán trả về:

\[
\widehat{x}=1.4142,
\]

thì phần dư là:

\[
r=(1.4142)^2-2=-0.00001236.
\]

Độ lớn phần dư:

\[
|r|=1.236\times10^{-5}.
\]

Phần dư nhỏ cho thấy phương trình được thỏa khá sát. Nhưng muốn kết luận sai số của \(\widehat{x}\) nhỏ đến mức nào, ta cần thêm thông tin về hàm quanh nghiệm.

## 3. Phần dư không đồng nhất với sai số nghiệm

Định lý giá trị trung bình cho biết nếu \(f\) khả vi trên đoạn nối \(x^*\) và \(\widehat{x}\), thì tồn tại \(\xi\) nằm giữa hai điểm sao cho:

\[
f(\widehat{x})-f(x^*)=f'(\xi)(\widehat{x}-x^*).
\]

Vì \(f(x^*)=0\), ta có:

\[
\boxed{|r|=|f'(\xi)|\,|\widehat{x}-x^*|.}
\]

Do đó:

\[
|\widehat{x}-x^*|
=\frac{|r|}{|f'(\xi)|}
\]

khi \(f'(\xi)\ne0\).

Nếu biết một hằng số \(m>0\) sao cho:

\[
|f'(x)|\ge m
\]

trên đoạn đang xét, thì:

\[
\boxed{|\widehat{x}-x^*|\le\frac{|r|}{m}.}
\]

Đây là một chặn sai số từ phần dư. Nếu đạo hàm rất nhỏ gần nghiệm, một phần dư nhỏ vẫn có thể tương ứng với sai số đáng kể.

### Ví dụ phần dư nhỏ nhưng sai số lớn

Xét:

\[
f(x)=10^{-8}(x-1).
\]

Nghiệm chính xác là \(x^*=1\). Tại \(\widehat{x}=0\):

\[
|r|=|f(0)|=10^{-8},
\]

nhưng:

\[
|\widehat{x}-x^*|=1.
\]

Phần dư rất nhỏ vì hàm có độ dốc rất nhỏ, không phải vì \(\widehat{x}\) gần nghiệm.

### Ví dụ phụ thuộc phi tuyến

Với:

\[
f(x)=(x-1)^2,
\]

phần dư tại \(\widehat{x}\) bằng:

\[
|r|=|\widehat{x}-1|^2.
\]

Ở ví dụ này sai số bằng \(\sqrt{|r|}\), chứ không bằng \(|r|\). Vì đạo hàm tại nghiệm bằng 0, không có chặn tuyến tính kiểu \(|e|\le |r|/m\) với \(m>0\) trong một lân cận của nghiệm.

## 4. Phần dư tương đối và phần dư có chuẩn hóa

Một ngưỡng tuyệt đối như \(|r|\le10^{-6}\) có thể quá nghiêm với bài toán có thang đo rất lớn, nhưng lại quá lỏng với bài toán có thang đo rất nhỏ.

Vì vậy, ngoài phần dư tuyệt đối, ta thường dùng **phần dư tương đối** hoặc một đại lượng có chuẩn hóa.

Với phương trình vô hướng, một cách chuẩn hóa đơn giản là:

\[
\boxed{\rho_f=
\frac{|f(\widehat{x})|}{s_f},}
\]

trong đó \(s_f>0\) là thang đo đại diện của giá trị hàm. Thang đo có thể là một hằng số đặc trưng của bài toán hoặc một đại lượng được suy ra từ các số hạng của biểu thức. Không có một mẫu số chuẩn duy nhất cho mọi phương trình; cần nêu rõ cách chọn \(s_f\).

Ví dụ, với phương trình:

\[
10^6x-10^6=0,
\]

phần dư tuyệt đối tại \(\widehat{x}=1.000001\) là:

\[
|r|=|10^6(1.000001)-10^6|=1.
\]

Con số 1 có vẻ lớn nếu chỉ nhìn riêng, nhưng so với thang đo \(10^6\), sai lệch tương đối của biểu thức là khoảng \(10^{-6}\).

Chuẩn hóa hữu ích khi so sánh các bài toán có đơn vị hoặc độ lớn khác nhau. Tuy nhiên, phải tránh chia cho một đại lượng có thể bằng 0 hoặc quá nhỏ; trong trường hợp đó cần dùng thang đo thay thế hoặc chỉ báo tuyệt đối.

## 5. Phần dư của hệ phương trình tuyến tính

Xét hệ:

\[
Ax=b,
\]

trong đó \(A\in\mathbb R^{n\times n}\), \(b\in\mathbb R^n\). Với nghiệm gần đúng \(\widehat{x}\), phần dư là:

\[
\boxed{r=b-A\widehat{x}.}
\]

Nếu \(r=0\), thì \(\widehat{x}\) thỏa hệ chính xác theo số học thực. Trong máy tính, phép nhân ma trận và phép trừ có làm tròn, nên giá trị phần dư tính được cũng có thể chứa sai số dấu phẩy động.

Ta thường đo độ lớn phần dư bằng một chuẩn vectơ:

\[
\|r\|_2=\sqrt{\sum_{i=1}^{n}r_i^2}
\]

hoặc:

\[
\|r\|_\infty=\max_i|r_i|.
\]

Chuẩn 2 phản ánh độ lớn tổng hợp của các thành phần; chuẩn vô cùng phản ánh sai lệch lớn nhất ở một phương trình.

### Ví dụ

Xét:

\[
A=\begin{pmatrix}2&1\\1&3\end{pmatrix},
\qquad
b=\begin{pmatrix}5\\7\end{pmatrix}.
\]

Nghiệm chính xác là:

\[
x^*=\begin{pmatrix}8/5\\9/5\end{pmatrix}.
\]

Giả sử thuật toán trả về:

\[
\widehat{x}=\begin{pmatrix}1.6\\1.79\end{pmatrix}.
\]

Khi đó:

\[
A\widehat{x}
=\begin{pmatrix}2(1.6)+1.79\\1.6+3(1.79)\end{pmatrix}
=\begin{pmatrix}4.99\\6.97\end{pmatrix}.
\]

Phần dư:

\[
r=b-A\widehat{x}
=\begin{pmatrix}0.01\\0.03\end{pmatrix}.
\]

Chuẩn 2:

\[
\|r\|_2=\sqrt{0.01^2+0.03^2}
\approx0.03162.
\]

Chuẩn vô cùng:

\[
\|r\|_\infty=0.03.
\]

## 6. Phần dư tương đối cho hệ tuyến tính

Một chỉ báo phổ biến là:

\[
\boxed{\rho_{\mathrm{rel}}=
\frac{\|b-A\widehat{x}\|}{\|b\|}.}
\]

Đại lượng này cho biết phần dư so với độ lớn của vế phải. Ta có thể dùng chuẩn 2 hoặc chuẩn vô cùng, nhưng phải nhất quán khi so sánh kết quả.

Nếu \(b=0\), mẫu số bằng 0 và công thức không xác định. Khi đó cần dùng một thang đo khác, chẳng hạn:

\[
\|A\|\,\|\widehat{x}\|,
\]

hoặc một mẫu số có thêm ngưỡng bảo vệ. Không được báo cáo phần dư tương đối bằng cách chia cho 0.

Một chỉ báo chuẩn hóa theo dữ liệu thường dùng là:

\[
\boxed{
\eta=
\frac{\|b-A\widehat{x}\|}
{\|A\|\,\|\widehat{x}\|+\|b\|}.
}
\]

Đây là phần dư tương đối theo chuẩn có xét đồng thời thang đo của ma trận, nghiệm gần đúng và vế phải. Với mẫu số dương, \(\eta\) không phụ thuộc đơn vị đo chung của phương trình. Nếu cả tử và mẫu bằng 0, cần xử lý riêng theo cấu trúc bài toán.

## 7. Phần dư và sai số tiến của hệ tuyến tính

Gọi \(x^*\) là nghiệm chính xác và đặt:

\[
e=\widehat{x}-x^*.
\]

Vì \(Ax^*=b\), ta có:

\[
r=b-A\widehat{x}
=Ax^*-A\widehat{x}
=-Ae.
\]

Nếu \(A\) khả nghịch:

\[
e=-A^{-1}r.
\]

Suy ra:

\[
\boxed{\|e\|\le\|A^{-1}\|\,\|r\|.}
\]

Đây là chặn sai số tiến từ phần dư. Nếu chuẩn của \(A^{-1}\) lớn, phần dư nhỏ vẫn có thể tạo sai số nghiệm lớn.

Với chuẩn ma trận tương thích và \(b\ne0\), ta có thêm chặn:

\[
\boxed{
\frac{\|\widehat{x}-x^*\|}{\|x^*\|}
\le
\kappa(A)\frac{\|r\|}{\|b\|},
}
\]

trong đó:

\[
\kappa(A)=\|A\|\,\|A^{-1}\|
\]

là **số điều kiện** (*condition number*) của ma trận theo chuẩn đang dùng.

Số điều kiện lớn có nghĩa bài toán nhạy với nhiễu. Do đó, khi đánh giá nghiệm của hệ tuyến tính, nên xem cả phần dư lẫn số điều kiện của ma trận.

## 8. Sai số tiến và sai số lùi

Hai cách đánh giá nghiệm số trả lời hai câu hỏi khác nhau.

**Sai số tiến** (*forward error*) đo độ lệch giữa nghiệm tính được và nghiệm chính xác:

\[
\|\widehat{x}-x^*\|.
\]

**Sai số lùi** (*backward error*) hỏi: nghiệm \(\widehat{x}\) có phải nghiệm chính xác của một bài toán chỉ bị nhiễu rất nhỏ so với bài toán ban đầu hay không?

Với hệ \(Ax=b\), phần dư \(r=b-A\widehat{x}\) cho thấy:

\[
A\widehat{x}=b-r.
\]

Như vậy, \(\widehat{x}\) là nghiệm chính xác của hệ có cùng ma trận \(A\) nhưng vế phải bị nhiễu thành \(b-r\). Phần dư nhỏ so với thang đo phù hợp là dấu hiệu nghiệm có sai số lùi nhỏ.

Sai số lùi nhỏ không tự động bảo đảm sai số tiến nhỏ. Nếu bài toán có số điều kiện lớn, một nhiễu rất nhỏ trong dữ liệu vẫn có thể làm nghiệm thay đổi nhiều.

## 9. Phần dư của hệ phi tuyến

Với hệ phương trình phi tuyến:

\[
F(x)=0,\qquad F:\mathbb R^n\to\mathbb R^m,
\]

nghiệm gần đúng \(\widehat{x}\) có vectơ phần dư:

\[
\boxed{r=F(\widehat{x}).}
\]

Ta có thể dùng chuẩn:

\[
\|r\|_2,\qquad \|r\|_\infty
\]

để đo mức độ vi phạm của hệ. Với hệ có các phương trình khác thang đo, nên chuẩn hóa từng thành phần trước khi tổng hợp.

Nếu Jacobian \(J_F(x)\) khả nghịch gần nghiệm và có số điều kiện tốt, phần dư nhỏ thường cung cấp thông tin hữu ích về sai số nghiệm. Nếu Jacobian suy biến hoặc gần suy biến, quan hệ giữa phần dư và sai số có thể rất kém.

Trong thuật toán Newton cho hệ phi tuyến, mỗi bước giải hệ tuyến tính:

\[
J_F(x_k)\Delta x_k=-F(x_k),
\qquad x_{k+1}=x_k+\Delta x_k.
\]

Phần dư phi tuyến được đánh giá lại tại \(x_{k+1}\), không nên chỉ dựa vào việc hệ tuyến tính Newton ở bước hiện tại được giải chính xác đến đâu.

## 10. Các tiêu chí dừng phổ biến

Một thuật toán lặp thường sinh ra dãy xấp xỉ:

\[
x_0,x_1,x_2,\ldots
\]

Ta cần một quy tắc dừng có thể kiểm tra được. Các tiêu chí thường dùng gồm:

### 10.1. Tiêu chí phần dư tuyệt đối

Với phương trình vô hướng:

\[
|f(x_k)|\le\text{tol}_f.
\]

Với hệ:

\[
\|F(x_k)\|\le\text{tol}_F.
\]

Ưu điểm là trực tiếp đo mức độ thỏa phương trình. Nhược điểm là nhạy với thang đo của hàm và không luôn phản ánh sai số nghiệm.

### 10.2. Tiêu chí phần dư tương đối

Một dạng tổng quát:

\[
\frac{\|r_k\|}{s}\le\text{tol}_{\mathrm{rel}},
\]

trong đó \(s>0\) là thang đo được chọn. Với hệ tuyến tính, có thể lấy \(s=\|b\|\) nếu \(b\ne0\), hoặc dùng mẫu số chuẩn hóa có cả \(\|A\|\|\widehat{x}\|\).

### 10.3. Tiêu chí bước lặp

Độ thay đổi giữa hai lần lặp:

\[
\|x_{k+1}-x_k\|\le\text{tol}_x.
\]

Có thể dùng phiên bản tương đối:

\[
\frac{\|x_{k+1}-x_k\|}
{\max(1,\|x_{k+1}\|)}
\le\text{tol}_x.
\]

Tiêu chí này cho biết thuật toán gần như không thay đổi nghiệm giữa hai bước. Tuy nhiên, bước nhỏ có thể xuất hiện do thuật toán bị kẹt, do đạo hàm quá lớn hoặc do giới hạn độ chính xác máy, ngay cả khi phần dư còn lớn.

### 10.4. Tiêu chí khoảng kẹp

Nếu phương pháp duy trì một khoảng \([a_k,b_k]\) chắc chắn chứa nghiệm, có thể dừng khi:

\[
b_k-a_k\le2\,\text{tol}_x.
\]

Trả về trung điểm \(m_k=(a_k+b_k)/2\) thì:

\[
|m_k-x^*|\le\frac{b_k-a_k}{2}
\le\text{tol}_x.
\]

Đây là chặn sai số nghiệm trực tiếp, với điều kiện khoảng thực sự chứa nghiệm.

### 10.5. Giới hạn số vòng lặp

Luôn nên đặt số vòng lặp tối đa:

\[
k\le k_{\max}.
\]

Nếu đạt \(k_{\max}\) mà các tiêu chí chưa thỏa, thuật toán phải báo chưa hội tụ hoặc dừng do giới hạn lặp, không được tuyên bố đã tìm được nghiệm đạt độ chính xác yêu cầu.

## 11. Kết hợp tiêu chí dừng

Một tiêu chí dừng thực tế thường kết hợp phần dư với bước lặp hoặc sai số khoảng:

\[
\|r_k\|\le\text{tol}_{\mathrm{abs}}
+\text{tol}_{\mathrm{rel}}\,s
\]

và:

\[
\|x_{k+1}-x_k\|
\le\text{tol}_x(1+\|x_{k+1}\|).
\]

Với phương pháp có khoảng kẹp, có thể dùng điều kiện phần dư cùng độ rộng khoảng. Kết hợp giúp tránh hai tình huống:

- Bước lặp nhỏ nhưng phương trình vẫn chưa được thỏa.
- Phần dư nhỏ nhưng bài toán quá nhạy khiến sai số nghiệm có thể còn lớn.

Không có một bộ ngưỡng đúng cho mọi ứng dụng. Ngưỡng phải phù hợp với độ chính xác cần thiết, đơn vị đo, sai số dữ liệu đầu vào và độ nhạy của bài toán.

## 12. Tìm nghiệm bằng phương pháp chia đôi

Cho hàm liên tục \(f\) trên đoạn \([a,b]\) và:

\[
f(a)f(b)<0.
\]

Theo định lý giá trị trung gian, tồn tại ít nhất một nghiệm trong \((a,b)\).

Phương pháp chia đôi (*bisection*) lặp lại:

1. Tính trung điểm \(m=(a+b)/2\).
2. Nếu \(f(m)=0\), tìm được nghiệm chính xác trong số học thực.
3. Nếu \(f(a)f(m)<0\), thay \(b=m\).
4. Ngược lại, thay \(a=m\).

Sau mỗi vòng, đoạn mới vẫn chứa ít nhất một nghiệm. Độ rộng giảm một nửa:

\[
b_k-a_k=\frac{b_0-a_0}{2^k}.
\]

Nếu trả về trung điểm, sai số được chặn bởi:

\[
\boxed{|m_k-x^*|\le\frac{b_0-a_0}{2^{k+1}}.}
\]

Để bảo đảm sai số không vượt \(\text{tol}_x\), cần:

\[
\frac{b_0-a_0}{2^{k+1}}\le\text{tol}_x.
\]

Chia đôi có tốc độ hội tụ tuyến tính nhưng đáng tin cậy khi hàm liên tục và có đổi dấu ở hai đầu đoạn. Nó không yêu cầu đạo hàm.

## 13. Ví dụ chia đôi để tìm căn bậc hai của 2

Giải:

\[
f(x)=x^2-2=0
\]

trên đoạn \([1,2]\). Ta có:

\[
f(1)=-1,\qquad f(2)=2.
\]

Vì tích âm, đoạn chứa ít nhất một nghiệm.

Các vòng đầu:

| Vòng | \(a_k\) | \(b_k\) | Trung điểm \(m_k\) | \(f(m_k)\) |
|---:|---:|---:|---:|---:|
| 1 | 1 | 2 | 1.5 | 0.25 |
| 2 | 1 | 1.5 | 1.25 | -0.4375 |
| 3 | 1.25 | 1.5 | 1.375 | -0.109375 |
| 4 | 1.375 | 1.5 | 1.4375 | 0.06640625 |
| 5 | 1.375 | 1.4375 | 1.40625 | -0.0224609375 |

Sau 5 vòng, khoảng chứa nghiệm là \([1.40625,1.4375]\), có độ rộng \(0.03125\). Trung điểm xấp xỉ:

\[
m_5=1.421875.
\]

Chỉ báo khoảng cho sai số:

\[
|m_5-\sqrt2|\le0.015625.
\]

Phần dư tại trung điểm có thể dùng để đánh giá mức thỏa phương trình, nhưng chặn sai số ở đây đến từ khoảng kẹp nên không phụ thuộc độ lớn đạo hàm.

## 14. Phương pháp Newton

Nếu \(f\) khả vi và \(f'(x_k)\ne0\), phương pháp Newton cập nhật:

\[
\boxed{x_{k+1}=x_k-\frac{f(x_k)}{f'(x_k)}.}
\]

Ý tưởng là thay đồ thị hàm gần \(x_k\) bằng tiếp tuyến rồi lấy giao điểm của tiếp tuyến với trục hoành làm xấp xỉ mới.

Khi nghiệm đơn, điểm khởi tạo đủ gần và các điều kiện trơn thích hợp được thỏa, Newton thường hội tụ bậc hai: số chữ số đúng có thể tăng nhanh sau khi đã vào vùng hội tụ.

Nhưng Newton không bảo đảm hội tụ từ mọi điểm đầu. Nó có thể:

- phân kỳ hoặc dao động;
- đi đến nghiệm khác với nghiệm mong muốn;
- gặp đạo hàm bằng 0;
- tạo bước nhảy quá lớn;
- dừng ở vùng mà phần dư không đủ nhỏ.

Vì vậy, cần kiểm tra cả phần dư, bước lặp và điều kiện hợp lệ của phép chia.

## 15. Ví dụ Newton cho phương trình \(x^2-2=0\)

Ta có:

\[
f(x)=x^2-2,\qquad f'(x)=2x.
\]

Công thức Newton:

\[
x_{k+1}=x_k-\frac{x_k^2-2}{2x_k}
=\frac12\left(x_k+\frac2{x_k}\right).
\]

Chọn \(x_0=1\):

| \(k\) | \(x_k\) | \(|f(x_k)|\) |
|---:|---:|---:|
| 0 | 1 | 1 |
| 1 | 1.5 | 0.25 |
| 2 | 1.4166666667 | khoảng 0.00694444 |
| 3 | 1.4142156863 | khoảng \(6.0073\times10^{-6}\) |
| 4 | 1.4142135624 | khoảng \(4.51\times10^{-12}\) |

Sau vài bước, phần dư giảm rất nhanh. Tuy nhiên, nếu yêu cầu sai số nghiệm cụ thể, vẫn cần xét điều kiện của bài toán hoặc một chặn sai số, thay vì chỉ nhìn bảng giá trị.

## 16. Phương pháp dây cung (secant)

Phương pháp secant thay đạo hàm trong Newton bằng hệ số góc của đường thẳng đi qua hai điểm gần nhất:

\[
\boxed{
x_{k+1}
=x_k-f(x_k)
\frac{x_k-x_{k-1}}{f(x_k)-f(x_{k-1})}.
}
\]

Phương pháp này chỉ cần hai giá trị hàm, không cần tính đạo hàm giải tích. Tốc độ hội tụ thường nhanh hơn tuyến tính và có bậc khoảng \(1.618\) gần nghiệm đơn trong điều kiện hội tụ thích hợp, nhưng không có bảo đảm đổi dấu như chia đôi.

Mẫu số \(f(x_k)-f(x_{k-1})\) có thể bằng 0 hoặc rất nhỏ; cần kiểm tra trước khi cập nhật.

Một chiến lược thực tế là dùng phương pháp lai: duy trì khoảng kẹp để bảo đảm nghiệm vẫn được bao quanh, đồng thời thử bước Newton hoặc secant để tăng tốc. Nếu bước nhanh không an toàn, quay lại bước chia đôi.

## 17. Phần dư và điều kiện dừng cho hệ tuyến tính

Với hệ \(Ax=b\), sau khi tính \(\widehat{x}\), nên đánh giá:

1. Phần dư tuyệt đối:

\[
\|r\|=\|b-A\widehat{x}\|.
\]

2. Phần dư tương đối nếu \(\|b\|\ne0\):

\[
\frac{\|r\|}{\|b\|}.
\]

3. Chỉ báo sai số lùi chuẩn hóa:

\[
\eta=
\frac{\|r\|}{\|A\|\,\|\widehat{x}\|+\|b\|}.
\]

4. Số điều kiện \(\kappa(A)\), nếu có thể ước lượng.

Một phần dư tương đối nhỏ cho thấy nghiệm gần đúng giải chính xác một hệ có vế phải bị nhiễu tương đối nhỏ. Nhưng nếu \(\kappa(A)\) lớn, sai số tiến vẫn có thể lớn.

### Ví dụ minh họa số điều kiện

Xét ma trận:

\[
A=\begin{pmatrix}1&0\\0&10^{-8}\end{pmatrix}.
\]

Theo chuẩn 2:

\[
\kappa_2(A)=10^8.
\]

Hệ rất nhạy theo hướng tọa độ thứ hai. Một nhiễu nhỏ trong vế phải ở thành phần này có thể tạo thay đổi lớn trong nghiệm tương ứng. Vì vậy, chỉ báo phần dư phải được đọc cùng thông tin điều kiện.

## 18. Phần dư trong hệ phi tuyến và Newton nhiều biến

Với:

\[
F(x)=
\begin{pmatrix}
F_1(x)\\
\vdots\\
F_m(x)
\end{pmatrix}=0,
\]

phần dư là:

\[
r_k=F(x_k).
\]

Newton nhiều biến giải:

\[
J_F(x_k)\Delta x_k=-F(x_k),
\]

với \(J_F\) là Jacobian, sau đó:

\[
x_{k+1}=x_k+\Delta x_k.
\]

Một tiêu chí dừng thường dùng:

\[
\|F(x_k)\|_\infty\le
\text{tol}_{\mathrm{abs}}
+\text{tol}_{\mathrm{rel}}s.
\]

Có thể kết hợp:

\[
\|\Delta x_k\|_\infty
\le\text{tol}_x(1+\|x_k\|_\infty).
\]

Nếu Jacobian gần suy biến, bước Newton có thể rất lớn hoặc không đáng tin. Các phương pháp damping hoặc line search giảm bước cập nhật để cải thiện độ ổn định, nhưng vẫn cần đánh giá lại phần dư sau bước mới.

## 19. Chọn ngưỡng dừng phù hợp

Ngưỡng dừng nên được thiết kế từ mục tiêu của ứng dụng, không chỉ sao chép một hằng số mặc định.

### Độ chính xác tuyệt đối

Nếu biến là thời gian tính bằng giây và yêu cầu sai số nhỏ hơn \(10^{-6}\) giây, có thể đặt ngưỡng bước hoặc chặn sai số nghiệm theo đơn vị đó.

### Độ chính xác tương đối

Nếu nghiệm có thể rất lớn hoặc rất nhỏ, dùng tiêu chí:

\[
\frac{\|\widehat{x}-x^*\|}{\|x^*\|}
\]

khi có chặn sai số, hoặc dùng bước tương đối:

\[
\frac{\|x_{k+1}-x_k\|}
{\max(1,\|x_{k+1}\|)}.
\]

### Độ chính xác của dữ liệu đầu vào

Không nên yêu cầu nghiệm có nhiều chữ số chính xác hơn mức dữ liệu đầu vào hỗ trợ. Nếu tham số đo được chỉ chính xác đến ba chữ số, việc chạy thuật toán để phần dư đạt \(10^{-15}\) không có nghĩa kết quả vật lý chính xác đến 15 chữ số.

### Giới hạn độ chính xác máy

Trong số học dấu phẩy động, phép tính có sai số làm tròn. Khi bước cập nhật nhỏ hơn mức mà máy có thể phân biệt ở thang đo hiện tại, các lần lặp có thể cho cùng một giá trị. Đây là hiện tượng stagnation, không nhất thiết là hội tụ đúng.

## 20. Các trạng thái dừng nên phân biệt

Một chương trình tìm nghiệm nên báo rõ lý do dừng:

| Trạng thái | Ý nghĩa |
|---|---|
| `converged_residual` | Phần dư đạt ngưỡng |
| `converged_step` | Bước lặp đạt ngưỡng; nên kiểm tra thêm phần dư |
| `converged_bracket` | Khoảng kẹp đủ hẹp và vẫn chứa nghiệm |
| `max_iterations` | Hết số vòng lặp tối đa |
| `zero_derivative` | Đạo hàm dùng trong Newton bằng 0 hoặc quá nhỏ |
| `singular_jacobian` | Jacobian không khả nghịch hoặc không giải được |
| `stagnation` | Không còn tiến triển đáng kể nhưng tiêu chí nghiệm chưa đạt |
| `invalid_value` | Phát sinh NaN, vô cực hoặc giá trị ngoài miền xác định |

Việc tách trạng thái giúp người dùng phân biệt nghiệm đã đạt yêu cầu với một thuật toán chỉ dừng vì không thể tiếp tục.

## 21. Cài đặt phương pháp chia đôi bằng Python

Hàm sau yêu cầu đầu vào liên tục trên đoạn và hai đầu có dấu trái nhau. Nó dừng khi phần dư nhỏ hoặc khoảng đủ hẹp, đồng thời giới hạn số vòng lặp.

~~~python
def bisection(f, a, b, tol_f=1e-10, tol_x=1e-10, max_iter=200):
    fa = f(a)
    fb = f(b)

    if fa == 0:
        return a, "converged_residual", 0
    if fb == 0:
        return b, "converged_residual", 0
    if fa * fb > 0:
        raise ValueError("The interval must bracket a sign change")

    for k in range(1, max_iter + 1):
        midpoint = a + (b - a) / 2.0
        fm = f(midpoint)

        if abs(fm) <= tol_f:
            return midpoint, "converged_residual", k

        if (b - a) / 2.0 <= tol_x:
            return midpoint, "converged_bracket", k

        if fa * fm < 0:
            b, fb = midpoint, fm
        else:
            a, fa = midpoint, fm

    midpoint = a + (b - a) / 2.0
    return midpoint, "max_iterations", max_iter


f = lambda x: x * x - 2.0
root, status, iterations = bisection(f, 1.0, 2.0)
print(root, f(root), status, iterations)
~~~

Khi trạng thái là `converged_bracket`, chặn sai số đến từ nửa độ rộng khoảng. Khi trạng thái là `converged_residual`, chương trình mới chỉ bảo đảm phần dư đạt ngưỡng; muốn suy ra sai số nghiệm cần thêm điều kiện về đạo hàm hoặc tính điều kiện.

## 22. Cài đặt Newton bằng Python

~~~python
def newton(f, df, x0, tol_f=1e-12, tol_x=1e-12, max_iter=50):
    x = float(x0)

    for k in range(max_iter + 1):
        fx = f(x)

        if abs(fx) <= tol_f:
            return x, "converged_residual", k

        if k == max_iter:
            break

        dfx = df(x)
        if abs(dfx) <= 1e-15:
            return x, "zero_derivative", k

        step = -fx / dfx
        x_new = x + step

        if abs(x_new - x) <= tol_x * (1.0 + abs(x_new)):
            x = x_new
            if abs(f(x)) <= tol_f:
                return x, "converged_residual_and_step", k + 1
            return x, "stagnation_or_small_step", k + 1

        x = x_new

    return x, "max_iterations", max_iter


f = lambda x: x * x - 2.0
df = lambda x: 2.0 * x
root, status, iterations = newton(f, df, 1.0)
print(root, f(root), status, iterations)
~~~

Mã kiểm tra phần dư trước khi cập nhật, kiểm tra đạo hàm gần 0 và không coi bước nhỏ là đủ nếu phần dư vẫn lớn. Trong ứng dụng thực tế, nên bổ sung damping hoặc line search nếu Newton có thể tạo bước quá xa miền hợp lệ.

## 23. Cài đặt phần dư của hệ tuyến tính

~~~python
import numpy as np

A = np.array([
    [2.0, 1.0],
    [1.0, 3.0],
])
b = np.array([5.0, 7.0])

# Dùng bộ giải tuyến tính, không tính nghịch đảo tường minh.
x_hat = np.linalg.solve(A, b)

r = b - A @ x_hat
residual_norm = np.linalg.norm(r, ord=2)
relative_residual = residual_norm / np.linalg.norm(b)
backward_indicator = (
    residual_norm
    / (np.linalg.norm(A, ord=2) * np.linalg.norm(x_hat)
       + np.linalg.norm(b))
)
condition_number = np.linalg.cond(A)

print("x_hat:", x_hat)
print("residual:", r)
print("residual norm:", residual_norm)
print("relative residual:", relative_residual)
print("backward indicator:", backward_indicator)
print("condition number:", condition_number)
~~~

Phần dư được tính lại sau khi giải hệ. Kết quả thường rất nhỏ nhưng không nhất thiết bằng 0 do số học dấu phẩy động. Số điều kiện giúp đánh giá liệu phần dư nhỏ có thể chuyển thành sai số nghiệm nhỏ hay không.

## 24. Những lỗi thường gặp

**Đồng nhất phần dư với sai số nghiệm.** Phần dư đo mức vi phạm phương trình; sai số đo khoảng cách đến nghiệm chính xác. Muốn liên hệ hai đại lượng cần thông tin về đạo hàm, Jacobian hoặc số điều kiện.

**Chỉ dùng ngưỡng phần dư tuyệt đối.** Một ngưỡng cố định có thể không phù hợp khi đổi đơn vị hoặc thay đổi thang đo. Cần xem xét phần dư tương đối hoặc chuẩn hóa.

**Chỉ dùng bước lặp để tuyên bố hội tụ.** Bước nhỏ có thể do stagnation, đạo hàm lớn hoặc giới hạn độ chính xác máy. Cần kiểm tra phần dư hoặc chặn sai số độc lập.

**Chia đôi mà không có khoảng đổi dấu.** Điều kiện \(f(a)f(b)<0\) cùng tính liên tục bảo đảm tồn tại nghiệm trong đoạn. Nếu không có điều kiện này, bảo đảm của phương pháp không còn.

**Dùng Newton khi đạo hàm bằng 0 hoặc quá nhỏ.** Phép chia không xác định hoặc tạo bước rất lớn. Cần kiểm tra đạo hàm và cân nhắc phương pháp có khoảng kẹp.

**Coi phần dư rất nhỏ là bằng chứng nghiệm chính xác.** Sai số làm tròn, điều kiện xấu và cách chuẩn hóa có thể làm kết quả gây hiểu nhầm.

**Không kiểm tra miền xác định.** Newton hoặc secant có thể tạo điểm nằm ngoài miền của logarit, căn bậc chẵn hoặc hàm có mẫu số bằng 0.

**Không đặt số vòng lặp tối đa.** Thuật toán có thể lặp vô hạn hoặc tốn tài nguyên mà không đạt yêu cầu.

**Báo hội tụ khi đã chạm giới hạn lặp.** Hết vòng lặp là trạng thái `max_iterations`, không phải chứng nhận hội tụ.

**Giải hệ bằng cách tính nghịch đảo tường minh.** Để tìm nghiệm \(Ax=b\), nên dùng bộ giải tuyến tính phù hợp như phân rã LU hoặc QR; tính \(A^{-1}\) thường tốn kém và có thể kém ổn định hơn.

## 25. Quy trình đánh giá một nghiệm gần đúng

1. **Xác định phương trình:** ghi rõ bài toán \(f(x)=0\), \(Ax=b\) hay \(F(x)=0\).
2. **Tính phần dư:** dùng đúng quy ước dấu và tính lại bằng biểu thức gốc.
3. **Chọn chuẩn:** dùng chuẩn 2, chuẩn vô cùng hoặc chuẩn phù hợp với ý nghĩa của từng thành phần.
4. **Chuẩn hóa:** chọn thang đo để so sánh bài toán có độ lớn khác nhau; xử lý riêng mẫu số bằng 0.
5. **Đánh giá điều kiện:** xem đạo hàm, Jacobian hoặc số điều kiện để hiểu phần dư chuyển thành sai số thế nào.
6. **Kiểm tra bước lặp:** xem nghiệm có còn thay đổi đáng kể không.
7. **Kiểm tra khoảng kẹp nếu có:** dùng độ rộng khoảng để có chặn sai số nghiệm trực tiếp.
8. **Kiểm tra trạng thái dừng:** phân biệt đạt ngưỡng, hết vòng lặp, đạo hàm suy biến và stagnation.
9. **Đối chiếu yêu cầu ứng dụng:** không đặt độ chính xác cao hơn mức dữ liệu đầu vào hoặc mô hình hỗ trợ.
10. **Báo cáo đủ thông tin:** nêu nghiệm gần đúng, phần dư, tiêu chí đã đạt, số vòng lặp và cảnh báo về điều kiện bài toán.

## 26. Tự kiểm tra

1. Phân biệt sai số nghiệm và phần dư của phương trình \(f(x)=0\).
2. Phần dư của hệ \(Ax=b\) được định nghĩa thế nào trong bài?
3. Vì sao phần dư nhỏ chưa chắc đồng nghĩa sai số nghiệm nhỏ?
4. Nếu \(|f'(x)|\ge m>0\) trên đoạn nối nghiệm và nghiệm gần đúng, chặn sai số nào có thể suy ra?
5. Viết phần dư tương đối của hệ tuyến tính khi \(b\ne0\).
6. Chỉ báo \(\eta=\|r\|/(\|A\|\|\widehat{x}\|+\|b\|)\) đo điều gì?
7. Số điều kiện \(\kappa(A)\) lớn nói lên điều gì?
8. Kể tên ba tiêu chí dừng thường dùng trong thuật toán tìm nghiệm.
9. Vì sao bước lặp nhỏ chưa đủ để kết luận hội tụ?
10. Điều kiện nào bảo đảm phương pháp chia đôi có một nghiệm trong đoạn?
11. Sau \(k\) vòng chia đôi, độ rộng đoạn bằng bao nhiêu so với ban đầu?
12. Newton cập nhật nghiệm theo công thức nào?
13. Khi nào Newton có thể gặp vấn đề số học?
14. Vì sao nên kiểm tra phần dư phi tuyến sau khi cập nhật Newton?
15. Phân biệt `max_iterations` và `converged_residual`.

**Gợi ý trả lời:**

1. Sai số là \(|\widehat{x}-x^*|\); phần dư là \(|f(\widehat{x})|\).
2. \(r=b-A\widehat{x}\).
3. Vì độ nhạy của phương trình phụ thuộc đạo hàm hoặc Jacobian; đạo hàm nhỏ hay ma trận điều kiện xấu có thể khuếch đại sai số.
4. \(|\widehat{x}-x^*|\le |f(\widehat{x})|/m\).
5. \(\|b-A\widehat{x}\|/\|b\|\).
6. Đây là chỉ báo phần dư lùi chuẩn hóa theo thang đo của ma trận, nghiệm gần đúng và vế phải.
7. Bài toán nhạy với nhiễu; sai số tiến có thể lớn ngay cả khi phần dư nhỏ.
8. Phần dư, bước lặp và độ rộng khoảng kẹp; ngoài ra luôn có giới hạn vòng lặp tối đa.
9. Thuật toán có thể stagnate hoặc bước nhỏ trong khi phương trình chưa được thỏa.
10. Hàm liên tục trên đoạn và hai đầu có dấu trái nhau.
11. \((b_0-a_0)/2^k\).
12. \(x_{k+1}=x_k-f(x_k)/f'(x_k)\).
13. Đạo hàm bằng 0 hoặc rất nhỏ, bước nhảy quá lớn, giá trị ngoài miền xác định hoặc sai số làm tròn.
14. Bởi vì bước Newton giải hệ tuyến tính hóa tại điểm cũ; nó không bảo đảm phương trình phi tuyến đã được thỏa tại điểm mới.
15. `max_iterations` chỉ báo đã hết ngân sách lặp; `converged_residual` báo phần dư đã đạt ngưỡng yêu cầu.

## Kết luận

Phần dư là công cụ trực tiếp để đo mức độ một nghiệm gần đúng thỏa phương trình, còn sai số nghiệm đo khoảng cách đến nghiệm chính xác. Hai đại lượng có liên hệ nhưng không đồng nhất; đạo hàm, Jacobian và số điều kiện quyết định phần dư nhỏ có chuyển thành sai số nhỏ hay không. Với hệ tuyến tính, vectơ \(r=b-A\widehat{x}\) cho phép tính chuẩn phần dư, phần dư tương đối và chỉ báo sai số lùi; với hệ phi tuyến, ta đánh giá \(F(\widehat{x})\). Một tiêu chí dừng đáng tin cậy thường kết hợp phần dư với bước lặp hoặc khoảng kẹp, đồng thời có giới hạn vòng lặp và trạng thái lỗi rõ ràng. Chia đôi cung cấp chặn sai số từ khoảng chứa nghiệm; Newton và secant có thể nhanh hơn nhưng cần kiểm tra điều kiện và khả năng hội tụ. Khi báo cáo nghiệm số, cần nêu giá trị gần đúng, phần dư, tiêu chí đã đạt và mức độ nhạy của bài toán để người đọc hiểu đúng độ tin cậy của kết quả.
