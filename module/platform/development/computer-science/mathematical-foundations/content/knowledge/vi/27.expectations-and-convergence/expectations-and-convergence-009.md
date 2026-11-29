# Bất đẳng thức Markov và giới hạn từ kỳ vọng

Một thuật toán có thời gian chạy kỳ vọng là 100 đơn vị. Điều đó không bảo đảm mọi lượt đều kết thúc trong 100 đơn vị, nhưng có giới hạn nào cho xác suất phải chạy rất lâu không? Một hệ thống có số lỗi kỳ vọng nhỏ hơn 0.1. Có thể suy ra điều gì về xác suất xuất hiện ít nhất một lỗi?

**Bất đẳng thức Markov** chuyển thông tin về kỳ vọng của một đại lượng không âm thành cận trên của xác suất vượt ngưỡng. Nó không cần biết toàn bộ phân phối, không cần độc lập và không cần phương sai hữu hạn. Đổi lại, cận có thể khá rộng khi ta biết thêm cấu trúc của mô hình.

## 1. Phát biểu chính xác

Cho biến ngẫu nhiên X không âm gần như chắc chắn, có kỳ vọng hữu hạn. Với mọi số thực \(a>0\):

\[
\boxed{P(X\ge a)\le\frac{\mathbb E[X]}a.}
\]

Có thể kết hợp với cận xác suất không vượt quá 1:

\[
\boxed{P(X\ge a)\le\min\left\{1,\frac{\mathbb E[X]}a\right\}.}
\]

“Không âm gần như chắc chắn” nghĩa là tập kết quả có X âm có xác suất 0. X có thể rời rạc, liên tục hoặc có phân bố hỗn hợp.

Các điều kiện cần chú ý:

- **Không âm:** các giá trị nhỏ không được đóng góp âm để triệt tiêu các giá trị lớn.
- **Ngưỡng dương:** a nằm ở mẫu số và là một mức cần vượt.
- **Kỳ vọng hữu hạn:** để có một cận số hữu ích. Nếu kỳ vọng bằng \(+\infty\), cận tương ứng không cung cấp thông tin định lượng.

Không có yêu cầu X phải có phân phối đặc biệt. Nếu X là tổng nhiều thành phần, cũng không có giả định chúng độc lập trong phát biểu này.

## 2. Chứng minh bằng biến chỉ báo

Với từng kết quả của phép thử:

\[
X\ge a\mathbf 1_{\{X\ge a\}}.
\]

Thật vậy:

- Nếu \(X\ge a\), vế phải bằng a và không vượt X.
- Nếu \(X<a\), vế phải bằng 0 và không vượt X nhờ điều kiện không âm.

Lấy kỳ vọng và dùng tính đơn điệu:

\[
\mathbb E[X]
\ge a\mathbb E[\mathbf 1_{\{X\ge a\}}]
=aP(X\ge a).
\]

Chia cho \(a>0\), ta thu được bất đẳng thức Markov.

Lập luận cho thấy ý tưởng cốt lõi: mỗi kết quả ở vùng vượt ngưỡng phải đóng góp ít nhất a vào X. Nếu vùng đó có xác suất p, nó đã đóng góp ít nhất ap vào kỳ vọng. Kỳ vọng hữu hạn giới hạn mức xác suất có thể đặt vào những giá trị rất lớn.

### 2.1. Hai dạng khác của cùng lập luận

Nếu X rời rạc:

\[
\mathbb E[X]=\sum_x xP(X=x)
\ge\sum_{x\ge a}aP(X=x)
=aP(X\ge a).
\]

Nếu X có mật độ:

\[
\mathbb E[X]=\int_0^\infty x f_X(x)\,dx
\ge\int_a^\infty a f_X(x)\,dx
=aP(X\ge a).
\]

Chứng minh chỉ báo bao quát cả hai, đồng thời không cần giả sử mật độ tồn tại.

## 3. Cách đọc cận và chọn ngưỡng

Đặt \(\mu=\mathbb E[X]\). Nếu \(\mu>0\), chọn \(a=c\mu\) với \(c>0\):

