# Cận dưới cho một thuật toán khác với cận dưới cho mọi thuật toán

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Cận dưới**. Khi phân tích một thuật toán, ta thường chứng minh rằng một cách cài đặt cụ thể cần ít nhất một lượng thao tác nhất định. Nhưng kết luận đó khác với việc chứng minh rằng **mọi thuật toán** giải cùng bài toán đều không thể nhanh hơn một ngưỡng nào đó.

Cận dưới cho một thuật toán mô tả giới hạn của chính thuật toán ấy. Cận dưới cho bài toán mô tả giới hạn của tất cả thuật toán đúng trong một mô hình tính toán đã xác định. Phân biệt hai loại cận giúp ta tránh kết luận sai rằng một thuật toán chậm là bài toán vốn dĩ khó.

Ví dụ, một phiên bản Bubble Sort có thời gian xấu nhất Θ(n²), nhưng bài toán sắp xếp bằng so sánh chỉ cần Θ(n log n) thời gian và có thuật toán đạt cận đó như Merge Sort. Cận dưới Ω(n²) của Bubble Sort không phải cận dưới của mọi thuật toán sắp xếp.

Ngược lại, chứng minh mọi thuật toán sắp xếp dựa trên so sánh cần Ω(n log n) phép so sánh là một kết quả về chính bài toán trong mô hình comparison-based. Kết quả này áp dụng cho mọi thuật toán thuộc mô hình, dù thuật toán được cài đặt theo cách nào.

## 1. Cận dưới đo điều gì?

Cận dưới là một phát biểu rằng chi phí không thể nhỏ hơn một tốc độ tăng trưởng nào đó, trong điều kiện và mô hình đã nêu.

Trong phân tích tiệm cận, ký hiệu:

\[
T(n)=\Omega(f(n))
\]

có nghĩa là tồn tại hằng số c > 0 và n₀ sao cho:

\[
T(n)\geq c f(n),\qquad \forall n\geq n_0
\]

Cận dưới có thể áp dụng cho nhiều đại lượng:

- Thời gian chạy hoặc số phép toán.
- Số phép so sánh hoặc số truy vấn.
- Bộ nhớ cần thiết.
- Số lần đọc/ghi dữ liệu.
- Số vòng giao tiếp hoặc thông điệp trong thuật toán phân tán.
- Độ sâu tính toán hoặc số bước tuần tự.

Một cận dưới chỉ có ý nghĩa khi nêu rõ đại lượng đo, loại đầu vào, mô hình tính toán và tiêu chí đúng đắn của bài toán.

### 1.1. Cận dưới không phải một thuật toán

Cận dưới không đưa ra cách giải bài toán. Nó chứng minh rằng một cách giải bất kỳ trong phạm vi đã xét phải trả ít nhất một chi phí nhất định.

Ví dụ, chứng minh cần Ω(n) phép đọc dữ liệu không nói thuật toán nào nên dùng. Nó chỉ cho biết không thể có một thuật toán đúng trong mô hình đó đọc ít hơn cỡ tuyến tính trên mọi đầu vào.

### 1.2. Cận dưới có thể chưa chặt

Nếu chứng minh được:

\[
T(n)=\Omega(n)
\]

nhưng thuật toán thực tế chạy Θ(n²), phát biểu vẫn đúng. Cận dưới Ω(n) chỉ là một giới hạn yếu hơn khả năng thực tế.

Cận dưới được gọi là chặt đối với một hàm f khi có cả cận dưới Ω(f(n)) và cận trên O(f(n)), từ đó:

\[
T(n)=\Theta(f(n))
\]

Vì vậy, riêng một cận dưới không đủ để xác định chính xác độ phức tạp.

## 2. Cận dưới cho một thuật toán cụ thể

Trước hết, cố định một thuật toán A giải bài toán P. Gọi \(I_n\) là tập đầu vào hợp lệ có kích thước n và \(cost_A(x)\) là chi phí A phải trả trên đầu vào x.

Độ phức tạp thời gian xấu nhất của A:

\[
T_A(n)=\max_{x\in I_n}cost_A(x)
\]

Ta nói thuật toán A có cận dưới xấu nhất Ω(f(n)) nếu:

\[
T_A(n)=\Omega(f(n))
\]

Nghĩa là tồn tại một họ đầu vào khiến chính A phải thực hiện ít nhất cỡ f(n) thao tác.

### 2.1. Lượng từ của cận dưới thuật toán

Phát biểu cận dưới xấu nhất cho A có dạng:

- Chọn một thuật toán A cụ thể.
- Với mỗi kích thước đủ lớn n, xét đầu vào xấu nhất trong \(I_n\).
- Chi phí xấu nhất của A ít nhất c f(n).

Có thể viết:

\[
\exists c>0,\exists n_0,\forall n\geq n_0:
\max_{x\in I_n}cost_A(x)\geq cf(n)
\]

Cận dưới này không nói gì về một thuật toán B khác, dù B cũng giải bài toán P.

### 2.2. Ví dụ: Bubble Sort

Xét Bubble Sort quét mảng từ trái sang phải, đổi chỗ hai phần tử kề nhau nếu chúng sai thứ tự và thu hẹp vùng chưa sắp xếp sau mỗi lượt.

