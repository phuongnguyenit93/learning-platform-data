# Phân phối siêu bội và lấy mẫu không hoàn lại

Một tập có 10 tác vụ, trong đó đúng 4 tác vụ mang nhãn cần kiểm tra đặc biệt. Chọn đều 3 tác vụ khác nhau để kiểm tra. Xác suất chọn được đúng 2 tác vụ mang nhãn là bao nhiêu?

Đây là bài toán **lấy mẫu không hoàn lại**: một phần tử đã được chọn không xuất hiện lại trong mẫu. Xác suất của lượt sau phụ thuộc những phần tử đã lấy, nên mô hình nhị thức với các lượt độc lập không phải công thức chính xác.

**Phân phối siêu bội** mô tả số phần tử thuộc một nhóm được chọn trong mẫu không hoàn lại từ một quần thể hữu hạn. Công thức của nó kết nối trực tiếp xác suất với tổ hợp, đồng thời cho thấy sự phụ thuộc giữa các lượt làm thay đổi phương sai như thế nào.

## 1. Mô hình và ba tham số

Giả sử có một quần thể gồm \(N\ge1\) phần tử phân biệt, trong đó:

- \(K\) phần tử được gọi là loại thành công.
- \(N-K\) phần tử còn lại là loại không thành công.
- Ta chọn một mẫu gồm \(n\) phần tử khác nhau, không hoàn lại.

Các tham số là số nguyên và thỏa:

\[
0\le K\le N,
\qquad
0\le n\le N.
\]

Giả thiết quan trọng là **mọi tập con gồm \(n\) phần tử đều có cùng xác suất được chọn**.

Đặt:

\[
X=\text{số phần tử thành công trong mẫu}.
\]

Khi đó ký hiệu:

\[
X\sim\operatorname{Hypergeometric}(N,K,n).
\]

Thứ tự ghi tham số có thể khác giữa tài liệu hoặc thư viện, nên cần đọc ý nghĩa thay vì chỉ dựa vào vị trí. Trong bài, thứ tự luôn là tổng quần thể, tổng thành công, cỡ mẫu.

### 1.1. “Thành công” chỉ là nhãn

Thành công có thể là phần tử lỗi, tác vụ ưu tiên, bản ghi có thuộc tính cần khảo sát hoặc thẻ một màu. Nó không nhất thiết là kết quả tốt.

Ví dụ, nếu \(K\) là số bản ghi bị lỗi và \(X\) đếm lỗi được chọn, công thức vẫn giữ nguyên. Chỉ ý nghĩa diễn giải thay đổi.

### 1.2. Không hoàn lại chưa đủ để bảo đảm siêu bội

Nếu mỗi phần tử có trọng số chọn khác nhau hoặc quy tắc cố tình ưu tiên một số nhóm, các mẫu kích thước \(n\) có thể không đồng khả năng. Khi ấy không được tự dùng công thức siêu bội chuẩn.

Một cơ chế tạo mẫu đều là chọn lần lượt, mỗi lần chọn đều một phần tử trong số còn lại. Với cơ chế đó, mọi mẫu không thứ tự kích thước \(n\) có cùng xác suất.

## 2. Miền giá trị của số thành công

Không thể chọn nhiều thành công hơn số có sẵn hoặc nhiều hơn cỡ mẫu:

\[
X\le K,
\qquad
X\le n.
\]

Mặt khác, trong mẫu có \(n-X\) phần tử không thành công. Vì toàn quần thể chỉ có \(N-K\) phần tử loại đó:

\[
n-X\le N-K.
\]

Suy ra:

\[
X\ge n-(N-K).
\]

Kết hợp với \(X\ge0\), miền giá trị là:

\[
\boxed{
\max(0,n-(N-K))\le X\le\min(n,K),
}
\]

với \(X\) nguyên.

### Ví dụ cận dưới không bằng 0

Một quần thể có \(N=10\), \(K=8\), chọn \(n=5\). Chỉ có 2 phần tử không thành công, nên mẫu 5 phần tử buộc chứa ít nhất 3 thành công:

\[
X\in\{3,4,5\}.
\]

