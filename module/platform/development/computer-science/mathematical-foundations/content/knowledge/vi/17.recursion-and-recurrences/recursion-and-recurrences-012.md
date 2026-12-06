# Mô hình hóa quá trình rời rạc bằng phương trình sai phân

Nhiều quá trình thay đổi theo từng bước: số dư tài khoản sau mỗi tháng, lượng hàng còn lại sau mỗi ngày, số cá thể qua từng mùa sinh sản, trạng thái của một hệ thống sau mỗi chu kỳ xử lý hoặc vị trí của vật tại các thời điểm lấy mẫu. Khi thời gian được chia thành các bước rời rạc, ta có thể mô tả sự thay đổi bằng **phương trình sai phân**.

Một phương trình sai phân liên hệ trạng thái ở bước hiện tại với trạng thái ở một hoặc nhiều bước trước đó. Nó giúp chuyển mô tả bằng lời thành một mô hình có thể tính toán, dự báo, phân tích tính ổn định và cài đặt thành thuật toán. Bài học trình bày cách chọn biến trạng thái, lập phương trình từ quy luật thay đổi, xác định điều kiện đầu và kiểm tra xem mô hình có phù hợp với quá trình cần mô tả hay không.

## 1. Quá trình rời rạc và biến trạng thái

### 1.1. Thời gian rời rạc

Trong mô hình rời rạc, ta quan sát hệ thống tại các thời điểm:

\[
t_n=n\Delta t,\qquad n=0,1,2,\ldots
\]

Trong đó:

- \(n\) là chỉ số bước, nhận giá trị nguyên không âm.
- \(\Delta t\) là khoảng thời gian giữa hai lần quan sát liên tiếp.
- \(t_n\) là thời điểm ứng với bước \(n\).

Ví dụ, nếu đo số dư vào cuối mỗi tháng thì một bước tương ứng một tháng. Nếu đếm số yêu cầu còn trong hàng đợi sau mỗi chu kỳ xử lý thì một bước tương ứng một chu kỳ.

Không phải mọi quá trình rời rạc đều dùng thời gian làm chỉ số. Một thuật toán cũng có thể được mô tả theo số lần lặp, độ dài tiền tố đã xử lý hoặc số phần tử đã tiêu thụ.

### 1.2. Biến trạng thái

**Biến trạng thái** mô tả thông tin cần thiết về hệ thống tại một bước. Ký hiệu \(x_n\) thường biểu diễn trạng thái tại bước \(n\).

Ví dụ:

| Quá trình | Biến trạng thái có thể chọn |
|---|---|
| Tài khoản tiết kiệm | Số dư \(B_n\) |
| Kho hàng | Lượng tồn \(I_n\) |
| Quần thể | Số cá thể \(P_n\) |
| Hàng đợi | Số yêu cầu đang chờ \(Q_n\) |
| Vật chuyển động | Vị trí \(s_n\) và vận tốc \(v_n\) |
| Hệ thống nhiều nhóm | Vector trạng thái \(\mathbf{x}_n\) |

Một trạng thái tốt phải chứa đủ thông tin để xác định bước kế tiếp khi biết quy tắc cập nhật và đầu vào. Nếu chỉ biết số lượng hiện tại mà bước sau còn phụ thuộc vào một biến khác chưa được lưu, ta cần mở rộng vector trạng thái.

### 1.3. Đầu vào và tham số

Quá trình thường chịu tác động của:

- **Đầu vào theo thời gian** \(u_n\): lượng tiền gửi, lượng hàng nhập, số yêu cầu mới hoặc tác động bên ngoài tại bước \(n\).
- **Tham số** \(\theta\): lãi suất, tỷ lệ tăng trưởng, xác suất chuyển trạng thái hoặc năng lực xử lý.
- **Điều kiện đầu** \(x_0\): trạng thái ban đầu của hệ thống.

Một mô hình tổng quát có dạng:

\[
x_{n+1}=F(n,x_n,u_n;\theta).
\]

Nếu không có đầu vào thay đổi theo thời gian, ta có thể viết gọn:

\[
x_{n+1}=F(x_n).
\]

Mô hình này nói rằng trạng thái mới được xác định từ trạng thái hiện tại, chỉ số bước, đầu vào và các tham số.

## 2. Sai phân hữu hạn

### 2.1. Sai phân cấp một

Với một dãy \(x_0,x_1,x_2,\ldots\), **sai phân tiến cấp một** được định nghĩa:

\[
\boxed{\Delta x_n=x_{n+1}-x_n.}
\]

Nó đo mức thay đổi của dãy từ bước \(n\) sang bước \(n+1\).

Ví dụ, nếu:

\[
x_n=5+3n,
\]

thì:

\[
\Delta x_n=x_{n+1}-x_n=3.
\]

Dãy tăng thêm 3 ở mỗi bước.

Nếu mỗi bước tương ứng khoảng thời gian \(\Delta t\), tốc độ thay đổi trung bình trên bước là:

\[
\frac{x_{n+1}-x_n}{\Delta t}
=\frac{\Delta x_n}{\Delta t}.
\]

### 2.2. Phương trình sai phân cấp một

Nếu mức thay đổi phụ thuộc vào trạng thái hiện tại, ta có thể mô tả:

\[
\Delta x_n=g(n,x_n).
\]

