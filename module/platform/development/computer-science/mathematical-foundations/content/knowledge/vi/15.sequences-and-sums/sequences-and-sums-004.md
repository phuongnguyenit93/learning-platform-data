# Cấp số nhân và tổng cấp số nhân hữu hạn

Kích thước một vùng nhớ có thể tăng gấp đôi sau mỗi lần mở rộng. Số nút ở một mức cây có thể gấp ba mức trước. Ngược lại, kích thước bài toán có thể giảm còn một nửa sau mỗi bước. Các đại lượng này thay đổi theo một hệ số nhân cố định, nên được mô tả bằng **cấp số nhân**.

Khi cần tính tổng công việc qua nhiều mức hoặc nhiều lần mở rộng, ta gặp **tổng cấp số nhân hữu hạn**. Một công thức ngắn cho tổng này không chỉ giúp tính số cụ thể mà còn giải thích vì sao nhiều thuật toán có chi phí tuyến tính dù thực hiện nhiều đợt tăng hoặc giảm theo cấp số nhân.

Bài học xây dựng dãy, chứng minh công thức tổng và áp dụng vào việc đếm số hạng, phân tích cây, vòng lặp và mảng tăng dung lượng.

## 1. Định nghĩa cấp số nhân

Một dãy \((a_k)_{k\geq0}\) là cấp số nhân với số hạng đầu \(a_0\) và **công bội** \(r\) nếu:

\[
a_{k+1}=r a_k
\quad\text{với mọi }k\geq0.
\]

Trong bài, các giá trị có thể là số thực và công bội có thể âm, bằng \(0\) hoặc dương.

Các số hạng đầu là:

\[
a_0,\quad a_0r,\quad a_0r^2,\quad a_0r^3,\ldots.
\]

Do đó:

\[
\boxed{a_k=a_0r^k.}
\]

Ở chỉ số \(0\), thừa số \(r^0\) được hiểu là tích rỗng, bằng \(1\), để biểu diễn đúng số hạng đầu. Với trường hợp suy biến \(r=0\), cũng có thể đọc trực tiếp từ truy hồi: số hạng đầu là \(a_0\), mọi số hạng sau bằng \(0\), không cần tính một biểu thức \(0^0\) riêng lẻ.

### 1.1. Ví dụ

| Số hạng đầu | Công bội | Các số hạng đầu |
|---:|---:|---|
| \(3\) | \(2\) | \(3,6,12,24,48,\ldots\) |
| \(64\) | \(1/2\) | \(64,32,16,8,4,\ldots\) |
| \(2\) | \(-3\) | \(2,-6,18,-54,162,\ldots\) |
| \(5\) | \(1\) | \(5,5,5,5,\ldots\) |
| \(5\) | \(0\) | \(5,0,0,0,\ldots\) |

Nếu \(a_0=0\), toàn bộ dãy bằng \(0\), bất kể chọn công bội nào. Vì vậy không phải lúc nào dữ liệu của dãy cũng xác định một công bội duy nhất.

### 1.2. Nhận diện bằng thương cần điều kiện

Khi \(a_k\ne0\), có thể viết:

\[
\frac{a_{k+1}}{a_k}=r.
\]

Nhưng nếu có số hạng bằng \(0\), phải quay lại định nghĩa nhân, không chia cho \(0\).

Ví dụ \(2,0,0,0\) là cấp số nhân với \(r=0\), còn \(0,2,4\) không thể là cấp số nhân: nhân \(0\) với một công bội cố định vẫn chỉ cho \(0\), không thể tạo số hạng tiếp theo bằng \(2\).

## 2. Số hạng đầu, chỉ số và số lượng số hạng

Trong bài, dãy bắt đầu ở chỉ số \(0\). Vì vậy \(n\) số hạng đầu là:

\[
a_0,a_1,\ldots,a_{n-1}.
\]

Chỉ số cuối bằng \(n-1\), không phải \(n\).

Nếu tài liệu khác đánh số từ \(1\), công thức tương ứng là:

\[
a_k=a_1r^{k-1},\qquad k\geq1.
\]

Cùng ý tưởng nhưng cần giữ đúng chỉ số ban đầu.

### 2.1. Phân biệt hai tổng gần giống nhau