Viết miền là \(0,1,\ldots,n\) mà không kiểm tra số lượng quần thể có thể khiến ta tính những trường hợp không thể xảy ra.

## 3. Suy ra hàm khối xác suất bằng tổ hợp

Vì mẫu không xét thứ tự và mọi mẫu kích thước \(n\) đồng khả năng, tổng số mẫu là:

\[
\binom Nn.
\]

Muốn có đúng \(k\) thành công:

1. Chọn \(k\) phần tử từ \(K\) phần tử thành công: có \(\binom Kk\) cách.
2. Chọn \(n-k\) phần tử từ \(N-K\) phần tử còn lại: có \(\binom{N-K}{n-k}\) cách.

Hai lựa chọn xác định duy nhất một mẫu hợp lệ. Theo quy tắc nhân, số mẫu thuận lợi là:

\[
\binom Kk\binom{N-K}{n-k}.
\]

Vì vậy:

\[
\boxed{
P(X=k)
=\frac{\binom Kk\binom{N-K}{n-k}}{\binom Nn},
}
\]

với \(k\) trong miền hợp lệ. Ngoài miền đó, xác suất bằng \(0\).

Đây là **hàm khối xác suất**, không phải mật độ liên tục. Xác suất tại một giá trị nguyên có thể dương.

### 3.1. Vì sao tổng xác suất bằng 1?

Mọi mẫu kích thước \(n\) có một số thành công xác định. Phân loại các mẫu theo số \(k\) tạo ra các nhóm rời nhau và phủ hết tập mẫu. Do đó:

\[
\sum_k\binom Kk\binom{N-K}{n-k}=\binom Nn.
\]

Chia hai vế cho \(\binom Nn\), ta được:

\[
\sum_kP(X=k)=1.
\]

Đẳng thức tổ hợp này là một dạng của đồng nhất thức Vandermonde. Ở đây, nó được giải thích bằng hai cách đếm cùng một tập mẫu.

## 4. Ví dụ đầy đủ: chọn 3 từ 10 phần tử

Cho:

\[
N=10,\qquad K=4,\qquad n=3.
\]

Có:

\[
\binom{10}{3}=120
\]

mẫu đồng khả năng. Miền giá trị \(X\) là \(0,1,2,3\).

| \(k\) | Số mẫu thuận lợi | \(P(X=k)\) |
|---:|---:|---:|
| 0 | \(\binom40\binom63=20\) | \(20/120=1/6\) |
| 1 | \(\binom41\binom62=60\) | \(60/120=1/2\) |
| 2 | \(\binom42\binom61=36\) | \(36/120=3/10\) |
| 3 | \(\binom43\binom60=4\) | \(4/120=1/30\) |

Tổng số mẫu là \(20+60+36+4=120\), kiểm tra đúng.

Xác suất có đúng hai thành công:

\[
P(X=2)=\frac{\binom42\binom61}{\binom{10}{3}}
=\frac{36}{120}=0{,}3.
\]

Xác suất có ít nhất một thành công thuận tiện hơn khi dùng biến cố đối:

\[
\begin{aligned}
P(X\ge1)
&=1-P(X=0)\\
&=1-\frac{\binom63}{\binom{10}{3}}\\
&=1-\frac16\\
&=\frac56.
\end{aligned}
\]

“Ít nhất một” và “đúng một” là hai câu hỏi khác nhau: trong ví dụ, hai xác suất lần lượt là \(5/6\) và \(1/2\).

## 5. Cùng bài toán dưới góc nhìn chọn theo thứ tự

Có thể chọn lần lượt ba phần tử rồi đếm số thành công. Nếu mỗi bước chọn đều trong phần còn lại, mô hình này cho cùng phân phối số lượng.

Ví dụ, xác suất không chọn thành công nào:

\[
\frac6{10}\cdot\frac5{9}\cdot\frac4{8}=\frac16.
\]

Sau mỗi lần lấy một phần tử không thành công, cả số phần tử loại đó lẫn tổng số còn lại đều giảm.

Một chuỗi loại cụ thể như “thành công, thành công, không thành công” có xác suất:

\[
\frac4{10}\cdot\frac3{9}\cdot\frac6{8}=0{,}1.
\]

Có ba vị trí để đặt phần tử không thành công trong một chuỗi có đúng hai thành công. Mỗi chuỗi loại trong trường hợp này có xác suất \(0{,}1\), nên tổng là \(0{,}3\).

Không được thay các thừa số bằng \((4/10)^2(6/10)\), vì xác suất có điều kiện ở lượt sau đã đổi.

### 5.1. Vì sao đếm có thứ tự và không thứ tự cho cùng đáp án?

Mỗi mẫu gồm \(n\) phần tử phân biệt có đúng \(n!\) cách sắp thứ tự. Khi cơ chế lấy mẫu tuần tự đều, mọi dãy \(n\) phần tử khác nhau có cùng xác suất:

\[
\frac1{N(N-1)\cdots(N-n+1)}.
\]

Gộp \(n!\) dãy tương ứng một mẫu cho xác suất:

\[
\frac{n!}{N(N-1)\cdots(N-n+1)}
=\frac1{\binom Nn}.
\]

Vì số cách sắp thứ tự bằng nhau cho mọi mẫu, việc bỏ thứ tự không tạo lệch trong mô hình này.

## 6. Các lượt không độc lập nhưng có cùng xác suất thành công riêng

Ở lượt đầu:

\[
P(\text{thành công})=\frac KN.
\]

Nếu lượt đầu thành công, xác suất thành công ở lượt thứ hai là:

\[
\frac{K-1}{N-1}.
\]

Nếu lượt đầu không thành công, xác suất thành công ở lượt thứ hai là:

\[
\frac K{N-1}.
\]

Khi \(0<K<N\), hai giá trị khác nhau. Các lượt phụ thuộc.

Tuy nhiên, nếu chưa biết kết quả các lượt trước, mỗi vị trí trong mẫu tuần tự vẫn có xác suất thành công bằng \(K/N\), do tính đối xứng của cơ chế chọn đều.

Hai phát biểu này không mâu thuẫn:

- Phân phối riêng của mỗi lượt giống nhau.
- Phân phối có điều kiện của lượt sau thay đổi theo kết quả trước.

Đây là một ví dụ quan trọng cho thấy “cùng xác suất riêng” không có nghĩa “độc lập”.

## 7. Kỳ vọng bằng tổng các chỉ báo

Đặt \(I_j=1\) nếu phần tử ở vị trí thứ \(j\) là thành công, và \(I_j=0\) nếu không. Khi đó:

\[
X=\sum_{j=1}^{n}I_j.
\]

Mỗi \(I_j\) có kỳ vọng:

\[
\mathbb E[I_j]=\frac KN.
\]

Tính tuyến tính của kỳ vọng không yêu cầu độc lập, nên:

\[
\boxed{\mathbb E[X]=n\frac KN.}
\]

Với ví dụ \(N=10,K=4,n=3\):

\[
\mathbb E[X]=3\times\frac4{10}=1{,}2.
\]

Một mẫu cụ thể không thể có \(1{,}2\) phần tử thành công. Kỳ vọng là trung bình theo phân phối, không bắt buộc là một giá trị nguyên khả dĩ.

## 8. Phương sai và hệ số hiệu chỉnh quần thể hữu hạn

Đặt:

\[
p=\frac KN.
\]

Với \(N>1\), phương sai siêu bội là:

\[
\boxed{
\operatorname{Var}(X)
=np(1-p)\frac{N-n}{N-1}.
}
\]

So với phương sai nhị thức \(np(1-p)\), có thêm thừa số:

\[
\frac{N-n}{N-1}.
\]

Đây là hệ số hiệu chỉnh quần thể hữu hạn cho phương sai của tổng đếm, trong mô hình lấy mẫu không hoàn lại.

Với \(1\le n\le N\), hệ số không vượt \(1\). Khi lấy toàn bộ quần thể, \(n=N\), số thành công chắc chắn bằng \(K\), nên phương sai bằng \(0\).

