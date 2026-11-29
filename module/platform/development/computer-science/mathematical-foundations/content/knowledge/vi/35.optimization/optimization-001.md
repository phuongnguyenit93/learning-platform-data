# Biến quyết định, hàm mục tiêu và miền khả thi

Một bài toán tối ưu không chỉ là yêu cầu “tìm giá trị nhỏ nhất” hoặc “chọn phương án tốt nhất”. Trước hết phải xác định ta được chọn những gì, thế nào là tốt hơn và những lựa chọn nào được cho phép. Ba thành phần tương ứng là **biến quyết định**, **hàm mục tiêu** và **miền khả thi**.

Một thuật toán có thể giải đúng một mô hình nhưng mô hình vẫn mô tả sai yêu cầu ban đầu. Bài học tập trung vào cách xây dựng và đọc mô hình: giữ rõ biến với dữ liệu, điều kiện bắt buộc với sở thích, cùng sự khác nhau giữa tìm một phương án hợp lệ và chứng minh phương án đó tối ưu.

## 1. Dạng tổng quát của một bài toán tối ưu

Một bài toán tối thiểu hóa có thể viết:

\[
\boxed{\min_{x\in\mathcal F}f(x),}
\]

trong đó:

- \(x\) là vectơ biến quyết định.
- \(f(x)\) là hàm mục tiêu dùng để so sánh các phương án.
- \(\mathcal F\) là miền khả thi, chứa mọi phương án được phép.

Với bài toán tối đa hóa, thay \(\min\) bằng \(\max\). Một dạng ràng buộc thường gặp là:

\[
\begin{aligned}
\min_x\quad &f(x),\\
\text{với}\quad &g_i(x)\le0,\quad i=1,\ldots,p,\\
&h_j(x)=0,\quad j=1,\ldots,q,\\
&x\in X.
\end{aligned}
\]

Tập \(X\) chứa điều kiện kiểu biến, chẳng hạn số thực, số nguyên, nhị phân hoặc các cận đơn giản. Miền khả thi là giao của tất cả điều kiện đó.

Các phương án ngoài \(\mathcal F\) không được coi là ứng viên chỉ vì có giá trị mục tiêu hấp dẫn. Trước khi so sánh độ tốt, cần kiểm tra tính hợp lệ.

## 2. Biến quyết định: đại lượng thực sự được chọn

Biến quyết định biểu diễn những lựa chọn mà người giải hoặc hệ thống có quyền thay đổi. Ví dụ:

| Quyết định | Biến có thể dùng | Miền giá trị điển hình |
|---|---|---|
| Lượng tài nguyên phân chia được | \(x_i\) | Số thực không âm |
| Số công việc từng loại | \(x_i\) | Số nguyên không âm |
| Có chọn một phương án hay không | \(z_i\) | \(\{0,1\}\) |
| Thứ tự xử lý | Một hoán vị | Tập các hoán vị hợp lệ |
| Tham số mô hình số | \(\theta\) | Một miền trong \(\mathbb R^n\) |

Không phải mọi đại lượng xuất hiện trong công thức đều là biến quyết định. Dung lượng tài nguyên đã biết, hệ số chi phí hoặc dữ liệu quan sát có thể là tham số cố định của bài toán.

Một biến phải có ý nghĩa rõ ràng, đơn vị và miền. “\(x\) là tài nguyên” còn mơ hồ; “\(x\) là số công việc loại A, nguyên không âm” xác định một đối tượng có thể kiểm tra.

Quyền lựa chọn cũng là một giả thiết mô hình. Nếu một đại lượng do môi trường quyết định mà ta không kiểm soát được, biến nó thành quyết định tự do sẽ tạo một bài toán quá dễ nhưng sai ý nghĩa.

## 3. Dữ liệu và tham số xác định một phiên bản bài toán

Giả sử mô hình có dạng:

\[
\min_x f(x;d),\qquad x\in\mathcal F(d),
\]

với \(d\) là dữ liệu. Trong một lần giải, \(d\) được giữ cố định; ta chỉ tối ưu theo \(x\).

Nếu ngân sách thay đổi, ta có một phiên bản bài toán khác, với miền khả thi khác. Nếu hệ số chi phí thay đổi, thứ tự tốt–xấu giữa các phương án cũng có thể đổi.

Ví dụ trong khớp mô hình:

\[
\min_\theta\sum_i(\theta^{\mathsf T}a_i-b_i)^2,
\]

các \((a_i,b_i)\) là dữ liệu cố định, \(\theta\) là quyết định. Nếu cho phép tự chọn cả \(b_i\) để làm sai số bằng 0, ta đã thay bài toán ban đầu.

Cách phân loại một ký hiệu là biến hay tham số phụ thuộc câu hỏi. Nhưng trong mỗi mô hình cụ thể, vai trò phải được cố định và công bố trước khi giải.

## 4. Hàm mục tiêu định nghĩa “tốt hơn”

