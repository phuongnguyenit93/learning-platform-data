# Tập hợp, logic mệnh đề và đại số Boolean nhìn chung một cấu trúc

Trong chương **Đại số Boolean**, bài học này chỉ ra rằng phép toán trên tập hợp, phép kết nối trong logic mệnh đề và phép toán Boolean đều tuân theo cùng một hệ luật đại số. Hợp, giao và phần bù của tập hợp tương ứng với OR, AND và NOT của mệnh đề; các giá trị rỗng/toàn phần tương ứng với sai/đúng. Nhìn ba miền qua cùng một cấu trúc giúp ta chứng minh đẳng thức bằng một bộ quy tắc thống nhất và nhận ra nền tảng toán học của mạch logic, truy vấn dữ liệu và điều kiện trong chương trình.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Đại số Boolean kết nối trực tiếp các chủ đề này: nó cung cấp ngôn ngữ để mô tả điều kiện, rút gọn biểu thức logic, thiết kế mạch số và suy luận về tập dữ liệu.

Sau bài học, người học có thể:

- Nhận diện các phép toán tương ứng giữa đại số tập hợp, logic mệnh đề và đại số Boolean.
- Phát biểu các tiên đề và luật cơ bản của đại số Boolean.
- Biểu diễn một tập hợp bằng hàm đặc trưng và giải thích vì sao các phép toán tập hợp trở thành phép toán Boolean theo từng phần tử.
- Biểu diễn công thức mệnh đề bằng hàm Boolean trên các phép gán chân trị.
- Giải thích quan hệ giữa tương đương logic và đẳng thức trong đại số Boolean.
- Chuyển đổi và chứng minh đẳng thức trong ba cách biểu diễn.
- Hiểu thứ tự Boolean tương ứng với bao hàm tập hợp và quan hệ kéo theo logic.
- Áp dụng các luật Boolean vào mạch logic, điều kiện chương trình và truy vấn dữ liệu.

## 1. Ba miền biểu diễn, một kiểu cấu trúc

Ta thường gặp ba loại đối tượng:

1. **Tập hợp:** một tập con `A` của tập nền `U`, được thao tác bằng hợp, giao và phần bù.
2. **Mệnh đề:** một phát biểu có giá trị đúng hoặc sai, được kết hợp bằng OR, AND và NOT.
3. **Giá trị Boolean:** phần tử của tập `{0,1}`, được thao tác bằng các phép OR, AND và phép phủ định.

Các đối tượng này có cách diễn giải khác nhau, nhưng cấu trúc phép toán của chúng giống nhau:

| Đại số tập hợp trên `U` | Logic mệnh đề | Đại số Boolean |
|---|---|---|
| Hợp `A ∪ B` | `P ∨ Q` (hoặc) | `a ∨ b` |
| Giao `A ∩ B` | `P ∧ Q` (và) | `a ∧ b` |
| Phần bù `U \ A` | `¬P` (không) | `¬a` hoặc `a'` |
| Tập rỗng `∅` | Mệnh đề sai `⊥` | `0` |
| Tập nền `U` | Mệnh đề đúng `⊤` | `1` |
| Bao hàm `A ⊆ B` | Kéo theo ngữ nghĩa `P ⇒ Q` | Thứ tự `a ≤ b` |

Sự tương ứng không chỉ là cách đặt tên. Các phép toán thỏa cùng những luật như giao hoán, kết hợp, phân phối, phần tử đơn vị, phần bù và De Morgan. Vì vậy một chứng minh hợp lệ trong đại số Boolean có thể được diễn giải thành chứng minh tập hợp hoặc chứng minh tương đương logic.

## 2. Đại số Boolean là gì?

Một **đại số Boolean** là cấu trúc:

\[
(B,\vee,\wedge,\neg,0,1),
\]

trong đó `B` là tập phần tử, `∨` và `∧` là hai phép toán hai ngôi, `¬` là phép toán một ngôi, còn `0` và `1` là hai phần tử đặc biệt. Các phép toán thỏa các luật cơ bản sau với mọi `a,b,c∈B`.

**Giao hoán:**

\[
a\vee b=b\vee a,\qquad a\wedge b=b\wedge a.
\]

**Kết hợp:**

\[
(a\vee b)\vee c=a\vee(b\vee c),
\]