\[
\sum_{k=0}^{n-1}a_0r^k
\]

có \(n\) số hạng, còn:

\[
\sum_{k=0}^{n}a_0r^k
\]

có \(n+1\) số hạng.

Một lỗi lệch một đơn vị trong số mũ thường bắt nguồn từ việc đếm sai số hạng. Trước khi áp dụng công thức, hãy ghi rõ số hạng đầu, số hạng cuối và số lượng.

## 3. Công thức tổng hữu hạn

Đặt:

\[
S_n=\sum_{k=0}^{n-1}a_0r^k,
\qquad n\geq0.
\]

Tổng không có số hạng được quy ước:

\[
S_0=0.
\]

Với \(n\geq1\), công thức là:

\[
\boxed{
S_n=
\begin{cases}
a_0\dfrac{1-r^n}{1-r},&r\ne1,\\[6pt]
na_0,&r=1.
\end{cases}
}
\]

Dạng tương đương khi \(r\ne1\):

\[
\boxed{S_n=a_0\frac{r^n-1}{r-1}.}
\]

Hai dạng bằng nhau vì đổi dấu cả tử và mẫu.

### 3.1. Chứng minh bằng nhân rồi trừ

Viết:

\[
S_n=a_0+a_0r+a_0r^2+\cdots+a_0r^{n-1}.
\]

Nhân hai vế với \(r\):

\[
rS_n=a_0r+a_0r^2+\cdots+a_0r^{n-1}+a_0r^n.
\]

Trừ hai dòng, mọi hạng ở giữa triệt tiêu:

\[
S_n-rS_n=a_0-a_0r^n.
\]

Do đó:

\[
(1-r)S_n=a_0(1-r^n).
\]

Nếu \(r\ne1\), chia cho \(1-r\) thu công thức. Nếu \(r=1\), không được chia vì mẫu bằng \(0\); lúc này mỗi số hạng đều bằng \(a_0\), nên tổng bằng \(na_0\).

Chứng minh chỉ dùng tổng hữu hạn. Không cần giả thiết \(|r|<1\).

### 3.2. Kiểm tra nhanh các trường hợp biên

- Với \(n=1\), tổng phải bằng \(a_0\).
- Với \(a_0=0\), tổng phải bằng \(0\).
- Với \(r=0\), tổng bằng \(a_0\) khi \(n\geq1\).
- Với \(r=1\), tổng bằng \(na_0\).
- Với \(n=0\), dùng tổng rỗng \(0\).

Các trường hợp này giúp đối chiếu một công thức hoặc cài đặt trước khi xử lý ví dụ lớn.

## 4. Ví dụ tính cụ thể

### 4.1. Tăng gấp đôi

Tính:

\[
3+6+12+24+48.
\]

Ta có \(a_0=3\), \(r=2\), \(n=5\), nên:

\[
S_5=3\frac{2^5-1}{2-1}=3\cdot31=93.
\]

### 4.2. Giảm còn một nửa

Tính:

\[
64+32+16+8+4+2+1.
\]

Có bảy số hạng, \(a_0=64\), \(r=1/2\):

\[
S_7=64\frac{1-(1/2)^7}{1-1/2}
=128\left(1-\frac1{128}\right)=127.
\]

Cũng có thể đổi thứ tự các hạng thành \(1+2+4+\cdots+64\), dùng công bội \(2\) và thu cùng kết quả.

### 4.3. Công bội âm

Tính:

\[
2-6+18-54.
\]

Với \(a_0=2,r=-3,n=4\):

\[
S_4=2\frac{1-(-3)^4}{1-(-3)}
=2\frac{1-81}{4}=-40.
\]

Dấu ngoặc quanh \((-3)^4\) cần được giữ: công bội là toàn bộ số \(-3\), không chỉ phần \(3\).

### 4.4. Công bội \(-1\)

Dãy:

\[
a_0,-a_0,a_0,-a_0,\ldots
\]

có tổng:

\[
S_n=a_0\frac{1-(-1)^n}{2}.
\]

Nếu \(n\) chẵn, tổng bằng \(0\); nếu \(n\) lẻ, tổng bằng \(a_0\). Ví dụ này cho thấy không thể luôn ước lượng tổng bằng số hạng có độ lớn lớn nhất mà bỏ qua dấu và sự triệt tiêu.

