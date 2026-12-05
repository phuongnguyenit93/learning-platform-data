# Vòng lặp

## Vòng lặp có break, return và nhánh điều kiện

Khi phân tích một vòng lặp, không phải lúc nào thân vòng lặp cũng chạy hết số lượt theo cận điều khiển ban đầu. Một nhánh điều kiện có thể bỏ qua một phần công việc; lệnh break có thể kết thúc vòng lặp hiện tại; lệnh return có thể kết thúc cả hàm ngay khi một điều kiện được thỏa mãn. Vì vậy, số lượt vòng lặp và chi phí mỗi lượt phụ thuộc vào đường thực thi mà đầu vào dẫn chương trình đi qua.

Muốn phân tích đúng, ta cần xác định những đường thực thi có thể xảy ra, chi phí trên mỗi đường và điều kiện khiến chương trình chuyển sang đường đó. Cận tốt nhất mô tả đường chạy ít tốn kém nhất; cận xấu nhất xét đường chạy tốn kém nhất trong miền đầu vào; cận kỳ vọng cần thêm một phân phối xác suất được nêu rõ.

Bài học thuộc chương **Vòng lặp** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Sau bài học, người học có thể:

- Đếm số lần kiểm tra điều kiện và số lần thực hiện thân vòng lặp khi có nhánh điều kiện.
- Phân tích chi phí của các nhánh if/else mà không cộng nhầm các nhánh loại trừ nhau.
- Xác định phạm vi tác động của break và return.
- Tính chi phí khi vòng lặp dừng sớm theo vị trí tìm thấy hoặc điều kiện kết thúc.
- Phân tích vòng lặp lồng nhau có break ở vòng trong và trường hợp thoát toàn bộ hàm.
- Phân biệt cận tốt nhất, xấu nhất, theo đầu vào cụ thể và kỳ vọng theo phân phối.
- Viết biểu thức thời gian theo số lượt thực tế, số lần kiểm tra và chi phí từng nhánh.

## 1. Mô hình chi phí theo đường thực thi

Trong mô hình phân tích cơ bản, ta đếm các thao tác nguyên thủy như so sánh, gán, truy cập phần tử, phép toán số học và lời gọi hàm có chi phí đã biết. Một đoạn mã có điều kiện có thể đi qua nhiều đường thực thi khác nhau, và mỗi đường có tổng chi phí riêng.

Xét chương trình:

    for i = 0 to n - 1:
        if A[i] >= 0:
            process_positive(A[i])
        else:
            process_negative(A[i])

Vòng lặp thực hiện n lượt. Ở mỗi lượt, chương trình kiểm tra điều kiện và thực hiện đúng một trong hai nhánh. Nếu cả hai thủ tục xử lý đều có chi phí O(1), tổng thời gian là Θ(n).

Nếu nhánh thứ nhất có chi phí O(1), còn nhánh thứ hai có chi phí O(i), thì chi phí lượt i phụ thuộc nhánh được chọn. Ta không thể chỉ đếm n lượt rồi mặc định mỗi lượt có chi phí hằng số.

Một cách biểu diễn tổng quát là:

\[
T(n)=\sum_{i=0}^{n-1}\bigl(c_{\mathrm{test}}(i)+c_{\mathrm{branch}}(i)\bigr)
\]

Trong đó c_test là chi phí kiểm tra điều kiện và c_branch là chi phí của nhánh thực sự được thực hiện tại lượt i.

### 1.1. Đường thực thi là gì?

Đường thực thi là chuỗi các nhánh, vòng lặp và lệnh mà chương trình thực sự đi qua đối với một đầu vào và trạng thái cụ thể.

Ví dụ:

    if x < 0:
        normalize_negative(x)
    else:
        normalize_nonnegative(x)
    finish()

Có hai đường chính:

- Nếu x < 0: kiểm tra điều kiện, chạy normalize_negative, rồi chạy finish.
- Nếu x >= 0: kiểm tra điều kiện, chạy normalize_nonnegative, rồi chạy finish.

Hai nhánh normalize loại trừ nhau. Một lần thực thi không chạy cả hai nhánh.

Khi phân tích thời gian, ta thường tìm đường có chi phí lớn nhất cho cận xấu nhất, đường có chi phí nhỏ nhất cho cận tốt nhất, hoặc lấy trung bình có trọng số nếu đã có phân phối xác suất.

### 1.2. Chi phí kiểm tra điều kiện

Với vòng lặp:

    i = 0
    while i < n:
        work()
        i = i + 1

Nếu thân chạy n lần, biểu thức i < n được kiểm tra n + 1 lần: một lần trước mỗi lượt và một lần cuối để xác nhận vòng lặp kết thúc.

Chi phí kiểm tra là O(n), cùng bậc với n lượt thân nếu mỗi phép kiểm tra có chi phí O(1). Trong nhiều phân tích tiệm cận, có thể gộp phần này vào tổng Θ(n), nhưng khi cần đếm chính xác hoặc phân tích một vòng lặp có nhiều lần thoát, phải phân biệt số lần kiểm tra với số lần chạy thân.

## 2. Phân tích nhánh if và else

### 2.1. Hai nhánh loại trừ nhau

