# Tổ hợp tuyến tính và không gian sinh

Nếu có một số vectơ làm thành phần ban đầu, ta có thể nhân chúng với các hệ số rồi cộng lại. Một lựa chọn hệ số tạo ra một vectơ kết quả; tất cả các lựa chọn hệ số tạo ra một tập kết quả. Hai khái niệm tương ứng là **tổ hợp tuyến tính** và **không gian sinh**.

Trong khoa học máy tính, câu hỏi này xuất hiện khi biểu diễn một tín hiệu bằng các tín hiệu mẫu, mô tả một vectơ đặc trưng bằng những hướng đã chọn, hoặc tìm nghiệm cho một hệ phương trình. Hiểu không gian sinh giúp xác định điều gì mô hình có thể biểu diễn, vectơ nào dư thừa và khi nào các hệ số là duy nhất.

Bài học chủ yếu làm việc trên các số thực và trong không gian tọa độ hữu hạn chiều. Các kết luận sẽ luôn gắn với tập vectơ và trường vô hướng đang xét.

## 1. Từ một phép tính đến một tập kết quả

Cho hai vectơ trong \(\mathbb R^3\):

\[
v_1=(1,0,1),\qquad v_2=(0,1,1).
\]

Một tổ hợp cụ thể là:

\[
2v_1-v_2
=2(1,0,1)-(0,1,1)
=(2,-1,1).
\]

Nếu thay các hệ số bằng \(a,b\in\mathbb R\), ta có:

\[
av_1+bv_2=(a,b,a+b).
\]

Biểu thức này không chỉ là một cách tính. Nó mô tả toàn bộ các vectơ tạo được từ \(v_1,v_2\): tọa độ thứ ba luôn bằng tổng hai tọa độ đầu.

Do đó:

- Vectơ \((2,-1,1)\) tạo được, với hệ số \((2,-1)\).
- Vectơ \((2,-1,0)\) không tạo được, vì \(0\ne2+(-1)\).
- Vectơ không tạo được bằng cách chọn \(a=b=0\).

Cần phân biệt vectơ kết quả thuộc \(\mathbb R^3\) với bộ hệ số \((a,b)\) thuộc \(\mathbb R^2\). Chúng là hai loại đối tượng ở hai không gian khác nhau.

## 2. Định nghĩa tổ hợp tuyến tính

Cho các vectơ \(v_1,\ldots,v_m\) trong cùng một không gian vectơ \(V\) trên \(\mathbb R\). Một tổ hợp tuyến tính của chúng là biểu thức:

\[
\alpha_1v_1+\alpha_2v_2+\cdots+\alpha_mv_m,
\qquad\alpha_i\in\mathbb R.
\]

Các \(\alpha_i\) là hệ số. Chúng có thể dương, âm hoặc bằng không; không bắt buộc tổng bằng 1.

Ví dụ:

\[
3(1,2)-2(2,1)=(-1,4).
\]

Các phép toán được thực hiện theo tọa độ:

\[
\sum_{j=1}^{m}\alpha_jv_j
=
\left(
\sum_{j=1}^{m}\alpha_j(v_j)_1,
\ldots,
\sum_{j=1}^{m}\alpha_j(v_j)_n
\right)
\]

khi các vectơ thuộc \(\mathbb R^n\).

Để biểu thức có nghĩa, các vectơ phải thuộc cùng không gian và phép nhân vô hướng phải dùng đúng trường đang xét. Một mảng chứa nhiệt độ theo thời gian không tự tương thích với một mảng chứa số lượt truy cập chỉ vì cùng số phần tử; ý nghĩa từng tọa độ cũng là một phần của mô hình.

## 3. Định nghĩa không gian sinh

Không gian sinh bởi \(v_1,\ldots,v_m\) là tập mọi tổ hợp tuyến tính của chúng:

\[
\operatorname{span}\{v_1,\ldots,v_m\}
=
\left\{
\sum_{i=1}^{m}\alpha_iv_i:
\alpha_1,\ldots,\alpha_m\in\mathbb R
\right\}.
\]

Tập \(\{v_1,\ldots,v_m\}\) là một tập sinh của không gian này. Các vectơ ban đầu được gọi là các vectơ sinh.

Với ví dụ xuyên suốt:

\[
W=\operatorname{span}\{(1,0,1),(0,1,1)\}
=\{(a,b,a+b):a,b\in\mathbb R\}.
\]

Có thể viết cùng tập đó bằng một phương trình:

\[
W=\{(x,y,z)\in\mathbb R^3:z=x+y\}.
\]

Cách viết theo tham số cho biết làm thế nào tạo một vectơ trong \(W\). Cách viết theo phương trình cho biết ràng buộc mà mọi vectơ trong \(W\) phải thỏa.

Không gian sinh là một tập, không phải một vectơ duy nhất. Hai vectơ sinh không có nghĩa tập sinh chỉ chứa hai phần tử; trên \(\mathbb R\), nó thường chứa vô hạn vectơ.

