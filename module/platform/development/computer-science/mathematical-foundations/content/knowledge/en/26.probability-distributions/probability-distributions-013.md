# Lựa chọn phân phối từ cơ chế sinh dữ liệu

Cùng là số lỗi, một đại lượng có thể được mô hình hóa bằng nhị thức, Poisson hoặc một phân phối khác. Cùng là thời gian chờ, một biến có thể là hình học khi đếm lượt thử, nhưng là mũ khi đo thời gian liên tục dưới một cơ chế phát sinh khác.

Tên của đại lượng chưa quyết định phân phối. Điều quan trọng là **quá trình nào tạo ra giá trị đó**, những gì được giữ cố định, điều gì làm phép thử dừng và các kết quả phụ thuộc nhau ra sao.

Trong chương **Phân phối xác suất**, bài học này xây dựng một quy trình lựa chọn mô hình từ cơ chế sinh dữ liệu. Mục tiêu là kết nối định nghĩa biến ngẫu nhiên với phép đếm, giả thiết độc lập và các mô hình thường gặp, đồng thời phân biệt phân phối đúng theo giả thiết với một xấp xỉ có chủ đích.

## 1. Bắt đầu bằng biến ngẫu nhiên, không bắt đầu bằng tên phân phối

Trước khi chọn một phân phối, hãy mô tả một lần quan sát đầy đủ và định nghĩa đại lượng cần đo.

Ví dụ, với một thuật toán thử tìm lời giải:

- \(X\): số lần thành công trong đúng 20 lần thử.
- \(T\): số lần thử đến thành công đầu tiên.
- \(K\): số thất bại trước thành công thứ ba.
- \(C\): thời gian thực tế đến khi chương trình kết thúc.

Bốn biến đều liên quan đến “thử tìm lời giải” nhưng không nhất thiết có cùng phân phối. Biến thứ nhất có số lần thử cố định, hai biến tiếp theo dùng quy tắc dừng, còn biến cuối có thể cần mô hình chi phí của từng lần và thời gian chờ ngoài thuật toán.

Một mô tả tốt thường trả lời được:

\[
\text{Với kết quả đầy đủ }\omega,\text{ giá trị }X(\omega)\text{ được tính ra sao?}
\]

Sau đó mới xét cơ chế sinh \(\omega\) có dẫn đến một họ phân phối quen thuộc hay không.

## 2. Những câu hỏi quyết định mô hình

Có thể dùng các câu hỏi sau như một chuỗi suy luận.

### 2.1. Giá trị là loại nào?

- **Chỉ báo 0–1:** có lỗi hay không, thành công hay không.
- **Số đếm hữu hạn:** số thành công trong \(n\) lượt, không thể vượt \(n\).
- **Số đếm không có cận hữu hạn cố định:** số sự kiện trong một cửa sổ thời gian theo một mô hình phát sinh.
- **Số lượt chờ:** số lần thử đến một điều kiện dừng.
- **Đại lượng liên tục:** thời gian, độ dài, sai số đo.
- **Vector số đếm:** số lần từng loại kết quả xuất hiện.

Miền giá trị là một phép kiểm tra đầu tiên. Một biến chỉ nhận 0 hoặc 1 không có phân phối Poisson không suy biến. Một thời gian luôn không âm không có phân phối chuẩn chính xác với phương sai dương trên toàn đường số.

Tuy nhiên, miền giá trị chỉ loại bỏ các mô hình không phù hợp; nó thường chưa chọn được duy nhất một phân phối.

### 2.2. Điều gì được cố định trước?

- Số lần thử \(n\)?
- Khoảng quan sát dài \(t\)?
- Số thành công mục tiêu \(r\)?
- Kích thước quần thể \(N\) và số đối tượng loại quan tâm \(M\)?

Đổi đại lượng được cố định có thể đổi phân phối dù từng phép thử cơ bản vẫn như nhau.

### 2.3. Có hoàn lại, có độc lập và có cùng xác suất không?

Lấy không hoàn lại tạo phụ thuộc do quần thể thay đổi. Các phép thử chạy trên cùng hệ thống có thể chịu trạng thái chung. Xác suất thành công có thể đổi theo người dùng, thời gian hoặc cấu hình.