Xét:

    if condition:
        branch_A()
    else:
        branch_B()

Giả sử chi phí kiểm tra là c₀, chi phí hai nhánh lần lượt là T_A(n) và T_B(n).

Với một đầu vào cụ thể, thời gian là:

\[
T(n)=
\begin{cases}
c_0+T_A(n),&\text{nếu condition đúng}\\
c_0+T_B(n),&\text{nếu condition sai}
\end{cases}
\]

Khi cả hai nhánh đều khả thi trên miền đầu vào, cận xấu nhất của đoạn này là:

\[
T_{\mathrm{worst}}(n)
=
\Theta\left(c_0+\max(T_A(n),T_B(n))\right)
\]

Cận tốt nhất trên các nhánh khả thi là:

\[
T_{\mathrm{best}}(n)
=
\Theta\left(c_0+\min(T_A(n),T_B(n))\right)
\]

Khi các nhánh đều có thể xảy ra trên miền đầu vào đang xét và chi phí được mô tả chính xác, có thể dùng max và min để xác định các cận tương ứng.

Ví dụ:

    if mode == "fast":
        run_fast()
    else:
        run_full_scan()

Giả sử run_fast tốn Θ(n), còn run_full_scan tốn Θ(n²). Khi cả hai loại đầu vào đều hợp lệ:

- Trường hợp chọn nhánh fast: Θ(n).
- Trường hợp chọn nhánh full scan: Θ(n²).
- Cận xấu nhất: Θ(n²).
- Cận tốt nhất trên hai nhánh: Θ(n).

Không được cộng Θ(n) + Θ(n²) như thể hai nhánh đều chạy trong một lần thực thi.

### 2.2. Hai câu lệnh if độc lập

Khác với if/else, hai câu lệnh if riêng biệt có thể cùng chạy:

    if condition_A:
        task_A()

    if condition_B:
        task_B()

Trong trường hợp xấu nhất, cả hai điều kiện đều đúng. Nếu chi phí hai tác vụ là T_A(n) và T_B(n), cận trên có thể là:

\[
T(n)=O(T_A(n)+T_B(n)+1)
\]

Ví dụ, nếu cả hai nhánh đều có vòng lặp tuyến tính, tổng chi phí vẫn là Θ(n), dù có hai vòng. Nếu vòng thứ nhất Θ(n) và vòng thứ hai Θ(n²), tổng là Θ(n²).

Điểm cần kiểm tra là hai nhánh có loại trừ nhau theo cấu trúc chương trình hay không, và điều kiện có thể cùng đúng hay không.

### 2.3. Nhánh lồng nhau

Xét:

    if A:
        if B:
            task_1()
        else:
            task_2()
    else:
        task_3()

Một lần chạy chỉ đi theo một đường từ gốc đến một nhánh lá. Cận xấu nhất là chi phí của đường hợp lệ tốn kém nhất, cộng chi phí các điều kiện đã kiểm tra trên đường đó.

Không nên cộng tất cả task_1, task_2 và task_3. Chúng không cùng được thực hiện trong một lần chạy.

Tuy nhiên, nếu các nhánh chứa những đoạn mã chung sau điều kiện, phải cộng chi phí của phần chung đó. Cách an toàn là vẽ hoặc liệt kê từng đường thực thi có thể có, rồi cộng các thao tác trên từng đường.

## 3. Nhánh điều kiện bên trong vòng lặp

Xét:

    for i = 0 to n - 1:
        if A[i] == target:
            count = count + 1
        else:
            count = count + 2

Vòng lặp chạy n lượt và mỗi lượt chạy một nhánh có chi phí O(1). Vì vậy:

\[
T(n)=\Theta(n)
\]

Dù nhánh được chọn khác nhau theo dữ liệu, cận thời gian không thay đổi nếu cả hai nhánh đều có chi phí hằng số.

### 3.1. Chi phí nhánh thay đổi theo i

Xét:

    for i = 1 to n:
        if condition(i):
            work(i)          // O(i)
        else:
            constant_work()  // O(1)

Ở lượt i, chi phí tối đa là O(i). Tổng cận xấu nhất:

\[
T(n)=O\left(\sum_{i=1}^{n}i\right)
=O(n^2)
\]

Nếu điều kiện luôn sai, chi phí chỉ là Θ(n). Nếu điều kiện đúng ở mọi lượt, chi phí là Θ(n²).

Nếu điều kiện đúng tại một tập chỉ số S, tổng chi phí có dạng:

\[
T(n)=\Theta(n)+O\left(\sum_{i\in S}i\right)
\]

Biểu thức này thể hiện rõ chi phí phụ thuộc vào vị trí và số lượng lượt đi vào nhánh đắt.

### 3.2. Số lần vào nhánh là một tham số hữu ích

Đôi khi có thể mô tả chi phí bằng số lượt nhánh đắt được thực hiện. Gọi k là số lượt trong n vòng lặp mà điều kiện đúng.

Nếu nhánh đắt có chi phí c₁ và nhánh rẻ có chi phí c₀, cả hai là hằng số, thì:

\[
T(n,k)=\Theta(n-k)+\Theta(k)=\Theta(n)
\]

