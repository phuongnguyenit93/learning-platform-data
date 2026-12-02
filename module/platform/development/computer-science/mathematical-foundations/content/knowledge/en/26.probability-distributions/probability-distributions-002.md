# Phân phối nhị thức và số lần thành công

Một thuật toán chạy năm lần và mỗi lần có thể tìm được hoặc không tìm được kết quả. Một gói dữ liệu được truyền qua nhiều lần thử. Một bộ sinh bit tạo ra một số lượng bit cố định. Trong những mô hình phù hợp, đại lượng cần nghiên cứu là **số lần một kết quả được gọi là thành công xuất hiện**.

**Phân phối nhị thức** mô tả số lần thành công trong một số phép thử cố định, độc lập và có cùng xác suất thành công. Công thức của nó kết hợp xác suất của một dãy kết quả với số cách đặt các lần thành công trong dãy.

Trong chương **Phân phối xác suất**, bài học này suy ra công thức bằng phép đếm, tính các xác suất thường gặp và giải thích giả thiết cần thiết. Qua đó, ta gắn tổ hợp, biến chỉ báo và phân tích thuật toán ngẫu nhiên vào cùng một mô hình.

## 1. Phép thử Bernoulli: mã hóa một điều kiện bằng 0 và 1

Một biến Bernoulli \(I\) nhận:

\[
I=
\begin{cases}
1,&\text{thành công},\\
0,&\text{thất bại},
\end{cases}
\]

với:

\[
P(I=1)=p,
\qquad
P(I=0)=1-p,
\qquad 0\le p\le1.
\]

“Thành công” chỉ là nhãn toán học cho kết quả đang đếm. Nếu muốn đếm lỗi, ta có thể gọi “một lỗi xuất hiện” là thành công của phép thử Bernoulli. Cần nêu rõ cách mã hóa để tránh hiểu ngược ý nghĩa của \(p\).

Phép thử thực tế cũng có thể có nhiều hơn hai kết quả. Chẳng hạn, gieo xúc xắc rồi chỉ ghi “ra số 6 hay không” tạo một biến Bernoulli có \(p=1/6\).

## 2. Bốn giả thiết của mô hình nhị thức

Xét \(n\) biến chỉ báo \(I_1,\ldots,I_n\). Để tổng số thành công có mô hình nhị thức chuẩn, ta giả sử:

1. **Số phép thử \(n\) được cố định trước.** \(n\) là số nguyên không âm.
2. **Mỗi phép thử được ghi thành công hoặc thất bại.** Mỗi \(I_i\) nhận 0 hoặc 1.
3. **Các phép thử độc lập tương hỗ.** Biết kết quả những lần khác không làm thay đổi cơ chế của lần đang xét.
4. **Xác suất thành công giống nhau.** \(P(I_i=1)=p\) với mọi \(i\).

Đặt:

\[
X=I_1+I_2+\cdots+I_n.
\]

Khi đó:

\[
\boxed{X\sim\operatorname{Bin}(n,p).}
\]

Ta đọc là “\(X\) có phân phối nhị thức với tham số \(n,p\)”. Tập giá trị nằm trong \(\{0,1,\ldots,n\}\).

Các giả thiết là một phần của kết luận. Việc có \(n\) kết quả 0–1 và mỗi kết quả riêng lẻ có xác suất thành công \(p\) chưa đủ nếu chúng phụ thuộc nhau.

## 3. Suy ra hàm khối xác suất

Giả sử \(0<p<1\), và cần tính \(P(X=k)\), với \(k\in\{0,1,\ldots,n\}\).

### 3.1. Xác suất của một mẫu vị trí cố định

Chọn trước đúng \(k\) vị trí thành công; các vị trí còn lại thất bại. Do độc lập, xác suất của dãy đó là:

\[
p^k(1-p)^{n-k}.
\]

Mọi dãy có đúng \(k\) thành công đều có cùng tích xác suất này, vì xác suất thành công không đổi theo vị trí.

### 3.2. Đếm số mẫu vị trí

Có:

\[
\binom nk=\frac{n!}{k!(n-k)!}
\]

cách chọn \(k\) vị trí thành công trong \(n\) vị trí.

Các dãy tương ứng là các kết quả khác nhau và rời nhau. Cộng xác suất của chúng:

\[
\boxed{
P(X=k)=\binom nkp^k(1-p)^{n-k},\qquad k=0,1,\ldots,n.
}
\]

Với các giá trị khác, xác suất bằng 0.

### 3.3. Vì sao tổng bằng 1?

Theo khai triển nhị thức:

\[
\sum_{k=0}^{n}\binom nkp^k(1-p)^{n-k}
=(p+(1-p))^n=1.
\]

Các xác suất không âm và cộng lại bằng 1, đúng yêu cầu của một phân bố.

### 3.4. Trường hợp biên

Các trường hợp sau nên được hiểu trực tiếp để không vướng ký hiệu lũy thừa \(0^0\):

- \(p=0\): \(X=0\) với xác suất 1.
- \(p=1\): \(X=n\) với xác suất 1.
- \(n=0\): tổng rỗng bằng 0, nên \(X=0\) với xác suất 1, bất kể \(p\).

Khi cài đặt, xử lý riêng các trường hợp này thường làm công thức rõ và ổn định hơn.

## 4. Ví dụ đầy đủ: năm lần thử, xác suất thành công 20%

Một thủ tục được chạy năm lần độc lập, mỗi lần tìm được kết quả với xác suất \(p=0{,}2\). Gọi \(X\) là số lần tìm được kết quả:

\[
X\sim\operatorname{Bin}(5,0{,}2).
\]

Bảng phân bố:

| \(k\) | \(P(X=k)=\binom5k0{,}2^k0{,}8^{5-k}\) |
|---:|---:|
| 0 | \(0{,}32768\) |
| 1 | \(0{,}40960\) |
| 2 | \(0{,}20480\) |
| 3 | \(0{,}05120\) |
| 4 | \(0{,}00640\) |
| 5 | \(0{,}00032\) |

Tổng các giá trị bằng 1.

### 4.1. Đúng hai lần thành công

\[
\begin{aligned}
P(X=2)
&=\binom52(0{,}2)^2(0{,}8)^3\\
&=10\cdot0{,}04\cdot0{,}512\\
&=0{,}2048.
\end{aligned}
\]

Nếu chỉ hỏi “hai lần đầu thành công, ba lần cuối thất bại”, xác suất là:

\[
(0{,}2)^2(0{,}8)^3=0{,}02048.
\]

Câu hỏi “đúng hai lần” cho phép mười cách đặt vị trí, nên lớn gấp mười. Đây là lý do hệ số tổ hợp không thể bị bỏ qua.

### 4.2. Ít nhất một lần thành công

Biến cố bù là không lần nào thành công:

\[
\begin{aligned}
P(X\ge1)
&=1-P(X=0)\\
&=1-(0{,}8)^5\\
&=0{,}67232.
\end{aligned}
\]

Dùng biến cố bù chỉ cần một hạng thay vì cộng năm hạng.

### 4.3. Ít nhất hai lần thành công

\[
\begin{aligned}
P(X\ge2)
&=1-P(X=0)-P(X=1)\\
&=1-0{,}32768-0{,}40960\\
&=0{,}26272.
\end{aligned}
\]

“Ít nhất hai” bao gồm 2, 3, 4, 5; nó khác với “đúng hai”.

## 5. Kỳ vọng và phương sai qua biến chỉ báo

Với \(I_i\sim\operatorname{Bernoulli}(p)\):

\[
\mathbb E[I_i]=p,
\qquad
\operatorname{Var}(I_i)=p(1-p).
\]

Vì \(X=\sum_iI_i\), tính tuyến tính của kỳ vọng cho:

\[
\boxed{\mathbb E[X]=np.}
\]

Các biến độc lập nên các hiệp phương sai bằng 0. Do đó:

\[
\boxed{\operatorname{Var}(X)=np(1-p).}
\]

Độ lệch chuẩn:

\[
\boxed{\operatorname{SD}(X)=\sqrt{np(1-p)}.}
\]

Trong ví dụ \(n=5,p=0{,}2\):

\[
\mathbb E[X]=1,
\qquad
\operatorname{Var}(X)=0{,}8,
\qquad
\operatorname{SD}(X)\approx0{,}8944.
\]

Kỳ vọng bằng 1 không có nghĩa mọi nhóm năm lần chạy đều có đúng một lần thành công. Chẳng hạn, xác suất không có lần nào thành công vẫn là 0,32768.

