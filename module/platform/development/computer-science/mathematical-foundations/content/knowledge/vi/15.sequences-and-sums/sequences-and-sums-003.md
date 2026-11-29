# Cấp số cộng và tổng cấp số cộng

Một công việc có thể xử lý thêm đúng ba phần tử ở mỗi bước; một dãy chỉ số có thể tăng đều theo bước bốn; số lần chạy của vòng lặp bên trong có thể lần lượt là 0,1,2,... Những tình huống này cùng được mô hình hóa bằng cấp số cộng.

Điểm nhận diện là **hiệu giữa hai số hạng liên tiếp không đổi**. Từ đó, ta có công thức số hạng và công thức tổng, đồng thời có thể chuyển các vòng lặp đếm từng bước thành biểu thức toán học. Bài học dùng chỉ số bắt đầu từ 0 làm quy ước chính và đối chiếu rõ với chỉ số bắt đầu từ 1.

## 1. Định nghĩa cấp số cộng

Một dãy số thực \((a_i)\) là **cấp số cộng** nếu tồn tại hằng số \(d\) sao cho:

\[
\boxed{a_{i+1}-a_i=d}
\]

với mọi cặp chỉ số liên tiếp thuộc miền của dãy. Số \(d\) gọi là **công sai**.

Tương đương:

\[
a_{i+1}=a_i+d.
\]

Ví dụ:

| Dãy | Công sai |
|---|---:|
| \(2,5,8,11,\ldots\) | 3 |
| \(20,16,12,8,\ldots\) | \(-4\) |
| \(7,7,7,7,\ldots\) | 0 |
| \(1,1.5,2,2.5,\ldots\) | \(1/2\) |

Công sai có thể dương, âm hoặc bằng 0. Nếu \(d>0\), dãy tăng nghiêm ngặt; nếu \(d<0\), dãy giảm nghiêm ngặt; nếu \(d=0\), dãy hằng.

Dãy \(1,2,4,8,\ldots\) không là cấp số cộng: các hiệu 1,2,4 không bằng nhau. Tăng đều theo **tỉ lệ** là một ý tưởng khác với tăng đều theo **hiệu**.

## 2. Công thức số hạng với chỉ số từ 0

Giả sử số hạng đầu là \(a_0\) và công sai là \(d\). Sau \(i\) lần cộng thêm \(d\):

\[
\boxed{a_i=a_0+id,\qquad i\ge0.}
\]

Ví dụ \(a_0=5,d=3\):

\[
a_i=5+3i,
\]

nên:

\[
a_0=5,\quad a_1=8,\quad a_2=11,\quad a_5=20.
\]

Chỉ số 5 ứng với số hạng thứ sáu khi đếm vị trí từ 1.

### Chứng minh bằng quy nạp

- Tại \(i=0\), công thức cho \(a_0=a_0+0d\).
- Giả sử \(a_i=a_0+id\). Khi đó:

\[
a_{i+1}=a_i+d=a_0+id+d=a_0+(i+1)d.
\]

Vì vậy công thức đúng với mọi chỉ số hợp lệ.

### Hai chỉ số bất kỳ

Từ công thức số hạng:

\[
\boxed{a_j-a_i=(j-i)d}.
\]

Nếu biết hai số hạng ở hai chỉ số khác nhau:

\[
\boxed{d=\frac{a_j-a_i}{j-i}}.
\]

Sau đó tìm lại \(a_0=a_i-id\).

Ví dụ \(a_3=14,a_8=34\):

\[
d=\frac{34-14}{8-3}=4,
\qquad a_0=14-3\cdot4=2.
\]

## 3. Đối chiếu với chỉ số bắt đầu từ 1

Nếu ký hiệu số hạng đầu là \(b_1\), công thức là:

\[
\boxed{b_k=b_1+(k-1)d,\qquad k\ge1.}
\]

Hai quy ước mô tả cùng danh sách giá trị khi:

\[
b_k=a_{k-1},\qquad b_1=a_0.
\]

| Đại lượng | Chỉ số từ 0 | Chỉ số từ 1 |
|---|---|---|
| Số hạng đầu | \(a_0\) | \(b_1\) |
| Số hạng thứ \(n\), nếu \(n>0\) | \(a_{n-1}\) | \(b_n\) |
| Công thức số hạng | \(a_i=a_0+id\) | \(b_k=b_1+(k-1)d\) |
| Các chỉ số của \(n\) số hạng đầu | \(0,\ldots,n-1\) | \(1,\ldots,n\) |

