# Truy hồi cho nhánh xấu nhất và nhánh được chọn theo điều kiện

Trong một thuật toán đệ quy, không phải lúc nào chương trình cũng gọi cùng một bài toán con. Một điều kiện có thể khiến thuật toán chọn nhánh giảm kích thước từ \(n\) xuống \(n-1\), trong khi nhánh khác giảm xuống khoảng \(n/2\). Nếu chỉ phân tích một nhánh, ta có thể đánh giá thấp thời gian chạy; nếu cộng chi phí của cả hai nhánh dù chương trình chỉ thực hiện một nhánh, ta lại đánh giá quá cao.

Để lập truy hồi đúng, cần đọc cấu trúc điều khiển của thuật toán: nhánh nào được chọn, nhánh nào thực sự được thực hiện, điều kiện có thể xảy ra với những đầu vào nào và các lời gọi đệ quy có chạy nối tiếp hay không. Bài học này trình bày cách lập truy hồi cho nhánh được chọn theo điều kiện, cách lấy trường hợp xấu nhất trên các nhánh khả thi và cách phân biệt phép lấy cực đại với phép cộng các lời gọi đệ quy.

## 1. Truy hồi mô tả chi phí của thuật toán đệ quy

Một hàm truy hồi chi phí thường gồm hai phần:

- **Chi phí tại lời gọi hiện tại:** kiểm tra điều kiện, phân hoạch dữ liệu, thực hiện phép toán hoặc kết hợp kết quả.
- **Chi phí của các lời gọi đệ quy:** thời gian giải các bài toán con được tạo ra.

Với \(T(n)\) là thời gian chạy trên đầu vào kích thước \(n\), một truy hồi đơn giản có dạng:

\[
T(n)=T(m(n))+c(n)
\]

Trong đó \(m(n)\) là kích thước bài toán con và \(c(n)\) là chi phí không đệ quy tại lời gọi hiện tại. Truy hồi phải đi kèm điều kiện cơ sở, chẳng hạn \(T(1)=\Theta(1)\), để xác định điểm dừng.

Nếu một lời gọi tạo ra nhiều bài toán con và thực hiện tất cả, chi phí của chúng được cộng. Nếu chương trình chỉ chọn một lời gọi trong nhiều khả năng, chi phí thực tế của một lần chạy theo đầu vào cụ thể chỉ chứa nhánh được chọn. Khi cần thời gian xấu nhất, ta mới lấy cực đại trên các nhánh có thể được chọn bởi đầu vào hợp lệ.

## 2. Một điều kiện chọn một trong hai nhánh

Xét cấu trúc:

    function solve(x):
        if condition(x):
            return solve(subproblem_A(x))
        else:
            return solve(subproblem_B(x))

Tại một lần gọi, chương trình thực hiện đúng một nhánh. Gọi \(c_A(x)\), \(c_B(x)\) là chi phí tại lời gọi hiện tại của mỗi nhánh; \(x_A\), \(x_B\) là các đầu vào con tương ứng. Với đầu vào cụ thể \(x\):

\[
T(x)=
\begin{cases}
c_A(x)+T(x_A), & \text{nếu condition}(x)\text{ đúng}\\
c_B(x)+T(x_B), & \text{nếu condition}(x)\text{ sai}
\end{cases}
\]

Đây là mô tả chính xác theo đầu vào: chỉ một trong hai dòng được thực hiện.

Nếu chỉ dùng kích thước \(n\), ta thường muốn một hàm \(W(n)\) biểu diễn thời gian trường hợp xấu nhất trên mọi đầu vào hợp lệ có kích thước \(n\). Khi đó:

\[
W(n)=\max_{x\in I_n}T(x)
\]

với \(I_n\) là tập đầu vào hợp lệ có kích thước \(n\). Tập này có thể chia thành hai lớp:

- \(I_n^A\): các đầu vào làm điều kiện đúng.
- \(I_n^B\): các đầu vào làm điều kiện sai.

Do đó:

\[
W(n)=\max\left(
\max_{x\in I_n^A}T(x),
\max_{x\in I_n^B}T(x)
\right)
\]

Nếu một lớp không có đầu vào hợp lệ ở kích thước \(n\), ta bỏ nhánh đó khỏi phép lấy cực đại. Nếu cả hai lớp đều có thể xuất hiện, trường hợp xấu nhất là nhánh có tổng chi phí lớn hơn sau khi tính cả bài toán con.

