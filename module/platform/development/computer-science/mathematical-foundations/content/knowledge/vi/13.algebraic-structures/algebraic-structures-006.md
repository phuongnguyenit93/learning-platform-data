# Vành, miền nguyên và trường

Phép cộng và phép nhân trên số nguyên có nhiều quy luật quen thuộc: cộng kết hợp, nhân phân phối trên cộng, có số \(0\), có số \(1\), và mỗi số có số đối. Nhưng từ đó chưa thể suy ra rằng mọi phép chia đều thực hiện được. Phương trình \(2x=1\) không có nghiệm nguyên, dù có nghiệm hữu tỉ.

Khi chuyển sang số dư hoặc ma trận, các khác biệt còn rõ hơn: tích hai phần tử khác \(0\) có thể bằng \(0\), hoặc đổi thứ tự hai thừa số làm đổi kết quả. **Vành**, **miền nguyên** và **trường** phân biệt chính xác những mức cấu trúc này.

Nắm được sự phân biệt giúp ta biết khi nào được khử thừa số, khi nào có nghịch đảo và vì sao một thuật toán dựa vào phép chia cần giả thiết mạnh hơn một thuật toán chỉ dùng cộng, trừ, nhân.

## 1. Quy ước và kiến thức nền

Ta xét một tập \(R\) có hai phép toán hai ngôi:

\[
+:R\times R\to R,
\qquad
\cdot:R\times R\to R.
\]

Cả hai phép toán đều đóng: kết quả nằm trong chính \(R\).

Trong bài, **vành** được hiểu là vành có đơn vị nhân \(1\), và ta tập trung vào trường hợp \(1\ne0\). Một số tài liệu cho phép vành không có đơn vị hoặc vành không với \(1=0\); khi đối chiếu định nghĩa cần nhận biết quy ước đó. Miền nguyên và trường trong bài luôn có \(1\ne0\).

Nhắc lại, một nhóm Abel là một tập với phép toán kết hợp, giao hoán, có đơn vị và mỗi phần tử có nghịch đảo. Trong cấu trúc đang xét, phép cộng sẽ tạo một nhóm Abel; nghịch đảo cộng của \(a\) được viết \(-a\).

## 2. Định nghĩa vành

Cấu trúc \((R,+,\cdot)\) là một **vành có đơn vị** nếu thỏa các điều kiện sau.

### 2.1. Phép cộng tạo nhóm Abel

Với mọi \(a,b,c\in R\):

\[
(a+b)+c=a+(b+c),
\qquad a+b=b+a.
\]

Có phần tử \(0\in R\) sao cho:

\[
a+0=0+a=a,
\]

và mỗi \(a\) có số đối \(-a\in R\), với:

\[
a+(-a)=0.
\]

Vì vậy phép trừ luôn có nghĩa trong vành:

\[
a-b=a+(-b).
\]

### 2.2. Phép nhân kết hợp và có đơn vị

Ta có:

\[
(ab)c=a(bc),
\]

và có \(1\in R\) sao cho:

\[
1a=a1=a.
\]

Phép nhân không bắt buộc giao hoán và không bắt buộc mỗi phần tử khác \(0\) có nghịch đảo.

### 2.3. Hai luật phân phối

Phép nhân phải phân phối trên phép cộng theo cả hai phía:

\[
a(b+c)=ab+ac,
\]

\[
(a+b)c=ac+bc.
\]

Chính hai luật này liên kết phép cộng và phép nhân thành một cấu trúc thống nhất. Hai phép toán riêng lẻ có tính kết hợp chưa đủ để tạo vành.

### 2.4. Vành giao hoán

Nếu có thêm:

\[
ab=ba\quad\text{với mọi }a,b\in R,
\]

thì \(R\) là **vành giao hoán**.

Khi viết một đẳng thức trong vành tổng quát, không được đổi thứ tự các thừa số nếu chưa có điều kiện giao hoán.