~~~text
BUBBLE-SORT(A):
    n = length(A)

    for pass = 0 to n - 2:
        for j = 0 to n - pass - 2:
            if A[j] > A[j + 1]:
                swap(A[j], A[j + 1])
~~~

Trên mảng đảo ngược thứ tự, các lượt quét vẫn cần lần lượt khoảng n−1, n−2, ..., 1 phép so sánh. Tổng số phép so sánh là:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2
\]

Do đó:

\[
T_{\mathrm{Bubble}}(n)=\Omega(n^2)
\]

Với cách cài đặt này, số lượt so sánh cũng không vượt quá tổng trên, nên độ phức tạp xấu nhất là Θ(n²).

Đây là cận dưới cho một thuật toán đã được cố định: Bubble Sort. Nó chưa chứng minh rằng mọi thuật toán sắp xếp đều cần n² thao tác.

### 2.3. Ví dụ: tìm kiếm tuyến tính

Thuật toán tìm kiếm tuyến tính kiểm tra lần lượt các phần tử cho đến khi tìm thấy khóa hoặc hết mảng.

Trên một đầu vào mà khóa nằm ở vị trí cuối hoặc không xuất hiện, thuật toán phải kiểm tra n phần tử. Vì vậy:

\[
T_{\mathrm{LinearSearch}}(n)=\Omega(n)
\]

Đây là cận dưới cho cách cài đặt tìm kiếm tuyến tính trong trường hợp xấu nhất. Để kết luận bài toán tìm kiếm trên mảng chưa sắp xếp cũng có cận dưới Ω(n) cho mọi thuật toán, ta cần một lập luận riêng về thông tin mà bất kỳ thuật toán nào cũng phải kiểm tra.

## 3. Cận dưới cho bài toán: mọi thuật toán đều phải trả chi phí

Bây giờ không cố định một thuật toán. Ta cố định:

- Bài toán P cần giải.
- Tập đầu vào hợp lệ.
- Tiêu chí đúng đắn.
- Mô hình tính toán M.
- Đại lượng chi phí cần tối thiểu hóa.

Gọi \(\mathcal A(P,M)\) là tập các thuật toán đúng giải P trong mô hình M. Với mỗi A, \(T_{A,M}(n)\) là chi phí xấu nhất của A trên đầu vào kích thước n.

Độ phức tạp tối ưu của bài toán trong mô hình đó có thể mô tả:

\[
T^*_{P,M}(n)
=\inf_{A\in\mathcal A(P,M)}T_{A,M}(n)
\]

Cận dưới của bài toán là một chứng minh rằng:

\[
T^*_{P,M}(n)=\Omega(f(n))
\]

Nói cách khác, mọi thuật toán đúng trong mô hình M đều phải trả ít nhất cỡ f(n) chi phí xấu nhất, theo cách đo đã chọn.

### 3.1. Lượng từ của cận dưới bài toán

Một chứng minh cận dưới bài toán phải bao quát mọi thuật toán trong phạm vi:

- Không chọn riêng Bubble Sort hay Merge Sort.
- Không phụ thuộc vào một cấu trúc dữ liệu cụ thể nếu cấu trúc đó không phải giả định của mô hình.
- Xét mọi thuật toán đúng trong mô hình đã công bố.
- Chỉ ra một giới hạn mà không thuật toán nào trong phạm vi có thể vượt qua.

Đây là lý do cận dưới bài toán khó chứng minh hơn cận dưới của một chương trình cụ thể.

### 3.2. Mô hình tính toán là một phần của phát biểu

Không nên nói “bài toán sắp xếp cần Ω(n log n)” mà bỏ qua mô hình. Phát biểu chuẩn là:

“Trong mô hình sắp xếp dựa trên so sánh, mọi thuật toán đúng đều cần Ω(n log n) phép so sánh trong trường hợp xấu nhất.”

Nếu thuật toán được phép khai thác biểu diễn số nguyên, bảng đếm hoặc thao tác word-level, cận dưới comparison-based không nhất thiết áp dụng.

### 3.3. Cận dưới bài toán cũng có thể chưa chặt

Giả sử chứng minh được mọi thuật toán giải P cần Ω(n) thao tác, nhưng thuật toán tốt nhất hiện biết chạy O(n log n). Khi đó khoảng cách chưa được khép lại.

Cận dưới chỉ xác nhận không thể tốt hơn tuyến tính trong mô hình. Nó không chứng minh có thuật toán tuyến tính, cũng không chứng minh O(n log n) là tối ưu.

## 4. Ví dụ cận dưới cho mọi thuật toán sắp xếp bằng so sánh

Xét bài toán sắp xếp n khóa phân biệt. Thuật toán chỉ được học quan hệ giữa các khóa thông qua phép so sánh hai khóa.

Ta chứng minh mọi thuật toán comparison-based đều cần Ω(n log n) phép so sánh trong trường hợp xấu nhất.

### 4.1. Cây quyết định so sánh

Một thuật toán sắp xếp bằng so sánh có thể được mô tả bằng cây quyết định:

- Mỗi nút trong là một phép so sánh hai khóa.
- Mỗi nhánh tương ứng một kết quả so sánh.
- Mỗi lá biểu diễn một kết quả cuối cùng và thứ tự mà thuật toán xuất ra.