Không được suy độc lập chỉ từ việc các lần có tên khác nhau hoặc xảy ra ở những thời điểm khác nhau. Cũng không được suy cùng phân bố chỉ từ việc dùng cùng một đoạn mã.

### 2.4. Cơ chế có giữ thông tin hay gộp thông tin?

Đếm mọi lỗi thành một nhóm có thể cho biến nhị thức; phân biệt lỗi mạng, lỗi dữ liệu và hết hạn có thể cần vector đa thức. Chỉ ghi dữ liệu đã thành công trước thời hạn làm thay đổi phân bố quan sát so với toàn bộ lần chạy.

Việc chọn nhóm và quy tắc ghi nhận là một phần của cơ chế sinh dữ liệu được phân tích.

## 3. Bản đồ các mô hình thường gặp

Bảng sau là điểm khởi đầu. Mỗi dòng cần được đọc cùng giả thiết, không chỉ cùng tên đại lượng.

| Cơ chế và biến cần đo | Phân phối phù hợp theo giả thiết | Tham số chính |
|---|---|---|
| Một kết quả 0–1 | Bernoulli | Xác suất thành công \(p\) |
| Số thành công trong \(n\) phép thử độc lập, cùng \(p\) | Nhị thức | \(n,p\) |
| Số đếm từng loại trong \(n\) phép thử phân loại độc lập, cùng bộ xác suất | Đa thức | \(n,p_1,\ldots,p_k\) |
| Số lượt đến thành công đầu tiên trong dãy Bernoulli độc lập | Hình học | \(p\) và quy ước đếm |
| Số lượt hoặc số thất bại đến thành công thứ \(r\) | Nhị thức âm | \(r,p\) và quy ước đếm |
| Số đối tượng loại quan tâm khi lấy mẫu đều không hoàn lại | Siêu bội | \(N,M,n\) |
| Số sự kiện trong thời gian \(t\) của quá trình Poisson thuần nhất | Poisson | Trung bình \(\lambda t\) |
| Thời gian tới sự kiện tiếp theo trong quá trình đó | Mũ | Tốc độ \(\lambda\) |
| Chọn đều một phần tử từ tập hữu hạn | Đều rời rạc | Tập lựa chọn |
| Chọn thời điểm với xác suất tỷ lệ độ dài trên một khoảng | Đều liên tục | Hai đầu mút \(a<b\) |
| Tổng hoặc trung bình của nhiều đóng góp trong điều kiện giới hạn thích hợp | Có thể xấp xỉ chuẩn | Trung bình, phương sai và điều kiện xấp xỉ |

Không có dòng nào nói “mọi số đếm đều là Poisson” hoặc “mọi thời gian đều là mũ”. Mỗi phân phối gắn với một cơ chế cụ thể hoặc một phép xấp xỉ cần được giải thích.

## 4. Số lần thử cố định hay số thành công cố định?

Đây là một trong những phân biệt quan trọng nhất.

### 4.1. Cố định số phép thử: nhị thức

Thực hiện đúng \(n\) phép thử Bernoulli độc lập, mỗi lần thành công với xác suất \(p\). Đếm số thành công \(X\):

\[
X\sim\operatorname{Bin}(n,p),
\]

\[
P(X=k)=\binom nkp^k(1-p)^{n-k},\qquad k=0,\ldots,n.
\]

Kỳ vọng và phương sai:

\[
\mathbb E[X]=np,
\qquad
\operatorname{Var}(X)=np(1-p).
\]

Ví dụ, chạy đúng 10 phép thử độc lập với xác suất tìm được kết quả 0,2 mỗi lần. Số lần tìm được kết quả là nhị thức, bất kể ta có cần tất cả những kết quả đó hay không.

### 4.2. Cố định một thành công: hình học

Thử đến khi có thành công đầu tiên. Nếu \(T\) đếm cả lần thành công:

\[
P(T=t)=(1-p)^{t-1}p,
\qquad t=1,2,\ldots.
\]

Khi \(0<p\le1\):

\[
\mathbb E[T]=\frac1p.
\]

Nếu đếm số thất bại \(K=T-1\), miền giá trị bắt đầu từ 0 và trung bình là \((1-p)/p\). Đổi quy ước đếm phải đổi công thức tương ứng.

### 4.3. Cố định \(r\) thành công: nhị thức âm

Nếu \(T\) đếm tổng số lần đến và gồm thành công thứ \(r\):

