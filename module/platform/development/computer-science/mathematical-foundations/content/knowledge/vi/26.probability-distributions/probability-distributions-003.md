# Phân phối hình học và số lần chờ đầu tiên

Một chương trình thử một lựa chọn ngẫu nhiên cho đến khi tìm được lựa chọn hợp lệ. Một gói tin được gửi lại cho đến lần thành công đầu tiên. Một phép thử được lặp cho đến khi phát hiện được một lỗi. Nếu xác suất thành công không thay đổi và các lần thử độc lập, số lần phải chờ được mô tả bằng **phân phối hình học**.

Điểm quan trọng đầu tiên là xác định đang đếm **số lần thử kể cả lần thành công** hay **số lần thất bại trước thành công**. Hai quy ước lệch nhau đúng 1, nhưng làm thay đổi tập giá trị, công thức khối xác suất và kỳ vọng.

## 1. Mô hình chờ thành công đầu tiên

Xét một dãy phép thử Bernoulli. Mỗi lần có hai kết quả:

- Thành công với xác suất p.
- Thất bại với xác suất \(q=1-p\).

Trong mô hình hình học chuẩn:

1. Các lần thử độc lập.
2. Xác suất thành công p giống nhau ở mọi lần.
3. Quá trình tiếp tục đến thành công đầu tiên.

Trong phần chính của bài, giả sử \(0<p<1\). Các trường hợp biên được xét riêng.

Đặt:

\[
N=\text{số thứ tự của lần thành công đầu tiên}.
\]

Nếu kết quả là `F, F, S`, trong đó F là thất bại và S là thành công, thì \(N=3\). Tập giá trị của N là:

\[
\{1,2,3,\ldots\}.
\]

N bao gồm cả lần thành công. Không phải một lần thử thành công có thể đóng góp 0 vào số đếm này.

### 1.1. Xác suất từng lần bằng nhau chưa đủ

Việc mỗi lần thử riêng lẻ có xác suất thành công p không tự bảo đảm N có phân phối hình học. Các kết quả có thể phụ thuộc qua một trạng thái chung.

Điều cốt yếu cho thời điểm thành công đầu tiên là xác suất thành công ở lần k, khi biết mọi lần trước đã thất bại, vẫn bằng p. Độc lập với cùng tham số là một điều kiện đủ bảo đảm tính chất đó.

Chẳng hạn, một yêu cầu bị sai dữ liệu từ đầu có thể thất bại ở mọi lần gửi lại. Dùng một xác suất thành công cố định rồi giả sử độc lập trong tình huống đó sẽ không phản ánh đúng quy trình.

## 2. Suy ra hàm khối xác suất

Biến cố \(N=k\) nghĩa là:

- \(k-1\) lần đầu đều thất bại.
- Lần thứ k thành công.

Do độc lập:

\[
\boxed{P(N=k)=q^{k-1}p,\qquad k=1,2,3,\ldots.}
\]

Đó là hàm khối xác suất của phân phối hình học theo quy ước đếm số lần thử. Có thể viết \(N\sim\operatorname{Geom}(p)\), nhưng phải nêu rõ quy ước vì ký hiệu này không thống nhất ở mọi tài liệu.

### 2.1. Kiểm tra chuẩn hóa

Mọi khối đều không âm. Dùng tổng cấp số nhân:

\[
\sum_{k=1}^{\infty}P(N=k)
=p\sum_{k=1}^{\infty}q^{k-1}
=\frac{p}{1-q}=1.
\]

Với \(p>0\), xác suất cuối cùng có một thành công là 1. Điều đó không có nghĩa tồn tại một số lần hữu hạn cố định bảo đảm thành công cho mọi lịch sử.

Xác suất thất bại ở n lần đầu là \(q^n\), tiến về 0 khi n tăng. Trong một mô hình giữ cả lịch sử thất bại mãi mãi, lịch sử đó có xác suất 0. Nếu muốn gán giá trị \(+\infty\) cho số lần chờ của lịch sử ấy, ta đang dùng biến ngẫu nhiên mở rộng; các công thức phân bố hữu hạn dưới đây không thay đổi.

### 2.2. Ví dụ với xác suất thành công 0.2

Cho \(p=0.2\), \(q=0.8\):

| k | \(P(N=k)\) |
|---|---:|
| 1 | 0.2 |
| 2 | 0.16 |
| 3 | 0.128 |
| 4 | 0.1024 |
| 5 | 0.08192 |

