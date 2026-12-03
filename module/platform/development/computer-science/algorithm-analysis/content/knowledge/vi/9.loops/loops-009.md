# Nhánh loại trừ nhau khác với các khối cùng được thực hiện

Khi phân tích một vòng lặp, không phải mọi đoạn mã nằm trong thân vòng lặp đều được thực hiện ở mỗi lượt. Một cấu trúc if ... else chỉ chạy một nhánh trong các nhánh loại trừ nhau, trong khi hai câu lệnh if độc lập hoặc hai vòng lặp đặt nối tiếp có thể cùng được thực hiện. Sự khác biệt này quyết định cách đếm số thao tác và cách lập biểu thức thời gian chạy.

Nếu cộng chi phí của tất cả nhánh như thể chúng đều chạy, ta có thể mô tả sai luồng điều khiển. Nếu chỉ lấy nhánh tốn kém nhất trong khi chương trình thực sự chạy nhiều khối nối tiếp, ta sẽ bỏ sót chi phí. Bài học này trình bày cách nhận diện luồng thực thi, lập công thức cho từng trường hợp và chuyển công thức thành độ phức tạp tiệm cận.

Sau bài học, người học có thể:

- Nhận diện các nhánh loại trừ nhau và các khối có thể cùng được thực hiện.
- Tính chi phí trường hợp xấu nhất của một cấu trúc rẽ nhánh trong vòng lặp.
- Phân biệt chi phí của các khối nối tiếp, các nhánh thay thế và các vòng lặp lồng nhau.
- Dùng thông tin về dữ liệu hoặc xác suất nhánh để phân tích chi phí trung bình khi có mô hình phù hợp.
- Xử lý đúng ảnh hưởng của break, continue và điều kiện dừng đến số lượt lặp.

## 1. Bắt đầu từ luồng điều khiển

Phân tích độ phức tạp không dựa trên số dòng mã. Ta cần xác định những câu lệnh nào thực sự được thực hiện trên một lần chạy, bao nhiêu lần chúng được thực hiện và chi phí của mỗi lần.

Xét hai đoạn mã:

    for i in range(n):
        if condition(i):
            process_a(i)
        else:
            process_b(i)

và:

    for i in range(n):
        if condition_a(i):
            process_a(i)
        if condition_b(i):
            process_b(i)

Trong đoạn đầu, process_a và process_b nằm ở hai nhánh của cùng một cấu trúc if ... else. Mỗi lượt lặp chỉ chạy một trong hai lời gọi. Trong đoạn sau, hai câu lệnh if được kiểm tra riêng. Nếu cả hai điều kiện cùng đúng, cả hai lời gọi đều được thực hiện trong cùng một lượt.

Vì vậy, trước khi viết công thức, hãy lần theo luồng điều khiển: điều kiện nào được kiểm tra, nhánh nào được chọn, câu lệnh nào nằm sau cấu trúc rẽ nhánh và câu lệnh nào có thể bị bỏ qua.

## 2. Nhánh loại trừ nhau: chỉ một nhánh được chạy

Với cấu trúc:

    if A:
        khối P
    else:
        khối Q

Nếu điều kiện A đúng thì khối P chạy; nếu sai thì khối Q chạy. Hai khối không cùng được thực hiện trong một lần đi qua cấu trúc này.

Gọi:

- \(C_A(n)\) là chi phí kiểm tra điều kiện A.
- \(T_P(n)\) là chi phí thực thi khối P.
- \(T_Q(n)\) là chi phí thực thi khối Q.

Chi phí của cấu trúc trong một lần thực hiện là:

\[
T(n)=C_A(n)+
\begin{cases}
T_P(n), & \text{nếu } A \text{ đúng},\\
T_Q(n), & \text{nếu } A \text{ sai}.
\end{cases}
\]

Nếu cần bảo đảm trường hợp xấu nhất trên mọi đầu vào hợp lệ, ta lấy nhánh có chi phí lớn hơn:

\[
T_{\mathrm{worst}}(n)
=C_A(n)+\max\{T_P(n),T_Q(n)\}.
\]

Giả sử kiểm tra điều kiện mất thời gian hằng số, khối P chạy trong \(O(n)\), còn khối Q chạy trong \(O(n^2)\). Khi đó:

\[
T_{\mathrm{worst}}(n)=O(1)+\max\{O(n),O(n^2)\}
=O(n^2).
\]

