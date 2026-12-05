# Tập giá trị Boolean và các tiên đề đại số

Đại số Boolean là một cấu trúc đại số dùng để mô tả các phép kết hợp, giao và phủ định trên những giá trị chỉ có hai trạng thái logic. Trong mô hình cơ bản, hai giá trị là \(0\) và \(1\), tương ứng với sai và đúng. Tuy nhiên, đại số Boolean không chỉ là bảng chân trị của hai giá trị; nó là một hệ thống tiên đề tổng quát có thể được xây dựng trên tập hợp, tập con, điều kiện logic và mạch số.

Một đại số Boolean gồm một tập \(B\), hai phép toán hai ngôi thường ký hiệu \(\vee\) và \(\wedge\), một phép bù một ngôi ký hiệu \(\neg\), cùng hai phần tử đặc biệt \(0\) và \(1\). Các tiên đề quy định cách những phép toán này tương tác. Từ đó ta suy ra các luật như hấp thụ, De Morgan, lũy đẳng và đối ngẫu.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, đại số Boolean giúp biểu diễn điều kiện trong chương trình, đơn giản hóa biểu thức logic và mô hình hóa mạch số. Bài học này xác định tập giá trị Boolean, phát biểu các tiên đề đại số, xây dựng ví dụ trên hai giá trị và tập hợp, rồi giải thích những tính chất được suy ra từ hệ tiên đề.

## 1. Tập giá trị Boolean

Trong mô hình Boolean cơ bản, tập giá trị là:

\[
\mathbb{B}=\{0,1\}
\]

Ta quy ước:

- \(0\): sai (false).
- \(1\): đúng (true).

Đây là ký hiệu đại số. Trong chương trình, hai giá trị này có thể được biểu diễn bằng false và true, hoặc bằng bit 0 và bit 1.

Ba phép toán cơ bản:

**Phép OR**, ký hiệu \(\vee\):

\[
x\vee y
\]

cho kết quả 1 nếu ít nhất một trong hai đầu vào bằng 1.

**Phép AND**, ký hiệu \(\wedge\):

\[
x\wedge y
\]

cho kết quả 1 chỉ khi cả hai đầu vào đều bằng 1.

**Phép NOT**, ký hiệu \(\neg x\):

đảo giá trị Boolean: \(\neg0=1\) và \(\neg1=0\).

### 1.1. Bảng chân trị của các phép toán

| \(x\) | \(y\) | \(x\vee y\) | \(x\wedge y\) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 1 | 1 |

| \(x\) | \(\neg x\) |
|---:|---:|
| 0 | 1 |
| 1 | 0 |

Bảng chân trị xác định đầy đủ các phép toán trên tập \(\mathbb{B}\). Với các biểu thức có nhiều biến, ta có thể áp dụng các phép toán từng bước hoặc lập bảng chân trị gồm mọi tổ hợp giá trị đầu vào.

### 1.2. Các hằng Boolean

Hai hằng \(0\) và \(1\) có vai trò riêng trong đại số Boolean:

- \(0\) là phần tử trung hòa của phép OR: \(x\vee0=x\).
- \(1\) là phần tử trung hòa của phép AND: \(x\wedge1=x\).
- \(1\) thống trị phép OR: \(x\vee1=1\).
- \(0\) thống trị phép AND: \(x\wedge0=0\).

Không nên nhầm hằng \(0,1\) với biến Boolean. Biến \(x\) có thể nhận một trong hai giá trị; còn \(0\) và \(1\) là hai phần tử cố định của cấu trúc.

## 2. Định nghĩa đại số Boolean

Một **đại số Boolean** là một cấu trúc:

\[
(B,\vee,\wedge,\neg,0,1)
\]

trong đó:

- \(B\) là tập không rỗng.
- \(\vee:B\times B\to B\) là phép join.
- \(\wedge:B\times B\to B\) là phép meet.
- \(\neg:B\to B\) là phép bù.
- \(0,1\in B\) là hai phần tử đặc biệt.

