# Độc lập tuyến tính và phụ thuộc tuyến tính

Một nhóm vectơ có thể chứa nhiều hướng thông tin khác nhau, hoặc một số vectơ có thể được tạo từ những vectơ còn lại. **Độc lập tuyến tính** mô tả trường hợp không vectơ nào trong nhóm có thể được biểu diễn bằng tổ hợp tuyến tính của các vectơ khác. **Phụ thuộc tuyến tính** xảy ra khi tồn tại một tổ hợp tuyến tính không tầm thường bằng vectơ không.

Hai khái niệm này là nền tảng để xác định cơ sở, số chiều, hạng ma trận và tính duy nhất của tọa độ. Trong tính toán, chúng cho biết các cột của ma trận có chứa thông tin tuyến tính dư thừa hay không, hệ phương trình có nghiệm duy nhất hay không, và một tập đặc trưng có thể rút gọn mà vẫn giữ nguyên không gian sinh hay không.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, độc lập và phụ thuộc tuyến tính kết nối đại số tuyến tính với biểu diễn dữ liệu, giải hệ phương trình, phân tích hạng và mô hình hóa thuật toán. Bài học xây dựng định nghĩa trên một trường số, trình bày cách kiểm tra bằng khử Gauss và định thức, chứng minh các tính chất quan trọng, rồi liên hệ với không gian sinh, cơ sở và ứng dụng.

## 1. Bối cảnh: vectơ và không gian vectơ

Một **không gian vectơ** \(V\) trên trường \(\mathbb F\) là một tập hợp có phép cộng vectơ và phép nhân vectơ với vô hướng, thỏa các tiên đề đại số quen thuộc. Trường \(\mathbb F\) thường là:

- \(\mathbb R\): trường số thực.
- \(\mathbb C\): trường số phức.
- \(\mathbb Q\): trường số hữu tỷ.

Các ví dụ về không gian vectơ:

- \(\mathbb R^n\), gồm các vectơ có \(n\) tọa độ thực.
- \(\mathbb C^n\), gồm các vectơ có \(n\) tọa độ phức.
- Không gian đa thức có bậc không vượt quá \(d\), ký hiệu \(P_d\).
- Không gian các hàm liên tục trên một khoảng, với phép cộng và nhân vô hướng theo từng điểm.

Vectơ không của \(V\), ký hiệu \(\mathbf 0\), là phần tử cộng trung hòa:

\[
\mathbf v+\mathbf 0=\mathbf v
\]

Mỗi vectơ \(\mathbf v\) có vectơ đối \(-\mathbf v\), sao cho:

\[
\mathbf v+(-\mathbf v)=\mathbf 0
\]

Trong bài học, các vectơ được xét thuộc cùng một không gian vectơ trên cùng một trường. Không thể kiểm tra một tổ hợp tuyến tính nếu các vectơ nằm trong những không gian khác nhau mà chưa xác định phép nhúng hoặc phép biến đổi đưa chúng về cùng không gian.

## 2. Tổ hợp tuyến tính

Cho các vectơ:

\[
\mathbf v_1,\mathbf v_2,\ldots,\mathbf v_k\in V
\]

và các vô hướng:

\[
c_1,c_2,\ldots,c_k\in\mathbb F
\]

Biểu thức:

\[
\boxed{
c_1\mathbf v_1+c_2\mathbf v_2+\cdots+c_k\mathbf v_k
}
\]

được gọi là một **tổ hợp tuyến tính** của các vectơ đã cho.

Các hệ số \(c_i\) có thể bằng 0. Chẳng hạn:

\[
2(1,0)-3(0,1)=(2,-3)
\]

là tổ hợp tuyến tính của \((1,0)\) và \((0,1)\).

Tập hợp mọi tổ hợp tuyến tính của \(\mathbf v_1,\ldots,\mathbf v_k\) được gọi là không gian con do chúng sinh ra, ký hiệu:

\[
\operatorname{span}\{\mathbf v_1,\ldots,\mathbf v_k\}
\]

hay \(\operatorname{span}(S)\) nếu \(S\) là tập vectơ.

Ví dụ:

\[
\operatorname{span}\{(1,0),(0,1)\}=\mathbb R^2
\]

vì mọi vectơ \((a,b)\) đều có thể viết:

\[
(a,b)=a(1,0)+b(0,1)
\]

Ngược lại:

\[
\operatorname{span}\{(1,2)\}
\]

chỉ là đường thẳng qua gốc tọa độ theo hướng \((1,2)\), không phải toàn bộ \(\mathbb R^2\).

## 3. Định nghĩa độc lập tuyến tính

Một họ vectơ hữu hạn:

\[
\mathbf v_1,\ldots,\mathbf v_k
\]

được gọi là **độc lập tuyến tính** nếu phương trình:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

chỉ có nghiệm:

\[
\boxed{c_1=c_2=\cdots=c_k=0}
\]

Nghiệm này được gọi là nghiệm tầm thường.

Nếu tồn tại ít nhất một bộ hệ số không đồng thời bằng 0 sao cho:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

