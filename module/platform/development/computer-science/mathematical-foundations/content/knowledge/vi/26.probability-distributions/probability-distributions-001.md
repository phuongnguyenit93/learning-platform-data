# Phân phối Bernoulli và một phép thử hai kết quả

Một yêu cầu có đáp ứng thời hạn hay không? Một phần tử có được chọn vào mẫu hay không? Một phép kiểm tra có phát hiện lỗi hay không? Những câu hỏi này đều có thể được mã hóa bằng một biến chỉ nhận hai giá trị: \(1\) khi điều kiện được đáp ứng và \(0\) khi không được đáp ứng.

**Phân phối Bernoulli** mô tả xác suất của một biến như vậy. Nó là mô hình cơ sở cho một phép thử hai kết quả và cũng là thành phần để phân tích số lần xuất hiện của một biến cố trong nhiều phép thử.

Điều cần giữ rõ là một biến Bernoulli chỉ mô tả một kết quả nhị phân. Nó không tự nói các phép thử khác nhau có độc lập hay không, và cũng không yêu cầu hai kết quả phải có xác suất bằng nhau.

## 1. Định nghĩa và tham số

Biến ngẫu nhiên \(X\) có phân phối Bernoulli với tham số \(p\), ký hiệu

\[
X\sim\operatorname{Bernoulli}(p),
\]

nếu:

\[
\boxed{P(X=1)=p,\qquad P(X=0)=1-p,}
\]

với

\[
0\le p\le1.
\]

Ta thường gọi kết quả \(1\) là **thành công** và kết quả \(0\) là **thất bại**. Đây là tên quy ước, không nhất thiết diễn đạt điều tốt hoặc xấu.

Ví dụ, nếu \(X=1\) khi một yêu cầu bị lỗi, “thành công” theo quy ước phép thử chính là việc phát hiện biến cố lỗi. Để tránh nhầm, nên nói rõ ý nghĩa của \(1\) và \(0\) trước khi dùng công thức.

### 1.1. Một tham số xác định toàn bộ phân phối

Chỉ cần biết \(p\), xác suất còn lại đã được xác định bởi \(1-p\).

| Giá trị \(x\) | Ý nghĩa quy ước | Xác suất |
|---:|---|---:|
| 0 | Điều kiện không xảy ra | \(1-p\) |
| 1 | Điều kiện xảy ra | \(p\) |

Hai xác suất không âm và tổng bằng \(1\), nên đây là một phân phối hợp lệ.

### 1.2. Các trường hợp biên

- Nếu \(p=0\), \(X=0\) với xác suất \(1\).
- Nếu \(p=1\), \(X=1\) với xác suất \(1\).
- Nếu \(p=1/2\), hai kết quả đồng khả năng.

Hai trường hợp đầu là phân phối suy biến: kết quả không còn biến động theo xác suất. Chúng vẫn được phép trong họ Bernoulli.

Có hai kết quả không có nghĩa mỗi kết quả bằng \(1/2\). Đồng khả năng là một giả thiết riêng, không phải hệ quả của việc mã hóa nhị phân.

## 2. Một phép thử Bernoulli không nhất thiết có không gian mẫu chỉ gồm hai phần tử

Bản thân phép thử gốc có thể có nhiều kết quả. Ta chỉ quan tâm một biến cố \(A\), rồi gộp chúng thành hai loại.

Định nghĩa **biến chỉ báo** của \(A\):

\[
\mathbf1_A(\omega)=
\begin{cases}
1,&\omega\in A,\\
0,&\omega\notin A.
\end{cases}
\]

Nếu \(P(A)=p\), thì:

\[
\boxed{\mathbf1_A\sim\operatorname{Bernoulli}(p).}
\]

### Ví dụ xúc xắc

Gieo một xúc xắc công bằng có sáu kết quả. Đặt \(A\) là biến cố ra số nguyên tố:

\[
A=\{2,3,5\}.
\]

