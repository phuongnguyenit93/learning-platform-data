# Biến quyết định, hàm mục tiêu và miền khả thi

## 1. Bài toán tối ưu hóa bắt đầu từ một lựa chọn

Tối ưu hóa là quá trình chọn một phương án tốt nhất theo một tiêu chí đã xác định, đồng thời thỏa mãn các giới hạn của bài toán. Trong khoa học máy tính, ta gặp bài toán tối ưu khi phân bổ tài nguyên, lập lịch công việc, định tuyến mạng, chọn cấu hình hệ thống hoặc giảm thời gian chạy.

Ví dụ, một máy chủ có ngân sách CPU và bộ nhớ hữu hạn. Ta cần quyết định số tác vụ thuộc từng loại được xử lý để tối đa hóa thông lượng mà không vượt quá tài nguyên. Một bài toán như vậy có ba thành phần cốt lõi:

- **Biến quyết định:** những đại lượng mà ta được quyền chọn.
- **Hàm mục tiêu:** công thức đo chất lượng của một phương án.
- **Miền khả thi:** tập hợp tất cả phương án thỏa mãn các điều kiện và giới hạn.

Một bài toán tối ưu hóa có thể viết tổng quát:

\[
\boxed{
\begin{aligned}
\text{Tối đa hóa hoặc tối thiểu hóa}\quad & f(x)\\
\text{với điều kiện}\quad & x\in\mathcal F.
\end{aligned}
}
\]

Trong đó \(x\) là vector biến quyết định, \(f(x)\) là hàm mục tiêu và \(\mathcal F\) là miền khả thi.

Kết quả của bài toán có thể là một phương án tối ưu \(x^*\), cùng với giá trị mục tiêu \(f(x^*)\). Việc mô hình hóa đúng ba thành phần này thường quan trọng hơn việc chọn thuật toán giải.

## 2. Biến quyết định

**Biến quyết định** (decision variable) biểu diễn những lựa chọn chưa biết mà người giải cần xác định.

Nếu bài toán có \(n\) lựa chọn, ta có thể gom chúng thành vector:

\[
x=(x_1,x_2,\ldots,x_n)^T.
\]

Mỗi biến cần có ý nghĩa rõ ràng, đơn vị đo và miền giá trị phù hợp.

### 2.1. Biến liên tục

Biến liên tục có thể nhận mọi giá trị thực trong một khoảng hoặc miền cho phép.

Ví dụ:

- \(x\): lượng băng thông phân bổ cho một dịch vụ, đo bằng Mbps.
- \(t\): thời lượng dành cho một tác vụ, đo bằng giây.
- \(r\): tỷ lệ tài nguyên CPU cấp cho một tiến trình.

Một biến liên tục thường có miền:

\[
x\in\mathbb R,\qquad
0\le x\le U.
\]

Dạng này phù hợp với đại lượng có thể chia nhỏ hoặc được mô hình hóa bằng mức phân bổ liên tục.

### 2.2. Biến nguyên

Biến nguyên chỉ nhận giá trị nguyên. Nó thường dùng để biểu diễn số lượng đối tượng không thể chia nhỏ:

\[
x\in\mathbb Z.
\]

Ví dụ, số máy chủ cần thuê, số máy ảo được khởi tạo hoặc số công việc được giao phải là số nguyên. Nếu một biến đếm số máy chủ mà mô hình cho phép \(x=2{,}6\), phương án đó không có ý nghĩa thực tế.

### 2.3. Biến nhị phân

Biến nhị phân chỉ nhận một trong hai giá trị:

\[
\boxed{x_i\in\{0,1\}.}
\]

Ta thường quy ước:

- \(x_i=1\): chọn, bật hoặc thực hiện phương án \(i\).
- \(x_i=0\): không chọn, tắt hoặc không thực hiện phương án \(i\).

Ví dụ, \(x_i=1\) nếu một tính năng được đưa vào phiên bản phần mềm. Biến nhị phân hữu ích khi mô hình có quyết định có/không, bật/tắt hoặc chọn/bỏ.

### 2.4. Miền của biến phải phản ánh bài toán

Cùng một đại lượng có thể cần các miền khác nhau tùy ngữ cảnh. Số lượng máy chủ là biến nguyên không âm; tỷ lệ CPU là biến liên tục trong \([0,1]\); quyết định bật một tính năng là biến nhị phân.

