# Vòng lặp lặp đến hội tụ và điều kiện dừng phụ thuộc dữ liệu

Không phải vòng lặp nào cũng biết trước số lần thực hiện. Một vòng lặp có thể tiếp tục cho đến khi tìm thấy phần tử, hàng đợi rỗng, sai số đủ nhỏ, hoặc thuật toán không còn cải thiện kết quả. Khi đó, số vòng lặp phụ thuộc vào dữ liệu và trạng thái được tạo ra trong quá trình chạy.

Với kiểu vòng lặp này, phân tích độ phức tạp không thể chỉ đếm số lần lặp theo một hằng số đã biết. Ta cần hiểu điều kiện dừng, chứng minh vòng lặp có tiến triển, xác định khi nào nó chắc chắn kết thúc và ước lượng số lần lặp theo kích thước đầu vào hoặc độ chính xác yêu cầu.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích vòng lặp dừng theo dữ liệu giúp kết nối mô hình vòng lặp, tính đúng đắn và độ phức tạp. Bài học này trình bày cách mô hình hóa điều kiện dừng, phân biệt kết thúc hữu hạn với hội tụ, chọn thước đo tiến triển, phân tích số vòng lặp và áp dụng vào tìm kiếm, chia đôi khoảng và phương pháp Newton.

## 1. Vòng lặp có điều kiện dừng phụ thuộc dữ liệu

Một vòng lặp cố định số lần thường có dạng: thực hiện thân vòng lặp đúng \(k\) lần. Nếu mỗi lần tốn \(O(1)\), tổng thời gian là \(O(k)\).

Ngược lại, vòng lặp phụ thuộc dữ liệu thường có dạng:

~~~python
while condition(state):
    state = update(state)
~~~

Ở đây:

- state biểu diễn dữ liệu hoặc trạng thái hiện tại.
- condition(state) quyết định có thực hiện vòng tiếp theo hay không.
- update(state) thay đổi trạng thái sau mỗi lần lặp.

Số lần lặp không nhất thiết được ghi trực tiếp trong mã. Nó được xác định bởi dữ liệu đầu vào, trạng thái ban đầu, quy tắc cập nhật và điều kiện dừng.

Ví dụ:

~~~python
while index < len(values) and values[index] != target:
    index += 1
~~~

Vòng lặp dừng khi tìm thấy giá trị cần tìm hoặc đã kiểm tra hết danh sách. Nếu phần tử nằm ở đầu, số lần lặp nhỏ; nếu nằm ở cuối hoặc không tồn tại, số lần lặp có thể gần bằng kích thước dữ liệu.

Một ví dụ khác:

~~~python
while error > tolerance:
    estimate = improve(estimate)
    error = measure_error(estimate)
~~~

Vòng lặp tiếp tục cho đến khi sai số không vượt quá ngưỡng yêu cầu. Số vòng lặp phụ thuộc vào tốc độ giảm sai số và giá trị tolerance.

## 2. Mô hình hóa số lần lặp bằng trạng thái

Gọi trạng thái sau \(k\) lần cập nhật là \(x_k\). Vòng lặp kiểm tra một điều kiện \(P(x_k)\) trước khi thực hiện lần lặp tiếp theo.

Số lần lặp dừng có thể được mô tả:

\[
\tau=\min\{k\geq0\mid P(x_k)\text{ sai}\}
\]

Nếu điều kiện đã sai ở trạng thái ban đầu, \(\tau=0\). Nếu không tồn tại trạng thái nào làm điều kiện sai, vòng lặp không kết thúc và ta có thể xem \(\tau=\infty\).

Cách mô hình hóa này giúp tách ba câu hỏi:

1. **Điều kiện nào làm vòng lặp tiếp tục?** Ví dụ sai số còn lớn hơn tolerance.
2. **Trạng thái thay đổi ra sao?** Ví dụ sai số giảm sau mỗi lần cập nhật.
3. **Sau bao nhiêu lần điều kiện trở thành sai?** Đây là số vòng lặp cần phân tích.

Một vòng lặp đúng phải có điều kiện dừng phù hợp với mục tiêu bài toán và quy tắc cập nhật phải đưa trạng thái đến gần điều kiện dừng. Chỉ viết được một biểu thức while chưa chứng minh chương trình sẽ kết thúc.

## 3. Phân biệt kết thúc hữu hạn và hội tụ

Hai khái niệm này liên quan nhưng không giống nhau.