Một hàm mục tiêu gán cho mỗi phương án một giá trị để so sánh. Ví dụ:

- Chi phí cần tối thiểu hóa.
- Giá trị công việc hoàn thành cần tối đa hóa.
- Sai lệch giữa mô hình và dữ liệu cần tối thiểu hóa.
- Thời gian hoặc năng lượng cần giảm theo một mô hình đã chọn.

Nếu tối thiểu hóa, giá trị nhỏ hơn được ưa thích; nếu tối đa hóa thì ngược lại. Bài toán \(\max f(x)\) tương đương \(\min -f(x)\) trên cùng miền.

Cộng một hằng số hoặc nhân mục tiêu với một số dương không đổi tập nghiệm tối ưu. Nhân với một số âm đổi thứ tự so sánh, nên phải đổi cả chiều tối ưu nếu muốn bài toán tương đương.

Một mục tiêu chỉ hữu ích nếu đo được điều thật sự cần chọn. Tối đa hóa số công việc hoàn thành không nhất thiết giống tối đa hóa tổng giá trị, vì các loại công việc có thể có giá trị khác nhau.

Đơn vị của các hạng phải phù hợp. Cộng trực tiếp thời gian với dung lượng bộ nhớ không có một ý nghĩa tự nhiên nếu không nêu các hệ số quy đổi hoặc tiêu chí đánh đổi.

## 5. Miền khả thi là giao mọi điều kiện bắt buộc

Giả sử các điều kiện là:

\[
x\ge0,\qquad y\ge0,\qquad3x+2y\le17,\qquad x+2y\le10.
\]

Miền khả thi là:

\[
\mathcal F=\{(x,y):x,y\ge0,\ 3x+2y\le17,\ x+2y\le10\},
\]

nếu biến thực. Nếu \(x,y\) phải nguyên, cần thêm \((x,y)\in\mathbb Z^2\).

Một điểm phải thỏa tất cả ràng buộc. Chẳng hạn \((4,3)\) thỏa \(x+2y=10\) nhưng vi phạm \(3x+2y\le17\), vì vế trái bằng 18. Thỏa một phần điều kiện chưa đủ.

Miền có thể rỗng, hữu hạn, vô hạn, bị chặn hoặc không bị chặn. Các tính chất đó ảnh hưởng sự tồn tại nghiệm và lựa chọn thuật toán, nhưng không được suy ra chỉ từ việc công thức mục tiêu đơn giản.

Cũng cần giao miền với miền xác định của hàm. Nếu mục tiêu có \(\ln x\), cần \(x>0\); nếu có mẫu bằng 0 tại một điểm, điểm đó không tự hợp lệ chỉ vì thỏa các bất đẳng thức tài nguyên.

## 6. Ví dụ xuyên suốt: chọn hai loại công việc

Xét một mô hình nhỏ với các dữ liệu cố định sau:

| Loại công việc | Tài nguyên A mỗi việc | Tài nguyên B mỗi việc | Giá trị mỗi việc |
|---|---:|---:|---:|
| A | 3 | 1 | 5 |
| B | 2 | 2 | 4 |

Có tối đa 17 đơn vị tài nguyên A và 10 đơn vị tài nguyên B. Các số chỉ là dữ liệu của mô hình minh họa; giả sử mức dùng tài nguyên và giá trị cộng tuyến tính theo số việc.

Đặt:

\[
x=\text{số việc loại A},
\qquad y=\text{số việc loại B}.
\]

Vì công việc không chia nhỏ, miền biến là \(x,y\in\mathbb Z_{\ge0}\). Mục tiêu tối đa hóa giá trị:

\[
\boxed{
\begin{aligned}
\max_{x,y}\quad &5x+4y,\\
\text{với}\quad &3x+2y\le17,\\
&x+2y\le10,\\
&x,y\in\mathbb Z_{\ge0}.
\end{aligned}
}
\]

Mỗi hàng tài nguyên mô tả một giới hạn trên, không phải yêu cầu dùng hết. Dấu \(\le\) cho phép để thừa tài nguyên nếu điều đó cần cho tính nguyên hoặc không có cách dùng thêm hợp lệ.

Nếu một loại công việc có phí khởi động, tương tác giữa các công việc hoặc mức tiêu thụ thay đổi theo số lượng, mô hình tuyến tính này cần được mở rộng. Các hệ số hiện tại chỉ phù hợp dưới giả thiết cộng tuyến tính đã nêu.

## 7. Giải chính xác ví dụ nhỏ bằng liệt kê có tổ chức

Từ \(3x+2y\le17\) và \(y\ge0\), suy ra \(0\le x\le5\) đối với biến nguyên. Với mỗi \(x\), vì giá trị tăng theo \(y\), chọn \(y\) nguyên lớn nhất thỏa hai giới hạn:

\[
y_{\max}(x)=\min\left(
\left\lfloor\frac{17-3x}{2}\right\rfloor,
\left\lfloor\frac{10-x}{2}\right\rfloor
\right).
\]