## 5. Tổng trên một đoạn chỉ số

Cho \(0\leq L\leq R\). Đoạn:

\[
a_L+a_{L+1}+\cdots+a_R
\]

có:

\[
N=R-L+1
\]

số hạng và số hạng đầu là \(a_L\). Vì vậy, với \(r\ne1\):

\[
\boxed{
\sum_{k=L}^{R}a_k
=a_L\frac{1-r^{R-L+1}}{1-r}.
}
\]

Nếu \(r=1\), tổng bằng \((R-L+1)a_L\).

Ví dụ:

\[
\sum_{k=3}^{7}2^k
=2^3\frac{2^5-1}{2-1}
=8\cdot31=248.
\]

Một cách khác là dùng hiệu hai tổng đầu:

\[
\sum_{k=L}^{R}a_k=S_{R+1}-S_L.
\]

Công thức hiệu này cũng làm rõ lý do xuất hiện chỉ số \(R+1\): tổng đầu phải bao gồm số hạng \(a_R\).

## 6. Độ lớn của tổng theo công bội

Khi phân tích tăng trưởng, giả sử \(a_0>0\), công bội được cố định, và xét \(n\) tăng.

### 6.1. Công bội \(r>1\)

Mọi số hạng dương và tăng. Số hạng cuối là \(a_0r^{n-1}\), nên:

\[
S_n\geq a_0r^{n-1}.
\]

Đổi thứ tự và chia theo số hạng cuối:

\[
S_n=a_0r^{n-1}
\left(1+\frac1r+\cdots+\frac1{r^{n-1}}\right).
\]

Dùng công thức tổng với công bội \(1/r\):

\[
1+\frac1r+\cdots+\frac1{r^{n-1}}
\leq\frac1{1-1/r}=\frac r{r-1}.
\]

Vì thế:

\[
a_0r^{n-1}\leq S_n
\leq\frac r{r-1}a_0r^{n-1}.
\]

Với \(a_0,r\) cố định, ta có:

\[
S_n=\Theta(r^{n-1})=\Theta(r^n).
\]

Tổng cùng bậc với số hạng cuối, khác nhau bởi một hệ số bị chặn.

### 6.2. Công bội \(0<r<1\)

Ta có \(0<r^n\leq1\), nên:

\[
a_0\leq S_n<\frac{a_0}{1-r}
\quad(n\geq1).
\]

Tổng vẫn tăng khi thêm số hạng dương, nhưng luôn nằm dưới một cận không phụ thuộc \(n\). Cụ thể:

\[
\frac{a_0}{1-r}-S_n
=\frac{a_0r^n}{1-r}.
\]

Đây là một đẳng thức về tổng hữu hạn. Nó cho biết chính xác khoảng cách đến cận \(a_0/(1-r)\).

### 6.3. Công bội bằng \(1\) hoặc âm

Với \(r=1\), tổng tăng tuyến tính: \(S_n=na_0\).

Với \(r<0\), dấu luân phiên và có thể triệt tiêu. Muốn áp dụng một đánh giá bằng tổng các số hạng dương, cần xét trị tuyệt đối:

\[
|S_n|\leq\sum_{k=0}^{n-1}|a_0||r|^k.
\]

Bất đẳng thức này là một cận trên, không nói rằng hai vế cùng bậc trong mọi trường hợp. Ví dụ \(r=-1\) cho tổng bằng \(0\) ở mọi \(n\) chẵn.

## 7. Ứng dụng: đếm nút theo các mức cây

Giả sử một cây có gốc ở mức \(0\), mỗi nút chưa phải lá có đúng \(b\geq2\) con, và mọi lá đều ở mức \(h\). Khi đó số nút ở các mức là:

\[
1,b,b^2,\ldots,b^h.
\]

Có \(h+1\) mức. Tổng số nút:

\[
\boxed{N=1+b+\cdots+b^h
=\frac{b^{h+1}-1}{b-1}.}
\]

Với cây nhị phân đều như trên:

\[
N=2^{h+1}-1.
\]

Số lá bằng \(b^h\). Khi \(b\) cố định, tổng số nút cùng bậc với số lá.