Với các khóa phân biệt, mỗi phép so sánh có hai kết quả khả dĩ: nhỏ hơn hoặc lớn hơn. Vì vậy cây là cây nhị phân.

Một thuật toán đúng phải phân biệt được mọi hoán vị đầu vào. Có:

\[
n!
\]

hoán vị của n khóa phân biệt. Mỗi hoán vị phải dẫn đến một lá tương ứng với thứ tự đầu vào được xác định; một lá không thể đại diện cho hai hoán vị khác nhau mà thuật toán không phân biệt được, vì cùng một đầu ra sẽ sai với ít nhất một hoán vị.

Do đó cây quyết định cần ít nhất n! lá.

### 4.2. Số lá và chiều cao cây

Một cây nhị phân có chiều cao h có nhiều nhất:

\[
2^h
\]

lá. Vì cần ít nhất n! lá:

\[
2^h\geq n!
\]

Lấy log cơ số 2:

\[
h\geq\log_2(n!)
\]

Chiều cao cây là số phép so sánh lớn nhất trên một đường đi, tức số phép so sánh trong trường hợp xấu nhất. Do đó:

\[
T_{\mathrm{sort}}(n)\geq\log_2(n!)
\]

### 4.3. Xấp xỉ Stirling

Theo công thức Stirling:

\[
n!\approx\sqrt{2\pi n}\left(\frac ne\right)^n
\]

Lấy log:

\[
\log_2(n!)
=n\log_2n-(\log_2e)n+O(\log n)
\]

Suy ra:

\[
\log_2(n!)=\Omega(n\log n)
\]

Vậy:

\[
\boxed{
T_{\mathrm{comparison\ sort}}(n)=\Omega(n\log n)
}
\]

Đây là cận dưới cho mọi thuật toán sắp xếp dựa trên so sánh, không chỉ một cài đặt cụ thể.

### 4.4. Khi nào cận dưới trở thành độ phức tạp tối ưu?

Merge Sort có thời gian O(n log n) trong mô hình so sánh. Kết hợp với cận dưới vừa chứng minh:

\[
\Omega(n\log n)\leq T^*(n)\leq O(n\log n)
\]

Do đó độ phức tạp tối ưu của sắp xếp bằng so sánh là:

\[
\boxed{\Theta(n\log n)}
\]

Ta đã có cả cận dưới của bài toán và cận trên của một thuật toán đạt cận đó.

## 5. Ví dụ khác: tìm phần tử lớn nhất

Cho mảng n phần tử và yêu cầu trả về phần tử có giá trị lớn nhất. Ta xét mô hình chỉ dùng phép so sánh giữa các phần tử.

### 5.1. Cận dưới Ω(n)

Mỗi phần tử không phải cực đại phải được chứng minh là nhỏ hơn ít nhất một phần tử khác. Trong một phép so sánh, nhiều nhất một phần tử có thể bị loại khỏi khả năng là cực đại: phần tử thua cuộc.

Ban đầu cả n phần tử đều có thể là cực đại. Để chỉ còn một ứng viên, cần loại ít nhất n−1 phần tử. Vì mỗi phép so sánh loại được nhiều nhất một ứng viên, mọi thuật toán đúng cần ít nhất:

\[
n-1
\]

phép so sánh trong trường hợp xấu nhất.

Do đó cận dưới bài toán là:

\[
T^*_{\max}(n)=\Omega(n)
\]

### 5.2. Thuật toán đạt cận

Duyệt mảng một lần, giữ phần tử lớn nhất đã thấy và so sánh với phần tử tiếp theo:

~~~text
FIND-MAX(A):
    best = A[0]

    for i = 1 to n - 1:
        if A[i] > best:
            best = A[i]

    return best
~~~

Thuật toán thực hiện n−1 phép so sánh, nên có cận trên O(n). Kết hợp với cận dưới Ω(n):

\[
T^*_{\max}(n)=\Theta(n)
\]

Đây là một ví dụ mà cận dưới bài toán và thuật toán cụ thể đạt cận khớp nhau.

### 5.3. Vì sao lập luận “đọc mọi phần tử” cần điều kiện?

Nếu đầu vào có thể thay đổi và thuật toán không có thông tin tiền xử lý, một phần tử chưa được kiểm tra có thể lớn hơn tất cả phần tử đã thấy. Vì vậy thuật toán không thể chắc chắn trả lời đúng nếu bỏ qua nó.

Nếu dữ liệu đã được tiền xử lý, có chỉ mục hoặc có ràng buộc bổ sung, chi phí truy vấn có thể thấp hơn. Cận dưới phải phản ánh đúng mô hình và phần chi phí tiền xử lý được tính hay không.

## 6. Ví dụ khác: tìm kiếm trong mảng chưa sắp xếp

Cho mảng n phần tử chưa sắp xếp và khóa x. Bài toán cần trả về vị trí của x nếu tồn tại, hoặc báo không có x.

### 6.1. Cận dưới cho mọi thuật toán trong mô hình truy cập

