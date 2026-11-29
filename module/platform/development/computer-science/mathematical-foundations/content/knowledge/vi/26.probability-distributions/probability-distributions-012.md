# Quan hệ xấp xỉ giữa các phân phối và điều kiện sử dụng

Một số xác suất có công thức chính xác nhưng khó tính trực tiếp khi tham số lớn. Các phân phối quen thuộc cũng có thể gần nhau trong những chế độ tham số nhất định: nhị thức gần Poisson khi thành công hiếm, một số phân phối số đếm gần chuẩn khi độ biến động đủ lớn, hoặc thời gian chờ hình học gần thời gian chờ mũ khi bước thời gian rất nhỏ.

Từ “gần” cần được hiểu theo một tiêu chí cụ thể. Hai phân phối có cùng trung bình chưa chắc gần nhau; một xấp xỉ tốt quanh trung tâm chưa chắc chính xác về tỷ lệ tương đối ở một đuôi rất hiếm.

Bài học xây dựng bản đồ các quan hệ xấp xỉ, giải thích điều kiện sử dụng và hướng dẫn chọn mô hình thay thế phù hợp với câu hỏi cần tính.

## 1. Phân biệt mô hình chính xác, định lý giới hạn và quy tắc kinh nghiệm

Ba loại phát biểu sau có vai trò khác nhau:

| Loại phát biểu | Ví dụ | Ý nghĩa |
|---|---|---|
| Mô hình chính xác | Tổng của các Bernoulli độc lập cùng tham số có phân phối nhị thức | Đẳng thức phân phối dưới giả thiết đã nêu |
| Định lý giới hạn | Nhị thức tiến tới Poisson khi số lượt tăng, xác suất thành công giảm và tích tiến tới một hằng số | Mô tả hành vi của một dãy mô hình |
| Quy tắc kinh nghiệm | Các số thành công và thất bại kỳ vọng đủ lớn thì có thể thử xấp xỉ chuẩn | Gợi ý thực hành, chưa phải bảo đảm sai số cho mọi bài toán |

Một định lý giới hạn không tự cung cấp sai số số học cho một bộ tham số hữu hạn. Muốn khẳng định sai số nhỏ hơn một mức cụ thể, cần một cận sai số phù hợp hoặc đối chiếu với cách tính chính xác.

Trong bài, ký hiệu

\[
X\approx Y
\]

chỉ diễn đạt phân phối của \(Y\) được dùng để xấp xỉ phân phối của \(X\) trong phạm vi đã giải thích. Nó không có nghĩa hai biến bằng nhau trên từng kết quả.

## 2. Bản đồ các quan hệ quan trọng

| Phân phối ban đầu | Phân phối xấp xỉ | Chế độ tham số cốt lõi |
|---|---|---|
| Siêu bội \((N,K,n)\) | Nhị thức \((n,K/N)\) | Lấy mẫu chiếm phần nhỏ của quần thể; giới hạn chuẩn giữ \(n\) cố định, \(K/N\to p\) |
| Nhị thức \((n,p)\) | Poisson \((np)\) | Nhiều lượt, thành công hiếm, tổng số thành công kỳ vọng không tăng quá nhanh |
| Nhị thức \((n,p)\) | Chuẩn \((np,np(1-p))\) | Cả số thành công và thất bại kỳ vọng đủ lớn |
| Poisson \((\lambda)\) | Chuẩn \((\lambda,\lambda)\) | \(\lambda\) lớn |
| Siêu bội \((N,K,n)\) | Chuẩn với đúng kỳ vọng và phương sai siêu bội | Quần thể, mẫu và phần còn lại đủ lớn, phân phối không gần suy biến |
| Hình học với bước thời gian nhỏ | Mũ | Xác suất thành công mỗi bước tỷ lệ với độ dài bước, các bước độc lập |

Trong ký hiệu chuẩn \(\mathcal N(\mu,\sigma^2)\) của bài, tham số thứ hai là **phương sai**, không phải độ lệch chuẩn.