Số k không đổi bậc tổng thể, nhưng vẫn hữu ích khi cần mô tả chi tiết số thao tác hoặc khi nhánh đắt có chi phí phụ thuộc n.

Nếu mỗi lần vào nhánh đắt cần Θ(n) thao tác, ta có:

\[
T(n,k)=\Theta(n)+\Theta(kn)
\]

và cận có thể tăng từ Θ(n) đến Θ(n²), tùy k.

## 4. Lệnh break kết thúc vòng lặp hiện tại

Lệnh break kết thúc ngay vòng lặp gần nhất đang chứa nó. Chương trình tiếp tục tại câu lệnh đầu tiên sau vòng lặp đó.

Xét tìm kiếm tuyến tính:

    for i = 0 to n - 1:
        if A[i] == target:
            break
        inspect(A[i])

Nếu phần tử được tìm thấy ở vị trí k, tính từ 0, chương trình kiểm tra các vị trí 0, 1, ..., k rồi thoát.

Số lần kiểm tra bằng k + 1. Số lần thực hiện inspect là k nếu thao tác này nằm sau điều kiện break.

Nếu không tìm thấy phần tử, vòng lặp kiểm tra n phần tử và thực hiện inspect n lần.

### 4.1. Cận tốt nhất và cận xấu nhất

Với tìm kiếm tuyến tính có break:

- Tốt nhất: phần tử nằm ở vị trí đầu tiên, chỉ cần một lần so sánh, Θ(1).
- Xấu nhất: phần tử nằm cuối hoặc không tồn tại, cần n lần so sánh, Θ(n).

Do đó, nếu xét thời gian theo trường hợp xấu nhất:

\[
T_{\mathrm{worst}}(n)=\Theta(n)
\]

Việc có break không tự động làm thuật toán thành O(1). Nó chỉ cho phép kết thúc sớm trên những đầu vào mà điều kiện dừng được thỏa mãn.

### 4.2. Đếm số phép kiểm tra và số lần chạy thân

Đoạn mã:

    for i = 0 to n - 1:
        if A[i] == target:
            break
        process(A[i])

Nếu tìm thấy tại vị trí k:

| Công việc | Số lần |
|---|---:|
| Đọc A[i] để so sánh | k + 1 |
| Kiểm tra A[i] == target | k + 1 |
| Chạy process(A[i]) | k |
| Tăng i sau một lượt chưa dừng | k lần, tùy mô hình vòng lặp |

Vì điều kiện break được kiểm tra ở vị trí tìm thấy, phần thân nằm sau điều kiện không chạy ở lượt đó.

Nếu không tìm thấy, phép so sánh chạy n lần và process cũng chạy n lần. Trong phân tích tiệm cận, cả hai trường hợp xấu nhất đều Θ(n).

### 4.3. Dừng sớm theo điều kiện khác

Không chỉ tìm kiếm mới dùng break. Một vòng lặp có thể dừng khi:

- Đã tìm được lời giải.
- Phát hiện dữ liệu không hợp lệ.
- Đạt ngưỡng chất lượng.
- Không còn cải thiện sau một số lượt.
- Một điều kiện bảo đảm đã được thỏa mãn.

Để phân tích, hãy đặt k là số lượt thực tế cho đến khi break xảy ra. Khi mỗi lượt có chi phí hằng số:

\[
T(n,k)=\Theta(k+1)
\]

Cận xấu nhất phụ thuộc vào giá trị lớn nhất của k có thể xảy ra trên đầu vào hợp lệ.

## 5. Kỳ vọng số lượt khi break phụ thuộc dữ liệu

Cận xấu nhất của tìm kiếm tuyến tính là Θ(n), nhưng nếu biết phân phối vị trí phần tử, ta có thể tính kỳ vọng.

Giả sử phần tử cần tìm chắc chắn tồn tại và vị trí của nó phân bố đều trong n vị trí. Số phép so sánh K có thể nhận các giá trị 1 đến n với xác suất bằng nhau.

Kỳ vọng là:

\[
\begin{aligned}
\mathbb{E}[K]
&=\frac{1}{n}\sum_{k=1}^{n}k\\
&=\frac{1}{n}\cdot\frac{n(n+1)}{2}\\
&=\frac{n+1}{2}
\end{aligned}
\]

Vì vậy:

\[
\mathbb{E}[K]=\Theta(n)
\]

Dù kỳ vọng cùng bậc với cận xấu nhất, hệ số trung bình nhỏ hơn khoảng một nửa.

### 5.1. Trường hợp có thể không tìm thấy

Giả sử xác suất phần tử tồn tại là p. Khi đã tồn tại, vị trí phân bố đều trong n vị trí. Khi không tồn tại, thuật toán phải kiểm tra đủ n phần tử.

Kỳ vọng số phép so sánh là:

\[
\mathbb{E}[K]
=
p\cdot\frac{n+1}{2}
+(1-p)\cdot n
\]

Nếu p là hằng số độc lập với n, kỳ vọng vẫn là Θ(n). Nếu p thay đổi theo n, công thức cho phép đánh giá ảnh hưởng của phân phối.

### 5.2. Không có phân phối thì không có cận trung bình duy nhất