Một mô hình có thể kết hợp nhiều loại biến:

\[
x_1,x_2\in\mathbb R_{\ge0},\qquad
x_3\in\mathbb Z_{\ge0},\qquad
x_4\in\{0,1\}.
\]

Không nên mặc định mọi biến đều là số thực không âm. Miền giá trị là một phần của mô hình và có thể làm thay đổi đáng kể nghiệm tối ưu.

## 3. Hàm mục tiêu

**Hàm mục tiêu** (objective function) đo lường điều ta muốn tối ưu. Ta có thể muốn tối đa hóa lợi nhuận, thông lượng hoặc độ chính xác; hoặc tối thiểu hóa chi phí, độ trễ, năng lượng hay sai số.

Ký hiệu tổng quát:

\[
f:\mathbb R^n\to\mathbb R,\qquad f(x).
\]

Hai dạng cơ bản:

\[
\max_{x\in\mathcal F} f(x)
\]

và

\[
\min_{x\in\mathcal F} f(x).
\]

Một bài toán cần xác định rõ chiều tối ưu. Tối đa hóa lợi nhuận và tối thiểu hóa chi phí là hai mục tiêu khác nhau, dù đôi khi có thể biến đổi thành nhau nếu quan hệ giữa hai đại lượng đã được xác định.

### 3.1. Ví dụ hàm mục tiêu tuyến tính

Giả sử mỗi đơn vị công việc loại A mang lại 3 điểm giá trị và mỗi đơn vị loại B mang lại 2 điểm. Gọi \(x\) và \(y\) là số đơn vị được chọn. Tổng giá trị là

\[
\boxed{f(x,y)=3x+2y.}
\]

Nếu muốn đạt tổng giá trị lớn nhất, ta cần giải

\[
\max 3x+2y.
\]

Các hệ số 3 và 2 là dữ liệu của bài toán, còn \(x,y\) là biến quyết định.

### 3.2. Hàm mục tiêu phi tuyến

Không phải mọi mục tiêu đều là tổ hợp tuyến tính. Chẳng hạn, nếu chi phí năng lượng tăng nhanh theo mức tải \(x\), ta có thể mô hình hóa:

\[
f(x)=ax^2+bx+c,\qquad a>0.
\]

Nếu muốn giảm chi phí năng lượng, ta tối thiểu hóa \(f(x)\) trên miền giá trị được phép.

Một mô hình khác có thể chứa tích giữa các biến, hàm mũ, logarit hoặc các hàm phi tuyến khác. Hình dạng của hàm mục tiêu ảnh hưởng đến cách giải và các bảo đảm về nghiệm.

### 3.3. Phải thống nhất đơn vị và chiều tối ưu

Nếu hàm mục tiêu cộng nhiều đại lượng, các thành phần phải được quy đổi về cùng đơn vị hoặc có trọng số thể hiện mức ưu tiên. Ví dụ, không thể cộng trực tiếp số mili giây với số MB rồi coi tổng là một chi phí có ý nghĩa nếu chưa định nghĩa cách quy đổi.

Nếu cần tối ưu nhiều tiêu chí như độ trễ và năng lượng, phải xác định cách xử lý đánh đổi, chẳng hạn chọn một tiêu chí chính, đặt giới hạn cho tiêu chí còn lại hoặc xây dựng hàm mục tiêu có trọng số. Không nên tự cộng các tiêu chí có đơn vị khác nhau.

## 4. Ràng buộc và miền khả thi

**Ràng buộc** (constraint) mô tả những điều kiện mà phương án phải thỏa mãn. Ràng buộc có thể xuất phát từ giới hạn tài nguyên, quy tắc nghiệp vụ, quan hệ phụ thuộc hoặc yêu cầu kỹ thuật.

Các dạng thường gặp:

- Ràng buộc bất đẳng thức:
  \[
  g_i(x)\le b_i.
  \]
- Ràng buộc đẳng thức:
  \[
  h_j(x)=c_j.
  \]
- Ràng buộc miền biến:
  \[
  x_i\ge0,\quad x_i\in\mathbb Z,\quad x_i\in\{0,1\}.
  \]

