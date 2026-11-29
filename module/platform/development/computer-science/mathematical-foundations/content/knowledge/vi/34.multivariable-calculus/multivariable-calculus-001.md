# Hàm nhiều biến và không gian đầu vào

Một đầu ra có thể phụ thuộc đồng thời vào nhiều đại lượng: nhiệt độ phụ thuộc vị trí và thời gian, chi phí phụ thuộc nhiều tham số cấu hình, còn hàm mất mát phụ thuộc một vectơ hệ số. Hàm nhiều biến mô tả những quan hệ đó bằng một ánh xạ từ một tập các bộ đầu vào sang tập đầu ra.

Trước khi tính giới hạn hay đạo hàm, cần xác định đối tượng đang được thay đổi, miền nào hợp lệ và những đầu vào nào được xem là gần nhau. Bài học xây dựng ngôn ngữ này và nối cách viết toán học với cách mô hình hóa dữ liệu, ràng buộc và chương trình.

## 1. Định nghĩa hàm nhiều biến

Một hàm thực của \(n\) biến có dạng:

\[
f:D\subseteq\mathbb R^n\longrightarrow\mathbb R.
\]

Một đầu vào là một bộ có thứ tự:

\[
x=(x_1,\ldots,x_n)\in D,
\]

và \(f(x)\) là một số thực. Có thể viết \(f(x_1,\ldots,x_n)\) để hiện từng tọa độ, hoặc \(f(x)\) để nhấn mạnh cả bộ là một vectơ đầu vào.

Ví dụ:

\[
f(x,y)=x^2+2y^2.
\]

Ta có \(f(1,2)=9\). Đầu vào gồm hai số, đầu ra chỉ một số. Hàm không nhận “một lúc nhiều lựa chọn đầu vào”; mỗi lần đánh giá vẫn nhận đúng một điểm trong miền và trả một giá trị duy nhất.

Thứ tự tọa độ là một phần của định nghĩa. Với ví dụ trên, \(f(2,1)=6\), khác \(f(1,2)=9\). Đổi chỗ các đối số có thể đổi kết quả và ý nghĩa.

## 2. Số biến đầu vào khác số thành phần đầu ra

Cần phân biệt hàm vô hướng và hàm giá trị vectơ:

\[
f:D\subseteq\mathbb R^n\to\mathbb R,
\]

\[
F:D\subseteq\mathbb R^n\to\mathbb R^m.
\]

Một hàm giá trị vectơ có thể được viết theo các hàm thành phần:

\[
F(x)=\begin{pmatrix}f_1(x)\\\vdots\\f_m(x)\end{pmatrix}.
\]

Ví dụ:

\[
F(x,y)=\begin{pmatrix}x+y\\x-y\\xy\end{pmatrix}
\]

có hai chiều đầu vào và ba chiều đầu ra. Nó vẫn là một ánh xạ duy nhất; mỗi thành phần mô tả một đại lượng đầu ra.

| Cách viết | Chiều đầu vào | Chiều đầu ra |
|---|---:|---:|
| \(f(t)=t^2\) | 1 | 1 |
| \(f(x,y)=x^2+2y^2\) | 2 | 1 |
| \(r(t)=(\cos t,\sin t)\) | 1 | 2 |
| \(F(x,y)=(x+y,x-y,xy)\) | 2 | 3 |

Một đường cong tham số trong mặt phẳng có thể chỉ dùng một biến đầu vào dù có hai tọa độ đầu ra. Ngược lại, một hàm nhiều biến có thể chỉ trả một số. Không nên đếm số tọa độ xuất hiện trong toàn biểu thức để suy ra số biến độc lập.

## 3. Miền xác định, đối miền và tập giá trị

Trong \(f:D\to Y\):

- \(D\) là miền xác định: mọi đầu vào được cho phép.
- \(Y\) là đối miền đã khai báo cho đầu ra.
- \(f(D)=\{f(x):x\in D\}\) là tập giá trị thực sự đạt được.

Với \(f(x,y)=x^2+2y^2\) trên \(\mathbb R^2\), có thể chọn đối miền \(\mathbb R\), nhưng tập giá trị là \([0,\infty)\). Mọi đầu ra đều không âm và mọi số không âm đều đạt được, chẳng hạn tại \((\sqrt c,0)\) với đầu ra \(c\ge0\).

Công thức không phải toàn bộ hàm. Cùng biểu thức \(x^2+2y^2\) nhưng giới hạn miền vào \([-1,1]^2\) tạo một hàm với miền khác và tập giá trị chỉ là \([0,3]\).