Cụm từ “thời gian trung bình” không có nghĩa rõ ràng nếu chưa chỉ ra đầu vào được lấy theo phân phối nào hoặc ngẫu nhiên nào được lấy trung bình.

Với cùng một thuật toán tìm kiếm:

- Nếu mục tiêu luôn ở vị trí đầu, thời gian là Θ(1).
- Nếu vị trí đều trong mảng, kỳ vọng là Θ(n).
- Nếu mục tiêu luôn vắng mặt, thời gian là Θ(n).

Cận xấu nhất không cần phân phối xác suất. Cận kỳ vọng thì cần xác định không gian xác suất.

## 6. Lệnh return kết thúc lời gọi hàm

Lệnh return kết thúc lời gọi hàm hiện tại và trả quyền điều khiển về nơi gọi. Nếu return nằm bên trong một hoặc nhiều vòng lặp của hàm, tất cả các vòng lặp đó trong cùng lời gọi hàm đều kết thúc.

Ví dụ:

    function find(A, target):
        for i = 0 to n - 1:
            if A[i] == target:
                return i
        return -1

Khi tìm thấy target, hàm trả về ngay chỉ số i. Không có lượt lặp tiếp theo và câu lệnh return -1 cuối hàm không được thực hiện.

Nếu không tìm thấy, vòng lặp chạy hết rồi hàm trả về -1.

Chi phí tốt nhất là Θ(1), xấu nhất là Θ(n), tương tự tìm kiếm tuyến tính có break. Khác biệt quan trọng là return kết thúc toàn bộ hàm, trong khi break chỉ thoát vòng lặp gần nhất.

### 6.1. Return trong hàm phụ không kết thúc hàm gọi

Xét:

    function check_one(x):
        if x < 0:
            return false
        return true

    function count_valid(A):
        count = 0
        for i = 0 to n - 1:
            if check_one(A[i]):
                count = count + 1
        return count

Lệnh return trong check_one chỉ kết thúc lời gọi check_one hiện tại. Sau khi hàm phụ trả kết quả, count_valid tiếp tục vòng lặp.

Khi phân tích, phải phân biệt phạm vi hàm chứa return. Không thể kết luận vòng lặp bên ngoài dừng chỉ vì một hàm được gọi từ trong vòng lặp có lệnh return.

### 6.2. Return trong vòng lặp lồng nhau

    function find_pair(A, target):
        for i = 0 to n - 1:
            for j = i + 1 to n - 1:
                if A[i] + A[j] == target:
                    return (i, j)
        return none

Nếu cặp đầu tiên được tìm thấy sớm, hàm trả về trước khi duyệt hết các cặp. Nếu không có cặp phù hợp, số cặp được xét là:

\[
\sum_{i=0}^{n-1}(n-i-1)
=
\frac{n(n-1)}{2}
\]

Vì vậy:

- Tốt nhất: Θ(1) nếu cặp được kiểm tra đầu tiên thỏa mãn.
- Xấu nhất: Θ(n²) nếu không có cặp hoặc chỉ có cặp ở cuối thứ tự duyệt.
- Cận xấu nhất: Θ(n²).

Return có thể rút ngắn toàn bộ phần còn lại của thuật toán, nhưng cận xấu nhất vẫn phải xét trường hợp không có điều kiện dừng sớm.

## 7. Break trong vòng lặp lồng nhau

Một break không nhãn thường chỉ thoát vòng lặp gần nhất chứa nó.

Xét:

    for i = 0 to n - 1:
        for j = 0 to n - 1:
            if A[i][j] == target:
                break
            process(A[i][j])

Khi tìm thấy target trong một hàng, vòng lặp j dừng. Sau đó chương trình tiếp tục vòng lặp i ở hàng tiếp theo. Vì vậy, việc tìm thấy một phần tử không kết thúc toàn bộ quá trình duyệt ma trận.

### 7.1. Trường hợp xấu nhất

Nếu target không xuất hiện, mỗi hàng kiểm tra n phần tử. Có n hàng:

\[
T(n)=n\cdot n=\Theta(n^2)
\]

Nếu target xuất hiện ở vị trí đầu tiên của mỗi hàng hoặc điều kiện break luôn đúng ngay tại j = 0, mỗi hàng chỉ thực hiện một lần kiểm tra. Khi đó tổng chi phí là Θ(n), vì vòng ngoài vẫn chạy n lượt.

Nếu target xuất hiện ở vị trí cuối mỗi hàng, mỗi hàng cần n lần kiểm tra, tổng vẫn Θ(n²).

### 7.2. Bảng so sánh phạm vi thoát

| Cấu trúc | Tác động khi điều kiện đúng |
|---|---|
| break trong vòng j | Thoát vòng j gần nhất, tiếp tục vòng i |
| return trong vòng j | Kết thúc lời gọi hàm chứa cả hai vòng |
| continue trong vòng j | Bỏ phần còn lại của lượt j hiện tại, sang lượt j tiếp theo |
| Cờ dừng được kiểm tra ở vòng i | Có thể khiến vòng i thoát ở điểm kiểm tra cờ |
| break có nhãn trong ngôn ngữ hỗ trợ | Thoát vòng hoặc khối được chỉ định theo cú pháp ngôn ngữ |