Thay định nghĩa sai phân:

\[
\boxed{x_{n+1}=x_n+g(n,x_n).}
\]

Đây là phương trình cập nhật trạng thái. Ví dụ, nếu mỗi bước số lượng tăng thêm một lượng cố định \(c\):

\[
\Delta x_n=c
\quad\Longleftrightarrow\quad
x_{n+1}=x_n+c.
\]

### 2.3. Sai phân cấp hai

Sai phân cấp hai là sai phân của sai phân cấp một:

\[
\Delta^2x_n=\Delta x_{n+1}-\Delta x_n.
\]

Khai triển:

\[
\boxed{\Delta^2x_n=x_{n+2}-2x_{n+1}+x_n.}
\]

Nó mô tả sự thay đổi của mức tăng. Nếu \(\Delta^2x_n\) dương, sai phân cấp một tăng; nếu âm, sai phân cấp một giảm.

Ví dụ, với \(x_n=n^2\):

\[
\Delta x_n=2n+1,\qquad \Delta^2x_n=2.
\]

Sai phân cấp hai không đổi, tương tự vai trò của đạo hàm cấp hai đối với một hàm bậc hai trong mô hình liên tục.

### 2.4. Sai phân bậc cao

Định nghĩa đệ quy:

\[
\Delta^0x_n=x_n,\qquad
\Delta^{k+1}x_n=\Delta^k x_{n+1}-\Delta^k x_n.
\]

Sai phân bậc cao giúp mô tả các quy luật thay đổi phức tạp hơn. Chẳng hạn, dãy là đa thức bậc \(k\) theo \(n\) thì sai phân cấp \(k\) là hằng số và sai phân cấp \(k+1\) bằng 0.

## 3. Phương trình sai phân và quan hệ truy hồi

Hai thuật ngữ có liên hệ chặt chẽ:

- **Quan hệ truy hồi** mô tả một số hạng thông qua một hoặc nhiều số hạng khác của dãy.
- **Phương trình sai phân** thường được viết bằng sai phân hữu hạn, chẳng hạn \(\Delta x_n=c\) hoặc \(\Delta^2x_n=a\), rồi có thể chuyển thành quan hệ giữa các số hạng.

Trong nhiều tài liệu, hai cách gọi được dùng gần như thay thế nhau. Điểm quan trọng là mô hình phải chỉ rõ các chỉ số, miền áp dụng và điều kiện đầu.

Ví dụ:

\[
\Delta x_n=3
\]

tương đương:

\[
x_{n+1}-x_n=3
\]

hay:

\[
x_{n+1}=x_n+3.
\]

Nếu biết thêm \(x_0=4\), ta xác định được toàn bộ dãy:

\[
x_n=4+3n.
\]

## 4. Quy trình mô hình hóa một quá trình rời rạc

Để chuyển một mô tả thực tế thành phương trình sai phân, có thể thực hiện theo các bước:

1. **Chọn đơn vị thời gian hoặc bước xử lý:** xác định một bước là một giây, một ngày, một tháng, một vòng lặp hay một lần cập nhật.
2. **Chọn biến trạng thái:** ghi rõ đại lượng cần theo dõi tại đầu hoặc cuối mỗi bước.
3. **Xác định yếu tố làm thay đổi trạng thái:** phân tích lượng vào, lượng ra, tăng trưởng, suy giảm và tác động bên ngoài.
4. **Viết quy luật cân bằng:** trạng thái mới bằng trạng thái cũ cộng phần tăng và trừ phần giảm, hoặc dùng quy tắc chuyển trạng thái phù hợp.
5. **Xác định tham số và đầu vào:** nêu giá trị, đơn vị và phạm vi hợp lý của từng đại lượng.
6. **Cho điều kiện đầu:** xác định trạng thái tại bước bắt đầu; với phương trình bậc cao có thể cần nhiều giá trị đầu.
7. **Kiểm tra miền và ràng buộc:** số lượng không âm, xác suất nằm trong \([0,1]\), sức chứa hữu hạn hoặc các giới hạn vật lý.
8. **Kiểm tra mô hình:** thử các bước đầu, xét trường hợp biên và so sánh với dữ liệu hoặc quy luật đã biết.

Một mô hình rõ ràng phải trả lời được câu hỏi: biết trạng thái hiện tại và đầu vào của bước tiếp theo, ta có tính được trạng thái kế tiếp một cách nhất quán hay không?

## 5. Mô hình tăng hoặc giảm theo lượng cố định

### 5.1. Mức thay đổi không đổi

Giả sử một hệ thống tăng thêm \(c\) đơn vị sau mỗi bước:

\[
\Delta x_n=c.
\]

Ta có:

\[
x_{n+1}=x_n+c.
\]

Với điều kiện đầu \(x_0\), khai triển:

\[
\begin{aligned}
x_1&=x_0+c,\\
x_2&=x_0+2c,\\
x_3&=x_0+3c.
\end{aligned}
\]

Suy ra:

\[
\boxed{x_n=x_0+cn.}
\]

Đây là mô hình tăng tuyến tính theo số bước. Nếu \(c<0\), trạng thái giảm tuyến tính; nếu \(c=0\), trạng thái không đổi.

### 5.2. Ví dụ: lượng dữ liệu tích lũy