Trong ứng dụng, miền có thể hẹp hơn miền tự nhiên của biểu thức vì các giới hạn vật lý, quy tắc dữ liệu hoặc ràng buộc khả thi. Cần ghi rõ cả hai thay vì mặc nhiên cho mọi bộ số thực đều hợp lệ.

## 4. Tìm miền tự nhiên của biểu thức

Miền thực tự nhiên được xác định bằng cách đồng thời thỏa mọi điều kiện của các phép toán.

### Phân thức

\[
f(x,y)=\frac1{xy}
\]

cần \(xy\ne0\), tương đương \(x\ne0\) và \(y\ne0\). Hai trục tọa độ bị loại khỏi miền.

### Căn bậc hai

\[
g(x,y)=\sqrt{1-x^2-y^2}
\]

cần \(x^2+y^2\le1\). Miền là đĩa đơn vị gồm cả biên, không chỉ đường tròn.

### Logarit kết hợp mẫu

\[
h(x,y)=\frac{\ln(9-x^2-y^2)}{y-x}
\]

cần:

\[
x^2+y^2<9,
\qquad y\ne x.
\]

Miền là phần trong đĩa bán kính 3, bỏ đường thẳng \(y=x\). Điều kiện logarit là đối số dương nghiêm ngặt; không được thay \(<9\) bằng \(\le9\).

Các điều kiện phải được lấy giao: một điểm thỏa điều kiện mẫu nhưng vi phạm điều kiện logarit vẫn không hợp lệ. Hình dạng miền thường không phải một hình chữ nhật mà các biến được chọn hoàn toàn độc lập trong các khoảng riêng.

## 5. Tích Descartes và miền có ràng buộc ghép

Nếu mỗi tọa độ được chọn độc lập từ một tập riêng, miền có dạng tích Descartes:

\[
D=D_1\times\cdots\times D_n.
\]

Ví dụ \([0,1]\times[0,2]\) là hình chữ nhật: mọi cặp trong các khoảng đều hợp lệ.

Ngược lại, miền \(x^2+y^2\le1\) có ràng buộc ghép. Khi \(x\) đã chọn, các giá trị \(y\) phải thỏa:

\[
-\sqrt{1-x^2}\le y\le\sqrt{1-x^2}.
\]

Không thể mô tả miền đó chỉ bằng \(-1\le x,y\le1\), vì điều kiện này còn cho phép những điểm như \((1,1)\) nằm ngoài đĩa.

Trong mô hình phân bổ nguồn lực, có thể gặp:

\[
D=\{(x,y):x\ge0,\ y\ge0,\ x+y\le B\}.
\]

Hai lượng không âm dùng chung ngân sách \(B>0\). Tăng một tọa độ có thể làm giảm phần tự do còn lại của tọa độ kia. Miền đầu vào biểu diễn sự tương tác này trước cả khi xét công thức đầu ra.

## 6. Điểm đầu vào và khái niệm khoảng cách

Để nói hai đầu vào gần nhau, chọn một khoảng cách trên không gian đầu vào. Trên \(\mathbb R^n\), lựa chọn thường dùng là Euclid:

\[
d(x,y)=\|x-y\|_2
=\sqrt{\sum_{i=1}^n(x_i-y_i)^2}.
\]

Với \(x=(1,2)\), \(y=(4,6)\), khoảng cách bằng 5. Hiệu \(y-x=(3,4)\) là vectơ thay đổi đầu vào.

Một đầu vào gần \(a\) theo Euclid nghĩa là tổng hợp tất cả các thay đổi tọa độ nhỏ, không chỉ một tọa độ. Từ \(\|x-a\|_2<\delta\), suy ra từng \(|x_i-a_i|<\delta\).

Nếu mọi tọa độ đều thỏa \(|x_i-a_i|<\delta/\sqrt n\), thì \(\|x-a\|_2<\delta\). Các quan hệ này giúp chuyển giữa một lân cận tròn và các cận theo từng tọa độ.

Cũng có thể dùng chuẩn \(L_1\) hoặc \(L_\infty\). Trong số chiều hữu hạn cố định, chúng tạo cùng khái niệm tiến gần về mặt giới hạn, nhưng các giá trị khoảng cách, ngưỡng và thứ tự gần–xa có thể khác nhau.

## 7. Lân cận, điểm trong và biên của miền

Quả cầu mở tâm \(a\), bán kính \(r>0\) là:

\[
B_r(a)=\{x\in\mathbb R^n:\|x-a\|_2<r\}.
\]

Một điểm \(a\) là điểm trong của \(D\) nếu có \(r>0\) sao cho \(B_r(a)\subseteq D\). Ở điểm trong, mọi thay đổi đủ nhỏ theo mọi hướng đều còn hợp lệ.

