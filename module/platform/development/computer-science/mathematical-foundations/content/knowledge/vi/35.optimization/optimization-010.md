# Đối ngẫu và các cận cho giá trị tối ưu

Trong một bài toán tối ưu, ta thường muốn biết nghiệm tốt nhất có thể đạt được mà không nhất thiết phải tìm ngay nghiệm đó. Chẳng hạn, khi lập lịch, phân bổ máy chủ hoặc chọn cách vận chuyển hàng, một nghiệm khả thi cho ta biết chi phí hoặc lợi nhuận cụ thể; một cận có thể chứng minh rằng không phương án nào tốt hơn một mức nhất định. Nếu tìm được một phương án khả thi và một cận trùng nhau, ta đã chứng minh được tối ưu toàn cục.

**Đối ngẫu** (duality) là nguyên lý tạo ra một bài toán liên hệ với bài toán tối ưu ban đầu. Với quy hoạch tuyến tính, một nghiệm khả thi của bài toán đối ngẫu cung cấp cận cho giá trị tối ưu của bài toán nguyên thủy. Định lý đối ngẫu mạnh bảo đảm hai giá trị tối ưu bằng nhau khi bài toán có nghiệm tối ưu hữu hạn. Điều kiện bù trừ và các chứng chỉ đối ngẫu giúp xác nhận tối ưu mà không cần so sánh mọi phương án.

## 1. Bài toán quy hoạch tuyến tính nguyên thủy

Một bài toán quy hoạch tuyến tính (linear programming, LP) tối ưu một hàm tuyến tính dưới các ràng buộc tuyến tính. Dạng nguyên thủy chuẩn dùng trong bài này là:

\[
\boxed{
\begin{aligned}
\text{Tối đa hóa}\quad & c^Tx\\
\text{với điều kiện}\quad & Ax\le b,\\
&x\ge0.
\end{aligned}
}
\tag{P}
\]

Trong đó:

- \(x\in\mathbb R^n\) là vectơ biến quyết định.
- \(c\in\mathbb R^n\) là vectơ hệ số của hàm mục tiêu.
- \(A\in\mathbb R^{m\times n}\) là ma trận hệ số ràng buộc.
- \(b\in\mathbb R^m\) là vectơ giới hạn tài nguyên.
- Bất đẳng thức \(Ax\le b\) được hiểu theo từng thành phần.

Một vectơ \(x\) là **khả thi nguyên thủy** nếu thỏa tất cả ràng buộc \(Ax\le b\) và \(x\ge0\). Giá trị \(c^Tx\) của nó là một giá trị mục tiêu có thể đạt được.

Giá trị tối ưu nguyên thủy, nếu tồn tại, được ký hiệu:

\[
p^\star=\max\{c^Tx:Ax\le b,\ x\ge0\}.
\]

## 2. Xây dựng bài toán đối ngẫu

Với bài toán nguyên thủy (P), bài toán đối ngẫu tương ứng là:

\[
\boxed{
\begin{aligned}
\text{Tối thiểu hóa}\quad & b^Ty\\
\text{với điều kiện}\quad & A^Ty\ge c,\\
&y\ge0.
\end{aligned}
}
\tag{D}
\]

Vectơ \(y\in\mathbb R^m\) có một biến đối ngẫu cho mỗi ràng buộc nguyên thủy. Vì bài toán nguyên thủy có \(m\) ràng buộc và \(n\) biến, bài toán đối ngẫu có \(m\) biến và \(n\) ràng buộc.

Các cặp hệ số được chuyển vị qua ma trận \(A\):

- Mỗi ràng buộc nguyên thủy tạo ra một biến đối ngẫu.
- Mỗi biến nguyên thủy tạo ra một ràng buộc đối ngẫu.
- Vectơ giới hạn \(b\) trở thành hệ số mục tiêu đối ngẫu.
- Vectơ mục tiêu \(c\) trở thành vế phải của các ràng buộc đối ngẫu.

Giá trị tối ưu đối ngẫu được ký hiệu:

\[
d^\star=\min\{b^Ty:A^Ty\ge c,\ y\ge0\}.
\]

## 3. Ví dụ lập bài toán đối ngẫu

Một xưởng sản xuất hai sản phẩm \(x_1,x_2\). Lợi nhuận trên mỗi đơn vị lần lượt là 3 và 2. Xưởng có hai tài nguyên với giới hạn 4 và 5 đơn vị. Mức sử dụng tài nguyên được mô tả bởi:

\[
\begin{aligned}
x_1+x_2&\le4,\\
2x_1+x_2&\le5,\\
x_1,x_2&\ge0.
\end{aligned}
\]

Bài toán nguyên thủy:

\[
\begin{aligned}
\text{Tối đa hóa}\quad &3x_1+2x_2\\
\text{với điều kiện}\quad
&x_1+x_2\le4,\\
&2x_1+x_2\le5,\\
&x_1,x_2\ge0.
\end{aligned}
\]

Gọi \(y_1,y_2\) là giá trị đối ngẫu gắn với hai tài nguyên. Bài toán đối ngẫu:

\[
\begin{aligned}
\text{Tối thiểu hóa}\quad &4y_1+5y_2\\
\text{với điều kiện}\quad
&y_1+2y_2\ge3,\\
&y_1+y_2\ge2,\\
&y_1,y_2\ge0.
\end{aligned}
\]

Ràng buộc đầu tiên của đối ngẫu ứng với sản phẩm 1; ràng buộc thứ hai ứng với sản phẩm 2.

## 4. Đối ngẫu yếu: tạo cận cho giá trị tối ưu

Định lý đối ngẫu yếu (weak duality) là nền tảng của việc tạo cận:

> Với mọi nghiệm khả thi nguyên thủy \(x\) và mọi nghiệm khả thi đối ngẫu \(y\), ta có \(c^Tx\le b^Ty\).

Nói cách khác, bất kỳ giá trị khả thi nào của bài toán tối đa hóa nguyên thủy đều không vượt quá bất kỳ giá trị khả thi nào của bài toán tối thiểu hóa đối ngẫu.

### 4.1. Chứng minh đối ngẫu yếu

Vì \(x\) khả thi nguyên thủy:

\[
Ax\le b,\qquad x\ge0.
\]

Vì \(y\) khả thi đối ngẫu:

\[
A^Ty\ge c,\qquad y\ge0.
\]

Từ \(A^Ty\ge c\) và \(x\ge0\), nhân theo thành phần rồi cộng lại:

\[
c^Tx\le (A^Ty)^Tx=y^TAx.
\]

Mặt khác, từ \(Ax\le b\) và \(y\ge0\):

\[
y^TAx\le y^Tb=b^Ty.
\]

Kết hợp:

\[
\boxed{c^Tx\le y^TAx\le b^Ty.}
\]

Vậy \(c^Tx\le b^Ty\).

### 4.2. Cách đọc cận

Trong bài toán nguyên thủy tối đa hóa:

- Nghiệm khả thi nguyên thủy cho một **cận dưới** của giá trị tối ưu: \(c^Tx\le p^\star\).
- Nghiệm khả thi đối ngẫu cho một **cận trên**: \(p^\star\le b^Ty\).

Do đó:

\[
\boxed{c^Tx\le p^\star\le b^Ty.}
\]

Khoảng cách giữa hai cận:

\[
g=b^Ty-c^Tx\ge0
\]

được gọi là **khoảng cách đối ngẫu** (duality gap) của cặp nghiệm khả thi đó. Khoảng cách càng nhỏ, ta càng biết chính xác giá trị tối ưu nằm ở đâu.

## 5. Dùng đối ngẫu để chứng minh tối ưu

Giả sử ta tìm được:

- Một nghiệm khả thi nguyên thủy \(x^\star\).
- Một nghiệm khả thi đối ngẫu \(y^\star\).
- Hai giá trị mục tiêu bằng nhau:

\[
c^Tx^\star=b^Ty^\star.
\]

Theo đối ngẫu yếu, mọi nghiệm khả thi nguyên thủy \(x\) đều thỏa:

\[
c^Tx\le b^Ty^\star=c^Tx^\star.
\]

Vậy không nghiệm khả thi nào có giá trị lớn hơn \(x^\star\). Do đó \(x^\star\) là nghiệm tối ưu nguyên thủy; đồng thời \(y^\star\) là nghiệm tối ưu đối ngẫu.

Đây là một **chứng chỉ tối ưu** (optimality certificate): chỉ cần kiểm tra tính khả thi ở hai phía và sự bằng nhau của hai giá trị mục tiêu.