thì họ vectơ được gọi là **phụ thuộc tuyến tính**.

Nói ngắn gọn:

- Độc lập tuyến tính: chỉ có tổ hợp tuyến tính bằng vectơ không với tất cả hệ số bằng 0.
- Phụ thuộc tuyến tính: có một tổ hợp tuyến tính bằng vectơ không với ít nhất một hệ số khác 0.

Đây là định nghĩa cốt lõi. Các phương pháp hình học, khử Gauss và định thức đều là cách kiểm tra điều kiện hệ số này.

### 3.1. Vì sao phải loại nghiệm không tầm thường?

Với mọi họ vectơ, ta luôn có:

\[
0\mathbf v_1+\cdots+0\mathbf v_k=\mathbf 0
\]

Nếu chỉ yêu cầu tồn tại một tổ hợp bằng vectơ không, mọi họ vectơ đều bị gọi là phụ thuộc. Vì vậy, định nghĩa phải yêu cầu có ít nhất một hệ số khác 0 để phân biệt hai trường hợp.

### 3.2. Dạng tương đương: một vectơ được tạo từ các vectơ còn lại

Họ \(\mathbf v_1,\ldots,\mathbf v_k\) phụ thuộc tuyến tính khi và chỉ khi có ít nhất một vectơ biểu diễn được thành tổ hợp tuyến tính của các vectơ còn lại.

Thật vậy, nếu:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

với một hệ số \(c_j\ne0\), ta chuyển các thành phần khác sang vế phải và chia cho \(c_j\):

\[
\boxed{
\mathbf v_j
=
-\sum_{i\ne j}\frac{c_i}{c_j}\mathbf v_i
}
\]

Ngược lại, nếu một vectơ là tổ hợp tuyến tính của các vectơ còn lại, chuyển tất cả về một phía sẽ tạo ra một quan hệ tuyến tính không tầm thường.

Do đó, phụ thuộc tuyến tính có thể hiểu là trong nhóm có ít nhất một vectơ không bổ sung hướng mới.

## 4. Ví dụ trong không gian hai chiều và ba chiều

### 4.1. Hai vectơ độc lập trong \(\mathbb R^2\)

Xét:

\[
\mathbf v_1=(1,0),\qquad
\mathbf v_2=(0,1)
\]

Giả sử:

\[
c_1(1,0)+c_2(0,1)=(0,0)
\]

So sánh tọa độ:

\[
(c_1,c_2)=(0,0)
\]

Suy ra:

\[
c_1=c_2=0
\]

Vậy hai vectơ độc lập tuyến tính.

### 4.2. Hai vectơ phụ thuộc trong \(\mathbb R^2\)

Xét:

\[
\mathbf u_1=(1,2),\qquad
\mathbf u_2=(2,4)
\]

Ta thấy:

\[
\mathbf u_2=2\mathbf u_1
\]

hay:

\[
2\mathbf u_1-\mathbf u_2=\mathbf 0
\]

Các hệ số \(2,-1\) không đồng thời bằng 0, nên hai vectơ phụ thuộc tuyến tính.

Về hình học, hai vectơ nằm trên cùng một đường thẳng qua gốc tọa độ.

### 4.3. Ba vectơ độc lập trong \(\mathbb R^3\)

Xét ba vectơ đơn vị:

\[
\mathbf e_1=(1,0,0),\quad
\mathbf e_2=(0,1,0),\quad
\mathbf e_3=(0,0,1)
\]

Nếu:

\[
c_1\mathbf e_1+c_2\mathbf e_2+c_3\mathbf e_3=\mathbf 0
\]

thì:

\[
(c_1,c_2,c_3)=(0,0,0)
\]

Do đó ba vectơ độc lập tuyến tính. Chúng đồng thời sinh ra toàn bộ \(\mathbb R^3\), nên tạo thành một cơ sở.

### 4.4. Ba vectơ phụ thuộc trong \(\mathbb R^3\)

Xét:

\[
\mathbf v_1=(1,0,1),\quad
\mathbf v_2=(0,1,1),\quad
\mathbf v_3=(1,1,2)
\]

Ta có:

\[
\mathbf v_3=\mathbf v_1+\mathbf v_2
\]

hay:

\[
\mathbf v_1+\mathbf v_2-\mathbf v_3=\mathbf 0
\]

Đây là quan hệ không tầm thường, nên ba vectơ phụ thuộc tuyến tính.

### 4.5. Ba vectơ trong \(\mathbb R^2\)

Bất kỳ ba vectơ nào trong \(\mathbb R^2\) đều phụ thuộc tuyến tính. Chẳng hạn:

\[
(1,0),\quad(0,1),\quad(1,1)
\]

có quan hệ:

\[
(1,0)+(0,1)-(1,1)=(0,0)
\]

Điều này không phụ thuộc vào giá trị cụ thể của các vectơ: không gian \(\mathbb R^2\) chỉ có số chiều 2, nên không thể chứa ba vectơ độc lập tuyến tính.

