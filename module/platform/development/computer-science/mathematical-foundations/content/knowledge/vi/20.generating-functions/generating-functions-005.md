# Tích chập và hệ số của tích

Khi nhân hai hàm sinh, hệ số ở một bậc không được tạo bằng cách nhân hai hệ số cùng chỉ số. Nó nhận đóng góp từ **mọi cặp chỉ số có tổng bằng bậc đó**. Quy tắc cộng các tích này gọi là **tích chập**.

Trong chương **Hàm sinh**, tích chập nối ba cách nhìn: nhân chuỗi lũy thừa, ghép các cấu hình có kích thước cộng được, và tính toán trên dãy số. Nắm rõ mối liên hệ này giúp xây dựng công thức đếm, chứng minh thuật toán quy hoạch động và tránh nhầm lẫn giữa tích theo từng phần tử với tích đa thức.

## 1. Định nghĩa tích chập

Cho hai dãy có chỉ số không âm:

\[
a=(a_0,a_1,a_2,\ldots),
\qquad
b=(b_0,b_1,b_2,\ldots).
\]

Tích chập của chúng là dãy \(c=a*b\), trong đó:

\[
\boxed{c_n=\sum_{i=0}^{n}a_i b_{n-i}\quad(n\ge0).}
\]

Các hệ số đầu:

\[
c_0=a_0b_0,
\]

\[
c_1=a_0b_1+a_1b_0,
\]

\[
c_2=a_0b_2+a_1b_1+a_2b_0,
\]

\[
c_3=a_0b_3+a_1b_2+a_2b_1+a_3b_0.
\]

Để dùng cùng công thức cho dãy hữu hạn, quy ước các hệ số ngoài miền đã có bằng 0.

Nếu \(a\) có \(m\) phần tử từ chỉ số 0 đến \(m-1\), \(b\) có \(\ell\) phần tử từ chỉ số 0 đến \(\ell-1\), với \(m,\ell\ge1\), tích chập được biểu diễn bằng \(m+\ell-1\) phần tử, từ chỉ số 0 đến \(m+\ell-2\). Một số hệ số cuối có thể bằng 0.

## 2. Vì sao hệ số của tích là tích chập?

Đặt các hàm sinh thường:

\[
A(x)=\sum_{i\ge0}a_ix^i,
\qquad
B(x)=\sum_{j\ge0}b_jx^j.
\]

Theo phép nhân phân phối, một cặp hạng tạo ra:

\[
(a_ix^i)(b_jx^j)=a_i b_jx^{i+j}.
\]

Muốn đóng góp vào hệ số của \(x^n\), phải có:

\[
i+j=n.
\]

Vì \(i,j\ge0\), các khả năng là:

\[
(0,n),(1,n-1),\ldots,(n,0).
\]

Do đó:

\[
\boxed{[x^n](A(x)B(x))=\sum_{i=0}^{n}a_i b_{n-i}.}
\]

Hay viết cho toàn bộ chuỗi:

\[
A(x)B(x)=\sum_{n\ge0}(a*b)_n x^n.
\]

Mặc dù các chuỗi có thể vô hạn, với mỗi \(n\) cố định chỉ có \(n+1\) cặp chỉ số cần xét. Vì vậy, phép nhân này hợp lệ trong nghĩa chuỗi lũy thừa hình thức mà không cần đặt điều kiện hội tụ số thực.

### 2.1. Ví dụ số học

Cho:

\[
A(x)=1+2x+3x^2,
\qquad
B(x)=4+5x.
\]

Khai triển:

\[
A(x)B(x)=4+13x+22x^2+15x^3.
\]

Bảng đóng góp:

| Bậc | Các đóng góp | Hệ số |
|---:|---|---:|
| 0 | \(1\cdot4\) | 4 |
| 1 | \(1\cdot5+2\cdot4\) | 13 |
| 2 | \(2\cdot5+3\cdot4\) | 22 |
| 3 | \(3\cdot5\) | 15 |

Tương ứng:

\[
(1,2,3)*(4,5)=(4,13,22,15).
\]

### 2.2. Khác với nhân theo từng phần tử

Nếu kéo dài \(b\) bằng 0 rồi nhân cùng chỉ số, ta được:

\[
(a_0b_0,a_1b_1,a_2b_2,\ldots)=(4,10,0,\ldots).
\]