Mỗi mũi tên đòi hỏi một bộ giả thiết. Không nên chọn phân phối chỉ vì nó thuận tiện hơn hoặc có cùng miền giá trị gần đúng.

## 3. Siêu bội xấp xỉ nhị thức: bỏ qua tác động rút bớt quần thể

Giả sử một quần thể hữu hạn có:

- \(N\) phần tử.
- \(K\) phần tử được đếm là thành công.
- Mẫu đều gồm \(n\) phần tử khác nhau, không hoàn lại.

Số thành công có phân phối siêu bội:

\[
X\sim\operatorname{Hypergeometric}(N,K,n).
\]

Đặt \(p=K/N\). Xấp xỉ nhị thức dùng:

\[
Y\sim\operatorname{Binomial}(n,p).
\]

Ý tưởng là khi lấy rất ít so với quần thể, tỷ lệ thành công còn lại thay đổi ít qua các lượt. Các lượt vốn phụ thuộc được thay bằng một mô hình độc lập gần đúng.

Một phát biểu giới hạn chính xác: nếu giữ \(n\) cố định, cho \(N\to\infty\) và \(K/N\to p\), phân phối siêu bội tiến tới nhị thức \((n,p)\).

### 3.1. Kiểm tra qua phương sai

Hai mô hình có cùng kỳ vọng:

\[
\mathbb E[X]=\mathbb E[Y]=np.
\]

Nhưng với \(N>1\):

\[
\operatorname{Var}(X)=np(1-p)\frac{N-n}{N-1},
\]

\[
\operatorname{Var}(Y)=np(1-p).
\]

Thừa số

\[
\frac{N-n}{N-1}
\]

đo mức giảm phương sai do lấy mẫu không hoàn lại. Nếu gần \(1\), xấp xỉ có triển vọng hơn về độ biến động. Nếu rất nhỏ, nhị thức có thể phân tán hơn rõ rệt.

Ví dụ, với \(N=1000,n=10\), hệ số bằng \(990/999\approx0{,}991\). Với \(N=100,n=80\), hệ số chỉ bằng \(20/99\approx0{,}202\). Trong trường hợp thứ hai, việc bỏ hiệu chỉnh làm thay đổi phương sai rất lớn.

Khi lấy toàn bộ quần thể, số thành công bằng đúng \(K\), phương sai bằng \(0\). Một nhị thức không suy biến sẽ mô tả sai hoàn toàn đặc điểm đó.

### 3.2. Giới hạn của quy tắc tỷ lệ mẫu nhỏ

Một tỷ lệ \(n/N\) nhỏ là dấu hiệu hữu ích, chưa phải chứng nhận sai số cho mọi xác suất. Nếu cần một biến cố đuôi rất hiếm hoặc độ chính xác cao, hãy tính siêu bội chính xác khi có thể.

Đặc biệt, miền siêu bội có cận:

\[
\max(0,n-(N-K))\le X\le\min(n,K).
\]

Nhị thức có thể gán xác suất cho những giá trị vượt số thành công thực có trong quần thể. Phải xem lượng xác suất ngoài miền thật có đáng kể đối với câu hỏi hay không.

## 4. Nhị thức xấp xỉ Poisson: chế độ thành công hiếm

Cho:

\[
X\sim\operatorname{Binomial}(n,p).
\]

Khi \(n\) lớn, \(p\) nhỏ và \(np\) ở mức phù hợp, dùng:

\[
\boxed{X\approx\operatorname{Poisson}(\lambda),\qquad\lambda=np.}
\]

Phát biểu giới hạn chuẩn là: nếu \(n\to\infty\), \(p=p_n\to0\) và \(np_n\to\lambda\) hữu hạn, thì với mỗi số nguyên cố định \(k\ge0\):

\[
\binom nkp_n^k(1-p_n)^{n-k}
\longrightarrow e^{-\lambda}\frac{\lambda^k}{k!}.
\]

### 4.1. Vì sao xuất hiện công thức Poisson?