Không nên suy luận phạm vi thoát chỉ từ cách thụt lề. Hãy xác định chính xác vòng lặp hoặc hàm gần nhất mà lệnh điều khiển tác động đến.

### 7.3. Thoát nhiều vòng bằng cờ

Một cách phổ biến để thoát nhiều vòng lặp là dùng biến cờ:

    found = false
    for i = 0 to n - 1:
        for j = 0 to n - 1:
            if A[i][j] == target:
                found = true
                break
        if found:
            break

Break thứ nhất thoát vòng j. Sau đó vòng i kiểm tra cờ và break. Cả hai vòng kết thúc.

Nếu cờ được kiểm tra ở cuối mỗi vòng ngoài, chi phí kiểm tra cờ là O(n), không làm thay đổi cận xấu nhất Θ(n²). Trong trường hợp tìm thấy ngay ở ô đầu tiên, tổng chi phí có thể là Θ(1) nếu vòng ngoài cũng dừng ngay sau khi kiểm tra cờ.

Một số ngôn ngữ hỗ trợ break có nhãn hoặc cơ chế thoát khối. Cú pháp khác nhau, nhưng khi phân tích vẫn cần xác định phạm vi bị thoát.

## 8. Continue và nhánh bỏ qua phần thân còn lại

Mặc dù trọng tâm là break và return, continue cũng ảnh hưởng đến đường thực thi. Nó bỏ qua phần còn lại của lượt hiện tại và chuyển sang lượt tiếp theo của vòng lặp gần nhất.

Ví dụ:

    for i = 0 to n - 1:
        if A[i] < 0:
            continue
        process(A[i])

Vòng lặp vẫn thực hiện n lượt; điều kiện A[i] < 0 được kiểm tra n lần. Nhưng process chỉ chạy với các phần tử không âm.

Gọi k là số phần tử không âm. Nếu process có chi phí c, tổng chi phí có dạng:

\[
T(n,k)=\Theta(n)+\Theta(kc)
\]

Nếu c = O(1), tổng vẫn Θ(n). Nếu process có chi phí phụ thuộc n, k có thể ảnh hưởng đến bậc thời gian.

Continue không kết thúc vòng lặp. Nó chỉ thay đổi phần công việc được thực hiện ở từng lượt.

## 9. Kết hợp break, continue và nhánh điều kiện

Một vòng lặp có thể có nhiều lệnh điều khiển:

    for i = 0 to n - 1:
        if A[i] is invalid:
            continue

        if A[i] == target:
            break

        process(A[i])

Có ba đường ở mỗi lượt:

1. Phần tử không hợp lệ: bỏ qua phần còn lại và chuyển sang lượt kế.
2. Phần tử hợp lệ và bằng target: thoát vòng lặp.
3. Phần tử hợp lệ nhưng khác target: chạy process rồi tiếp tục.

Gọi k là vị trí đầu tiên chứa target, nếu tồn tại. Số lần kiểm tra phần tử tối đa là k + 1; số lần process bằng số phần tử hợp lệ trước k. Nếu target không tồn tại, vòng lặp xét hết n phần tử.

Để lập biểu thức chi phí, có thể chia các lượt thành các nhóm:

- N_invalid: số lượt bị continue.
- N_match: số lượt gây break, tối đa một lượt.
- N_process: số lượt thực hiện process.

Tổng chi phí là tổng chi phí điều kiện trên mọi lượt cộng chi phí process trên các lượt thuộc nhóm cuối.

Cách phân nhóm này hữu ích khi mỗi loại phần tử có chi phí xử lý khác nhau.

## 10. Cận tốt nhất, xấu nhất và kỳ vọng

Một đoạn mã có break hoặc return thường có thời gian phụ thuộc vào vị trí mà điều kiện dừng được thỏa mãn. Vì thế, phải ghi rõ loại cận đang phân tích.

| Loại phân tích | Câu hỏi | Cần giả định gì? |
|---|---|---|
| Tốt nhất | Đầu vào hợp lệ nào làm thuật toán dừng nhanh nhất? | Tập đầu vào hợp lệ |
| Xấu nhất | Đầu vào hợp lệ nào làm thuật toán tốn nhiều bước nhất? | Tập đầu vào hợp lệ |
| Theo đầu vào cụ thể | Với cấu trúc hoặc vị trí dừng đã biết, tốn bao nhiêu? | Đặc điểm đầu vào |
| Kỳ vọng | Trung bình theo những lần chạy hoặc đầu vào nào? | Phân phối xác suất |
| Xác suất cao | Với xác suất ít nhất bao nhiêu, thời gian không vượt ngưỡng? | Không gian xác suất và xác suất thất bại |

### 10.1. Không được gọi cận tốt nhất là thời gian chung

Nếu một thuật toán tìm kiếm có thể dừng ở lần so sánh đầu tiên, ta có trường hợp tốt nhất Θ(1). Nhưng điều đó không có nghĩa thuật toán chạy Θ(1) trên mọi đầu vào.

Nếu không có thêm giả định về dữ liệu, cận xấu nhất vẫn là Θ(n).

