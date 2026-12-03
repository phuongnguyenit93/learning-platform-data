# Phân tích bằng cận dưới của tối ưu và cách tính phần chi phí dư

Trong bài toán tối ưu hóa, ta thường biết chi phí của lời giải mình tìm được nhưng không biết chính xác chi phí tối ưu. Một **cận dưới hợp lệ** giúp định lượng khoảng cách còn có thể tồn tại giữa lời giải hiện tại và tối ưu.

Với bài toán tối thiểu hóa, gọi \(A\) là chi phí của một lời giải khả thi, \(OPT\) là chi phí tối ưu và \(LB\) là cận dưới hợp lệ. Ta có:

\[
\boxed{LB\le OPT\le A.}
\]

Từ đó, phần chi phí dư so với cận dưới là:

\[
A-LB.
\]

Đây là một đại lượng có thể tính được. Nó chặn trên khoảng cách cộng thực sự \(A-OPT\), bởi vì:

\[
\boxed{0\le A-OPT\le A-LB.}
\]

Nếu \(LB>0\), ta còn có cận cho tỷ lệ xấp xỉ:

\[
\boxed{\frac{A}{OPT}\le\frac{A}{LB}.}
\]

Bài học này giải thích cách xây dựng cận dưới, cách tính và diễn giải phần chi phí dư, cách dùng cận để chứng nhận chất lượng lời giải, cùng các trường hợp cận yếu hoặc bằng 0 khiến kết luận bị hạn chế.

## 1. Bài toán tối ưu hóa và ba đại lượng cần phân biệt

Xét một bài toán tối thiểu hóa. Với đầu vào \(I\), tập lời giải khả thi được ký hiệu là \(\mathcal{F}(I)\). Mỗi lời giải \(S\) có chi phí \(c(S)\), và mục tiêu là tìm:

\[
OPT(I)=\min_{S\in\mathcal{F}(I)}c(S).
\]

Ta thường có một thuật toán trả về lời giải khả thi \(S_A\). Đặt:

\[
A=c(S_A).
\]

Vì \(S_A\) khả thi, tối ưu không thể có chi phí lớn hơn lời giải đó:

\[
OPT\le A.
\]

Nếu ta xây dựng được một cận dưới hợp lệ \(LB\), nghĩa là mọi lời giải khả thi đều có chi phí ít nhất \(LB\), thì:

\[
LB\le OPT.
\]

Kết hợp hai bất đẳng thức:

\[
LB\le OPT\le A.
\]

Ba đại lượng này có vai trò khác nhau:

| Ký hiệu | Ý nghĩa | Có biết chính xác không? |
|---|---|---|
| \(A\) | Chi phí lời giải khả thi đang có | Thường tính trực tiếp được |
| \(OPT\) | Chi phí tốt nhất có thể đạt | Thường chưa biết |
| \(LB\) | Cận dưới đã chứng minh cho tối ưu | Tính hoặc chứng minh được |

Không được gọi chi phí của một lời giải bất kỳ là cận dưới. Với bài toán tối thiểu hóa, lời giải khả thi cho ta cận trên \(OPT\), còn cận dưới phải chứng minh rằng không lời giải nào có thể tốt hơn một ngưỡng đã nêu.

## 2. Phần chi phí dư so với cận dưới

Định nghĩa phần chi phí dư so với cận dưới:

\[
\boxed{E_{LB}=A-LB.}
\]

Vì \(LB\le OPT\le A\), đại lượng này không âm. Nó cho biết lời giải hiện tại còn cách cận dưới bao xa.

Khoảng cách cộng thực sự tới tối ưu là:

\[
E_{OPT}=A-OPT.
\]

Ta có phân rã:

\[
\boxed{
A-LB=(A-OPT)+(OPT-LB).
}
\]

Trong đó:

- \(A-OPT\) là phần chi phí thuật toán còn cao hơn tối ưu.
- \(OPT-LB\) là khoảng trống giữa tối ưu thật và cận dưới.

Do đó, \(A-LB\) gồm cả sai lệch của lời giải và độ yếu của cận dưới. Nó thường lớn hơn khoảng cách thực sự \(A-OPT\), nên là một ước lượng bảo thủ.

Từ phân rã trên:

\[
0\le A-OPT\le A-LB.
\]

Nếu \(A-LB=0\), ta có \(A=LB\). Do \(LB\le OPT\le A\), bắt buộc:

\[
\boxed{A=OPT=LB.}
\]

Vì vậy, khi chi phí lời giải khả thi trùng với một cận dưới hợp lệ, ta đã chứng minh được lời giải tối ưu.

## 3. Ví dụ số: chi phí 96 và cận dưới 80

Giả sử một thuật toán tìm được lời giải khả thi có chi phí:

\[
A=96.
\]

Một lập luận độc lập chứng minh mọi lời giải đều có chi phí ít nhất:

\[
LB=80.
\]

Ta chưa biết \(OPT\), nhưng biết:

\[
80\le OPT\le96.
\]

Phần chi phí dư so với cận dưới:

\[
E_{LB}=96-80=16.
\]

Vì thế khoảng cách cộng thực sự tới tối ưu không vượt quá 16:

\[
0\le96-OPT\le16.
\]

Nếu sau này biết \(OPT=90\), khoảng cách thực sự là \(96-90=6\). Phần dư 16 vẫn là một cận trên hợp lệ, nhưng chưa chặt.

Nếu cận dưới được cải thiện từ 80 lên 92 trong khi lời giải vẫn có chi phí 96, ta có:

\[
E_{LB}=96-92=4.
\]

Cận mới chứng nhận lời giải gần tối ưu hơn nhiều, dù bản thân lời giải khả thi chưa thay đổi.

## 4. Từ phần dư đến tỷ lệ xấp xỉ

Với bài toán tối thiểu hóa có chi phí không âm và \(LB>0\), tỷ lệ giữa lời giải hiện tại và tối ưu là:

\[
\rho=\frac{A}{OPT}.
\]

Do \(OPT\ge LB>0\), suy ra:

\[
\boxed{\rho=\frac{A}{OPT}\le\frac{A}{LB}.}
\]

Đặt:

\[
\rho_{LB}=\frac{A}{LB}.
\]

Đây là một cận trên có thể tính được cho tỷ lệ xấp xỉ thực tế.

Ta cũng có thể viết theo phần dư:

\[
\frac{A}{LB}
=
1+\frac{A-LB}{LB}.
\]

Vì vậy:

\[
\boxed{
\frac{A}{OPT}-1
\le
\frac{A-LB}{LB}.
}
\]

Vế trái là sai số tương đối thực sự so với tối ưu; vế phải là cận trên suy ra từ cận dưới.

Nếu \(A/LB\le1.1\), ta biết lời giải có chi phí không quá 1,1 lần tối ưu, tức bảo đảm tỷ lệ xấp xỉ 1,1. Nếu \(A/LB\le1+\varepsilon\), ta có bảo đảm sai số tương đối không quá \(\varepsilon\).

## 5. Cận dưới bằng 0 và cận dưới quá yếu

Nếu \(LB=0\), biểu thức \(A/LB\) không xác định. Khi đó không thể suy ra một tỷ lệ xấp xỉ hữu ích từ cận này.

Ví dụ, một bài toán có thể có tối ưu bằng 0 trên một số đầu vào. Trong trường hợp ấy, tỷ lệ \(A/OPT\) cũng không xác định nếu \(OPT=0\), dù khoảng cách cộng \(A-OPT\) vẫn có ý nghĩa.

Nếu \(LB\) dương nhưng quá nhỏ, tỷ lệ \(A/LB\) có thể rất lớn. Điều này không nhất thiết có nghĩa lời giải kém; có thể cận dưới chưa đủ mạnh.

Ví dụ:

\[
A=100,\qquad LB=10
\]

cho cận tỷ lệ 10. Nếu tìm được cận dưới mạnh hơn \(LB=90\), cận tỷ lệ giảm xuống \(100/90\approx1.111\).

Vì thế, chất lượng của chứng nhận phụ thuộc cả vào lời giải khả thi lẫn độ mạnh của cận dưới.

## 6. Xây dựng cận dưới bằng cách nới lỏng ràng buộc

Một cách phổ biến để tạo cận dưới là **nới lỏng bài toán** (relaxation).

Giả sử bài toán gốc là:

\[
OPT=\min\{c(x):x\in\mathcal{F}\}.
\]

Ta xây dựng một miền khả thi rộng hơn \(\mathcal{R}\) sao cho:

\[
\mathcal{F}\subseteq\mathcal{R}.
\]