## 5. Cách nhìn hình học

Trong \(\mathbb R^2\):

- Một vectơ khác \(\mathbf 0\) tự nó độc lập.
- Hai vectơ độc lập khi chúng không cùng phương.
- Hai vectơ phụ thuộc khi một vectơ là bội vô hướng của vectơ kia.
- Bất kỳ nhóm có ít nhất ba vectơ đều phụ thuộc.

Trong \(\mathbb R^3\):

- Một vectơ khác \(\mathbf 0\) độc lập.
- Hai vectơ độc lập nếu chúng không cùng phương.
- Ba vectơ độc lập nếu chúng không cùng nằm trong một mặt phẳng đi qua gốc tọa độ.
- Nếu ba vectơ cùng nằm trong một mặt phẳng qua gốc, chúng phụ thuộc.
- Bất kỳ nhóm có ít nhất bốn vectơ đều phụ thuộc.

Cần phân biệt “không cùng phương từng cặp” với “độc lập toàn bộ”. Ba vectơ:

\[
(1,0),\quad(0,1),\quad(1,1)
\]

từng cặp đều không cùng phương, nhưng cả ba vẫn phụ thuộc. Vì vậy kiểm tra từng cặp không đủ để kết luận độc lập cho một nhóm có từ ba vectơ trở lên.

## 6. Các tính chất quan trọng

### 6.1. Họ chứa vectơ không luôn phụ thuộc

Nếu một họ chứa \(\mathbf 0\), ta chọn hệ số của vectơ không bằng 1 và tất cả hệ số còn lại bằng 0. Khi đó:

\[
1\mathbf 0+0\mathbf v_2+\cdots+0\mathbf v_k=\mathbf 0
\]

Đây là quan hệ không tầm thường. Vì vậy họ phụ thuộc tuyến tính.

### 6.2. Một vectơ khác không tạo thành họ độc lập

Với một vectơ \(\mathbf v\ne\mathbf 0\), nếu:

\[
c\mathbf v=\mathbf 0
\]

thì \(c=0\). Do đó tập chỉ gồm một vectơ khác không là độc lập.

Ngược lại, tập chỉ gồm vectơ không là phụ thuộc.

### 6.3. Hai vectơ phụ thuộc khi và chỉ khi cùng phương

Với hai vectơ \(\mathbf u,\mathbf v\), chúng phụ thuộc khi tồn tại \(a,b\), không đồng thời bằng 0, sao cho:

\[
a\mathbf u+b\mathbf v=\mathbf 0
\]

Nếu \(a\ne0\), ta có \(\mathbf u=-(b/a)\mathbf v\). Nếu \(a=0\), thì \(b\ne0\) và \(\mathbf v=\mathbf 0\). Vì vậy hai vectơ phụ thuộc khi một vectơ là bội của vectơ kia, bao gồm trường hợp một trong hai là vectơ không.

### 6.4. Mọi tập con của một họ độc lập đều độc lập

Giả sử \(\{\mathbf v_1,\ldots,\mathbf v_k\}\) độc lập. Lấy một tập con bất kỳ. Nếu tập con đó phụ thuộc, ta có một quan hệ tuyến tính không tầm thường trên các vectơ trong tập con. Gán hệ số 0 cho các vectơ bị bỏ đi, ta thu được một quan hệ không tầm thường của toàn bộ họ, mâu thuẫn với tính độc lập.

Do đó mọi tập con của một họ độc lập đều độc lập.

### 6.5. Mọi họ chứa một họ phụ thuộc đều phụ thuộc

Nếu một tập con đã có quan hệ tuyến tính không tầm thường bằng vectơ không, thêm các vectơ khác vào không thể loại bỏ quan hệ đó. Chỉ cần đặt hệ số của các vectơ mới bằng 0.

Vì vậy mọi họ chứa một họ phụ thuộc đều phụ thuộc.

### 6.6. Thêm một vectơ mới vào họ độc lập

Giả sử \(\mathbf v_1,\ldots,\mathbf v_k\) độc lập. Họ mở rộng:

\[
\mathbf v_1,\ldots,\mathbf v_k,\mathbf w
\]

độc lập khi và chỉ khi:

\[
\boxed{
\mathbf w\notin
\operatorname{span}\{\mathbf v_1,\ldots,\mathbf v_k\}
}
\]

Nếu \(\mathbf w\) thuộc không gian sinh cũ, nó là tổ hợp tuyến tính của các vectơ trước, nên cả họ phụ thuộc. Nếu \(\mathbf w\) không thuộc không gian sinh cũ, một quan hệ tuyến tính bằng 0 có hệ số của \(\mathbf w\) khác 0 sẽ biểu diễn \(\mathbf w\) thành tổ hợp tuyến tính của các vectơ cũ, trái giả thiết. Do đó hệ số của \(\mathbf w\) phải bằng 0; tính độc lập cũ buộc mọi hệ số còn lại cũng bằng 0.

### 6.7. Giới hạn số lượng vectơ độc lập

