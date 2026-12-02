# Hệ đồng dư và định lý phần dư Trung Hoa

Một đại lượng có thể được quan sát qua nhiều chu kỳ. Chẳng hạn, một ngày thỏa điều kiện thứ nhất theo chu kỳ \(3\) ngày, điều kiện thứ hai theo chu kỳ \(5\) ngày và điều kiện thứ ba theo chu kỳ \(7\) ngày. Muốn biết khi nào cả ba điều kiện xảy ra, ta cần tìm một số nguyên thỏa nhiều đồng dư cùng lúc.

**Định lý phần dư Trung Hoa** cho biết khi các mô-đun đôi một nguyên tố cùng nhau, mọi bộ số dư đều tương ứng với đúng một lớp số dư theo tích các mô-đun. Định lý không chỉ bảo đảm có nghiệm; nó còn cung cấp cách dựng nghiệm và giải thích lượng thông tin mà một bộ số dư giữ lại.

Bài học trình bày hệ đồng dư, chứng minh định lý, cách tính nghiệm và cách mở rộng việc gộp phương trình khi các mô-đun có ước chung.

## 1. Hệ đồng dư mô tả điều gì?

Nhắc lại, với \(m>0\):

\[
x\equiv a\pmod m
\iff m\mid(x-a)
\iff x=a+km\text{ với một }k\in\mathbb Z.
\]

Một hệ đồng dư yêu cầu cùng một số nguyên \(x\) thỏa tất cả các phương trình:

\[
\begin{cases}
x\equiv a_1\pmod{m_1},\\
x\equiv a_2\pmod{m_2},\\
\vdots\\
x\equiv a_r\pmod{m_r}.
\end{cases}
\]

Ta giả sử mọi mô-đun dương. Phương trình mô-đun \(1\) không tạo ràng buộc vì mọi số nguyên đồng dư nhau mô-đun \(1\); có thể bỏ nó khi giải bằng tay.

Một nghiệm không phải một bộ số khác nhau cho từng dòng. Phải có **một giá trị \(x\)** làm đúng đồng thời mọi dòng.

### 1.1. Ví dụ

\[
\begin{cases}
x\equiv2\pmod3,\\
x\equiv3\pmod5,\\
x\equiv2\pmod7.
\end{cases}
\]

Số \(23\) là nghiệm vì:

\[
23=7\cdot3+2=4\cdot5+3=3\cdot7+2.
\]

Số \(128=23+105\) cũng là nghiệm. Điều cần xác định là toàn bộ tập nghiệm, và vì sao chu kỳ chung ở đây là \(105\).

### 1.2. Thử các ứng viên cho thấy cấu trúc

Từ hai dòng đầu, các số không âm đồng dư \(2\) mô-đun \(3\) là:

\[
2,5,8,11,14,17,20,23,\ldots.
\]

Những số trong đó đồng dư \(3\) mô-đun \(5\) bắt đầu bằng \(8,23,38,\ldots\), cách nhau \(15\). Thêm điều kiện mô-đun \(7\) chọn ra một lớp trong dãy này.

Cách thử giúp hình dung, nhưng định lý cho phép tính trực tiếp thay vì duyệt nhiều ứng viên.

## 2. Định lý phần dư Trung Hoa

Cho các số nguyên \(m_1,\ldots,m_r\geq2\) **đôi một nguyên tố cùng nhau**:

\[
\gcd(m_i,m_j)=1\quad\text{với mọi }i\ne j.
\]

Đặt:

\[
M=m_1m_2\cdots m_r.
\]

Khi đó, với mọi số nguyên \(a_1,\ldots,a_r\), hệ:

\[
x\equiv a_i\pmod{m_i}\quad(i=1,\ldots,r)
\]

có nghiệm và nghiệm là **duy nhất theo mô-đun \(M\)**.

Điều này nghĩa là tồn tại đúng một \(x_0\) trong đoạn:

\[
0\leq x_0<M,
\]