Một thiết bị ghi thêm 120 MB dữ liệu mỗi giờ. Ban đầu bộ lưu trữ đã có 500 MB. Nếu tốc độ ghi ổn định và chưa xét giới hạn dung lượng:

\[
D_{n+1}=D_n+120,\qquad D_0=500.
\]

Sau \(n\) giờ:

\[
D_n=500+120n\quad\text{(MB)}.
\]

Sau 6 giờ:

\[
D_6=500+120\cdot6=1220\text{ MB}.
\]

Nếu dung lượng thiết bị hữu hạn, mô hình phải thêm điều kiện đầy bộ nhớ hoặc cơ chế xóa dữ liệu.

## 6. Mô hình tăng trưởng theo tỷ lệ

### 6.1. Tỷ lệ thay đổi theo trạng thái

Giả sử mỗi bước trạng thái tăng một tỷ lệ \(r\) so với giá trị hiện tại:

\[
\Delta x_n=rx_n.
\]

Suy ra:

\[
\boxed{x_{n+1}=(1+r)x_n.}
\]

Đặt \(a=1+r\), ta có:

\[
x_n=a^n x_0=(1+r)^n x_0.
\]

Đây là mô hình tăng trưởng theo cấp số nhân. Nếu \(-1<r<0\), trạng thái giảm theo tỷ lệ; nếu \(r>0\), trạng thái tăng theo tỷ lệ.

### 6.2. Ví dụ: quần thể tăng theo tỷ lệ

Giả sử một quần thể ban đầu có 800 cá thể và tăng 5% sau mỗi mùa. Mô hình đơn giản:

\[
P_{n+1}=1.05P_n,\qquad P_0=800.
\]

Sau \(n\) mùa:

\[
P_n=800(1.05)^n.
\]

Sau 3 mùa:

\[
P_3=800(1.05)^3\approx926.1.
\]

Nếu \(P_n\) biểu diễn số cá thể thực tế, kết quả mô hình có thể cần làm tròn hoặc dùng mô hình xác suất. Mô hình tỷ lệ cố định cũng giả định tài nguyên và điều kiện môi trường không giới hạn.

## 7. Mô hình tuyến tính có nguồn bổ sung

### 7.1. Phương trình affine

Nhiều quá trình vừa có phần tỷ lệ với trạng thái hiện tại, vừa có lượng bổ sung cố định:

\[
\boxed{x_{n+1}=ax_n+b.}
\]

Trong đó \(a\) mô tả phần trạng thái được giữ lại hoặc nhân lên, còn \(b\) là lượng bổ sung ròng ở mỗi bước.

Nếu \(a\ne1\), khai triển cho:

\[
x_n=a^nx_0+b(1+a+\cdots+a^{n-1}).
\]

Với công thức tổng cấp số nhân:

\[
\boxed{
x_n=a^nx_0+b\frac{1-a^n}{1-a}
\quad(a\ne1).
}
\]

Nếu \(a=1\):

\[
\boxed{x_n=x_0+nb.}
\]

### 7.2. Trạng thái cân bằng

Trạng thái cân bằng \(x^*\) là giá trị không đổi qua các bước:

\[
x^*=ax^*+b.
\]

Nếu \(a\ne1\):

\[
\boxed{x^*=\frac{b}{1-a}.}
\]

Đặt độ lệch \(e_n=x_n-x^*\). Khi đó:

\[
e_{n+1}=ae_n,
\qquad e_n=a^ne_0.
\]

Nếu \(|a|<1\), độ lệch tiến về 0 và trạng thái tiến về cân bằng. Nếu \(|a|>1\), độ lệch thường tăng về độ lớn. Nếu \(a=-1\), độ lệch đổi dấu qua mỗi bước nhưng không giảm về 0 trừ khi ban đầu đã ở cân bằng.

### 7.3. Ví dụ: số dư có khoản nộp định kỳ

Một tài khoản có số dư \(B_n\) vào đầu tháng \(n\). Mỗi tháng số dư được cộng lãi suất \(r\), sau đó người dùng nộp thêm \(d\) vào cuối tháng. Mô hình:

\[
B_{n+1}=(1+r)B_n+d,\qquad B_0\text{ đã biết}.
\]

Nếu \(r\ne0\):

\[
B_n=(1+r)^nB_0+
d\frac{(1+r)^n-1}{r}.
\]

Nếu không có lãi, \(r=0\), ta có:

\[
B_n=B_0+nd.
\]

Thứ tự tính lãi và nộp tiền là một phần của mô hình. Nếu khoản nộp được thực hiện đầu tháng và cũng được hưởng lãi trong tháng đó, phương trình sẽ khác:

\[
B_{n+1}=(1+r)(B_n+d).
\]

Hai mô hình không thể dùng thay thế tùy ý; phải khớp với quy tắc thực tế.

## 8. Mô hình tồn kho bằng phương trình sai phân

### 8.1. Cân bằng tồn kho

Gọi \(I_n\) là lượng hàng có trong kho đầu kỳ \(n\), \(R_n\) là lượng hàng nhập trong kỳ và \(D_n\) là nhu cầu hoặc lượng hàng xuất trong kỳ.

Nếu mọi nhu cầu đều được đáp ứng và không có giới hạn sức chứa:

\[
\boxed{I_{n+1}=I_n+R_n-D_n.}
\]

