# Hệ phương trình tuyến tính và ma trận mở rộng

Hệ phương trình tuyến tính mô tả nhiều điều kiện cùng ràng buộc một tập ẩn. Thay vì giải từng phương trình riêng lẻ, ta có thể gom toàn bộ hệ số và hằng số vào một cấu trúc ma trận. **Ma trận mở rộng** giữ cả ma trận hệ số lẫn vế phải, giúp thực hiện phép khử Gauss một cách có hệ thống.

Thông qua các phép biến đổi sơ cấp trên hàng, ta đưa hệ về dạng bậc thang hoặc bậc thang rút gọn mà vẫn bảo toàn tập nghiệm. Vị trí các phần tử dẫn đầu (pivot) cho biết ẩn nào được xác định, ẩn nào tự do; một hàng có dạng \(0= c\) với \(c\ne0\) cho biết hệ vô nghiệm. Các khái niệm hạng ma trận và số ẩn cho phép phân loại hệ thành có nghiệm duy nhất, vô số nghiệm hoặc không có nghiệm.

## 1. Hệ phương trình tuyến tính

### 1.1. Phương trình tuyến tính

Một phương trình tuyến tính với n ẩn có dạng:

\[
a_1x_1+a_2x_2+\cdots+a_nx_n=b,
\]

trong đó \(a_1,\ldots,a_n\) và b là các hệ số đã biết; \(x_1,\ldots,x_n\) là các ẩn.

Các ẩn chỉ xuất hiện ở lũy thừa bậc một và không nhân với nhau. Ví dụ:

\[
2x+3y-z=7
\]

là phương trình tuyến tính. Phương trình \(xy+z=4\) không tuyến tính vì có tích hai ẩn; \(x^2+y=3\) không tuyến tính vì có bình phương ẩn.

### 1.2. Hệ m phương trình, n ẩn

Một hệ tuyến tính gồm m phương trình với n ẩn:

\[
\begin{cases}
a_{11}x_1+a_{12}x_2+\cdots+a_{1n}x_n=b_1,\\
a_{21}x_1+a_{22}x_2+\cdots+a_{2n}x_n=b_2,\\
\qquad\vdots\\
a_{m1}x_1+a_{m2}x_2+\cdots+a_{mn}x_n=b_m.
\end{cases}
\]

Một nghiệm của hệ là bộ \((x_1,\ldots,x_n)\) thỏa mãn đồng thời tất cả m phương trình.

### 1.3. Ba khả năng về nghiệm

Một hệ tuyến tính trên trường số thực có thể:

- **Vô nghiệm:** không có bộ giá trị nào thỏa tất cả phương trình.
- **Có nghiệm duy nhất:** chỉ có một bộ giá trị thỏa hệ.
- **Có vô số nghiệm:** có nhiều bộ giá trị thỏa hệ, thường được mô tả bằng một hoặc nhiều tham số tự do.

Không có trường hợp một hệ tuyến tính có đúng hai, ba hay một số hữu hạn lớn hơn một nghiệm. Nếu có hai nghiệm phân biệt thì mọi tổ hợp affine thích hợp của chúng cũng tạo ra các nghiệm, dẫn đến vô số nghiệm.

### 1.4. Ví dụ mô hình hóa

Một cửa hàng bán hai loại sản phẩm. Gọi x và y là số lượng bán ra. Nếu tổng số sản phẩm là 30 và tổng giá trị là 240 nghìn đồng, với giá lần lượt là 10 và 6 nghìn đồng, ta có:

\[
\begin{cases}
x+y=30,\\
10x+6y=240.
\end{cases}
\]

Hệ phương trình biểu diễn hai ràng buộc cần thỏa đồng thời.

## 2. Viết hệ dưới dạng ma trận

### 2.1. Ma trận hệ số

Từ hệ m phương trình n ẩn, lấy các hệ số của từng ẩn theo đúng thứ tự để tạo ma trận:

\[
A=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1n}\\
a_{21}&a_{22}&\cdots&a_{2n}\\
\vdots&\vdots&\ddots&\vdots\\
a_{m1}&a_{m2}&\cdots&a_{mn}
\end{bmatrix}.
\]