## 4. Hình học: điểm không, đường thẳng, mặt phẳng

Hình dạng của không gian sinh phụ thuộc vào các hướng mà vectơ sinh cung cấp.

### Một vectơ bằng không

\[
\operatorname{span}\{0\}=\{0\}.
\]

Mọi hệ số nhân với vectơ không đều cho vectơ không.

### Một vectơ khác không

\[
\operatorname{span}\{v\}=\{tv:t\in\mathbb R\}
\]

là đường thẳng qua gốc theo hướng \(v\).

### Hai vectơ cùng phương

Nếu \(v_2=3v_1\) và \(v_1\ne0\), thì:

\[
av_1+bv_2=(a+3b)v_1.
\]

Hai vectơ vẫn chỉ sinh một đường thẳng. Tăng số vectơ được liệt kê chưa chắc tăng số hướng độc lập.

### Hai vectơ không cùng phương

Trong \(\mathbb R^3\), hai vectơ không cùng phương sinh một mặt phẳng qua gốc. Hai vectơ \((1,0,1)\) và \((0,1,1)\) sinh mặt phẳng \(z=x+y\).

### Ba hướng độc lập trong không gian ba chiều

Nếu thêm một vectơ nằm ngoài mặt phẳng trên, không gian sinh có thể trở thành toàn bộ \(\mathbb R^3\). Ta sẽ tính cụ thể điều này ở phần sau.

Mọi không gian sinh đều chứa gốc. Một đường thẳng hoặc mặt phẳng không qua gốc không thể là không gian sinh theo định nghĩa đang dùng.

## 5. Vì sao không gian sinh là một không gian con?

Một tập con \(W\subseteq V\) là không gian con nếu chứa vectơ không và đóng với phép cộng cùng phép nhân vô hướng. Với:

\[
W=\operatorname{span}\{v_1,\ldots,v_m\},
\]

các điều kiện đó có thể được chứng minh trực tiếp.

### Chứa vectơ không

Chọn mọi hệ số bằng 0:

\[
0v_1+\cdots+0v_m=0.
\]

Vậy \(0\in W\).

### Đóng với phép cộng

Nếu:

\[
x=\sum_i a_iv_i,\qquad y=\sum_i b_iv_i,
\]

thì:

\[
x+y=\sum_i(a_i+b_i)v_i\in W.
\]

### Đóng với phép nhân vô hướng

Với \(\lambda\in\mathbb R\):

\[
\lambda x=\sum_i(\lambda a_i)v_i\in W.
\]

Như vậy, cộng hoặc nhân vô hướng những kết quả đã sinh được không tạo ra vectơ nằm ngoài không gian sinh. Một tổ hợp tuyến tính của các tổ hợp tuyến tính vẫn là tổ hợp tuyến tính của các vectơ ban đầu.

Đây là một lập luận đóng quan trọng trong toán học: thay vì khảo sát từng phần tử riêng lẻ, ta chứng minh dạng biểu diễn được bảo toàn qua các phép toán.

## 6. Không gian con nhỏ nhất chứa các vectơ ban đầu

Không gian sinh có tính chất mạnh hơn việc là một không gian con chứa \(v_1,\ldots,v_m\): nó là **không gian con nhỏ nhất** chứa chúng, theo quan hệ bao hàm.

Giả sử \(U\) là một không gian con của \(V\) và mọi \(v_i\in U\). Vì \(U\) đóng với nhân vô hướng, mọi \(\alpha_iv_i\in U\). Vì \(U\) đóng với phép cộng, mọi tổng:

\[
\sum_i\alpha_iv_i
\]

cũng thuộc \(U\). Suy ra:

\[
\operatorname{span}\{v_1,\ldots,v_m\}\subseteq U.
\]

“Nhỏ nhất” không có nghĩa chứa số phần tử hữu hạn ít nhất. Nó có nghĩa được chứa trong mọi không gian con khác chứa các vectơ đã cho.

Tính chất này giúp chứng minh đẳng thức hai không gian mà không cần liệt kê vô hạn phần tử: chỉ cần chứng minh các vectơ sinh của mỗi bên đều thuộc bên còn lại.

## 7. Trường hợp tập sinh rỗng và tập sinh vô hạn

Theo quy ước, tổng không có hạng nào bằng vectơ không. Vì vậy:

\[
\operatorname{span}(\varnothing)=\{0\}.
\]

Quy ước này phù hợp với tính chất nhỏ nhất: \(\{0\}\) là không gian con nhỏ nhất và chứa tập rỗng.

Nếu \(S\) là một tập vectơ bất kỳ, có thể vô hạn, thì \(\operatorname{span}(S)\) vẫn chỉ gồm các tổ hợp tuyến tính **hữu hạn** của những phần tử thuộc \(S\):

