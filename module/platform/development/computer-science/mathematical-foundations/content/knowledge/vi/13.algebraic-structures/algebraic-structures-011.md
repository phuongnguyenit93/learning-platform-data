# Tính kết hợp, phần tử đơn vị và khả năng gom nhóm phép tính

Trong **Computer Science Mathematical Foundations**, nhiều phép tính được thực hiện trên một dãy giá trị: cộng một danh sách số, nối các đoạn văn bản, nhân ma trận hoặc kết hợp kết quả từ nhiều máy. Muốn chia một phép tính lớn thành các phần nhỏ rồi ghép kết quả lại, ta cần biết việc thay đổi cách đặt dấu ngoặc có làm thay đổi kết quả hay không. Hai khái niệm quan trọng để trả lời câu hỏi này là **tính kết hợp** (associativity) và **phần tử đơn vị** (identity element).

Tính kết hợp cho phép thay đổi cách nhóm các phép toán mà vẫn giữ nguyên thứ tự các toán hạng. Phần tử đơn vị là giá trị khi kết hợp với một phần tử bất kỳ sẽ giữ nguyên phần tử đó. Khi một tập hợp có phép toán hai ngôi kết hợp và có phần tử đơn vị, ta thu được một **monoid**. Cấu trúc này xuất hiện trong phép gộp dữ liệu, xử lý song song, nối chuỗi, phép toán ma trận và nhiều API lập trình.

## 1. Phép toán hai ngôi trên một tập hợp

Một **phép toán hai ngôi** (binary operation) trên tập \(S\) là một quy tắc nhận hai phần tử của \(S\) và trả về một phần tử cũng thuộc \(S\). Viết dưới dạng:

\[
*:S\times S\rightarrow S.
\]

Với \(a,b\in S\), kết quả của phép toán được ký hiệu \(a*b\).

Điều kiện kết quả vẫn thuộc \(S\) được gọi là **tính đóng** (closure). Đây là điều kiện nền tảng để có thể lặp lại phép toán trên cùng tập hợp.

### Ví dụ về phép toán hai ngôi

- Phép cộng trên số nguyên: \(+: \mathbb{Z}\times\mathbb{Z}\rightarrow\mathbb{Z}\).
- Phép nhân trên số thực: \(\cdot:\mathbb{R}\times\mathbb{R}\rightarrow\mathbb{R}\).
- Phép nối chuỗi: nếu \(S\) là tập mọi chuỗi trên một bảng ký tự, phép nối hai chuỗi vẫn tạo ra một chuỗi thuộc \(S\).
- Phép nhân ma trận vuông cùng kích thước: tích của hai ma trận \(n\times n\) vẫn là ma trận \(n\times n\).

Một quy tắc có thể không phải phép toán hai ngôi trên tập đang xét nếu đôi khi kết quả rời khỏi tập. Chẳng hạn, phép trừ trên số tự nhiên không âm không đóng: \(3-5=-2\) không thuộc \(\mathbb{N}_0\). Vì vậy, trước khi xét tính kết hợp hoặc phần tử đơn vị, cần xác định tập và phép toán có đóng hay không.

## 2. Tính kết hợp

Phép toán hai ngôi \(*\) trên \(S\) có **tính kết hợp** nếu với mọi \(a,b,c\in S\):

\[
(a*b)*c=a*(b*c).
\]

Hai vế dùng cùng ba toán hạng theo cùng thứ tự; điểm khác nhau chỉ là cách đặt dấu ngoặc. Nếu đẳng thức đúng với mọi bộ ba phần tử trong tập, phép toán là kết hợp.

Tính kết hợp cho phép ta nhóm một dãy phép toán theo nhiều cách mà không thay đổi kết quả. Ví dụ, với phép cộng:

\[
(2+3)+4=2+(3+4)=9.
\]

Vì phép cộng trên số nguyên có tính kết hợp, ta có thể tính tổng theo từng nhóm thuận tiện.

### Ví dụ: phép cộng và phép nhân

Trên \(\mathbb{Z}\), phép cộng kết hợp:

\[
(a+b)+c=a+(b+c).
\]

Phép nhân cũng kết hợp:

\[
(ab)c=a(bc).
\]

Ta có thể kiểm tra bằng cách khai triển hai vế:

\[
(ab)c=abc=a(bc).
\]

### Ví dụ: phép nối chuỗi

Gọi \(\cdot\) là phép nối chuỗi. Với ba chuỗi `"Data"`, `"Base"`, `"42"`:

\[
(\text{Data}\cdot\text{Base})\cdot\text{42}
=\text{Data}\cdot(\text{Base}\cdot\text{42})
=\text{DataBase42}.
\]

Việc nối các đoạn văn bản có tính kết hợp: kết quả không phụ thuộc cách nhóm các đoạn, miễn là thứ tự các đoạn được giữ nguyên.

### Ví dụ: phép nhân ma trận

Phép nhân ma trận vuông cùng kích thước có tính kết hợp:

\[
(AB)C=A(BC).
\]

Tính kết hợp cho phép chọn thứ tự thực hiện các phép nhân để giảm chi phí tính toán. Tuy nhiên, phép nhân ma trận nói chung không có tính giao hoán:

\[
AB\ne BA
\]

trong nhiều trường hợp. Điều này cho thấy kết hợp và giao hoán là hai tính chất khác nhau.

## 3. Phép toán không có tính kết hợp

Không phải phép toán nào cũng kết hợp. Với phép trừ trên số nguyên:

\[
(10-5)-2=3,
\]

nhưng:

\[
10-(5-2)=7.
\]

Vì hai kết quả khác nhau, phép trừ không có tính kết hợp.

Phép chia cũng không kết hợp. Chẳng hạn:

\[
(24/6)/2=2,
\]

trong khi:

\[
24/(6/2)=8.
\]

Chỉ cần tìm một bộ ba làm hai vế khác nhau là đủ chứng minh một phép toán không kết hợp.

### Vì sao cần kiểm tra cả tập đang xét?

Tính chất đại số luôn phụ thuộc vào tập và phép toán cụ thể. Ví dụ, phép trừ không đóng trên \(\mathbb{N}_0\), nên không thể gọi nó là phép toán hai ngôi trên tập này theo định nghĩa ở phần 1. Trên \(\mathbb{Z}\), phép trừ đóng nhưng không kết hợp.

Một phép toán có thể có tính chất khác nhau khi thay đổi miền giá trị hoặc cách định nghĩa. Do đó, phát biểu “phép toán này kết hợp” cần nêu rõ phép toán đang hoạt động trên tập nào.

## 4. Tính kết hợp không đồng nghĩa với tính giao hoán

Hai tính chất thường bị nhầm:

- **Kết hợp:** thay đổi vị trí đặt ngoặc nhưng giữ nguyên thứ tự toán hạng.
- **Giao hoán:** đổi chỗ hai toán hạng mà kết quả không đổi.

Tính giao hoán được viết:

\[
a*b=b*a.
\]

Một phép toán có thể kết hợp nhưng không giao hoán.

### Ví dụ: nối chuỗi

Phép nối chuỗi có tính kết hợp:

\[
(\text{a}\cdot\text{b})\cdot\text{c}
=\text{a}\cdot(\text{b}\cdot\text{c}).
\]

Nhưng không giao hoán:

\[
\text{a}\cdot\text{b}=\text{ab}
\ne
\text{ba}=\text{b}\cdot\text{a}.
\]

### Ví dụ: nhân ma trận

Nhân ma trận kết hợp nhưng nói chung không giao hoán. Khi tối ưu cách nhóm phép nhân ma trận, ta được đổi dấu ngoặc nhưng không được tùy ý đổi thứ tự ma trận.

Điểm này quan trọng trong xử lý song song: tính kết hợp cho phép chia một dãy thành các đoạn rồi ghép kết quả theo cấu trúc cây, nhưng nếu phép toán không giao hoán thì phải giữ đúng thứ tự các đoạn.

## 5. Phần tử đơn vị

Một phần tử \(e\in S\) được gọi là **phần tử đơn vị hai phía** (two-sided identity) của phép toán \(*\) nếu với mọi \(a\in S\):

\[
e*a=a*e=a.
\]

Kết hợp với \(e\) không làm thay đổi giá trị của \(a\). Ta cũng gọi \(e\) là phần tử trung hòa của phép toán.

### Ví dụ: phép cộng

Trên số nguyên, số 0 là phần tử đơn vị của phép cộng:

\[
0+a=a+0=a.
\]

### Ví dụ: phép nhân

Trên số nguyên, số 1 là phần tử đơn vị của phép nhân:

\[
1\cdot a=a\cdot1=a.
\]

### Ví dụ: nối chuỗi

Chuỗi rỗng `""`, ký hiệu toán học là \(\varepsilon\), là phần tử đơn vị của phép nối:

\[
\varepsilon\cdot s=s\cdot\varepsilon=s.
\]

### Ví dụ: nhân ma trận

Với các ma trận vuông \(n\times n\), ma trận đơn vị \(I_n\) thỏa:

\[
I_nA=AI_n=A.
\]

Ma trận đơn vị có các phần tử trên đường chéo chính bằng 1 và các phần tử còn lại bằng 0.

### Bảng ví dụ

| Tập và phép toán | Phần tử đơn vị |
|---|---|
| \(\mathbb{Z}\) với phép cộng | \(0\) |
| \(\mathbb{Z}\) với phép nhân | \(1\) |
| Chuỗi với phép nối | Chuỗi rỗng |
| Ma trận vuông \(n\times n\) với phép nhân | Ma trận đơn vị \(I_n\) |
| Hàm từ \(X\) đến \(X\) với phép hợp thành | Hàm đồng nhất \(id_X\) |

## 6. Đơn vị trái, đơn vị phải và đơn vị hai phía

Đôi khi một phần tử chỉ giữ nguyên giá trị khi đứng ở một phía:

- \(e_L\) là **đơn vị trái** nếu \(e_L*a=a\) với mọi \(a\in S\).
- \(e_R\) là **đơn vị phải** nếu \(a*e_R=a\) với mọi \(a\in S\).
- \(e\) là **đơn vị hai phía** nếu đồng thời là đơn vị trái và đơn vị phải.

Trong một số cấu trúc, chỉ có thể tìm được đơn vị một phía. Khi nói một phép toán có phần tử đơn vị theo nghĩa thông thường trong định nghĩa monoid, ta yêu cầu đơn vị hai phía.

Nếu cùng tồn tại một đơn vị trái \(e_L\) và một đơn vị phải \(e_R\), chúng phải bằng nhau. Thật vậy:

\[
e_L*e_R=e_R
\]

vì \(e_L\) là đơn vị trái; đồng thời:

\[
e_L*e_R=e_L
\]

vì \(e_R\) là đơn vị phải. Do đó \(e_L=e_R\), và phần tử này là đơn vị hai phía.

## 7. Phần tử đơn vị là duy nhất

Nếu một phép toán có tính đóng và có một đơn vị hai phía, thì đơn vị đó là duy nhất.