## 3. Một số quy tắc suy ra từ tiên đề

Các quy tắc sau không cần đưa thêm thành tiên đề.

### 3.1. Nhân với \(0\)

Vì \(0+0=0\):

\[
a0=a(0+0)=a0+a0.
\]

Cộng số đối của \(a0\) vào hai vế, suy ra:

\[
a0=0.
\]

Tương tự, \(0a=0\).

### 3.2. Quy tắc dấu

Ta có:

\[
(-a)b=-(ab),
\qquad a(-b)=-(ab),
\]

và:

\[
(-a)(-b)=ab.
\]

Ví dụ, từ \((a+(-a))b=0\), phân phối cho \(ab+(-a)b=0\), nên \((-a)b\) là số đối của \(ab\).

### 3.3. Đơn vị nhân không phải nghịch đảo của mọi phần tử

Điều kiện có \(1\) chỉ nói rằng \(a1=1a=a\). Muốn chia cho \(a\), cần thêm một phần tử \(b\) sao cho:

\[
ab=ba=1.
\]

Không có điều này trong định nghĩa vành. Đặc biệt, \(0\) không thể có nghịch đảo nhân khi \(1\ne0\), vì \(0b=0\) với mọi \(b\).

## 4. Các ví dụ về vành

### 4.1. Số nguyên

\((\mathbb Z,+,\cdot)\) là vành giao hoán với đơn vị \(1\). Mỗi số có số đối, nhưng chỉ \(1\) và \(-1\) có nghịch đảo nhân là số nguyên.

Chẳng hạn \(2\) không có nghịch đảo trong \(\mathbb Z\), vì \(1/2\notin\mathbb Z\).

### 4.2. Các lớp số dư

Với \(m\geq2\), trên \(\mathbb Z/m\mathbb Z\) định nghĩa:

\[
[a]+[b]=[a+b],
\qquad[a][b]=[ab].
\]

Các phép toán không phụ thuộc đại diện. Chúng tạo một vành giao hoán có đơn vị \([1]\), với \(m\) phần tử.

Trong mô-đun \(6\):

\[
[2][3]=[0],
\]

dù cả hai thừa số khác \([0]\). Ví dụ này cho thấy một quy tắc đúng trên số nguyên có thể không còn đúng trong một vành khác.

### 4.3. Ma trận vuông

Tập các ma trận thực \(n\times n\), với cộng và nhân ma trận, tạo một vành có đơn vị là ma trận đồng nhất \(I_n\).

Với \(n\geq2\), phép nhân nhìn chung không giao hoán. Chẳng hạn:

\[
A=\begin{pmatrix}0&1\\0&0\end{pmatrix},
\qquad
B=\begin{pmatrix}0&0\\1&0\end{pmatrix}.
\]

Khi đó:

\[
AB=\begin{pmatrix}1&0\\0&0\end{pmatrix},
\qquad
BA=\begin{pmatrix}0&0\\0&1\end{pmatrix}.
\]

Hai tích khác nhau, nên vành ma trận này không giao hoán. Hơn nữa, \(A\ne0\) nhưng \(A^2=0\).

### 4.4. Đa thức

Các đa thức hệ số nguyên tạo vành \(\mathbb Z[x]\). Các đa thức hệ số hữu tỉ tạo vành \(\mathbb Q[x]\). Cộng và nhân thực hiện theo các quy tắc đa thức quen thuộc; cả hai vành đều giao hoán.

Phải phân biệt phần tử \(x\) của vành đa thức với một số cụ thể được thay vào biến. Không có đa thức \(g(x)\in\mathbb Q[x]\) thỏa \(xg(x)=1\), nên có hệ số thuộc trường chưa làm toàn bộ vành đa thức trở thành trường.

## 5. Ước của \(0\) và giới hạn của phép khử

Trong một vành giao hoán, một phần tử \(a\ne0\) được gọi là **ước của \(0\)** nếu có \(b\ne0\) sao cho:

\[
ab=0.
\]

Tên này không có nghĩa \(0\) được xem là ước của \(0\) theo định nghĩa trên; cả \(a,b\) đều được yêu cầu khác \(0\).

Trong \(\mathbb Z/6\mathbb Z\), các lớp \([2]\), \([3]\) là ví dụ, vì tích của chúng bằng \([0]\).

### 5.1. Vì sao không luôn khử được thừa số khác \(0\)?

Ta có:

\[
[2][1]=[2]=[2][4]
\quad\text{trong }\mathbb Z/6\mathbb Z,
\]

nhưng \([1]\ne[4]\). Vì vậy, từ \(ab=ac\) và \(a\ne0\), chưa thể kết luận \(b=c\) trong mọi vành.

Phép biến đổi đại số cho:

\[
ab=ac\Longrightarrow a(b-c)=0.
\]

Muốn suy ra \(b-c=0\), cần biết \(a\) không thể nhân với một phần tử khác \(0\) để cho \(0\). Đây là điểm mà khái niệm miền nguyên giải quyết.

## 6. Miền nguyên

Một **miền nguyên** là một vành giao hoán có đơn vị \(1\ne0\), không có ước của \(0\).

Điều kiện không có ước của \(0\) tương đương:

\[
ab=0\Longrightarrow a=0\text{ hoặc }b=0.
\]

### 6.1. Phép khử trong miền nguyên

Nếu \(a\ne0\) và \(ab=ac\), thì:

\[
a(b-c)=0.
\]

Do không có ước của \(0\), suy ra \(b-c=0\), tức \(b=c\).

Vì thế, miền nguyên có luật khử nhân với thừa số khác \(0\). Điều này chưa có nghĩa thừa số đó có nghịch đảo nằm trong miền.

### 6.2. Ví dụ và phản ví dụ

- \(\mathbb Z\) là miền nguyên: tích hai số nguyên khác \(0\) vẫn khác \(0\).
- \(\mathbb Z[x]\) và \(\mathbb Q[x]\) là miền nguyên.
- \(\mathbb Z/6\mathbb Z\) không là miền nguyên vì \([2][3]=[0]\).
- Vành ma trận thực \(2\times2\) không là miền nguyên: nó không giao hoán và còn có các phần tử khác \(0\) với tích bằng \(0\).

Để giải thích ví dụ đa thức, tích hai đa thức khác \(0\) trên một miền nguyên có hệ số cao nhất bằng tích hai hệ số cao nhất, nên khác \(0\). Do đó tích đa thức không thể là đa thức không.

### 6.3. Khử được nhưng chưa chắc chia được

Trong \(\mathbb Z\), từ \(2b=2c\) có thể suy ra \(b=c\). Nhưng không có số nguyên \(u\) thỏa \(2u=1\).

Khả năng khử nói rằng phép nhân với một phần tử khác \(0\) là đơn ánh. Khả năng chia còn cần phương trình \(ax=b\) có nghiệm cho các vế phải phù hợp, đặc biệt khi \(b=1\).

## 7. Phần tử khả nghịch

Trong một vành có đơn vị, phần tử \(a\) là **khả nghịch** nếu có \(b\) trong chính vành sao cho:

\[
ab=ba=1.
\]

Ta viết \(b=a^{-1}\). Phần tử khả nghịch cũng thường được gọi là **đơn vị của vành**; cần phân biệt thuật ngữ này với **phần tử đơn vị nhân** \(1\).

### 7.1. Khả nghịch mạnh hơn chỉ khác \(0\)

Trong \(\mathbb Z\):

\[
\text{các phần tử khả nghịch là }1,-1.
\]

Số \(2\) khác \(0\), không là ước của \(0\), nhưng không khả nghịch. Vì thế ba khái niệm “khác \(0\)”, “không là ước của \(0\)” và “khả nghịch” không thể tùy ý đồng nhất.