\[
\operatorname{span}(S)
=\left\{\sum_{i=1}^{m}\alpha_iv_i:
 m\text{ hữu hạn},\;v_i\in S\right\}.
\]

Không tự cho phép tổng vô hạn. Để nói về tổng vô hạn, hội tụ hoặc giới hạn của các tổ hợp, cần thêm một cấu trúc và những định nghĩa khác.

Chẳng hạn tập \(\{1,x,x^2,\ldots\}\) sinh không gian các đa thức thực bằng các tổng hữu hạn. Nó không tự biến mọi chuỗi lũy thừa vô hạn thành một phần tử của không gian đa thức.

## 8. Kiểm tra một vectơ có thuộc không gian sinh không

Cho mục tiêu \(b\in\mathbb R^n\). Để kiểm tra:

\[
b\in\operatorname{span}\{v_1,\ldots,v_m\},
\]

ta tìm các hệ số \(\alpha_1,\ldots,\alpha_m\) sao cho:

\[
\alpha_1v_1+\cdots+\alpha_mv_m=b.
\]

So sánh từng tọa độ sẽ cho một hệ phương trình tuyến tính. Thuộc không gian sinh tương đương với hệ có ít nhất một nghiệm.

Với \(v_1=(1,0,1)\), \(v_2=(0,1,1)\), mục tiêu \(b=(2,-1,1)\), hệ là:

\[
\begin{cases}
a=2,\\
b=-1,\\
a+b=1.
\end{cases}
\]

Ở đây chữ \(b\) trong hệ là hệ số thứ hai; để tránh lẫn với vectơ mục tiêu, cũng có thể đặt hệ số là \(\alpha,\beta\). Dùng cách đặt đó:

\[
\alpha=2,\qquad\beta=-1,\qquad\alpha+\beta=1.
\]

Ba phương trình tương thích, nên vectơ mục tiêu thuộc không gian sinh.

Với mục tiêu \(q=(2,-1,0)\), hai tọa độ đầu vẫn buộc \(\alpha=2,\beta=-1\), nhưng tọa độ thứ ba yêu cầu \(\alpha+\beta=0\). Mâu thuẫn \(1=0\) chứng minh \(q\) không thuộc không gian sinh.

Không tìm được hệ số bằng một vài phép thử chưa chứng minh không tồn tại hệ số. Một phương trình mâu thuẫn hoặc một lập luận tổng quát mới loại bỏ tất cả khả năng.

## 9. Dạng ma trận: các vectơ sinh là các cột

Đặt các vectơ sinh làm cột của một ma trận:

\[
A=\begin{pmatrix}|&&|\\v_1&\cdots&v_m\\|&&|\end{pmatrix}
\in\mathbb R^{n\times m}.
\]

Với vector hệ số \(\alpha=(\alpha_1,\ldots,\alpha_m)^{\mathsf T}\):

\[
A\alpha=\alpha_1v_1+\cdots+\alpha_mv_m.
\]

Do đó:

\[
b\in\operatorname{span}\{v_1,\ldots,v_m\}
\iff A\alpha=b\text{ có nghiệm}.
\]

Không gian sinh bởi các cột còn gọi là không gian cột của \(A\), ký hiệu \(\operatorname{Col}(A)\).

Trong ví dụ:

\[
A=\begin{pmatrix}
1&0\\
0&1\\
1&1
\end{pmatrix}.
\]

Với mục tiêu \((2,-1,1)\), ma trận bổ sung là:

\[
\left(\begin{array}{cc|c}
1&0&2\\
0&1&-1\\
1&1&1
\end{array}\right).
\]

Lấy hàng 3 trừ hàng 1 rồi trừ hàng 2, ta được hàng cuối \((0,0\mid0)\), nên hệ có nghiệm. Nếu mục tiêu là \((2,-1,0)\), cùng phép biến đổi cho hàng \((0,0\mid-1)\), tức phương trình vô lý \(0=-1\).

Khử Gauss hệ thống hóa việc kiểm tra này. Trong số học chính xác, hệ có nghiệm khi và chỉ khi:

\[
\operatorname{rank}(A)=\operatorname{rank}([A\mid b]).
\]

Hạng đo số hướng cột độc lập. Điều kiện trên nói rằng thêm mục tiêu vào danh sách cột không tạo thêm một hướng mới.

## 10. Thêm một vectơ: khi nào không gian sinh thay đổi?

Gọi \(W=\operatorname{span}(S)\). Khi thêm vectơ \(u\), luôn có:

\[
W\subseteq\operatorname{span}(S\cup\{u\}).
\]

Có đúng hai trường hợp:

- Nếu \(u\in W\), không gian sinh giữ nguyên.
- Nếu \(u\notin W\), không gian sinh mở rộng thực sự vì tập mới chứa \(u\), còn tập cũ không chứa.

Ví dụ đặt:

\[
v_3=(1,1,2)=v_1+v_2.
\]

Vì \(v_3\) đã tạo được từ hai vectơ cũ:

\[
\operatorname{span}\{v_1,v_2,v_3\}
=\operatorname{span}\{v_1,v_2\}.
\]

Ngược lại, \(u=(0,0,1)\) không thỏa phương trình \(z=x+y\), nên nằm ngoài \(W\). Với mọi \((x,y,z)\in\mathbb R^3\):

\[
(x,y,z)
=xv_1+yv_2+(z-x-y)u.
\]

Vì vậy:

\[
\operatorname{span}\{v_1,v_2,u\}=\mathbb R^3.
\]

Công thức không chỉ khẳng định tồn tại mà còn cung cấp trực tiếp hệ số biểu diễn mọi vectơ đích.

## 11. Vectơ dư thừa và cách rút gọn tập sinh

Trong một danh sách hữu hạn, vectơ \(v_j\) là dư thừa đối với không gian sinh nếu nó đã thuộc không gian sinh của các vectơ còn lại. Khi đó có thể bỏ nó mà không làm thay đổi không gian sinh.

Giả sử:

\[
v_j=\sum_{i\ne j}\beta_iv_i.
\]

Bất kỳ tổ hợp có sử dụng \(v_j\) nào cũng biến đổi được thành:

\[
\alpha_jv_j+\sum_{i\ne j}\alpha_iv_i
=
\sum_{i\ne j}(\alpha_i+\alpha_j\beta_i)v_i.
\]

Đó là chứng minh tổng quát cho việc bỏ \(v_j\).

Một quy trình rút gọn có thể xét lần lượt các vectơ: giữ vectơ đầu tiên không tạo được từ những vectơ đã giữ; bỏ vectơ đã nằm trong không gian sinh hiện có. Các vectơ được giữ vẫn sinh cùng không gian với toàn bộ danh sách sau khi đã xử lý hết.

Trong cách làm bằng khử Gauss, các cột có vị trí pivot xác định một tập con độc lập của các cột gốc và sinh toàn bộ không gian cột. Cần lấy các cột tương ứng trong ma trận ban đầu: phép biến đổi hàng bảo toàn quan hệ phụ thuộc giữa các cột nhưng có thể thay đổi chính các vectơ cột và không gian cột trong hệ tọa độ ban đầu.

Thứ tự xét có thể tạo ra những tập sinh rút gọn khác nhau. Không gian được sinh vẫn giống nhau.

## 12. Có biểu diễn không đồng nghĩa có biểu diễn duy nhất

Với hai vectơ \(v_1=(1,0,1)\), \(v_2=(0,1,1)\), biểu diễn:

\[
(x,y,x+y)=\alpha v_1+\beta v_2
\]

buộc \(\alpha=x,\beta=y\), nên các hệ số là duy nhất.

Nếu thêm \(v_3=v_1+v_2\), vectơ \((2,-1,1)\) có vô hạn biểu diễn:

\[
(2,-1,1)
=(2-t)v_1+(-1-t)v_2+tv_3,
\qquad t\in\mathbb R.
\]

Thật vậy, thay \(v_3=v_1+v_2\) sẽ làm các hạng chứa \(t\) triệt tiêu.

Các vectơ \(v_1,\ldots,v_m\) độc lập tuyến tính nếu:

\[
\sum_i\gamma_iv_i=0
\Rightarrow\gamma_1=\cdots=\gamma_m=0.
\]

Điều này tương đương với việc mọi vectơ trong không gian sinh có một bộ hệ số duy nhất theo danh sách đó:

- Nếu hai bộ hệ số \(\alpha,\beta\) cùng tạo một vectơ, lấy hiệu cho \(\sum_i(\alpha_i-\beta_i)v_i=0\). Độc lập tuyến tính buộc \(\alpha=\beta\).
- Nếu tồn tại tổ hợp bằng không có bộ hệ số \(\gamma\ne0\), cộng \(t\gamma\) vào một bộ hệ số đã có sẽ tạo các biểu diễn khác của cùng vectơ.

Một tập vừa sinh không gian vừa độc lập tuyến tính là một cơ sở. Khái niệm này bổ sung tính duy nhất mà yêu cầu “sinh được” một mình chưa cung cấp.

## 13. Sinh toàn bộ không gian và sinh một phần của nó

Một danh sách có thể sinh một không gian con mà không sinh toàn bộ không gian bao quanh.

Hai vectơ \(v_1,v_2\) trong ví dụ sinh \(W\), nhưng không sinh \(\mathbb R^3\). Vì mọi tổ hợp đều thỏa \(z=x+y\), những vectơ vi phạm ràng buộc đó không bao giờ đạt được.

Với \(A\in\mathbb R^{n\times m}\), các cột sinh toàn bộ \(\mathbb R^n\) khi và chỉ khi:

\[
\operatorname{rank}(A)=n.
\]

Tương đương, với mọi mục tiêu \(b\in\mathbb R^n\), hệ \(A\alpha=b\) đều có nghiệm.