Chẳng hạn:

\[
P(N=4)=0.8^3\cdot0.2=0.1024.
\]

Số mũ là 3 vì phải có ba thất bại trước thành công thứ nhất, không phải bốn thất bại.

Tỉ số hai khối liên tiếp là q:

\[
\frac{P(N=k+1)}{P(N=k)}=q.
\]

Vì \(0<q<1\), các khối giảm dần. Lần đầu là thời điểm thành công cụ thể có khối lớn nhất, nhưng xác suất thành công ngay lần đầu vẫn có thể nhỏ nếu p nhỏ.

## 3. Xác suất đuôi và phân phối tích lũy

Biến cố \(N>n\) nghĩa là chưa thành công sau n lần thử, tức cả n lần đều thất bại. Với số nguyên \(n\ge0\):

\[
\boxed{P(N>n)=q^n.}
\]

Dùng phần bù:

\[
\boxed{P(N\le n)=1-q^n.}
\]

Với \(n\ge1\):

\[
\boxed{P(N\ge n)=q^{n-1}.}
\]

Dấu bằng làm thay đổi một lần thử:

| Biểu thức | Ý nghĩa | Công thức |
|---|---|---|
| \(N=n\) | Thành công đầu tiên đúng lần n | \(q^{n-1}p\) |
| \(N\le n\) | Thành công trong n lần đầu | \(1-q^n\) |
| \(N>n\) | Thất bại cả n lần đầu | \(q^n\) |
| \(N\ge n\) | Cần thực hiện ít nhất n lần | \(q^{n-1}\) |

Với \(p=0.2\):

\[
P(N\le4)=1-0.8^4=0.5904,
\]

\[
P(N>4)=0.4096,
\qquad P(N\ge4)=0.512.
\]

Hai xác suất cuối khác nhau vì \(N\ge4\) bao gồm cả việc thành công đúng lần 4.

Nếu muốn viết CDF trên mọi số thực t:

\[
F_N(t)=
\begin{cases}
0,&t<1,\\
1-q^{\lfloor t\rfloor},&t\ge1.
\end{cases}
\]

Ký hiệu \(\lfloor t\rfloor\) là phần nguyên dưới. CDF tăng theo các bước tại những số nguyên dương.

## 4. Hai quy ước của phân phối hình học

Ngoài N, ta có thể đặt:

\[
K=\text{số lần thất bại trước thành công đầu tiên}=N-1.
\]

K nhận các giá trị \(0,1,2,\ldots\). Lịch sử `F, F, S` cho \(K=2\), còn thành công ngay lần đầu cho \(K=0\).

PMF của K là:

\[
\boxed{P(K=k)=q^kp,\qquad k=0,1,2,\ldots.}
\]

Bảng đối chiếu:

| Đại lượng | N: đếm số lần thử | K: đếm số lần thất bại |
|---|---|---|
| Tập giá trị | \(1,2,3,\ldots\) | \(0,1,2,\ldots\) |
| Quan hệ | \(N=K+1\) | \(K=N-1\) |
| Khối tại k | \(q^{k-1}p\), \(k\ge1\) | \(q^kp\), \(k\ge0\) |
| Xác suất lớn hơn k | \(q^k\), \(k\ge0\) | \(q^{k+1}\), \(k\ge0\) |
| Kỳ vọng | \(1/p\) | \(q/p\) |
| Phương sai | \(q/p^2\) | \(q/p^2\) |

Hai biến chỉ khác một hằng số nên phương sai bằng nhau, nhưng kỳ vọng lệch nhau 1.

Khi đọc tài liệu hoặc kết quả từ một thư viện tính toán, cần kiểm tra hỗ trợ bắt đầu từ 0 hay 1 trước khi dùng công thức. Tên phân phối và tham số p chưa đủ để xác định quy ước đếm.

## 5. Tính không nhớ

Một tính chất đặc trưng của thời điểm thành công đầu tiên là **không nhớ**. Với các số nguyên \(m,n\ge0\):

\[
\boxed{P(N>m+n\mid N>m)=P(N>n).}
\]

### 5.1. Chứng minh

Vì \(\{N>m+n\}\subseteq\{N>m\}\):

\[
\begin{aligned}
P(N>m+n\mid N>m)
&=\frac{P(N>m+n)}{P(N>m)}\\
&=\frac{q^{m+n}}{q^m}\\
&=q^n\\
&=P(N>n).
\end{aligned}
\]

