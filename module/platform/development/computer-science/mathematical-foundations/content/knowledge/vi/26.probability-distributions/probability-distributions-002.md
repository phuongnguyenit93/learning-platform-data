# Phân phối nhị thức và số lần thành công

Trong một quy trình có nhiều lần thử, ta thường quan tâm số lần một sự kiện xảy ra. Ví dụ, số yêu cầu được máy chủ xử lý thành công trong 20 yêu cầu độc lập, số câu trả lời đúng trong một bài kiểm tra trắc nghiệm, hoặc số gói tin truyền thành công trong một loạt lần gửi. Khi mỗi lần thử chỉ có hai kết quả và xác suất thành công được giữ cố định, số lần thành công có thể được mô tả bằng **phân phối nhị thức**.

Phân phối nhị thức là một mô hình xác suất rời rạc cơ bản. Nó kết hợp quy tắc đếm tổ hợp với xác suất của các lần thử độc lập, giúp tính xác suất đạt đúng, ít nhất hoặc nhiều nhất một số lần thành công nhất định.

## 1. Phép thử Bernoulli

Một **phép thử Bernoulli** là phép thử chỉ có hai kết quả được quy ước:

- **Thành công** (success), xảy ra với xác suất \(p\).
- **Thất bại** (failure), xảy ra với xác suất \(1-p\).

Ta thường viết:

\[
P(\text{thành công})=p,\qquad
P(\text{thất bại})=q=1-p,
\]

trong đó \(0\leq p\leq1\).

Tên gọi thành công và thất bại chỉ là nhãn cho hai kết quả cần nghiên cứu. “Thành công” không nhất thiết mang ý nghĩa tốt trong đời sống; nó có thể là sự kiện có lỗi, khách hàng rời bỏ dịch vụ hoặc một điều kiện được thỏa mãn, tùy cách mô hình hóa.

Ví dụ, nếu một yêu cầu API có xác suất xử lý thành công là \(0.98\), ta có thể quy ước:

\[
p=0.98,\qquad q=0.02.
\]

Mỗi yêu cầu riêng lẻ được mô tả bằng một phép thử Bernoulli nếu kết quả chỉ được phân thành thành công hoặc thất bại.

## 2. Dãy phép thử Bernoulli và biến đếm thành công

Xét \(n\) phép thử Bernoulli thỏa mãn hai điều kiện:

1. Các phép thử **độc lập** với nhau.
2. Mỗi phép thử có cùng xác suất thành công \(p\).

Một dãy phép thử như vậy được gọi là **dãy phép thử Bernoulli**. Gọi \(X\) là số lần thành công trong \(n\) phép thử:

\[
X=\text{số lần thành công trong }n\text{ phép thử}.
\]

Vì mỗi phép thử chỉ đóng góp 0 hoặc 1 vào số lần thành công, nên:

\[
X\in\{0,1,2,\ldots,n\}.
\]

Nếu mỗi phép thử có biến chỉ báo \(I_i\), với \(I_i=1\) khi lần thử thứ \(i\) thành công và \(I_i=0\) khi thất bại, thì:

\[
\boxed{X=I_1+I_2+\cdots+I_n}.
\]

Mỗi \(I_i\) có phân phối Bernoulli với xác suất thành công \(p\). Do các phép thử độc lập, các biến chỉ báo cũng độc lập.

## 3. Công thức phân phối nhị thức

Nếu \(X\) là số lần thành công trong \(n\) phép thử Bernoulli độc lập, cùng xác suất thành công \(p\), ta nói:

\[
\boxed{X\sim\operatorname{Binomial}(n,p)}
\]

hay viết gọn là \(X\sim B(n,p)\).

Xác suất có đúng \(k\) lần thành công là:

\[
\boxed{
P(X=k)=\binom{n}{k}p^k(1-p)^{n-k}
}
\]

với \(k=0,1,\ldots,n\), trong đó:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}.
\]

Nếu \(k\) không phải số nguyên trong đoạn từ 0 đến \(n\), xác suất \(P(X=k)\) bằng 0.

Ở hai trường hợp biên:

- Nếu \(p=0\), mọi phép thử đều thất bại và \(P(X=0)=1\).
- Nếu \(p=1\), mọi phép thử đều thành công và \(P(X=n)=1\).