và mọi nghiệm nguyên có dạng:

\[
\boxed{x=x_0+kM,\qquad k\in\mathbb Z.}
\]

“Duy nhất theo mô-đun” khác với “duy nhất trong các số nguyên”: có vô hạn nghiệm nguyên, nhưng tất cả nằm trong cùng một lớp mô-đun \(M\).

### 2.1. Giả thiết đôi một là thiết yếu

Điều kiện:

\[
\gcd(m_1,\ldots,m_r)=1
\]

chưa đủ để áp dụng phiên bản trên.

Ví dụ \(6,10,15\) có gcd toàn bộ bằng \(1\), nhưng không đôi một nguyên tố cùng nhau. Hệ có cả ba số dư bằng \(0\) có nghiệm là các bội của \(30\), không chỉ một lớp theo tích \(6\cdot10\cdot15=900\).

Các mô-đun có ước chung vẫn có thể tạo hệ có nghiệm, nhưng phải kiểm tra tính tương thích và dùng bội chung nhỏ nhất thay cho tích khi mô tả chu kỳ nghiệm.

## 3. Dựng nghiệm bằng các phần tử chọn lọc

Đặt:

\[
M_i=\frac{M}{m_i}.
\]

Vì các mô-đun đôi một nguyên tố cùng nhau, ta có:

\[
\gcd(M_i,m_i)=1.
\]

Theo Bézout, tồn tại số nguyên \(y_i\) sao cho:

\[
M_i y_i\equiv1\pmod{m_i}.
\]

Nói cách khác, \(y_i\) là nghịch đảo của \(M_i\) mô-đun \(m_i\).

Xét:

\[
E_i=M_i y_i.
\]

Phần tử này có tính chất:

\[
E_i\equiv1\pmod{m_i},
\]

và với \(j\ne i\):

\[
E_i\equiv0\pmod{m_j},
\]

vì \(M_i\) chứa thừa số \(m_j\).

Do đó, \(E_i\) đóng góp đúng ở phương trình thứ \(i\), còn đóng góp bằng \(0\) ở các phương trình khác.

Một nghiệm của hệ là:

\[
\boxed{x=\sum_{i=1}^r a_iM_i y_i.}
\]

Lấy số dư chuẩn của tổng theo \(M\) cho đại diện \(x_0\) trong \([0,M)\).

### 3.1. Chứng minh sự tồn tại

Xét tổng trên theo một mô-đun cố định \(m_j\). Các hạng có \(i\ne j\) đều đồng dư \(0\). Hạng còn lại thỏa:

\[
a_jM_jy_j\equiv a_j\pmod{m_j}.
\]

Vì vậy \(x\equiv a_j\pmod{m_j}\). Lập luận đúng với mọi \(j\), nên tổng là nghiệm của toàn hệ.

### 3.2. Chứng minh tính duy nhất theo mô-đun

Giả sử \(x,z\) đều là nghiệm. Với mọi \(i\):

\[
x\equiv a_i\equiv z\pmod{m_i},
\]

nên \(m_i\mid(x-z)\).

Do các \(m_i\) đôi một nguyên tố cùng nhau, tích của chúng cũng là ước của \(x-z\):

\[
M\mid(x-z).
\]

Suy ra \(x\equiv z\pmod M\).

Hệ quả chia hết được dùng ở đây xuất phát từ bổ đề khử: nếu \(a,b\) nguyên tố cùng nhau và cùng là ước của \(n\), viết \(n=ak\); từ \(b\mid ak\) suy ra \(b\mid k\), nên \(ab\mid n\). Áp dụng lặp cho các mô-đun cho kết quả về tích.

## 4. Ví dụ tính đầy đủ

Giải hệ:

\[
\begin{cases}
x\equiv2\pmod3,\\
x\equiv3\pmod5,\\
x\equiv2\pmod7.
\end{cases}
\]

Các mô-đun \(3,5,7\) đôi một nguyên tố cùng nhau. Ta có:

\[
M=3\cdot5\cdot7=105.
\]

Lập bảng:

| \(i\) | \(m_i\) | \(a_i\) | \(M_i\) | Nghịch đảo \(y_i\) | \(a_iM_i y_i\) |
|---|---:|---:|---:|---:|---:|
| 1 | 3 | 2 | 35 | 2 | 140 |
| 2 | 5 | 3 | 21 | 1 | 63 |
| 3 | 7 | 2 | 15 | 1 | 30 |

Kiểm tra các nghịch đảo:

\[
35\cdot2=70\equiv1\pmod3,
\]

\[
21\cdot1\equiv1\pmod5,
\qquad15\cdot1\equiv1\pmod7.
\]

Tổng dựng được là:

\[
x=140+63+30=233.
\]

Chuẩn hóa theo \(105\):

\[
233=2\cdot105+23.
\]

Vậy:

\[
\boxed{x\equiv23\pmod{105}.}
\]

Toàn bộ nghiệm là \(x=23+105k\), với \(k\in\mathbb Z\).

Sau khi dựng nghiệm, thay lại vào từng dòng là một cách xác minh trực tiếp phép tính; bước này giúp phát hiện nhầm nghịch đảo hoặc cộng sai tổng.

## 5. Gộp lần lượt hai phương trình

Không nhất thiết phải dựng toàn bộ các \(M_i\) ngay từ đầu. Có thể gộp hai phương trình thành một, rồi gộp kết quả với phương trình tiếp theo.

Với:

\[
\begin{cases}
x\equiv a\pmod m,\\
x\equiv b\pmod n,
\end{cases}
\qquad\gcd(m,n)=1,
\]

viết:

\[
x=a+mt.
\]

Thay vào dòng thứ hai:

\[
mt\equiv b-a\pmod n.
\]

Vì \(m\) có nghịch đảo \(m^{-1}\) mô-đun \(n\):

\[
t\equiv(b-a)m^{-1}\pmod n.
\]

Chọn một đại diện \(t_0\), rồi đặt:

\[
x_0=a+mt_0.
\]

Kết quả là một đồng dư mô-đun \(mn\), sau khi chuẩn hóa \(x_0\) nếu cần.

### 5.1. Gộp ví dụ theo hai bước

Trước hết:

\[
x\equiv2\pmod3,\qquad x\equiv3\pmod5.
\]

Viết \(x=2+3t\). Ta có:

\[
3t\equiv1\pmod5.
\]

Nghịch đảo của \(3\) mô-đun \(5\) là \(2\), nên \(t\equiv2\pmod5\). Do đó:

\[
x\equiv8\pmod{15}.
\]

Gộp tiếp với \(x\equiv2\pmod7\), viết \(x=8+15s\):

\[
8+15s\equiv2\pmod7
\iff1+s\equiv2\pmod7.
\]

Suy ra \(s\equiv1\pmod7\), cho:

\[
x\equiv8+15=23\pmod{105}.
\]

Đây là cùng kết quả với công thức tổng. Cách gộp lần lượt thuận tiện khi số phương trình thay đổi hoặc khi cần phát hiện xung đột ngay lúc thêm một ràng buộc.

## 6. Hai mô-đun không nguyên tố cùng nhau

Xét:

\[
\begin{cases}
x\equiv a\pmod m,\\
x\equiv b\pmod n,
\end{cases}
\qquad m,n>0.
\]

Đặt:

\[
g=\gcd(m,n).
\]

Hệ có nghiệm khi và chỉ khi:

\[
\boxed{g\mid(b-a),}
\]

hay tương đương:

\[
a\equiv b\pmod g.
\]

Nếu có nghiệm, nghiệm duy nhất theo mô-đun:

\[
\boxed{\operatorname{lcm}(m,n)=\frac{mn}{g}.}
\]

### 6.1. Vì sao điều kiện tương thích là cần thiết?