Mẫu số dương vì \(0<q<1\).

Sau khi đã thất bại m lần, số lần phải chờ thêm có cùng phân phối như lúc bắt đầu:

\[
N-m\mid\{N>m\}\quad\text{có cùng phân phối với }N.
\]

Đây là phát biểu về **phần chờ còn lại**, không phải khẳng định tổng số lần đã chờ được xóa đi.

### 5.2. Diễn giải và tránh ngụy biện

Nếu xác suất thành công mỗi lần là 0.2, sau m thất bại:

\[
P(\text{lần tiếp theo thành công}\mid\text{m thất bại đầu})=0.2.
\]

Không phải đã thất bại nhiều lần thì lần sau “đến lượt” thành công. Ngược lại, trong mô hình này cũng không phải thất bại liên tiếp làm lần sau khó thành công hơn. Cả hai cách diễn giải đều thay đổi giả định xác suất không đổi.

Nếu thực tế mỗi thất bại cung cấp thông tin về một lỗi cố định hoặc điều kiện môi trường, mô hình hình học có thể không phù hợp. Tính không nhớ là hệ quả của mô hình, không phải quy luật cho mọi cơ chế thử lại.

Với quy ước K đếm thất bại, dạng tương ứng là:

\[
P(K\ge m+n\mid K\ge m)=P(K\ge n).
\]

Chú ý dấu \(\ge\) trong phiên bản này; không thay tùy ý bằng dấu \(>\) mà giữ nguyên công thức.

## 6. Kỳ vọng và phương sai của số lần chờ

### 6.1. Kỳ vọng bằng tổng xác suất đuôi

Vì N là số nguyên dương:

\[
N=\sum_{k=1}^{\infty}\mathbf 1_{\{N\ge k\}}.
\]

Lấy kỳ vọng qua các tổng không âm:

\[
\begin{aligned}
\mathbb E[N]
&=\sum_{k=1}^{\infty}P(N\ge k)\\
&=\sum_{k=1}^{\infty}q^{k-1}\\
&=\boxed{\frac1p}.
\end{aligned}
\]

Do \(K=N-1\):

\[
\boxed{\mathbb E[K]=\frac1p-1=\frac qp.}
\]

Với \(p=0.2\), số lần thử kỳ vọng là 5, còn số thất bại trước thành công kỳ vọng là 4.

### 6.2. Phương sai

Dùng đồng nhất thức:

\[
n^2=\sum_{k=1}^{n}(2k-1),
\]

ta có:

\[
\begin{aligned}
\mathbb E[N^2]
&=\sum_{k=1}^{\infty}(2k-1)P(N\ge k)\\
&=\sum_{k=1}^{\infty}(2k-1)q^{k-1}\\
&=\frac2{p^2}-\frac1p
=\frac{2-p}{p^2}.
\end{aligned}
\]

Ở bước tính tổng, dùng \(\sum_{k=1}^{\infty}kq^{k-1}=1/(1-q)^2\). Do đó:

\[
\boxed{\operatorname{Var}(N)=\frac{q}{p^2}.}
\]

K chỉ là N trừ 1, nên:

\[
\operatorname{Var}(K)=\operatorname{Var}(N)=\frac{q}{p^2}.
\]

Với \(p=0.2\), phương sai là 20. Số lần chờ có thể dao động đáng kể quanh kỳ vọng 5.

### 6.3. Kỳ vọng không phải thời hạn bảo đảm

Vẫn với \(p=0.2\):

\[
P(N\le5)=1-0.8^5=0.67232.
\]

Dù kỳ vọng bằng 5, vẫn có xác suất \(0.32768\) cần nhiều hơn 5 lần thử. Không thể diễn giải “trung bình 5 lần” thành “sẽ xong trong 5 lần”.

Sau m thất bại, tính không nhớ cho số lần chờ thêm kỳ vọng \(1/p\). Vì vậy:

\[
\mathbb E[N\mid N>m]=m+\frac1p.
\]

Kỳ vọng có điều kiện này tính cả m lần đã thực hiện và số lần còn phải chờ.

## 7. Chọn số lần thử để đạt một mức xác suất

Giả sử muốn xác suất đã thành công sau m lần ít nhất bằng \(1-\alpha\), với \(0<\alpha<1\):

\[
P(N\le m)=1-q^m\ge1-\alpha.
\]

Tương đương:

\[
q^m\le\alpha.
\]

Vì \(\log q<0\), khi chia bất đẳng thức cho \(\log q\) phải đổi chiều:

\[
m\ge\frac{\log\alpha}{\log q}.
\]

Số nguyên nhỏ nhất đáp ứng yêu cầu là:

\[
\boxed{
m_{\min}=\left\lceil\frac{\log\alpha}{\log(1-p)}\right\rceil.
}
\]

Ví dụ, với \(p=0.2\), muốn xác suất thành công ít nhất 90%, chọn \(\alpha=0.1\):

\[
m_{\min}=\left\lceil\frac{\log0.1}{\log0.8}\right\rceil=11.
\]

Mười lần cho xác suất khoảng 0.8926, còn mười một lần cho khoảng 0.9141. Đây là một ngưỡng xác suất theo mô hình, không phải bảo đảm thành công cho từng lịch sử.

## 8. Thử lại có giới hạn: một biến khác với N

Trong chương trình, thường chỉ được thử tối đa m lần. Gọi:

\[
L=\min(N,m)
\]

là số lần thực sự được thực hiện. Dù sau m lần vẫn thất bại, L vẫn bằng m vì quy trình đã dừng theo giới hạn.

Với \(1\le k<m\):

\[
P(L=k)=q^{k-1}p.
\]

Riêng giá trị cuối:

\[
\boxed{P(L=m)=P(N\ge m)=q^{m-1}.}
\]

Nó gồm hai trường hợp:

- Thành công đúng ở lần m, xác suất \(q^{m-1}p\).
- Thất bại cả m lần, xác suất \(q^m\).

Tổng là \(q^{m-1}(p+q)=q^{m-1}\). Bỏ trường hợp thất bại sau m lần sẽ làm mất khối xác suất.

### 8.1. Ví dụ p bằng 0.2, tối đa bốn lần

| Số lần thực hiện L | Xác suất |
|---|---:|
| 1 | 0.2 |
| 2 | 0.16 |
| 3 | 0.128 |
| 4 | 0.512 |

Khối cuối bằng:

\[
0.512=0.1024+0.4096,
\]

trong đó hai số hạng lần lượt là thành công ở lần 4 và thất bại cả bốn lần.

Xác suất quy trình thành công vẫn là:

\[
P(N\le4)=0.5904.
\]

Việc thực hiện bốn lần có xác suất 0.512 không đồng nghĩa với việc thành công lần thứ tư có xác suất 0.512.

### 8.2. Số lần thực hiện kỳ vọng khi có giới hạn

Dùng tổng đuôi hữu hạn:

\[
\begin{aligned}
\mathbb E[L]
&=\sum_{k=1}^{m}P(L\ge k)\\
&=\sum_{k=1}^{m}q^{k-1}\\
&=\boxed{\frac{1-q^m}{p}}.
\end{aligned}
\]

Với \(p=0.2\), \(m=4\):

\[
\mathbb E[L]=\frac{1-0.8^4}{0.2}=2.952.
\]

Đây là kỳ vọng số lần thực hiện trong mọi lượt chạy, gồm cả những lượt không thành công.

### 8.3. Chỉ giữ những lượt thành công là một phân phối khác

Nếu chỉ xét những lượt đã thành công trong giới hạn m, phân phối có điều kiện là:

\[
P(N=k\mid N\le m)
=\frac{q^{k-1}p}{1-q^m},
\qquad k=1,\ldots,m.
\]

Đây không phải PMF của L. Cách lấy dữ liệu “chỉ những lượt thành công” đã loại bỏ các lượt thất bại toàn bộ và đổi mẫu số.

## 9. Số lần chờ và thời gian chờ không luôn giống nhau

N đếm lần thử, không trực tiếp đo thời gian vật lý.

Nếu mỗi lần thử tốn đúng d đơn vị thời gian và các lần nối tiếp ngay nhau, thời gian đến lúc hoàn tất lần thành công là:

\[
T=dN.
\]

Do đó:

\[
\mathbb E[T]=\frac dp,
\qquad
\operatorname{Var}(T)=d^2\frac{q}{p^2}.
\]

Nếu giữa các lần có độ trễ tăng dần hoặc chi phí mỗi lần khác nhau, không được dùng một hệ số d cố định mà chưa mô hình hóa thêm.

### 9.1. Chi phí tăng theo số lần thử

