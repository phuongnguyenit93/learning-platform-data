# Tập hợp, logic mệnh đề và đại số Boolean nhìn chung một cấu trúc

“Học viên thuộc nhóm A và nhóm B”, “hai điều kiện cùng đúng” và “hai bit cùng bằng 1” có cách diễn đạt khác nhau nhưng cùng một quy luật kết hợp. Hợp tập hợp tương ứng với OR, giao tương ứng với AND, còn phần bù tương ứng với NOT khi đã xác định tập nền.

**Đại số Boolean** diễn đạt những quy luật chung đó mà không phụ thuộc vào việc các phần tử là tập hợp, giá trị chân trị hay điều kiện logic. Nhìn thấy cấu trúc chung giúp chuyển một bài toán giữa các cách biểu diễn, dùng lại chứng minh và thiết kế thao tác dữ liệu phù hợp trong chương trình.

Điều quan trọng là giữ rõ các đối tượng đang so sánh: một tập hợp không phải một giá trị chân trị đơn lẻ; một công thức logic cũng không phải chính tập các cách gán làm nó đúng. Chúng liên hệ với nhau qua những ánh xạ bảo toàn phép toán.

## 1. Bảng tương ứng cơ bản

Cho tập nền cố định \(U\), các tập con \(A,B\subseteq U\), và hai điều kiện \(p,q\).

| Ý tưởng | Tập hợp | Logic mệnh đề | Đại số Boolean |
|---|---|---|---|
| Cùng thỏa | \(A\cap B\) | \(p\land q\) | \(a\wedge b\) |
| Thỏa ít nhất một | \(A\cup B\) | \(p\lor q\) | \(a\vee b\) |
| Không thỏa | \(U\setminus A\) | \(\neg p\) | \(\neg a\) |
| Không có trường hợp nào | \(\varnothing\) | Sai | \(0\) |
| Mọi trường hợp | \(U\) | Đúng | \(1\) |

OR ở đây là “hoặc” bao hàm: cho phép cả hai cùng đúng. Vì thế nó tương ứng với hợp tập hợp, không phải hiệu đối xứng.

Ký hiệu phần bù:

\[
A^c=U\setminus A.
\]

Mọi phần bù trong một phép biến đổi phải dùng cùng tập nền. Nếu thay tập nền, phần bù có thể thay đổi dù tập \(A\) giữ nguyên.

## 2. Vì sao giao và AND có cùng hành vi?

Với một phần tử \(u\in U\), mệnh đề:

\[
u\in A\cap B
\]

đúng khi và chỉ khi cả \(u\in A\) và \(u\in B\) đều đúng:

\[
u\in A\cap B
\iff(u\in A)\land(u\in B).
\]

Tương tự:

\[
u\in A\cup B
\iff(u\in A)\lor(u\in B),
\]

\[
u\in A^c\iff\neg(u\in A),
\]

trong đó luôn xét \(u\in U\).

Như vậy, ở mỗi điểm của tập nền, các phép toán tập hợp hoạt động đúng như các phép toán chân trị.

### 2.1. Hàm đặc trưng làm mối liên hệ chính xác

Định nghĩa:

\[
\chi_A:U\to\{0,1\},
\qquad
\chi_A(u)=
\begin{cases}
1,&u\in A,\\
0,&u\notin A.
\end{cases}
\]

Ta có:

\[
\chi_{A\cap B}(u)=\chi_A(u)\land\chi_B(u),
\]

\[
\chi_{A\cup B}(u)=\chi_A(u)\lor\chi_B(u),
\]

\[
\chi_{A^c}(u)=\neg\chi_A(u).
\]

Mỗi tập con có đúng một hàm đặc trưng. Ngược lại, mỗi hàm \(g:U\to\{0,1\}\) xác định tập \(\{u\in U\mid g(u)=1\}\).

Vì vậy, tập lũy thừa \(\mathcal P(U)\) và tập các hàm \(U\to\{0,1\}\), với phép toán thực hiện tại từng điểm, là hai cách biểu diễn tương đương về cấu trúc Boolean.

