# Hiệu đối xứng và các phép biến đổi tập hợp

Khi so sánh hai tập hợp, đôi khi ta không cần biết những phần tử chung hoặc toàn bộ phần tử xuất hiện trong ít nhất một tập. Điều cần tìm là những phần tử xuất hiện trong đúng một trong hai tập. Tập hợp các phần tử như vậy được gọi là **hiệu đối xứng**.

Hiệu đối xứng liên hệ chặt chẽ với phép hợp, phép giao, phép hiệu và phép bù. Nhờ các đẳng thức biến đổi, ta có thể chuyển một biểu thức tập hợp sang dạng dễ tính toán, chứng minh hoặc cài đặt hơn. Trong khoa học máy tính, hiệu đối xứng còn tương ứng với phép XOR trên bit, giúp so sánh trạng thái, phát hiện thay đổi và mô hình hóa thao tác bật/tắt thành viên.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Sau bài học, người học có thể:

- Định nghĩa hiệu đối xứng bằng điều kiện thuộc tập và bằng các phép toán tập hợp.
- Tính hiệu đối xứng của hai hoặc nhiều tập hợp.
- Vận dụng các tính chất giao hoán, kết hợp, phần tử trung hòa và phép triệt tiêu.
- Biến đổi biểu thức tập hợp bằng phép bù, hiệu, hợp và giao.
- Chứng minh đẳng thức tập hợp bằng cách xét phần tử tùy ý.
- Liên hệ hiệu đối xứng với XOR, so sánh dữ liệu và biểu diễn tập bằng bit.

## 1. Ôn lại các phép toán tập hợp

Cho hai tập hợp \(A\) và \(B\) nằm trong một tập nền \(U\). Tập nền xác định phạm vi các phần tử đang xét.

Các phép toán cơ bản:

- **Hợp** \(A\cup B\): gồm các phần tử thuộc \(A\), thuộc \(B\), hoặc thuộc cả hai.
- **Giao** \(A\cap B\): gồm các phần tử đồng thời thuộc \(A\) và \(B\).
- **Hiệu** \(A\setminus B\): gồm các phần tử thuộc \(A\) nhưng không thuộc \(B\).
- **Phần bù** \(A^c\) (hoặc \(U\setminus A\)): gồm các phần tử thuộc \(U\) nhưng không thuộc \(A\).

Với một phần tử tùy ý \(x\in U\), ta có thể diễn đạt các phép toán bằng điều kiện:

\[
\begin{aligned}
x\in A\cup B &\iff (x\in A)\lor(x\in B),\\
x\in A\cap B &\iff (x\in A)\land(x\in B),\\
x\in A\setminus B &\iff (x\in A)\land(x\notin B),\\
x\in A^c &\iff x\notin A.
\end{aligned}
\]

Cách diễn đạt theo phần tử sẽ là công cụ chính để chứng minh các đẳng thức tập hợp ở những phần sau.

## 2. Định nghĩa hiệu đối xứng

**Hiệu đối xứng** của hai tập hợp \(A\) và \(B\), ký hiệu \(A\triangle B\), là tập gồm những phần tử thuộc đúng một trong hai tập.

Có thể viết bằng điều kiện thành viên:

\[
x\in A\triangle B
\iff
(x\in A\land x\notin B)
\lor
(x\in B\land x\notin A).
\]

Từ định nghĩa này, ta có các biểu diễn tương đương:

\[
\boxed{
A\triangle B
=(A\setminus B)\cup(B\setminus A)
}
\]

và:

\[
\boxed{
A\triangle B
=(A\cup B)\setminus(A\cap B)
}
\]

Biểu thức thứ nhất cho thấy hiệu đối xứng là hợp của hai phần hiệu theo hai hướng. Biểu thức thứ hai cho thấy ta lấy tất cả phần tử xuất hiện trong ít nhất một tập rồi loại bỏ những phần tử xuất hiện trong cả hai.

### 2.1. Ví dụ tính trực tiếp

Cho:

\[
A=\{1,2,3,5\},\qquad
B=\{2,4,5,6\}.
\]

Ta có:

\[
A\setminus B=\{1,3\}
\]

và:

\[
B\setminus A=\{4,6\}.
\]

Vì vậy:

\[
A\triangle B=\{1,3,4,6\}.
\]

Có thể kiểm tra bằng hợp và giao:

\[
A\cup B=\{1,2,3,4,5,6\},
\]

\[
A\cap B=\{2,5\}.
\]

Suy ra:

\[
(A\cup B)\setminus(A\cap B)
=\{1,3,4,6\}.
\]

Hai cách tính cho cùng kết quả.

### 2.2. Bảng thành viên

Với mỗi phần tử \(x\), đặt giá trị 1 nếu \(x\) thuộc tập và 0 nếu không thuộc tập. Khi đó:

| \(x\in A\) | \(x\in B\) | \(x\in A\triangle B\) | Giải thích |
|---:|---:|---:|---|
| 0 | 0 | 0 | Không thuộc tập nào |
| 0 | 1 | 1 | Chỉ thuộc \(B\) |
| 1 | 0 | 1 | Chỉ thuộc \(A\) |
| 1 | 1 | 0 | Thuộc cả hai |

Do đó, hiệu đối xứng đúng khi hai giá trị thành viên khác nhau. Đây chính là bảng chân trị của phép XOR.

## 3. Chứng minh các biểu diễn tương đương

Để chứng minh hai tập hợp bằng nhau, ta có thể chứng minh chúng có cùng phần tử. Cụ thể, với mọi \(x\in U\), chứng minh:

\[
x\in X\iff x\in Y.
\]

Ta chứng minh:

\[
A\triangle B=(A\cup B)\setminus(A\cap B).
\]

Lấy một phần tử tùy ý \(x\in U\). Khi đó:

\[
\begin{aligned}
x\in A\triangle B
&\iff (x\in A\land x\notin B)\\
&\qquad\lor(x\in B\land x\notin A)\\
&\iff (x\in A\lor x\in B)\\
&\qquad\land\neg(x\in A\land x\in B)\\
&\iff x\in(A\cup B)\setminus(A\cap B).
\end{aligned}
\]

Vì phép tương đương đúng với mọi \(x\in U\), hai tập hợp bằng nhau.

Cũng có thể chứng minh theo hai chiều:

1. Nếu \(x\in A\triangle B\), thì \(x\) thuộc ít nhất một trong hai tập và không thuộc giao của chúng. Vì vậy \(x\in(A\cup B)\setminus(A\cap B)\).
2. Nếu \(x\in(A\cup B)\setminus(A\cap B)\), thì \(x\) thuộc ít nhất một tập nhưng không thuộc cả hai cùng lúc. Do đó \(x\) thuộc đúng một tập và \(x\in A\triangle B\).

Phương pháp phần tử tùy ý áp dụng được cho nhiều đẳng thức khác, đặc biệt khi biểu thức có nhiều phép hợp, giao, hiệu và bù.

## 4. Các tính chất đại số của hiệu đối xứng

Hiệu đối xứng có nhiều tính chất tương tự phép cộng. Các tính chất này giúp rút gọn biểu thức và chứng minh đẳng thức.

### 4.1. Tính giao hoán

\[
\boxed{A\triangle B=B\triangle A}
\]

Thứ tự hai tập không ảnh hưởng kết quả, vì một phần tử thuộc đúng một trong hai tập dù ta đổi vị trí \(A\) và \(B\).

### 4.2. Tính kết hợp

\[
\boxed{(A\triangle B)\triangle C
=A\triangle(B\triangle C)}
\]

Vì phép toán kết hợp, ta có thể viết gọn:

\[
A\triangle B\triangle C
\]

mà không cần đặt ngoặc để chỉ thứ tự thực hiện.

Một phần tử thuộc \(A\triangle B\triangle C\) khi nó xuất hiện trong một số lẻ các tập trong ba tập \(A,B,C\): một tập hoặc cả ba tập. Nếu nó xuất hiện trong đúng hai tập hoặc không xuất hiện ở tập nào, nó không thuộc kết quả.

### 4.3. Phần tử trung hòa và phép tự triệt tiêu

Tập rỗng \(\varnothing\) là phần tử trung hòa:

\[
\boxed{A\triangle\varnothing=A}
\]

Vì không có phần tử nào thuộc \(\varnothing\), phần tử thuộc \(A\) sẽ thuộc đúng một trong hai tập \(A\) và \(\varnothing\).

Một tập đối xứng với chính nó sẽ triệt tiêu:

\[
\boxed{A\triangle A=\varnothing}
\]

Mỗi phần tử thuộc \(A\) xuất hiện ở cả hai phía, nên không thuộc hiệu đối xứng.

