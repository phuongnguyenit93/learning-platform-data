# Cộng, nhân và lấy cực đại các hàm không âm

Khi phân tích một thuật toán, thời gian chạy thường gồm nhiều phần: một đoạn xử lý trước vòng lặp, phần thân vòng lặp, rồi một đoạn xử lý kết quả. Có lúc chương trình thực hiện hai công việc nối tiếp; có lúc một công việc được lặp bên trong công việc khác; có lúc chương trình chỉ chạy một trong hai nhánh. Để tìm độ phức tạp tổng thể, ta cần biết cách kết hợp các hàm chi phí bằng phép cộng, phép nhân và phép lấy cực đại.

Các quy tắc này giúp rút gọn biểu thức tiệm cận mà vẫn giữ đúng bản chất của thuật toán. Chúng dựa trên giả định các hàm chi phí không âm từ một ngưỡng đầu vào đủ lớn. Cũng cần phân biệt số hạng cố định với số hạng thay đổi theo \(n\): quy tắc “giữ hàm lớn nhất” áp dụng trực tiếp cho một số hữu hạn cố định các phần, nhưng không thể dùng nguyên xi cho một tổng có số phần thay đổi theo kích thước đầu vào.

## 1. Ôn lại ký hiệu tiệm cận

Xét hai hàm \(f(n)\) và \(g(n)\), với \(g(n)\) không âm và dương từ một ngưỡng đủ lớn. Ta dùng:

- \(f(n)=O(g(n))\) khi tồn tại hằng số \(c>0\) và \(n_0\) sao cho \(0\leq f(n)\leq c g(n)\) với mọi \(n\geq n_0\).
- \(f(n)=\Omega(g(n))\) khi tồn tại hằng số \(c>0\) và \(n_0\) sao cho \(f(n)\geq c g(n)\geq0\) với mọi \(n\geq n_0\).
- \(f(n)=\Theta(g(n))\) khi \(f(n)\) vừa là \(O(g(n))\), vừa là \(\Omega(g(n))\).

Các ký hiệu này so sánh tốc độ tăng trưởng khi \(n\) đủ lớn. Chúng không khẳng định hai hàm có cùng giá trị ở mọi đầu vào. Chẳng hạn:

\[
3n^2+5n+7=\Theta(n^2)
\]

vì khi \(n\) lớn, số hạng bậc hai chi phối các số hạng còn lại.

Trong bài này, khi viết các quy tắc cộng, nhân và cực đại, ta giả sử những hàm được kết hợp là không âm từ một ngưỡng đủ lớn. Giả định đó phù hợp với hàm đếm thời gian, số phép toán, bộ nhớ hoặc số lần truy cập dữ liệu.

## 2. Quy tắc cộng: các phần việc nối tiếp

Nếu một thuật toán thực hiện phần việc thứ nhất với chi phí \(T_1(n)\), sau đó thực hiện phần việc thứ hai với chi phí \(T_2(n)\), tổng chi phí là:

\[
T(n)=T_1(n)+T_2(n)
\]

Nếu:

\[
T_1(n)=O(f(n)),\qquad T_2(n)=O(g(n))
\]

thì:

\[
T(n)=O(f(n)+g(n))
\]

Với hai hàm không âm, tổng \(f(n)+g(n)\) nằm giữa hàm lớn hơn và hai lần hàm lớn hơn:

\[
\max(f(n),g(n))
\leq f(n)+g(n)
\leq 2\max(f(n),g(n))
\]

Do đó:

\[
f(n)+g(n)=\Theta(\max(f(n),g(n)))
\]

Đây là cơ sở của quy tắc thường dùng: với hai phần việc không âm, tổng của chúng có cùng bậc tiệm cận với phần có tốc độ tăng trưởng lớn hơn.

### Ví dụ rút gọn

Giả sử một thuật toán có ba giai đoạn:

- Đọc và khởi tạo dữ liệu: \(T_1(n)=O(n)\).
- Xử lý chính: \(T_2(n)=O(n^2)\).
- Ghi kết quả: \(T_3(n)=O(n\log n)\).

Tổng thời gian có cận:

\[
T(n)=O(n+n^2+n\log n)=O(n^2)
\]