Giả sử thuật toán có thể đọc phần tử tại một vị trí và không có thông tin tiền xử lý. Trong trường hợp x không tồn tại, nếu thuật toán chưa đọc một vị trí nào đó, giá trị tại vị trí đó vẫn có thể là x. Khi ấy hai đầu vào giống nhau ở mọi vị trí đã đọc nhưng khác nhau tại vị trí chưa đọc sẽ dẫn đến cùng hành vi quan sát được.

Thuật toán không thể phân biệt hai đầu vào đó và có thể trả lời sai. Vì vậy trong trường hợp x vắng mặt, thuật toán phải kiểm tra cả n phần tử:

\[
T^*_{\mathrm{search}}(n)=\Omega(n)
\]

Tìm kiếm tuyến tính có cận trên O(n), nên bài toán tìm kiếm trong mảng chưa sắp xếp có độ phức tạp xấu nhất Θ(n) trong mô hình này.

### 6.2. Ràng buộc làm thay đổi bài toán

Nếu mảng đã được sắp xếp, tìm kiếm nhị phân giải bài toán trong O(log n) phép so sánh. Không có mâu thuẫn: giả định đầu vào đã sắp xếp cung cấp thêm cấu trúc mà bài toán chưa sắp xếp không có.

Nếu phải tính cả chi phí sắp xếp trước, tổng thời gian có thể là O(n log n) rồi mỗi truy vấn O(log n). Nếu có nhiều truy vấn, tiền xử lý có thể được khấu hao qua nhiều lần tìm kiếm. Cận dưới cần xác định rõ chi phí tiền xử lý có nằm trong phạm vi đo hay không.

## 7. So sánh trực tiếp hai loại cận

| Câu hỏi | Cận dưới cho thuật toán | Cận dưới cho bài toán |
|---|---|---|
| Đối tượng được cố định | Một thuật toán A | Bài toán P và mô hình M |
| Phạm vi | Hành vi của A trên đầu vào | Mọi thuật toán đúng trong M |
| Lập luận điển hình | Phân tích vòng lặp, đường đi xấu, số thao tác của A | Adversary, cây quyết định, thông tin đầu vào, quy dẫn |
| Kết luận | A không thể nhanh hơn cận đã chứng minh | Không thuật toán nào trong M có thể nhanh hơn cận |
| Ví dụ | Bubble Sort có worst-case Ω(n²) | Comparison sorting có worst-case Ω(n log n) |
| Mục đích | Hiểu giới hạn của cách cài đặt | Đánh giá độ khó và tính tối ưu của bài toán |

### 7.1. Quan hệ logic

Nếu đã chứng minh cận dưới bài toán P là Ω(f(n)) trong mô hình M, thì mọi thuật toán A giải P trong M cũng phải thỏa cận đó, vì A là một thành viên của tập thuật toán đang xét.

Nhưng chiều ngược lại không đúng: cận dưới Ω(g(n)) của một thuật toán A không suy ra mọi thuật toán khác cần Ω(g(n)).

Một thuật toán có thể kém hơn nhiều so với giới hạn tối ưu của bài toán.

### 7.2. Ví dụ Bubble Sort và sắp xếp bằng so sánh

- Bubble Sort: cận dưới xấu nhất Ω(n²), cận trên O(n²), nên thuật toán có worst-case Θ(n²).
- Bài toán sắp xếp bằng so sánh: cận dưới Ω(n log n).
- Merge Sort: cận trên O(n log n).
- Kết luận: Merge Sort đạt tối ưu tiệm cận trong mô hình comparison-based; Bubble Sort không đạt tối ưu cho đầu vào tổng quát.

Không có mâu thuẫn giữa hai cận vì chúng nói về hai đối tượng khác nhau.

## 8. Các kỹ thuật chứng minh cận dưới

Cận dưới cho một thuật toán cụ thể thường có thể suy ra từ vòng lặp hoặc cấu trúc dữ liệu của nó. Cận dưới cho bài toán cần chứng minh giới hạn áp dụng cho mọi thuật toán trong mô hình. Một số kỹ thuật phổ biến là:

### 8.1. Đối thủ (adversary argument)

Ta hình dung một đối thủ trả lời các truy vấn của thuật toán theo cách giữ lại nhiều khả năng đầu vào nhất, miễn vẫn nhất quán với một đầu vào hợp lệ.

Mục tiêu là chứng minh thuật toán buộc phải hỏi đủ nhiều câu hỏi trước khi có thể xác định đáp án.

Ví dụ tìm kiếm trong mảng chưa sắp xếp: đối thủ có thể trả lời “không phải x” cho mọi vị trí được kiểm tra. Nếu còn một vị trí chưa đọc, x vẫn có thể nằm ở đó. Thuật toán chưa thể kết luận x không xuất hiện.

Đối thủ không nhất thiết là một chương trình thật chạy đồng thời; đây là kỹ thuật lập luận về lượng thông tin thuật toán phải thu thập.

### 8.2. Cây quyết định và đếm số khả năng

Mỗi phép so sánh hoặc truy vấn tạo ra một nhánh. Nếu thuật toán phải phân biệt N trường hợp đầu vào khác nhau, cây quyết định cần ít nhất N lá.

Với cây nhị phân có chiều cao h:

\[
N\leq2^h
\]

nên:

\[
h\geq\log_2N
\]

Kỹ thuật này phù hợp với sắp xếp bằng so sánh, tìm thứ tự, xác định cấu hình hoặc các bài toán mà mỗi truy vấn có số kết quả giới hạn.