Nếu \(V\) có số chiều hữu hạn \(n\), mọi họ gồm nhiều hơn \(n\) vectơ đều phụ thuộc tuyến tính.

Đặc biệt:

\[
\boxed{
k>n
\implies
\mathbf v_1,\ldots,\mathbf v_k
\text{ phụ thuộc}
}
\]

Chiều ngược lại không đúng: một họ có không quá \(n\) vectơ vẫn có thể phụ thuộc. Ví dụ hai vectơ trong \(\mathbb R^3\) có thể cùng phương.

## 7. Kiểm tra bằng hệ phương trình thuần nhất

Với các vectơ trong \(\mathbb R^m\), đặt chúng làm cột của ma trận:

\[
A=
\begin{bmatrix}
|&|&&|\\
\mathbf v_1&\mathbf v_2&\cdots&\mathbf v_k\\
|&|&&|
\end{bmatrix}
\]

Một tổ hợp tuyến tính bằng vectơ không:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

tương đương với hệ phương trình ma trận:

\[
\boxed{A\mathbf c=\mathbf 0}
\]

trong đó:

\[
\mathbf c=
\begin{bmatrix}
c_1\\c_2\\\vdots\\c_k
\end{bmatrix}
\]

Vì thế:

\[
\boxed{
\begin{aligned}
&\mathbf v_1,\ldots,\mathbf v_k
\text{ độc lập}\\
&\iff A\mathbf c=\mathbf 0
\text{ chỉ có nghiệm }\mathbf c=\mathbf 0
\end{aligned}
}
\]

Nếu hệ thuần nhất có nghiệm khác 0, các cột phụ thuộc tuyến tính.

Đây là cách kiểm tra tổng quát cho vectơ trong không gian tọa độ. Ta không cần suy luận hình học khi số chiều lớn; chỉ cần giải hệ phương trình thuần nhất.

## 8. Khử Gauss và hạng ma trận

### 8.1. Tiêu chuẩn hạng

Hạng của ma trận \(A\), ký hiệu \(\operatorname{rank}(A)\), là số cột độc lập tuyến tính lớn nhất, đồng thời bằng số pivot trong dạng bậc thang hàng.

Với ma trận có \(k\) cột:

\[
\boxed{
\mathbf v_1,\ldots,\mathbf v_k
\text{ độc lập}
\iff
\operatorname{rank}(A)=k
}
\]

Nếu:

\[
\operatorname{rank}(A)<k
\]

thì có ít nhất một cột là tổ hợp tuyến tính của các cột còn lại.

Theo định lý hạng–không gian nghiệm:

\[
\operatorname{rank}(A)+\operatorname{nullity}(A)=k
\]

trong đó nullity là số chiều của không gian nghiệm \(A\mathbf c=\mathbf 0\). Vì thế hệ chỉ có nghiệm tầm thường khi và chỉ khi rank bằng số cột.

### 8.2. Các bước khử Gauss

Để kiểm tra các vectơ có độc lập hay không:

1. Xếp các vectơ thành các cột của ma trận \(A\).
2. Dùng phép biến đổi sơ cấp trên hàng để đưa \(A\) về dạng bậc thang.
3. Đếm số cột chứa pivot.
4. Nếu mỗi cột đều có pivot, các vectơ độc lập.
5. Nếu có cột không pivot, các vectơ phụ thuộc.

Các phép biến đổi sơ cấp trên hàng tương đương nhân ma trận bên trái với một ma trận khả nghịch. Vì vậy chúng bảo toàn tập nghiệm của \(A\mathbf c=\mathbf 0\), nên bảo toàn tính độc lập của các cột.

### 8.3. Ví dụ phụ thuộc qua khử Gauss

Xét:

\[
\mathbf v_1=
\begin{bmatrix}1\\2\\1\end{bmatrix},\quad
\mathbf v_2=
\begin{bmatrix}0\\1\\1\end{bmatrix},\quad
\mathbf v_3=
\begin{bmatrix}1\\3\\2\end{bmatrix}
\]

Lập ma trận:

\[
A=
\begin{bmatrix}
1&0&1\\
2&1&3\\
1&1&2
\end{bmatrix}
\]

Khử Gauss:

\[
\begin{bmatrix}
1&0&1\\
2&1&3\\
1&1&2
\end{bmatrix}
\longrightarrow
\begin{bmatrix}
1&0&1\\
0&1&1\\
0&1&1
\end{bmatrix}
\longrightarrow
\begin{bmatrix}
1&0&1\\
0&1&1\\
0&0&0
\end{bmatrix}
\]

Có hai pivot, nên:

\[
\operatorname{rank}(A)=2<3
\]

Ba vectơ phụ thuộc tuyến tính. Thật vậy:

\[
\mathbf v_3=\mathbf v_1+\mathbf v_2
\]

### 8.4. Ví dụ độc lập qua khử Gauss

Xét:

\[
A=
\begin{bmatrix}
1&0&0\\
0&1&0\\
0&0&1
\end{bmatrix}
\]

