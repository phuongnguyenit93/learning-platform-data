# Kỳ vọng trong trường hợp rời rạc và liên tục

Một thuật toán có thể chạy rất nhanh trong phần lớn lượt thực hiện nhưng đôi khi tốn chi phí lớn. Để mô tả chi phí trung bình theo một mô hình xác suất, ta không lấy trung bình đơn giản của các giá trị có thể xảy ra; cần tính đến xác suất của từng giá trị. Đại lượng thu được là **kỳ vọng**.

Trong trường hợp rời rạc, kỳ vọng là một tổng có trọng số. Khi biến có mật độ, tổng được thay bằng tích phân. Hai cách tính cùng diễn tả việc lấy trung bình theo phân bố xác suất, nhưng đều cần kiểm tra điều kiện tồn tại, đặc biệt khi đại lượng không bị chặn.

## 1. Ý nghĩa và ký hiệu của kỳ vọng

Kỳ vọng của biến ngẫu nhiên X được ký hiệu:

\[
\mathbb E[X]\quad\text{hoặc}\quad E[X].
\]

Đó là một đặc trưng của **phân bố** của X. Khi mô hình đã được xác định, kỳ vọng là một số cố định hoặc, trong một số trường hợp, một giá trị mở rộng như \(+\infty\).

Cần phân biệt:

- X là biến ngẫu nhiên trước khi thực hiện phép thử.
- x là một giá trị quan sát của X.
- \(\mathbb E[X]\) là trung bình theo phân bố của X.

Kỳ vọng không bắt buộc là một giá trị mà X có thể nhận. Nó cũng không phải giá trị có xác suất lớn nhất, một ngưỡng bảo đảm hay thời hạn hoàn tất cho mọi lần thực hiện.

### 1.1. Ví dụ chi phí có nhánh hiếm

Giả sử chi phí một lượt chạy C là:

\[
P(C=1)=0.99,\qquad P(C=1001)=0.01.
\]

Kỳ vọng là:

\[
\mathbb E[C]=1\cdot0.99+1001\cdot0.01=11.
\]

Một lượt chạy không có chi phí 11 trong mô hình này. Giá trị 11 kết hợp xác suất rất cao của nhánh rẻ với ảnh hưởng của nhánh hiếm nhưng đắt.

Chỉ nhìn giá trị thường gặp nhất, bằng 1, sẽ bỏ qua phần đóng góp 10.01 của nhánh đắt vào kỳ vọng. Ngược lại, kỳ vọng 11 cũng chưa mô tả đầy đủ mức rủi ro của những lượt chi phí 1001.

## 2. Kỳ vọng của biến ngẫu nhiên rời rạc

Cho X có tập giá trị hữu hạn hoặc đếm được S và PMF:

\[
p_X(x)=P(X=x).
\]

Nếu tổng có nghĩa theo điều kiện ở phần sau:

\[
\boxed{\mathbb E[X]=\sum_{x\in S}x\,p_X(x).}
\]

Mỗi giá trị x được nhân với xác suất của chính giá trị đó. Những giá trị không có khối xác suất không đóng góp.

### 2.1. Ví dụ bảng phân phối

Số tác vụ phải xử lý trong một lượt có phân phối:

| x | 0 | 1 | 3 |
|---|---:|---:|---:|
| \(p_X(x)\) | 0.2 | 0.5 | 0.3 |
| \(x p_X(x)\) | 0 | 0.5 | 0.9 |

Do đó:

\[
\mathbb E[X]=0+0.5+0.9=1.4.
\]

Không lấy \((0+1+3)/3\), vì ba giá trị không đồng khả năng. Cũng không lấy trung bình của hàng đóng góp bằng cách chia thêm cho 3; các xác suất đã là trọng số có tổng bằng 1.

Nếu X có đúng m giá trị đồng khả năng \(x_1,\ldots,x_m\), công thức mới rút gọn thành:

\[
\mathbb E[X]=\frac{x_1+\cdots+x_m}{m}.
\]

### 2.2. Tính từ kết quả sơ cấp

Nếu không gian mẫu hữu hạn, cũng có thể tính trực tiếp:

\[
\mathbb E[X]=\sum_{\omega\in\Omega}X(\omega)P(\{\omega\}).
\]

Các kết quả khác nhau có thể được X gán cùng một giá trị. Gom chúng theo giá trị X sẽ đưa biểu thức này về công thức qua PMF.

Ví dụ, tung hai đồng xu cân bằng, độc lập, và đếm số lần ngửa. Bốn kết quả có thứ tự đồng khả năng cho các giá trị \(2,1,1,0\). Kỳ vọng là:

\[
\frac{2+1+1+0}{4}=1.
\]

Qua PMF, ta cũng được \(0\cdot1/4+1\cdot1/2+2\cdot1/4=1\). Mẫu số 4 thuộc không gian kết quả đồng khả năng, không phải số giá trị phân biệt của X.

## 3. Kỳ vọng của biến có mật độ

Nếu X có mật độ \(f_X(x)\), kỳ vọng được tính bằng:

\[
\boxed{\mathbb E[X]=\int_{-\infty}^{\infty}x f_X(x)\,dx,}
\]

khi tích phân có nghĩa theo điều kiện tồn tại.

Mật độ đóng vai trò phân bố trọng số theo vị trí. Ta tích phân trên miền mật độ khác 0; các phần ngoài miền đó không đóng góp.

Không lấy \(P(X=x)\) làm trọng số trong một tổng các điểm của biến liên tục, vì mỗi điểm riêng lẻ thường có xác suất 0. Xác suất nằm trong các khoảng được biểu diễn bằng tích phân mật độ.

### 3.1. Ví dụ mật độ tăng trên đoạn đơn vị

Cho:

\[
f_X(x)=
\begin{cases}
2x,&0<x<1,\\
0,&\text{nơi khác}.
\end{cases}
\]

Mật độ hợp lệ vì không âm và:

\[
\int_0^1 2x\,dx=1.
\]

Kỳ vọng là:

\[
\mathbb E[X]=\int_0^1x\cdot2x\,dx
=2\int_0^1x^2\,dx=\frac23.
\]

Trung điểm của miền giá trị là \(1/2\), nhưng mật độ đặt nhiều trọng số hơn ở phía giá trị lớn nên kỳ vọng bằng \(2/3\).

### 3.2. Ví dụ phân phối đều liên tục

Nếu X đều trên \([a,b]\), với \(a<b\):

\[
f_X(x)=\frac1{b-a}\qquad(a<x<b).
\]

Do đó:

\[
\begin{aligned}
\mathbb E[X]
&=\frac1{b-a}\int_a^b x\,dx\\
&=\frac{b^2-a^2}{2(b-a)}\\
&=\frac{a+b}{2}.
\end{aligned}
\]

Trung điểm đúng trong mô hình đều này nhờ trọng số được phân bổ đều, không phải chỉ vì ta biết hai đầu mút.

### 3.3. Không phải mọi phân bố đều có một mật độ thông thường

Một mô hình có thể vừa chứa khối tại điểm vừa chứa phần liên tục. Ví dụ, X bằng 0 với xác suất 0.4; trong 0.6 phần xác suất còn lại, nó đều trên \((0,1)\). Khi đó:

\[
\mathbb E[X]=0\cdot0.4+0.6\int_0^1x\,dx=0.3.
\]

Không thể chỉ tích phân một mật độ trên trục thực rồi bỏ qua khối 0.4 tại điểm 0 để mô tả đầy đủ phân bố. Công thức tổng và tích phân là hai dạng cụ thể của phép lấy trung bình theo toàn bộ phân bố; cần chọn dạng phù hợp với mô hình.

## 4. Khi nào kỳ vọng hữu hạn hoặc không xác định?

Với biến bị chặn, mọi giá trị nằm trong một khoảng hữu hạn, kỳ vọng hữu hạn. Với biến không bị chặn, phải xem xét phần đuôi và sự hội tụ.

### 4.1. Biến không âm

Nếu \(X\ge0\), tổng hoặc tích phân định nghĩa kỳ vọng chỉ có các đóng góp không âm. Vì vậy, nó nhận một giá trị trong:

\[
[0,+\infty].
\]

Có hai khả năng:

- Tổng hoặc tích phân hữu hạn: kỳ vọng hữu hạn.
- Tổng hoặc tích phân phân kỳ lên vô hạn: \(\mathbb E[X]=+\infty\).

Không xuất hiện phép trừ vô hạn với vô hạn trong trường hợp này.

### 4.2. Biến có cả giá trị âm và dương

Đặt:

\[
X^+=\max(X,0),\qquad X^-=\max(-X,0).
\]

Khi đó:

\[
X=X^+-X^-,\qquad |X|=X^++X^-.
\]

Kỳ vọng hữu hạn được bảo đảm chính xác bởi điều kiện khả tích:

\[
\boxed{\mathbb E[|X|]<\infty.}
\]

Trong trường hợp rời rạc, điều kiện này là:

\[
\sum_{x\in S}|x|p_X(x)<\infty.
\]

Trong trường hợp có mật độ:

\[
\int_{-\infty}^{\infty}|x|f_X(x)\,dx<\infty.
\]

Nếu chỉ một trong hai kỳ vọng \(\mathbb E[X^+]\), \(\mathbb E[X^-]\) vô hạn, có thể định nghĩa kỳ vọng mở rộng bằng \(+\infty\) hoặc \(-\infty\). Nếu cả hai đều vô hạn, kỳ vọng **không xác định**; không được gán \(+\infty-\infty\) một giá trị số.

### 4.3. Không được triệt tiêu tùy ý hai phần vô hạn

Cho X nhận các giá trị \(\pm2^k\), với \(k=1,2,\ldots\), và:

\[
P(X=2^k)=P(X=-2^k)=2^{-(k+1)}.
\]

Tổng xác suất là \(\sum_{k=1}^{\infty}2^{-k}=1\). Mỗi giá trị dương đóng góp:

\[
2^k\cdot2^{-(k+1)}=\frac12
\]

vào phần kỳ vọng dương, nên \(\mathbb E[X^+]=+\infty\). Tương tự \(\mathbb E[X^-]=+\infty\).

Nếu ghép mỗi cặp đối xứng rồi viết đóng góp bằng 0, ta có thể tưởng kỳ vọng bằng 0. Nhưng đây là việc triệt tiêu hai phần vô hạn. Kỳ vọng của X trong mô hình này không xác định, dù phân bố đối xứng quanh 0.

Điều kiện hội tụ tuyệt đối trong kỳ vọng hữu hạn giúp tránh phụ thuộc vào cách sắp xếp hoặc gom các số hạng.

## 5. Hữu hạn gần như chắc chắn chưa bảo đảm kỳ vọng hữu hạn

Cho một biến nguyên dương N có PMF:

\[
P(N=k)=\frac1{k(k+1)},\qquad k=1,2,\ldots.
\]

Đây là PMF hợp lệ vì:

\[
\sum_{k=1}^{\infty}\frac1{k(k+1)}
=\sum_{k=1}^{\infty}\left(\frac1k-\frac1{k+1}\right)=1.
\]

Mọi kết quả đều là một số hữu hạn. Nhưng:

\[
\mathbb E[N]
=\sum_{k=1}^{\infty}k\frac1{k(k+1)}
=\sum_{k=1}^{\infty}\frac1{k+1}=+\infty.
\]

Nếu N biểu diễn số bước của một quy trình, ví dụ này cho thấy quy trình có thể kết thúc với xác suất 1 mà số bước kỳ vọng vẫn vô hạn. Xác suất của các lượt rất dài giảm chưa đủ nhanh để tổng chi phí trung bình hữu hạn.

Một kết luận về khả năng kết thúc và một kết luận về chi phí kỳ vọng là hai yêu cầu khác nhau trong phân tích thuật toán.

## 6. Kỳ vọng của một hàm: không luôn cần tìm phân phối mới

Nếu \(Y=g(X)\), ta có thể tính trực tiếp từ phân bố của X.

Với X rời rạc:

\[
\boxed{\mathbb E[g(X)]=\sum_{x\in S}g(x)p_X(x).}
\]

Với X có mật độ:

\[
\boxed{\mathbb E[g(X)]=\int_{-\infty}^{\infty}g(x)f_X(x)\,dx.}
\]

Các công thức áp dụng khi kỳ vọng có nghĩa; điều kiện hữu hạn tương ứng là tổng hoặc tích phân của \(|g(x)|\) theo phân bố hữu hạn. Nếu \(g\ge0\), kết quả có thể bằng \(+\infty\).

Không cần tìm PMF hoặc mật độ của Y trước rồi mới tính kỳ vọng. Nếu nhiều giá trị x tạo ra cùng một giá trị y, công thức trực tiếp đã tự cộng đúng đóng góp của chúng.

### 6.1. Chi phí phụ thuộc phi tuyến vào số tác vụ

Với bảng \(P(X=0)=0.2\), \(P(X=1)=0.5\), \(P(X=3)=0.3\), giả sử chi phí là:

\[
C=X^2+2.
\]

Ta có:

\[
\begin{aligned}
\mathbb E[C]
&=(0^2+2)\cdot0.2+(1^2+2)\cdot0.5
 +(3^2+2)\cdot0.3\\
&=0.4+1.5+3.3=5.2.
\end{aligned}
\]

Không thay X bằng kỳ vọng rồi tính:

\[
(\mathbb E[X])^2+2=1.4^2+2=3.96,
\]

vì nhìn chung:

\[
\boxed{\mathbb E[g(X)]\ne g(\mathbb E[X]).}
\]

Phép tính trung bình và phép biến đổi phi tuyến không tự hoán đổi cho nhau.

### 6.2. Một ví dụ liên tục

Với mật độ \(f_X(x)=2x\) trên \((0,1)\):

\[
\mathbb E[X^2]=\int_0^1x^2\cdot2x\,dx=\frac12,
\]

trong khi:

\[
(\mathbb E[X])^2=\left(\frac23\right)^2=\frac49.
\]

Hai đại lượng khác nhau. Hiệu của chúng chính là phương sai của X, bằng \(1/18\).

## 7. Những tính chất cơ bản của kỳ vọng hữu hạn

Giả sử X và Y khả tích, a, b là các hằng số thực.

### 7.1. Tuyến tính

\[
\boxed{\mathbb E[aX+bY]=a\mathbb E[X]+b\mathbb E[Y].}
\]

Đặc biệt:

\[
\mathbb E[aX+b]=a\mathbb E[X]+b,
\]

và với tổng hữu hạn:

\[
\mathbb E\left[\sum_{i=1}^{n}X_i\right]
=\sum_{i=1}^{n}\mathbb E[X_i].
\]

Không cần độc lập để cộng kỳ vọng. Các biến có thể cùng phụ thuộc vào một đầu vào hoặc một trạng thái hệ thống.

Điều này không kéo theo \(\mathbb E[XY]=\mathbb E[X]\mathbb E[Y]\) cho mọi X, Y. Công thức tích cần điều kiện bổ sung, chẳng hạn độc lập cùng điều kiện khả tích phù hợp.

### 7.2. Đơn điệu và các cận

Nếu \(X\le Y\) gần như chắc chắn thì:

\[
\boxed{\mathbb E[X]\le\mathbb E[Y].}
\]

Vì vậy, nếu \(a\le X\le b\) gần như chắc chắn, với a, b hữu hạn:

\[
a\le\mathbb E[X]\le b.
\]

Ta còn có:

\[
\boxed{|\mathbb E[X]|\le\mathbb E[|X|].}
\]

Các bất đẳng thức này giúp kiểm tra kết quả: kỳ vọng của một đại lượng luôn nằm giữa 0 và 10 không thể bằng 12.

### 7.3. Kỳ vọng không phát hiện mọi trường hợp xác suất 0

Nếu \(X\ge0\) và \(\mathbb E[X]=0\), thì X bằng 0 gần như chắc chắn. Nó vẫn có thể được định nghĩa khác 0 trên một tập kết quả xác suất 0 mà không thay đổi kỳ vọng.

Bởi vậy, những phát biểu về giá trị của biến ngẫu nhiên thường cần phân biệt “với mọi kết quả” với “gần như chắc chắn”, tức ngoại trừ một tập xác suất 0.

