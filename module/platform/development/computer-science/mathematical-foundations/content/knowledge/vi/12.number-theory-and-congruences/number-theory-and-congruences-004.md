# Ước chung lớn nhất và bội chung nhỏ nhất

Có hai loại câu hỏi thường gặp khi làm việc với số nguyên. Nếu muốn chia nhiều lượng dữ liệu thành các phần đều nhau, ta cần một kích thước chia hết được mọi lượng dữ liệu. Nếu muốn tìm thời điểm nhiều chu kỳ cùng lặp lại, ta cần một thời điểm chia hết cho mọi chu kỳ. Ước chung lớn nhất và bội chung nhỏ nhất lần lượt cung cấp hai lựa chọn tối ưu đó.

Bài học trình bày định nghĩa, tính chất và cách tính hai đại lượng này, đồng thời giải thích vì sao phải xử lý rõ dấu âm, số 0 và khả năng tràn số khi chuyển công thức toán học thành chương trình.

## 1. Từ chia hết đến hai bài toán tối ưu

Với \(d,n\in\mathbb Z\), ký hiệu \(d\mid n\) nghĩa là tồn tại \(k\in\mathbb Z\) sao cho \(n=dk\).

Cho hai số nguyên dương \(a,b\):

- Một **ước chung dương** là \(d>0\) thỏa \(d\mid a\) và \(d\mid b\).
- Một **bội chung dương** là \(m>0\) thỏa \(a\mid m\) và \(b\mid m\).

Ví dụ với \(a=12,b=18\):

\[
\text{Các ước chung dương: }1,2,3,6.
\]

\[
\text{Các bội chung dương: }36,72,108,144,\ldots
\]

Trong tập thứ nhất, ta chọn số lớn nhất là \(6\). Trong tập thứ hai, ta chọn số nhỏ nhất là \(36\).

| Đại lượng | Yêu cầu chia hết | Yêu cầu tối ưu |
|---|---|---|
| Ước chung lớn nhất | Chia hết được cả hai đầu vào | Lớn nhất trong các ước chung dương |
| Bội chung nhỏ nhất | Được cả hai đầu vào chia hết | Nhỏ nhất trong các bội chung dương |

Hai chiều chia hết là ngược nhau. Việc xác định đúng chiều là bước đầu tiên khi mô hình hóa bài toán.

## 2. Định nghĩa ước chung lớn nhất

Với \(a,b\in\mathbb Z\), không đồng thời bằng 0, **ước chung lớn nhất** của \(a,b\), ký hiệu \(\gcd(a,b)\) hoặc ƯCLN\((a,b)\), là số nguyên dương \(g\) sao cho:

\[
g\mid a,\qquad g\mid b,
\]

và với mọi ước chung dương \(d\) của \(a,b\):

\[
d\le g.
\]

Ví dụ:

\[
\gcd(12,18)=6,\qquad\gcd(8,15)=1.
\]

### 2.1. Vì sao ƯCLN tồn tại và duy nhất?

Số 1 luôn là ước chung dương, nên tập ước chung không rỗng. Vì ít nhất một trong hai số khác 0, mọi ước chung dương đều không vượt quá trị tuyệt đối của số đó. Tập này hữu hạn, nên có phần tử lớn nhất duy nhất.

### 2.2. Đặc trưng mạnh hơn bằng chia hết

ƯCLN còn có tính chất:

\[
\boxed{d\mid a\text{ và }d\mid b\quad\Longrightarrow\quad d\mid\gcd(a,b)}.
\]

Như vậy, mọi ước chung không chỉ nhỏ hơn hoặc bằng ƯCLN khi xét các số dương; nó còn chia hết được ƯCLN. Tính chất này sẽ được giải thích qua phân tích thừa số và thuật toán Euclid.

Một cách nhận diện \(g\) là ƯCLN gồm hai điều kiện:

1. \(g\) là một ước chung không âm, với \(g>0\) nếu hai đầu vào không đồng thời bằng 0.
2. Mọi ước chung đều chia hết được \(g\).

Điều kiện thứ hai rất hữu ích trong chứng minh vì không cần liệt kê hoặc so sánh từng ước bằng giá trị số.

## 3. Định nghĩa bội chung nhỏ nhất

Với \(a,b\in\mathbb Z\) đều khác 0, **bội chung nhỏ nhất**, ký hiệu \(\operatorname{lcm}(a,b)\) hoặc BCNN\((a,b)\), là số nguyên dương \(m\) sao cho:

\[
a\mid m,\qquad b\mid m,
\]

và với mọi bội chung dương \(c\):

\[
m\le c.
\]

Ví dụ:

\[
\operatorname{lcm}(12,18)=36,
\qquad
\operatorname{lcm}(8,15)=120.
\]

Tập bội chung dương không rỗng vì chứa \(|ab|\). Theo nguyên lý số nguyên dương nhỏ nhất, tập đó có một phần tử nhỏ nhất duy nhất.

BCNN có đặc trưng mạnh hơn:

\[
\boxed{a\mid c\text{ và }b\mid c\quad\Longrightarrow\quad\operatorname{lcm}(a,b)\mid c}.
\]

Tức là mọi bội chung là một bội của BCNN. Đối với các đầu vào dương, các bội chung dương chính là:

\[
\operatorname{lcm}(a,b),\ 2\operatorname{lcm}(a,b),\ 3\operatorname{lcm}(a,b),\ldots
\]

## 4. Dấu âm và số 0

### 4.1. Kết quả được chuẩn hóa không âm

Khả năng chia hết không phụ thuộc dấu của một số khác 0. Vì vậy:

\[
\gcd(a,b)=\gcd(|a|,|b|),
\]

\[
\operatorname{lcm}(a,b)=\operatorname{lcm}(|a|,|b|).
\]

Ví dụ:

\[
\gcd(-12,18)=6,
\qquad
\operatorname{lcm}(-12,18)=36.
\]

Không trả về \(-6\) hay \(-36\) khi dùng các quy ước chuẩn trong bài.

### 4.2. ƯCLN khi một đầu vào bằng 0

Với \(a\ne0\):

\[
\boxed{\gcd(a,0)=|a|}.
\]

Mọi số nguyên đều chia hết số 0, nên các ước chung của \(a,0\) chính là các ước của \(a\). Ước dương lớn nhất là \(|a|\).

Với \((0,0)\), mọi số nguyên dương đều là ước chung, nên không có số lớn nhất theo định nghĩa thông thường. Trong thuật toán và nhiều quy ước đại số, ta **mở rộng định nghĩa** bằng:

\[
\boxed{\gcd(0,0)=0}.
\]

Quy ước này làm các công thức và thao tác gộp hoạt động thống nhất. Nó không có nghĩa 0 là số lớn nhất trong các ước chung dương của 0 và 0.

### 4.3. BCNN khi có đầu vào bằng 0

Nếu \(a=0\) hoặc \(b=0\), không có bội chung **dương**, vì điều kiện \(0\mid m\) chỉ đúng khi \(m=0\).

Ta mở rộng BCNN theo quy ước:

\[
\boxed{\operatorname{lcm}(a,0)=0},
\]

bao gồm \(\operatorname{lcm}(0,0)=0\).

| Đầu vào | ƯCLN | BCNN |
|---|---:|---:|
| \(12,18\) | 6 | 36 |
| \(-12,18\) | 6 | 36 |
| \(7,0\) | 7 | 0 |
| \(0,0\) | 0 theo quy ước | 0 theo quy ước |
| \(1,9\) | 1 | 9 |

Khi một bài toán chỉ cho đầu vào dương, các trường hợp mở rộng không phát sinh. Khi thiết kế hàm nhận số nguyên tổng quát, cần công bố và triển khai nhất quán quy ước.

## 5. Tính bằng phân tích thừa số nguyên tố

Với hai số nguyên dương, viết chúng theo cùng một danh sách các số nguyên tố:

\[
a=\prod_p p^{\alpha_p},\qquad b=\prod_p p^{\beta_p},
\]

trong đó số mũ bằng 0 nếu một số nguyên tố không xuất hiện. Chỉ hữu hạn số mũ khác 0.

Dựa vào tính duy nhất của phân tích thừa số nguyên tố:

\[
\boxed{\gcd(a,b)=\prod_p p^{\min(\alpha_p,\beta_p)}},
\]

\[
\boxed{\operatorname{lcm}(a,b)=\prod_p p^{\max(\alpha_p,\beta_p)}}.
\]

### 5.1. Vì sao lấy số mũ nhỏ nhất cho ƯCLN?

Một ước chung không thể chứa số mũ của \(p\) lớn hơn số mũ của \(p\) trong bất kỳ đầu vào nào. Giới hạn là \(\min(\alpha_p,\beta_p)\).