### 8.1. Suy ra từ quan hệ giữa các chỉ báo

Với hai vị trí khác nhau \(i\ne j\):

\[
P(I_i=1,I_j=1)
=\frac KN\frac{K-1}{N-1}.
\]

Vì \(\mathbb E[I_i]=\mathbb E[I_j]=p\), hiệp phương sai là:

\[
\begin{aligned}
\operatorname{Cov}(I_i,I_j)
&=\mathbb E[I_iI_j]-\mathbb E[I_i]\mathbb E[I_j]\\
&=\frac{K(K-1)}{N(N-1)}-p^2\\
&=-\frac{p(1-p)}{N-1}.
\end{aligned}
\]

Khi \(0<K<N\), hiệp phương sai âm. Việc đã chọn một thành công làm phần còn lại có tỷ lệ thành công thấp hơn.

Áp dụng công thức phương sai tổng:

\[
\begin{aligned}
\operatorname{Var}(X)
&=\sum_{j=1}^{n}\operatorname{Var}(I_j)
+2\sum_{i<j}\operatorname{Cov}(I_i,I_j)\\
&=np(1-p)-n(n-1)\frac{p(1-p)}{N-1}\\
&=np(1-p)\frac{N-n}{N-1}.
\end{aligned}
\]

Với \(n<2\), không có cặp vị trí khác nhau; phần tổng hiệp phương sai rỗng và công thức vẫn phù hợp khi \(N>1\).

### 8.2. Ví dụ số

Với \(N=10,K=4,n=3\):

\[
\operatorname{Var}(X)
=3\times0{,}4\times0{,}6\times\frac79
=0{,}56.
\]

Mô hình nhị thức với cùng \(n,p\) có phương sai \(0{,}72\). Hai kỳ vọng giống nhau nhưng mức biến động khác nhau.

Nếu \(N=1\), chỉ có các mẫu kích thước 0 hoặc 1, và số thành công là xác định theo tham số. Phương sai bằng \(0\); không dùng công thức có mẫu \(N-1=0\).

## 9. So sánh siêu bội với nhị thức

| Đặc điểm | Siêu bội | Nhị thức |
|---|---|---|
| Cơ chế chuẩn | Chọn đều mẫu không hoàn lại từ quần thể cố định | \(n\) phép thử độc lập cùng xác suất thành công |
| Số thành công trong quần thể | Cố định bằng \(K\) | Không cần một quần thể hữu hạn có \(K\) cố định |
| Xác suất lượt sau khi biết lịch sử | Thường thay đổi | Vẫn bằng \(p\) |
| Kỳ vọng | \(nK/N\) | \(np\) |
| Phương sai khi \(p=K/N\) | \(np(1-p)(N-n)/(N-1)\) | \(np(1-p)\) |
| Cận số thành công | Bị giới hạn bởi cả \(K\) và cỡ mẫu | Từ 0 tới \(n\) |

Trong ví dụ \(N=10,K=4,n=3\), nếu nhầm dùng nhị thức:

\[
P(X=2)\approx\binom32(0{,}4)^2(0{,}6)=0{,}288,
\]

trong khi xác suất siêu bội đúng bằng \(0{,}3\).

Xác suất có ít nhất một thành công theo nhị thức là:

\[
1-(0{,}6)^3=0{,}784,
\]

còn siêu bội cho \(5/6\approx0{,}8333\).

Đây là hai mô hình khác nhau, không chỉ hai công thức viết khác nhau cho cùng một phép thử.

## 10. Khi nào có thể xấp xỉ bằng nhị thức?

Nếu cỡ mẫu nhỏ so với quần thể, việc lấy đi vài phần tử chỉ làm tỷ lệ thành công thay đổi ít. Khi đó mô hình siêu bội có thể gần nhị thức với:

\[
p=K/N.
\]

Ví dụ, nếu \(N\) rất lớn còn \(n\) nhỏ, hệ số:

\[
\frac{N-n}{N-1}
\]

gần \(1\), nên phương sai hai mô hình gần nhau.

