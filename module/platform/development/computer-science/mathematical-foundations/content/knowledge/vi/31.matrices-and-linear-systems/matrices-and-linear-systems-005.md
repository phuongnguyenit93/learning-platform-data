# Hệ phương trình tuyến tính và ma trận mở rộng

Một hệ phương trình tuyến tính yêu cầu tìm các giá trị của những ẩn sao cho nhiều điều kiện tuyến tính cùng đúng. Ma trận hệ số và ma trận mở rộng giúp lưu các điều kiện đó theo một cấu trúc thống nhất, thuận tiện cho suy luận, biến đổi và cài đặt thuật toán.

Bài học nối ba cách nhìn: các phương trình theo từng hàng, biểu thức ma trận \(Ax=b\), và bảng số \([A\mid b]\). Từ đó ta giải thích vì sao phép biến đổi hàng giữ nghiệm, cách nhận ra hệ vô nghiệm hoặc có tham số, và cách kiểm tra một lời giải trước khi diễn giải trong mô hình thực tế.

## 1. Phương trình tuyến tính là gì?

Một phương trình tuyến tính theo \(n\) ẩn \(x_1,\ldots,x_n\) có dạng:

\[
a_1x_1+a_2x_2+\cdots+a_nx_n=b,
\]

trong đó các hệ số \(a_i\) và vế phải \(b\) là những số đã biết. Bài này dùng số thực và \(n\ge1\).

Ví dụ:

\[
2x_1-3x_2+x_3=7
\]

là tuyến tính theo ba ẩn. Một số hệ số có thể bằng 0; khi đó ẩn tương ứng không xuất hiện trong cách viết rút gọn.

Các biểu thức \(x_1x_2\), \(x_1^2\), \(1/x_1\) hoặc \(\sin x_1\) không phải các hạng tuyến tính theo những ẩn đó. Tuy nhiên, cần thu gọn biểu thức trước khi phân loại. Chẳng hạn \(2x+1=x+4\) tương đương \(x=3\), vẫn là phương trình tuyến tính.

Tính tuyến tính luôn gắn với những đại lượng được coi là ẩn. Trong \(ax=b\), nếu \(a,b\) cố định thì phương trình tuyến tính theo \(x\); nếu cả \(a\) và \(x\) cùng là ẩn, tích của chúng không còn là một hạng tuyến tính theo cặp ẩn đó.

## 2. Một hệ là nhiều điều kiện phải cùng đúng

Hệ gồm \(m\) phương trình theo \(n\) ẩn có dạng:

\[
\begin{cases}
a_{11}x_1+\cdots+a_{1n}x_n=b_1,\\
a_{21}x_1+\cdots+a_{2n}x_n=b_2,\\
\vdots\\
a_{m1}x_1+\cdots+a_{mn}x_n=b_m.
\end{cases}
\]

Một nghiệm là một bộ có thứ tự \((x_1,\ldots,x_n)\) làm đúng tất cả các phương trình, không chỉ một phương trình riêng lẻ.

Xét hệ xuyên suốt:

\[
\begin{cases}
x+y+z=4,\\
2x-y+z=1,\\
x+2y+3z=8.
\end{cases}
\]

Bộ \((1,2,1)\) là một nghiệm vì:

\[
1+2+1=4,\quad2\cdot1-2+1=1,\quad1+2\cdot2+3\cdot1=8.
\]

Việc tìm được một nghiệm chưa tự chứng minh hệ chỉ có một nghiệm. Cần thêm lập luận để loại bỏ mọi bộ giá trị khác hoặc mô tả đầy đủ tất cả nghiệm.

## 3. Chọn thứ tự ẩn trước khi lập bảng hệ số

Cố định thứ tự các ẩn, chẳng hạn \((x,y,z)\). Mỗi hàng hệ số phải tuân theo thứ tự đó, kể cả khi phương trình viết theo thứ tự khác hoặc thiếu một ẩn.

Ví dụ:

\[
3z-2x=5
\]

được ghi theo thứ tự \((x,y,z)\) thành:

\[
(-2,0,3\mid5).
\]

Hệ số 0 của \(y\) phải được giữ để cột thứ hai có cùng ý nghĩa trên mọi hàng. Không được bỏ ô đó rồi dịch các hệ số còn lại sang trái.

Nếu một hạng chứa ẩn ở vế phải, cần chuyển nó sang vế trái và đổi dấu trước khi ghi hệ số. Ví dụ:

\[
x+2y=3z+4
\iff x+2y-3z=4.
\]

Thứ tự ẩn có thể được lựa chọn khác, nhưng mọi hàng, vectơ nghiệm và bước diễn giải phải được đổi đồng bộ. Cột dữ liệu không có ý nghĩa đầy đủ nếu thiếu thông tin nó tương ứng với ẩn nào.

## 4. Dạng ma trận \(Ax=b\)

Đặt:

\[
A=(a_{ij})\in\mathbb R^{m\times n},
\qquad
x=\begin{pmatrix}x_1\\\vdots\\x_n\end{pmatrix},
\qquad
b=\begin{pmatrix}b_1\\\vdots\\b_m\end{pmatrix}.
\]

Hệ được viết gọn:

\[
\boxed{Ax=b.}
\]

Kích thước phù hợp:

\[
(m\times n)(n\times1)=m\times1.
\]

Hàng thứ \(i\) của tích \(Ax\) là \(\sum_j a_{ij}x_j\), đúng bằng vế trái của phương trình thứ \(i\).

Với hệ xuyên suốt:

\[
A=\begin{pmatrix}
1&1&1\\
2&-1&1\\
1&2&3
\end{pmatrix},
\quad
x=\begin{pmatrix}x\\y\\z\end{pmatrix},
\quad
b=\begin{pmatrix}4\\1\\8\end{pmatrix}.
\]

Ma trận \(A\) lưu các hệ số, không chứa vế phải. Vectơ \(b\) có một thành phần cho mỗi phương trình. Không được nhầm số phương trình \(m\) với số ẩn \(n\); hai số này không bắt buộc bằng nhau.

## 5. Ma trận mở rộng lưu thêm điều gì?

Ma trận mở rộng, còn gọi là ma trận bổ sung, ghép vế phải vào sau các cột hệ số:

\[
\boxed{[A\mid b]
=\begin{pmatrix}
a_{11}&\cdots&a_{1n}&\mid&b_1\\
\vdots&&\vdots&\mid&\vdots\\
a_{m1}&\cdots&a_{mn}&\mid&b_m
\end{pmatrix}.}
\]

Nó có kích thước \(m\times(n+1)\). Dấu gạch đứng chỉ là ký hiệu phân cách; không phải một cột số và không phải phép chia.

Với ví dụ:

\[
[A\mid b]
=\left(\begin{array}{ccc|c}
1&1&1&4\\
2&-1&1&1\\
1&2&3&8
\end{array}\right).
\]

Ma trận mở rộng lưu đủ hệ số và vế phải để thực hiện các phép biến đổi trên toàn bộ phương trình. Tuy nhiên, ý nghĩa ứng dụng của ẩn, đơn vị và thứ tự cột vẫn cần được mô tả bên ngoài bảng số.

Có thể viết:

\[
[A\mid b]
\begin{pmatrix}x\\-1\end{pmatrix}=0,
\]

trong đó \(x\) là vectơ \(n\) ẩn và tọa độ cuối được cố định bằng \(-1\). Không được coi cột \(b\) như một ẩn mới tùy ý rồi giải một bài toán khác; vai trò của cột cuối là vế phải đã biết.

## 6. Ba cách đọc cùng một hệ

### Theo hàng: các ràng buộc phải đồng thời thỏa

Mỗi hàng là một phương trình. Nếu hệ có hai ẩn, một hàng có ít nhất một hệ số khác không mô tả một đường thẳng. Với ba ẩn, nó mô tả một mặt phẳng. Tập nghiệm của hệ là giao các tập được mô tả bởi từng phương trình.

Một hàng có mọi hệ số bằng 0 cần xét riêng:

\[
0=b_i.
\]

Nếu \(b_i=0\), phương trình không thêm ràng buộc. Nếu \(b_i\ne0\), không có bộ ẩn nào thỏa.

### Theo cột: biểu diễn vế phải bằng tổ hợp tuyến tính

Gọi các cột của \(A\) là \(a_1,\ldots,a_n\). Khi đó:

\[
Ax=x_1a_1+\cdots+x_na_n.
\]

Hệ có nghiệm khi và chỉ khi \(b\) thuộc không gian sinh của các cột \(A\). Với ví dụ xuyên suốt:

\[
\begin{pmatrix}4\\1\\8\end{pmatrix}
=1\begin{pmatrix}1\\2\\1\end{pmatrix}
+2\begin{pmatrix}1\\-1\\2\end{pmatrix}
+1\begin{pmatrix}1\\1\\3\end{pmatrix}.
\]

### Theo ánh xạ tuyến tính

Ma trận \(A\) biến đầu vào \(x\in\mathbb R^n\) thành đầu ra \(Ax\in\mathbb R^m\). Giải hệ là tìm tất cả đầu vào cho ra đúng \(b\). Có thể không có đầu vào nào, có một đầu vào hoặc có nhiều đầu vào.

Ba cách nhìn làm rõ cùng một cấu trúc từ các phía khác nhau: ràng buộc, khả năng biểu diễn và ánh xạ.

## 7. Các phép biến đổi hàng giữ nguyên tập nghiệm

Ba phép biến đổi hàng sơ cấp trên ma trận mở rộng là:

1. Đổi chỗ hai hàng.
2. Nhân một hàng với một số khác 0.
3. Cộng vào một hàng một bội của một hàng khác.

Chúng tương ứng với các thao tác trên phương trình. Mỗi thao tác có phép đảo:

- Đổi chỗ lại để khôi phục thứ tự.
- Nhân với nghịch đảo của hệ số khác 0.
- Trừ đúng bội của hàng kia đã cộng.

Vì có thể đảo, hệ mới và hệ cũ có cùng tập nghiệm. Đây là lý do chính xác cho việc biến đổi, không chỉ là mẹo ghi bảng.

Với phép \(R_i\leftarrow R_i+\lambda R_j\), \(i\ne j\), nếu một bộ ẩn thỏa hai phương trình cũ thì cũng thỏa phương trình tổng. Ngược lại, giữ phương trình thứ \(j\) và trừ bội của nó khôi phục phương trình thứ \(i\), nên không mất ràng buộc cũ.

Phải biến đổi cả cột vế phải. Nếu chỉ nhân các hệ số mà giữ nguyên \(b_i\), ta thường tạo ra một phương trình khác không tương đương.

## 8. Những thao tác dễ làm đổi bài toán

Một số thao tác có hình thức tương tự nhưng không bảo toàn nghiệm theo cách đang dùng:

- Nhân một phương trình với 0 rồi thay phương trình cũ bằng \(0=0\): có thể làm mất ràng buộc.
- Bỏ một phương trình chỉ vì trông gần giống phương trình khác: chỉ hợp lệ nếu đã chứng minh nó được suy ra từ những phương trình còn lại.
- Đổi chỗ hai cột hệ số nhưng giữ cách đọc ẩn ban đầu: làm đổi vai trò các ẩn.
- Cộng các cột tùy ý như phép biến đổi hàng: thường tương ứng với đổi biến, cần theo dõi một ánh xạ khác.
- Thay \(b\) hoặc bỏ cột cuối trong lúc xét tính nhất quán: có thể mất dấu hiệu mâu thuẫn.

Đổi chỗ các phương trình không đổi tập nghiệm vì các điều kiện vẫn đồng thời được áp đặt. Đổi chỗ các ẩn cũng có thể quản lý được, nhưng cần đổi cách đặt tên và khôi phục đúng tọa độ nghiệm; đó không phải cùng một thao tác với đổi hàng.

## 9. Một ví dụ biến đổi hoàn chỉnh

Bắt đầu từ:

\[
\left(\begin{array}{ccc|c}
1&1&1&4\\
2&-1&1&1\\
1&2&3&8
\end{array}\right).
\]

Thực hiện \(R_2\leftarrow R_2-2R_1\), \(R_3\leftarrow R_3-R_1\):

\[
\left(\begin{array}{ccc|c}
1&1&1&4\\
0&-3&-1&-7\\
0&1&2&4
\end{array}\right).
\]

Đổi chỗ hai hàng cuối:

\[
\left(\begin{array}{ccc|c}
1&1&1&4\\
0&1&2&4\\
0&-3&-1&-7
\end{array}\right).
\]

Tiếp theo \(R_3\leftarrow R_3+3R_2\):

\[
\left(\begin{array}{ccc|c}
1&1&1&4\\
0&1&2&4\\
0&0&5&5
\end{array}\right).
\]

Hệ tương đương hiện là:

\[
\begin{cases}
x+y+z=4,\\
y+2z=4,\\
5z=5.
\end{cases}
\]

Đọc từ dưới lên: \(z=1\), \(y=2\), \(x=1\). Mỗi biến được xác định duy nhất, nên hệ có đúng một nghiệm.

Nếu tiếp tục đưa hệ số đầu mỗi hàng về 1 và khử các hệ số phía trên, thu được:

\[
\left(\begin{array}{ccc|c}
1&0&0&1\\
0&1&0&2\\
0&0&1&1
\end{array}\right).
\]

Ma trận cuối thể hiện trực tiếp \(x=1,y=2,z=1\). Mỗi bước đều có thể kiểm tra bằng các phép toán trên hàng; đáp án cuối cũng cần được thay lại vào hệ gốc.

## 10. Hệ vô nghiệm: xuất hiện một mâu thuẫn

Xét:

\[
\begin{cases}
x+y=3,\\
2x+2y=7.
\end{cases}
\]

Ma trận mở rộng:

\[
\left(\begin{array}{cc|c}1&1&3\\2&2&7\end{array}\right)
\xrightarrow{R_2-2R_1}
\left(\begin{array}{cc|c}1&1&3\\0&0&1\end{array}\right).
\]

Hàng cuối yêu cầu \(0=1\), nên hệ vô nghiệm.

Cần xét toàn bộ ma trận mở rộng: hai hàng hệ số phụ thuộc không tự quyết định vô nghiệm. Chính quan hệ giữa vế phải và cùng quan hệ giữa các hàng hệ số tạo ra mâu thuẫn.

Hệ có ít nhất một nghiệm được gọi là nhất quán; hệ không có nghiệm là không nhất quán. Dấu hiệu quyết định trong một dạng bậc thang là hàng có mọi hệ số ẩn bằng 0 nhưng vế phải khác 0.