Vì bài toán nới lỏng cho phép nhiều nghiệm hơn, giá trị tối ưu của nó không thể lớn hơn tối ưu bài toán gốc:

\[
\boxed{
LB=\min\{c(x):x\in\mathcal{R}\}\le OPT.
}
\]

Ví dụ, nếu bài toán gốc yêu cầu biến nhị phân \(x_i\in\{0,1\}\), ta có thể nới thành \(0\le x_i\le1\). Bài toán mới có thêm nghiệm phân số, nên giá trị tối ưu của bài toán tối thiểu hóa chỉ có thể giảm hoặc giữ nguyên.

Cận từ relaxation hợp lệ khi:

- Mọi nghiệm gốc đều nằm trong miền nới lỏng.
- Hàm mục tiêu được giữ tương ứng.
- Bài toán nới lỏng được giải tối ưu hoặc có một chứng nhận cận dưới hợp lệ cho nghiệm của nó.

Nếu chỉ tìm được một nghiệm khả thi của bài toán nới lỏng, với bài toán tối thiểu hóa nghiệm đó tạo cận trên cho giá trị tối ưu của relaxation, không tự động tạo cận dưới cho \(OPT\). Cần phân biệt giá trị tối ưu relaxation với chi phí của một nghiệm bất kỳ trong miền nới lỏng.

## 7. Cận dưới từ quy hoạch tuyến tính và bài toán đối ngẫu

Khi relaxation là quy hoạch tuyến tính (LP), bài toán đối ngẫu có thể cung cấp chứng nhận cận dưới.

Với một bài toán tối thiểu hóa ở dạng chuẩn thích hợp:

\[
\begin{aligned}
\min\quad & c^\top x\\
\text{với}\quad & Ax\ge b,\\
&x\ge0,
\end{aligned}
\]

bài toán đối ngẫu là:

\[
\begin{aligned}
\max\quad & b^\top y\\
\text{với}\quad & A^\top y\le c,\\
&y\ge0.
\end{aligned}
\]

Theo tính đối ngẫu yếu, mọi nghiệm đối ngẫu khả thi \(y\) cho:

\[
b^\top y\le c^\top x
\]

với mọi nghiệm nguyên thủy khả thi \(x\). Vì mọi nghiệm của bài toán gốc cũng là nghiệm khả thi của relaxation LP, ta có:

\[
\boxed{b^\top y\le LB_{LP}\le OPT.}
\]

Do đó, chỉ cần tìm một nghiệm đối ngẫu khả thi, ta đã có một cận dưới. Không nhất thiết phải giải đối ngẫu đến tối ưu mới có cận, dù nghiệm đối ngẫu tốt hơn có thể cho cận mạnh hơn.

Khi dùng bộ giải số, cần kiểm tra sai số làm tròn và mức khả thi của các ràng buộc trước khi coi giá trị đối ngẫu là chứng nhận toán học chính xác.

## 8. Ví dụ: cận LP cho bài toán Vertex Cover

Với đồ thị vô hướng \(G=(V,E)\), bài toán Vertex Cover tìm tập đỉnh nhỏ nhất sao cho mỗi cạnh có ít nhất một đầu mút được chọn.

Dùng biến nhị phân:

\[
x_v=
\begin{cases}
1,&\text{nếu chọn đỉnh }v,\\
0,&\text{nếu không chọn}.
\end{cases}
\]

Mô hình nguyên:

\[
\begin{aligned}
\min\quad &\sum_{v\in V}x_v\\
\text{với}\quad &x_u+x_v\ge1
&&\forall (u,v)\in E,\\
&x_v\in\{0,1\}.
\end{aligned}
\]

Nới lỏng điều kiện nguyên thành:

\[
x_v\ge0.
\]

Bài toán LP nới lỏng có thể chọn giá trị phân số. Với hàm mục tiêu không âm, luôn có thể chọn nghiệm tối ưu thỏa \(x_v\le1\), nên không cần thêm cận trên này trong mô hình LP. Do đó:

\[
OPT_{LP}\le OPT_{VC}.
\]

Bài toán đối ngẫu tương ứng có dạng:

\[
\begin{aligned}
\max\quad &\sum_{e\in E}y_e\\
\text{với}\quad
&\sum_{e\ni v}y_e\le1
&&\forall v\in V,\\
&y_e\ge0.
\end{aligned}
\]