Bảng ứng viên tốt nhất cho từng \(x\):

| \(x\) | \(y_{\max}\) | \(5x+4y_{\max}\) |
|---:|---:|---:|
| 0 | 5 | 20 |
| 1 | 4 | 21 |
| 2 | 4 | 26 |
| 3 | 3 | 27 |
| 4 | 2 | 28 |
| 5 | 1 | 29 |

Nghiệm tối ưu là \((x,y)=(5,1)\), giá trị 29. Nó dùng hết 17 đơn vị tài nguyên A nhưng chỉ dùng 7 trong 10 đơn vị B.

Vì đã xét mọi \(x\) nguyên khả thi và với mỗi \(x\) đã chọn \(y\) tốt nhất, bảng chứng minh tối ưu toàn cục của mô hình nhỏ này. Không chỉ đơn thuần là một danh sách vài phương án được thử ngẫu nhiên.

Tài nguyên B còn thừa không chứng minh phương án chưa tối ưu. Tài nguyên A đã chặn việc thêm công việc, và điều kiện nguyên giới hạn các cách phân bổ còn lại.

## 8. Nới lỏng liên tục tạo một bài toán khác

Nếu cho phép \(x,y\) thực không âm, miền khả thi lớn hơn. Hai đường biên tài nguyên giao nhau khi:

\[
\begin{cases}
3x+2y=17,\\
x+2y=10.
\end{cases}
\]

Nghiệm là:

\[
x=\frac72=3{,}5,
\qquad y=\frac{13}{4}=3{,}25.
\]

Giá trị mục tiêu bằng \(30{,}5\). Để chứng minh đây là tối ưu của mô hình liên tục, với mọi điểm khả thi:

\[
\begin{aligned}
5x+4y
&=\frac32(3x+2y)+\frac12(x+2y)\\
&\le\frac32\cdot17+\frac12\cdot10
=30{,}5.
\end{aligned}
\]

Điểm trên đạt cận, nên tối ưu. Nhưng nó không hợp lệ cho công việc không chia nhỏ.

Làm tròn gần nhất thành \((4,3)\) vi phạm tài nguyên A. Làm tròn xuống thành \((3,3)\) khả thi nhưng chỉ đạt 27, thấp hơn nghiệm nguyên 29.

Nới lỏng liên tục có thể cung cấp cận trên cho bài toán tối đa hóa nguyên, nhưng không tạo nghiệm nguyên tối ưu chỉ bằng cách làm tròn. Điều kiện kiểu biến là một phần của mô hình, không phải chi tiết cài đặt phụ.

## 9. Phương án khả thi, nghiệm tối ưu và giá trị tối ưu

Với bài toán tối thiểu hóa, một phương án \(x^*\in\mathcal F\) là tối ưu toàn cục nếu:

\[
f(x^*)\le f(x)\quad\text{với mọi }x\in\mathcal F.
\]

Giá trị tối ưu là \(f^*=f(x^*)\) khi cực tiểu được đạt. Ký hiệu:

\[
\operatorname{argmin}_{x\in\mathcal F}f(x)
\]

chỉ tập các nghiệm đạt giá trị tối ưu, không phải bản thân giá trị mục tiêu.

Có thể có nhiều nghiệm tối ưu cùng giá trị. Ví dụ \(\min_{x,y\ge0,x+y=1}(x+y)\) có giá trị 1 và mọi điểm khả thi đều tối ưu. Một bộ giải trả về một điểm không có nghĩa nghiệm đó duy nhất.

Một phương án chỉ có chứng cứ khả thi mới cho một mốc chất lượng, chưa chứng minh không còn phương án tốt hơn. Trong bài toán tối thiểu hóa, nó cho một cận trên của giá trị tối ưu; trong tối đa hóa, nó cho một cận dưới.

Để chứng minh tối ưu thường cần thêm một cận đối diện và chứng minh hai cận trùng nhau, hoặc một lập luận bao quát toàn miền như phép liệt kê trong ví dụ nhỏ.

## 10. Những trạng thái cần phân biệt

Một mô hình có thể rơi vào các trường hợp khác nhau:

### Không khả thi

\(\mathcal F=\varnothing\). Không có phương án thỏa mọi ràng buộc. Ví dụ \(x\ge2\) và \(x\le1\) không thể đồng thời đúng.

### Mục tiêu không bị chặn theo chiều tối ưu

Với \(\min_{x\ge0}(-x)\), mọi giá trị hữu hạn đều có phương án tốt hơn, và hàm đi xuống \(-\infty\). Miền không rỗng nhưng không có giá trị tối ưu hữu hạn.

### Có infimum hữu hạn nhưng không đạt

Với \(\min_{x>0}x\), infimum bằng 0 nhưng không có điểm khả thi nào đạt 0. Viết “nghiệm là \(x=0\)” sẽ vi phạm miền.

### Có một hoặc nhiều nghiệm tối ưu