Một lỗi thường gặp là dùng \(a_n=a_0+nd\) làm số hạng cuối của **\(n\) số hạng đầu**. Đó thực ra là số hạng thứ \(n+1\). Số hạng cuối đúng là:

\[
\boxed{a_{n-1}=a_0+(n-1)d}.
\]

## 4. Kiểm tra một dãy hữu hạn có công sai không đổi

Với dãy \((a_0,\ldots,a_{n-1})\), nếu \(n\ge2\), lấy:

\[
d=a_1-a_0.
\]

Sau đó kiểm tra mọi hiệu còn lại:

\[
a_i-a_{i-1}=d,\qquad2\le i<n.
\]

Ví dụ \((3,6,9,13)\) không có công sai không đổi vì các hiệu là 3,3,4. Việc một vài số đầu theo quy luật chưa đủ bảo đảm cả dãy theo quy luật đó.

Một cách nhận diện tương đương ở các vị trí bên trong:

\[
\boxed{2a_i=a_{i-1}+a_{i+1}}.
\]

Nghĩa là mỗi số hạng bên trong bằng trung bình cộng của hai số kề. Nếu đẳng thức đúng cho mọi vị trí bên trong, các hiệu liên tiếp bằng nhau.

Dãy một phần tử không xác định duy nhất một công sai: có thể xem nó là tiền tố của nhiều cấp số cộng khác nhau. Dãy rỗng cũng không cung cấp số hạng đầu hoặc công sai. Khi viết thuật toán kiểm tra, cần nêu rõ đang kiểm tra “có thể là tiền tố của một cấp số cộng” hay yêu cầu đủ dữ liệu để tìm duy nhất công sai.

## 5. Tổng \(n\) số hạng đầu

Với \(n\ge0\), đặt:

\[
S_n=\sum_{i=0}^{n-1}a_i.
\]

Tổng rỗng được quy ước:

\[
S_0=0.
\]

Với \(n>0\), công thức tổng là:

\[
\boxed{S_n=\frac{n(a_0+a_{n-1})}{2}}.
\]

Thay \(a_{n-1}=a_0+(n-1)d\):

\[
\boxed{S_n=\frac n2\big(2a_0+(n-1)d\big)}.
\]

Dạng thứ hai cũng có thể dùng tại \(n=0\) khi \(a_0,d\) được xem là tham số của cấp số cộng mà ta đang lấy tiền tố. Dạng dùng số hạng cuối cần tách riêng \(n=0\), vì tiền tố rỗng không có số hạng cuối.

Với chỉ số từ 1, công thức tương ứng là:

\[
\boxed{S_n=\frac{n(b_1+b_n)}2
=\frac n2\big(2b_1+(n-1)d\big)}.
\]

## 6. Chứng minh công thức tổng bằng ghép hai đầu

Với \(n>0\), viết tổng theo hai chiều:

\[
S_n=a_0+a_1+\cdots+a_{n-1},
\]

\[
S_n=a_{n-1}+a_{n-2}+\cdots+a_0.
\]

Cộng theo từng vị trí. Mỗi cặp có tổng:

\[
\begin{aligned}
a_i+a_{n-1-i}
&=(a_0+id)+(a_0+(n-1-i)d)\\
&=2a_0+(n-1)d\\
&=a_0+a_{n-1}.
\end{aligned}
\]

Có \(n\) cặp, nên:

\[
2S_n=n(a_0+a_{n-1}).
\]

Chia cho 2 cho công thức cần tìm.

Lập luận đúng cả khi \(n\) lẻ. Khi đó số hạng giữa được ghép với chính nó trong tổng của hai bản sao; không cần tách riêng một công thức khác.

### Ví dụ

Với \(a_0=5,d=3,n=6\), dãy cần cộng là:

\[
5,8,11,14,17,20.
\]

Các cặp đối xứng đều có tổng 25:

\[
5+20=8+17=11+14=25.
\]

Do đó:

\[
S_6=\frac{6(5+20)}2=75.
\]

## 7. Một chứng minh khác từ tổng các chỉ số

Thay công thức số hạng vào tổng:

\[
\begin{aligned}
S_n
&=\sum_{i=0}^{n-1}(a_0+id)\\
&=na_0+d\sum_{i=0}^{n-1}i.
\end{aligned}
\]

Vì:

\[
\sum_{i=0}^{n-1}i=\frac{n(n-1)}2,
\]

nên:

\[
S_n=na_0+d\frac{n(n-1)}2
=\frac n2\big(2a_0+(n-1)d\big).
\]

Cách viết này tách hai phần: \(n\) lần giá trị ban đầu và tổng phần tăng theo chỉ số. Nó rất phù hợp khi phân tích số lần thực hiện công việc có dạng \(\alpha+\beta i\) ở bước \(i\).

Có thể kiểm tra nhất quán bằng:

\[
\boxed{S_{n+1}-S_n=a_n}.
\]

Thêm một số hạng vào tiền tố phải làm tổng tăng đúng giá trị số hạng mới. Công thức tổng thỏa đẳng thức này cùng điều kiện \(S_0=0\), nên cũng có thể được chứng minh bằng quy nạp theo \(n\).

## 8. Các ví dụ với công sai âm và bằng 0

### 8.1. Công sai âm

Cho \(a_0=20,d=-4\). Sáu số hạng đầu:

\[
20,16,12,8,4,0.
\]

Tổng:

\[
S_6=\frac{6(20+0)}2=60.
\]

Công thức không yêu cầu dãy tăng hoặc mọi số hạng dương. Nếu lấy thêm số hạng tiếp theo \(-4\), tổng giảm từ 60 xuống 56.

### 8.2. Công sai bằng 0

Với \(a_i=c\), có:

\[
S_n=nc.
\]

Công thức chung cho:

\[
\frac n2(2c+(n-1)\cdot0)=nc.
\]

Ví dụ năm số hạng đều bằng 7 có tổng 35.

### 8.3. Tổng tiền tố không nhất thiết là cấp số cộng

Nếu \(a_i\) có công sai \(d\), thì:

\[
S_{n+1}-S_n=a_n.
\]

Các hiệu của dãy tổng chính là các số hạng ban đầu. Khi \(d\ne0\), các hiệu này thay đổi, nên \((S_n)\) không là cấp số cộng.

Công thức \(S_n\) khi đó là biểu thức bậc hai theo \(n\), với sai phân bậc hai không đổi:

\[
S_{n+2}-2S_{n+1}+S_n=d.
\]

Điều này phân biệt tăng tuyến tính của số hạng với tăng bậc hai của tổng khi công sai khác 0.

## 9. Những tổng thường dùng

### 9.1. Từ 1 đến \(n\)

Có \(n\) số hạng, đầu 1, cuối \(n\):

\[
\boxed{1+2+\cdots+n=\frac{n(n+1)}2}.
\]

### 9.2. Từ 0 đến \(n-1\)

\[
\boxed{0+1+\cdots+(n-1)=\frac{n(n-1)}2}.
\]

Hai tổng khác nhau ở cận, không thể thay công thức cho nhau mà giữ nguyên ý nghĩa của \(n\).

### 9.3. Tổng \(n\) số lẻ dương đầu

Số hạng đầu 1, công sai 2, số hạng cuối \(2n-1\):

\[
\boxed{1+3+\cdots+(2n-1)=n^2}.
\]

### 9.4. Tổng \(n\) số chẵn dương đầu

\[
\boxed{2+4+\cdots+2n=n(n+1)}.
\]

### 9.5. Từ một số nguyên \(L\) đến \(U\)

Nếu \(L\le U\), có \(N=U-L+1\) số nguyên liên tiếp, nên:

\[
\boxed{\sum_{k=L}^{U}k=\frac{(U-L+1)(L+U)}2}.
\]

Công thức áp dụng cả khi hai cận âm hoặc khác dấu. Nếu phạm vi được hiểu là rỗng khi \(L>U\), tổng bằng 0; không dùng một “số lượng” âm trong công thức đếm.

## 10. Tổng một đoạn của cấp số cộng

Với \(a_i=a_0+id\), xét đoạn nửa mở \([l,r)\), \(0\le l\le r\).

Nếu \(l<r\), đoạn có \(N=r-l\) số hạng, đầu \(a_l\), cuối \(a_{r-1}\):

\[
\boxed{\sum_{i=l}^{r-1}a_i
=\frac{(r-l)(a_l+a_{r-1})}{2}}.
\]

Thay công thức số hạng:

\[
\boxed{\sum_{i=l}^{r-1}a_i
=\frac{r-l}{2}\big(2a_0+(l+r-1)d\big)}.
\]

