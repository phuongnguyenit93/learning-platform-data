# Phân phối nhị thức âm và quy ước đếm

Một quy trình thử lặp lại cho đến khi thu được ba kết quả hợp lệ. Ta có thể hỏi tổng cộng phải thử bao nhiêu lần, hoặc trước khi dừng đã có bao nhiêu lần không hợp lệ. Hai câu hỏi chỉ khác nhau một hằng số, nhưng dẫn đến hai công thức có miền giá trị khác nhau.

**Phân phối nhị thức âm** mô tả những đại lượng thời gian chờ và số lần thất bại như vậy trong một dãy phép thử Bernoulli độc lập có xác suất thành công cố định. Khó khăn thường gặp không nằm ở phép tính mà ở việc xác định chính xác biến đang đếm gì và tham số \(p\) thuộc kết quả nào.

Trong chương **Phân phối xác suất**, bài học này xây dựng hai quy ước đếm song song, suy ra các công thức bằng tổ hợp và liên hệ chúng với phân phối hình học, nhị thức và chi phí thuật toán lặp.

## 1. Cơ chế phép thử và hai biến khác nhau

Xét một dãy phép thử độc lập tương hỗ. Mỗi lần:

- Thành công với xác suất \(p\).
- Thất bại với xác suất \(q=1-p\).

Trong phần chính, giả sử:

\[
r\in\{1,2,3,\ldots\},\qquad 0<p<1.
\]

Quy trình dừng ngay khi có thành công thứ \(r\).

Định nghĩa:

\[
T=\text{tổng số phép thử đến và gồm thành công thứ }r,
\]

\[
K=\text{số thất bại trước thành công thứ }r.
\]

Khi dừng, đã có đúng \(r\) thành công. Vì vậy:

\[
\boxed{T=K+r.}
\]

Miền giá trị khác nhau:

\[
T\in\{r,r+1,r+2,\ldots\},
\]

\[
K\in\{0,1,2,
\ldots\}.
\]

Cả hai thường được gọi là biến nhị thức âm, tùy tài liệu. Vì vậy, ký hiệu tên phân phối chưa đủ: cần viết rõ định nghĩa biến và miền giá trị.

### Ví dụ một lần chạy

Với \(r=3\), chuỗi kết quả:

```text
thành công, thất bại, thành công, thất bại, thành công
```

cho:

\[
T=5,\qquad K=2.
\]

Phép thử cuối luôn là thành công. Đây là chi tiết quyết định hệ số tổ hợp trong công thức xác suất.

## 2. Quy ước đếm tổng số phép thử

Cần tính \(P(T=t)\), với \(t\ge r\).

Biến cố \(T=t\) có nghĩa:

1. Trong \(t-1\) phép thử đầu có đúng \(r-1\) thành công.
2. Phép thử thứ \(t\) là thành công.

Không chỉ yêu cầu có \(r\) thành công trong \(t\) phép thử: thành công thứ \(r\) phải nằm đúng ở cuối.

### 2.1. Đếm vị trí thành công

Trong \(t-1\) vị trí đầu, chọn \(r-1\) vị trí thành công:

\[
\binom{t-1}{r-1}
\]

cách. Vị trí cuối đã được cố định là thành công.

Mỗi dãy hợp lệ có:

- \(r\) thành công.
- \(t-r\) thất bại.

Do độc lập, xác suất của mỗi dãy là \(p^rq^{t-r}\). Cộng các dãy rời nhau:

\[
\boxed{
P(T=t)=\binom{t-1}{r-1}p^r(1-p)^{t-r},
\qquad t=r,r+1,\ldots.
}
\]

Với \(t<r\), xác suất bằng 0: không thể đạt \(r\) thành công bằng ít hơn \(r\) phép thử.

### 2.2. Vì sao không dùng \(\binom tr\)?

\(\binom tr\) cho phép thành công thứ \(r\) xuất hiện trước vị trí \(t\), rồi các vị trí sau đó thất bại. Các chuỗi như vậy có đúng \(r\) thành công trong \(t\) lần, nhưng quy trình đã dừng sớm hơn.

Việc cố định lần cuối là thành công làm hệ số đúng trở thành \(\binom{t-1}{r-1}\).

## 3. Quy ước đếm số thất bại

Vì \(K=T-r\), thay \(t=k+r\) vào công thức trên:

\[
\boxed{
P(K=k)=\binom{k+r-1}{r-1}p^r(1-p)^k,
\qquad k=0,1,2,\ldots.
}
\]

