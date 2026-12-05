# Phân phối Bernoulli và một phép thử hai kết quả

Nhiều tình huống trong khoa học máy tính có thể được mô hình hóa bằng một câu hỏi chỉ có hai khả năng: một gói tin được nhận hay bị mất, một yêu cầu thành công hay thất bại, một phần tử có thuộc tập cần tìm hay không, hoặc một lần kiểm thử có phát hiện lỗi hay không. Khi kết quả của phép thử được biểu diễn bằng 1 cho “thành công” và 0 cho “thất bại”, ta có **biến ngẫu nhiên Bernoulli**.

Phân phối Bernoulli là mô hình xác suất rời rạc đơn giản nhất. Nó có một tham số \(p\), biểu thị xác suất thành công; xác suất thất bại là \(1-p\). Từ mô hình này, ta có thể tính kỳ vọng và phương sai, xây dựng biến chỉ báo cho các sự kiện và làm nền tảng cho phân phối nhị thức khi lặp lại nhiều phép thử độc lập.

## 1. Phép thử hai kết quả

Một phép thử hai kết quả là phép thử mà kết quả quan sát được được chia thành đúng hai loại loại trừ nhau và bao phủ mọi khả năng trong mô hình:

- **Thành công** (success).
- **Thất bại** (failure).

Tên gọi “thành công” chỉ là quy ước. Nó không nhất thiết mang ý nghĩa tốt hoặc có lợi; ta có thể quy ước một sự cố là kết quả cần theo dõi và gán giá trị 1 cho nó.

Ví dụ:

| Tình huống | Kết quả được quy ước là 1 | Kết quả được quy ước là 0 |
|---|---|---|
| Gửi một gói tin | Gói được nhận | Gói bị mất |
| Kiểm thử một yêu cầu | Phát hiện lỗi | Không phát hiện lỗi |
| Kiểm tra phần tử | Phần tử thỏa điều kiện | Phần tử không thỏa điều kiện |
| Đăng nhập | Đăng nhập thành công | Đăng nhập thất bại |
| Một máy chủ | Máy chủ hoạt động | Máy chủ không hoạt động |

Để dùng mô hình Bernoulli, ta cần xác định rõ một lần thử là gì, tiêu chí phân loại hai kết quả và xác suất thành công trong điều kiện đang xét.

## 2. Định nghĩa biến ngẫu nhiên Bernoulli

Biến ngẫu nhiên \(X\) có phân phối Bernoulli với tham số \(p\), ký hiệu:

\[
X\sim\operatorname{Bernoulli}(p),
\]

nếu:

\[
X=
\begin{cases}
1,&\text{với xác suất }p,\\
0,&\text{với xác suất }1-p.
\end{cases}
\]

Điều kiện của tham số:

\[
\boxed{0\le p\le1}.
\]

Trong đó:

- \(X=1\) biểu thị thành công.
- \(X=0\) biểu thị thất bại.
- \(p=P(X=1)\) là xác suất thành công.
- \(1-p=P(X=0)\) là xác suất thất bại.

Hai xác suất cộng lại bằng 1:

\[
P(X=0)+P(X=1)=(1-p)+p=1.
\]

Đây là một phân phối rời rạc vì biến \(X\) chỉ nhận hai giá trị.

## 3. Hàm khối xác suất (PMF)

Hàm khối xác suất (probability mass function, PMF) của biến Bernoulli là:

\[
\boxed{
P(X=x)=
\begin{cases}
p,&x=1,\\
1-p,&x=0,\\
0,&x\notin\{0,1\}.
\end{cases}
}
\]

Có thể viết gọn:

\[
\boxed{P(X=x)=p^x(1-p)^{1-x},\quad x\in\{0,1\}.}
\]

Biểu thức gọn chỉ được dùng cho \(x=0\) hoặc \(x=1\). Với các giá trị khác, PMF bằng 0.

### 3.1. Bảng xác suất

| Giá trị \(x\) | \(P(X=x)\) |
|---:|---:|
| 0 | \(1-p\) |
| 1 | \(p\) |
| Giá trị khác | 0 |

Ví dụ, nếu xác suất một gói tin được nhận là \(p=0.98\), ta có:

\[
P(X=1)=0.98,\qquad P(X=0)=0.02.
\]

### 3.2. Kiểm tra PMF hợp lệ

Một PMF phải thỏa hai điều kiện:

1. Mọi giá trị xác suất không âm.
2. Tổng xác suất trên toàn bộ miền giá trị bằng 1.

Với Bernoulli:

\[
p\ge0,\quad1-p\ge0
\]