Đây là một phép toán khác. Nó không tạo ra các hệ số của \(A(x)B(x)\).

Dấu hiệu nhận biết tích chập là các cặp chỉ số **cộng lại bằng chỉ số đầu ra**, thay vì phải bằng nhau.

## 3. Miền chỉ số khi hai dãy hữu hạn

Nếu chỉ các chỉ số \(0\le i<m\) và \(0\le j<\ell\) có thể khác 0, hệ số bậc \(n\) có thể tính bằng:

\[
\boxed{
 c_n=
 \sum_{i=\max(0,n-\ell+1)}^{\min(n,m-1)}a_i b_{n-i}.
}
\]

Nếu cận dưới lớn hơn cận trên, tổng bằng 0.

Công thức này chỉ bỏ những hạng chắc chắn bằng 0 khỏi tổng từ 0 đến \(n\). Khi lập trình, nó giúp tránh truy cập ngoài mảng.

Một cách triển khai khác là duyệt mọi cặp \((i,j)\) hợp lệ rồi cộng \(a_ib_j\) vào vị trí \(i+j\). Hai cách tương đương vì chúng duyệt cùng tập các cặp chỉ số.

## 4. Ý nghĩa tổ hợp: ghép hai thành phần

Giả sử:

- \(a_i\) là số cấu hình loại A có kích thước \(i\).
- \(b_j\) là số cấu hình loại B có kích thước \(j\).
- Một kết quả là một cặp có thứ tự \((\alpha,\beta)\), với \(\alpha\) thuộc loại A và \(\beta\) thuộc loại B.
- Kích thước kết quả bằng tổng kích thước hai thành phần.

Với tổng kích thước \(n\), nếu thành phần A có kích thước \(i\), thành phần B phải có kích thước \(n-i\). Có:

\[
a_i b_{n-i}
\]

cặp như vậy. Các giá trị \(i\) tạo những lớp không giao nhau, nên tổng số kết quả là:

\[
\sum_{i=0}^{n}a_i b_{n-i}.
\]

### 4.1. Điều kiện để diễn giải này đúng

Phải kiểm tra:

1. Mỗi cặp thành phần được phép ghép đều tạo kết quả hợp lệ.
2. Mọi kết quả cần đếm được tạo từ một cặp như vậy.
3. Kết quả xác định duy nhất hai thành phần và vai trò của chúng.

Nếu có ràng buộc phụ thuộc giữa hai thành phần, tích \(a_i b_{n-i}\) có thể đếm cả cặp không được phép ghép. Nếu bỏ vai trò trái–phải hoặc đồng nhất hai kết quả sau khi ghép, cùng kết quả cuối có thể được tạo nhiều lần.

Tích chập là một phép toán đại số chính xác. Việc nó có đếm đúng một bài toán cụ thể hay không phụ thuộc vào mô hình ghép.

### 4.2. Ví dụ với hai loại vật giống nhau trong từng loại

Có vật loại A kích thước 1 và vật loại B kích thước 2. Mỗi loại được dùng không giới hạn; các vật trong cùng loại không phân biệt.

Hàm sinh cho lượng vật mỗi loại là:

\[
A(x)=1+x+x^2+x^3+\cdots=\frac{1}{1-x},
\]

\[
B(x)=1+x^2+x^4+\cdots=\frac{1}{1-x^2}.
\]

Hệ số:

\[
[x^5]\frac{1}{(1-x)(1-x^2)}=3
\]

đếm ba nghiệm nguyên không âm của \(u+2v=5\):

\[
(u,v)=(5,0),(3,1),(1,2).
\]

Các loại A và B có vai trò riêng, còn thứ tự sắp xếp các vật không được tính. Nếu đếm các chuỗi vật theo thứ tự, mô hình hàm sinh sẽ khác.

## 5. Tích nhiều hàm sinh

Với \(r\) hàm sinh:

\[
A_t(x)=\sum_{j\ge0}a_{t,j}x^j\quad(1\le t\le r),
\]

ta có:

\[
\boxed{
[x^n]\prod_{t=1}^{r}A_t(x)
=
\sum_{i_1+\cdots+i_r=n}
\prod_{t=1}^{r}a_{t,i_t},
}
\]

trong đó các chỉ số \(i_t\) đều không âm.