Một điểm nằm trên biên của \(D\) nếu mọi quả cầu quanh nó đều gặp cả \(D\) và phần bù \(\mathbb R^n\setminus D\). Điểm biên có thể thuộc hoặc không thuộc \(D\).

Ví dụ với đĩa đóng \(D=\{x^2+y^2\le1\}\):

- Những điểm có \(x^2+y^2<1\) là điểm trong.
- Đường tròn \(x^2+y^2=1\) là biên và thuộc miền.
- Điểm \((2,0)\) nằm ngoài miền và không phải điểm biên.

Với đĩa mở \(x^2+y^2<1\), cùng đường tròn là biên nhưng không thuộc miền.

Sự phân biệt này sẽ quyết định những hướng tiến và biến thiên nào được phép khi xét giới hạn hoặc tối ưu. Một công thức đạo hàm trên miền mở không tự áp dụng nguyên dạng tại một điểm biên của miền khả thi.

## 8. Tập mở, tập đóng và tính bị chặn

Một tập mở nếu mọi điểm của nó là điểm trong. Một tập đóng nếu nó chứa mọi điểm biên của mình, tương đương phần bù của nó là tập mở trong \(\mathbb R^n\).

Một tập bị chặn nếu nằm trọn trong một quả cầu có bán kính hữu hạn. Tính đóng và tính bị chặn là hai điều kiện độc lập:

| Miền trong \(\mathbb R^2\) | Mở | Đóng | Bị chặn |
|---|---|---|---|
| \(x^2+y^2<1\) | Có | Không | Có |
| \(x^2+y^2\le1\) | Không | Có | Có |
| Toàn bộ \(\mathbb R^2\) | Có | Có | Không |
| \(y=0\) | Không | Có | Không |

Một tập có thể vừa mở vừa đóng, như toàn bộ không gian hoặc tập rỗng. Các thuật ngữ được hiểu tương đối với không gian bao quanh đã nêu; cùng một tập có thể có cách phân loại khác khi đổi không gian bao quanh.

Trong \(\mathbb R^n\), tập đóng và bị chặn là compact. Một hệ quả về sau là hàm liên tục trên một miền compact không rỗng đạt giá trị nhỏ nhất và lớn nhất. Vì vậy việc hiểu hình dạng miền góp phần xác định những bảo đảm tồn tại của bài toán tối ưu.

Không chỉ nhìn hình vẽ rồi coi mọi miền hữu hạn đều chứa biên; các bất đẳng thức nghiêm hoặc không nghiêm cần được giữ chính xác.

## 9. Đồ thị của hàm nhiều biến

Đồ thị hàm vô hướng \(f:D\subseteq\mathbb R^n\to\mathbb R\) là:

\[
\operatorname{Graph}(f)=\{(x,f(x)):x\in D\}
\subseteq\mathbb R^{n+1}.
\]

Với hai biến đầu vào, có thể vẽ mặt trong không gian ba chiều:

\[
z=f(x,y).
\]

Ví dụ \(z=x^2+2y^2\) là một mặt dạng bát, đi lên theo cả hai trục với mức co giãn khác nhau. Miền đầu vào nằm trong mặt phẳng \(xy\), còn trục \(z\) chứa giá trị đầu ra.

Một mặt bất kỳ chưa chắc là đồ thị của một hàm \(z=f(x,y)\). Mặt cầu \(x^2+y^2+z^2=1\) có hai giá trị \(z\) tại nhiều cặp \((x,y)\), nên không phải đồ thị một hàm đơn trị trên cả đĩa. Nó có thể được tách thành hai đồ thị nửa trên và nửa dưới.

Với ba biến đầu vào và một đầu ra, đồ thị nằm trong \(\mathbb R^4\), không thể hiện đầy đủ bằng một mặt ba chiều thông thường. Cần dùng lát cắt, tập mức hoặc các cách biểu diễn từng phần.

Khó vẽ toàn bộ không làm hàm thiếu ý nghĩa. Định nghĩa ánh xạ và các phép tính vẫn áp dụng trong số chiều cao.

## 10. Tập mức và đường đồng mức

Với một số \(c\), tập mức là:

\[
L_c=\{x\in D:f(x)=c\}.
\]

Tập mức nằm trong không gian đầu vào. Nó gồm những đầu vào tạo cùng một giá trị đầu ra, không phải đồ thị của toàn bộ hàm.

Với \(f(x,y)=x^2+2y^2\):

\[
L_c=\{(x,y):x^2+2y^2=c\}.
\]

Nếu \(c<0\), tập mức rỗng; nếu \(c=0\), chỉ có điểm \((0,0)\); nếu \(c>0\), đó là một ellipse. Vì vậy tập mức không phải lúc nào cũng là một đường trơn.