A có m hàng và n cột, nên kích thước là \(m\times n\).

### 2.2. Vector ẩn và vector hằng số

Gom các ẩn thành vector cột:

\[
\mathbf{x}=
\begin{bmatrix}
x_1\\x_2\\\vdots\\x_n
\end{bmatrix}
\]

và các hằng số vế phải thành:

\[
\mathbf{b}=
\begin{bmatrix}
b_1\\b_2\\\vdots\\b_m
\end{bmatrix}.
\]

### 2.3. Dạng ma trận

Toàn bộ hệ có thể viết gọn:

\[
\boxed{A\mathbf{x}=\mathbf{b}.}
\]

Phép nhân ma trận \(A\mathbf{x}\) tạo ra vector gồm vế trái của từng phương trình. Vì vậy phương trình ma trận tương đương với hệ ban đầu.

### 2.4. Ma trận mở rộng

Ghép vector hằng số vào bên phải ma trận hệ số:

\[
\boxed{
[A\mid\mathbf{b}]
=
\begin{bmatrix}
a_{11}&a_{12}&\cdots&a_{1n}&\mid&b_1\\
a_{21}&a_{22}&\cdots&a_{2n}&\mid&b_2\\
\vdots&\vdots&\ddots&\vdots&\mid&\vdots\\
a_{m1}&a_{m2}&\cdots&a_{mn}&\mid&b_m
\end{bmatrix}.
}
\]

Ma trận mở rộng có m hàng và \(n+1\) cột. Vạch đứng chỉ phân cách cột hệ số với cột hằng số; nó không phải một phép toán.

### 2.5. Ví dụ lập ma trận mở rộng

Cho hệ:

\[
\begin{cases}
2x+y=5,\\
x-y=1.
\end{cases}
\]

Ma trận hệ số:

\[
A=\begin{bmatrix}2&1\\1&-1\end{bmatrix},
\qquad
\mathbf b=\begin{bmatrix}5\\1\end{bmatrix}.
\]

Ma trận mở rộng:

\[
\left[
\begin{array}{cc|c}
2&1&5\\
1&-1&1
\end{array}
\right].
\]

Mỗi hàng tương ứng với một phương trình; hai cột đầu lần lượt là hệ số của x và y, cột cuối là vế phải.

## 3. Phép biến đổi sơ cấp trên hàng

### 3.1. Ba phép biến đổi được phép

Ta có thể thực hiện ba loại phép biến đổi sơ cấp trên hàng:

1. **Đổi chỗ hai hàng:** \(R_i\leftrightarrow R_j\).
2. **Nhân một hàng với số khác 0:** \(R_i\leftarrow cR_i\), với \(c\ne0\).
3. **Cộng bội của một hàng vào hàng khác:** \(R_i\leftarrow R_i+cR_j\).

Các phép này được gọi là phép biến đổi hàng sơ cấp.

### 3.2. Vì sao nghiệm được bảo toàn?

- Đổi chỗ hai phương trình không làm thay đổi điều kiện phải thỏa.
- Nhân cả hai vế của một phương trình với số khác 0 tạo ra phương trình tương đương.
- Cộng một bội của phương trình này vào phương trình khác tạo ra một hệ tương đương, vì phép biến đổi có thể đảo ngược bằng cách trừ lại bội đó.

Do mọi phép biến đổi đều khả nghịch, tập nghiệm của hệ không đổi.

### 3.3. Áp dụng trên ma trận mở rộng

Khi làm việc với ma trận mở rộng, phải thực hiện phép biến đổi trên **toàn bộ hàng**, bao gồm cả cột hằng số. Nếu chỉ biến đổi các hệ số mà bỏ qua cột cuối, ta đã thay đổi hệ phương trình.

### 3.4. Phép biến đổi không được tùy tiện dùng

Không được chia một hàng cho 0. Cũng không nên thực hiện phép biến đổi cột như thể nó bảo toàn cùng hệ phương trình: đổi cột hệ số thường tương ứng với đổi vai trò hoặc thứ tự biến, còn thao tác trên cột hằng số có thể thay đổi vế phải.