\[
P(T=t)=\binom{t-1}{r-1}p^r(1-p)^{t-r},
\qquad t=r,r+1,\ldots.
\]

Nếu \(K=T-r\) đếm thất bại:

\[
P(K=k)=\binom{k+r-1}{r-1}p^r(1-p)^k.
\]

Với \(0<p<1\):

\[
\mathbb E[T]=\frac rp,
\qquad
\mathbb E[K]=\frac{r(1-p)}p.
\]

Cùng cơ chế Bernoulli, thay quy tắc dừng đã chuyển bài toán từ số thành công sang thời gian chờ. Không nên chọn nhị thức chỉ vì đề bài có từ “thành công”.

## 5. Có hoàn lại hay không: nhị thức và siêu bội

Một quần thể có \(N\) đối tượng, trong đó \(M\) đối tượng thuộc loại quan tâm. Lấy \(n\) đối tượng.

### 5.1. Lấy có hoàn lại và chọn độc lập, đều

Nếu sau mỗi lần lấy ta hoàn lại đối tượng, rồi chọn độc lập và đều từ toàn bộ quần thể, xác suất loại quan tâm luôn là:

\[
p=\frac MN.
\]

Số lần lấy được loại đó có phân phối nhị thức:

\[
X\sim\operatorname{Bin}\left(n,\frac MN\right).
\]

Hoàn lại chỉ khôi phục quần thể; giả thiết chọn độc lập vẫn cần được nêu riêng.

### 5.2. Lấy mẫu đều không hoàn lại

Nếu chọn đều một tập \(n\) đối tượng không hoàn lại:

\[
P(X=k)=\frac{\binom Mk\binom{N-M}{n-k}}{\binom Nn}.
\]

Đây là phân phối siêu bội. Những giá trị khả thi thỏa:

\[
\max(0,n-(N-M))\le k\le\min(n,M).
\]

Với \(N>1\):

\[
\mathbb E[X]=n\frac MN,
\]

\[
\operatorname{Var}(X)
=n\frac MN\left(1-\frac MN\right)\frac{N-n}{N-1}.
\]

Hai mô hình có cùng trung bình nhưng phương sai khác nhau. Hệ số \((N-n)/(N-1)\) phản ánh việc không hoàn lại giảm độ dao động của số đếm so với các lần lấy độc lập tương ứng.

### 5.3. Ví dụ không thể bỏ qua giới hạn quần thể

Hộp có 10 thẻ, chỉ hai thẻ được đánh dấu. Rút hai thẻ không hoàn lại:

\[
P(X=2)=\frac2{10}\cdot\frac19=\frac1{45}.
\]

Nếu dùng sai nhị thức với \(p=0{,}2\), ta sẽ được \(0{,}04\), khác \(1/45\).

Khi phần lấy mẫu rất nhỏ so với quần thể, nhị thức có thể là một xấp xỉ tiện lợi cho siêu bội. Cần nêu đó là xấp xỉ và xét mức chính xác cần thiết; cơ chế thực vẫn là không hoàn lại.

## 6. Đếm trong một khoảng thời gian: Poisson

Một mô hình nền tảng cho sự kiện xuất hiện là **quá trình Poisson thuần nhất** với tốc độ \(\lambda>0\).

Ý tưởng cơ chế gồm:

- Số sự kiện trong những khoảng thời gian rời nhau độc lập.
- Phân bố số sự kiện chỉ phụ thuộc độ dài khoảng, không phụ thuộc vị trí thời gian.
- Trong khoảng rất ngắn dài \(h\), xác suất một sự kiện có dạng \(\lambda h+o(h)\), còn xác suất từ hai sự kiện trở lên là \(o(h)\).

Dưới mô hình này, số sự kiện \(N(t)\) trong khoảng dài \(t\) có:

\[
N(t)\sim\operatorname{Poisson}(\lambda t),
\]

\[
P(N(t)=k)=e^{-\lambda t}\frac{(\lambda t)^k}{k!},
\qquad k=0,1,2,\ldots.
\]

Trung bình và phương sai đều bằng \(\lambda t\).

### 6.1. Tốc độ và trung bình không phải cùng một đơn vị

Nếu \(\lambda=2\) sự kiện mỗi phút và quan sát 3 phút, tham số của phân phối số đếm là:

\[
\mu=\lambda t=6.
\]

Xác suất không có sự kiện trong ba phút bằng \(e^{-6}\), không phải \(e^{-2}\).

Tốc độ có đơn vị nghịch đảo thời gian; tích tốc độ với thời gian là số không có đơn vị trong công thức xác suất.

### 6.2. Vì sao chỉ biết trung bình chưa đủ?

Hai cơ chế có thể đều tạo trung bình sáu sự kiện mỗi cửa sổ nhưng một cơ chế xuất hiện đều đặn, còn cơ chế kia đến thành từng đợt. Chúng có thể có phương sai và xác suất đuôi rất khác nhau.

Quan sát số đếm hoặc biết số sự kiện trung bình không chứng minh được giả thiết Poisson. Cần xem xét sự ổn định của tốc độ, phụ thuộc theo thời gian, cụm sự kiện và khả năng nhiều sự kiện do cùng một nguyên nhân.

## 7. Đếm sự kiện và chờ sự kiện: Poisson và mũ

Trong cùng một quá trình Poisson thuần nhất, gọi \(T\) là thời gian đến sự kiện đầu tiên. Với \(t\ge0\):

\[
\{T>t\}=\{N(t)=0\}.
\]

Do đó:

\[
P(T>t)=e^{-\lambda t}.
\]

\(T\) có phân phối mũ với tham số tốc độ \(\lambda\):

\[
f_T(t)=\lambda e^{-\lambda t},\qquad t\ge0,
\]

\[
\mathbb E[T]=\frac1\lambda,
\qquad
\operatorname{Var}(T)=\frac1{\lambda^2}.
\]

Cùng một cơ chế nền tạo hai câu hỏi khác nhau:

| Câu hỏi | Biến | Phân phối theo mô hình |
|---|---|---|
| Có bao nhiêu sự kiện trong thời gian \(t\)? | Số nguyên \(N(t)\) | Poisson |
| Chờ bao lâu đến sự kiện đầu? | Thời gian liên tục \(T\) | Mũ |

Một số tài liệu dùng tham số **thang đo** \(\theta=1/\lambda\) cho phân phối mũ. Phải kiểm tra công thức hoặc đơn vị trước khi đưa tham số vào công cụ tính toán.

Thời gian hoàn thành một tác vụ nói chung không tự có phân phối mũ. Tác vụ có thể cần các giai đoạn, có thời gian tối thiểu hoặc có khả năng hoàn thành phụ thuộc vào thời gian đã chạy. Tính không nhớ của phân phối mũ là một giả thiết cơ chế mạnh, không phải tính chất mặc định của mọi thời gian chờ.

## 8. Một loại hay nhiều loại: Bernoulli, nhị thức và đa thức

Mỗi phép thử có thể có nhiều loại loại trừ và đầy đủ. Nếu \(p_1+\cdots+p_k=1\), và thực hiện \(n\) phép thử độc lập, cùng bộ xác suất, vector số đếm có phân phối đa thức:

\[
P(X_1=x_1,\ldots,X_k=x_k)
=\frac{n!}{\prod_i x_i!}\prod_i p_i^{x_i},
\]

với các số đếm nguyên không âm có tổng \(n\).

Ví dụ, phân biệt “bình thường”, “lỗi”, “hết hạn” cho vector ba số đếm. Nếu chỉ hỏi số yêu cầu không bình thường, gộp hai loại cuối để được một biến nhị thức.

Cần lưu ý:

- Các lần thử độc lập không làm các số đếm loại độc lập; chúng cùng có tổng cố định.
- Những nhãn chồng nhau, như “di động” và “chậm”, chưa tạo các loại đa thức. Cần chia thành các tổ hợp loại trừ nhau hoặc dùng mô hình khác.
- Chỉ biết phân bố của từng số đếm chưa xác định toàn bộ phân bố chung.

Mức chi tiết của mô hình nên đủ để trả lời câu hỏi. Gộp nhóm có thể đơn giản hóa bài toán, nhưng không nên gộp mất thông tin mà câu hỏi cần.

## 9. Chọn đều: phân biệt điểm rời rạc và độ dài liên tục

### 9.1. Đều rời rạc

Chọn đều một trong \(m\) phần tử phân biệt cho xác suất mỗi phần tử bằng \(1/m\).