Một ví dụ khác là \(f(x,y)=xy\). Tập mức 0 là hợp hai trục, cắt nhau tại gốc. Với nhiều biến hơn, tập mức có thể là mặt, tập nhiều thành phần hoặc những hình dạng suy biến.

Bản đồ đồng mức dùng một số giá trị \(c\) để giúp nhìn hình học của hàm hai biến. Nó không lưu mọi chi tiết của hàm nếu chỉ vẽ hữu hạn mức, nhưng có thể làm rõ các miền giá trị và quan hệ giữa những đầu vào có cùng đầu ra.

## 11. Lát cắt: giữ một số đầu vào cố định

Với hàm hai biến, có thể giữ \(y=y_0\) rồi xét hàm một biến:

\[
g(x)=f(x,y_0).
\]

Miền của \(g\) là những \(x\) sao cho \((x,y_0)\in D\), không tự động là toàn \(\mathbb R\). Tương tự có thể giữ \(x=x_0\) và thay đổi \(y\).

Với \(f(x,y)=x^2+2y^2\):

\[
f(x,1)=x^2+2,
\qquad
f(1,y)=1+2y^2.
\]

Hai lát cắt cho hai parabol. Chúng cho thấy mức thay đổi theo từng trục khi đầu vào kia cố định, nhưng không phải là hai hàm mới độc lập với \(f\); chúng là những hạn chế của cùng một hàm trên các đường cụ thể.

Với \(g(x,y)=\sqrt{1-x^2-y^2}\), lát cắt \(y=1/2\) chỉ được xác định khi \(|x|\le\sqrt3/2\). Giữ một giá trị không hợp lệ như \(y=2\) làm lát cắt có miền rỗng.

Lát cắt hữu ích để trực quan hóa, nhưng chỉ giữ một số cách đầu vào thay đổi. Những tương tác đồng thời giữa các biến có thể không hiện ra khi chỉ quan sát theo các trục.

## 12. Đường đi trong không gian đầu vào

Một đường tham số trong miền là ánh xạ:

\[
\gamma:I\to D,\qquad
\gamma(t)=(x_1(t),\ldots,x_n(t)).
\]

Khi di chuyển theo đường đó, đầu ra trở thành hàm một biến:

\[
h(t)=f(\gamma(t)).
\]

Với \(f(x,y)=x^2+2y^2\) và đường tròn \(\gamma(t)=(\cos t,\sin t)\):

\[
f(\gamma(t))=\cos^2t+2\sin^2t=1+\sin^2t.
\]

Đầu ra thay đổi dù các đầu vào luôn cách gốc một khoảng bằng 1. Nếu thay đường đi bằng:

\[
\eta(t)=\left(\cos t,\frac{\sin t}{\sqrt2}\right),
\]

ta có \(f(\eta(t))=1\), vì đường này nằm trên cùng một tập mức.

Một đường thẳng qua \(a\) có thể viết \(\gamma(t)=a+tv\). Tuy nhiên chỉ những giá trị \(t\) giữ \(a+tv\in D\) mới hợp lệ. Tại biên của miền ràng buộc, một hướng có thể cho phép tiến vào miền ở một phía nhưng đi ra ngoài miền ở phía còn lại.

Khái niệm đường đi chuẩn bị cho giới hạn theo nhiều hướng, đạo hàm theo hướng và quy tắc dây chuyền nhiều biến. Trước khi dùng các phép tính đó, cần biết đường đầu vào có thực sự nằm trong miền của hàm không.

## 13. Kiểm tra theo vài đường không mô tả hết lân cận

Trong không gian nhiều chiều, có nhiều cách tiến tới một điểm hơn chỉ trái và phải. Hai trục hoặc một vài đường thẳng không đại diện cho toàn bộ các điểm gần đó.

Ví dụ đặt:

\[
f(x,y)=\begin{cases}
\dfrac{x^2y}{x^4+y^2},&(x,y)\ne(0,0),\\
0,&(x,y)=(0,0).
\end{cases}
\]

Trên hai trục, hàm luôn bằng 0. Trên mọi đường thẳng \(y=mx\) với \(m\ne0\):

\[
f(x,mx)=\frac{mx}{x^2+m^2}\to0
\qquad(x\to0).
\]

Đường \(y=0\) và đường thẳng đứng \(x=0\) cũng cho giá trị 0. Nhưng theo đường cong \(y=x^2\), \(x\ne0\):

\[
f(x,x^2)=\frac{x^4}{2x^4}=\frac12.
\]

Mọi đường thẳng qua gốc đều có cùng giới hạn 0, nhưng đường cong trên cho giới hạn khác. Hàm không liên tục tại gốc.