\[
\boxed{P(X\ge c\mu)\le\frac1c.}
\]

Các giá trị \(c>1\) cho cận nhỏ hơn 1:

| Ngưỡng | Cận trên từ Markov |
|---|---:|
| \(2\mu\) | \(1/2\) |
| \(5\mu\) | \(1/5\) |
| \(10\mu\) | \(1/10\) |
| \(100\mu\) | \(1/100\) |

Đây là cận cho **xác suất**, không phải khẳng định X luôn nhỏ hơn các ngưỡng đó. Một xác suất rất nhỏ vẫn cho phép những lượt chạy rất lớn.

Nếu chỉ có \(\mathbb E[X]\le M\), với \(M>0\), vẫn có:

\[
P(X\ge a)\le\frac Ma.
\]

Muốn xác suất vượt ngưỡng không quá \(\delta\), với \(0<\delta<1\), một lựa chọn đủ là:

\[
\boxed{a=\frac M\delta.}
\]

Không cần biết kỳ vọng chính xác nếu đã có một cận trên hợp lệ cho nó.

### 3.1. Cận không hữu ích vẫn có thể đúng

Nếu \(\mu=10\), chọn a bằng 2 cho \(P(X\ge2)\le5\). Bất đẳng thức không sai nhưng yếu hơn cận hiển nhiên bằng 1.

Chọn a bằng 50 cho:

\[
P(X\ge50)\le0.2.
\]

Ngưỡng càng lớn so với kỳ vọng, cận Markov càng nhỏ. Điều đó không có nghĩa cận đã sát với xác suất thật.

## 4. Phân biệt dấu lớn hơn và lớn hơn hoặc bằng

Vì \(\{X>a\}\subseteq\{X\ge a\}\):

\[
\boxed{P(X>a)\le\frac{\mathbb E[X]}a.}
\]

Cũng có thể viết:

\[
P(X<a)\ge1-\frac{\mathbb E[X]}a,
\]

và:

\[
P(X\le a)\ge1-\frac{\mathbb E[X]}a.
\]

Cả hai cận đều đúng, nhưng không được vì thế kết luận hai xác suất bên trái bằng nhau. Với X rời rạc, có thể tồn tại khối xác suất dương tại a.

Ví dụ, X bằng 100 với xác suất 0.1, bằng 0 với xác suất 0.9. Khi đó \(\mathbb E[X]=10\):

\[
P(X\ge100)=0.1,
\qquad P(X>100)=0.
\]

Markov cho cùng cận trên 0.1, nhưng chỉ xác suất có dấu bằng đạt cận đó trong ví dụ.

## 5. Cận Markov có thể đạt được

Giả sử biết kỳ vọng \(\mu>0\) và chọn \(a\ge\mu\). Xét biến:

\[
X=
\begin{cases}
a,&\text{với xác suất }\mu/a,\\
0,&\text{với xác suất }1-\mu/a.
\end{cases}
\]

Ta có:

\[
\mathbb E[X]=a\frac\mu a=\mu,
\]

và:

\[
P(X\ge a)=\frac\mu a.
\]

Do đó cận Markov đạt dấu bằng. Nếu chỉ biết không âm và kỳ vọng, không thể thay nó bằng một cận nhỏ hơn đúng cho mọi phân bố như vậy.

Về mặt chứng minh, dấu bằng xuất hiện khi X bằng đúng a trên vùng vượt ngưỡng và bằng 0 bên ngoài vùng đó. Không có đóng góp kỳ vọng dư thừa nào ngoài lượng tối thiểu dùng trong bất đẳng thức chỉ báo.

Nếu \(\mu>a\), chọn X hằng bằng \(\mu\) cho xác suất vượt ngưỡng bằng 1. Vì thế cận tổng hợp \(\min\{1,\mu/a\}\) cũng thể hiện đúng giới hạn của thông tin chỉ gồm tính không âm và trung bình.

### 5.1. Có thể rất rộng trong một mô hình cụ thể

Nếu X luôn bằng 10, Markov với ngưỡng 100 cho:

\[
P(X\ge100)\le0.1,
\]

trong khi xác suất thật bằng 0.