### 10.2. Cận kỳ vọng cần phân phối

Với vị trí tìm thấy K, kỳ vọng là:

\[
\mathbb{E}[K]=\sum_{k=1}^{n}k\Pr(K=k)
\]

Nếu xác suất mỗi vị trí bằng nhau, kỳ vọng là (n + 1)/2. Nếu vị trí gần cuối có xác suất lớn hơn, kỳ vọng có thể gần n. Nếu mục tiêu thường ở đầu, kỳ vọng có thể nhỏ hơn nhiều.

Không thể tính một con số trung bình chỉ từ đoạn mã mà không nêu giả định về phân phối vị trí hoặc dữ liệu.

### 10.3. Cận xấu nhất vẫn hữu ích khi có dừng sớm

Break và return có thể giảm thời gian trên nhiều đầu vào, nhưng phân tích xấu nhất vẫn cho biết giới hạn tài nguyên cần dự phòng. Trong hệ thống có yêu cầu giới hạn thời gian hoặc bộ nhớ, cận xấu nhất thường là một phần quan trọng của đặc tả hiệu năng.

## 11. Ví dụ phân tích đầy đủ

### 11.1. Tìm phần tử đầu tiên thỏa điều kiện

    function first_positive(A):
        for i = 0 to n - 1:
            if A[i] > 0:
                return i
        return -1

Gọi k là vị trí phần tử dương đầu tiên, nếu có.

- Nếu k tồn tại, thuật toán kiểm tra k + 1 phần tử rồi return.
- Nếu không có phần tử dương, thuật toán kiểm tra n phần tử.
- Mỗi kiểm tra có chi phí O(1).

Vì vậy:

\[
T(n,k)=\Theta(\min(k+1,n))
\]

nếu quy ước k = n khi không có phần tử phù hợp. Cận tốt nhất là Θ(1), cận xấu nhất là Θ(n).

### 11.2. Đếm phần tử hợp lệ, dừng khi vượt ngưỡng

    count = 0
    for i = 0 to n - 1:
        if valid(A[i]):
            count = count + 1
        if count == limit:
            break

Nếu thuật toán dừng khi đã gặp limit phần tử hợp lệ, số lượt phụ thuộc vào vị trí của phần tử hợp lệ thứ limit.

Gọi k là chỉ số của phần tử hợp lệ thứ limit, nếu tồn tại. Khi đó thuật toán kiểm tra đến k và dừng. Nếu không đủ limit phần tử hợp lệ, thuật toán chạy hết n lượt.

- Trường hợp tốt nhất: các phần tử đầu đều hợp lệ, dừng sau limit lượt, Θ(limit).
- Trường hợp xấu nhất: phần tử hợp lệ thứ limit nằm cuối hoặc không tồn tại, Θ(n).
- Nếu limit là hằng số, cận tốt nhất có thể là Θ(1), nhưng cận xấu nhất vẫn Θ(n) nếu dữ liệu có thể thiếu phần tử hợp lệ.

### 11.3. Duyệt ma trận và return khi tìm thấy

    function find_in_matrix(A, target):
        for i = 0 to n - 1:
            for j = 0 to m - 1:
                if A[i][j] == target:
                    return (i, j)
        return none

Nếu tìm thấy tại hàng i, cột j theo thứ tự duyệt hàng trước, số ô đã kiểm tra là:

\[
K=im+j+1
\]

Nếu không tìm thấy, số ô kiểm tra là nm.

Do đó:

\[
T(n,m)=O(nm)
\]

và trong trường hợp không có phần tử phù hợp, thời gian là Θ(nm). Nếu phần tử nằm ở ô đầu tiên, thời gian là Θ(1).

Return kết thúc cả hai vòng trong cùng hàm, nên không tiếp tục các hàng sau khi tìm thấy.

## 12. Tính đúng đắn khi dùng lệnh dừng sớm

Phân tích thời gian chỉ là một phần. Break và return còn thay đổi tập thao tác được thực hiện, nên phải bảo đảm việc dừng sớm không làm bỏ sót kết quả cần thiết.

### 12.1. Điều kiện dừng phải đủ mạnh

Trong tìm kiếm tuyến tính, nếu duyệt theo thứ tự và gặp phần tử bằng target, return chỉ số đó là đúng khi mục tiêu là tìm một vị trí bất kỳ có giá trị target.

Nếu mục tiêu là tìm vị trí xuất hiện đầu tiên, duyệt từ đầu và return ở lần khớp đầu tiên cũng bảo đảm đúng.

Nếu mục tiêu là tìm vị trí cuối cùng, return ở lần khớp đầu tiên là sai. Ta phải tiếp tục duyệt, cập nhật kết quả, hoặc duyệt từ cuối tùy yêu cầu.

### 12.2. Bất biến vòng lặp

Với tìm kiếm tuyến tính để tìm lần xuất hiện đầu tiên, một bất biến có thể là:

“Trước khi bắt đầu lượt i, không có vị trí nào trong đoạn từ 0 đến i - 1 chứa target.”

Nếu A[i] == target, bất biến cho biết mọi vị trí trước i đều không khớp. Vì vậy return i là kết quả đầu tiên.