Chọn đúng giới hạn này cho mọi số nguyên tố tạo được một ước chung, và mọi ước chung khác đều chia hết được nó. Đây là đặc trưng của ƯCLN.

### 5.2. Vì sao lấy số mũ lớn nhất cho BCNN?

Một bội chung phải chứa đủ số mũ để được cả \(a\) và \(b\) chia hết. Vì vậy số mũ của \(p\) phải ít nhất là \(\max(\alpha_p,\beta_p)\).

Chọn đúng các mức nhỏ nhất cần thiết tạo được BCNN. Mọi bội chung khác có số mũ ít nhất bằng các mức đó, nên là bội của BCNN.

### 5.3. Ví dụ

Cho:

\[
a=84=2^2\cdot3\cdot7,
\qquad
b=30=2\cdot3\cdot5.
\]

| Số nguyên tố | Số mũ trong 84 | Số mũ trong 30 | Nhỏ nhất | Lớn nhất |
|---|---:|---:|---:|---:|
| 2 | 2 | 1 | 1 | 2 |
| 3 | 1 | 1 | 1 | 1 |
| 5 | 0 | 1 | 0 | 1 |
| 7 | 1 | 0 | 0 | 1 |

Suy ra:

\[
\gcd(84,30)=2\cdot3=6,
\]

\[
\operatorname{lcm}(84,30)=2^2\cdot3\cdot5\cdot7=420.
\]

Phân tích thừa số làm rõ cấu trúc, nhưng không cần phân tích thừa số để tính ƯCLN hiệu quả. Thuật toán Euclid làm việc trực tiếp với phép chia có dư.

## 6. Quan hệ tích giữa ƯCLN và BCNN

Với hai số nguyên dương \(a,b\):

\[
\boxed{\gcd(a,b)\operatorname{lcm}(a,b)=ab}.
\]

Trong mỗi số nguyên tố \(p\), số mũ ở vế trái là:

\[
\min(\alpha_p,\beta_p)+\max(\alpha_p,\beta_p)
=\alpha_p+\beta_p,
\]

đúng bằng số mũ của \(p\) trong \(ab\). Vì vậy hai số bằng nhau.

Với đầu vào nguyên có thể âm và các quy ước số 0 đã nêu, công thức là:

\[
\boxed{\gcd(a,b)\operatorname{lcm}(a,b)=|ab|}.
\]

Đối với \(a,b\ne0\), có thể suy ra:

\[
\operatorname{lcm}(a,b)=\frac{|ab|}{\gcd(a,b)}.
\]

Trong chương trình, nên chia trước rồi nhân:

\[
\operatorname{lcm}(a,b)
=\left|\left(\frac{a}{\gcd(a,b)}\right)b\right|.
\]

Phép chia là chia hết. Cách viết này giảm kích thước trung gian khi dùng kiểu số nguyên cố định, nhưng kết quả cuối vẫn có thể vượt miền biểu diễn của kiểu đó. Nếu cả hai đầu vào bằng 0, phải xử lý riêng để tránh chia cho \(\gcd(0,0)=0\).

Ví dụ:

\[
\operatorname{lcm}(84,30)=(84/6)\cdot30=420.
\]

Lấy tích \(84\cdot30=2520\) luôn cho một bội chung, nhưng chưa phải bội chung nhỏ nhất vì hai số có thừa số chung đã bị tính lặp trong tích.

## 7. Thuật toán Euclid để tính ƯCLN

### 7.1. Đẳng thức cốt lõi

Với \(a\ge0\), \(b>0\), viết:

\[
a=bq+r,\qquad0\le r<b.
\]

Khi đó:

\[
\boxed{\gcd(a,b)=\gcd(b,r)}.
\]

**Chứng minh:**

- Nếu \(d\mid a\) và \(d\mid b\), thì \(d\mid(a-bq)=r\).
- Nếu \(d\mid b\) và \(d\mid r\), thì \(d\mid(bq+r)=a\).

Do đó hai cặp \((a,b)\) và \((b,r)\) có cùng tập ước chung dương, nên có cùng ƯCLN.

Đây là một phép biến đổi bảo toàn bài toán: thay cặp số bằng cặp nhỏ hơn nhưng không thay đáp án.

### 7.2. Các bước thực hiện

```text
function gcd(a, b):
    a = abs(a)
    b = abs(b)

    while b != 0:
        r = a mod b
        a = b
        b = r

    return a
```