Có thể viết hệ số tương đương:

\[
\binom{k+r-1}{r-1}=\binom{k+r-1}{k}.
\]

Ý nghĩa của từng phần:

- \(k+r-1\): số phép thử trước lần thành công cuối.
- \(r-1\): số thành công nằm trong phần trước đó.
- \(p^r\): xác suất của toàn bộ \(r\) thành công.
- \((1-p)^k\): xác suất của \(k\) thất bại.

### Bảng đối chiếu hai quy ước

| Đặc điểm | Tổng phép thử \(T\) | Số thất bại \(K\) |
|---|---|---|
| Điều được đếm | Cả thành công và thất bại đến lúc dừng | Chỉ thất bại trước lúc dừng |
| Giá trị nhỏ nhất | \(r\) | 0 |
| Liên hệ | \(T=K+r\) | \(K=T-r\) |
| Khối xác suất | \(\binom{t-1}{r-1}p^rq^{t-r}\) | \(\binom{k+r-1}{r-1}p^rq^k\) |

Chúng mô tả cùng quá trình, nhưng không phải cùng một biến số. Dùng công thức của \(K\) cho một câu hỏi về \(T\) mà không dịch chỉ số sẽ làm sai kết quả.

## 4. Ví dụ số: chờ ba thành công

Mỗi lần thử thành công độc lập với xác suất:

\[
p=0{,}4,\qquad q=0{,}6,
\]

và dừng ở thành công thứ ba, tức \(r=3\).

### 4.1. Có đúng hai thất bại trước khi dừng

\[
\begin{aligned}
P(K=2)
&=\binom{2+3-1}{3-1}(0{,}4)^3(0{,}6)^2\\
&=\binom42\cdot0{,}064\cdot0{,}36\\
&=0{,}13824.
\end{aligned}
\]

Sự kiện này tương đương \(T=5\), nên:

\[
P(T=5)=0{,}13824.
\]

### 4.2. Một phần bảng phân bố

| Thất bại \(k\) | Tổng phép thử \(t=k+3\) | Xác suất |
|---:|---:|---:|
| 0 | 3 | \(0{,}064\) |
| 1 | 4 | \(0{,}1152\) |
| 2 | 5 | \(0{,}13824\) |
| 3 | 6 | \(0{,}13824\) |
| 4 | 7 | \(0{,}124416\) |

Bảng chỉ liệt kê các giá trị đầu. Phân bố còn kéo dài vô hạn; không được chuẩn hóa lại riêng những hàng này rồi xem chúng là toàn bộ mô hình.

### 4.3. So sánh với đúng ba thành công trong năm lần

Nếu \(S_5\) đếm thành công trong năm phép thử cố định, thì:

\[
P(S_5=3)=\binom53(0{,}4)^3(0{,}6)^2=0{,}2304.
\]

Giá trị này khác \(P(T=5)\). Trong \(S_5=3\), thành công thứ ba có thể đến ở lần thứ 3, 4 hoặc 5. Trong \(T=5\), nó bắt buộc đến ở lần thứ 5.

## 5. Liên hệ với phân phối hình học

Khi \(r=1\), ta chờ thành công đầu tiên.

Theo quy ước tổng phép thử:

\[
P(T=t)=p(1-p)^{t-1},\qquad t=1,2,\ldots.
\]

Theo quy ước số thất bại:

\[
P(K=k)=p(1-p)^k,\qquad k=0,1,2,\ldots.
\]

Đây là hai quy ước quen thuộc của phân phối hình học, với \(T=K+1\).

### 5.1. Tách thành các khoảng chờ giữa những thành công

Gọi \(W_i\) là số phép thử từ sau thành công thứ \(i-1\) đến và gồm thành công thứ \(i\). Với \(i=1\), bắt đầu từ phép thử đầu tiên.

Do các phép thử Bernoulli độc lập và có cùng \(p\):

\[
W_1,\ldots,W_r
\]

là các biến hình học độc lập, cùng phân bố trên \(\{1,2,\ldots\}\), và:

\[
\boxed{T=W_1+\cdots+W_r.}
\]

Để thấy tính độc lập của các khoảng chờ, với các số nguyên dương \(w_1,\ldots,w_r\), sự kiện các khoảng chờ bằng những giá trị này xác định các khối thất bại rồi thành công liên tiếp. Xác suất chung là:

\[
\prod_{i=1}^{r}p(1-p)^{w_i-1},
\]