**Kết thúc hữu hạn (termination)** nghĩa là vòng lặp thực hiện một số hữu hạn lần rồi dừng. Để chứng minh, ta thường tìm một đại lượng tiến triển có giới hạn và thay đổi theo hướng bắt buộc dẫn đến điều kiện dừng.

**Hội tụ (convergence)** nghĩa là dãy trạng thái hoặc kết quả tiến gần đến một giới hạn. Một dãy có thể hội tụ nhưng không bao giờ đạt chính xác giới hạn đó sau một số hữu hạn bước.

Ví dụ:

\[
x_{k+1}=\frac{x_k}{2},\qquad x_0=1
\]

Ta có:

\[
x_k=\frac{1}{2^k}
\]

Dãy tiến về 0 khi \(k\) tăng vô hạn, nhưng \(x_k\) không bằng 0 với bất kỳ \(k\) hữu hạn nào trong số học thực chính xác.

Vì vậy, vòng lặp sau có thể không kết thúc:

~~~python
x = 1.0
while x != 0.0:
    x = x / 2.0
~~~

Trong số học thực lý tưởng, giá trị luôn dương và chỉ tiến gần về 0. Trong số học dấu phẩy động, phép chia cuối cùng có thể tạo ra số 0 do giới hạn biểu diễn, nhưng dựa vào hiện tượng đó không phải là một điều kiện dừng toán học đáng tin cậy.

Nếu mục tiêu là xấp xỉ 0, hãy dùng điều kiện có ngưỡng:

~~~python
x = 1.0
while abs(x) > tolerance:
    x = x / 2.0
~~~

Với tolerance dương, vòng lặp có thể kết thúc sau hữu hạn lần. Ta không cần chờ đạt chính xác giới hạn.

### Bảng phân biệt

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Kết thúc hữu hạn | Vòng lặp có dừng sau hữu hạn bước không? | Bộ đếm nguyên giảm về 0 |
| Hội tụ | Dãy trạng thái có tiến gần một giới hạn không? | \(x_k=2^{-k}\) tiến về 0 |
| Dừng xấp xỉ | Sai số có đạt ngưỡng hữu hạn không? | Dừng khi \(|x_k|\leq\varepsilon\) |
| Không hội tụ | Trạng thái có thể dao động hoặc đi xa giới hạn không? | Lặp \(x_{k+1}=-x_k\) với \(x_0\neq0\) |

Một thuật toán lặp số thường kết hợp hội tụ với điều kiện dừng xấp xỉ. Phân tích phải chỉ ra cả hai: phương pháp có tiến gần nghiệm hay không, và tiêu chuẩn dừng có được thỏa sau hữu hạn bước hay không.

## 4. Chứng minh vòng lặp kết thúc bằng thước đo tiến triển

Một kỹ thuật phổ biến là xác định một đại lượng đo phần công việc còn lại. Đại lượng đó phải thay đổi theo hướng có lợi sau mỗi lần lặp.

### Hàm xếp hạng giảm

Một hàm xếp hạng (ranking function) ánh xạ trạng thái vào tập số nguyên không âm:

\[
V(x)\in\mathbb{N}
\]

Nếu mỗi lần lặp đều làm:

\[
V(x_{k+1})<V(x_k)
\]

thì vòng lặp không thể tiếp tục vô hạn, vì không có chuỗi giảm nghiêm ngặt vô hạn trong tập số nguyên không âm.

Ví dụ:

~~~python
remaining = len(items)

while remaining > 0:
    process_one_item()
    remaining -= 1
~~~

Chọn \(V=remaining\). Mỗi lần lặp giảm \(V\) đi 1 và \(V\) không âm. Vì vậy vòng lặp dừng sau đúng len(items) lần nếu thân vòng lặp luôn thực hiện được.

### Đại lượng giảm theo một lượng tối thiểu

Không nhất thiết phải giảm đúng 1. Nếu \(V\geq0\) và mỗi lần lặp giảm ít nhất \(\delta>0\):

\[
V(x_{k+1})\leq V(x_k)-\delta
\]

thì số lần lặp bị chặn bởi:

\[
\tau\leq\left\lceil\frac{V(x_0)}{\delta}\right\rceil
\]

Điều kiện giảm tối thiểu là quan trọng. Chỉ biết \(V\) giảm nghiêm ngặt nhưng có thể giảm nhỏ tùy ý chưa đủ để suy ra một cận số bước đơn giản nếu \(V\) là số thực.