\[
(a\wedge b)\wedge c=a\wedge(b\wedge c).
\]

**Phân phối:**

\[
a\wedge(b\vee c)=(a\wedge b)\vee(a\wedge c),
\]

\[
a\vee(b\wedge c)=(a\vee b)\wedge(a\vee c).
\]

**Phần tử đơn vị:**

\[
a\vee0=a,\qquad a\wedge1=a.
\]

Các đẳng thức biên đối ngẫu cũng đúng:

\[
a\vee1=1,\qquad a\wedge0=0.
\]

**Phần bù:**

\[
a\vee\neg a=1,\qquad a\wedge\neg a=0.
\]

Các luật trên dẫn đến những đẳng thức quen thuộc khác:

**Lũy đẳng:**

\[
a\vee a=a,\qquad a\wedge a=a.
\]

**Hấp thụ:**

\[
a\vee(a\wedge b)=a,
\qquad a\wedge(a\vee b)=a.
\]

**Phần bù của 0 và 1:**

\[
\neg0=1,\qquad\neg1=0.
\]

**Phủ định kép:**

\[
\neg(\neg a)=a.
\]

Một đại số Boolean có thể được định nghĩa tương đương như một dàn phân phối có phần tử nhỏ nhất, phần tử lớn nhất và phần bù cho mỗi phần tử. Trong cách tiếp cận này, `∨` là phép lấy cận trên bé nhất và `∧` là phép lấy cận dưới lớn nhất theo thứ tự của dàn.

## 3. Đại số tập hợp là một đại số Boolean

Cho tập nền `U`. Xét tập lũy thừa:

\[
\mathcal P(U)=\{A\mid A\subseteq U\},
\]

tức tập gồm tất cả tập con của `U`. Trên `P(U)`, định nghĩa:

- `A ∨ B := A ∪ B`.
- `A ∧ B := A ∩ B`.
- `¬A := U \ A`.
- `0 := ∅` và `1 := U`.

Với các định nghĩa này, `(P(U),∪,∩, A ↦ U \ A,∅,U)` là một đại số Boolean.

Chẳng hạn, luật phân phối của giao đối với hợp là:

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C).
\]

Luật phần bù thể hiện qua:

\[
A\cup(U\setminus A)=U,
\]

\[
A\cap(U\setminus A)=\varnothing.
\]

Luật De Morgan cho tập hợp:

\[
U\setminus(A\cup B)
=(U\setminus A)\cap(U\setminus B),
\]

\[
U\setminus(A\cap B)
=(U\setminus A)\cup(U\setminus B).
\]

Các luật này đúng vì một phần tử không thuộc hợp khi và chỉ khi nó không thuộc cả hai tập; một phần tử không thuộc giao khi và chỉ khi nó không thuộc ít nhất một trong hai tập.

### Ví dụ

Cho `U={1,2,3,4,5}`, `A={1,2,4}` và `B={2,3,4}`. Khi đó:

\[
A\cup B=\{1,2,3,4\},
\]

\[
A\cap B=\{2,4\},
\]

\[
U\setminus A=\{3,5\}.
\]

Tập rỗng đóng vai trò `0`, tập nền đóng vai trò `1`; phép hợp giống OR, phép giao giống AND và phần bù giống NOT.

## 4. Hàm đặc trưng: cầu nối từ tập hợp sang Boolean

Cho `A⊆U`. **Hàm đặc trưng** của `A` là hàm:

\[
\chi_A:U\to\{0,1\}
\]

được định nghĩa:

\[
\chi_A(x)=
\begin{cases}
1,&x\in A,\\
0,&x\notin A.
\end{cases}
\]

Mỗi tập con của `U` tương ứng với đúng một hàm đặc trưng; ngược lại, mỗi hàm từ `U` vào `{0,1}` xác định một tập gồm các phần tử được gán giá trị 1. Do đó có một song ánh giữa `P(U)` và tập các hàm `U→{0,1}`.

Các phép toán tập hợp trở thành phép toán Boolean theo từng phần tử:

\[
\chi_{A\cup B}(x)
=\chi_A(x)\vee\chi_B(x),
\]

\[
\chi_{A\cap B}(x)
=\chi_A(x)\wedge\chi_B(x),
\]

