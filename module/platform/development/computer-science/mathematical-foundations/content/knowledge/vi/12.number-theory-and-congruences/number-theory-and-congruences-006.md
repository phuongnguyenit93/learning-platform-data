# Nguyên tố cùng nhau và các hệ quả về chia hết

Hai số không cần phải là số nguyên tố để có quan hệ số học đặc biệt với nhau. Chẳng hạn \(8\) và \(15\) đều là hợp số, nhưng chúng không có ước chung dương nào ngoài \(1\). Nhờ đó, nếu tích \(15c\) chia hết cho \(8\), thì toàn bộ những thừa số cần thiết cho \(8\) phải đến từ \(c\).

Quan hệ này được gọi là **nguyên tố cùng nhau**. Nó là điều kiện cho phép khử thừa số trong các lập luận chia hết, gộp các điều kiện chia hết, rút gọn phân số và tìm nghịch đảo trong số học mô-đun.

Bài học tập trung vào định nghĩa, công cụ chứng minh và những giới hạn cần giữ khi áp dụng các hệ quả đó trong toán học và chương trình.

## 1. Định nghĩa nguyên tố cùng nhau

Với hai số nguyên \(a,b\), gọi \(\gcd(a,b)\) là ước chung lớn nhất không âm. Khi ít nhất một số khác \(0\), đó là ước chung dương lớn nhất của \(|a|,|b|\). Ta dùng quy ước:

\[
\gcd(0,0)=0.
\]

Hai số nguyên \(a,b\) được gọi là **nguyên tố cùng nhau** nếu:

\[
\gcd(a,b)=1.
\]

Với hai số nguyên dương, điều này tương đương với việc chúng không có ước chung dương nào lớn hơn \(1\).

Ví dụ:

| Cặp số | Gcd | Nguyên tố cùng nhau? |
|---|---:|---|
| \(8,15\) | 1 | Có |
| \(14,25\) | 1 | Có |
| \(12,18\) | 6 | Không |
| \(7,21\) | 7 | Không |
| \(1,100\) | 1 | Có |
| \(-8,15\) | 1 | Có |

Cụm từ “nguyên tố cùng nhau” mô tả **quan hệ giữa hai số**, khác với tính chất “là số nguyên tố” của một số riêng lẻ.

### 1.1. Không cần cả hai số nguyên tố

Các số \(8=2^3\) và \(15=3\cdot5\) không có thừa số nguyên tố chung, nên nguyên tố cùng nhau dù cả hai là hợp số.

Ngược lại, chỉ một số nguyên tố chưa đủ: \(7\) và \(21\) có gcd bằng \(7\).

Nếu \(p,q\) là hai số nguyên tố **khác nhau**, chúng nguyên tố cùng nhau. Nếu chúng bằng nhau thì gcd bằng chính số nguyên tố đó, không phải \(1\).

### 1.2. Các trường hợp có \(0\) và \(1\)

Ta có:

\[
\gcd(a,1)=1,
\qquad
\gcd(a,0)=|a|.
\]

Vì vậy:

- \(1\) nguyên tố cùng nhau với mọi số nguyên, kể cả \(0\).
- \(0\) nguyên tố cùng nhau với đúng hai số nguyên \(1\) và \(-1\).
- \(0,0\) không nguyên tố cùng nhau theo quy ước đã nêu.

Khi trình bày các công thức liên quan đến phân số hoặc bội chung bên dưới, ta sẽ chỉ rõ điều kiện khác \(0\) hoặc giả sử các số dương để tránh nhập nhằng về dấu.

## 2. Nhìn qua thừa số nguyên tố

Với \(a,b>0\), hai số nguyên tố cùng nhau khi và chỉ khi không có số nguyên tố nào cùng xuất hiện trong cả hai phân tích nguyên tố.

Viết:

\[
a=\prod_p p^{\alpha_p},
\qquad b=\prod_p p^{\beta_p}.
\]

Ta có:

\[
\gcd(a,b)=\prod_p p^{\min(\alpha_p,\beta_p)}.
\]

Gcd bằng \(1\) khi và chỉ khi với mỗi số nguyên tố \(p\), ít nhất một trong hai số mũ \(\alpha_p,\beta_p\) bằng \(0\).

Cách nhìn này giải thích trực giác “không chia sẻ thừa số nguyên tố”. Tuy nhiên, để kiểm tra hai số nguyên tố cùng nhau, không cần thực hiện phân tích nguyên tố: tính gcd trực tiếp thường đơn giản hơn.

## 3. Công cụ trung tâm: đẳng thức Bézout

Với hai số nguyên \(a,b\) không đồng thời bằng \(0\), tồn tại hai số nguyên \(u,v\) sao cho:

\[
ua+vb=\gcd(a,b).
\]

Đặc biệt:

\[
\gcd(a,b)=1
\iff
\exists u,v\in\mathbb Z:\ ua+vb=1.
\]

Đây là một tiêu chuẩn quan trọng: thay vì chỉ nói “không có ước chung lớn”, ta có thể tạo ra \(1\) bằng một tổ hợp tuyến tính nguyên của hai số.

### 3.1. Ví dụ tìm hệ số

Với \(35\) và \(12\):

\[
35=2\cdot12+11,
\]

\[
12=1\cdot11+1.
\]

Thế ngược:

\[
1=12-11=12-(35-2\cdot12)=3\cdot12-35.
\]

Vì vậy:

\[
(-1)\cdot35+3\cdot12=1.
\]

Đây vừa là một chứng cứ cho \(\gcd(35,12)=1\), vừa cung cấp các hệ số dùng được trong chứng minh chia hết.

### 3.2. Vì sao Bézout có cơ sở?

Thuật toán Euclid dùng các phép chia có dư:

\[
r_{i-1}=q_i r_i+r_{i+1},
\qquad0\leq r_{i+1}<r_i.
\]

Mỗi số dư là hiệu của một số trước đó và một bội nguyên của số kế tiếp. Bắt đầu từ \(|a|,|b|\), quy nạp cho thấy mỗi số dư đều là một tổ hợp nguyên của hai số đầu vào; dấu có thể được hấp thụ vào các hệ số để trở lại \(a,b\).

Các cặp liên tiếp có cùng tập ước chung, vì một số là ước chung của \(x,y\) khi và chỉ khi nó là ước chung của \(y,x-qy\). Số dư khác \(0\) cuối cùng là gcd, nên chính gcd cũng là tổ hợp nguyên của \(a,b\). Đó là nội dung của đẳng thức Bézout.

### 3.3. Vì sao tổ hợp bằng \(1\) chứng minh nguyên tố cùng nhau?

Nếu \(d\) là một ước chung dương của \(a,b\), mọi tổ hợp nguyên \(ua+vb\) đều chia hết cho nó. Khi tổ hợp đó bằng \(1\), ta có \(d\mid1\), nên \(d=1\).

Chiều này có thể kiểm tra trực tiếp, không cần chạy lại thuật toán Euclid. Một cặp hệ số Bézout là một chứng cứ ngắn cho tính nguyên tố cùng nhau.

## 4. Khử thừa số trong quan hệ chia hết

### 4.1. Bổ đề khử khi hai số nguyên tố cùng nhau

Nếu:

\[
\gcd(a,b)=1\quad\text{và}\quad a\mid bc,
\]

thì:

\[
a\mid c.
\]

Chứng minh bằng Bézout: chọn \(u,v\) sao cho \(ua+vb=1\). Nhân với \(c\):

\[
c=uac+vbc.
\]

Cả hai hạng ở vế phải đều chia hết cho \(a\): hạng đầu có thừa số \(a\), hạng sau dùng giả thiết \(a\mid bc\). Do đó \(a\mid c\).

Ví dụ:

\[
8\mid15c\quad\Longrightarrow\quad8\mid c,
\]

vì \(\gcd(8,15)=1\).