Nếu mỗi truy vấn có tối đa b kết quả, cây có tối đa \(b^h\) lá ở độ sâu h, từ đó:

\[
h\geq\log_bN
\]

### 8.3. Quy dẫn (reduction)

Muốn chứng minh bài toán P có cận dưới, ta có thể quy một bài toán Q đã biết khó về P.

Nếu có cách biến đổi đầu vào Q thành đầu vào P với chi phí thấp, rồi dùng thuật toán giải P để giải Q, thì một thuật toán quá nhanh cho P có thể tạo ra thuật toán quá nhanh cho Q.

Ví dụ dạng lập luận:

1. Giả sử P có thuật toán nhanh hơn cận đang muốn chứng minh.
2. Dùng phép biến đổi đầu vào để chuyển một thể hiện của Q thành thể hiện của P.
3. Chạy thuật toán P và chuyển kết quả về lời giải Q.
4. Tính tổng chi phí phép biến đổi và lời gọi P.
5. Nếu tổng chi phí mâu thuẫn với cận dưới đã biết của Q, giả định ban đầu sai.

Phải tính cả chi phí biến đổi. Một phép quy dẫn có chi phí lớn hơn cận cần chứng minh không tạo ra mâu thuẫn hữu ích.

### 8.4. Cận dưới theo kích thước đầu vào và đầu ra

Nếu thuật toán phải đọc n phần tử mà không có cách truy cập tóm tắt, việc tiếp nhận đầu vào đã cần Ω(n) thao tác đọc. Nếu phải xuất n phần tử tường minh, việc ghi đầu ra cũng cần Ω(n) thao tác ghi trong mô hình mỗi mục được xuất với chi phí hằng số.

Cận này thường đơn giản nhưng cần kiểm tra liệu bài toán có thực sự yêu cầu đọc hoặc xuất toàn bộ dữ liệu hay không. Nếu chỉ cần trả về một chỉ số hoặc một chứng nhận ngắn, cận đầu ra có thể thấp hơn.

### 8.5. Lập luận thông tin

Nếu đầu vào có N khả năng mà thuật toán phải phân biệt, nó cần thu thập đủ thông tin để xác định một trong N trường hợp. Một phép truy vấn với tối đa b kết quả chỉ cung cấp nhiều nhất \(\log_2 b\) bit thông tin trong trường hợp lý tưởng.

Do đó số truy vấn cần ít nhất cỡ:

\[
\Omega(\log_bN)
\]

Cây quyết định là cách hình thức hóa lập luận thông tin này.

## 9. Cận dưới phụ thuộc mô hình tính toán

Không có cận dưới thời gian có ý nghĩa nếu không nói mô hình cho phép thuật toán thực hiện thao tác gì và chi phí của thao tác đó ra sao.

### 9.1. Mô hình so sánh

Thuật toán chỉ được tìm hiểu thứ tự khóa bằng phép so sánh. Cận dưới sắp xếp Ω(n log n) áp dụng cho mô hình này.

### 9.2. Word-RAM

Máy word-RAM thao tác trên từ có w bit bằng các phép toán được giả định có chi phí O(1), chẳng hạn cộng, trừ, dịch bit hoặc truy cập mảng theo chỉ số, trong giới hạn từ máy.

Các thuật toán có thể khai thác biểu diễn số nguyên và phép toán bit. Vì vậy một cận dưới dựa trên số phép so sánh không nhất thiết áp dụng cho word-RAM.

### 9.3. Ví dụ: Counting Sort

Nếu n khóa là số nguyên trong miền nhỏ từ 0 đến k, Counting Sort có thể đếm tần suất từng giá trị rồi dựng đầu ra trong:

\[
O(n+k)
\]

Nếu k = O(n), thời gian là O(n), nhanh hơn cận Ω(n log n) của comparison sorting. Điều này không phá vỡ cận dưới vì Counting Sort không thuộc mô hình chỉ dùng so sánh; nó khai thác miền giá trị nguyên và truy cập mảng đếm.

Cận dưới đúng phải gắn với giả định đúng. Nếu bỏ giả định mô hình, hai kết quả tưởng như mâu thuẫn có thể thực ra nói về hai bài toán tính toán khác nhau.

### 9.4. Mô hình bit và kích thước mã hóa

Nếu số nguyên đầu vào có thể rất lớn, chi phí đọc hoặc thao tác trên một số không nhất thiết là O(1). Mô hình bit tính chi phí theo số bit của dữ liệu.

Ví dụ, cộng hai số có b bit cần ít nhất Ω(b) thời gian nếu phải đọc toàn bộ bit trong mô hình tuần tự thích hợp. Một phân tích chỉ dùng n phần tử mà bỏ qua độ dài bit có thể đánh giá thấp chi phí khi giá trị đầu vào lớn.

### 9.5. Mô hình I/O ngoài bộ nhớ

Khi dữ liệu lớn hơn RAM, chi phí chuyển block giữa bộ nhớ ngoài và RAM có thể chi phối. Một thuật toán có ít phép toán CPU vẫn có thể chậm nếu phải đọc/ghi nhiều block.