Nếu chọn số nguyên từ \(a\) đến \(b\), gồm cả hai đầu, số giá trị là:

\[
m=b-a+1.
\]

Đây là mô hình phù hợp cho chọn chỉ số mảng hoặc một phần tử trong danh sách, nếu cơ chế sinh chỉ số thực sự đều.

### 9.2. Đều liên tục

Nếu một thời điểm được chọn với xác suất tỷ lệ độ dài trên \([a,b]\), \(a<b\), ta có:

\[
f_X(x)=\frac1{b-a}
\]

bên trong khoảng. Một khoảng con dài \(\ell\) có xác suất \(\ell/(b-a)\), còn mỗi điểm riêng lẻ có xác suất 0.

Chọn đều trong một khoảng không có nghĩa chọn đều trong mọi cách biểu diễn của khoảng. Nếu \(U\) đều trên \([0,1]\), \(U^2\) không đều trên cùng khoảng vì:

\[
P(U^2\le y)=\sqrt y,\qquad 0\le y\le1.
\]

Cơ chế sau biến đổi phải được tính lại, thay vì giữ tên phân phối theo trực giác.

## 10. Khi nào một xấp xỉ chuẩn có cơ sở?

Phân phối chuẩn thường xuất hiện khi chuẩn hóa tổng của nhiều đóng góp. Một phiên bản cơ bản của định lý giới hạn trung tâm xét \(X_1,\ldots,X_n\) độc lập và cùng phân bố, với:

\[
\mathbb E[X_i]=\mu,
\qquad 0<\operatorname{Var}(X_i)=\sigma^2<\infty.
\]

Khi \(n\) tăng, phân bố của:

\[
\frac{\sum_iX_i-n\mu}{\sigma\sqrt n}
\]

tiến đến phân phối chuẩn tắc theo nghĩa hội tụ phân bố.

Kết quả này hỗ trợ xấp xỉ tổng hoặc trung bình khi điều kiện phù hợp. Nó không nói mọi dữ liệu đơn lẻ trở thành chuẩn nếu thu thập đủ nhiều quan sát.

### 10.1. Những gì không đủ để kết luận chuẩn

- Đại lượng là liên tục.
- Biểu đồ có một đỉnh ở giữa.
- Dữ liệu đã được trừ trung bình và chia độ lệch chuẩn.
- Có nhiều quan sát của cùng một đại lượng.

Chuẩn hóa chỉ làm trung bình và phương sai có thang thuận tiện; nó không tự thay hình dạng phân bố.

### 10.2. Giới hạn của một xấp xỉ

Một biến đếm không âm có thể được xấp xỉ bằng chuẩn trong một vùng tham số, nhưng chuẩn vẫn gán xác suất cho giá trị âm và không nguyên. Xấp xỉ có thể hữu ích gần vùng trung tâm nhưng kém hơn ở những đuôi cần xác suất cực nhỏ.

Không có một cỡ mẫu cố định áp dụng cho mọi phân bố và mọi độ chính xác. Khi quyết định dùng xấp xỉ, cần xét độ lệch, đuôi, mức phụ thuộc và câu hỏi cụ thể. Nếu cần bảo đảm sai số, phải dùng một định lý hoặc đánh giá số phù hợp thay vì chỉ nêu tên định lý giới hạn.

## 11. Phân phối đúng theo mô hình khác với xấp xỉ phân phối

Có thể phân biệt ba cấp độ phát biểu:

| Cấp độ | Ví dụ | Ý nghĩa |
|---|---|---|
| Đúng theo giả thiết | Số thành công của \(n\) Bernoulli độc lập cùng \(p\) là nhị thức | Công thức chính xác trong mô hình |
| Xấp xỉ có giải thích | Nhị thức được gần đúng bằng Poisson khi xác suất hiếm và thang tham số phù hợp | Có sai số cần xét |
| Phù hợp thực nghiệm | Một họ phân phối gần dữ liệu quan sát | Cần kiểm tra mức phù hợp và khả năng dự đoán |

Ví dụ, với \(X_n\sim\operatorname{Bin}(n,p_n)\), nếu:

\[
n\to\infty,
\qquad p_n\to0,
\qquad np_n\to\mu,
\]