Giả sử lần k, nếu được thực hiện, tốn chi phí cố định \(c_k\ge0\). Tổng chi phí tới thành công là:

\[
C=\sum_{k=1}^{N}c_k
=\sum_{k=1}^{\infty}c_k\mathbf 1_{\{N\ge k\}}.
\]

Vì các số hạng không âm:

\[
\boxed{\mathbb E[C]=\sum_{k=1}^{\infty}c_kq^{k-1}.}
\]

Nếu \(c_k=c\,r^{k-1}\), với \(c>0\), \(r>0\), thì:

\[
\mathbb E[C]=c\sum_{k=1}^{\infty}(rq)^{k-1}.
\]

Kỳ vọng bằng \(c/(1-rq)\) khi \(rq<1\), nhưng bằng \(+\infty\) khi \(rq\ge1\). Vì vậy, số lần thử kỳ vọng hữu hạn không tự bảo đảm tổng chi phí kỳ vọng hữu hạn nếu chi phí tăng quá nhanh và không có giới hạn thử.

Tính không nhớ của số lần thử không có nghĩa thời gian hoặc chi phí còn lại cũng không nhớ khi cách tính thời gian hoặc chi phí phụ thuộc chỉ số lần thử.

## 10. Khi nào mô hình hình học không phù hợp?

### 10.1. Xác suất thành công thay đổi theo lịch sử

Gọi \(p_k\) là xác suất thành công ở lần k khi biết các lần trước đều thất bại. Theo quy tắc chuỗi, khi các điều kiện xác định:

\[
P(N=k)=\left(\prod_{i=1}^{k-1}(1-p_i)\right)p_k,
\]

\[
P(N>n)=\prod_{i=1}^{n}(1-p_i).
\]

Nếu các \(p_k\) khác nhau trên những tiền tố có xác suất dương, không còn công thức hình học với một tham số cố định p.

Ví dụ, lấy thẻ không hoàn lại để chờ thẻ đỏ. Sau mỗi thẻ không đỏ, thành phần hộp thay đổi, nên xác suất đỏ ở lần tiếp theo thay đổi. Đây không phải mô hình hình học chuẩn.

### 10.2. Thành công là điều kiện khác

Phân phối hình học chờ **thành công đầu tiên**. Nếu muốn chờ thành công thứ hai hoặc thứ r, phải dùng một mô hình khác thích hợp, không thay tùy ý một số mũ trong PMF hình học.

Nếu số lần thực hiện được cố định từ đầu và cần đếm bao nhiêu thành công trong số đó, đại lượng tự nhiên là số đếm nhị thức dưới giả định độc lập cùng tham số. Nó khác với số lần chờ có số bước thay đổi.

| Câu hỏi | Đại lượng |
|---|---|
| Trong n lần thử có bao nhiêu thành công? | Số thành công trong số lần cố định |
| Phải thử bao nhiêu lần để có thành công đầu tiên? | Số lần chờ hình học |
| Được thử tối đa m lần thì thực sự dùng bao nhiêu lần? | \(L=\min(N,m)\) |

### 10.3. Các trường hợp p bằng 0 hoặc 1

- Nếu \(p=1\), luôn thành công ngay: \(N=1\), \(K=0\).
- Nếu \(p=0\), không có thành công ở bất kỳ lần hữu hạn nào. Không có một PMF chuẩn hóa trên các số nguyên dương cho thời điểm thành công; nếu mô hình mở rộng cho phép, đặt \(N=+\infty\).

Các công thức có log hoặc điều kiện chia cho xác suất phải được xử lý riêng ở những biên này.

## 11. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Không nêu đếm lần thử hay đếm thất bại | Lệch tập giá trị và số mũ | Định nghĩa N hoặc K bằng lời trước |
| Viết \(P(N=k)=q^kp\) cho N bắt đầu từ 1 | Đếm thừa một thất bại | Dùng \(q^{k-1}p\) |
| Nhầm \(N>n\) với \(N\ge n\) | Lệch một lần thử trong xác suất đuôi | Dịch điều kiện thành số thất bại trước |
| Dùng hình học chỉ vì “có thử lại” | Thiếu giả định về xác suất có điều kiện | Kiểm tra xác suất thành công sau các thất bại |
| Coi kỳ vọng \(1/p\) là thời hạn chắc chắn | Bỏ qua đuôi phân phối | Tính xác suất tích lũy hoặc ngưỡng mong muốn |
| Cắt PMF ở m mà bỏ phần chưa thành công | Tổng khối nhỏ hơn 1 | Gộp đúng hai trường hợp tại \(L=m\) |
| Nhầm chỉ ghi lượt thành công với mọi lượt chạy | Thay đổi điều kiện và mẫu số | Dùng PMF có điều kiện khi dữ liệu đã lọc |
| Đổi lần thử thành thời gian mà bỏ qua độ trễ | Sai đại lượng cần dự báo | Định nghĩa thời lượng hoặc chi phí từng bước |
| Giữ nguyên chiều bất đẳng thức khi chia cho \(\log q\) | \(\log q\) âm | Đổi chiều và làm tròn lên |