Ở đây `mod` dùng với \(a\ge0,b>0\), nên dư nằm trong \([0,b)\).

### 7.3. Ví dụ từng bước

Tìm \(\gcd(84,30)\):

\[
84=30\cdot2+24,
\]

\[
30=24\cdot1+6,
\]

\[
24=6\cdot4+0.
\]

Suy ra:

\[
\gcd(84,30)=\gcd(30,24)=\gcd(24,6)=\gcd(6,0)=6.
\]

**Số dư khác 0 cuối cùng** là đáp án trong ví dụ này. Trong mã giả, khi kết thúc, biến `a` giữ đáp án; `b` bằng 0.

### 7.4. Vì sao thuật toán đúng và kết thúc?

Bất biến là:

\[
\gcd(a,b)=\gcd(|a_0|,|b_0|),
\]

trong đó \(a_0,b_0\) là đầu vào ban đầu. Đẳng thức cốt lõi bảo toàn bất biến sau mỗi vòng lặp.

Khi `b` khác 0, giá trị mới của nó là dư \(r\), thỏa \(0\le r<b\). Vì một dãy số nguyên không âm giảm nghiêm ngặt không thể kéo dài vô hạn, vòng lặp kết thúc.

Khi dừng, cặp hiện tại là \((a,0)\). Theo định nghĩa và quy ước đã nêu, \(\gcd(a,0)=a\), nên trả về `a` là đúng, kể cả trường hợp đầu vào \((0,0)\).

Ngoài ra, mọi ước chung của đầu vào đều được bảo toàn qua các cặp và cuối cùng phải chia hết được `a`. Điều này giải thích trực tiếp tính chất “mọi ước chung đều chia hết được ƯCLN”.

### 7.5. Độ phức tạp cần hiểu đúng

Với hai đầu vào dương, số bước lấy dư tăng theo \(O(1+\log\min(a,b))\). Có thể thấy tiến triển nhanh vì sau tối đa hai bước, thang kích thước của số đang giảm hạ xuống ít nhất một nửa.

Đây là số **phép chia lấy dư**, không phải khẳng định mỗi phép đó luôn có thời gian hằng số trên số nguyên dài tùy ý. Khi dùng số lớn, chi phí một phép chia còn phụ thuộc số bit của các toán hạng và thuật toán số học của thư viện.

## 8. Ví dụ Java với số nguyên lớn

Dùng `BigInteger` cho phép diễn tả công thức mà không bị giới hạn bởi miền giá trị của `int` hoặc `long`:

```java
import java.math.BigInteger;

public class GcdLcm {
    public static BigInteger gcd(BigInteger a, BigInteger b) {
        a = a.abs();
        b = b.abs();

        while (b.signum() != 0) {
            BigInteger remainder = a.remainder(b);
            a = b;
            b = remainder;
        }
        return a;
    }

    public static BigInteger lcm(BigInteger a, BigInteger b) {
        if (a.signum() == 0 || b.signum() == 0) {
            return BigInteger.ZERO;
        }

        BigInteger g = gcd(a, b);
        return a.divide(g).multiply(b).abs();
    }
}
```

Các hàm giả sử hai đối số khác `null`. Đầu ra không âm; các trường hợp âm và 0 được xử lý theo quy ước trong bài.

| Đầu vào | `gcd` | `lcm` |
|---|---:|---:|
| 84, 30 | 6 | 420 |
| 15, 28 | 1 | 420 |
| -12, 18 | 6 | 36 |
| 0, 7 | 7 | 0 |
| 0, 0 | 0 | 0 |

Nếu viết phiên bản dùng `long`, cần lưu ý hai vấn đề riêng: tích trong BCNN có thể tràn, và `Math.abs(Long.MIN_VALUE)` không biểu diễn được trị tuyệt đối toán học bằng một số `long` dương. Việc chọn `BigInteger` trong ví dụ xử lý cả hai vấn đề miền giá trị đó.

## 9. Nguyên tố cùng nhau và các tính chất hữu ích

### 9.1. Nguyên tố cùng nhau

Hai số nguyên \(a,b\) gọi là **nguyên tố cùng nhau** khi:

\[
\gcd(a,b)=1.
\]

Điều này không yêu cầu từng số phải là số nguyên tố. Chẳng hạn \(8\) và \(15\) đều là hợp số nhưng nguyên tố cùng nhau.