Cận dưới I/O thường đếm số lần chuyển block và phụ thuộc kích thước block, bộ nhớ trong và cách dữ liệu được lưu. Cận dưới thời gian RAM không tự động phản ánh cận dưới I/O.

## 10. Cận dưới cho thuật toán ngẫu nhiên

Với thuật toán ngẫu nhiên, chi phí còn phụ thuộc các bit ngẫu nhiên được sinh trong lúc chạy. Cần xác định rõ đang đo worst-case, kỳ vọng hay xác suất cao.

### 10.1. Worst-case theo đầu vào, kỳ vọng theo ngẫu nhiên

Với đầu vào cố định x và nguồn ngẫu nhiên R, đặt:

\[
T_A(x)=\mathbb E_R[cost(A,x;R)]
\]

Worst-case expected cost là:

\[
T_A^{\mathrm{exp-worst}}(n)
=\max_{x\in I_n}\mathbb E_R[cost(A,x;R)]
\]

Một cận dưới cho thuật toán ngẫu nhiên có thể nói rằng tồn tại đầu vào x khiến kỳ vọng theo bit ngẫu nhiên ít nhất Ω(f(n)), hoặc mọi đầu vào đều có kỳ vọng ít nhất c f(n), tùy phát biểu cụ thể.

### 10.2. Cận dưới trung bình theo phân bố đầu vào

Nếu đầu vào được lấy theo phân bố D, ta có thể xét:

\[
\mathbb E_{x\sim D,R}[cost(A,x;R)]
\]

Đây là chi phí trung bình theo cả đầu vào và lựa chọn ngẫu nhiên. Nó khác với worst-case expected cost.

Một cận dưới trung bình cần nêu phân bố D. Không thể dùng một phân bố thuận lợi để kết luận cho mọi phân bố đầu vào.

### 10.3. Nguyên lý Yao

Nguyên lý Yao là một công cụ quan trọng để chứng minh cận dưới cho thuật toán ngẫu nhiên. Ý tưởng là chọn một phân bố đầu vào khó D, rồi chứng minh mọi thuật toán xác định có chi phí kỳ vọng cao dưới D. Kết quả minimax cho phép suy ra cận dưới cho chi phí worst-case kỳ vọng của mọi thuật toán ngẫu nhiên tương ứng.

Khi dùng Yao, cần nêu rõ:

- Không gian đầu vào và phân bố D.
- Mô hình thuật toán xác định được xét.
- Đại lượng chi phí và cách lấy kỳ vọng.
- Cận dưới dưới phân bố D.
- Điều kiện áp dụng định lý minimax.

Không nên rút gọn thành câu “đầu vào ngẫu nhiên nên thuật toán ngẫu nhiên cũng khó”. Cần một chứng minh định lượng.

### 10.4. Cận dưới xác suất cao

Một cận dưới xác suất cao có thể phát biểu rằng với xác suất ít nhất \(1-\delta\), chi phí không nhỏ hơn một ngưỡng. Đây là phát biểu mạnh hơn hoặc khác với cận dưới kỳ vọng, tùy cấu trúc phân bố.

Phải phân biệt:

- Cận dưới worst-case: tồn tại đầu vào gây chi phí lớn.
- Cận dưới kỳ vọng: chi phí trung bình theo nguồn ngẫu nhiên lớn.
- Cận dưới với xác suất cao: phần lớn lần chạy có chi phí ít nhất một ngưỡng.

Ba dạng này không thể tự động suy ra lẫn nhau nếu thiếu giả định bổ sung.

## 11. Cận dưới của bài toán và thuật toán tối ưu

Cận dưới giúp đánh giá thuật toán tốt nhất có thể trong mô hình. Để chứng minh một thuật toán A tối ưu tiệm cận, ta thường cần hai phía:

1. **Cận trên:** chứng minh A giải bài toán với chi phí O(f(n)).
2. **Cận dưới:** chứng minh mọi thuật toán đúng trong mô hình cần Ω(f(n)).

Khi đó:

\[
T_A(n)=\Theta(f(n))
\]

và không thuật toán nào trong mô hình có thể cải thiện bậc tiệm cận.

### 11.1. Bảng các ví dụ

| Bài toán và mô hình | Cận dưới bài toán | Thuật toán đạt cận trên | Kết luận |
|---|---:|---|---|
| Sắp xếp bằng so sánh | \(\Omega(n\log n)\) | Merge Sort \(O(n\log n)\) | \(\Theta(n\log n)\) |
| Tìm cực đại bằng so sánh | \(\Omega(n)\) | Quét tuyến tính \(O(n)\) | \(\Theta(n)\) |
| Tìm khóa trong mảng chưa sắp xếp, không tiền xử lý | \(\Omega(n)\) worst-case | Linear Search \(O(n)\) | \(\Theta(n)\) |
| Đọc toàn bộ n phần tử tường minh | \(\Omega(n)\) thao tác đọc | Một lượt quét \(O(n)\) | \(\Theta(n)\) cho tác vụ đọc |

Bảng chỉ đúng dưới các mô hình và giả định đã ghi. Nếu có tiền xử lý, miền khóa hạn chế, truy vấn gần đúng hoặc cấu trúc đầu vào khác, cận có thể thay đổi.

### 11.2. Khi chưa có thuật toán đạt cận dưới