Tính chặt trong trường hợp tổng quát không có nghĩa cận sát với mọi phân bố. Nếu biết PMF, mật độ, giới hạn trên hoặc những mômen khác, thường có thể dùng thông tin đó để có kết quả tốt hơn.

## 6. Vì sao điều kiện không âm là thiết yếu?

Cho X nhận 100 và \(-100\), mỗi giá trị xác suất \(1/2\). Khi đó:

\[
\mathbb E[X]=0,
\qquad P(X\ge100)=\frac12.
\]

Nếu dùng sai Markov trực tiếp cho X, ta sẽ suy ra xác suất không vượt 0, một kết luận sai.

Các giá trị âm đã triệt tiêu đóng góp dương trong kỳ vọng, nên kỳ vọng không còn giới hạn vùng dương lớn theo cùng cách.

Một cách hợp lệ là áp dụng cho \(|X|\), vốn không âm:

\[
\boxed{P(|X|\ge a)\le\frac{\mathbb E[|X|]}a.}
\]

Biểu thức \(\mathbb E[|X|]\) khác \(|\mathbb E[X]|\). Trong ví dụ, chúng lần lượt là 100 và 0. Thay cái thứ nhất bằng cái thứ hai sẽ làm mất toàn bộ thông tin về độ lớn.

Nếu biết X bị chặn dưới bởi một hằng b, có thể áp dụng Markov cho \(X-b\). Với \(a>b\) và X khả tích:

\[
P(X\ge a)\le\frac{\mathbb E[X]-b}{a-b}.
\]

Phép dịch chỉ hợp lệ vì \(X-b\ge0\), không phải vì mọi biến đều được phép bỏ qua phần âm.

## 7. Kỳ vọng không tự cho một cận dưới dương hữu ích

Giữ kỳ vọng \(\mu>0\). Với một số M lớn hơn cả \(\mu\) và ngưỡng a, đặt:

\[
P(X=M)=\frac\mu M,
\qquad P(X=0)=1-\frac\mu M.
\]

Ta vẫn có \(\mathbb E[X]=\mu\), nhưng:

\[
P(X\ge a)=\frac\mu M\longrightarrow0
\]

khi M tăng.

Ngay cả khi a nhỏ hơn kỳ vọng, xác suất vượt a vẫn có thể nhỏ tùy ý nếu những giá trị hiếm đủ lớn giữ trung bình ở mức \(\mu\). Chỉ biết kỳ vọng không cho một cận dưới dương cố định cho xác suất đó.

Tương tự, biết số lỗi kỳ vọng bằng 1 không xác định xác suất có lỗi. Nó có thể là đúng một lỗi trong mọi lượt, hoặc một nhóm rất nhiều lỗi trong những lượt rất hiếm.

Nếu có thêm giới hạn trên, có thể suy ra thông tin khác. Ví dụ, với \(0\le X\le M\), \(0<a<M\), đặt \(p=P(X>a)\). Khi đó:

\[
\mathbb E[X]\le a(1-p)+Mp,
\]

nên:

\[
p\ge\frac{\mathbb E[X]-a}{M-a}
\]

khi tử số dương. Cận dưới này dùng thêm M; nó không xuất phát từ kỳ vọng đơn độc.

## 8. Ứng dụng cho số lượng sự kiện

Gọi:

\[
N=\sum_{i=1}^{n}\mathbf 1_{A_i}
\]

là số sự kiện xảy ra. Với số nguyên \(k\ge1\), Markov cho:

\[
\boxed{P(N\ge k)\le\frac{\mathbb E[N]}k.}
\]

Nhờ tuyến tính kỳ vọng:

\[
\mathbb E[N]=\sum_iP(A_i).
\]

Do đó:

\[
P(N\ge k)\le\frac1k\sum_iP(A_i).
\]

Không cần các biến cố độc lập để dùng hai bước này.

### 8.1. Ví dụ số lỗi

Một quy trình có 100 kiểm tra, mỗi kiểm tra lỗi với xác suất không quá 0.001. Số kiểm tra lỗi kỳ vọng thỏa:

\[
\mathbb E[N]\le100\cdot0.001=0.1.
\]