## 11. Hệ có vô hạn nghiệm: xuất hiện biến tự do

Đổi vế phải thứ hai thành 6:

\[
\begin{cases}
x+y=3,\\
2x+2y=6.
\end{cases}
\]

Khử cùng cách cho:

\[
\left(\begin{array}{cc|c}1&1&3\\0&0&0\end{array}\right).
\]

Hàng cuối là \(0=0\), không thêm điều kiện. Chỉ còn \(x+y=3\). Đặt \(y=t\in\mathbb R\), ta được:

\[
(x,y)=(3-t,t),\qquad t\in\mathbb R.
\]

Đây là mô tả đầy đủ tập nghiệm: mọi \(t\) tạo một nghiệm, và mọi nghiệm đều có thể được viết theo dạng này bằng cách lấy \(t=y\).

Một hàng bằng 0 không tự chứng minh vô hạn nghiệm. Cần hệ nhất quán và còn ít nhất một biến không bị xác định bởi các vị trí dẫn đầu. Ví dụ có ba phương trình nhưng chỉ hai ẩn, một phương trình có thể dư thừa mà hai phương trình độc lập còn lại vẫn xác định nghiệm duy nhất.

## 12. Pivot, hạng và cách phân loại tổng quát

Sau khi khử, một ma trận ở dạng bậc thang có các hàng khác không phía trên hàng không; vị trí đầu tiên khác không của mỗi hàng nằm bên phải vị trí đầu của hàng phía trên; các phần tử dưới mỗi vị trí đầu đó bằng 0. Những vị trí đầu gọi là pivot.

Trong một hệ nhất quán, các cột hệ số có pivot tương ứng với biến cơ sở; các cột hệ số còn lại tương ứng với biến tự do. Nếu mỗi cột hệ số đều có pivot thì không có biến tự do.

Hạng của \(A\), ký hiệu \(r=\operatorname{rank}(A)\), bằng số pivot của ma trận hệ số trong số học chính xác. Kết quả phân loại là:

\[
\boxed{Ax=b\text{ có nghiệm}
\iff\operatorname{rank}(A)=\operatorname{rank}([A\mid b]).}
\]

Nếu hệ có nghiệm:

- \(r=n\): nghiệm duy nhất.
- \(r<n\): có \(n-r\) biến tự do, nên có vô hạn nghiệm trên \(\mathbb R\).

Nếu \(\operatorname{rank}([A\mid b])>\operatorname{rank}(A)\), hệ vô nghiệm. Cột vế phải đã thêm một hướng độc lập so với các cột hệ số, tương đương với việc \(b\) không thuộc không gian cột của \(A\).

Vì chỉ thêm một cột, hạng ma trận mở rộng chỉ có thể bằng hạng \(A\) hoặc lớn hơn đúng 1. Không được tính một pivot nằm ở cột vế phải như một biến đã được xác định: nó biểu thị mâu thuẫn trong hệ, không phải một ẩn mới.

Trên số thực, một hệ tuyến tính không thể có đúng hai hoặc đúng ba nghiệm khác nhau. Nếu có hai nghiệm khác nhau, cấu trúc tuyến tính sẽ tạo một họ nghiệm vô hạn; phần tiếp theo giải thích điều đó qua hệ thuần nhất.

## 13. Số phương trình và số ẩn chưa đủ quyết định nghiệm

Quan hệ giữa \(m\) và \(n\) cung cấp thông tin sơ bộ, nhưng sự độc lập và tính tương thích mới quyết định tập nghiệm.

| Hình dạng hệ | Điều có thể kết luận |
|---|---|
| \(m<n\) | Nếu có nghiệm thì không thể duy nhất; vẫn có thể vô nghiệm |
| \(m=n\) | Có thể vô nghiệm, duy nhất hoặc vô hạn nghiệm |
| \(m>n\) | Cũng có thể vô nghiệm, duy nhất hoặc vô hạn nghiệm |

Nếu \(m<n\), ta có \(r\le m<n\), nên hệ nhất quán luôn có biến tự do. Nhưng ít phương trình không bảo đảm nhất quán: ngay một hàng \(0=1\) đã làm toàn hệ vô nghiệm.

Nếu \(m>n\), một số phương trình có thể dư thừa. Ví dụ:

\[
x=1,\qquad y=2,\qquad x+y=3
\]

là ba phương trình theo hai ẩn nhưng có nghiệm duy nhất. Thay phương trình cuối bằng \(x+y=4\) tạo một hệ vô nghiệm.

Nếu các phương trình chỉ là các bội của \(x+y=3\), dù có rất nhiều hàng, tập nghiệm vẫn là một đường thẳng. Số hàng trong bảng không đồng nhất với số điều kiện độc lập.

## 14. Hệ thuần nhất và cấu trúc toàn bộ tập nghiệm

Hệ thuần nhất có vế phải bằng vectơ không:

\[
Ax=0.
\]

Nó luôn có nghiệm \(x=0\). Tập nghiệm gọi là không gian không của \(A\):

