# Số nguyên tố, hợp số và phân tích thừa số

Các số nguyên dương có thể được xây dựng bằng phép nhân, nhưng không phải mọi số đều tiếp tục tách được thành những thừa số lớn hơn \(1\). Chẳng hạn \(12=3\cdot4=2\cdot2\cdot3\), còn \(2\) và \(3\) không thể tách tiếp theo cách đó. Những “viên gạch” không tách được này là **số nguyên tố**.

Điểm quan trọng không chỉ là khả năng phân tích một số thành các số nguyên tố. Cách phân tích đó còn **duy nhất nếu bỏ qua thứ tự các thừa số**. Nhờ vậy, nhiều câu hỏi về chia hết, ước chung, bội chung hoặc số lượng ước có thể chuyển thành những phép so sánh đơn giản trên số mũ.

Trong khoa học máy tính, các khái niệm này giúp xây dựng thuật toán số học, chứng minh tính đúng đắn của phép chia thử và hiểu vì sao chi phí xử lý một số phải được xét cùng độ dài biểu diễn của nó.

## 1. Nền tảng: ước và bội

Với các số nguyên \(a,b\), ký hiệu:

\[
a\mid b
\]

có nghĩa là tồn tại số nguyên \(k\) sao cho \(b=ak\). Ta nói \(a\) là một ước của \(b\), hoặc \(b\) chia hết cho \(a\).

Với số nguyên dương \(n\), các **ước dương** là những số nguyên dương \(d\) thỏa \(d\mid n\). Ví dụ:

\[
\operatorname{Div}(12)=\{1,2,3,4,6,12\}.
\]

Mọi \(n\geq1\) đều có các ước \(1\) và \(n\); với \(n=1\), hai tên này chỉ cùng một ước.

Trong bài học, “ước” dùng trong các định nghĩa nguyên tố và hợp số được hiểu là ước dương.

## 2. Số nguyên tố và hợp số

### 2.1. Số nguyên tố

Số nguyên dương \(p>1\) là **số nguyên tố** nếu nó có đúng hai ước dương phân biệt: \(1\) và \(p\).

Tương đương, không tồn tại cách viết:

\[
p=ab\quad\text{với }1<a<p,\ 1<b<p.
\]

Các số nguyên tố đầu tiên là:

\[
2,3,5,7,11,13,17,19,23,29,31,\ldots
\]

### 2.2. Hợp số

Số nguyên dương \(n>1\) là **hợp số** nếu nó không phải số nguyên tố. Tương đương, \(n\) có một ước \(d\) với:

\[
1<d<n.
\]

Khi đó \(n=d(n/d)\), trong đó cả hai thừa số đều lớn hơn \(1\).

Ví dụ:

\[
4=2\cdot2,\qquad9=3\cdot3,\qquad
21=3\cdot7,\qquad49=7\cdot7.
\]

Mọi số nguyên lớn hơn \(1\) thuộc đúng một trong hai loại: nguyên tố hoặc hợp số.

### 2.3. Vì sao \(1\) không phải số nguyên tố?

Số \(1\) chỉ có một ước dương, nên không đáp ứng định nghĩa nguyên tố. Nó cũng không là hợp số vì hợp số phải lớn hơn \(1\).

Việc loại \(1\) còn phù hợp với tính duy nhất của phân tích thừa số. Nếu cho phép \(1\) làm thừa số nguyên tố, ta có thể chèn tùy ý các số \(1\):

\[
6=2\cdot3=1\cdot2\cdot3=1\cdot1\cdot2\cdot3=\cdots.
\]

Trong quy ước thông thường, các số âm và \(0\) cũng không được gọi là số nguyên tố hay hợp số. Khi phân tích số nguyên âm khác \(0\), ta tách riêng dấu rồi phân tích giá trị tuyệt đối.

### 2.4. Số chẵn và số lẻ

Số \(2\) là số nguyên tố chẵn duy nhất. Một số chẵn lớn hơn \(2\) có ước \(2\) khác \(1\) và chính nó, nên là hợp số.

Nhưng “lẻ” không có nghĩa là “nguyên tố”: \(9,15,21,25,27\) đều là hợp số lẻ.