**Miền khả thi** (feasible region hoặc feasible set) là tập tất cả vector biến quyết định thỏa mãn đồng thời mọi ràng buộc:

\[
\boxed{
\mathcal F=
\{x\in\mathcal D:
g_i(x)\le b_i,\ 
h_j(x)=c_j
\text{ với mọi }i,j\}.
}
\]

Ở đây \(\mathcal D\) là miền xác định ban đầu của các biến, bao gồm điều kiện liên tục, nguyên hoặc nhị phân.

Một phương án \(x\) thuộc \(\mathcal F\) được gọi là **phương án khả thi**. Nếu vi phạm ít nhất một ràng buộc, phương án đó không khả thi, dù giá trị hàm mục tiêu có thể rất tốt.

### 4.1. Ràng buộc tài nguyên

Giả sử hai loại tác vụ A và B lần lượt dùng 2 và 1 đơn vị CPU. Máy chủ có tối đa 10 đơn vị CPU. Nếu \(x,y\) là số tác vụ được xử lý, giới hạn CPU là

\[
2x+y\le10.
\]

Nếu bộ nhớ của mỗi tác vụ A và B lần lượt là 1 và 2 GB, với ngân sách 8 GB, ta có thêm:

\[
x+2y\le8.
\]

Nếu số tác vụ không âm:

\[
x\ge0,\qquad y\ge0.
\]

Hai bất đẳng thức tài nguyên và điều kiện không âm cùng xác định miền khả thi.

### 4.2. Ràng buộc quan hệ giữa các quyết định

Một số ràng buộc không mô tả tài nguyên mà mô tả logic giữa các lựa chọn.

Nếu tính năng A chỉ được bật khi tính năng B được bật, với biến nhị phân \(x_A,x_B\), ta viết:

\[
x_A\le x_B.
\]

Nếu hai tính năng loại trừ lẫn nhau:

\[
x_A+x_B\le1.
\]

Nếu phải chọn đúng một trong hai:

\[
x_A+x_B=1.
\]

Các biểu thức này chuyển quy tắc nghiệp vụ thành điều kiện toán học có thể kiểm tra.

## 5. Mô hình tối ưu hóa tổng quát

Một mô hình tối ưu hóa thường được trình bày dưới dạng:

\[
\boxed{
\begin{aligned}
\text{min hoặc max}\quad & f(x_1,\ldots,x_n)\\
\text{thỏa mãn}\quad
&g_i(x_1,\ldots,x_n)\le0,
&&i=1,\ldots,m,\\
&h_j(x_1,\ldots,x_n)=0,
&&j=1,\ldots,r,\\
&x\in\mathcal D.
\end{aligned}
}
\]

Trong đó:

- \(x_1,\ldots,x_n\) là các biến quyết định.
- \(f\) là hàm mục tiêu.
- \(g_i\) và \(h_j\) mô tả ràng buộc.
- \(\mathcal D\) xác định miền và kiểu của các biến.

Có thể đưa một bất đẳng thức dạng \(g_i(x)\le b_i\) về dạng \(g_i(x)-b_i\le0\). Việc chuẩn hóa này giúp trình bày các mô hình theo cùng một cấu trúc.

## 6. Ví dụ hoàn chỉnh: phân bổ tác vụ để tối đa hóa giá trị

Một hệ thống có thể xử lý hai loại tác vụ A và B. Gọi:

- \(x\): số đơn vị tác vụ A.
- \(y\): số đơn vị tác vụ B.

Mỗi đơn vị A tạo ra 3 điểm giá trị, mỗi đơn vị B tạo ra 2 điểm. Tài nguyên CPU và bộ nhớ có giới hạn:

- Mỗi đơn vị A dùng 1 đơn vị CPU, mỗi đơn vị B dùng 1 đơn vị CPU; tổng không quá 4.
- Mỗi đơn vị A dùng 1 đơn vị của tài nguyên thứ hai, mỗi đơn vị B dùng 2 đơn vị; tổng không quá 6.
- Không thể xử lý số lượng âm.

Mô hình:

\[
\boxed{
\begin{aligned}
\max\quad & z=3x+2y\\
\text{thỏa mãn}\quad
&x+y\le4,\\
&x+2y\le6,\\
&x\ge0,\quad y\ge0.
\end{aligned}
}
\]