\[
\operatorname{Null}(A)=\{v:Av=0\}.
\]

Đây là một không gian con vì:

\[
Au=0,\;Av=0
\Rightarrow A(\alpha u+\beta v)=0.
\]

Nếu hệ \(Ax=b\) có một nghiệm cụ thể \(x_p\), mọi nghiệm của hệ có dạng:

\[
\boxed{x=x_p+v,\qquad v\in\operatorname{Null}(A).}
\]

Chứng minh cả hai chiều:

- Nếu \(Av=0\), thì \(A(x_p+v)=b+0=b\).
- Nếu \(Ax=b\), thì \(A(x-x_p)=b-b=0\), nên \(x-x_p\in\operatorname{Null}(A)\).

Với hệ \(x+y=3\), có thể chọn nghiệm riêng \((3,0)\). Hệ thuần nhất tương ứng là \(x+y=0\), có nghiệm \(t(-1,1)\). Do đó:

\[
(x,y)=(3,0)+t(-1,1).
\]

Nếu hệ không thuần nhất có \(b\ne0\), tập nghiệm nhất quán là một bản tịnh tiến của không gian con, gọi là một tập affine; nó không chứa vectơ không nên không phải không gian con. Tổng hai nghiệm của \(Ax=b\) cho vế trái bằng \(2b\), vì vậy không được tùy ý cộng nghiệm rồi coi tổng vẫn là nghiệm của hệ cũ.

Khi \(\operatorname{Null}(A)\) chứa một vectơ khác không, tham số thực trên hướng đó tạo vô hạn nghiệm. Khi nó chỉ chứa vectơ không, nghiệm của hệ nhất quán là duy nhất.

## 15. Một chứng cứ ngắn cho tính vô nghiệm

Đôi khi không cần giải toàn bộ hệ để chứng minh vô nghiệm. Nếu tìm được các hệ số kết hợp phương trình sao cho mọi hệ số ẩn triệt tiêu nhưng vế phải không triệt tiêu, ta đã có mâu thuẫn.

Dạng ma trận của chứng cứ này là một vectơ \(w\in\mathbb R^m\) thỏa:

\[
w^{\mathsf T}A=0,
\qquad
w^{\mathsf T}b\ne0.
\]

Nếu giả sử \(Ax=b\), nhân bên trái với \(w^{\mathsf T}\) sẽ cho:

\[
0=w^{\mathsf T}Ax=w^{\mathsf T}b\ne0,
\]

không thể xảy ra.

Với hệ \(x+y=3\), \(2x+2y=7\), lấy \(w=(-2,1)\). Tổ hợp “phương trình hai trừ hai lần phương trình một” cho hệ số ẩn bằng 0 và vế phải \(7-2\cdot3=1\).

Chứng cứ \(w\) có thể được kiểm tra bằng các phép nhân và cộng, không cần lặp lại toàn bộ quá trình tìm ra nó. Đây là một cách nhìn phù hợp với khoa học máy tính: một kết luận có thể đi kèm bằng chứng ngắn, dễ xác minh.

## 16. Lập hệ từ một mô hình đơn giản

Giả sử cần thực hiện hai loại công việc, với số lượng \(x\) và \(y\). Một công việc loại thứ nhất dùng 2 đơn vị nguồn lực A và 1 đơn vị nguồn lực B; một công việc loại thứ hai dùng 1 đơn vị A và 3 đơn vị B.

Nếu yêu cầu dùng đúng 8 đơn vị A và đúng 9 đơn vị B, ta có:

\[
\begin{cases}
2x+y=8,\\
x+3y=9.
\end{cases}
\]

Ma trận mở rộng là:

\[
\left(\begin{array}{cc|c}2&1&8\\1&3&9\end{array}\right).
\]

Nghiệm \((x,y)=(3,2)\) thỏa cả hai tổng nguồn lực. Các cột tương ứng với hai loại công việc, các hàng tương ứng với hai nguồn lực; chỉ số hàng và cột mang hai vai trò khác nhau.

Trước khi dùng kết quả, cần kiểm tra giả thiết:

- Nếu 8 và 9 chỉ là giới hạn tối đa, mô hình phù hợp là bất phương trình, không phải bắt buộc hai đẳng thức.
- Nếu số công việc phải là số nguyên không âm, điều kiện đó phải được áp dụng thêm sau khi giải trên số thực hoặc được đưa vào bài toán ràng buộc ngay từ đầu.
- Hệ số và vế phải trên mỗi hàng phải dùng cùng đơn vị.
- Các mức tiêu thụ cần thực sự cộng tuyến tính; nếu có phí cố định, tương tác hoặc thay đổi theo quy mô, hệ hiện tại có thể không còn mô tả đúng.

Một nghiệm đại số không tự bảo đảm tính khả thi ứng dụng. Ví dụ, nếu đổi tổng B thành 10, nghiệm thực là \((2{,}8,2{,}4)\), không dùng được khi công việc không thể chia nhỏ.