## 3. Vì sao chỉ cần tìm ước đến căn bậc hai?

Nếu \(n\) là hợp số, ta có:

\[
n=ab,\qquad1<a\leq b<n.
\]

Từ \(a\leq b\), suy ra:

\[
a^2\leq ab=n,
\]

nên:

\[
a\leq\sqrt n.
\]

Vì thế:

> Mọi hợp số \(n>1\) có một ước \(d\) thỏa \(2\leq d\leq\sqrt n\).

Do đó, nếu không có số nguyên nào trong đoạn này chia hết \(n\), thì \(n\) là số nguyên tố.

### 3.1. Ví dụ kiểm tra \(97\)

Ta có \(\sqrt{97}<10\). Chỉ cần xét các số nguyên tố không vượt quá căn: \(2,3,5,7\).

Số \(97\) không chia hết cho số nào trong các số đó, nên là số nguyên tố. Không cần thử các ước từ \(10\) đến \(96\).

Thử mọi số nguyên từ \(2\) đến \(\lfloor\sqrt n\rfloor\) vẫn đúng; chỉ thử số nguyên tố giúp giảm số phép chia nếu đã có danh sách nguyên tố.

### 3.2. Phải bao gồm điểm bằng căn

Với \(49\), ta có \(\sqrt{49}=7\). Nếu chỉ kiểm tra \(d<\sqrt n\), thuật toán sẽ bỏ sót ước \(7\) và kết luận sai.

Điều kiện vòng lặp đúng là \(d\leq\sqrt n\), hoặc điều kiện số nguyên tương đương được trình bày trong phần cài đặt.

## 4. Phân tích thành thừa số nguyên tố

**Phân tích thừa số nguyên tố** của \(n>1\) là biểu diễn:

\[
n=p_1p_2\cdots p_k,
\]

trong đó mọi \(p_i\) là số nguyên tố. Các thừa số có thể lặp lại.

Ví dụ:

\[
360=36\cdot10
=(2\cdot2\cdot3\cdot3)(2\cdot5)
=2^3\cdot3^2\cdot5.
\]

Gom các thừa số bằng nhau, ta viết dạng chuẩn:

\[
n=p_1^{\alpha_1}p_2^{\alpha_2}\cdots p_r^{\alpha_r},
\]

với:

\[
p_1<p_2<\cdots<p_r,
\qquad\alpha_i\geq1.
\]

Ở đây, \(r\) là số thừa số nguyên tố **phân biệt**, còn \(\alpha_1+\cdots+\alpha_r\) là số thừa số nguyên tố khi tính cả số lần lặp.

Với \(360\), có ba thừa số nguyên tố phân biệt \(2,3,5\), nhưng có sáu thừa số nếu tính cả lần lặp.

### 4.1. Cây phân tích có thể khác nhau

Ta có thể bắt đầu bằng:

```text
360 = 36 × 10
    = (6 × 6) × (2 × 5)
    = (2 × 3) × (2 × 3) × 2 × 5
```

hoặc:

```text
360 = 8 × 45
    = (2 × 2 × 2) × (5 × 9)
    = 2 × 2 × 2 × 5 × 3 × 3
```

Thứ tự tách và hình dạng cây không giống nhau, nhưng các lá nguyên tố trùng nhau nếu tính cả số lần xuất hiện. Đó là điều định lý cơ bản của số học bảo đảm.

## 5. Định lý cơ bản của số học

**Định lý:** Mọi số nguyên \(n>1\) đều có thể phân tích thành tích các số nguyên tố. Phân tích này duy nhất nếu bỏ qua thứ tự các thừa số.

Định lý có hai phần khác nhau:

1. **Tồn tại:** quá trình phân tích luôn có một kết quả gồm toàn số nguyên tố.
2. **Duy nhất:** không có hai bộ thừa số nguyên tố khác nhau cho cùng một số.

Một thuật toán tìm được một phân tích chỉ trực tiếp cho thấy sự tồn tại đối với đầu vào đó. Để biết kết quả là dạng chuẩn duy nhất, cần thêm phần chứng minh duy nhất.

### 5.1. Chứng minh tồn tại bằng quy nạp mạnh