Đây là phương trình cân bằng: tồn cuối kỳ bằng tồn đầu kỳ cộng nhập trừ xuất.

### 8.2. Ví dụ

Một kho có 250 sản phẩm. Mỗi ngày nhập 40 sản phẩm và xuất 55 sản phẩm:

\[
I_{n+1}=I_n+40-55=I_n-15,
\qquad I_0=250.
\]

Nếu tiếp tục áp dụng phương trình tuyến tính:

\[
I_n=250-15n.
\]

Sau 10 ngày, mô hình cho \(I_{10}=100\) sản phẩm.

Tuy nhiên, sau ngày thứ 16 mô hình tuyến tính sẽ cho tồn kho âm. Điều đó cho thấy giả định “mọi nhu cầu đều được đáp ứng” không còn phù hợp nếu kho đã hết hàng.

### 8.3. Thêm giới hạn tồn kho và thiếu hàng

Nếu lượng tồn không thể âm và kho có sức chứa tối đa \(C\), một mô hình đơn giản có thể là:

\[
I_{n+1}=
\min\left(C,\max(0,I_n+R_n-D_n)\right).
\]

Mô hình này giả định hàng vượt sức chứa bị từ chối và nhu cầu vượt lượng hàng sẵn có bị mất. Nếu doanh nghiệp ghi nhận đơn hàng tồn đọng, cần thêm biến backlog \(L_n\) thay vì ép tồn kho về 0 rồi bỏ phần thiếu.

Ví dụ, với nhu cầu vượt hàng sẵn có:

\[
L_{n+1}=\max(0,D_n-(I_n+R_n))
\]

có thể biểu diễn lượng thiếu trong kỳ, tùy cách định nghĩa backlog đầu kỳ và xử lý đơn hàng cũ. Mô hình thực tế cần nêu rõ quy tắc ưu tiên, hàng đến và hàng xuất được ghi nhận vào thời điểm nào.

## 9. Mô hình chuyển động bằng sai phân cấp hai

### 9.1. Vị trí và vận tốc rời rạc

Gọi \(s_n\) là vị trí của vật tại thời điểm \(t_n=n\Delta t\). Vận tốc trung bình trên bước từ \(n\) đến \(n+1\) là:

\[
v_n=\frac{s_{n+1}-s_n}{\Delta t}.
\]

Gia tốc sai phân có thể được mô tả qua sự thay đổi vận tốc:

\[
a_n=\frac{v_n-v_{n-1}}{\Delta t}.
\]

Thay biểu thức vận tốc:

\[
a_n=
\frac{s_{n+1}-2s_n+s_{n-1}}{(\Delta t)^2}.
\]

Do đó:

\[
\boxed{s_{n+1}-2s_n+s_{n-1}=a_n(\Delta t)^2.}
\]

Đây là phương trình sai phân cấp hai cho vị trí.

### 9.2. Gia tốc không đổi

Nếu \(a_n=a\) không đổi:

\[
s_{n+1}-2s_n+s_{n-1}=a(\Delta t)^2.
\]

Để xác định dãy, cần hai giá trị đầu \(s_0,s_1\). Nghiệm là:

\[
\boxed{
s_n=s_0+n(s_1-s_0)
+\frac{a(\Delta t)^2}{2}n(n-1).
}
\]

Nếu đặt vận tốc bước đầu \(v_0=(s_1-s_0)/\Delta t\), công thức trở thành:

\[
s_n=s_0+n v_0\Delta t+
\frac{a(\Delta t)^2}{2}n(n-1).
\]

Đây là công thức rời rạc theo quy ước gia tốc được tính từ chênh lệch vận tốc giữa hai bước liên tiếp. Nó có dạng gần với công thức chuyển động liên tục, nhưng hệ số ở phần bậc hai thể hiện việc cập nhật theo từng bước.

### 9.3. Ví dụ số

Một vật có \(s_0=2\) m, \(s_1=5\) m, khoảng thời gian \(\Delta t=1\) s và gia tốc rời rạc \(a=2\) m/s². Khi đó:

\[
s_n=2+3n+n(n-1)=n^2+2n+2.
\]

Tại bước \(n=3\):

\[
s_3=9+6+2=17\text{ m}.
\]

## 10. Mô hình tăng trưởng có giới hạn

### 10.1. Vì sao mô hình tăng theo tỷ lệ có thể không phù hợp?

Mô hình:

\[
P_{n+1}=(1+r)P_n
\]

giả định tỷ lệ tăng không đổi. Với quần thể, lượng tài nguyên, không gian và cạnh tranh có thể làm tỷ lệ tăng giảm khi quần thể lớn.

### 10.2. Mô hình logistic rời rạc

Một mô hình thường dùng là:

\[
\boxed{
P_{n+1}=P_n+rP_n\left(1-\frac{P_n}{K}\right).
}
\]

Trong đó:

- \(P_n\) là quy mô quần thể tại bước \(n\).
- \(r\) là tham số tăng trưởng theo bước.
- \(K\) là sức chứa môi trường.

Khi \(P_n\) nhỏ so với \(K\), thừa số \(1-P_n/K\) gần 1, nên quần thể tăng gần theo tỷ lệ \(r\). Khi \(P_n\) tiến gần \(K\), mức tăng giảm. Tại \(P_n=K\), mức thay đổi bằng 0.