Với \(\min_{x\in\mathbb R}x^2\), nghiệm duy nhất là 0. Với mục tiêu hằng trên một miền nhiều điểm, có nhiều nghiệm.

Các trạng thái này không được gộp thành một thông báo chung “không tìm được nghiệm”. Thuật toán chưa tìm ra phương án cũng chưa tự chứng minh mô hình không khả thi hay không có cực trị được đạt.

## 11. Ràng buộc hoạt động và phần dư tài nguyên

Với ràng buộc \(g_i(x)\le0\), nó hoạt động tại một điểm khả thi khi \(g_i(x)=0\). Với giới hạn tài nguyên \(a_i^{\mathsf T}x\le b_i\), phần dư hay độ chùng là:

\[
s_i=b_i-a_i^{\mathsf T}x\ge0.
\]

Ràng buộc hoạt động khi \(s_i=0\), không hoạt động khi \(s_i>0\).

Tại nghiệm nguyên \((5,1)\) của ví dụ, phần dư hai tài nguyên là:

\[
s_A=17-(3\cdot5+2\cdot1)=0,
\]

\[
s_B=10-(5+2\cdot1)=3.
\]

Không cần mọi ràng buộc đều hoạt động tại tối ưu. Một tài nguyên có thể còn thừa vì bị chặn bởi tài nguyên khác hoặc kiểu biến.

Ràng buộc không hoạt động tại một điểm không đồng nghĩa nó dư thừa trong mô hình. Điểm \((0,8)\) thỏa giới hạn tài nguyên A nhưng vi phạm giới hạn B, nên giới hạn B vẫn loại bỏ các phương án không hợp lệ dù nó còn chùng ở nghiệm tối ưu hiện tại.

Một ràng buộc dư thừa nếu được suy ra từ những điều kiện còn lại và không làm đổi miền khả thi khi bỏ đi. Ví dụ thêm \(x\le10\) vào mô hình không đổi miền vì \(3x+2y\le17\), \(y\ge0\) đã buộc \(x\le17/3<10\).

## 12. Đẳng thức, bất đẳng thức và biến phụ

Dấu quan hệ phản ánh một yêu cầu thật:

- \(\le\): không được vượt mức, có thể để thừa.
- \(\ge\): phải đạt ít nhất một mức.
- \(=\): phải đúng một giá trị, không cho phép thiếu hoặc thừa.

Thay một giới hạn tối đa bằng đẳng thức có thể loại bỏ nghiệm hợp lệ hoặc làm miền rỗng. Thay một yêu cầu chính xác bằng bất đẳng thức có thể cho những phương án mà mô tả ban đầu không cho phép.

Có thể chuyển \(a^{\mathsf T}x\le b\) thành:

\[
a^{\mathsf T}x+s=b,\qquad s\ge0.
\]

Biến \(s\) là phần dư, không phải một tài nguyên mới được tự do tạo ra. Nó phải đi cùng điều kiện không âm và phương trình liên kết để phép biến đổi giữ đúng miền.

Với đẳng thức \(x+y=B\), có thể khử \(y=B-x\), nhưng phải chuyển cả các cận và mục tiêu. Nếu ban đầu \(x,y\ge0\), biến còn lại cần \(0\le x\le B\). Bỏ điều kiện này sau khi thế sẽ tạo một bài toán khác.

Bất đẳng thức nghiêm như \(x>0\) cũng khác \(x\ge0\). Nó có thể làm mất khả năng đạt cực trị, như bài toán \(\min_{x>0}x\). Cần cân nhắc đúng yêu cầu thay vì đổi dấu chỉ để một bộ giải dễ nhận đầu vào hơn.

## 13. Ràng buộc cứng và mong muốn mềm

Ràng buộc cứng phải được thỏa; phương án vi phạm không được chấp nhận. Một mong muốn mềm có thể được đánh đổi với mục tiêu khác, thường qua một hạng phạt hoặc thứ tự ưu tiên.

Ví dụ giảm chi phí và ưu tiên cân bằng tải có thể được viết:

\[
\min_{x\in\mathcal F}
\operatorname{cost}(x)+\lambda\operatorname{imbalance}(x),
\qquad\lambda\ge0.
\]

Hệ số \(\lambda\) xác định mức đánh đổi và cần có ý nghĩa đơn vị. Nó không tự biến yêu cầu cân bằng thành một điều kiện bắt buộc.

Đưa một ràng buộc vào mục tiêu bằng phạt hữu hạn có thể cho phương án vi phạm. Xét bài toán gốc:

\[
\min_x(x-2)^2,
\qquad x\le1.
\]

Nghiệm là \(x=1\). Nếu bỏ ràng buộc và thay bằng mục tiêu:

\[
(x-2)^2+\lambda\max(0,x-1)^2,
\qquad\lambda>0,
\]

nghiệm không ràng buộc là:

\[
x=1+\frac1{1+\lambda}>1.
\]

