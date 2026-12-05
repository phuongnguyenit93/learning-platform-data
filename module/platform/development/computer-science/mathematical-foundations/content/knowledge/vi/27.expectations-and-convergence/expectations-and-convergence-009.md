# Bất đẳng thức Markov và giới hạn từ kỳ vọng

Kỳ vọng mô tả giá trị trung bình của một biến ngẫu nhiên, nhưng đôi khi ta cần biết xác suất biến đó vượt một ngưỡng lớn. Ví dụ: xác suất thời gian xử lý vượt 1 giây, xác suất số lỗi trong một lô yêu cầu đạt ít nhất 10, hoặc xác suất độ dài hàng đợi vượt giới hạn vận hành.

**Bất đẳng thức Markov** cho phép chuyển kỳ vọng của một biến ngẫu nhiên không âm thành một cận trên cho xác suất nó đạt hoặc vượt một ngưỡng dương. Công cụ này không cần biết toàn bộ phân phối và không yêu cầu các phép thử độc lập. Từ Markov, ta có thể suy ra các cận theo mômen cao hơn, bất đẳng thức Chebyshev và các kết quả hội tụ theo xác suất.

## 1. Bài toán cần một cận xác suất

### 1.1. Kỳ vọng không mô tả toàn bộ phân phối

Với biến ngẫu nhiên \(X\) có kỳ vọng hữu hạn, \(E[X]\) là trung bình có trọng số theo xác suất. Hai biến ngẫu nhiên có thể có cùng kỳ vọng nhưng phân phối rất khác nhau.

Ví dụ:

- Hệ thống A luôn mất 100 ms để xử lý.
- Hệ thống B mất 0 ms với xác suất 0,9 và 1.000 ms với xác suất 0,1.

Cả hai đều có kỳ vọng 100 ms, nhưng khả năng gặp một lần xử lý rất chậm khác nhau rõ rệt.

Do đó, chỉ biết kỳ vọng không đủ để xác định chính xác xác suất vượt ngưỡng. Tuy vậy, ta vẫn có thể tìm một cận trên an toàn.

### 1.2. Câu hỏi dạng đuôi phân phối

Với ngưỡng \(a>0\), ta thường muốn chặn:

\[
P(X\geq a).
\]

Đây là xác suất phần đuôi của phân phối nằm từ a trở lên. Nếu X biểu diễn thời gian, chi phí hoặc số lỗi, xác suất này đo rủi ro vượt ngưỡng.

### 1.3. Giả thiết về miền giá trị

Bất đẳng thức Markov cơ bản yêu cầu:

\[
X\geq0\quad\text{gần như chắc chắn}.
\]

Điều đó có nghĩa xác suất X nhận giá trị âm bằng 0. Ta cũng cần \(E[X]\) hữu hạn và ngưỡng \(a\) dương.

Các đại lượng như thời gian, số lỗi, lượng công việc, số yêu cầu đang chờ và chi phí không âm thường phù hợp trực tiếp.

Nếu biến có thể âm, không được áp dụng Markov trực tiếp cho X. Ta có thể dùng \(|X|\), \(X^+=\max(X,0)\), hoặc một hàm không âm thích hợp tùy câu hỏi.

## 2. Phát biểu bất đẳng thức Markov

### 2.1. Công thức

Cho biến ngẫu nhiên \(X\) thỏa:

\[
X\geq0,\qquad E[X]<\infty.
\]

Với mọi \(a>0\):

\[
\boxed{
P(X\geq a)\leq\frac{E[X]}{a}.
}
\]

Vì xác suất không thể lớn hơn 1, có thể viết cận hữu ích hơn:

\[
\boxed{
P(X\geq a)\leq
\min\left(1,\frac{E[X]}{a}\right).
}
\]

### 2.2. Diễn giải

Nếu kỳ vọng nhỏ so với ngưỡng a, biến khó có thể thường xuyên nhận giá trị lớn hơn hoặc bằng a. Cụ thể, khi \(E[X]=10\) và \(a=100\):

\[
P(X\geq100)\leq0.1.
\]