Biến \(X=\mathbf1_A\) nhận:

- \(1\) khi ra \(2,3,5\).
- \(0\) khi ra \(1,4,6\).

Do đó \(X\sim\operatorname{Bernoulli}(1/2)\), dù không gian mẫu gốc có sáu kết quả.

Nếu thay \(A\) bằng biến cố ra số 6, biến chỉ báo tương ứng có tham số \(p=1/6\).

Bernoulli mô tả sự phân loại theo một biến cố, không bắt buộc cơ chế gốc chỉ có hai kết quả vật lý.

## 3. Khi nào nên dùng mô hình này?

Có thể dùng một biến Bernoulli khi câu hỏi thật sự là một điều kiện đúng hoặc sai trong một lần quan sát.

| Bối cảnh | Giá trị 1 | Giá trị 0 |
|---|---|---|
| Kiểm tra chất lượng | Phát hiện lỗi | Không phát hiện lỗi |
| Lấy mẫu phần tử | Phần tử được chọn | Phần tử không được chọn |
| Đánh giá thời hạn | Hoàn thành trong thời hạn | Không hoàn thành trong thời hạn |
| Thử một thao tác | Thao tác thành công | Thao tác không thành công |
| So sánh khóa băm | Hai đầu ra trùng nhau | Hai đầu ra khác nhau |

Cần xác định phạm vi của một lần thử. “Yêu cầu này có từng bị lỗi trong quá trình xử lý không?” khác với “trạng thái cuối cùng của yêu cầu là lỗi không?”. Một yêu cầu có thể lỗi tạm thời rồi thành công sau thử lại.

Nếu có các kết quả như hết thời gian chờ, hủy hoặc không trả về kết quả, phải quy định chúng được gộp vào nhóm nào. Một biến 0–1 vẫn hợp lệ khi gộp nhiều loại kết quả, nhưng phân loại phải đầy đủ và nhất quán.

Ví dụ, để \(X=1\) khi hoàn thành trong 100 ms, có thể quy định mọi trường hợp không hoàn thành trong ngưỡng đều cho \(X=0\), gồm cả hết thời gian chờ. Nếu bỏ hoàn toàn những yêu cầu đó khỏi dữ liệu, ta đã đổi đối tượng lấy mẫu và có thể đổi tham số \(p\).

## 4. Hàm khối xác suất

Hàm khối xác suất của Bernoulli là:

\[
p_X(x)=
\begin{cases}
1-p,&x=0,\\
p,&x=1,\\
0,&x\notin\{0,1\}.
\end{cases}
\]

Với \(0<p<1\) và \(x\in\{0,1\}\), có thể viết gọn:

\[
\boxed{p_X(x)=p^x(1-p)^{1-x}.}
\]

Kiểm tra:

- Với \(x=1\), biểu thức bằng \(p\).
- Với \(x=0\), biểu thức bằng \(1-p\).

Dạng viết gọn chỉ áp dụng cho miền giá trị 0 và 1. Không thay \(x=2\) vào rồi coi đó là một xác suất Bernoulli. Ngoài miền, xác suất phải bằng \(0\).

Tại \(p=0\) hoặc \(p=1\), dùng định nghĩa từng trường hợp để tránh các biểu thức biên như \(0^0\).

## 5. Hàm phân phối tích lũy

CDF được định nghĩa bởi:

\[
F_X(x)=P(X\le x).
\]

Với Bernoulli:

\[
\boxed{
F_X(x)=
\begin{cases}
0,&x<0,\\
1-p,&0\le x<1,\\
1,&x\ge1.
\end{cases}
}
\]

CDF có thể có hai bước nhảy:

- Tại \(0\), độ lớn bước nhảy là \(1-p\).
- Tại \(1\), độ lớn bước nhảy là \(p\).

Ví dụ, nếu \(p=0{,}3\):

