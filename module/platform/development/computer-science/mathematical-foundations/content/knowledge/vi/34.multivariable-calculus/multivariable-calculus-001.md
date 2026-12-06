# Hàm nhiều biến và không gian đầu vào

## 1. Khi một kết quả phụ thuộc vào nhiều yếu tố

Trong nhiều bài toán thực tế, một đại lượng không chỉ phụ thuộc vào một biến. Nhiệt độ tại một vị trí phụ thuộc vào ba tọa độ không gian; chi phí xử lý có thể phụ thuộc vào số lượng yêu cầu và kích thước dữ liệu; thời gian hoàn thành một tác vụ có thể phụ thuộc vào số bước tính toán, dung lượng đầu vào và tài nguyên được cấp.

Ta mô tả những quan hệ này bằng **hàm nhiều biến**. Đầu vào là một bộ có thứ tự gồm nhiều thành phần, còn đầu ra có thể là một số hoặc một vectơ. Tập hợp tất cả đầu vào hợp lệ được gọi là **miền xác định** hay **không gian đầu vào**.

Việc xác định đúng không gian đầu vào là bước quan trọng của mô hình hóa. Nó cho biết những tổ hợp giá trị nào có ý nghĩa, những ràng buộc nào phải thỏa mãn và hàm được phép nhận những đầu vào nào.

## 2. Định nghĩa hàm nhiều biến

### 2.1. Hàm từ một không gian đầu vào

Cho \(D\) là một tập con của \(\mathbb R^n\), và \(C\) là một tập con của \(\mathbb R^m\). Một hàm

\[
f:D\rightarrow C
\]

là quy tắc gán cho mỗi phần tử \(\mathbf x\in D\) đúng một phần tử \(f(\mathbf x)\in C\).

Ta thường viết đầu vào dưới dạng vectơ cột:

\[
\mathbf x=
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}.
\]

Khi đó:

- \(D\) là **miền xác định** (*domain*), gồm tất cả đầu vào được phép.
- \(C\) là **đối miền** (*codomain*), tập chứa các giá trị đầu ra mà hàm được khai báo nhận.
- \(f(\mathbf x)\) là giá trị hàm tại đầu vào \(\mathbf x\).
- **Ảnh** hay miền giá trị thực tế (*image/range*) là tập các đầu ra thực sự đạt được:

\[
f(D)=\{f(\mathbf x):\mathbf x\in D\}\subseteq C.
\]

Điểm cần phân biệt: đối miền được chỉ định khi định nghĩa hàm, còn ảnh được xác định từ những giá trị mà hàm thực sự tạo ra.

### 2.2. Hàm hai biến

Hàm hai biến thực thường có dạng

\[
z=f(x,y),
\]

trong đó cặp \((x,y)\) là đầu vào và \(z\) là đầu ra. Miền xác định là một tập \(D\subseteq\mathbb R^2\).

Ví dụ:

\[
f(x,y)=x^2+3xy-y^2.
\]

Với đầu vào \((1,2)\), ta có

\[
f(1,2)=1^2+3(1)(2)-2^2=3.
\]

Mỗi cặp đầu vào hợp lệ cho đúng một số đầu ra. Hàm không yêu cầu hai biến phải có cùng giá trị hoặc cùng đơn vị.

### 2.3. Hàm \(n\) biến

Với \(n\) biến đầu vào:

\[
z=f(x_1,x_2,\ldots,x_n).
\]

Ta có thể xem bộ \((x_1,\ldots,x_n)\) là một điểm trong không gian \(\mathbb R^n\). Dù khó hình dung trực quan khi \(n\) lớn hơn ba, định nghĩa hàm vẫn hoàn toàn giống trường hợp hai biến.

Ví dụ, một hàm chi phí có thể nhận ba đầu vào:

\[
C(q,s,t)=a q+b s+c t,
\]

trong đó \(q\) là số yêu cầu, \(s\) là kích thước dữ liệu trung bình và \(t\) là thời gian chạy. Các hệ số \(a,b,c\) quy đổi từng yếu tố thành chi phí theo mô hình đã chọn.

## 3. Không gian đầu vào và miền xác định

### 3.1. Miền xác định là tập các đầu vào hợp lệ