Ta chỉ kết luận xác suất không vượt quá 10%; không thể kết luận xác suất đúng bằng 10% hoặc bằng 0.

### 2.3. Dạng với bất đẳng thức nghiêm

Ta cũng có:

\[
P(X>a)\leq\frac{E[X]}{a}
\]

với cùng các giả thiết. Sự khác nhau giữa \(X\geq a\) và \(X>a\) có thể quan trọng khi X có xác suất tập trung tại đúng ngưỡng a. Công thức chuẩn thường được phát biểu với \(X\geq a\).

## 3. Chứng minh bất đẳng thức Markov

### 3.1. So sánh theo từng kết quả

Xét biến chỉ báo của sự kiện \(X\geq a\):

\[
I_{\{X\geq a\}}=
\begin{cases}
1,&X\geq a,\\
0,&X<a.
\end{cases}
\]

Vì \(X\) không âm:

- Nếu \(X\geq a\), ta có \(X\geq a\cdot1\).
- Nếu \(X<a\), vế phải \(a\cdot0=0\), còn \(X\geq0\).

Do đó, với mọi kết quả:

\[
\boxed{X\geq aI_{\{X\geq a\}}.}
\]

### 3.2. Lấy kỳ vọng

Tính đơn điệu của kỳ vọng cho:

\[
E[X]\geq aE[I_{\{X\geq a\}}].
\]

Kỳ vọng của biến chỉ báo bằng xác suất sự kiện:

\[
E[I_{\{X\geq a\}}]=P(X\geq a).
\]

Suy ra:

\[
E[X]\geq aP(X\geq a).
\]

Chia hai vế cho \(a>0\):

\[
\boxed{P(X\geq a)\leq\frac{E[X]}{a}.}
\]

### 3.3. Ý tưởng cốt lõi

Trên sự kiện X đạt ngưỡng a, X đóng góp ít nhất a vào giá trị của nó. Nếu sự kiện này xảy ra quá thường xuyên, trung bình của X phải đủ lớn. Markov đảo lập luận đó để giới hạn tần suất xảy ra của sự kiện.

## 4. Độ chặt của cận Markov

### 4.1. Trường hợp đạt dấu bằng

Giả sử \(0\leq\mu\leq a\). Xét biến ngẫu nhiên:

\[
X=
\begin{cases}
a,&\text{với xác suất }\mu/a,\\
0,&\text{với xác suất }1-\mu/a.
\end{cases}
\]

Khi đó:

\[
E[X]=a\cdot\frac{\mu}{a}=\mu
\]

và:

\[
P(X\geq a)=\frac{\mu}{a}
=\frac{E[X]}{a}.
\]

Vì vậy, với thông tin chỉ biết X không âm và kỳ vọng bằng \(\mu\), cận Markov là sắc: không thể thay bằng một cận nhỏ hơn luôn đúng cho mọi phân phối.

### 4.2. Khi cận lớn hơn 1

Nếu \(E[X]\geq a\), biểu thức \(E[X]/a\) ít nhất bằng 1 và không cung cấp thông tin tốt hơn xác suất tối đa 1. Khi đó cận thực tế là:

\[
P(X\geq a)\leq1.
\]

Markov hữu ích nhất khi ngưỡng lớn hơn kỳ vọng.

### 4.3. Cận không phải dự báo chính xác

Nếu Markov cho:

\[
P(X\geq a)\leq0.2,
\]

thì xác suất thật có thể là 0, 0.01, 0.1 hoặc 0.2. Muốn tính chính xác cần thêm thông tin về phân phối, hoặc ít nhất thêm mômen và giả thiết cấu trúc.

## 5. Chọn ngưỡng từ mức rủi ro mong muốn

### 5.1. Đảo công thức

Giả sử muốn xác suất vượt ngưỡng không quá \(\varepsilon\), với \(0<\varepsilon<1\). Từ:

\[
P(X\geq a)\leq\frac{E[X]}{a},
\]

ta chọn:

\[
\boxed{
a=\frac{E[X]}{\varepsilon}.
}
\]

Khi đó:

\[
P\left(X\geq\frac{E[X]}{\varepsilon}\right)
\leq\varepsilon.
\]