## 6. Ví dụ: tìm hai nghiệm có giá trị bằng nhau

Xét lại bài toán:

\[
\begin{aligned}
\max\quad &3x_1+2x_2\\
\text{với điều kiện}\quad
&x_1+x_2\le4,\\
&2x_1+x_2\le5,\\
&x_1,x_2\ge0.
\end{aligned}
\]

Chọn:

\[
x^\star=(1,3)^T.
\]

Kiểm tra ràng buộc:

\[
1+3=4,\qquad 2\cdot1+3=5.
\]

Nghiệm khả thi và giá trị mục tiêu:

\[
c^Tx^\star=3\cdot1+2\cdot3=9.
\]

Bài toán đối ngẫu là:

\[
\begin{aligned}
\min\quad &4y_1+5y_2\\
\text{với điều kiện}\quad
&y_1+2y_2\ge3,\\
&y_1+y_2\ge2,\\
&y_1,y_2\ge0.
\end{aligned}
\]

Chọn:

\[
y^\star=(1,1)^T.
\]

Ta có:

\[
1+2\cdot1=3,\qquad 1+1=2,
\]

nên \(y^\star\) khả thi đối ngẫu. Giá trị mục tiêu:

\[
b^Ty^\star=4\cdot1+5\cdot1=9.
\]

Hai giá trị bằng nhau:

\[
c^Tx^\star=b^Ty^\star=9.
\]

Vì vậy \(x^\star=(1,3)^T\) và \(y^\star=(1,1)^T\) đều tối ưu, giá trị tối ưu của cả hai bài toán là:

\[
\boxed{p^\star=d^\star=9.}
\]

Ta đã chứng minh tối ưu mà không cần liệt kê mọi điểm khả thi.

## 7. Định lý đối ngẫu mạnh

Định lý đối ngẫu mạnh (strong duality) phát biểu:

> Nếu bài toán quy hoạch tuyến tính nguyên thủy có miền khả thi không rỗng và giá trị tối đa hữu hạn, thì bài toán đối ngẫu cũng có nghiệm tối ưu và hai giá trị tối ưu bằng nhau.

Với cặp bài toán chuẩn (P) và (D):

\[
\boxed{p^\star=d^\star.}
\]

Mệnh đề đối xứng cũng đúng: nếu bài toán đối ngẫu khả thi và có giá trị tối thiểu hữu hạn, bài toán nguyên thủy có nghiệm tối ưu và hai giá trị bằng nhau.

Định lý này đặc biệt mạnh vì nó chuyển việc tìm cận thành một bài toán tối ưu khác. Khi cả hai phía có nghiệm tối ưu, không còn khoảng cách đối ngẫu:

\[
\boxed{d^\star-p^\star=0.}
\]

Đối ngẫu yếu đúng cho mọi cặp nghiệm khả thi; đối ngẫu mạnh là kết quả tồn tại và bằng nhau tại nghiệm tối ưu của LP khi các điều kiện khả thi và bị chặn được thỏa mãn.

## 8. Điều kiện bù trừ

Điều kiện bù trừ (complementary slackness) mô tả quan hệ giữa nghiệm tối ưu nguyên thủy và đối ngẫu.

Với cặp chuẩn:

\[
\begin{aligned}
\max\quad &c^Tx\\
\text{s.t.}\quad &Ax\le b,\quad x\ge0,
\end{aligned}
\]

và:

\[
\begin{aligned}
\min\quad &b^Ty\\
\text{s.t.}\quad &A^Ty\ge c,\quad y\ge0,
\end{aligned}
\]

hai nghiệm khả thi \(x^\star,y^\star\) là tối ưu khi và chỉ khi chúng thỏa:

\[
\boxed{
y_i^\star\left(b_i-(Ax^\star)_i\right)=0
\quad\text{với mọi }i
}
\]

và:

\[
\boxed{
x_j^\star\left((A^Ty^\star)_j-c_j\right)=0
\quad\text{với mọi }j.
}
\]

Mỗi tích bằng 0 cho biết ít nhất một trong hai thừa số phải bằng 0.

### 8.1. Diễn giải hai nhóm điều kiện

Với ràng buộc nguyên thủy thứ \(i\):

\[
b_i-(Ax^\star)_i
\]

là phần tài nguyên còn dư (slack).