### 4.2. Không được bỏ điều kiện nguyên tố cùng nhau

Ta có:

\[
6\mid2\cdot3,
\]

nhưng \(6\nmid3\). Ở đây \(\gcd(6,2)=2\), nên không thể khử thừa số \(2\) mà giữ nguyên số chia \(6\).

Tương tự, \(21\mid14\cdot3\) nhưng \(21\nmid3\). Việc một tích chia hết cho một số không có nghĩa một thừa số bất kỳ của tích đã chứa toàn bộ yêu cầu chia hết đó.

### 4.3. Bổ đề Euclid cho số nguyên tố là trường hợp riêng

Nếu \(p\) nguyên tố và \(p\mid ab\), có hai khả năng:

- Nếu \(p\mid a\), kết luận đã đạt.
- Nếu \(p\nmid a\), do \(p\) nguyên tố, \(\gcd(p,a)=1\). Bổ đề khử cho \(p\mid b\).

Suy ra:

\[
p\mid ab\Longrightarrow p\mid a\text{ hoặc }p\mid b.
\]

Điều quan trọng trong phiên bản tổng quát là nguyên tố cùng nhau với thừa số được khử, chứ số chia không bắt buộc phải là nguyên tố.

## 5. Nếu chưa nguyên tố cùng nhau, có thể khử đến mức nào?

Giả sử \(a,b>0\), đặt:

\[
d=\gcd(a,b),
\qquad a=da',\quad b=db'.
\]

Khi đó \(\gcd(a',b')=1\). Thật vậy, nếu \(t>1\) là ước chung của \(a',b'\), thì \(dt\) là ước chung của \(a,b\) lớn hơn \(d\), trái định nghĩa gcd.

Với mọi số nguyên \(c\):

\[
b\mid ac
\iff db'\mid da'c
\iff b'\mid a'c
\iff b'\mid c.
\]

Do đó:

\[
\boxed{b\mid ac\iff\frac{b}{\gcd(a,b)}\mid c.}
\]

Ví dụ:

\[
18\mid12c
\iff\frac{18}{6}\mid c
\iff3\mid c.
\]

Không thể thay kết luận bằng \(18\mid c\): với \(c=3\), tích \(12c=36\) chia hết cho \(18\), trong khi \(c\) không chia hết cho \(18\).

Công thức này chỉ rõ phần yêu cầu chia hết còn lại sau khi thừa số \(a\) đã cung cấp phần chung với \(b\).

## 6. Gộp các điều kiện chia hết

Cho \(a,b>0\), \(\gcd(a,b)=1\). Khi đó:

\[
a\mid n\text{ và }b\mid n
\iff ab\mid n.
\]

Chiều từ phải sang trái hiển nhiên. Để chứng minh chiều còn lại, viết \(n=ak\). Từ \(b\mid n\), ta có \(b\mid ak\). Vì \(\gcd(b,a)=1\), bổ đề khử cho \(b\mid k\). Suy ra \(n\) là bội của \(ab\).

Ví dụ:

\[
4\mid n\text{ và }9\mid n
\iff36\mid n.
\]

### 6.1. Vì sao tích không đúng trong trường hợp chung?

Nếu chỉ biết \(6\mid n\) và \(10\mid n\), không thể kết luận \(60\mid n\): số \(n=30\) thỏa hai giả thiết nhưng không thỏa kết luận.

Điều luôn đúng với \(a,b>0\) là:

\[
a\mid n\text{ và }b\mid n
\iff\operatorname{lcm}(a,b)\mid n.
\]

Ta có:

\[
\operatorname{lcm}(a,b)=\frac{ab}{\gcd(a,b)}.
\]

Với hai số nguyên tố cùng nhau, gcd bằng \(1\), nên lcm đúng bằng tích. Nếu không, phép nhân trực tiếp đếm phần thừa số chung hai lần.

## 7. Nhiều số: cùng nhau và đôi một cùng nhau