Ma trận có ba pivot, bằng số cột. Ba cột độc lập tuyến tính và tạo thành cơ sở chuẩn của \(\mathbb R^3\).

## 9. Tiêu chuẩn định thức trong không gian vuông

Nếu có đúng \(n\) vectơ trong \(\mathbb R^n\), ta lập ma trận vuông \(A\) có các vectơ làm cột. Khi đó:

\[
\boxed{
\mathbf v_1,\ldots,\mathbf v_n
\text{ độc lập}
\iff
\det(A)\ne0
}
\]

Nếu:

\[
\det(A)=0
\]

thì các cột phụ thuộc tuyến tính.

Ví dụ, xét:

\[
\mathbf v_1=
\begin{bmatrix}1\\0\\1\end{bmatrix},\quad
\mathbf v_2=
\begin{bmatrix}0\\1\\1\end{bmatrix},\quad
\mathbf v_3=
\begin{bmatrix}1\\1\\0\end{bmatrix}
\]

Ma trận có các cột trên:

\[
A=
\begin{bmatrix}
1&0&1\\
0&1&1\\
1&1&0
\end{bmatrix}
\]

Định thức:

\[
\det(A)=-2\ne0
\]

Vì vậy ba vectơ độc lập tuyến tính.

### 9.1. Ý nghĩa hình học của định thức

Trong \(\mathbb R^2\), trị tuyệt đối định thức của hai vectơ cột bằng diện tích hình bình hành do chúng tạo ra. Nếu định thức bằng 0, diện tích bằng 0, hai vectơ cùng phương.

Trong \(\mathbb R^3\), trị tuyệt đối định thức của ba vectơ cột bằng thể tích khối hộp song song. Nếu định thức bằng 0, thể tích bằng 0, ba vectơ cùng nằm trong một mặt phẳng qua gốc.

Trong số chiều cao hơn, định thức tiếp tục biểu diễn hệ số thay đổi thể tích có hướng. Định thức khác 0 cho biết các vectơ tạo thành một hệ tọa độ đầy đủ của không gian.

### 9.2. Khi nào không dùng định thức?

Định thức chỉ áp dụng trực tiếp cho ma trận vuông. Nếu có \(k\) vectơ trong \(\mathbb R^m\) với \(k\ne m\), ta nên dùng hạng ma trận hoặc giải hệ \(A\mathbf c=\mathbf 0\).

Đặc biệt, nếu \(k>m\), các vectơ chắc chắn phụ thuộc vì số vectơ lớn hơn số chiều. Nếu \(k<m\), vẫn cần kiểm tra hạng; không thể kết luận độc lập chỉ từ việc có ít vectơ hơn số chiều.

## 10. Độc lập tuyến tính, không gian sinh và cơ sở

Một tập vectơ có thể độc lập nhưng không sinh ra toàn bộ không gian; cũng có thể sinh ra toàn bộ không gian nhưng phụ thuộc.

### 10.1. Độc lập chưa đủ để sinh toàn bộ không gian

Trong \(\mathbb R^3\), hai vectơ:

\[
(1,0,0),\quad(0,1,0)
\]

độc lập tuyến tính nhưng chỉ sinh ra mặt phẳng \(z=0\), không phải toàn bộ \(\mathbb R^3\).

### 10.2. Sinh toàn bộ không gian chưa đủ để độc lập

Trong \(\mathbb R^2\), ba vectơ:

\[
(1,0),\quad(0,1),\quad(1,1)
\]

sinh ra toàn bộ \(\mathbb R^2\), vì hai vectơ đầu đã đủ. Nhưng cả ba phụ thuộc vì vectơ thứ ba là tổng của hai vectơ đầu.

### 10.3. Cơ sở

Một tập vectơ \(B\) là **cơ sở** của không gian vectơ \(V\) nếu:

1. \(B\) độc lập tuyến tính.
2. \(B\) sinh ra toàn bộ \(V\).

Vì vậy, cơ sở là một hệ vectơ vừa không dư thừa, vừa đủ để biểu diễn mọi vectơ trong không gian.

Trong không gian có số chiều hữu hạn \(n\), mọi cơ sở đều có đúng \(n\) vectơ. Số \(n\) được gọi là số chiều của không gian:

\[
\dim(V)=n
\]

### 10.4. Tính duy nhất của tọa độ theo cơ sở

Nếu \(B=\{\mathbf b_1,\ldots,\mathbf b_n\}\) là cơ sở, mỗi vectơ \(\mathbf v\in V\) có biểu diễn duy nhất:

\[
\mathbf v=c_1\mathbf b_1+\cdots+c_n\mathbf b_n
\]

Tính tồn tại đến từ điều kiện sinh. Tính duy nhất đến từ độc lập: nếu có hai cách biểu diễn, lấy hiệu hai biểu thức sẽ tạo ra một quan hệ tuyến tính bằng 0. Vì các vectơ cơ sở độc lập, mọi hệ số chênh lệch phải bằng 0.