Nếu cận dưới là Ω(n log n) nhưng thuật toán tốt nhất hiện biết chạy O(n log² n), ta chưa biết tối ưu tiệm cận. Có thể còn khoảng cách giữa giới hạn lý thuyết và thuật toán hiện có.

Không nên gọi một thuật toán là tối ưu chỉ vì nó tốt nhất mà ta đang biết. Cần một cận dưới tương ứng để chứng minh không thể có thuật toán nhanh hơn trong mô hình.

### 11.3. Cận dưới không đồng nghĩa độ khó thực tế

Một bài toán có cận dưới Ω(n log n) vẫn có thể giải nhanh với n nhỏ, dữ liệu có cấu trúc hoặc phần cứng phù hợp. Cận tiệm cận mô tả xu hướng khi n tăng và trong mô hình đã chọn; nó không thay thế đo thực nghiệm hoặc phân tích hằng số.

## 12. Những lỗi thường gặp

**Dùng cận dưới của một thuật toán để kết luận về mọi thuật toán.** Cận dưới Bubble Sort Ω(n²) không chứng minh mọi thuật toán sắp xếp cần n².

**Không nêu mô hình tính toán.** Cận dưới comparison sorting không áp dụng nguyên trạng cho Counting Sort hoặc thuật toán khai thác phép toán số nguyên.

**Nhầm cận dưới với cận chặt.** Ω(f(n)) không có nghĩa Θ(f(n)); cần thêm cận trên O(f(n)).

**Chỉ đưa ví dụ đầu vào chậm mà không xác định lượng từ.** Với cận dưới xấu nhất của một thuật toán, cần chứng minh có đầu vào xấu cho mỗi kích thước đủ lớn. Với cận dưới bài toán, phải chứng minh giới hạn cho mọi thuật toán trong mô hình.

**Quên điều kiện đúng đắn.** Một thuật toán trả lời sai có thể rất nhanh; cận dưới bài toán chỉ xét thuật toán giải đúng yêu cầu.

**Bỏ qua tiền xử lý.** Nếu thuật toán được phép xây dựng chỉ mục trước truy vấn, phải tính chi phí xây dựng hoặc nêu rõ nó được tính ngoài phạm vi.

**Nhầm đầu vào ngẫu nhiên với thuật toán ngẫu nhiên.** Phân bố đầu vào và bit ngẫu nhiên của thuật toán là hai nguồn ngẫu nhiên khác nhau.

**Dùng cận dưới của mô hình RAM cho mô hình I/O.** Chi phí CPU và số block đọc/ghi là các đại lượng khác nhau.

**Dùng quy dẫn mà bỏ chi phí chuyển đổi.** Phép biến đổi đầu vào hoặc đầu ra phải được tính trong lập luận.

**Khẳng định không thuật toán nào nhanh hơn nhưng không giới hạn mô hình.** Cận dưới luôn dựa trên một mô hình, một bộ phép toán và các giả định.

**Dùng một cận dưới trung bình để kết luận worst-case.** Phải xác định phân bố đầu vào và cách lấy kỳ vọng.

**Cho rằng mọi cận dưới phải là Ω(n).** Một bài toán có thể chỉ cần Ω(1) truy vấn trong mô hình có cấu trúc, hoặc có cận dưới lớn hơn nhiều; cận phụ thuộc bản chất bài toán và mô hình.

## 13. Quy trình chứng minh và sử dụng cận dưới

Khi cần đánh giá giới hạn của một thuật toán hoặc bài toán, hãy thực hiện:

1. **Xác định đối tượng:** một thuật toán cụ thể hay toàn bộ bài toán?
2. **Nêu bài toán và tiêu chí đúng:** kết quả chính xác, gần đúng, quyết định hay tối ưu?
3. **Chọn mô hình:** comparison, word-RAM, bit model, query, I/O hay mô hình khác.
4. **Chọn đại lượng chi phí:** thời gian, phép so sánh, bộ nhớ, truy vấn hoặc I/O.
5. **Nêu kiểu phân tích:** worst-case, best-case, average-case, expected hay high-probability.
6. **Nếu là cận thuật toán:** phân tích cấu trúc và tìm họ đầu vào buộc thuật toán trả chi phí.
7. **Nếu là cận bài toán:** dùng đối thủ, cây quyết định, thông tin, quy dẫn hoặc cận kích thước đầu vào.
8. **Kiểm tra lượng từ:** cận áp dụng cho một A hay mọi A trong mô hình?
9. **Kiểm tra hằng số và n₀:** bảo đảm phát biểu Ω đúng theo định nghĩa.
10. **So sánh với cận trên:** tìm thuật toán đạt O(f(n)) nếu muốn kết luận tối ưu.
11. **Kiểm tra giả định phụ:** miền khóa, tiền xử lý, tính ngẫu nhiên và định dạng đầu vào.
12. **Viết kết luận có phạm vi:** không mở rộng kết quả vượt mô hình đã chứng minh.

### 13.1. Mẫu câu cho hai loại cận

**Cận dưới cho thuật toán:**

“Với thuật toán A và cách đo chi phí C, tồn tại đầu vào kích thước n khiến A thực hiện ít nhất c f(n) thao tác khi n đủ lớn. Vì vậy độ phức tạp worst-case của A là Ω(f(n)).”