Nếu \(x\) là nghiệm, \(g\) là ước của cả \(x-a\) và \(x-b\), vì \(g\mid m,n\). Do đó, nó là ước của hiệu:

\[
(x-a)-(x-b)=b-a.
\]

Nếu hai số dư không trùng nhau mô-đun \(g\), không số \(x\) nào thỏa đồng thời được.

### 6.2. Vì sao điều kiện cũng đủ?

Viết \(x=a+mt\). Cần giải:

\[
mt\equiv b-a\pmod n.
\]

Vì \(g\mid(b-a)\), có thể chia cả quan hệ chia hết tương ứng cho \(g\):

\[
\frac mg t\equiv\frac{b-a}{g}\pmod{n/g}.
\]

Ta có:

\[
\gcd(m/g,n/g)=1.
\]

Nếu \(n/g>1\), lấy nghịch đảo của \(m/g\) mô-đun \(n/g\) để tìm \(t\). Nếu \(n/g=1\), đồng dư theo \(t\) không tạo ràng buộc, có thể chọn \(t=0\).

Các nghiệm theo \(t\) cách nhau \(n/g\), nên các nghiệm theo \(x=a+mt\) cách nhau:

\[
m\cdot\frac ng=\operatorname{lcm}(m,n).
\]

Điều này chứng minh cả sự tồn tại lẫn chu kỳ nghiệm.

### 6.3. Ví dụ có nghiệm

\[
\begin{cases}
x\equiv1\pmod4,\\
x\equiv3\pmod6.
\end{cases}
\]

Ta có \(g=2\), và \(3-1=2\) chia hết cho \(2\). Viết \(x=1+4t\):

\[
4t\equiv2\pmod6
\iff2t\equiv1\pmod3
\iff t\equiv2\pmod3.
\]

Vậy:

\[
x\equiv9\pmod{12}.
\]

Mô-đun kết quả là \(\operatorname{lcm}(4,6)=12\), không phải tích \(24\). Cả \(9\) và \(21\) là nghiệm, và chúng thuộc hai lớp khác nhau mô-đun \(24\).

### 6.4. Ví dụ vô nghiệm

\[
\begin{cases}
x\equiv1\pmod4,\\
x\equiv2\pmod6.
\end{cases}
\]

Hiệu số dư là \(1\), không chia hết cho gcd \(2\). Hệ vô nghiệm. Cũng có thể thấy trực tiếp: dòng thứ nhất ép \(x\) lẻ, còn dòng thứ hai ép \(x\) chẵn.

## 7. Gộp một hệ tổng quát bằng quy nạp

Có thể giữ một trạng thái:

\[
x\equiv r\pmod M,
\]

biểu diễn **chính xác mọi nghiệm** của các phương trình đã xử lý.

Khi thêm \(x\equiv a\pmod m\), thực hiện bước gộp tổng quát ở phần trước:

1. Tính \(g=\gcd(M,m)\).
2. Nếu \(g\nmid(a-r)\), kết luận hệ vô nghiệm.
3. Nếu tương thích, dựng số dư mới và mô-đun mới \(\operatorname{lcm}(M,m)\).
4. Tiếp tục với phương trình kế tiếp.

Bất biến của thuật toán là tập nghiệm của trạng thái luôn bằng giao các tập nghiệm đã đọc. Vì mỗi bước gộp giải chính xác hệ hai đồng dư, quy nạp cho thấy trạng thái cuối giải chính xác toàn bộ hệ.

Trước khi đọc phương trình nào, có thể dùng \(x\equiv0\pmod1\), biểu diễn mọi số nguyên. Đây là trạng thái ban đầu trung hòa, thuận tiện cho cài đặt.

## 8. Cài đặt Java với số nguyên độ dài tùy ý

Tích hoặc lcm của nhiều mô-đun có thể vượt `long`, dù từng mô-đun riêng lẻ còn nhỏ. Đoạn mã dùng `BigInteger` để giữ đúng các phép tính nguyên và xử lý cả các mô-đun không nguyên tố cùng nhau.