Đây là cách chuyển một mục tiêu xác suất thành ngưỡng định lượng.

### 5.2. Ví dụ

Một tác vụ có thời gian xử lý không âm với kỳ vọng 40 ms. Muốn có cận xác suất vượt ngưỡng không quá 5%, chọn:

\[
a=\frac{40}{0.05}=800\text{ ms}.
\]

Markov cho:

\[
P(X\geq800\text{ ms})\leq0.05.
\]

Kết luận: xác suất thời gian xử lý đạt ít nhất 800 ms không quá 5% theo mô hình và kỳ vọng đã cho.

### 5.3. Trường hợp kỳ vọng bằng 0

Nếu \(X\geq0\) và \(E[X]=0\), thì:

\[
X=0\quad\text{gần như chắc chắn}.
\]

Vì một biến không âm có kỳ vọng bằng 0 không thể nhận giá trị dương với xác suất dương. Khi đó với mọi \(a>0\):

\[
P(X\geq a)=0.
\]

## 6. Ứng dụng cho số lượng sự kiện

### 6.1. Tổng các biến chỉ báo

Cho \(A_1,\ldots,A_n\) là các sự kiện và:

\[
N=\sum_{i=1}^{n}I_{A_i}
\]

là số sự kiện xảy ra. N luôn không âm và:

\[
E[N]=\sum_{i=1}^{n}P(A_i).
\]

Áp dụng Markov, với số nguyên \(k\geq1\):

\[
\boxed{
P(N\geq k)
\leq\frac{\sum_{i=1}^{n}P(A_i)}{k}.
}
\]

### 6.2. Không cần các sự kiện độc lập

Tính kỳ vọng tổng các biến chỉ báo không yêu cầu độc lập. Vì vậy cận trên vẫn đúng khi các sự kiện có thể phụ thuộc.

Đây là lợi thế lớn khi các lỗi, sự cố hoặc sự kiện hiếm có quan hệ với nhau nhưng ta chỉ biết xác suất riêng của từng sự kiện.

### 6.3. Liên hệ với bất đẳng thức hợp

Sự kiện có ít nhất một \(A_i\) xảy ra tương đương \(N\geq1\). Do đó:

\[
\begin{aligned}
P\left(\bigcup_{i=1}^{n}A_i\right)
&=P(N\geq1)\\
&\leq E[N]\\
&=\sum_{i=1}^{n}P(A_i).
\end{aligned}
\]

Ta thu được bất đẳng thức hợp (union bound). Như vậy, union bound là trường hợp Markov áp dụng cho số sự kiện xảy ra tại ngưỡng 1.

### 6.4. Ví dụ: số lỗi trong một lô yêu cầu

Một lô có 200 yêu cầu. Xác suất yêu cầu thứ i bị lỗi là \(p_i\). Giả sử:

\[
\sum_{i=1}^{200}p_i=2.5.
\]

Gọi N là số yêu cầu bị lỗi. Khi đó:

\[
E[N]=2.5.
\]

Xác suất có ít nhất 10 lỗi:

\[
\boxed{
P(N\geq10)\leq\frac{2.5}{10}=0.25.
}
\]

Kết luận này không cần giả định lỗi của 200 yêu cầu độc lập.

## 7. Ví dụ trong hệ thống máy tính

### 7.1. Thời gian xử lý

Gọi T là thời gian xử lý một yêu cầu, đơn vị mili giây. Giả sử:

\[
T\geq0,\qquad E[T]=75.
\]

Với ngưỡng 500 ms:

\[
P(T\geq500)\leq\frac{75}{500}=0.15.
\]

Markov cho cận 15% đối với xác suất thời gian xử lý ít nhất 500 ms.

### 7.2. Độ dài hàng đợi

Gọi Q là số yêu cầu trong hàng đợi tại một thời điểm. Nếu:

\[
E[Q]=6,
\]

thì:

\[
P(Q\geq30)\leq\frac6{30}=0.2.
\]

Vì Q là số nguyên không âm, sự kiện \(Q\geq30\) có nghĩa hàng đợi có ít nhất 30 yêu cầu.