Xét trường hợp \(p=\lambda/n\), với \(k\) cố định:

\[
\binom nk\left(\frac\lambda n\right)^k
=\frac{\lambda^k}{k!}
\prod_{j=0}^{k-1}\left(1-\frac jn\right)
\longrightarrow\frac{\lambda^k}{k!}.
\]

Đồng thời:

\[
\left(1-\frac\lambda n\right)^{n-k}
\longrightarrow e^{-\lambda}.
\]

Nhân hai giới hạn cho PMF Poisson. Lập luận này giải thích cơ chế của xấp xỉ, thay vì chỉ ghi nhớ một quy tắc thay tham số.

### 4.2. Ví dụ có ít nhất một lỗi

Giả sử có 1.000 phép thử độc lập, mỗi phép có xác suất lỗi \(0{,}002\). Số lỗi:

\[
X\sim\operatorname{Binomial}(1000,0{,}002),
\qquad\lambda=2.
\]

Xác suất chính xác có ít nhất một lỗi:

\[
P(X\ge1)=1-(0{,}998)^{1000}\approx0{,}864935.
\]

Xấp xỉ Poisson cho:

\[
P(X\ge1)\approx1-e^{-2}\approx0{,}864665.
\]

Sai khác tuyệt đối trong ví dụ khoảng \(0{,}00027\). Việc dùng phần bù còn giúp tránh phải cộng rất nhiều xác suất điểm.

### 4.3. Chỉ \(n\) lớn là chưa đủ

Nếu \(n=1000,p=0{,}3\), nhị thức có phương sai:

\[
np(1-p)=210,
\]

còn Poisson với cùng kỳ vọng \(300\) có phương sai \(300\). Thành công không hiếm và hai mức biến động khác nhau đáng kể.

Có thể đếm “thất bại” thay cho thành công khi \(p\) gần \(1\): nếu \(X\) gần luôn bằng \(n\), biến \(n-X\) có xác suất thành công hiếm là \(1-p\). Cần đổi cả biến cố cần hỏi theo phép đổi biến đó.

## 5. Chuẩn hóa trước khi dùng xấp xỉ chuẩn

Nếu \(X\) có kỳ vọng \(\mu\) và độ lệch chuẩn \(\sigma>0\), đặt:

\[
Z_X=\frac{X-\mu}{\sigma}.
\]

Xấp xỉ chuẩn nói rằng phân phối của biến chuẩn hóa có thể gần chuẩn tắc:

\[
Z\sim\mathcal N(0,1).
\]

Gọi:

\[
\Phi(z)=P(Z\le z).
\]

Một mô hình chuẩn tương ứng cho \(X\) có trung bình \(\mu\), phương sai \(\sigma^2\). Việc khớp hai tham số này là cần thiết khi dùng công thức chuẩn hóa, nhưng riêng khớp hai mômen chưa chứng minh hình dạng phân phối gần chuẩn.

Ví dụ, một biến chỉ nhận hai giá trị đối xứng vẫn có thể có cùng trung bình và phương sai với một biến chuẩn, nhưng có cấu trúc xác suất hoàn toàn khác.

## 6. Nhị thức xấp xỉ chuẩn

Với:

\[
X\sim\operatorname{Binomial}(n,p),
\]

ta có:

\[
\mu=np,
\qquad
\sigma^2=np(1-p).
\]

Khi \(0<p<1\) cố định và \(n\to\infty\), định lý giới hạn trung tâm cho:

\[
\frac{X-np}{\sqrt{np(1-p)}}
\xrightarrow{d}\mathcal N(0,1).
\]

Ký hiệu \(\xrightarrow{d}\) là hội tụ theo phân phối. Đây là một phát biểu về dãy biến ngẫu nhiên chuẩn hóa, không nói một nhị thức hữu hạn trở thành đúng bằng một phân phối liên tục.

### 6.1. Hai phía đều phải có đủ lượng xác suất

Các đại lượng thực hành cần kiểm tra là:

\[
np\qquad\text{và}\qquad n(1-p).
\]

Chúng là số thành công và thất bại kỳ vọng. Nếu một trong hai quá nhỏ, phân phối thường bị lệch hoặc tập trung sát biên 0 hay \(n\).

Những ngưỡng kinh nghiệm như cả hai ít nhất 5 hoặc ít nhất 10 thường được dùng làm bước sàng lọc. Chúng không bảo đảm mọi xác suất đuôi có sai số tương đối nhỏ. Chọn ngưỡng cao hơn cũng không thay thế được việc xem yêu cầu chính xác cụ thể.

Ví dụ, \(n=1000,p=0{,}001\) có số lượt rất lớn nhưng kỳ vọng thành công chỉ bằng 1. Xấp xỉ chuẩn có thể gán lượng xác suất đáng kể cho số đếm âm; Poisson thường là hướng tự nhiên hơn trong chế độ này.

### 6.2. Hiệu chỉnh liên tục

Một số đếm \(X\) nhận giá trị nguyên, còn chuẩn là liên tục. Khi dùng \(Y\sim\mathcal N(\mu,\sigma^2)\), thường biểu diễn khối tại số nguyên \(k\) bằng khoảng \([k-0{,}5,k+0{,}5]\).

Các quy tắc:

| Biến cố rời rạc | Biến cố chuẩn dùng để xấp xỉ |
|---|---|
| \(X\le k\) | \(Y\le k+0{,}5\) |
| \(X\ge k\) | \(Y\ge k-0{,}5\) |
| \(a\le X\le b\) | \(a-0{,}5\le Y\le b+0{,}5\) |
| \(X=k\) | \(k-0{,}5\le Y\le k+0{,}5\) |

Ở đây \(a,b,k\) là số nguyên. Nếu ngưỡng ban đầu không nguyên, trước hết phải chuyển biến cố thành điều kiện nguyên tương đương.

Hiệu chỉnh liên tục thường cải thiện xấp xỉ cho biến nguyên, nhưng chưa bảo đảm tốt trong mọi chế độ tham số hoặc mọi vùng đuôi.

### 6.3. Ví dụ một xác suất đuôi

Cho \(X\sim\operatorname{Binomial}(100,0{,}5)\). Ta có \(\mu=50\), \(\sigma=5\). Muốn tính \(P(X\ge60)\), dùng:

\[
P(X\ge60)
\approx P(Y\ge59{,}5)
=1-\Phi\left(\frac{59{,}5-50}{5}\right).
\]

Vậy:

\[
P(X\ge60)\approx1-\Phi(1{,}9)\approx0{,}0287.
\]

Công thức chính xác là:

\[
\sum_{k=60}^{100}\binom{100}{k}2^{-100}.
\]

Nếu cần độ chính xác được kiểm soát, có thể tính tổng đó bằng phương pháp số thích hợp để đối chiếu.

## 7. Poisson xấp xỉ chuẩn khi tham số lớn

Nếu:

\[
X\sim\operatorname{Poisson}(\lambda),
\]

thì:

\[
\mathbb E[X]=\lambda,
\qquad
\operatorname{Var}(X)=\lambda.
\]

Khi \(\lambda\to\infty\):

\[
\frac{X-\lambda}{\sqrt\lambda}
\xrightarrow{d}\mathcal N(0,1).
\]

Xấp xỉ tương ứng:

\[
\boxed{X\approx\mathcal N(\lambda,\lambda).}
\]

Cũng cần hiệu chỉnh liên tục khi tính xác suất số đếm.

Ví dụ, với \(\lambda=25\), muốn tính \(P(X\le30)\):

\[
P(X\le30)
\approx\Phi\left(\frac{30{,}5-25}{5}\right)
=\Phi(1{,}1)
\approx0{,}8643.
\]

Khi \(\lambda\) nhỏ, phân phối Poisson có thể lệch rõ và tập trung ở những số nguyên gần 0. Không dùng chuẩn chỉ vì Poisson có công thức liên quan tới một tổng nhiều sự kiện.