Miền xác định \(D\) có thể là toàn bộ \(\mathbb R^n\), nhưng cũng có thể chỉ là một phần của không gian đó. Một biểu thức đại số cho ta quy tắc tính giá trị, còn miền xác định cho biết những đầu vào nào được phép dùng quy tắc ấy.

Ví dụ:

\[
f(x,y)=x+y
\]

có thể được định nghĩa trên toàn bộ \(\mathbb R^2\). Nhưng hàm

\[
g(x,y)=\frac{1}{x+y-1}
\]

không xác định tại các điểm thỏa \(x+y=1\). Miền xác định tự nhiên của \(g\) là

\[
D=\{(x,y)\in\mathbb R^2:x+y\ne1\}.
\]

Đường thẳng \(x+y=1\) bị loại khỏi mặt phẳng đầu vào.

### 3.2. Các điều kiện thường gặp

Khi xác định miền xác định trong \(\mathbb R^n\), cần xét những điều kiện của biểu thức:

| Thành phần biểu thức | Điều kiện thực |
|---|---|
| Mẫu số \(h(\mathbf x)\) | \(h(\mathbf x)\ne0\) |
| Căn bậc hai \(\sqrt{h(\mathbf x)}\) | \(h(\mathbf x)\ge0\) |
| Logarithm \(\ln(h(\mathbf x))\) | \(h(\mathbf x)>0\) |
| \(\arcsin(h(\mathbf x))\), \(\arccos(h(\mathbf x))\) | \(-1\le h(\mathbf x)\le1\) |

Nếu biểu thức có nhiều điều kiện, miền xác định là giao của tất cả các tập thỏa mãn các điều kiện đó.

### 3.3. Ví dụ miền xác định là hình tròn

Xét

\[
f(x,y)=\sqrt{9-x^2-y^2}.
\]

Để căn bậc hai có nghĩa trong số thực, cần:

\[
9-x^2-y^2\ge0.
\]

Suy ra:

\[
\boxed{D=\{(x,y)\in\mathbb R^2:x^2+y^2\le9\}.}
\]

Miền xác định là hình tròn đặc tâm tại gốc tọa độ, bán kính 3, gồm cả đường biên.

Tại \((0,0)\), \(f(0,0)=3\). Tại điểm \((3,0)\) trên biên, \(f(3,0)=0\). Điểm \((4,0)\) nằm ngoài miền nên hàm không có giá trị thực tại đó.

### 3.4. Ví dụ miền xác định là một miền phía trên parabol

Xét

\[
g(x,y)=\ln(y-x^2).
\]

Logarithm yêu cầu đối số dương:

\[
y-x^2>0.
\]

Vì vậy:

\[
\boxed{D=\{(x,y)\in\mathbb R^2:y>x^2\}.}
\]

Miền xác định gồm các điểm nằm phía trên parabol \(y=x^2\), không bao gồm chính parabol.

### 3.5. Miền xác định không nhất thiết là tích Descartes

Một số hàm có miền xác định dạng tích:

\[
D=A_1\times A_2\times\cdots\times A_n.
\]

Điều đó có nghĩa mỗi tọa độ có thể được chọn độc lập trong tập tương ứng. Tuy nhiên, miền xác định cũng có thể chứa các ràng buộc liên kết nhiều tọa độ.

Ví dụ hình tròn đặc:

\[
D=\{(x,y):x^2+y^2\le9\}
\]

không phải hình chữ nhật \(A\times B\). Giá trị \(x\) và \(y\) phải phối hợp để thỏa bất đẳng thức chung.

Trong mô hình thực tế, điều này thường xuất hiện khi tổng tài nguyên bị giới hạn, khi các tỷ lệ phải cộng thành 1 hoặc khi các biến phải tuân theo một quan hệ vật lý.

## 4. Đối miền và ảnh của hàm

### 4.1. Đối miền

Trong ký hiệu \(f:D\rightarrow C\), tập \(C\) là đối miền được khai báo. Nó mô tả kiểu hoặc tập giá trị mà đầu ra thuộc về, nhưng không khẳng định mọi phần tử của \(C\) đều được hàm đạt tới.

Ví dụ:

\[
f:\mathbb R^2\rightarrow\mathbb R,\qquad
f(x,y)=x^2+y^2.
\]

Đối miền là \(\mathbb R\), dù hàm không tạo ra số âm.

### 4.2. Ảnh của hàm

Ảnh của \(f\) là tập

\[
f(D)=\{f(x,y):(x,y)\in D\}.
\]