Mỗi bộ chỉ số mô tả một cách phân phối tổng bậc \(n\) cho \(r\) thành phần. Có thể tính bằng cách nhân lần lượt, tức thực hiện nhiều phép tích chập hai dãy.

### 5.1. Ví dụ: tổng khi gieo hai xúc xắc

Một xúc xắc có các mặt 1 đến 6 được mô tả bằng:

\[
D(x)=x+x^2+x^3+x^4+x^5+x^6.
\]

Với hai xúc xắc phân biệt, hệ số của \(x^s\) trong \(D(x)^2\) đếm số cặp kết quả có tổng \(s\).

Ví dụ:

\[
[x^7]D(x)^2=6
\]

vì các cặp là:

\[
(1,6),(2,5),(3,4),(4,3),(5,2),(6,1).
\]

Sáu cặp này khác nhau vì hai xúc xắc có vai trò riêng. Không chia cho 2 để loại thứ tự nếu đề bài đang phân biệt hai xúc xắc.

### 5.2. Ví dụ: ba xúc xắc và phép dịch

Số bộ kết quả của ba xúc xắc có tổng 10 là:

\[
[x^{10}]D(x)^3.
\]

Viết:

\[
D(x)=x\frac{1-x^6}{1-x},
\]

suy ra:

\[
[x^{10}]D(x)^3
=[x^7]\frac{(1-x^6)^3}{(1-x)^3}.
\]

Để lấy hệ số bậc 7, trong tử chỉ cần giữ \(1-3x^6\). Vì:

\[
[x^t](1-x)^{-3}=\binom{t+2}{2}\quad(t\ge0),
\]

nên:

\[
[x^{10}]D(x)^3
=\binom92-3\binom32
=36-9=27.
\]

Công thức \([x^t](1-x)^{-3}\) đếm các bộ ba số nguyên không âm có tổng \(t\); có thể chứng minh bằng phương pháp dấu ngăn hoặc bằng tích chập ba chuỗi hình học.

## 6. Các tính chất đại số của tích chập

Với các hệ số là số hữu tỉ, số thực hoặc số nguyên, tích chập có các tính chất tương ứng với phép nhân chuỗi:

### 6.1. Giao hoán

\[
a*b=b*a.
\]

Đổi biến \(j=n-i\) trong tổng xác định hệ số để chứng minh.

Tính giao hoán đại số không có nghĩa hai thành phần của một kết quả tổ hợp bị đồng nhất. Một cặp thuộc A rồi B có thể được đổi sang mô hình B rồi A qua song ánh, nhưng trong mỗi mô hình các thành phần vẫn có vai trò riêng.

### 6.2. Kết hợp

\[
(a*b)*c=a*(b*c).
\]

Hệ số thứ \(n\) của cả hai vế đều bằng:

\[
\sum_{i+j+k=n}a_i b_j c_k.
\]

Do đó có thể chọn thứ tự nhóm các phép nhân hàm sinh mà không đổi kết quả.

### 6.3. Phân phối

\[
a*(b+c)=a*b+a*c.
\]

Tính chất này hữu ích khi tách một loại cấu hình thành các trường hợp không giao nhau.

### 6.4. Phần tử đơn vị và phép dịch

Dãy:

\[
\delta=(1,0,0,\ldots)
\]

thỏa:

\[
a*\delta=a.
\]

Nó tương ứng với đa thức hằng 1.

Dãy chỉ có hệ số 1 tại vị trí \(r\), còn lại bằng 0, tương ứng với \(x^r\). Tích chập với dãy đó dịch các hệ số sang phải \(r\) vị trí.

## 7. Hai phép biến đổi quan trọng của dãy

### 7.1. Tổng tiền tố là tích chập với dãy toàn 1

Đặt:

\[
s_n=a_0+a_1+\cdots+a_n.
\]

Nếu \(u=(1,1,1,\ldots)\), thì:

\[
s=a*u.
\]

Hàm sinh của \(u\) là \(1/(1-x)\), nên:

\[
\boxed{S(x)=\frac{A(x)}{1-x}.}
\]

Ví dụ, nếu \(a_n=1\) với mọi \(n\), thì \(s_n=n+1\), dẫn đến:

\[
\frac{1}{(1-x)^2}=\sum_{n\ge0}(n+1)x^n.
\]