### 7.3. Số lần vi phạm kiểm thử

Một lần chạy kiểm thử có N là số ràng buộc bị vi phạm. Nếu kỳ vọng số vi phạm là 0,4:

\[
P(N\geq5)\leq\frac{0.4}{5}=0.08.
\]

Cận này có thể dùng để đặt giới hạn rủi ro ban đầu. Để có cận chặt hơn, cần thêm thông tin về phân phối hoặc cấu trúc phụ thuộc giữa các vi phạm.

### 7.4. Chi phí tài nguyên

Gọi M là lượng bộ nhớ phụ được một tác vụ sử dụng, với \(E[M]=120\) MB. Khi đó:

\[
P(M\geq600\text{ MB})\leq0.2.
\]

Kết quả chỉ có ý nghĩa nếu M thực sự không âm và kỳ vọng được tính trên đúng phân phối tải đang quan tâm.

## 8. Markov tổng quát qua hàm không âm

### 8.1. Ý tưởng biến đổi

Markov không chỉ áp dụng cho X. Nếu \(g(X)\geq0\), ta có thể áp dụng cho biến \(g(X)\):

\[
P(g(X)\geq b)\leq\frac{E[g(X)]}{b},
\qquad b>0.
\]

Kỹ thuật này hữu ích khi một sự kiện về X kéo theo một đại lượng không âm lớn.

### 8.2. Mômen bậc r

Với \(X\geq0\), \(a>0\), \(r>0\) và \(E[X^r]<\infty\), trên sự kiện \(X\geq a\) ta có:

\[
X^r\geq a^r.
\]

Áp dụng Markov cho \(X^r\):

\[
\boxed{
P(X\geq a)\leq\frac{E[X^r]}{a^r}.
}
\]

Đây là cận theo mômen bậc r.

### 8.3. Biến có thể âm

Với biến ngẫu nhiên Y có thể nhận giá trị âm:

\[
|Y|\geq0.
\]

Do đó:

\[
\boxed{
P(|Y|\geq a)\leq\frac{E[|Y|]}{a}.
}
\]

Tổng quát:

\[
P(|Y|\geq a)\leq\frac{E[|Y|^r]}{a^r}.
\]

Không áp dụng trực tiếp Markov cho Y nếu Y có thể âm, vì giá trị âm có thể làm giảm kỳ vọng dù phần đuôi dương rất lớn.

### 8.4. Chọn hàm phù hợp

Mục tiêu là tìm một hàm không âm có giá trị lớn khi sự kiện cần chặn xảy ra. Một số lựa chọn:

- \(g(X)=X\) để chặn đuôi của biến không âm.
- \(g(X)=X^2\) để chặn độ lệch tuyệt đối.
- \(g(X)=e^{tX}\) với \(t>0\) để tạo cận mũ.

Hàm càng phản ánh tốt sự kiện cần chặn thì cận có thể càng hữu ích, nhưng kỳ vọng của hàm đó cũng phải tính hoặc ước lượng được.

## 9. Suy ra bất đẳng thức Chebyshev

### 9.1. Bài toán độ lệch khỏi kỳ vọng

Cho X có kỳ vọng:

\[
\mu=E[X]
\]

và phương sai hữu hạn:

\[
\sigma^2=\operatorname{Var}(X).
\]

Ta muốn chặn xác suất X lệch khỏi trung bình ít nhất một lượng \(\varepsilon>0\):

\[
P(|X-\mu|\geq\varepsilon).
\]

### 9.2. Áp dụng Markov cho bình phương độ lệch

Biến:

\[
Z=(X-\mu)^2
\]

không âm và:

\[
E[Z]=\operatorname{Var}(X)=\sigma^2.
\]

Sự kiện:

\[
|X-\mu|\geq\varepsilon
\]

tương đương:

\[
Z\geq\varepsilon^2.
\]

Áp dụng Markov:

\[
\begin{aligned}
P(|X-\mu|\geq\varepsilon)
&=P((X-\mu)^2\geq\varepsilon^2)\\
&\leq\frac{E[(X-\mu)^2]}{\varepsilon^2}\\
&=\frac{\sigma^2}{\varepsilon^2}.
\end{aligned}
\]