Một phát biểu giới hạn chính xác là: nếu giữ \(n\) cố định, cho \(N\to\infty\) và \(K/N\to p\), thì phân phối siêu bội tương ứng tiến tới phân phối nhị thức \(\operatorname{Binomial}(n,p)\).

Không nên xem một ngưỡng tỷ lệ mẫu kinh nghiệm là bảo đảm cho mọi sai số. Mức độ phù hợp còn phụ thuộc xác suất đang tính và yêu cầu độ chính xác. Nếu có thể tính siêu bội trực tiếp với dữ liệu đã biết, đó là mô hình chính xác cho giả thiết lấy mẫu đều không hoàn lại.

Quan sát hệ số hiệu chỉnh gần 1 giúp kiểm tra trực giác về phương sai; riêng điều đó chưa chứng minh mọi xác suất đuôi đều được xấp xỉ đủ tốt.

## 11. Các trường hợp biên giúp kiểm tra công thức

### 11.1. Mẫu rỗng

Nếu \(n=0\), không chọn phần tử nào:

\[
P(X=0)=1.
\]

### 11.2. Không có thành công trong quần thể

Nếu \(K=0\), mọi mẫu có \(X=0\).

### 11.3. Mọi phần tử đều là thành công

Nếu \(K=N\), mọi mẫu có \(X=n\).

### 11.4. Lấy toàn bộ quần thể

Nếu \(n=N\), số thành công bằng đúng \(K\), nên:

\[
P(X=K)=1.
\]

### 11.5. Chỉ chọn một phần tử

Nếu \(n=1\), \(X\) chỉ nhận 0 hoặc 1, với:

\[
P(X=1)=K/N.
\]

Đó là một phân phối Bernoulli. Một lượt không thể thể hiện sự phụ thuộc giữa nhiều lượt; sự khác biệt lấy mẫu hoàn lại và không hoàn lại chỉ xuất hiện khi có nhiều lựa chọn.

## 12. Đổi nhóm được đếm và xét phần bù của mẫu

### 12.1. Đếm phần tử không thành công

Nếu \(X\) đếm thành công trong mẫu, thì:

\[
Y=n-X
\]

đếm phần tử không thành công. Vì nhóm đó có \(N-K\) phần tử:

\[
Y\sim\operatorname{Hypergeometric}(N,N-K,n).
\]

Đổi nhóm được đếm không thay đổi cơ chế chọn mẫu.

### 12.2. Xét những phần tử không được chọn

Mẫu đã chọn có \(n\) phần tử, phần bù có \(N-n\) phần tử. Vì mẫu chọn đều, phần bù cũng là một mẫu đều có kích thước \(N-n\).

Nếu phần bù có \(Z\) thành công, thì:

\[
Z=K-X,
\]

và:

\[
Z\sim\operatorname{Hypergeometric}(N,K,N-n).
\]

Quan hệ này hữu ích khi gần như lấy hết quần thể: có thể phân tích số thành công bị bỏ lại thay vì số thành công được chọn.

## 13. Tính xác suất trong mã mà không liệt kê mọi mẫu

Số mẫu \(\binom Nn\) có thể rất lớn, nhưng không cần tạo danh sách mọi mẫu để tính một xác suất.

Ví dụ minh họa bằng Python với số tổ hợp nguyên và phân số chính xác:

```python
from fractions import Fraction
from math import comb


def hypergeom_pmf(N, K, n, k):
    # Các tham số được giả sử là số nguyên.
    if N < 1 or not 0 <= K <= N or not 0 <= n <= N:
        raise ValueError("Tham số quần thể hoặc cỡ mẫu không hợp lệ")

    lower = max(0, n - (N - K))
    upper = min(n, K)
    if not lower <= k <= upper:
        return Fraction(0)

    favorable = comb(K, k) * comb(N - K, n - k)
    total = comb(N, n)
    return Fraction(favorable, total)


print(hypergeom_pmf(10, 4, 3, 2))
# 3/10

at_least_one = 1 - hypergeom_pmf(10, 4, 3, 0)
print(at_least_one)
# 5/6
```