tách thành tích các khối xác suất riêng.

### 5.2. Vì sao cuối cùng đạt đủ thành công với xác suất 1?

Với một khoảng chờ hình học:

\[
P(W_i>m)=q^m\longrightarrow0
\]

khi \(m\to\infty\), vì \(0\le q<1\). Mỗi khoảng chờ hữu hạn với xác suất 1. Tổng của \(r\) khoảng hữu hạn cũng hữu hạn với xác suất 1.

Nhờ vậy các khối xác suất của \(T\), hoặc tương đương của \(K\), cộng lại bằng 1. Điều này không nói có một cận hữu hạn chắc chắn cho mọi lần chạy khi \(0<p<1\); thời gian chờ có thể lớn tùy ý.

## 6. Kỳ vọng và phương sai theo từng quy ước

Một biến hình học \(W\) đếm tổng phép thử tới thành công đầu có:

\[
\mathbb E[W]=\frac1p,
\qquad
\operatorname{Var}(W)=\frac{1-p}{p^2}.
\]

Chẳng hạn, công thức trung bình suy ra từ tổng xác suất đuôi:

\[
\mathbb E[W]=\sum_{m=0}^{\infty}P(W>m)
=\sum_{m=0}^{\infty}q^m=\frac1p.
\]

Công thức phương sai thu được bằng cách tính moment bậc hai từ các tổng hình học; tương ứng:

\[
\mathbb E[W^2]=\frac{2-p}{p^2}.
\]

Vì \(T\) là tổng \(r\) khoảng chờ độc lập:

\[
\boxed{\mathbb E[T]=\frac rp,}
\]

\[
\boxed{\operatorname{Var}(T)=\frac{r(1-p)}{p^2}.}
\]

Do \(K=T-r\):

\[
\boxed{\mathbb E[K]=\frac{r(1-p)}p,}
\]

\[
\boxed{\operatorname{Var}(K)=\frac{r(1-p)}{p^2}.}
\]

Hai biến khác trung bình đúng \(r\), nhưng có cùng phương sai vì trừ hằng số không thay đổi độ dao động.

### Áp dụng vào ví dụ

Với \(r=3,p=0{,}4\):

\[
\mathbb E[T]=7{,}5,
\qquad
\mathbb E[K]=4{,}5,
\]

\[
\operatorname{Var}(T)=\operatorname{Var}(K)=11{,}25.
\]

Các biến chỉ nhận số nguyên nhưng kỳ vọng có thể không nguyên. Trung bình 7,5 phép thử không có nghĩa một lần chạy thực hiện nửa phép thử.

## 7. CDF và mối liên hệ với nhị thức

Gọi \(S_n\) là số thành công trong \(n\) phép thử đầu. Khi đó:

\[
S_n\sim\operatorname{Bin}(n,p).
\]

Đạt thành công thứ \(r\) trong không quá \(n\) phép thử tương đương đã có ít nhất \(r\) thành công trong \(n\) lần:

\[
\boxed{\{T\le n\}=\{S_n\ge r\}.}
\]

Với \(n\ge r\):

\[
\boxed{
P(T\le n)
=\sum_{j=r}^{n}\binom njp^j(1-p)^{n-j}
=1-\sum_{j=0}^{r-1}\binom njp^j(1-p)^{n-j}.
}
\]

Tương tự:

\[
\boxed{P(T>n)=P(S_n\le r-1).}
\]

Với \(n<r\), \(P(T\le n)=0\).

### 7.1. Chuyển sang quy ước số thất bại

Với số nguyên \(k\ge0\):

\[
\boxed{
P(K\le k)=P(T\le k+r)
=P(S_{k+r}\ge r).
}
\]

Cần cộng thêm \(r\) khi chuyển ngưỡng từ số thất bại sang tổng số phép thử.

### 7.2. Ví dụ hoàn thành trong năm lần

Với \(r=3,p=0{,}4\):

\[
\begin{aligned}
P(T\le5)
&=P(T=3)+P(T=4)+P(T=5)\\
&=0{,}064+0{,}1152+0{,}13824\\
&=0{,}31744.
\end{aligned}
\]

Đây cũng là \(P(K\le2)\) và \(P(S_5\ge3)\).

Không được thay \(P(S_5\ge3)\) bằng \(P(S_5=3)\), vì trong năm lần có thể đạt bốn hoặc năm thành công; các trường hợp đó cũng đã đạt thành công thứ ba trước hạn.