## 8. Biến chỉ báo và số sự kiện kỳ vọng

Với biến cố A, định nghĩa:

\[
\mathbf 1_A=
\begin{cases}
1,&A\text{ xảy ra},\\
0,&A\text{ không xảy ra}.
\end{cases}
\]

Từ công thức kỳ vọng rời rạc:

\[
\boxed{\mathbb E[\mathbf 1_A]=P(A).}
\]

Nếu \(N=\sum_{i=1}^{n}\mathbf 1_{A_i}\) đếm số sự kiện xảy ra, tính tuyến tính cho:

\[
\boxed{\mathbb E[N]=\sum_{i=1}^{n}P(A_i).}
\]

Ví dụ, 100 yêu cầu có xác suất thất bại riêng lẻ bằng 0.02. Số thất bại kỳ vọng là 2, dù các yêu cầu có thể phụ thuộc nhau. Muốn tính xác suất đúng hai yêu cầu thất bại, các xác suất riêng lẻ chưa đủ.

Đây là một cách phân tích số đếm mà không cần tìm toàn bộ PMF của N. Chọn đúng đại lượng cần tính có thể làm bài toán ngắn hơn nhiều.

## 9. Tính kỳ vọng qua xác suất đuôi

### 9.1. Biến đếm không âm

Nếu N chỉ nhận các số nguyên không âm:

\[
N=\sum_{k=1}^{\infty}\mathbf 1_{\{N\ge k\}}.
\]

Khi N bằng r, đúng r số hạng đầu bằng 1. Các tổng riêng tăng dần, nên tính hội tụ đơn điệu cho các biến không âm cho phép:

\[
\boxed{\mathbb E[N]=\sum_{k=1}^{\infty}P(N\ge k).}
\]

Đẳng thức đúng cả khi hai vế bằng \(+\infty\). Nếu N bị chặn trên bởi n, chỉ cần cộng đến n.

Ví dụ, N đếm số lần thử tới thành công đầu tiên trong các phép thử độc lập có cùng xác suất thành công p, với \(0<p\le1\). Ta có:

\[
P(N\ge k)=(1-p)^{k-1},
\]

nên:

\[
\mathbb E[N]=\sum_{k=1}^{\infty}(1-p)^{k-1}=\frac1p.
\]

### 9.2. Biến không âm nói chung

Với X không âm:

\[
\boxed{\mathbb E[X]=\int_0^\infty P(X>t)\,dt.}
\]

Lý do là đẳng thức theo từng kết quả:

\[
X=\int_0^\infty\mathbf 1_{\{X>t\}}\,dt,
\]

rồi hoán đổi hai phép lấy tích phân nhờ các số hạng không âm. Công thức không đòi hỏi X phải có mật độ và cũng đúng khi kỳ vọng vô hạn.

Nếu thời gian chờ T có phân phối mũ tốc độ r, với \(P(T>t)=e^{-rt}\), thì:

\[
\mathbb E[T]=\int_0^\infty e^{-rt}\,dt=\frac1r.
\]

Đây là một cách tính khác với việc tích phân \(t f_T(t)\). Công thức đuôi thường thuận tiện khi dễ mô tả xác suất còn phải chờ hơn là khối hoặc mật độ tại từng giá trị.

## 10. Ví dụ phân tích thuật toán: tìm kiếm tuyến tính

Một danh sách có n phần tử phân biệt và chắc chắn chứa mục tiêu. Giả sử vị trí của mục tiêu đều trên \(\{1,\ldots,n\}\). Tìm kiếm từ đầu và dừng khi gặp mục tiêu.

Gọi C là số phép so sánh. Khi mục tiêu ở vị trí k, thuật toán thực hiện k phép so sánh. Do đó:

\[
P(C=k)=\frac1n,\qquad k=1,\ldots,n.
\]

Tính trực tiếp:

\[
\begin{aligned}
\mathbb E[C]
&=\frac1n\sum_{k=1}^{n}k\\
&=\frac{n+1}{2}.
\end{aligned}
\]