Suy ra:

\[
P(N\ge1)\le0.1,
\qquad P(N\ge2)\le0.05.
\]

Cận thứ nhất chính là một dạng của bất đẳng thức hợp:

\[
P\left(\bigcup_i A_i\right)\le\sum_iP(A_i).
\]

Cận trên không phải xác suất chính xác. Muốn có một phân phối nhị thức hoặc một công thức tích, cần thêm các giả định thích hợp; Markov không cung cấp chúng.

## 9. Ứng dụng cho thời gian chạy thuật toán

Giữ cố định một đầu vào và xem những lựa chọn ngẫu nhiên của thuật toán là nguồn ngẫu nhiên. Gọi T không âm là thời gian chạy. Nếu:

\[
\mathbb E[T]\le m,
\]

thì:

\[
P(T\ge cm)\le\frac1c
\]

với \(c>0\). Chẳng hạn, thời gian kỳ vọng không quá 100 cho:

\[
P(T\ge1000)\le0.1.
\]

Kết quả phải được hiểu trong phạm vi của kỳ vọng đã cho. Nếu kỳ vọng ban đầu còn lấy trung bình trên một phân bố đầu vào, cận suy ra cũng áp dụng theo phân bố đó; nó không tự trở thành một cận đúng cho từng đầu vào cố định.

### 9.1. Kỳ vọng và xác suất cao là hai loại bảo đảm

Nếu \(\mathbb E[T_n]\le cf(n)\), Markov cho:

\[
\boxed{
P\left(T_n\ge\frac{cf(n)}\delta\right)\le\delta.
}
\]

Muốn xác suất thất bại giảm theo \(n^{-r}\), một lựa chọn trực tiếp là ngưỡng \(cn^rf(n)\). Không được từ kỳ vọng \(O(f(n))\) tự khẳng định thời gian \(O(f(n))\) với xác suất tiến tới 1 theo n.

Markov cũng không tạo cận trường hợp xấu nhất: một thuật toán vẫn có thể có những lịch sử rất dài với xác suất nhỏ. Kỳ vọng hữu hạn bảo đảm khả năng thời gian bằng vô hạn là 0, nhưng không đặt một giới hạn hữu hạn chung cho mọi lịch sử.

## 10. Tăng bảo đảm bằng khởi động lại độc lập

Markov có thể làm bước đầu cho một phương pháp mạnh hơn. Giả sử:

- Thuật toán luôn trả lời đúng khi hoàn tất.
- Trên đầu vào cố định đang xét, kỳ vọng thời gian không quá \(m>0\).
- Có thể chạy lại với những lựa chọn ngẫu nhiên mới, độc lập.
- Mỗi lần chạy lại bắt đầu theo đúng mô hình ban đầu; chi phí khởi động lại đã được xử lý trong mô hình chi phí.

Cho mỗi lần chạy tối đa \(2m\) đơn vị thời gian. Xác suất một lần chưa hoàn tất khi hết giới hạn không quá \(1/2\), nhờ Markov.

Nếu thực hiện tối đa r lần như vậy và dừng khi có một lần hoàn tất, xác suất không lần nào hoàn tất không quá:

\[
\boxed{2^{-r}.}
\]

Tổng thời gian được dành cho các lần chạy không quá \(2mr\). Để xác suất không có kết quả không vượt \(\delta\), chọn:

\[
r\ge\left\lceil\log_2\frac1\delta\right\rceil.
\]

Phương pháp này biến một cận kỳ vọng thành một quy trình có giới hạn thời gian cùng xác suất chưa có kết quả giảm nhanh. Nếu đã dùng hết các lần mà chưa hoàn tất, quy trình phải ghi nhận trạng thái đó; không được tự trả về một đáp án rồi gọi nó là đúng.

Điều kiện độc lập xuất hiện ở bước nhân xác suất thất bại qua các lần chạy, **không** xuất hiện trong bất đẳng thức Markov cho từng lần. Dùng lại cùng một seed hoặc cùng một trạng thái gây phụ thuộc không tự bảo đảm cận \(2^{-r}\).

## 11. Markov cho các hàm không âm