Nếu các giai đoạn có chi phí tương ứng \(\Theta(n)\), \(\Theta(n^2)\), \(\Theta(n\log n)\), thì tổng là \(\Theta(n^2)\), vì giai đoạn bậc hai chi phối.

### Quy tắc cho một số hữu hạn phần việc

Với \(m\) hàm không âm, trong đó \(m\) là hằng số không phụ thuộc \(n\):

\[
\sum_{i=1}^{m}f_i(n)
=\Theta\left(\max_{1\leq i\leq m}f_i(n)\right)
\]

ở đây ta xét các hàm \(f_i\) không âm và hàm cực đại dương từ một ngưỡng đủ lớn. Nếu chỉ biết các cận trên \(T_i(n)=O(f_i(n))\), kết luận tương ứng là:

\[
\sum_{i=1}^{m}T_i(n)
=O\left(\max_{1\leq i\leq m}f_i(n)\right)
\]

Khi chỉ có cận trên, không được tự động kết luận \(\Theta\), vì các phần việc thực tế có thể nhỏ hơn cận đã cho.

## 3. Quy tắc lấy cực đại: chọn một trong các nhánh

Giả sử chương trình chọn một trong hai nhánh theo điều kiện:

    if condition:
        task_A()
    else:
        task_B()

Nếu đang phân tích thời gian trường hợp xấu nhất, một đầu vào chỉ thực hiện một nhánh. Chi phí lớn nhất trong hai nhánh là:

\[
T_{\text{branch}}(n)
=\max(T_A(n),T_B(n))
\]

Vì vậy, nếu \(T_A(n)=O(f(n))\) và \(T_B(n)=O(g(n))\), ta có:

\[
T_{\text{branch}}(n)=O(\max(f(n),g(n)))
\]

Nếu hai nhánh lần lượt có chi phí \(\Theta(f(n))\) và \(\Theta(g(n))\), thời gian trường hợp xấu nhất là:

\[
T_{\text{branch}}(n)=\Theta(\max(f(n),g(n)))
\]

Với hai hàm không âm, phép cộng và phép lấy cực đại có cùng bậc tiệm cận:

\[
f(n)+g(n)=\Theta(\max(f(n),g(n)))
\]

Điều đó không có nghĩa chương trình thực sự chạy cả hai nhánh. Phép cực đại mô tả lựa chọn nhánh tốn thời gian nhất trong phân tích trường hợp xấu nhất; phép cộng mô tả hai phần việc được thực hiện nối tiếp. Chúng có thể cho cùng bậc tiệm cận nhưng biểu diễn cấu trúc thực thi khác nhau.

### Ví dụ

Một chương trình kiểm tra điều kiện đầu vào trong \(O(n)\). Nếu dữ liệu thưa, chương trình chạy thuật toán A có thời gian \(\Theta(n\log n)\); nếu dữ liệu dày, chương trình chạy thuật toán B có thời gian \(\Theta(n^2)\). Khi chỉ biết kích thước \(n\) và xét trường hợp xấu nhất:

\[
T(n)=O(n+\max(n\log n,n^2))=O(n^2)
\]

Nếu với mọi \(n\) đủ lớn đều tồn tại đầu vào hợp lệ chọn nhánh B và cận của nhánh B là chặt, thời gian xấu nhất có bậc \(\Theta(n^2)\).

Nếu chương trình thực hiện cả A và B để so sánh kết quả, đó là hai phần việc nối tiếp và phải cộng chi phí của chúng. Không dùng phép cực đại để mô tả một chương trình thực hiện đầy đủ cả hai công việc.

## 4. Quy tắc nhân: công việc lồng nhau

Khi một phần việc được lặp lại nhiều lần, chi phí của phần việc đó được nhân với số lần lặp. Ví dụ, nếu vòng ngoài chạy \(n\) lần và mỗi lần thực hiện một thao tác có chi phí hằng số, tổng thời gian là \(\Theta(n)\).

Với hai hàm không âm, nếu:

\[
T_1(n)=O(f(n)),\qquad T_2(n)=O(g(n))
\]

thì:

\[
T_1(n)\,T_2(n)=O(f(n)g(n))
\]

Nếu \(T_1(n)=\Theta(f(n))\) và \(T_2(n)=\Theta(g(n))\), đồng thời các hàm tham chiếu dương từ một ngưỡng đủ lớn, ta có:

\[
T_1(n)\,T_2(n)=\Theta(f(n)g(n))
\]

### Ví dụ hai vòng lặp độc lập

    for i = 1 to n:
        for j = 1 to n:
            work()

Với mỗi giá trị \(i\), vòng trong chạy \(n\) lần. Vòng ngoài có \(n\) lượt, nên:

\[
T(n)=n\cdot n=n^2=\Theta(n^2)
\]

Nếu vòng ngoài chạy \(n\) lần, mỗi lượt thực hiện một thuật toán có chi phí \(\Theta(n\log n)\), tổng chi phí là:

\[
T(n)=n\cdot\Theta(n\log n)
=\Theta(n^2\log n)
\]

### Không phải mọi vòng lặp lồng nhau đều là tích đơn giản

Nếu giới hạn vòng trong phụ thuộc vào chỉ số \(i\), số lần thực hiện phải được viết thành tổng:

    for i = 1 to n:
        for j = 1 to i:
            work()

Khi đó:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

Ta có thể dùng \(n\) nhân với cận trên \(n\) để suy ra \(O(n^2)\), nhưng tích đó chưa cho số lần thực hiện chính xác. Nếu cần chứng minh cận chặt hoặc phân tích cấu trúc phụ thuộc, hãy lập tổng.

Quy tắc nhân hữu ích khi mỗi lượt thực hiện cùng một lượng công việc hoặc một lượng công việc có cùng cận theo \(n\). Khi chi phí thay đổi theo lượt, phải cộng chi phí từng lượt.

## 5. Kết hợp cả cộng, nhân và cực đại

Một thuật toán thực tế có thể chứa nhiều cấu trúc điều khiển. Ta phân tích từng phần rồi kết hợp theo cách chương trình thực thi.

Xét giả mã:

    read_input()
    for i = 1 to n:
        for j = 1 to n:
            process(i, j)
    if condition:
        method_A()
    else:
        method_B()
    write_output()

Giả sử:

- Đọc đầu vào tốn \(\Theta(n)\).
- Hai vòng lặp lồng nhau tốn \(\Theta(n^2)\).
- Nhánh A tốn \(\Theta(n\log n)\).
- Nhánh B tốn \(\Theta(n^3)\).
- Ghi đầu ra tốn \(\Theta(n)\).

Trong trường hợp xấu nhất:

\[
\begin{aligned}
T(n)
&=\Theta(n)+\Theta(n^2)\\
&\quad+\Theta(\max(n\log n,n^3))+\Theta(n)\\
&=\Theta(n^3)
\end{aligned}
\]

Ta dùng phép cộng cho các giai đoạn nối tiếp, phép nhân để đếm hai vòng lặp lồng nhau và phép cực đại cho hai nhánh loại trừ nhau. Sau đó rút gọn tổng bằng cách giữ bậc lớn nhất.

## 6. Ví dụ theo số phép toán cụ thể

Xét chương trình gồm ba phần:

    for i = 1 to n:
        a[i] = 0

    for i = 1 to n:
        for j = 1 to i:
            a[i] = a[i] + 1

    for i = 1 to n:
        output(a[i])

Phần thứ nhất thực hiện \(n\) lần gán. Phần thứ hai thực hiện:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}
\]

lần cập nhật. Phần thứ ba thực hiện \(n\) lần xuất kết quả. Nếu mỗi thao tác có chi phí hằng số:

\[
\begin{aligned}
T(n)
&=c_1n+c_2\frac{n(n+1)}{2}+c_3n+c_0\\
&=\Theta(n^2)
\end{aligned}
\]

Các hằng số \(c_0,c_1,c_2,c_3\) biểu diễn chi phí đơn vị. Chúng có thể ảnh hưởng thời gian thực tế nhưng không làm thay đổi bậc tiệm cận khi \(c_2>0\).

Ví dụ này cho thấy ta có thể lập biểu thức chi phí chi tiết trước, sau đó mới rút gọn bằng quy tắc cộng và các công thức tổng.

## 7. Cận trên, cận dưới và cận chặt khi kết hợp hàm

Các quy tắc cộng và nhân áp dụng riêng cho từng loại cận. Cần giữ đúng ký hiệu đã biết:

| Thông tin ban đầu | Kết luận hợp lệ |
|---|---|
| \(f=O(a)\), \(g=O(b)\) | \(f+g=O(a+b)\) |
| \(f=\Omega(a)\), \(g=\Omega(b)\) | \(f+g=\Omega(a+b)\) |
| \(f=\Theta(a)\), \(g=\Theta(b)\) | \(f+g=\Theta(a+b)\) |
| \(f=O(a)\), \(g=O(b)\), các hàm không âm | \(fg=O(ab)\) |
| \(f=\Omega(a)\), \(g=\Omega(b)\), các hàm không âm | \(fg=\Omega(ab)\) |
| \(f=\Theta(a)\), \(g=\Theta(b)\), các hàm tham chiếu dương | \(fg=\Theta(ab)\) |

Vì \(a+b=\Theta(\max(a,b))\) với \(a,b\) không âm, có thể thay tổng hai hàm tham chiếu bằng cực đại khi chỉ cần bậc tiệm cận. Tuy nhiên, cận trên cộng với cận trên chỉ tạo ra cận trên; nó không tự tạo ra cận chặt.

### Ví dụ về việc không được suy ra cận chặt

Giả sử ta chỉ biết \(T_1(n)=O(n^2)\) và \(T_2(n)=O(n)\). Ta kết luận được:

\[
T_1(n)+T_2(n)=O(n^2)
\]

Nhưng không thể kết luận tổng là \(\Theta(n^2)\). Chẳng hạn, \(T_1(n)=1\) cũng thỏa \(O(n^2)\), và tổng khi đó chỉ có thể là \(\Theta(n)\) nếu \(T_2(n)=\Theta(n)\). Muốn có kết luận \(\Theta(n^2)\), cần một cận dưới tương ứng cho ít nhất phần chi phối.

## 8. Cẩn thận với số lượng số hạng phụ thuộc n

Quy tắc tổng hữu hạn dùng trực tiếp cho một số lượng phần cố định. Nếu số lượng số hạng tăng theo \(n\), số lần cộng cũng có thể làm tăng bậc kết quả.

Ví dụ:

\[
\sum_{i=1}^{n}1=n
\]

Mỗi số hạng đều bằng 1 và cực đại của một số hạng là 1, nhưng tổng có \(n\) số hạng nên bằng \(n\), không phải \(\Theta(1)\).

Tương tự:

\[
\sum_{i=1}^{n}i=\Theta(n^2)
\]

Không thể chỉ lấy cực đại \(n\) của một số hạng rồi kết luận tổng là \(\Theta(n)\). Có \(n\) số hạng với giá trị tăng dần; phải tính tổng hoặc dùng chặn phù hợp.

Một cách chặn tổng không âm là:

\[
\max_i f_i(n)
\leq\sum_{i=1}^{m(n)}f_i(n)
\leq m(n)\max_i f_i(n)
\]

Trong đó \(m(n)\) là số lượng số hạng. Nếu \(m(n)\) là hằng số, hai cận khác nhau tối đa một hệ số hằng. Nếu \(m(n)\) tăng theo \(n\), hệ số này có thể làm thay đổi độ phức tạp.

Ví dụ, nếu có \(n\) phần tử và mỗi phần tử cần tối đa \(O(\log n)\) thao tác, tổng chi phí là \(O(n\log n)\), không phải \(O(\log n)\).

## 9. Khi nào dùng tổng, tích hoặc cực đại?

Có thể chọn phép kết hợp bằng cách nhìn vào cấu trúc thực thi:

| Cấu trúc thuật toán | Phép kết hợp | Lý do |
|---|---|---|
| Hai đoạn lệnh chạy lần lượt | Cộng | Cả hai phần đều được thực hiện |
| Một trong hai nhánh điều kiện | Cực đại cho trường hợp xấu nhất | Chỉ một nhánh được thực hiện |
| Vòng lặp chạy \(n\) lần, mỗi lần cùng chi phí \(g(n)\) | Nhân \(n\cdot g(n)\) | Công việc lặp lại \(n\) lần |
| Vòng trong có số lần lặp phụ thuộc chỉ số ngoài | Tổng \(\sum_i g(i)\) | Chi phí mỗi lượt khác nhau |
| Nhiều bộ xử lý cùng làm việc | Không mặc định dùng tổng thời gian | Cần phân biệt tổng công việc và thời gian song song |