Do đó:

\[
\boxed{
P(|X-\mu|\geq\varepsilon)
\leq\frac{\operatorname{Var}(X)}{\varepsilon^2}.
}
\]

Đây là bất đẳng thức Chebyshev.

### 9.3. Diễn giải

Chebyshev dùng phương sai để chặn xác suất lệch xa trung bình. Phương sai càng nhỏ so với bình phương ngưỡng, cận càng tốt.

Ví dụ, nếu độ lệch chuẩn là 3 và muốn chặn xác suất lệch ít nhất 10 đơn vị:

\[
P(|X-\mu|\geq10)
\leq\frac{3^2}{10^2}=0.09.
\]

Vậy xác suất lệch ít nhất 10 không quá 9%.

### 9.4. Cận xác suất nằm gần trung bình

Lấy biến cố đối:

\[
\boxed{
P(|X-\mu|<\varepsilon)
\geq1-\frac{\sigma^2}{\varepsilon^2}.
}
\]

Nếu vế phải âm, ta chỉ thu được cận tầm thường bằng 0. Có thể viết:

\[
P(|X-\mu|<\varepsilon)
\geq\max\left(0,1-\frac{\sigma^2}{\varepsilon^2}\right).
\]

## 10. Cận một phía Cantelli

### 10.1. Khi chỉ quan tâm đuôi trên

Chebyshev chặn cả hai phía:

\[
P(|X-\mu|\geq a).
\]

Nếu chỉ quan tâm X lớn hơn trung bình ít nhất a, ta có thể dùng bất đẳng thức Cantelli:

\[
\boxed{
P(X-\mu\geq a)
\leq\frac{\sigma^2}{\sigma^2+a^2},
\qquad a>0.
}
\]

Đây là cận một phía, thường tốt hơn cận Chebyshev tương ứng \(\sigma^2/a^2\).

### 10.2. Suy ra từ Markov

Đặt \(Y=X-\mu\), nên \(E[Y]=0\) và \(E[Y^2]=\sigma^2\). Với mọi \(c\geq0\), nếu \(Y\geq a\) thì:

\[
(Y+c)^2\geq(a+c)^2.
\]

Do đó:

\[
P(Y\geq a)
\leq\frac{E[(Y+c)^2]}{(a+c)^2}.
\]

Khai triển kỳ vọng:

\[
E[(Y+c)^2]
=E[Y^2]+2cE[Y]+c^2
=\sigma^2+c^2.
\]

Suy ra:

\[
P(Y\geq a)
\leq\frac{\sigma^2+c^2}{(a+c)^2}.
\]

Chọn \(c=\sigma^2/a\), ta thu được:

\[
P(Y\geq a)
\leq\frac{\sigma^2}{\sigma^2+a^2}.
\]

Thay \(Y=X-\mu\) cho công thức Cantelli.

### 10.3. Khi nào dùng cận nào?

- Chỉ biết kỳ vọng và X không âm: dùng Markov.
- Biết kỳ vọng và phương sai, cần chặn độ lệch hai phía: dùng Chebyshev.
- Biết phương sai, chỉ quan tâm đuôi trên hoặc dưới: cân nhắc Cantelli.
- Có mômen mũ hoặc cấu trúc độc lập: có thể dùng các cận mũ như Chernoff để có kết quả chặt hơn.

## 11. Cận mũ Chernoff từ Markov

### 11.1. Biến đổi mũ

Với \(t>0\), hàm mũ tăng nên:

\[
X\geq a
\Longleftrightarrow
e^{tX}\geq e^{ta}.
\]

Áp dụng Markov cho biến không âm \(e^{tX}\):

\[
\boxed{
P(X\geq a)
\leq e^{-ta}E[e^{tX}].
}
\]

Công thức này đúng khi kỳ vọng mũ tồn tại hữu hạn.

### 11.2. Tối ưu tham số

Mỗi \(t>0\) cho một cận. Ta có thể chọn t để làm:

\[
e^{-ta}E[e^{tX}]
\]

nhỏ nhất. Việc tối ưu thường dùng hàm sinh mômen:

\[
M_X(t)=E[e^{tX}].
\]

Nếu biết cấu trúc phân phối hoặc các biến thành phần độc lập, ta có thể tính hoặc chặn \(M_X(t)\) rồi tối ưu.

### 11.3. So sánh với Markov cơ bản

Markov cơ bản chỉ dùng \(E[X]\). Cận Chernoff dùng kỳ vọng của hàm mũ, tức thông tin mạnh hơn về đuôi phân phối. Đổi lại, cần giả thiết hoặc tính toán bổ sung.

Không thể tự động khẳng định cận Chernoff luôn cho kết quả tốt hơn nếu không chọn được t và không có cận hữu ích cho hàm sinh mômen.

## 12. Markov và hội tụ theo xác suất

### 12.1. Định nghĩa hội tụ theo xác suất

Một dãy biến ngẫu nhiên \(X_n\) hội tụ theo xác suất đến X nếu với mọi \(\varepsilon>0\):

\[
\boxed{
P(|X_n-X|\geq\varepsilon)\longrightarrow0
\quad\text{khi }n\to\infty.
}
\]

Ý nghĩa: xác suất sai lệch ít nhất một lượng cố định \(\varepsilon\) tiến về 0.

### 12.2. Kỳ vọng sai số tuyệt đối tiến về 0

Giả sử:

\[
E[|X_n-X|]\longrightarrow0.
\]

Vì \(|X_n-X|\) không âm, áp dụng Markov:

\[
\begin{aligned}
P(|X_n-X|\geq\varepsilon)
&\leq\frac{E[|X_n-X|]}{\varepsilon}\\
&\longrightarrow0.
\end{aligned}
\]

Vậy:

\[
\boxed{
E[|X_n-X|]\to0
\quad\Longrightarrow\quad
X_n\to X\text{ theo xác suất}.
}
\]

### 12.3. Kỳ vọng bình phương sai số tiến về 0

Nếu:

\[
E[(X_n-X)^2]\longrightarrow0,
\]

áp dụng Markov cho \((X_n-X)^2\):

\[
\begin{aligned}
P(|X_n-X|\geq\varepsilon)
&=P((X_n-X)^2\geq\varepsilon^2)\\
&\leq\frac{E[(X_n-X)^2]}{\varepsilon^2}\\
&\longrightarrow0.
\end{aligned}
\]

Do đó hội tụ bình phương trung bình (mean-square convergence) kéo theo hội tụ theo xác suất.

### 12.4. Chiều ngược lại không tự động đúng

Hội tụ theo xác suất không tự động kéo theo kỳ vọng sai số tuyệt đối tiến về 0 nếu không có thêm điều kiện kiểm soát phần đuôi. Một lượng xác suất rất nhỏ có thể gắn với giá trị sai số rất lớn và vẫn làm kỳ vọng không nhỏ.

Muốn suy ra hội tụ trong kỳ vọng từ hội tụ theo xác suất, thường cần thêm điều kiện như tính khả tích đều hoặc một giả thiết chặn thích hợp.

## 13. Ví dụ hội tụ của một dãy biến ngẫu nhiên

### 13.1. Dãy sai số không âm

Giả sử \(X_n\geq0\) và:

\[
E[X_n]=\frac{3}{n}.
\]

Với mọi \(\varepsilon>0\), Markov cho:

\[
P(X_n\geq\varepsilon)
\leq\frac{3}{n\varepsilon}.
\]

Khi \(n\to\infty\):

\[
\frac{3}{n\varepsilon}\to0.
\]

Vì vậy \(X_n\to0\) theo xác suất.

### 13.2. Ước lượng sai số của thuật toán

Giả sử thuật toán sinh ước lượng \(\widehat{\theta}_n\) cho tham số \(\theta\), và ta chứng minh:

\[
E[|\widehat{\theta}_n-\theta|]\leq\frac{C}{n}
\]

với hằng số \(C>0\). Khi đó:

\[
P(|\widehat{\theta}_n-\theta|\geq\varepsilon)
\leq\frac{C}{n\varepsilon}\to0.
\]