Từ đó:

\[
A\triangle A\triangle B
=\varnothing\triangle B
=B.
\]

Đây là quy tắc hữu ích khi rút gọn biểu thức có các tập lặp lại.

### 4.4. Tính triệt tiêu

Nếu:

\[
A\triangle B=A\triangle C
\]

thì:

\[
B=C.
\]

Có thể chứng minh bằng cách lấy hiệu đối xứng hai vế với \(A\) và dùng tính kết hợp:

\[
\begin{aligned}
A\triangle(A\triangle B)
&=A\triangle(A\triangle C),\\
(A\triangle A)\triangle B
&=(A\triangle A)\triangle C,\\
\varnothing\triangle B
&=\varnothing\triangle C,\\
B&=C.
\end{aligned}
\]

Do đó, phép hiệu đối xứng cho phép khử cùng một tập ở hai vế, tương tự phép cộng có phép cộng nghịch đảo.

### 4.5. Quan hệ với phần bù

Với tập nền \(U\), ta có:

\[
\boxed{A\triangle U=A^c}
\]

vì phần tử thuộc đúng một trong \(A\) và \(U\) chính là phần tử thuộc \(U\) nhưng không thuộc \(A\).

Ngoài ra:

\[
\boxed{A\triangle A^c=U}
\]

vì mỗi phần tử của \(U\) thuộc đúng một trong \(A\) và phần bù của nó.

Khi lấy hai phần bù theo cùng tập nền \(U\), ta còn có:

\[
\boxed{A\triangle B=A^c\triangle B^c}
\]

Thật vậy, một phần tử thuộc đúng một trong hai tập \(A,B\) khi và chỉ khi nó thuộc đúng một trong hai phần bù \(A^c,B^c\).

## 5. Biến đổi tập hợp bằng hợp, giao, hiệu và bù

Các phép toán tập hợp có thể chuyển đổi qua lại bằng những đẳng thức chuẩn. Khi biến đổi, cần giữ nguyên tập nền và thứ tự của phép hiệu.

### 5.1. Biểu diễn hiệu bằng giao và phần bù

\[
\boxed{A\setminus B=A\cap B^c}
\]

Một phần tử thuộc \(A\setminus B\) khi nó thuộc \(A\) và không thuộc \(B\). Đây chính là điều kiện thuộc \(A\cap B^c\).

Từ đẳng thức này, nhiều biểu thức có phép hiệu có thể chuyển thành biểu thức chỉ dùng giao và bù.

Ví dụ:

\[
(A\setminus B)\cap C
=(A\cap B^c)\cap C
=A\cap C\cap B^c.
\]

### 5.2. Các định luật De Morgan

Với phần bù lấy theo cùng tập nền \(U\):

\[
\boxed{(A\cup B)^c=A^c\cap B^c}
\]

\[
\boxed{(A\cap B)^c=A^c\cup B^c}
\]

Định luật thứ nhất nói rằng một phần tử không thuộc hợp khi nó không thuộc \(A\) và cũng không thuộc \(B\). Định luật thứ hai nói rằng một phần tử không thuộc giao \(A\cap B\) khi nó thiếu ít nhất một trong hai điều kiện thuộc \(A\) và \(B\).

Các luật này mở rộng cho nhiều tập:

\[
\left(\bigcup_{i=1}^{n}A_i\right)^c
=\bigcap_{i=1}^{n}A_i^c,
\]

\[
\left(\bigcap_{i=1}^{n}A_i\right)^c
=\bigcup_{i=1}^{n}A_i^c.
\]

### 5.3. Hiệu của một tập với hợp hoặc giao

Các đẳng thức sau thường được dùng khi phân rã điều kiện:

\[
\boxed{A\setminus(B\cup C)
=(A\setminus B)\cap(A\setminus C)}
\]

\[
\boxed{A\setminus(B\cap C)
=(A\setminus B)\cup(A\setminus C)}
\]

Đẳng thức thứ nhất cho biết muốn thuộc \(A\) nhưng không thuộc \(B\cup C\), một phần tử phải thuộc \(A\), đồng thời không thuộc cả \(B\) lẫn \(C\).

Đẳng thức thứ hai cho biết muốn thuộc \(A\) nhưng không thuộc giao \(B\cap C\), phần tử chỉ cần thiếu ít nhất một trong hai điều kiện thuộc \(B\) và \(C\).