\[
P(X\le0)=0{,}7,
\qquad
P(X<1)=0{,}7,
\qquad
P(X\le1)=1.
\]

Việc thêm dấu bằng ở điểm 1 làm thay đổi xác suất vì tại đó có khối xác suất dương. Bernoulli là phân phối rời rạc; không dùng công thức mật độ liên tục để đọc xác suất tại các điểm.

## 6. Kỳ vọng của Bernoulli

Theo định nghĩa kỳ vọng cho biến rời rạc:

\[
\mathbb E[X]=\sum_xxp_X(x).
\]

Với hai giá trị 0 và 1:

\[
\mathbb E[X]=0(1-p)+1p.
\]

Do đó:

\[
\boxed{\mathbb E[X]=p.}
\]

Đây là lý do biến chỉ báo đặc biệt hữu ích: kỳ vọng của nó bằng xác suất của biến cố được chỉ báo.

\[
\boxed{\mathbb E[\mathbf1_A]=P(A).}
\]

Nếu \(X=1\) khi một yêu cầu bị lỗi và \(p=0{,}02\), kỳ vọng của \(X\) bằng \(0{,}02\). Điều này không nói một lần thử có thể cho kết quả \(0{,}02\); một lần vẫn chỉ cho 0 hoặc 1. Kỳ vọng là trung bình theo phân phối.

## 7. Phương sai và độ biến động

Vì \(X\in\{0,1\}\), ta có đẳng thức điểm:

\[
X^2=X.
\]

Do đó:

\[
\mathbb E[X^2]=p.
\]

Dùng công thức phương sai:

\[
\operatorname{Var}(X)
=\mathbb E[X^2]-(\mathbb E[X])^2
=p-p^2.
\]

Vậy:

\[
\boxed{\operatorname{Var}(X)=p(1-p).}
\]

Độ lệch chuẩn là:

\[
\sigma_X=\sqrt{p(1-p)}.
\]

### 7.1. Phương sai lớn nhất ở đâu?

Viết:

\[
p(1-p)=\frac14-\left(p-\frac12\right)^2.
\]

Suy ra:

\[
0\le\operatorname{Var}(X)\le\frac14,
\]

và phương sai lớn nhất tại \(p=1/2\).

Khi \(p\) gần 0, kết quả gần như luôn là 0. Khi \(p\) gần 1, kết quả gần như luôn là 1. Cả hai trường hợp ít biến động. Khi hai kết quả cân bằng, sự biến động của biến 0–1 lớn nhất.

Không nên đọc phương sai nhỏ ở \(p\) gần 1 là “hệ thống ít lỗi” nếu 1 đang được dùng để chỉ báo lỗi. Phương sai nói về độ biến động, còn ý nghĩa tốt hay xấu phụ thuộc cách mã hóa biến.

## 8. Đổi quy ước thành công và thất bại

Nếu

\[
X\sim\operatorname{Bernoulli}(p),
\]

đặt:

\[
Y=1-X.
\]

Khi đó:

\[
P(Y=1)=P(X=0)=1-p,
\]

nên:

\[
\boxed{Y\sim\operatorname{Bernoulli}(1-p).}
\]

Kỳ vọng đổi thành \(1-p\), nhưng phương sai không đổi:

\[
(1-p)p=p(1-p).
\]

Đổi nhãn không làm thay đổi mức độ biến động của phép thử; nó đổi ý nghĩa của giá trị 1.

Dù \(p=1/2\) khiến \(X\) và \(1-X\) có cùng phân phối, chúng không phải cùng một biến và không độc lập: trong mọi kết quả, tổng của chúng bằng 1. Cùng phân phối không có nghĩa cùng giá trị hoặc độc lập.

## 9. Chi phí hai mức là một hàm của Bernoulli

Giả sử một thao tác có chi phí:

- \(c_0\) nếu không xảy ra biến cố đang xét.
- \(c_1\) nếu xảy ra biến cố đó.