\[
\chi_{U\setminus A}(x)
=\neg\chi_A(x).
\]

Vì vậy, phép tương ứng `A ↦ χ_A` bảo toàn các phép toán. Đây là một **đẳng cấu đại số Boolean** giữa đại số tập hợp `P(U)` và đại số các hàm Boolean trên `U`, trong đó các phép toán trên hàm được áp dụng theo từng đầu vào.

### Ví dụ kiểm tra tại một phần tử

Với `x∈U`, mệnh đề `x∈A∪B` đúng khi ít nhất một trong hai mệnh đề `x∈A`, `x∈B` đúng. Bởi vậy:

\[
\chi_{A\cup B}(x)
=\chi_A(x)\vee\chi_B(x).
\]

Nếu `x` thuộc cả `A` và `B`, hai giá trị bên phải là `1∨1=1`. Nếu `x` không thuộc tập nào, kết quả là `0∨0=0`. Các trường hợp còn lại cũng khớp với định nghĩa hợp.

## 5. Logic mệnh đề và các phép toán Boolean

Trong logic mệnh đề cổ điển, mỗi mệnh đề có một trong hai giá trị chân trị:

\[
\mathbb B=\{0,1\},
\]

trong đó `0` biểu thị sai và `1` biểu thị đúng. Các phép kết nối cơ bản được diễn giải như sau:

- `P ∧ Q` đúng khi cả `P` và `Q` đều đúng.
- `P ∨ Q` đúng khi ít nhất một trong `P`, `Q` đúng (OR bao hàm).
- `¬P` đúng khi `P` sai.

Bảng chân trị:

| `P` | `Q` | `P ∧ Q` | `P ∨ Q` | `¬P` |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 1 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 1 | 0 |
| 1 | 1 | 1 | 1 | 0 |

Các phép này chính là AND, OR và NOT trên `{0,1}`. Nếu viết `a∧b` là giá trị nhỏ hơn của hai bit và `a∨b` là giá trị lớn hơn, ta có:

\[
a\wedge b=\min(a,b),\qquad
a\vee b=\max(a,b).
\]

Đại số Boolean hai phần tử là mô hình chân trị của logic mệnh đề cổ điển.

## 6. Công thức mệnh đề như hàm Boolean

Một **phép gán chân trị** cho tập biến mệnh đề `V={p₁,...,pₙ}` là hàm:

\[
v:V\to\{0,1\}.
\]

Mỗi công thức `φ` được đánh giá dưới một phép gán thành giá trị `v(φ)∈{0,1}`. Vì vậy công thức xác định một hàm Boolean:

\[
\widehat\varphi:\{0,1\}^n\to\{0,1\}.
\]

Ví dụ với `φ=(p∧q)∨¬p`, giá trị đầu ra được tính bằng cách áp dụng AND, OR, NOT cho từng phép gán của `p,q`.

| `p` | `q` | `p ∧ q` | `¬p` | `(p ∧ q) ∨ ¬p` |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 1 | 1 |
| 0 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 0 | 0 |
| 1 | 1 | 1 | 0 | 1 |

Hai công thức được gọi là **tương đương logic** nếu chúng có cùng giá trị chân trị với mọi phép gán:

\[
\varphi\equiv\psi
\quad\Longleftrightarrow\quad
\forall v,\;v(\varphi)=v(\psi).
\]

Do đó, khi xem các công thức tương đương logic là cùng một phần tử, các phép AND, OR và NOT tạo thành một đại số Boolean. Phép toán trên lớp tương đương được xác định tốt vì thay một công thức bằng công thức tương đương không làm thay đổi bảng chân trị của kết quả.

Với một tập hữu hạn `n` biến, mỗi hàm Boolean có thể biểu diễn bằng một công thức mệnh đề, chẳng hạn dạng tuyển chuẩn (DNF). Vì vậy đại số các công thức theo tương đương logic tương ứng với đại số các hàm Boolean trên `n` biến.

## 7. Tập các phép gán thỏa mãn: cầu nối giữa logic và tập hợp

Cho `Ω` là tập tất cả phép gán chân trị cho một tập biến mệnh đề cố định. Với công thức `φ`, định nghĩa tập các phép gán làm cho công thức đúng:

\[
Sat(\varphi)=\{v\in\Omega\mid v(\varphi)=1\}.
\]

Ta gọi đây là **tập thỏa mãn** của `φ`. Các phép kết nối logic biến thành phép toán tập hợp:

\[
Sat(\varphi\vee\psi)
=Sat(\varphi)\cup Sat(\psi),
\]

\[
Sat(\varphi\wedge\psi)
=Sat(\varphi)\cap Sat(\psi),
\]

\[
Sat(\neg\varphi)
=\Omega\setminus Sat(\varphi).
\]

Mệnh đề sai có tập thỏa mãn rỗng; mệnh đề đúng có tập thỏa mãn là toàn bộ `Ω`:

\[
Sat(\bot)=\varnothing,\qquad Sat(\top)=\Omega.
\]

Vì thế logic mệnh đề có thể được diễn giải như đại số tập hợp trên không gian các phép gán. Hai công thức tương đương logic khi và chỉ khi tập thỏa mãn của chúng bằng nhau.

**Lưu ý:** với tập biến hữu hạn, mọi tập con của `Ω` đều có thể mô tả bằng một công thức mệnh đề (chẳng hạn lấy OR của các phép gán tương ứng). Với tập biến vô hạn nhưng công thức luôn hữu hạn, không phải mọi tập con của không gian phép gán đều nhất thiết là tập thỏa mãn của một công thức hữu hạn. Tuy vậy, các tập thỏa mãn vẫn đóng dưới hợp, giao và phần bù.

## 8. Tương ứng giữa các luật đại số

Các luật trong ba miền có cùng dạng. Bảng sau đặt chúng cạnh nhau:

| Luật | Tập hợp | Logic | Boolean |
|---|---|---|---|
| Giao hoán | `A∪B=B∪A` | `P∨Q≡Q∨P` | `a∨b=b∨a` |
| Giao hoán | `A∩B=B∩A` | `P∧Q≡Q∧P` | `a∧b=b∧a` |
| Kết hợp | `(A∪B)∪C=A∪(B∪C)` | `(P∨Q)∨R≡P∨(Q∨R)` | `(a∨b)∨c=a∨(b∨c)` |
| Phân phối | `A∩(B∪C)=(A∩B)∪(A∩C)` | `P∧(Q∨R)≡(P∧Q)∨(P∧R)` | `a∧(b∨c)=(a∧b)∨(a∧c)` |
| Phần bù | `A∪Aᶜ=U` | `P∨¬P≡⊤` | `a∨¬a=1` |
| Phần bù | `A∩Aᶜ=∅` | `P∧¬P≡⊥` | `a∧¬a=0` |
| De Morgan | `(A∪B)ᶜ=Aᶜ∩Bᶜ` | `¬(P∨Q)≡¬P∧¬Q` | `¬(a∨b)=¬a∧¬b` |

Để chuyển một chứng minh từ miền này sang miền khác, ta thay các phép toán theo bảng tương ứng và giữ nguyên cấu trúc suy luận. Chẳng hạn, chứng minh luật De Morgan cho tập hợp cũng có thể được hiểu là chứng minh luật De Morgan cho logic mệnh đề.

## 9. Bao hàm tập hợp, kéo theo logic và thứ tự Boolean

Trong đại số tập hợp:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
A\cap B=A.
\]

Trong đại số Boolean tổng quát, định nghĩa thứ tự:

\[
a\le b\quad\Longleftrightarrow\quad a\wedge b=a.
\]

Tương đương, `a≤b` khi `a∨b=b`. Đây là thứ tự bộ phận trên đại số Boolean.

Trong logic mệnh đề, quan hệ kéo theo ngữ nghĩa được định nghĩa:

\[
\varphi\models\psi
\]

nếu mọi phép gán làm `φ` đúng đều làm `ψ` đúng. Theo tập thỏa mãn:

\[
\varphi\models\psi
\quad\Longleftrightarrow\quad
Sat(\varphi)\subseteq Sat(\psi).
\]

Theo đại số Boolean của các lớp công thức:

\[
[\varphi]\le[\psi]
\quad\Longleftrightarrow\quad
[\varphi]\wedge[\psi]=[\varphi].
\]