Nếu \(l=r\), đoạn rỗng và tổng bằng 0. Dạng theo tham số ở công thức thứ hai cũng cho 0.

Ví dụ \(a_i=2+3i\), lấy \([2,6)\):

\[
a_2,a_3,a_4,a_5=8,11,14,17.
\]

Có bốn số hạng và tổng:

\[
\frac{4(8+17)}2=50.
\]

Cũng có thể dùng hai tổng tiền tố:

\[
\sum_{i=l}^{r-1}a_i=S_r-S_l.
\]

Cả hai cách phải dùng cùng quy ước rằng \(S_k\) là tổng của đúng \(k\) số hạng đầu.

## 11. Đếm các giá trị tăng theo một bước cố định

Xét các giá trị:

\[
L,L+h,L+2h,\ldots
\]

không vượt quá \(U\), với \(h>0\).

Nếu \(L>U\), không có giá trị nào. Nếu \(L\le U\), chỉ số lớn nhất thỏa:

\[
L+kh\le U
\quad\Longleftrightarrow\quad
k\le\frac{U-L}{h}.
\]

Do đó số giá trị là:

\[
\boxed{N=\left\lfloor\frac{U-L}{h}\right\rfloor+1}.
\]

Giá trị cuối thực sự là:

\[
L+(N-1)h,
\]

có thể nhỏ hơn \(U\). Tổng bằng:

\[
\boxed{\frac N2\big(2L+(N-1)h\big)}.
\]

Ví dụ \(L=3,U=20,h=4\):

\[
3,7,11,15,19.
\]

Có \(N=5\) giá trị, tổng \(5(3+19)/2=55\). Không dùng 20 làm số hạng cuối, vì 20 không nằm trong dãy tăng bước 4 này.

Mô hình này giúp phân tích những vòng lặp tăng chỉ số theo một bước lớn hơn 1, miễn việc triển khai giữ đúng số học và điều kiện biên.

## 12. Ứng dụng: đếm số lần chạy của vòng lặp lồng nhau

Xét mã giả với \(n\ge0\):

```text
for i from 0 to n - 1:
    for j from 0 to i - 1:
        perform one operation
```

Với mỗi \(i\), vòng trong chạy đúng \(i\) lần. Tổng số lần thực hiện phép toán:

\[
T(n)=\sum_{i=0}^{n-1}i
=\boxed{\frac{n(n-1)}2}.
\]

Nếu phép toán bên trong có chi phí hằng số, phần công việc đó tăng theo \(\Theta(n^2)\) khi \(n\) lớn. Việc phần đầu các vòng lặp ngắn không làm tổng giảm xuống bậc tuyến tính.

Nếu đổi vòng trong thành các chỉ số từ 0 đến \(i\), tính cả hai đầu, số lần ở mỗi hàng trở thành \(i+1\). Tổng mới là:

\[
\sum_{i=0}^{n-1}(i+1)=\frac{n(n+1)}2.
\]

Hai phiên bản có cùng bậc tăng trưởng nhưng số lần chính xác khác nhau. Phân tích bậc lớn không thay thế việc xác định đúng cận chỉ số.

### Chi phí tuyến tính theo số vòng ngoài

Nếu ở bước \(i\) có \(\alpha+\beta i\) đơn vị công việc, với các giá trị này hợp lệ cho mô hình đang xét, tổng là:

\[
\boxed{\alpha n+\beta\frac{n(n-1)}2}.
\]

Đây chính là công thức tổng cấp số cộng dưới ngôn ngữ phân tích thuật toán.

## 13. Tìm số lượng số hạng từ tổng

Nếu biết \(a_0,d\) và tổng \(S\), phương trình cho số lượng \(n\) là:

\[
S=\frac n2\big(2a_0+(n-1)d\big).
\]

Tương đương:

\[
\boxed{dn^2+(2a_0-d)n-2S=0}.
\]

Nếu \(d\ne0\), giải phương trình bậc hai rồi kiểm tra:

- \(n\) có nguyên không?
- \(n\ge0\) không?
- Có đáp ứng các ràng buộc độ dài hoặc dấu của bài toán không?
- Thế lại có đúng tổng yêu cầu không?

Một nghiệm thực của phương trình chưa tự là số lượng phần tử hợp lệ.

### Số lượng có thể không duy nhất

Cho \(a_0=3,d=-2\). Dãy bắt đầu:

\[
3,1,-1,-3,\ldots
\]