### Vì sao công thức có dạng này?

Để có đúng \(k\) lần thành công:

1. Ta cần chọn \(k\) vị trí trong \(n\) lần thử để đặt kết quả thành công. Có \(\binom{n}{k}\) cách chọn vị trí.
2. Với một cách chọn vị trí cố định, xác suất các vị trí đó đều thành công là \(p^k\).
3. Các lần còn lại có \(n-k\) thất bại, với xác suất \(q^{n-k}=(1-p)^{n-k}\).
4. Do các phép thử độc lập, xác suất của một mẫu kết quả cụ thể là \(p^k(1-p)^{n-k}\).

Mỗi cách chọn vị trí tạo ra một mẫu kết quả khác nhau và các mẫu này loại trừ nhau. Nhân số mẫu với xác suất của một mẫu:

\[
P(X=k)
=\binom{n}{k}p^k(1-p)^{n-k}.
\]

Hệ số tổ hợp xuất hiện vì ta chỉ quan tâm số lần thành công, không quan tâm các lần thành công nằm ở vị trí nào.

## 4. Ví dụ: Tính xác suất có đúng hai lần thành công

Một hệ thống thực hiện 5 yêu cầu độc lập. Mỗi yêu cầu có xác suất thành công \(p=0.3\). Gọi \(X\) là số yêu cầu thành công. Khi đó:

\[
X\sim\operatorname{Binomial}(5,0.3).
\]

Xác suất có đúng 2 yêu cầu thành công:

\[
\begin{aligned}
P(X=2)
&=\binom{5}{2}(0.3)^2(0.7)^3\\
&=10\cdot0.09\cdot0.343\\
&=\boxed{0.3087}.
\end{aligned}
\]

Vậy xác suất có đúng hai yêu cầu thành công là \(0.3087\), tương đương 30,87%.

Lưu ý, xác suất của một thứ tự cụ thể như thành công, thất bại, thành công, thất bại, thất bại chỉ là:

\[
0.3^2\cdot0.7^3=0.03087.
\]

Có 10 cách chọn hai vị trí thành công trong 5 vị trí, nên xác suất tổng cộng lớn gấp 10 lần.

## 5. Bảng phân phối nhị thức

Xét \(n=3\), \(p=0.5\). Khi đó \(X\sim B(3,0.5)\). Ta tính:

\[
P(X=k)=\binom{3}{k}(0.5)^k(0.5)^{3-k}.
\]

| Số lần thành công \(k\) | \(\binom{3}{k}\) | \(P(X=k)\) |
|---:|---:|---:|
| 0 | 1 | \(1/8\) |
| 1 | 3 | \(3/8\) |
| 2 | 3 | \(3/8\) |
| 3 | 1 | \(1/8\) |

Tổng các xác suất:

\[
\frac18+\frac38+\frac38+\frac18=1.
\]

Đây là điều kiện cần có của một phân phối xác suất. Tổng xác suất của tất cả các số lần thành công có thể xảy ra phải bằng 1.

Tính chất này cũng suy ra từ khai triển nhị thức Newton:

\[
\begin{aligned}
\sum_{k=0}^{n}P(X=k)
&=\sum_{k=0}^{n}\binom{n}{k}p^k(1-p)^{n-k}\\
&=(p+(1-p))^n\\
&=1.
\end{aligned}
\]

## 6. Tính xác suất “ít nhất”, “nhiều nhất” và “trong khoảng”

Không phải bài toán nào cũng hỏi xác suất có đúng \(k\) lần thành công. Ta thường gặp các yêu cầu dạng:

- **Ít nhất \(k\) lần:** \(P(X\geq k)\).
- **Nhiều nhất \(k\) lần:** \(P(X\leq k)\).
- **Ít hơn \(k\) lần:** \(P(X<k)\).
- **Nhiều hơn \(k\) lần:** \(P(X>k)\).
- **Từ \(a\) đến \(b\) lần, kể cả hai đầu:** \(P(a\leq X\leq b)\).

Ta tính bằng cách cộng các xác suất điểm:

\[
P(X\leq k)=\sum_{j=0}^{k}
\binom{n}{j}p^j(1-p)^{n-j}.
\]

\[
P(X\geq k)=\sum_{j=k}^{n}
\binom{n}{j}p^j(1-p)^{n-j}.
\]

Một số trường hợp có thể dùng biến cố đối để tính nhanh:

\[
\boxed{P(X\geq1)=1-P(X=0)=1-(1-p)^n}.
\]

Tương tự:

\[
P(X>k)=1-P(X\leq k).
\]

### Ví dụ: Ít nhất một yêu cầu thành công

Một dịch vụ nhận 4 yêu cầu độc lập, mỗi yêu cầu thành công với xác suất \(0.1\). Xác suất có ít nhất một yêu cầu thành công là:

\[
\begin{aligned}
P(X\geq1)
&=1-P(X=0)\\
&=1-(1-0.1)^4\\
&=1-0.9^4\\
&=\boxed{0.3439}.
\end{aligned}
\]

Ta chỉ cần tính trường hợp không có yêu cầu nào thành công rồi lấy 1 trừ đi, thay vì cộng bốn xác suất \(P(X=1),\ldots,P(X=4)\).

## 7. Kỳ vọng và phương sai của phân phối nhị thức

Với \(X\sim B(n,p)\), kỳ vọng và phương sai có công thức:

\[
\boxed{\mathbb{E}[X]=np}
\]

và

\[
\boxed{\operatorname{Var}(X)=np(1-p)=npq}.
\]

Độ lệch chuẩn là:

\[
\boxed{\sigma_X=\sqrt{np(1-p)}}.
\]

### Giải thích bằng biến chỉ báo

Viết \(X=I_1+\cdots+I_n\), trong đó \(I_i\) là biến chỉ báo lần thử thứ \(i\) thành công. Với mỗi \(I_i\):

\[
\mathbb{E}[I_i]=p,\qquad
\operatorname{Var}(I_i)=p(1-p).
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[X]
=\sum_{i=1}^{n}\mathbb{E}[I_i]
=np.
\]

Vì các phép thử độc lập nên các biến chỉ báo độc lập; phương sai của tổng bằng tổng phương sai:

\[
\operatorname{Var}(X)
=\sum_{i=1}^{n}\operatorname{Var}(I_i)
=np(1-p).
\]

### Diễn giải

- \(np\) là số lần thành công trung bình qua nhiều lần lặp lại toàn bộ thí nghiệm gồm \(n\) phép thử.
- \(np(1-p)\) đo mức độ phân tán của số lần thành công quanh giá trị trung bình.
- Độ lệch chuẩn có cùng đơn vị với \(X\), tức số lần thành công.

Trong ví dụ \(n=5,p=0.3\):

\[
\mathbb{E}[X]=5\cdot0.3=1.5,
\]

\[
\operatorname{Var}(X)=5\cdot0.3\cdot0.7=1.05.
\]

Kỳ vọng 1.5 không có nghĩa một lần thực hiện có thể cho 1.5 yêu cầu thành công. X chỉ nhận số nguyên; 1.5 là trung bình lý thuyết qua nhiều lần lặp lại thí nghiệm.

## 8. Các điều kiện để dùng mô hình nhị thức

Trước khi áp dụng công thức, cần kiểm tra bốn điều kiện:

1. **Số lần thử cố định:** có đúng \(n\) phép thử trong mỗi lần thực hiện thí nghiệm.
2. **Hai kết quả:** mỗi phép thử được phân thành thành công hoặc thất bại.
3. **Xác suất thành công không đổi:** mọi phép thử đều có cùng xác suất \(p\).
4. **Độc lập:** kết quả của một phép thử không làm thay đổi xác suất kết quả của phép thử khác.

Nếu một điều kiện không thỏa mãn, công thức nhị thức có thể không còn mô tả đúng bài toán.

### Lấy mẫu không hoàn lại

Ví dụ, chọn 5 sản phẩm từ một lô chỉ có 20 sản phẩm, trong đó có một số sản phẩm lỗi, và không trả sản phẩm đã chọn về lô. Các lần chọn phụ thuộc nhau vì thành phần lô thay đổi sau mỗi lần. Mô hình phù hợp thường là **phân phối siêu bội** (hypergeometric), không phải nhị thức.