thì phân bố tiến tới Poisson với trung bình \(\mu\). Đây là một kết quả giới hạn có điều kiện rõ, không phải quyền thay mọi biến nhị thức bằng Poisson.

Nếu chọn Poisson làm xấp xỉ cho một nhị thức hữu hạn, ta có thể đối chiếu:

- Trung bình đều là \(np\) khi dùng tham số \(\mu=np\).
- Phương sai nhị thức là \(np(1-p)\), còn Poisson là \(np\).
- Nhị thức không vượt \(n\), còn Poisson không có cận trên hữu hạn.

Khi \(p\) không nhỏ hoặc xác suất gần biên quan trọng, các khác biệt có thể ảnh hưởng kết luận. Cần giữ công thức chính xác khi nó đủ dễ tính và yêu cầu độ chính xác cao.

## 12. Quy tắc ghi nhận có thể thay phân phối quan sát

Ngay cả khi đại lượng gốc có một phân phối quen thuộc, cách dữ liệu được lưu có thể tạo một phân bố khác.

### 12.1. Làm tròn và lượng tử hóa

Nếu thời gian liên tục \(T\) được làm tròn tới mili giây, số ghi nhận chỉ nhận các giá trị rời rạc. Xác suất của một giá trị ghi nhận bằng xác suất \(T\) nằm trong vùng làm tròn tương ứng.

Không dùng mật độ tại số ghi nhận như xác suất điểm. Cần tích lũy xác suất trên khoảng được gộp vào điểm đó.

### 12.2. Chặn tại thời gian chờ tối đa

Nếu chương trình dừng sau \(c\) giây, đại lượng ghi “thời gian đã chờ” có thể là:

\[
Y=\min(T,c).
\]

Mọi kết quả \(T\ge c\) được gom tại \(c\), nên \(Y\) có thể có khối xác suất ở \(c\), dù \(T\) có mật độ liên tục.

Nếu chỉ giữ các lần hoàn thành trước hạn, dữ liệu có phân bố theo điều kiện \(T\le c\), thay vì phân bố đầy đủ của \(T\).

### 12.3. Mẫu đã qua bước chọn

Chỉ lưu lỗi, chỉ lưu yêu cầu chậm hoặc chọn người dùng đã phản hồi đều làm đổi nhóm tham chiếu. Phân phối trong mẫu được chọn không tự giống phân phối của mọi yêu cầu hoặc mọi người dùng.

Mô hình cần ghi rõ dữ liệu được quan sát sau bước nào trong quy trình, và thông tin nào đã bị bỏ đi.

## 13. Quy trình lựa chọn và kiểm tra một mô hình

Một quy trình có thể diễn giải được gồm sáu bước.

### Bước 1: Định nghĩa đại lượng và đơn vị

Ví dụ: “\(X\) là số yêu cầu hết hạn trong đúng 100 yêu cầu kế tiếp”, không chỉ “\(X\) là lỗi”.

Nêu rõ quy ước đếm, khoảng thời gian và cách xử lý trường hợp không hoàn thành.

### Bước 2: Viết các giả thiết cơ chế

Nêu cái gì độc lập, xác suất nào không đổi, có hoàn lại hay không, và điều gì làm phép thử dừng. Nếu một giả thiết chỉ là xấp xỉ, hãy nói rõ.

### Bước 3: Suy ra họ phân phối

Dùng phép đếm, biến chỉ báo, quy tắc nhân hoặc quan hệ với một quá trình nền. Cách suy ra giúp nhận ra khi một thay đổi nhỏ của cơ chế làm mất điều kiện áp dụng.

### Bước 4: Kiểm tra miền giá trị, biên và đơn vị

Ví dụ:

- Nhị thức phải nằm trong \(0,\ldots,n\).
- Thời gian chờ hình học theo quy ước tổng lượt bắt đầu từ 1.
- Tốc độ mũ có đơn vị nghịch đảo thời gian.
- Tổng số đếm đa thức phải đúng bằng \(n\).

### Bước 5: Đối chiếu với thông tin và dữ liệu

Kiểm tra hình dạng phân bố, tỷ lệ số 0, độ dao động, xác suất đuôi và cấu trúc theo thời gian hoặc nhóm. Trung bình phù hợp chưa đủ; các mô hình khác nhau có thể có cùng kỳ vọng.