Để sinh \(\mathbb R^n\), cần ít nhất \(n\) vectơ, vì hạng không vượt quá số cột. Nhưng có ít nhất \(n\) vectơ chưa đủ: nếu mọi vectơ đều nằm trên cùng một đường thẳng, thêm bao nhiêu bản sao cùng hướng cũng không tạo ra các hướng còn thiếu.

Cũng cần phân biệt:

- Số tọa độ \(n\): số chiều của không gian bao quanh \(\mathbb R^n\).
- Số vectơ sinh được liệt kê \(m\).
- Số chiều của không gian sinh: hạng \(r\le\min(n,m)\).

Trong ví dụ có ba vectơ \(v_1,v_2,v_3=v_1+v_2\), cả ba vẫn chỉ sinh một không gian hai chiều trong không gian ba chiều.

## 14. Một số quy tắc về không gian sinh

Với các tập vectơ \(S,T\) trong cùng không gian, ta có:

### Bao hàm được bảo toàn

\[
S\subseteq T
\Rightarrow\operatorname{span}(S)\subseteq\operatorname{span}(T).
\]

Mọi tổ hợp dùng phần tử của \(S\) cũng là tổ hợp dùng phần tử của \(T\).

### Sinh lại không tạo thêm gì

\[
\operatorname{span}(\operatorname{span}(S))
=\operatorname{span}(S).
\]

Không gian sinh đã đóng với mọi tổ hợp tuyến tính hữu hạn.

### Kiểm tra bằng hai chiều bao hàm

Nếu mọi phần tử của \(S\) thuộc \(\operatorname{span}(T)\) và mọi phần tử của \(T\) thuộc \(\operatorname{span}(S)\), thì:

\[
\operatorname{span}(S)=\operatorname{span}(T).
\]

Hai tập sinh không cần có cùng số phần tử hoặc chứa cùng các vectơ cụ thể.

Ví dụ trong \(\mathbb R^2\), hai tập:

\[
S=\{(1,0),(0,1)\},
\qquad
T=\{(1,1),(1,-1)\}
\]

đều sinh \(\mathbb R^2\). Có thể khôi phục các vectơ của \(S\) từ \(T\):

\[
(1,0)=\tfrac12(1,1)+\tfrac12(1,-1),
\]

\[
(0,1)=\tfrac12(1,1)-\tfrac12(1,-1).
\]

Chiều còn lại có ngay bằng phép cộng và trừ các vectơ của \(S\).

## 15. Hợp, giao và tổng hai không gian

Hợp của hai không gian con chưa chắc là không gian con. Xét hai trục trong \(\mathbb R^2\):

\[
U=\{(x,0):x\in\mathbb R\},\qquad
W=\{(0,y):y\in\mathbb R\}.
\]

Ta có \((1,0)\in U\), \((0,1)\in W\), nhưng tổng \((1,1)\) không thuộc \(U\cup W\). Hợp không đóng với phép cộng.

Không gian sinh của hợp thì chứa cả tổng đó và mọi tổ hợp khác. Tổng hai không gian con được định nghĩa:

\[
U+W=\{u+w:u\in U,w\in W\}.
\]

Khi \(U=\operatorname{span}(S)\), \(W=\operatorname{span}(T)\):

\[
\operatorname{span}(S\cup T)=U+W.
\]

Giao \(U\cap W\) luôn là không gian con, vì tính đóng phải đúng ở cả hai bên. Tuy nhiên, không được thay giao các không gian sinh bằng không gian sinh của giao các tập sinh một cách tùy ý.

Hai tập \(S,T\) ở phần trước không có phần tử chung, nên:

\[
\operatorname{span}(S\cap T)=\{0\},
\]

trong khi:

\[
\operatorname{span}(S)\cap\operatorname{span}(T)=\mathbb R^2.
\]

Các tập sinh là cách mô tả không gian; thao tác trực tiếp trên danh sách mô tả không phải lúc nào cũng tương ứng với thao tác trên những không gian được mô tả.

## 16. Tổ hợp tuyến tính, affine và lồi

Ba loại tổ hợp sử dụng cùng phép cộng và nhân nhưng áp đặt điều kiện khác nhau lên hệ số:

| Loại tổ hợp | Điều kiện hệ số |
|---|---|
| Tuyến tính | Hệ số thực tùy ý |
| Affine | Tổng hệ số bằng 1 |
| Lồi | Hệ số không âm và tổng bằng 1 |

Với hai vectơ vị trí \(p=(1,0)\), \(q=(0,1)\):

- Không gian sinh tuyến tính là toàn bộ \(\mathbb R^2\).
- Các tổ hợp affine \((1-t)p+tq=(1-t,t)\), \(t\in\mathbb R\), tạo đường thẳng \(x+y=1\).
- Các tổ hợp lồi với \(0\le t\le1\) chỉ tạo đoạn nối \(p\) và \(q\).

