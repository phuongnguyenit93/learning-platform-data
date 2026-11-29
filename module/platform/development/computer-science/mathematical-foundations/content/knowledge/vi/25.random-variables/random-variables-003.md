# Biến ngẫu nhiên liên tục và hàm mật độ

Thời gian phản hồi, độ trễ truyền tin hoặc sai số đo thường được mô hình hóa bằng những đại lượng có thể nhận giá trị trên một khoảng số thực. Trong mô hình như vậy, hỏi xác suất một thời gian nằm giữa hai ngưỡng hữu ích hơn hỏi xác suất nó bằng chính xác một con số.

**Hàm mật độ xác suất** mô tả cách xác suất phân bố dọc trục số. Giá trị mật độ không phải xác suất tại một điểm; xác suất được tính bằng diện tích dưới đường mật độ trên một tập giá trị.

Bài học tập trung vào các biến ngẫu nhiên có phân phối được mô tả bằng hàm mật độ, thường được gọi là biến ngẫu nhiên liên tục trong các bài toán cơ sở. Ta sẽ xây dựng công thức, phân biệt mật độ với xác suất và dùng mô hình liên tục đúng mức khi phân tích hệ thống phần mềm.

## 1. Từ kết quả ngẫu nhiên đến giá trị số thực

Một biến ngẫu nhiên thực là một hàm

\[
X:\Omega\to\mathbb R,
\]

gán cho mỗi kết quả \(\omega\) của phép thử một số \(X(\omega)\).

Ví dụ, một kết quả có thể là toàn bộ diễn biến xử lý một yêu cầu. Biến \(X\) chỉ lấy ra thời gian phản hồi của yêu cầu đó, tính bằng giây.

Ta cần phân biệt:

- \(\omega\): kết quả cơ bản của phép thử.
- \(X\): quy tắc gán số, tức biến ngẫu nhiên.
- \(x\): một giá trị số cụ thể trên trục giá trị của \(X\).

Biến cố

\[
\{a<X\le b\}
\]

là cách viết ngắn cho tập kết quả

\[
\{\omega\in\Omega:a<X(\omega)\le b\}.
\]

Việc dùng biến ngẫu nhiên giúp chuyển câu hỏi về một không gian kết quả phức tạp thành câu hỏi về những khoảng trên trục số.

## 2. Vì sao không thể dùng bảng xác suất tại từng giá trị như trường hợp rời rạc?

Với biến rời rạc, ta có thể gán xác suất dương cho từng giá trị và cộng các xác suất đó. Chẳng hạn, số lần thử lại có thể nhận \(0,1,2,\ldots\).

Với một biến có mật độ, ta có:

\[
\boxed{P(X=x)=0\qquad\text{với mọi }x\in\mathbb R.}
\]

Điều này không làm tổng xác suất biến mất. Phân phối được mô tả bằng xác suất trên các khoảng, và các khoảng có thể có xác suất dương.

Ví dụ, trong mô hình chọn đều một điểm của đoạn \([0,1]\), từng điểm riêng lẻ có xác suất bằng \(0\), nhưng toàn bộ đoạn có xác suất bằng \(1\).

Không được suy luận rằng xác suất của đoạn bằng “tổng các số 0” qua mọi điểm của nó. Tính cộng của xác suất áp dụng cho hợp hữu hạn hoặc đếm được của các biến cố rời nhau; đoạn số thực chứa không đếm được nhiều điểm.

### 2.1. Xác suất bằng không không đồng nghĩa tập kết quả rỗng

Biến cố \(X=0{,}5\) có thể không rỗng trong mô hình, dù xác suất bằng không. Vì vậy:

- Tập rỗng luôn có xác suất bằng không.
- Biến cố xác suất bằng không không nhất thiết là tập rỗng.

Một lần quan sát vẫn cho một giá trị cụ thể. Điều đó không mâu thuẫn với việc mỗi giá trị cố định được chỉ ra trước có xác suất bằng không trong mô hình liên tục.

## 3. Định nghĩa hàm mật độ xác suất