Các phép toán phải thỏa mãn những tiên đề dưới đây với mọi \(x,y,z\in B\). Cách định nghĩa tương đương là một đại số Boolean chính là một dàn phân phối bị chặn mà mỗi phần tử có phần tử bù. Một số giáo trình yêu cầu thêm \(0\ne1\) để loại trường hợp đại số chỉ có một phần tử; khi không thêm điều kiện này, cấu trúc suy biến một phần tử vẫn được chấp nhận.

### 2.1. Tính đóng

Với mọi \(x,y\in B\):

\[
x\vee y\in B,\qquad x\wedge y\in B
\]

Với mọi \(x\in B\):

\[
\neg x\in B
\]

Kết quả của mỗi phép toán vẫn nằm trong tập \(B\). Đây là điều kiện để các phép toán có thể được áp dụng lặp lại trong cùng một cấu trúc.

### 2.2. Tính giao hoán

\[
x\vee y=y\vee x
\]

\[
x\wedge y=y\wedge x
\]

Đổi thứ tự hai toán hạng không làm thay đổi kết quả của OR hoặc AND.

### 2.3. Tính kết hợp

\[
(x\vee y)\vee z=x\vee(y\vee z)
\]

\[
(x\wedge y)\wedge z=x\wedge(y\wedge z)
\]

Có thể thay đổi cách đặt ngoặc trong chuỗi OR hoặc chuỗi AND mà không làm thay đổi kết quả.

### 2.4. Tính phân phối

Hai phép toán phân phối đối với nhau:

\[
x\wedge(y\vee z)
=(x\wedge y)\vee(x\wedge z)
\]

\[
x\vee(y\wedge z)
=(x\vee y)\wedge(x\vee z)
\]

Đại số Boolean có cả hai luật phân phối. Đây là điểm quan trọng khi biến đổi biểu thức logic và rút gọn mạch số.

### 2.5. Phần tử trung hòa

Với mọi \(x\in B\):

\[
x\vee0=x
\]

\[
x\wedge1=x
\]

Phần tử \(0\) là đơn vị của phép OR, còn \(1\) là đơn vị của phép AND.

### 2.6. Phần tử bù

Với mọi \(x\in B\):

\[
x\vee\neg x=1
\]

\[
x\wedge\neg x=0
\]

Phần tử \(\neg x\) được gọi là phần bù của \(x\). Kết hợp \(x\) với phần bù bằng OR cho giá trị lớn nhất \(1\); kết hợp bằng AND cho giá trị nhỏ nhất \(0\).

Các tiên đề này cùng xác định cấu trúc Boolean. Từ chúng có thể suy ra những luật đại số quen thuộc, thay vì phải lập bảng chân trị lại cho từng phép biến đổi.

## 3. Hấp thụ và các luật cơ bản được suy ra

Ngoài các tiên đề, một số đẳng thức quan trọng có thể được chứng minh từ chúng.

### 3.1. Luật hấp thụ

\[
x\vee(x\wedge y)=x
\]

\[
x\wedge(x\vee y)=x
\]

Trong cách hiểu logic, \(x\) OR với điều kiện \(x\) AND \(y\) vẫn tương đương \(x\). Tương tự, \(x\) AND với điều kiện \(x\) OR \(y\) cũng tương đương \(x\).

### 3.2. Luật lũy đẳng

\[
x\vee x=x
\]

\[
x\wedge x=x
\]

Lặp lại cùng một điều kiện không làm thay đổi kết quả. Chẳng hạn, \(x\land x\) tương đương \(x\).

### 3.3. Luật thống trị

\[
x\vee1=1
\]

\[
x\wedge0=0
\]

Chỉ cần một toán hạng của OR là đúng thì toàn biểu thức đúng. Chỉ cần một toán hạng của AND là sai thì toàn biểu thức sai.

### 3.4. Luật bù của các hằng

\[
\neg0=1,\qquad\neg1=0
\]

Điều này cũng phù hợp với bảng chân trị của NOT.