Nếu vòng lặp kết thúc mà không return, ta đã kiểm tra mọi vị trí và không có phần tử nào bằng target, nên trả -1 là đúng.

Bất biến giải thích vì sao dừng sớm là hợp lệ, đồng thời xác định rõ ý nghĩa của kết quả.

### 12.3. Return và trạng thái cần cập nhật

Nếu một vòng lặp cập nhật tổng hoặc số đếm, việc return sớm chỉ đúng nếu các phần tử chưa duyệt không còn ảnh hưởng đến kết quả yêu cầu.

Ví dụ, trả về ngay khi tổng vượt ngưỡng là hợp lệ nếu câu hỏi chỉ là “tổng có vượt ngưỡng hay không” và mọi phần tử còn lại không âm. Nếu phần tử sau có thể âm, tổng có thể giảm xuống; dừng sớm có thể làm kết luận sai.

Điều kiện dừng phải được chứng minh dựa trên đặc tính dữ liệu, không chỉ dựa trên quan sát một vài lần chạy.

## 13. Ảnh hưởng đến bộ nhớ và tài nguyên khác

Break và return thường không làm thay đổi bậc bộ nhớ phụ nếu chúng chỉ kết thúc vòng lặp. Tuy nhiên, chúng có thể ảnh hưởng đến số lượng đối tượng hoặc vùng nhớ được cấp phát nếu việc cấp phát nằm bên trong nhánh hoặc vòng lặp.

Ví dụ:

    for i = 0 to n - 1:
        if should_stop(i):
            break
        buffer.append(make_item(i))

Nếu dừng sau k lượt, số phần tử được thêm vào buffer là k. Bộ nhớ phụ có thể là Θ(k), thay vì Θ(n) trong trường hợp chạy hết vòng lặp.

Nếu make_item cấp phát cấu trúc kích thước phụ thuộc i, tổng bộ nhớ hoặc tổng số byte cấp phát có thể cần một phép cộng riêng. Phân tích thời gian và bộ nhớ cần dùng cùng đường thực thi nhưng có thể có hàm chi phí khác nhau.

Những tài nguyên khác như số lần đọc đĩa, số yêu cầu mạng hoặc số truy vấn cơ sở dữ liệu cũng có thể giảm nhờ dừng sớm. Khi mô hình yêu cầu, hãy đếm riêng từng loại tài nguyên.

## 14. Những lỗi thường gặp

1. **Cộng chi phí của cả if và else.** Hai nhánh loại trừ nhau; một lần thực thi chỉ đi vào một nhánh.
2. **Nhầm hai if độc lập với if/else.** Hai if riêng có thể cùng chạy, nên chi phí có thể phải cộng.
3. **Cho rằng break thoát mọi vòng lặp lồng nhau.** Break không nhãn thường chỉ thoát vòng lặp gần nhất.
4. **Cho rằng return trong hàm phụ kết thúc hàm gọi.** Return chỉ kết thúc lời gọi hàm đang chứa nó.
5. **Bỏ qua lần kiểm tra điều kiện cuối.** Vòng while thường kiểm tra điều kiện thêm một lần khi kết thúc.
6. **Kết luận break làm cận xấu nhất giảm.** Nếu điều kiện dừng có thể không xảy ra cho đến cuối, cận xấu nhất vẫn như vòng lặp đầy đủ.
7. **Gọi trường hợp tốt nhất là thời gian chung.** Θ(1) ở một đầu vào thuận lợi không thay thế cận xấu nhất Θ(n).
8. **Tính kỳ vọng mà không nêu phân phối.** Vị trí dừng hoặc kết quả nhánh phải có mô hình xác suất.
9. **Quên chi phí của các điều kiện.** Mỗi lượt có thể kiểm tra nhiều điều kiện trước khi break hoặc return.
10. **Dừng sớm khi chưa chứng minh tính đúng.** Cần bất biến hoặc lập luận cho thấy phần chưa duyệt không thể thay đổi đáp án.
11. **Không phân biệt số lượt vòng lặp và số lượt thân xử lý.** Lượt gây break có thể kiểm tra điều kiện nhưng bỏ qua phần còn lại của thân.
12. **Bỏ qua bộ nhớ được tạo trước khi dừng.** Dừng sớm có thể giảm cấp phát, nhưng tài nguyên đã cấp phát vẫn tồn tại theo vòng đời của nó.

## 15. Bài tập tự kiểm tra

### Bài 1: Hai nhánh loại trừ nhau

Một vòng lặp chạy n lượt. Mỗi lượt chạy đúng một trong hai nhánh: nhánh A có chi phí Θ(1), nhánh B có chi phí Θ(n). Cận xấu nhất của toàn bộ vòng lặp là gì?

**Đáp án:**

Mỗi lượt có chi phí tối đa Θ(n). Có n lượt:

\[
T(n)=n\cdot\Theta(n)=\Theta(n^2)
\]

Không cộng cả hai nhánh trong một lượt vì if/else chỉ chạy một nhánh.

### Bài 2: Break trong tìm kiếm tuyến tính

