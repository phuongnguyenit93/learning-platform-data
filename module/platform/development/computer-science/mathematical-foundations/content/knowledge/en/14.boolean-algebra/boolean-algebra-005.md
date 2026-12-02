# Minh hạng, đại hạng và các dạng biểu diễn chuẩn

Một hàm Boolean có thể được mô tả bằng công thức hoặc bằng bảng chân trị. Minh hạng và đại hạng tạo cầu nối có hệ thống giữa hai cách mô tả: mỗi minh hạng nhận diện đúng một hàng đầu vào, còn mỗi đại hạng loại trừ đúng một hàng.

Từ những hàng hàm bằng 1, ta xây dựng tổng các minh hạng. Từ những hàng hàm bằng 0, ta xây dựng tích các đại hạng. Hai dạng chính tắc này mô tả cùng một hàm, nhưng không nhất thiết là biểu thức ngắn nhất để tính hàm đó.

## 1. Ký hiệu và danh sách biến phải được cố định

Cho hàm Boolean:

\[
f:\{0,1\}^n\longrightarrow\{0,1\},
\]

với danh sách biến có thứ tự:

\[
(x_1,x_2,\ldots,x_n).
\]

Trong bài, giả sử \(n\ge1\). Ký hiệu:

- \(\land\): hội, còn gọi là tích Boolean.
- \(\lor\): tuyển bao hàm, còn gọi là tổng Boolean.
- \(\neg x\): phủ định của \(x\).
- Một **literal** là một biến hoặc phủ định của biến đó.

“Tổng” và “tích” ở đây là phép tuyển và hội, không phải cộng và nhân số nguyên. Chẳng hạn \(1\lor1=1\).

Một hàng đầu vào \((b_1,\ldots,b_n)\) được gán chỉ số nhị phân:

\[
\boxed{i=b_1 2^{n-1}+b_2 2^{n-2}+\cdots+b_n}.
\]

Biến đầu tiên là bit có trọng số lớn nhất. Với thứ tự \((a,b,c)\), hàng \((1,0,1)\) có chỉ số 5.

Nếu đổi thứ tự biến, chỉ số cũng có thể đổi. Hàng \((a,b,c)=(1,0,0)\) có chỉ số 4 theo thứ tự \((a,b,c)\), nhưng có chỉ số 1 theo thứ tự \((c,b,a)\). Vì vậy một danh sách chỉ số chỉ có ý nghĩa khi đi kèm số biến và thứ tự biến.

## 2. Minh hạng: đúng tại chính xác một hàng

Một **minh hạng** trên \(n\) biến là phép hội của đúng \(n\) literal, mỗi biến xuất hiện đúng một lần, ở dạng khẳng định hoặc phủ định.

Với hàng \(i\) có các bit \((b_1,\ldots,b_n)\), minh hạng \(m_i\) được tạo theo quy tắc:

\[
\boxed{
\text{bit }1\Rightarrow x_j,
\qquad
\text{bit }0\Rightarrow\neg x_j.
}
\]

Sau đó hội tất cả các literal.

Ví dụ theo thứ tự \((a,b,c)\), chỉ số \(5=(101)_2\) cho:

\[
\boxed{m_5=a\land\neg b\land c}.
\]

Nó bằng 1 tại hàng \((1,0,1)\). Tại bất kỳ hàng khác, ít nhất một biến có giá trị khác bit yêu cầu, làm literal tương ứng bằng 0, nên cả hội bằng 0.

Do đó:

\[
\boxed{m_i\text{ bằng 1 đúng tại hàng }i.}
\]

Một tích như \(a\land b\) chưa phải minh hạng trên danh sách ba biến \((a,b,c)\), vì thiếu \(c\). Nó đúng ở hai hàng \((1,1,0)\) và \((1,1,1)\), thay vì đúng một hàng.

## 3. Đại hạng: sai tại chính xác một hàng

Một **đại hạng** trên \(n\) biến là phép tuyển của đúng \(n\) literal, mỗi biến xuất hiện đúng một lần.