## 12. Bài tập tự kiểm tra

### Bài 1: Thành công đúng lần thứ ba

Mỗi lần thử độc lập có xác suất thành công 0.4. N đếm số lần thử tới thành công đầu tiên. Tính \(P(N=3)\) và \(P(N\le3)\).

**Lời giải:**

\[
P(N=3)=0.6^2\cdot0.4=0.144,
\]

\[
P(N\le3)=1-0.6^3=0.784.
\]

### Bài 2: Đổi quy ước đếm

Với \(p=0.25\), K đếm số thất bại trước thành công đầu tiên. Tính \(P(K=2)\), \(\mathbb E[K]\) và \(\mathbb E[N]\).

**Lời giải:**

\[
P(K=2)=0.75^2\cdot0.25=0.140625,
\]

\[
\mathbb E[K]=\frac{0.75}{0.25}=3,
\qquad\mathbb E[N]=\frac1{0.25}=4.
\]

### Bài 3: Không nhớ

N có phân phối hình học theo quy ước bắt đầu từ 1, \(p=0.3\). Biết đã thất bại năm lần, xác suất cần hơn hai lần nữa mới thành công là bao nhiêu?

**Lời giải:**

\[
P(N>7\mid N>5)=P(N>2)=0.7^2=0.49.
\]

### Bài 4: Giới hạn số lần thử

Với \(p=0.5\), chỉ thử tối đa ba lần. Tính PMF của số lần thực hiện L và xác suất không thành công.

**Lời giải:**

\[
P(L=1)=0.5,\quad P(L=2)=0.25,\quad P(L=3)=0.25.
\]

Xác suất không thành công là \(0.5^3=0.125\), chỉ là một phần khối tại \(L=3\). Phần còn lại là thành công đúng lần 3, cũng có xác suất 0.125.

### Bài 5: Ngưỡng xác suất

Với \(p=0.5\), cần tối thiểu bao nhiêu lần để xác suất đã thành công ít nhất 0.95?

**Lời giải:** Cần \(0.5^m\le0.05\). Vì \(0.5^4=0.0625\) và \(0.5^5=0.03125\), đáp án là 5 lần.

### Bài 6: Kiểm tra giả định

Một hộp có hai thẻ đỏ, ba thẻ xanh. Lấy không hoàn lại cho đến thẻ đỏ đầu tiên. Có thể dùng hình học với \(p=2/5\) không?

**Lời giải:** Không. Sau khi lần đầu lấy xanh, hộp còn hai đỏ và hai xanh, nên xác suất đỏ ở lần tiếp theo là \(1/2\), khác \(2/5\). Xác suất có điều kiện thay đổi theo lịch sử.

## 13. Các điểm cần ghi nhớ

Phân phối hình học mô tả số lần chờ thành công đầu tiên khi xác suất thành công có điều kiện trên lịch sử thất bại luôn giữ một giá trị p; mô hình các phép thử độc lập cùng tham số bảo đảm điều đó. Quy ước đếm số lần thử cho PMF \(q^{k-1}p\) trên các số nguyên dương; quy ước đếm số thất bại cho PMF \(q^kp\) trên các số nguyên không âm.

Tính không nhớ cho biết phần số lần chờ còn lại sau những thất bại có cùng phân phối ban đầu. Kỳ vọng số lần thử bằng \(1/p\), nhưng không phải thời hạn bảo đảm; các xác suất đuôi mới trả lời khả năng còn phải tiếp tục sau một ngưỡng.

Khi có giới hạn thử, lọc riêng các lượt thành công hoặc gán thời gian và chi phí thay đổi theo từng lần, cần định nghĩa một biến mới và tính theo mô hình đó. Giữ rõ đại lượng đang đếm là điều kiện để dùng đúng các công thức hình học.