## 8. Siêu bội xấp xỉ chuẩn: giữ phương sai hữu hạn

Khi cỡ quần thể, số lượng từng loại và phần mẫu liên quan đủ lớn, siêu bội có thể được xấp xỉ bằng chuẩn với:

\[
\mu=n\frac KN,
\]

\[
\sigma^2=n\frac KN\left(1-\frac KN\right)\frac{N-n}{N-1},
\qquad N>1.
\]

Phải dùng phương sai siêu bội, không tự thay bằng phương sai nhị thức.

Các đại lượng cần xem xét gồm số thành công và không thành công kỳ vọng trong cả mẫu lẫn phần còn lại:

\[
n\frac KN,\quad n\left(1-\frac KN\right),
\]

\[
(N-n)\frac KN,\quad (N-n)\left(1-\frac KN\right).
\]

Nếu một nhóm quá nhỏ, phân phối có thể sát một biên hoặc gần suy biến. Việc các số lượng này lớn là một dấu hiệu thực hành, không phải một ngưỡng sai số phổ quát.

Ví dụ, nếu \(n=N\), phương sai bằng 0 và số thành công xác định. Không thể chuẩn hóa bằng cách chia cho độ lệch chuẩn bằng 0 hoặc dùng một chuẩn không suy biến.

## 9. Hình học xấp xỉ mũ khi bước thời gian nhỏ

Giả sử thời gian được chia thành các bước độ dài \(\Delta>0\). Mỗi bước có một phép thử độc lập, xác suất thành công:

\[
p=\lambda\Delta,
\]

với \(0<\lambda\Delta<1\). Gọi \(G\) là số bước tính đến thành công đầu tiên, dùng quy ước:

\[
G\in\{1,2,3,\ldots\},
\qquad
P(G=k)=(1-p)^{k-1}p.
\]

Thời gian chờ là:

\[
T_\Delta=\Delta G.
\]

Với \(t\ge0\):

\[
P(T_\Delta>t)
=(1-\lambda\Delta)^{\lfloor t/\Delta\rfloor}.
\]

Khi \(\Delta\to0\):

\[
(1-\lambda\Delta)^{\lfloor t/\Delta\rfloor}
\longrightarrow e^{-\lambda t}.
\]

Đó là hàm sống sót của \(\operatorname{Exp}(\lambda)\), nên:

\[
\boxed{T_\Delta\xrightarrow{d}\operatorname{Exp}(\lambda).}
\]

Giới hạn giải thích quan hệ giữa tính không nhớ rời rạc của hình học và tính không nhớ liên tục của mũ.

Không được nói một biến hình học nguyên tự động “gần mũ” mà bỏ qua thang đo. Cần nhân số bước với độ dài bước, và giữ tốc độ \(\lambda\) nhất quán theo đơn vị thời gian.

Nếu bước thời gian không nhỏ hoặc xác suất thành công mỗi bước không theo cơ chế trên, phải kiểm tra lại xấp xỉ. Khi thời gian chỉ được quan sát theo các mốc nguyên, phân phối hình học có thể là mô hình trực tiếp phù hợp hơn.

## 10. Định lý giới hạn trung tâm không làm mọi dữ liệu thành chuẩn

Nếu \(X_1,X_2,\ldots\) độc lập, cùng phân phối, có kỳ vọng hữu hạn \(\mu\) và phương sai hữu hạn \(0<\sigma^2<\infty\), thì:

\[
\frac{\sum_{i=1}^{n}X_i-n\mu}{\sigma\sqrt n}
\xrightarrow{d}\mathcal N(0,1).
\]

Định lý nói về **tổng được chuẩn hóa**, không nói từng \(X_i\) trở thành chuẩn khi thu thêm dữ liệu.

Một thời gian chờ có phân phối mũ vẫn là mũ dù quan sát 10 hay một triệu lần. Trung bình của nhiều lần quan sát độc lập có thể gần chuẩn sau khi chuẩn hóa theo định lý, nhưng phân phối của từng quan sát không đổi.