### 2.2. Vì sao phải xét từng phần tử?

Hai tập bằng nhau khi và chỉ khi chúng có cùng hàm đặc trưng:

\[
A=B
\iff\forall u\in U:\chi_A(u)=\chi_B(u).
\]

Do đó, một đẳng thức chân trị đúng cho mọi giá trị đầu vào có thể được áp dụng tại mọi \(u\) để suy ra đẳng thức tập hợp.

Đây là một phương pháp chứng minh, không chỉ là sự giống nhau về ký hiệu.

## 3. Đại số Boolean trừu tượng

Một đại số Boolean có thể được mô tả bởi:

\[
(B,\vee,\wedge,\neg,0,1),
\]

trong đó \(\vee\) và \(\wedge\) tuân theo các luật của một dàn phân phối có đáy \(0\), đỉnh \(1\), và mỗi phần tử có phần bù.

Những luật chính gồm:

| Luật | Dạng thứ nhất | Dạng đối ngẫu |
|---|---|---|
| Giao hoán | \(a\vee b=b\vee a\) | \(a\wedge b=b\wedge a\) |
| Kết hợp | \((a\vee b)\vee c=a\vee(b\vee c)\) | \((a\wedge b)\wedge c=a\wedge(b\wedge c)\) |
| Hấp thụ | \(a\vee(a\wedge b)=a\) | \(a\wedge(a\vee b)=a\) |
| Phân phối | \(a\wedge(b\vee c)=(a\wedge b)\vee(a\wedge c)\) | \(a\vee(b\wedge c)=(a\vee b)\wedge(a\vee c)\) |
| Trung hòa | \(a\vee0=a\) | \(a\wedge1=a\) |
| Phần bù | \(a\vee\neg a=1\) | \(a\wedge\neg a=0\) |

Từ các luật này suy ra các đẳng thức quen thuộc như:

\[
a\vee a=a,\qquad a\wedge a=a,
\]

\[
\neg\neg a=a,
\]

và hai luật De Morgan.

### 3.1. Hai mô hình khác kích thước nhưng cùng luật

Đại số hai giá trị \(\{0,1\}\) là một ví dụ. Tập lũy thừa \(\mathcal P(U)\) với hợp, giao, phần bù cũng là một ví dụ.

Nếu \(U\) có \(k\) phần tử, \(\mathcal P(U)\) có \(2^k\) phần tử. Nó thường không chỉ có hai phần tử như đại số chân trị cơ bản. Các luật giống nhau không có nghĩa mọi mô hình đều là cùng một tập hoặc có cùng số lượng phần tử.

## 4. Chuyển một luật giữa tập hợp và logic

### 4.1. Luật phân phối

Trong logic:

\[
p\land(q\lor r)
\equiv(p\land q)\lor(p\land r).
\]

Trong tập hợp:

\[
A\cap(B\cup C)
=(A\cap B)\cup(A\cap C).
\]

Chứng minh tập hợp bằng phần tử:

\[
\begin{aligned}
u\in A\cap(B\cup C)
&\iff(u\in A)\land\bigl((u\in B)\lor(u\in C)\bigr)\\
&\iff\bigl((u\in A)\land(u\in B)\bigr)
\lor\bigl((u\in A)\land(u\in C)\bigr)\\
&\iff u\in(A\cap B)\cup(A\cap C).
\end{aligned}
\]

Vì tương đương đúng với mọi \(u\in U\), hai tập bằng nhau.

### 4.2. De Morgan

Logic cho:

\[
\neg(p\lor q)\equiv\neg p\land\neg q.
\]

Tập hợp tương ứng:

\[
(A\cup B)^c=A^c\cap B^c.
\]

Một phần tử không thuộc hợp khi và chỉ khi nó không thuộc tập nào trong hai tập.

Luật còn lại:

\[
(A\cap B)^c=A^c\cup B^c
\]