### 3.5. Luật phủ định kép

\[
\neg(\neg x)=x
\]

Phủ định hai lần đưa giá trị trở về trạng thái ban đầu.

### 3.6. Tính duy nhất của phần bù

Trong một đại số Boolean, mỗi phần tử chỉ có một phần bù. Giả sử \(y\) và \(z\) đều là phần bù của \(x\), tức:

\[
x\vee y=1,\quad x\wedge y=0
\]

\[
x\vee z=1,\quad x\wedge z=0
\]

Khi đó:

\[
\begin{aligned}
y
&=y\wedge1\\
&=y\wedge(x\vee z)\\
&=(y\wedge x)\vee(y\wedge z)\\
&=0\vee(y\wedge z)\\
&=y\wedge z
\end{aligned}
\]

Tương tự, \(z=y\wedge z\). Do đó \(y=z\). Vì vậy ký hiệu \(\neg x\) xác định duy nhất phần bù của \(x\).

## 4. Luật De Morgan

Hai luật De Morgan trong đại số Boolean là:

\[
\boxed{\neg(x\vee y)=\neg x\wedge\neg y}
\]

\[
\boxed{\neg(x\wedge y)=\neg x\vee\neg y}
\]

Phủ định của OR trở thành AND của các phủ định; phủ định của AND trở thành OR của các phủ định.

Có thể chứng minh luật thứ nhất bằng tính duy nhất của phần bù. Đặt \(z=\neg x\wedge\neg y\). Theo tính phân phối và các tiên đề phần bù:

\[
\begin{aligned}
(x\vee y)\wedge z
&=(x\vee y)\wedge(\neg x\wedge\neg y)\\
&=(x\wedge\neg x\wedge\neg y)\vee
  (y\wedge\neg x\wedge\neg y)\\
&=0
\end{aligned}
\]

Mặt khác, dùng tính phân phối:

\[
\begin{aligned}
(x\vee y)\vee z
&=(x\vee y)\vee(\neg x\wedge\neg y)\\
&=(x\vee y\vee\neg x)\wedge
  (x\vee y\vee\neg y)\\
&=1\wedge1=1
\end{aligned}
\]

Vậy \(z\) là phần bù của \(x\vee y\). Do phần bù là duy nhất, \(\neg(x\vee y)=\neg x\wedge\neg y\). Luật thứ hai là đẳng thức đối ngẫu của luật thứ nhất.

Ví dụ, nếu \(x\) là điều kiện “người dùng đang hoạt động” và \(y\) là điều kiện “người dùng đã xác thực”, thì:

\[
\neg(x\vee y)=\neg x\wedge\neg y
\]

có nghĩa là người dùng vừa không hoạt động, vừa chưa xác thực.

Còn:

\[
\neg(x\wedge y)=\neg x\vee\neg y
\]

có nghĩa là ít nhất một trong hai điều kiện không đúng.

Các luật De Morgan đặc biệt hữu ích khi đẩy phép phủ định vào bên trong biểu thức, chuẩn hóa điều kiện và chuyển đổi giữa cổng logic.

## 5. Nguyên lý đối ngẫu

Đại số Boolean có **nguyên lý đối ngẫu**. Nếu một đẳng thức đúng trong mọi đại số Boolean, ta có thể tạo ra đẳng thức đối ngẫu bằng cách:

- Đổi \(\vee\) thành \(\wedge\).
- Đổi \(\wedge\) thành \(\vee\).
- Đổi \(0\) thành \(1\).
- Đổi \(1\) thành \(0\).
- Giữ nguyên biến và phép bù.

Đẳng thức đối ngẫu cũng đúng.

Ví dụ, từ luật trung hòa:

\[
x\vee0=x
\]

ta đổi \(\vee\leftrightarrow\wedge\) và \(0\leftrightarrow1\), thu được:

\[
x\wedge1=x
\]

Từ luật thống trị:

\[
x\vee1=1
\]

ta thu được luật đối ngẫu:

\[
x\wedge0=0
\]

Nguyên lý đối ngẫu giúp ghi nhớ các luật theo cặp và kiểm tra một số phép biến đổi. Khi áp dụng, phải thay thế đồng bộ toàn bộ biểu thức. Đối ngẫu không phải là phép phủ định: nó đổi hai phép toán và hai hằng, còn phép bù vẫn được giữ nguyên.

## 6. Đại số Boolean hai phần tử

Ví dụ cơ bản nhất là:

\[
B=\{0,1\}
\]

với \(\vee,\wedge,\neg\) được xác định bởi bảng chân trị ở phần đầu.

Ta kiểm tra các tiên đề:

- OR và AND luôn trả về 0 hoặc 1, nên có tính đóng.
- Hai phép toán đều giao hoán và kết hợp.
- Hai phép toán phân phối đối với nhau theo bảng chân trị.
- \(x\vee0=x\) và \(x\wedge1=x\).
- \(x\vee\neg x=1\) và \(x\wedge\neg x=0\).

Do đó \(\{0,1\}\) với ba phép toán trên là một đại số Boolean.

Đây là mô hình được dùng trực tiếp trong logic mệnh đề và mạch số. Tuy nhiên, đại số Boolean tổng quát có thể có nhiều hơn hai phần tử; các tiên đề không yêu cầu tập \(B\) chỉ gồm 0 và 1.

## 7. Đại số Boolean của các tập con

Cho tập nền \(U\). Tập tất cả các tập con của \(U\), ký hiệu \(\mathcal{P}(U)\), tạo thành một đại số Boolean với các phép toán:

\[
A\vee B=A\cup B
\]

\[
A\wedge B=A\cap B
\]

\[
\neg A=U\setminus A
\]

\[
0=\varnothing,\qquad1=U
\]

Ở đây \(0\) và \(1\) là tên gọi trừu tượng cho phần tử nhỏ nhất và lớn nhất của đại số; chúng tương ứng với tập rỗng và tập nền.

### 7.1. Kiểm tra các tiên đề qua tập hợp

Với mọi \(A,B,C\subseteq U\):

- Hợp và giao vẫn là tập con của \(U\), nên có tính đóng.
- Hợp và giao có tính giao hoán và kết hợp.
- Hợp phân phối đối với giao, giao phân phối đối với hợp.
- \(A\cup\varnothing=A\), \(A\cap U=A\).
- \(A\cup(U\setminus A)=U\), \(A\cap(U\setminus A)=\varnothing\).

Vì vậy \((\mathcal{P}(U),\cup,\cap,\text{phần bù},\varnothing,U)\) là đại số Boolean.

Ví dụ, cho:

\[
U=\{a,b,c\}
\]

và:

\[
A=\{a,b\},\qquad B=\{b,c\}
\]

Ta có:

\[
A\vee B=A\cup B=\{a,b,c\}=U
\]

\[
A\wedge B=A\cap B=\{b\}
\]

\[
\neg A=U\setminus A=\{c\}
\]

Khi đó:

\[
A\vee\neg A=U,\qquad A\wedge\neg A=\varnothing
\]

Đây chính là hai tiên đề phần bù được thể hiện bằng tập hợp.

### 7.2. Số phần tử của đại số tập con hữu hạn

Nếu \(U\) có \(n\) phần tử, thì \(\mathcal{P}(U)\) có \(2^n\) tập con. Vì vậy đại số Boolean này có \(2^n\) phần tử.

Ví dụ, nếu \(U=\{a,b,c\}\), tập lũy thừa có \(2^3=8\) phần tử. Mỗi tập con tương ứng với một cách gán \(n\) bit: bit bằng 1 nếu phần tử tương ứng được chọn, và bằng 0 nếu không được chọn.

Điều này tạo mối liên hệ trực tiếp giữa đại số Boolean, vector bit và biểu diễn tập hợp trong máy tính.

## 8. Thứ tự trong đại số Boolean