Tổng \(S=3\) xảy ra với \(n=1\), nhưng cũng xảy ra với \(n=3\), vì \(3+1-1=3\).

Khi số hạng có thể âm, tổng tiền tố không nhất thiết tăng, nên không mặc định một tổng xác định duy nhất độ dài.

Nếu \(a_0>0,d\ge0\), mọi số hạng dương và tổng tiền tố tăng nghiêm ngặt, nên có nhiều nhất một số lượng hợp lệ cho một tổng đã cho.

### Trường hợp \(d=0\)

Khi đó \(S=na_0\). Nếu \(a_0\ne0\), kiểm tra \(n=S/a_0\) có là số nguyên không âm. Nếu \(a_0=0\), mọi tổng tiền tố đều bằng 0: tổng khác 0 là không thể, còn tổng 0 không xác định duy nhất độ dài.

## 14. Tính tổng số nguyên chính xác trong Java

Nếu \(a_0,d,n\) đều là số nguyên và \(n\ge0\), có thể dùng `BigInteger`:

```java
import java.math.BigInteger;

static BigInteger arithmeticSum(
        BigInteger first,
        BigInteger difference,
        BigInteger count) {
    if (count.signum() < 0) {
        throw new IllegalArgumentException("count must be nonnegative");
    }
    if (count.signum() == 0) {
        return BigInteger.ZERO;
    }

    BigInteger last = first.add(
            count.subtract(BigInteger.ONE).multiply(difference));
    return count.multiply(first.add(last)).divide(BigInteger.valueOf(2));
}
```

Phương thức được đặt trong một lớp Java và giả sử các đối số khác `null`. Nó xử lý công sai âm, bằng 0 và số lượng 0.

### Vì sao phép chia cho 2 là chia hết?

Tử số là:

\[
n\big(2a_0+(n-1)d\big).
\]

Nếu \(n\) chẵn, tích chia hết cho 2. Nếu \(n\) lẻ, \(n-1\) chẵn, nên biểu thức trong ngoặc chẵn. Vì vậy tổng luôn nguyên khi các số hạng nguyên.

Không nên tùy ý tính `count / 2` trước bằng phép chia số nguyên: nếu `count` lẻ, việc làm tròn sẽ làm sai kết quả. Ví dụ \(1+2+3\) có \(n=3\); lấy \(3/2=1\) rồi nhân \(1+3=4\) sẽ cho 4 thay vì 6.

Với kiểu cố định, cả số hạng cuối, tổng hai đầu và tích với số lượng đều có thể tràn. `BigInteger` trong ví dụ giữ đúng phép tính nguyên thay vì dựa vào một miền giá trị nhỏ.

Công thức cần một số lượng cố định phép toán số học cấp cao, nhưng chi phí theo số bit vẫn phụ thuộc độ lớn của các đối số. Không nên đồng nhất “không có vòng lặp theo \(n\)” với thời gian hằng số bất kể kích thước số.

## 15. Cách tổ chức một lời giải

Một trình tự có thể áp dụng cho bài toán số học hoặc đếm công việc:

1. Xác định dãy số lượng nào đang được cộng.
2. Kiểm tra các hiệu liên tiếp có thật sự không đổi.
3. Chọn và ghi rõ quy ước chỉ số.
4. Xác định **số lượng**, **số hạng đầu**, **số hạng cuối**; không nhầm cận trên với phần tử cuối thực sự.
5. Áp dụng công thức tổng phù hợp.
6. Kiểm tra trường hợp rỗng, một phần tử và một ví dụ nhỏ.
7. Khi chuyển thành mã, xét kiểu số và thứ tự các phép tính trung gian.

Đối với một cấp số cộng nguyên, kết quả tổng nguyên là một kiểm tra nhất quán hữu ích. Nếu phép tính trung gian tạo kết quả nửa đơn vị không mong đợi, nên kiểm tra lại số lượng hoặc số hạng cuối trước khi làm tròn.

## 16. Những lỗi thường gặp