Ta không cần giả định hai khối chạy nối tiếp. Cận trường hợp xấu nhất được xác định bởi nhánh đắt nhất có thể xảy ra.

### Ví dụ: xử lý theo hai trường hợp

    def handle(values, mode):
        n = len(values)
        if mode == "quick":
            for i in range(n):
                print(values[i])
        else:
            for i in range(n):
                for j in range(n):
                    compare(values[i], values[j])

Nhánh quick có một vòng lặp với n lượt, mỗi lượt thực hiện công việc hằng số, nên có chi phí \(\Theta(n)\). Nhánh còn lại có hai vòng lặp lồng nhau, mỗi vòng chạy n lượt, nên có chi phí \(\Theta(n^2)\).

Vì mode chọn đúng một trong hai nhánh, thời gian trường hợp xấu nhất là:

\[
\max\{\Theta(n),\Theta(n^2)\}=\Theta(n^2).
\]

Nếu ứng dụng chỉ cho phép mode = "quick", nhánh thứ hai không thuộc tập đầu vào hợp lệ. Khi đó cận cần báo cáo cho ứng dụng ấy là \(\Theta(n)\). Phạm vi đầu vào vì thế là một phần của phát biểu độ phức tạp.

## 3. Các khối có thể cùng được thực hiện: chi phí cộng lại

Hai câu lệnh độc lập:

    if A:
        khối P

    if B:
        khối Q

có thể khiến cả P và Q cùng chạy. Nếu hai điều kiện đều đúng, tổng chi phí của lượt đó gồm chi phí kiểm tra cả hai điều kiện và chi phí của cả hai khối.

Trong trường hợp xấu nhất, nếu có thể đồng thời xảy ra cả hai điều kiện:

\[
T_{\mathrm{worst}}(n)
=C_A(n)+C_B(n)+T_P(n)+T_Q(n).
\]

Nếu hai khối có chi phí lần lượt là \(\Theta(n)\) và \(\Theta(n^2)\), chi phí cộng là:

\[
\Theta(n)+\Theta(n^2)=\Theta(n^2).
\]

Kết quả tiệm cận ở ví dụ này giống kết quả khi hai khối là nhánh thay thế. Tuy nhiên, lý do và số thao tác thực tế khác nhau: cấu trúc độc lập có thể chạy cả hai khối, còn cấu trúc if ... else chỉ chạy một khối. Khi cần đếm chính xác số thao tác, đánh giá xác suất thực thi hoặc phân tích nhiều khối, phải giữ đúng mô hình luồng điều khiển.

### Ví dụ: hai giai đoạn xử lý

    def analyze(values):
        n = len(values)

        if contains_negative(values):
            normalize(values)       # O(n)

        if needs_sorting(values):
            sort(values)            # O(n log n)

        return summarize(values)    # O(n)

Hai điều kiện được kiểm tra riêng. Trong trường hợp xấu nhất, cả normalize và sort đều chạy. Chi phí tổng quát là:

\[
T(n)=O(n)+O(n\log n)+O(n)
=O(n\log n).
\]

Nếu normalize làm cho needs_sorting luôn sai, hai khối không thể cùng chạy trên dữ liệu hợp lệ sau bước chuẩn hóa. Khi đó có thể dùng quan hệ giữa dữ liệu và điều kiện để lập cận chặt hơn. Không nên tự giả định các điều kiện độc lập hoặc luôn đồng thời đúng khi chưa có căn cứ.

## 4. Đưa rẽ nhánh vào trong vòng lặp

Khi một cấu trúc rẽ nhánh nằm trong vòng lặp, cần tính chi phí của mỗi lượt rồi cộng qua các lượt. Nếu vòng lặp chạy đúng n lần và mỗi lượt chọn một trong các nhánh thay thế, ta có thể viết:

\[
T(n)=T_{\mathrm{loop}}(n)+
\sum_{i=0}^{n-1}
\left(C(i)+T_{b_i}(i)\right),
\]

trong đó \(b_i\) là nhánh được chọn ở lượt i, còn \(C(i)\) là chi phí kiểm tra điều kiện tại lượt đó.

Nếu chỉ biết rằng mỗi lượt có thể chọn bất kỳ nhánh nào trong tập hữu hạn B, một cận trường hợp xấu nhất an toàn là:

\[
T_{\mathrm{worst}}(n)
=O(n)+\sum_{i=0}^{n-1}
\left(C(i)+\max_{b\in B}T_b(i)\right).
\]

Với chi phí kiểm tra và chi phí mỗi nhánh đều là hằng số, tổng thời gian là \(\Theta(n)\). Nếu nhánh tốn kém nhất có chi phí \(\Theta(i)\) ở lượt i, tổng chi phí có thể là:

\[
\sum_{i=0}^{n-1}\Theta(i)=\Theta(n^2).
\]

### Ví dụ: hai nhánh có chi phí tăng theo chỉ số

    for i in range(n):
        if values[i] == 0:
            for j in range(i):
                work_a(j)
        else:
            for j in range(n - i):
                work_b(j)

Ở lượt i:

- Nếu values[i] == 0, nhánh đầu chạy i lần.
- Nếu điều kiện sai, nhánh thứ hai chạy n-i lần.

Hai nhánh loại trừ nhau. Chi phí lượt i không vượt quá:

\[
O(1)+\max\{O(i),O(n-i)\}=O(n).
\]

Có n lượt, nên cận trên tổng thời gian là \(O(n^2)\). Cận này đạt được, chẳng hạn khi nhánh đầu được chọn ở phần lớn các lượt có chỉ số lớn hoặc nhánh thứ hai được chọn ở phần lớn các lượt có chỉ số nhỏ. Do đó trường hợp xấu nhất là \(\Theta(n^2)\).

Nếu chỉ cộng số lượt của hai vòng lặp trong mỗi lượt ngoài, ta sẽ đếm một đường thực thi không thể xảy ra: cả hai nhánh không cùng chạy ở một lượt.

## 5. Khi biết tần suất chọn nhánh

Trường hợp xấu nhất trả lời câu hỏi về lần chạy đắt nhất trong phạm vi đầu vào đã xét. Nếu có mô hình xác suất đáng tin cậy về nhánh được chọn, ta có thể phân tích thêm thời gian kỳ vọng.

Giả sử trong một lượt, nhánh P được chọn với xác suất p, nhánh Q được chọn với xác suất \(1-p\). Nếu chi phí hai nhánh lần lượt là \(T_P(n)\) và \(T_Q(n)\), chi phí kỳ vọng của lượt đó là:

\[
\mathbb{E}[T_{\mathrm{branch}}(n)]
=pT_P(n)+(1-p)T_Q(n).
\]

Nếu vòng lặp có n lượt và xác suất cùng chi phí ở mỗi lượt không đổi, tính tuyến tính của kỳ vọng cho:

\[
\mathbb{E}[T(n)]
=n\left(pT_P(n)+(1-p)T_Q(n)\right)+O(n).
\]

Ví dụ, nếu nhánh P tốn \(\Theta(1)\), nhánh Q tốn \(\Theta(n)\), và xác suất chọn Q là \(1/n\), thì chi phí kỳ vọng mỗi lượt là:

\[
\frac{n-1}{n}\Theta(1)+\frac{1}{n}\Theta(n)
=\Theta(1).
\]

Với n lượt, thời gian kỳ vọng là \(\Theta(n)\). Tuy nhiên, nếu mọi lượt đều có thể chọn nhánh Q, thời gian trường hợp xấu nhất vẫn là \(\Theta(n^2)\).

Không được tự gán xác suất \(1/2\) cho mỗi nhánh chỉ vì có hai nhánh. Muốn dùng công thức kỳ vọng, phải nêu nguồn xác suất và mô hình phù hợp, chẳng hạn phân phối đầu vào, tần suất truy vấn quan sát được hoặc lựa chọn ngẫu nhiên được định nghĩa trong thuật toán. Nếu các lượt phụ thuộc nhau hoặc xác suất thay đổi theo trạng thái, hãy dùng xác suất riêng cho từng lượt và điều kiện tương ứng:

\[
\mathbb{E}[T(n)]
=\sum_{i=0}^{n-1}
\left(p_i\,\mathbb{E}[T_P(i)]
+(1-p_i)\,\mathbb{E}[T_Q(i)]\right)
+T_{\mathrm{common}}(n).
\]

## 6. Phân biệt rẽ nhánh với vòng lặp nối tiếp và lồng nhau

Ba cấu trúc dưới đây có quy tắc đếm khác nhau:

| Cấu trúc | Cách tính chi phí | Ví dụ điển hình |
|---|---|---|
| Các nhánh loại trừ nhau | Chi phí điều kiện cộng chi phí của nhánh được chọn; trường hợp xấu nhất lấy nhánh đắt nhất | if ... else |
| Các khối nối tiếp có thể cùng chạy | Cộng chi phí của từng khối có thể được thực hiện | Hai câu lệnh if độc lập hoặc hai vòng lặp nối tiếp |
| Vòng lặp lồng nhau | Cộng chi phí của vòng trong qua mọi lượt vòng ngoài; thường là tích khi số lượt độc lập và cố định theo kích thước | Một vòng n lượt chứa vòng n lượt |

### Hai vòng lặp nối tiếp

    for i in range(n):
        first_step(i)

    for j in range(n):
        second_step(j)

Cả hai vòng đều chạy đủ n lượt. Nếu mỗi lời gọi có chi phí hằng số:

\[
T(n)=\Theta(n)+\Theta(n)=\Theta(n).
\]

Không được bỏ một vòng chỉ vì chúng nằm ở hai đoạn mã riêng.

### Hai vòng lặp lồng nhau

    for i in range(n):
        for j in range(n):
            compare(i, j)

Vòng trong chạy n lượt cho mỗi lượt vòng ngoài. Tổng số lần gọi compare là \(n\cdot n=n^2\), nên thời gian là \(\Theta(n^2)\), giả sử mỗi lần gọi tốn thời gian hằng số.

### Một vòng lặp chứa nhánh thay thế

    for i in range(n):
        if i % 2 == 0:
            step_a(i)
        else:
            step_b(i)

Mỗi lượt chỉ chạy một lời gọi. Nếu cả hai lời gọi có chi phí hằng số thì tổng thời gian là \(\Theta(n)\). Không có vòng lặp thứ hai để nhân số lượt, cũng không có hai khối cùng chạy để cộng chi phí của cả hai trong một lượt.

## 7. Điều kiện dừng, break và continue

Rẽ nhánh có thể thay đổi số lượt vòng lặp, vì thế không phải lúc nào cũng nhân chi phí một lượt với n.

### break: kết thúc vòng lặp

    for i in range(n):
        if values[i] == target:
            break
        inspect(values[i])

Nếu tìm thấy target ngay ở phần tử đầu tiên, vòng lặp kết thúc sớm. Nếu không tìm thấy, vòng lặp đi qua đủ n phần tử. Với tìm kiếm tuyến tính, trường hợp tốt nhất là \(\Theta(1)\), còn trường hợp xấu nhất là \(\Theta(n)\).

Lệnh break nằm trong nhánh đúng, nên khi nhánh đó được chọn thì inspect ở phía sau không chạy trong lượt ấy và các lượt tiếp theo cũng không diễn ra.

### continue: bỏ phần còn lại của lượt hiện tại

    for i in range(n):
        if values[i] is None:
            continue
        process(values[i])

Khi giá trị là None, chương trình chuyển sang lượt kế tiếp và bỏ qua process. Vòng lặp vẫn có thể chạy đủ n lượt. Vì vậy, continue thường làm giảm công việc trong một lượt nhưng không tự làm giảm số lượt của vòng lặp.

Nếu process có chi phí \(O(n)\), trường hợp xấu nhất khi mọi phần tử đều khác None là \(O(n^2)\) cho toàn bộ vòng lặp. Nếu dữ liệu bảo đảm tất cả phần tử đều là None, chỉ còn chi phí kiểm tra n lượt, tức \(\Theta(n)\).

### Điều kiện dừng thay đổi theo dữ liệu

Với vòng lặp while, số lượt phụ thuộc vào trạng thái:

    while has_more_items():
        item = next_item()
        if should_skip(item):
            continue
        process(item)

Cần xác định số lần has_more_items đúng và chi phí của từng thao tác. Nếu tối đa có n mục, mỗi mục chỉ được lấy một lần và process có chi phí hằng số, thời gian là \(O(n)\). Nếu một nhánh có thể lặp lại mà không làm thay đổi trạng thái kết thúc, vòng lặp có thể không dừng; khi đó không thể đưa ra cận thời gian hữu hạn nếu chưa có điều kiện bổ sung.

## 8. Cách lập bảng đếm thao tác