Nếu \(X\) chỉ báo biến cố, có thể viết chi phí:

\[
C=c_0+(c_1-c_0)X.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\boxed{
\mathbb E[C]
=c_0+(c_1-c_0)p
=(1-p)c_0+pc_1.
}
\]

Phương sai chi phí:

\[
\boxed{\operatorname{Var}(C)=(c_1-c_0)^2p(1-p).}
\]

### Ví dụ một nhánh xử lý chậm

Một thao tác tốn 2 đơn vị công việc nếu dùng nhánh thường, và 12 đơn vị nếu dùng nhánh chậm. Xác suất vào nhánh chậm là \(0{,}1\). Đặt \(X=1\) khi vào nhánh chậm.

\[
C=2+10X.
\]

Khi đó:

\[
\mathbb E[C]=2+10\times0{,}1=3,
\]

\[
\operatorname{Var}(C)=100\times0{,}1\times0{,}9=9.
\]

Một lần chạy chỉ tốn 2 hoặc 12 đơn vị theo mô hình, dù chi phí kỳ vọng bằng 3. Đây là một ví dụ đơn giản của việc dùng biến chỉ báo để phân tích chi phí thuật toán.

## 10. Nhiều biến Bernoulli không tự động độc lập

Giả sử \(X_1,X_2\) đều có phân phối Bernoulli với tham số \(p\). Các phân phối riêng chỉ cho:

\[
P(X_1=1)=P(X_2=1)=p.
\]

Chưa biết:

\[
P(X_1=1,X_2=1).
\]

Có thể có những mô hình khác nhau:

- Hai lần thử độc lập: xác suất cùng bằng 1 là \(p^2\).
- Dùng cùng một kết quả, \(X_2=X_1\): xác suất cùng bằng 1 là \(p\).
- Với \(p=1/2\), đặt \(X_2=1-X_1\): xác suất cùng bằng 1 là \(0\).

Cùng phân phối Bernoulli không đủ để nhân các xác suất qua các lần thử.

Trong phần mềm, hai yêu cầu có thể cùng bị ảnh hưởng bởi một máy chủ đang quá tải. Hai lần thử lại có thể cùng thất bại vì một đầu vào không hợp lệ. Những tình huống đó đòi hỏi mô hình quan hệ phụ thuộc riêng, thay vì chỉ mô tả xác suất lỗi của mỗi lần.

## 11. Từ một phép thử đến tổng số lần thành công

Cho \(X_i\) là biến chỉ báo thành công của phép thử thứ \(i\), với

\[
P(X_i=1)=p_i.
\]

Tổng số lần thành công là:

\[
S_n=\sum_{i=1}^{n}X_i.
\]

Nhờ tính tuyến tính của kỳ vọng:

\[
\boxed{\mathbb E[S_n]=\sum_{i=1}^{n}p_i.}
\]

Công thức kỳ vọng này không yêu cầu các biến độc lập.

Nếu mọi \(p_i=p\), ta có \(\mathbb E[S_n]=np\). Nhưng phân phối của \(S_n\) còn phụ thuộc quan hệ giữa các \(X_i\).

### 11.1. Khi nào tổng có phân phối nhị thức?

Nếu \(X_1,\ldots,X_n\) độc lập đồng thời và cùng có phân phối Bernoulli\((p)\), thì:

\[
S_n\sim\operatorname{Binomial}(n,p).
\]

Khi đó:

\[
P(S_n=k)=\binom nkp^k(1-p)^{n-k},
\qquad k=0,1,\ldots,n,
\]

với cách xử lý biên phù hợp khi \(p=0\) hoặc \(1\).

Bernoulli là một phép thử, còn nhị thức đếm số thành công trong \(n\) phép thử độc lập có cùng tham số. Một trường hợp Bernoulli tương ứng nhị thức với \(n=1\).

### 11.2. Kỳ vọng giống nhau nhưng phân phối khác nhau

