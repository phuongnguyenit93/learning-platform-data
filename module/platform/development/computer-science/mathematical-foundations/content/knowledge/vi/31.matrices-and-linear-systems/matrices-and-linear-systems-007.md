# Điều kiện có nghiệm, vô nghiệm và nghiệm duy nhất

Một hệ tuyến tính có thể mô tả các ràng buộc tài nguyên, cân bằng lưu lượng hoặc cách khôi phục những hệ số chưa biết từ dữ liệu. Viết được hệ chưa có nghĩa là các ràng buộc tương thích, và số phương trình bằng số ẩn cũng chưa bảo đảm nghiệm duy nhất.

Câu hỏi cần tách thành hai phần: **có ít nhất một nghiệm không**, và **nếu có thì có bao nhiêu cách lựa chọn các ẩn**. Không gian cột, hạng ma trận và hệ thuần nhất cung cấp những cách nhìn tương đương cho hai câu hỏi đó.

Trong chương **Ma trận và hệ tuyến tính**, bài học này xây dựng các tiêu chuẩn có nghiệm, vô nghiệm và duy nhất trên số thực; giải thích biến tự do; đồng thời phân biệt kết luận đại số chính xác với việc tìm nghiệm gần đúng trên máy tính.

## 1. Mô hình hệ và ý nghĩa của một nghiệm

Xét:

\[
\boxed{A\mathbf x=\mathbf b,}
\]

với:

\[
A\in\mathbb R^{m\times n},
\qquad
\mathbf x\in\mathbb R^n,
\qquad
\mathbf b\in\mathbb R^m.
\]

Ở đây:

- \(m\) là số phương trình.
- \(n\) là số ẩn.
- \(A\) chứa các hệ số theo thứ tự ẩn đã chọn.
- \(\mathbf b\) là vế phải đã biết.

Một nghiệm là một bộ \(n\) giá trị làm **mọi phương trình cùng đúng**. Thỏa một số phương trình chưa đủ.

Tập nghiệm có thể viết:

\[
\mathcal S_{\mathbf b}=\{\mathbf x\in\mathbb R^n:A\mathbf x=\mathbf b\}.
\]

Trong phạm vi hệ tuyến tính hữu hạn trên \(\mathbb R\), chỉ có ba khả năng:

1. Không có nghiệm.
2. Có đúng một nghiệm.
3. Có vô số nghiệm.

Không có trường hợp đúng hai hoặc đúng ba nghiệm thực. Phần sau sẽ giải thích điều này từ cấu trúc của tập nghiệm.

## 2. Ba ví dụ để phân biệt ngay từ đầu

### 2.1. Nghiệm duy nhất

\[
\begin{cases}
x+y=3,\\
x-y=1.
\end{cases}
\]

Cộng hai phương trình cho \(2x=4\), nên \(x=2\), rồi \(y=1\). Mỗi bước buộc giá trị cụ thể và nghiệm là duy nhất.

### 2.2. Vô số nghiệm

\[
\begin{cases}
x+y=2,\\
2x+2y=4.
\end{cases}
\]

Phương trình thứ hai chỉ là hai lần phương trình đầu. Chọn \(y=t\) bất kỳ, ta có:

\[
(x,y)=(2-t,t),\qquad t\in\mathbb R.
\]

Hai phương trình không cung cấp hai ràng buộc độc lập.

### 2.3. Vô nghiệm

\[
\begin{cases}
x+y=2,\\
2x+2y=5.
\end{cases}
\]

Hai lần phương trình đầu yêu cầu \(2x+2y=4\), mâu thuẫn với phương trình sau. Không có bộ giá trị nào cùng thỏa cả hai.

Hai hệ cuối có cùng ma trận hệ số, chỉ khác vế phải. Điều này cho thấy khả năng có nghiệm phụ thuộc cả \(A\) lẫn \(\mathbf b\), không chỉ hình dạng hoặc hạng của \(A\).

## 3. Cách nhìn không gian cột: vế phải có tạo được không?