## 8. Chọn ngân sách phép thử và xử lý giới hạn dừng

Nếu muốn xác suất đạt đủ \(r\) thành công trong \(n\) phép thử ít nhất là \(1-\delta\), cần:

\[
P(T>n)\le\delta.
\]

Theo quan hệ với nhị thức, ta tìm số nguyên \(n\ge r\) sao cho:

\[
\sum_{j=0}^{r-1}\binom njp^j(1-p)^{n-j}\le\delta.
\]

Xác suất hoàn thành không giảm khi tăng \(n\), nên có thể tìm ngưỡng bằng cách tăng ngân sách hoặc tìm kiếm theo tính đơn điệu. Không dùng kỳ vọng \(r/p\) như một bảo đảm rằng gần như mọi lần chạy đều kết thúc trước ngưỡng đó.

### 8.1. Đặt giới hạn làm thay đổi biến quan sát

Một chương trình thực tế có thể dừng sau tối đa \(N\) lần thử. Khi đó:

- Nếu đạt đủ thành công, ghi được giá trị thật của \(T\).
- Nếu chưa đạt đủ, ta chỉ biết \(T>N\).

Đại lượng “số lần thực sự đã chạy” là \(\min(T,N)\), không còn có phân bố giống \(T\). Nó có thể có khối xác suất lớn ở \(N\) do mọi lần chưa hoàn thành đều bị chặn tại đó.

Nếu chỉ giữ các lần chạy hoàn thành trước hạn rồi phân tích như dữ liệu nhị thức âm đầy đủ, ta đang quan sát một phân bố có điều kiện theo \(T\le N\). Các lần chờ lâu đã bị loại đi, nên không thể bỏ qua cơ chế chọn này.

## 9. Nhị thức âm không có tính không nhớ tổng quát

Với \(r=1\), thời gian chờ hình học có tính không nhớ: nếu các lần trước đều thất bại, phần chờ tiếp theo có cùng cơ chế như lúc đầu.

Với \(r>1\), trạng thái còn phụ thuộc số thành công đã tích lũy. Sau một lịch sử có \(s<r\) thành công, cần thêm \(r-s\) thành công, không phải bắt đầu lại từ \(r\).

Do các phép thử tương lai độc lập với lịch sử, số phép thử còn lại có phân bố thời gian chờ nhị thức âm với mục tiêu \(r-s\) và cùng \(p\).

Nhưng nếu chỉ biết “chưa hoàn thành sau \(n\) lần”, ta chưa biết chính xác \(s\). Phần chờ còn lại có thể là hỗn hợp của nhiều trạng thái. Không chuyển tính không nhớ của hình học sang mọi phân phối nhị thức âm.

## 10. Những quy ước tham số khác cần nhận biết

### 10.1. Đếm thành công trước một số thất bại cố định

Một tài liệu có thể định nghĩa \(J\) là số **thành công** trước thất bại thứ \(r\), vẫn dùng \(p\) là xác suất thành công mỗi lần.

Khi đó kết quả làm dừng là thất bại, nên:

\[
\boxed{
P(J=j)=\binom{j+r-1}{j}(1-p)^rp^j,
\qquad j=0,1,2,\ldots.
}
\]

Trung bình:

\[
\mathbb E[J]=\frac{rp}{1-p}.
\]

Đây là cùng họ công thức sau khi đổi tên thành công–thất bại, nhưng tham số xuất hiện ở hai vị trí đã đổi vai trò.

Với \(r=3,p=0{,}4\):

- Thất bại trước ba thành công: trung bình \(4{,}5\).
- Thành công trước ba thất bại: trung bình 2.
- Tổng phép thử đến ba thành công: trung bình \(7{,}5\).

Cùng hai con số \(r,p\), ba câu hỏi tạo ba trung bình khác nhau. Tên biến và ý nghĩa tham số là thông tin bắt buộc.

### 10.2. Tham số trung bình và độ phân tán

Với quy ước \(K\) đếm thất bại trước \(r\) thành công, đặt:

\[
\mu=\mathbb E[K]=\frac{r(1-p)}p.
\]

Giải theo \(p\):

\[
p=\frac r{r+\mu}.
\]

Phương sai viết thành:

\[
\boxed{\operatorname{Var}(K)=\mu+\frac{\mu^2}{r}.}
\]

Với \(0<p<1\), phương sai của \(K\) lớn hơn trung bình của nó. Đây là một lý do họ phân bố này xuất hiện trong mô hình số đếm có độ phân tán lớn.