Điều này tương đương với việc `φ∧ψ` tương đương `φ`, hay `φ⇒ψ` là hằng đúng. Như vậy, bao hàm tập hợp và kéo theo logic đều là biểu hiện của cùng một thứ tự đại số.

### Ví dụ

Gọi `A` là tập người dùng có quyền quản trị và `B` là tập người dùng có quyền truy cập hệ thống. Nếu mọi quản trị viên đều có quyền truy cập, thì `A⊆B`. Trong logic, điều này tương ứng với:

\[
Admin(x)\Rightarrow CanAccess(x)
\]

đúng với mọi người dùng `x`. Trong đại số Boolean, điều kiện tương ứng là:

\[
admin\wedge access=admin.
\]

## 10. Chứng minh đẳng thức bằng luật Boolean

Khi hai biểu thức thuộc cùng một đại số Boolean, có thể chứng minh chúng bằng cách biến đổi một vế thành vế kia theo các luật đã biết.

Ví dụ, chứng minh:

\[
a\vee(a\wedge b)=a.
\]

Đây là luật hấp thụ. Có thể suy ra bằng phân phối và phần tử đơn vị:

\[
\begin{aligned}
a\vee(a\wedge b)
&=(a\wedge1)\vee(a\wedge b)\\
&=a\wedge(1\vee b)\\
&=a\wedge1\\
&=a.
\end{aligned}
\]

Trong tập hợp, đẳng thức tương ứng là:

\[
A\cup(A\cap B)=A.
\]

Trong logic:

\[
P\vee(P\wedge Q)\equiv P.
\]

Một chứng minh duy nhất đã xác lập ba kết quả nhờ cùng luật đại số.

### Dùng bảng chân trị

Với đại số Boolean hai phần tử, có thể kiểm tra một đẳng thức bằng cách lập bảng chân trị cho mọi tổ hợp đầu vào. Ví dụ với luật hấp thụ:

| `a` | `b` | `a ∧ b` | `a ∨ (a ∧ b)` | `a` |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 1 | 0 | 0 | 0 |
| 1 | 0 | 0 | 1 | 1 |
| 1 | 1 | 1 | 1 | 1 |

Hai cột cuối giống nhau trong mọi trường hợp nên đẳng thức đúng trong đại số Boolean hai phần tử. Với một đại số Boolean bất kỳ, bảng chân trị hai phần tử không thay thế chứng minh đại số tổng quát; khi đó cần dùng các tiên đề hoặc một mô hình thích hợp.

## 11. Các phép logic khác được xây dựng từ AND, OR và NOT

Nhiều phép kết nối thường dùng có thể biểu diễn qua ba phép cơ bản:

**Kéo theo:**

\[
P\Rightarrow Q\equiv\neg P\vee Q.
\]

**Tương đương hai chiều:**

\[
P\Leftrightarrow Q
\equiv(P\wedge Q)\vee(\neg P\wedge\neg Q).
\]

**XOR (hoặc loại trừ):**

\[
P\oplus Q
\equiv(P\wedge\neg Q)\vee(\neg P\wedge Q).
\]

Trong đại số tập hợp, các phép tương ứng có thể được định nghĩa bằng hợp, giao và phần bù. Chẳng hạn hiệu tập hợp:

\[
A\setminus B=A\cap B^c.
\]

Phép XOR trên tập hợp (hiệu đối xứng) là:

\[
A\triangle B=(A\setminus B)\cup(B\setminus A).
\]

Trong đại số Boolean, các biểu thức tương ứng được xây từ `∨`, `∧` và `¬`. Điều này cho thấy ba phép toán cơ bản đủ để biểu diễn nhiều phép toán khác.

## 12. Ứng dụng trong mạch logic số

Một mạch logic tổ hợp nhận các bit đầu vào và tạo bit đầu ra theo một hàm Boolean. Các cổng cơ bản tương ứng với các phép toán:

```mermaid
flowchart LR
    A[Đầu vào a] --> AND[AND]
    B[Đầu vào b] --> AND
    AND --> O1[1 khi a và b đều bằng 1]
    C[Đầu vào a] --> OR[OR]
    D[Đầu vào b] --> OR
    OR --> O2[1 khi ít nhất một đầu vào bằng 1]
    E[Đầu vào a] --> NOT[NOT]
    NOT --> O3[Đảo 0 thành 1 và 1 thành 0]
```