Trong mô hình đơn giản, nếu mọi đầu vào ở nhánh A tạo bài toán con kích thước không vượt quá \(a(n)\), nhánh B tạo bài toán con kích thước không vượt quá \(b(n)\), và \(W\) không giảm theo kích thước, ta có cận:

\[
W(n)\leq
\max\left\{
c_A(n)+W(a(n)),
c_B(n)+W(b(n))
\right\}
\]

Đây là cận trên khi \(a(n)\), \(b(n)\) chỉ là giới hạn kích thước. Muốn viết đẳng thức truy hồi chính xác, cần bảo đảm các trường hợp đạt cực đại thực sự khả thi và mô hình kích thước con đủ mô tả trạng thái của bài toán.

## 3. Vì sao dùng cực đại cho nhánh được chọn?

Giả sử thuật toán thực hiện một trong hai nhánh:

    if P:
        task_A()
    else:
        task_B()

Nếu chi phí của hai nhánh lần lượt là \(T_A(n)\) và \(T_B(n)\), thời gian xấu nhất là:

\[
T_{\mathrm{worst}}(n)=
\max\{T_A(n),T_B(n)\}
\]

Phép cực đại xuất hiện vì mỗi lần chạy chỉ đi theo một nhánh, còn phân tích xấu nhất tìm nhánh đắt nhất trong các nhánh khả thi.

Ví dụ, nếu nhánh A tốn \(\Theta(n)\), nhánh B tốn \(\Theta(n^2)\), và có đầu vào hợp lệ chọn nhánh B ở kích thước lớn, thời gian xấu nhất là \(\Theta(n^2)\). Không cộng thành \(\Theta(n+n^2)\) vì chương trình không chạy cả hai nhánh; dù vậy, tổng và cực đại của hai hàm không âm với số nhánh cố định có cùng bậc tiệm cận.

Điều quan trọng hơn là không được chọn một nhánh chỉ vì biểu thức của nó lớn hơn nếu điều kiện không thể xảy ra với đầu vào hợp lệ. Phép lấy cực đại phải được thực hiện trên tập nhánh khả thi, không phải trên mọi nhánh tưởng tượng.

## 4. Phân biệt nhánh được chọn với nhiều lời gọi đều được thực hiện

Hai đoạn mã sau có cấu trúc khác nhau:

**Chỉ chọn một nhánh:**

    if condition:
        result = solve(left_part)
    else:
        result = solve(right_part)

Truy hồi theo thời gian xấu nhất dùng cực đại giữa hai lựa chọn khả thi:

\[
W(n)=\max\{c_A(n)+W(a(n)),\ c_B(n)+W(b(n))\}
\]

**Thực hiện cả hai lời gọi:**

    left_result = solve(left_part)
    right_result = solve(right_part)
    result = combine(left_result, right_result)

Nếu hai lời gọi chạy nối tiếp, truy hồi là:

\[
T(n)=T(n_1)+T(n_2)+c(n)
\]

Ở đây phải cộng vì cả hai bài toán con đều được giải. Ví dụ merge sort có:

\[
T(n)=2T(n/2)+\Theta(n)
=\Theta(n\log n)
\]

Không thể thay \(2T(n/2)\) bằng \(T(n/2)\) hoặc lấy cực đại của hai lời gọi, vì cả hai nửa đều phải được sắp xếp.

Nếu hai lời gọi được chạy song song, thời gian hoàn thành có thể phụ thuộc vào cực đại giữa thời gian các nhánh cộng với chi phí đồng bộ, trong khi tổng công việc CPU vẫn là tổng. Cần xác định đang phân tích thời gian tuần tự, thời gian song song hay tổng công việc.

## 5. Ví dụ: nhánh được chọn làm giảm kích thước khác nhau

Xét một thuật toán có dạng:

    function reduce(x):
        n = size(x)
        if n <= 1:
            return
        if condition(x):
            reduce(remove_one_element(x))
        else:
            reduce(halve_input(x))

Giả sử mỗi lời gọi tốn chi phí hằng số ngoài lời gọi đệ quy. Nhánh A giảm kích thước từ \(n\) xuống \(n-1\); nhánh B giảm xuống \(\lfloor n/2\rfloor\).

Nếu cả hai nhánh đều khả thi ở mọi kích thước đủ lớn, một truy hồi bao trên cho trường hợp xấu nhất là:

\[
W(n)=
\max\left\{
W(n-1)+c,\,
W(\lfloor n/2\rfloor)+c
\right\}
\]