Đổi thứ tự các cột biến vẫn có thể dùng nếu đồng thời ghi nhận hoán vị tương ứng của các ẩn, nhưng đó là một phép đổi cách biểu diễn cần theo dõi cẩn thận, không phải phép biến đổi hàng sơ cấp trong thuật toán khử Gauss.

## 4. Dạng bậc thang và pivot

### 4.1. Dạng bậc thang hàng

Một ma trận ở dạng bậc thang hàng (row echelon form, REF) nếu:

- Mọi hàng toàn số 0 nằm dưới các hàng có phần tử khác 0.
- Phần tử khác 0 đầu tiên của mỗi hàng khác 0 (pivot) nằm về bên phải pivot của hàng phía trên.
- Các phần tử bên dưới mỗi pivot đều bằng 0.

Ví dụ:

\[
\begin{bmatrix}
1&2&-1&\mid&3\\
0&1&4&\mid&2\\
0&0&0&\mid&0
\end{bmatrix}
\]

là dạng bậc thang hàng.

### 4.2. Pivot

Pivot là phần tử dẫn đầu khác 0 của một hàng trong dạng bậc thang. Cột chứa pivot được gọi là cột pivot.

Pivot giúp xác định ẩn cơ bản. Một cột không chứa pivot tương ứng với một ẩn tự do, nếu hệ nhất quán.

### 4.3. Hạng ma trận

Hạng của ma trận A, ký hiệu \(\operatorname{rank}(A)\), là số pivot trong dạng bậc thang của A. Hạng không thay đổi dưới các phép biến đổi hàng sơ cấp.

Hạng cho biết số phương trình độc lập tuyến tính trong hệ sau khi loại bỏ các phương trình phụ thuộc.

### 4.4. Dạng bậc thang rút gọn

Ma trận ở dạng bậc thang rút gọn (reduced row echelon form, RREF) nếu thỏa các điều kiện của REF và thêm:

- Mỗi pivot bằng 1.
- Trong cột chứa pivot, mọi phần tử khác đều bằng 0, cả phía trên lẫn phía dưới pivot.

Ví dụ:

\[
\begin{bmatrix}
1&0&2&\mid&4\\
0&1&-3&\mid&1\\
0&0&0&\mid&0
\end{bmatrix}.
\]

RREF của một ma trận là duy nhất, dù có nhiều chuỗi phép biến đổi hàng khác nhau để đạt đến nó.

## 5. Khử Gauss

### 5.1. Mục tiêu

Khử Gauss (Gaussian elimination) dùng các phép biến đổi hàng để đưa ma trận mở rộng về dạng bậc thang. Sau đó ta giải từ hàng cuối lên (back substitution).

Các bước tổng quát:

1. Chọn một pivot khác 0 trong cột đang xét.
2. Nếu cần, đổi hàng để đưa pivot về vị trí hiện tại.
3. Dùng pivot để khử các phần tử bên dưới nó.
4. Chuyển sang cột và hàng tiếp theo.
5. Tiếp tục cho đến khi không còn pivot hoặc đã xử lý hết hàng.
6. Kiểm tra hàng mâu thuẫn rồi thế ngược để tìm nghiệm.

### 5.2. Ví dụ đầy đủ

Giải hệ:

\[
\begin{cases}
2x+y=5,\\
x-y=1.
\end{cases}
\]

Ma trận mở rộng ban đầu:

\[
\left[
\begin{array}{cc|c}
2&1&5\\
1&-1&1
\end{array}
\right].
\]

Đổi hai hàng:

\[
R_1\leftrightarrow R_2
\quad\Longrightarrow\quad
\left[
\begin{array}{cc|c}
1&-1&1\\
2&1&5
\end{array}
\right].
\]

Khử phần tử 2 bên dưới pivot:

\[
R_2\leftarrow R_2-2R_1
\]

\[
\Longrightarrow
\left[
\begin{array}{cc|c}
1&-1&1\\
0&3&3
\end{array}
\right].
\]

Chia hàng thứ hai cho 3:

\[
R_2\leftarrow\frac13R_2
\quad\Longrightarrow\quad
\left[
\begin{array}{cc|c}
1&-1&1\\
0&1&1
\end{array}
\right].
\]

Ma trận đã ở dạng bậc thang. Nó tương ứng với:

\[
\begin{cases}
x-y=1,\\
y=1.
\end{cases}
\]

Thế ngược:

\[
y=1,\qquad x-1=1\Rightarrow x=2.
\]

Nghiệm duy nhất:

\[
\boxed{(x,y)=(2,1).}
\]

### 5.3. Khử Gauss không cần chuẩn hóa pivot

Trong quá trình khử, không bắt buộc phải chia pivot để biến nó thành 1. Ta có thể giữ pivot khác 1 và chỉ khử các phần tử bên dưới. Cách này đôi khi tránh được phân số trung gian.

## 6. Khử Gauss–Jordan

### 6.1. Khác biệt với khử Gauss

Khử Gauss đưa ma trận về REF và dùng thế ngược. Khử Gauss–Jordan tiếp tục khử cả các phần tử phía trên pivot, đồng thời chuẩn hóa pivot thành 1 để đạt RREF.

### 6.2. Tiếp tục ví dụ

Từ ma trận bậc thang:

\[
\left[
\begin{array}{cc|c}
1&-1&1\\
0&1&1
\end{array}
\right],
\]

khử phần tử -1 phía trên pivot thứ hai:

\[
R_1\leftarrow R_1+R_2.
\]

Ta được:

\[
\left[
\begin{array}{cc|c}
1&0&2\\
0&1&1
\end{array}
\right].
\]

Đây là RREF. Đọc trực tiếp:

\[
x=2,\qquad y=1.
\]

### 6.3. Khi nào dùng từng phương pháp?

| Phương pháp | Kết quả trung gian | Cách đọc nghiệm |
|---|---|---|
| Khử Gauss | Dạng bậc thang REF | Thế ngược |
| Gauss–Jordan | Dạng bậc thang rút gọn RREF | Đọc trực tiếp các quan hệ giữa ẩn |

Gauss thường ít phép toán hơn khi chỉ cần nghiệm. Gauss–Jordan thuận tiện khi cần dạng rút gọn, biểu diễn nghiệm tham số hoặc tìm hạng.

## 7. Hệ vô nghiệm

### 7.1. Hàng mâu thuẫn

Nếu quá trình khử tạo ra một hàng dạng:

\[
\begin{bmatrix}
0&0&\cdots&0&\mid&c
\end{bmatrix},
\qquad c\ne0,
\]

thì hàng đó biểu diễn:

\[
0=c.
\]

Đây là mâu thuẫn, nên hệ vô nghiệm.

### 7.2. Ví dụ

Xét:

\[
\begin{cases}
x+y=2,\\
2x+2y=5.
\end{cases}
\]

Ma trận mở rộng:

\[
\left[
\begin{array}{cc|c}
1&1&2\\
2&2&5
\end{array}
\right].
\]

Thực hiện:

\[
R_2\leftarrow R_2-2R_1
\]

thu được:

\[
\left[
\begin{array}{cc|c}
1&1&2\\
0&0&1
\end{array}
\right].
\]

Hàng cuối tương ứng \(0=1\), nên không có nghiệm.

### 7.3. Hình học

Trong mặt phẳng, mỗi phương trình tuyến tính hai ẩn thường biểu diễn một đường thẳng. Hai đường thẳng song song phân biệt không giao nhau, tương ứng hệ vô nghiệm. Nếu chúng trùng nhau, hệ có vô số nghiệm; nếu cắt nhau tại một điểm, hệ có nghiệm duy nhất.

## 8. Hệ có vô số nghiệm và ẩn tự do

### 8.1. Cột pivot và cột không pivot

Trong dạng bậc thang:

- Ẩn ứng với cột pivot là **ẩn cơ bản** (basic variable).
- Ẩn ứng với cột không pivot là **ẩn tự do** (free variable).

Với hệ nhất quán, ta có thể gán giá trị tùy ý cho các ẩn tự do rồi tính các ẩn cơ bản theo chúng.

### 8.2. Ví dụ

Xét hệ:

\[
\begin{cases}
x+2y-z=1,\\
2x+4y-2z=2.
\end{cases}
\]

Ma trận mở rộng:

\[
\left[
\begin{array}{ccc|c}
1&2&-1&1\\
2&4&-2&2
\end{array}
\right].
\]