tương ứng với \(\neg(p\land q)\equiv\neg p\lor\neg q\).

### 4.3. Hấp thụ

\[
p\lor(p\land q)\equiv p
\]

tương ứng với:

\[
A\cup(A\cap B)=A.
\]

Tập \(A\cap B\) đã nằm trong \(A\), nên thêm nó vào hợp không tạo phần tử mới. Cách giải thích bằng bao hàm cũng giúp hiểu vì sao điều kiện logic bổ sung bị dư thừa.

## 5. Từ công thức logic đến tập các mô hình

Một công thức không chỉ đúng hoặc sai một lần; giá trị của nó phụ thuộc cách gán cho các biến.

Xét hữu hạn biến \(p_1,\ldots,p_n\), và tập:

\[
\Omega=\{0,1\}^n,
\]

gồm mọi cách gán giá trị. Với công thức \(\varphi\), định nghĩa tập mô hình:

\[
M(\varphi)=\{v\in\Omega\mid v(\varphi)=1\}.
\]

Mỗi phần tử của \(\Omega\) là một cách gán đầy đủ, không phải một biến mệnh đề riêng lẻ.

Ta có:

\[
M(\varphi\land\psi)=M(\varphi)\cap M(\psi),
\]

\[
M(\varphi\lor\psi)=M(\varphi)\cup M(\psi),
\]

\[
M(\neg\varphi)=\Omega\setminus M(\varphi).
\]

Đồng thời:

\[
M(\text{Đúng})=\Omega,
\qquad M(\text{Sai})=\varnothing.
\]

Đây là một ánh xạ bảo toàn các phép toán Boolean từ công thức sang tập hợp.

### 5.1. Ví dụ với hai biến

Viết \(00,01,10,11\) cho các giá trị của \((p,q)\). Ta có:

\[
\Omega=\{00,01,10,11\},
\]

\[
M(p)=\{10,11\},
\qquad M(q)=\{01,11\}.
\]

Do đó:

\[
M(p\land q)=\{11\},
\]

\[
M(p\lor q)=\{01,10,11\},
\]

\[
M(\neg p)=\{00,01\}.
\]

Hằng đúng là toàn bộ bốn cách gán; hằng sai là tập rỗng.

## 6. Tương đương logic là bằng nhau của tập mô hình

Hai công thức tương đương logic khi chúng cùng đúng, cùng sai ở mọi cách gán:

\[
\varphi\equiv\psi
\iff M(\varphi)=M(\psi).
\]

Ví dụ \(p\) và \(p\land\text{Đúng}\) có cú pháp khác nhau, nhưng cùng tập mô hình.

Nếu xét công thức như các chuỗi ký hiệu, chúng chưa bằng nhau theo nghĩa cú pháp. Muốn có đúng một cấu trúc đại số tương ứng với hành vi chân trị, ta gom các công thức tương đương vào cùng một lớp:

\[
[\varphi]=\{\psi\mid\psi\equiv\varphi\}.
\]

Các phép AND, OR, NOT trên lớp được xác định tốt vì thay công thức bởi công thức tương đương không làm đổi kết quả logic.

Ánh xạ:

\[
[\varphi]\longmapsto M(\varphi)
\]

lúc này đơn ánh: hai lớp khác nhau phải có tập mô hình khác nhau.

### 6.1. Với hữu hạn biến, mọi tập mô hình đều biểu diễn được

Mỗi cách gán \(v\in\Omega\) có thể mô tả bằng một hội của các literal: dùng \(p_i\) nếu \(v(p_i)=1\), dùng \(\neg p_i\) nếu \(v(p_i)=0\).

Hội đó đúng ở đúng một cách gán. Lấy OR các hội ứng với một tập con \(S\subseteq\Omega\) cho công thức có tập mô hình đúng bằng \(S\). Trường hợp rỗng dùng hằng sai.

Do đó, với số biến hữu hạn, các lớp công thức theo tương đương logic tạo đại số Boolean đẳng cấu với:

\[
\mathcal P(\Omega).
\]

Giả thiết hữu hạn có ý nghĩa: lập luận dựng công thức trên dùng một OR hữu hạn các hội. Không nên tự mở rộng kết luận “mọi tập con đều biểu diễn được” sang vô hạn biến với chỉ công thức hữu hạn mà không kiểm tra lại.

### 6.2. Đếm các hàm khác nhau

Có \(2^n\) cách gán cho \(n\) biến, nên có:

\[
2^{2^n}
\]

tập con của \(\Omega\), tương ứng số hàm chân trị khác nhau.

Với hai biến, có bốn cách gán nhưng có \(2^4=16\) hàm Boolean khác nhau. Số cách gán và số lớp công thức tương đương là hai số khác nhau.

## 7. Bao hàm tập hợp và kéo theo logic

Đại số Boolean mang một thứ tự tự nhiên:

\[
a\leq b
\iff a\wedge b=a.
\]

Tương đương:

\[
a\leq b\iff a\vee b=b.
\]

Trong mô hình tập hợp:

\[
A\leq B\iff A\cap B=A\iff A\subseteq B.
\]

Trong mô hình công thức:

\[
[\varphi]\leq[\psi]
\iff M(\varphi)\subseteq M(\psi).
\]

Điều này có nghĩa mọi cách gán làm \(\varphi\) đúng cũng làm \(\psi\) đúng, viết:

\[
\varphi\models\psi.
\]

Đó là quan hệ hệ quả logic.

### 7.1. Kéo theo là một công thức; hệ quả là một quan hệ

Công thức kéo theo:

\[
\varphi\to\psi
\equiv\neg\varphi\lor\psi
\]

có tập mô hình:

\[
M(\varphi\to\psi)
=M(\varphi)^c\cup M(\psi).
\]

Ta có:

\[
\varphi\models\psi
\iff M(\varphi\to\psi)=\Omega.
\]

Tương tự, với tập hợp:

\[
A\subseteq B
\iff A^c\cup B=U.
\]

Vì vậy công thức kéo theo không đồng nhất với một phép kiểm tra bao hàm cụ thể. Nó tạo điều kiện đúng ở từng cách gán; hệ quả logic yêu cầu điều kiện đó đúng ở mọi cách gán.

### 7.2. Tương đương và hai chiều bao hàm

\[
\varphi\equiv\psi
\iff\varphi\models\psi\text{ và }\psi\models\varphi
\]

tương ứng với:

\[
A=B\iff A\subseteq B\text{ và }B\subseteq A.
\]

Đây cũng giải thích vì sao cần gom công thức tương đương thành lớp nếu muốn hệ quả logic trở thành một thứ tự bộ phận: trên các chuỗi công thức khác cú pháp, hai chiều hệ quả chưa làm chúng thành cùng một chuỗi.

## 8. Những phép toán khác trong cùng bảng tương ứng

### 8.1. Hiệu tập hợp

\[
A\setminus B=A\cap B^c
\]

tương ứng với điều kiện:

\[
p\land\neg q.
\]

“Không thuộc \(B\)” phải được kết hợp với việc thuộc \(A\); chỉ lấy \(B^c\) sẽ bao gồm cả những phần tử ngoài \(A\).

### 8.2. XOR và hiệu đối xứng

Hiệu đối xứng:

\[
A\mathbin{\triangle}B
=(A\setminus B)\cup(B\setminus A)
\]

chứa các phần tử thuộc đúng một trong hai tập. Nó tương ứng với XOR:

\[
p\oplus q
\equiv(p\land\neg q)\lor(\neg p\land q).
\]

Một phần tử thuộc cả \(A,B\) nằm trong \(A\cup B\), nhưng không nằm trong \(A\triangle B\). Hợp và hiệu đối xứng chỉ trùng nhau khi \(A,B\) rời nhau.

### 8.3. Điều kiện hai giá trị giống nhau