Đoạn mã giả sử đã có các tham số nguyên đúng loại; nó kiểm tra miền giá trị và tránh gọi tổ hợp với các chỉ số ngoài miền hợp lệ.

Với tham số rất lớn hoặc cần tính nhiều xác suất, triển khai số có thể dùng các kỹ thuật như log xác suất hoặc truy hồi giữa các giá trị liên tiếp. Không nên tự tính giai thừa bằng số thực rồi chia, vì các giá trị trung gian có thể vượt phạm vi biểu diễn dù xác suất cuối cùng vẫn nằm trong \([0,1]\).

Lập luận tổ hợp giúp giảm bài toán từ liệt kê toàn bộ tập mẫu sang tính một số biểu thức. Tuy vậy, chi phí tính với số nguyên rất lớn còn phụ thuộc số bit của chúng; không coi mọi phép tổ hợp lớn là thao tác thời gian hằng số.

## 14. Các giả thiết dễ bị bỏ sót trong ứng dụng phần mềm

### 14.1. Tập dữ liệu phải được xem là quần thể cố định

Nếu có \(N\) bản ghi với đúng \(K\) bản ghi mang nhãn, chọn đều \(n\) bản ghi khác nhau cho mô hình siêu bội.

Nếu bản ghi mới liên tục được thêm vào trong lúc lấy mẫu, hoặc nhãn thay đổi, cần xác định ảnh chụp dữ liệu hoặc mô hình động. Không mặc nhiên coi \(N,K\) cố định khi quy trình thực tế không như vậy.

### 14.2. Chọn phần tử khác với chọn cụm

Chọn đều một máy chủ rồi lấy toàn bộ bản ghi của máy đó không giống chọn đều \(n\) bản ghi từ toàn hệ thống. Các mẫu bản ghi có thể không cùng kích thước hoặc không đồng khả năng.

### 14.3. Dừng sớm làm thay đổi đại lượng cần mô tả

Phân phối siêu bội trong bài dùng cỡ mẫu \(n\) cố định từ trước. Nếu lấy cho tới khi gặp thành công đầu tiên hoặc cho tới khi đủ một số thành công, số lần lấy là biến ngẫu nhiên khác. Không dùng PMF ở trên như thể cỡ mẫu vẫn cố định.

### 14.4. Số thành công trong quần thể có thể chưa biết

Mô hình chuẩn giả sử \(K\) là tham số đã xác định. Nếu \(K\) chưa biết, công thức có thể được dùng như một họ mô hình theo \(K\), nhưng chưa thể cho một xác suất số duy nhất nếu không có thêm dữ kiện hoặc giả thiết về \(K\).

Nếu \(K\) được xem là biến ngẫu nhiên, cần kết hợp các phân phối có điều kiện theo \(K\) bằng công thức xác suất toàn phần. Đó là một mô hình bổ sung, không phải thao tác thay một con số tùy ý vào công thức.

## 15. Quy trình giải một bài siêu bội

1. Xác định quần thể \(N\), số phần tử được đếm \(K\), cỡ mẫu \(n\).
2. Kiểm tra chọn không hoàn lại và mọi mẫu kích thước \(n\) có đồng khả năng không.
3. Định nghĩa \(X\) rõ ràng: đếm loại nào trong mẫu nào.
4. Tìm cận dưới, cận trên hợp lệ của \(X\).
5. Dùng PMF cho “đúng \(k\)”; cộng các giá trị hoặc dùng phần bù cho “ít nhất”, “nhiều nhất”.
6. Kiểm tra kết quả bằng trường hợp biên hoặc một cách đếm khác.
7. Khi tính phương sai, giữ hệ số hiệu chỉnh và xử lý riêng \(N=1\).