```java
import java.math.BigInteger;
import java.util.Optional;

public class ChineseRemainder {
    static class Congruence {
        final BigInteger remainder;
        final BigInteger modulus;

        Congruence(BigInteger remainder, BigInteger modulus) {
            if (modulus.signum() <= 0) {
                throw new IllegalArgumentException(
                    "modulus must be positive"
                );
            }
            this.modulus = modulus;
            this.remainder = remainder.mod(modulus);
        }
    }

    static Congruence of(long remainder, long modulus) {
        return new Congruence(
            BigInteger.valueOf(remainder),
            BigInteger.valueOf(modulus)
        );
    }

    static Optional<Congruence> merge(
            Congruence left, Congruence right) {
        BigInteger a = left.remainder;
        BigInteger m = left.modulus;
        BigInteger b = right.remainder;
        BigInteger n = right.modulus;

        BigInteger g = m.gcd(n);
        BigInteger difference = b.subtract(a);
        if (difference.remainder(g).signum() != 0) {
            return Optional.empty();
        }

        BigInteger reducedM = m.divide(g);
        BigInteger reducedN = n.divide(g);
        BigInteger t;

        if (reducedN.equals(BigInteger.ONE)) {
            t = BigInteger.ZERO;
        } else {
            BigInteger inverse = reducedM.mod(reducedN)
                .modInverse(reducedN);
            t = difference.divide(g)
                .multiply(inverse)
                .mod(reducedN);
        }

        BigInteger combinedModulus = m.multiply(reducedN);
        BigInteger combinedRemainder = a.add(m.multiply(t));
        return Optional.of(new Congruence(
            combinedRemainder, combinedModulus
        ));
    }

    static Optional<Congruence> solve(Congruence... equations) {
        Congruence current = of(0, 1);
        for (Congruence equation : equations) {
            Optional<Congruence> next = merge(current, equation);
            if (!next.isPresent()) {
                return Optional.empty();
            }
            current = next.get();
        }
        return Optional.of(current);
    }

    static void print(Optional<Congruence> result) {
        if (!result.isPresent()) {
            System.out.println("No solution");
            return;
        }
        Congruence answer = result.get();
        System.out.println(
            answer.remainder + " mod " + answer.modulus
        );
    }

    public static void main(String[] args) {
        print(solve(of(2, 3), of(3, 5), of(2, 7)));
        // 23 mod 105

        print(solve(of(1, 4), of(3, 6)));
        // 9 mod 12

        print(solve(of(1, 4), of(2, 6)));
        // No solution
    }
}
```

Các đối tượng và mảng truyền vào được giả định khác `null`. Hàm tạo chuẩn hóa cả số dư âm vào đoạn \([0,m)\). `Optional.empty()` có nghĩa không tồn tại nghiệm chung, khác với số dư bằng \(0\).

Nhánh `reducedN == 1` xử lý trường hợp đồng dư mới đã được bao hàm bởi trạng thái hiện tại sau khi kiểm tra tương thích. Không cần tìm nghịch đảo trong nhánh này.

Thuật toán dùng một bước gộp cho mỗi phương trình. Mỗi bước có phép tính gcd, có thể có nghịch đảo mô-đun, rồi nhân và cộng. Chi phí thực tế phụ thuộc độ dài bit của các mô-đun tích lũy; chỉ đếm số phương trình chưa đủ để mô tả toàn bộ độ phức tạp.

## 9. Bộ số dư biểu diễn một lớp số lớn

Khi các mô-đun đôi một nguyên tố cùng nhau, ánh xạ:

\[
[x]_M\longmapsto
\bigl([x]_{m_1},\ldots,[x]_{m_r}\bigr)
\]

là một song ánh giữa:

\[
\mathbb Z/M\mathbb Z
\quad\text{và}\quad
\mathbb Z/m_1\mathbb Z\times\cdots\times
\mathbb Z/m_r\mathbb Z.
\]

- **Mỗi bộ số dư có một ảnh ngược:** đây là phần tồn tại của định lý.
- **Không có hai lớp mô-đun \(M\) cho cùng bộ số dư:** đây là phần duy nhất.

Có \(m_1\cdots m_r=M\) bộ số dư, đúng bằng số lớp mô-đun \(M\).

Hơn nữa, cộng và nhân tương thích theo từng thành phần: số dư của tổng hoặc tích theo mỗi mô-đun có thể tính riêng rồi ghép lại. Đây là cơ sở của cách biểu diễn số bằng các phần dư.

### 9.1. Muốn khôi phục một số nguyên cụ thể cần thêm giới hạn

Bộ số dư \((2,3,2)\) theo \((3,5,7)\) xác định lớp \([23]_{105}\), không tự phân biệt \(23\) với \(128\) hay \(-82\).

Nếu biết trước \(0\leq x<105\), kết quả duy nhất là \(23\). Nếu biết \(x\) nằm trong một dãy \(105\) số nguyên liên tiếp khác, lớp đó cũng có đúng một đại diện trong dãy ấy.

Một giới hạn ngắn hơn có thể cho nhiều nhất một nghiệm nhưng vẫn có thể không chứa nghiệm nào. Vì vậy, tính duy nhất theo mô-đun không thay thế việc kiểm tra giới hạn của bài toán ứng dụng.

## 10. Ứng dụng: giao nhau của các chu kỳ

Giả sử thời gian \(t\) được tính bằng số ngày nguyên kể từ ngày gốc, và ba sự kiện xảy ra khi:

\[
t\equiv2\pmod3,
\qquad t\equiv3\pmod5,
\qquad t\equiv2\pmod7.
\]

Hệ có nghiệm:

\[
t=23+105k.
\]

Thời điểm không âm đầu tiên là ngày \(23\); các lần trùng tiếp theo cách nhau \(105\) ngày.

Nếu bài toán hỏi lần đầu từ ngày \(100\) trở đi, phải chọn \(k\) nhỏ nhất sao cho:

\[
23+105k\geq100.
\]

Kết quả là \(k=1\), tức ngày \(128\).

Nói chung, nếu đại diện chuẩn là \(r\), chu kỳ là \(M>0\), và cần \(x\geq T\), chọn:

\[
k=\left\lceil\frac{T-r}{M}\right\rceil,
\qquad x=r+kM.
\]

Phải xác định rõ mốc thời gian và quy ước đếm ngày trước khi lập các số dư. Điều kiện “sau mỗi \(m\) ngày” cho biết chu kỳ, nhưng số dư còn phụ thuộc lần xảy ra đầu tiên so với ngày gốc.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Định lý cho một nghiệm nguyên duy nhất | Nó cho một lớp nghiệm duy nhất theo mô-đun tích |
| Gcd toàn bộ bằng \(1\) đủ để dùng tích mô-đun | Phiên bản cơ bản yêu cầu đôi một nguyên tố cùng nhau |
| Không nguyên tố cùng nhau thì luôn vô nghiệm | Có thể có nghiệm nếu các số dư tương thích theo gcd |
| Khi gộp luôn nhân hai mô-đun | Chu kỳ chung trong trường hợp tổng quát là lcm |
| \(M_i\) luôn có nghịch đảo theo \(m_i\) | Điều đó dựa vào giả thiết đôi một nguyên tố cùng nhau |
| Một số dư bằng \(0\) biểu diễn vô nghiệm | \(0\) là số dư hợp lệ; cần trạng thái riêng cho vô nghiệm |
| Bộ số dư xác định chính xác một số nguyên bất kỳ | Nó xác định một lớp; cần thêm khoảng giá trị để chọn một số |
| Có thể bỏ qua tràn vì cuối cùng sẽ lấy số dư | Tích mô-đun và các tích trung gian phải được biểu diễn đúng |
| Nghiệm nhỏ nhất không âm luôn là thời điểm tương lai cần tìm | Có thể phải cộng thêm nhiều chu kỳ để vượt mốc thời gian yêu cầu |