Hàm \(f_X:\mathbb R\to[0,\infty)\) là một **hàm mật độ xác suất**, thường viết tắt là PDF, của \(X\) nếu xác suất trên các tập giá trị được tính bằng tích phân của hàm đó. Với khoảng \([a,b]\):

\[
\boxed{P(a\le X\le b)=\int_a^b f_X(x)\,dx.}
\]

Một hàm mật độ phải thỏa hai điều kiện cơ bản:

\[
\boxed{f_X(x)\ge0,}
\]

\[
\boxed{\int_{-\infty}^{\infty}f_X(x)\,dx=1.}
\]

Hiểu theo hình học:

- Đường mật độ không nằm dưới trục hoành.
- Tổng diện tích dưới đường mật độ bằng \(1\).
- Xác suất trên một khoảng là diện tích tương ứng.

Khi một hàm đã thỏa các điều kiện tích phân thích hợp này, nó xác định một phân phối xác suất trên trục số.

Trong lý thuyết tổng quát, phân phối có mật độ còn được gọi là **tuyệt đối liên tục** đối với độ dài thông thường trên trục số. Bài học không yêu cầu công cụ đo lường, nhưng thuật ngữ này giúp nhận diện chính xác lớp phân phối đang xét.

## 4. Mật độ không phải xác suất tại một điểm

Cần phân biệt rõ:

\[
f_X(x)\ne P(X=x)
\]

nói chung. Với biến có mật độ, vế phải luôn bằng \(0\), còn vế trái có thể dương, thậm chí lớn hơn \(1\).

### 4.1. Ví dụ mật độ bằng 4

Giả sử thời gian \(X\), tính bằng giây, được mô hình hóa là phân bố đều trên đoạn \([0,0{,}25]\). Mật độ là:

\[
f_X(x)=
\begin{cases}
4,&0\le x\le0{,}25,\\
0,&\text{ngoài đoạn đó}.
\end{cases}
\]

Tổng diện tích bằng

\[
4\times0{,}25=1.
\]

Mật độ bằng \(4\) không vi phạm quy tắc xác suất. Ví dụ:

\[
P(0{,}05\le X\le0{,}10)
=4\times(0{,}10-0{,}05)
=0{,}2.
\]

Xác suất là \(0{,}2\), còn mật độ là \(4\) trên khoảng đó.

### 4.2. Đơn vị của mật độ

Nếu \(X\) đo bằng giây, mật độ có đơn vị nghịch đảo giây. Khi tích phân:

\[
\text{mật độ }(1/\text{giây})
\times
\text{độ rộng }(\text{giây})
\]

cho một đại lượng không có đơn vị: xác suất.

Điều này giải thích vì sao không nên so sánh trực tiếp giá trị số của mật độ khi một mô hình dùng giây còn mô hình khác dùng mili giây.

### 4.3. Ý nghĩa cục bộ của mật độ

Nếu \(f_X\) liên tục tại \(x\), với \(h>0\) rất nhỏ:

\[
P(x\le X\le x+h)\approx f_X(x)h.
\]

Đây là xấp xỉ diện tích bằng một hình chữ nhật hẹp. Nó không nói \(P(X=x)\approx f_X(x)\), và không bảo đảm chính xác nếu khoảng rộng hoặc mật độ biến đổi nhiều trên khoảng.

## 5. Tại sao dấu bằng ở đầu mút không ảnh hưởng?

Vì mọi điểm có xác suất bằng không, nên với \(a<b\):

\[
\boxed{
P(a<X<b)
=P(a\le X<b)
=P(a<X\le b)
=P(a\le X\le b).
}
\]

Các biến cố chỉ khác nhau ở tối đa hai điểm \(a,b\), mỗi điểm có xác suất bằng không.

Ví dụ, trong mô hình đều trên \([0,1]\):

\[
P(X<0{,}4)=P(X\le0{,}4)=0{,}4.
\]

Tuy nhiên, hai điều kiện \(X<0{,}4\) và \(X\le0{,}4\) vẫn là các tập khác nhau nếu có kết quả cho \(X=0{,}4\). Chúng có cùng xác suất, chứ không nhất thiết là cùng một biến cố.

Đặc điểm này thuộc về biến có mật độ. Với biến rời rạc hoặc phân phối có một điểm mang xác suất dương, việc thêm hoặc bỏ dấu bằng có thể làm thay đổi xác suất.