### Tách rõ vai trò của giả thiết độc lập

Công thức trung bình \(np\) vẫn đúng nếu mỗi chỉ báo có trung bình \(p\), kể cả khi chúng phụ thuộc, vì kỳ vọng có tính tuyến tính.

Công thức phương sai cần kiểm soát các hiệp phương sai. Độc lập tương hỗ là giả thiết đủ của mô hình nhị thức; riêng việc cộng phương sai chỉ cần các hiệp phương sai từng đôi bằng 0.

Ngược lại, biết một biến có trung bình \(np\) và phương sai \(np(1-p)\) chưa chứng minh nó có phân phối nhị thức. Hai moment không xác định toàn bộ phân bố.

## 6. Tỷ lệ thành công trong mẫu

Với \(n>0\), đặt:

\[
\widehat p=\frac Xn.
\]

Đây là tỷ lệ thành công quan sát được trong \(n\) phép thử. Vì là một hàm của \(X\), nó cũng là biến ngẫu nhiên trước khi quan sát dữ liệu.

Ta có:

\[
\boxed{\mathbb E[\widehat p]=p,}
\]

\[
\boxed{\operatorname{Var}(\widehat p)=\frac{p(1-p)}n.}
\]

Độ lệch chuẩn của tỷ lệ là:

\[
\sqrt{\frac{p(1-p)}n}.
\]

Trong mô hình đúng, tăng số phép thử làm độ dao động của tỷ lệ giảm theo thang \(1/\sqrt n\). Muốn giảm độ lệch chuẩn một nửa cần tăng \(n\) gấp bốn lần, nếu \(p\) giữ nguyên.

Sau khi quan sát \(k\) lần thành công, giá trị thực hiện của \(\widehat p\) là \(k/n\). Nó là một ước lượng của \(p\), không phải bằng chứng rằng tham số thật bắt buộc bằng đúng tỷ lệ quan sát.

Nếu các phép thử phụ thuộc hoặc xác suất thay đổi, công thức phương sai trên có thể không còn mô tả đúng độ dao động của tỷ lệ.

## 7. CDF, xác suất đuôi và khoảng giá trị

Với \(X\sim\operatorname{Bin}(n,p)\), hàm phân phối tích lũy là:

\[
F_X(t)=P(X\le t).
\]

Vì \(X\) nhận số nguyên:

\[
F_X(t)=
\begin{cases}
0,&t<0,\\
\displaystyle\sum_{k=0}^{\lfloor t\rfloor}\binom nkp^k(1-p)^{n-k},&0\le t<n,\\
1,&t\ge n.
\end{cases}
\]

Với số nguyên \(r\):

\[
P(X\ge r)=1-F_X(r-1).
\]

Với các số nguyên \(a\le b\):

\[
P(a\le X\le b)=F_X(b)-F_X(a-1).
\]

Cần chú ý lệch một đơn vị ở biên. \(1-F_X(r)\) tính \(P(X>r)\), không phải \(P(X\ge r)\).

Nếu một ngưỡng nằm ngoài \([0,n]\), nên xử lý trực tiếp bằng điều kiện bất khả thi hoặc chắc chắn, thay vì tiếp tục tính những hệ số tổ hợp không hợp lệ.

## 8. Hình dạng và các quan hệ cơ bản

### 8.1. Phản chiếu thành công–thất bại

Nếu \(X\) đếm số thành công thì \(n-X\) đếm số thất bại. Vì vậy:

\[
X\sim\operatorname{Bin}(n,p)
\implies
n-X\sim\operatorname{Bin}(n,1-p).
\]

Với \(p=1/2\), phân bố đối xứng quanh \(n/2\):

\[
P(X=k)=P(X=n-k).
\]

Khi \(p\) gần 0, khối xác suất thường tập trung gần phía ít thành công; khi \(p\) gần 1, nó tập trung gần phía nhiều thành công.

### 8.2. Giá trị có xác suất lớn nhất

Với \(0<p<1\), tỷ số hai khối liên tiếp là:

\[
\frac{P(X=k+1)}{P(X=k)}
=\frac{n-k}{k+1}\frac p{1-p},
\qquad 0\le k<n.
\]

Tỷ số cho biết khối xác suất đang tăng hay giảm theo \(k\). Từ đó:

- Nếu \((n+1)p\) không nguyên, giá trị có xác suất lớn nhất là \(\lfloor(n+1)p\rfloor\).
- Nếu \((n+1)p\) là số nguyên, hai giá trị \((n+1)p-1\) và \((n+1)p\) cùng đạt cực đại.

Các nhận xét này dành cho \(0<p<1\); các trường hợp \(p=0,1\) là phân bố tập trung tại một điểm.

Trung bình \(np\) và giá trị có xác suất lớn nhất là hai khái niệm khác nhau. Trung bình thậm chí có thể không là số nguyên.

### 8.3. Cộng các nhóm độc lập có cùng xác suất

Nếu:

\[
X\sim\operatorname{Bin}(n,p),
\qquad
Y\sim\operatorname{Bin}(m,p),
\]

và \(X,Y\) độc lập, thì:

\[
X+Y\sim\operatorname{Bin}(n+m,p).
\]

Có thể hiểu là ghép hai nhóm phép thử độc lập thành một nhóm lớn hơn. Nếu hai nhóm có xác suất thành công khác nhau hoặc phụ thuộc nhau, không áp dụng trực tiếp quy tắc này.

## 9. Chọn số lần thử để có ít nhất một thành công

Giả sử mỗi lần thử thành công độc lập với xác suất \(p\), \(0<p<1\). Ta muốn:

\[
P(X\ge1)\ge1-\delta,
\qquad 0<\delta<1.
\]

Vì \(P(X=0)=(1-p)^n\), yêu cầu tương đương:

\[
(1-p)^n\le\delta.
\]

Lấy logarit:

\[
n\log(1-p)\le\log\delta.
\]

Do \(\log(1-p)<0\), chia hai vế đảo chiều:

\[
\boxed{n\ge\frac{\log\delta}{\log(1-p)}.}
\]

Chọn số nguyên đủ lớn bằng cách làm tròn lên.

Ví dụ, mỗi lần thành công với xác suất 0,2; muốn có ít nhất một thành công với xác suất ít nhất 0,99. Khi đó \(\delta=0{,}01\), và cần:

\[
n\ge\frac{\log0{,}01}{\log0{,}8}\approx20{,}64.
\]

Chọn \(n=21\) lần độc lập là đủ trong mô hình này.

Nếu \(p=0\), không số lần hữu hạn nào tạo cơ hội thành công. Nếu \(p=1\), một lần thử đã thành công chắc chắn. Các trường hợp này không dùng công thức chia logarit ở trên.

## 10. Khi nào mô hình nhị thức không phù hợp?

### 10.1. Xác suất thay đổi giữa các lần

Nếu các chỉ báo độc lập nhưng có xác suất \(p_1,\ldots,p_n\) khác nhau, tổng của chúng nói chung không có phân phối \(\operatorname{Bin}(n,p)\) với một \(p\) cố định.

Ta vẫn có:

\[
\mathbb E[X]=\sum_ip_i,
\qquad
\operatorname{Var}(X)=\sum_ip_i(1-p_i).
\]

Ví dụ, hai tác vụ có xác suất thành công 0,1 và 0,9. Xác suất cả hai thành công là 0,09, trong khi dùng sai \(\operatorname{Bin}(2,0{,}5)\) sẽ cho 0,25. Thay tất cả \(p_i\) bằng trung bình có thể giữ kỳ vọng nhưng làm sai phân bố.

### 10.2. Các lần thử có nguồn phụ thuộc chung

Giả sử năm kết quả đều bằng cùng một bit \(B\), với \(P(B=1)=0{,}2\). Mỗi kết quả riêng lẻ có xác suất thành công 0,2, nhưng tổng chỉ nhận:

\[
P(X=0)=0{,}8,
\qquad
P(X=5)=0{,}2.
\]

Nó không có phân phối \(\operatorname{Bin}(5,0{,}2)\). So với bảng ở mục 4, sự khác biệt rất lớn dù xác suất thành công riêng lẻ giống nhau.

### 10.3. Lấy không hoàn lại từ quần thể hữu hạn

Một hộp có mười thẻ, trong đó hai thẻ đánh dấu thành công. Rút hai thẻ không hoàn lại. Xác suất cả hai thành công là:

\[
\frac2{10}\cdot\frac19=\frac1{45}.
\]