Với mọi \(\lambda\) hữu hạn, nó vẫn vi phạm yêu cầu gốc. Dạng phạt đã mô tả một bài toán đánh đổi khác, dù có thể tiến gần biên khi tăng \(\lambda\).

Có những phương pháp phạt với các bảo đảm riêng dưới những giả thiết cụ thể, nhưng không thể mặc nhiên coi mọi hạng phạt là tương đương với điều kiện cứng đã bỏ.

## 14. Nhiều mục tiêu và lựa chọn tiêu chí so sánh

Một hệ thống có thể muốn chi phí thấp và độ trễ thấp cùng lúc. Nếu hai phương án đánh đổi hai đại lượng đó, chưa có thứ tự tốt–xấu duy nhất khi chưa nêu tiêu chí.

Ví dụ ba phương án có cặp `(chi phí, độ trễ)`:

\[
A=(4,10),\qquad B=(6,7),\qquad C=(8,8).
\]

Khi cả hai đều cần giảm, \(B\) tốt hơn \(C\) ở cả hai đại lượng, nên \(C\) bị trội. Nhưng \(A\) rẻ hơn \(B\), còn \(B\) nhanh hơn \(A\); cả hai cần một quy tắc đánh đổi để chọn.

Một cách là tổng có trọng số:

\[
\min_x\lambda\operatorname{cost}(x)+\operatorname{latency}(x).
\]

Với \(\lambda=1\), giá trị của \(A,B\) là 14 và 13, nên chọn \(B\). Với \(\lambda=2\), các giá trị là 18 và 19, nên chọn \(A\). Trọng số thay đổi mô hình ưu tiên, không chỉ thay cách trình bày.

Một cách khác là đặt ràng buộc \(\operatorname{latency}(x)\le L\), rồi tối thiểu hóa chi phí. Hoặc dùng thứ tự từ điển: ưu tiên mục tiêu thứ nhất, chỉ dùng mục tiêu thứ hai để phân biệt các nghiệm cùng mức mục tiêu đầu.

Nếu chưa quyết định mức đánh đổi, có thể tìm các phương án Pareto: không có phương án khả thi khác cải thiện một mục tiêu mà không làm xấu ít nhất một mục tiêu còn lại. Tập đó hỗ trợ lựa chọn, nhưng không tự tạo một đáp án duy nhất cho sở thích chưa được nêu.

## 15. Cấu trúc mô hình quyết định lớp bài toán

Một số lớp thường gặp:

| Loại mô hình | Đặc điểm chính |
|---|---|
| Tuyến tính liên tục | Mục tiêu affine, ràng buộc tuyến tính, biến thực |
| Tuyến tính nguyên hoặc hỗn hợp | Có thêm biến nguyên hoặc nhị phân |
| Bậc hai | Mục tiêu có dạng bậc hai, với các ràng buộc được nêu |
| Phi tuyến | Có quan hệ không tuyến tính tổng quát |
| Tối ưu lồi | Tối thiểu hóa hàm lồi trên miền khả thi lồi |
| Tổ hợp | Quyết định từ cấu trúc rời rạc như tập con, thứ tự hoặc đồ thị |

Các lớp có thể giao nhau. Một mục tiêu bậc hai với Hessian nửa xác định dương và ràng buộc affine có thể tạo một bài toán lồi liên tục. Nếu ép một số biến nguyên, miền thường không còn lồi trong không gian thực bao quanh.

Tính lồi cung cấp những bảo đảm như cực tiểu địa phương là toàn cục. Tính trơn một mình không có bảo đảm đó: một hàm trơn có thể có nhiều cực tiểu và yên ngựa.

Một biến nguyên không thể được thay bằng biến thực chỉ vì thuật toán đạo hàm dễ dùng hơn mà vẫn gọi đó là cùng bài toán. Có thể nới lỏng để lấy cận hoặc hỗ trợ tìm kiếm, nhưng cần khôi phục và kiểm tra điều kiện rời rạc trước khi báo phương án thực thi.

## 16. Biểu diễn một quyết định phức tạp bằng biến

Một quyết định không nhất thiết có dạng một số đơn. Chẳng hạn chọn các phần tử trong tập \(\{1,\ldots,n\}\) có thể được mã hóa bằng:

\[
z_i\in\{0,1\},
\qquad
z_i=1\iff\text{chọn phần tử }i.
\]

Ràng buộc “chọn đúng \(k\) phần tử” là:

\[
\sum_{i=1}^n z_i=k.
\]

Ràng buộc “chọn nhiều nhất \(k\)” dùng \(\le k\), không phải đẳng thức. Nếu \(k\) vượt số lựa chọn có sẵn trong yêu cầu chọn đúng, mô hình có thể không khả thi.

Nếu mỗi phần tử có giá trị \(v_i\), mức dùng tài nguyên \(w_i\), một mô hình là:

\[
\max\sum_i v_i z_i,
\qquad
\sum_i w_i z_i\le B,
\quad z_i\in\{0,1\}.
\]