## 17. Java: dựng ma trận mở rộng và kiểm tra nghiệm

Ví dụ sau tách rõ ma trận hệ số, vế phải và một vectơ nghiệm dự kiến. Nó dựng bảng mở rộng và tính phần dư \(Ax-b\):

```java
import java.util.Arrays;

public class LinearSystemRepresentation {
    static int columns(double[][] matrix) {
        if (matrix == null || matrix.length == 0
                || matrix[0] == null || matrix[0].length == 0) {
            throw new IllegalArgumentException(
                "Coefficient matrix must be nonempty"
            );
        }
        int n = matrix[0].length;
        for (double[] row : matrix) {
            if (row == null || row.length != n) {
                throw new IllegalArgumentException(
                    "Coefficient matrix must be rectangular"
                );
            }
        }
        return n;
    }

    static double[][] augmented(double[][] a, double[] b) {
        int n = columns(a);
        if (b == null || b.length != a.length) {
            throw new IllegalArgumentException(
                "Right-hand side needs one value per equation"
            );
        }
        double[][] result = new double[a.length][n + 1];
        for (int i = 0; i < a.length; i++) {
            System.arraycopy(a[i], 0, result[i], 0, n);
            result[i][n] = b[i];
        }
        return result;
    }

    static double[] residual(double[][] a, double[] x, double[] b) {
        int n = columns(a);
        if (x == null || x.length != n
                || b == null || b.length != a.length) {
            throw new IllegalArgumentException(
                "Dimensions of A, x and b must match"
            );
        }
        double[] result = new double[a.length];
        for (int i = 0; i < a.length; i++) {
            double sum = 0.0;
            for (int j = 0; j < n; j++) {
                sum += a[i][j] * x[j];
            }
            result[i] = sum - b[i];
        }
        return result;
    }

    public static void main(String[] args) {
        double[][] a = {
            {1.0, 1.0, 1.0},
            {2.0, -1.0, 1.0},
            {1.0, 2.0, 3.0}
        };
        double[] b = {4.0, 1.0, 8.0};
        double[] candidate = {1.0, 2.0, 1.0};

        System.out.println(Arrays.deepToString(augmented(a, b)));
        // [[1.0, 1.0, 1.0, 4.0],
        //  [2.0, -1.0, 1.0, 1.0],
        //  [1.0, 2.0, 3.0, 8.0]]

        System.out.println(Arrays.toString(residual(a, candidate, b)));
        // [0.0, 0.0, 0.0]
    }
}
```

Hàm dựng bảng tạo các hàng mới và sao chép hệ số, nên thay đổi ma trận kết quả về sau không làm đổi trực tiếp các hàng trong \(A\) ban đầu. Điều này hữu ích nếu thuật toán khử sẽ cập nhật bảng tại chỗ nhưng vẫn cần hệ gốc để kiểm tra nghiệm.

Mã tập trung vào biểu diễn và xác minh, chưa phải bộ giải hệ tổng quát. Việc kiểm tra dữ liệu số không hữu hạn, chọn pivot, phân loại nghiệm và xử lý sai số cần được quy định thêm trong một bộ giải thực tế.

## 18. Phần dư nhỏ nói lên điều gì?

Với nghiệm dự kiến \(\widehat x\), phần dư là:

\[
r=A\widehat x-b.
\]

Trong số học chính xác, \(r=0\) khi và chỉ khi \(\widehat x\) là một nghiệm. Với dấu phẩy động, thường cần đánh giá \(\|r\|\) theo một chuẩn và một thang đo phù hợp.

Một ngưỡng tuyệt đối cố định có thể không phù hợp đồng thời cho dữ liệu rất lớn và rất nhỏ. Một thước đo tương đối thường xét phần dư so với các độ lớn của \(A\), \(\widehat x\) và \(b\), chẳng hạn tỉ số:

\[
\frac{\|A\widehat x-b\|}
{\|A\|\,\|\widehat x\|+\|b\|},
\]

khi mẫu số khác 0 và chuẩn ma trận, chuẩn vectơ được chọn tương thích. Đây là một tiêu chí về mức thỏa phương trình; cần xử lý riêng trường hợp mẫu số bằng 0.

Phần dư nhỏ không luôn có nghĩa nghiệm gần nghiệm đúng. Nếu \(A\) biến một số hướng khác không thành những đầu ra rất nhỏ, một thay đổi lớn trong ẩn có thể chỉ gây phần dư nhỏ. Tính điều kiện của hệ kiểm soát mối liên hệ này.

Khi khử bằng số thực máy, một giá trị rất nhỏ có thể là số 0 chính xác bị nhiễu bởi làm tròn hoặc là một hệ số thật sự khác 0. Quyết định hạng số và pivot cần một chính sách có xét thang đo; không nên dùng so sánh `== 0.0` như một giải pháp tổng quát cho mọi dữ liệu đo gần đúng.