với \(W(1)=\Theta(1)\) và \(c>0\) là hằng số.

Nếu có thể tạo đầu vào khiến nhánh A tiếp tục được chọn ở mọi mức cho đến điều kiện cơ sở, đường đi đó có \(n-1\) lời gọi và:

\[
W(n)\geq W(n-1)+c
\]

Lặp lại bất đẳng thức cho thấy \(W(n)=\Omega(n)\). Mặt khác, mỗi lần gọi giảm kích thước ít nhất một đơn vị, nên có không quá \(n-1\) lời gọi; chi phí mỗi lời gọi là hằng số, do đó \(W(n)=O(n)\). Suy ra:

\[
W(n)=\Theta(n)
\]

Kết luận này cần điều kiện nhánh A có thể được chọn liên tiếp trên một họ đầu vào hợp lệ. Nếu điều kiện chỉ đúng ở một vài mức hoặc sau khi chọn A thì cấu trúc đầu vào buộc thuật toán chuyển sang B, đường đi xấu nhất có thể ngắn hơn. Khi đó cần mô hình hóa trạng thái đầu vào, không chỉ kích thước \(n\).

## 6. Ví dụ: nhánh điều kiện phụ thuộc trực tiếp vào n

Không phải mọi điều kiện đều phụ thuộc nội dung dữ liệu. Đôi khi nhánh được xác định trực tiếp từ kích thước hiện tại:

    function count_steps(n):
        if n <= 1:
            return 1
        if n is even:
            return 1 + count_steps(n / 2)
        else:
            return 1 + count_steps(n - 1)

Truy hồi chính xác là:

\[
T(n)=
\begin{cases}
\Theta(1), & n\leq1\\
T(n/2)+\Theta(1), & n>1\text{ và }n\text{ chẵn}\\
T(n-1)+\Theta(1), & n>1\text{ và }n\text{ lẻ}
\end{cases}
\]

Ở đây không cần lấy cực đại giữa hai nhánh để mô tả thuật toán, vì với mỗi giá trị \(n\), tính chẵn lẻ xác định duy nhất nhánh sẽ chạy.

### Giải truy hồi

Nếu \(n\) chẵn, một lời gọi giảm kích thước còn \(n/2\). Nếu \(n\) lẻ và lớn hơn 1, lời gọi đầu tiên giảm xuống \(n-1\), là số chẵn; lời gọi kế tiếp giảm xuống \((n-1)/2\). Như vậy, sau tối đa hai lời gọi, kích thước giảm còn không quá khoảng một nửa.

Do đó, số lần gọi không vượt quá \(2\lceil\log_2 n\rceil+O(1)\), suy ra \(T(n)=O(\log n)\).

Mặt khác, ở mỗi bước, kích thước mới không nhỏ hơn một nửa kích thước trước đó: với \(n\) chẵn, kích thước mới là \(n/2\); với \(n\) lẻ, kích thước mới là \(n-1\geq n/2\). Vì thế cần ít nhất \(\Omega(\log n)\) bước để giảm từ \(n\) xuống 1. Kết hợp hai cận:

\[
T(n)=\Theta(\log n)
\]

Ví dụ này cho thấy điều kiện chọn nhánh có thể tạo ra một chuỗi kích thước không đều. Ta phải theo dõi chính quy tắc chuyển trạng thái, thay vì thay mọi bước bằng một nhánh có vẻ xấu nhất.

## 7. Ví dụ: truy hồi cực đại với hai nhánh có chi phí khác nhau

Giả sử ở mỗi lời gọi, thuật toán thực hiện một trong hai phương án:

- Nhánh A xử lý thêm \(n\) đơn vị công việc rồi gọi đệ quy trên kích thước \(n-1\).
- Nhánh B xử lý thêm \(n\) đơn vị công việc rồi gọi đệ quy trên kích thước \(\lfloor n/2\rfloor\).

Giả sử cả hai nhánh đều có thể xảy ra ở mọi kích thước và tồn tại đầu vào khiến nhánh A tiếp tục được chọn. Truy hồi trường hợp xấu nhất là:

\[
W(n)=\max\left\{
W(n-1)+n,\,
W(\lfloor n/2\rfloor)+n
\right\}
\]

với \(W(1)=\Theta(1)\).

Vì \(W\) không giảm theo kích thước, và \(n-1\geq\lfloor n/2\rfloor\) khi \(n\geq2\), nhánh A có giá trị không nhỏ hơn nhánh B. Do đó:

\[
W(n)=W(n-1)+n
\]

Khai triển:

\[
\begin{aligned}
W(n)
&=W(1)+2+3+\cdots+n\\
&=\Theta\left(\sum_{i=1}^{n}i\right)\\
&=\Theta(n^2)
\end{aligned}
\]

Nếu điều kiện không cho phép nhánh A xảy ra liên tiếp, việc chọn nhánh A ở mọi mức là không hợp lệ và kết quả \(\Theta(n^2)\) có thể không còn đúng. Khi đó phải bổ sung trạng thái mô tả điều kiện hoặc chứng minh một cận phù hợp với các chuỗi nhánh thực sự có thể xảy ra.

## 8. Nhánh được chọn theo dữ liệu và trạng thái cần theo dõi

Với thuật toán xử lý dữ liệu, hai đầu vào cùng kích thước có thể đi vào hai nhánh khác nhau. Ví dụ:

    function process(records):
        if records_are_already_sorted(records):
            return scan_once(records)
        else:
            return sort_then_scan(records)

Giả sử nhánh thứ nhất tốn \(\Theta(n)\), nhánh thứ hai tốn \(\Theta(n\log n)\). Nếu tồn tại đầu vào chưa sắp xếp ở mọi kích thước đủ lớn, thời gian xấu nhất là \(\Theta(n\log n)\).

Nhưng nếu thuật toán biến đổi dữ liệu sau mỗi lần gọi đệ quy, tính chất “đã sắp xếp” hoặc “chưa sắp xếp” có thể thay đổi. Khi đó, một truy hồi chỉ theo \(n\) có thể không đủ. Ta có thể cần định nghĩa trạng thái:

\[
T(n,s)
\]

Trong đó \(s\) biểu diễn đặc điểm liên quan đến điều kiện, chẳng hạn dữ liệu đã có thứ tự, số phần tử đặc biệt hoặc mức cân bằng của cấu trúc. Truy hồi khi ấy mô tả cả kích thước và trạng thái:

\[
T(n,s)=c(n,s)+T(n',s')
\]

Nếu có nhiều trạng thái khả thi, thời gian xấu nhất lấy cực đại trên các trạng thái đầu vào hợp lệ:

\[
W(n)=\max_{s\in S_n}T(n,s)
\]

Việc bổ sung trạng thái giúp tránh một lỗi phổ biến: giả định thuật toán luôn có thể chọn nhánh đắt nhất ở mọi mức dù các lựa chọn trước đó đã làm thay đổi điều kiện của dữ liệu.

## 9. Quicksort: hai lời gọi con và phân hoạch do dữ liệu quyết định

Quicksort là ví dụ tốt để phân biệt nhánh được chọn với nhiều lời gọi đệ quy được thực hiện. Sau khi chọn pivot và phân hoạch, thuật toán gọi Quicksort trên cả hai phía. Số phần tử ở mỗi phía phụ thuộc vị trí pivot.

Nếu phía trái có \(k\) phần tử, phía phải có \(n-1-k\) phần tử, truy hồi thời gian là:

\[
T(n)=T(k)+T(n-1-k)+\Theta(n)
\]

Hai lời gọi đều được thực hiện nên phải cộng chi phí. Khi xét trường hợp xấu nhất trên vị trí pivot có thể xảy ra:

\[
W(n)=
\max_{0\leq k\leq n-1}
\left\{
W(k)+W(n-1-k)+\Theta(n)
\right\}
\]

Nếu pivot chia gần đều, hai bài toán con có kích thước xấp xỉ \(n/2\), dẫn đến:

\[
T(n)=2T(n/2)+\Theta(n)
=\Theta(n\log n)
\]

Nếu pivot luôn là phần tử nhỏ nhất hoặc lớn nhất, một phía có kích thước 0 và phía kia có kích thước \(n-1\):

\[
T(n)=T(n-1)+\Theta(n)
=\Theta(n^2)
\]

Điểm quan trọng: cực đại ở đây chọn cách phân hoạch bất lợi nhất; bên trong mỗi cách phân hoạch, hai lời gọi con vẫn được cộng vì cả hai đều chạy. Không được nhầm phép lấy cực đại trên các trường hợp đầu vào với phép kết hợp chi phí của những lời gọi thực sự được thực hiện.

## 10. Trường hợp xấu nhất và thời gian kỳ vọng