Công thức \(p\leftrightarrow q\) đúng khi cả hai cùng đúng hoặc cùng sai. Tập tương ứng là:

\[
(A\cap B)\cup(A^c\cap B^c)
=U\setminus(A\triangle B).
\]

Tập này bằng \(U\) khi và chỉ khi \(A=B\). Tương tự, công thức tương đương là hằng đúng khi và chỉ khi hai công thức thành phần tương đương logic.

## 9. Ví dụ thống nhất trên một tập số

Cho:

\[
U=\{1,2,3,4,5,6\},
\]

\[
A=\{2,4,6\}\quad\text{(số chẵn)},
\]

\[
B=\{3,6\}\quad\text{(chia hết cho }3\text{)},
\]

\[
C=\{4,5,6\}\quad\text{(lớn hơn }3\text{)}.
\]

Cần chọn các số chẵn thỏa ít nhất một trong hai điều kiện còn lại:

\[
D=A\cap(B\cup C).
\]

Tính trực tiếp:

\[
B\cup C=\{3,4,5,6\},
\qquad D=\{4,6\}.
\]

Dùng phân phối:

\[
D=(A\cap B)\cup(A\cap C)
=\{6\}\cup\{4,6\}=\{4,6\}.
\]

Đặt các vị từ \(p(u),q(u),r(u)\) tương ứng ba tập. Điều kiện chọn là:

\[
p(u)\land(q(u)\lor r(u)).
\]

| \(u\) | \(u\in A\) | \(u\in B\) | \(u\in C\) | Được chọn? |
|---:|---:|---:|---:|---:|
| 1 | 0 | 0 | 0 | 0 |
| 2 | 1 | 0 | 0 | 0 |
| 3 | 0 | 1 | 0 | 0 |
| 4 | 1 | 0 | 1 | 1 |
| 5 | 0 | 0 | 1 | 0 |
| 6 | 1 | 1 | 1 | 1 |

Bảng này kiểm tra ví dụ cụ thể trên \(U\). Chứng minh đẳng thức phân phối tổng quát vẫn dựa vào mọi kiểu giá trị chân trị hoặc một chuỗi luật Boolean, không chỉ sáu phần tử của ví dụ.

## 10. Minh họa bằng Java

Các phép toán tập hợp dưới đây tạo tập mới, giữ nguyên các tập đầu vào.

```java
import java.util.HashSet;
import java.util.Set;
import java.util.TreeSet;

public class BooleanSetStructure {
    static <T> Set<T> union(Set<T> a, Set<T> b) {
        Set<T> result = new HashSet<>(a);
        result.addAll(b);
        return result;
    }

    static <T> Set<T> intersection(Set<T> a, Set<T> b) {
        Set<T> result = new HashSet<>(a);
        result.retainAll(b);
        return result;
    }

    static <T> Set<T> complement(Set<T> universe, Set<T> a) {
        if (!universe.containsAll(a)) {
            throw new IllegalArgumentException("Set outside universe");
        }
        Set<T> result = new HashSet<>(universe);
        result.removeAll(a);
        return result;
    }

    public static void main(String[] args) {
        Set<Integer> universe = Set.of(1, 2, 3, 4, 5, 6);
        Set<Integer> a = Set.of(2, 4, 6);
        Set<Integer> b = Set.of(3, 6);
        Set<Integer> c = Set.of(4, 5, 6);

        Set<Integer> left = intersection(a, union(b, c));
        Set<Integer> right = union(
            intersection(a, b), intersection(a, c)
        );
        System.out.println(new TreeSet<>(left)); // [4, 6]
        System.out.println(left.equals(right)); // true

        Set<Integer> deMorganLeft = complement(universe, union(a, b));
        Set<Integer> deMorganRight = intersection(
            complement(universe, a), complement(universe, b)
        );
        System.out.println(new TreeSet<>(deMorganLeft)); // [1, 5]
        System.out.println(deMorganLeft.equals(deMorganRight)); // true

        for (int value : universe) {
            boolean selected = a.contains(value)
                && (b.contains(value) || c.contains(value));
            if (selected != left.contains(value)) {
                throw new AssertionError("Representation mismatch");
            }
        }
    }
}
```