Nếu quần thể rất lớn so với cỡ mẫu và tỷ lệ thành công gần như không đổi sau mỗi lần lấy, phân phối nhị thức đôi khi được dùng như một xấp xỉ. Cần nêu rõ đây là xấp xỉ và kiểm tra điều kiện của bài toán.

### Xác suất thành công thay đổi theo lần thử

Nếu lần thử thứ \(i\) có xác suất thành công \(p_i\) khác nhau, tổng số lần thành công nói chung không có phân phối nhị thức \(B(n,p)\). Trong trường hợp các lần thử vẫn độc lập nhưng xác suất khác nhau, tổng này có thể được mô tả bằng phân phối Poisson nhị thức (Poisson binomial).

## 9. Tính phân phối nhị thức bằng chương trình

Với \(n\) và \(p\) đã biết, ta có thể tính xác suất tại một giá trị \(k\) bằng tổ hợp:

~~~python
from math import comb


def binomial_pmf(n, p, k):
    if not isinstance(n, int) or n < 0:
        raise ValueError("n must be a non-negative integer")
    if not 0 <= p <= 1:
        raise ValueError("p must be between 0 and 1")
    if not isinstance(k, int) or k < 0 or k > n:
        return 0.0

    return comb(n, k) * (p ** k) * ((1 - p) ** (n - k))


def binomial_distribution(n, p):
    return {
        k: binomial_pmf(n, p, k)
        for k in range(n + 1)
    }


print(binomial_pmf(5, 0.3, 2))  # 0.3087
print(binomial_distribution(3, 0.5))
~~~

Hàm binomial_pmf tính xác suất có đúng \(k\) lần thành công. Hàm binomial_distribution tạo toàn bộ bảng xác suất từ 0 đến \(n\). Với dữ liệu lớn, tổ hợp và lũy thừa có thể tạo ra số trung gian rất lớn hoặc gây sai số số thực; khi đó nên dùng thư viện số học phù hợp hoặc công thức truy hồi ổn định hơn.

Một cách tính các xác suất liên tiếp khi \(0<p<1\) là dùng tỷ số:

\[
\frac{P(X=k+1)}{P(X=k)}
=\frac{n-k}{k+1}\cdot\frac{p}{1-p}.
\]

Từ một giá trị đã biết, có thể lần lượt suy ra giá trị kế tiếp mà không cần tính lại giai thừa. Trường hợp \(p=0\) hoặc \(p=1\) nên xử lý riêng vì mẫu số trong tỷ số có thể bằng 0.

## 10. Ứng dụng trong khoa học máy tính

- **Độ tin cậy của dịch vụ:** nếu mỗi yêu cầu độc lập có xác suất thành công \(p\), số yêu cầu thành công trong một lô \(n\) yêu cầu có thể được mô hình hóa bằng nhị thức.
- **Kiểm thử phần mềm:** nếu mỗi trường hợp kiểm thử được mô hình hóa là đạt hoặc không đạt với xác suất đạt ổn định, số trường hợp đạt trong một nhóm có thể được phân tích bằng phân phối nhị thức.
- **Mạng truyền dữ liệu:** với giả thiết xác suất mất gói độc lập và không đổi, số gói bị mất trong một nhóm gói gửi có phân phối nhị thức với xác suất “thành công” được quy ước là mất gói.
- **Thuật toán ngẫu nhiên:** số lần một sự kiện nhất định xảy ra trong các bước độc lập có thể được mô hình hóa bằng tổng các biến Bernoulli.
- **Lấy mẫu và giám sát:** số bản ghi thỏa một tiêu chí trong một mẫu độc lập có thể được dùng để ước lượng tỷ lệ của tiêu chí trong quần thể.

Trong thực tế, tính độc lập và xác suất không đổi là các giả định cần được kiểm tra bằng hiểu biết về hệ thống hoặc dữ liệu. Nếu các yêu cầu cùng chịu ảnh hưởng bởi một sự cố chung, kết quả có thể tương quan và mô hình nhị thức sẽ đánh giá sai mức độ biến động.

## 11. Lỗi thường gặp