Những giới hạn cần nhớ:

- Các biến phụ thuộc có thể cần định lý khác và điều kiện bổ sung.
- Phương sai vô hạn nằm ngoài giả thiết cơ sở trên.
- Một số phân phối lệch mạnh có thể cần nhiều số hạng mới xấp xỉ tốt ở vùng quan tâm.
- Số lượng mẫu lớn không sửa được cơ chế lấy mẫu thiên lệch.

Không áp dụng kết luận chuẩn chỉ từ cụm từ “nhiều phần tử” mà chưa xác định biến tổng, quan hệ giữa các số hạng và các điều kiện mômen.

## 11. Đánh giá “gần” bằng tiêu chí phù hợp

### 11.1. Sai số tuyệt đối của một biến cố

Với biến cố cần hỏi \(A\), nếu xác suất chính xác là \(p_A\), xấp xỉ là \(q_A\), sai số tuyệt đối là:

\[
|q_A-p_A|.
\]

Nếu \(p_A=10^{-6}\), \(q_A=2\times10^{-6}\), sai số tuyệt đối chỉ bằng \(10^{-6}\), nhưng xấp xỉ lớn gấp đôi giá trị thật.

### 11.2. Sai số tương đối

Khi \(p_A>0\), sai số tương đối là:

\[
\frac{|q_A-p_A|}{p_A}.
\]

Các câu hỏi về sự kiện cực hiếm thường nhạy với sai số này. Một xấp xỉ có sai số CDF nhỏ theo nghĩa tuyệt đối chưa chắc có tỷ lệ đuôi chính xác.

### 11.3. Khoảng cách giữa các CDF

Có thể xem:

\[
\sup_x|F_X(x)-F_Y(x)|.
\]

Tiêu chí này đo sai khác lớn nhất giữa các xác suất dạng “không vượt quá một ngưỡng”. Nó phù hợp với nhiều phát biểu xấp xỉ chuẩn, nhưng khác với yêu cầu hai PMF hoặc các xác suất điểm trùng nhau.

### 11.4. Không dùng cùng một thước đo cho mọi phép thay thế

Một biến nguyên luôn thuộc tập số nguyên với xác suất 1; một biến có mật độ chuẩn thuộc tập đó với xác suất 0. Vì vậy không thể nói mọi biến cố đều có xác suất gần nhau khi thay trực tiếp biến nguyên bằng chuẩn liên tục.

Xấp xỉ chuẩn thường được hiểu qua CDF, khoảng hoặc các ô hiệu chỉnh liên tục. Nó không phải một tuyên bố rằng xác suất tại từng điểm được giữ nguyên: \(P(Y=k)=0\) với biến chuẩn, trong khi số đếm có thể có \(P(X=k)>0\).

## 12. Kiểm tra một xấp xỉ theo từng bước

### Bước 1: xác định mô hình chính xác

Đang lấy mẫu không hoàn lại, đếm lỗi qua các lượt độc lập, đếm sự kiện theo quá trình Poisson hay cộng nhiều đại lượng? Viết biến và tham số trước khi chọn xấp xỉ.

### Bước 2: xác định đại lượng cần tính

Xác suất điểm, xác suất khoảng, đuôi hiếm, kỳ vọng hay phân vị? Một xấp xỉ đủ tốt cho trung bình có thể chưa đủ cho yêu cầu xác suất vượt ngưỡng.

### Bước 3: kiểm tra chế độ tham số

Thành công có hiếm không? Mẫu có chiếm phần nhỏ quần thể không? Số thành công và thất bại kỳ vọng có đủ lớn không? Phương sai có bằng 0 hoặc quá nhỏ không?

### Bước 4: khớp tham số và đơn vị

Dùng \(\lambda=np\) cho Poisson xấp xỉ nhị thức. Dùng đúng phương sai của phân phối ban đầu khi xấp xỉ chuẩn. Chuyển thang thời gian khi từ hình học sang mũ.