Đoạn mã giả định các tập khác `null`. Phép `contains` ở mỗi phần tử đóng vai trò hàm đặc trưng; `&&`, `||`, `!` là các phép toán chân trị tương ứng. Tập nền được truyền rõ cho phép lấy phần bù.

Một phép tính ví dụ không thay thế chứng minh luật tổng quát, nhưng giúp kiểm tra rằng cách biểu diễn cụ thể phù hợp mô hình và không làm thay đổi ngoài ý muốn các tập đầu vào.

## 11. Bitmask là một cách biểu diễn của cùng cấu trúc

Khi \(U=\{u_0,\ldots,u_{k-1}\}\) hữu hạn, dùng bit \(i\) để biểu diễn việc \(u_i\) thuộc tập hay không. Ta có:

\[
A\cup B\longleftrightarrow\text{OR theo bit},
\]

\[
A\cap B\longleftrightarrow\text{AND theo bit},
\]

\[
A\triangle B\longleftrightarrow\text{XOR theo bit}.
\]

Phần bù phải giới hạn trong các bit thuộc tập nền. Với tập nền có sáu phần tử:

```java
int all = 0b111111;
int maskA = 0b101010; // các phần tử 2, 4, 6
int complementA = (~maskA) & all;
// 0b010101: các phần tử 1, 3, 5
```

Chỉ dùng `~maskA` sẽ lật cả các bit cao nằm ngoài sáu vị trí có ý nghĩa. Mặt nạ `all` biểu diễn tập nền \(U\), nên phép AND cuối giữ đúng phần bù tương đối.

Như vậy, mặt nạ giới hạn không phải một chi tiết tách rời toán học: nó hiện thực hóa chính điều kiện “phần bù trong tập nền nào”.

## 12. Tách rõ cú pháp, ngữ nghĩa và biểu diễn

Có ba tầng dễ bị trộn lẫn:

| Tầng | Ví dụ | Khi nào hai đối tượng được coi như nhau? |
|---|---|---|
| Cú pháp | \(p\), \(p\land\text{Đúng}\) | Cùng cách viết hoặc cùng cây cú pháp nếu xét đẳng thức cú pháp |
| Ngữ nghĩa | Hai hàm chân trị của các công thức | Trùng kết quả ở mọi cách gán |
| Biểu diễn tập hợp | Hai tập mô hình | Có đúng cùng các cách gán làm công thức đúng |

Tại một cách gán cụ thể \(v\), phép đánh giá \(\varphi\mapsto v(\varphi)\) bảo toàn AND, OR, NOT và đưa công thức về \(\{0,1\}\). Nhưng nó làm mất nhiều thông tin: \(p\) và \(q\) có thể cùng đúng tại \(v\) mà không tương đương logic.

Muốn chứng minh tương đương, phải xét tất cả cách gán, tức cả hàm chân trị hoặc cả tập mô hình. Một lần chạy chương trình chỉ tương ứng với những giá trị đã được đánh giá trong lần chạy ấy.

Ngoài ra, các luật trong bài dùng logic cổ điển hai giá trị. Nếu một hệ thống còn có giá trị “chưa biết” hoặc cách xử lý đặc biệt, cần kiểm tra lại luật theo ngữ nghĩa đó thay vì tự coi nó là cùng đại số hai giá trị.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Một tập hợp chính là một bit | Một tập tương ứng với cả hàm đặc trưng trên tập nền |
| Hợp tương ứng XOR | Hợp tương ứng OR; hiệu đối xứng mới tương ứng XOR |
| Phần bù không cần tập nền | Phần bù là \(U\setminus A\), phụ thuộc \(U\) |
| Cùng giá trị ở một cách gán là tương đương | Cần cùng giá trị ở mọi cách gán |
| Công thức tương đương phải có cùng cú pháp | Chúng có thể khác cách viết nhưng cùng lớp ngữ nghĩa |
| Hai biến chỉ có bốn hàm Boolean | Có bốn cách gán và mười sáu hàm khác nhau |
| \(\varphi\to\psi\) và \(\varphi\models\psi\) là cùng loại đối tượng | Một bên là công thức, một bên là quan hệ hệ quả logic |
| `~mask` luôn là phần bù tập hợp cần tìm | Cần giới hạn các bit theo tập nền |
| Mọi tập con của không gian gán vô hạn đều có công thức hữu hạn | Kết luận biểu diễn mọi tập con đã chứng minh ở đây dùng hữu hạn biến |