Với \(n=2\), số \(2\) đã nguyên tố.

Giả sử mọi số từ \(2\) đến \(n-1\) đều có phân tích nguyên tố. Xét \(n\):

- Nếu \(n\) nguyên tố, phân tích chỉ gồm chính \(n\).
- Nếu \(n\) hợp số, viết \(n=ab\) với \(1<a<n\), \(1<b<n\). Theo giả thiết quy nạp, cả \(a\) và \(b\) đều phân tích được thành tích nguyên tố. Ghép hai tích cho phân tích của \(n\).

Quy nạp mạnh phù hợp vì các thừa số \(a,b\) có thể là bất kỳ số nhỏ hơn \(n\), không chỉ riêng \(n-1\).

### 5.2. Bổ đề Euclid

Nếu \(p\) là số nguyên tố và:

\[
p\mid ab,
\]

thì:

\[
p\mid a\quad\text{hoặc}\quad p\mid b.
\]

Giả thiết nguyên tố không thể bỏ. Ví dụ \(6\mid2\cdot3\), nhưng \(6\nmid2\) và \(6\nmid3\).

Một cách chứng minh bổ đề dùng đẳng thức Bézout. Nếu \(p\nmid a\), do \(p\) nguyên tố, \(a,p\) không có ước chung dương nào lớn hơn \(1\). Khi đó tồn tại số nguyên \(u,v\) sao cho:

\[
up+va=1.
\]

Nhân với \(b\):

\[
upb+vab=b.
\]

Cả hai hạng ở vế trái đều chia hết cho \(p\), nên \(p\mid b\).

Để thấy vì sao đẳng thức Bézout tồn tại trong trường hợp này, xét số dương nhỏ nhất \(d\) có dạng \(up+va\); tập các số dương như vậy không rỗng vì chứa \(p\). Chia \(p\) cho \(d\), số dư cũng có dạng tổ hợp nguyên của \(p,a\). Nếu số dư dương, nó nhỏ hơn \(d\), trái tính nhỏ nhất; vì vậy \(d\mid p\). Lập luận tương tự cho \(a\) cho \(d\mid a\). Do \(a,p\) không có ước chung lớn hơn \(1\), phải có \(d=1\).

### 5.3. Chứng minh duy nhất

Giả sử:

\[
n=p_1\cdots p_k=q_1\cdots q_m,
\]

với tất cả \(p_i,q_j\) đều nguyên tố.

Vì \(p_1\mid q_1\cdots q_m\), áp dụng bổ đề Euclid nhiều lần cho thấy \(p_1\mid q_j\) với một \(j\). Do \(q_j\) nguyên tố và \(p_1>1\), ta có \(p_1=q_j\).

Đổi chỗ các thừa số để đặt hai thừa số bằng nhau cùng đầu, rồi khử chúng. Tiếp tục tương tự với tích còn lại.

Hai phía phải hết thừa số cùng lúc: nếu một phía còn tích các số lớn hơn \(1\) còn phía kia bằng \(1\), đẳng thức không thể đúng. Vì vậy, hai phân tích có cùng các số nguyên tố với cùng số lần lặp.

## 6. Số \(1\), số âm và số \(0\) trong phân tích

| Giá trị | Cách xử lý |
|---|---|
| \(n>1\) | Có phân tích nguyên tố duy nhất theo định lý |
| \(n=1\) | Dùng tích rỗng, có giá trị quy ước bằng \(1\) |
| \(n<-1\) | Tách dấu \(-1\), rồi phân tích \(|n|\) |
| \(n=-1\) | Chỉ có dấu \(-1\) nhân với tích rỗng |
| \(n=0\) | Không có phân tích thành tích hữu hạn các số nguyên tố |

Ví dụ:

\[
-72=-1\cdot2^3\cdot3^2.
\]

Tích hữu hạn các số nguyên tố luôn dương và khác \(0\), nên không thể bằng \(0\). Việc mọi số nguyên tố đều là ước của \(0\) cũng không tạo ra một phân tích nguyên tố hữu hạn cho \(0\).

## 7. Chia thử để tìm phân tích nguyên tố