- Nếu \(y_i^\star>0\), thì ràng buộc nguyên thủy tương ứng phải chặt: \((Ax^\star)_i=b_i\).
- Nếu ràng buộc nguyên thủy còn dư, thì \(y_i^\star=0\).

Với biến nguyên thủy thứ \(j\), độ dư đối ngẫu là:

\[
(A^Ty^\star)_j-c_j.
\]

- Nếu \(x_j^\star>0\), ràng buộc đối ngẫu tương ứng phải chặt: \((A^Ty^\star)_j=c_j\).
- Nếu ràng buộc đối ngẫu còn dư, thì \(x_j^\star=0\).

Có thể nhớ ngắn gọn: một tài nguyên có giá đối ngẫu dương phải được sử dụng hết ở nghiệm tối ưu; một hoạt động được thực hiện với mức dương phải có ràng buộc giá trị đối ngẫu tương ứng đạt dấu bằng.

### 8.2. Chứng minh điều kiện bù trừ

Với hai nghiệm khả thi bất kỳ:

\[
\begin{aligned}
b^Ty-c^Tx
&=y^T(b-Ax)+x^T(A^Ty-c).
\end{aligned}
\]

Vì \(y\ge0\), \(b-Ax\ge0\), \(x\ge0\) và \(A^Ty-c\ge0\), mỗi thành phần trong hai tổng đều không âm.

Nếu hai nghiệm tối ưu thì theo đối ngẫu mạnh:

\[
b^Ty^\star-c^Tx^\star=0.
\]

Tổng của các số không âm bằng 0 chỉ khi từng số hạng bằng 0. Ta thu được đúng các điều kiện bù trừ.

Ngược lại, nếu hai nghiệm khả thi thỏa tất cả điều kiện bù trừ, biểu thức khoảng cách đối ngẫu bằng 0. Vì vậy giá trị mục tiêu bằng nhau và theo đối ngẫu yếu cả hai nghiệm đều tối ưu.

## 9. Kiểm tra điều kiện bù trừ trong ví dụ

Ở ví dụ sản xuất, ta có:

\[
x^\star=(1,3),\qquad y^\star=(1,1).
\]

Hai ràng buộc nguyên thủy đều chặt:

\[
4-(1+3)=0,\qquad
5-(2\cdot1+3)=0.
\]

Do đó:

\[
y_1^\star\cdot0=0,\qquad
y_2^\star\cdot0=0.
\]

Hai ràng buộc đối ngẫu cũng chặt:

\[
y_1^\star+2y_2^\star-3=0,
\]

\[
y_1^\star+y_2^\star-2=0.
\]

Vì \(x_1^\star=1>0\) và \(x_2^\star=3>0\), điều kiện bù trừ yêu cầu cả hai ràng buộc đối ngẫu tương ứng chặt, đúng như trên.

## 10. Đối ngẫu cho một cận không tối ưu

Không cần tìm ngay nghiệm đối ngẫu tối ưu để có ích. Bất kỳ nghiệm đối ngẫu khả thi nào cũng tạo một cận trên hợp lệ cho bài toán nguyên thủy tối đa hóa.

Trong ví dụ sản xuất, chọn:

\[
y=(3,0).
\]

Ta kiểm tra:

\[
3+2\cdot0=3\ge3,\qquad
3+0=3\ge2.
\]

Vậy \(y\) khả thi đối ngẫu. Giá trị đối ngẫu:

\[
b^Ty=4\cdot3+5\cdot0=12.
\]

Suy ra:

\[
p^\star\le12.
\]

Ta đã có nghiệm nguyên thủy khả thi với giá trị 9, nên:

\[
9\le p^\star\le12.
\]

Đây là một khoảng cận hợp lệ nhưng chưa chứng minh được giá trị tối ưu là 9. Nghiệm đối ngẫu \(y^\star=(1,1)\) cải thiện cận trên xuống 9 và khép khoảng.

## 11. Ý nghĩa kinh tế của biến đối ngẫu

Trong mô hình sản xuất, \(b_i\) là lượng tài nguyên sẵn có và \(y_i\) là giá trị đối ngẫu gắn với ràng buộc tài nguyên đó. \(y_i\) thường được diễn giải là **giá bóng** (shadow price).

Nếu nghiệm tối ưu ổn định khi thay đổi nhẹ \(b_i\), thì:

\[
\frac{\partial p^\star}{\partial b_i}=y_i^\star
\]