Gọi các cột của \(A\) là \(\mathbf a_1,\ldots,\mathbf a_n\). Theo phép nhân ma trận:

\[
A\mathbf x=x_1\mathbf a_1+\cdots+x_n\mathbf a_n.
\]

Vì thế, hệ có nghiệm khi và chỉ khi \(\mathbf b\) là một tổ hợp tuyến tính của các cột:

\[
\boxed{
A\mathbf x=\mathbf b\text{ có nghiệm}
\iff\mathbf b\in\operatorname{col}(A).
}
\]

Không gian cột là:

\[
\operatorname{col}(A)=\operatorname{span}\{\mathbf a_1,\ldots,\mathbf a_n\}
\subseteq\mathbb R^m.
\]

### Ví dụ một hướng đầu ra

Cho:

\[
A=\begin{pmatrix}1&1\\2&2\end{pmatrix}.
\]

Hai cột đều bằng \((1,2)^T\), nên mọi đầu ra có dạng:

\[
A\mathbf x=(x_1+x_2)\begin{pmatrix}1\\2\end{pmatrix}.
\]

- \(\mathbf b=(2,4)^T\) thuộc đường đầu ra đó, nên có nghiệm.
- \(\mathbf b=(2,5)^T\) không thuộc đường đó, nên vô nghiệm.

Cách nhìn cột giải thích sự tương thích của vế phải. Nó chưa quyết định hệ số tổ hợp có duy nhất hay không; câu hỏi đó liên quan độc lập của các cột.

## 4. Biến đổi hàng và dòng mâu thuẫn

Viết ma trận mở rộng:

\[
[A\mid\mathbf b].
\]

Các phép biến đổi hàng sơ cấp gồm:

- Đổi chỗ hai hàng.
- Nhân một hàng với một số khác 0.
- Cộng một bội của hàng này vào hàng khác.

Mỗi phép đều có thể đảo ngược, nên giữ nguyên tập nghiệm khi được áp dụng cho **toàn bộ hàng**, gồm cả vế phải.

### 4.1. Dấu hiệu vô nghiệm

Nếu sau khử xuất hiện hàng:

\[
\begin{pmatrix}0&\cdots&0&\mid&c\end{pmatrix},
\qquad c\ne0,
\]

nó biểu diễn phương trình \(0=c\), không thể thỏa. Hệ vô nghiệm.

Ví dụ:

\[
\begin{pmatrix}
1&1&\mid&2\\
2&2&\mid&5
\end{pmatrix}
\xrightarrow{R_2\leftarrow R_2-2R_1}
\begin{pmatrix}
1&1&\mid&2\\
0&0&\mid&1
\end{pmatrix}.
\]

### 4.2. Hàng toàn 0 không gây mâu thuẫn

Hàng:

\[
\begin{pmatrix}0&\cdots&0&\mid&0\end{pmatrix}
\]

biểu diễn \(0=0\). Nó không bổ sung ràng buộc nhưng cũng không làm hệ vô nghiệm.

Trong ví dụ vế phải \((2,4)^T\), cùng phép khử tạo hàng \((0,0\mid0)\). Hệ vẫn có nghiệm và còn một bậc tự do.

Nhầm hai loại hàng này dẫn đến việc kết luận “có hàng 0 thì vô nghiệm”, một kết luận sai.

## 5. Tiêu chuẩn hạng cho tính tương thích

Hạng \(\operatorname{rank}(A)\) là số hướng cột độc lập, cũng bằng số vị trí trụ sau khử hàng và bằng số hàng độc lập.

Khi thêm cột \(\mathbf b\):

- Nếu \(\mathbf b\) đã trong không gian cột, nó không thêm hướng mới.
- Nếu \(\mathbf b\) ở ngoài, hạng tăng lên.

Do đó:

\[
\boxed{
A\mathbf x=\mathbf b\text{ có nghiệm}
\iff\operatorname{rank}(A)=\operatorname{rank}([A\mid\mathbf b]).
}
\]

Nếu:

\[
\operatorname{rank}(A)<\operatorname{rank}([A\mid\mathbf b]),
\]

hệ vô nghiệm.

Thêm một cột chỉ có thể làm hạng tăng nhiều nhất 1. Trong dạng bậc thang, phần tăng tương ứng với một trụ ở cột vế phải, tạo dòng mâu thuẫn.

### Điểm cần giữ

Hạng ma trận hệ số và hạng ma trận mở rộng là hai đại lượng khác nhau. Một ma trận hệ số có đủ trụ cho mọi ẩn vẫn có thể gặp một vế phải không tương thích khi số phương trình lớn hơn số ẩn.

Phải kiểm tra có nghiệm trước hoặc đồng thời với việc xét tính duy nhất.

## 6. Biến trụ, biến tự do và số lượng nghiệm

Giả sử hệ có nghiệm, đặt:

\[
r=\operatorname{rank}(A).
\]

Trong hệ bậc thang tương đương:

- Có \(r\) biến trụ.
- Có \(n-r\) biến tự do.

Mỗi biến tự do có thể chọn một giá trị thực, rồi các biến trụ được xác định theo những lựa chọn đó.

Vì vậy:

\[
\boxed{
\begin{cases}
r=n&\Rightarrow\text{nghiệm duy nhất},\\
r<n&\Rightarrow\text{vô số nghiệm},
\end{cases}
\quad\text{khi hệ đã có nghiệm.}
}
\]

Tóm lại:

| Điều kiện | Kết luận |
|---|---|
| \(\operatorname{rank}(A)<\operatorname{rank}([A\mid\mathbf b])\) | Vô nghiệm |
| \(\operatorname{rank}(A)=\operatorname{rank}([A\mid\mathbf b])=n\) | Nghiệm duy nhất |
| \(\operatorname{rank}(A)=\operatorname{rank}([A\mid\mathbf b])<n\) | Vô số nghiệm |

Con số dùng để so với hạng nhằm xét tính duy nhất là **số ẩn n**, không phải số phương trình \(m\).

Các kết luận vô số ở đây dùng hệ số thực. Trên một trường hữu hạn, biến tự do chỉ có hữu hạn lựa chọn và số nghiệm phải được đếm theo trường đó.

## 7. Ví dụ đọc nghiệm có hai biến tự do

Giả sử sau các phép khử hợp lệ, hệ có dạng:

\[
\begin{cases}
x_1+2x_2-x_3+x_4=4,\\
x_2+3x_3-2x_4=1,\\
0=0.
\end{cases}
\]

Có bốn ẩn và hai trụ ở cột 1, 2. Chọn:

\[
x_3=s,\qquad x_4=t.
\]

Phương trình thứ hai cho:

\[
x_2=1-3s+2t.
\]

Thay vào phương trình đầu:

\[
\begin{aligned}
x_1
&=4-2x_2+x_3-x_4\\
&=2+7s-5t.
\end{aligned}
\]

Vậy tập nghiệm là:

\[
\boxed{
\mathbf x=
\begin{pmatrix}2\\1\\0\\0\end{pmatrix}
+s\begin{pmatrix}7\\-3\\1\\0\end{pmatrix}
+t\begin{pmatrix}-5\\2\\0\\1\end{pmatrix},
\qquad s,t\in\mathbb R.
}
\]

Một nghiệm riêng là \((2,1,0,0)^T\). Hai vectơ còn lại mô tả các hướng có thể thay đổi mà vẫn giữ mọi ràng buộc.

Không chỉ nói “vô số nghiệm” rồi dừng nếu mục tiêu cần tập nghiệm đầy đủ. Biểu diễn tham số cho biết chính xác các bậc tự do nằm ở đâu và các ẩn liên hệ ra sao.

## 8. Nghiệm riêng cộng không gian nghiệm thuần nhất

Giả sử \(\mathbf x_p\) là một nghiệm của \(A\mathbf x=\mathbf b\). Tập nghiệm hệ thuần nhất là:

\[
\ker A=\{\mathbf z:A\mathbf z=\mathbf0\}.
\]