Với ví dụ \(f(x,y)=x^2+y^2\), ta có:

\[
\boxed{f(\mathbb R^2)=[0,\infty).}
\]

Thật vậy, tổng hai bình phương không âm. Ngược lại, với mọi \(r\ge0\), chọn \((x,y)=(\sqrt r,0)\) thì \(f(x,y)=r\). Vì vậy mọi số không âm đều đạt được.

### 4.3. Ảnh phụ thuộc vào miền xác định

Cùng một biểu thức có thể có ảnh khác nhau khi miền xác định thay đổi. Xét

\[
f(x,y)=x^2+y^2.
\]

- Nếu \(D=\mathbb R^2\), ảnh là \([0,\infty)\).
- Nếu \(D=\{(x,y):x^2+y^2\le1\}\), ảnh là \([0,1]\).
- Nếu \(D=\{(x,y):x^2+y^2=1\}\), ảnh chỉ là \(\{1\}\).

Do đó không thể xác định ảnh chỉ từ công thức mà bỏ qua miền xác định.

## 5. Hàm vô hướng và hàm vectơ

### 5.1. Hàm vô hướng nhiều biến

Hàm

\[
f:D\subseteq\mathbb R^n\rightarrow\mathbb R
\]

có nhiều thành phần đầu vào nhưng chỉ một đầu ra thực. Nó được gọi là **hàm vô hướng nhiều biến**.

Ví dụ:

- Nhiệt độ \(T(x,y,z)\) tại vị trí có tọa độ không gian \((x,y,z)\).
- Chi phí \(C(q,s)\) phụ thuộc số lượng yêu cầu \(q\) và kích thước dữ liệu \(s\).
- Hàm mất mát \(L(w_1,\ldots,w_n)\) phụ thuộc các tham số của một mô hình học máy.

Hàm vô hướng thường dùng để mô tả một đại lượng đo được hoặc một tiêu chí cần tối ưu.

### 5.2. Hàm vectơ nhiều biến

Một hàm có thể trả về nhiều thành phần:

\[
\mathbf F:D\subseteq\mathbb R^n\rightarrow\mathbb R^m.
\]

Ta viết:

\[
\mathbf F(\mathbf x)=
\begin{bmatrix}
f_1(\mathbf x)\\
f_2(\mathbf x)\\
\vdots\\
f_m(\mathbf x)
\end{bmatrix}.
\]

Mỗi \(f_i\) là một hàm vô hướng trên cùng miền đầu vào. Đầu ra của \(\mathbf F\) là một vectơ có \(m\) thành phần.

Ví dụ:

\[
\mathbf F(x,y)=(x+y,\ x-y).
\]

Với đầu vào \((3,1)\):

\[
\mathbf F(3,1)=(4,2).
\]

Hàm này biến một điểm trong \(\mathbb R^2\) thành một vectơ trong \(\mathbb R^2\).

### 5.3. Ví dụ mô hình trạng thái

Giả sử đầu vào mô tả một phiên làm việc:

\[
\mathbf x=(q,s,t),
\]

với \(q\) là số yêu cầu, \(s\) là kích thước dữ liệu và \(t\) là thời gian phiên. Một hàm đầu ra có thể trả về đồng thời mức sử dụng CPU, bộ nhớ và độ trễ:

\[
\mathbf F(q,s,t)=
\begin{bmatrix}
f_1(q,s,t)\\
f_2(q,s,t)\\
f_3(q,s,t)
\end{bmatrix}.
\]

Miền đầu vào phải phản ánh các giá trị hợp lệ, chẳng hạn \(q\ge0\), \(s\ge0\), \(t>0\). Mỗi thành phần đầu ra có thể có đơn vị khác nhau; cần ghi rõ đơn vị khi xây dựng mô hình.

## 6. Đồ thị của hàm nhiều biến

### 6.1. Đồ thị hàm hai biến

Với hàm vô hướng hai biến

\[
z=f(x,y),
\]

đồ thị là tập điểm trong \(\mathbb R^3\):

\[
\boxed{
G_f=\{(x,y,z)\in\mathbb R^3:
(x,y)\in D,\ z=f(x,y)\}.
}
\]

Đầu vào \((x,y)\) nằm trên mặt phẳng đáy, còn giá trị \(z\) xác định độ cao của mặt trên mỗi điểm trong miền.