Đây là lý do độc lập tuyến tính quan trọng đối với biểu diễn tọa độ, giải mã dữ liệu và xây dựng hệ cơ sở trong tính toán.

## 11. Một số kết quả suy ra từ số chiều

Trong không gian vectơ hữu hạn chiều \(n\):

- Mọi họ gồm hơn \(n\) vectơ đều phụ thuộc.
- Mọi họ độc lập có nhiều nhất \(n\) vectơ.
- Mọi họ sinh ra toàn bộ không gian có ít nhất \(n\) vectơ.
- Một họ gồm đúng \(n\) vectơ độc lập tự động là cơ sở.
- Một họ gồm đúng \(n\) vectơ sinh ra toàn bộ không gian tự động độc lập.

Hai kết quả cuối rất hữu ích khi kiểm tra một tập \(n\) vectơ trong không gian \(n\) chiều. Chỉ cần chứng minh độc lập hoặc chứng minh sinh, điều kiện còn lại tự động đúng.

Ví dụ, trong \(\mathbb R^3\), nếu có ba vectơ độc lập, chúng tạo thành cơ sở. Nếu ba vectơ sinh ra toàn bộ \(\mathbb R^3\), chúng cũng phải độc lập.

## 12. Không gian vectơ có số chiều vô hạn

Định nghĩa độc lập tuyến tính vẫn áp dụng cho các họ vectơ trong không gian vô hạn chiều. Một họ bất kỳ được gọi là độc lập nếu mọi quan hệ tuyến tính hữu hạn bằng vectơ không đều có tất cả hệ số bằng 0.

Nói cách khác, với một họ có thể vô hạn, mỗi quan hệ tuyến tính chỉ được phép sử dụng hữu hạn vectơ:

\[
\sum_{i\in I_0}c_i\mathbf v_i=\mathbf 0
\]

trong đó \(I_0\) là một tập chỉ số hữu hạn.

Ví dụ, trong không gian đa thức \(P(\mathbb R)\), họ:

\[
1,x,x^2,x^3,\ldots
\]

độc lập tuyến tính. Thật vậy, nếu:

\[
c_0+c_1x+\cdots+c_dx^d=0
\]

là đa thức không, mọi hệ số của nó phải bằng 0:

\[
c_0=c_1=\cdots=c_d=0
\]

Điều này cho thấy không gian đa thức có số chiều vô hạn: không tồn tại một số hữu hạn vectơ có thể sinh ra mọi đa thức.

## 13. Ứng dụng trong khoa học máy tính

### 13.1. Phân tích hạng dữ liệu

Giả sử mỗi cột của ma trận dữ liệu biểu diễn một đặc trưng. Nếu một cột là tổ hợp tuyến tính của các cột khác, đặc trưng đó không bổ sung chiều tuyến tính mới.

Ví dụ:

\[
x_3=x_1+x_2
\]

thì ba cột đặc trưng phụ thuộc tuyến tính. Ma trận dữ liệu không có hạng bằng 3; mô hình tuyến tính có thể gặp tham số không xác định duy nhất nếu chỉ dựa trên các đặc trưng đó.

Phân tích hạng giúp phát hiện đặc trưng dư thừa, đa cộng tuyến hoàn hảo và khả năng rút gọn biểu diễn.

### 13.2. Giải hệ phương trình tuyến tính

Hệ:

\[
A\mathbf x=\mathbf b
\]

có nghiệm duy nhất khi và chỉ khi các cột của \(A\) độc lập tuyến tính và hệ tương thích. Với ma trận có \(n\) cột, điều kiện độc lập là:

\[
\operatorname{rank}(A)=n
\]

Nếu các cột phụ thuộc, tồn tại vectơ khác 0 trong không gian nghiệm của hệ thuần nhất \(A\mathbf x=\mathbf 0\). Khi hệ có một nghiệm riêng, cộng một nghiệm thuần nhất khác 0 có thể tạo ra nghiệm khác, nên nghiệm không duy nhất.

### 13.3. Biểu diễn dữ liệu và nén chiều

Một tập vectơ độc lập tạo ra các hướng tuyến tính khác nhau. Nếu các vectơ phụ thuộc, một số hướng có thể được loại bỏ mà không làm thay đổi không gian sinh.

Các phương pháp như phân tích hạng, phân rã QR và phân rã giá trị suy biến (SVD) sử dụng cấu trúc độc lập tuyến tính để tìm số chiều hiệu dụng, xây dựng cơ sở trực chuẩn hoặc xấp xỉ dữ liệu bằng một không gian con có số chiều thấp hơn.

### 13.4. Phân tích đồ thị và tổ hợp

Trong một số mô hình đồ thị, các vectơ biểu diễn cạnh, chu trình hoặc ràng buộc có thể được xếp thành ma trận. Hạng và quan hệ phụ thuộc tuyến tính giúp xác định số ràng buộc độc lập, số chiều của không gian chu trình và cấu trúc của các hệ phương trình trên đồ thị.

## 14. Lưu ý khi tính toán trên máy