## 6. Hàm phân phối tích lũy và quan hệ với mật độ

Hàm phân phối tích lũy, viết tắt là CDF, được định nghĩa cho mọi biến ngẫu nhiên thực:

\[
F_X(x)=P(X\le x).
\]

Nếu \(X\) có mật độ \(f_X\), thì:

\[
\boxed{F_X(x)=\int_{-\infty}^{x}f_X(u)\,du.}
\]

Dùng \(u\) làm biến tích phân để phân biệt với cận trên \(x\).

Từ đó:

\[
\boxed{P(a<X\le b)=F_X(b)-F_X(a).}
\]

Với biến có mật độ, các cách chọn đầu mút khác cũng cho cùng hiệu này.

### 6.1. Những tính chất cần kiểm tra ở CDF

Một CDF:

- Không giảm.
- Có giá trị trong \([0,1]\).
- Tiến tới \(0\) khi \(x\to-\infty\).
- Tiến tới \(1\) khi \(x\to+\infty\).

Với biến có mật độ, CDF còn liên tục. Tại những điểm mật độ liên tục, định lý cơ bản của giải tích cho:

\[
F_X'(x)=f_X(x).
\]

Không cần mật độ liên tục ở mọi điểm để có một phân phối hợp lệ. Hàm mật độ dạng từng đoạn có thể bị nhảy tại một số điểm, còn CDF vẫn liên tục.

### 6.2. Phân biệt PDF và CDF

| Đặc điểm | Mật độ \(f_X(x)\) | Phân phối tích lũy \(F_X(x)\) |
|---|---|---|
| Ý nghĩa | Mức tập trung xác suất cục bộ | Xác suất \(X\le x\) |
| Có thể lớn hơn 1? | Có | Không |
| Có bắt buộc không giảm? | Không | Có |
| Dùng để tính xác suất khoảng | Tích phân trên khoảng | Hiệu hai giá trị |
| Tổng hoặc giới hạn chuẩn hóa | Tích phân toàn trục bằng 1 | Giới hạn ở hai đầu là 0 và 1 |

Một đường mật độ có thể tăng rồi giảm. Điều đó không làm CDF giảm, vì CDF luôn cộng thêm diện tích không âm khi cận trên tăng.

## 7. Ví dụ đầy đủ: mật độ tăng tuyến tính trên đoạn đơn vị

Xét hàm:

\[
f_X(x)=
\begin{cases}
2x,&0\le x\le1,\\
0,&\text{ngoài đoạn }[0,1].
\end{cases}
\]

### 7.1. Kiểm tra đây là mật độ hợp lệ

Trên \([0,1]\), \(2x\ge0\). Ngoài đoạn, hàm bằng \(0\). Tổng diện tích:

\[
\int_{-\infty}^{\infty}f_X(x)\,dx
=\int_0^1 2x\,dx
=[x^2]_0^1
=1.
\]

Hai điều kiện đều thỏa mãn.

### 7.2. Tính xác suất một khoảng

\[
\begin{aligned}
P(0{,}2<X\le0{,}5)
&=\int_{0{,}2}^{0{,}5}2x\,dx\\
&=0{,}5^2-0{,}2^2\\
&=0{,}25-0{,}04\\
&=0{,}21.
\end{aligned}
\]

Không thể dùng riêng giá trị mật độ tại \(0{,}5\), vì câu hỏi hỏi cả một khoảng.

### 7.3. Xây dựng CDF

Ta xét ba miền:

- Nếu \(x<0\), chưa có diện tích nào được tích lũy, nên \(F_X(x)=0\).
- Nếu \(0\le x\le1\), \(F_X(x)=\int_0^x2u\,du=x^2\).
- Nếu \(x>1\), đã tích lũy toàn bộ diện tích, nên \(F_X(x)=1\).

Vì vậy:

\[
F_X(x)=
\begin{cases}
0,&x<0,\\
x^2,&0\le x\le1,\\
1,&x>1.
\end{cases}
\]

Dùng CDF để tính đuôi:

\[
P(X>0{,}8)=1-F_X(0{,}8)=1-0{,}64=0{,}36.
\]