### Bước 5: xử lý miền và rời rạc

Kiểm tra khối xác suất ngoài miền thật và dùng hiệu chỉnh liên tục khi thích hợp. Các ngưỡng không nguyên phải được diễn đạt thành biến cố số nguyên đúng trước khi hiệu chỉnh.

### Bước 6: kiểm soát sai số theo nhu cầu

Nếu có công thức chính xác và phương pháp tính ổn định, dùng nó để đối chiếu. Nếu dùng cận lý thuyết, ghi rõ cận đang áp dụng cho loại sai số nào. Nếu chỉ có quy tắc kinh nghiệm, phát biểu kết quả là xấp xỉ với giới hạn tương ứng.

### Bước 7: phát biểu kết luận đúng mức

Giữ ký hiệu \(\approx\) cho giá trị thay thế. Không đổi một kết quả gần đúng thành đẳng thức chỉ vì làm tròn số.

## 13. Sai số khi nối nhiều phép xấp xỉ

Có thể có chuỗi:

\[
\text{siêu bội}\approx\text{nhị thức}\approx\text{Poisson}.
\]

Điều này chỉ có ích nếu từng bước phù hợp. Một mũi tên tốt không cứu được mũi tên trước đó không thỏa điều kiện.

Nếu đối với cùng một biến cố đang xét, sai số bước thứ nhất không vượt \(\varepsilon_1\), bước thứ hai không vượt \(\varepsilon_2\), thì bất đẳng thức tam giác cho:

\[
|p_{\text{ban đầu}}-p_{\text{cuối}}|
\le\varepsilon_1+\varepsilon_2.
\]

Không được cộng các cận có ý nghĩa khác nhau, chẳng hạn một cận sai số tương đối với một cận sai số tuyệt đối, mà chưa chuyển đổi thích hợp.

Khi đã có thể tính phân phối ban đầu trực tiếp, nối nhiều phép xấp xỉ có thể làm tăng công việc đánh giá sai số mà không mang lại lợi ích. Mục đích là giảm khó khăn tính toán hoặc làm rõ cấu trúc, không phải sử dụng càng nhiều công thức càng tốt.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Cùng trung bình nên hai phân phối gần nhau | Kiểm tra phương sai, hình dạng và loại xác suất cần hỏi |
| \(n\) lớn là đủ để dùng chuẩn | Xem số thành công, thất bại kỳ vọng và các điều kiện của mô hình |
| Nhị thức luôn gần Poisson | Cần chế độ hiếm; kiểm tra \(p\) và độ biến động |
| Không hoàn lại vẫn dùng nhị thức chính xác | Siêu bội mới là mô hình chuẩn cho mẫu đều từ quần thể hữu hạn cố định |
| Xấp xỉ chuẩn cho xác suất điểm bằng mật độ tại điểm | Dùng khoảng quanh số nguyên; mật độ không phải xác suất |
| Quy tắc ngưỡng 5 hoặc 10 là định lý bảo đảm mọi đuôi | Đó là hướng dẫn kinh nghiệm, cần đánh giá sai số theo mục tiêu |
| Định lý giới hạn trung tâm làm từng dữ liệu trở thành chuẩn | Định lý áp dụng cho tổng hoặc trung bình được chuẩn hóa dưới giả thiết phù hợp |
| Sai số tuyệt đối nhỏ thì sai số tương đối cũng nhỏ | Kiểm tra riêng khi xác suất thật rất nhỏ |
| Có thể bỏ hệ số hiệu chỉnh siêu bội khi xấp xỉ chuẩn | Giữ phương sai hữu hạn nếu tỷ lệ lấy mẫu đáng kể |
| Hình học đổi thành mũ mà không đổi thang | Mô hình hóa độ dài bước và tốc độ trước khi lấy giới hạn |

## 15. Bài tập tự kiểm tra

### Bài 1: nhận diện Poisson hiếm