Đường thẳng \(x+y=1\) không qua gốc, nên không phải không gian con và không phải không gian sinh tuyến tính. Nó là một tập affine.

Sự phân biệt có ý nghĩa trong mô hình dữ liệu. Nếu các vectơ là phân phối xác suất, tổ hợp lồi giữ các tọa độ không âm và tổng bằng 1. Tổ hợp tuyến tính tùy ý có thể tạo tọa độ âm hoặc tổng khác 1.

Vì vậy, nếu bài toán yêu cầu pha trộn theo tỷ lệ hay trung bình có trọng số, không thể chỉ hỏi thuộc không gian sinh tuyến tính rồi bỏ qua ràng buộc của hệ số.

## 17. Trường vô hướng là một phần của định nghĩa

Cùng một tập vectơ có thể có không gian sinh khác nhau khi đổi tập hệ số được cho phép.

Xét \(v=(1,0)\). Trên \(\mathbb R\):

\[
\operatorname{span}_{\mathbb R}\{v\}
=\{(t,0):t\in\mathbb R\}.
\]

Nếu chỉ cho hệ số nguyên, ta chỉ tạo được \((k,0)\) với \(k\in\mathbb Z\), không tạo được \((1/2,0)\). Tập hệ số nguyên không phải trường; cấu trúc thu được không được gọi là không gian vectơ trên \(\mathbb R\).

Trong đại số trên bit, có thể dùng trường \(\mathbb F_2\). Hệ số chỉ là 0 hoặc 1, phép cộng thực hiện modulo 2, nên:

\[
(1,0)+(1,0)=(0,0).
\]

Không gian sinh khi đó là tập các XOR hữu hạn của vectơ đã cho. Chẳng hạn hai vectơ \((1,0),(0,1)\) sinh đúng bốn vectơ của \(\mathbb F_2^2\), thay vì toàn bộ mặt phẳng thực.

Khi phát biểu một kết quả về số nghiệm, phụ thuộc tuyến tính hoặc tập kết quả, cần giữ trường vô hướng nhất quán. Kết luận về vô hạn biểu diễn theo một tham số thực không áp dụng nguyên vẹn cho một trường hữu hạn.

## 18. Không gian sinh của đa thức và các đối tượng khác

Vectơ không bắt buộc là một mũi tên hay mảng số. Có thể xét các đa thức thực với phép cộng và nhân vô hướng thông thường.

Ví dụ:

\[
\operatorname{span}\{1,x,x^2\}
=\{a+bx+cx^2:a,b,c\in\mathbb R\}.
\]

Đây là không gian các đa thức bậc không quá 2, bao gồm đa thức không. Đa thức \(3-2x+5x^2\) thuộc không gian đó; đa thức \(x^3\) không thuộc, vì so sánh hệ số của \(x^3\) cho mâu thuẫn \(0=1\).

Một tập sinh khác là \(\{1,1+x,x^2\}\), vì:

\[
a+bx+cx^2=(a-b)\cdot1+b(1+x)+cx^2.
\]

Trong xử lý tín hiệu, các hàm cũng có thể được cộng và nhân vô hướng theo từng đầu vào. Không gian sinh của một số hàm mẫu chứa những tín hiệu biểu diễn chính xác bằng tổ hợp của chúng.

Mô hình hữu hạn chiều này đặt ra một giới hạn rõ ràng: nếu tín hiệu đích không thuộc không gian sinh, không lựa chọn hệ số nào tạo được nó chính xác. Muốn biểu diễn phải mở rộng tập sinh hoặc chấp nhận một phép xấp xỉ theo tiêu chí đã chọn.

## 19. Ví dụ Java: tính một tổ hợp tuyến tính

Đoạn mã sau tính tổ hợp từ một danh sách vectơ. Mảng ngoài liệt kê các vectơ nguồn; đây là cách lưu cho chương trình, khác với quy ước toán học đặt chúng làm cột của ma trận \(A\).

```java
import java.util.Arrays;

public class LinearCombinationExample {
    static double[] linearCombination(
            int dimension,
            double[][] generators,
            double[] coefficients) {
        if (dimension <= 0) {
            throw new IllegalArgumentException(
                "Dimension must be positive"
            );
        }
        if (generators.length != coefficients.length) {
            throw new IllegalArgumentException(
                "Each generator needs one coefficient"
            );
        }

        double[] result = new double[dimension];
        for (int j = 0; j < generators.length; j++) {
            if (generators[j].length != dimension) {
                throw new IllegalArgumentException(
                    "Generator dimensions must match"
                );
            }
            for (int i = 0; i < dimension; i++) {
                result[i] += coefficients[j] * generators[j][i];
            }
        }
        return result;
    }

    public static void main(String[] args) {
        double[][] generators = {
            {1.0, 0.0, 1.0},
            {0.0, 1.0, 1.0}
        };
        double[] coefficients = {2.0, -1.0};

        double[] result = linearCombination(
            3, generators, coefficients
        );
        System.out.println(Arrays.toString(result));
        // [2.0, -1.0, 1.0]
    }
}
```