Khử hàng thứ hai:

\[
R_2\leftarrow R_2-2R_1
\]

được:

\[
\left[
\begin{array}{ccc|c}
1&2&-1&1\\
0&0&0&0
\end{array}
\right].
\]

Phương trình còn lại:

\[
x+2y-z=1.
\]

Cột x là cột pivot; y và z là ẩn tự do. Đặt:

\[
y=s,\qquad z=t.
\]

Khi đó:

\[
\boxed{x=1-2s+t,\quad y=s,\quad z=t,}
\]

với \(s,t\in\mathbb R\).

Hệ có vô số nghiệm, được mô tả bằng hai tham số tự do.

### 8.3. Viết dưới dạng vector

Nghiệm tổng quát ở ví dụ trên có thể viết:

\[
\begin{bmatrix}x\\y\\z\end{bmatrix}
=
\begin{bmatrix}1\\0\\0\end{bmatrix}
+s\begin{bmatrix}-2\\1\\0\end{bmatrix}
+t\begin{bmatrix}1\\0\\1\end{bmatrix}.
\]

Dạng vector tách một nghiệm riêng khỏi các hướng có thể thay đổi mà vẫn thỏa hệ.

## 9. Tiêu chuẩn hạng để phân loại nghiệm

### 9.1. Hạng ma trận hệ số và ma trận mở rộng

Gọi:

\[
r_A=\operatorname{rank}(A),
\qquad
r_{[A|b]}=\operatorname{rank}([A|b]).
\]

Theo định lý Rouché–Capelli, hệ \(A\mathbf x=\mathbf b\) có nghiệm khi và chỉ khi:

\[
\boxed{
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b]).
}
\]

Nếu hai hạng khác nhau, cột hằng số làm xuất hiện một pivot ở vị trí không thể được tạo bởi các cột hệ số, tương ứng có hàng mâu thuẫn sau khử.

### 9.2. Nghiệm duy nhất

Với n ẩn, hệ có nghiệm duy nhất khi:

\[
\boxed{
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])
=n.
}
\]

Khi đó mọi cột biến đều có pivot, không còn ẩn tự do.

### 9.3. Vô số nghiệm

Hệ có vô số nghiệm khi:

\[
\boxed{
\operatorname{rank}(A)
=\operatorname{rank}([A\mid\mathbf b])
<n.
}
\]

Hệ nhất quán nhưng có ít nhất một cột biến không chứa pivot, nên có ẩn tự do.

### 9.4. Không có nghiệm

Hệ vô nghiệm khi:

\[
\boxed{
\operatorname{rank}(A)
<\operatorname{rank}([A\mid\mathbf b]).
}
\]

### 9.5. Bảng phân loại

| Điều kiện | Kết luận |
|---|---|
| \(r_A\ne r_{[A|b]}\) | Vô nghiệm |
| \(r_A=r_{[A|b]}=n\) | Nghiệm duy nhất |
| \(r_A=r_{[A|b]}<n\) | Vô số nghiệm |

Điều kiện này áp dụng cho hệ tuyến tính hữu hạn trên một trường, chẳng hạn \(\mathbb R\) hoặc \(\mathbb Q\).

## 10. Hệ thuần nhất

### 10.1. Định nghĩa

Hệ tuyến tính thuần nhất có dạng:

\[
\boxed{A\mathbf x=\mathbf0.}
\]

Mọi hằng số vế phải đều bằng 0.

### 10.2. Luôn có nghiệm

Vector không:

\[
\mathbf x=\mathbf0
\]

luôn là nghiệm. Đây gọi là nghiệm tầm thường.

Vì hệ thuần nhất luôn nhất quán, nó không thể vô nghiệm.

### 10.3. Nghiệm không tầm thường

Hệ có nghiệm khác vector không khi và chỉ khi:

\[
\operatorname{rank}(A)<n.
\]

Tức là có ít nhất một ẩn tự do.

### 10.4. Không gian nghiệm và số chiều

Tập nghiệm của hệ thuần nhất tạo thành không gian con của \(\mathbb R^n\), gọi là không gian nghiệm hoặc null space:

\[
\mathcal N(A)=\{\mathbf x\in\mathbb R^n:A\mathbf x=\mathbf0\}.
\]

Theo định lý hạng–không gian nghiệm (rank-nullity):

\[
\boxed{
\dim\mathcal N(A)=n-\operatorname{rank}(A).
}
\]

Số chiều này cũng chính là số ẩn tự do trong dạng bậc thang.

## 11. Phương trình ma trận và ma trận nghịch đảo

### 11.1. Trường hợp ma trận vuông

Nếu A là ma trận vuông \(n\times n\) và khả nghịch, hệ:

\[
A\mathbf x=\mathbf b
\]

có nghiệm duy nhất:

\[
\boxed{\mathbf x=A^{-1}\mathbf b.}
\]

Điều kiện khả nghịch tương đương:

- \(\det(A)\ne0\).
- \(\operatorname{rank}(A)=n\).
- Các cột của A độc lập tuyến tính.
- Hệ thuần nhất \(A\mathbf x=\mathbf0\) chỉ có nghiệm tầm thường.

### 11.2. Vì sao không nên luôn tính nghịch đảo?

Về lý thuyết, \(A^{-1}\mathbf b\) là biểu thức gọn. Khi tính toán số, ta thường giải hệ bằng khử Gauss hoặc phân rã ma trận thay vì tính tường minh nghịch đảo:

- Tính nghịch đảo thường tốn thêm phép toán.
- Sai số làm tròn có thể tăng.
- Nếu cần giải nhiều hệ cùng ma trận A, phân rã LU có thể tái sử dụng hiệu quả.

Vì vậy, biểu thức nghịch đảo hữu ích cho lý thuyết; thuật toán giải hệ thường dùng khử hoặc phân rã.

### 11.3. Hệ vuông suy biến

Nếu A vuông nhưng \(\det(A)=0\), hệ không có nghiệm duy nhất. Nó có thể vô nghiệm hoặc có vô số nghiệm, tùy vector b. Phải kiểm tra tính nhất quán bằng khử hàng hoặc hạng ma trận.

## 12. Quy trình giải hệ bằng ma trận mở rộng

Một quy trình thực hành:

1. **Sắp xếp thứ tự ẩn:** chọn thứ tự \(x_1,\ldots,x_n\) và giữ nhất quán.
2. **Viết từng phương trình theo cùng thứ tự:** bổ sung hệ số 0 cho ẩn không xuất hiện.
3. **Lập ma trận mở rộng:** đặt cột hằng số ở cuối.
4. **Khử hàng:** dùng ba phép biến đổi sơ cấp, tác động cả cột cuối.
5. **Kiểm tra mâu thuẫn:** tìm hàng toàn 0 ở phần hệ số nhưng hằng số khác 0.
6. **Xác định pivot:** ghi lại cột pivot và các ẩn tự do.
7. **Giải:** thế ngược từ REF hoặc đọc từ RREF.
8. **Viết nghiệm tổng quát:** dùng tham số cho từng ẩn tự do nếu có.
9. **Thế kiểm tra:** thay nghiệm vào hệ ban đầu để xác nhận mọi phương trình đều đúng.

### 12.1. Mã giả khử Gauss

~~~text
input: augmented matrix M with m rows and n variable columns
pivot_row = 0

for col from 0 to n - 1:
    find a row r >= pivot_row with M[r, col] != 0
    if no such row:
        continue
    swap M[r] and M[pivot_row]

    for each row i > pivot_row:
        factor = M[i, col] / M[pivot_row, col]
        M[i] = M[i] - factor * M[pivot_row]

    pivot_row = pivot_row + 1
    if pivot_row == m:
        break

check for a row [0 ... 0 | c] with c != 0
if found:
    report no solution
otherwise:
    identify pivot and free columns
    solve by back substitution
~~~

Mã giả lược bỏ chi tiết về sai số số học; trong triển khai số thực cần chọn pivot ổn định hơn.

## 13. Chọn pivot và tính toán số

### 13.1. Pivot bằng 0

Nếu phần tử dự kiến làm pivot bằng 0, ta cần tìm hàng bên dưới có phần tử khác 0 trong cùng cột để đổi lên. Nếu không có, chuyển sang cột tiếp theo; cột đó không tạo pivot tại bước hiện tại.