trong vùng tham số mà cơ sở tối ưu không thay đổi. Nghĩa là tăng thêm một đơn vị tài nguyên thứ \(i\) làm giá trị tối ưu tăng xấp xỉ \(y_i^\star\).

Giá bóng bằng 0 có thể cho biết tài nguyên đó còn dư hoặc việc tăng thêm nó hiện không cải thiện mục tiêu. Giá bóng dương thường đi cùng ràng buộc tài nguyên chặt tại nghiệm tối ưu.

Đây là diễn giải cục bộ theo mô hình LP và vùng ổn định; không nên xem \(y_i^\star\) là mức tăng chính xác cho mọi thay đổi lớn của \(b_i\). Khi thay đổi tham số đủ lớn, nghiệm tối ưu hoặc cơ sở tối ưu có thể đổi.

## 12. Dạng đối ngẫu của bài toán tối thiểu hóa

Một cặp thường dùng khác là:

\[
\boxed{
\begin{aligned}
\text{Tối thiểu hóa}\quad &c^Tx\\
\text{với điều kiện}\quad &Ax\ge b,\\
&x\ge0.
\end{aligned}
}
\tag{P-min}
\]

Đối ngẫu của nó là:

\[
\boxed{
\begin{aligned}
\text{Tối đa hóa}\quad &b^Ty\\
\text{với điều kiện}\quad &A^Ty\le c,\\
&y\ge0.
\end{aligned}
}
\tag{D-max}
\]

Trong cặp này, mọi nghiệm khả thi đối ngẫu cho cận dưới của giá trị tối ưu nguyên thủy:

\[
b^Ty\le c^Tx.
\]

Quy tắc dấu thay đổi theo chiều tối ưu và chiều bất đẳng thức. Khi lập đối ngẫu, cần đưa bài toán về một dạng chuẩn đã xác định, rồi áp dụng nhất quán các quy tắc thay vì đổi dấu theo cảm tính.

## 13. Một số quy tắc lập đối ngẫu

Với bài toán tối đa hóa dạng \(Ax\le b,\ x\ge0\), các quan hệ chính là:

| Thành phần nguyên thủy | Thành phần đối ngẫu |
|---|---|
| Tối đa hóa | Tối thiểu hóa |
| Ràng buộc \(i\) dạng \(\le\) | Biến đối ngẫu \(y_i\ge0\) |
| Biến \(x_j\ge0\) | Ràng buộc đối ngẫu thứ \(j\) dạng \(\ge\) |
| Hệ số \(A\) | Ma trận chuyển vị \(A^T\) |
| Vế phải \(b\) | Hệ số mục tiêu đối ngẫu |
| Hệ số mục tiêu \(c\) | Vế phải đối ngẫu |

Một số quy tắc tổng quát thường dùng:

- Ràng buộc nguyên thủy dạng \(\le\) trong bài toán tối đa hóa tạo biến đối ngẫu không âm.
- Ràng buộc nguyên thủy dạng \(\ge\) tạo biến đối ngẫu không dương.
- Ràng buộc nguyên thủy dạng \(=\) tạo biến đối ngẫu tự do dấu.
- Biến nguyên thủy không âm tạo ràng buộc đối ngẫu dạng \(\ge\) trong bài toán tối đa hóa.
- Biến nguyên thủy không dương tạo ràng buộc đối ngẫu dạng \(\le\).
- Biến nguyên thủy tự do dấu tạo ràng buộc đối ngẫu dạng \(=\).

Các quy tắc phụ thuộc dạng chuẩn và chiều tối ưu. Với bài toán có dấu hỗn hợp, nên chuyển về một quy ước nhất quán hoặc lập đối ngẫu bằng Lagrangian để tránh nhầm dấu.

## 14. Quan hệ giữa khả thi, không bị chặn và đối ngẫu

Đối ngẫu yếu tạo ra một số hệ quả quan trọng:

- Nếu nguyên thủy khả thi và có giá trị mục tiêu tăng không giới hạn, đối ngẫu không thể có nghiệm khả thi. Nếu có một \(y\) khả thi, \(b^Ty\) sẽ là cận trên hữu hạn, mâu thuẫn với tính không bị chặn.
- Nếu đối ngẫu khả thi và giá trị mục tiêu giảm không giới hạn, nguyên thủy không thể có nghiệm khả thi. Một \(x\) khả thi sẽ tạo cận dưới \(c^Tx\) cho mọi giá trị đối ngẫu.
- Nếu nguyên thủy khả thi và bị chặn trên, định lý đối ngẫu mạnh bảo đảm đối ngẫu có nghiệm tối ưu hữu hạn với cùng giá trị.
- Nếu đối ngẫu khả thi và bị chặn dưới, nguyên thủy có nghiệm tối ưu hữu hạn với cùng giá trị.

Không được suy ra rằng một bài toán vô nghiệm thì bài toán kia nhất thiết không bị chặn. Khi một phía không khả thi, phía còn lại có thể không khả thi hoặc không bị chặn; cần kiểm tra cụ thể.

## 15. Chứng chỉ khả thi và cận trong thuật toán

Trong một bộ giải LP, nghiệm khả thi và nghiệm đối ngẫu có thể được dùng như chứng cứ kiểm tra:

1. Kiểm tra sai số vi phạm ràng buộc nguyên thủy.
2. Kiểm tra sai số vi phạm ràng buộc đối ngẫu.
3. Tính giá trị mục tiêu ở cả hai phía.
4. Tính khoảng cách đối ngẫu:
   \[
   g=b^Ty-c^Tx.
   \]
5. Nếu hai nghiệm khả thi và \(g=0\) trong số học chính xác, cặp nghiệm chứng minh tối ưu.
6. Trong số học dấu phẩy động, bộ giải thường dùng ngưỡng dung sai cho tính khả thi và khoảng cách đối ngẫu; kết luận khi đó là tối ưu trong dung sai số đã chọn.

Đối với bài toán tối đa hóa, nghiệm nguyên thủy cung cấp giá trị đạt được (lower bound), còn nghiệm đối ngẫu cung cấp upper bound. Hai cận này hữu ích cả khi bộ giải chưa tìm được nghiệm tối ưu chính xác.

## 16. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Đổi tối đa hóa thành tối thiểu hóa nhưng giữ nguyên mọi dấu | Đối ngẫu phụ thuộc cả chiều mục tiêu và loại ràng buộc | Xác định dạng chuẩn trước khi lập đối ngẫu |
| Dùng \(A\) thay cho \(A^T\) | Biến nguyên thủy và ràng buộc đối ngẫu hoán đổi vai trò | Kiểm tra kích thước và dùng ma trận chuyển vị |
| Cho rằng mọi nghiệm đối ngẫu đều là nghiệm tối ưu | Nghiệm đối ngẫu bất kỳ chỉ tạo một cận | Kiểm tra giá trị mục tiêu và điều kiện bù trừ |
| Nhầm cận trên với cận dưới | Với nguyên thủy tối đa hóa, nghiệm khả thi nguyên thủy là cận dưới, đối ngẫu là cận trên | Viết \(c^Tx\le p^\star\le b^Ty\) |
| Kết luận tối ưu chỉ từ một nghiệm khả thi | Có thể còn nghiệm tốt hơn | Tìm cận đối ngẫu bằng giá trị hoặc lớn hơn nghiệm |
| Bỏ qua điều kiện khả thi của đối ngẫu | Một vectơ \(y\) bất kỳ không tạo cận hợp lệ | Kiểm tra \(A^Ty\ge c\) và \(y\ge0\) |
| Dùng điều kiện bù trừ mà không kiểm tra khả thi | Các tích bằng 0 không thay thế các ràng buộc LP | Kiểm tra cả hai nghiệm khả thi trước |
| Cho rằng ràng buộc chặt luôn có giá đối ngẫu dương | Điều kiện bù trừ chỉ bắt buộc tích bằng 0; slack bằng 0 không ép \(y_i>0\) | Đọc đúng hai chiều của tích bằng 0 |
| Xem giá bóng là hằng số cho mọi thay đổi tài nguyên | Cơ sở tối ưu có thể thay đổi | Giới hạn diễn giải trong vùng ổn định |
| Suy ra vô nghiệm ở một phía làm phía kia vô hạn | Quan hệ khả thi và không bị chặn không đối xứng đơn giản như vậy | Dùng định lý đối ngẫu với đủ điều kiện |
| Xem khoảng cách đối ngẫu gần 0 là chứng minh chính xác tuyệt đối | Bộ giải số dùng dung sai và có sai số số học | Nêu rõ ngưỡng dung sai và kiểm tra vi phạm ràng buộc |