Tham số `dimension` giúp xác định số tọa độ ngay cả khi danh sách vectơ rỗng. Nếu cả hai danh sách đều rỗng, hàm trả về vectơ không của số chiều đã cho, phù hợp với quy ước tổng rỗng.

Với \(m\) vectơ đặc, mỗi vectơ có \(n\) tọa độ, vòng lặp tính \(mn\) tích và phép cộng. Thời gian là \(\Theta(mn)\) khi \(m,n\ge1\), theo mô hình mỗi phép toán số có chi phí hằng số. Vùng lưu kết quả là \(\Theta(n)\).

Hàm này chỉ tính kết quả khi các hệ số đã biết. Nó không giải bài toán ngược: từ một mục tiêu, tìm xem có hệ số nào tạo được mục tiêu hay không. Bài toán ngược cần giải hệ tuyến tính hoặc một phương pháp tương đương.

Ví dụ giả sử đầu vào là các mảng số hợp lệ và hữu hạn. Trong một thư viện thực tế, còn cần quy định cách xử lý `null`, `NaN`, vô cực, tràn số và những giới hạn của số học `double`.

## 20. Từ biểu diễn chính xác đến tính toán gần đúng

Trong toán học chính xác, một vectơ hoặc thuộc hoặc không thuộc không gian sinh. Với dữ liệu dấu phẩy động hoặc dữ liệu đo có nhiễu, kiểm tra này cần thêm tiêu chí số học.

Xét:

\[
v_1=(1,0),\qquad v_2=(1,\delta),
\qquad\delta\ne0.
\]

Dù \(\delta\) rất nhỏ, hai vectơ vẫn sinh toàn bộ \(\mathbb R^2\). Để tạo \((0,1)\), có thể dùng:

\[
(0,1)=-\frac1\delta v_1+\frac1\delta v_2.
\]

Nếu \(\delta=10^{-10}\), các hệ số có độ lớn \(10^{10}\). Hai đóng góp lớn triệt tiêu ở tọa độ thứ nhất. Sai số nhỏ trong dữ liệu hoặc phép tính có thể ảnh hưởng đáng kể đến kết quả và hệ số.

Vì vậy cần phân biệt:

- Hạng chính xác của một ma trận toán học.
- Hạng số được xác định theo độ chính xác và ngưỡng chấp nhận.
- Biểu diễn đúng tuyệt đối và biểu diễn có phần dư đủ nhỏ theo một chuẩn đã chọn.

Nếu tìm được \(\widehat\alpha\) với phần dư:

\[
r=b-A\widehat\alpha,
\]

nhỏ, đó là bằng chứng về một phép xấp xỉ tốt theo tiêu chí đang dùng; chưa tự chứng minh \(b\) thuộc không gian sinh chính xác. Mức “nhỏ” phải liên hệ với thang đo dữ liệu và sai số đầu vào.

Một hướng mở rộng là tìm hệ số làm nhỏ nhất \(\|A\alpha-b\|\), thường dẫn đến bình phương tối thiểu. Bài toán đó có mục tiêu khác với việc quyết định một hệ phương trình có nghiệm chính xác hay không.

## 21. Cách lập luận và những nhầm lẫn thường gặp

| Phát biểu dễ nhầm | Cách hiểu chính xác |
|---|---|
| Có \(m\) vectơ thì không gian sinh có chiều \(m\) | Chỉ đúng khi chúng độc lập tuyến tính |
| Hai vectơ trong \(\mathbb R^3\) luôn sinh một mặt phẳng | Có thể chỉ sinh một đường thẳng hoặc \(\{0\}\) |
| Một vectơ sinh mới luôn mở rộng không gian | Chỉ khi nó chưa thuộc không gian sinh cũ |
| Có biểu diễn thì hệ số là duy nhất | Cần độc lập tuyến tính để có tính duy nhất |
| Mọi hệ số đều phải không âm và tổng bằng 1 | Đó là điều kiện của tổ hợp lồi, không phải tổ hợp tuyến tính |
| Hợp hai không gian con luôn là không gian con | Hợp có thể không đóng với phép cộng |
| Một vài lần thử hệ số thất bại chứng minh không thuộc | Cần loại bỏ mọi khả năng, thường bằng hệ phương trình mâu thuẫn |
| Phần dư nhỏ chứng minh thuộc chính xác | Phần dư nhỏ chỉ chứng minh xấp xỉ theo tiêu chí đã chọn |

Để chứng minh thuộc không gian sinh, cung cấp một bộ hệ số hợp lệ là đủ. Để chứng minh không thuộc, có thể suy ra một ràng buộc mà mọi tổ hợp phải thỏa rồi chỉ ra mục tiêu vi phạm ràng buộc đó.