Biến quyết định là \(x,y\), hàm mục tiêu là \(z=3x+2y\), còn các bất đẳng thức tạo nên miền khả thi.

Nếu \(x,y\) là số tác vụ nguyên, cần bổ sung \(x,y\in\mathbb Z_{\ge0}\). Nếu mô hình xem chúng là lượng công việc có thể chia nhỏ, miền liên tục là phù hợp.

### 6.1. Kiểm tra một phương án

Xét phương án \((x,y)=(2,2)\):

\[
x+y=4\le4,\qquad
x+2y=6\le6.
\]

Vì \(x,y\ge0\), phương án này khả thi. Giá trị mục tiêu:

\[
z=3(2)+2(2)=10.
\]

Xét \((x,y)=(3,2)\):

\[
x+y=5>4.
\]

Phương án này vi phạm ràng buộc thứ nhất, nên không khả thi, dù giá trị mục tiêu bằng 13 lớn hơn 10.

Điểm quan trọng: chỉ so sánh hàm mục tiêu sau khi đã bảo đảm phương án thuộc miền khả thi.

## 7. Hình học của miền khả thi trong hai biến

Khi có hai biến thực \(x,y\), mỗi ràng buộc tuyến tính biểu diễn một nửa mặt phẳng hoặc một đường thẳng. Giao của tất cả các vùng này là miền khả thi.

Với mô hình ở phần trước:

\[
\begin{aligned}
x+y&\le4,\\
x+2y&\le6,\\
x&\ge0,\quad y\ge0,
\end{aligned}
\]

miền khả thi nằm trong góc phần tư thứ nhất và ở phía dưới hai đường thẳng.

Các giao điểm biên:

- Với trục \(x\): \(y=0\), nên \(x\le4\) và \(x\le6\); điểm xa nhất là \((4,0)\).
- Với trục \(y\): \(x=0\), nên \(y\le4\) và \(y\le3\); điểm xa nhất là \((0,3)\).
- Giao hai đường:
  \[
  \begin{cases}
  x+y=4,\\
  x+2y=6
  \end{cases}
  \Longrightarrow (x,y)=(2,2).
  \]

Các đỉnh của miền khả thi là

\[
(0,0),\quad(4,0),\quad(2,2),\quad(0,3).
\]

Đánh giá hàm mục tiêu tại các đỉnh:

| Đỉnh | \(z=3x+2y\) |
|---|---:|
| \((0,0)\) | 0 |
| \((4,0)\) | 12 |
| \((2,2)\) | 10 |
| \((0,3)\) | 6 |

Vì vậy, nghiệm tối ưu của mô hình liên tục là

\[
\boxed{x^*=4,\quad y^*=0,\quad z_{\max}=12.}
\]

Ví dụ này minh họa rằng nghiệm tối ưu không nhất thiết là giao điểm của mọi ràng buộc. Ta phải xét các phương án khả thi và đánh giá mục tiêu.

Với quy hoạch tuyến tính hai biến có miền khả thi là đa giác không rỗng và bị chặn, luôn tồn tại ít nhất một nghiệm tối ưu tại một đỉnh của đa giác. Nếu hàm mục tiêu song song với một cạnh tối ưu, có thể có nhiều nghiệm tối ưu trên cạnh đó.

## 8. Tính khả thi, tính bị chặn và sự tồn tại nghiệm tối ưu

Ba khái niệm này cần được phân biệt.

### 8.1. Miền khả thi rỗng

Một bài toán **không khả thi** (infeasible) nếu không tồn tại phương án nào thỏa mãn tất cả ràng buộc:

\[
\mathcal F=\varnothing.
\]

Ví dụ:

\[
x\le0,\qquad x\ge1.
\]

Không có số thực nào đồng thời thỏa mãn hai điều kiện, nên miền khả thi rỗng.

### 8.2. Hàm mục tiêu không bị chặn

Một bài toán tối đa hóa là **không bị chặn trên** nếu có thể tìm các phương án khả thi với giá trị mục tiêu lớn tùy ý. Ví dụ:

\[
\max x\quad\text{với }x\ge0.
\]