### 7.1. Số nút không tự bằng tổng công việc

Nếu mỗi nút có chi phí hằng số, tổng công việc tỉ lệ với số nút.

Nhưng nếu nút ở mức \(i\) có kích thước bài toán \(n/2^i\) và chi phí xử lý tỉ lệ kích thước đó, thì tổng công việc của mức có \(2^i\) nút là:

\[
2^i\cdot\frac n{2^i}=n.
\]

Với \(\log_2n+1\) mức khi \(n\) là lũy thừa của \(2\), tổng công việc có bậc \(n\log n\), không phải chỉ lấy tổng \(1+2+4+\cdots\).

Trước khi áp dụng cấp số nhân vào cây đệ quy, phải xác định đang cộng **số nút** hay **chi phí ở mỗi mức**.

## 8. Ứng dụng: vòng lặp có kích thước giảm một nửa

Xét mô hình:

```text
size = n
while size > 0:
    thực hiện size đơn vị công việc
    size = floor(size / 2)
```

Nếu \(n=2^h\), tổng công việc là:

\[
n+\frac n2+\frac n4+\cdots+1.
\]

Có \(h+1\) số hạng, nên:

\[
T(n)=n\frac{1-(1/2)^{h+1}}{1-1/2}
=2n-1.
\]

Do đó \(T(n)=\Theta(n)\).

Với \(n\) nguyên dương bất kỳ, phép làm tròn xuống chỉ làm mỗi kích thước không lớn hơn \(n/2^i\), nên tổng nhỏ hơn \(2n\), đồng thời ít nhất bằng \(n\). Kết luận tuyến tính vẫn giữ nguyên.

Vòng ngoài chỉ có \(\Theta(\log n)\) lượt, nhưng mỗi lượt làm lượng việc khác nhau. Không thể suy ra độ phức tạp toàn bộ chỉ từ số lượt ngoài.

Ngược lại, nếu mỗi lượt chỉ làm một lượng việc hằng số, việc giảm kích thước một nửa sẽ cho tổng chi phí \(\Theta(\log n)\), như một mô hình tìm kiếm nhị phân thông thường.

## 9. Ứng dụng: mảng tăng gấp đôi dung lượng

Xét một mảng động có dung lượng ban đầu bằng \(1\). Khi đầy, nó cấp vùng mới gấp đôi và sao chép các phần tử cũ.

Sau \(k\) lần tăng, các số phần tử phải sao chép là:

\[
1,2,4,\ldots,2^{k-1}.
\]

Tổng số lượt sao chép:

\[
C_k=2^k-1.
\]

Dung lượng mới là \(2^k\). Nếu lần tăng thứ \(k\) đã xảy ra trong quá trình thêm \(N\) phần tử, phải có:

\[
N>2^{k-1}.
\]

Suy ra \(2^k<2N\), nên:

\[
C_k<2N.
\]

Ngoài sao chép, mỗi phần tử mới cần một lượt ghi. Vì vậy tổng chi phí của \(N\) lần thêm là \(O(N)\), nếu coi mỗi phép ghi hoặc sao chép một phần tử có chi phí hằng số.

Chi phí bình quân theo toàn bộ chuỗi thao tác là \(O(1)\) mỗi lần thêm, dù một lần thêm gây tăng dung lượng có thể tốn \(\Theta(N)\). Đây là một ví dụ phân tích khấu hao bằng tổng cấp số nhân, không phải khẳng định mọi thao tác riêng lẻ đều có chi phí hằng số.

Mô hình ở đây dùng quy tắc tăng gấp đôi đã nêu. Một cấu trúc thư viện cụ thể có thể dùng hệ số hoặc chính sách tăng khác.

## 10. Tính chính xác bằng Java với công bội nguyên

Khi số hạng đầu và công bội là số nguyên, tổng có thể vượt `long` rất nhanh. Đoạn mã dùng `BigInteger` và nhận số lượng số hạng không âm.