Với hai số nguyên dương:

\[
\gcd(a,b)=1
\quad\Longleftrightarrow\quad
\operatorname{lcm}(a,b)=ab.
\]

Đây là hệ quả của công thức tích.

### 9.2. Khi một số chia hết số còn lại

Nếu \(a,b>0\) và \(a\mid b\), thì:

\[
\gcd(a,b)=a,\qquad\operatorname{lcm}(a,b)=b.
\]

Mọi ước chung phải là ước của \(a\), và \(a\) tự nó đã là ước chung. Mọi bội chung phải là bội của \(b\), và \(b\) tự nó đã là bội chung.

Ví dụ:

\[
\gcd(6,24)=6,\qquad\operatorname{lcm}(6,24)=24.
\]

Không thể dùng quy tắc “lấy số nhỏ hơn làm ƯCLN, số lớn hơn làm BCNN” nếu thiếu điều kiện chia hết.

### 9.3. Tính đối xứng

\[
\gcd(a,b)=\gcd(b,a),
\]

\[
\operatorname{lcm}(a,b)=\operatorname{lcm}(b,a).
\]

Định nghĩa ước chung và bội chung không phụ thuộc thứ tự hai đầu vào.

### 9.4. Nhân chung một hệ số

Với số nguyên \(k\), theo các quy ước đã nêu:

\[
\gcd(ka,kb)=|k|\gcd(a,b),
\]

\[
\operatorname{lcm}(ka,kb)=|k|\operatorname{lcm}(a,b).
\]

Với \(k\ne0\), có thể thấy qua các số mũ nguyên tố hoặc tách hệ số chung. Với \(k=0\), hai vế đều bằng 0 theo quy ước.

Ví dụ từ \(\gcd(8,15)=1\), nhân cả hai số với 3 được \(\gcd(24,45)=3\).

## 10. Nhiều hơn hai số

ƯCLN và BCNN có tính kết hợp:

\[
\gcd(a,b,c)=\gcd(\gcd(a,b),c),
\]

\[
\operatorname{lcm}(a,b,c)
=\operatorname{lcm}(\operatorname{lcm}(a,b),c).
\]

Với ƯCLN, lý do là một số chia hết được cả \(a,b,c\) khi và chỉ khi nó chia hết được \(\gcd(a,b)\) và \(c\). Với BCNN, một số là bội chung của cả ba khi và chỉ khi nó là bội của \(\operatorname{lcm}(a,b)\) và \(c\).

Ví dụ:

\[
\gcd(84,126,210)=\gcd(42,210)=42,
\]

\[
\operatorname{lcm}(4,6,10)=\operatorname{lcm}(12,10)=60.
\]

Có thể gộp một dãy bằng:

```text
g = 0
for each x in values:
    g = gcd(g, x)

m = 1
for each x in values:
    m = lcm(m, x)
```

Giá trị khởi tạo dựa trên:

\[
\gcd(0,x)=|x|,\qquad\operatorname{lcm}(1,x)=|x|.
\]

Nếu dãy rỗng, hai đoạn gộp trả về 0 và 1. Một API cần nêu rõ có chấp nhận các giá trị này cho đầu vào rỗng hay yêu cầu dãy không rỗng.

Công thức \(\gcd(a,b)\operatorname{lcm}(a,b)=ab\) chỉ có dạng đơn giản như trên cho **hai** số dương. Không được thay trực tiếp bằng tích ba số. Chẳng hạn:

\[
\gcd(2,3,6)\operatorname{lcm}(2,3,6)=1\cdot6\ne2\cdot3\cdot6.
\]

## 11. Ứng dụng: chia thành nhiều gói giống nhau

Có 84 phần tử loại A và 126 phần tử loại B. Muốn tạo nhiều gói nhất, các gói có cùng số phần tử loại A, cùng số phần tử loại B, và sử dụng hết dữ liệu.

Gọi \(k>0\) là số gói. Khi đó cần:

\[
k\mid84,\qquad k\mid126.
\]

Số gói lớn nhất là:

\[
k=\gcd(84,126)=42.
\]

Mỗi gói chứa:

\[
84/42=2\text{ phần tử loại A},
\]

\[
126/42=3\text{ phần tử loại B}.
\]

Điểm cần xác định là đại lượng đang tối ưu: trong ví dụ này là **số gói**, không phải số phần tử trong mỗi gói. Nếu đổi yêu cầu tối ưu, không thể tự động dùng cùng phép tính.