Miền khả thi không rỗng, nhưng hàm mục tiêu tăng vô hạn. Vì vậy không có giá trị tối đa hữu hạn.

Tương tự, bài toán tối thiểu hóa có thể không bị chặn dưới.

### 8.3. Có phương án khả thi nhưng chưa chắc đạt cực trị

Xét bài toán:

\[
\min x\quad\text{với }x>0.
\]

Miền khả thi không rỗng và giá trị mục tiêu có cận dưới là 0. Tuy nhiên, \(x=0\) không thuộc miền khả thi, nên không có điểm nào đạt giá trị nhỏ nhất. Infimum bằng 0 nhưng minimum không tồn tại.

Trong nhiều mô hình tối ưu thực tế, ràng buộc được viết bằng bất đẳng thức không nghiêm và miền khả thi đóng. Điều đó giúp tránh một số trường hợp không đạt cực trị, nhưng vẫn cần kiểm tra các điều kiện tồn tại nghiệm.

### 8.4. Điều kiện đủ để có nghiệm tối ưu

Một kết quả cơ bản từ giải tích và tô pô là: nếu miền khả thi \(\mathcal F\) không rỗng và compact (đóng, bị chặn trong không gian hữu hạn chiều), còn hàm mục tiêu \(f\) liên tục, thì \(f\) đạt cả giá trị nhỏ nhất và lớn nhất trên \(\mathcal F\).

Đây là hệ quả của định lý Weierstrass. Điều kiện compact là đủ, không phải điều kiện cần cho mọi bài toán cụ thể.

## 9. Nghiệm tối ưu toàn cục và cục bộ

Một phương án khả thi \(x^*\) là **nghiệm tối ưu toàn cục** của bài toán tối thiểu hóa nếu

\[
f(x^*)\le f(x)
\quad\text{với mọi }x\in\mathcal F.
\]

Với bài toán tối đa hóa, bất đẳng thức đảo chiều:

\[
f(x^*)\ge f(x)
\quad\text{với mọi }x\in\mathcal F.
\]

Một phương án là **nghiệm tối ưu cục bộ** nếu nó tối ưu so với các phương án khả thi đủ gần nó. Cụ thể, tồn tại \(\varepsilon>0\) sao cho điều kiện tối ưu đúng với mọi \(x\in\mathcal F\) thỏa mãn \(\|x-x^*\|<\varepsilon\).

Nghiệm tối ưu cục bộ có thể không phải nghiệm tối ưu toàn cục. Điều này thường gặp trong bài toán phi tuyến có nhiều cực trị.

### 9.1. Ví dụ có nhiều cực trị cục bộ

Xét hàm một biến

\[
f(x)=x^4-2x^2
\]

trên đoạn \([-2,2]\). Đạo hàm:

\[
f'(x)=4x^3-4x=4x(x^2-1).
\]

Các điểm dừng là \(x=-1,0,1\). Ta có:

\[
f(-1)=f(1)=-1,\qquad f(0)=0.
\]

Hai điểm \(-1\) và \(1\) là cực tiểu toàn cục trên đoạn, còn \(0\) là cực đại cục bộ. Ví dụ này cho thấy chỉ tìm một điểm dừng chưa đủ để xác định nghiệm tối ưu toàn cục.

### 9.2. Nhiều nghiệm tối ưu

Một bài toán có thể có nhiều phương án khác nhau cùng đạt giá trị mục tiêu tốt nhất. Chẳng hạn, nếu

\[
\max x+y
\]

với ràng buộc \(x+y\le1,\ x,y\ge0\), mọi điểm trên đoạn \(x+y=1\) trong góc phần tư thứ nhất đều tối ưu với giá trị 1.

Khi có nhiều nghiệm tối ưu, có thể cần thêm tiêu chí phụ để chọn phương án dễ triển khai, ít rủi ro hoặc công bằng hơn.

## 10. Lồi và vai trò trong tối ưu hóa

Một tập \(\mathcal F\) được gọi là **lồi** nếu với mọi \(x,y\in\mathcal F\) và mọi \(t\in[0,1]\),

\[
tx+(1-t)y\in\mathcal F.
\]

Nghĩa là đoạn thẳng nối hai điểm bất kỳ trong tập vẫn nằm hoàn toàn trong tập.