Phép cực đại phù hợp khi mục tiêu là thời gian xấu nhất. Nếu nhánh được chọn theo một biến ngẫu nhiên hoặc theo phân phối đầu vào, ta có thể cần truy hồi kỳ vọng.

Giả sử nhánh A được chọn với xác suất \(p(n)\), nhánh B với xác suất \(1-p(n)\). Nếu chi phí và trạng thái con của hai nhánh đã được xác định, kỳ vọng thời gian có dạng:

\[
\mathbb{E}[T(n)]
=p(n)\left(c_A(n)+\mathbb{E}[T(n_A)]\right)
+(1-p(n))\left(c_B(n)+\mathbb{E}[T(n_B)]\right)
\]

Đây là trung bình có trọng số xác suất, không phải cực đại. Nếu không có mô hình xác suất đáng tin cậy, không nên tự gán \(p(n)\); hãy phân tích trường hợp xấu nhất hoặc nêu rõ giả định về phân phối dữ liệu.

Một thuật toán có nhánh xấu nhất rất tốn kém vẫn có thể chạy nhanh trong thực tế nếu nhánh đó hiếm khi xảy ra. Tuy nhiên, kết luận về thời gian trung bình cần chứng minh dựa trên xác suất, còn cận xấu nhất vẫn hữu ích khi cần bảo đảm giới hạn thời gian.

## 11. Cách giải truy hồi có phép cực đại

Khi đã lập được truy hồi, có thể giải bằng các phương pháp quen thuộc:

**Khai triển truy hồi:** thay \(W(n)\) bằng biểu thức ở kích thước nhỏ hơn nhiều lần để nhận ra chuỗi kích thước và tổng chi phí.

**Cây truy hồi:** biểu diễn các lời gọi thành cây. Với nhánh được chọn, mỗi đường chạy đi theo một nhánh tại mỗi nút; trường hợp xấu nhất tìm đường hoặc chuỗi lựa chọn có tổng chi phí lớn nhất trong các đường khả thi. Với thuật toán thực hiện nhiều lời gọi con, cây có nhiều nhánh được thực thi và chi phí các nút được cộng.

**Chứng minh quy nạp:** đề xuất một cận \(O(f(n))\) hoặc \(\Omega(f(n))\), rồi thay giả thiết quy nạp vào truy hồi để chứng minh cận.

Khi truy hồi có điều kiện, cần xử lý riêng từng miền hoặc từng trạng thái. Không nên áp dụng một công thức giải duy nhất nếu nhánh được chọn thay đổi theo tính chẵn lẻ, giá trị đầu vào hoặc cấu trúc dữ liệu.

## 12. Quy trình lập truy hồi cho nhánh điều kiện

Khi phân tích một thuật toán có nhánh đệ quy, hãy làm theo các bước:

1. **Xác định đầu vào và kích thước:** nêu \(n\) đo số phần tử, số bit hay tham số nào.
2. **Viết điều kiện nhánh:** xác định chính xác điều kiện nào chọn A và điều kiện nào chọn B.
3. **Liệt kê nhánh khả thi:** kiểm tra mỗi nhánh có thể xảy ra với đầu vào hợp lệ ở kích thước đang xét không.
4. **Đếm chi phí tại lời gọi:** tính so sánh, phân hoạch, sao chép hoặc công việc trước lời gọi đệ quy.
5. **Xác định bài toán con:** ghi kích thước và trạng thái mới sau mỗi nhánh.
6. **Phân biệt một hay nhiều lời gọi:** chỉ một nhánh được chọn thì mô tả bằng điều kiện hoặc cực đại xấu nhất; nhiều lời gọi đều chạy thì cộng.
7. **Chọn mục tiêu phân tích:** xấu nhất dùng cực đại trên đầu vào khả thi; trung bình dùng kỳ vọng theo phân phối.
8. **Đặt điều kiện cơ sở:** bảo đảm kích thước giảm hoặc trạng thái tiến tới điểm dừng.
9. **Giải và kiểm tra cận:** chứng minh cả cận trên và cận dưới nếu muốn kết luận \(\Theta\).

Một kết luận tốt nên nêu rõ vì sao nhánh được chọn là khả thi và vì sao nó tạo ra cận. Ví dụ: “Mỗi lời gọi chỉ chọn một trong hai nhánh. Với mọi kích thước đủ lớn, tồn tại đầu vào khiến nhánh giảm một phần tử được chọn liên tiếp; mỗi lời gọi có chi phí hằng số. Vì vậy đường chạy này có \(\Theta(n)\) lời gọi và xác định cận xấu nhất \(\Theta(n)\).”