```java
import java.math.BigInteger;

public class FiniteGeometricSum {
    static BigInteger sum(
            BigInteger first, BigInteger ratio, int count) {
        if (count < 0) {
            throw new IllegalArgumentException("count must be nonnegative");
        }
        if (count == 0) {
            return BigInteger.ZERO;
        }
        if (ratio.equals(BigInteger.ONE)) {
            return first.multiply(BigInteger.valueOf(count));
        }

        BigInteger numerator = ratio.pow(count)
            .subtract(BigInteger.ONE);
        BigInteger denominator = ratio.subtract(BigInteger.ONE);
        return first.multiply(numerator).divide(denominator);
    }

    public static void main(String[] args) {
        System.out.println(sum(
            BigInteger.valueOf(3), BigInteger.valueOf(2), 5
        )); // 93

        System.out.println(sum(
            BigInteger.valueOf(2), BigInteger.valueOf(-3), 4
        )); // -40

        System.out.println(sum(
            BigInteger.valueOf(7), BigInteger.ONE, 10
        )); // 70

        System.out.println(sum(
            BigInteger.valueOf(9), BigInteger.ZERO, 5
        )); // 9

        System.out.println(sum(
            BigInteger.valueOf(9), BigInteger.valueOf(2), 0
        )); // 0
    }
}
```

Đoạn mã giả định `first` và `ratio` khác `null`. Với công bội nguyên khác \(1\), \(r^n-1\) luôn chia hết cho \(r-1\), vì thương chính là \(1+r+\cdots+r^{n-1}\). Do đó phép chia trong mã là chia hết, kể cả khi công bội âm.

Giao diện này chỉ xử lý công bội nguyên. Công bội hữu tỉ như \(1/2\) cần biểu diễn hữu tỉ hoặc một mô hình số khác, thay vì ép thành số nguyên và làm mất phần lẻ.

### 10.1. Công thức đóng không tự có chi phí hằng số

Dù biểu thức chỉ có vài ký hiệu, việc tính \(r^n\) và thao tác các số lớn vẫn cần thời gian. Với \(|r|>1\), số bit của kết quả tăng theo \(n\).

Khi phân tích cài đặt, cần xét cách tính lũy thừa và chi phí số học theo độ dài toán hạng. Không thể chỉ nhìn công thức rồi kết luận tổng được tính trong \(O(1)\) thời gian thực.

### 10.2. Dấu phẩy động và công bội gần \(1\)

Trong số thực toán học, công thức chính xác. Với số dấu phẩy động, khi \(r\) rất gần \(1\), hiệu \(r^n-1\) có thể là hiệu hai số gần nhau và mất độ chính xác tương đối.

Vì vậy, một công thức đại số đúng chưa đủ để bảo đảm độ ổn định số. Cần chọn cách biểu diễn hoặc phương pháp tính phù hợp với phạm vi đầu vào và độ chính xác yêu cầu. Trường hợp đúng bằng \(r=1\) vẫn phải xử lý riêng để tránh chia cho \(0\).

## 11. Một cách tính không dùng phép chia

Đôi khi miền tính toán không cho phép chia cho \(r-1\), chẳng hạn đang tính theo một mô-đun mà \(r-1\) không có nghịch đảo. Có thể tính đồng thời:

\[
P_n=r^n,
\qquad Q_n=1+r+\cdots+r^{n-1}.
\]

Bắt đầu:

\[
P_0=1,\qquad Q_0=0.
\]

Với \(n=2k\):

\[
P_{2k}=P_k^2,
\]

\[
Q_{2k}=Q_k+P_kQ_k=Q_k(1+P_k).
\]

Với \(n=2k+1\):

\[
P_{2k+1}=P_k^2r,
\]

\[
Q_{2k+1}=Q_k(1+P_k)+P_k^2.
\]

Mỗi bước tính từ một bài toán có số hạng khoảng một nửa, nên có thể dùng \(O(\log n)\) bước cộng và nhân theo mô hình đếm phép toán số học. Tổng cần tìm là:

\[
S_n=a_0Q_n.
\]