### 5.4. Giao phân phối qua hiệu đối xứng

Với mọi tập \(A,B,C\):

\[
\boxed{
A\cap(B\triangle C)
=(A\cap B)\triangle(A\cap C)
}
\]

Cả hai vế đều gồm những phần tử thuộc \(A\) và thuộc đúng một trong \(B,C\).

Đây là một tính chất phân phối hữu ích khi biểu thức có giao và hiệu đối xứng. Không nên tự động thay hiệu đối xứng bằng phép hợp hoặc giao trong những biểu thức khác; cần dựa trên đẳng thức đã được chứng minh.

## 6. Các công thức biến đổi của hiệu đối xứng

Từ định nghĩa và các phép toán cơ bản, ta có thể suy ra nhiều công thức.

### 6.1. Biểu diễn bằng giao và phần bù

\[
\boxed{
A\triangle B
=(A\cap B^c)\cup(A^c\cap B)
}
\]

Hai phần ở vế phải rời nhau: một phần gồm các phần tử chỉ thuộc \(A\), phần còn lại gồm các phần tử chỉ thuộc \(B\).

### 6.2. Biểu diễn bằng hợp và giao

\[
\boxed{
A\triangle B
=(A\cup B)\cap(A\cap B)^c
}
\]

Công thức này tương đương với:

\[
(A\cup B)\setminus(A\cap B).
\]

Nó phù hợp khi biểu thức đang có sẵn hợp và giao.

### 6.3. Phần bù của hiệu đối xứng

\[
\boxed{
(A\triangle B)^c
=(A\cap B)\cup(A^c\cap B^c)
}
\]

Phần tử không thuộc hiệu đối xứng khi nó thuộc cả hai tập hoặc không thuộc tập nào. Vì vậy, phần bù của hiệu đối xứng là hợp của giao hai tập và giao hai phần bù.

### 6.4. Hiệu đối xứng với ba tập

Nhờ tính kết hợp:

\[
A\triangle B\triangle C
\]

có thể hiểu là tập gồm các phần tử thuộc một hoặc ba trong ba tập. Công thức tổng quát cho \(n\) tập là:

\[
x\in A_1\triangle A_2\triangle\cdots\triangle A_n
\]

khi và chỉ khi \(x\) thuộc một số lẻ trong các tập \(A_1,\ldots,A_n\).

Vì vậy, hiệu đối xứng nhiều tập biểu diễn tính chẵn lẻ của số lần xuất hiện.

## 7. Ví dụ biến đổi biểu thức tập hợp

Cho ba tập:

\[
A=\{1,2,3,4\},\quad
B=\{3,4,5\},\quad
C=\{2,4,6\}.
\]

Ta cần tính:

\[
(A\triangle B)\cap C.
\]

Trước hết:

\[
A\setminus B=\{1,2\},
\qquad
B\setminus A=\{5\}.
\]

Do đó:

\[
A\triangle B=\{1,2,5\}.
\]

Suy ra:

\[
(A\triangle B)\cap C
=\{1,2,5\}\cap\{2,4,6\}
=\{2\}.
\]

Có thể dùng tính phân phối đã nêu:

\[
\begin{aligned}
(A\triangle B)\cap C
&=(A\cap C)\triangle(B\cap C),\\
A\cap C&=\{2,4\},\\
B\cap C&=\{4\},\\
(A\cap C)\triangle(B\cap C)&=\{2\}.
\end{aligned}
\]

Hai cách biến đổi cho cùng kết quả.

### 7.1. Rút gọn biểu thức

Rút gọn:

\[
(A\triangle B)\triangle A.
\]

Dùng tính kết hợp và giao hoán:

\[
\begin{aligned}
(A\triangle B)\triangle A
&=A\triangle B\triangle A\\
&=A\triangle A\triangle B\\
&=\varnothing\triangle B\\
&=B.
\end{aligned}
\]

Do đó:

\[
\boxed{(A\triangle B)\triangle A=B}
\]

Kết quả cho thấy khi một tập xuất hiện hai lần trong hiệu đối xứng, hai lần xuất hiện đó triệt tiêu nhau.

### 7.2. Nhận biết đẳng thức không đúng

Không phải mọi tính chất quen thuộc của hợp và giao đều đúng với hiệu đối xứng.

Chẳng hạn, nói chung:

\[
A\triangle B\ne A\cup B.
\]

Chọn \(A=\{1,2\}\), \(B=\{2,3\}\):

\[
A\triangle B=\{1,3\},\qquad
A\cup B=\{1,2,3\}.
\]

Hai kết quả khác nhau vì phần tử chung 2 bị loại khỏi hiệu đối xứng.

Tương tự, phép hiệu đối xứng không có tính lũy đẳng:

\[
A\triangle A=\varnothing
\]

trong khi:

\[
A\cup A=A,\qquad A\cap A=A.
\]

Khi biến đổi biểu thức, cần dùng đúng tính chất của từng phép toán.

## 8. Lực lượng của hiệu đối xứng

Nếu \(A\) và \(B\) là các tập hữu hạn, số phần tử của hiệu đối xứng được tính bằng:

\[
\boxed{
|A\triangle B|
=|A|+|B|-2|A\cap B|
}
\]

Giải thích: hợp có lực lượng:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Hiệu đối xứng loại bỏ toàn bộ phần giao khỏi hợp, nên trừ thêm \(|A\cap B|\):

\[
|A\triangle B|
=|A\cup B|-|A\cap B|.
\]

Kết hợp hai công thức thu được đẳng thức trên.

Ví dụ, nếu:

\[
|A|=12,\quad |B|=9,\quad |A\cap B|=4
\]

thì:

\[
|A\triangle B|=12+9-2\cdot4=13.
\]

Cũng có thể tính từ hai phần rời nhau:

\[
|A\triangle B|
=|A\setminus B|+|B\setminus A|.
\]

### 8.1. Khoảng cách giữa hai tập hữu hạn

Với các tập hữu hạn, có thể định nghĩa:

\[
d(A,B)=|A\triangle B|.
\]

Đây là một khoảng cách trên họ các tập hữu hạn:

- \(d(A,B)\geq0\).
- \(d(A,B)=0\) khi và chỉ khi \(A=B\).
- \(d(A,B)=d(B,A)\).
- \(d(A,C)\leq d(A,B)+d(B,C)\).

Ý nghĩa trực quan: \(d(A,B)\) đếm số phần tử cần thêm hoặc loại bỏ để biến trạng thái thành viên của \(A\) thành trạng thái thành viên của \(B\). Khoảng cách này hữu ích khi so sánh tập tính năng, tập quyền hoặc tập cạnh của hai đồ thị.

## 9. Hiệu đối xứng và XOR trong khoa học máy tính

Phép XOR (exclusive OR) trả về đúng khi hai bit khác nhau. Bảng chân trị của XOR giống hệt bảng thành viên của hiệu đối xứng:

| Bit \(a\) | Bit \(b\) | \(a\oplus b\) |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

Nếu biểu diễn tập con của một tập nền hữu hạn \(U=\{u_1,\ldots,u_n\}\) bằng vector bit, mỗi vị trí bằng 1 khi phần tử tương ứng thuộc tập và bằng 0 nếu không thuộc tập, thì:

\[
\operatorname{bits}(A\triangle B)
=\operatorname{bits}(A)\oplus\operatorname{bits}(B).
\]

### 9.1. Ví dụ biểu diễn bằng bit

Cho tập nền:

\[
U=\{a,b,c,d,e\}.
\]

Giả sử:

\[
A=\{a,c,e\},\qquad B=\{b,c,d\}.
\]

Theo thứ tự \(a,b,c,d,e\), ta có:

\[
\operatorname{bits}(A)=10101,
\]

\[
\operatorname{bits}(B)=01110.
\]

XOR từng vị trí:

\[
10101\oplus01110=11011.
\]

Vector kết quả biểu diễn tập:

\[
A\triangle B=\{a,b,d,e\}.
\]

Phần tử \(c\) xuất hiện trong cả hai tập nên hai bit 1 triệt tiêu thành 0.

### 9.2. Cài đặt với kiểu tập hợp

Trong Python, kiểu tập hợp hỗ trợ hiệu đối xứng bằng toán tử XOR hoặc phương thức symmetric_difference:

~~~python
A = {1, 2, 3, 5}
B = {2, 4, 5, 6}

print(A ^ B)
# {1, 3, 4, 6}

print(A.symmetric_difference(B))
# {1, 3, 4, 6}
~~~

Các phép toán liên quan:

~~~python
print(A | B)  # Hợp
print(A & B)  # Giao
print(A - B)  # Hiệu A trừ B
print(A ^ B)  # Hiệu đối xứng
~~~

Thứ tự của phép hiệu có ý nghĩa: A trừ B có thể khác B trừ A. Trong khi đó, hiệu đối xứng có tính giao hoán nên A XOR B và B XOR A cho cùng một tập.

### 9.3. Ứng dụng thực tế

- **So sánh hai phiên bản cấu hình:** hiệu đối xứng cho biết các khóa hoặc tùy chọn chỉ xuất hiện ở một phiên bản.
- **Phát hiện thay đổi thành viên:** so sánh hai tập người dùng, quyền truy cập hoặc tính năng để tìm phần được thêm hoặc bị loại bỏ.
- **Đồ thị:** nếu biểu diễn cạnh bằng tập hợp, hiệu đối xứng của hai tập cạnh cho biết các cạnh khác nhau giữa hai đồ thị.
- **Mặt nạ bit:** XOR bật/tắt bit; XOR cùng một mặt nạ hai lần đưa trạng thái trở lại ban đầu.
- **Kiểm tra chẵn lẻ:** XOR nhiều bit bằng 1 khi có số bit 1 lẻ, tương ứng với hiệu đối xứng của nhiều tập.

Cần phân biệt hiệu đối xứng với phép hợp khi so sánh phiên bản. Hợp cho biết mọi phần tử xuất hiện ở ít nhất một phiên bản; hiệu đối xứng chỉ giữ những phần tử có trạng thái thành viên thay đổi giữa hai phiên bản.

## 10. Quy trình giải bài toán biến đổi tập hợp

Khi gặp biểu thức phức hợp, có thể áp dụng các bước sau:

1. **Xác định tập nền:** làm rõ miền chứa các phần tử và phạm vi của phép bù.
2. **Nhận diện phép toán:** phân biệt hợp, giao, hiệu, bù và hiệu đối xứng.
3. **Chuyển về điều kiện thành viên:** viết \(x\in A\), \(x\notin A\) và các phép logic tương ứng.
4. **Chọn luật biến đổi:** dùng De Morgan, \(A\setminus B=A\cap B^c\), tính kết hợp, giao hoán hoặc các tính chất của hiệu đối xứng.
5. **Giữ đúng thứ tự phép hiệu:** \(A\setminus B\) không nhất thiết bằng \(B\setminus A\).
6. **Kiểm tra bằng phần tử hoặc ví dụ hữu hạn:** xác nhận các bước biến đổi và phát hiện nhầm lẫn.
7. **Trình bày phạm vi:** nêu rõ đẳng thức đúng với mọi tập trong tập nền đang xét hay chỉ đúng khi có điều kiện bổ sung.

Khi chứng minh một đẳng thức, phương pháp phần tử tùy ý thường đáng tin cậy: lấy \(x\) bất kỳ và biến đổi điều kiện thành viên từ vế trái sang vế phải. Khi tính một ví dụ hữu hạn, có thể liệt kê các phần tử hoặc dùng vector bit để kiểm tra.

## 11. Những nhầm lẫn thường gặp

**Nhầm hiệu đối xứng với hợp.** Hợp giữ cả phần tử chung; hiệu đối xứng loại bỏ phần giao.

**Nhầm hiệu đối xứng với hiệu thông thường.** \(A\setminus B\) chỉ lấy phần tử thuộc \(A\) mà không thuộc \(B\), còn \(A\triangle B\) lấy cả phần chỉ thuộc \(A\) và phần chỉ thuộc \(B\).

**Cho rằng phép hiệu có tính giao hoán.** Nói chung \(A\setminus B\ne B\setminus A\). Hiệu đối xứng mới có tính giao hoán.

**Quên tập nền khi lấy phần bù.** \(A^c\) luôn được hiểu tương đối với một tập nền \(U\). Thay đổi \(U\) có thể thay đổi phần bù.

**Dùng sai định luật De Morgan.** Phần bù của hợp là giao các phần bù; phần bù của giao là hợp các phần bù.

**Cho rằng \(A\triangle A=A\).** Hiệu đối xứng của một tập với chính nó là tập rỗng, vì mỗi phần tử xuất hiện hai lần và bị triệt tiêu.