Các phép toán Boolean xác định một quan hệ thứ tự tự nhiên. Ta định nghĩa:

\[
x\le y\iff x\wedge y=x
\]

Điều này tương đương với:

\[
x\le y\iff x\vee y=y
\]

Trong đại số Boolean hai phần tử, thứ tự là \(0\le1\).

Trong đại số tập con:

\[
A\le B\iff A\subseteq B
\]

Vì:

\[
A\cap B=A\iff A\subseteq B
\]

và:

\[
A\cup B=B\iff A\subseteq B
\]

Theo quan hệ này:

- \(0\) là phần tử nhỏ nhất: \(0\le x\).
- \(1\) là phần tử lớn nhất: \(x\le1\).
- \(x\wedge y\) là cận dưới lớn nhất của \(x,y\).
- \(x\vee y\) là cận trên bé nhất của \(x,y\).

Do đó, một đại số Boolean cũng là một dàn phân phối bị chặn, trong đó mỗi phần tử có phần bù.

### 8.1. Ý nghĩa theo thông tin và tập quyền

Nếu \(A\le B\) biểu thị \(A\subseteq B\), ta có thể hiểu \(B\) chứa ít nhất các phần tử mà \(A\) có. Join kết hợp hai tập bằng hợp; meet giữ lại phần chung. Trong mô hình quyền truy cập, join có thể biểu diễn việc gộp quyền, còn meet biểu diễn các quyền chung.

Ý nghĩa cụ thể của thứ tự phụ thuộc vào mô hình. Điều quan trọng là định nghĩa thứ tự nhất quán với phép meet hoặc join đang dùng.

## 9. Rút gọn biểu thức Boolean

Các tiên đề và luật suy ra cho phép rút gọn biểu thức mà không cần lập bảng chân trị cho mọi trường hợp.

### 9.1. Ví dụ dùng luật hấp thụ

Rút gọn:

\[
x\vee(x\wedge y)
\]

Theo luật hấp thụ:

\[
x\vee(x\wedge y)=x
\]

Vì vậy điều kiện ban đầu tương đương chỉ với \(x\).

### 9.2. Ví dụ dùng phân phối và phần bù

Rút gọn:

\[
(x\wedge y)\vee(x\wedge\neg y)
\]

Dùng luật phân phối ngược:

\[
=x\wedge(y\vee\neg y)
\]

Dùng luật phần bù:

\[
=x\wedge1
\]

Dùng luật trung hòa:

\[
=x
\]

Vậy:

\[
(x\wedge y)\vee(x\wedge\neg y)=x
\]

Diễn giải: nếu \(x\) đúng, thì \(y\) hoặc phủ định của \(y\) luôn đúng; do đó biểu thức chỉ còn phụ thuộc vào \(x\).

### 9.3. Ví dụ phủ định điều kiện

Xét:

\[
\neg((x\wedge y)\vee z)
\]

Dùng De Morgan:

\[
=\neg(x\wedge y)\wedge\neg z
\]

Tiếp tục dùng De Morgan:

\[
=(\neg x\vee\neg y)\wedge\neg z
\]

Biểu thức cuối tương đương với điều kiện: \(z\) sai, đồng thời \(x\) sai hoặc \(y\) sai.

Khi rút gọn, nên ghi rõ luật ở từng bước để người đọc kiểm tra được phép biến đổi.

## 10. Biểu thức Boolean và mạch logic

Trong mạch số, các giá trị Boolean được biểu diễn bằng mức logic thấp và cao, thường tương ứng với bit 0 và bit 1. Các phép toán đại số Boolean được hiện thực bằng cổng logic:

- Cổng OR thực hiện \(x\vee y\).
- Cổng AND thực hiện \(x\wedge y\).
- Cổng NOT thực hiện \(\neg x\).

Một biểu thức Boolean mô tả hàm đầu ra của mạch. Ví dụ:

\[
F=(A\wedge B)\vee C
\]

có thể được thực hiện bằng cách đưa \(A,B\) vào cổng AND, rồi đưa kết quả cùng \(C\) vào cổng OR.