### Thước đo từ điển

Một số thuật toán có nhiều đại lượng tiến triển. Khi đó có thể dùng bộ \((V_1,V_2,\ldots,V_m)\) và so sánh theo thứ tự từ điển: thành phần đầu tiên khác nhau phải giảm, còn các thành phần trước nó giữ nguyên.

Ví dụ một thuật toán có thể giảm số phần tử chưa xử lý; khi số đó không đổi, nó giảm số bước phụ còn lại trong giai đoạn hiện tại. Cách chứng minh này cần xác định rõ thứ tự ưu tiên và miền giá trị của từng thành phần.

## 5. Bất biến vòng lặp và thước đo tiến triển có vai trò khác nhau

Bất biến vòng lặp (loop invariant) là mệnh đề luôn đúng tại một điểm xác định trong quá trình lặp. Nó giúp chứng minh kết quả được tính đúng.

Thước đo tiến triển giúp chứng minh vòng lặp kết thúc và hỗ trợ đếm số lần lặp.

Ví dụ khi tìm kiếm tuyến tính:

- Bất biến: trước mỗi lần kiểm tra chỉ số index, mọi phần tử ở vị trí nhỏ hơn index đều khác target.
- Thước đo tiến triển: số phần tử chưa kiểm tra, bằng \(n-index\), giảm 1 sau mỗi lần lặp.
- Điều kiện dừng: tìm thấy target hoặc index đạt \(n\).

Bất biến giải thích vì sao nếu tìm thấy thì vị trí đó là lần xuất hiện đầu tiên (nếu duyệt từ trái sang phải). Thước đo giải thích vì sao thuật toán không thể kiểm tra vô hạn phần tử trong một danh sách hữu hạn.

Một chứng minh đầy đủ thường cần cả hai, cùng với điều kiện ban đầu và điều kiện kết thúc.

## 6. Điều kiện dừng dựa trên sai số

Trong các thuật toán số, điều kiện dừng thường dựa vào sai số hoặc phần dư (residual).

Một tiêu chuẩn phổ biến là:

\[
|x_{k+1}-x_k|\leq\varepsilon
\]

Nó dừng khi hai kết quả liên tiếp đủ gần nhau.

Một tiêu chuẩn khác là:

\[
|f(x_k)|\leq\varepsilon
\]

Nó dừng khi giá trị hàm tại ước lượng đủ gần 0.

Hai tiêu chuẩn này đo những điều khác nhau. Bước cập nhật nhỏ không luôn có nghĩa nghiệm đã chính xác: thuật toán có thể bị kẹt ở một vùng mà bước đi rất nhỏ nhưng residual vẫn lớn. Ngược lại, residual nhỏ cũng cần được diễn giải theo tính chất của bài toán và độ nhạy của hàm.

### Sai số tuyệt đối và sai số tương đối

Sai số tuyệt đối đo khoảng cách trực tiếp:

\[
e_{\mathrm{abs}}=|x-x^*|
\]

Sai số tương đối so sánh sai lệch với độ lớn của giá trị tham chiếu:

\[
e_{\mathrm{rel}}=
\frac{|x-x^*|}{|x^*|}
\]

Khi không biết nghiệm chính xác \(x^*\), chương trình thường dùng một tiêu chuẩn kết hợp dung sai tuyệt đối và tương đối:

\[
|x_{k+1}-x_k|
\leq
\mathrm{atol}+
\mathrm{rtol}\cdot
\max(|x_k|,|x_{k+1}|)
\]

- atol phù hợp để kiểm soát sai số khi giá trị gần 0.
- rtol giúp tiêu chuẩn thích ứng với thang độ lớn của kết quả.

Không nên chọn một tolerance tùy tiện. Ngưỡng cần phù hợp với đơn vị đo, độ lớn dữ liệu, độ chính xác máy và yêu cầu của ứng dụng.

## 7. Phân tích số vòng lặp khi sai số giảm theo cấp số nhân

Giả sử sai số \(r_k\) không âm và sau mỗi lần lặp thỏa mãn:

\[
r_{k+1}\leq q r_k,\qquad 0<q<1
\]

Khi đó:

\[
r_k\leq q^k r_0
\]

Vòng lặp dừng khi \(r_k\leq\varepsilon\). Ta cần:

\[
q^k r_0\leq\varepsilon
\]

Với \(0<\varepsilon<r_0\), số lần lặp đủ để bảo đảm điều kiện dừng thỏa:

\[
k\geq
\frac{\ln(r_0/\varepsilon)}{\ln(1/q)}
\]

Do đó:

\[
\tau=
O\left(\log\frac{r_0}{\varepsilon}\right)
\]

với \(q\) cố định.

Kết quả này cho thấy số vòng lặp tăng theo logarit của độ chính xác cần đạt. Muốn sai số nhỏ hơn 10 lần không nhất thiết cần gấp 10 lần số vòng lặp; nếu sai số giảm theo tỷ lệ cố định, số bước chỉ tăng thêm một lượng tỷ lệ với \(\log 10\).

### Ví dụ: giảm một nửa sai số

Giả sử \(r_0=1\), mỗi bước giảm sai số còn một nửa, và yêu cầu \(\varepsilon=10^{-6}\). Ta cần:

\[
\frac{1}{2^k}\leq10^{-6}
\]

hay:

\[
k\geq\log_2(10^6)
\]

Vì vậy, khoảng 20 bước là đủ. Cận tổng quát là:

\[
k=\left\lceil\log_2(r_0/\varepsilon)\right\rceil
\]

nếu quan hệ giảm một nửa đúng ở mọi bước.

Nếu \(q\) thay đổi theo trạng thái hoặc không có một cận trên cố định nhỏ hơn 1, không thể áp dụng trực tiếp công thức này.

## 8. Ví dụ: tìm kiếm tuyến tính với điều kiện dừng phụ thuộc dữ liệu

Cho mảng có \(n\) phần tử và cần tìm khóa \(x\). Vòng lặp dừng khi:

- Tìm thấy phần tử bằng \(x\), hoặc
- Đã kiểm tra hết mảng.

~~~python
def linear_search(values, target):
    index = 0

    while index < len(values) and values[index] != target:
        index += 1

    if index < len(values):
        return index
    return -1
~~~

Gọi \(j\) là chỉ số xuất hiện đầu tiên của khóa, nếu khóa tồn tại.

- Nếu \(x\) ở vị trí đầu tiên, vòng lặp không chạy.
- Nếu \(x\) ở vị trí \(j\), vòng lặp chạy \(j\) lần.
- Nếu \(x\) không tồn tại, vòng lặp chạy \(n\) lần.

Do đó, thời gian chạy phụ thuộc dữ liệu:

\[
T(n)=O(n)
\]

Trong trường hợp xấu nhất, số phép kiểm tra là \(n\), nên cận xấu nhất là \(\Theta(n)\). Nếu khóa xuất hiện đều ở một trong \(n\) vị trí và chắc chắn tồn tại, số lần kiểm tra trung bình là:

\[
\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
=\Theta(n)
\]

Nếu xác suất không tồn tại cũng đáng kể, cần đưa trường hợp đó vào phân phối khi tính kỳ vọng.

Ví dụ này cho thấy cùng một đoạn mã có thể chạy 0, vài hoặc \(n\) vòng lặp tùy dữ liệu. Khi báo cáo độ phức tạp, cần nói rõ đang dùng trường hợp tốt nhất, xấu nhất hay kỳ vọng.

## 9. Ví dụ hội tụ: phương pháp chia đôi khoảng

Giả sử cần tìm nghiệm của \(f(x)=0\) trên đoạn \([a,b]\), với \(f\) liên tục và \(f(a)\), \(f(b)\) trái dấu. Theo định lý giá trị trung gian, đoạn này chứa ít nhất một nghiệm.

Phương pháp chia đôi (bisection) tính trung điểm:

\[
m=\frac{a+b}{2}
\]

Sau đó giữ lại nửa đoạn vẫn có hai đầu mút trái dấu. Độ rộng đoạn giảm một nửa sau mỗi bước:

\[
b_k-a_k=\frac{b_0-a_0}{2^k}
\]

Nếu dừng khi độ rộng đoạn không vượt quá \(\varepsilon\):

\[
b_k-a_k\leq\varepsilon
\]

thì cần:

\[
k\geq
\log_2\left(\frac{b_0-a_0}{\varepsilon}\right)
\]

Số vòng lặp là:

\[
O\left(\log\frac{b_0-a_0}{\varepsilon}\right)
\]

Mỗi vòng lặp chỉ cần tính hàm tại trung điểm và cập nhật một đầu mút, nên nếu chi phí tính \(f\) là \(C_f\), tổng thời gian là:

\[
O\left(C_f\log\frac{b_0-a_0}{\varepsilon}\right)
\]

### Mã giả

~~~python
def bisection(f, left, right, tolerance):
    if tolerance <= 0:
        raise ValueError("Tolerance phai duong")

    f_left = f(left)
    f_right = f(right)

    if f_left == 0:
        return left
    if f_right == 0:
        return right
    if f_left * f_right > 0:
        raise ValueError("Khoang ban dau khong bao dau nghiem")

    while right - left > tolerance:
        middle = (left + right) / 2
        f_middle = f(middle)

        if f_middle == 0:
            return middle
        if f_left * f_middle < 0:
            right = middle
            f_right = f_middle
        else:
            left = middle
            f_left = f_middle

    return (left + right) / 2
~~~

Vòng lặp kết thúc vì độ rộng đoạn giảm theo cấp số nhân và tolerance dương. Điều kiện liên tục và đổi dấu ở đoạn đầu bảo đảm còn giữ được ít nhất một nghiệm trong đoạn sau mỗi lần cập nhật.

Nếu tolerance bằng 0, điều kiện độ rộng dương có thể không bao giờ sai trong số học thực. Vì vậy cần kiểm tra tham số đầu vào và đặt ngưỡng dương phù hợp.

## 10. Ví dụ hội tụ: phương pháp Newton

Phương pháp Newton tìm nghiệm gần đúng của \(f(x)=0\) bằng công thức:

\[
x_{k+1}
=
x_k-\frac{f(x_k)}{f'(x_k)}
\]

Một tiêu chuẩn dừng có thể dùng residual:

\[
|f(x_k)|\leq\varepsilon_f
\]

hoặc độ lớn bước cập nhật:

\[
|x_{k+1}-x_k|\leq\varepsilon_x
\]

Trong vùng lân cận nghiệm đơn, nếu các giả định khả vi và điều kiện ban đầu phù hợp, phương pháp Newton thường có hội tụ bậc hai: sai số ở bước sau tỷ lệ với bình phương sai số bước trước khi đủ gần nghiệm.

Điều đó có thể làm số vòng lặp nhỏ trong thực tế. Tuy nhiên, Newton không bảo đảm hội tụ từ mọi giá trị khởi tạo. Đạo hàm có thể bằng 0 hoặc rất nhỏ; bước cập nhật có thể đi xa nghiệm; dãy có thể dao động hoặc phân kỳ.

### Mã minh họa có kiểm tra

~~~python
import math

def newton(f, derivative, x, x_tolerance, f_tolerance, max_iterations):
    for _ in range(max_iterations):
        fx = f(x)

        if abs(fx) <= f_tolerance:
            return x

        dfx = derivative(x)
        if dfx == 0:
            raise ValueError("Dao ham bang 0")

        next_x = x - fx / dfx

        if not math.isfinite(next_x):
            raise ValueError("Buoc cap nhat khong huu han")

        next_residual = abs(f(next_x))
        step_size = abs(next_x - x)

        if (step_size <= x_tolerance
                and next_residual <= f_tolerance):
            return next_x

        x = next_x

    if abs(f(x)) <= f_tolerance:
        return x

    raise RuntimeError("Chua dat tieu chuan dung")
~~~

Ví dụ dùng hai ngưỡng riêng vì bước cập nhật và giá trị hàm có thể có đơn vị hoặc thang đo khác nhau. Giới hạn max_iterations giúp chương trình kiểm soát thời gian chạy khi phương pháp không hội tụ. Tuy nhiên, chạm giới hạn không có nghĩa nghiệm đã được tìm thấy; đó là một trạng thái thất bại cần được báo rõ.

## 11. Điều kiện dừng dựa trên dữ liệu có thể có nhiều dạng

Ngoài sai số, vòng lặp có thể dừng theo các tín hiệu khác nhau:

| Điều kiện dừng | Ví dụ | Điều cần phân tích |
|---|---|---|
| Tìm thấy mục tiêu | Tìm khóa trong mảng | Vị trí mục tiêu hoặc khả năng không tồn tại |
| Hết dữ liệu | Đọc đến cuối tệp | Số bản ghi và chi phí đọc |
| Cấu trúc rỗng | Xử lý đến khi hàng đợi rỗng | Số phần tử được thêm vào và lấy ra |
| Không còn cải thiện | Tối ưu đến khi objective không giảm đủ | Mức cải thiện, nhiễu và ngưỡng |
| Sai số đủ nhỏ | Lặp số đến tolerance | Tốc độ hội tụ và độ chính xác |
| Đạt giới hạn tài nguyên | Dừng khi hết thời gian hoặc ngân sách | Giới hạn cấu hình và kết quả chưa hoàn tất |

Một số điều kiện dừng phụ thuộc trực tiếp vào đầu vào; một số phụ thuộc trạng thái do thuật toán tạo ra; một số phụ thuộc tham số vận hành như thời gian tối đa hoặc độ chính xác yêu cầu.

Điều kiện phải được kiểm tra tại thời điểm thích hợp. Nếu dữ liệu chỉ được cập nhật sau khi thân vòng lặp chạy, việc kiểm tra trước hoặc sau cập nhật có thể làm thay đổi số vòng lặp và ý nghĩa kết quả.

## 12. Phân tích độ phức tạp khi số vòng lặp phụ thuộc dữ liệu

Gọi \(\tau(x)\) là số vòng lặp khi đầu vào là \(x\), và \(C(x_k)\) là chi phí thân vòng lặp ở trạng thái thứ \(k\). Tổng thời gian có thể viết:

\[
T(x)=T_{\mathrm{init}}(x)+
\sum_{k=0}^{\tau(x)-1}C(x_k)
\]

Nếu mỗi lần lặp có chi phí không vượt quá \(C_{\max}(n)\), ta có:

\[
T(n)\leq T_{\mathrm{init}}(n)+\tau(n)C_{\max}(n)
\]

Trong trường hợp mỗi vòng lặp tốn \(O(1)\):

\[
T(n)=O(\tau(n))
\]

Nhưng nếu mỗi vòng phải quét toàn bộ mảng, sắp xếp hoặc thực hiện phép toán có chi phí phụ thuộc \(n\), không thể chỉ dùng số lần lặp để kết luận.

### Ba câu hỏi cần tách biệt

- **Số vòng lặp:** điều kiện dừng cần bao nhiêu lần cập nhật?
- **Chi phí mỗi vòng:** thân vòng lặp thực hiện bao nhiêu phép toán?
- **Chi phí kiểm tra:** đánh giá điều kiện dừng tốn bao nhiêu?

Ví dụ, nếu mỗi lần lặp tính residual bằng cách duyệt \(n\) phần tử và cần \(\tau(n,\varepsilon)\) lần lặp, tổng thời gian là:

\[
T(n,\varepsilon)=O(n\cdot\tau(n,\varepsilon))
\]

Nếu số vòng lặp là \(O(\log(1/\varepsilon))\), tổng thời gian là \(O(n\log(1/\varepsilon))\), với giả định \(n\) là chi phí duyệt mỗi vòng.

## 13. Độ phức tạp có thể phụ thuộc vào độ chính xác yêu cầu

Trong thuật toán lặp số, chỉ kích thước đầu vào \(n\) đôi khi không đủ để mô tả chi phí. Cần thêm tham số độ chính xác \(\varepsilon\).

Ví dụ chia đôi khoảng có:

\[
T(n,\varepsilon)
=
O\left(C_f(n)\log\frac{b-a}{\varepsilon}\right)
\]

Trong đó \(C_f(n)\) là chi phí tính hàm tại một điểm, có thể phụ thuộc kích thước dữ liệu.

Khi yêu cầu sai số giảm từ \(10^{-3}\) xuống \(10^{-9}\), số vòng lặp tăng lên, dù dữ liệu đầu vào không thay đổi. Vì vậy, một phát biểu độ phức tạp rõ ràng cần nêu cả tham số đầu vào và tham số chính xác nếu chúng ảnh hưởng đến số bước.

Không nên viết \(O(\log n)\) chỉ vì số vòng lặp tăng theo logarit, nếu biến bên trong logarit thực chất là \(1/\varepsilon\) hoặc tỷ lệ độ rộng khoảng trên sai số.

## 14. Vòng lặp có thể không dừng hoặc dừng sai

Một điều kiện dừng phụ thuộc dữ liệu có thể gây lỗi nếu trạng thái không tiến triển theo hướng mong muốn.

### Không cập nhật biến liên quan đến điều kiện

~~~python
remaining = 10

while remaining > 0:
    process()
~~~

Nếu remaining không thay đổi, điều kiện luôn đúng và vòng lặp không kết thúc.

### Cập nhật sai hướng

~~~python
value = 0

while value < 10:
    value -= 1
~~~

Biến càng rời xa ngưỡng dừng.

### Dao động giữa các trạng thái

~~~python
value = 1

while value != 0:
    value = -value
~~~

Giá trị luân phiên giữa 1 và -1, không bao giờ bằng 0.

### Dùng so sánh bằng chính xác cho số thực

~~~python
while estimate != target:
    estimate = update(estimate)
~~~

Nếu phép cập nhật chỉ tiến gần target mà không đạt chính xác, vòng lặp có thể không kết thúc. Dùng sai số phù hợp sẽ đáng tin cậy hơn.

### Điều kiện dừng quá yếu

Nếu chỉ dừng khi bước cập nhật nhỏ, thuật toán có thể dừng ở điểm bị kẹt nhưng residual vẫn lớn. Nên chọn tiêu chuẩn phản ánh đúng yêu cầu của bài toán và có thể kết hợp nhiều tiêu chí.

### Giá trị không hữu hạn

Trong số học dấu phẩy động, NaN có các phép so sánh đặc biệt: các so sánh thứ tự như NaN lớn hơn tolerance là sai. Nếu điều kiện dừng không kiểm tra giá trị không hữu hạn, vòng lặp có thể dừng và trả về kết quả không hợp lệ. Cần kiểm tra NaN và vô cực khi thuật toán có thể sinh ra chúng.

## 15. Vai trò của giới hạn số vòng lặp

Một giới hạn như max_iterations thường được thêm để tránh chương trình chạy vô hạn khi thuật toán không hội tụ hoặc dữ liệu không đáp ứng giả định.

Ví dụ:

~~~python
iteration = 0

while error > tolerance and iteration < max_iterations:
    state = update(state)
    error = measure_error(state)
    iteration += 1
~~~

Giới hạn này là cơ chế bảo vệ vận hành, không thay thế chứng minh hội tụ. Khi đạt giới hạn, chương trình phải phân biệt:

- Đã thỏa điều kiện dừng và có kết quả đạt yêu cầu.
- Đã hết số vòng lặp nhưng chưa thỏa điều kiện.
- Gặp lỗi số học hoặc trạng thái không hợp lệ.

Không nên trả về một giá trị như thể đã hội tụ nếu vòng lặp dừng chỉ vì hết ngân sách.

## 16. Quy trình phân tích vòng lặp dừng theo dữ liệu

Có thể dùng trình tự sau cho một đoạn mã:

1. **Xác định trạng thái:** những biến nào quyết định điều kiện tiếp tục?
2. **Viết điều kiện dừng bằng toán học:** mô tả rõ khi nào vòng lặp tiếp tục và khi nào dừng.
3. **Mô tả quy tắc cập nhật:** trạng thái sau một vòng phụ thuộc trạng thái trước ra sao?
4. **Tìm thước đo tiến triển:** đại lượng nào giảm, tăng có giới hạn hoặc tiến gần ngưỡng?
5. **Chứng minh kết thúc:** thước đo có miền giá trị phù hợp và tiến triển đủ mạnh không?
6. **Phân tích số vòng lặp:** dùng số bước giảm cố định, cấp số nhân, tìm kiếm hoặc một cận phù hợp khác.
7. **Tính chi phí mỗi vòng:** bao gồm thân vòng lặp và việc kiểm tra điều kiện.
8. **Kết hợp thành tổng thời gian:** nêu rõ các tham số như \(n\), \(\varepsilon\), dữ liệu ban đầu.
9. **Kiểm tra độ đúng:** dùng bất biến để chứng minh kết quả khi vòng lặp dừng thỏa yêu cầu.
10. **Xử lý trường hợp bất thường:** dữ liệu rỗng, sai số không giảm, NaN, đạo hàm bằng 0 và giới hạn vòng lặp.

Một lời giải phân tích tốt nên chỉ ra giả định nào bảo đảm kết thúc. Nếu giả định đó không đúng, phải nêu khả năng vòng lặp không dừng hoặc không đạt tiêu chuẩn.

## 17. Những nhầm lẫn thường gặp

- **Nhầm hội tụ với kết thúc:** tiến gần một giới hạn không có nghĩa đạt giới hạn sau hữu hạn bước.
- **Dùng điều kiện bằng chính xác cho đại lượng xấp xỉ:** có thể khiến vòng lặp không dừng.
- **Cho rằng biến thay đổi là đủ:** cần chứng minh nó thay đổi theo hướng đưa điều kiện đến trạng thái sai.
- **Chỉ chứng minh giảm nghiêm ngặt trên số thực:** nếu mức giảm có thể nhỏ tùy ý, chưa suy ra được cận số bước hữu hạn.
- **Bỏ qua chi phí kiểm tra điều kiện:** tính residual hoặc duyệt dữ liệu để kiểm tra có thể tốn đáng kể.
- **Đếm số vòng mà quên chi phí thân:** một vòng có thể tốn \(O(n)\), không phải lúc nào cũng \(O(1)\).
- **Bỏ qua tolerance:** số vòng lặp có thể phụ thuộc mạnh vào độ chính xác yêu cầu.
- **Xem max_iterations là bằng chứng hội tụ:** giới hạn chỉ ngăn chạy quá lâu; nó không chứng minh kết quả đạt yêu cầu.
- **Dừng khi bước cập nhật nhỏ mà không kiểm tra chất lượng nghiệm:** bước nhỏ có thể do thuật toán bị đình trệ.
- **Không kiểm tra giá trị số học bất thường:** NaN hoặc vô cực có thể làm điều kiện dừng hoạt động ngoài dự kiến.

## 18. Tự kiểm tra

**Câu 1.** Điều gì quyết định số vòng lặp của một vòng lặp phụ thuộc dữ liệu?

Đáp án: trạng thái ban đầu, dữ liệu đầu vào, quy tắc cập nhật và điều kiện dừng.

**Câu 2.** Một dãy hội tụ có nhất thiết làm vòng lặp dừng sau hữu hạn bước không?

Đáp án: không. Dãy có thể chỉ tiến gần giới hạn mà không đạt chính xác giới hạn ở bất kỳ bước hữu hạn nào.

**Câu 3.** Vì sao hàm xếp hạng giảm trong tập số nguyên không âm giúp chứng minh kết thúc?

Đáp án: không tồn tại chuỗi giảm nghiêm ngặt vô hạn trong tập số nguyên không âm.

**Câu 4.** Nếu sai số giảm theo \(r_{k+1}\leq q r_k\), với \(0<q<1\), số bước để đạt sai số \(\varepsilon\) có bậc nào?

Đáp án: \(O(\log(r_0/\varepsilon))\) khi \(q\) cố định và \(0<\varepsilon<r_0\).

**Câu 5.** Trong tìm kiếm tuyến tính, khi nào số lần lặp đạt trường hợp xấu nhất?

Đáp án: khi phần tử cần tìm nằm ở cuối hoặc không tồn tại, thuật toán có thể kiểm tra đủ \(n\) phần tử.

**Câu 6.** Vì sao phương pháp chia đôi khoảng cần \(O(\log((b-a)/\varepsilon))\) bước?

Đáp án: độ rộng khoảng giảm một nửa sau mỗi bước cho đến khi không vượt quá tolerance.

**Câu 7.** Giới hạn max_iterations có chứng minh thuật toán hội tụ không?

Đáp án: không. Nó chỉ giới hạn số vòng lặp và cho phép báo trạng thái chưa hội tụ.

**Câu 8.** Nếu mỗi vòng lặp tốn \(O(n)\) và thuật toán chạy \(\tau(n,\varepsilon)\) vòng, thời gian tổng có thể viết thế nào?

Đáp án: \(O(n\cdot\tau(n,\varepsilon))\), nếu chi phí mỗi vòng được chặn bởi \(O(n)\).

## 19. Kết nối điều kiện dừng với phân tích thuật toán

Vòng lặp dừng theo dữ liệu đòi hỏi phân tích cả hành vi của trạng thái và chi phí thực hiện. Điều kiện dừng mô tả mục tiêu; quy tắc cập nhật mô tả tiến triển; thước đo tiến triển giúp chứng minh kết thúc; còn tốc độ tiến triển quyết định số vòng lặp.

Với thuật toán lặp đến hội tụ, cần phân biệt việc tiến gần nghiệm với việc đạt một tiêu chuẩn dừng hữu hạn. Hãy nêu rõ tolerance, giả định hội tụ và cách xử lý khi không hội tụ. Sau đó tính tổng chi phí bằng số vòng lặp nhân với chi phí mỗi vòng, đồng thời giữ lại các tham số như kích thước dữ liệu và độ chính xác. Cách phân tích này cho biết thuật toán vừa có thể dừng đúng lúc, vừa có chi phí dự đoán được trong phạm vi giả định đã nêu.