Mỗi nghiệm \(y\) khả thi cho một cận dưới của kích thước Vertex Cover tối ưu.

**Ví dụ đồ thị tam giác:** có ba đỉnh và ba cạnh. Đặt:

\[
y_e=\frac12
\]

cho mỗi cạnh. Tại mỗi đỉnh có đúng hai cạnh kề, nên tổng biến đối ngẫu tại đỉnh bằng \(1/2+1/2=1\), thỏa ràng buộc. Giá trị mục tiêu đối ngẫu:

\[
LB=\frac12+\frac12+\frac12=1.5.
\]

Vì kích thước Vertex Cover là số nguyên, ta còn biết:

\[
OPT_{VC}\ge\lceil1.5\rceil=2.
\]

Chọn hai đỉnh bất kỳ tạo thành một Vertex Cover có chi phí \(A=2\). Khi đó:

\[
2\le OPT_{VC}\le2.
\]

Suy ra \(OPT_{VC}=2\), và lời giải đã chứng minh là tối ưu. Ví dụ này cho thấy một cận dưới phân số vẫn hữu ích; khi biết mục tiêu nguyên, có thể làm tròn cận theo hướng an toàn.

## 9. Cận dưới từ cấu trúc tổ hợp

Không phải lúc nào cũng cần giải LP. Nhiều bài toán có cận dưới từ các tính chất tổ hợp.

Ví dụ, trong Vertex Cover, một matching là tập các cạnh đôi một không chung đỉnh. Mỗi cạnh trong matching cần ít nhất một đầu mút được chọn, và vì các cạnh không chung đỉnh nên các lựa chọn này phải là các đỉnh khác nhau.

Nếu matching có \(q\) cạnh, mọi Vertex Cover cần ít nhất \(q\) đỉnh:

\[
\boxed{OPT_{VC}\ge |M|.}
\]

Một matching lớn tạo cận dưới mạnh. Matching cực đại hoặc matching lớn có thể được tìm bằng thuật toán hiệu quả; tuy nhiên, matching cực đại theo inclusion không nhất thiết là matching có số cạnh lớn nhất. Bất kỳ matching nào cũng cho cận dưới hợp lệ, nhưng matching lớn hơn thường cho cận mạnh hơn.

Các cận tổ hợp khác có thể dựa trên:

- Số lượng yêu cầu bắt buộc phải được phục vụ.
- Các tập con hoặc tài nguyên đôi một không thể dùng chung.
- Số cạnh rời nhau cần được phủ.
- Số nhóm độc lập mà một lời giải phải xử lý.
- Số phép toán hoặc bước không thể gộp theo các ràng buộc của bài toán.

Khi cộng các cận từ nhiều phần, cần kiểm tra chúng có đếm trùng cùng một chi phí hay không. Không được cộng hai cận riêng một cách tùy ý nếu cùng một lựa chọn trong lời giải có thể đồng thời đáp ứng cả hai yêu cầu.

## 10. Dùng nhiều cận dưới để cải thiện chứng nhận

Giả sử ta có nhiều cận dưới hợp lệ cho cùng một bài toán:

\[
LB_1\le OPT,\quad
LB_2\le OPT,\quad\ldots,\quad
LB_r\le OPT.
\]

Khi đó:

\[
\boxed{
LB=\max\{LB_1,LB_2,\ldots,LB_r\}\le OPT.
}
\]

Lấy giá trị lớn nhất trong các cận dưới vẫn giữ tính hợp lệ và cho cận mạnh nhất trong số các cận đang có.

Ví dụ:

\[
LB_1=72,\quad LB_2=81,\quad LB_3=78.
\]

Ta dùng \(LB=81\). Nếu lời giải khả thi có \(A=90\), phần dư là:

\[
A-LB=90-81=9.
\]

Cận tỷ lệ:

\[
\frac{A}{OPT}\le\frac{90}{81}\approx1.111.
\]

Cần phân biệt lấy max của các cận dưới với phép cộng. Chỉ cộng được khi có chứng minh rằng các thành phần chi phí được đếm trên những phần rời nhau hoặc một phép phân rã hợp lệ của mục tiêu.

## 11. Phần dư có thể đo cả chất lượng thuật toán và độ yếu của cận

Từ phân rã:

\[
A-LB=(A-OPT)+(OPT-LB),
\]

ta thấy phần dư có hai nguồn:

1. Thuật toán chưa tìm được lời giải tối ưu.
2. Cận dưới chưa tiến sát tối ưu.

Nếu \(A-LB\) lớn, chưa thể kết luận thuật toán kém. Có thể lời giải đã gần tối ưu nhưng cận dưới quá yếu.

Nếu \(A-LB\) nhỏ, ta có chứng nhận mạnh rằng lời giải gần tối ưu, ngay cả khi chưa biết \(OPT\).

Khi so sánh hai thuật toán, nên xem cả chi phí khả thi \(A\) lẫn cận dưới \(LB\). Một thuật toán có \(A\) nhỏ hơn thường tốt hơn, nhưng nếu các cận dưới được tính bằng những phương pháp khác nhau, cần bảo đảm chúng đều hợp lệ và được tính trên cùng đầu vào, cùng hàm mục tiêu.

## 12. Ví dụ tính phần dư và tỷ lệ xấp xỉ

Giả sử một bài toán tối thiểu hóa có:

\[
LB=120,\qquad A=132.
\]

Khi đó:

\[
E_{LB}=132-120=12.
\]

Khoảng cách cộng thực sự tới tối ưu không vượt 12:

\[
0\le132-OPT\le12.
\]

Tỷ lệ xấp xỉ được chứng nhận:

\[
\frac{A}{OPT}
\le
\frac{132}{120}
=1.1.
\]

Vì vậy, thuật toán có bảo đảm không quá 1,1 lần tối ưu trên đầu vào này. Điều đó tương đương với sai số tương đối không vượt 10% theo định nghĩa:

\[
\frac{A-OPT}{OPT}\le0.1.
\]

Lưu ý rằng đây là chứng nhận cho đầu vào cụ thể đang xét. Muốn chứng minh một thuật toán là \(\rho\)-approximation trên mọi đầu vào, cần chứng minh bất đẳng thức tương ứng cho mọi đầu vào hợp lệ, không chỉ tính một ví dụ.

## 13. Trường hợp tối đa hóa dùng cận trên

Với bài toán tối đa hóa, chiều bất đẳng thức đảo lại. Gọi \(A\) là giá trị của một lời giải khả thi, \(OPT\) là giá trị tối ưu và \(UB\) là cận trên hợp lệ. Ta có:

\[
\boxed{A\le OPT\le UB.}
\]

Phần dư so với cận trên:

\[
E_{UB}=UB-A.
\]

Khoảng cách cộng thực sự:

\[
OPT-A\le UB-A.
\]

Nếu \(A=UB\), lời giải khả thi đạt đúng tối ưu.

Nếu \(A>0\), tỷ lệ tối ưu so với lời giải hiện tại được chặn:

\[
\frac{OPT}{A}\le\frac{UB}{A}.
\]

Ví dụ, một lời giải có giá trị \(A=75\), trong khi cận trên là \(UB=80\). Ta biết tối ưu nằm trong đoạn \([75,80]\), và khoảng cách cộng không vượt quá 5.

Đừng dùng cận dưới cho bài toán tối đa hóa hoặc cận trên cho bài toán tối thiểu hóa nếu chưa đổi đúng chiều của mục tiêu.

## 14. Cận dưới cho tối ưu khác với cận dưới độ phức tạp chạy

Hai loại cận dưới thường bị nhầm:

**Cận dưới của giá trị tối ưu** nói về chất lượng tốt nhất có thể của lời giải cho một đầu vào:

\[
LB(I)\le OPT(I).
\]

Ví dụ, mọi Vertex Cover của một đồ thị phải có ít nhất \(|M|\) đỉnh nếu \(M\) là một matching.

**Cận dưới độ phức tạp** nói về tài nguyên mà mọi thuật toán trong một mô hình tính toán cần dùng khi giải bài toán:

\[
T(n)\in\Omega(g(n)).
\]

Ví dụ, sắp xếp bằng so sánh cần \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất.

Một kết quả \(\Omega(n\log n)\) về thời gian chạy không tự động cho ta cận dưới của giá trị mục tiêu \(OPT(I)\). Ngược lại, một cận dưới của chi phí tối ưu không tự động cho biết thuật toán cần bao nhiêu thời gian để tìm lời giải.

Khi viết phân tích, cần nêu rõ đại lượng đang được chặn: giá trị mục tiêu, số phép toán, thời gian, bộ nhớ hay một tài nguyên khác.