Tính chất so sánh phương sai với trung bình đang nói về **số thất bại \(K\)**. Không áp nguyên câu đó cho \(T=K+r\), vì trung bình đã đổi nhưng phương sai giữ nguyên.

Trong mô hình thống kê mở rộng, tham số dạng \(r\) còn có thể là số thực dương, không nhất thiết nguyên. Khi đó cách hiểu “dừng ở thành công thứ \(r\)” không còn trực tiếp phù hợp; tham số đóng vai trò hình dạng hoặc độ phân tán. Bài học này xây dựng diễn giải phép thử cho \(r\) nguyên dương.

### 10.3. Đọc công thức thay vì đoán theo tên

Khi dùng một tài liệu hoặc công cụ tính toán, cần kiểm tra:

- Biến đếm tổng phép thử hay chỉ một loại kết quả?
- Giá trị nhỏ nhất là 0 hay \(r\)?
- \(p\) là xác suất của kết quả được đếm hay kết quả làm dừng?
- Số mũ \(r\) gắn với \(p\) hay \(1-p\)?
- Công thức trung bình là \(r/p\), \(r(1-p)/p\) hay một tham số hóa khác?

Không suy quy ước chỉ từ tên “negative binomial” hoặc một chữ viết tắt.

## 11. Trường hợp biên và giả thiết mô hình

### 11.1. \(p=1\)

Mọi lần đều thành công, nên:

\[
T=r,\qquad K=0
\]

với xác suất 1. Các biến có phương sai 0. Đây là trường hợp suy biến và có thể xử lý trực tiếp.

### 11.2. \(p=0\)

Với \(r\ge1\), không bao giờ có thành công. Không có thời gian dừng hữu hạn và không có một phân bố xác suất đầy đủ trên các số nguyên hữu hạn theo công thức chính.

Có thể mô hình hóa \(T=+\infty\) trong một không gian giá trị mở rộng, nhưng phải nêu rõ. Không gán mọi khối hữu hạn bằng 0 rồi cho rằng chúng tạo thành một phân bố có tổng bằng 1.

### 11.3. Mục tiêu \(r=0\)

Trong bài, \(r\ge1\). Nếu một ứng dụng cho phép mục tiêu bằng 0, có thể định nghĩa quy trình dừng ngay, \(T=K=0\). Đó là một mở rộng quy ước riêng, không phải thay \(r=0\) một cách máy móc vào hệ số \(\binom{k+r-1}{r-1}\).

### 11.4. Xác suất thay đổi hoặc phụ thuộc

Nếu mỗi lần thử có xác suất thành công khác nhau, hoặc các lần chịu một trạng thái lỗi chung, thời gian chờ nói chung không còn có công thức nhị thức âm với \(p\) cố định.

Lấy mẫu không hoàn lại từ một tập hữu hạn cũng làm các lần thử phụ thuộc và số thành công khả dụng bị giới hạn. Cần mô hình tương ứng thay vì áp công thức cho một dãy Bernoulli độc lập vô hạn.

## 12. Liên hệ với chi phí thuật toán lặp

Giả sử mỗi phép thử tốn đúng \(c\) đơn vị chi phí và có chi phí khởi tạo cố định \(b\). Nếu cần \(r\) kết quả hợp lệ để dừng, chi phí là:

\[
C=b+cT.
\]

Khi các giả thiết nhị thức âm đúng:

\[
\mathbb E[C]=b+c\frac rp,
\]

\[
\operatorname{Var}(C)=c^2\frac{r(1-p)}{p^2}.
\]

Nếu dùng nhầm \(K\) thay cho \(T\), ta bỏ mất chi phí của đúng \(r\) phép thử thành công, tức bỏ thiếu \(cr\).

Nếu chi phí thành công và thất bại khác nhau, chẳng hạn \(c_s\) và \(c_f\), thì khi dừng:

\[
C=b+rc_s+Kc_f.
\]

Mô hình này dùng trực tiếp số thất bại và số thành công cố định. Nếu chi phí từng lần còn biến thiên theo yếu tố khác, cần đưa thêm các biến ngẫu nhiên tương ứng thay vì coi chi phí mỗi lần là hằng số.