Ví dụ này chưa nhằm trình bày toàn bộ lý thuyết giới hạn nhiều biến; nó cho thấy vì sao phải xem đầu vào là cả một điểm trong \(\mathbb R^n\). Các phép thử trên một họ đường hạn chế có thể bỏ sót hành vi của những đầu vào hợp lệ khác.

## 14. Số tọa độ và số bậc tự do

Một miền được viết bằng \(n\) tọa độ có thể chỉ có ít hơn \(n\) bậc tự do do các phương trình ràng buộc.

Xét bộ xác suất:

\[
p=(p_1,p_2,p_3),\qquad
p_i\ge0,\quad p_1+p_2+p_3=1.
\]

Nó được lưu bằng ba số, nằm trong \(\mathbb R^3\), nhưng khi chọn \(p_1,p_2\), tọa độ thứ ba bị buộc:

\[
p_3=1-p_1-p_2.
\]

Có thể dùng hai tham số độc lập \((u,v)\) trên miền tam giác:

\[
u\ge0,\quad v\ge0,\quad u+v\le1,
\]

và viết:

\[
p=(u,v,1-u-v).
\]

Miền xác suất có số chiều nội tại bằng 2, với biên và các đỉnh, dù không gian bao quanh có chiều 3. Nó không chứa một quả cầu mở ba chiều nào. Muốn thay đổi một tọa độ mà vẫn giữ tổng bằng 1, nói chung phải điều chỉnh ít nhất một tọa độ khác.

Tương tự, các vectơ đơn vị trong \(\mathbb R^3\) thỏa \(x^2+y^2+z^2=1\) nằm trên một mặt hai chiều. Các tập mức không phải lúc nào cũng có số chiều giảm đúng 1: tại những điểm suy biến, tập có thể chỉ là một điểm hoặc có giao cắt như các ví dụ trước.

Cần phân biệt số phần tử trong bản ghi, chiều của không gian bao quanh và số biến có thể thay đổi độc lập trong miền. Sự khác nhau này ảnh hưởng cách tham số hóa và diễn giải các phép biến thiên.

## 15. Biến, tham số và dữ liệu cố định phụ thuộc câu hỏi

Trong biểu thức:

\[
f(x;\theta)=\theta_0+\theta_1x,
\]

có thể coi \(x\) là đầu vào và \(\theta\) là tham số cố định. Khi dự đoán, ta thay đổi \(x\) trong khi giữ một mô hình đã chọn.

Khi khớp mô hình vào dữ liệu \((t_i,y_i)\), các cặp dữ liệu lại được giữ cố định, còn đầu vào của hàm mục tiêu là \(\theta=(\theta_0,\theta_1)\):

\[
L(\theta_0,\theta_1)
=\frac1m\sum_{i=1}^m
(\theta_0+\theta_1t_i-y_i)^2.
\]

Hàm này có hai chiều đầu vào và một đầu ra là mức sai lệch. Số mẫu \(m\) không phải số biến cần tối ưu trong biểu thức đang xét.

Nếu đồng thời xem cả \(x\) và \(\theta\) là đầu vào, ta có một hàm trên không gian lớn hơn. Cách gọi “biến” hoặc “tham số” phản ánh câu hỏi và những đại lượng đang giữ cố định, không phải một thuộc tính vĩnh viễn của ký hiệu.

Cần khai báo rõ vai trò đó trước khi nói “thay đổi đầu vào”, “độ nhạy” hoặc “đạo hàm”. Cùng một công thức có thể dẫn đến các bài toán khác nhau khi thay đổi những đối số được phép biến thiên.

## 16. Nhiều biến không đồng nghĩa tuyến tính

Một hàm hai biến có thể tuyến tính, affine hoặc phi tuyến. Hàm tuyến tính \(f:\mathbb R^n\to\mathbb R\) thỏa:

\[
f(\alpha u+\beta v)=\alpha f(u)+\beta f(v).
\]

Ví dụ \(f(x,y)=3x-2y\) tuyến tính. Hàm \(g(x,y)=3x-2y+5\) affine và không tuyến tính theo định nghĩa trên, vì \(g(0,0)=5\ne0\).

Hàm \(h(x,y)=x^2+2y^2\) phi tuyến; chẳng hạn \(h(2x,2y)=4h(x,y)\), không phải \(2h(x,y)\) nói chung. Hàm \(xy\) cũng không tuyến tính theo cặp đầu vào \((x,y)\), dù tuyến tính theo một biến khi biến còn lại được giữ cố định.

Trong mô hình \(\theta_0+\theta_1t\), nếu \(t\) cố định, đầu ra tuyến tính theo vectơ hệ số \((\theta_0,\theta_1)\). Nhưng bình phương sai lệch rồi cộng lại tạo một hàm mục tiêu bậc hai theo các hệ số.