### 7.2. Sai phân là nhân với 1 - x

Đặt \(a_{-1}=0\), và:

\[
d_n=a_n-a_{n-1}.
\]

Khi đó:

\[
\boxed{D(x)=(1-x)A(x).}
\]

Tổng tiền tố và sai phân là hai phép biến đổi ngược nhau với quy ước chỉ số này. Đại số hàm sinh thể hiện điều đó bằng hai nhân tử \(1/(1-x)\) và \(1-x\).

## 8. Một đồng nhất thức tổ hợp từ hệ số của tích

Nhị thức Newton cho:

\[
(1+x)^r=\sum_{i=0}^{r}\binom ri x^i,
\]

\[
(1+x)^s=\sum_{j=0}^{s}\binom sj x^j.
\]

Nhân hai vế và lấy hệ số của \(x^n\):

\[
\sum_{i=0}^{n}\binom ri\binom s{n-i}
=[x^n](1+x)^{r+s}.
\]

Do đó:

\[
\boxed{\sum_{i=0}^{n}\binom ri\binom s{n-i}=\binom{r+s}{n}.}
\]

Đây là đồng nhất thức Vandermonde, với quy ước hệ số nhị thức ngoài miền bằng 0.

Ý nghĩa tổ hợp: từ hai tập rời nhau có lần lượt \(r\) và \(s\) phần tử, chọn \(n\) phần tử. Chia theo số phần tử \(i\) được lấy từ tập thứ nhất sẽ cho tổng tích chập ở vế trái.

## 9. Tích chập của các phân bố xác suất rời rạc

Cho hai biến ngẫu nhiên độc lập \(X,Y\) nhận các giá trị nguyên không âm. Đặt:

\[
a_i=P(X=i),
\qquad
b_j=P(Y=j).
\]

Khi đó:

\[
\boxed{P(X+Y=n)=\sum_{i=0}^{n}a_i b_{n-i}.}
\]

Các biến cố \(\{X=i,Y=n-i\}\) không giao nhau và bao phủ biến cố \(X+Y=n\). Tính độc lập cho phép viết:

\[
P(X=i,Y=n-i)=P(X=i)P(Y=n-i).
\]

Với hai xúc xắc công bằng độc lập, xác suất tổng bằng 7 là:

\[
\frac{6}{36}=\frac16.
\]

### Vì sao không được bỏ điều kiện độc lập?

Giả sử \(X\) nhận 0 hoặc 1 với xác suất bằng nhau và đặt \(Y=X\). Hai biến có cùng phân bố biên nhưng phụ thuộc hoàn toàn.

Khi đó:

\[
P(X+Y=0)=\frac12,
\quad
P(X+Y=1)=0,
\quad
P(X+Y=2)=\frac12.
\]

Nếu tích chập hai phân bố biên như thể độc lập, ta sẽ nhận \((1/4,1/2,1/4)\), khác kết quả đúng. Phép nhân hệ số cần dựa trên giả thiết của mô hình, không chỉ dựa trên dạng dãy số.

## 10. Tính tích chập trong Java

### 10.1. Thuật toán trực tiếp

```java
import java.math.BigInteger;
import java.util.Arrays;

public final class Convolution {
    // a[i], b[j] là hệ số; các phần tử đầu vào đều khác null.
    // Mảng rỗng biểu diễn đa thức 0.
    public static BigInteger[] multiply(BigInteger[] a, BigInteger[] b) {
        if (a.length == 0 || b.length == 0) {
            return new BigInteger[0];
        }

        BigInteger[] result = new BigInteger[a.length + b.length - 1];
        Arrays.fill(result, BigInteger.ZERO);

        for (int i = 0; i < a.length; i++) {
            for (int j = 0; j < b.length; j++) {
                result[i + j] = result[i + j].add(a[i].multiply(b[j]));
            }
        }
        return result;
    }
}
```

Mỗi cặp chỉ số đầu vào được xử lý đúng một lần và đưa đóng góp vào đúng bậc \(i+j\).

Với độ dài \(m\) và \(\ell\), có \(m\ell\) lượt cập nhật. Thuật toán dùng \(O(m\ell)\) phép nhân–cộng hệ số và \(O(m+\ell)\) ô nhớ kết quả.