Với \(p=1/2\), hai biến độc lập cho tổng:

\[
P(S_2=0)=\frac14,
\quad P(S_2=1)=\frac12,
\quad P(S_2=2)=\frac14.
\]

Nếu \(X_2=X_1\), tổng chỉ có thể là 0 hoặc 2, mỗi giá trị xác suất \(1/2\). Cả hai mô hình đều có kỳ vọng tổng bằng 1, nhưng độ biến động và xác suất các kết quả khác nhau.

Vì vậy chỉ biết \(np\) không đủ để xác định phân phối tổng.

## 12. Các chỉ báo của nhiều loại kết quả có thể phụ thuộc

Giả sử trạng thái cuối cùng của một yêu cầu có ba loại rời nhau:

- Thành công: xác suất \(0{,}85\).
- Lỗi kiểm tra đầu vào: xác suất \(0{,}10\).
- Lỗi máy chủ: xác suất \(0{,}05\).

Đặt ba biến chỉ báo \(I_1,I_2,I_3\) cho ba loại. Mỗi biến riêng lẻ là Bernoulli với tham số tương ứng. Nhưng:

\[
I_1+I_2+I_3=1
\]

trong mọi kết quả.

Với hai loại khác nhau:

\[
P(I_i=1,I_j=1)=0,
\]

trong khi tích hai xác suất riêng dương. Vì vậy chúng không độc lập.

Đây là một lưu ý khi mã hóa dữ liệu bằng nhiều cột 0–1: mỗi cột có thể là Bernoulli, nhưng cả vector không tự trở thành một tập biến Bernoulli độc lập.

Nếu các nhãn là những thuộc tính có thể cùng đúng, chẳng hạn “dùng bộ nhớ đệm” và “đáp ứng thời hạn”, tổng chỉ báo không nhất thiết bằng 1. Khi đó phải mô tả phân phối chung theo cách khác.

## 13. Tham số mô hình và tỷ lệ quan sát

Giả sử quan sát \(n\ge1\) kết quả nhị phân:

\[
x_1,x_2,\ldots,x_n\in\{0,1\}.
\]

Có \(k=\sum_i x_i\) kết quả bằng 1. Tỷ lệ quan sát là:

\[
\widehat p=\frac{k}{n}.
\]

Cần phân biệt:

- \(p\): tham số xác suất trong mô hình.
- \(\widehat p\): tỷ lệ tính từ một mẫu cụ thể.

Nếu chọn đều một bản ghi trong tập cố định có \(k\) bản ghi bằng 1 trên tổng \(n\), xác suất chọn trúng bản ghi bằng 1 đúng bằng \(k/n\).

Nếu muốn dùng \(k/n\) để ước lượng xác suất của quá trình sinh dữ liệu trong tương lai, cần thêm giả thiết về cơ chế lấy mẫu và sự ổn định của quá trình. Dữ liệu hữu hạn không làm tham số lý thuyết trở thành một con số được biết chính xác.

### 13.1. Trung bình mẫu dưới giả thiết độc lập cùng phân phối

Nếu \(X_1,\ldots,X_n\) độc lập, cùng Bernoulli\((p)\), đặt:

\[
\widehat p=\frac1n\sum_{i=1}^{n}X_i.
\]

Khi đó:

\[
\mathbb E[\widehat p]=p,
\]

\[
\operatorname{Var}(\widehat p)=\frac{p(1-p)}{n}.
\]

Công thức phương sai dùng tính độc lập để cộng phương sai của các chỉ báo. Khi dữ liệu phụ thuộc, chẳng hạn nhiều yêu cầu trong cùng một đợt sự cố, không được tự áp dụng công thức này.

Cỡ mẫu lớn làm giảm phương sai trong mô hình nêu trên, nhưng không tự sửa một cơ chế lấy mẫu thiên lệch hoặc việc phân loại kết quả sai.

## 14. Mô phỏng một phép thử Bernoulli