## 13. Những lỗi thường gặp

**Cộng chi phí hai nhánh if/else.** Hai nhánh loại trừ nhau không cùng chạy trong một lần gọi. Với thời gian xấu nhất, lấy cực đại trên các nhánh khả thi.

**Lấy cực đại thay cho tổng khi cả hai lời gọi đều chạy.** Merge sort và Quicksort gọi đệ quy trên cả hai phần dữ liệu. Chi phí hai bài toán con phải được cộng.

**Chọn nhánh đắt nhất mà bỏ qua điều kiện.** Nếu nhánh đó không thể xảy ra với đầu vào hợp lệ hoặc không thể tiếp tục xảy ra ở các mức sau, nó không tạo thành đường chạy xấu nhất giả định.

**Chỉ theo dõi kích thước mà bỏ qua trạng thái.** Điều kiện dựa trên dữ liệu có thể thay đổi sau mỗi lời gọi. Khi cần, hãy bổ sung tham số trạng thái vào truy hồi.

**Nhầm trường hợp xấu nhất với kỳ vọng.** Cực đại mô tả chi phí lớn nhất; kỳ vọng cần xác suất của từng nhánh.

**Quên chi phí tại lời gọi hiện tại.** Truy hồi phải cộng cả chi phí kiểm tra điều kiện, phân hoạch hoặc kết hợp kết quả, không chỉ ghi các lời gọi đệ quy.

**Không xác định điều kiện cơ sở.** Một truy hồi không có điểm dừng hoặc không giảm theo một đại lượng thích hợp có thể không mô tả thuật toán kết thúc.

## 14. Bài tập tự kiểm tra

**Bài 1.** Một hàm chỉ gọi một trong hai hàm con: nhánh A tốn \(\Theta(n)\), nhánh B tốn \(\Theta(n^2)\). Nếu cả hai nhánh đều khả thi ở kích thước \(n\), thời gian xấu nhất của lời gọi là bao nhiêu?

Đáp án: \(\Theta(n^2)\), vì chỉ một nhánh được chạy và nhánh B có chi phí lớn hơn.

**Bài 2.** Một hàm có truy hồi \(T(n)=T(n-1)+\Theta(1)\), với \(T(1)=\Theta(1)\). Thời gian là bao nhiêu?

Đáp án: \(\Theta(n)\), vì có tuyến tính số lời gọi, mỗi lời gọi thêm chi phí hằng số.

**Bài 3.** Với truy hồi theo điều kiện \(T(n)=T(n/2)+\Theta(1)\) khi \(n\) chẵn và \(T(n)=T(n-1)+\Theta(1)\) khi \(n\) lẻ, thời gian là bao nhiêu?

Đáp án: \(\Theta(\log n)\), vì sau tối đa hai lời gọi, kích thước giảm còn khoảng một nửa.

**Bài 4.** Một thuật toán gọi đệ quy trên cả hai nửa dữ liệu và tốn \(\Theta(n)\) để kết hợp. Nên cộng hay lấy cực đại hai lời gọi con?

Đáp án: Cộng. Truy hồi là \(T(n)=2T(n/2)+\Theta(n)\), có nghiệm \(\Theta(n\log n)\).

**Bài 5.** Quicksort có một phía rỗng và phía còn lại gồm \(n-1\) phần tử ở mọi bước. Truy hồi và thời gian là gì?

Đáp án: \(T(n)=T(n-1)+\Theta(n)\), nên \(T(n)=\Theta(n^2)\).

## 15. Kết luận

Với một điều kiện chọn một nhánh đệ quy, thời gian của đầu vào cụ thể đi theo nhánh được chọn. Thời gian xấu nhất lấy cực đại trên các nhánh và trạng thái đầu vào thực sự khả thi. Nếu thuật toán thực hiện nhiều lời gọi con, chi phí của những lời gọi đó phải được cộng; nếu nhánh được chọn theo xác suất, phân tích trung bình dùng kỳ vọng có trọng số.

Truy hồi chính xác cần phản ánh cả chi phí tại lời gọi, kích thước bài toán con, điều kiện chọn nhánh và điều kiện cơ sở. Khi các yếu tố này được mô tả đúng, ta có thể giải truy hồi và đưa ra kết luận có căn cứ về thời gian chạy của thuật toán.