Trong toán học chính xác, hệ số được xét trên trường \(\mathbb R\), \(\mathbb Q\) hoặc \(\mathbb C\), và khử Gauss dùng phép toán chính xác. Trong máy tính, dữ liệu thường được lưu bằng số dấu phẩy động nên sai số làm tròn có thể khiến một ma trận gần suy biến bị đánh giá nhầm là có hạng đầy đủ hoặc thiếu hạng.

Một số lưu ý:

- Với dữ liệu nguyên hoặc hữu tỷ nhỏ, có thể dùng số học chính xác nếu chi phí tính toán cho phép.
- Với dữ liệu dấu phẩy động, cần chọn ngưỡng dung sai dựa trên độ lớn dữ liệu và mục tiêu ứng dụng.
- QR có pivoting và SVD thường ổn định hơn khi đánh giá hạng số.
- Một giá trị kỳ dị rất nhỏ không nhất thiết bằng 0 về mặt đại số; nó có thể biểu thị gần phụ thuộc tuyến tính.
- Cần phân biệt **phụ thuộc chính xác** với **phụ thuộc gần đúng**.

Ví dụ, hai vectơ:

\[
(1,1),\qquad(1,1+10^{-12})
\]

độc lập chính xác trong \(\mathbb R^2\), nhưng gần song song. Một thuật toán số có thể xem ma trận tạo bởi chúng gần suy biến tùy theo dung sai.

Vì vậy, kết quả tính hạng số cần được diễn giải cùng độ chính xác dữ liệu và tiêu chuẩn dung sai đã chọn.

## 15. Quy trình kiểm tra độc lập tuyến tính

Khi được cho một nhóm vectơ, hãy thực hiện theo trình tự:

1. **Xác định không gian:** tất cả vectơ phải thuộc cùng một không gian vectơ trên cùng trường.
2. **Đếm số vectơ và số chiều:** nếu số vectơ lớn hơn số chiều hữu hạn, kết luận ngay là phụ thuộc.
3. **Kiểm tra vectơ không hoặc vectơ trùng/bội:** nếu có vectơ không hoặc một vectơ là bội của vectơ khác, nhóm phụ thuộc.
4. **Viết quan hệ tổng quát:** đặt \(c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0\).
5. **Lập ma trận:** đặt các vectơ làm cột để có hệ \(A\mathbf c=\mathbf 0\).
6. **Khử Gauss:** tìm hạng hoặc giải hệ thuần nhất.
7. **Kết luận:** nếu chỉ có nghiệm tầm thường thì độc lập; nếu có nghiệm khác 0 thì phụ thuộc.
8. **Dùng định thức khi phù hợp:** chỉ dùng trực tiếp nếu ma trận vuông.
9. **Diễn giải quan hệ:** nếu phụ thuộc, chỉ ra một vectơ là tổ hợp tuyến tính của các vectơ khác.
10. **Kiểm tra số học:** với dữ liệu dấu phẩy động, nêu rõ ngưỡng dung sai và khả năng gần phụ thuộc.

### 15.1. Bảng chọn phương pháp

| Tình huống | Phương pháp phù hợp |
|---|---|
| Một hoặc hai vectơ trong không gian nhỏ | Kiểm tra trực tiếp định nghĩa hoặc hình học |
| Nhiều vectơ trong \(\mathbb R^m\) | Lập ma trận và khử Gauss |
| Đúng \(n\) vectơ trong \(\mathbb R^n\) | Có thể dùng định thức |
| Số vectơ lớn hơn số chiều | Kết luận phụ thuộc ngay |
| Muốn tìm quan hệ phụ thuộc cụ thể | Giải \(A\mathbf c=\mathbf 0\) |
| Dữ liệu số dấu phẩy động | QR pivoting hoặc SVD với dung sai phù hợp |

## 16. Những lỗi thường gặp

1. **Quên điều kiện nghiệm không tầm thường:** phương trình tổ hợp bằng 0 luôn có nghiệm tất cả hệ số bằng 0; phải tìm nghiệm khác 0 để kết luận phụ thuộc.
2. **Nhầm số vectơ với số chiều:** có không quá \(n\) vectơ trong không gian \(n\) chiều chưa bảo đảm độc lập.
3. **Chỉ kiểm tra từng cặp:** ba vectơ có thể từng cặp không cùng phương nhưng cả nhóm vẫn phụ thuộc.
4. **Cho rằng mọi vectơ đều phải khác 0:** nếu một vectơ bằng 0, cả họ lập tức phụ thuộc.
5. **Dùng định thức cho ma trận không vuông:** cần dùng hạng hoặc hệ thuần nhất trong trường hợp tổng quát.
6. **Đếm pivot sai:** phải đếm pivot của ma trận bậc thang, không chỉ đếm số hàng khác 0 nếu chưa đưa về dạng bậc thang.
7. **Nhầm độc lập với sinh:** độc lập nghĩa là không dư thừa; sinh nghĩa là đủ bao phủ không gian.
8. **Nhầm phụ thuộc với vectơ bằng nhau:** hai vectơ có thể khác nhau nhưng vẫn phụ thuộc nếu một vectơ là bội của vectơ kia.
9. **Bỏ qua trường vô hướng:** độc lập tuyến tính được xét trên một trường cụ thể; thay trường có thể làm thay đổi kết quả trong một số không gian.
10. **Coi gần phụ thuộc là phụ thuộc chính xác:** ma trận có định thức rất nhỏ nhưng khác 0 vẫn khả nghịch trong số học chính xác.
11. **Kết luận nghiệm hệ phương trình chỉ từ tính độc lập:** cột độc lập bảo đảm hệ \(A\mathbf x=\mathbf b\) có nhiều nhất một nghiệm; vẫn cần điều kiện tương thích để có nghiệm.
12. **Không nêu quan hệ phụ thuộc:** khi kết luận phụ thuộc, việc chỉ ra các hệ số không tầm thường giúp kết quả có thể kiểm tra trực tiếp.