Nếu \(U\) đều trên \([0,1)\), đặt:

\[
X=
\begin{cases}
1,&U<p,\\
0,&U\ge p.
\end{cases}
\]

Vì đoạn \([0,p)\) dài \(p\), ta có \(P(X=1)=p\). Đây là cách xây dựng Bernoulli bằng phép ngưỡng trên một biến đều.

Ví dụ minh họa bằng Python:

```python
from random import Random


def sample_bernoulli(p, rng):
    if not 0 <= p <= 1:
        raise ValueError("p phải nằm trong [0, 1]")
    return int(rng.random() < p)


rng = Random(2026)
p = 0.2
n = 10_000
samples = [sample_bernoulli(p, rng) for _ in range(n)]

success_count = sum(samples)
observed_rate = success_count / n

print(success_count)
print(observed_rate)
```

Mã dùng bộ sinh số giả ngẫu nhiên để mô phỏng giả thiết lấy mẫu đều. Seed cố định giúp tái lập cùng dãy kết quả; nó không phải bằng chứng toán học cho độc lập của một quá trình thực tế.

Trong mô hình \(n\) phép thử độc lập với \(p=0{,}2\), kỳ vọng số kết quả bằng 1 là \(np=2000\), nhưng một lần mô phỏng không bắt buộc cho đúng 2000. Tỷ lệ \(0{,}2\) là tham số mô hình, không phải chỉ tiêu buộc mỗi lô hữu hạn đạt chính xác.

Cũng không kết luận \(p=0\) chỉ vì một mẫu nhỏ không có kết quả bằng 1. Một biến cố có xác suất dương nhưng nhỏ vẫn có thể không xuất hiện trong hữu hạn quan sát.

## 15. Quy trình xây dựng mô hình Bernoulli

### Bước 1: xác định một lần thử

Một lần gửi yêu cầu, một phần tử được xét hay một lần chạy thuật toán? Tránh trộn một phép thử với một lô nhiều phép thử.

### Bước 2: định nghĩa chính xác giá trị 1

Viết một biến cố \(A\) rõ ràng. Sau đó đặt \(X=\mathbf1_A\). Giá trị 0 phải là phần đối trong phạm vi mô hình.

### Bước 3: xác định tham số

\[
p=P(A).
\]

Tham số có thể đến từ giả thiết bài toán, phép đếm, một mô hình xác suất khác hoặc được ước lượng từ dữ liệu. Cần nêu nguồn và phạm vi của nó.

### Bước 4: kiểm tra câu hỏi cần trả lời

Một kết quả riêng, số lần xuất hiện trong nhiều lượt, chi phí hai mức hay tỷ lệ mẫu? Mỗi câu hỏi có thể dùng Bernoulli làm thành phần nhưng không nhất thiết có đáp án trực tiếp từ một phân phối Bernoulli duy nhất.

### Bước 5: ghi thêm giả thiết nếu có nhiều lượt

Độc lập, cùng tham số và số lượt cố định là những điều kiện riêng. Chúng không nằm sẵn trong định nghĩa của từng biến Bernoulli.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Có hai kết quả nên mỗi kết quả bằng \(1/2\) | Dùng tham số \(p\) theo mô hình; cân bằng chỉ là trường hợp đặc biệt |
| “Thành công” luôn là kết quả tốt | Xác định rõ biến cố được mã hóa bằng 1 |
| Phép thử gốc phải chỉ có hai kết quả | Có thể lấy chỉ báo của một biến cố trong không gian mẫu nhiều kết quả |
| Nhiều biến đều Bernoulli nên độc lập | Cần mô tả phân phối chung hoặc giả thiết độc lập riêng |
| Số thành công trong nhiều lượt vẫn là Bernoulli | Tổng có thể nhận nhiều giá trị; nhị thức cần các giả thiết bổ sung |
| Kỳ vọng \(p\) là một giá trị đầu ra có thể xuất hiện | Một lần Bernoulli chỉ cho 0 hoặc 1 |
| Tỷ lệ mẫu chính là tham số thật | Phân biệt xác suất mô hình với thống kê từ mẫu |
| Phương sai nhỏ nghĩa là tỷ lệ lỗi nhỏ | Phương sai nhỏ cả khi \(p\) gần 0 lẫn gần 1 |
| Các cột nhị phân luôn có thể nhân xác suất riêng | Những cột có thể xung khắc hoặc phụ thuộc |