Mật độ tăng về phía phải, nên các khoảng cùng độ rộng gần \(1\) có xác suất lớn hơn các khoảng gần \(0\).

## 8. Hằng số chuẩn hóa: biến một hàm thành mật độ

Đôi khi đề bài cho dạng:

\[
f_X(x)=
\begin{cases}
C x^2,&0\le x\le2,\\
0,&\text{ngoài đoạn đó},
\end{cases}
\]

và yêu cầu tìm \(C\).

Không thể chọn \(C\) tùy ý. Điều kiện diện tích bằng \(1\) cho:

\[
\int_0^2Cx^2\,dx
=C\left[\frac{x^3}{3}\right]_0^2
=C\frac83
=1.
\]

Suy ra:

\[
C=\frac38.
\]

Với giá trị này, hàm không âm và có tích phân toàn trục bằng \(1\), nên là mật độ hợp lệ.

Ví dụ:

\[
P(1\le X\le2)
=\int_1^2\frac38x^2\,dx
=\frac18(8-1)
=\frac78.
\]

Nếu phần hàm được cho có giá trị âm trên một khoảng có độ dài dương, chỉ điều chỉnh một hằng số không nhất thiết tạo được mật độ. Phải kiểm tra cả không âm lẫn chuẩn hóa.

## 9. Hai họ phân phối thường gặp

### 9.1. Phân phối đều trên một khoảng

Với \(a<b\), biến \(X\) đều trên \([a,b]\) có mật độ:

\[
f_X(x)=
\begin{cases}
\dfrac1{b-a},&a\le x\le b,\\
0,&\text{ngoài đoạn đó}.
\end{cases}
\]

Nếu \([c,d]\subseteq[a,b]\):

\[
P(c\le X\le d)=\frac{d-c}{b-a}.
\]

Các khoảng có cùng độ dài và cùng nằm trong miền phân bố có cùng xác suất.

Nếu khoảng cần hỏi vượt ra ngoài \([a,b]\), chỉ lấy phần giao với miền phân bố. Chẳng hạn, \(X\) đều trên \([0,1]\) thì \(P(-1\le X\le0{,}2)=0{,}2\), không phải \(1{,}2\).

Phân phối đều là một giả thiết về cơ chế chọn, không phải kết luận chỉ từ việc đại lượng nằm trong một đoạn.

### 9.2. Phân phối mũ trên nửa trục không âm

Với \(\lambda>0\), mật độ mũ là:

\[
f_X(x)=
\begin{cases}
\lambda e^{-\lambda x},&x\ge0,\\
0,&x<0.
\end{cases}
\]

Tổng diện tích:

\[
\int_0^\infty\lambda e^{-\lambda x}\,dx=1.
\]

CDF là:

\[
F_X(x)=
\begin{cases}
0,&x<0,\\
1-e^{-\lambda x},&x\ge0.
\end{cases}
\]

Do đó, với \(t\ge0\):

\[
P(X>t)=e^{-\lambda t}.
\]

Nếu \(X\) đo bằng giây thì \(\lambda\) có đơn vị nghịch đảo giây. Với \(\lambda=2\), xác suất \(X\le0{,}1\) là

\[
1-e^{-0{,}2}\approx0{,}18127.
\]

Phân phối mũ là một mô hình có thể dùng cho một số thời gian chờ khi giả thiết quá trình phù hợp. Không phải mọi thời gian phản hồi đều có phân phối mũ; dạng phân phối phải được lựa chọn theo mô hình hoặc bằng chứng, thay vì chỉ dựa vào việc đại lượng không âm.

## 10. Đổi đơn vị làm đổi giá trị mật độ

Giả sử \(X\) là thời gian tính bằng giây, còn

\[
Y=1000X
\]

là cùng thời gian tính bằng mili giây.

Với \(y\in\mathbb R\):

\[
F_Y(y)=P(1000X\le y)=F_X(y/1000).
\]

Lấy đạo hàm ở những điểm thích hợp:

\[
\boxed{f_Y(y)=\frac1{1000}f_X(y/1000).}
\]