Nếu cần chứng minh chính xác với hệ số nguyên hoặc hữu tỉ, có thể dùng số học chính xác phù hợp. Đổi lại, kích thước các số trung gian và chi phí tính toán cũng phải được xét.

## 19. Chi phí biểu diễn, xác minh và giải

Với \(A\) đặc có \(m\) hàng, \(n\) cột:

- Lưu \(A\) cần \(mn\) giá trị, lưu \(b\) cần \(m\) giá trị.
- Lưu ma trận mở rộng cần \(m(n+1)\) giá trị.
- Dựng bản sao mở rộng có thời gian \(\Theta(mn)\) khi \(m,n\ge1\).
- Kiểm tra một vectơ nghiệm bằng phép tính phần dư cũng có thời gian \(\Theta(mn)\) theo mô hình mỗi phép toán số là hằng số.

Tìm nghiệm là một bài toán khác với kiểm tra nghiệm đã có. Khử Gauss trên một hệ vuông đặc kích thước \(n\) dùng số phép toán số học ở mức \(O(n^3)\) theo cách thông thường, trong khi thay một nghiệm vào hệ chỉ cần mức \(O(n^2)\).

Với dữ liệu thưa, không nên mặc nhiên dựng một bảng đặc lớn nếu phần lớn hệ số bằng 0. Biểu diễn và thuật toán cần khai thác cấu trúc, đồng thời chú ý các hệ số khác không mới có thể xuất hiện trong quá trình khử.

Một cách lưu khác có thể giữ \(A\) và \(b\) riêng thay vì ghép vật lý. Miễn mọi phép biến đổi hàng được áp dụng nhất quán cho cả hai phần, cấu trúc toán học vẫn là cùng một ma trận mở rộng về mặt khái niệm.

## 20. Nhiều vế phải và miền số khác

Nếu cùng ma trận hệ số \(A\) đi với nhiều vế phải \(b^{(1)},\ldots,b^{(s)}\), có thể đặt:

\[
B=\begin{pmatrix}|&&|\\b^{(1)}&\cdots&b^{(s)}\\|&&|\end{pmatrix}
\]

và xét:

\[
AX=B.
\]

Mỗi cột của \(X\) là nghiệm tương ứng với một cột của \(B\). Bảng \([A\mid B]\) cho phép áp dụng cùng các phép biến đổi hàng lên nhiều vế phải. Nó không biến các cột vế phải thành những ẩn mới; từng cột vẫn mô tả một bài toán có cùng hệ số.

Miền số cũng là một phần của bài toán. Trên \(\mathbb R\), một biến tự do cho vô hạn giá trị. Trên trường \(\mathbb F_2\), hệ số và ẩn chỉ là 0 hoặc 1, phép cộng là XOR; một hệ nhất quán có \(n-r\) biến tự do có \(2^{n-r}\) nghiệm.

Ví dụ phương trình \(x+x=0\) trên số thực buộc \(x=0\), nhưng trên \(\mathbb F_2\), cả 0 và 1 đều thỏa vì \(1+1=0\). Không được đổi quy tắc số học trong khi giữ nguyên cách diễn giải kết luận từ một miền khác.

## 21. Quy trình làm việc và các lỗi cần tránh

Một quy trình phân tích hệ có thể gồm:

1. Định nghĩa ẩn, miền giá trị, đơn vị và những ràng buộc ứng dụng.
2. Đưa từng phương trình về dạng tuyến tính theo cùng thứ tự ẩn.
3. Lập \(A\), \(b\), rồi \([A\mid b]\); giữ các hệ số 0 đúng vị trí.
4. Biến đổi hàng trên cả hệ số và vế phải bằng các phép tương đương.
5. Kiểm tra hàng mâu thuẫn trước khi tìm nghiệm hoặc tham số.
6. Nếu nhất quán, xác định biến cơ sở, biến tự do và mô tả toàn bộ tập nghiệm.
7. Thay nghiệm hoặc công thức nghiệm vào hệ gốc, sau đó kiểm tra ràng buộc thực tế.

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Số phương trình bằng số ẩn thì chắc có nghiệm duy nhất | Cần hệ nhất quán và hạng bằng số ẩn |
| Có hàng toàn 0 thì hệ vô nghiệm | Hàng \(0=0\) là dư thừa; hàng \(0=c\ne0\) mới mâu thuẫn |
| Có nhiều phương trình hơn ẩn thì chắc vô nghiệm | Các phương trình có thể tương thích hoặc dư thừa |
| Cột vế phải là một ẩn mới | Nó lưu dữ kiện đã biết, khác các cột hệ số |
| Có thể khử chỉ ở phần hệ số | Mọi phép biến đổi phương trình phải tác động cả vế phải |
| Tìm một nghiệm là đã mô tả đủ tập nghiệm | Cần chứng minh duy nhất hoặc tìm các tham số còn lại |
| Phần dư nhỏ luôn bảo đảm nghiệm chính xác về giá trị | Còn phụ thuộc sai số số học và tính điều kiện của hệ |