Ý tưởng là chia hết số đang xét cho thừa số nhỏ nhất có thể, rồi tiếp tục trên phần còn lại.

Ví dụ với \(756\):

| Thừa số đang thử | Phép chia | Phần còn lại |
|---|---|---:|
| \(2\) | \(756/2\) | 378 |
| \(2\) | \(378/2\) | 189 |
| \(3\) | \(189/3\) | 63 |
| \(3\) | \(63/3\) | 21 |
| \(3\) | \(21/3\) | 7 |

Phần còn lại \(7\) là nguyên tố, nên:

\[
756=2^2\cdot3^3\cdot7.
\]

### 7.1. Vì sao cần chia lặp cùng một thừa số?

Nếu chỉ chia cho \(2\) một lần ở \(756\), ta sẽ bỏ sót một lần xuất hiện của \(2\). Vòng lặp trong phải tiếp tục khi phần còn lại vẫn chia hết cho thừa số đang thử.

Bằng cách đó, số lần chia thành công chính là số mũ của thừa số.

### 7.2. Vì sao số còn lại cuối cùng là nguyên tố?

Giả sử đã loại hết mọi thừa số nhỏ hơn \(d\), còn phần dư \(m>1\), và:

\[
d^2>m.
\]

Nếu \(m\) hợp số, nó phải có một ước nguyên tố không vượt quá \(\sqrt m<d\). Nhưng các thừa số nhỏ hơn \(d\) đã được loại hết, mâu thuẫn.

Vì vậy, \(m\) là nguyên tố và phải được thêm vào kết quả.

Điều kiện dừng có thể dùng căn của **phần còn lại**, không cần giữ căn của số ban đầu. Khi phần còn lại nhỏ đi nhanh, việc này giảm số phép thử.

### 7.3. Vì sao có thể thử cả số lẻ hợp số?

Một thuật toán đơn giản thử \(2\), rồi lần lượt \(3,5,7,9,11,\ldots\). Dù \(9\) là hợp số, việc thử nó không làm kết quả sai.

Nếu một số hợp số \(d\) chia hết phần còn lại, một thừa số nguyên tố của \(d\) cũng chia hết phần còn lại. Thừa số nguyên tố đó nhỏ hơn \(d\) và đã được loại hết trước đó, nên trường hợp này không thể xảy ra. Các số hợp số chỉ tạo phép thử dư thừa, không trở thành thừa số được ghi nhận.

## 8. Cài đặt Java và tránh tràn số

### 8.1. Kiểm tra nguyên tố bằng chia thử

```java
public class PrimeCheck {
    static boolean isPrime(long n) {
        if (n < 2) {
            return false;
        }
        if (n % 2 == 0) {
            return n == 2;
        }

        for (long d = 3; d <= n / d; d += 2) {
            if (n % d == 0) {
                return false;
            }
        }
        return true;
    }

    public static void main(String[] args) {
        System.out.println(isPrime(1));  // false
        System.out.println(isPrime(2));  // true
        System.out.println(isPrime(49)); // false
        System.out.println(isPrime(97)); // true
    }
}
```

Với \(n,d>0\), điều kiện:

\[
d\leq\left\lfloor\frac nd\right\rfloor
\]

tương đương \(d^2\leq n\). Dùng `d <= n / d` tránh tính `d * d`, vốn có thể tràn kiểu số nguyên trước khi phép so sánh được thực hiện.

Điều kiện dùng số nguyên cũng tránh phụ thuộc sai số làm tròn của căn bậc hai dạng dấu phẩy động.

### 8.2. Phân tích thừa số

```java
import java.util.LinkedHashMap;
import java.util.Map;

public class PrimeFactorization {
    static Map<Long, Integer> factorize(long n) {
        if (n < 1) {
            throw new IllegalArgumentException("n must be positive");
        }

        Map<Long, Integer> factors = new LinkedHashMap<>();
        long remaining = n;

        for (long d = 2; d <= remaining / d;
                d = (d == 2 ? 3 : d + 2)) {
            int exponent = 0;
            while (remaining % d == 0) {
                remaining /= d;
                exponent++;
            }
            if (exponent > 0) {
                factors.put(d, exponent);
            }
        }

        if (remaining > 1) {
            factors.put(remaining, 1);
        }
        return factors;
    }

    public static void main(String[] args) {
        System.out.println(factorize(360)); // {2=3, 3=2, 5=1}
        System.out.println(factorize(756)); // {2=2, 3=3, 7=1}
        System.out.println(factorize(97));  // {97=1}
        System.out.println(factorize(1));   // {}
    }
}
```