| Lỗi | Cách kiểm tra |
|---|---|
| Dùng \(a_n\) làm cuối của \(n\) số hạng khi bắt đầu từ 0 | Cuối đúng là \(a_{n-1}\). |
| Lấy hiệu không đúng khoảng chỉ số | Dùng \(d=(a_j-a_i)/(j-i)\), không chỉ lấy hiệu hai giá trị. |
| Gọi dãy có tỉ số không đổi là cấp số cộng | Cấp số cộng yêu cầu hiệu không đổi. |
| Tính trung bình hai đầu mà quên nhân số lượng | Tổng bằng số lượng nhân trung bình hai đầu. |
| Chỉ dùng công thức cho \(n\) chẵn | Chứng minh ghép hai bản sao áp dụng cả \(n\) lẻ. |
| Mặc định công sai phải dương | Công thức vẫn đúng với công sai âm hoặc bằng 0. |
| Dùng cận \(U\) làm cuối của dãy bước \(h\) dù chưa chạm đến \(U\) | Tính số lượng và cuối thực sự \(L+(N-1)h\). |
| Chia số lượng cho 2 trước bằng chia nguyên | Chỉ chia trước một thừa số đã biết chẵn, hoặc giữ phép tính chính xác. |
| Công thức đúng nên bỏ qua tràn số | Xét cả các giá trị trung gian và kết quả cuối. |
| Một tổng luôn xác định một độ dài | Khi có số hạng âm hoặc 0, tổng tiền tố có thể lặp. |

## 17. Bài tập tự luyện có hướng dẫn

### Bài 1: Số hạng và quy ước chỉ số

Cho \(a_0=4,d=5\). Tìm \(a_7\) và số hạng thứ bảy khi đếm vị trí từ 1.

**Hướng dẫn:** \(a_7=4+7\cdot5=39\). Số hạng thứ bảy là \(a_6=34\). Hai yêu cầu khác nhau một chỉ số.

### Bài 2: Khôi phục công sai

Cho \(a_2=7,a_6=19\). Tìm \(d,a_0\).

**Hướng dẫn:** \(d=(19-7)/(6-2)=3\), \(a_0=7-2\cdot3=1\).

### Bài 3: Tổng tiền tố

Với \(a_0=1,d=3\), tính tổng bảy số hạng đầu.

**Hướng dẫn:** Số hạng cuối là \(a_6=19\); tổng \(7(1+19)/2=70\).

### Bài 4: Công sai âm

Tính tổng năm số hạng đầu của dãy có \(a_0=18,d=-3\).

**Hướng dẫn:** Dãy \(18,15,12,9,6\); tổng \(5(18+6)/2=60\).

### Bài 5: Tổng đoạn

Với \(a_i=2+3i\), tính tổng các số hạng có chỉ số thuộc \([2,6)\).

**Hướng dẫn:** Có bốn số hạng, đầu 8, cuối 17; tổng bằng 50.

### Bài 6: Bước nhảy cố định

Liệt kê và tính tổng các giá trị bắt đầu ở 2, tăng bước 5, không vượt quá 24.

**Hướng dẫn:** Các giá trị \(2,7,12,17,22\), số lượng \(\lfloor(24-2)/5\rfloor+1=5\), tổng \(5(2+22)/2=60\).

### Bài 7: Đếm vòng lặp

Vòng ngoài có \(i=0,\ldots,n-1\); tại bước \(i\), vòng trong chạy \(2i+1\) lần. Tổng số lần chạy là bao nhiêu?

**Hướng dẫn:**

\[
\sum_{i=0}^{n-1}(2i+1)
=2\frac{n(n-1)}2+n=n^2.
\]

### Bài 8: Tìm số lượng

Một cấp số cộng có \(a_0=2,d=2\). Tổng tiền tố bằng 30. Tìm số lượng số hạng.

**Hướng dẫn:** \(S_n=n(n+1)=30\), nên \(n=5\) hoặc nghiệm đại số âm \(-6\). Chỉ \(n=5\) là số lượng hợp lệ; các số hạng là \(2,4,6,8,10\).

### Bài 9: Kiểm tra một công thức sai

Một lời giải tính tổng \(n\) số hạng đầu của \(a_i=3+2i\), bắt đầu từ 0, bằng \(n(3+(3+2n))/2\). Lỗi ở đâu?

**Hướng dẫn:** Dùng nhầm \(a_n\) làm số hạng cuối. Cuối đúng là \(3+2(n-1)\), nên tổng là \(n(3+3+2(n-1))/2=n(n+2)\).

Công thức cấp số cộng trở nên đáng tin cậy khi số lượng và chỉ số được xác định trước. Hiểu cách suy ra công thức giúp nhận diện những tổng tương tự trong thuật toán, đồng thời tránh việc áp dụng một biểu thức quen thuộc cho sai miền chỉ số hoặc sai số hạng cuối.