Trục ngang được kéo rộng 1.000 lần, nên chiều cao mật độ giảm 1.000 lần để giữ diện tích không đổi.

Ví dụ, \(X\) đều trên \([0,0{,}25]\) có mật độ \(4\) theo đơn vị giây. Khi đổi sang \(Y\) đều trên \([0,250]\), mật độ bằng

\[
\frac4{1000}=0{,}004
\]

theo đơn vị mili giây.

Hai cách tính cùng xác suất:

\[
P(0{,}05\le X\le0{,}10)=4\times0{,}05=0{,}2,
\]

\[
P(50\le Y\le100)=0{,}004\times50=0{,}2.
\]

Tổng quát, với \(Y=aX+b\), \(a\ne0\), phép biến đổi mật độ có dạng:

\[
f_Y(y)=\frac1{|a|}f_X\left(\frac{y-b}{a}\right).
\]

Hệ số giá trị tuyệt đối bảo đảm mật độ không âm và điều chỉnh đúng độ rộng khi hướng trục bị đảo.

## 11. Mật độ và biểu đồ histogram

Dữ liệu thực tế thường được chia thành các khoảng, rồi đếm số quan sát trong từng khoảng. Muốn biểu đồ có thể diễn giải như một mật độ gần đúng, chiều cao cột phải được chuẩn hóa theo **cả số mẫu lẫn độ rộng khoảng**.

Nếu một khoảng có độ rộng \(h\), chứa \(k\) quan sát trong tổng \(N\), chiều cao mật độ là:

\[
\frac{k}{Nh}.
\]

Diện tích cột bằng:

\[
\frac{k}{Nh}\times h=\frac{k}{N},
\]

đúng bằng tỷ lệ quan sát trong khoảng.

### Ví dụ các khoảng có độ rộng khác nhau

Giả sử có 100 quan sát trong \([0,1]\):

| Khoảng | Độ rộng | Số quan sát | Tỷ lệ | Chiều cao mật độ |
|---|---:|---:|---:|---:|
| \([0,0{,}2)\) | 0,2 | 40 | 0,4 | 2 |
| \([0{,}2,1]\) | 0,8 | 60 | 0,6 | 0,75 |

Cột đầu cao hơn dù chứa ít quan sát hơn, vì các quan sát tập trung trong một khoảng hẹp hơn. Tổng diện tích là:

\[
2\times0{,}2+0{,}75\times0{,}8=0{,}4+0{,}6=1.
\]

Cần phân biệt biểu đồ số lượng, biểu đồ tỷ lệ và biểu đồ mật độ. Khi độ rộng các khoảng khác nhau, chỉ nhìn chiều cao mà không nhìn đơn vị trục dọc có thể dẫn đến kết luận sai.

Histogram từ mẫu là một mô tả thực nghiệm, không tự chứng minh phân phối thật có một dạng mật độ cụ thể.

## 12. Độ chính xác máy tính và giá trị đã làm tròn

Một mô hình lý tưởng có thể coi thời gian là liên tục, nhưng chương trình thường lưu số với độ chính xác hữu hạn. Giá trị được báo cáo có thể là kết quả làm tròn hoặc chia khoảng.

Ví dụ, nếu thời gian thật \(X\) được làm tròn tới mili giây gần nhất, việc hiển thị “100 ms” tương ứng với một khoảng thời gian thật gần 100 ms, chứ không chỉ điểm chính xác 100 ms.

Nếu đo \(X\) bằng giây và bỏ qua chi tiết xử lý các điểm đúng nửa đơn vị, khoảng tương ứng là:

\[
0{,}0995\le X<0{,}1005.
\]

Xác suất báo cáo giá trị 100 ms được tính bằng:

\[
\int_{0{,}0995}^{0{,}1005}f_X(x)\,dx,
\]

có thể dương dù \(P(X=0{,}1000)=0\).

Vì vậy, dữ liệu có nhiều giá trị trùng nhau không tự động phủ định một mô hình liên tục cho đại lượng nền. Cần xem quy tắc đo và làm tròn.

Ngược lại, đại lượng nhận giá trị số thực không tự động là liên tục. Một biến chỉ nhận \(0{,}5\), \(1{,}0\), \(1{,}5\) vẫn là rời rạc, vì chỉ có ba giá trị khả dĩ.