Ví dụ, phương sai mẫu lớn hơn trung bình có thể gợi ý mô hình Poisson đơn không mô tả đủ độ biến thiên. Nhưng đây là một dấu hiệu để xem xét tiếp, không tự chứng minh một họ thay thế cụ thể.

### Bước 6: Ghi kết luận có điều kiện

Một kết luận hữu ích có dạng: “Nếu các lần thử độc lập với xác suất lỗi cố định \(p\), số lỗi trong \(n\) lần có phân phối nhị thức.”

Khi giả thiết chưa chắc chắn, có thể phân tích vài cơ chế hợp lý hoặc dùng một cận ít yêu cầu hơn. Chẳng hạn, nếu chỉ biết xác suất lỗi từng lần, cận hợp vẫn đánh giá xác suất có ít nhất một lỗi mà không cần độc lập.

## 14. Một tình huống được mô hình hóa theo nhiều câu hỏi

Giả sử một phép thử tự động tìm được mẫu hợp lệ với xác suất 0,25 mỗi lần, và các lần độc lập.

| Câu hỏi | Biến và mô hình |
|---|---|
| Trong 12 lần có bao nhiêu mẫu hợp lệ? | \(X\sim\operatorname{Bin}(12,0{,}25)\) |
| Phải thử bao nhiêu lần đến mẫu hợp lệ đầu tiên? | Hình học trên \(1,2,\ldots\) |
| Phải thử bao nhiêu lần đến mẫu hợp lệ thứ ba? | Nhị thức âm theo tổng lượt, \(r=3,p=0{,}25\) |
| Có bao nhiêu thất bại trước mẫu hợp lệ thứ ba? | Nhị thức âm theo số thất bại, cùng \(r,p\) |
| Nếu mỗi lần tốn 2 đơn vị, tổng chi phí đến mẫu thứ ba? | \(C=2T\), phân bố là biến đổi của thời gian chờ |

Ở đây:

\[
\mathbb E[X]=3,
\qquad
\mathbb E[T_{\text{đầu}}]=4,
\]

\[
\mathbb E[T_{\text{thứ ba}}]=12,
\qquad
\mathbb E[K_{\text{trước thứ ba}}]=9.
\]

Không thể lấy một trong những con số này trả lời mọi câu hỏi. Chọn đúng biến và quy tắc dừng phải diễn ra trước bước chọn công thức.

Nếu các lần thử đều dùng cùng một mẫu đầu vào hỏng và không thay đổi lựa chọn, giả thiết độc lập có thể sai. Khi đó bảng mô hình trên cần được đánh giá lại từ cơ chế, thay vì chỉ thay một tham số mới.

## 15. Các lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Chọn phân phối theo tên đại lượng | Mô tả cơ chế sinh, miền giá trị và quy tắc dừng trước. |
| Có trung bình bằng \(\mu\) thì dùng Poisson \(\mu\) | Trung bình không quyết định phân bố; cần cơ chế hoặc phép xấp xỉ phù hợp. |
| Mọi thời gian chờ đều là mũ | Cần xem tính không nhớ và quá trình phát sinh sự kiện. |
| Mọi tổng nhiều số đều chuẩn chính xác | Phân biệt định lý giới hạn, xấp xỉ hữu hạn và phân bố chính xác. |
| Dùng cùng xác suất biên như bằng chứng độc lập | Xét nguồn phụ thuộc chung và phân bố chung. |
| Thay xác suất khác nhau bằng trung bình rồi giữ nguyên phân phối | Việc đó có thể giữ kỳ vọng nhưng làm sai phương sai và đuôi. |
| Bỏ qua lấy không hoàn lại | Quần thể thay đổi có thể dẫn đến siêu bội thay vì nhị thức. |
| Không ghi quy ước đếm thời gian chờ | Nêu có tính lần thành công cuối và biến bắt đầu từ giá trị nào. |
| Khớp trung bình và phương sai là đủ | Cần kiểm tra cả miền giá trị, hình dạng và những xác suất liên quan mục tiêu. |
| Chỉ xét dữ liệu đã được chọn mà quên bước chọn | Mô hình hóa điều kiện quan sát, làm tròn, chặn hoặc loại bỏ. |

## 16. Bài tập tự kiểm tra

### Bài 1: Số lần cố định