Nếu dùng nhị thức với \(n=2,p=0{,}2\), ta sẽ tính \(0{,}2^2=0{,}04\), khác giá trị thật. Lần rút đầu làm thay đổi thành phần hộp; mô hình phù hợp là lấy mẫu không hoàn lại, thường dẫn đến phân phối siêu bội.

### 10.4. Dừng khi đạt một điều kiện

Nếu quy trình dừng ngay khi có thành công đầu tiên, số lần thử là ngẫu nhiên. Câu hỏi đang xét là “phải thử bao lâu”, khác với “có bao nhiêu thành công trong \(n\) lần cố định”.

Các mô hình thời gian chờ như hình học hoặc nhị thức âm được xây dựng cho những câu hỏi dừng phù hợp. Không gọi mọi bài toán có thành công–thất bại là nhị thức.

### 10.5. Ngẫu nhiên hóa tham số không tạo một nhị thức cố định

Nếu mỗi nhóm chọn một xác suất \(P\) ngẫu nhiên rồi chạy các phép thử theo xác suất đó, có thể có phân bố nhị thức **khi biết \(P=p\)**. Khi chưa biết chế độ, phân bố tổng thể là hỗn hợp các phân bố và thường không còn là nhị thức với \(p=\mathbb E[P]\).

Cần nêu rõ đang phân tích có điều kiện theo chế độ hay gộp tất cả chế độ.

## 11. Tính xác suất trong chương trình

Công thức dùng giai thừa có vẻ trực tiếp, nhưng \(n!\) tăng rất nhanh. Tính riêng các giai thừa bằng kiểu số hữu hạn có thể gây tràn dù xác suất cuối cùng nằm trong \([0,1]\).

Một số cách tính toán phù hợp gồm:

- Tính hệ số tổ hợp bằng tích và chia có kiểm soát hoặc số nguyên chính xác khi kích thước cho phép.
- Dùng công thức logarit cho khối xác suất khi các số rất nhỏ.
- Dùng quan hệ truy hồi giữa các khối liên tiếp.
- Tính xác suất đuôi bằng một phương pháp số phù hợp thay vì trừ hai số gần nhau một cách thiếu kiểm soát.

Với \(0<p<1\), truy hồi là:

\[
P(X=0)=(1-p)^n,
\]

\[
P(X=k+1)
=P(X=k)\frac{n-k}{k+1}\frac p{1-p}.
\]

Truy hồi tránh tính giai thừa, nhưng nếu khối khởi đầu quá nhỏ và bị làm tròn thành 0 thì vẫn có vấn đề. Đúng về đại số không tự bảo đảm ổn định về số máy.

Với bài toán nhỏ, các phép đối chiếu hữu ích là tổng khối bằng 1, mọi khối không âm và kỳ vọng tính từ bảng bằng \(np\). Với tham số biên, kiểm tra trực tiếp phân bố hằng trước khi dùng công thức tổng quát.

## 12. Phân biệt giá trị đúng, cận và xấp xỉ

Công thức:

\[
P(X=k)=\binom nkp^k(1-p)^{n-k}
\]

là giá trị chính xác trong mô hình nhị thức.

Nếu chỉ cần đánh giá xác suất ít nhất một thành công, cận hợp cho:

\[
P(X\ge1)\le\min(1,np),
\]

trong khi giá trị chính xác là:

\[
1-(1-p)^n.
\]

Đặc biệt, \(np\) không phải xác suất chính xác có ít nhất một thành công. Nó có thể lớn hơn 1 vì \(np\) là số lần thành công kỳ vọng.

Trong những chế độ tham số thích hợp, các phân phối khác có thể được dùng để xấp xỉ nhị thức. Khi làm vậy, cần ghi rõ đang xấp xỉ và xác lập điều kiện hoặc sai số phù hợp, thay vì thay công thức chính xác bằng một công thức gần đúng mà không nêu giả thiết.