Trong một vành giao hoán với \(1\ne0\), phần tử khả nghịch không thể là ước của \(0\): nếu \(ab=0\), nhân với \(a^{-1}\) cho \(b=0\).

### 7.2. Các phần tử khả nghịch tạo nhóm nhân

Tập các phần tử khả nghịch đóng với phép nhân, vì:

\[
(ab)^{-1}=b^{-1}a^{-1}.
\]

Nó chứa \(1\), và nghịch đảo của phần tử khả nghịch vẫn khả nghịch. Do đó tập này tạo thành nhóm với phép nhân. Nếu vành giao hoán, nhóm này là nhóm Abel.

Trong \(\mathbb Z/m\mathbb Z\), lớp \([a]\) khả nghịch khi và chỉ khi:

\[
\gcd(a,m)=1.
\]

Đẳng thức Bézout giải thích chiều tồn tại: \(ua+vm=1\) kéo theo \([u][a]=[1]\).

## 8. Trường

Một **trường** là một vành giao hoán có đơn vị \(1\ne0\), trong đó mọi phần tử khác \(0\) đều khả nghịch.

Tương đương:

- Phép cộng trên toàn bộ tập tạo nhóm Abel.
- Phép nhân trên tập các phần tử khác \(0\) tạo nhóm Abel.
- Phép nhân phân phối trên phép cộng.

Các ví dụ quen thuộc là:

\[
\mathbb Q,\quad\mathbb R,\quad\mathbb C.
\]

Số nguyên \(\mathbb Z\) không là trường vì \(2\) không có nghịch đảo nhân là số nguyên. Vành đa thức \(\mathbb Q[x]\) cũng không là trường vì \(x\) không khả nghịch trong tập đa thức.

### 8.1. Chia trong trường

Với \(a\ne0\), phương trình:

\[
ax=b
\]

có nghiệm duy nhất:

\[
x=a^{-1}b.
\]

Ký hiệu \(b/a\) là cách viết của \(a^{-1}b\). Chia cho \(0\) vẫn không được định nghĩa, vì \(0\) không có nghịch đảo.

### 8.2. Mọi trường đều là miền nguyên

Nếu \(ab=0\) và \(a\ne0\), nhân hai vế với \(a^{-1}\):

\[
b=a^{-1}(ab)=a^{-1}0=0.
\]

Vậy trường không có ước của \(0\), nên là miền nguyên.

Chiều ngược lại sai với các cấu trúc vô hạn: \(\mathbb Z\) là miền nguyên nhưng không là trường.

## 9. Miền nguyên hữu hạn luôn là trường

Cho miền nguyên hữu hạn \(D\), chọn \(a\ne0\). Xét hàm:

\[
L_a:D\to D,\qquad L_a(x)=ax.
\]

Luật khử cho thấy \(L_a\) đơn ánh: nếu \(ax=ay\), thì \(x=y\).

Vì \(D\) hữu hạn và hàm đi từ \(D\) vào chính nó, đơn ánh kéo theo toàn ánh. Do đó tồn tại \(b\in D\) sao cho:

\[
L_a(b)=ab=1.
\]

Phép nhân giao hoán, nên \(ba=1\). Vậy mọi phần tử khác \(0\) đều khả nghịch và \(D\) là trường.

Đây là ví dụ một giả thiết hữu hạn thay đổi hẳn kết luận: trên \(\mathbb Z\), hàm \(x\mapsto2x\) đơn ánh nhưng không toàn ánh, vì các số lẻ không có tiền ảnh.

## 10. Phân loại các vành số dư

Với \(m\geq2\), các điều kiện sau tương đương:

\[
\boxed{
\mathbb Z/m\mathbb Z\text{ là trường}
\iff\mathbb Z/m\mathbb Z\text{ là miền nguyên}
\iff m\text{ là số nguyên tố}.
}
\]

### 10.1. Nếu \(m=p\) nguyên tố