do \(0\le p\le1\), và:

\[
\sum_xP(X=x)=P(X=0)+P(X=1)=1.
\]

## 4. Hàm phân phối tích lũy (CDF)

Hàm phân phối tích lũy (cumulative distribution function, CDF) được định nghĩa:

\[
F_X(x)=P(X\le x).
\]

Với biến Bernoulli:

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

Hàm CDF không giảm và tiến đến 0 ở phía rất nhỏ, tiến đến 1 ở phía rất lớn. Với biến rời rạc, CDF có dạng bậc thang; tại \(x=0\), hàm nhảy lên \(1-p\), còn tại \(x=1\), hàm nhảy lên 1.

## 5. Kỳ vọng của biến Bernoulli

Kỳ vọng (expected value) biểu thị giá trị trung bình theo xác suất qua nhiều lần quan sát hoặc theo mô hình lý thuyết. Với biến rời rạc:

\[
E[X]=\sum_xxP(X=x).
\]

Vì \(X\) chỉ nhận 0 và 1:

\[
\begin{aligned}
E[X]
&=0\cdot P(X=0)+1\cdot P(X=1)\\
&=0\cdot(1-p)+1\cdot p\\
&=\boxed p.
\end{aligned}
\]

Do đó:

\[
\boxed{E[X]=p}.
\]

Kỳ vọng của biến Bernoulli đúng bằng xác suất thành công.

### 5.1. Diễn giải

Giả sử \(X=1\) nếu một yêu cầu hoàn thành trong thời hạn và \(X=0\) nếu không. Nếu xác suất hoàn thành đúng hạn là \(0.9\), thì:

\[
E[X]=0.9.
\]

Giá trị kỳ vọng 0.9 không có nghĩa một lần chạy có thể cho kết quả 0.9. Mỗi lần chạy vẫn chỉ cho 0 hoặc 1; 0.9 là trung bình theo mô hình.

## 6. Phương sai và độ lệch chuẩn

Phương sai đo mức độ phân tán quanh kỳ vọng:

\[
\operatorname{Var}(X)=E[(X-E[X])^2].
\]

Ta cũng có công thức:

\[
\operatorname{Var}(X)=E[X^2]-(E[X])^2.
\]

Với \(X\in\{0,1\}\), ta có \(X^2=X\). Vì vậy:

\[
E[X^2]=E[X]=p.
\]

Suy ra:

\[
\begin{aligned}
\operatorname{Var}(X)
&=p-p^2\\
&=\boxed{p(1-p)}.
\end{aligned}
\]

Độ lệch chuẩn là căn bậc hai của phương sai:

\[
\boxed{\sigma_X=\sqrt{p(1-p)}}.
\]

### 6.1. Khi nào phương sai lớn nhất?

Xét hàm:

\[
g(p)=p(1-p)=p-p^2.
\]

Đây là parabol quay xuống, đạt cực đại tại \(p=1/2\). Khi đó:

\[
\operatorname{Var}(X)=\frac12\left(1-\frac12\right)=\frac14.
\]

Phương sai lớn nhất khi hai kết quả có xác suất bằng nhau. Nếu \(p=0\) hoặc \(p=1\), kết quả đã được xác định chắc chắn và phương sai bằng 0.

## 7. Ví dụ tính đầy đủ các đại lượng

Một dịch vụ có xác suất xử lý thành công một yêu cầu là \(p=0.92\). Đặt \(X=1\) nếu yêu cầu thành công và \(X=0\) nếu thất bại.

Xác suất:

\[
P(X=1)=0.92,\qquad P(X=0)=0.08.
\]

Kỳ vọng:

\[
E[X]=0.92.
\]

Phương sai:

\[
\operatorname{Var}(X)=0.92\cdot0.08=0.0736.
\]

Độ lệch chuẩn:

\[
\sigma_X=\sqrt{0.0736}\approx0.2713.
\]

Ta có thể diễn giải \(0.92\) là tỷ lệ thành công trung bình theo mô hình, còn \(0.0736\) đo độ biến thiên của chỉ báo thành công quanh kỳ vọng.

## 8. Biến Bernoulli như biến chỉ báo

Một cách dùng quan trọng của phân phối Bernoulli là **biến chỉ báo** (indicator random variable).

Với một biến cố \(A\), định nghĩa:

\[
\boxed{
\mathbf 1_A=
\begin{cases}
1,&A\text{ xảy ra},\\
0,&A\text{ không xảy ra}.
\end{cases}
}
\]

Khi đó:

\[
P(\mathbf 1_A=1)=P(A),
\]

nên:

\[
\boxed{\mathbf 1_A\sim\operatorname{Bernoulli}(P(A))}.
\]

Kỳ vọng:

\[
\boxed{E[\mathbf 1_A]=P(A)}.
\]

Biến chỉ báo chuyển một mệnh đề đúng/sai thành một số 0/1, giúp biểu diễn số lần sự kiện xảy ra bằng tổng các biến ngẫu nhiên.

### 8.1. Ví dụ đếm lỗi

Một hệ thống thực hiện \(n\) yêu cầu. Với yêu cầu thứ \(i\), đặt:

\[
X_i=
\begin{cases}
1,&\text{yêu cầu }i\text{ thất bại},\\
0,&\text{yêu cầu }i\text{ thành công}.
\end{cases}
\]

Tổng số yêu cầu thất bại là:

\[
X=X_1+X_2+\cdots+X_n.
\]

Theo tính tuyến tính của kỳ vọng:

\[
E[X]=\sum_{i=1}^{n}E[X_i]
=\sum_{i=1}^{n}P(X_i=1).
\]

Kết quả này không đòi hỏi các \(X_i\) độc lập. Nếu mỗi yêu cầu có cùng xác suất thất bại \(q\), thì:

\[
E[X]=nq.
\]

Độc lập chỉ cần thiết cho một số kết quả khác, chẳng hạn suy ra phân phối nhị thức hoặc cộng phương sai mà không có các hiệp phương sai.

## 9. Hai cách quy ước thành công và thất bại

Ta có thể chọn biến cố nào được gán giá trị 1. Nếu \(X\sim\operatorname{Bernoulli}(p)\), biến biểu diễn kết quả ngược lại:

\[
Y=1-X
\]

có phân phối:

\[
Y\sim\operatorname{Bernoulli}(1-p).
\]

Kỳ vọng:

\[
E[Y]=1-p.
\]

Phương sai:

\[
\operatorname{Var}(Y)=\operatorname{Var}(X)=p(1-p).
\]

Ví dụ, nếu \(X=1\) biểu thị gói tin được nhận với xác suất 0.98, thì \(Y=1-X\) biểu thị gói tin bị mất với xác suất 0.02. Hai biến chỉ khác quy ước mã hóa kết quả; chúng mô tả cùng một phép thử.

## 10. Liên hệ với chuỗi phép thử Bernoulli

Một biến Bernoulli mô tả **một** phép thử hai kết quả. Nếu lặp lại \(n\) phép thử và các lần thử độc lập, mỗi lần có cùng xác suất thành công \(p\), ta có một chuỗi phép thử Bernoulli độc lập.

Đặt \(X_i\) là biến chỉ báo thành công ở lần thử thứ \(i\):

\[
X_i\sim\operatorname{Bernoulli}(p).
\]

Tổng số lần thành công:

\[
S_n=X_1+\cdots+X_n
\]

có phân phối nhị thức:

\[
\boxed{S_n\sim\operatorname{Binomial}(n,p)}.
\]

Với \(k=0,1,\ldots,n\):

\[
P(S_n=k)=\binom nkp^k(1-p)^{n-k}.
\]

Kỳ vọng và phương sai:

\[
E[S_n]=np,\qquad
\operatorname{Var}(S_n)=np(1-p).
\]

Phân phối nhị thức là phần mở rộng cho số lần thành công trong nhiều phép thử; không nên nhầm nó với phân phối Bernoulli của một phép thử.

## 11. Khi nào mô hình Bernoulli phù hợp?

Mô hình Bernoulli phù hợp khi:

1. Kết quả quan sát của một lần thử được phân loại thành đúng hai trạng thái.
2. Tiêu chí xác định hai trạng thái rõ ràng và loại trừ nhau.
3. Hai trạng thái bao phủ mọi kết quả được xét.
4. Xác suất của trạng thái được gán phù hợp với điều kiện và dữ liệu của mô hình.

Nếu kết quả có nhiều hơn hai loại, ta có thể cần phân phối phân loại (categorical distribution). Nếu kết quả là số đếm, thời gian hoặc giá trị liên tục, cần chọn mô hình khác phù hợp.

### 11.1. Không cần giả định độc lập cho một phép thử

Một biến Bernoulli đơn lẻ chỉ cần một biến cố và xác suất của nó. Tính độc lập chỉ xuất hiện khi xét quan hệ giữa nhiều phép thử hoặc nhiều biến cố.