## 13. Không phải mọi phân phối đều có một mật độ thông thường

Cần biết giới hạn của khái niệm đang dùng:

- Biến rời rạc có thể đặt xác suất dương tại các điểm.
- Biến có mật độ phân bố xác suất bằng tích phân trên trục số.
- Một số phân phối kết hợp cả hai phần.

Ví dụ, mô hình thời gian chờ có thể có xác suất \(0{,}3\) bằng đúng \(0\), và với xác suất còn lại thì nhận thời gian dương theo một phân phối có mật độ. Toàn bộ phân phối khi đó không thể được biểu diễn chỉ bằng một hàm mật độ thông thường có tích phân bằng \(1\): tích phân trên một điểm không thể tạo ra khối xác suất \(0{,}3\).

Trong ví dụ này, CDF có bước nhảy tại \(0\). Một hàm mật độ hữu hạn trên trục số không mô tả được bước nhảy đó theo công thức tích phân của bài.

Ngoài ra, tính liên tục của CDF tự nó chưa đủ bảo đảm tồn tại mật độ. Các mô hình cơ sở thường xét lớp có mật độ; khi gặp một phân phối mới, cần xác định lớp phân phối và giả thiết thay vì chỉ nhìn các giá trị nằm trên trục số thực.

## 14. Một số chi tiết toán học giúp tránh hiểu sai

### 14.1. Giá trị mật độ ở riêng một điểm không quyết định phân phối

Thay đổi giá trị \(f_X\) ở một điểm không làm thay đổi các tích phân xác suất. Ví dụ, đặt mật độ đều trên \([0,1]\) bằng \(0\) hay bằng \(1\) tại riêng điểm \(0\) đều cho cùng phân phối.

Vì vậy các công thức mật độ từng đoạn có thể chọn cách gán đầu mút khác nhau mà vẫn mô tả cùng một biến phân phối. Điều này không áp dụng cho việc thay mật độ trên một khoảng có độ dài dương.

### 14.2. Mật độ bằng không tại một điểm không có nghĩa điểm ấy bị loại khỏi mọi mô tả

Trong ví dụ \(f_X(x)=2x\) trên \([0,1]\), mật độ tại \(0\) bằng không, nhưng mọi khoảng \([0,\varepsilon]\) với \(\varepsilon>0\) nhỏ đều có xác suất dương:

\[
P(0\le X\le\varepsilon)=\varepsilon^2.
\]

Cần phân biệt giá trị tại một điểm với lượng xác suất của cả vùng xung quanh.

### 14.3. So sánh mật độ chỉ có ý nghĩa khi đi kèm độ rộng

Nếu \(f_X(a)>f_X(b)\) tại những điểm liên tục, các khoảng đủ hẹp và cùng độ rộng quanh \(a\), \(b\) thường có xác suất theo thứ tự tương ứng. Nhưng không thể so sánh hai khoảng có độ rộng tùy ý chỉ dựa vào mật độ tại một điểm đại diện.

## 15. Quy trình giải một bài về mật độ

1. Xác định miền giá trị và đơn vị của biến.
2. Viết mật độ trên toàn trục, kể cả phần bằng không ngoài miền được cho.
3. Kiểm tra không âm và tổng tích phân bằng \(1\).
4. Chuyển câu hỏi thành biến cố trên một khoảng hoặc hợp các khoảng.
5. Tính tích phân, hoặc dùng hiệu CDF.
6. Kiểm tra kết quả nằm trong \([0,1]\) và phù hợp với miền giá trị.
7. Diễn giải đáp án là xác suất, không phải độ cao của mật độ.

Nếu khoảng cần hỏi nằm hoàn toàn ngoài miền mà mật độ khác không, xác suất bằng \(0\). Nếu khoảng bao trùm toàn miền phân bố, xác suất bằng \(1\). Hai trường hợp này là những kiểm tra biên đơn giản nhưng hữu ích.