Một hàm \(f\) là **lồi** nếu

\[
f(tx+(1-t)y)
\le tf(x)+(1-t)f(y)
\]

với mọi \(x,y\) trong miền xác định và \(t\in[0,1]\). Hàm lõm thỏa mãn bất đẳng thức ngược lại.

Một tính chất rất hữu ích:

- Với bài toán tối thiểu hóa hàm lồi trên miền lồi, mọi cực tiểu cục bộ đều là cực tiểu toàn cục.
- Với bài toán tối đa hóa hàm lõm trên miền lồi, mọi cực đại cục bộ đều là cực đại toàn cục.

Nếu hàm lồi nghiêm ngặt trên miền lồi, nghiệm tối thiểu toàn cục nếu tồn tại sẽ là duy nhất.

Quy hoạch tuyến tính là trường hợp đặc biệt: hàm mục tiêu tuyến tính và miền khả thi được tạo bởi các ràng buộc tuyến tính. Miền khả thi của nó là một tập lồi.

## 11. Quy hoạch tuyến tính và các dạng bài toán khác

Dựa vào cấu trúc của hàm mục tiêu, ràng buộc và miền biến, ta thường phân biệt:

| Loại mô hình | Đặc điểm |
|---|---|
| Quy hoạch tuyến tính (LP) | Hàm mục tiêu và mọi ràng buộc đều tuyến tính; biến thường liên tục |
| Quy hoạch nguyên (IP) | Một số hoặc tất cả biến phải nhận giá trị nguyên |
| Quy hoạch nguyên nhị phân | Biến quyết định thuộc \(\{0,1\}\) |
| Quy hoạch phi tuyến (NLP) | Hàm mục tiêu hoặc ít nhất một ràng buộc là phi tuyến |
| Tối ưu lồi | Hàm mục tiêu và miền ràng buộc có cấu trúc lồi phù hợp với chiều tối ưu |

Một mô hình có hàm mục tiêu tuyến tính nhưng biến nguyên vẫn là quy hoạch nguyên, không phải quy hoạch tuyến tính liên tục theo nghĩa thông thường.

Ràng buộc nguyên hoặc nhị phân có thể làm miền khả thi rời rạc, không còn là một vùng liên tục. Khi đó, các kết quả hình học dành cho quy hoạch tuyến tính liên tục không thể áp dụng trực tiếp.

## 12. Ví dụ ứng dụng: chọn tính năng phần mềm trong giới hạn ngân sách

Một nhóm phát triển có \(n\) tính năng ứng viên. Tính năng \(i\) có:

- Giá trị dự kiến \(v_i\).
- Chi phí triển khai \(c_i\).
- Biến quyết định \(x_i\in\{0,1\}\), bằng 1 nếu chọn tính năng và 0 nếu không.

Ngân sách triển khai tối đa là \(B\). Mô hình chọn tập tính năng có tổng giá trị lớn nhất:

\[
\boxed{
\begin{aligned}
\max\quad &\sum_{i=1}^{n}v_ix_i\\
\text{thỏa mãn}\quad
&\sum_{i=1}^{n}c_ix_i\le B,\\
&x_i\in\{0,1\},\quad i=1,\ldots,n.
\end{aligned}
}
\]

Nếu tính năng A yêu cầu tính năng B phải được chọn, ta thêm:

\[
x_A\le x_B.
\]

Nếu hai tính năng không thể cùng triển khai:

\[
x_A+x_B\le1.
\]

Nếu cần chọn ít nhất một tính năng:

\[
\sum_{i=1}^{n}x_i\ge1.
\]

Mô hình này cho thấy biến quyết định nhị phân có thể biểu diễn trực tiếp quyết định lựa chọn, còn ràng buộc biến quy tắc nghiệp vụ thành công thức.

## 13. Phân biệt dữ liệu đầu vào và biến quyết định

Một mô hình rõ ràng phải tách **tham số đã biết** khỏi **biến cần tìm**.

Ví dụ trong bài toán phân bổ tài nguyên:

| Ký hiệu | Ý nghĩa | Vai trò |
|---|---|---|
| \(x_i\) | Lượng tài nguyên cấp cho dịch vụ \(i\) | Biến quyết định |
| \(c_i\) | Chi phí trên mỗi đơn vị tài nguyên | Tham số |
| \(B\) | Ngân sách tổng | Tham số |
| \(v_i\) | Giá trị trên mỗi đơn vị | Tham số |
| \(x_i\ge0\) | Tài nguyên không âm | Ràng buộc miền |
| \(\sum c_ix_i\le B\) | Tổng chi phí không vượt ngân sách | Ràng buộc |

Tham số được cung cấp bởi dữ liệu hoặc giả thiết bài toán. Biến quyết định là những giá trị thuật toán tối ưu hóa phải chọn.

Nếu nhầm tham số thành biến, mô hình có thể cho phép người giải thay đổi cả những dữ liệu thực tế không thể kiểm soát, dẫn đến kết quả vô nghĩa.

## 14. Quy trình xây dựng mô hình tối ưu hóa

Khi chuyển một tình huống thực tế thành mô hình toán học, có thể làm theo các bước:

1. **Xác định mục tiêu:** muốn tăng đại lượng nào hoặc giảm đại lượng nào? Xác định rõ đơn vị và cách đo.
2. **Chọn biến quyết định:** mỗi biến phải biểu diễn một lựa chọn có thể kiểm soát; ghi rõ đơn vị và miền giá trị.
3. **Thu thập tham số:** tách dữ liệu đã biết khỏi các đại lượng cần tìm.
4. **Viết hàm mục tiêu:** biểu diễn tiêu chí cần tối ưu bằng công thức theo biến quyết định.
5. **Viết ràng buộc:** chuyển giới hạn tài nguyên, quy tắc nghiệp vụ và điều kiện logic thành phương trình hoặc bất phương trình.
6. **Xác định miền khả thi:** kết hợp mọi ràng buộc và miền của biến.
7. **Kiểm tra một vài phương án:** thử thay giá trị vào để phát hiện sai dấu, sai đơn vị hoặc thiếu điều kiện.
8. **Phân tích tính khả thi và bị chặn:** kiểm tra có phương án nào tồn tại và hàm mục tiêu có thể tăng hoặc giảm vô hạn hay không.
9. **Chọn phương pháp giải:** dựa trên cấu trúc tuyến tính, phi tuyến, liên tục, nguyên hoặc nhị phân.
10. **Diễn giải nghiệm:** chuyển kết quả toán học thành quyết định thực tế, kiểm tra lại các ràng buộc và giả thiết.

Mô hình tốt cần phản ánh đúng mục tiêu và các giới hạn quan trọng. Một nghiệm tối ưu của mô hình chỉ có ý nghĩa trong phạm vi các giả thiết đã đưa vào.

## 15. Những nhầm lẫn thường gặp

- **Nhầm biến quyết định với tham số:** biến là thứ cần chọn; tham số là dữ liệu đầu vào được xem là đã biết.
- **Chỉ viết hàm mục tiêu mà quên ràng buộc:** phương án có giá trị mục tiêu cao nhưng vi phạm giới hạn không phải nghiệm hợp lệ.
- **Không xác định miền biến:** số máy chủ không thể là số thực tùy ý; quyết định bật/tắt cần biến nhị phân.
- **Nhầm miền khả thi với tập nghiệm tối ưu:** miền khả thi chứa mọi phương án hợp lệ; nghiệm tối ưu chỉ là phương án đạt giá trị tốt nhất.
- **Cho rằng mọi bài toán đều có nghiệm tối ưu:** miền khả thi có thể rỗng, mục tiêu có thể không bị chặn hoặc cực trị không đạt được.
- **Nhầm tối ưu cục bộ với tối ưu toàn cục:** điểm tốt trong lân cận chưa chắc tốt nhất trên toàn miền.
- **Bỏ qua đơn vị:** các đại lượng trong hàm mục tiêu hoặc ràng buộc phải được kết hợp có ý nghĩa.
- **Dùng mô hình liên tục cho quyết định rời rạc:** nghiệm phân số có thể không triển khai được nếu biến đếm đối tượng phải là số nguyên.
- **Tối ưu một đại lượng nhưng quên tác động phụ:** nếu cần cân bằng nhiều mục tiêu, phải mô hình hóa đánh đổi hoặc bổ sung ràng buộc thích hợp.