Với một dãy số nguyên dương \(a_1,\ldots,a_k\), \(k\geq2\), cần phân biệt hai điều kiện:

1. **Nguyên tố cùng nhau xét toàn bộ:** \(\gcd(a_1,\ldots,a_k)=1\).
2. **Đôi một nguyên tố cùng nhau:** \(\gcd(a_i,a_j)=1\) với mọi \(i\ne j\).

Điều kiện đôi một kéo theo gcd toàn bộ bằng \(1\), nhưng chiều ngược lại sai.

### 7.1. Phản ví dụ quan trọng

Xét \(6,10,15\):

\[
\gcd(6,10,15)=1,
\]

nhưng:

\[
\gcd(6,10)=2,\quad
\gcd(6,15)=3,\quad
\gcd(10,15)=5.
\]

Không có thừa số nguyên tố nào xuất hiện trong cả ba số, nhưng mỗi cặp vẫn có thể chia sẻ một thừa số khác nhau.

### 7.2. Gộp nhiều điều kiện bằng tích

Nếu \(a_1,\ldots,a_k\) đôi một nguyên tố cùng nhau và mỗi \(a_i\mid n\), thì:

\[
a_1a_2\cdots a_k\mid n.
\]

Có thể chứng minh bằng quy nạp: tích của những số đã gộp vẫn nguyên tố cùng nhau với số kế tiếp, vì chúng không chia sẻ thừa số nguyên tố.

Điều kiện gcd toàn bộ bằng \(1\) chưa đủ. Cả \(6,10,15\) đều là ước của \(30\), nhưng tích \(900\) không là ước của \(30\).

Khi gặp phát biểu về nhiều mô-đun hoặc nhiều điều kiện chia hết, phải kiểm tra xem giả thiết yêu cầu gcd toàn bộ bằng \(1\) hay yêu cầu nguyên tố cùng nhau theo từng cặp.

## 8. Những phép biến đổi giữ tính nguyên tố cùng nhau

### 8.1. Cộng một bội của số kia

Với mọi số nguyên \(k\):

\[
\gcd(a,b)=\gcd(a,b+ka).
\]

Bởi vì một số là ước chung của \(a,b\) khi và chỉ khi nó là ước chung của \(a,b+ka\). Do đó:

\[
\gcd(a,b)=1
\iff\gcd(a,b+ka)=1.
\]

Đây cũng là nguyên lý đằng sau phép lấy số dư trong thuật toán Euclid.

### 8.2. Hai số nguyên liên tiếp

Ta có:

\[
\gcd(n,n+1)=\gcd(n,1)=1.
\]

Cũng có thể chứng minh trực tiếp: hiệu \((n+1)-n=1\) phải chia hết cho mọi ước chung.

Nhưng ba số liên tiếp không nhất thiết đôi một nguyên tố cùng nhau. Chẳng hạn \(2,3,4\) có hai số \(2,4\) với gcd bằng \(2\).

### 8.3. Tích và lũy thừa

Với các số nguyên dương:

\[
\gcd(a,bc)=1
\iff\gcd(a,b)=1\text{ và }\gcd(a,c)=1.
\]

Một chiều theo việc ước chung của \(a,b\) hoặc \(a,c\) cũng là ước chung của \(a,bc\). Chiều còn lại có thể chứng minh bằng thừa số nguyên tố: nếu một số nguyên tố \(p\) là ước chung của \(a\) và \(bc\), thì \(b\) hoặc \(c\) phải chia hết cho \(p\), trái một trong hai điều kiện.

Suy ra, nếu \(\gcd(a,b)=1\), thì với mọi \(r,s\geq1\):

\[
\gcd(a^r,b^s)=1.
\]

Lũy thừa tăng số lần lặp của các thừa số nguyên tố, không tạo thừa số nguyên tố mới.

## 9. Ứng dụng: rút gọn phân số

Cho phân số \(a/b\), trong đó \(a,b\) nguyên và \(b\ne0\). Đặt:

\[
d=\gcd(a,b)>0.
\]

Chia cả tử và mẫu cho \(d\):

\[
\frac ab=\frac{a/d}{b/d}.
\]

Tử và mẫu mới nguyên tố cùng nhau. Nếu chúng còn một ước chung \(t>1\), thì \(dt\) sẽ là ước chung của tử và mẫu ban đầu lớn hơn gcd.

Ví dụ:

\[
\frac{84}{126}=\frac23,
\qquad\gcd(2,3)=1.
\]

Sau khi rút gọn, có thể đưa dấu âm lên tử để mẫu dương. Với tử bằng \(0\), dạng rút gọn chuẩn là \(0/1\).

### 9.1. Vì sao dạng tối giản với mẫu dương là duy nhất?

Giả sử:

\[
\frac ab=\frac cd,
\qquad b,d>0,
\qquad\gcd(a,b)=\gcd(c,d)=1.
\]

Từ \(ad=bc\), ta có \(b\mid ad\). Vì \(\gcd(a,b)=1\), suy ra \(b\mid d\). Tương tự, \(d\mid b\). Với hai số dương, điều này cho \(b=d\), rồi \(a=c\).

Như vậy, nguyên tố cùng nhau không chỉ giúp làm tử và mẫu nhỏ hơn mà còn tạo một cách biểu diễn chuẩn, hữu ích khi so sánh hoặc lưu các số hữu tỉ trong chương trình.

## 10. Liên hệ với phép khử trong đồng dư

Với mô-đun \(m>1\), ký hiệu:

\[
x\equiv y\pmod m
\]

có nghĩa là \(m\mid(x-y)\).

Nếu:

\[
ax\equiv ay\pmod m,
\]

thì \(m\mid a(x-y)\). Khi \(\gcd(a,m)=1\), bổ đề khử cho:

\[
m\mid x-y,
\]

hay:

\[
x\equiv y\pmod m.
\]

Do đó, chỉ được khử thừa số \(a\) mà giữ nguyên mô-đun khi nó nguyên tố cùng nhau với mô-đun.

### 10.1. Nếu không nguyên tố cùng nhau

Với \(a>0\), đặt \(d=\gcd(a,m)\). Công thức tổng quát cho:

\[
ax\equiv ay\pmod m
\iff x\equiv y\pmod{m/d}.
\]

Ví dụ:

\[
6x\equiv6y\pmod{15}
\iff x\equiv y\pmod5.
\]

Chọn \(x=0,y=5\): hai vế \(6x,6y\) đồng dư mô-đun \(15\), nhưng \(0\) và \(5\) không đồng dư mô-đun \(15\). Khử \(6\) mà vẫn giữ mô-đun \(15\) sẽ cho kết luận sai.

### 10.2. Khi nào có nghịch đảo mô-đun?

Một số nguyên \(a\) có nghịch đảo mô-đun \(m>1\) nếu tồn tại số nguyên \(u\) sao cho:

\[
au\equiv1\pmod m.
\]

Điều này tương đương với \(au+vm=1\) cho một số nguyên \(v\). Theo tiêu chuẩn Bézout:

\[
a\text{ có nghịch đảo mô-đun }m
\iff\gcd(a,m)=1.
\]

Ví dụ, \(3\cdot12-35=1\), nên \(3\) là nghịch đảo của \(12\) mô-đun \(35\). Ngược lại, \(12\) không có nghịch đảo mô-đun \(18\), vì gcd của chúng bằng \(6\).

## 11. Kiểm tra bằng Java: tính gcd thay vì phân tích nguyên tố

Với đầu vào không âm, thuật toán Euclid có thể cài đặt bằng phép chia lấy dư:

```java
public class CoprimeNumbers {
    static long gcd(long a, long b) {
        if (a < 0 || b < 0) {
            throw new IllegalArgumentException(
                "Inputs must be nonnegative"
            );
        }

        while (b != 0) {
            long remainder = a % b;
            a = b;
            b = remainder;
        }
        return a;
    }

    static boolean areCoprime(long a, long b) {
        return gcd(a, b) == 1;
    }

    static boolean arePairwiseCoprime(long[] values) {
        for (long value : values) {
            if (value < 0) {
                throw new IllegalArgumentException(
                    "Inputs must be nonnegative"
                );
            }
        }
        for (int i = 0; i < values.length; i++) {
            for (int j = i + 1; j < values.length; j++) {
                if (gcd(values[i], values[j]) != 1) {
                    return false;
                }
            }
        }
        return true;
    }

    public static void main(String[] args) {
        System.out.println(areCoprime(8, 15));  // true
        System.out.println(areCoprime(12, 18)); // false
        System.out.println(areCoprime(0, 1));   // true

        long[] numbers = {6, 10, 15};
        long common = 0;
        for (long number : numbers) {
            common = gcd(common, number);
        }
        System.out.println(common); // 1
        System.out.println(arePairwiseCoprime(numbers)); // false
    }
}
```

Đoạn mã giả định mảng truyền vào khác `null`. Hàm gcd nhận đầu vào không âm để phạm vi biểu diễn của `long` rõ ràng, kể cả trường hợp `gcd(0, 0) = 0`. Không nên tự thêm `Math.abs` cho mọi giá trị `long` rồi cho rằng luôn nhận được số không âm: giá trị âm nhỏ nhất của kiểu này không có số đối dương biểu diễn được bằng cùng kiểu.

### 11.1. Vì sao vòng lặp dừng?

Khi `b > 0`, số dư thỏa:

\[
0\leq a\bmod b<b.
\]

Sau mỗi bước, giá trị ở biến `b` giảm nghiêm ngặt nếu chưa bằng \(0\). Vì vậy vòng lặp dừng. Bất biến là gcd của cặp hiện tại bằng gcd của cặp ban đầu.

Với hai đầu vào dương, số phép chia của Euclid là \(O(\log\min(a,b))\). Đây là số phép toán số học; với các số nguyên độ dài tùy ý, chi phí từng phép chia còn phụ thuộc số bit.

Kiểm tra đôi một cho \(k\) số cần xét \(k(k-1)/2\) cặp trong trường hợp không dừng sớm. Chỉ tính một gcd chung cho cả mảng không thay thế được bước kiểm tra này.

### 11.2. Khi áp dụng công thức lcm trong chương trình

Công thức toán học là:

\[
\operatorname{lcm}(a,b)=\frac{ab}{\gcd(a,b)}
\quad(a,b>0).
\]

Trong kiểu số nguyên cố định, nên chia trước khi nhân để giảm nguy cơ tràn:

```text
lcm = (a / gcd(a, b)) * b
```

Nhưng cách này vẫn không thể biểu diễn một kết quả vượt giới hạn của kiểu. Nếu cần phát hiện tràn khi dùng `long`, có thể thực hiện phép nhân bằng `Math.multiplyExact`; nếu cần kết quả lớn tùy ý, dùng kiểu số nguyên độ dài tùy ý.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Hai số nguyên tố cùng nhau phải đều nguyên tố | \(8,15\) là hai hợp số nguyên tố cùng nhau |
| Một số nguyên tố thì cùng nhau với mọi số khác | \(7,21\) có gcd bằng \(7\) |
| \(a\mid bc\) luôn suy ra \(a\mid c\) | Cần \(\gcd(a,b)=1\) để khử theo cách này |
| Từ \(a\mid n,b\mid n\) luôn suy ra \(ab\mid n\) | Cần nguyên tố cùng nhau; trong trường hợp chung dùng lcm |
| Gcd của nhiều số bằng \(1\) nghĩa là mọi cặp đều cùng nhau | \(6,10,15\) bác bỏ chiều suy luận này |
| Khử một thừa số trong đồng dư luôn giữ nguyên mô-đun | Cần thừa số nguyên tố cùng nhau với mô-đun; nếu không phải giảm mô-đun phù hợp |
| Phải phân tích nguyên tố để kiểm tra cùng nhau | Tính gcd bằng Euclid là đủ |
| Chia trước rồi nhân sẽ loại bỏ hoàn toàn tràn số | Nó chỉ giảm tích trung gian; kết quả cuối vẫn có thể vượt kiểu |