Ví dụ hàm Boolean:

\[
F(a,b,c)=(a\wedge b)\vee(\neg a\wedge c).
\]

Biểu thức này chọn `b` khi `a=1`, và chọn `c` khi `a=0`. Nó chính là hàm của một bộ chọn hai ngả (multiplexer) với tín hiệu chọn `a`.

| `a` | `b` | `c` | `a∧b` | `¬a∧c` | `F` |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 0 | 1 | 1 |
| 0 | 1 | 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 | 1 | 1 |
| 1 | 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 1 | 0 | 0 | 0 |
| 1 | 1 | 0 | 1 | 0 | 1 |
| 1 | 1 | 1 | 1 | 0 | 1 |

Đại số Boolean cho phép rút gọn biểu thức để giảm số cổng, độ sâu mạch hoặc chi phí triển khai mà vẫn giữ nguyên hàm đầu vào-đầu ra.

## 13. Ứng dụng trong điều kiện chương trình và truy vấn dữ liệu

Các biểu thức điều kiện trong chương trình thường là biểu thức Boolean. Ví dụ:

```text
can_access = is_admin OR (is_owner AND is_active)
```

Biểu thức có cùng cấu trúc với:

\[
Admin\vee(Owner\wedge Active).
\]

Nếu một quy tắc nghiệp vụ được biểu diễn bằng nhiều điều kiện, các luật Boolean giúp rút gọn hoặc chứng minh hai phiên bản điều kiện tương đương. Việc rút gọn cần giữ nguyên miền giá trị và ngữ nghĩa của từng biến.

Trong truy vấn tập hợp, điều kiện `WHERE` thường kết hợp bằng `AND`, `OR`, `NOT`. Ở mô hình logic hai giá trị, các phép này tương ứng trực tiếp với giao, hợp và phần bù của tập bản ghi thỏa điều kiện.

Ví dụ, gọi `A` là tập bản ghi thỏa `status = 'ACTIVE'`, `B` là tập bản ghi có `score >= 80`. Tập bản ghi thỏa cả hai điều kiện là `A∩B`; tập thỏa ít nhất một điều kiện là `A∪B`.

**Khác biệt cần lưu ý:** SQL có giá trị `NULL` và logic ba giá trị (`TRUE`, `FALSE`, `UNKNOWN`) trong nhiều biểu thức. Vì thế các luật Boolean cổ điển không thể áp dụng máy móc cho mọi biểu thức SQL có `NULL`. Chẳng hạn, `NOT UNKNOWN` vẫn là `UNKNOWN`, không phải `TRUE`. Muốn dùng các đẳng thức Boolean trong truy vấn thực tế, cần xét rõ cách xử lý `NULL` và ngữ nghĩa của điều kiện.

## 14. Đại số Boolean, dàn và cấu trúc thứ tự

Đại số Boolean cũng là một dàn phân phối có phần tử nhỏ nhất `0`, phần tử lớn nhất `1` và phần bù. Thứ tự được định nghĩa:

\[
a\le b\quad\Longleftrightarrow\quad a\wedge b=a.
\]

Theo thứ tự này:

- `a∧b` là cận dưới lớn nhất của `a,b`.
- `a∨b` là cận trên bé nhất của `a,b`.
- `0` là phần tử nhỏ nhất và `1` là phần tử lớn nhất.
- Phần bù `¬a` thỏa `a∧¬a=0` và `a∨¬a=1`.

Trong `P(U)`, thứ tự này chính là bao hàm `A⊆B`. Trong logic, nó tương ứng với kéo theo ngữ nghĩa. Như vậy đại số Boolean đồng thời là một cấu trúc đại số và một cấu trúc thứ tự.

Không phải mọi dàn đều là đại số Boolean. Một dàn Boolean phải phân phối và mỗi phần tử phải có phần bù. Chẳng hạn dàn các tập con của một tập nền là Boolean; dàn các tập con đóng dưới một phép toán nào đó có thể không có phần bù trong chính dàn đó.

## 15. Những điểm không nên đồng nhất máy móc

Ba miền có cùng cấu trúc đại số cơ bản, nhưng đối tượng và cách diễn giải vẫn khác nhau:

| Điểm phân biệt | Tập hợp | Logic mệnh đề | Giá trị Boolean |
|---|---|---|---|
| Phần tử | Tập con của `U` | Công thức hoặc lớp tương đương logic | Bit `0` hoặc `1` |
| Đơn vị `0` | `∅` | Mệnh đề sai | Bit 0 |
| Đơn vị `1` | `U` | Mệnh đề đúng | Bit 1 |
| Phép bù | Các phần tử trong `U` không thuộc tập | Phủ định chân trị | Đảo bit |
| Ngữ nghĩa | Thành viên của tập | Giá trị dưới phép gán | Giá trị nhị phân |

Một tập hợp cụ thể không phải là một mệnh đề, và một công thức chưa được gán giá trị không nhất thiết đã là bit 0 hoặc 1. Sự tương ứng được xây dựng qua hàm đặc trưng hoặc qua tập phép gán thỏa mãn.

Ngoài ra, đại số Boolean có thể có nhiều hơn hai phần tử. `{0,1}` chỉ là đại số Boolean hai phần tử, còn `P(U)` có `2^{|U|}` phần tử nếu `U` hữu hạn. Cùng các luật đại số có thể mô tả những cấu trúc có kích thước khác nhau.

## 16. Quy trình chuyển đổi và chứng minh

Khi gặp một bài toán về tập hợp, logic hoặc biểu thức Boolean, hãy làm theo:

1. **Xác định miền:** tập nền `U`, tập biến mệnh đề hoặc tập giá trị Boolean đang xét.
2. **Nhận diện phép toán:** xác định OR/AND/NOT tương ứng với hợp/giao/phần bù hay các phép `∨/∧/¬`.
3. **Chọn cách biểu diễn:** dùng phần tử thuộc tập, bảng chân trị, hàm đặc trưng hoặc các phần tử của đại số Boolean.
4. **Chuyển biểu thức:** thay các phép toán theo bảng tương ứng, giữ nguyên dấu ngoặc và cấu trúc.
5. **Chứng minh:** dùng tiên đề Boolean, lập bảng chân trị (khi phù hợp) hoặc xét một phần tử/phép gán tùy ý.
6. **Kiểm tra ngữ nghĩa:** xác định có dùng logic cổ điển hai giá trị hay có yếu tố như `NULL`, giá trị thiếu hoặc logic nhiều giá trị.
7. **Diễn giải lại:** chuyển kết quả về miền ban đầu để giải thích ý nghĩa.

Trước khi kết luận, hãy tự hỏi:

- Tập nền hoặc tập biến đã được xác định chưa?
- `0` và `1` đang đại diện cho đối tượng nào?
- Phép OR đang dùng là OR bao hàm hay một phép XOR riêng?
- Hai công thức tương đương trên mọi phép gán hay chỉ trên một số trường hợp?
- Phép toán có được áp dụng trong đại số Boolean cổ điển hay trong hệ logic nhiều giá trị?
- Kết luận có giữ đúng ý nghĩa của tập hợp hoặc điều kiện chương trình ban đầu không?

## 17. Ghi nhớ

- Đại số tập hợp, logic mệnh đề cổ điển và đại số Boolean dùng cùng cấu trúc phép toán: hợp/OR/`∨`, giao/AND/`∧`, phần bù/NOT/`¬`.
- Tập rỗng, mệnh đề sai và `0` là các phần tử tương ứng; tập nền, mệnh đề đúng và `1` cũng tương ứng.
- Tập lũy thừa `P(U)` là một đại số Boolean; hàm đặc trưng biến mỗi tập thành hàm Boolean trên `U` và bảo toàn phép toán.
- Công thức mệnh đề xác định hàm Boolean trên các phép gán; các công thức tương đương logic có cùng hàm chân trị.
- Tập phép gán thỏa mãn biến OR thành hợp, AND thành giao và NOT thành phần bù.
- Bao hàm tập hợp, kéo theo logic và thứ tự Boolean là những cách biểu diễn cùng một quan hệ thứ tự.
- Luật Boolean có thể dùng để chứng minh đẳng thức tập hợp, tương đương logic và rút gọn mạch số.
- Khi áp dụng vào SQL, cần chú ý `NULL` và logic ba giá trị; không phải mọi luật hai giá trị đều dùng nguyên xi.