## 13. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Không ghi biến đếm gì | Cần phân biệt \(T\) tổng phép thử và \(K\) số thất bại. |
| Dùng \(\binom tr\) cho \(P(T=t)\) | Lần cuối đã cố định là thành công; dùng \(\binom{t-1}{r-1}\). |
| Dùng miền \(0,1,2,\ldots\) cho tổng phép thử | Tổng phép thử ít nhất là \(r\). |
| Lấy trung bình \(r/p\) cho số thất bại | Đó là trung bình của \(T\); \(K\) có trung bình \(r(1-p)/p\). |
| Đồng nhất \(T=n\) với đúng \(r\) thành công trong \(n\) lần | \(T=n\) còn yêu cầu thành công thứ \(r\) nằm đúng ở lần cuối. |
| Chuyển \(K\le k\) thành \(T\le k\) | Phải chuyển thành \(T\le k+r\). |
| Gán tính không nhớ cho mọi \(r\) | Cần theo dõi số thành công đã có; hình học là trường hợp đặc biệt \(r=1\). |
| Bỏ các lần hết hạn rồi xem dữ liệu là phân bố đầy đủ | Đó là dữ liệu đã được chọn hoặc bị chặn theo một quy tắc. |
| Cho rằng phương sai lớn hơn trung bình đúng cho mọi quy ước | Tính chất này áp dụng cho quy ước số thất bại đang xét. |

## 14. Bài tập tự kiểm tra

### Bài 1: Đổi quy ước

Dừng ở thành công thứ tư. Một lần chạy có tổng 9 phép thử. Số thất bại là bao nhiêu?

**Gợi ý đối chiếu:** \(K=T-r=9-4=5\).

### Bài 2: Tính khối xác suất

Mỗi lần thành công độc lập với xác suất \(1/2\). Dừng ở thành công thứ hai. Tính xác suất tổng số phép thử bằng 4.

**Gợi ý đối chiếu:**

\[
P(T=4)=\binom31\left(\frac12\right)^2\left(\frac12\right)^2=\frac3{16}.
\]

### Bài 3: Kỳ vọng và phương sai

Với \(r=2,p=1/2\), tính trung bình và phương sai theo cả hai quy ước.

**Gợi ý đối chiếu:** \(\mathbb E[T]=4\), \(\mathbb E[K]=2\). Cả hai có phương sai bằng 4.

### Bài 4: Hoàn thành trước hạn

Với \(r=2,p=1/2\), tính \(P(T\le3)\) qua phân phối nhị thức.

**Gợi ý đối chiếu:** Cần ít nhất hai thành công trong ba lần, nên xác suất bằng \((\binom32+\binom33)/2^3=1/2\).

### Bài 5: Đổi vai trò thành công–thất bại

Mỗi lần thành công với xác suất 0,25. Một biến đếm số thành công trước thất bại thứ ba. Có dùng công thức trung bình \(3(1-0{,}25)/0{,}25\) không?

**Gợi ý đối chiếu:** Không. Kết quả làm dừng là thất bại, xác suất 0,75. Trung bình số thành công là \(3\cdot0{,}25/0{,}75=1\).

### Bài 6: Giới hạn phép thử

Một chương trình cần ba thành công nhưng dừng cưỡng bức sau mười lần. Nếu chưa đủ ba thành công, có được ghi “\(T=10\)” như một lần hoàn thành ở phép thử thứ mười không?

**Gợi ý đối chiếu:** Không. Ta chỉ biết thời gian cần để hoàn thành thỏa \(T>10\). Số lần thực sự chạy là 10, nhưng đó là biến bị chặn \(\min(T,10)\), khác thời gian hoàn thành \(T\).

## 15. Những điều cần nắm vững

Nhị thức âm mô tả quá trình Bernoulli độc lập có xác suất không đổi, dừng ở thành công thứ \(r\). Hai quy ước phổ biến là tổng phép thử \(T\) và số thất bại \(K\), liên hệ bởi \(T=K+r\).

Lần cuối luôn là thành công, nên công thức dùng \(\binom{t-1}{r-1}\) hoặc \(\binom{k+r-1}{r-1}\). Hai biến có trung bình khác nhau nhưng cùng phương sai. Với \(r=1\), ta thu được hai quy ước của phân phối hình học.

Để tránh nhầm, cần kiểm tra miền giá trị, kết quả được đếm, kết quả làm dừng và ý nghĩa của \(p\). Khi có giới hạn thử, xác suất thay đổi hoặc phụ thuộc giữa các lần, phải điều chỉnh mô hình trước khi dùng công thức cho chi phí hoặc xác suất hoàn thành.