Ví dụ:

\[
f(x,y)=x^2+y^2
\]

có đồ thị là một paraboloid mở lên. Tại gốc tọa độ, độ cao bằng 0; khi đi xa gốc, độ cao tăng.

### 6.2. Đồ thị hàm một biến và nhiều biến

Số chiều của đồ thị tăng theo số biến đầu vào:

| Hàm | Không gian đầu vào | Không gian chứa đồ thị |
|---|---|---|
| \(y=f(x)\) | \(\mathbb R\) | \(\mathbb R^2\) |
| \(z=f(x,y)\) | \(\mathbb R^2\) | \(\mathbb R^3\) |
| \(w=f(x,y,z)\) | \(\mathbb R^3\) | \(\mathbb R^4\) |

Đồ thị của hàm ba biến không thể được vẽ đầy đủ trong không gian ba chiều thông thường vì nó nằm trong \(\mathbb R^4\). Khi số chiều lớn hơn, ta thường dùng lát cắt, mặt mức, hình chiếu hoặc biểu diễn số thay cho một hình vẽ trực tiếp.

### 6.3. Mặt mức và đường đồng mức

Với hàm vô hướng \(f:D\subseteq\mathbb R^n\rightarrow\mathbb R\), tập mức tại hằng số \(c\) là

\[
\boxed{L_c=\{\mathbf x\in D:f(\mathbf x)=c\}.}
\]

Khi \(n=2\), tập mức thường là các đường đồng mức trên mặt phẳng đầu vào. Mỗi đường nối những điểm có cùng giá trị hàm.

Ví dụ, với \(f(x,y)=x^2+y^2\), tập mức \(f(x,y)=4\) là đường tròn:

\[
x^2+y^2=4.
\]

Đường đồng mức này biểu diễn mọi điểm cách gốc tọa độ 2 đơn vị và có cùng giá trị hàm bằng 4.

Mặt mức giúp hình dung hàm nhiều biến mà không cần vẽ toàn bộ đồ thị. Trong bản đồ địa hình, các đường đồng mức biểu diễn cùng độ cao; trong tối ưu hóa, chúng biểu diễn những đầu vào có cùng giá trị hàm mục tiêu.

## 7. Giữ cố định một số biến để khảo sát

Một cách nghiên cứu hàm nhiều biến là cố định một số đầu vào và quan sát sự thay đổi theo các biến còn lại. Với \(z=f(x,y)\):

- Cố định \(y=y_0\), ta được hàm một biến \(z=f(x,y_0)\) theo \(x\).
- Cố định \(x=x_0\), ta được hàm một biến \(z=f(x_0,y)\) theo \(y\).

Các đường thu được là giao tuyến của mặt đồ thị với những mặt phẳng tọa độ tương ứng.

Ví dụ:

\[
f(x,y)=x^2+2y.
\]

Nếu cố định \(y=1\), ta có:

\[
z=x^2+2.
\]

Nếu cố định \(x=2\), ta có:

\[
z=4+2y.
\]

Việc khảo sát từng lát cắt giúp hiểu ảnh hưởng của từng biến và là bước chuẩn bị cho khái niệm đạo hàm riêng trong các bài học tiếp theo.

## 8. Đầu vào có ràng buộc trong mô hình thực tế

Không gian đầu vào thường phải phản ánh những điều kiện của vấn đề, chứ không chỉ điều kiện đại số của công thức.

### 8.1. Ràng buộc không âm

Số lượng yêu cầu, kích thước tệp, thời gian chạy và dung lượng bộ nhớ thường không âm. Nếu mô hình dùng các biến \(q,s,t,m\), miền đầu vào có thể chứa điều kiện:

\[
q\ge0,\quad s\ge0,\quad t\ge0,\quad m\ge0.
\]

Nếu \(t\) biểu diễn thời lượng bắt buộc phải dương, ta dùng \(t>0\).

### 8.2. Ràng buộc tổng tài nguyên

Giả sử hai tiến trình dùng tài nguyên theo tỷ lệ \(x,y\), và tổng tài nguyên không vượt quá 1:

\[
D=\{(x,y):x\ge0,\ y\ge0,\ x+y\le1\}.
\]

Miền này là một tam giác trong mặt phẳng. Các cặp \((0,0)\), \((0,1)\), \((1,0)\) nằm trong miền; cặp \((0,8,0,5)\) không hợp lệ vì tổng vượt 1.