Ta có:

\[
\boxed{\mathcal S_{\mathbf b}=\mathbf x_p+\ker A.}
\]

### 8.1. Chứng minh hai chiều

Nếu \(\mathbf z\in\ker A\):

\[
A(\mathbf x_p+\mathbf z)
=A\mathbf x_p+A\mathbf z
=\mathbf b+\mathbf0=\mathbf b.
\]

Ngược lại, nếu \(\mathbf x\) là nghiệm bất kỳ:

\[
A(\mathbf x-\mathbf x_p)=\mathbf b-\mathbf b=\mathbf0,
\]

nên \(\mathbf x-\mathbf x_p\in\ker A\).

### 8.2. Tiêu chuẩn duy nhất theo hệ thuần nhất

Khi hệ có nghiệm:

\[
\boxed{\text{Nghiệm duy nhất}\iff\ker A=\{\mathbf0\}.}
\]

Nếu tồn tại \(\mathbf z\ne0\) trong kernel, ta có cả họ:

\[
\mathbf x_p+t\mathbf z,\qquad t\in\mathbb R,
\]

là các nghiệm khác nhau. Đây cũng là lý do một hệ tuyến tính thực không thể có đúng hai nghiệm: hai nghiệm khác nhau tạo một hướng kernel khác 0 và kéo theo vô số nghiệm.

Số chiều của kernel là \(n-r\), nên tập nghiệm không rỗng là một tập affine có \(n-r\) bậc tự do.

### 8.3. Hệ thuần nhất luôn có nghiệm

Với \(\mathbf b=0\), vectơ không luôn là nghiệm. Hệ thuần nhất không thể vô nghiệm.

Nó có nghiệm duy nhất là 0 nếu các cột của \(A\) độc lập. Nếu các cột phụ thuộc, quan hệ phụ thuộc chính là một nghiệm thuần nhất khác 0.

## 9. Vế phải cụ thể và mọi vế phải là hai câu hỏi khác nhau

Có thể gom các tiêu chuẩn theo ánh xạ \(T_A(\mathbf x)=A\mathbf x\):

| Câu hỏi | Điều kiện |
|---|---|
| Với \(\mathbf b\) đang xét, có ít nhất một nghiệm? | \(\mathbf b\in\operatorname{col}(A)\) |
| Với \(\mathbf b\) đang xét, có đúng một nghiệm? | Có nghiệm và \(\operatorname{rank}(A)=n\) |
| Mỗi đầu ra có không quá một đầu vào tạo ra nó? | \(\ker A=\{0\}\), tức hạng bằng \(n\) |
| Với mọi \(\mathbf b\in\mathbb R^m\), có ít nhất một nghiệm? | \(\operatorname{rank}(A)=m\) |
| Với mọi \(\mathbf b\), có đúng một nghiệm? | \(m=n\) và hạng bằng \(n\) |

Hạng bằng số cột biểu thị ánh xạ đơn ánh. Hạng bằng số hàng biểu thị ánh xạ toàn ánh lên \(\mathbb R^m\).

### 9.1. Trường hợp vuông

Nếu \(A\) là \(n\times n\), các điều kiện sau tương đương:

\[
\operatorname{rank}(A)=n,
\qquad\det A\ne0,
\qquad A\text{ khả nghịch}.
\]

Khi đó mọi vế phải có đúng một nghiệm, có thể viết lý thuyết là \(\mathbf x=A^{-1}\mathbf b\).

Viết nghiệm bằng nghịch đảo không có nghĩa luôn nên tính toàn bộ \(A^{-1}\) trong chương trình. Giải hệ qua một phân tích ma trận thường là cách trực tiếp hơn khi mục tiêu chỉ là tìm nghiệm.

### 9.2. Ma trận cao có thể cho nghiệm duy nhất

Nếu \(m>n\), ma trận có thể có hạng \(n\). Mỗi vế phải thuộc không gian cột có đúng một nghiệm, nhưng không phải mọi vế phải trong \(\mathbb R^m\) đều thuộc không gian đó.