Để chứng minh hai không gian sinh bằng nhau, chứng minh hai chiều bao hàm hoặc biểu diễn các vectơ sinh của mỗi bên bằng phía còn lại. Những kỹ thuật này chuyển một câu hỏi về vô hạn vectơ thành hữu hạn phương trình và phép biến đổi.

## 22. Bài tập tự kiểm tra

### Bài 1: tính tổ hợp

Cho \(u=(1,2)\), \(v=(2,1)\). Tính \(3u-2v\).

**Gợi ý lời giải:** \(3u=(3,6)\), \(2v=(4,2)\), nên kết quả là \((-1,4)\).

### Bài 2: kiểm tra thuộc không gian sinh

Cho \(v_1=(1,0,1)\), \(v_2=(0,1,1)\). Trong hai vectơ \(p=(3,2,5)\), \(q=(3,2,4)\), vectơ nào thuộc không gian sinh?

**Gợi ý lời giải:** Mọi tổ hợp có dạng \((a,b,a+b)\). Vectơ \(p=3v_1+2v_2\) thuộc; vectơ \(q\) không thuộc vì \(4\ne3+2\).

### Bài 3: bỏ vectơ dư thừa

Cho \(v_3=(1,1,2)\) cùng \(v_1,v_2\) ở bài 2. Việc thêm \(v_3\) có làm thay đổi không gian sinh không?

**Gợi ý lời giải:** Không, vì \(v_3=v_1+v_2\). Bất kỳ tổ hợp nào có \(v_3\) đều biến đổi được về tổ hợp chỉ dùng \(v_1,v_2\).

### Bài 4: biểu diễn không duy nhất

Tìm hai bộ hệ số khác nhau biểu diễn \((2,-1,1)\) theo \(v_1,v_2,v_3\) ở trên.

**Gợi ý lời giải:** Có thể dùng \((2,-1,0)\) hoặc \((1,-2,1)\). Cả hai cho cùng kết quả vì \(v_1+v_2-v_3=0\).

### Bài 5: mở rộng thành toàn bộ không gian

Thêm \(u=(0,0,1)\) vào \(v_1,v_2\). Biểu diễn \((4,-2,7)\) bằng ba vectơ đó.

**Gợi ý lời giải:** Dùng công thức tổng quát:

\[
(4,-2,7)=4v_1-2v_2+5u,
\]

vì \(7-4-(-2)=5\).

### Bài 6: phân biệt tuyến tính và affine

Với \(p=(1,0)\), \(q=(0,1)\), vectơ không có thuộc không gian sinh tuyến tính không? Nó có là một tổ hợp affine của hai điểm này không?

**Gợi ý lời giải:** Vectơ không thuộc không gian sinh vì chọn cả hai hệ số bằng 0. Một tổ hợp affine cần tổng hệ số bằng 1 và có tọa độ \((1-t,t)\), nên không thể bằng \((0,0)\).

### Bài 7: tập hợp vectơ và không gian được sinh

Hai tập \(S=\{(1,0),(0,1)\}\), \(T=\{(1,1),(1,-1)\}\) có giao rỗng. Điều đó có làm giao hai không gian sinh bằng \(\{0\}\) không?

**Gợi ý lời giải:** Không. Cả hai tập đều sinh \(\mathbb R^2\), nên giao hai không gian sinh vẫn là \(\mathbb R^2\). Giao các tập sinh và giao các không gian sinh là những thao tác khác nhau.

### Bài 8: đa thức có tạo được không?

Đa thức \(2+3x\) có thuộc \(\operatorname{span}\{1,1+x\}\) không? Đa thức \(x^2\) có thuộc không?

**Gợi ý lời giải:** \(2+3x=-1\cdot1+3(1+x)\), nên thuộc. Mọi tổ hợp của hai đa thức sinh đều có hệ số \(x^2\) bằng 0, nên không tạo được \(x^2\).

## 23. Những điểm cần ghi nhớ

Một tổ hợp tuyến tính là một vectơ kết quả từ phép nhân các vectơ với hệ số rồi cộng lại. Không gian sinh là tập của mọi kết quả như vậy, với các tổ hợp hữu hạn và trường vô hướng đã xác định.

Không gian sinh là không gian con nhỏ nhất chứa các vectơ ban đầu. Kiểm tra một mục tiêu thuộc không gian sinh tương đương với kiểm tra một hệ tuyến tính có nghiệm. Vectơ dư thừa không mở rộng không gian, còn một vectơ nằm ngoài không gian sinh cũ sẽ bổ sung khả năng biểu diễn.

Sinh được và biểu diễn duy nhất là hai yêu cầu khác nhau. Độc lập tuyến tính tạo tính duy nhất; khi kết hợp với khả năng sinh toàn bộ không gian cần xét, nó dẫn đến khái niệm cơ sở. Trong chương trình, những kết luận chính xác này còn cần được nối với biểu diễn dữ liệu và chính sách xử lý sai số số học.