### 8.3. Ràng buộc tỷ lệ

Nếu \(p_1,\ldots,p_n\) là các tỷ trọng hoặc xác suất, ta thường yêu cầu:

\[
p_i\ge0,\qquad \sum_{i=1}^{n}p_i=1.
\]

Không gian đầu vào khi đó là một simplex, tức một tập con của \(\mathbb R^n\) có ràng buộc tổng bằng 1. Các thành phần không thể được chọn hoàn toàn độc lập.

### 8.4. Ràng buộc từ dữ liệu và nghiệp vụ

Một mô hình có thể có miền đại số rộng hơn miền hợp lệ trong nghiệp vụ. Chẳng hạn công thức dự báo có thể tính được tại \(q=-5\), nhưng số yêu cầu âm không có ý nghĩa. Khi xác định miền, cần kết hợp:

- Điều kiện để biểu thức toán học có nghĩa.
- Điều kiện vật lý hoặc nghiệp vụ.
- Phạm vi dữ liệu mà mô hình đã được xây dựng và kiểm chứng.

Một đầu vào tính toán được chưa chắc là đầu vào có ý nghĩa trong mô hình.

## 9. Ví dụ tổng hợp: hàm chi phí hai biến

Một dịch vụ xử lý các yêu cầu với hai đặc trưng:

- \(q\): số yêu cầu trong một khoảng thời gian.
- \(s\): kích thước dữ liệu trung bình của mỗi yêu cầu.

Giả sử mô hình chi phí tính toán là

\[
C(q,s)=2q+0,5qs.
\]

Miền đầu vào tự nhiên là

\[
D=\{(q,s)\in\mathbb R^2:q\ge0,\ s\ge0\}.
\]

Nếu \(q\) biểu diễn số yêu cầu đếm được, giá trị thực tế của nó là số nguyên không âm. Khi dùng công cụ giải tích, ta thường mở rộng \(q\) sang các giá trị thực không âm như một phép xấp xỉ liên tục; cần nêu rõ giả định này khi diễn giải kết quả.

Đối miền có thể chọn là \(\mathbb R\), còn ảnh thực tế của hàm trên miền này là \([0,\infty)\), vì cả hai số hạng đều không âm và giá trị 0 đạt được tại \(q=0\).

Với \(q=100\) và \(s=4\):

\[
C(100,4)=2(100)+0,5(100)(4)=400.
\]

Nếu tăng số yêu cầu trong khi giữ nguyên kích thước dữ liệu, chi phí thay đổi theo \(q\). Nếu giữ số yêu cầu và tăng kích thước dữ liệu, chi phí cũng thay đổi. Cả hai yếu tố cùng tham gia vào một đầu ra duy nhất.

Ví dụ này minh họa vì sao cần xem đầu vào như một điểm trong không gian nhiều chiều và xác định miền hợp lệ trước khi tính toán hoặc tối ưu.

## 10. Cách đọc và định nghĩa một hàm nhiều biến

Khi gặp một mô hình hàm nhiều biến, hãy xác định lần lượt:

1. **Đầu vào là gì?** Liệt kê từng biến, ý nghĩa và đơn vị.
2. **Có bao nhiêu chiều đầu vào?** \(n\) biến được biểu diễn bằng một điểm trong \(\mathbb R^n\).
3. **Đầu ra là gì?** Một số thực hay một vectơ có nhiều thành phần.
4. **Miền xác định là gì?** Kết hợp điều kiện đại số với ràng buộc của bài toán.
5. **Đối miền được chọn là gì?** Ghi rõ tập chứa các đầu ra.
6. **Ảnh thực tế là gì?** Tìm các giá trị đầu ra mà hàm có thể đạt được trên miền đã cho.
7. **Có thể biểu diễn hình học ra sao?** Dùng đồ thị khi số chiều phù hợp, hoặc dùng lát cắt và tập mức.
8. **Các biến có ràng buộc liên kết không?** Kiểm tra những điều kiện như tổng tài nguyên, tỷ lệ hoặc quan hệ vật lý.

Việc ghi rõ các thành phần này giúp tránh dùng hàm ngoài phạm vi hợp lệ và làm cho mô hình có thể kiểm tra, diễn giải được.

## 11. Những nhầm lẫn thường gặp