Mảng có n phần tử. Thuật toán kiểm tra từ đầu và break ngay khi tìm thấy target. Nếu target nằm ở chỉ số 4, tính số lần so sánh.

**Đáp án:**

Các chỉ số được kiểm tra là 0, 1, 2, 3, 4. Có 5 lần so sánh, tức k + 1 với k = 4.

### Bài 3: Break chỉ thoát vòng trong

Hai vòng lặp đều chạy từ 0 đến n - 1. Ở mỗi hàng i, điều kiện break luôn đúng tại j = 0. Có bao nhiêu lần kiểm tra điều kiện break?

**Đáp án:**

Mỗi hàng chỉ kiểm tra tại j = 0 một lần, sau đó break vòng trong. Vòng ngoài vẫn chạy n hàng. Tổng số lần kiểm tra là n, nên chi phí Θ(n).

### Bài 4: Return trong vòng lặp lồng nhau

Một hàm duyệt mọi cặp (i,j) và return ngay khi tìm thấy cặp thỏa điều kiện. Nếu không có cặp nào thỏa, số cặp được kiểm tra có bậc nào?

**Đáp án:**

Có:

\[
\sum_{i=0}^{n-1}(n-i-1)
=\frac{n(n-1)}{2}
\]

cặp. Vì vậy cận xấu nhất là Θ(n²). Return chỉ giúp dừng sớm khi có cặp phù hợp.

### Bài 5: Kỳ vọng vị trí tìm thấy

Target chắc chắn tồn tại và vị trí của nó phân bố đều trong n vị trí. Tính số phép so sánh kỳ vọng của tìm kiếm tuyến tính.

**Đáp án:**

\[
\mathbb{E}[K]
=\frac{1}{n}\sum_{k=1}^{n}k
=\frac{n+1}{2}
=\Theta(n)
\]

### Bài 6: Continue và số lần xử lý

Một vòng lặp chạy n lượt. Mỗi phần tử âm bị continue; có k phần tử không âm và mỗi lần process tốn Θ(1). Tổng thời gian có bậc nào?

**Đáp án:**

Điều kiện được kiểm tra n lần và process chạy k lần:

\[
T(n,k)=\Theta(n)+\Theta(k)=\Theta(n)
\]

vì 0 <= k <= n.

### Bài 7: Tìm phần tử dương đầu tiên

Thuật toán duyệt mảng từ trái sang phải và return khi gặp phần tử dương đầu tiên. Hãy nêu cận tốt nhất, xấu nhất và điều kiện đạt từng cận.

**Đáp án:**

- Tốt nhất Θ(1): phần tử đầu tiên dương.
- Xấu nhất Θ(n): không có phần tử dương hoặc phần tử dương đầu tiên ở cuối mảng.

### Bài 8: Kiểm tra tính đúng của dừng sớm

Một thuật toán cộng các phần tử từ trái sang phải và break khi tổng hiện tại lớn hơn 100. Điều kiện nào giúp việc dừng sớm bảo đảm tổng cuối cùng vẫn lớn hơn 100?

**Đáp án:**

Cần biết mọi phần tử còn lại không âm. Khi tổng đã vượt 100, các phần tử sau không thể làm tổng giảm xuống dưới hoặc bằng 100. Nếu có phần tử âm, dừng sớm có thể sai vì tổng cuối cùng có thể giảm.

## 16. Quy trình phân tích vòng lặp có nhánh và lệnh dừng

Khi gặp vòng lặp có điều kiện, break hoặc return, hãy thực hiện theo trình tự:

1. Xác định số lượt tối đa theo điều kiện vòng lặp ban đầu.
2. Liệt kê các nhánh có thể chạy ở mỗi lượt và phân biệt nhánh loại trừ nhau với điều kiện độc lập.
3. Ghi chi phí kiểm tra điều kiện và chi phí từng nhánh.
4. Xác định lệnh điều khiển tác động đến vòng lặp gần nhất hay kết thúc cả hàm.
5. Đặt tham số k cho số lượt thực tế đến khi dừng, nếu việc dừng sớm phụ thuộc đầu vào.
6. Tính chi phí theo k và các lượt đã thực hiện; không tính phần thân bị bỏ qua sau break hoặc return.
7. Xét riêng tốt nhất, xấu nhất và kỳ vọng; chỉ tính kỳ vọng khi có phân phối xác suất rõ ràng.
8. Với vòng lặp lồng nhau, kiểm tra xem break có khiến vòng ngoài tiếp tục hay không.
9. Chứng minh điều kiện dừng sớm vẫn giữ tính đúng đắn của kết quả.
10. Nếu có cấp phát hoặc I/O trong vòng lặp, đếm thêm tài nguyên theo số lượt thực tế.

Nhánh điều kiện quyết định công việc nào được thực hiện; break và return quyết định phần nào của chương trình còn được thực hiện sau một sự kiện. Phân tích chính xác phải theo dõi đường thực thi và phạm vi của lệnh điều khiển. Khi tách rõ số lần kiểm tra, số lượt xử lý, vị trí dừng và loại bảo đảm đang xét, ta có thể đưa ra cận thời gian và bộ nhớ đúng cho cả trường hợp tốt nhất, xấu nhất lẫn kỳ vọng.