Với đoạn mã có nhiều nhánh trong vòng lặp, bảng đếm giúp tránh cộng nhầm các khối không cùng chạy. Hãy lập một hàng cho mỗi lượt hoặc mỗi nhóm lượt có hành vi giống nhau.

Ví dụ:

    for i in range(n):
        if data[i] < 0:
            handle_negative(data[i])   # O(1)
        else:
            for j in range(i):
                compare(data[i], data[j])
        record(i)                      # O(1)

Ở lượt i, điều kiện và record luôn chạy. Một trong hai khối xử lý chạy:

| Thành phần ở lượt i | Số lần thực hiện | Chi phí |
|---|---:|---:|
| Kiểm tra data[i] < 0 | 1 | \(\Theta(1)\) |
| handle_negative hoặc vòng trong | Chỉ một trong hai | \(\Theta(1)\) hoặc \(\Theta(i)\) |
| record(i) | 1 | \(\Theta(1)\) |

Do đó, chi phí lượt i trong trường hợp xấu nhất là \(\Theta(i+1)\). Cộng từ i=0 đến n-1:

\[
T(n)=\sum_{i=0}^{n-1}\Theta(i+1)
=\Theta\left(\frac{n(n+1)}{2}\right)
=\Theta(n^2).
\]

Nếu cộng handle_negative và vòng trong ở cùng một lượt, ta sẽ tính một luồng thực thi không tồn tại. Nếu bỏ record, ta lại thiếu một khối luôn được chạy. Bảng đếm làm rõ cả hai điều.

## 9. Quy trình phân tích một vòng lặp có rẽ nhánh

Có thể áp dụng quy trình sau cho mã nguồn, giả mã hoặc thuật toán mô tả bằng lời:

1. **Xác định số lượt lặp.** Tìm cận trên của số lần vòng lặp chạy; kiểm tra xem break, điều kiện while hoặc thay đổi trạng thái có làm số lượt phụ thuộc dữ liệu hay không.
2. **Tách phần luôn chạy.** Ghi lại chi phí kiểm tra điều kiện vòng lặp, cập nhật biến đếm và các câu lệnh nằm ngoài nhánh.
3. **Phân loại các nhánh.** if ... else và chuỗi if ... elif ... else chọn một nhánh; các câu lệnh if độc lập có thể cùng chạy.
4. **Tính chi phí mỗi nhánh.** Phân tích vòng lặp hoặc lời gọi hàm bên trong nhánh như một khối riêng.
5. **Chọn quy tắc kết hợp.** Dùng max cho các nhánh thay thế khi xét trường hợp xấu nhất; dùng tổng cho các khối có thể cùng chạy; dùng tổng theo lượt khi nhánh được chọn thay đổi qua các lượt.
6. **Cộng qua các lượt lặp.** Nếu chi phí phụ thuộc chỉ số i, lập tổng \(\sum_i T(i)\), không tự động nhân một chi phí cố định với n.
7. **Nêu rõ loại bảo đảm.** Phân biệt trường hợp tốt nhất, xấu nhất, trung bình theo phân phối đầu vào và kỳ vọng theo lựa chọn ngẫu nhiên nếu có.
8. **Rút gọn tiệm cận.** Loại bỏ hằng số và các thành phần bậc thấp sau khi đã lập đúng biểu thức chi phí.

## 10. Những lỗi phân tích thường gặp

**Cộng chi phí của hai nhánh if ... else.** Hai nhánh là lựa chọn thay thế. Với trường hợp xấu nhất, hãy lấy nhánh đắt nhất và cộng chi phí kiểm tra điều kiện cùng phần mã luôn chạy.

**Chỉ lấy nhánh đắt nhất của hai câu lệnh if độc lập.** Nếu cả hai điều kiện có thể đúng, cả hai khối có thể chạy. Khi đó phải tính tổng chi phí trong trường hợp xấu nhất.

**Cho rằng hai điều kiện độc lập luôn có thể cùng đúng.** Điều kiện có thể ràng buộc lẫn nhau qua dữ liệu hoặc qua trạng thái đã được cập nhật. Hãy kiểm tra tính khả thi của việc cùng đúng.

**Mặc định mỗi nhánh có xác suất như nhau.** Số lượng nhánh không quyết định xác suất. Chỉ tính kỳ vọng khi đã có phân phối hoặc mô hình xác suất được nêu rõ.