Đại hạng \(M_i\) phải bằng 0 tại hàng \(i\). Vì một phép tuyển chỉ bằng 0 khi mọi literal đều bằng 0, quy tắc dấu là:

\[
\boxed{
\text{bit }0\Rightarrow x_j,
\qquad
\text{bit }1\Rightarrow\neg x_j.
}
\]

Quy tắc này ngược với minh hạng.

Ví dụ \(5=(101)_2\), theo thứ tự \((a,b,c)\):

\[
\boxed{M_5=\neg a\lor b\lor\neg c}.
\]

Tại \((1,0,1)\), cả ba literal đều bằng 0, nên đại hạng bằng 0. Tại mọi hàng khác, có ít nhất một literal bằng 1.

Vì vậy:

\[
\boxed{M_i\text{ bằng 0 đúng tại hàng }i.}
\]

Có thể nhớ hai quy tắc bằng mục tiêu:

- Minh hạng cần **mọi literal đúng** tại hàng chỉ định.
- Đại hạng cần **mọi literal sai** tại hàng chỉ định.

## 4. Bảng đối chiếu hai biến

Với danh sách biến \((x,y)\):

| Chỉ số \(i\) | \(x\) | \(y\) | Minh hạng \(m_i\) | Đại hạng \(M_i\) |
|---:|---:|---:|---|---|
| 0 | 0 | 0 | \(\neg x\land\neg y\) | \(x\lor y\) |
| 1 | 0 | 1 | \(\neg x\land y\) | \(x\lor\neg y\) |
| 2 | 1 | 0 | \(x\land\neg y\) | \(\neg x\lor y\) |
| 3 | 1 | 1 | \(x\land y\) | \(\neg x\lor\neg y\) |

Bằng De Morgan:

\[
\boxed{M_i=\neg m_i},
\qquad
\boxed{m_i=\neg M_i}.
\]

Đây là quan hệ **phủ định**, với cùng chỉ số hàng. Nó không chỉ là đổi hội thành tuyển mà giữ nguyên mọi literal; từng literal cũng bị phủ định.

Với một đầu vào cố định, chỉ có đúng một minh hạng bằng 1, là minh hạng của hàng đó. Tương tự, chỉ có đúng một đại hạng bằng 0. Vì vậy:

\[
\bigvee_{i=0}^{2^n-1}m_i=1,
\qquad
\bigwedge_{i=0}^{2^n-1}M_i=0.
\]

## 5. Tổng các minh hạng: dạng chính tắc theo các hàng bằng 1

Đặt tập chỉ số các hàng mà hàm nhận giá trị 1:

\[
S=\{i\mid f(i)=1\}.
\]

Khi đó:

\[
\boxed{f=\bigvee_{i\in S}m_i}.
\]

Đây là **dạng chuẩn tuyển chính tắc**, hay **tổng các minh hạng**. Cũng có thể gọi là dạng SOP chính tắc, trong đó SOP là “sum of products”.

Ký hiệu ngắn:

\[
\boxed{f=\Sigma m(S)}.
\]

Dấu \(\Sigma\) trong ký hiệu này biểu thị tuyển các minh hạng, không phải tổng số học.

### Vì sao biểu diễn đúng?

Xét một hàng đầu vào \(j\):

- Nếu \(f(j)=1\), thì \(j\in S\), nên có \(m_j\) trong biểu thức và \(m_j(j)=1\). Kết quả tuyển bằng 1.
- Nếu \(f(j)=0\), thì \(j\notin S\). Mọi minh hạng được chọn đều mang chỉ số khác \(j\), nên đều bằng 0 tại hàng đó. Kết quả tuyển bằng 0.

Biểu thức khớp bảng chân trị ở mọi hàng, nên biểu diễn đúng hàm.

## 6. Tích các đại hạng: dạng chính tắc theo các hàng bằng 0

Đặt:

\[
Z=\{i\mid f(i)=0\}.
\]

Khi đó:

\[
\boxed{f=\bigwedge_{i\in Z}M_i}.
\]

Đây là **dạng chuẩn hội chính tắc**, hay **tích các đại hạng**, còn gọi là POS chính tắc, với POS là “product of sums”.

Ký hiệu:

\[
\boxed{f=\Pi M(Z)}.
\]

Dấu \(\Pi\) biểu thị hội các đại hạng.

### Vì sao biểu diễn đúng?

Tại hàng \(j\):

- Nếu \(f(j)=0\), có \(M_j\) trong biểu thức và đại hạng đó bằng 0, nên cả hội bằng 0.
- Nếu \(f(j)=1\), không chọn \(M_j\). Mọi đại hạng được chọn có chỉ số khác \(j\), nên đều bằng 1 tại hàng này. Cả hội bằng 1.

Hai dạng chính tắc chọn hai tập chỉ số đối nhau:

\[
S\cap Z=\varnothing,
\qquad
S\cup Z=\{0,1,\ldots,2^n-1\}.
\]

## 7. Ví dụ đầy đủ từ một bảng chân trị

Xét thứ tự biến \((a,b,c)\) và hàm:

\[
f(a,b,c)=\neg c\lor(a\land b).
\]

Bảng chân trị:

| Chỉ số | \(a\) | \(b\) | \(c\) | \(f\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 1 |
| 1 | 0 | 0 | 1 | 0 |
| 2 | 0 | 1 | 0 | 1 |
| 3 | 0 | 1 | 1 | 0 |
| 4 | 1 | 0 | 0 | 1 |
| 5 | 1 | 0 | 1 | 0 |
| 6 | 1 | 1 | 0 | 1 |
| 7 | 1 | 1 | 1 | 1 |

### 7.1. Chọn các hàng bằng 1

\[
S=\{0,2,4,6,7\}.
\]

Vì vậy:

\[
f=\Sigma m(0,2,4,6,7).
\]

Viết đầy đủ:

\[
\begin{aligned}
f={}&(\neg a\land\neg b\land\neg c)\\
&\lor(\neg a\land b\land\neg c)\\
&\lor(a\land\neg b\land\neg c)\\
&\lor(a\land b\land\neg c)\\
&\lor(a\land b\land c).
\end{aligned}
\]

Mỗi hàng được chọn tạo một tích có đủ ba biến.

### 7.2. Chọn các hàng bằng 0

\[
Z=\{1,3,5\}.
\]

Vì vậy:

\[
f=\Pi M(1,3,5).
\]

Viết đầy đủ:

\[
\begin{aligned}
f={}&(a\lor b\lor\neg c)\\
&\land(a\lor\neg b\lor\neg c)\\
&\land(\neg a\lor b\lor\neg c).
\end{aligned}
\]

Ví dụ đại hạng chỉ số 3 ứng với hàng \((0,1,1)\), nên các literal phải là \(a,\neg b,\neg c\), để tất cả bằng 0 tại hàng đó.

### 7.3. Cùng hàm nhưng có thể viết ngắn hơn

Biểu thức ban đầu:

\[
f=\neg c\lor(a\land b)
\]

cũng có thể viết bằng phân phối:

\[
f=(a\lor\neg c)\land(b\lor\neg c).
\]

Các biểu thức này ngắn hơn, nhưng không còn chính tắc trên ba biến vì mỗi tích hoặc mệnh đề tuyển không chứa đủ mọi biến.

Dạng chính tắc giúp đọc trực tiếp từ bảng chân trị và tạo một biểu diễn có hệ thống; tối giản kích thước là một mục tiêu khác.

## 8. DNF, CNF và tính chính tắc

Một biểu thức ở **dạng chuẩn tuyển**, hay DNF, là tuyển của các tích literal. Các tích không bắt buộc chứa đủ mọi biến.

Một biểu thức ở **dạng chuẩn hội**, hay CNF, là hội của các mệnh đề tuyển literal. Các mệnh đề không bắt buộc chứa đủ mọi biến.

| Dạng | Hình dạng | Có yêu cầu mọi biến xuất hiện trong từng hạng không? |
|---|---|---|
| DNF / SOP | Tuyển của các tích literal | Không |
| Tổng minh hạng chính tắc | Tuyển của các minh hạng | Có |
| CNF / POS | Hội của các tuyển literal | Không |
| Tích đại hạng chính tắc | Hội của các đại hạng | Có |

Ví dụ \((a\land b)\lor\neg c\) là DNF: một tích hai literal và một tích chỉ có một literal. Nó không là tổng minh hạng chính tắc trên \((a,b,c)\).

Biểu thức \((a\lor\neg c)\land(b\lor\neg c)\) là CNF nhưng không là tích đại hạng chính tắc trên ba biến.

Phủ định phải nằm trực tiếp trên biến để là literal. Biểu thức \(\neg(a\lor b)\) không được coi là một literal; cần dùng De Morgan để biến đổi khi đưa về các dạng trên.

Thuật ngữ “dạng chuẩn” đôi khi được tài liệu dùng theo những mức độ khác nhau. Trong bài này, từ **chính tắc** hoặc **đầy đủ** chỉ rõ yêu cầu mỗi hạng chứa đủ danh sách biến đã cố định.

## 9. Mở rộng biểu thức thành dạng chính tắc

### 9.1. Bổ sung biến còn thiếu trong một tích

Nếu tích \(T\) không chứa biến \(x\), dùng:

\[
T=T\land1=T\land(x\lor\neg x).
\]

Phân phối:

\[
\boxed{T=(T\land x)\lor(T\land\neg x)}.
\]

Ví dụ trên danh sách \((a,b,c)\):

\[
a\land b
=(a\land b\land c)\lor(a\land b\land\neg c)
=m_7\lor m_6.
\]

Tiếp tục bổ sung mọi biến còn thiếu trong mọi tích. Sau đó loại các minh hạng trùng nhau bằng lũy đẳng.

Nếu một tích có cả \(x\) và \(\neg x\), tích đó bằng 0 và không đóng góp vào tuyển. Nếu một literal lặp trong tích, dùng \(x\land x=x\) trước khi chuẩn hóa.

### 9.2. Bổ sung biến còn thiếu trong một tuyển

Nếu mệnh đề tuyển \(C\) không chứa \(x\), dùng:

\[
C=C\lor0=C\lor(x\land\neg x).
\]

Phân phối:

\[
\boxed{C=(C\lor x)\land(C\lor\neg x)}.
\]

Ví dụ trên danh sách \((a,b,c)\):

\[
a\lor\neg c
=(a\lor b\lor\neg c)
\land(a\lor\neg b\lor\neg c)
=M_1\land M_3.
\]

Tiếp tục cho mọi biến còn thiếu và loại đại hạng trùng. Nếu một mệnh đề chứa \(x\lor\neg x\), nó bằng 1 và có thể bỏ khỏi phép hội.

Hai quy tắc mở rộng giữ nguyên hàm nhưng có thể làm số hạng tăng rất nhanh. Chúng phục vụ chuẩn hóa, không phải luôn phục vụ rút gọn.

## 10. Chuyển giữa hai dạng bằng tập chỉ số

Khi đã biết số biến \(n\) và thứ tự biến, nếu:

\[
f=\Sigma m(S),
\]

thì:

\[
\boxed{f=\Pi M(\{0,\ldots,2^n-1\}\setminus S)}.
\]

Ví dụ với ba biến:

\[
\Sigma m(0,2,4,6,7)=\Pi M(1,3,5).
\]

Không dùng cùng một tập chỉ số cho cả hai dạng để biểu diễn cùng hàm. Thực tế:

\[
\neg f
=\bigwedge_{i\in S}\neg m_i
=\bigwedge_{i\in S}M_i.
\]

Do đó:

\[
\boxed{f=\Sigma m(S)\quad\Longrightarrow\quad\neg f=\Pi M(S)}.
\]

Tương tự, nếu \(f=\Pi M(Z)\), thì \(\neg f=\Sigma m(Z)\).

Đây là ứng dụng trực tiếp của De Morgan và quan hệ \(M_i=\neg m_i\).

## 11. Hàm hằng và các phép gộp rỗng

### 11.1. Hàm luôn bằng 0

Không có hàng nào bằng 1, nên tổng minh hạng là tuyển rỗng:

\[
\boxed{0=\Sigma m(\varnothing)}.
\]

Dạng đại hạng chọn mọi hàng:

\[
0=\Pi M(0,1,\ldots,2^n-1).
\]

### 11.2. Hàm luôn bằng 1

Mọi hàng được chọn trong tổng minh hạng:

\[
1=\Sigma m(0,1,\ldots,2^n-1).
\]

Không có hàng bằng 0, nên tích đại hạng là hội rỗng:

\[
\boxed{1=\Pi M(\varnothing)}.
\]

Các kết quả khớp với quy ước:

\[
\bigvee\varnothing=0,
\qquad
\bigwedge\varnothing=1.
\]

### 11.3. Biến không ảnh hưởng kết quả vẫn thuộc danh sách chuẩn hóa

Hàm \(f(a,b)=a\) không phụ thuộc \(b\), nhưng nếu danh sách biến đã cố định là \((a,b)\), dạng chính tắc vẫn là:

\[
f=(a\land\neg b)\lor(a\land b)=\Sigma m(2,3),
\]

\[
f=(a\lor b)\land(a\lor\neg b)=\Pi M(0,1).
\]

Bỏ biến không dùng có thể tạo một bài toán biểu diễn trên danh sách ngắn hơn, nhưng lúc đó số hàng và chỉ số chuẩn hóa cũng thay đổi.

## 12. Tính duy nhất và số lượng hàm Boolean

Với danh sách biến và quy tắc đánh chỉ số cố định, dạng tổng minh hạng chính tắc xác định duy nhất tập hàng bằng 1. Tương tự, dạng tích đại hạng xác định duy nhất tập hàng bằng 0.

Tính duy nhất được hiểu sau khi bỏ hạng trùng và không xét thứ tự các hạng hoặc thứ tự literal trong từng hạng. Chẳng hạn \(m_1\lor m_3\) và \(m_3\lor m_1\) có cùng dạng chính tắc theo tập chỉ số.

Có \(2^n\) hàng đầu vào, nên có \(2^n\) minh hạng và \(2^n\) đại hạng khác nhau. Mỗi tập con của các hàng có thể được chọn làm tập hàng bằng 1. Vì vậy có:

\[
\boxed{2^{2^n}}
\]

hàm Boolean trên \(n\) biến.

Sự duy nhất của dạng chính tắc không đồng nghĩa biểu thức Boolean nói chung là duy nhất. Một hàm có thể có nhiều công thức tương đương, với kích thước rất khác nhau.

## 13. Thuật toán sinh từ bảng chân trị

Đầu vào phải chứa đúng một giá trị 0 hoặc 1 cho mỗi hàng theo thứ tự đã công bố.

```text
function canonicalForms(variableOrder, truthTable):
    n = length(variableOrder)
    require truthTable contains exactly 2^n Boolean values

    minterms = []
    maxterms = []

    for i from 0 to 2^n - 1:
        bits = n-bit binary representation of i
        if truthTable[i] == 1:
            term = AND of n literals:
                bit 1 -> variable
                bit 0 -> NOT variable
            append term to minterms
        else:
            clause = OR of n literals:
                bit 0 -> variable
                bit 1 -> NOT variable
            append clause to maxterms

    sop = OR(minterms), using 0 if the list is empty
    pos = AND(maxterms), using 1 if the list is empty
    return (sop, pos)
```

Mỗi hàng sinh một hạng có \(n\) literal trong đúng một trong hai danh sách. Chi phí sinh cả hai biểu thức là \(O(n2^n)\) theo số lần xử lý literal, và kích thước đầu ra tệ nhất cũng có cỡ đó.

Nếu chỉ sinh dạng SOP với \(|S|\) minh hạng, phần biểu thức có \(n|S|\) literal; nếu chỉ sinh POS với \(|Z|\) đại hạng, có \(n|Z|\) literal. Bảng đầu vào vẫn có \(2^n\) hàng.

Với 20 biến đã có \(2^{20}=1{,}048{,}576\) hàng. Dạng chính tắc rất rõ về mặt định nghĩa, nhưng có thể quá lớn so với một công thức rút gọn. Một thuật toán sinh cơ học đúng chưa chắc là cách biểu diễn hiệu quả cho mọi kích thước đầu vào.

## 14. Khi bảng có ô không quan tâm

Một số đặc tả dùng ký hiệu “không quan tâm” cho những đầu vào không bị ràng buộc đầu ra. Đây là **đặc tả chưa đầy đủ**, không phải một giá trị Boolean thứ ba trong mô hình hai giá trị.

Gọi:

- \(S\): các hàng bắt buộc bằng 1.
- \(Z\): các hàng bắt buộc bằng 0.
- \(D\): các hàng chưa quy định.

Trước khi nói một hàm đầy đủ có dạng chính tắc duy nhất, cần chọn giá trị 0 hoặc 1 cho mọi hàng trong \(D\).

Ví dụ hai biến \((x,y)\):

\[
S=\{1\},\qquad Z=\{0,2\},\qquad D=\{3\}.
\]

Biểu thức \(\Sigma m(1)=\neg x\land y\) chọn hàng 3 bằng 0. Biểu thức \(\Pi M(0,2)=y\) lại chọn hàng 3 bằng 1. Chúng đều đáp ứng các hàng bắt buộc nhưng không phải cùng một hàm trên toàn bộ đầu vào.

Vì vậy, quy tắc “SOP theo hàng 1 tương đương POS theo hàng 0” ở các phần trước giả sử bảng chân trị **đã đầy đủ**. Với ô không quan tâm, không tự xem hai biểu thức là tương đương ở những hàng chưa được quy định.

## 15. Vai trò trong mô hình hóa và mạch logic

Một minh hạng có thể được hiểu là bộ nhận diện một cấu hình đầu vào chính xác. Tuyển các minh hạng ghép các cấu hình được chấp nhận.

Một đại hạng có thể được hiểu là một điều kiện loại trừ đúng một cấu hình. Hội các đại hạng đồng thời loại tất cả những cấu hình không được chấp nhận.

Hai cách nhìn phục vụ những mục tiêu khác nhau:

- Dùng tập hàng 1 khi muốn liệt kê các cấu hình tạo kết quả đúng.
- Dùng tập hàng 0 khi muốn liệt kê các cấu hình phải bị loại.
- Chọn dạng có ít hạng hơn khi cần một biểu diễn chính tắc thuận tiện để đọc.
- Tiếp tục rút gọn nếu mục tiêu là giảm số literal hoặc số phép toán.

Trong mô hình mạch AND–OR, tổng minh hạng tạo một tầng các cổng hội rồi một tầng tuyển, với các phủ định đầu vào cần thiết. Dạng POS sử dụng tầng tuyển rồi tầng hội. Đây là cách xây dựng từ bảng chân trị; chưa bảo đảm số cổng hoặc độ trễ nhỏ nhất.

Từ góc nhìn lập luận, hai dạng cung cấp chứng minh trực tiếp về tính đúng: kiểm tra điều kiện của từng hàng, rồi dùng tính chất nhận diện của minh hạng hoặc loại trừ của đại hạng.

## 16. Những lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Dùng cùng quy tắc dấu cho minh hạng và đại hạng | Minh hạng phải đúng tại hàng chỉ định; đại hạng phải sai tại hàng đó. |
| Chọn hàng 0 để lập tổng minh hạng của \(f\) | Tổng minh hạng của \(f\) chọn hàng 1; hàng 0 thuộc tổng minh hạng của \(\neg f\). |
| Dùng cùng tập chỉ số cho SOP và POS rồi cho là cùng hàm | Cùng hàm dùng hai tập chỉ số bù nhau. |
| Gọi một tích thiếu biến là minh hạng trên danh sách đầy đủ | Bổ sung các biến thiếu hoặc gọi đúng là một tích literal thông thường. |
| Mặc định mọi DNF/CNF đều chính tắc | Chính tắc yêu cầu mỗi hạng chứa mỗi biến đúng một lần. |
| Đổi thứ tự biến mà giữ nguyên chỉ số | Công bố thứ tự biến và chuyển chỉ số tương ứng. |
| Coi dạng chính tắc là dạng ngắn nhất | Chuẩn hóa và tối giản là hai mục tiêu riêng. |
| Bỏ qua hàm hằng do danh sách hạng rỗng | Dùng tuyển rỗng bằng 0, hội rỗng bằng 1. |
| Xem ô không quan tâm là một giá trị Boolean xác định | Chọn một phép hoàn thiện hoặc chỉ khẳng định tương đương trên các hàng bị ràng buộc. |

## 17. Bài tập tự luyện có hướng dẫn

### Bài 1: Viết hạng từ chỉ số

Với thứ tự \((a,b,c)\), viết \(m_6\) và \(M_6\).

**Hướng dẫn:** \(6=(110)_2\), nên:

\[
m_6=a\land b\land\neg c,
\qquad M_6=\neg a\lor\neg b\lor c.
\]

### Bài 2: Chuyển dạng chỉ số

Cho hàm hai biến \(f=\Sigma m(1,2)\). Viết dạng tích đại hạng chính tắc.

**Hướng dẫn:** Tập tất cả chỉ số là \(\{0,1,2,3\}\), nên \(f=\Pi M(0,3)\). Đây là hàm XOR:

\[
f=(x\lor y)\land(\neg x\lor\neg y).
\]

### Bài 3: Tìm hàm phủ định

Nếu trên ba biến \(f=\Pi M(0,3,7)\), hãy viết tổng minh hạng của \(\neg f\).

**Hướng dẫn:** \(\neg f=\Sigma m(0,3,7)\), do De Morgan và \(\neg M_i=m_i\).

### Bài 4: Bổ sung biến

Trên danh sách \((a,b,c)\), biến tích \(a\land\neg c\) thành tuyển các minh hạng.

**Hướng dẫn:**

\[
a\land\neg c
=(a\land\neg b\land\neg c)
\lor(a\land b\land\neg c)
=m_4\lor m_6.
\]

### Bài 5: Bổ sung biến cho một tuyển

Trên danh sách \((a,b,c)\), biến \(b\lor c\) thành hội các đại hạng.

**Hướng dẫn:**

\[
b\lor c=(a\lor b\lor c)\land(\neg a\lor b\lor c)
=M_0\land M_4.
\]

### Bài 6: Chính tắc hay chỉ là DNF?

Trên ba biến \((a,b,c)\), \((a\land b)\lor(\neg a\land c)\) có là tổng minh hạng chính tắc không?

**Hướng dẫn:** Không. Nó là DNF, nhưng mỗi tích thiếu một biến. Mở rộng được các chỉ số \(1,3,6,7\), nên dạng chính tắc là \(\Sigma m(1,3,6,7)\).

### Bài 7: Hàm hằng

Trên hai biến, viết hàm 1 dưới dạng tổng minh hạng và tích đại hạng.

**Hướng dẫn:**

\[
1=\Sigma m(0,1,2,3)=\Pi M(\varnothing).
\]

### Bài 8: Kiểm tra quy tắc đại hạng

Một lời giải viết \(M_2=x\lor\neg y\) trên thứ tự \((x,y)\). Hãy phát hiện lỗi bằng cách thế đầu vào.

**Hướng dẫn:** Hàng 2 là \((1,0)\). Biểu thức đã viết bằng 1 tại hàng đó, nên không phải đại hạng chỉ số 2. Đại hạng đúng là \(\neg x\lor y\), bằng 0 tại \((1,0)\).

### Bài 9: Số lượng hạng tối đa

Một hàm bốn biến có tối đa bao nhiêu minh hạng trong biểu diễn chính tắc không lặp? Mỗi minh hạng có bao nhiêu literal?

**Hướng dẫn:** Có tối đa \(2^4=16\) minh hạng, mỗi minh hạng có 4 literal. Số lượng thật bằng số hàng đầu ra 1.

Minh hạng và đại hạng biến bảng chân trị thành hai cách biểu diễn có quy tắc rõ ràng. Cố định danh sách biến, dùng đúng quy tắc dấu và chọn đúng các hàng đầu ra giúp tạo biểu thức chính xác; phân biệt tính chính tắc với tối giản giúp lựa chọn biểu diễn phù hợp cho bước tính toán tiếp theo.