Cho \(X\sim\operatorname{Binomial}(2000,0{,}001)\). Hãy đề xuất một xấp xỉ và viết xác suất không có thành công theo cả công thức chính xác lẫn công thức xấp xỉ.

**Gợi ý lời giải:** Dùng Poisson với \(\lambda=2\). Công thức chính xác là \((0{,}999)^{2000}\), xấp xỉ là \(e^{-2}\). Không gọi hai biểu thức là bằng nhau.

### Bài 2: nhận diện phương sai sai

Lấy đều \(n=90\) phần tử không hoàn lại từ \(N=100\), có \(K=40\) thành công. Có hợp lý khi thay số thành công bằng nhị thức \((90,0{,}4)\) chỉ vì \(N\) tương đối lớn không?

**Gợi ý lời giải:** Không có căn cứ đó. Phương sai siêu bội bằng phương sai nhị thức nhân \(10/99\), khác rất lớn. Tỷ lệ lấy mẫu là 90%, nên tác động quần thể hữu hạn không thể bỏ qua.

### Bài 3: hiệu chỉnh liên tục

Cho \(X\sim\operatorname{Binomial}(200,0{,}4)\). Viết biểu thức xấp xỉ chuẩn cho \(P(70\le X\le90)\), chưa cần tính bảng \(\Phi\).

**Gợi ý lời giải:** \(\mu=80\), \(\sigma^2=48\). Biểu thức là \(\Phi((90{,}5-80)/\sqrt{48})-\Phi((69{,}5-80)/\sqrt{48})\).

### Bài 4: sai số ở đuôi hiếm

Một xác suất thật bằng \(10^{-8}\), phương pháp xấp xỉ cho \(10^{-7}\). Sai số tuyệt đối và tương đối bằng bao nhiêu?

**Gợi ý lời giải:** Sai số tuyệt đối bằng \(9\times10^{-8}\). Sai số tương đối bằng 9, tức 900%. Một con số sai khác nhỏ về tuyệt đối có thể rất lớn so với xác suất thật.

### Bài 5: xấp xỉ thời gian chờ

Mỗi bước dài \(\Delta\), xác suất thành công độc lập là \(3\Delta\). Gọi \(G\) là số bước tới thành công đầu tiên. Khi \(\Delta\to0\), biến nào tiến tới phân phối mũ và tốc độ là bao nhiêu?

**Gợi ý lời giải:** \(\Delta G\) tiến tới mũ tốc độ 3 theo đơn vị thời gian tương ứng. Không phải giữ nguyên \(G\) rồi coi nó có cùng thang đo với thời gian liên tục.

### Bài 6: dữ liệu và tổng dữ liệu

Một triệu thời gian chờ độc lập cùng phân phối mũ được quan sát. Có thể nói phân phối của một thời gian chờ bất kỳ đã thành chuẩn không?

**Gợi ý lời giải:** Không. Từng thời gian vẫn có phân phối mũ theo mô hình. Tổng hoặc trung bình được chuẩn hóa có thể được xấp xỉ chuẩn theo định lý giới hạn trung tâm, do các giả thiết độc lập cùng phân phối và phương sai hữu hạn được đáp ứng.

## 16. Những điều cần nắm vững

Quan hệ xấp xỉ giữa các phân phối xuất phát từ những chế độ tham số và giả thiết xác định. Siêu bội gần nhị thức khi tác động lấy bớt quần thể nhỏ; nhị thức gần Poisson trong chế độ hiếm; các số đếm có thể gần chuẩn khi có đủ độ phân tán; hình học gần mũ sau khi đổi đúng thang thời gian.

Một kết quả xấp xỉ đáng tin cậy cần chỉ rõ mô hình ban đầu, phân phối thay thế, cách khớp tham số và loại sai số được quan tâm. Quy tắc kinh nghiệm giúp chọn hướng tính, còn kết luận về độ chính xác phải gắn với bằng chứng hoặc cận phù hợp cho câu hỏi cụ thể.