Kiểu biến bảo đảm mỗi phần tử được chọn nhiều nhất một lần. Thay bằng số nguyên không âm sẽ cho phép lấy nhiều bản sao, tạo một bài toán khác.

Tương tự, lịch xử lý có thể cần biến thời điểm, biến thứ tự hoặc biến gán. Một cách mã hóa tốt phải biểu diễn đúng các quyết định hợp lệ, tránh bỏ sót phương án hoặc cho phép những tổ hợp không thể thực hiện.

## 17. Chứng cứ khả thi và chứng cứ tối ưu

Đối với ví dụ phân bổ công việc, chứng cứ khả thi của \((5,1)\) là:

\[
5,1\in\mathbb Z_{\ge0},
\qquad3\cdot5+2\cdot1=17\le17,
\qquad5+2\cdot1=7\le10.
\]

Giá trị 29 được kiểm tra bằng \(5\cdot5+4\cdot1\). Những phép tính này xác nhận phương án hợp lệ và chất lượng của nó, chưa tự loại bỏ các phương án khác.

Chứng cứ tối ưu của mô hình nguyên trong bài là bảng xét hết sáu giá trị \(x\), với một lý do \(y_{\max}(x)\) là tốt nhất cho mỗi hàng. Chứng cứ của mô hình liên tục là tổ hợp hai giới hạn tạo cận 30,5 và một điểm đạt cận.

Trong bài toán lớn, có thể có một phương án khả thi và một cận đối diện chưa trùng. Với bài toán tối thiểu hóa, nếu biết:

\[
L\le f^*\le f(\widehat x)=U,
\]

thì khoảng \(U-L\) là một cận cho mức kém tối ưu tuyệt đối của phương án đang có. Không được báo \(\widehat x\) tối ưu chính xác chỉ vì khoảng đó trông nhỏ mà chưa nêu dung sai.

Với tối đa hóa, chiều cận đảo lại. Mức chênh tương đối còn cần quy ước mẫu và cách xử lý giá trị gần 0; không nên so các phần trăm từ những quy ước khác nhau như thể cùng một đại lượng.

## 18. Java: giải mô hình nguyên nhỏ bằng duyệt đầy đủ

Đoạn mã sau giữ đúng kiểu biến nguyên và kiểm tra cả hai giới hạn trước khi so sánh mục tiêu:

```java
public class AllocationOptimizationExample {
    record Plan(int jobsA, int jobsB, long value) {}

    static Plan solve(int resourceA, int resourceB) {
        if (resourceA < 0 || resourceB < 0) {
            throw new IllegalArgumentException(
                "Resource capacities must be nonnegative"
            );
        }

        Plan best = new Plan(0, 0, 0L);
        int maxA = Math.min(resourceA / 3, resourceB);
        int maxB = Math.min(resourceA / 2, resourceB / 2);

        for (int x = 0; x <= maxA; x++) {
            for (int y = 0; y <= maxB; y++) {
                long usedA = 3L * x + 2L * y;
                long usedB = x + 2L * y;
                if (usedA > resourceA || usedB > resourceB) {
                    continue;
                }
                long value = 5L * x + 4L * y;
                if (value > best.value()) {
                    best = new Plan(x, y, value);
                }
            }
        }
        return best;
    }

    public static void main(String[] args) {
        Plan best = solve(17, 10);
        System.out.println(best);
        // Plan[jobsA=5, jobsB=1, value=29]
    }
}
```

Với các dung lượng không âm của mô hình này, phương án \((0,0)\) luôn khả thi nên có thể khởi tạo như trên. Một mô hình có yêu cầu tối thiểu về số công việc không được mặc nhiên dùng cùng giả thiết; có thể cần trạng thái “chưa có phương án khả thi”.

Dùng `long` cho các tích và mục tiêu tránh tràn của phép nhân `int` ở những biểu thức đó khi dung lượng đầu vào lớn. Tuy vậy việc duyệt mọi cặp chỉ phù hợp với các cận tìm kiếm đủ nhỏ; tính đúng không đồng nghĩa hiệu quả trên mọi kích thước.

Nếu có nhiều nghiệm cùng giá trị, mã giữ phương án đầu tiên gặp. Điều đó là một quy tắc phá hòa của cách duyệt, không phải một mục tiêu thứ hai như cân bằng tải hay tiết kiệm tài nguyên. Muốn ưu tiên thêm phải khai báo tiêu chí rõ ràng.

## 19. Kích thước không gian tìm kiếm và mô hình chi phí

Nếu hai biến có các cận nguyên \(0\le x\le X\), \(0\le y\le Y\), duyệt mọi cặp xét \((X+1)(Y+1)\) phương án. Với chi phí kiểm tra mỗi cặp là hằng số, thời gian là:

\[
O((X+1)(Y+1)).
\]