## 12. Bài tập tự kiểm tra

### Bài 1. Hệ hai mô-đun nguyên tố cùng nhau

Giải:

\[
x\equiv1\pmod3,
\qquad x\equiv2\pmod5.
\]

**Lời giải:** Viết \(x=1+3t\), cần \(3t\equiv1\pmod5\), nên \(t\equiv2\pmod5\). Kết quả:

\[
x\equiv7\pmod{15}.
\]

### Bài 2. Kiểm tra điều kiện tương thích

Hệ sau có nghiệm không?

\[
x\equiv2\pmod6,
\qquad x\equiv5\pmod9.
\]

**Đáp án:** Có, vì gcd bằng \(3\) và hiệu \(5-2=3\) chia hết cho \(3\). Viết \(x=2+6t\), suy ra \(2t\equiv1\pmod3\), tức \(t\equiv2\pmod3\). Kết quả \(x\equiv14\pmod{18}\).

### Bài 3. Hệ vô nghiệm

Giải thích vì sao:

\[
x\equiv0\pmod4,
\qquad x\equiv1\pmod6
\]

vô nghiệm.

**Đáp án:** Gcd của \(4,6\) bằng \(2\), nhưng hiệu hai số dư bằng \(1\) không chia hết cho \(2\). Hai dòng cũng ép \(x\) vừa chẵn vừa lẻ.

### Bài 4. Gcd toàn bộ khác đôi một

Các mô-đun \(6,10,15\) có gcd toàn bộ bằng \(1\). Có thể áp dụng trực tiếp định lý cơ bản với mô-đun kết quả \(900\) không?

**Đáp án:** Không. Chúng không đôi một nguyên tố cùng nhau. Cần kiểm tra tương thích khi gộp; nếu hệ có nghiệm, chu kỳ nghiệm là \(\operatorname{lcm}(6,10,15)=30\).

### Bài 5. Chọn nghiệm trong khoảng

Biết \(x\equiv7\pmod{15}\). Tìm nghiệm nhỏ nhất thỏa \(x\geq50\).

**Lời giải:** Cần \(7+15k\geq50\), nên \(k\geq43/15\). Số nguyên nhỏ nhất là \(k=3\), cho \(x=52\).

### Bài 6. Kiểm tra nghiệm dựng sẵn

Một người cho rằng \(x\equiv8\pmod{35}\) giải hệ \(x\equiv3\pmod5\), \(x\equiv1\pmod7\). Kiểm tra kết quả.

**Đáp án:** Đúng. Số \(8\) có số dư \(3\) theo \(5\) và \(1\) theo \(7\). Vì hai mô-đun nguyên tố cùng nhau, mọi nghiệm khác đồng dư \(8\) mô-đun \(35\).

## 13. Các mốc cần nắm

Định lý phần dư Trung Hoa biến một bộ số dư theo các mô-đun đôi một nguyên tố cùng nhau thành đúng một lớp theo tích mô-đun. Chứng minh tồn tại dựa vào nghịch đảo mô-đun để tạo các phần tử chọn lọc; chứng minh duy nhất dựa vào việc tích các số nguyên tố cùng nhau cùng chia hết một hiệu.

Với hai mô-đun bất kỳ, điều kiện có nghiệm là hai số dư đồng dư theo gcd, và chu kỳ nghiệm là lcm. Gộp lần lượt các phương trình tạo một thuật toán tổng quát, đồng thời cung cấp bất biến rõ ràng để chứng minh tính đúng đắn. Khi áp dụng, cần phân biệt lớp nghiệm với một đại diện cụ thể, kiểm tra giới hạn mong muốn và giữ chính xác các phép tính trung gian.