Những phân loại này liên quan đến cách kết hợp đầu vào, không liên quan đơn thuần đến số đối số. Một hàm có rất nhiều biến vẫn có thể tuyến tính, và một hàm một biến vẫn có thể phi tuyến.

## 17. Thang đo và hệ tọa độ đầu vào

Một vectơ dữ liệu có thể chứa những tọa độ với đơn vị khác nhau. Khoảng cách số học giữa chúng phụ thuộc cách đổi đơn vị.

Giả sử bản ghi là `(thời gian giây, dung lượng byte)`. Nếu dùng trực tiếp khoảng cách Euclid trên các con số, dung lượng có thể chi phối chỉ vì thang số lớn hơn. Đổi byte sang kilobyte làm đổi khoảng cách dù đối tượng thực tế giữ nguyên.

Một phép đổi tọa độ có thể viết:

\[
x=\mu+Sz,
\]

trong đó \(S\) là ma trận đường chéo có các thang dương. Trong tọa độ mới, hàm là:

\[
F(z)=f(\mu+Sz),
\]

và miền mới là:

\[
D_z=\{z:\mu+Sz\in D\}.
\]

Chỉ đổi cách lưu đầu vào mà quên đổi công thức hoặc miền sẽ tạo một mô hình khác hoặc đánh giá sai. Với \(S\) khả nghịch, ta có quan hệ một-một giữa hai cách mô tả đầu vào; các tập mức được biến đổi tương ứng.

Thang đo còn ảnh hưởng ý nghĩa của “một bước bằng nhau” theo các tọa độ. Trước khi so sánh độ nhạy hoặc chọn bước tính số, cần xác định đơn vị và mức biến thiên có ý nghĩa cho từng đặc trưng.

## 18. Không gian đầu vào trong dữ liệu số chiều cao

Một ảnh xám có \(H\times W\) điểm ảnh có thể được biểu diễn bằng vectơ trong \(\mathbb R^{HW}\), với một quy tắc sắp tọa độ. Một ảnh có nhiều kênh còn có thêm chỉ số kênh.

Làm phẳng ảnh thành vectơ không thay số giá trị được lưu, nhưng phải giữ ánh xạ giữa chỉ số vectơ và vị trí, kênh ban đầu. Một thuật toán dùng cấu trúc lân cận không thể coi mọi hoán vị tọa độ là tương đương nếu ý nghĩa vị trí không được chuyển theo.

Trong bảng gồm \(m\) bản ghi và \(n\) đặc trưng, mỗi hàng có thể là một điểm của không gian \(n\) chiều. Số bản ghi không phải số chiều của từng đầu vào. Ngược lại, nếu một hàm nhận cả bảng như một đối số thay đổi, toàn bộ bảng có thể được xem như một điểm trong không gian ma trận.

Mọi cách mô tả phải nêu rõ đối tượng nào là một lần nhập. Đầu vào là một mẫu, một lô mẫu hay cả một bộ tham số tạo ra những miền và kích thước khác nhau.

Không phải mọi tọa độ số đều phù hợp với giải tích thực thông thường. Số nguyên đếm công việc, nhãn phân loại hoặc lựa chọn thuật toán tạo những miền rời rạc. Có thể xây một mô hình nới lỏng liên tục, nhưng cần nói rõ đó là mô hình bổ sung, không tự suy ra đạo hàm có ý nghĩa chỉ vì nhãn đã được mã hóa thành số.

## 19. Java: kiểm tra miền trước khi đánh giá

Xét lại hàm:

\[
h(x,y)=\frac{\ln(9-x^2-y^2)}{y-x},
\qquad x^2+y^2<9,\quad y\ne x.
\]

Ví dụ dưới đây dùng một kiểu điểm có tên tọa độ, kiểm tra điều kiện trên các giá trị máy được cung cấp rồi tính đầu ra:

```java
public class MultivariableDomainExample {
    record Point2(double x, double y) {}

    static double evaluate(Point2 input) {
        double x = input.x();
        double y = input.y();
        if (!Double.isFinite(x) || !Double.isFinite(y)) {
            throw new IllegalArgumentException(
                "Coordinates must be finite"
            );
        }

        double radius = Math.hypot(x, y);
        if (!(radius < 3.0)) {
            throw new IllegalArgumentException(
                "Input must satisfy x*x + y*y < 9"
            );
        }
        double denominator = y - x;
        if (denominator == 0.0) {
            throw new IllegalArgumentException("Input requires y != x");
        }

        double logarithmArgument = 9.0 - x * x - y * y;
        if (!(logarithmArgument > 0.0)) {
            throw new ArithmeticException(
                "Logarithm argument is not positive after rounding"
            );
        }
        double result = Math.log(logarithmArgument) / denominator;
        if (!Double.isFinite(result)) {
            throw new ArithmeticException(
                "Result is outside the finite double range"
            );
        }
        return result;
    }

    public static void main(String[] args) {
        Point2 input = new Point2(0.0, 1.0);
        System.out.println(evaluate(input));
        // Gan log(8)
    }
}
```