Hàm chỉ nhận số nguyên dương. Kết quả rỗng ở đầu vào \(1\) biểu diễn tích rỗng, không có nghĩa \(1\) là nguyên tố.

Bất biến chính của vòng lặp là:

\[
\text{đầu vào ban đầu}
=\left(\prod\text{các thừa số đã lấy ra}\right)
\cdot\texttt{remaining}.
\]

Mỗi phép chia thành công lấy ra đúng một thừa số và giảm `remaining`. Khi vòng ngoài dừng, phần còn lại bằng \(1\) hoặc là một số nguyên tố, theo lập luận ở phần trước.

### 8.3. Chi phí và độ dài đầu vào

Trong trường hợp xấu, chẳng hạn đầu vào nguyên tố, chia thử cần \(O(\sqrt n)\) lần kiểm tra chia hết. Đây là số phép toán số học trong mô hình xem mỗi phép chia là một thao tác.

Nhưng nếu \(n\) được biểu diễn bằng \(L\) bit, thì \(n\) có độ lớn xấp xỉ \(2^L\), nên:

\[
\sqrt n\approx2^{L/2}.
\]

Vì vậy, thuật toán không có thời gian đa thức theo số bit đầu vào. Khi phân tích thuật toán số học, phải phân biệt **giá trị của số** với **độ dài biểu diễn số**. Với số nguyên độ dài tùy ý, chi phí một phép chia cũng không còn là hằng số.

## 9. Tìm nhiều số nguyên tố bằng sàng Eratosthenes

Nếu cần các số nguyên tố không vượt quá \(N\), kiểm tra riêng từng số bằng chia thử sẽ lặp lại nhiều công việc. Sàng Eratosthenes đánh dấu các bội của số nguyên tố.

Mã giả, với \(N\geq2\):

```text
isPrime[0 .. N] = true
isPrime[0] = false
isPrime[1] = false

for p from 2 while p * p <= N:
    if isPrime[p]:
        for multiple from p * p to N, step p:
            isPrime[multiple] = false
```

Tại sao bắt đầu từ \(p^2\)? Những bội \(2p,3p,\ldots,(p-1)p\) đã có một thừa số nhỏ hơn \(p\) và đã bị đánh dấu khi xử lý các số nguyên tố nhỏ hơn.

Sau khi xử lý đến \(\sqrt N\), mọi hợp số không vượt quá \(N\) đã bị đánh dấu vì nó có một thừa số nguyên tố không vượt quá căn của nó.

Sàng cơ bản dùng \(O(N)\) bộ nhớ và \(O(N\log\log N)\) thời gian theo mô hình thông thường. Mã giả sử dụng số nguyên toán học; trong cài đặt với kiểu cố định vẫn cần xử lý tràn ở `p * p` và bước tăng chỉ số khi giới hạn lớn.

Sàng và chia thử giải hai nhu cầu khác nhau: sàng tạo thông tin cho cả một đoạn số; chia thử xử lý trực tiếp một đầu vào. Một danh sách nguyên tố từ sàng cũng có thể dùng để thử các ước nguyên tố khi phân tích nhiều số.

## 10. Khai thác dạng phân tích thừa số

Giả sử:

\[
n=\prod_p p^{\alpha_p},
\]

trong đó chỉ có hữu hạn số mũ khác \(0\). Với số nguyên tố không xuất hiện trong phân tích, đặt số mũ bằng \(0\).

### 10.1. Kiểm tra chia hết bằng số mũ

Với:

\[
a=\prod_p p^{\alpha_p},
\qquad b=\prod_p p^{\beta_p},
\]

và \(a,b\) nguyên dương, ta có:

\[
a\mid b\iff\alpha_p\leq\beta_p
\quad\text{với mọi số nguyên tố }p.
\]