## 13. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Chỉ thấy hai kết quả là dùng nhị thức | Còn cần \(n\) cố định, cùng \(p\) và độc lập tương hỗ. |
| Bỏ hệ số \(\binom nk\) | Khi đó chỉ đếm một mẫu vị trí thành công cụ thể. |
| Nhầm \(p\) là xác suất của kết quả “tốt” trong mọi bài | \(p\) thuộc kết quả được mã hóa bằng 1, có thể là lỗi. |
| Dùng \(np\) làm xác suất ít nhất một thành công | \(np\) là kỳ vọng; xác suất chính xác là \(1-(1-p)^n\). |
| Coi kỳ vọng \(np\) là số thành công chắc chắn xảy ra | Số thành công vẫn là biến ngẫu nhiên. |
| Lấy không hoàn lại mà giữ \(p\) không đổi cho các lần | Thành phần quần thể thay đổi và tạo phụ thuộc. |
| Cùng xác suất riêng lẻ thì độc lập | Một trạng thái chung có thể khiến mọi kết quả cùng thành công hoặc cùng thất bại. |
| Biết trung bình và phương sai giống nhị thức thì kết luận nhị thức | Cần phân bố hoặc cơ chế sinh, không chỉ hai moment. |
| Dùng \(1-F(r)\) cho \(P(X\ge r)\) | Phải dùng \(1-F(r-1)\) với ngưỡng nguyên. |

## 14. Bài tập tự kiểm tra

### Bài 1: Đếm bit

Sinh tám bit độc lập cân bằng. Tính xác suất có đúng bốn bit 1.

**Gợi ý đối chiếu:** \(X\sim\operatorname{Bin}(8,1/2)\), nên xác suất bằng \(\binom84/2^8=70/256=35/128\).

### Bài 2: Không có lỗi và có ít nhất một lỗi

Mười yêu cầu độc lập, mỗi yêu cầu lỗi với xác suất 0,01. Viết công thức cho xác suất không lỗi và ít nhất một lỗi.

**Gợi ý đối chiếu:** Nếu \(X\) đếm lỗi, \(X\sim\operatorname{Bin}(10,0{,}01)\). Hai xác suất là \(0{,}99^{10}\) và \(1-0{,}99^{10}\).

### Bài 3: Moment của số thành công

Cho \(X\sim\operatorname{Bin}(100,0{,}3)\). Tính kỳ vọng, phương sai và độ lệch chuẩn.

**Gợi ý đối chiếu:** Kỳ vọng 30, phương sai 21, độ lệch chuẩn \(\sqrt{21}\). Trung bình 30 không có nghĩa mỗi mẫu luôn đạt 30 thành công.

### Bài 4: Tỷ lệ thành công

Với \(X\) ở Bài 3, đặt \(\widehat p=X/100\). Tính trung bình và phương sai.

**Gợi ý đối chiếu:** Trung bình 0,3, phương sai \(0{,}3\cdot0{,}7/100=0{,}0021\).

### Bài 5: Nhận diện giả thiết thiếu

Một hệ thống chạy 20 lần, mỗi lần có xác suất thành công riêng lẻ bằng 0,8. Cả 20 lần cùng dùng một cấu hình có thể hỏng chung. Có đủ thông tin để kết luận số thành công là \(\operatorname{Bin}(20,0{,}8)\) không?

**Gợi ý đối chiếu:** Chưa. Phải xác lập độc lập tương hỗ hoặc mô hình hóa trạng thái cấu hình chung. Xác suất biên bằng nhau chưa đủ.

### Bài 6: Chọn đúng câu hỏi

Một quy trình thử đến khi có ba lần thành công rồi dừng. Có nên gọi số lần thử của nó là một biến nhị thức không?

**Gợi ý đối chiếu:** Không. Số thành công mục tiêu được cố định, còn số lần thử là ngẫu nhiên. Đây là câu hỏi thời gian chờ tới một số thành công, không phải số thành công trong số lần cố định.

## 15. Những điều cần nắm vững

Phân phối nhị thức đếm số thành công trong \(n\) phép thử Bernoulli độc lập tương hỗ có cùng xác suất thành công \(p\). Công thức khối là tích của số cách chọn vị trí thành công và xác suất của một mẫu vị trí cụ thể.

Kỳ vọng bằng \(np\), phương sai bằng \(np(1-p)\). Các xác suất “ít nhất”, “không quá” hoặc trong một khoảng cần cộng đúng khối hoặc dùng biến cố bù với biên nguyên chính xác.

Trước khi tính, cần kiểm tra số phép thử có cố định không, xác suất có thay đổi không và các lần thử có thật sự độc lập không. Một công thức đúng chỉ mô tả đúng vấn đề khi cơ chế sinh đáp ứng những giả thiết đã dùng để suy ra nó.