Mỗi đại diện \(a\) với \(1\leq a<p\) có \(\gcd(a,p)=1\). Vì vậy mỗi lớp khác \([0]\) có nghịch đảo nhân, nên vành là trường.

Ví dụ trong mô-đun \(5\):

\[
[2]^{-1}=[3],
\]

vì \(2\cdot3=6\equiv1\pmod5\).

### 10.2. Nếu \(m\) hợp số

Viết \(m=ab\) với \(1<a<m\), \(1<b<m\). Khi đó:

\[
[a]\ne[0],\qquad[b]\ne[0],
\qquad[a][b]=[m]=[0].
\]

Vành có ước của \(0\), nên không là miền nguyên và không là trường.

Ví dụ với \(m=12\), \([3][4]=[0]\).

Phân loại này dành riêng cho cấu trúc các số nguyên mô-đun \(m\). Không được biến nó thành quy tắc nhận diện mọi trường chỉ từ tên phép lấy dư hoặc số lượng phần tử của một cấu trúc khác.

## 11. So sánh các mức cấu trúc

Theo quy ước đã nêu, ta có chuỗi bao hàm:

\[
\text{Trường}
\subseteq\text{Miền nguyên}
\subseteq\text{Vành giao hoán}
\subseteq\text{Vành}.
\]

Mỗi khái niệm thêm một điều kiện, nên không thể tùy ý suy ngược.

| Cấu trúc | Nhân giao hoán | Không có ước của \(0\) | Mọi phần tử khác \(0\) có nghịch đảo |
|---|---|---|---|
| Vành | Không bắt buộc | Không bắt buộc | Không bắt buộc |
| Vành giao hoán | Có | Không bắt buộc | Không bắt buộc |
| Miền nguyên | Có | Có | Không bắt buộc |
| Trường | Có | Có | Có |

Các ví dụ phân biệt:

- Ma trận thực \(2\times2\): vành có thể không giao hoán.
- \(\mathbb Z/6\mathbb Z\): vành giao hoán có ước của \(0\).
- \(\mathbb Z\): miền nguyên có phần tử khác \(0\) không khả nghịch.
- \(\mathbb Q\): trường.

## 12. Ý nghĩa khi giải phương trình và thiết kế thuật toán

### 12.1. Một phương trình tuyến tính có thể có hành vi khác nhau

| Miền đang xét | Phương trình | Kết quả |
|---|---|---|
| \(\mathbb Z\) | \(2x=1\) | Không có nghiệm |
| \(\mathbb Q\) | \(2x=1\) | Nghiệm duy nhất \(x=1/2\) |
| \(\mathbb Z/6\mathbb Z\) | \([2]x=[4]\) | Hai nghiệm \([2]\), \([5]\) |
| \(\mathbb Z/5\mathbb Z\) | \([2]x=[4]\) | Nghiệm duy nhất \([2]\) |

Trong miền nguyên, với \(a\ne0\), phương trình \(ax=b\) có nhiều nhất một nghiệm. Trong trường, nó có đúng một nghiệm. Trong vành có ước của \(0\), có thể có nhiều nghiệm ngay khi hệ số khác \(0\).

### 12.2. Khử Gauss cần phép chia nào?

Trên một trường, mỗi phần tử trụ khác \(0\) đều có nghịch đảo, nên có thể chuẩn hóa hàng bằng cách nhân với nghịch đảo đó.

Trên một vành tổng quát, phần tử trụ khác \(0\) có thể không khả nghịch. Ví dụ \([2]\) mô-đun \(6\) không có nghịch đảo, nên không thể áp dụng nguyên xi bước chia cho phần tử trụ như trên trường.

Điều này không nói rằng không thể giải bài toán trên vành. Nó nói rằng thuật toán và chứng minh phải dùng đúng những phép biến đổi hợp lệ trong cấu trúc đầu vào.