## 14. Bài tập tự kiểm tra

### Bài 1. Chuyển ký hiệu

Viết công thức logic tương ứng với \((A\cup B)\cap C^c\).

**Đáp án:** \((p\lor q)\land\neg r\), với các mệnh đề thành viên tương ứng \(A,B,C\).

### Bài 2. Dùng De Morgan

Biến đổi \(U\setminus(A\cap B)\) theo các phần bù của \(A,B\).

**Đáp án:** \(A^c\cup B^c\).

### Bài 3. Tập mô hình

Với \(\Omega=\{00,01,10,11\}\) cho hai biến \(p,q\), tìm \(M(p\land\neg q)\).

**Đáp án:** \(\{10\}\), vì chỉ cách gán \(p=1,q=0\) làm công thức đúng.

### Bài 4. Bao hàm và hệ quả

Giải thích vì sao \(p\land q\models p\).

**Lời giải:** Mọi cách gán làm cả \(p,q\) đúng đều làm \(p\) đúng. Tương ứng, \(M(p\land q)\subseteq M(p)\), giống \(A\cap B\subseteq A\).

### Bài 5. Số hàm khác nhau

Với ba biến mệnh đề, có bao nhiêu cách gán và bao nhiêu hàm Boolean khác nhau?

**Đáp án:** Có \(2^3=8\) cách gán và \(2^8=256\) hàm Boolean.

### Bài 6. OR và XOR

Cho \(A=\{1,2\}\), \(B=\{2,3\}\). Tìm \(A\cup B\) và \(A\triangle B\).

**Đáp án:** \(A\cup B=\{1,2,3\}\), còn \(A\triangle B=\{1,3\}\). Phần tử \(2\) thuộc cả hai tập nên bị loại khỏi hiệu đối xứng.

### Bài 7. Phụ thuộc tập nền

Với \(A=\{1\}\), phần bù trong \(U_1=\{1,2\}\) và trong \(U_2=\{1,2,3\}\) có giống nhau không?

**Đáp án:** Không. Lần lượt là \(\{2\}\) và \(\{2,3\}\). Tập nền là một phần của phép lấy phần bù.

### Bài 8. Phân biệt một lần đánh giá và tương đương

Ở cách gán \(p=q=1\), hai công thức \(p,q\) cùng đúng. Có thể suy ra \(p\equiv q\) không?

**Đáp án:** Không. Cách gán \(p=1,q=0\) cho kết quả khác nhau, nên chúng không tương đương logic.

## 15. Các mốc cần nắm

Tập hợp, giá trị chân trị và các lớp công thức theo tương đương logic có thể mang cùng các phép toán Boolean. Hàm đặc trưng nối tập hợp với tính toán từng bit; tập mô hình nối công thức với tập các cách gán. Những ánh xạ này bảo toàn AND, OR, NOT và các hằng.

Bao hàm tập hợp tương ứng với hệ quả logic, còn bằng nhau của tập mô hình tương ứng với tương đương logic. Khi sử dụng trong chương trình, cần giữ rõ tập nền, loại phép toán và sự khác nhau giữa một biểu thức cú pháp với hành vi của nó trên toàn bộ đầu vào. Nhờ đó, một định luật được hiểu đúng trong một mô hình có thể được chuyển chính xác sang mô hình khác.