Đặc biệt, thời gian trường hợp xấu nhất của hai nhánh loại trừ nhau thường dùng cực đại. Nếu mục tiêu là thời gian trung bình theo xác suất nhánh, cần dùng kỳ vọng có trọng số:

\[
\mathbb{E}[T]=pT_A+(1-p)T_B
\]

với \(p\) là xác suất nhánh A được chọn. Phép cực đại không mô tả thời gian trung bình, còn phép cộng đơn thuần cũng không mô tả kỳ vọng nếu không có trọng số xác suất.

## 10. Các lỗi thường gặp

**Cộng hai cận trên rồi khẳng định cận chặt.** Từ \(T_1=O(f)\) và \(T_2=O(g)\), chỉ suy ra tổng là \(O(f+g)\). Cần thêm cận dưới để kết luận \(\Theta\).

**Dùng cực đại cho các phần việc đều được thực hiện.** Nếu chương trình chạy hai đoạn lệnh nối tiếp, phải cộng chi phí. Cực đại chỉ mô tả lựa chọn một trong các phương án hoặc được dùng để rút gọn bậc của một tổng không âm có số phần cố định.

**Dùng phép nhân cho vòng lặp có giới hạn thay đổi.** Nếu vòng trong chạy \(i\) lần ở lượt ngoài thứ \(i\), hãy lập tổng \(\sum_{i=1}^{n}i\). Phép nhân với cận lớn nhất có thể cho một cận trên nhưng không nhất thiết là biểu thức chính xác.

**Bỏ qua số lượng phần việc.** Một thao tác \(O(1)\) được thực hiện \(n\) lần tạo thành \(O(n)\), không phải \(O(1)\).

**Áp dụng quy tắc cho hàm âm mà không kiểm tra điều kiện.** Các bất đẳng thức liên hệ tổng và cực đại trong bài này dựa trên tính không âm. Với biểu thức có số hạng âm, triệt tiêu có thể xảy ra và phải phân tích lại.

**Nhầm trường hợp xấu nhất với trung bình.** Lấy cực đại giữa các nhánh cho cận xấu nhất. Phân tích trung bình cần phân phối xác suất hoặc giả định về đầu vào.

## 11. Quy trình rút gọn biểu thức độ phức tạp

Khi phân tích một thuật toán có nhiều phần, hãy làm theo các bước:

1. Chia chương trình thành các đoạn lệnh, vòng lặp và nhánh điều kiện.
2. Viết hàm chi phí cho từng phần, theo cùng tham số đầu vào.
3. Dùng tổng cho các phần nối tiếp; dùng cực đại cho các nhánh loại trừ nhau trong trường hợp xấu nhất.
4. Dùng tích khi một lượng công việc được lặp lại cùng số lần; dùng tổng theo chỉ số nếu số lần lặp thay đổi qua từng lượt.
5. Giữ đúng loại cận đang có: \(O\), \(\Omega\) hoặc \(\Theta\).
6. Rút gọn tổng hữu hạn bằng hàm lớn nhất, nếu các hàm không âm.
7. Kiểm tra số lượng số hạng có phụ thuộc \(n\) hay không.
8. Nêu giả định về mô hình chi phí, kích thước phần tử và trường hợp đang xét.

Ví dụ kết luận tốt: “Hai giai đoạn đầu chạy nối tiếp với chi phí lần lượt \(\Theta(n)\) và \(\Theta(n^2)\). Sau đó chương trình chọn một trong hai nhánh có chi phí \(\Theta(n\log n)\) và \(\Theta(n^3)\). Vì vậy thời gian trường hợp xấu nhất là \(\Theta(n+n^2+\max(n\log n,n^3))=\Theta(n^3)\).”

Khi hiểu rõ ý nghĩa của phép cộng, phép nhân và phép cực đại, ta có thể chuyển cấu trúc chương trình thành biểu thức chi phí có hệ thống. Đây là bước trung gian quan trọng trước khi rút gọn bằng ký pháp tiệm cận và đánh giá hiệu quả của thuật toán theo quy mô đầu vào.