## 17. Bài tập tự kiểm tra

**Câu 1.** Viết bài toán đối ngẫu của:

\[
\begin{aligned}
\max\quad &4x_1+3x_2\\
\text{s.t.}\quad
&x_1+2x_2\le6,\\
&3x_1+x_2\le7,\\
&x_1,x_2\ge0.
\end{aligned}
\]

**Câu 2.** Phát biểu định lý đối ngẫu yếu cho cặp bài toán tối đa hóa nguyên thủy và tối thiểu hóa đối ngẫu.

**Câu 3.** Với một nghiệm khả thi nguyên thủy \(x\) và một nghiệm khả thi đối ngẫu \(y\), hãy viết khoảng chứa giá trị tối ưu nguyên thủy.

**Câu 4.** Vì sao hai nghiệm khả thi có giá trị mục tiêu bằng nhau chứng minh cả hai tối ưu?

**Câu 5.** Phát biểu định lý đối ngẫu mạnh cho quy hoạch tuyến tính.

**Câu 6.** Viết hai nhóm điều kiện bù trừ.

**Câu 7.** Nếu một ràng buộc nguyên thủy còn dư tại nghiệm tối ưu, giá trị biến đối ngẫu tương ứng là bao nhiêu?

**Câu 8.** Trong bài toán sản xuất, biến đối ngẫu thường được diễn giải là gì?

**Câu 9.** Với bài toán tối đa hóa nguyên thủy, điều gì xảy ra nếu bài toán khả thi nhưng không bị chặn trên?

**Câu 10.** Vì sao cần phân biệt cận đối ngẫu chính xác với cận được kiểm tra bằng dung sai số?

### Gợi ý đáp án

1. Đối ngẫu là:
   \[
   \begin{aligned}
   \min\quad &6y_1+7y_2\\
   \text{s.t.}\quad
   &y_1+3y_2\ge4,\\
   &2y_1+y_2\ge3,\\
   &y_1,y_2\ge0.
   \end{aligned}
   \]
2. Với mọi \(x,y\) khả thi ở hai phía, \(c^Tx\le b^Ty\).
3. \(c^Tx\le p^\star\le b^Ty\).
4. Đối ngẫu yếu cho biết không nghiệm nguyên thủy nào vượt được giá trị đối ngẫu; khi hai giá trị bằng nhau, nghiệm nguyên thủy đã đạt cận trên và nghiệm đối ngẫu đạt cận dưới tương ứng.
5. Nếu nguyên thủy khả thi và có giá trị tối đa hữu hạn, đối ngẫu có nghiệm tối ưu và hai giá trị tối ưu bằng nhau; mệnh đề đối xứng cũng đúng.
6. \(y_i(b_i-(Ax)_i)=0\) cho từng ràng buộc nguyên thủy và \(x_j((A^Ty)_j-c_j)=0\) cho từng biến nguyên thủy.
7. Biến đối ngẫu tương ứng bằng 0.
8. Giá bóng của một đơn vị tài nguyên, trong vùng tham số mà nghiệm/cơ sở tối ưu ổn định.
9. Đối ngẫu không thể khả thi vì bất kỳ nghiệm đối ngẫu khả thi nào cũng tạo cận trên hữu hạn.
10. Số học dấu phẩy động có sai số; bộ giải thường chỉ xác nhận tính khả thi và khoảng cách đối ngẫu trong dung sai đã chọn.

## Kết luận

Đối ngẫu biến một bài toán quy hoạch tuyến tính thành một bài toán liên hệ, trong đó nghiệm khả thi của phía đối ngẫu tạo cận cho giá trị tối ưu phía nguyên thủy. Đối ngẫu yếu chứng minh \(c^Tx\le b^Ty\); đối ngẫu mạnh bảo đảm hai giá trị tối ưu bằng nhau khi bài toán có nghiệm tối ưu hữu hạn. Điều kiện bù trừ mô tả quan hệ giữa phần dư của ràng buộc và biến đối ngẫu, còn một cặp nghiệm khả thi có giá trị bằng nhau là chứng chỉ tối ưu. Các khái niệm này hỗ trợ phân tích tài nguyên, giá bóng, kiểm tra nghiệm và xây dựng cận trong thuật toán tối ưu.