### 9.3. Ma trận rộng không thể có nghiệm duy nhất khi nhất quán

Nếu \(m<n\), hạng không vượt \(m<n\), nên luôn có biến tự do. Hệ có thể vô nghiệm hoặc có vô số nghiệm; không thể có đúng một nghiệm thực.

Nếu ngoài hệ tuyến tính còn có ràng buộc nguyên, không âm hoặc thuộc một tập hữu hạn, số nghiệm hợp lệ của bài toán ứng dụng có thể khác. Bài này phân loại nghiệm trên toàn \(\mathbb R^n\).

## 10. Số phương trình riêng lẻ không quyết định kết quả

Xét ba phương trình, hai ẩn:

\[
\begin{cases}
x+y=3,\\
x-y=1,\\
2x=4.
\end{cases}
\]

Hai phương trình đầu cho \((x,y)=(2,1)\); phương trình thứ ba tương thích và dư thừa. Hệ có nghiệm duy nhất dù nhiều phương trình hơn ẩn.

Nếu đổi phương trình cuối thành \(2x=5\), nó mâu thuẫn với hai phương trình đầu và hệ vô nghiệm.

Tương tự, một hệ vuông có thể có hàng dư thừa và vô số nghiệm, hoặc có một ràng buộc mâu thuẫn và vô nghiệm. Cần xét tính độc lập và tính tương thích, không chỉ đếm phương trình.

### Cách nhìn hình học

Với hai ẩn, mỗi phương trình có ít nhất một hệ số khác 0 mô tả một đường thẳng. Hai đường có thể cắt nhau, trùng nhau hoặc song song khác nhau.

Với ba ẩn, những phương trình có hàng hệ số khác 0 mô tả mặt phẳng, và giao của các mặt phẳng có thể là điểm, đường, mặt phẳng hoặc rỗng.

Hàng hệ số toàn 0 cần được xử lý trực tiếp: \(0=0\) không là một mặt phẳng ràng buộc, còn \(0=c\ne0\) là mâu thuẫn. Không kéo trực giác hình học của phương trình có hệ số khác 0 sang những trường hợp suy biến đó.

## 11. Một hệ tham số có đủ ba khả năng

Xét:

\[
\begin{cases}
x+y=2,\\
2x+\lambda y=k.
\end{cases}
\]

Trừ hai lần phương trình đầu khỏi phương trình sau:

\[
(\lambda-2)y=k-4.
\]

### Trường hợp \(\lambda\ne2\)

Có một nghiệm duy nhất:

\[
y=\frac{k-4}{\lambda-2},
\qquad x=2-y.
\]

### Trường hợp \(\lambda=2,k=4\)

Phương trình sau khử là \(0=0\). Có vô số nghiệm:

\[
(x,y)=(2-t,t),\qquad t\in\mathbb R.
\]

### Trường hợp \(\lambda=2,k\ne4\)

Phương trình sau khử là \(0=k-4\ne0\). Hệ vô nghiệm.

Ví dụ cho thấy cần tách trường hợp trước khi chia cho \(\lambda-2\). Chia một biểu thức có thể bằng 0 sẽ làm mất chính những trường hợp quyết định phân loại hệ.

## 12. Chứng nhận có thể kiểm tra cho từng kết luận

### 12.1. Chứng minh có nghiệm

Đưa ra \(\mathbf x_p\) và kiểm tra trực tiếp:

\[
A\mathbf x_p=\mathbf b.
\]

Một nghiệm được xác minh chỉ chứng minh tồn tại, chưa chứng minh duy nhất.

### 12.2. Chứng minh có nhiều nghiệm

Đưa ra một nghiệm riêng \(\mathbf x_p\) và một vectơ khác 0 \(\mathbf z\) với:

\[
A\mathbf z=0.
\]

Khi đó \(\mathbf x_p+t\mathbf z\) tạo vô số nghiệm. Hoặc có thể đưa trực tiếp hai nghiệm khác nhau rồi lấy hiệu để tìm hướng kernel.