Có \(n\) biến nhị phân thì có \(2^n\) tổ hợp trước khi khai thác ràng buộc. Một mô hình ngắn bằng vài phương trình không có nghĩa không gian quyết định nhỏ.

Cũng cần phân biệt độ lớn số của một ngân sách với số bit dùng để ghi nó. Một vòng lặp tới ngân sách \(B\) tăng theo giá trị \(B\), trong khi biểu diễn nhị phân của \(B\) chỉ dùng mức \(\log B\) bit. Đánh giá thuật toán không nên bỏ qua cách mã hóa dữ liệu đầu vào.

Khai thác cấu trúc có thể giảm công việc: trong ví dụ, mục tiêu tăng theo \(y\), nên chỉ cần xét một \(y\) tốt nhất cho mỗi \(x\) như bảng tính tay. Với nhiều biến hoặc quan hệ khác, cần một lập luận cấu trúc khác; không thể tự bỏ các ứng viên mà không chứng minh chúng không tốt hơn.

Mô hình xác định bài toán cần giải; thuật toán xác định cách khai thác những tính chất của nó. Hai tầng này liên quan nhưng không nên bị trộn thành việc thay đổi yêu cầu chỉ để một phương pháp thuận tiện hơn.

## 20. Kiểm tra mô hình trước khi tin lời giải

Có thể kiểm tra một số trường hợp đơn giản có thể suy luận bằng tay:

- Phương án không chọn gì có hợp lệ không, và giá trị được tính đúng không?
- Một đơn vị của từng loại có tiêu thụ đúng tài nguyên trong từng hàng không?
- Tăng ngân sách có mở rộng hoặc giữ nguyên miền khả thi như dự định không?
- Đổi dấu mục tiêu hoặc đơn vị có được xử lý nhất quán không?
- Có phương án trông hợp lý trong thực tế nhưng bị mô hình loại bỏ, hoặc ngược lại không?

Với cùng mục tiêu tối đa hóa và một miền mới chứa miền cũ, giá trị tối ưu mới không thể thấp hơn nếu các giá trị tối ưu được định nghĩa thích hợp. Nếu một kết quả tính toán có vẻ trái quan hệ này, cần kiểm tra điều kiện, dữ liệu hoặc độ chính xác của thuật toán.

Các kiểm tra cấu trúc giúp phát hiện sai mô hình, nhưng không thay thế việc xác minh đầu ra. Sau khi giải, vẫn phải tính lại từng ràng buộc, miền biến và mục tiêu bằng dữ liệu gốc.

Với số thực gần đúng, cần công bố dung sai khả thi. Một vi phạm nhỏ về số học và một vi phạm thật về yêu cầu ứng dụng có thể không được đối xử giống nhau; mức chấp nhận phải gắn với đơn vị và ý nghĩa ràng buộc.

## 21. Quy trình chuyển yêu cầu thành bài toán tối ưu

Một trình tự thực hành có thể gồm:

1. Nêu quyết định cần đưa ra và những đại lượng thực sự được quyền chọn.
2. Định nghĩa từng biến, thứ tự, đơn vị và kiểu miền.
3. Ghi các dữ liệu cố định và giả thiết về cách chúng kết hợp.
4. Chọn mục tiêu có thể so sánh các phương án, kèm chiều tối ưu.
5. Viết mọi điều kiện bắt buộc và giao chúng thành miền khả thi.
6. Tách các sở thích mềm hoặc mục tiêu phụ, nêu cách đánh đổi nếu có.
7. Kiểm tra tính nhất quán và những trạng thái có thể xảy ra: rỗng, không bị chặn, không đạt hoặc có nghiệm.
8. Chọn cách giải theo cấu trúc, rồi báo phương án, giá trị và mức chứng cứ tối ưu.

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mọi đại lượng trong công thức đều là biến quyết định | Nhiều đại lượng là dữ liệu giữ cố định |
| Giá trị mục tiêu tốt có thể bù vi phạm ràng buộc cứng | Phương án ngoài miền không hợp lệ cho bài toán gốc |
| Số nguyên là chi tiết có thể xử lý bằng làm tròn cuối | Nới lỏng có thể đổi nghiệm và làm tròn có thể vi phạm |
| Tối ưu phải dùng hết mọi tài nguyên | Có thể còn tài nguyên chùng tại nghiệm tối ưu |
| Ràng buộc không hoạt động tại nghiệm là dư thừa | Nó vẫn có thể loại bỏ phương án khác |
| Đưa vi phạm vào mục tiêu luôn tương đương ràng buộc | Phạt hữu hạn có thể chấp nhận vi phạm |
| Tìm được một phương án là đã chứng minh tối ưu | Cần cận hoặc một lập luận bao quát các phương án khác |
| Không có nghiệm được trả về nghĩa mô hình không khả thi | Có thể chỉ là thuật toán chưa giải được hoặc hết nguồn lực |
| Mọi mục tiêu phụ đều tự có trong cách phá hòa của mã | Quy tắc ưu tiên phải được mô hình hóa hoặc công bố |