Cách này dựa trực tiếp vào việc chia dãy số hạng thành hai khối, không chia cho \(r-1\). Nó cũng xử lý thống nhất \(r=1\), \(r=0\) và các công bội âm. Khi số lớn, chi phí mỗi bước vẫn phải xét theo kích thước biểu diễn.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Từ chỉ số \(0\) đến \(n\) có \(n\) số hạng | Có \(n+1\) số hạng |
| Công thức có thể chia cho \(1-r\) khi \(r=1\) | Phải dùng \(S_n=na_0\) |
| Tổng hữu hạn chỉ dùng được nếu \(|r|<1\) | Công thức hữu hạn dùng cho mọi \(r\ne1\) |
| Công bội phải luôn dương | Công bội âm tạo dãy đổi dấu |
| Có thể luôn lấy thương hai số hạng liên tiếp | Không được chia cho số hạng bằng \(0\) |
| Tổng luôn cùng bậc với số hạng cuối | Cần điều kiện thích hợp; công bội âm có thể gây triệt tiêu |
| Số lượt vòng ngoài là toàn bộ chi phí | Phải cộng lượng việc thực hiện ở từng lượt |
| Mảng tăng gấp đôi có mọi lần thêm đều \(O(1)\) | Kết quả \(O(1)\) là khấu hao trên chuỗi thao tác |
| Công thức ngắn nghĩa là thời gian tính hằng số | Lũy thừa và số học số lớn vẫn có chi phí |

## 13. Bài tập tự kiểm tra

### Bài 1. Số hạng và tổng

Một cấp số nhân có số hạng đầu \(4\), công bội \(3\). Tìm số hạng có chỉ số \(4\) và tổng năm số hạng đầu.

**Đáp án:**

\[
a_4=4\cdot3^4=324,
\]

\[
S_5=4\frac{3^5-1}{3-1}=484.
\]

### Bài 2. Đếm số hạng

Tính \(\sum_{k=0}^{8}2^k\).

**Lời giải:** Có chín số hạng, nên tổng bằng \(2^9-1=511\).

### Bài 3. Một đoạn dãy

Tính \(\sum_{k=3}^{7}2^k\).

**Đáp án:** Có năm số hạng, số hạng đầu bằng \(8\), tổng \(8(2^5-1)=248\).

### Bài 4. Công bội bằng \(1\)

Tính tổng \(n\) số hạng đầu của dãy \(7,7,7,\ldots\).

**Đáp án:** \(7n\), kể cả \(n=0\) cho tổng rỗng bằng \(0\).

### Bài 5. Dãy đổi dấu

Tính \(\sum_{k=0}^{n-1}3(-1)^k\) theo tính chẵn lẻ của \(n\).

**Đáp án:** Bằng \(0\) nếu \(n\) chẵn, bằng \(3\) nếu \(n\) lẻ.

### Bài 6. Vòng lặp giảm nửa

Một vòng lặp làm lần lượt \(8,4,2,1\) đơn vị công việc. Tổng là bao nhiêu và vì sao không chỉ đếm bốn lượt?

**Đáp án:** Tổng bằng \(15\). Bốn là số lượt, còn chi phí toàn bộ phải cộng số đơn vị công việc ở từng lượt.

### Bài 7. Cây phân nhánh đều

Một cây có một gốc, mỗi nút chưa phải lá có ba con, mọi lá ở mức \(h\). Tổng số nút bằng bao nhiêu?

**Đáp án:**

\[
1+3+\cdots+3^h=\frac{3^{h+1}-1}{2}.
\]

### Bài 8. Trường hợp số \(0\)

Dãy \(5,0,0,0,\ldots\) có là cấp số nhân không? Dãy \(0,5,0,0,\ldots\) thì sao?

**Đáp án:** Dãy đầu có công bội \(0\). Dãy sau không thể có công bội cố định vì từ số hạng đầu bằng \(0\), phép nhân không thể tạo số hạng tiếp theo bằng \(5\).

## 14. Các mốc cần nắm

Cấp số nhân thay đổi bằng một hệ số nhân cố định, có số hạng \(a_k=a_0r^k\). Tổng \(n\) số hạng đầu dùng số mũ \(r^n\), với trường hợp \(r=1\) xử lý riêng. Đếm đúng số hạng là bước quan trọng trước mọi phép thế công thức.

Trong khoa học máy tính, tổng này giải thích số nút qua các mức cây, tổng chi phí khi kích thước giảm nửa và chi phí sao chép của mảng tăng dung lượng. Khi áp dụng, cần phân biệt số lượt với lượng việc, giữ điều kiện về dấu khi đánh giá tăng trưởng và xét đúng chi phí biểu diễn số trong cài đặt.