- **Quên hệ số tổ hợp:** \(p^k(1-p)^{n-k}\) chỉ là xác suất của một thứ tự cụ thể; cần nhân \(\binom{n}{k}\) để đếm mọi vị trí thành công.
- **Nhầm \(k\) với \(n\):** \(n\) là tổng số phép thử, \(k\) là số lần thành công cần xét.
- **Dùng \(p\) cho cả thành công và thất bại:** thất bại có xác suất \(1-p\).
- **Bỏ qua tính độc lập:** cùng xác suất thành công không có nghĩa các phép thử độc lập.
- **Dùng nhị thức cho lấy mẫu không hoàn lại:** xác suất thành công thường thay đổi sau mỗi lần lấy.
- **Nhầm “ít nhất” với “đúng”:** \(P(X\geq k)\) là tổng từ \(k\) đến \(n\), còn \(P(X=k)\) chỉ là một xác suất điểm.
- **Hiểu kỳ vọng là kết quả bắt buộc:** \(np\) có thể không nguyên và là trung bình lý thuyết, không phải số lần thành công trong mọi lần thử.
- **Quên kiểm tra tổng xác suất:** tổng \(P(X=k)\) từ \(k=0\) đến \(n\) phải bằng 1.

## 12. Bài tập tự kiểm tra

**Bài 1.** Một đồng xu cân đối được tung 4 lần. X là số lần xuất hiện mặt ngửa. Tính \(P(X=2)\).

**Đáp án:**

\[
P(X=2)=\binom42\left(\frac12\right)^2
\left(\frac12\right)^2
=\frac{6}{16}=\frac38.
\]

**Bài 2.** Một yêu cầu có xác suất thành công \(0.8\). Có 3 yêu cầu độc lập. Tính xác suất cả 3 đều thành công.

**Đáp án:**

\[
P(X=3)=\binom33(0.8)^3(0.2)^0=0.512.
\]

**Bài 3.** Với \(X\sim B(5,0.2)\), tính xác suất không có lần thành công nào.

**Đáp án:**

\[
P(X=0)=\binom50(0.2)^0(0.8)^5=0.32768.
\]

**Bài 4.** Một hệ thống có 6 lần thử độc lập, xác suất thành công mỗi lần là \(0.1\). Tính xác suất có ít nhất một lần thành công.

**Đáp án:**

\[
P(X\geq1)=1-(1-0.1)^6
=1-0.9^6
=0.468559.
\]

**Bài 5.** Một biến ngẫu nhiên \(X\sim B(20,0.25)\). Tính kỳ vọng và phương sai.

**Đáp án:**

\[
\mathbb{E}[X]=20\cdot0.25=5,
\]

\[
\operatorname{Var}(X)=20\cdot0.25\cdot0.75=3.75.
\]

**Bài 6.** Một hộp có 8 sản phẩm tốt và 2 sản phẩm lỗi. Lấy liên tiếp 3 sản phẩm không hoàn lại. Có thể dùng trực tiếp phân phối nhị thức với \(n=3,p=0.8\) hay không?

**Đáp án:** Không nên dùng trực tiếp mô hình nhị thức chính xác, vì lấy không hoàn lại làm các lần chọn phụ thuộc nhau và xác suất lấy được sản phẩm tốt thay đổi sau mỗi lần. Mô hình siêu bội phù hợp hơn.

**Bài 7.** Một thuật toán thực hiện 10 phép thử độc lập, mỗi phép thử có xác suất phát hiện lỗi là \(0.2\). Xác suất phát hiện lỗi đúng 3 lần là bao nhiêu?

**Đáp án:**

\[
\begin{aligned}
P(X=3)
&=\binom{10}{3}(0.2)^3(0.8)^7\\
&=120\cdot0.008\cdot0.2097152\\
&\approx0.201326592.
\end{aligned}
\]

Khi sử dụng phân phối nhị thức, hãy xác định rõ số phép thử, định nghĩa thành công, xác suất \(p\) và kiểm tra tính độc lập. Sau đó chọn đúng xác suất điểm hoặc xác suất tích lũy cần tính. Cách mô hình hóa này giúp phân tích số lần thành công trong các quy trình lặp một cách có hệ thống.