## 22. Bài tập tự kiểm tra

### Bài 1: ba thành phần mô hình

Trong bài toán phân bổ công việc, xác định biến, dữ liệu cố định, mục tiêu và miền kiểu biến.

**Gợi ý lời giải:** Biến là số công việc \(x,y\); dữ liệu là mức dùng 3, 2 và 1, 2, ngân sách 17, 10, giá trị 5, 4. Tối đa hóa \(5x+4y\), với \(x,y\) nguyên không âm cùng hai giới hạn tài nguyên.

### Bài 2: kiểm tra khả thi

Các phương án \((4,3)\), \((5,1)\), \((0,5)\) có khả thi không? Tính mục tiêu nếu khả thi.

**Gợi ý lời giải:** \((4,3)\) vi phạm tài nguyên A vì dùng 18. \((5,1)\) khả thi, giá trị 29. \((0,5)\) khả thi, giá trị 20.

### Bài 3: vì sao làm tròn chưa đủ?

Nghiệm nới lỏng liên tục là \((3{,}5,3{,}25)\). So sánh làm tròn gần nhất và làm tròn xuống.

**Gợi ý lời giải:** Làm tròn gần nhất thành \((4,3)\) không khả thi. Làm tròn xuống thành \((3,3)\) khả thi nhưng chỉ đạt 27, không tối ưu nguyên.

### Bài 4: cận của nới lỏng

Kiểm tra bất đẳng thức \(5x+4y\le30{,}5\) cho mọi phương án khả thi thực bằng cách tổ hợp hai giới hạn.

**Gợi ý lời giải:** Nhân giới hạn A với \(3/2\), giới hạn B với \(1/2\), rồi cộng. Các hệ số mục tiêu được khôi phục và vế phải bằng 30,5.

### Bài 5: ràng buộc hoạt động

Tại \((5,1)\), ràng buộc nào hoạt động? Ràng buộc B còn chùng có được bỏ khỏi mô hình không?

**Gợi ý lời giải:** A hoạt động, B còn chùng 3 đơn vị. Không được bỏ chỉ từ điều đó; chẳng hạn \((0,8)\) thỏa A nhưng vi phạm B.

### Bài 6: trạng thái bài toán

Phân loại \(\min_{x>0}x\), \(\min_{x\ge0}(-x)\), và hệ yêu cầu \(x\ge2,x\le1\).

**Gợi ý lời giải:** Lần lượt có infimum 0 không đạt; mục tiêu không bị chặn dưới; miền khả thi rỗng.

### Bài 7: kiểu biến chọn phần tử

Vì sao mô hình chọn mỗi vật nhiều nhất một lần cần biến nhị phân thay vì chỉ yêu cầu nguyên không âm?

**Gợi ý lời giải:** Biến nguyên không âm cho phép 2, 3 hoặc nhiều bản sao. Biến \(z_i\in\{0,1\}\) giữ đúng hai lựa chọn không chọn hoặc chọn một lần.

### Bài 8: ràng buộc và phạt

Trong ví dụ \(\min(x-2)^2\), \(x\le1\), vì sao phạt bình phương \(\lambda\max(0,x-1)^2\) với \(\lambda\) hữu hạn không giữ đúng yêu cầu cứng?

**Gợi ý lời giải:** Nghiệm bài toán phạt là \(1+1/(1+\lambda)>1\), nên vẫn vi phạm. Nó giải một đánh đổi khác, không là phương án khả thi của bài toán gốc.

### Bài 9: phương án và giá trị

Ký hiệu \(\operatorname{argmin}f\) trả điều gì? Nếu nhiều phương án cùng tối ưu, có thể coi nó là một số duy nhất không?

**Gợi ý lời giải:** Nó là tập phương án đạt cực tiểu, khác giá trị \(\min f\). Có thể có nhiều phần tử, hoặc rỗng nếu infimum không được đạt.

## 23. Những điểm cần ghi nhớ

Biến quyết định mô tả quyền lựa chọn, hàm mục tiêu định nghĩa thứ tự tốt–xấu và miền khả thi tổng hợp mọi điều kiện bắt buộc. Kiểu biến, đơn vị và dữ liệu giữ cố định là những phần của mô hình, không phải chi tiết phụ sau khi giải.

Tìm phương án khả thi khác với chứng minh tối ưu; giá trị tối ưu khác tập nghiệm tối ưu. Nới lỏng, đổi mục tiêu, thêm phạt hoặc bỏ ràng buộc đều cần được hiểu là những phép thay đổi mô hình với các quan hệ cần chứng minh.

Một lời giải đáng tin phải đi cùng việc kiểm tra tính khả thi trên dữ liệu gốc và mô tả rõ mức chứng cứ về chất lượng. Trước khi chọn thuật toán, mô hình cần trả lời chính xác ta được chọn gì, phải thỏa điều gì và đang tối ưu điều gì.