## 15. Cách dùng cận dưới trong quy trình tối ưu hóa

Một quy trình thực tế để đánh giá lời giải gần tối ưu:

1. **Định nghĩa hàm mục tiêu:** xác định rõ chi phí hoặc giá trị cần tối ưu.
2. **Tìm lời giải khả thi:** chạy thuật toán và tính \(A\) cho bài toán tối thiểu hóa.
3. **Xây dựng cận dưới:** dùng relaxation, đối ngẫu, matching, đếm hoặc ràng buộc cấu trúc.
4. **Kiểm tra tính hợp lệ:** chứng minh \(LB\le OPT\) trên đúng đầu vào và đúng mô hình.
5. **Tính phần dư:** \(E_{LB}=A-LB\).
6. **Tính cận tỷ lệ:** nếu \(LB>0\), tính \(A/LB\).
7. **Cải thiện cận:** thử các relaxation hoặc chứng nhận khác và lấy max của những cận hợp lệ.
8. **Cải thiện lời giải:** tìm nghiệm khả thi tốt hơn để giảm \(A\).
9. **Dừng khi chứng nhận đủ mạnh:** nếu \(A=LB\), đã chứng minh tối ưu; nếu \(A/LB\le1+\varepsilon\), đã có chứng nhận tỷ lệ.
10. **Báo cáo giới hạn:** nêu rõ cận áp dụng cho một đầu vào hay toàn bộ lớp đầu vào.

Việc cải thiện lời giải và cải thiện cận dưới là hai hướng độc lập. Ta có thể làm một trong hai hoặc cả hai để thu hẹp khoảng cách giữa cận và nghiệm hiện tại.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chi phí của lời giải hiện tại là cận dưới cho tối ưu. | Với bài toán tối thiểu hóa, lời giải khả thi tạo cận trên \(OPT\), không phải cận dưới. |
| \(A-LB\) chính là khoảng cách thực sự \(A-OPT\). | \(A-LB\) là cận trên bảo thủ; nó còn bao gồm khoảng trống \(OPT-LB\). |
| Cận dưới yếu chứng minh thuật toán kém. | Cận yếu có thể làm chứng nhận lỏng dù lời giải đã gần tối ưu. |
| Có \(LB\) là luôn tính được tỷ lệ xấp xỉ. | Cần \(LB>0\); nếu \(LB=0\), tỷ lệ \(A/LB\) không hữu ích. |
| Có thể cộng tất cả các cận dưới riêng lẻ. | Thông thường chỉ lấy max; chỉ cộng khi có chứng minh các thành phần không đếm trùng. |
| Nghiệm khả thi của LP relaxation là cận dưới. | Với bài toán tối thiểu hóa, nghiệm khả thi LP tạo cận trên cho tối ưu LP; cần tối ưu LP hoặc chứng nhận đối ngẫu khả thi để có cận dưới. |
| \(A/LB\le1.1\) chỉ là kết quả thực nghiệm. | Nếu \(A\) khả thi và \(LB\) hợp lệ, đây là chứng nhận toán học cho đầu vào đó. |
| Cận dưới giá trị tối ưu giống cận dưới thời gian chạy. | Một cận chặn giá trị mục tiêu, cận kia chặn tài nguyên tính toán. |
| Cận dưới cho một đầu vào chứng minh tỷ lệ xấp xỉ trên mọi đầu vào. | Muốn có bảo đảm toàn cục cần chứng minh cận và bất đẳng thức cho mọi đầu vào hợp lệ. |
| Nếu \(A=LB\), vẫn có thể tồn tại lời giải tốt hơn. | Khi \(LB\le OPT\le A=LB\), ta có \(OPT=A=LB\), nên lời giải đã tối ưu. |

Với bài toán tối thiểu hóa, hãy tìm một lời giải khả thi có chi phí \(A\) và một cận dưới hợp lệ \(LB\), rồi dùng chuỗi \(LB\le OPT\le A\). Phần dư \(A-LB\) chặn trên sai lệch cộng thực sự, còn \(A/LB\) chặn trên tỷ lệ xấp xỉ khi \(LB>0\). Cận dưới càng mạnh thì chứng nhận càng chặt; nếu \(A=LB\), tính tối ưu được chứng minh. Với bài toán tối đa hóa, dùng cận trên \(UB\) và chuỗi \(A\le OPT\le UB\).