### 13.2. Pivot nhỏ

Trong tính toán dấu phẩy động, pivot rất nhỏ có thể làm phép chia tạo sai số lớn. Một chiến lược phổ biến là **partial pivoting**: trong cột đang xét, chọn phần tử có trị tuyệt đối lớn nhất trong các hàng còn lại rồi đổi hàng đó lên.

### 13.3. Số học chính xác và số học dấu phẩy động

Với hệ có hệ số nguyên hoặc hữu tỉ nhỏ, có thể dùng số học phân số chính xác để tránh sai số làm tròn. Với ma trận lớn dùng số thực, kết quả có thể chịu ảnh hưởng của sai số dấu phẩy động và điều kiện của ma trận.

Không nên kết luận một hàng là hàng không chỉ vì các giá trị rất nhỏ do làm tròn. Cần dùng ngưỡng dung sai có căn cứ hoặc thuật toán số ổn định.

### 13.4. Pivoting không thay đổi nghiệm

Đổi hàng là một phép biến đổi sơ cấp, nên việc chọn hàng pivot khác không làm thay đổi tập nghiệm trong số học chính xác. Partial pivoting chỉ chọn thứ tự tính toán tốt hơn về mặt số học.

## 14. Ứng dụng của hệ tuyến tính

### 14.1. Cân bằng tài nguyên

Trong một hệ thống máy tính, có thể dùng ẩn để biểu diễn số lượng tác vụ phân bổ cho các máy chủ. Các phương trình biểu diễn tổng tải, giới hạn công suất hoặc yêu cầu tài nguyên. Nghiệm cho biết cách phân bổ thỏa đồng thời các ràng buộc tuyến tính.

### 14.2. Mạng luồng và bảo toàn lưu lượng

Trong mạng, tại một nút trung gian, tổng lưu lượng đi vào bằng tổng lưu lượng đi ra nếu không có nguồn hoặc nơi tiêu thụ tại nút đó. Các điều kiện bảo toàn tạo thành hệ phương trình tuyến tính.

### 14.3. Phân tích mạch điện

Định luật Kirchhoff về dòng điện và điện áp tạo ra các phương trình tuyến tính theo dòng điện hoặc điện áp nhánh, khi các phần tử và quan hệ cấu thành là tuyến tính.

### 14.4. Nội suy và khớp đa thức

Một đa thức:

\[
p(t)=c_0+c_1t+\cdots+c_kt^k
\]

có các hệ số \(c_i\) chưa biết. Mỗi cặp dữ liệu \((t_j,y_j)\) tạo phương trình:

\[
c_0+c_1t_j+\cdots+c_kt_j^k=y_j.
\]

Gom nhiều điểm dữ liệu tạo thành hệ tuyến tính để tìm hệ số.

### 14.5. Đồ họa và biến đổi tọa độ

Các phép biến đổi tuyến tính trong đồ họa máy tính, hình học và xử lý tín hiệu được biểu diễn bằng phép nhân ma trận. Tìm tọa độ hoặc tham số chưa biết có thể dẫn đến giải hệ tuyến tính.

## 15. Những lỗi thường gặp

- **Đặt sai thứ tự cột:** mỗi cột phải ứng với cùng một ẩn trong mọi hàng.
- **Bỏ hệ số 0:** nếu một phương trình không có ẩn nào đó, vẫn phải ghi 0 ở cột tương ứng.
- **Quên cột hằng số:** ma trận mở rộng phải chứa cả vế phải.
- **Chỉ biến đổi phần hệ số:** mọi phép biến đổi hàng phải áp dụng cho cả cột hằng số.
- **Chia hàng cho 0:** chỉ được nhân hàng với hệ số khác 0.
- **Nhầm REF với RREF:** REF chỉ khử dưới pivot; RREF còn chuẩn hóa và khử phía trên pivot.
- **Kết luận vô nghiệm chỉ vì thiếu pivot:** cột không pivot có thể tạo ẩn tự do; phải tìm hàng mâu thuẫn.
- **Bỏ qua hàng \(0=0\):** hàng này là dư thừa, không tạo ràng buộc mới.
- **Bỏ qua hàng \(0=c\):** nếu \(c\ne0\), hệ vô nghiệm.
- **Cho rằng hệ vuông luôn có nghiệm duy nhất:** cần ma trận hệ số khả nghịch.
- **Nhầm số phương trình với số nghiệm:** số phương trình và số ẩn không tự quyết định số nghiệm.
- **Không viết tham số cho ẩn tự do:** nghiệm tổng quát phải mô tả mọi khả năng.
- **Dùng nghịch đảo cho mọi hệ:** ma trận có thể không vuông hoặc không khả nghịch.
- **Bỏ qua sai số dấu phẩy động:** pivot rất nhỏ có thể làm kết quả số thiếu ổn định.
- **Không thế kiểm tra:** nghiệm tìm được cần thỏa hệ phương trình ban đầu.