Việc xác định đúng cơ chế lấy mẫu quan trọng hơn việc nhận ra các con số trong đề. Một đề có \(N,K,n\) nhưng chọn có hoàn lại hoặc có ưu tiên vẫn có thể cần mô hình khác.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Dùng nhị thức vì mỗi lượt có hai loại kết quả | Kiểm tra độc lập và hoàn lại; không hoàn lại từ quần thể cố định dẫn đến siêu bội khi chọn đều |
| Đặt miền \(0\) tới \(n\) trong mọi bài | Giới hạn thêm bởi số lượng thành công và không thành công có sẵn |
| Nhân cùng tỷ lệ \(K/N\) qua các lượt | Cập nhật xác suất theo những phần tử đã lấy |
| Cùng xác suất riêng nghĩa là độc lập | Các xác suất có điều kiện vẫn thay đổi theo lịch sử |
| Kỳ vọng \(nK/N\) đòi hỏi độc lập | Tính tuyến tính của kỳ vọng không cần độc lập |
| Bỏ hệ số hiệu chỉnh phương sai | Lấy mẫu không hoàn lại tạo phụ thuộc âm giữa các chỉ báo thành công |
| Mọi cách lấy \(n\) phần tử khác nhau đều là siêu bội | Cần giả thiết mẫu đều hoặc cơ chế tương đương |
| Áp dụng khi dừng ngay sau một thành công | Cỡ mẫu không còn cố định; phải mô tả lại biến ngẫu nhiên |

## 17. Bài tập tự kiểm tra

### Bài 1: xác suất đúng một

Có 12 phần tử, gồm 3 phần tử mang nhãn. Chọn đều 4 phần tử không hoàn lại. Tính xác suất chọn đúng một phần tử mang nhãn.

**Gợi ý lời giải:** \(\binom31\binom93/\binom{12}4=252/495=28/55\).

### Bài 2: kiểm tra miền giá trị

Có \(N=15\), \(K=11\), chọn \(n=7\). Số thành công có thể nhận những giá trị nào?

**Gợi ý lời giải:** Chỉ có 4 phần tử không thành công, nên cận dưới là \(7-4=3\), cận trên là 7. Miền là \(3,4,5,6,7\).

### Bài 3: kỳ vọng và phương sai

Cho \(N=20,K=5,n=4\). Tính kỳ vọng và phương sai số thành công.

**Gợi ý lời giải:** \(p=1/4\), kỳ vọng bằng 1. Phương sai là \(4(1/4)(3/4)(16/19)=12/19\).

### Bài 4: lấy toàn bộ

Cho \(N=20,K=5,n=20\). Phân phối của \(X\) là gì? Vì sao không dùng một phân phối nhị thức với \(p=1/4\)?

**Gợi ý lời giải:** \(X=5\) chắc chắn. Nhị thức sẽ mô tả các lượt độc lập và cho số thành công biến động, trái với việc lấy hết một quần thể có đúng 5 thành công.

### Bài 5: một mẫu không đồng đều

Có 10 bản ghi, 4 bản ghi mang nhãn. Một quy trình chọn 3 bản ghi khác nhau nhưng ưu tiên bản ghi mang nhãn với trọng số cao hơn. Có thể áp dụng ngay công thức siêu bội với \(N=10,K=4,n=3\) không?

**Gợi ý lời giải:** Không. Không hoàn lại vẫn đúng, nhưng các mẫu kích thước 3 không còn được bảo đảm đồng khả năng. Cần mô hình hóa quy tắc chọn có trọng số.

### Bài 6: mẫu và phần bù

Một quần thể có \(N=30,K=8\). Chọn đều \(n=27\) phần tử, đếm số thành công \(X\). Hãy mô tả phân phối của \(8-X\).

**Gợi ý lời giải:** Đó là số thành công trong 3 phần tử bị bỏ lại, nên \(8-X\sim\operatorname{Hypergeometric}(30,8,3)\).

## 18. Những điều cần nắm vững

Siêu bội mô tả số thành công trong một mẫu đều không hoàn lại từ quần thể hữu hạn có số thành công cố định. PMF được suy ra bằng số cách chọn thành công và không thành công, chia cho tổng số mẫu.

Kỳ vọng bằng \(nK/N\), còn phương sai có hệ số hiệu chỉnh do các lượt phụ thuộc. Phân biệt đúng lấy mẫu có hoàn lại, không hoàn lại, lấy mẫu theo trọng số và quy tắc dừng là điều quyết định trước khi áp dụng công thức.