Những kiểm tra này có các vai trò khác nhau: đúng biểu diễn, đúng phép suy luận, đúng nghiệm và đúng mô hình. Một bước đúng không tự thay thế những bước còn lại.

## 22. Bài tập tự kiểm tra

### Bài 1: lập ma trận mở rộng

Theo thứ tự ẩn \((x,y,z)\), hãy lập ma trận mở rộng cho:

\[
\begin{cases}
3z-2x=5,\\
y+x=4.
\end{cases}
\]

**Gợi ý lời giải:**

\[
\left(\begin{array}{ccc|c}
-2&0&3&5\\
1&1&0&4
\end{array}\right).
\]

Các hệ số 0 giữ đúng vị trí của ẩn vắng mặt.

### Bài 2: kiểm tra nghiệm

Với hệ xuyên suốt, kiểm tra \((x,y,z)=(1,2,1)\) bằng cách tính \(Ax-b\).

**Gợi ý lời giải:** Ba vế trái lần lượt bằng 4, 1 và 8, nên phần dư là \((0,0,0)^{\mathsf T}\).

### Bài 3: đọc hàng mâu thuẫn

Một dạng tương đương của hệ chứa hàng \((0,0,0\mid-2)\). Có thể kết luận gì?

**Gợi ý lời giải:** Hệ vô nghiệm vì yêu cầu \(0=-2\). Không cần tiếp tục tìm các giá trị ẩn từ những hàng khác.

### Bài 4: tham số hóa nghiệm

Giải hệ \(x+y=3\), \(2x+2y=6\) và mô tả mọi nghiệm.

**Gợi ý lời giải:** Phương trình thứ hai dư thừa. Đặt \(y=t\), được \((x,y)=(3-t,t)\), \(t\in\mathbb R\).

### Bài 5: phân loại bằng hạng

Một hệ có 5 ẩn, \(\operatorname{rank}(A)=3\), \(\operatorname{rank}([A\mid b])=3\). Hệ có nghiệm không, có duy nhất không và có bao nhiêu biến tự do?

**Gợi ý lời giải:** Hệ nhất quán, có \(5-3=2\) biến tự do nên có vô hạn nghiệm trên \(\mathbb R\). Nếu hạng ma trận mở rộng là 4 thay vì 3, hệ sẽ vô nghiệm.

### Bài 6: nghiệm riêng và hệ thuần nhất

Giả sử \(Ax_p=b\), \(Av=0\). Chứng minh \(x_p+2v\) là một nghiệm của \(Ax=b\).

**Gợi ý lời giải:** Dùng tính tuyến tính: \(A(x_p+2v)=Ax_p+2Av=b\). Mọi bội thực của \(v\) đều có thể được dùng theo cùng lập luận.

### Bài 7: thao tác không bảo toàn hệ

Vì sao nhân một hàng với 0 rồi thay hàng cũ không phải phép biến đổi tương đương tổng quát?

**Gợi ý lời giải:** Phương trình cũ có thể chứa ràng buộc thật, còn phương trình \(0=0\) luôn đúng. Ví dụ \(x=1\) bị thay bằng \(0=0\) sẽ làm mọi giá trị \(x\) trở thành nghiệm. Thao tác không có phép đảo khôi phục thông tin.

### Bài 8: chứng cứ vô nghiệm

Với \(A=\begin{pmatrix}1&1\\2&2\end{pmatrix}\), \(b=(3,7)^{\mathsf T}\), kiểm tra vectơ \(w=(-2,1)\) chứng minh hệ vô nghiệm.

**Gợi ý lời giải:** \(w^{\mathsf T}A=(0,0)\), nhưng \(w^{\mathsf T}b=1\). Nếu có nghiệm thì nhân hai vế của \(Ax=b\) với \(w^{\mathsf T}\) sẽ tạo mâu thuẫn \(0=1\).

## 23. Những điểm cần ghi nhớ

Hệ phương trình tuyến tính có thể được đọc theo các phương trình, dạng \(Ax=b\) hoặc ma trận mở rộng \([A\mid b]\). Cột và hàng phải có thứ tự nhất quán, các hệ số 0 phải được giữ, và cột vế phải không phải một ẩn mới.

Các phép biến đổi hàng sơ cấp giữ tập nghiệm vì có thể đảo được. Một hàng \(0=c\ne0\) chứng minh vô nghiệm; nếu hệ nhất quán, số pivot và số biến tự do quyết định nghiệm duy nhất hay họ nghiệm có tham số.

Điều kiện hạng \(\operatorname{rank}(A)=\operatorname{rank}([A\mid b])\) đặc trưng tính có nghiệm. Khi có một nghiệm riêng, toàn bộ tập nghiệm bằng nghiệm riêng cộng không gian nghiệm của hệ thuần nhất. Việc kiểm tra lời giải cần quay về hệ gốc, rồi đối chiếu thêm miền giá trị và ý nghĩa của mô hình.