### 10.3. Cân bằng và ổn định cục bộ

Các trạng thái cân bằng thỏa:

\[
P=P+rP\left(1-\frac PK\right).
\]

Với \(r\ne0\), ta có \(P=0\) hoặc \(P=K\).

Xét hàm cập nhật:

\[
F(P)=P+rP\left(1-\frac PK\right).
\]

Đạo hàm:

\[
F'(P)=1+r-\frac{2rP}{K}.
\]

Tại \(P=K\):

\[
F'(K)=1-r.
\]

Vì vậy cân bằng \(K\) ổn định cục bộ khi:

\[
|1-r|<1
\quad\Longleftrightarrow\quad
0<r<2.
\]

Kết luận này nói về hành vi gần điểm cân bằng. Với tham số lớn, quần thể có thể dao động mạnh; mô hình cũng cần kiểm tra điều kiện để \(P_n\) không âm và không vượt quá phạm vi có ý nghĩa.

## 11. Hệ phương trình sai phân và vector trạng thái

### 11.1. Nhiều biến trạng thái

Khi hệ thống có nhiều thành phần liên quan, ta gom trạng thái thành vector:

\[
\mathbf{x}_n=
\begin{bmatrix}
x_{1,n}\\
x_{2,n}\\
\vdots\\
x_{m,n}
\end{bmatrix}.
\]

Một hệ tuyến tính có đầu vào thường có dạng:

\[
\boxed{\mathbf{x}_{n+1}=A\mathbf{x}_n+B\mathbf{u}_n.}
\]

Trong đó \(A\) mô tả chuyển trạng thái nội bộ, \(B\) mô tả ảnh hưởng của đầu vào và \(\mathbf{u}_n\) là vector tác động ở bước \(n\).

Nếu cần quan sát một đại lượng đầu ra:

\[
\mathbf{y}_n=C\mathbf{x}_n.
\]

### 11.2. Ví dụ: chuyển giữa hai trạng thái

Giả sử một nhóm đối tượng chỉ có thể ở trạng thái 1 hoặc trạng thái 2. Mỗi bước:

- Một tỷ lệ \(p\) từ trạng thái 1 chuyển sang trạng thái 2.
- Một tỷ lệ \(q\) từ trạng thái 2 chuyển sang trạng thái 1.

Đặt:

\[
\mathbf{x}_n=
\begin{bmatrix}
x_{1,n}\\
x_{2,n}
\end{bmatrix}.
\]

Khi đó:

\[
\mathbf{x}_{n+1}
=
\begin{bmatrix}
1-p&q\\
p&1-q
\end{bmatrix}
\mathbf{x}_n,
\qquad 0\leq p,q\leq1.
\]

Hai cột của ma trận có tổng bằng 1, nên tổng số đối tượng được bảo toàn:

\[
x_{1,n+1}+x_{2,n+1}=x_{1,n}+x_{2,n}.
\]

Ví dụ này cho thấy ma trận chuyển trạng thái là cách biểu diễn gọn một quá trình rời rạc nhiều biến.

### 11.3. Mô hình nhiều bước

Nếu không có đầu vào ngoài:

\[
\mathbf{x}_{n+1}=A\mathbf{x}_n,
\]

thì:

\[
\mathbf{x}_n=A^n\mathbf{x}_0.
\]

Do đó, phân tích lũy thừa ma trận giúp dự báo trạng thái sau nhiều bước và nghiên cứu trạng thái ổn định của hệ.

## 12. Bậc của phương trình sai phân và điều kiện đầu

### 12.1. Bậc một

Phương trình:

\[
x_{n+1}=F(n,x_n)
\]

chỉ cần một giá trị đầu \(x_0\), nếu quy tắc xác định được mọi bước tiếp theo.

### 12.2. Bậc hai

Phương trình:

\[
x_{n+2}=F(n,x_{n+1},x_n)
\]

thường cần hai giá trị đầu \(x_0,x_1\).

Ví dụ Fibonacci:

\[
F_{n+2}=F_{n+1}+F_n,
\qquad F_0=0,\ F_1=1.
\]

### 12.3. Bậc \(k\)

Một phương trình sai phân bậc \(k\) thường liên hệ \(x_{n+k}\) với các giá trị trước đó:

\[
x_{n+k}=G(n,x_{n+k-1},\ldots,x_n).
\]

Nếu vế phải xác định duy nhất, thường cần \(k\) giá trị đầu:

\[
x_0,x_1,\ldots,x_{k-1}.
\]

Thiếu điều kiện đầu có thể khiến có nhiều dãy cùng thỏa phương trình; điều kiện đầu không phù hợp với miền có thể làm mô hình không xác định.

## 13. Phân tích phương trình sai phân tuyến tính cấp hai

### 13.1. Dạng tổng quát

Một phương trình sai phân tuyến tính cấp hai với hệ số hằng có dạng:

\[
x_{n+2}+p x_{n+1}+q x_n=g_n.
\]

Nếu \(g_n=0\), phương trình là thuần nhất:

\[
x_{n+2}+p x_{n+1}+q x_n=0.
\]

Ta cần hai điều kiện đầu \(x_0,x_1\).

### 13.2. Phương trình đặc trưng

Thử nghiệm dạng \(x_n=\lambda^n\). Thay vào phương trình thuần nhất:

\[
\lambda^{n+2}+p\lambda^{n+1}+q\lambda^n=0.
\]

Với \(\lambda\ne0\), chia cho \(\lambda^n\):

\[
\boxed{\lambda^2+p\lambda+q=0.}
\]

Đây là phương trình đặc trưng.

- Nếu có hai nghiệm phân biệt \(\lambda_1,\lambda_2\), nghiệm tổng quát có dạng \(x_n=c_1\lambda_1^n+c_2\lambda_2^n\).
- Nếu có nghiệm kép \(\lambda\), nghiệm tổng quát có dạng \(x_n=(c_1+c_2n)\lambda^n\).
- Nếu có cặp nghiệm phức liên hợp, dãy thực có thể biểu diễn bằng tổ hợp các hàm lượng giác nhân với biên độ tăng hoặc giảm theo lũy thừa.

Các hằng số được xác định từ điều kiện đầu. Phần này cho thấy nghiệm của phương trình sai phân có thể tăng, giảm hoặc dao động tùy nghiệm đặc trưng.

### 13.3. Ví dụ Fibonacci

Với:

\[
F_{n+2}=F_{n+1}+F_n,
\]

phương trình đặc trưng là:

\[
\lambda^2-\lambda-1=0.
\]

Hai nghiệm:

\[
\lambda_1=\frac{1+\sqrt5}{2},\qquad
\lambda_2=\frac{1-\sqrt5}{2}.
\]

Nghiệm kết hợp với \(F_0=0,F_1=1\) cho công thức đóng:

\[
F_n=\frac{\lambda_1^n-\lambda_2^n}{\sqrt5}.
\]

Mô hình này mô tả một dãy sinh ra từ hai giá trị trước; công thức đóng hữu ích để phân tích tốc độ tăng mà không cần tính tuần tự mọi số hạng.

## 14. Cân bằng và tính ổn định của mô hình

### 14.1. Điểm cân bằng

Với mô hình tự trị:

\[
x_{n+1}=F(x_n),
\]

điểm cân bằng \(x^*\) thỏa:

\[
x^*=F(x^*).
\]

Nếu hệ bắt đầu đúng tại \(x^*\), nó ở trạng thái đó qua mọi bước.

### 14.2. Ổn định

Một điểm cân bằng được gọi là ổn định tiệm cận nếu các trạng thái bắt đầu đủ gần nó tiến về điểm đó khi \(n\) tăng.

Với mô hình một biến khả vi, điều kiện đủ phổ biến để cân bằng \(x^*\) ổn định tiệm cận là:

\[
|F'(x^*)|<1.
\]