## 16. Bài tập tự kiểm tra

**Bài 1.** Một hệ thống xử lý hai loại tác vụ. Mỗi tác vụ A tạo 5 điểm giá trị và dùng 2 đơn vị CPU; mỗi tác vụ B tạo 3 điểm giá trị và dùng 1 đơn vị CPU. Tổng CPU không quá 10. Gọi \(x,y\) là số tác vụ A và B. Hãy viết mô hình tối đa hóa giá trị, đồng thời xác định miền của biến nếu tác vụ không thể chia nhỏ.

**Bài 2.** Với mô hình ở Bài 1, kiểm tra phương án \((x,y)=(3,4)\) có khả thi không. Nếu khả thi, tính giá trị mục tiêu.

**Bài 3.** Một dự án có ba tính năng với chi phí lần lượt 4, 3, 5 và giá trị lần lượt 8, 6, 10. Ngân sách tối đa là 8. Đặt biến nhị phân và viết mô hình chọn tính năng tối đa hóa giá trị.

**Bài 4.** Giải thích sự khác nhau giữa miền khả thi rỗng và bài toán có miền khả thi nhưng hàm mục tiêu không bị chặn trên.

**Bài 5.** Xét bài toán \(\min x\) với \(x>0\). Bài toán có phương án khả thi không? Có nghiệm tối ưu không? Giá trị infimum là bao nhiêu?

**Bài 6.** Phân biệt nghiệm tối ưu cục bộ và toàn cục. Vì sao tối ưu lồi có vai trò quan trọng?

**Bài 7.** Một biến biểu diễn số máy chủ được khởi tạo. Nên chọn miền liên tục, nguyên hay nhị phân? Giải thích.

**Đáp án kiểm tra:**

- Bài 1: Mô hình là

\[
\begin{aligned}
\max\quad &z=5x+3y\\
\text{thỏa mãn}\quad
&2x+y\le10,\\
&x,y\in\mathbb Z_{\ge0}.
\end{aligned}
\]

- Bài 2: Với \((3,4)\), mức CPU là \(2(3)+4=10\), không vượt giới hạn. Phương án khả thi và giá trị mục tiêu là \(5(3)+3(4)=27\).

- Bài 3: Gọi \(x_i=1\) nếu chọn tính năng \(i\), bằng 0 nếu không. Mô hình:

\[
\begin{aligned}
\max\quad &8x_1+6x_2+10x_3\\
\text{thỏa mãn}\quad
&4x_1+3x_2+5x_3\le8,\\
&x_1,x_2,x_3\in\{0,1\}.
\end{aligned}
\]

- Bài 4: Miền khả thi rỗng nghĩa là không có phương án thỏa tất cả ràng buộc. Bài toán không bị chặn trên có ít nhất một phương án khả thi nhưng có thể tạo ra giá trị mục tiêu lớn tùy ý, nên không có cực đại hữu hạn.

- Bài 5: Có phương án khả thi vì mọi \(x>0\) đều hợp lệ. Không có giá trị nhỏ nhất đạt được vì 0 không thuộc miền. Infimum bằng 0.

- Bài 6: Nghiệm cục bộ chỉ tốt nhất trong một lân cận; nghiệm toàn cục tốt nhất trên toàn miền khả thi. Với bài toán tối thiểu hóa hàm lồi trên miền lồi, mọi cực tiểu cục bộ đều là cực tiểu toàn cục, giúp việc tìm và kiểm chứng nghiệm đáng tin cậy hơn.

- Bài 7: Nên dùng biến nguyên không âm vì số máy chủ là số lượng rời rạc có thể là 0, 1, 2, ... Nếu chỉ mô hình hóa quyết định có triển khai một cụm máy chủ cố định hay không, biến nhị phân có thể phù hợp.

Một mô hình tối ưu hóa rõ ràng phải xác định được ta được quyền chọn gì, muốn tối ưu đại lượng nào và những giới hạn nào phải được tuân thủ. Biến quyết định mô tả lựa chọn, hàm mục tiêu đo chất lượng phương án, còn miền khả thi loại bỏ các phương án không hợp lệ. Ba thành phần này tạo nền tảng để học các phương pháp tối ưu hóa tuyến tính, nguyên và phi tuyến.