Cũng có thể dùng xác suất đuôi:

\[
P(C\ge k)=\frac{n-k+1}{n},
\]

và:

\[
\mathbb E[C]
=\sum_{k=1}^{n}\frac{n-k+1}{n}
=\frac{n+1}{2}.
\]

Kết luận phụ thuộc giả định vị trí đều và mục tiêu có mặt. Nếu mục tiêu thường ở đầu hoặc có thể không xuất hiện, phải thay phân bố chi phí tương ứng.

### 10.1. Trung bình theo đầu vào và kỳ vọng theo lựa chọn nội bộ

Trong phân tích thuật toán, nguồn ngẫu nhiên có thể nằm ở:

- Đầu vào được lấy theo một phân bố đã cho.
- Những lựa chọn ngẫu nhiên của thuật toán, trong khi đầu vào được giữ cố định.
- Cả hai nguồn cùng xuất hiện.

Cùng tên “chi phí kỳ vọng” nhưng các mô hình này lấy trung bình trên những đối tượng khác nhau. Cần nêu rõ điều gì được giữ cố định, điều gì được coi là ngẫu nhiên.

Một chi phí kỳ vọng theo mô hình không thay thế cận trường hợp xấu nhất. Trong ví dụ tìm kiếm, kỳ vọng là \((n+1)/2\) còn số so sánh lớn nhất là n.

## 11. Kỳ vọng mô hình và trung bình dữ liệu quan sát

Cho N quan sát \(x_1,\ldots,x_N\), trung bình thực nghiệm là:

\[
\bar x=\frac1N\sum_{i=1}^{N}x_i.
\]

Đây là một con số tính từ dữ liệu đã thu thập. Kỳ vọng \(\mathbb E[X]\) được tính từ phân bố mô hình, có thể chưa biết trong thực tế.

Nếu chọn đều một trong N vị trí dữ liệu rồi trả về giá trị tại vị trí đó, kỳ vọng của phép chọn này đúng bằng \(\bar x\). Nhưng đó là một mô hình trên tập dữ liệu hiện có, không tự chứng minh \(\bar x\) bằng kỳ vọng của quá trình tạo dữ liệu.

Các định luật số lớn giải thích sự hội tụ của trung bình quan sát về kỳ vọng dưới những điều kiện thích hợp. Không nên hiểu định nghĩa kỳ vọng như một lời bảo đảm rằng mọi chuỗi quan sát hữu hạn đều có trung bình đúng bằng nó.

Sự phụ thuộc giữa các lượt hoặc phần đuôi quá lớn có thể ảnh hưởng đến những kết luận hội tụ và sai số. Vì vậy, cần giữ riêng ba bước: định nghĩa mô hình, tính kỳ vọng trong mô hình và ước lượng kỳ vọng từ dữ liệu.

## 12. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Lấy trung bình không trọng số của các giá trị | Bỏ qua xác suất khác nhau | Nhân từng giá trị với xác suất tương ứng |
| Dùng \(P(X=x)\) làm mật độ liên tục | Điểm riêng lẻ có xác suất 0 | Dùng tích phân theo mật độ khi có mật độ |
| Coi kỳ vọng phải là kết quả quan sát được | Trung bình có thể nằm giữa các giá trị | Phân biệt giá trị của biến với đặc trưng phân bố |
| Viết \(\mathbb E[g(X)]=g(\mathbb E[X])\) tùy ý | Phép biến đổi phi tuyến không giữ trung bình | Tính kỳ vọng của chính hàm chi phí |
| Triệt tiêu phần dương và âm vô hạn | Phép trừ vô hạn với vô hạn không xác định | Kiểm tra \(\mathbb E[|X|]\) hoặc hai phần riêng |
| Coi kết thúc gần như chắc chắn là kỳ vọng hữu hạn | Các lượt rất dài có thể làm tổng phân kỳ | Phân tích xác suất đuôi hoặc tổng chi phí |
| Yêu cầu độc lập để cộng kỳ vọng | Tuyến tính không cần độc lập | Giữ điều kiện khả tích, cộng từng kỳ vọng |
| Coi chi phí kỳ vọng là thời hạn bảo đảm | Kỳ vọng không mô tả đầy đủ phần đuôi | Bổ sung xác suất vượt ngưỡng khi cần |
| Bỏ khối điểm trong mô hình hỗn hợp | Mất một phần phân bố | Cộng đầy đủ phần rời rạc và phần liên tục |