### 12.3. Chứng minh duy nhất

Ngoài một nghiệm riêng, cần chứng minh hệ thuần nhất chỉ có nghiệm 0, chẳng hạn khử cho đủ trụ ở mọi cột hoặc dùng tính độc lập của các cột.

Nếu hai nghiệm giả định \(\mathbf x,\mathbf y\) có cùng đầu ra, hiệu của chúng thuộc kernel. Kernel bằng 0 buộc \(\mathbf x=\mathbf y\).

### 12.4. Chứng nhận vô nghiệm bằng một tổ hợp phương trình

Nếu tìm được vectơ \(\mathbf y\in\mathbb R^m\) sao cho:

\[
\boxed{\mathbf y^TA=0,\qquad\mathbf y^T\mathbf b\ne0,}
\]

thì hệ vô nghiệm. Thật vậy, nếu có nghiệm:

\[
\mathbf y^TA\mathbf x=\mathbf y^T\mathbf b,
\]

vế trái bằng 0 nhưng vế phải khác 0, mâu thuẫn.

Với:

\[
A=\begin{pmatrix}1&1\\2&2\end{pmatrix},
\qquad\mathbf b=\begin{pmatrix}2\\5\end{pmatrix},
\]

chọn \(\mathbf y=(-2,1)^T\). Ta có \(\mathbf y^TA=(0,0)\), còn \(\mathbf y^T\mathbf b=1\).

Đây là dạng đại số của thao tác lấy phương trình thứ hai trừ hai lần phương trình thứ nhất để tạo dòng mâu thuẫn. Nó cho một chứng cứ ngắn để người khác kiểm tra mà không cần tự giải lại cả hệ.

## 13. Phân loại bằng phép khử trong số học chính xác

Một quy trình ở mức ý tưởng:

```text
Đầu vào: A kích thước m x n, b có m thành phần

1. Tạo ma trận mở rộng [A | b].
2. Khử hàng bằng những phép biến đổi khả nghịch.
3. Nếu có hàng với n hệ số đầu đều bằng 0
   nhưng vế phải khác 0:
       trả về VÔ_NGHIỆM.
4. Đếm r = số trụ trong các cột hệ số của A.
5. Nếu r == n:
       tìm nghiệm bằng thế ngược hoặc đọc dạng rút gọn;
       trả về NGHIỆM_DUY_NHẤT.
6. Nếu r < n:
       chọn n-r biến tự do;
       biểu diễn các biến trụ theo chúng;
       trả về VÔ_SỐ_NGHIỆM cùng dạng tham số.
```

Chỉ đếm trụ trong \(A\), không coi một trụ ở cột vế phải là một ẩn được xác định. Trụ ở riêng cột vế phải là dấu hiệu mâu thuẫn và phải được xử lý trước.

Phép khử trực tiếp trên ma trận đặc có chi phí số học cỡ:

\[
O\bigl(mn\min(m,n)\bigr),
\]

và trong trường hợp vuông là \(O(n^3)\). Cách lưu, cấu trúc thưa và thuật toán cụ thể có thể làm chi phí thực thay đổi.

Nếu nhiều hệ dùng cùng \(A\) nhưng vế phải khác nhau, một phân tích ma trận được tính trước có thể được dùng lại. Không nhất thiết phải khử lại từ đầu hoặc tính nghịch đảo đầy đủ cho từng vế phải.

## 14. Nghiệm chính xác khác với nghiệm gần đúng

Với dữ liệu đo, một hệ nhiều phương trình có thể không có nghiệm chính xác vì những sai lệch rất nhỏ giữa các phép đo. Khi đó, một bài toán khác là tìm:

\[
\widehat{\mathbf x}\in\arg\min_{\mathbf x}\|A\mathbf x-\mathbf b\|^2.
\]

Đây là bình phương tối thiểu, không phải kết luận rằng hệ gốc đã có nghiệm. Phần dư nhỏ có thể làm một nghiệm gần đúng hữu ích, nhưng cần giữ đúng câu hỏi đã đổi.