## 16. Những lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Đọc \(f_X(x)\) là \(P(X=x)\) | Xác suất lấy bằng tích phân, điểm riêng có xác suất bằng 0 |
| Cho rằng mật độ lớn hơn 1 là sai | Kiểm tra diện tích toàn trục bằng 1 |
| Quên miền mà mật độ bằng không | Viết hàm từng đoạn trước khi tính |
| Lấy mật độ ở đầu mút nhân một khoảng rộng | Đó chỉ là xấp xỉ trong điều kiện thích hợp; tích phân mới là công thức chính xác |
| Dùng công thức đếm số giá trị thực | Khoảng số thực không phải một danh sách hữu hạn đồng khả năng |
| Nhầm PDF với CDF | PDF cho mật độ; CDF cho xác suất tích lũy và không giảm |
| Đổi đơn vị nhưng giữ nguyên chiều cao mật độ | Điều chỉnh theo hệ số co giãn để giữ diện tích |
| Xem dữ liệu đã làm tròn như giá trị thực chính xác | Mô hình hóa khoảng giá trị nền ứng với phép làm tròn |
| Cho rằng nhận số thực là đủ để liên tục | Xem cấu trúc phân phối và xác suất tại các điểm |

## 17. Bài tập tự kiểm tra

### Bài 1: kiểm tra hàm hằng

Cho \(f(x)=C\) trên \([2,5]\), bằng \(0\) ở ngoài. Tìm \(C\) để \(f\) là mật độ và tính \(P(3\le X\le4)\).

**Gợi ý lời giải:** \(3C=1\), nên \(C=1/3\). Xác suất khoảng độ rộng 1 là \(1/3\).

### Bài 2: mật độ vượt 1

Biến \(X\) đều trên \([0,0{,}1]\). Mật độ bằng bao nhiêu? Tính \(P(0{,}02<X<0{,}05)\).

**Gợi ý lời giải:** Mật độ bằng 10 trên đoạn. Xác suất là \(10\times0{,}03=0{,}3\). Chiều cao 10 không phải một xác suất.

### Bài 3: dùng CDF

Với mật độ \(2x\) trên \([0,1]\), tính \(P(X\le0{,}6)\), \(P(X>0{,}6)\), và \(P(X=0{,}6)\).

**Gợi ý lời giải:** Các giá trị là \(0{,}36\), \(0{,}64\), và \(0\).

### Bài 4: nhận diện một hàm chưa chuẩn hóa

Cho \(g(x)=x\) trên \([0,1]\), bằng \(0\) ngoài đoạn. Nó có phải mật độ không? Nếu nhân với hằng số dương nào thì trở thành mật độ?

**Gợi ý lời giải:** Tích phân bằng \(1/2\), nên chưa là mật độ. Nhân với 2 sẽ được mật độ \(2x\).

### Bài 5: đổi đơn vị

Nếu thời gian theo giây đều trên \([0,2]\), mật độ theo giây bằng \(1/2\). Khi đổi sang mili giây, mật độ trên \([0,2000]\) là bao nhiêu?

**Gợi ý lời giải:** Bằng \((1/1000)(1/2)=1/2000\), tính theo đơn vị nghịch đảo mili giây.

### Bài 6: số báo cáo có xác suất dương

Một thời gian có mật độ liên tục được làm tròn đến số nguyên giây gần nhất. Vì sao xác suất báo cáo 5 giây có thể dương dù xác suất thời gian thật đúng bằng 5 giây là 0?

**Gợi ý lời giải:** Giá trị báo cáo 5 đại diện cho khoảng thời gian nền xấp xỉ \([4{,}5,5{,}5)\), nên xác suất là tích phân mật độ trên khoảng đó.

## 18. Những điều cần nắm vững

Với biến ngẫu nhiên có mật độ, xác suất được phân bố bằng diện tích dưới một hàm không âm có tổng tích phân bằng \(1\). Giá trị mật độ tại một điểm không phải xác suất của điểm đó và có thể lớn hơn \(1\).

CDF tích lũy diện tích từ phía trái, giúp tính xác suất khoảng bằng hiệu hai giá trị. Khi áp dụng vào phần mềm và đo lường, phải giữ nhất quán đơn vị, phân biệt giá trị nền với giá trị đã làm tròn, và xác định rõ phân phối có thật sự thuộc lớp có mật độ hay không.