## 17. Bài tập tự kiểm tra

**Bài 1.** Phát biểu định nghĩa độc lập tuyến tính của \(\mathbf v_1,\ldots,\mathbf v_k\).

**Đáp án:** Nếu:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

chỉ có nghiệm \(c_1=\cdots=c_k=0\), thì họ vectơ độc lập tuyến tính.

**Bài 2.** Họ có chứa vectơ không có thể độc lập không?

**Đáp án:** Không. Chọn hệ số của vectơ không bằng 1 và các hệ số còn lại bằng 0 sẽ tạo quan hệ không tầm thường.

**Bài 3.** Ba vectơ trong \(\mathbb R^2\) có thể độc lập tuyến tính không?

**Đáp án:** Không. Số vectơ lớn hơn số chiều nên chúng luôn phụ thuộc.

**Bài 4.** Kiểm tra hai vectơ \((1,2)\) và \((3,6)\) có độc lập không.

**Đáp án:** Không, vì:

\[
(3,6)=3(1,2)
\]

nên chúng phụ thuộc.

**Bài 5.** Cho ba vectơ:

\[
\mathbf v_1=(1,0,1),\quad
\mathbf v_2=(0,1,1),\quad
\mathbf v_3=(1,1,2)
\]

Hãy tìm một quan hệ phụ thuộc.

**Đáp án:**

\[
\mathbf v_1+\mathbf v_2-\mathbf v_3=\mathbf 0
\]

**Bài 6.** Ma trận \(A\) có 4 cột và \(\operatorname{rank}(A)=4\). Các cột có độc lập không?

**Đáp án:** Có. Hạng bằng số cột nên hệ \(A\mathbf c=\mathbf 0\) chỉ có nghiệm tầm thường.

**Bài 7.** Khi nào có thể dùng định thức để kiểm tra độc lập của các vectơ trong \(\mathbb R^n\)?

**Đáp án:** Khi có đúng \(n\) vectơ, lập được ma trận vuông \(n\times n\). Độc lập khi và chỉ khi định thức khác 0.

**Bài 8.** Một họ vectơ độc lập có nhất thiết sinh toàn bộ không gian không?

**Đáp án:** Không. Ví dụ hai vectơ \((1,0,0)\), \((0,1,0)\) độc lập trong \(\mathbb R^3\), nhưng chỉ sinh ra mặt phẳng \(z=0\).

**Bài 9.** Vì sao các cột phụ thuộc làm hệ \(A\mathbf x=\mathbf b\) không thể có nghiệm duy nhất nếu hệ có nghiệm?

**Đáp án:** Vì tồn tại \(\mathbf z\ne\mathbf 0\) sao cho \(A\mathbf z=\mathbf 0\). Nếu \(\mathbf x_0\) là nghiệm thì \(\mathbf x_0+\mathbf z\) cũng là nghiệm và khác \(\mathbf x_0\).

## Kết luận

Một họ vectơ độc lập tuyến tính khi quan hệ:

\[
c_1\mathbf v_1+\cdots+c_k\mathbf v_k=\mathbf 0
\]

chỉ có nghiệm tất cả hệ số bằng 0. Nếu có một nghiệm không tầm thường, họ vectơ phụ thuộc và ít nhất một vectơ có thể biểu diễn bằng các vectơ còn lại.

Trong không gian hữu hạn chiều, tính độc lập được kiểm tra bằng hệ thuần nhất \(A\mathbf c=\mathbf 0\), hạng ma trận hoặc định thức trong trường hợp vuông. Độc lập kết hợp với điều kiện sinh tạo thành cơ sở; cơ sở bảo đảm mọi vectơ có tọa độ duy nhất.

Khi áp dụng, cần xác định đúng không gian và trường vô hướng, phân biệt độc lập với sinh, kiểm tra cả nhóm thay vì chỉ từng cặp, và thận trọng với sai số số học khi tính trên máy. Những nguyên tắc này là nền tảng cho giải hệ tuyến tính, phân tích dữ liệu, giảm chiều và lập luận về cấu trúc của không gian vectơ.