## 16. Tự kiểm tra

1. Một phương trình tuyến tính với n ẩn có dạng tổng quát nào?
2. Hệ m phương trình n ẩn được viết dưới dạng ma trận ra sao?
3. Ma trận mở rộng có kích thước bao nhiêu?
4. Ba phép biến đổi sơ cấp trên hàng là gì?
5. Vì sao phép biến đổi hàng sơ cấp bảo toàn tập nghiệm?
6. Pivot và cột pivot có ý nghĩa gì?
7. Phân biệt dạng bậc thang REF và dạng bậc thang rút gọn RREF.
8. Hàng dạng \([0\ \cdots\ 0\mid c]\), \(c\ne0\), cho biết điều gì?
9. Khi nào hệ có vô số nghiệm?
10. Phát biểu tiêu chuẩn hạng để hệ có nghiệm.
11. Hệ thuần nhất luôn có nghiệm nào?
12. Số chiều không gian nghiệm của \(A\mathbf x=\mathbf0\) bằng bao nhiêu?
13. Khi nào có thể dùng \(\mathbf x=A^{-1}\mathbf b\)?
14. Vì sao partial pivoting hữu ích trong tính toán dấu phẩy động?

**Gợi ý trả lời:**

1. \(a_1x_1+\cdots+a_nx_n=b\).
2. \(A\mathbf x=\mathbf b\).
3. \(m\times(n+1)\).
4. Đổi hai hàng; nhân hàng với số khác 0; cộng bội một hàng vào hàng khác.
5. Mỗi phép đều khả nghịch và tương đương với biến đổi phương trình.
6. Pivot là phần tử dẫn đầu khác 0; cột pivot xác định ẩn cơ bản.
7. REF có các pivot dịch sang phải và các phần tử bên dưới bằng 0; RREF còn có pivot bằng 1 và là phần tử khác 0 duy nhất trong cột của nó.
8. Mâu thuẫn \(0=c\), nên hệ vô nghiệm.
9. Khi hệ nhất quán và hạng nhỏ hơn số ẩn, tức có ít nhất một ẩn tự do.
10. Hệ có nghiệm khi \(\operatorname{rank}(A)=\operatorname{rank}([A\mid b])\).
11. Nghiệm tầm thường \(\mathbf x=\mathbf0\).
12. \(n-\operatorname{rank}(A)\).
13. Khi A vuông và khả nghịch.
14. Chọn pivot có trị tuyệt đối lớn hơn giúp hạn chế khuếch đại sai số do chia cho số rất nhỏ.

## 17. Kết nối với các chủ đề tiếp theo

Ma trận mở rộng là cách biểu diễn gọn một hệ tuyến tính và cho phép dùng các phép biến đổi hàng để giải mà không làm thay đổi tập nghiệm. Dạng bậc thang giúp tìm pivot và thế ngược; dạng bậc thang rút gọn cho phép đọc trực tiếp nghiệm và các tham số tự do.

Hạng ma trận phân loại hệ thành vô nghiệm, nghiệm duy nhất hoặc vô số nghiệm. Với hệ thuần nhất, các nghiệm tạo thành không gian con có số chiều bằng số ẩn trừ hạng. Những ý tưởng này là nền tảng cho không gian vector, độc lập tuyến tính, ma trận nghịch đảo, phân rã ma trận, tối ưu hóa và các thuật toán số trong khoa học máy tính.