Có thể áp dụng Markov cho một hàm của X nếu hàm đó không âm và sự kiện cần xét được chuyển đúng theo hàm.

### 11.1. Mômen của độ lớn

Với \(r>0\), nếu \(\mathbb E[|X|^r]<\infty\), đặt \(Y=|X|^r\). Khi \(a>0\):

\[
\{|X|\ge a\}=\{Y\ge a^r\},
\]

nên:

\[
\boxed{P(|X|\ge a)\le\frac{\mathbb E[|X|^r]}{a^r}.}
\]

Đây là cận Markov áp dụng sau phép biến đổi. Nó dùng thêm thông tin mômen bậc r, không được suy ra từ riêng \(\mathbb E[X]\).

### 11.2. Dẫn đến bất đẳng thức Chebyshev

Nếu X có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\), áp dụng Markov cho \((X-\mu)^2\):

\[
\begin{aligned}
P(|X-\mu|\ge a)
&=P((X-\mu)^2\ge a^2)\\
&\le\frac{\mathbb E[(X-\mu)^2]}{a^2}\\
&=\frac{\sigma^2}{a^2}.
\end{aligned}
\]

X không cần không âm ở bước này, vì đại lượng được áp dụng Markov là bình phương không âm của độ lệch.

### 11.3. Dùng hàm mũ

Với \(s>0\) và \(\mathbb E[e^{sX}]<\infty\):

\[
\boxed{P(X\ge a)\le e^{-sa}\mathbb E[e^{sX}].}
\]

Chứng minh bằng việc hàm mũ tăng, nên \(X\ge a\) tương đương \(e^{sX}\ge e^{sa}\), rồi áp dụng Markov cho \(e^{sX}\). Đây là cơ sở của nhiều cận đuôi mạnh hơn khi có thể tính hoặc giới hạn kỳ vọng hàm mũ.

Không được thay \(\mathbb E[e^{sX}]\) bằng \(e^{s\mathbb E[X]}\) tùy ý. Kỳ vọng của hàm phi tuyến nói chung khác hàm của kỳ vọng.

## 12. Phiên bản có điều kiện và dữ liệu hữu hạn

Nếu A có xác suất dương, X không âm và kỳ vọng có điều kiện hữu hạn, áp dụng Markov trong mô hình đã biết A:

\[
\boxed{
P(X\ge a\mid A)\le\frac{\mathbb E[X\mid A]}a,
\qquad a>0.
}
\]

Cả xác suất và kỳ vọng phải thuộc cùng phạm vi điều kiện. Một kỳ vọng chung không tự thay thế cho kỳ vọng của một nhóm yêu cầu có đặc điểm riêng.

Với dữ liệu không âm \(x_1,\ldots,x_n\), có thể áp dụng lập luận tương tự cho phép chọn đều một vị trí dữ liệu. Số giá trị ít nhất bằng a thỏa:

\[
\#\{i:x_i\ge a\}\le\frac{\sum_i x_i}{a}.
\]

Ví dụ, 100 quan sát không âm có tổng bằng 1000 thì nhiều nhất 20 quan sát có thể đạt ít nhất 50.

Đây là một kết luận đúng về tập dữ liệu đã cho. Dùng trung bình mẫu như thể nó là kỳ vọng thật để dự đoán các quan sát tương lai cần thêm lập luận thống kê; Markov không tự xác nhận việc thay thế đó.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Áp dụng trực tiếp cho biến có giá trị âm | Kỳ vọng có thể bị triệt tiêu | Dùng đại lượng không âm phù hợp như \(|X|\) hoặc bình phương |
| Chọn ngưỡng bằng 0 hoặc âm trong công thức chia | Không thỏa điều kiện a dương | Kiểm tra ngưỡng trước khi dùng |
| Coi cận trên là xác suất chính xác | Markov chỉ dùng thông tin trung bình | Giữ dấu bất đẳng thức |
| Coi \(P(X\ge a)\) bằng \(P(X>a)\) | Có thể có khối tại a | Giữ đúng dấu ở biến cố |
| Thay \(\mathbb E[|X|]\) bằng \(|\mathbb E[X]|\) | Hai đại lượng khác nhau | Tính đúng mômen của độ lớn |
| Suy ra cận dưới dương từ kỳ vọng mà không có thông tin khác | Giá trị hiếm rất lớn có thể giữ trung bình | Nêu rõ thông tin bổ sung như giới hạn trên |
| Dùng trung bình dữ liệu như kỳ vọng thật không có căn cứ | Trộn mô hình với ước lượng | Phân biệt phạm vi của cận thực nghiệm và cận dự đoán |
| Coi kỳ vọng nhỏ là cận trường hợp xấu nhất | Vẫn có thể có những lượt rất dài | Viết xác suất vượt ngưỡng cụ thể |
| Nhân xác suất thất bại qua các lần chạy mà chưa có độc lập | Tăng bảo đảm có thể không đúng | Kiểm tra cơ chế ngẫu nhiên khi khởi động lại |