Chẳng hạn, một yêu cầu được gửi một lần có thể được mô hình hóa bằng Bernoulli với xác suất thất bại \(q\), dù hệ thống có các sự kiện khác phụ thuộc vào nó.

### 11.2. Không nhất thiết mọi lần thử có cùng xác suất

Nếu lặp lại nhiều phép thử nhưng xác suất thành công thay đổi theo lần thử, từng biến \(X_i\) vẫn có thể có phân phối Bernoulli:

\[
X_i\sim\operatorname{Bernoulli}(p_i).
\]

Tuy nhiên, tổng các biến này nói chung không có phân phối nhị thức chuẩn với một tham số \(p\) chung. Nếu các biến độc lập nhưng \(p_i\) khác nhau, tổng có phân phối Poisson-binomial.

## 12. Ứng dụng trong khoa học máy tính

### 12.1. Độ tin cậy của một thành phần

Giả sử một máy chủ hoạt động với xác suất \(p=0.995\) trong một khoảng thời gian quan sát. Đặt \(X=1\) nếu máy chủ hoạt động trong khoảng đó, \(X=0\) nếu không.

\[
X\sim\operatorname{Bernoulli}(0.995).
\]

Kỳ vọng là 0.995 và phương sai là:

\[
0.995\cdot0.005=0.004975.
\]

Mô hình này mô tả một trạng thái nhị phân trong khoảng thời gian đã xác định. Nếu cần mô tả số lần lỗi hoặc thời gian giữa các lỗi, ta cần mô hình khác.

### 12.2. Kiểm tra một phần tử

Khi kiểm tra một phần tử có thỏa điều kiện \(C\) hay không, đặt:

\[
X=\mathbf 1_{\{C\}}.
\]

Nếu phần tử được lấy ngẫu nhiên từ một tập có tỷ lệ phần tử thỏa điều kiện là \(p\), thì \(X\) là biến Bernoulli với tham số \(p\), với điều kiện phép lấy mẫu tuân theo mô hình đã nêu.

### 12.3. Phát hiện lỗi trong một lần kiểm thử

Một lần kiểm thử có thể được mã hóa:

\[
X=
\begin{cases}
1,&\text{kiểm thử phát hiện lỗi},\\
0,&\text{không phát hiện lỗi}.
\end{cases}
\]

Nếu xác suất phát hiện lỗi là \(p\), kỳ vọng của chỉ báo bằng \(p\). Khi chạy nhiều bộ kiểm thử, tổng các chỉ báo cho biết số lần phát hiện; để dùng phân phối nhị thức, cần thêm giả thiết độc lập và xác suất phát hiện giống nhau.

### 12.4. Một bước của thuật toán ngẫu nhiên

Trong thuật toán ngẫu nhiên, một bước có thể thành công với xác suất \(p\) và thất bại với xác suất \(1-p\). Biến Bernoulli mô tả kết quả của bước đó. Khi phân tích số bước thành công trong nhiều lần thử độc lập, ta có thể chuyển sang phân phối nhị thức.

## 13. Ví dụ cài đặt mô phỏng

Mã giả mô phỏng một phép thử Bernoulli:

~~~text
input p, where 0 <= p <= 1
u = random number uniformly drawn from [0, 1)

if u < p:
    X = 1
else:
    X = 0
return X
~~~

Nếu bộ sinh số giả ngẫu nhiên tạo ra giá trị phân bố đều trên \([0,1)\), xác suất \(u<p\) bằng \(p\). Do đó kết quả đầu ra có phân phối Bernoulli tham số \(p\), theo mô hình lý tưởng của bộ sinh.

Ví dụ Java:

~~~java
import java.util.Random;

public class BernoulliTrial {
    public static int trial(double p, Random random) {
        if (p < 0.0 || p > 1.0) {
            throw new IllegalArgumentException("p must be in [0, 1]");
        }
        return random.nextDouble() < p ? 1 : 0;
    }
}
~~~