Ước lượng hội tụ theo xác suất đến \(\theta\). Kết quả không cho biết tốc độ hội tụ gần như chắc chắn, nhưng đủ để chứng minh xác suất sai số vượt một ngưỡng cố định tiến về 0.

### 13.3. Vì sao chỉ biết kỳ vọng có thể chưa đủ?

Nếu \(X_n\) có thể âm, điều kiện:

\[
E[X_n]\to0
\]

không đảm bảo \(X_n\to0\) theo xác suất. Ví dụ, X luôn bằng 1 hoặc -1 với xác suất bằng nhau, nên kỳ vọng bằng 0 nhưng độ lớn luôn bằng 1.

Ta cần một đại lượng không âm như \(E[|X_n|]\), \(E[X_n^2]\), hoặc giả thiết \(X_n\geq0\) khi dùng trực tiếp Markov.

## 14. So sánh các cận thường gặp

| Cận | Thông tin cần biết | Kết quả tiêu biểu |
|---|---|---|
| Markov | \(X\geq0\), kỳ vọng hữu hạn | \(P(X\geq a)\leq E[X]/a\) |
| Markov theo mômen | \(X\geq0\), mômen bậc r hữu hạn | \(P(X\geq a)\leq E[X^r]/a^r\) |
| Chebyshev | Kỳ vọng và phương sai hữu hạn | \(P(|X-\mu|\geq a)\leq\sigma^2/a^2\) |
| Cantelli | Kỳ vọng và phương sai hữu hạn | \(P(X-\mu\geq a)\leq\sigma^2/(\sigma^2+a^2)\) |
| Chernoff | Kỳ vọng mũ hữu hạn với một \(t>0\) | \(P(X\geq a)\leq e^{-ta}E[e^{tX}]\) |

Các cận dùng lượng thông tin khác nhau. Không nên so sánh chỉ bằng hình thức công thức; phải kiểm tra giả thiết và xem cận nào thực sự tính được từ dữ liệu đang có.

## 15. Quy trình áp dụng Markov

Khi cần chặn xác suất một đại lượng lớn:

1. **Định nghĩa biến ngẫu nhiên:** đại lượng nào đang được đo?
2. **Kiểm tra không âm:** biến có luôn không âm không? Nếu không, chọn \(|X|\), bình phương độ lệch hoặc một biến đổi phù hợp.
3. **Tìm kỳ vọng:** xác định \(E[X]\) từ mô hình, dữ liệu hoặc một cận đã chứng minh.
4. **Chọn ngưỡng:** xác định sự kiện cần chặn là \(X\geq a\) với \(a>0\).
5. **Áp dụng công thức:** tính \(E[X]/a\), sau đó lấy giá trị nhỏ hơn giữa cận này và 1.
6. **Kiểm tra đơn vị:** kỳ vọng và ngưỡng phải cùng đơn vị.
7. **Diễn giải:** nêu đây là cận trên, không phải xác suất chính xác.
8. **Tìm thông tin bổ sung:** nếu cận quá lỏng, xét phương sai, mômen cao hơn, độc lập hoặc hàm sinh mômen.

Nếu mục tiêu là chứng minh hội tụ, hãy áp dụng Markov cho sai số tuyệt đối hoặc bình phương sai số và chứng minh kỳ vọng tương ứng tiến về 0.

## 16. Những lỗi thường gặp