Giả sử \(e\) và \(e'\) đều là đơn vị hai phía. Vì \(e\) là đơn vị trái:

\[
e*e'=e'.
\]

Vì \(e'\) là đơn vị phải:

\[
e*e'=e.
\]

Suy ra:

\[
e=e'.
\]

Do đó, một phép toán không thể có hai phần tử đơn vị hai phía khác nhau. Nếu một bài toán tìm được hai ứng viên khác nhau, ít nhất một ứng viên không thỏa định nghĩa đơn vị trên toàn tập.

## 8. Kết hợp và đơn vị tạo thành monoid

Một **nửa nhóm** (semigroup) là một tập hợp không rỗng cùng phép toán hai ngôi có tính đóng và kết hợp.

Một **monoid** là một nửa nhóm có thêm phần tử đơn vị hai phía.

Có thể tóm tắt:

| Cấu trúc | Tính đóng | Tính kết hợp | Phần tử đơn vị |
|---|---:|---:|---:|
| Tập có phép toán hai ngôi | Có | Không bắt buộc | Không bắt buộc |
| Semigroup | Có | Có | Không bắt buộc |
| Monoid | Có | Có | Có |
| Group | Có | Có | Có, và mọi phần tử có nghịch đảo |

Monoid là cấu trúc đủ để gom nhóm một dãy phần tử và xử lý trường hợp dãy rỗng. Không cần có tính giao hoán hoặc nghịch đảo.

### Ví dụ monoid

1. \((\mathbb{Z},+,0)\): số nguyên với phép cộng và đơn vị 0.
2. \((\mathbb{N}_0,\times,1)\): số tự nhiên không âm với phép nhân và đơn vị 1.
3. \((Strings,\cdot,\varepsilon)\): chuỗi với phép nối và chuỗi rỗng \(\varepsilon\).
4. \((M_n,\times,I_n)\): ma trận vuông \(n\times n\) với phép nhân và ma trận đơn vị.
5. \((X^X,\circ,id_X)\): tập các hàm từ \(X\) đến \(X\), với phép hợp thành và hàm đồng nhất.

Một monoid không nhất thiết là group. Chẳng hạn, số nguyên không âm với phép cộng tạo thành monoid có đơn vị 0, nhưng phần tử 2 không có nghịch đảo trong tập số nguyên không âm theo phép cộng, vì không có số nguyên không âm \(x\) sao cho \(2+x=0\).

## 9. Vì sao tính kết hợp cho phép gom nhóm phép tính?

Xét một dãy phần tử:

\[
a_1*a_2*\cdots*a_n.
\]

Nếu phép toán kết hợp, ta có thể đặt dấu ngoặc theo nhiều cách mà không thay đổi thứ tự các phần tử và không thay đổi kết quả. Ví dụ:

\[
((a*b)*c)*d
\]

có cùng kết quả với:

\[
a*(b*(c*d)).
\]

Ta có thể tính từ trái sang phải, từ phải sang trái hoặc chia dãy thành các nhóm nhỏ rồi kết hợp kết quả từng nhóm.

Với một phép toán không kết hợp, việc thay đổi dấu ngoặc có thể làm đổi kết quả. Khi đó một bộ tối ưu hóa hoặc thuật toán song song không được phép tự ý đổi cách nhóm nếu không có chứng minh bổ sung.

### Dãy rỗng và vai trò của đơn vị

Nếu dãy có ít nhất một phần tử, ta có thể kết hợp các phần tử theo tính kết hợp. Nếu dãy rỗng, không có toán hạng để bắt đầu phép tính. Trong một monoid, phần tử đơn vị cung cấp kết quả tự nhiên cho trường hợp này:

\[
\operatorname{fold}(\varnothing)=e.
\]

Ví dụ, tổng của danh sách rỗng được quy ước bằng 0; tích của danh sách rỗng được quy ước bằng 1; phép nối của không có chuỗi nào trả về chuỗi rỗng.

Quy ước này không tùy tiện: nó giúp phép gộp hoạt động thống nhất với các danh sách rỗng và giữ tính chất khi chia dữ liệu thành các phần.

## 10. Ứng dụng: reduction và gộp dữ liệu

**Reduction** là thao tác lấy nhiều giá trị và gộp chúng thành một kết quả bằng một phép toán. Ví dụ:

- Tính tổng các phần tử.
- Tính tích các phần tử.
- Nối các đoạn văn bản.
- Gộp các tập kết quả.
- Kết hợp các bản đồ khóa-giá trị theo một quy tắc.

Nếu phép gộp kết hợp, dữ liệu có thể được chia thành nhiều nhóm, mỗi nhóm được xử lý riêng rồi kết quả nhóm được gộp tiếp.

### Ví dụ: tính tổng theo từng nhóm

Giả sử danh sách:

\[
[2,3,5,7,11,13].
\]

Ta có thể chia thành hai nhóm:

\[
[2,3,5]\quad\text{và}\quad[7,11,13].
\]

Tính tổng từng nhóm:

\[
s_1=2+3+5=10,
\]

\[
s_2=7+11+13=31.
\]

Sau đó:

\[
s_1+s_2=10+31=41.
\]

Vì phép cộng kết hợp, kết quả bằng tổng tính tuần tự toàn danh sách.

### Ví dụ Python

```python
from functools import reduce
from operator import add, mul

values = [2, 3, 5, 7, 11, 13]

total = reduce(add, values, 0)
product = reduce(mul, values, 1)

empty_total = reduce(add, [], 0)
empty_product = reduce(mul, [], 1)

print(total)          # 41
print(product)        # 30030
print(empty_total)    # 0
print(empty_product)  # 1
```

Tham số thứ ba của `reduce` là giá trị khởi tạo, đóng vai trò phần tử đơn vị. Nhờ đó, hàm vẫn trả về kết quả đúng khi danh sách rỗng.

## 11. Tính kết hợp và xử lý song song

Khi xử lý song song, ta thường chia đầu vào thành nhiều đoạn, tính kết quả cục bộ trên từng đoạn, sau đó kết hợp các kết quả cục bộ. Cấu trúc này có thể biểu diễn như một cây:

```mermaid
flowchart TD
    A["Dãy đầu vào"] --> B["Nhóm trái"]
    A --> C["Nhóm phải"]
    B --> D["Kết quả trái"]
    C --> E["Kết quả phải"]
    D --> F["Gộp kết quả"]
    E --> F
```

Nếu phép gộp kết hợp, cách đặt nhóm trong cây không làm thay đổi kết quả toán học. Phần tử đơn vị cho phép một nhóm không có dữ liệu vẫn tạo ra kết quả có thể gộp tiếp.

Tuy nhiên, nếu phép toán không giao hoán, thứ tự các đoạn vẫn phải được giữ. Ví dụ, nối chuỗi có tính kết hợp nhưng không giao hoán. Một hệ thống có thể nối kết quả của đoạn đầu trước đoạn sau, nhưng không được đổi chỗ hai đoạn nếu muốn giữ nguyên chuỗi ban đầu.

### Khi nào có thể thay đổi thứ tự?

- **Chỉ có tính kết hợp:** được đổi cách nhóm, phải giữ thứ tự toán hạng.
- **Có cả kết hợp và giao hoán:** có thể đổi cách nhóm và đổi thứ tự toán hạng mà kết quả vẫn giữ nguyên.
- **Không có tính kết hợp:** không được tự ý thay đổi cách nhóm.

Đây là khác biệt quan trọng khi thiết kế API reduction hoặc bộ xử lý dữ liệu phân tán. Một hàm gộp cần khai báo hoặc bảo đảm những tính chất mà thuật toán nền dựa vào.

## 12. Sai số số thực: phép cộng máy không luôn kết hợp chính xác

Trong số học thực chính xác, phép cộng có tính kết hợp. Nhưng máy tính thường lưu số thực dấu phẩy động với độ chính xác hữu hạn. Vì vậy, phép cộng dấu phẩy động có thể không kết hợp chính xác do làm tròn ở từng bước.

Ví dụ minh họa với độ chính xác hữu hạn:

\[
(10^{16}+(-10^{16}))+1=1,
\]

trong khi:

\[
10^{16}+((-10^{16})+1)
\]

có thể được tính thành 0 trong một định dạng dấu phẩy động mà phép cộng \((-10^{16})+1\) làm tròn thành \(-10^{16}\).

Điều này không phủ định tính kết hợp của phép cộng trên số thực toán học; nó cho thấy phép toán thực thi trên biểu diễn dấu phẩy động không tuân thủ chính xác cùng các quy tắc đại số. Vì vậy, tổng song song có thể khác đôi chút so với tổng tuần tự.

Khi cần độ chính xác cao, có thể dùng thuật toán cộng bù, kiểu số thập phân phù hợp, số nguyên theo đơn vị nhỏ nhất hoặc một thứ tự gộp ổn định. Lựa chọn phụ thuộc yêu cầu sai số và hiệu năng của hệ thống.

## 13. Ví dụ: thiết kế một phép gộp an toàn

Giả sử một hệ thống phân tích dữ liệu cần gộp các tập mã lỗi phát sinh từ nhiều máy. Chọn tập \(S\) là mọi tập con hữu hạn của miền mã lỗi và phép gộp là hợp tập hợp:

\[
A*B=A\cup B.
\]

Phép hợp có tính kết hợp:

\[
(A\cup B)\cup C=A\cup(B\cup C).
\]

Phần tử đơn vị là tập rỗng:

\[
A\cup\varnothing=\varnothing\cup A=A.
\]

Phép hợp còn có tính giao hoán:

\[
A\cup B=B\cup A.
\]

Vì vậy, hệ thống có thể chia dữ liệu theo máy, gộp kết quả theo nhiều nhóm và đổi thứ tự kết quả nhóm mà vẫn nhận được cùng tập mã lỗi. Các mã trùng chỉ xuất hiện một lần trong kết quả vì ngữ nghĩa của tập hợp.

Ví dụ Python:

```python
machine_a = {"E101", "E205"}
machine_b = {"E205", "E310"}
machine_c = {"E404"}

all_errors = machine_a | machine_b | machine_c
print(all_errors)
```

Phép gộp hợp tập hợp có cả tính kết hợp, giao hoán và phần tử đơn vị. Đây là cấu trúc thuận tiện cho tổng hợp kết quả phân tán.

## 14. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Cho rằng có thể đổi dấu ngoặc với mọi phép toán | Chỉ được tự do nhóm lại khi phép toán kết hợp trên tập đang xét. |
| Nhầm kết hợp với giao hoán | Kết hợp đổi vị trí dấu ngoặc; giao hoán đổi chỗ toán hạng. |
| Cho rằng phần tử đơn vị chỉ cần đúng ở một phía | Monoid yêu cầu đơn vị hai phía: \(e*a=a*e=a\). |
| Bỏ qua tính đóng | Kết quả phải thuộc cùng tập để phép toán hai ngôi được xác định trên tập đó. |
| Nghĩ một phép toán có thể có nhiều đơn vị hai phía | Nếu tồn tại, đơn vị hai phía là duy nhất. |
| Cho rằng monoid cần có nghịch đảo cho mọi phần tử | Nghịch đảo là yêu cầu bổ sung của group, không phải monoid. |
| Đổi thứ tự dữ liệu chỉ vì phép toán kết hợp | Nếu không giao hoán, phải giữ thứ tự toán hạng. |
| Giả định phép cộng dấu phẩy động kết hợp chính xác | Làm tròn hữu hạn có thể khiến kết quả phụ thuộc cách nhóm. |
| Không định nghĩa kết quả của dãy rỗng | Dùng phần tử đơn vị làm giá trị khởi tạo cho reduction khi cấu trúc là monoid. |

## 15. Tự kiểm tra

**Câu 1.** Phép toán hai ngôi trên tập \(S\) cần thỏa điều kiện cơ bản nào?

**Gợi ý:** Với mọi \(a,b\in S\), kết quả \(a*b\) phải thuộc \(S\); đây là tính đóng.

**Câu 2.** Phép trừ trên số nguyên có tính kết hợp không?

**Gợi ý:** Không. \((10-5)-2=3\), còn \(10-(5-2)=7\).

**Câu 3.** Tính kết hợp khác tính giao hoán ở điểm nào?

**Gợi ý:** Kết hợp thay đổi cách đặt ngoặc mà giữ thứ tự; giao hoán đổi chỗ hai toán hạng.

**Câu 4.** Phần tử đơn vị của phép nối chuỗi là gì?

**Gợi ý:** Chuỗi rỗng, vì nối chuỗi rỗng vào bên trái hoặc bên phải đều giữ nguyên chuỗi.

**Câu 5.** Vì sao một monoid có thể xử lý dãy rỗng?

**Gợi ý:** Phần tử đơn vị cung cấp kết quả gộp cho dãy không có phần tử.

**Câu 6.** Phép nối chuỗi có thể được chia thành các nhóm để xử lý song song không?

**Gợi ý:** Có, vì phép nối kết hợp. Nhưng phải giữ thứ tự các đoạn vì phép nối không giao hoán.

**Câu 7.** Vì sao tổng số thực dấu phẩy động có thể khác khi tính tuần tự và tính song song?

**Gợi ý:** Làm tròn ở mỗi bước khiến phép cộng trên biểu diễn hữu hạn không còn kết hợp chính xác.

## 16. Kết nối với các chủ đề tiếp theo

Tính kết hợp và phần tử đơn vị tạo nên nền tảng của semigroup và monoid. Chúng giải thích vì sao nhiều phép tính có thể được chia nhóm, gộp theo cây hoặc xử lý song song. Khi có thêm phần tử nghịch đảo, cấu trúc có thể trở thành group; khi có thêm tính giao hoán, ta có một monoid giao hoán.

Trong khoa học máy tính, hãy xác định tập giá trị, phép toán và tính đóng trước; sau đó kiểm tra tính kết hợp và phần tử đơn vị. Nếu muốn đổi thứ tự dữ liệu, cần kiểm tra thêm tính giao hoán. Những điều kiện này giúp thiết kế reduction, API gộp dữ liệu và thuật toán song song có kết quả đúng với mô hình toán học.