## 13. Bài tập tự kiểm tra

### Bài 1. Phân loại các cặp

Các cặp \((9,25)\), \((14,21)\), \((1,0)\), \((13,39)\) có nguyên tố cùng nhau không?

**Đáp án:** Có với \((9,25)\) và \((1,0)\). Không với \((14,21)\), có gcd bằng \(7\), và \((13,39)\), có gcd bằng \(13\).

### Bài 2. Dùng Bézout

Biết \(2\cdot17-3\cdot11=1\). Chứng minh \(17,11\) nguyên tố cùng nhau mà không phân tích nguyên tố.

**Lời giải:** Tổ hợp \(2\cdot17-3\cdot11=1\) chia hết cho mọi ước chung dương, nên các ước chung đó chỉ có thể bằng \(1\).

### Bài 3. Khử đúng điều kiện

Từ \(25\mid14n\), có thể kết luận gì về \(n\)?

**Đáp án:** Vì \(\gcd(25,14)=1\), suy ra \(25\mid n\).

### Bài 4. Khử một phần

Tìm điều kiện tương đương đơn giản nhất cho \(24\mid18n\).

**Lời giải:** \(\gcd(24,18)=6\), nên:

\[
24\mid18n\iff4\mid n.
\]

### Bài 5. Gộp điều kiện

Nếu \(8\mid n\), \(9\mid n\), \(5\mid n\), có thể kết luận \(360\mid n\) không?

**Đáp án:** Có. Ba số \(8,9,5\) đôi một nguyên tố cùng nhau và tích của chúng bằng \(360\).

### Bài 6. Phân biệt hai kiểu gcd

Gcd toàn bộ của \(10,21,35\) là bao nhiêu? Chúng có đôi một nguyên tố cùng nhau không?

**Đáp án:** Gcd toàn bộ bằng \(1\), vì \(\gcd(10,21)=1\). Nhưng không đôi một cùng nhau: \(\gcd(10,35)=5\), \(\gcd(21,35)=7\).

### Bài 7. Nghịch đảo mô-đun

Số \(7\) có nghịch đảo mô-đun \(20\) không? Nếu có, tìm một nghịch đảo.

**Đáp án:** Có vì \(\gcd(7,20)=1\). Ta có \(7\cdot3=21\equiv1\pmod{20}\), nên nghịch đảo là \(3\).

### Bài 8. Chứng minh một hệ quả

Cho \(a,b>0\), \(\gcd(a,b)=1\), và \(a\mid b^2\). Chứng minh \(a=1\).

**Lời giải:** Từ \(a\mid b\cdot b\), bổ đề khử cho \(a\mid b\). Vì \(a\) là ước chung dương của chính nó và \(b\), điều kiện gcd bằng \(1\) buộc \(a=1\).

## 14. Các mốc cần nắm

Nguyên tố cùng nhau có nghĩa gcd bằng \(1\), tương đương với việc tồn tại tổ hợp tuyến tính nguyên bằng \(1\). Đẳng thức Bézout là công cụ để chuyển quan hệ này thành những chứng minh chia hết ngắn gọn.

Khi \(\gcd(a,b)=1\), có thể khử \(b\) khỏi \(a\mid bc\), thay hai điều kiện \(a\mid n,b\mid n\) bằng \(ab\mid n\), và tìm nghịch đảo của một thừa số nguyên tố cùng nhau với mô-đun. Với nhiều số, phải phân biệt gcd toàn bộ bằng \(1\) với nguyên tố cùng nhau đôi một. Khi điều kiện cùng nhau không thỏa, gcd chỉ ra chính xác phần cần giữ lại trong số chia hoặc mô-đun.