### 12.3. Đa thức hệ số thuộc trường vẫn là một miền lớn hơn

Với \(F\) là trường, vành \(F[x]\) là miền nguyên nhưng không là trường. Có thể chia đa thức có dư vì hệ số đầu khác \(0\) của đa thức chia có nghịch đảo trong \(F\); điều này khác với việc mọi đa thức đều có nghịch đảo nhân trong \(F[x]\).

Ví dụ chia \(x\) cho đa thức hằng \(2\) trên \(\mathbb Q[x]\) cho thương \(x/2\). Nhưng thương đó không thuộc \(\mathbb Z[x]\), nên không thể mặc định cùng phép chia thực hiện được trong vành hệ số nguyên.

## 13. Minh họa Java trên vành số dư

Đoạn mã thao tác trong \(\mathbb Z/m\mathbb Z\), với mô-đun `int` ít nhất bằng `2`. Nó cho phép kiểm tra nghịch đảo riêng lẻ, dù toàn vành có thể không là trường.

```java
import java.math.BigInteger;
import java.util.OptionalInt;

public class ResidueRing {
    private final int modulus;

    public ResidueRing(int modulus) {
        if (modulus < 2) {
            throw new IllegalArgumentException("modulus must be at least 2");
        }
        this.modulus = modulus;
    }

    public int normalize(long value) {
        return (int) Math.floorMod(value, (long) modulus);
    }

    public int add(int a, int b) {
        return normalize((long) normalize(a) + normalize(b));
    }

    public int multiply(int a, int b) {
        return normalize((long) normalize(a) * normalize(b));
    }

    public OptionalInt inverse(int value) {
        BigInteger a = BigInteger.valueOf(normalize(value));
        BigInteger m = BigInteger.valueOf(modulus);
        if (!a.gcd(m).equals(BigInteger.ONE)) {
            return OptionalInt.empty();
        }
        return OptionalInt.of(a.modInverse(m).intValueExact());
    }

    public boolean isField() {
        // Tiêu chuẩn này dành riêng cho Z / modulus Z.
        for (int d = 2; d <= modulus / d; d++) {
            if (modulus % d == 0) {
                return false;
            }
        }
        return true;
    }

    public static void main(String[] args) {
        ResidueRing mod6 = new ResidueRing(6);
        System.out.println(mod6.multiply(2, 3)); // 0
        System.out.println(mod6.inverse(2).isPresent()); // false
        System.out.println(mod6.isField()); // false

        ResidueRing mod7 = new ResidueRing(7);
        System.out.println(mod7.inverse(3).getAsInt()); // 5
        System.out.println(mod7.multiply(3, 5)); // 1
        System.out.println(mod7.isField()); // true
    }
}
```

Số dư được chuẩn hóa trước khi nhân. Mỗi đại diện nhỏ hơn một mô-đun `int` dương, nên tích của hai đại diện nằm trong miền `long`. Nếu đổi giao diện để mô-đun chạy trên toàn bộ miền `long`, cần lập luận tránh tràn khác.

`OptionalInt.empty()` biểu diễn phần tử không khả nghịch, khác với một số dư cụ thể. Hàm `isField` kiểm tra nguyên tố bằng chia thử; tên hàm dựa trên định lý phân loại của chính vành số dư này, không phải một bộ kiểm tra trường cho mọi cấu trúc đại số.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi vành đều có phép nhân giao hoán | Vành ma trận cho phản ví dụ |
| Mọi phần tử khác \(0\) đều khử được trong vành | Ước của \(0\) có thể phá luật khử |
| Khử được nghĩa là có nghịch đảo | \(2\) trong \(\mathbb Z\) khử được nhưng không có nghịch đảo nguyên |
| Miền nguyên chính là trường | Đúng khi miền nguyên hữu hạn; sai nói chung với \(\mathbb Z\) |
| Mọi phần tử của trường đều có nghịch đảo nhân | Phải loại \(0\) |
| \(\mathbb Z/m\mathbb Z\) luôn là trường | Với \(m\geq2\), điều này đúng khi và chỉ khi \(m\) nguyên tố |
| Hệ số thuộc trường thì đa thức cũng tạo trường | \(F[x]\) vẫn thiếu nghịch đảo của các đa thức bậc dương |
| Tính toán được bằng cộng, trừ, nhân thì có thể chia tùy ý | Phải kiểm tra phần tử chia khả nghịch trong chính miền |