~~~text
A ----\
       AND ----\
B ----/         OR ---- F
C --------------/
~~~

Nếu rút gọn biểu thức thành dạng tương đương, ta có thể thay mạch bằng một cấu trúc khác nhưng vẫn giữ nguyên đầu ra với mọi tổ hợp đầu vào.

Chẳng hạn:

\[
F=(A\wedge B)\vee(A\wedge\neg B)
\]

rút gọn thành:

\[
F=A
\]

Mạch phức tạp gồm AND, NOT và OR có thể được thay bằng đường nối trực tiếp từ \(A\) đến đầu ra, vì hai biểu thức có cùng giá trị trong mọi trường hợp.

Trong thiết kế thực tế, số lượng cổng, độ sâu logic, độ trễ, công suất và khả năng triển khai trên công nghệ cụ thể còn ảnh hưởng đến lựa chọn mạch. Tương đương đại số là điều kiện để thay thế biểu thức mà vẫn bảo toàn chức năng logic.

## 11. Đại số Boolean trong điều kiện chương trình

Một điều kiện trong chương trình thường được cấu tạo từ các biểu thức đúng/sai. Ví dụ:

~~~text
canAccess = isActive AND (isOwner OR isAdmin)
~~~

Gọi:

- \(A\): tài khoản đang hoạt động.
- \(O\): người dùng là chủ sở hữu.
- \(D\): người dùng là quản trị viên.

Điều kiện được biểu diễn:

\[
Access=A\wedge(O\vee D)
\]

Dùng luật phân phối:

\[
Access=(A\wedge O)\vee(A\wedge D)
\]

Hai biểu thức tương đương. Dạng đầu thể hiện điều kiện chung “đang hoạt động” và một trong hai vai trò; dạng sau tách thành hai nhánh.

Phủ định điều kiện truy cập:

\[
\neg Access=\neg(A\wedge(O\vee D))
\]

Dùng De Morgan:

\[
\neg Access=\neg A\vee\neg(O\vee D)
\]

Tiếp tục:

\[
\neg Access=\neg A\vee(\neg O\wedge\neg D)
\]

Nghĩa là tài khoản không hoạt động, hoặc người dùng vừa không phải chủ sở hữu vừa không phải quản trị viên.

Khi chuyển biểu thức sang mã, cần giữ ngoặc theo cấu trúc đại số. Không nên dựa hoàn toàn vào độ ưu tiên toán tử nếu biểu thức có thể gây hiểu nhầm.

## 12. Biểu diễn chuẩn của biểu thức Boolean

Một hàm Boolean nhiều biến có thể được biểu diễn bằng các dạng chuẩn để hỗ trợ phân tích và thiết kế mạch.

### 12.1. Tổng của tích (Sum of Products)

Dạng tổng của tích là phép OR của các hạng tử AND. Ví dụ:

\[
F=(x\wedge y)\vee(\neg x\wedge z)
\]

Mỗi hạng tử AND được gọi là một tích. Dạng này tương ứng với mạch gồm các cổng AND ở tầng đầu và OR ở tầng sau, nếu triển khai trực tiếp.

### 12.2. Tích của tổng (Product of Sums)

Dạng tích của tổng là phép AND của các hạng tử OR. Ví dụ:

\[
F=(x\vee y)\wedge(\neg x\vee z)
\]

Dạng này tương ứng với các cổng OR ở tầng đầu và AND ở tầng sau.

### 12.3. Dạng chuẩn theo bảng chân trị

Với một hàm Boolean \(F(x_1,\ldots,x_n)\), ta có thể lập bảng chân trị gồm \(2^n\) dòng. Mỗi dòng có một **minterm** là phép AND của tất cả biến: biến xuất hiện trực tiếp nếu giá trị dòng là 1 và xuất hiện dưới dạng phủ định nếu giá trị dòng là 0. Minterm chỉ nhận giá trị 1 tại đúng dòng tương ứng. Dạng tổng các minterm được tạo bằng cách OR các dòng làm \(F=1\).