Ví dụ \(12=2^2\cdot3\) là ước của \(360=2^3\cdot3^2\cdot5\), vì mọi số mũ của \(12\) không vượt quá số mũ tương ứng của \(360\).

Trong khi đó, \(16=2^4\) không là ước của \(360\), vì cần bốn thừa số \(2\) nhưng \(360\) chỉ có ba.

### 10.2. Ước chung lớn nhất và bội chung nhỏ nhất

Ta có:

\[
\gcd(a,b)=\prod_p p^{\min(\alpha_p,\beta_p)},
\]

\[
\operatorname{lcm}(a,b)
=\prod_p p^{\max(\alpha_p,\beta_p)}.
\]

Với:

\[
360=2^3\cdot3^2\cdot5,
\qquad756=2^2\cdot3^3\cdot7,
\]

suy ra:

\[
\gcd(360,756)=2^2\cdot3^2=36,
\]

\[
\operatorname{lcm}(360,756)
=2^3\cdot3^3\cdot5\cdot7=7560.
\]

Các công thức này giải thích cấu trúc của gcd và lcm. Chúng không có nghĩa rằng phải phân tích nguyên tố trước khi tính gcd; thuật toán Euclid tính gcd trực tiếp mà không cần biết các thừa số.

### 10.3. Đếm số ước dương

Nếu:

\[
n=p_1^{\alpha_1}\cdots p_r^{\alpha_r},
\]

thì mỗi ước dương có dạng:

\[
d=p_1^{e_1}\cdots p_r^{e_r},
\qquad0\leq e_i\leq\alpha_i.
\]

Có \(\alpha_i+1\) lựa chọn cho mỗi số mũ; các lựa chọn độc lập và cho các ước khác nhau nhờ tính duy nhất. Theo quy tắc nhân:

\[
\tau(n)=\prod_{i=1}^r(\alpha_i+1).
\]

Với \(360=2^3\cdot3^2\cdot5\):

\[
\tau(360)=(3+1)(2+1)(1+1)=24.
\]

### 10.4. Nhận biết số chính phương

Một số nguyên dương là chính phương khi và chỉ khi mọi số mũ trong phân tích nguyên tố đều chẵn.

Nếu \(n=m^2\), bình phương làm mọi số mũ của \(m\) tăng gấp đôi, nên chúng chẵn. Ngược lại, nếu tất cả số mũ chẵn, chia đôi từng số mũ cho một số nguyên \(m\) thỏa \(m^2=n\).

Ví dụ \(144=2^4\cdot3^2\) là chính phương, còn \(72=2^3\cdot3^2\) thì không.

## 11. Có vô hạn số nguyên tố

Giả sử chỉ có hữu hạn số nguyên tố:

\[
p_1,p_2,\ldots,p_k.
\]

Xét:

\[
N=p_1p_2\cdots p_k+1.
\]

Vì \(N>1\), nó có ít nhất một ước nguyên tố \(q\). Nhưng khi chia \(N\) cho bất kỳ \(p_i\), số dư là \(1\). Do đó \(q\) không thể là một số nào trong danh sách, mâu thuẫn giả thiết danh sách đã chứa mọi số nguyên tố.

Vậy có vô hạn số nguyên tố.

Cần chú ý: chứng minh không khẳng định \(N\) luôn nguyên tố. Chẳng hạn:

\[
2\cdot3\cdot5\cdot7\cdot11\cdot13+1
=30031=59\cdot509.
\]