**Cận dưới cho bài toán:**

“Trong mô hình M, mọi thuật toán đúng giải P đều cần ít nhất c f(n) thao tác ở trường hợp xấu nhất khi n đủ lớn. Vì vậy cận dưới của bài toán P trong M là Ω(f(n)).”

Hai mẫu câu khác nhau ở phạm vi lượng từ. Đó là khác biệt cốt lõi cần giữ khi viết lời giải.

## 14. Bài tập tự kiểm tra

**Bài 1.** Phân biệt cận dưới của một thuật toán và cận dưới của một bài toán.

**Bài 2.** Bubble Sort có worst-case Ω(n²). Vì sao không thể kết luận mọi thuật toán sắp xếp đều cần Ω(n²)?

**Bài 3.** Phát biểu cận dưới sắp xếp bằng so sánh và nêu mô hình áp dụng.

**Bài 4.** Vì sao cây quyết định sắp xếp cần ít nhất n! lá với n khóa phân biệt?

**Bài 5.** Một cây nhị phân có chiều cao h có nhiều nhất bao nhiêu lá? Từ đó suy ra cận chiều cao cho cây quyết định sắp xếp.

**Bài 6.** Chứng minh mọi thuật toán tìm phần tử lớn nhất bằng so sánh cần ít nhất n−1 phép so sánh.

**Bài 7.** Vì sao tìm kiếm trong mảng chưa sắp xếp cần Ω(n) phép kiểm tra trong worst-case nếu không có tiền xử lý?

**Bài 8.** Counting Sort có thời gian O(n+k). Vì sao kết quả này không mâu thuẫn với Ω(n log n) của comparison sorting?

**Bài 9.** Nêu vai trò của mô hình tính toán khi phát biểu cận dưới.

**Bài 10.** Một bài toán có cận dưới Ω(n log n), thuật toán A có cận trên O(n log n). Ta kết luận được điều gì?

**Bài 11.** Phân biệt cận dưới worst-case và cận dưới kỳ vọng của thuật toán ngẫu nhiên.

**Bài 12.** Khi dùng quy dẫn để chứng minh cận dưới, vì sao phải tính chi phí biến đổi đầu vào?

### Gợi ý đáp án

1. Cận thuật toán áp dụng cho một A cụ thể; cận bài toán áp dụng cho mọi thuật toán đúng trong một mô hình đã nêu.
2. Vì cận của Bubble Sort chỉ mô tả chính thuật toán đó. Merge Sort giải bài toán sắp xếp bằng so sánh trong O(n log n).
3. Mọi thuật toán comparison-based cần Ω(n log n) phép so sánh trong worst-case trên n khóa phân biệt.
4. Mỗi hoán vị đầu vào phải được phân biệt để xuất đúng thứ tự; một lá không thể đại diện cho hai hoán vị khác nhau.
5. Tối đa \(2^h\) lá. Vì cần n! lá, \(h\geq\log_2(n!)=\Omega(n\log n)\).
6. Mỗi phép so sánh loại được nhiều nhất một ứng viên cực đại. Cần loại n−1 phần tử, nên cần ít nhất n−1 phép so sánh.
7. Nếu bỏ qua một vị trí chưa đọc, phần tử tại đó vẫn có thể là khóa cần tìm; thuật toán không thể kết luận chính xác trong trường hợp vắng mặt.
8. Counting Sort khai thác miền giá trị nguyên và mảng đếm, không chỉ dùng so sánh. Hai cận thuộc hai mô hình khác nhau.
9. Mô hình xác định thao tác được phép và chi phí của chúng; cận dưới chỉ áp dụng trong phạm vi đó.
10. Độ phức tạp tối ưu tiệm cận trong mô hình là Θ(n log n), nếu cận dưới áp dụng đúng cùng bài toán và cùng đại lượng chi phí.
11. Worst-case xét đầu vào hoặc đường chạy bất lợi; cận kỳ vọng lấy trung bình theo bit ngẫu nhiên hoặc phân bố đầu vào được nêu rõ.
12. Vì nếu phép biến đổi quá đắt, thuật toán nhanh cho bài toán đích có thể không tạo ra thuật toán nhanh cho bài toán nguồn; mâu thuẫn sẽ không còn.

## Kết luận

Cận dưới cho một thuật toán và cận dưới cho mọi thuật toán trả lời hai câu hỏi khác nhau. Cận của thuật toán mô tả giới hạn của một cách giải cụ thể; cận của bài toán chứng minh rằng không thuật toán đúng nào trong mô hình đã chọn có thể làm tốt hơn.

Bubble Sort có worst-case Θ(n²), nhưng sắp xếp bằng so sánh chỉ có cận dưới Ω(n log n) và Merge Sort đạt O(n log n), nên bài toán có độ phức tạp tối ưu Θ(n log n) trong mô hình đó. Để chứng minh một cận dưới phổ quát, cần nêu mô hình, đại lượng chi phí, kiểu phân tích và lượng từ áp dụng cho mọi thuật toán. Chỉ khi ghép cận dưới của bài toán với cận trên của một thuật toán đạt được nó, ta mới có cơ sở kết luận thuật toán tối ưu tiệm cận.