`BigInteger` giữ kết quả nguyên chính xác trong phạm vi tài nguyên cho phép. Nếu dùng `int` hoặc `long`, phải tính đến tràn số ở cả tích trung gian lẫn tổng tích lũy.

### 10.2. Chỉ cần một hệ số

Nếu chỉ cần \(c_n\), không nhất thiết tính toàn bộ tích. Duyệt các chỉ số từ:

\[
\max(0,n-\ell+1)
\quad\text{đến}\quad
\min(n,m-1)
\]

rồi cộng \(a_i b_{n-i}\).

Số lượt cập nhật khi đó không vượt quá \(\min(m,\ell)\). Điều này phù hợp khi các dãy đã có sẵn và chỉ cần một hệ số của tích.

### 10.3. Chỉ cần các hệ số đến bậc N

Có thể bỏ mọi đóng góp với:

\[
i+j>N.
\]

Vì các số mũ đều không âm, hạng bậc lớn hơn \(N\) không thể ảnh hưởng trở lại hệ số bậc thấp. Khi nhân nhiều hàm sinh, có thể cắt sau bậc \(N\) ở từng bước mà vẫn giữ đúng phần đầu kết quả.

Nếu đầu vào chỉ là một phần đầu của chuỗi vô hạn, cần biết đủ các hệ số đầu vào đến bậc muốn tính. Hệ số chưa được cung cấp không đồng nghĩa với hệ số bằng 0.

## 11. Tích chập tuyến tính và tích chập vòng

Tích chập đang xét trong bài là **tích chập tuyến tính**: chỉ số \(i+j\) giữ nguyên và kết quả có thể dài hơn đầu vào.

Một phép toán khác là tích chập vòng độ dài \(L\), trong đó chỉ số được lấy modulo \(L\):

\[
c_r=\sum_{i+j\equiv r\pmod L}a_i b_j,
\]

với các chỉ số đầu vào được xét trên \(0,1,\ldots,L-1\).

Nó tương ứng với nhân đa thức rồi dùng quan hệ:

\[
x^L=1.
\]

Ví dụ, với \(a=b=(1,1)\):

- Tích chập tuyến tính là \((1,2,1)\), tương ứng với \(1+2x+x^2\).
- Tích chập vòng độ dài 2 là \((2,2)\), vì hạng \(x^2\) quay về bậc 0.

Hai kết quả khác nhau. Nếu một phương pháp tính theo phép biến đổi đang tạo tích chập vòng, muốn thu tích chập tuyến tính của hai dãy độ dài \(m,\ell\) thì cần đệm 0 với độ dài ít nhất \(m+\ell-1\), để các hệ số không bị cuộn về đầu.

Đây là một khác biệt về phép toán cần tính, không phải lỗi làm tròn số.

## 12. Chú ý khi dùng hàm sinh mũ

Các công thức chính của bài áp dụng cho **hàm sinh thường**:

\[
A(x)=\sum_{n\ge0}a_nx^n.
\]

Nếu dùng hàm sinh mũ:

\[
\widehat A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!},
\qquad
\widehat B(x)=\sum_{n\ge0}b_n\frac{x^n}{n!},
\]

thì:

\[
[x^n](\widehat A(x)\widehat B(x))
=\sum_{i=0}^{n}\frac{a_i b_{n-i}}{i!(n-i)!}.
\]

Nếu viết tích trở lại dưới dạng \(\sum c_nx^n/n!\), ta được:

\[
\boxed{c_n=\sum_{i=0}^{n}\binom ni a_i b_{n-i}.}
\]

Hệ số nhị thức xuất hiện do chuẩn hóa bằng giai thừa. Vì vậy, phải xác định đang đọc hệ số của \(x^n\) hay hệ số nhân với \(x^n/n!\), và đang dùng loại hàm sinh nào.

## 13. Những lỗi thường gặp