Điều cần là \(N\) có một ước nguyên tố nằm ngoài danh sách, không phải chính \(N\) nguyên tố.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| \(1\) là nguyên tố vì chỉ chia hết cho \(1\) và chính nó | Hai ước phải phân biệt; \(1\) chỉ có một ước dương |
| Mọi số lẻ đều nguyên tố | \(9,15,21,25\) là phản ví dụ |
| Chỉ cần thử \(d<\sqrt n\) | Phải cho phép dấu bằng để bắt các số như \(49\) |
| Không chia hết cho \(2,3,5\) thì nguyên tố | \(49\) và \(77\) vẫn là hợp số |
| Một thừa số chỉ cần chia một lần | Phải chia lặp để lấy đủ số mũ |
| Tính duy nhất cấm đổi thứ tự hoặc đổi cây phân tích | Định lý chỉ nói các thừa số nguyên tố và số lần lặp là duy nhất |
| Bổ đề Euclid đúng với mọi số chia | Cần giả thiết số chia nguyên tố; \(6\mid2\cdot3\) là phản ví dụ nếu bỏ giả thiết |
| Chia thử có thời gian đa thức vì là \(O(\sqrt n)\) | Cần xét độ dài đầu vào \(L\); \(\sqrt n\) tăng theo cấp số nhân của \(L\) |
| Tích các số nguyên tố cộng \(1\) luôn nguyên tố | Nó chỉ được bảo đảm có ước nguyên tố mới so với các số trong tích |

## 13. Bài tập tự kiểm tra

### Bài 1. Phân loại

Phân loại \(0,1,2,9,17,25\) thành số nguyên tố, hợp số hoặc không thuộc hai loại này.

**Đáp án:** Nguyên tố: \(2,17\). Hợp số: \(9,25\). Số \(0,1\) không thuộc hai loại theo định nghĩa trong bài.

### Bài 2. Phân tích thừa số

Tìm phân tích nguyên tố của \(840\).

**Lời giải:**

\[
840=84\cdot10=(2^2\cdot3\cdot7)(2\cdot5)
=2^3\cdot3\cdot5\cdot7.
\]

### Bài 3. Kiểm tra nguyên tố

Số \(143\) có nguyên tố không?

**Đáp án:** Không. Vì \(\sqrt{143}<12\), chỉ cần xét \(2,3,5,7,11\); tìm được \(143=11\cdot13\).

### Bài 4. Đếm ước

Số \(72\) có bao nhiêu ước dương?

**Đáp án:** \(72=2^3\cdot3^2\), nên có \((3+1)(2+1)=12\) ước dương.

### Bài 5. Chia hết bằng số mũ

Số \(2^4\cdot3\) có là ước của \(2^5\cdot3^2\cdot7\) không? Số \(2^4\cdot3^3\) thì sao?

**Đáp án:** Số thứ nhất là ước vì \(4\leq5\), \(1\leq2\), và số mũ của \(7\) ở số chia bằng \(0\). Số thứ hai không là ước vì số mũ \(3\) của thừa số nguyên tố \(3\) vượt quá \(2\).

### Bài 6. Tạo số chính phương

Cần nhân \(180\) với số nguyên dương nhỏ nhất nào để được số chính phương?

**Lời giải:**

\[
180=2^2\cdot3^2\cdot5.
\]

Chỉ số mũ của \(5\) là lẻ, nên cần thêm một thừa số \(5\). Số cần tìm là \(5\), và \(180\cdot5=900=30^2\).

### Bài 7. Tìm lỗi trong thuật toán

Một hàm kiểm tra nguyên tố thử \(d=2,3,\ldots\) trong khi `d * d < n`. Nó kết luận `49` nguyên tố. Lỗi nằm ở đâu?

**Đáp án:** Dấu `<` bỏ sót \(d=7\). Cần điều kiện bao gồm dấu bằng. Với kiểu số nguyên cố định và đầu vào dương, dùng `d <= n / d` còn tránh tràn ở tích `d * d`.

## 14. Các mốc cần nắm

Số nguyên tố lớn hơn \(1\) và có đúng hai ước dương; hợp số lớn hơn \(1\) và tách được thành tích hai số nhỏ hơn chính nó, đều lớn hơn \(1\). Mọi số nguyên lớn hơn \(1\) có một phân tích nguyên tố duy nhất nếu bỏ qua thứ tự.

Giới hạn căn bậc hai xuất phát từ việc các ước đi thành cặp. Dạng phân tích theo số mũ biến chia hết thành so sánh từng tọa độ, gcd thành lấy số mũ nhỏ nhất, lcm thành lấy số mũ lớn nhất và đếm ước thành áp dụng quy tắc nhân. Khi đưa các lập luận vào chương trình, cần giữ đúng miền đầu vào, dấu bằng ở điều kiện dừng và giới hạn biểu diễn số nguyên.