Trong mô hình dữ liệu, lập luận tương tự giúp tìm kích thước đơn vị cơ sở lớn nhất chia đều được nhiều độ dài khối.

## 12. Ứng dụng: đồng bộ các chu kỳ

Hai tác vụ cùng chạy tại thời điểm 0, sau đó lần lượt lặp sau mỗi 12 và 18 đơn vị thời gian. Một thời điểm \(t>0\) cả hai cùng chạy phải thỏa:

\[
12\mid t,\qquad18\mid t.
\]

Thời điểm dương sớm nhất là:

\[
t=\operatorname{lcm}(12,18)=36.
\]

Các lần cùng chạy tiếp theo là 72, 108, 144, ...

Trong khoảng thời gian dương từ 1 đến \(T\), số lần cùng chạy là:

\[
\left\lfloor\frac{T}{36}\right\rfloor.
\]

Nếu \(T=100\), hai lần đó là 36 và 72. Mốc 0 không được tính trong khoảng này.

Nếu cần đếm số thời điểm ít nhất một trong hai tác vụ chạy từ 1 đến 100, áp dụng nguyên lý cộng trừ:

\[
\left\lfloor\frac{100}{12}\right\rfloor
+\left\lfloor\frac{100}{18}\right\rfloor
-\left\lfloor\frac{100}{36}\right\rfloor
=8+5-2=11.
\]

Việc hai tác vụ có cùng mốc khởi đầu là một giả thiết quan trọng. Nếu chúng bắt đầu ở các pha khác nhau, tìm lần gặp đầu tiên cần xét các điều kiện đồng dư; chỉ lấy BCNN hai chu kỳ chưa đủ xác định lần gặp đó.

## 13. Ứng dụng: rút gọn phân số

Với phân số \(a/b\), \(b\ne0\), đặt:

\[
g=\gcd(a,b).
\]

Khi đó:

\[
\frac ab=\frac{a/g}{b/g}.
\]

Tử và mẫu mới nguyên tố cùng nhau. Nếu chúng còn có một ước chung dương \(d>1\), thì \(gd\) sẽ là một ước chung của \(a,b\) lớn hơn \(g\), mâu thuẫn định nghĩa ƯCLN.

Ví dụ:

\[
\frac{84}{126}=\frac{2}{3}.
\]

Nếu mẫu âm, có thể đổi dấu cả tử và mẫu để chuẩn hóa mẫu dương. Với tử bằng 0, \(\gcd(0,b)=|b|\), nên kết quả chuẩn hóa là \(0/1\).

Đây là một ví dụ về dùng ƯCLN để xây dựng biểu diễn chuẩn: nhiều cặp tử–mẫu biểu diễn cùng một số hữu tỉ được đưa về cùng một dạng sau khi cố định quy tắc dấu.

## 14. Liên hệ với thứ tự chia hết

Trên các số nguyên dương, đặt:

\[
a\preceq b\iff a\mid b.
\]

Một cận dưới của \(\{a,b\}\) chính là một ước chung. ƯCLN là cận dưới đúng vì nó là ước chung và mọi ước chung đều chia hết được nó.

Một cận trên của \(\{a,b\}\) chính là một bội chung. BCNN là cận trên đúng vì nó là bội chung và nó chia hết được mọi bội chung.

Vì vậy:

\[
a\wedge b=\gcd(a,b),\qquad a\vee b=\operatorname{lcm}(a,b).
\]

Từ “lớn nhất” và “nhỏ nhất” trong tên gọi số học phù hợp với các tính chất mạnh hơn theo quan hệ chia hết. Mối liên hệ này giúp nhìn ƯCLN và BCNN như các phép toán có cấu trúc, thay vì hai công thức tách rời.

## 15. Những lỗi thường gặp