| Lỗi | Vì sao sai? | Cách sửa |
|---|---|---|
| Nhân hai hệ số cùng chỉ số | Bỏ các cặp bậc khác nhau nhưng cùng tổng | Dùng \(\sum_i a_i b_{n-i}\) |
| Cấp kết quả dài bằng đầu vào | Có thể làm mất các bậc cao | Với hai dãy không rỗng, dành \(m+\ell-1\) vị trí |
| Duyệt \(i\) mà không kiểm tra \(n-i\) | Có thể truy cập ngoài mảng | Dùng cận hợp lệ hoặc kéo dài bằng 0 |
| Chia cho 2 vì hai thành phần “giống nhau” | Các trường hợp bằng nhau và khác nhau có thể có số biểu diễn khác nhau | Xác định rõ quan hệ đồng nhất và số lần lặp |
| Nhân các phân bố biên của biến phụ thuộc | Xác suất đồng thời không nhất thiết bằng tích | Dùng phân bố đồng thời hoặc chứng minh độc lập |
| Dùng tích chập vòng thay cho tuyến tính | Hệ số bậc cao bị cộng về bậc thấp | Kiểm tra quy tắc chỉ số và độ dài đệm |
| Dùng công thức thường cho hàm sinh mũ | Bỏ các thừa số giai thừa | Viết rõ cách chuẩn hóa hệ số |

## 14. Bài tập tự luyện có lời giải

### Bài 1. Tính tích chập hữu hạn

Cho \(a=(2,1,3)\), \(b=(1,4)\). Tính \(a*b\).

**Lời giải:**

\[
c_0=2,
\quad c_1=2\cdot4+1\cdot1=9,
\]

\[
c_2=1\cdot4+3\cdot1=7,
\quad c_3=3\cdot4=12.
\]

Kết quả là \((2,9,7,12)\).

### Bài 2. Dãy tổng tiền tố

Cho \(a=(1,3,2,4,0,0,\ldots)\). Tính bốn hệ số đầu của \(A(x)/(1-x)\).

**Lời giải:** lấy các tổng tiền tố:

\[
1,\quad1+3=4,\quad1+3+2=6,\quad1+3+2+4=10.
\]

Bốn hệ số đầu là \(1,4,6,10\).

### Bài 3. Tích các chuỗi hình học

Tính \([x^6]1/((1-x)(1-x^3))\).

**Lời giải:** đếm nghiệm nguyên không âm của \(u+3v=6\). Có:

\[
(u,v)=(6,0),(3,1),(0,2).
\]

Hệ số cần tìm bằng 3.

### Bài 4. Một đồng nhất thức cụ thể

Tính \(\sum_{i=0}^{4}\binom5i\binom3{4-i}\).

**Lời giải:** đây là hệ số của \(x^4\) trong:

\[
(1+x)^5(1+x)^3=(1+x)^8.
\]

Vậy tổng bằng:

\[
\binom84=70.
\]

### Bài 5. Phân biệt tuyến tính và vòng

Nhân hai đa thức \(1+x\) rồi lấy kết quả theo quan hệ \(x^2=1\). Vì sao hệ số hằng là 2?

**Lời giải:** tích thông thường là \(1+2x+x^2\). Khi thay \(x^2\) bằng 1 theo quy tắc tích chập vòng độ dài 2, hạng bậc 2 được cộng về hệ số hằng:

\[
1+2x+1=2+2x.
\]

Hệ số hằng 2 không phải hệ số hằng của tích đa thức thông thường.

### Bài 6. Tìm giả thiết bị thiếu

Hai biến \(X,Y\) đều nhận 0 hoặc 1 với xác suất bằng nhau. Có đủ thông tin để kết luận \(P(X+Y=1)=1/2\) không?

**Lời giải:** chưa đủ. Nếu độc lập, kết luận đúng. Nếu \(Y=X\), xác suất đó bằng 0. Cần thông tin về quan hệ giữa hai biến, không chỉ các phân bố biên.

## 15. Các ý cần ghi nhớ

- Tích chập có công thức \((a*b)_n=\sum_{i=0}^{n}a_i b_{n-i}\).
- Nó là dãy hệ số của tích hai hàm sinh thường.
- Trong mô hình đếm, tích chập thường mô tả việc ghép các thành phần có kích thước cộng được và cách phân rã duy nhất.
- Dãy hữu hạn độ dài \(m\) và \(\ell\) cho tích tuyến tính có \(m+\ell-1\) vị trí hệ số.
- Tổng tiền tố tương ứng với nhân \(1/(1-x)\); sai phân tương ứng với nhân \(1-x\).
- Phân bố tổng của các biến độc lập là tích chập các phân bố, nhưng không thể bỏ giả thiết độc lập.
- Cần phân biệt tích chập tuyến tính, tích chập vòng và công thức có trọng số nhị thức của hàm sinh mũ.