Trong chương trình thực tế, nên truyền bộ sinh ngẫu nhiên từ bên ngoài để có thể kiểm thử lặp lại bằng seed cố định. Bộ sinh giả ngẫu nhiên không tạo ra tính ngẫu nhiên vật lý tuyệt đối; chất lượng của mô hình phụ thuộc vào bộ sinh và cách sử dụng.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Cho rằng thành công luôn là kết quả tốt | Thành công chỉ là nhãn cho một trong hai kết quả | Nêu rõ quy ước 0/1 |
| Đặt \(p\) là xác suất thất bại nhưng dùng công thức như xác suất thành công | Tham số bị đảo | Ghi rõ \(p=P(X=1)\) |
| Cho \(p\) nằm ngoài \([0,1]\) | Xác suất không hợp lệ | Kiểm tra miền tham số |
| Cho rằng \(E[X]\) là kết quả của một lần thử | Kết quả thực tế chỉ là 0 hoặc 1 | Hiểu kỳ vọng là trung bình theo mô hình |
| Nhầm phương sai với độ lệch chuẩn | Độ lệch chuẩn là căn của phương sai | Dùng \(\operatorname{Var}(X)=p(1-p)\), \(\sigma=\sqrt{p(1-p)}\) |
| Dùng Bernoulli cho kết quả có nhiều trạng thái | Mô hình chỉ có hai giá trị | Dùng phân phối phân loại hoặc mô hình phù hợp |
| Cho rằng một phép thử Bernoulli đòi hỏi độc lập | Độc lập là thuộc tính giữa nhiều biến hoặc phép thử | Phân biệt mô hình một lần thử và chuỗi phép thử |
| Dùng phân phối nhị thức khi xác suất mỗi lần thay đổi | Nhị thức chuẩn yêu cầu cùng \(p\) và các lần độc lập | Kiểm tra giả thiết; cân nhắc Poisson-binomial |
| Coi kết quả mô phỏng hữu hạn phải có tỷ lệ đúng bằng \(p\) | Tần suất thực nghiệm dao động quanh xác suất | Phân biệt xác suất lý thuyết với tần suất quan sát |

## 15. Bài tập tự kiểm tra

**Câu 1.** Định nghĩa biến ngẫu nhiên Bernoulli và nêu miền giá trị của tham số \(p\).

**Câu 2.** Một lần gửi gói tin được nhận với xác suất 0.97. Đặt \(X=1\) nếu nhận được. Viết PMF của \(X\).

**Câu 3.** Tính kỳ vọng, phương sai và độ lệch chuẩn của biến Bernoulli với \(p=0.4\).

**Câu 4.** Vì sao kỳ vọng của biến Bernoulli bằng xác suất thành công?

**Câu 5.** Cho biến cố \(A\) có xác suất 0.25. Xác định phân phối của biến chỉ báo \(\mathbf 1_A\), kỳ vọng và phương sai.

**Câu 6.** Nếu \(X\sim\operatorname{Bernoulli}(p)\) và \(Y=1-X\), phân phối của \(Y\) là gì?

**Câu 7.** Nêu các giả thiết cần có để tổng của \(n\) biến Bernoulli có cùng tham số \(p\) có phân phối nhị thức.

**Câu 8.** Một phép thử có ba kết quả: thấp, vừa, cao. Có thể mô hình hóa trực tiếp bằng một biến Bernoulli không? Giải thích.

### Gợi ý đáp án

1. \(X\) nhận 1 với xác suất \(p\), nhận 0 với xác suất \(1-p\), trong đó \(0\le p\le1\).
2. \(P(X=1)=0.97\), \(P(X=0)=0.03\).
3. \(E[X]=0.4\); \(\operatorname{Var}(X)=0.4\cdot0.6=0.24\); \(\sigma=\sqrt{0.24}\approx0.4899\).
4. \(E[X]=0(1-p)+1p=p\).
5. \(\mathbf 1_A\sim\operatorname{Bernoulli}(0.25)\); kỳ vọng 0.25; phương sai \(0.25\cdot0.75=0.1875\).
6. \(Y\sim\operatorname{Bernoulli}(1-p)\).
7. Các phép thử độc lập và mỗi phép thử có cùng xác suất thành công \(p\); tổng đếm số lần thành công.
8. Không, vì biến Bernoulli chỉ có hai trạng thái. Có thể dùng phân phối phân loại hoặc gộp kết quả thành hai nhóm nếu câu hỏi chỉ cần phân biệt hai nhóm đó.

## Kết luận

Phân phối Bernoulli mô hình hóa một phép thử có hai kết quả: thành công với xác suất \(p\) và thất bại với xác suất \(1-p\). Biến ngẫu nhiên tương ứng chỉ nhận 1 hoặc 0, có kỳ vọng \(p\), phương sai \(p(1-p)\) và độ lệch chuẩn \(\sqrt{p(1-p)}\). Biến chỉ báo là một cách biểu diễn Bernoulli cho bất kỳ biến cố nào. Khi cộng nhiều biến Bernoulli độc lập có cùng tham số, ta thu được phân phối nhị thức; các giả thiết độc lập và xác suất không đổi cần được kiểm tra riêng, không suy ra chỉ từ việc mỗi phép thử có hai kết quả.