1. **Nhầm số biến với số đầu ra.** Hàm hai biến có thể chỉ trả về một số; hàm vectơ có thể trả về nhiều thành phần.
2. **Nhầm miền xác định với đối miền.** Miền xác định chứa đầu vào, đối miền chứa các giá trị đầu ra được phép.
3. **Nhầm đối miền với ảnh.** Ảnh là tập giá trị thực tế đạt được và chỉ là tập con của đối miền.
4. **Cho rằng miền đầu vào luôn là toàn bộ \(\mathbb R^n\).** Căn, logarithm, mẫu số và ràng buộc nghiệp vụ có thể loại bỏ nhiều điểm.
5. **Giả sử các tọa độ đầu vào độc lập.** Ràng buộc tổng hoặc quan hệ giữa biến có thể khiến miền không phải tích Descartes.
6. **Dùng đồ thị ba chiều cho mọi hàm nhiều biến.** Đồ thị của hàm ba biến đã nằm trong \(\mathbb R^4\); cần dùng biểu diễn khác.
7. **Bỏ qua đơn vị.** Một công thức cộng các đại lượng khác đơn vị cần hệ số quy đổi hoặc mô hình có ý nghĩa rõ ràng.

## 12. Bài tập tự kiểm tra

**Bài 1.** Cho \(f(x,y)=x^2+2y\). Tính \(f(2,3)\).

\[
f(2,3)=2^2+2(3)=4+6=10.
\]

**Bài 2.** Tìm miền xác định thực của

\[
g(x,y)=\sqrt{16-x^2-y^2}.
\]

Điều kiện dưới căn không âm:

\[
16-x^2-y^2\ge0.
\]

Vậy:

\[
D=\{(x,y)\in\mathbb R^2:x^2+y^2\le16\},
\]

là hình tròn đặc tâm gốc, bán kính 4.

**Bài 3.** Cho \(h(x,y)=\ln(x-y)\). Miền xác định là gì?

Logarithm yêu cầu \(x-y>0\), nên

\[
D=\{(x,y)\in\mathbb R^2:x>y\}.
\]

**Bài 4.** Cho \(f:\mathbb R^2\rightarrow\mathbb R\), \(f(x,y)=x^2+y^2\). Đối miền và ảnh của hàm là gì?

Đối miền được khai báo là \(\mathbb R\). Vì tổng hai bình phương không âm và mọi \(r\ge0\) đều đạt được tại \((\sqrt r,0)\), ảnh là \([0,\infty)\).

**Bài 5.** Cho \(\mathbf F(x,y)=(x+y,2x-y)\). Tính \(\mathbf F(2,1)\) và nêu số chiều đầu vào, đầu ra.

\[
\mathbf F(2,1)=(2+1,2(2)-1)=(3,3).
\]

Đầu vào có hai thành phần nên thuộc \(\mathbb R^2\); đầu ra có hai thành phần nên thuộc \(\mathbb R^2\).

**Bài 6.** Một bộ phân bổ tài nguyên có hai tỷ lệ \(x,y\), với \(x,y\ge0\) và \(x+y\le1\). Điểm \((0,4,0,7)\) có thuộc miền hợp lệ không?

Không, vì \(0,4+0,7=1,1>1\). Điểm này vi phạm ràng buộc tổng tài nguyên.

**Bài 7.** Với \(f(x,y)=x^2+y^2\), mô tả tập mức \(f(x,y)=9\).

\[
x^2+y^2=9
\]

là đường tròn tâm gốc tọa độ, bán kính 3. Mọi điểm trên đường tròn có cùng giá trị hàm bằng 9.

**Bài 8.** Vì sao một hàm \(f(x,y,z)\) không thể được biểu diễn đầy đủ bằng một mặt trong không gian ba chiều thông thường?

Đồ thị của hàm gồm các điểm \((x,y,z,w)\) với \(w=f(x,y,z)\), nên nằm trong không gian bốn chiều \(\mathbb R^4\). Có thể dùng lát cắt, hình chiếu hoặc các mặt mức để trực quan hóa, nhưng một hình ba chiều không thể thể hiện đầy đủ mọi tọa độ của đồ thị.

Các bài tập kiểm tra cách tính giá trị hàm, xác định miền, phân biệt đối miền với ảnh, đọc hàm vectơ, áp dụng ràng buộc và diễn giải hình học.