Ví dụ giả sử `input` khác `null`. Tên kiểu và tọa độ giúp tránh nhầm vị trí đối số; kiểm tra miền giúp phân biệt đầu vào không hợp lệ với một giá trị hàm hợp lệ.

Các điều kiện toán học là chính xác trên số thực, còn kiểm tra trong mã áp dụng trên các số đã được biểu diễn bằng `double`. Gần đường tròn biên, việc trừ các số gần nhau hoặc tính khoảng cách có thể làm một điểm rất gần biên bị xử lý khác do làm tròn. Không thể biến một phép kiểm tra dấu phẩy động thành chứng minh miền chính xác mà không có phân tích sai số bổ sung.

Ngoài ra, điểm có \(y-x\) rất nhỏ nhưng khác 0 vẫn thuộc miền nếu thỏa điều kiện còn lại, song đầu ra có thể nhạy hoặc rất lớn. Miền hợp lệ và độ ổn định số là hai vấn đề khác nhau; tự thay \(y\ne x\) bằng một ngưỡng tùy ý sẽ tạo một miền thực thi hẹp hơn cần được công bố rõ.

## 20. Biểu diễn trực quan và những gì có thể bị bỏ sót

Với hàm hai biến, có thể dùng:

- Mặt đồ thị ba chiều để biểu diễn đầu ra như độ cao.
- Bản đồ màu để ánh xạ giá trị lên màu trong miền đầu vào.
- Đường đồng mức để xem các tập đầu vào cùng giá trị.
- Lát cắt để giữ một số biến cố định.
- Đường tham số để xem đầu ra thay đổi dọc một quá trình cụ thể.

Mỗi cách giữ lại những thông tin khác nhau. Một bản đồ màu cần thang màu và miền giá trị rõ ràng; vùng ngoài miền không nên được tô như thể có một giá trị hợp lệ. Một mặt lấy mẫu có thể nối qua một điểm kỳ dị nếu không loại bỏ vùng không hợp lệ.

Với nhiều hơn hai đầu vào, thường phải chọn một số tọa độ hoặc lát cắt để vẽ. Những biến bị giữ cố định và giá trị của chúng là một phần của chú thích, vì hình vẽ có thể thay đổi khi các biến đó thay đổi.

Lấy mẫu hữu hạn không xác định toàn bộ hàm. Một lưới có thể bỏ sót các đặc trưng hẹp, điểm kỳ dị hoặc đường ràng buộc. Hình vẽ giúp hiểu và đặt giả thuyết, còn kết luận về miền hoặc tính chất trên mọi đầu vào cần dựa vào định nghĩa và lập luận phù hợp.

## 21. Quy trình mô hình hóa và những nhầm lẫn cần tránh

Có thể bắt đầu một bài toán nhiều biến theo trình tự:

1. Nêu đầu ra cần mô tả và ý nghĩa của từng tọa độ đầu vào.
2. Chọn đơn vị, thứ tự tọa độ và các đại lượng được giữ cố định.
3. Viết miền tự nhiên của công thức, rồi giao với các ràng buộc ứng dụng.
4. Phân biệt không gian bao quanh với số bậc tự do trong miền.
5. Chọn cách đo độ gần hoặc cách đổi thang phù hợp.
6. Dùng đồ thị, tập mức, lát cắt hay đường đi để xem cấu trúc.
7. Khi cài đặt, kiểm tra đúng miền, kích thước và giới hạn số học.

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Hai đối số nghĩa là hai đầu ra | Số chiều đầu vào và đầu ra độc lập về vai trò |
| Có \(n\) số được lưu thì luôn có \(n\) bậc tự do | Ràng buộc có thể làm giảm số biến thay đổi độc lập |
| Cùng công thức thì là cùng hàm | Miền và đối miền còn là một phần của mô tả |
| Miền nhiều biến luôn là tích các khoảng | Các bất đẳng thức ghép có thể tạo đĩa, tam giác hoặc miền phức tạp |
| Tập mức luôn là đường hoặc mặt trơn | Có thể rỗng, chỉ là một điểm hoặc có giao cắt |
| Đồ thị hàm hai biến nằm trong mặt phẳng đầu vào | Đồ thị nằm trong không gian ba chiều; tập mức nằm trong miền đầu vào |
| Kiểm tra các trục đủ mô tả hành vi gần một điểm | Những đường đi khác có thể tạo hành vi khác |
| Hàm nhiều biến tự động là mô hình tuyến tính | Cần kiểm tra cấu trúc tuyến tính theo những đầu vào đang xét |
| Điểm thuộc miền thì tính bằng máy luôn ổn định | Gần biên hoặc mẫu nhỏ có thể nhạy với sai số |