## 17. Bài tập tự kiểm tra

### Bài 1: viết phân phối

Một phần tử được chọn vào mẫu với xác suất \(0{,}15\). Đặt \(X=1\) nếu được chọn. Viết PMF, kỳ vọng và phương sai.

**Gợi ý lời giải:** \(P(X=1)=0{,}15\), \(P(X=0)=0{,}85\); \(\mathbb E[X]=0{,}15\); \(\operatorname{Var}(X)=0{,}15\times0{,}85=0{,}1275\).

### Bài 2: biến chỉ báo từ không gian nhiều kết quả

Chọn đều một số từ \(\{1,2,\ldots,10\}\), đặt \(X=1\) nếu số đó chia hết cho 3. Tìm tham số Bernoulli.

**Gợi ý lời giải:** Các số thuận lợi là \(3,6,9\), nên \(p=3/10\).

### Bài 3: đổi nhãn

Nếu \(X\sim\operatorname{Bernoulli}(0{,}8)\), tìm phân phối và phương sai của \(1-X\).

**Gợi ý lời giải:** \(1-X\sim\operatorname{Bernoulli}(0{,}2)\); phương sai bằng \(0{,}2\times0{,}8=0{,}16\).

### Bài 4: chi phí hai mức

Một thao tác tốn 1 đơn vị nếu không cần kiểm tra bổ sung và 6 đơn vị nếu cần. Xác suất cần kiểm tra bổ sung là \(0{,}3\). Tính chi phí kỳ vọng.

**Gợi ý lời giải:** Đặt \(C=1+5X\), với \(X\sim\operatorname{Bernoulli}(0{,}3)\). Kỳ vọng là \(1+5\times0{,}3=2{,}5\).

### Bài 5: phát hiện giả thiết thiếu

Hai biến \(X_1,X_2\) đều có phân phối Bernoulli\((0{,}4)\). Có thể kết luận xác suất cả hai bằng 1 là \(0{,}16\) không?

**Gợi ý lời giải:** Chưa. Kết luận đó cần độc lập. Nếu \(X_2=X_1\), xác suất cả hai bằng 1 là \(0{,}4\).

### Bài 6: đếm bằng chỉ báo

Có 100 tác vụ, tác vụ thứ \(i\) có xác suất cần thử lại là \(p_i\). Không biết các tác vụ có độc lập hay không. Có thể tính kỳ vọng số tác vụ cần thử lại không?

**Gợi ý lời giải:** Có. Đặt chỉ báo cho từng tác vụ; kỳ vọng tổng bằng \(\sum_{i=1}^{100}p_i\). Không cần độc lập cho kết quả kỳ vọng này, nhưng cần thêm thông tin để xác định phân phối hoặc phương sai của tổng nói chung.

## 18. Những điều cần nắm vững

Bernoulli mô tả một biến 0–1 với tham số \(p\): xác suất bằng 1 là \(p\), bằng 0 là \(1-p\), kỳ vọng là \(p\), phương sai là \(p(1-p)\). Biến chỉ báo biến một câu hỏi về biến cố thành một đại lượng số dễ cộng và lấy kỳ vọng.

Khi mở rộng sang nhiều phép thử, phải tách rõ các giả thiết độc lập và cùng tham số. Một mô hình nhị phân đơn giản chỉ hữu ích khi giá trị 1, phạm vi lấy mẫu và ý nghĩa của tham số đã được xác định chính xác.