Nếu \(|F'(x^*)|>1\), nhiễu nhỏ thường bị khuếch đại. Nếu độ lớn bằng 1, cần phân tích thêm; chỉ kiểm tra đạo hàm bậc nhất chưa đủ kết luận.

### 14.3. Ổn định của mô hình tuyến tính

Với:

\[
x_{n+1}=ax_n,
\]

ta có:

\[
x_n=a^nx_0.
\]

Do đó:

- \(|a|<1\): trạng thái tiến về 0.
- \(a=1\): trạng thái giữ nguyên.
- \(a=-1\): trạng thái đổi dấu qua mỗi bước với độ lớn không đổi.
- \(|a|>1\): độ lớn tăng theo hàm mũ nếu \(x_0\ne0\).

Với hệ vector \(\mathbf{x}_{n+1}=A\mathbf{x}_n\), hành vi dài hạn liên quan đến các trị riêng của \(A\). Nếu mọi trị riêng có môđun nhỏ hơn 1, trạng thái tiến về vector 0; nếu có trị riêng có môđun lớn hơn 1, có hướng trạng thái tăng. Trường hợp trị riêng có môđun bằng 1 cần xét cấu trúc chi tiết hơn.

## 15. Mô hình rời rạc và mô hình liên tục

### 15.1. Khác biệt về cách biểu diễn

Mô hình liên tục thường mô tả tốc độ thay đổi bằng đạo hàm:

\[
\frac{dx}{dt}=f(t,x).
\]

Mô hình rời rạc mô tả chênh lệch giữa các bước:

\[
\frac{x_{n+1}-x_n}{\Delta t}=f(t_n,x_n).
\]

Từ đó:

\[
x_{n+1}=x_n+\Delta t\,f(t_n,x_n).
\]

Đây là dạng cập nhật Euler tiến, một cách rời rạc hóa phương trình vi phân. Nó chỉ là xấp xỉ của mô hình liên tục nói chung, và sai số phụ thuộc vào bước thời gian cùng tính chất của hệ.

### 15.2. Không phải mô hình rời rạc nào cũng là xấp xỉ

Một số quá trình vốn chỉ xảy ra theo kỳ: giao dịch cuối ngày, vòng xử lý theo lô, mùa sinh sản hoặc lượt chơi. Với các quá trình đó, phương trình sai phân có thể là mô hình tự nhiên ngay từ đầu.

Vì vậy, cần phân biệt:

- Mô hình rời rạc được xây trực tiếp từ quy tắc từng bước.
- Mô hình rời rạc được tạo bằng cách xấp xỉ một phương trình liên tục.

Hai cách có ý nghĩa và sai số khác nhau.

### 15.3. Chọn bước thời gian

Nếu quá trình thay đổi nhanh nhưng \(\Delta t\) quá lớn, mô hình có thể bỏ qua biến động quan trọng hoặc tạo ra hành vi không có trong hệ thực. Bước quá nhỏ làm tăng lượng tính toán và yêu cầu dữ liệu chi tiết hơn.

Việc chọn \(\Delta t\) cần cân bằng độ chính xác, khả năng quan sát, chi phí tính toán và mục tiêu của mô hình.

## 16. Mô hình hóa trong khoa học máy tính

### 16.1. Bộ đếm và tích lũy

Một bộ đếm tăng khi có sự kiện:

\[
C_{n+1}=C_n+u_n,
\]

trong đó \(u_n\) là số sự kiện phát sinh ở bước \(n\). Nếu \(u_n=1\), mỗi bước có đúng một sự kiện và \(C_n=C_0+n\).

### 16.2. Hàng đợi yêu cầu

Gọi \(Q_n\) là số yêu cầu chờ đầu chu kỳ, \(A_n\) là số yêu cầu mới đến và \(S_n\) là số yêu cầu được xử lý. Một mô hình lý tưởng:

\[
Q_{n+1}=\max(0,Q_n+A_n-S_n).
\]

Nếu hệ thống có giới hạn dung lượng \(C\), ta có thể thêm giới hạn:

\[
Q_{n+1}=\min(C,\max(0,Q_n+A_n-S_n)).
\]

Mô hình cần nêu rõ yêu cầu vượt sức chứa bị từ chối, bị mất hay được đưa vào một hàng đợi bên ngoài.

### 16.3. Bộ nhớ và tài nguyên

Lượng tài nguyên còn lại có thể được mô tả bằng:

\[
M_{n+1}=M_n+R_n-U_n,
\]

trong đó \(R_n\) là tài nguyên được cấp thêm và \(U_n\) là lượng sử dụng. Nếu tài nguyên có giới hạn, mô hình phải xử lý trạng thái cạn hoặc vượt mức.

### 16.4. Thuật toán lặp

Một thuật toán cập nhật ước lượng qua từng vòng lặp có thể được mô tả:

\[
x_{n+1}=F(x_n).
\]

Ví dụ, phương pháp lặp tìm nghiệm có thể tạo dãy \(x_0,x_1,\ldots\). Phân tích phương trình sai phân giúp nghiên cứu dãy có hội tụ đến nghiệm mong muốn hay không, tốc độ hội tụ và điều kiện để tránh dao động hoặc phân kỳ.

## 17. Kiểm tra một mô hình có hợp lý không

Một phương trình có thể đúng về đại số nhưng vẫn mô tả sai quá trình. Sau khi lập mô hình, hãy kiểm tra:

- **Đơn vị:** hai vế của phương trình phải có cùng đơn vị; tham số tỷ lệ phải phù hợp với khoảng thời gian một bước.
- **Điều kiện đầu:** giá trị ban đầu có đúng với thời điểm bắt đầu đo không?
- **Miền giá trị:** số lượng có âm không, xác suất có vượt 1 không, tồn kho có vượt sức chứa không?
- **Trường hợp đặc biệt:** nếu đầu vào bằng 0, tỷ lệ tăng bằng 0 hoặc hệ không có tác động ngoài, kết quả có hợp lý không?
- **Cân bằng:** tổng lượng vào, lượng ra và thay đổi trạng thái có khớp không?
- **Tính ổn định:** sai số nhỏ ở trạng thái đầu có bị khuếch đại không?
- **Dữ liệu:** dự báo có phù hợp với quan sát trong phạm vi mà mô hình được thiết kế không?
- **Giả định:** tham số có thực sự không đổi qua các bước không; có độ trễ hoặc yếu tố bị bỏ qua không?

Mô hình đơn giản thường dễ phân tích, nhưng chỉ hữu ích khi các giả định của nó phù hợp với câu hỏi cần trả lời.

## 18. Ví dụ tổng hợp: mô hình một hệ thống có hao hụt và bổ sung

Một bể chứa có \(x_n\) lít nước ở đầu ngày \(n\). Mỗi ngày bể mất 4% lượng nước do bay hơi và được bơm thêm 12 lít vào cuối ngày. Ban đầu bể có 200 lít. Bỏ qua giới hạn dung tích:

### Bước 1: Chọn biến và tham số

- \(x_n\): lượng nước đầu ngày \(n\), đơn vị lít.
- Tỷ lệ còn lại sau hao hụt: \(a=1-0.04=0.96\).
- Lượng bổ sung: \(b=12\) lít/ngày.

### Bước 2: Lập phương trình

Sau hao hụt, còn \(0.96x_n\). Cuối ngày bơm thêm 12 lít:

\[
\boxed{x_{n+1}=0.96x_n+12,\qquad x_0=200.}
\]

### Bước 3: Tính một số bước

\[
\begin{aligned}
x_1&=0.96\cdot200+12=204,\\
x_2&=0.96\cdot204+12=207.84,\\
x_3&=0.96\cdot207.84+12=211.5264.
\end{aligned}
\]

### Bước 4: Tìm cân bằng

\[
x^*=0.96x^*+12
\]

nên:

\[
0.04x^*=12
\quad\Longrightarrow\quad
\boxed{x^*=300\text{ lít}.}
\]

Vì \(|0.96|<1\), trạng thái tiến về 300 lít:

\[
x_n=300+(200-300)(0.96)^n.
\]

### Bước 5: Diễn giải giới hạn mô hình

Kết quả giả định bể không có giới hạn dung tích, tỷ lệ bay hơi luôn là 4% và lượng bơm luôn là 12 lít mỗi ngày. Nếu bể chỉ chứa tối đa 250 lít, mô hình phải thêm quy tắc tràn hoặc giới hạn dung tích; khi đó trạng thái cân bằng 300 lít không còn khả thi.

## 19. Những lỗi thường gặp

- **Không xác định một bước là gì:** không thể diễn giải \(n\) hoặc tham số nếu khoảng thời gian không rõ.
- **Trộn trạng thái đầu kỳ và cuối kỳ:** thứ tự ghi nhận lượng vào và lượng ra làm thay đổi phương trình.
- **Nhầm lượng thay đổi với tỷ lệ thay đổi:** tăng thêm 5 đơn vị khác với tăng 5%.
- **Thiếu điều kiện đầu:** phương trình bậc \(k\) thường cần \(k\) giá trị ban đầu.
- **Bỏ qua đầu vào theo thời gian:** lượng nhập hoặc nhu cầu có thể thay đổi theo từng bước.
- **Không kiểm tra miền:** mô hình tuyến tính có thể tạo tồn kho âm hoặc số cá thể âm.
- **Dùng tham số sai đơn vị:** tỷ lệ theo tháng không thể áp dụng trực tiếp cho từng ngày nếu chưa chuyển đổi.
- **Đồng nhất mô hình rời rạc với mô hình liên tục:** cập nhật Euler là một xấp xỉ, không phải đẳng thức chính xác cho mọi hệ.
- **Bỏ qua ổn định:** phương trình có thể xác định mọi bước nhưng trạng thái vẫn tăng không giới hạn hoặc dao động.
- **Diễn giải quá mức:** một mô hình dự báo chỉ đáng tin trong phạm vi giả định và dữ liệu hỗ trợ.

## 20. Tự kiểm tra

1. Biến trạng thái \(x_n\) biểu diễn điều gì?
2. Sai phân tiến cấp một được định nghĩa như thế nào?
3. Viết phương trình sai phân cho quá trình tăng thêm \(c\) đơn vị mỗi bước.
4. Nếu trạng thái tăng theo tỷ lệ \(r\), công thức cập nhật là gì?
5. Với \(x_{n+1}=ax_n+b\), điều kiện cân bằng \(x^*\) là gì?
6. Vì sao phương trình sai phân cấp hai thường cần hai điều kiện đầu?
7. Viết phương trình tồn kho khi có nhập \(R_n\) và xuất \(D_n\).
8. Sai phân cấp hai của vị trí liên hệ với gia tốc rời rạc như thế nào?
9. Điều kiện ổn định cục bộ phổ biến cho điểm cân bằng một biến là gì?
10. Vì sao mô hình logistic khác mô hình tăng trưởng theo tỷ lệ cố định?
11. Phân biệt phương trình sai phân xây trực tiếp và phương trình nhận được từ Euler tiến.
12. Nêu ít nhất ba điều cần kiểm tra để đánh giá mô hình thực tế.

**Gợi ý trả lời:**

1. Trạng thái hệ thống tại bước \(n\).
2. \(\Delta x_n=x_{n+1}-x_n\).
3. \(x_{n+1}=x_n+c\), kèm điều kiện đầu.
4. \(x_{n+1}=(1+r)x_n\).
5. \(x^*=ax^*+b\); nếu \(a\ne1\), \(x^*=b/(1-a)\).
6. Vì số hạng mới phụ thuộc vào hai số hạng trước.
7. \(I_{n+1}=I_n+R_n-D_n\), nếu không có giới hạn và mọi nhu cầu được đáp ứng.
8. \(s_{n+1}-2s_n+s_{n-1}=a_n(\Delta t)^2\).
9. \(|F'(x^*)|<1\).
10. Logistic làm tỷ lệ tăng phụ thuộc vào mức quần thể so với sức chứa \(K\).
11. Mô hình trực tiếp bắt nguồn từ quy tắc từng bước; Euler tiến là xấp xỉ rời rạc hóa phương trình vi phân.
12. Có thể kiểm tra đơn vị, điều kiện đầu, miền giá trị, cân bằng, tính ổn định, dữ liệu và giả định.

## 21. Kết nối với các chủ đề tiếp theo

Phương trình sai phân mô tả quá trình bằng trạng thái và quy tắc cập nhật qua từng bước. Việc chọn đúng biến trạng thái, điều kiện đầu, tham số và đơn vị quyết định mô hình có phản ánh được hệ thống hay không. Sai phân cấp một đo mức thay đổi; sai phân cấp hai mô tả sự thay đổi của mức thay đổi; hệ phương trình vector mô tả nhiều thành phần tương tác.

Sau khi lập được phương trình, ta có thể giải truy hồi, tìm trạng thái cân bằng, nghiên cứu ổn định và đánh giá tốc độ tăng trưởng. Những công cụ đó kết nối toán rời rạc với mô hình hóa hệ thống, mô phỏng, thuật toán lặp và phân tích hành vi dài hạn của chương trình.