**Nhân số lượt vòng ngoài với chi phí lớn nhất của cả chương trình.** Nếu chi phí phụ thuộc chỉ số, hãy lập tổng theo lượt. Cận đơn giản n lần chi phí lớn nhất có thể đúng nhưng thường lỏng hơn.

**Bỏ qua break và continue.** break có thể giảm số lượt thực thi; continue bỏ phần còn lại của một lượt nhưng thường không kết thúc vòng lặp.

**Nhầm tổng và tích.** Hai vòng lặp nối tiếp thường cộng số lượt; hai vòng lặp lồng nhau thường nhân số lượt khi vòng trong chạy đầy đủ cho mỗi lượt ngoài. Nhánh thay thế lại chọn một trong các khối.

## 11. Bài tập tự kiểm tra

### Bài 1. Nhánh thay thế

    for i in range(n):
        if flag:
            work_a()       # O(n)
        else:
            work_b()       # O(log n)

Hãy xác định thời gian trường hợp xấu nhất. Vì sao không cộng hai chi phí như hai khối nối tiếp?

**Gợi ý:** Mỗi lượt chỉ chạy một lời gọi. Lấy chi phí nhánh lớn hơn cho cận xấu nhất của một lượt, rồi xét n lượt.

### Bài 2. Hai điều kiện riêng

    for i in range(n):
        if condition_a(i):
            scan_a()       # O(n)
        if condition_b(i):
            scan_b()       # O(n)

Hãy nêu cận trên trường hợp xấu nhất nếu hai điều kiện có thể cùng đúng. Kết quả thay đổi thế nào nếu đã chứng minh rằng chúng không bao giờ cùng đúng?

**Gợi ý:** Phân biệt số khối có thể chạy trong một lượt và bậc tiệm cận của tổng chi phí.

### Bài 3. Nhánh chứa vòng lặp phụ thuộc chỉ số

    for i in range(n):
        if data[i] == 0:
            for j in range(i):
                work()
        else:
            work()

Hãy tính cận trường hợp xấu nhất. Nếu mọi phần tử đều khác 0 thì thời gian là bao nhiêu?

**Gợi ý:** Trong trường hợp xấu nhất, nhánh đầu có thể chạy ở nhiều lượt. Nếu mọi phần tử đều khác 0, mỗi lượt chỉ gọi work một lần.

### Bài 4. Ảnh hưởng của break

    for i in range(n):
        if values[i] == target:
            break
        inspect(values[i])

Hãy xác định số lượt tối thiểu và tối đa, sau đó nêu thời gian tốt nhất và xấu nhất khi mỗi thao tác có chi phí hằng số.

**Gợi ý:** Xét riêng trường hợp tìm thấy mục tiêu ngay đầu tiên và trường hợp không tìm thấy.

### Bài 5. Chi phí kỳ vọng

Trong mỗi lượt của vòng lặp n lượt, nhánh P có chi phí \(\Theta(1)\) và được chọn với xác suất \(1-1/n\); nhánh Q có chi phí \(\Theta(n)\) và được chọn với xác suất \(1/n\). Giả sử mô hình xác suất này đúng ở mọi lượt. Hãy tính bậc thời gian kỳ vọng và so sánh với trường hợp xấu nhất.

**Gợi ý:** Tính kỳ vọng chi phí của một lượt trước, sau đó cộng qua n lượt. Trường hợp xấu nhất vẫn phải xét khả năng nhánh Q được chọn ở mọi lượt.

## 12. Kết luận

Độ phức tạp của vòng lặp phụ thuộc vào đường thực thi mà chương trình có thể đi qua. Với các nhánh loại trừ nhau, một lần đi qua cấu trúc chỉ thực hiện một nhánh; trường hợp xấu nhất lấy chi phí của nhánh đắt nhất. Với các khối có thể cùng được thực hiện, chi phí của chúng phải được cộng lại. Khi cấu trúc nằm trong vòng lặp, tiếp tục cộng chi phí theo từng lượt và xét ảnh hưởng của điều kiện dừng, break hoặc continue.

Hãy mô tả đúng luồng điều khiển trước khi rút gọn biểu thức tiệm cận. Một công thức có thể cho ra cùng bậc \(O(n^2)\) trong hai cấu trúc khác nhau, nhưng chỉ mô hình đúng mới giải thích được số thao tác thực tế, thời gian kỳ vọng và tác động của dữ liệu đầu vào.