## 15. Bài tập tự kiểm tra

### Bài 1. Phân loại số nguyên

\(\mathbb Z\) là vành giao hoán, miền nguyên hay trường?

**Đáp án:** Là vành giao hoán và miền nguyên, nhưng không là trường vì \(2\) không có nghịch đảo nhân trong \(\mathbb Z\).

### Bài 2. Tìm ước của \(0\)

Trong \(\mathbb Z/10\mathbb Z\), tìm hai lớp khác \([0]\) có tích bằng \([0]\).

**Đáp án:** \([2]\) và \([5]\), vì \(2\cdot5=10\equiv0\pmod{10}\).

### Bài 3. Khả nghịch theo mô-đun

Lớp \([5]_{12}\) có nghịch đảo không? Lớp \([8]_{12}\) thì sao?

**Đáp án:** \([5]\) có và tự nghịch đảo vì \(25\equiv1\pmod{12}\). Lớp \([8]\) không có vì \(\gcd(8,12)=4\ne1\).

### Bài 4. Trường số dư

Những cấu trúc nào trong \(\mathbb Z/7\mathbb Z\), \(\mathbb Z/9\mathbb Z\), \(\mathbb Z/11\mathbb Z\) là trường?

**Đáp án:** Mô-đun \(7\) và \(11\) cho trường vì chúng nguyên tố. Mô-đun \(9\) không cho miền nguyên, vì \([3]^2=[0]\).

### Bài 5. Phương trình có nhiều nghiệm

Giải \([3]x=[0]\) trong \(\mathbb Z/6\mathbb Z\).

**Đáp án:** \(x=[0],[2],[4]\). Ba nghiệm này cho thấy hệ số khác \(0\) không bảo đảm tính duy nhất trong vành có ước của \(0\).

### Bài 6. Miền nguyên hữu hạn

Trong chứng minh miền nguyên hữu hạn là trường, chỗ nào sử dụng tính hữu hạn?

**Đáp án:** Từ phép nhân \(x\mapsto ax\) đơn ánh suy ra nó toàn ánh. Nhờ toàn ánh, phần tử \(1\) có tiền ảnh, tạo nghịch đảo cho \(a\ne0\).

### Bài 7. Đa thức và nghịch đảo

Vì sao \(x\) không có nghịch đảo trong \(\mathbb Q[x]\)?

**Đáp án:** Nếu \(g\ne0\), thì \(\deg(xg)=1+\deg g\geq1\), không thể bằng đa thức hằng \(1\) có bậc \(0\). Nếu \(g=0\), tích bằng \(0\), cũng không bằng \(1\).

## 16. Các mốc cần nắm

Vành kết hợp một nhóm Abel theo phép cộng với phép nhân kết hợp có đơn vị và phân phối. Miền nguyên bổ sung tính giao hoán và điều kiện tích bằng \(0\) chỉ khi có thừa số bằng \(0\). Trường bổ sung nghịch đảo nhân cho mọi phần tử khác \(0\).

Những khác biệt này quyết định luật biến đổi nào hợp lệ: miền nguyên cho phép khử thừa số khác \(0\); trường cho phép chia cho mọi phần tử khác \(0\). Với số dư mô-đun \(m\geq2\), trường và miền nguyên xuất hiện đúng khi \(m\) nguyên tố. Khi mô hình hóa hoặc cài đặt thuật toán, việc xác định đúng cấu trúc là một phần của chứng minh tính đúng đắn.