**Dùng phép biến đổi chưa được chứng minh.** Khi không chắc một đẳng thức đúng, hãy thử một ví dụ nhỏ để tìm lỗi, sau đó chứng minh hoặc bác bỏ bằng điều kiện thành viên.

## 12. Bài tập tự kiểm tra

**Bài 1 — Tính hiệu đối xứng.** Cho \(A=\{1,2,4,6\}\) và \(B=\{2,3,6,7\}\). Tính \(A\triangle B\) bằng hai cách: hợp hai hiệu và hợp trừ giao.

**Bài 2 — Chứng minh tính giao hoán.** Dùng định nghĩa thành viên để chứng minh:

\[
A\triangle B=B\triangle A.
\]

**Bài 3 — Rút gọn.** Rút gọn biểu thức:

\[
A\triangle B\triangle A\triangle C\triangle C.
\]

**Bài 4 — Biến đổi hiệu.** Chứng minh:

\[
A\setminus(B\cup C)
=(A\setminus B)\cap(A\setminus C).
\]

**Bài 5 — Lực lượng.** Cho \(|A|=15\), \(|B|=11\), \(|A\cap B|=6\). Tính \(|A\triangle B|\).

**Bài 6 — Phần bù.** Chứng minh với tập nền \(U\):

\[
A\triangle U=A^c.
\]

**Bài 7 — XOR.** Với vector bit \(A=11010\), \(B=01100\), hãy tính \(A\oplus B\) và diễn giải vị trí nào có trạng thái thành viên khác nhau.

**Bài 8 — Nhận diện điều kiện.** Khi nào \(A\triangle B=A\cup B\)? Hãy phát biểu điều kiện cần và đủ.

**Bài 9 — Khoảng cách tập hợp.** Cho \(A=\{a,b,c\}\), \(B=\{b,d\}\). Tính \(d(A,B)=|A\triangle B|\) và giải thích ý nghĩa.

**Đáp án gợi ý:**

1. \(A\setminus B=\{1,4\}\), \(B\setminus A=\{3,7\}\), nên \(A\triangle B=\{1,3,4,7\}\). Mặt khác \(A\cup B=\{1,2,3,4,6,7\}\), \(A\cap B=\{2,6\}\); lấy hợp trừ giao cũng được \(\{1,3,4,7\}\).
2. Từ định nghĩa, điều kiện “\(x\) thuộc đúng một trong \(A,B\)” không thay đổi khi đổi thứ tự hai tập.
3. Do \(A\triangle A=\varnothing\), \(C\triangle C=\varnothing\) và \(\varnothing\triangle B=B\), kết quả là \(B\).
4. Một phần tử thuộc vế trái khi nó thuộc \(A\), không thuộc \(B\) và không thuộc \(C\). Đây cũng chính là điều kiện thuộc vế phải.
5. \(15+11-2\cdot6=14\).
6. Một phần tử thuộc \(A\triangle U\) khi nó thuộc \(U\) nhưng không thuộc \(A\), tức thuộc \(A^c\).
7. \(11010\oplus01100=10110\). Các vị trí 1, 3 và 4 có hai bit khác nhau theo thứ tự đã cho.
8. Khi và chỉ khi \(A\cap B=\varnothing\). Nếu hai tập rời nhau thì không có phần tử chung để bị loại khỏi hợp.
9. \(A\triangle B=\{a,c,d\}\), nên \(d(A,B)=3\). Có ba phần tử có trạng thái thành viên khác nhau giữa hai tập.

## 13. Kết luận học tập

Hiệu đối xứng \(A\triangle B\) gồm những phần tử thuộc đúng một trong hai tập. Nó có thể được biểu diễn bằng hợp của hai hiệu, hoặc bằng hợp trừ giao. Các tính chất giao hoán, kết hợp, phần tử trung hòa và tự triệt tiêu giúp rút gọn biểu thức; các luật De Morgan và công thức hiệu bằng giao với phần bù hỗ trợ biến đổi những biểu thức tập hợp phức hợp.

Trong khoa học máy tính, hiệu đối xứng tương ứng với XOR: một bit kết quả bằng 1 khi hai trạng thái thành viên khác nhau. Nhờ đó, khái niệm này được dùng để so sánh phiên bản, phát hiện thay đổi, xử lý mặt nạ bit và đo khoảng cách giữa các tập hữu hạn. Khi giải bài toán, hãy xác định tập nền, miền và điều kiện thành viên trước khi áp dụng các đẳng thức biến đổi.