### 14.1. Duy nhất chưa bảo đảm ổn định

Xét:

\[
A_\varepsilon=\begin{pmatrix}1&1\\1&1+\varepsilon\end{pmatrix},
\qquad
\mathbf b=\begin{pmatrix}2\\2+\varepsilon\end{pmatrix},
\]

với \(\varepsilon\ne0\). Nghiệm duy nhất là \((1,1)^T\).

Nếu chỉ vế phải thứ hai tăng thêm \(\eta\), nghiệm mới là:

\[
y=1+\frac\eta\varepsilon,
\qquad
x=1-\frac\eta\varepsilon.
\]

Khi \(|\varepsilon|\) rất nhỏ, nhiễu \(\eta\) nhỏ có thể gây thay đổi nghiệm lớn. Tồn tại và duy nhất là câu hỏi đại số; mức nhạy là câu hỏi điều kiện số của bài toán.

### 14.2. Kiểm tra gần bằng 0 cần thang bài toán

Trong số học dấu phẩy động, so sánh một pivot với 0 theo đúng từng bit không luôn phù hợp để đánh giá hạng số. Nhưng một dung sai cố định tùy ý cũng có thể cho kết luận khác sau khi đổi đơn vị hoặc thang hàng–cột.

Cần xét độ lớn hệ số, mức nhiễu và thuật toán. Một chương trình có thể báo gần suy biến hoặc không đủ thông tin số để phân biệt hạng, thay vì giả định luôn có một kết luận chính xác đáng tin từ dữ liệu nhiễu.

Một phần dư \(\|A\widehat{\mathbf x}-\mathbf b\|\) nhỏ là một thông tin kiểm tra hữu ích, nhưng chưa tự bảo đảm \(\widehat{\mathbf x}\) gần nghiệm thật nếu hệ rất nhạy.

## 15. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Số phương trình bằng số ẩn thì nghiệm duy nhất | Cần tính tương thích và đủ hạng. |
| Nhiều phương trình hơn ẩn thì chắc vô nghiệm | Các phương trình có thể tương thích hoặc dư thừa. |
| Ít phương trình hơn ẩn thì luôn vô số nghiệm | Có thể vô nghiệm; nếu có nghiệm mới suy ra vô số trên số thực. |
| Có hàng toàn 0 là vô nghiệm | Chỉ hàng hệ số 0 nhưng vế phải khác 0 tạo mâu thuẫn. |
| Hạng A bằng n thì mọi b đều có nghiệm | Với ma trận cao, chỉ những b thuộc không gian cột có nghiệm. |
| Tìm được một nghiệm là chứng minh duy nhất | Cần kiểm tra kernel hoặc độc lập của các cột. |
| Hệ thuần nhất có thể vô nghiệm | Vectơ không luôn là nghiệm. |
| Một hệ tuyến tính thực có thể có đúng hai nghiệm | Hai nghiệm khác nhau tạo một hướng cho vô số nghiệm. |
| Chỉ cần tính hạng ma trận mở rộng | Cần so với hạng hệ số và số ẩn. |
| Chia cho biểu thức tham số trước khi xét nó bằng 0 | Có thể bỏ mất những trường hợp vô nghiệm hoặc vô số nghiệm. |
| Nghiệm duy nhất thì tính toán luôn ổn định | Hệ gần suy biến có thể rất nhạy với dữ liệu và làm tròn. |
| Bình phương tối thiểu là bằng chứng hệ gốc có nghiệm | Nó giải bài toán xấp xỉ khi phần dư không bằng 0. |

## 16. Bài tập tự kiểm tra

### Bài 1: Cùng hệ số, khác vế phải

Xét \(x+y=1\), \(3x+3y=c\). Với những giá trị nào của \(c\) hệ có nghiệm? Có bao giờ duy nhất không?

**Gợi ý đối chiếu:** Có nghiệm khi \(c=3\), khi đó vô số nghiệm. Nếu \(c\ne3\), hệ vô nghiệm. Không có trường hợp duy nhất.