## 22. Bài tập tự kiểm tra

### Bài 1: đầu vào và đầu ra

Với \(F(x,y)=(x+y,x-y,xy)\), xác định số chiều đầu vào, đầu ra và tính \(F(2,1)\).

**Gợi ý lời giải:** Hai chiều đầu vào, ba chiều đầu ra; \(F(2,1)=(3,1,2)\).

### Bài 2: miền căn

Tìm miền thực của \(\sqrt{1-x^2-y^2}\). Miền có chứa biên không?

**Gợi ý lời giải:** Đĩa đóng \(x^2+y^2\le1\), có chứa đường tròn biên. Đồ thị là nửa trên của mặt cầu đơn vị.

### Bài 3: nhiều điều kiện đồng thời

Tìm miền của \(\ln(9-x^2-y^2)/(y-x)\).

**Gợi ý lời giải:** Cần đồng thời \(x^2+y^2<9\) và \(y\ne x\). Không được giữ điểm trên đường tròn vì đối số logarit khi đó bằng 0.

### Bài 4: tập mức

Với \(f(x,y)=x^2+2y^2\), mô tả các tập mức khi \(c<0\), \(c=0\), \(c>0\).

**Gợi ý lời giải:** Lần lượt là tập rỗng, điểm gốc, và các ellipse \(x^2+2y^2=c\).

### Bài 5: lát cắt

Giữ \(y=1/2\) trong hàm \(g(x,y)=\sqrt{1-x^2-y^2}\). Hàm một biến thu được và miền của nó là gì?

**Gợi ý lời giải:** \(g(x,1/2)=\sqrt{3/4-x^2}\), với \(|x|\le\sqrt3/2\).

### Bài 6: đường đi trên tập mức

Với \(f(x,y)=x^2+2y^2\), kiểm tra đường \((\cos t,\sin t/\sqrt2)\) nằm trong tập mức nào.

**Gợi ý lời giải:** Thay vào cho \(\cos^2t+\sin^2t=1\), nên nằm trong tập mức 1.

### Bài 7: số bậc tự do

Một vectơ xác suất \((p_1,p_2,p_3)\) không âm có tổng bằng 1 có thể chọn ba tọa độ hoàn toàn độc lập không? Hãy tham số hóa bằng hai biến.

**Gợi ý lời giải:** Không. Có thể viết \((u,v,1-u-v)\), với \(u,v\ge0\), \(u+v\le1\).

### Bài 8: vai trò biến và tham số

Trong hàm mất mát \(L(\theta_0,\theta_1)=m^{-1}\sum_i(\theta_0+\theta_1t_i-y_i)^2\), khi dữ liệu cố định, số chiều đầu vào cần tối ưu là bao nhiêu?

**Gợi ý lời giải:** Hai, tương ứng hai hệ số. Số mẫu \(m\) không phải số biến tham số trong hàm này.

### Bài 9: các đường thẳng có đủ không?

Hàm \(x^2y/(x^4+y^2)\), đặt bằng 0 tại gốc, tiến tới 0 trên mọi đường thẳng qua gốc. Vì sao chưa đủ kết luận liên tục tại gốc?

**Gợi ý lời giải:** Theo đường cong \(y=x^2\), giá trị luôn bằng \(1/2\) khi \(x\ne0\). Còn những đầu vào tiến tới gốc ngoài các đường thẳng đã kiểm tra.

## 23. Những điểm cần ghi nhớ

Hàm nhiều biến nhận một điểm trong miền đầu vào, có thể trả một số hoặc một vectơ. Công thức, miền, thứ tự tọa độ, đơn vị và vai trò những đại lượng cố định cùng xác định bài toán đang xét.

Không gian đầu vào có hình học: khoảng cách, lân cận, biên và ràng buộc quyết định những thay đổi nào hợp lệ. Số tọa độ được lưu có thể khác số bậc tự do, còn các tập mức và lát cắt mô tả những khía cạnh khác nhau của hàm.

Những định nghĩa này là nền tảng cho giới hạn, đạo hàm và tối ưu nhiều biến. Khi chuyển sang chương trình, cần giữ đúng cấu trúc đầu vào, kiểm tra miền và phân biệt tính hợp lệ toán học với độ ổn định của phép tính số.