- **Áp dụng Markov cho biến có thể âm:** kỳ vọng có thể bị triệt tiêu giữa phần âm và phần dương.
- **Dùng ngưỡng không dương:** công thức chuẩn yêu cầu \(a>0\).
- **Quên kỳ vọng phải hữu hạn:** nếu \(E[X]=\infty\), cận không cung cấp thông tin hữu hạn.
- **Xem cận là xác suất chính xác:** Markov chỉ bảo đảm xác suất không vượt quá giá trị cận.
- **Không chặn cận ở 1:** xác suất luôn không lớn hơn 1.
- **Nhầm kỳ vọng với giá trị lớn nhất:** \(E[X]\) không phải giới hạn trên của X.
- **Giả định độc lập dù không cần:** Markov không yêu cầu độc lập.
- **Dùng Chebyshev khi chưa có phương sai hữu hạn:** cần \(E[(X-\mu)^2]<\infty\).
- **Nhầm hội tụ theo xác suất với hội tụ gần như chắc chắn:** Markov trực tiếp cho hội tụ theo xác suất; muốn kết luận mạnh hơn cần thêm lập luận.
- **Suy ra hội tụ từ kỳ vọng có dấu:** \(E[X_n]\to0\) không đủ nếu X_n có thể âm.
- **Quên đơn vị:** không thể chia kỳ vọng tính bằng mili giây cho ngưỡng tính bằng giây nếu chưa đổi đơn vị.
- **Bỏ qua độ lỏng của cận:** nếu \(E[X]/a\) gần 1, Markov có thể không giúp ra kết luận thực tiễn.

## 17. Tự kiểm tra

1. Bất đẳng thức Markov yêu cầu những giả thiết nào?
2. Phát biểu công thức Markov với ngưỡng a.
3. Vì sao \(X\geq aI_{\{X\geq a\}}\)?
4. Khi nào cận Markov đạt dấu bằng?
5. Nếu \(E[X]=4\), hãy chặn \(P(X\geq20)\).
6. Vì sao Markov áp dụng cho số lỗi không cần giả định các lỗi độc lập?
7. Liên hệ giữa Markov và bất đẳng thức hợp là gì?
8. Viết cận Markov theo mômen bậc r.
9. Suy ra bất đẳng thức Chebyshev từ Markov.
10. Phát biểu cận Cantelli cho đuôi trên.
11. Điều kiện \(E[|X_n-X|]\to0\) cho phép kết luận gì?
12. Vì sao \(E[X_n]\to0\) chưa đủ để kết luận hội tụ theo xác suất nếu X_n có thể âm?

**Gợi ý trả lời:**

1. \(X\geq0\) gần như chắc chắn, \(E[X]\) hữu hạn và ngưỡng \(a>0\).
2. \(P(X\geq a)\leq E[X]/a\).
3. Khi X đạt ngưỡng, chỉ báo bằng 1 và X ít nhất bằng a; khi không đạt, vế phải bằng 0 và X không âm.
4. Chẳng hạn X chỉ nhận 0 và a, với xác suất nhận a bằng \(E[X]/a\), khi \(E[X]\leq a\).
5. \(P(X\geq20)\leq4/20=0.2\).
6. Kỳ vọng tổng các chỉ báo bằng tổng xác suất riêng mà không cần độc lập; sau đó áp dụng Markov cho tổng.
7. Union bound là Markov áp dụng cho số sự kiện xảy ra tại ngưỡng 1.
8. \(P(X\geq a)\leq E[X^r]/a^r\), với \(X\geq0,r>0\).
9. Áp dụng Markov cho \((X-E[X])^2\) tại ngưỡng \(\varepsilon^2\).
10. \(P(X-\mu\geq a)\leq\sigma^2/(\sigma^2+a^2)\).
11. \(X_n\) hội tụ theo xác suất đến X.
12. Giá trị dương và âm có thể triệt tiêu trong kỳ vọng dù độ lớn của biến không giảm.

## 18. Kết nối với các chủ đề tiếp theo

Bất đẳng thức Markov chuyển kỳ vọng của một đại lượng không âm thành cận trên cho xác suất vượt ngưỡng. Cách chứng minh dựa trên biến chỉ báo và tính đơn điệu của kỳ vọng, nên không cần biết toàn bộ phân phối hoặc giả định độc lập.

Khi có thêm thông tin về phương sai, mômen cao hơn hoặc mômen mũ, ta thu được các cận mạnh hơn như Chebyshev, Cantelli và Chernoff. Khi áp dụng cho sai số của một dãy biến ngẫu nhiên, Markov cho phép chứng minh hội tụ theo xác suất từ sự hội tụ của kỳ vọng sai số tuyệt đối hoặc bình phương sai số. Luôn kiểm tra giả thiết không âm, tính hữu hạn của kỳ vọng và sự khác nhau giữa một cận trên với xác suất thực tế.