Tương tự, mỗi dòng có một **maxterm** là phép OR của tất cả biến: biến xuất hiện trực tiếp nếu giá trị dòng là 0 và xuất hiện dưới dạng phủ định nếu giá trị dòng là 1. Maxterm chỉ nhận giá trị 0 tại đúng dòng tương ứng. Dạng tích các maxterm được tạo bằng cách AND các dòng làm \(F=0\).

Ví dụ:

| \(x\) | \(y\) | \(F=x\wedge y\) |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 0 |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

Chỉ có dòng \(x=1,y=1\) làm đầu ra bằng 1, nên dạng tổng minterm ở đây chỉ có một hạng tử:

\[
F=x\wedge y
\]

Bảng chân trị xác định duy nhất hàm Boolean trên miền hai giá trị. Hai biểu thức có cùng cột đầu ra với mọi dòng là tương đương logic và đại số.

## 13. Đại số Boolean hữu hạn và cấu trúc tập con

Mọi đại số Boolean hữu hạn không tầm thường đều có thể được biểu diễn, đến đẳng cấu, như đại số tập con của một tập hữu hạn. Nếu đại số có \(n\) nguyên tử, nó có \(2^n\) phần tử.

Ở đây, **nguyên tử** là phần tử khác 0 nhỏ nhất theo thứ tự Boolean: không có phần tử \(y\) thỏa \(0<y<x\). Có thể hình dung các nguyên tử là những thành phần cơ bản không thể chia nhỏ hơn trong cấu trúc.

Ví dụ, với tập nền \(U=\{a,b\}\), các nguyên tử của \(\mathcal{P}(U)\) là \(\{a\}\) và \(\{b\}\). Mọi tập con đều là hợp của một số nguyên tử:

\[
\varnothing,\quad
\{a\},\quad
\{b\},\quad
\{a,b\}
\]

Có hai nguyên tử nên đại số có \(2^2=4\) phần tử.

Kết quả này giải thích vì sao các đại số Boolean hữu hạn có số phần tử là lũy thừa của 2. Đây là một đặc điểm hữu ích khi phân tích cấu trúc Boolean hữu hạn và các biểu diễn bằng bit.

## 14. Phân biệt đại số Boolean với các cấu trúc gần giống

Không phải mọi cấu trúc có hai phép toán giống AND/OR đều là đại số Boolean. Cần kiểm tra đầy đủ tính phân phối, phần tử bị chặn và phần bù.

Ví dụ, xét đoạn \([0,1]\) với:

\[
x\vee y=\max(x,y),\qquad
x\wedge y=\min(x,y)
\]

Đây là một dàn phân phối bị chặn với phần tử nhỏ nhất 0 và lớn nhất 1. Tuy nhiên, một phần tử \(x\) nằm giữa 0 và 1 không có phần bù \(y\) thỏa đồng thời:

\[
\max(x,y)=1,\qquad\min(x,y)=0
\]

Vì vậy dàn này không phải đại số Boolean.

Tương tự, một cấu trúc có phần tử bù nhưng thiếu tính phân phối cũng không phải đại số Boolean. Các tiên đề phải được thỏa mãn đồng thời.

Cần phân biệt đại số Boolean với một hệ logic nhiều giá trị. Nếu tập giá trị có thêm trạng thái “không xác định” hoặc “không biết”, các phép toán phải được định nghĩa lại và có thể không còn tuân theo các tiên đề Boolean cổ điển.

## 15. Quy trình kiểm tra một cấu trúc có phải đại số Boolean

Khi được cho tập \(B\), các phép toán \(\vee,\wedge,\neg\) và hai hằng \(0,1\), hãy kiểm tra:

1. **Tập và kiểu phép toán:** \(B\) không rỗng; hai phép toán hai ngôi và phép bù có miền, đối miền đúng là \(B\).
2. **Tính đóng:** kết quả của các phép toán luôn thuộc \(B\).
3. **Giao hoán:** kiểm tra \(x\vee y=y\vee x\) và \(x\wedge y=y\wedge x\).
4. **Kết hợp:** kiểm tra hai luật kết hợp cho mọi bộ ba phần tử.
5. **Phân phối:** kiểm tra cả hai luật phân phối.
6. **Trung hòa:** xác nhận \(x\vee0=x\) và \(x\wedge1=x\).
7. **Phần bù:** với mỗi \(x\), xác nhận \(x\vee\neg x=1\) và \(x\wedge\neg x=0\).
8. **Không suy luận từ một vài ví dụ:** bảng chân trị hữu hạn có thể kiểm tra toàn bộ trường hợp khi \(B\) hữu hạn nhỏ; với cấu trúc vô hạn, cần chứng minh tổng quát.

Một bảng kiểm ngắn:

| Nhóm điều kiện | Các đẳng thức cần xác nhận |
|---|---|
| Giao hoán | \(x\vee y=y\vee x\), \(x\wedge y=y\wedge x\) |
| Kết hợp | \((x\vee y)\vee z=x\vee(y\vee z)\), tương tự với \(\wedge\) |
| Phân phối | \(x\wedge(y\vee z)\), \(x\vee(y\wedge z)\) phân phối |
| Trung hòa | \(x\vee0=x\), \(x\wedge1=x\) |
| Phần bù | \(x\vee\neg x=1\), \(x\wedge\neg x=0\) |

## 16. Những lỗi thường gặp

1. **Nhầm đại số Boolean chỉ có hai phần tử:** \(\{0,1\}\) là ví dụ cơ bản; các đại số Boolean khác có thể có nhiều phần tử.
2. **Nhầm \(0,1\) với giá trị số học thông thường:** chúng là phần tử nhỏ nhất/lớn nhất và phần tử trung hòa tương ứng của các phép toán Boolean.
3. **Cho rằng OR và AND là phép cộng, nhân số học:** chúng là các phép toán Boolean với bảng chân trị riêng.
4. **Chỉ kiểm tra một luật phân phối:** định nghĩa yêu cầu cả hai luật phân phối.
5. **Nhầm đối ngẫu với phủ định:** đối ngẫu đổi \(\vee,\wedge\) và \(0,1\); phủ định là phép \(\neg\).
6. **Quên phần bù phụ thuộc cấu trúc:** trong đại số tập con, phần bù được xác định tương đối theo tập nền \(U\).
7. **Cho rằng mọi dàn phân phối bị chặn đều là Boolean:** còn cần mỗi phần tử có phần bù.
8. **Áp dụng luật Boolean cho logic nhiều giá trị:** các luật cổ điển có thể không còn đúng khi thêm trạng thái thứ ba hoặc trạng thái chưa biết.
9. **Bỏ ngoặc khi chuyển sang mã:** thứ tự ưu tiên toán tử có thể khiến biểu thức thực thi khác ý định.

## Kết luận

Đại số Boolean là cấu trúc \((B,\vee,\wedge,\neg,0,1)\) gồm hai phép toán hai ngôi, phép bù và hai phần tử đặc biệt. Các tiên đề về giao hoán, kết hợp, phân phối, trung hòa và phần bù xác định cách những phép toán tương tác. Từ đó suy ra các luật hấp thụ, lũy đẳng, thống trị, phủ định kép, De Morgan và nguyên lý đối ngẫu.

Mô hình hai phần tử \(\{0,1\}\) thể hiện trực tiếp logic đúng/sai, còn tập lũy thừa \(\mathcal{P}(U)\) cho thấy đại số Boolean có thể được xây dựng bằng hợp, giao và phần bù. Những cấu trúc này cung cấp nền tảng toán học cho biểu thức điều kiện, biểu diễn tập quyền, bảng chân trị và mạch số. Khi kiểm tra một cấu trúc Boolean, cần xác nhận đầy đủ mọi tiên đề thay vì chỉ dựa vào một vài phép tính minh họa.