| Lỗi | Cách kiểm tra |
|---|---|
| Lấy \(\min(a,b)\) làm ƯCLN | Kiểm tra nó có chia hết số còn lại hay không. |
| Lấy \(ab\) làm BCNN cho mọi cặp | Chỉ đúng với hai số dương nguyên tố cùng nhau. |
| Đổi chỗ số mũ nhỏ nhất/lớn nhất | Ước phải dùng không quá thừa số đầu vào; bội phải có đủ thừa số của cả hai. |
| Trả về số dư 0 cuối cùng trong Euclid | Trả về số đang ghép cặp với 0, tức biến `a` khi dừng. |
| Bỏ qua số 0 trong công thức chia cho ƯCLN | Xử lý trường hợp có đầu vào bằng 0 trước khi tính BCNN. |
| Tính `a * b / gcd(a, b)` bằng kiểu số nguyên cố định | Tích trung gian có thể tràn; chia trước và kiểm tra miền giá trị, hoặc dùng số nguyên lớn. |
| Cho rằng nguyên tố cùng nhau nghĩa là cả hai số đều nguyên tố | Chỉ cần ƯCLN bằng 1, ví dụ 8 và 15. |
| Dùng công thức tích của hai số cho ba số | Tính gộp bằng phép hai ngôi; công thức tích đó không mở rộng trực tiếp. |
| Lấy BCNN để tìm lần gặp đầu tiên của hai chu kỳ lệch pha | Cần mô hình hóa thêm thời điểm khởi đầu bằng đồng dư. |

## 16. Bài tập tự luyện có hướng dẫn

### Bài 1: Tính qua phân tích thừa số

Cho:

\[
a=72=2^3\cdot3^2,
\qquad b=120=2^3\cdot3\cdot5.
\]

Tìm ƯCLN và BCNN.

**Hướng dẫn:**

\[
\gcd(72,120)=2^3\cdot3=24,
\]

\[
\operatorname{lcm}(72,120)=2^3\cdot3^2\cdot5=360.
\]

Kiểm tra: \(24\cdot360=72\cdot120\).

### Bài 2: Theo dõi thuật toán Euclid

Tính \(\gcd(252,105)\) bằng các phép chia có dư.

**Hướng dẫn:**

\[
252=105\cdot2+42,
\]

\[
105=42\cdot2+21,
\]

\[
42=21\cdot2+0.
\]

Vậy ƯCLN bằng 21; BCNN bằng \((252/21)\cdot105=1260\).

### Bài 3: Kiểm tra dấu và số 0

Tính \(\gcd(-18,0)\), \(\operatorname{lcm}(-18,0)\), \(\gcd(0,0)\) theo quy ước trong bài.

**Hướng dẫn:** Các kết quả lần lượt là 18, 0, 0. Kết quả cuối là một quy ước mở rộng, không phải maximum của các ước chung dương.

### Bài 4: Chia gói

Có 90 bản ghi loại A và 150 bản ghi loại B. Tạo nhiều gói giống nhau nhất và dùng hết các bản ghi. Tìm số gói và thành phần mỗi gói.

**Hướng dẫn:** \(\gcd(90,150)=30\), nên có 30 gói, mỗi gói gồm 3 bản ghi loại A và 5 bản ghi loại B.

### Bài 5: Đồng bộ ba chu kỳ

Ba tác vụ cùng chạy tại thời điểm 0, sau đó lặp sau mỗi 4, 6 và 10 đơn vị thời gian. Khi nào cả ba cùng chạy lần đầu sau mốc 0?

**Hướng dẫn:** \(\operatorname{lcm}(4,6,10)=60\). Giả thiết chung mốc khởi đầu cho phép mô hình hóa thời điểm gặp bằng bội chung.

### Bài 6: Bác bỏ một công thức sai

Có đúng là \(\gcd(a,b)=1\) thì \(a+b\) luôn là số nguyên tố, với \(a,b>0\)?

**Hướng dẫn:** Không. Chọn \(a=8,b=1\), có ƯCLN bằng 1 nhưng tổng là 9. Nguyên tố cùng nhau chỉ ràng buộc các ước chung của hai số, không tự quyết định tính nguyên tố của tổng.

### Bài 7: Chứng minh tính chất chia hết

Với \(a,b>0\), chứng minh:

\[
a\mid b\quad\Longleftrightarrow\quad\gcd(a,b)=a.
\]

**Hướng dẫn:** Chiều thuận dùng việc \(a\) đã là ước chung và mọi ước chung chia hết được \(a\). Chiều ngược dùng trực tiếp tính chất \(\gcd(a,b)\mid b\).

Khi lựa chọn giữa ƯCLN và BCNN, hãy viết trước điều kiện chia hết của đại lượng cần tìm. Nếu đại lượng phải chia hết được tất cả đầu vào, đó là bài toán ước chung; nếu phải được tất cả đầu vào chia hết, đó là bài toán bội chung. Điều kiện tối ưu và các quy ước miền giá trị sau đó xác định phép toán phù hợp.