Một chương trình thử đúng 30 cấu hình độc lập, mỗi cấu hình có xác suất hợp lệ 0,1. Đại lượng là số cấu hình hợp lệ. Chọn mô hình và nêu giả thiết quan trọng nhất.

**Gợi ý đối chiếu:** Nhị thức \(\operatorname{Bin}(30,0{,}1)\). Cần số lượt cố định, kết quả 0–1, cùng xác suất và độc lập tương hỗ.

### Bài 2: Đổi quy tắc dừng

Chương trình ở Bài 1 dừng ngay khi có cấu hình hợp lệ thứ hai. Đại lượng mới là tổng số lượt đến lúc dừng.

**Gợi ý đối chiếu:** Nhị thức âm theo tổng phép thử với \(r=2,p=0{,}1\), miền giá trị bắt đầu từ 2. Trung bình là 20 lượt, không phải số cấu hình hợp lệ trung bình trong 30 lần.

### Bài 3: Không hoàn lại

Một bộ có 50 trường hợp kiểm thử, trong đó 8 trường hợp thuộc một nhóm đặc biệt. Chọn đều 10 trường hợp khác nhau. Đếm số trường hợp nhóm đặc biệt.

**Gợi ý đối chiếu:** Siêu bội với \(N=50,M=8,n=10\). Không dùng nhị thức chính xác vì chọn không hoàn lại.

### Bài 4: Đếm theo thời gian và chờ theo thời gian

Giả sử sự kiện đến theo quá trình Poisson thuần nhất, tốc độ 3 mỗi phút. Xác định mô hình số sự kiện trong hai phút và thời gian tới sự kiện đầu.

**Gợi ý đối chiếu:** Số sự kiện là Poisson với trung bình 6. Thời gian chờ là mũ với tốc độ 3 mỗi phút, trung bình \(1/3\) phút.

### Bài 5: Nhiều nhãn

Trong 100 yêu cầu, đếm riêng yêu cầu đến từ di động và yêu cầu bị chậm. Hai loại này có được dùng trực tiếp làm hai thành phần của một vector đa thức có tổng 100 không?

**Gợi ý đối chiếu:** Không. Một yêu cầu có thể thuộc cả hai hoặc không thuộc loại nào. Cần chia thành các tổ hợp loại trừ và đầy đủ nếu muốn dùng mô hình đa thức.

### Bài 6: Giới hạn thời gian

Một thời gian hoàn thành \(T\) có mô hình liên tục, nhưng dữ liệu chỉ giữ các lần hoàn thành trong 5 giây. Dữ liệu quan sát có mặc nhiên cùng phân phối với \(T\) không?

**Gợi ý đối chiếu:** Không. Nó phản ánh phân bố có điều kiện theo việc hoàn thành trước hạn, nếu quy tắc lưu đúng như mô tả. Cần đưa cơ chế chọn vào mô hình.

### Bài 7: Có nhiều quan sát

Thu thập một triệu quan sát của một biến Bernoulli. Có thể kết luận từng quan sát có phân phối chuẩn không?

**Gợi ý đối chiếu:** Không. Mỗi quan sát vẫn nhận 0 hoặc 1. Một tổng hoặc trung bình chuẩn hóa có thể có xấp xỉ chuẩn khi điều kiện phù hợp, nhưng đó là một biến khác.

## 17. Những điều cần nắm vững

Lựa chọn phân phối bắt đầu từ đại lượng đo và cơ chế tạo dữ liệu: số lượt cố định hay quy tắc dừng, lấy có hoàn lại hay không, các lần có độc lập và cùng xác suất không, hoặc sự kiện có phát sinh theo một quá trình với tốc độ ổn định không.

Tên đại lượng, trung bình hoặc hình dạng sơ bộ chưa đủ để chọn một họ phân phối. Cần phân biệt mô hình chính xác theo giả thiết, xấp xỉ có điều kiện và sự phù hợp thực nghiệm. Quy tắc ghi nhận dữ liệu cũng có thể làm thay đổi phân bố được quan sát.

Một mô hình tốt giúp giải thích vì sao công thức đúng và khi nào nó có thể không còn đúng. Nêu rõ giả thiết, miền giá trị, tham số và đơn vị là cách biến việc chọn phân phối từ một thao tác nhớ tên thành một lập luận toán học có thể kiểm tra.