## 14. Bài tập tự kiểm tra

### Bài 1: Cận trực tiếp

Một chi phí không âm có kỳ vọng không quá 12. Giới hạn xác suất chi phí ít nhất bằng 60.

**Lời giải:**

\[
P(X\ge60)\le\frac{12}{60}=0.2.
\]

### Bài 2: Chọn ngưỡng

Một biến không âm có kỳ vọng không quá 5. Tìm một ngưỡng đủ để xác suất đạt ít nhất ngưỡng đó không vượt 0.01 theo Markov.

**Lời giải:** Chọn \(a=5/0.01=500\), khi đó \(P(X\ge500)\le0.01\).

### Bài 3: Cận đạt dấu bằng

Tạo một biến không âm có kỳ vọng 4 và \(P(X\ge20)=0.2\).

**Lời giải:** Cho X bằng 20 với xác suất 0.2 và bằng 0 với xác suất 0.8. Kỳ vọng bằng 4 và cận Markov đạt dấu bằng.

### Bài 4: Phát hiện dùng sai điều kiện

X nhận 10 và \(-10\) với xác suất bằng nhau. Một người viết \(P(X\ge10)\le\mathbb E[X]/10=0\). Sai ở đâu?

**Lời giải:** X không không âm. Xác suất thật bằng \(1/2\). Có thể áp dụng Markov cho \(|X|\), nhưng khi đó \(\mathbb E[|X|]=10\) và cận tại 10 là 1.

### Bài 5: Số lỗi

Số lỗi N là số nguyên không âm, có kỳ vọng không quá 0.3. Giới hạn xác suất có ít nhất một lỗi và ít nhất ba lỗi.

**Lời giải:**

\[
P(N\ge1)\le0.3,
\qquad P(N\ge3)\le0.1.
\]

### Bài 6: Khởi động lại

Mỗi lần chạy độc lập có xác suất không hoàn tất trong giới hạn thời gian đã chọn không quá \(1/2\). Cần bao nhiêu lần để xác suất tất cả đều không hoàn tất không quá \(1/32\)?

**Lời giải:** Năm lần đủ vì \((1/2)^5=1/32\). Điều kiện độc lập cần cho bước lấy lũy thừa này.

## 15. Các điểm cần ghi nhớ

Bất đẳng thức Markov dùng tính không âm và kỳ vọng để chặn xác suất đuôi: \(P(X\ge a)\le\mathbb E[X]/a\) với \(a>0\). Chứng minh đến từ việc mỗi kết quả vượt ngưỡng đóng góp ít nhất a vào X.

Cận có thể đạt được khi chỉ biết những thông tin đó, nhưng có thể rộng trong một mô hình cụ thể. Nó không cho một giới hạn chắc chắn cho từng kết quả, cũng không tự tạo một cận dưới hữu ích cho xác suất vượt ngưỡng.

Trong khoa học máy tính, Markov nối số lỗi hoặc chi phí kỳ vọng với xác suất của sự kiện lớn. Khi kết hợp với chỉ báo, biến đổi không âm hoặc khởi động lại độc lập, nó trở thành một bước nền tảng để xây dựng các bảo đảm xác suất mạnh hơn theo đúng giả định của bài toán.