### Bài 2: Đọc hạng

Một hệ có 5 ẩn, hạng hệ số bằng 3 và hạng mở rộng bằng 3. Kết luận số nghiệm và số biến tự do.

**Gợi ý đối chiếu:** Hệ nhất quán, có \(5-3=2\) biến tự do và vô số nghiệm thực.

### Bài 3: Hạng mở rộng tăng

Một hệ có hạng hệ số 2, hạng mở rộng 3. Số ẩn là 4. Có thể dùng hai biến tự do để tạo nghiệm không?

**Gợi ý đối chiếu:** Không. Hệ đã vô nghiệm do hạng tăng; không được xét biến tự do như thể hệ nhất quán.

### Bài 4: Ma trận cao

Cho \(A\) kích thước \(5\times3\), hạng bằng 3. Với một \(\mathbf b\) thuộc không gian cột, nghiệm có duy nhất không? Có phải mọi \(\mathbf b\in\mathbb R^5\) đều có nghiệm không?

**Gợi ý đối chiếu:** Nghiệm duy nhất cho vế phải đang nhất quán. Không phải mọi vế phải đều có nghiệm vì không gian cột chỉ có số chiều 3 trong \(\mathbb R^5\).

### Bài 5: Nghiệm riêng và kernel

Đã biết \(A\mathbf x_p=\mathbf b\), \(A\mathbf z=0\), \(\mathbf z\ne0\). Chứng minh \(\mathbf x_p-3\mathbf z\) cũng là nghiệm.

**Gợi ý đối chiếu:** Áp dụng tính tuyến tính: \(A(\mathbf x_p-3\mathbf z)=\mathbf b-3\cdot0=\mathbf b\).

### Bài 6: Hệ có tham số

Với \(x+y=2\), \(2x+\lambda y=5\), phân loại theo \(\lambda\).

**Gợi ý đối chiếu:** Nếu \(\lambda\ne2\), có duy nhất \(y=1/(\lambda-2)\), \(x=2-y\). Nếu \(\lambda=2\), xuất hiện \(0=1\), nên vô nghiệm.

### Bài 7: Hệ thuần nhất rộng

Một ma trận \(A\) kích thước \(3\times5\) có thể làm \(A\mathbf x=0\) chỉ có nghiệm 0 không?

**Gợi ý đối chiếu:** Không. Hạng không vượt 3, nên kernel có ít nhất \(5-3=2\) chiều và có nghiệm khác 0.

### Bài 8: Xác minh một kết luận

Một chương trình trả một vectơ có phần dư nhỏ và tuyên bố hệ có nghiệm duy nhất. Cần phân biệt những điều gì?

**Gợi ý đối chiếu:** Phần dư nhỏ chỉ kiểm tra mức gần thỏa hệ theo thang số. Tính nhất quán chính xác, hạng, tính duy nhất và độ nhạy của nghiệm là những câu hỏi cần bằng chứng hoặc tiêu chí số phù hợp riêng.

## 17. Những điều cần nắm vững

Hệ \(A\mathbf x=\mathbf b\) có nghiệm khi và chỉ khi vế phải thuộc không gian cột, tương đương hạng hệ số bằng hạng mở rộng. Một dòng hệ số toàn 0 nhưng vế phải khác 0 là chứng nhận mâu thuẫn.

Khi hệ nhất quán, nghiệm duy nhất nếu hạng bằng số ẩn; nếu không, các biến tự do tạo vô số nghiệm thực. Mọi tập nghiệm không rỗng có dạng nghiệm riêng cộng kernel, làm rõ cả tính duy nhất lẫn số bậc tự do.

Số phương trình riêng lẻ không quyết định kết quả. Khi chuyển sang chương trình và dữ liệu đo, phải giữ khác biệt giữa nghiệm chính xác, nghiệm gần đúng và độ ổn định số. Những phân biệt này giúp đọc kết quả giải hệ như một lập luận có điều kiện, thay vì chỉ một bộ số được công cụ trả về.