## 13. Bài tập tự kiểm tra

### Bài 1: Tổng có trọng số

X nhận 1, 2, 5 với xác suất lần lượt là 0.2, 0.5, 0.3. Tính \(\mathbb E[X]\) và \(\mathbb E[X^2]\).

**Lời giải:**

\[
\mathbb E[X]=1\cdot0.2+2\cdot0.5+5\cdot0.3=2.7,
\]

\[
\mathbb E[X^2]=1\cdot0.2+4\cdot0.5+25\cdot0.3=9.7.
\]

Không thay \(\mathbb E[X^2]\) bằng \(2.7^2\).

### Bài 2: Tích phân kỳ vọng

X đều trên \([2,6]\). Tính kỳ vọng và kỳ vọng chi phí \(C=3X+1\).

**Lời giải:** \(\mathbb E[X]=(2+6)/2=4\). Theo tuyến tính:

\[
\mathbb E[C]=3\cdot4+1=13.
\]

### Bài 3: Mật độ khác đều

X có mật độ \(3x^2\) trên \((0,1)\), bằng 0 nơi khác. Tính \(\mathbb E[X]\).

**Lời giải:** Mật độ có tích phân bằng 1. Kỳ vọng là:

\[
\mathbb E[X]=\int_0^1x\cdot3x^2\,dx=\frac34.
\]

### Bài 4: Cộng các kỳ vọng phụ thuộc

Gọi \(I_1,\ldots,I_{10}\) là chỉ báo lỗi của mười phép kiểm tra. Mỗi phép kiểm tra lỗi với xác suất 0.1, nhưng chúng có thể phụ thuộc. Tính số lỗi kỳ vọng.

**Lời giải:**

\[
\mathbb E\left[\sum_{i=1}^{10}I_i\right]
=\sum_{i=1}^{10}P(I_i=1)=1.
\]

Chưa đủ thông tin để tính xác suất đúng một lỗi.

### Bài 5: Tính qua xác suất đuôi

N là số nguyên không âm, với \(P(N\ge1)=0.8\), \(P(N\ge2)=0.5\), \(P(N\ge3)=0.2\), và \(P(N\ge4)=0\). Tính kỳ vọng.

**Lời giải:**

\[
\mathbb E[N]=0.8+0.5+0.2=1.5.
\]

### Bài 6: Điều kiện tồn tại

Một biến không âm nhận các giá trị hữu hạn với xác suất 1, nhưng tổng \(\sum_x xP(X=x)\) phân kỳ lên vô hạn. Có thể kết luận kỳ vọng hữu hạn vì mọi quan sát đều hữu hạn không?

**Lời giải:** Không. Kỳ vọng bằng \(+\infty\). Tính hữu hạn gần như chắc chắn của X không bảo đảm sự hội tụ của tổng trung bình có trọng số.

## 14. Các điểm cần ghi nhớ

Kỳ vọng là trung bình theo phân bố xác suất: tổng \(x p_X(x)\) trong trường hợp rời rạc và tích phân \(x f_X(x)\) khi có mật độ. Các trọng số xác suất quyết định kết quả; chỉ biết tập giá trị hoặc hai đầu mút chưa đủ.

Điều kiện \(\mathbb E[|X|]<\infty\) bảo đảm kỳ vọng hữu hạn. Biến không âm có thể có kỳ vọng vô hạn; biến có cả hai phần dương và âm vô hạn thì không có kỳ vọng xác định theo phép trừ thông thường.

Tính tuyến tính, biến chỉ báo và công thức tổng hoặc tích phân xác suất đuôi cung cấp nhiều cách tính mà không cần tìm toàn bộ phân bố mới. Khi phân tích thuật toán, phải nói rõ nguồn ngẫu nhiên, đại lượng chi phí và phần đuôi của mô hình để diễn giải đúng giá trị kỳ vọng.