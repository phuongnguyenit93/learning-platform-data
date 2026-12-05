# Lỗi kết luận bậc hai chỉ vì nhìn thấy hai vòng lặp lồng nhau

Khi đọc một đoạn chương trình có hai vòng lặp lồng nhau, nhiều người lập tức kết luận thời gian chạy là \(O(n^2)\). Kết luận đó chỉ đúng khi số lượt của hai vòng lặp thực sự tạo ra tích có bậc \(n^2\), và chi phí mỗi lần thực hiện thân vòng lặp được kiểm soát phù hợp. Số tầng lặp trong mã nguồn không tự quyết định số phép toán.

Một vòng lặp trong có thể chạy một số lượt cố định, chạy \(\log n\) lượt, chạy \(i\) lượt tùy chỉ số ngoài, hoặc chỉ chạy tổng cộng \(n\) lượt trong toàn bộ chương trình vì biến điều khiển không được đặt lại. Ngược lại, một vòng lặp trong có thể chạy đến \(n^2\) lượt ở mỗi lượt ngoài, khiến hai tầng lặp tạo ra tổng chi phí \(O(n^3)\). Nếu thân vòng lặp gọi một thủ tục tốn \(O(n)\), chi phí còn tăng thêm dù số lượt không đổi.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta đánh giá thời gian, bộ nhớ và các tài nguyên theo quy mô đầu vào bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, xác suất và phân tích khấu hao. Bài học này thuộc chương **Vòng lặp** và tập trung vào lỗi suy luận bậc hai chỉ từ hình thức lồng nhau. Ta sẽ xây dựng cách đếm dựa trên số lượt thực tế, cận của từng vòng và chi phí của thân.

Sau bài học, bạn có thể:

- Giải thích vì sao hai vòng lặp lồng nhau không mặc nhiên có độ phức tạp \(\Theta(n^2)\).
- Xác định số lượt vòng trong tại từng lượt của vòng ngoài.
- Phân biệt tích số lượt với tổng số lượt khi các vòng dùng chung biến điều khiển.
- Phân tích các trường hợp có độ phức tạp \(\Theta(n)\), \(\Theta(n\log n)\), \(\Theta(n^2)\) và \(\Theta(n^3)\).
- Đưa ra cận trên, cận dưới và cận chặt từ tổng chi phí.
- Tính đến điều kiện dừng sớm, bước nhảy và chi phí không hằng số của thân vòng lặp.
- Trình bày một chứng minh độ phức tạp có căn cứ thay vì suy đoán theo số tầng cú pháp.

## 1. Số tầng lặp không phải là số mũ của n

Xét đoạn giả mã:

    for i = 1 to n:
        for j = 1 to n:
            work()

Vòng ngoài có \(n\) lượt. Với mỗi lượt ngoài, vòng trong được khởi tạo và chạy \(n\) lượt. Nếu work có chi phí \(\Theta(1)\), tổng số lần gọi work là:

\[
T(n)=\sum_{i=1}^{n}n=n\cdot n=n^2
\]

Trong trường hợp này, kết luận \(\Theta(n^2)\) là đúng vì hai điều kiện đều được đáp ứng:

1. Vòng ngoài thực hiện \(\Theta(n)\) lượt.
2. Trong mỗi lượt ngoài, vòng trong thực hiện \(\Theta(n)\) lượt.

Tuy nhiên, nếu một trong hai điều kiện thay đổi, kết quả cũng thay đổi. Vòng trong có thể chỉ chạy một lần, chạy \(\log n\) lần, chạy theo chỉ số \(i\), hoặc không được chạy lại từ đầu ở mỗi lượt ngoài.

### 1.1. Khi nào phép nhân là hợp lệ?

Nếu vòng ngoài có \(A(n)\) lượt và trong mỗi lượt ngoài, vòng trong có đúng \(B(n)\) lượt, đồng thời mỗi lượt vòng trong có chi phí hằng số, thì số lượt thân vòng lặp là:

\[
T(n)=A(n)B(n)
\]

Nếu chỉ biết vòng ngoài có nhiều nhất \(A(n)\) lượt và mỗi lần vòng trong có nhiều nhất \(B(n)\) lượt, ta chỉ suy ra cận trên:

\[
T(n)=O(A(n)B(n))
\]

Để kết luận \(\Theta(A(n)B(n))\), cần có thêm cận dưới tương ứng: vòng ngoài phải thực hiện đủ nhiều lượt và vòng trong phải thực hiện đủ nhiều lượt trên đủ nhiều lượt ngoài.

Ví dụ, nếu vòng ngoài chạy \(n\) lần nhưng vòng trong chỉ chạy một lần, số lượt là \(\Theta(n)\), không phải \(\Theta(n^2)\). Nếu vòng trong chạy tối đa \(n\) lần nhưng thực tế luôn thoát ngay ở lượt đầu, cận \(O(n^2)\) có thể đúng nhưng không chặt.

### 1.2. Hai vòng lặp có thể có kích thước khác nhau

Không phải mọi bài toán đều có một tham số \(n\) duy nhất. Nếu vòng ngoài chạy \(n\) lần và vòng trong chạy \(m\) lần ở mỗi lượt, số thao tác là:

\[
T(n,m)=\Theta(nm)
\]

Chỉ khi \(m\) có cùng bậc với \(n\) mới có thể viết thành \(\Theta(n^2)\). Nếu \(m\) là hằng số, kết quả là \(\Theta(n)\). Nếu \(m=\log n\), kết quả là \(\Theta(n\log n)\).

Khi đầu vào có nhiều kích thước độc lập, hãy giữ chúng trong biểu thức cho đến khi có quan hệ cụ thể giữa chúng. Việc tự thay \(m=n\) có thể làm sai mô hình bài toán.

## 2. Công thức tổng quát: cộng số lượt theo từng lượt ngoài

Xét cấu trúc:

    for i = 1 to n:
        for j = L(i) to U(i):
            work(i, j)

Giả sử các cận là số nguyên và bước nhảy bằng 1. Với mỗi giá trị \(i\), số lượt vòng trong là:

\[
K_i=\max(0,U(i)-L(i)+1)
\]

Nếu work có chi phí hằng số, số lượt thân vòng lặp là:

\[
T(n)=\sum_{i=1}^{n}K_i
\]

Nếu tính cả khởi tạo, kiểm tra và cập nhật vòng lặp, ta có thể dùng cận:

\[
T(n)=\Theta\left(
n+\sum_{i=1}^{n}(K_i+1)
\right)
\]

Trong các ví dụ thông thường, phần điều khiển thường bị hấp thụ bởi tổng số lượt thân hoặc bởi \(n\). Công thức cho thấy điểm quan trọng: số lượt vòng trong có thể là một hàm của \(i\), không nhất thiết bằng một giá trị cố định.

Nếu chi phí của thân tại cặp \((i,j)\) là \(c(i,j)\), tổng chi phí cần xét là:

\[
T(n)=\Theta\left(
n+\sum_{i=1}^{n}(K_i+1)
+\sum_{i=1}^{n}\sum_{j=L(i)}^{U(i)}c(i,j)
\right)
\]

Ở đây \(c(i,j)\) là chi phí bổ sung của công việc trong thân; phần \(K_i+1\) tính các thao tác điều khiển và kiểm tra. Nếu định nghĩa \(c(i,j)\) đã bao gồm cả chi phí điều khiển của một lượt, có thể gộp các thành phần tương ứng để tránh đếm hai lần.

### 2.1. Câu hỏi cần đặt ra

Thay vì đếm số cặp vòng lặp, hãy trả lời lần lượt:

- Vòng ngoài chạy bao nhiêu lượt?
- Tại lượt ngoài thứ \(i\), vòng trong bắt đầu và kết thúc ở đâu?
- Vòng trong có được khởi tạo lại ở mỗi lượt ngoài không?
- Có lệnh break, return hoặc điều kiện dữ liệu làm vòng trong dừng sớm không?
- Mỗi lượt thân thực hiện bao nhiêu thao tác?
- Cần phân tích trường hợp xấu nhất, trung bình hay kỳ vọng?

Khi trả lời được các câu hỏi này, ta mới có cơ sở để lập tổng và rút ra độ phức tạp.

## 3. Ví dụ 1: Hai vòng lặp nhưng thời gian tuyến tính

Xét:

    for i = 1 to n:
        for j = 1 to 3:
            work(i, j)

Vòng ngoài chạy \(n\) lượt. Vòng trong luôn chạy đúng 3 lượt, không phụ thuộc \(n\). Tổng số lần gọi work:

\[
T(n)=\sum_{i=1}^{n}3=3n
\]

Vì vậy:

\[
T(n)=\Theta(n)
\]

Đây vẫn là hai vòng lặp lồng nhau về mặt cú pháp. Nhưng độ phức tạp là tuyến tính vì số lượt vòng trong là hằng số.

### 3.1. Vòng trong chạy theo một hằng số khác

Nếu vòng trong chạy từ 0 đến 99, số lượt vẫn là 100. Nếu chạy từ 1 đến một hằng số \(c\), số lượt là \(c\). Với \(c\) không phụ thuộc \(n\), ta có:

\[
T(n)=cn=\Theta(n)
\]

Không nên xem một vòng lặp là tăng theo \(n\) chỉ vì nó nằm bên trong một vòng lặp khác. Hãy đọc cận thực tế của nó.

## 4. Ví dụ 2: Vòng trong chạy logarit

Xét:

    for i = 1 to n:
        j = 1
        while j < n:
            work(i, j)
            j = 2 * j

Ở mỗi lượt ngoài, \(j\) bắt đầu lại từ 1 và tăng gấp đôi. Sau \(k\) lượt, \(j=2^k\). Điều kiện dừng xảy ra khi:

\[
2^k\geq n
\]

Do đó số lượt vòng trong là \(\lceil\log_2 n\rceil\), với \(n>1\). Tổng số lần gọi work:

\[
T(n)=n\lceil\log_2 n\rceil
\]

Suy ra:

\[
T(n)=\Theta(n\log n)
\]

Có hai vòng lặp lồng nhau nhưng kết quả không phải \(\Theta(n^2)\). Vòng trong chỉ chạy theo logarit của kích thước đầu vào.

### 4.1. Vòng trong chia đôi thay vì nhân đôi

Một dạng tương tự:

    for i = 1 to n:
        j = n
        while j > 1:
            work(i, j)
            j = floor(j / 2)

Mỗi lượt ngoài, \(j\) bắt đầu ở \(n\) và giảm một nửa. Số lượt vòng trong là \(\Theta(\log n)\), nên tổng là:

\[
T(n)=\Theta(n\log n)
\]

Điều quan trọng là biến \(j\) được đặt lại về \(n\) mỗi khi vòng ngoài bắt đầu lượt mới. Vì thế, chi phí \(\Theta(\log n)\) được trả ở mỗi trong \(n\) lượt ngoài.

## 5. Ví dụ 3: Vòng trong phụ thuộc chỉ số ngoài

Xét vòng lặp tam giác:

    for i = 1 to n:
        for j = 1 to i:
            work(i, j)

Ở lượt ngoài \(i\), vòng trong chạy \(i\) lần. Tổng:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2)
\]

Ví dụ này có kết quả bậc hai, nhưng lý do là tổng các cận phụ thuộc \(i\), không phải đơn thuần vì mã có hai dòng lặp lồng nhau.

Một biến thể:

    for i = 1 to n:
        for j = i to n:
            work(i, j)

Số lượt tại \(i\) là \(n-i+1\). Tổng:

\[
T(n)=\sum_{i=1}^{n}(n-i+1)
=\frac{n(n+1)}2
=\Theta(n^2)
\]

Cả hai đều có bậc hai nhưng phân bố số lượt theo từng lượt ngoài ngược nhau: một dạng tăng dần, dạng còn lại giảm dần.

### 5.1. Cận vòng trong tăng theo bình phương

Xét:

    for i = 1 to n:
        for j = 1 to i * i:
            work()

Ở lượt ngoài \(i\), vòng trong chạy \(i^2\) lần. Do đó:

\[
T(n)=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6
=\Theta(n^3)
\]

Ở đây chỉ có hai tầng lặp, nhưng số lượt thân có bậc ba. Vì cận vòng trong ở lượt ngoài \(i\) là \(i^2\), tổng qua \(n\) lượt ngoài có bậc \(n^3\).

Điều này cho thấy số tầng lặp không xác định số mũ. Cần phân tích cận của từng vòng.

## 6. Ví dụ 4: Vòng trong có cận n/i

Xét:

    for i = 1 to n:
        for j = 1 to floor(n / i):
            work(i, j)

Tại lượt ngoài \(i\), vòng trong chạy \(\lfloor n/i\rfloor\) lần. Tổng:

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
\]

Tổng này có cùng bậc với \(n\) nhân số điều hòa:

\[
T(n)=\Theta(nH_n)=\Theta(n\log n)
\]

Vì vậy, hai vòng lặp tạo ra thời gian \(\Theta(n\log n)\), không phải \(\Theta(n^2)\).

Nếu chỉ lấy cận lớn nhất của vòng trong là \(n\), rồi nhân với \(n\) lượt ngoài, ta nhận được \(O(n^2)\). Cận đó đúng nhưng quá lỏng. Muốn có cận chặt, cần cộng theo từng giá trị \(i\).

## 7. Ví dụ 5: Vòng trong không được đặt lại

Một lỗi đếm thường gặp là mặc định vòng trong chạy lại toàn bộ từ đầu ở mỗi lượt ngoài. Điều đó không đúng nếu biến điều khiển của vòng trong nằm ngoài và được giữ nguyên.

Xét:

    j = 0
    for i = 1 to n:
        while j < n:
            work(i, j)
            j = j + 1

Vòng ngoài chạy \(n\) lượt. Nhưng \(j\) chỉ được khởi tạo một lần trước vòng ngoài. Trong lượt ngoài đầu tiên, vòng while chạy \(n\) lần và đưa \(j\) đến \(n\). Ở các lượt ngoài còn lại, điều kiện \(j<n\) sai ngay từ đầu.

Tổng số lần gọi work là \(n\), không phải \(n\cdot n\). Các kiểm tra điều kiện của vòng while vẫn chỉ tạo thêm một số thao tác tuyến tính theo \(n\). Vì vậy:

\[
T(n)=\Theta(n)
\]

### 7.1. So sánh với phiên bản đặt lại biến

Nếu chuyển lệnh khởi tạo \(j=0\) vào bên trong vòng ngoài:

    for i = 1 to n:
        j = 0
        while j < n:
            work(i, j)
            j = j + 1

thì vòng while chạy \(n\) lần ở mỗi lượt ngoài. Tổng:

\[
T(n)=n\cdot n=\Theta(n^2)
\]

Hai đoạn mã chỉ khác vị trí khởi tạo biến, nhưng số lần thực hiện thân khác nhau một bậc. Vì vậy, khi đếm vòng lặp lồng nhau, hãy kiểm tra vòng trong có được khởi tạo lại hay không.

## 8. Vòng lặp có điều kiện dừng sớm

Một vòng lặp có thể có cận tối đa \(n\) nhưng thường kết thúc sớm do break, return hoặc điều kiện tìm thấy kết quả.

Ví dụ:

    for i = 1 to n:
        for j = 1 to n:
            if A[i, j] == target:
                break

Trong mỗi lượt ngoài, vòng trong thực hiện từ 1 đến tối đa \(n\) lần. Nếu không tìm thấy target ở hàng nào, tổng số lần kiểm tra là \(n^2\). Đây là trường hợp xấu nhất.

Nếu target nằm ở vị trí đầu tiên của mỗi hàng, vòng trong chỉ thực hiện một lần mỗi lượt ngoài, tổng là \(\Theta(n)\). Nếu vị trí xuất hiện phân bố ngẫu nhiên, có thể cần phân tích kỳ vọng theo phân phối đó.

Do vậy, cần xác định loại phân tích:

- **Trường hợp xấu nhất:** tìm đầu vào và đường thực thi làm số lượt lớn nhất.
- **Trường hợp tốt nhất:** tìm đầu vào và đường thực thi làm số lượt nhỏ nhất.
- **Trung bình:** lấy trung bình theo một phân phối đầu vào được nêu rõ.
- **Kỳ vọng của thuật toán ngẫu nhiên:** cố định đầu vào rồi lấy trung bình theo lựa chọn ngẫu nhiên nội tại.

Không được dùng số lượt của trường hợp tốt nhất để kết luận cận xấu nhất.

### 8.1. Break chỉ thoát vòng trong

Trong cấu trúc trên, break thoát vòng trong nhưng vòng ngoài vẫn tiếp tục. Vì vậy, ngay cả khi mỗi lượt ngoài chỉ chạy một lần vòng trong, tổng vẫn có \(n\) lượt ngoài.

Nếu dùng return để thoát khỏi toàn bộ hàm, đường thực thi có thể dừng cả hai vòng. Phải đọc đúng phạm vi tác động của lệnh điều khiển.

## 9. Hai vòng lặp không bảo đảm bậc hai nếu thân có chi phí khác nhau

Giả sử hai vòng lặp đều chạy \(n\) lượt:

    for i = 1 to n:
        for j = 1 to n:
            process(i, j)

Nếu process có chi phí \(\Theta(1)\), tổng thời gian là \(\Theta(n^2)\).

Nếu process có chi phí \(\Theta(\log n)\), tổng thời gian là:

\[
T(n)=\Theta(n^2\log n)
\]

Nếu process có chi phí \(\Theta(n)\), tổng thời gian là:

\[
T(n)=\Theta(n^3)
\]

Số lần gọi process vẫn là \(n^2\), nhưng tổng chi phí thay đổi theo công việc trong mỗi lần gọi.

### 9.1. Gọi một thuật toán khác trong thân

Xét:

    for i = 1 to n:
        for j = 1 to n:
            binary_search(A, target)

Nếu mảng đã sắp xếp và mỗi lần tìm kiếm nhị phân có chi phí \(\Theta(\log n)\), tổng thời gian là:

\[
T(n)=\Theta(n^2\log n)
\]

Không thể dừng phân tích ở việc đếm \(n^2\) lần gọi. Cần nhân hoặc cộng chi phí của lời gọi được thực hiện trong thân.

Nếu lời gọi thay đổi kích thước dữ liệu theo \(i,j\), chi phí có thể khác nhau ở mỗi lần. Khi ấy cần dùng tổng chi phí:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{n}c(i,j)
\]

với \(c(i,j)\) là chi phí của lần gọi tại cặp chỉ số đó.

## 10. Bảng so sánh các trường hợp thường gặp

Giả sử vòng ngoài chạy từ 1 đến \(n\), thân có chi phí hằng số và biến vòng trong được đặt lại đúng như thể hiện:

| Dạng vòng trong | Số lượt mỗi lần ngoài | Tổng số lượt | Độ phức tạp |
|---|---:|---:|---|
| \(j=1,\ldots,3\) | 3 | \(3n\) | \(\Theta(n)\) |
| \(j=1,\ldots,\log n\) | \(\Theta(\log n)\) | \(\Theta(n\log n)\) | \(\Theta(n\log n)\) |
| \(j=1,\ldots,i\) | \(i\) | \(n(n+1)/2\) | \(\Theta(n^2)\) |
| \(j=1,\ldots,n\) | \(n\) | \(n^2\) | \(\Theta(n^2)\) |
| \(j=1,\ldots,i^2\) | \(i^2\) | \(\sum i^2\) | \(\Theta(n^3)\) |
| \(j=1,\ldots,\lfloor n/i\rfloor\) | \(\lfloor n/i\rfloor\) | \(\Theta(n\log n)\) | \(\Theta(n\log n)\) |
| Một biến \(j\) dùng chung, không đặt lại | Tổng cộng tối đa \(n\) lượt | \(\Theta(n)\) | \(\Theta(n)\) |

Bảng chỉ áp dụng với giả định cận và chi phí đã nêu. Nếu thân không có chi phí hằng số hoặc có dừng sớm, cần điều chỉnh tổng.

## 11. Cận trên và cận chặt là hai kết luận khác nhau

Giả sử vòng ngoài chạy không quá \(n\) lần và vòng trong chạy không quá \(n\) lần ở mỗi lượt ngoài. Với thân chi phí hằng số, ta có thể kết luận:

\[
T(n)=O(n^2)
\]

Nhưng không thể tự động kết luận:

\[
T(n)=\Theta(n^2)
\]

Để có \(\Theta(n^2)\), cần chứng minh có ít nhất một hằng số nhân với \(n^2\) lượt thực hiện khi \(n\) đủ lớn. Chẳng hạn, nếu mỗi lượt ngoài có ít nhất \(n/2\) lượt trong ở ít nhất \(n/2\) lượt ngoài, thì tổng có cận dưới \(\Omega(n^2)\).

Ngược lại, nếu vòng trong chỉ chạy tối đa một số hằng số lượt, tổng chỉ có bậc tuyến tính dù cận trên thô \(O(n^2)\) vẫn đúng.

### 11.1. Ví dụ cận trên đúng nhưng không chặt

Xét:

    for i = 1 to n:
        for j = 1 to floor(log2(n)):
            work()

Vì \(\log n\leq n\) với \(n\) đủ lớn, có thể nói \(T(n)=O(n^2)\). Nhưng đếm chính xác hơn:

\[
T(n)=n\lfloor\log_2 n\rfloor
=\Theta(n\log n)
\]

Cận \(O(n^2)\) không sai, nhưng không mô tả đúng tốc độ tăng trưởng chặt của thuật toán.

### 11.2. Ví dụ cần cận dưới

Với vòng lặp tam giác \(j=1,\ldots,i\), cận trên:

\[
T(n)\leq n\cdot n=n^2
\]

Cận dưới có thể lấy nửa cuối lượt ngoài. Với \(i\geq n/2\), vòng trong chạy ít nhất \(n/2\) lượt; có khoảng \(n/2\) lượt ngoài như vậy. Do đó:

\[
T(n)\geq \frac n2\cdot\frac n2
=\frac{n^2}{4}
\]

Vì có cả cận trên \(O(n^2)\) và cận dưới \(\Omega(n^2)\), ta kết luận \(\Theta(n^2)\).

## 12. Phân tích vòng lặp while và vòng lặp lồng hỗn hợp

Không phải vòng lặp nào cũng có cận dạng for rõ ràng. Với while, cần phân tích số lần cập nhật trạng thái cho đến khi điều kiện sai.

### 12.1. Vòng trong nhân đôi

    for i = 1 to n:
        j = 1
        while j <= n:
            work()
            j = 2 * j

Mỗi lần ngoài có \(\lfloor\log_2 n\rfloor+1\) lượt trong. Tổng là \(\Theta(n\log n)\).

### 12.2. Vòng trong tăng cộng nhưng cận là căn bậc hai

    for i = 1 to n:
        j = 0
        while j * j < n:
            work()
            j = j + 1

Vòng while chạy khoảng \(\sqrt n\) lượt ở mỗi lần ngoài. Tổng:

\[
T(n)=\Theta(n\sqrt n)
\]

Hai tầng lặp không tạo ra \(n^2\) vì vòng trong chỉ chạy \(\Theta(\sqrt n)\) lượt.

### 12.3. Vòng trong giảm theo số còn lại

    for i = 1 to n:
        j = n
        while j > 0:
            work()
            j = j - i

Với một \(i\) cố định, vòng trong chạy khoảng \(\lceil n/i\rceil\) lượt. Tổng:

\[
T(n)=\sum_{i=1}^{n}\left\lceil\frac ni\right\rceil
=\Theta(n\log n)
\]

Cần tính số lượt thực tế theo bước nhảy \(i\), không thể xem vòng while luôn chạy \(n\) lần.

## 13. Cách đọc mã để tránh suy luận sai

Khi đọc một đoạn mã có hai vòng lặp lồng nhau, hãy chú ý những chi tiết sau:

**Vị trí khởi tạo biến trong.** Nếu biến được đặt lại ở đầu mỗi lượt ngoài, vòng trong có thể chạy lại từ đầu. Nếu biến được khởi tạo bên ngoài, tổng số lượt có thể chỉ bị giới hạn một lần.

**Cận trên và cận dưới.** Cận có thể là \(n\), \(i\), \(n-i\), \(n/i\), \(\log n\), \(i^2\) hoặc một biểu thức theo dữ liệu.

**Bước nhảy.** Tăng 1, tăng gấp đôi, giảm một nửa hoặc tăng theo \(i\) tạo ra số lượt rất khác nhau.

**Điều kiện dừng sớm.** break, return và điều kiện phụ thuộc dữ liệu có thể làm số lượt thực tế nhỏ hơn cận tối đa.

**Phạm vi của lệnh điều khiển.** break thường chỉ thoát vòng gần nhất; return có thể kết thúc cả hàm. continue bỏ phần còn lại của lượt hiện tại nhưng vẫn quay lại kiểm tra vòng lặp.

**Chi phí thân.** Một lần gọi hàm, tìm kiếm hoặc thao tác trên cấu trúc dữ liệu có thể không phải \(O(1)\).

**Loại bảo đảm.** Cần biết đang đếm trường hợp xấu nhất, tốt nhất, trung bình hay kỳ vọng. Một đường chạy nhanh không chứng minh trường hợp xấu nhất cũng nhanh.

## 14. Quy trình phân tích có thể áp dụng cho mọi đoạn mã

Có thể dùng quy trình sau khi cần xác định độ phức tạp của hai vòng lặp lồng nhau:

1. **Xác định biến kích thước đầu vào.** Ghi rõ \(n\) là số phần tử, số đỉnh, độ dài chuỗi hay một đại lượng khác.
2. **Đếm lượt vòng ngoài.** Tìm số lượt chính xác hoặc cận theo \(n\).
3. **Theo dõi biến vòng trong.** Kiểm tra biến được khởi tạo ở đâu, có đặt lại không và được cập nhật thế nào.
4. **Tính số lượt vòng trong cho từng lượt ngoài.** Viết \(K_i\), không mặc định \(K_i=n\).
5. **Lập tổng.** Nếu thân có chi phí hằng số, dùng \(\sum_i K_i\). Nếu không, dùng tổng chi phí theo từng lần thực hiện.
6. **Xử lý nhánh và dừng sớm.** Chọn đường thực thi phù hợp với loại phân tích cần làm.
7. **Tìm cận trên.** Dùng bất đẳng thức hoặc tổng đã biết để chặn số thao tác.
8. **Tìm cận dưới nếu cần \(\Theta\).** Chứng minh một tập đủ lớn các lượt thực sự xảy ra.
9. **Kiểm tra chi phí điều khiển và trường hợp biên.** Tính lần kiểm tra điều kiện, vòng rỗng, bước nhảy và kích thước nhỏ.
10. **Viết kết luận đúng mức.** Nếu chỉ có cận trên, ghi O; chỉ ghi \(\Theta\) khi có cả cận trên và cận dưới cùng bậc.

Quy trình này thay thế cách đếm bằng số tầng cú pháp bằng một phép phân tích có thể kiểm tra từng bước.

## 15. Bài tập tự kiểm tra

### Bài 1: Vòng trong hằng số

Xét:

    for i = 1 to n:
        for j = 1 to 5:
            work()

Hãy xác định số lần gọi work và độ phức tạp.

**Đáp án tham khảo:**

\[
T(n)=5n=\Theta(n)
\]

### Bài 2: Vòng trong logarit

Xét:

    for i = 1 to n:
        j = 1
        while j < n:
            work()
            j = 2 * j

Hãy xác định tổng số lượt.

**Đáp án tham khảo:** Mỗi lượt ngoài, j nhân đôi cho đến khi đạt ít nhất n, nên vòng trong có \(\Theta(\log n)\) lượt. Tổng là \(\Theta(n\log n)\).

### Bài 3: Vòng trong tam giác

Xét:

    for i = 1 to n:
        for j = 1 to i:
            work()

Hãy lập tổng và chứng minh cận chặt.

**Đáp án tham khảo:**

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}2
=\Theta(n^2)
\]

### Bài 4: Vòng trong có cận bình phương

Xét:

    for i = 1 to n:
        for j = 1 to i * i:
            work()

Vì sao kết quả là bậc ba dù chỉ có hai vòng lặp?

**Đáp án tham khảo:** Vòng trong chạy \(i^2\) lần tại lượt ngoài i. Tổng là \(\sum_{i=1}^{n}i^2=\Theta(n^3)\).

### Bài 5: Biến điều khiển dùng chung

Xét:

    j = 0
    for i = 1 to n:
        while j < n:
            work()
            j = j + 1

Vòng trong có được thực hiện n lần ở mỗi lượt ngoài không?

**Đáp án tham khảo:** Không. j chỉ được khởi tạo một lần trước vòng ngoài. Vòng while chạy tổng cộng n lần ở lượt ngoài đầu tiên, sau đó điều kiện sai. Tổng thời gian là \(\Theta(n)\).

### Bài 6: Cận nghịch đảo

Xét:

    for i = 1 to n:
        for j = 1 to floor(n / i):
            work()

Hãy xác định độ phức tạp và giải thích vì sao cận \(O(n^2)\) chưa chặt.

**Đáp án tham khảo:**

\[
T(n)=\sum_{i=1}^{n}\left\lfloor\frac ni\right\rfloor
=\Theta(n\log n)
\]

Cận \(O(n^2)\) lấy số lượt tối đa n nhân n lượt ngoài, nhưng không tính việc cận trong giảm theo \(1/i\).

### Bài 7: Chi phí thân không hằng số

Hai vòng lặp đều chạy n lượt. Mỗi lần gọi thân thực hiện một thao tác có chi phí \(\Theta(n)\). Hãy xác định tổng thời gian.

**Đáp án tham khảo:** Có \(n^2\) lần gọi thân, mỗi lần tốn \(\Theta(n)\). Tổng là \(\Theta(n^3)\).

### Bài 8: Điều kiện dừng sớm

Một vòng lặp ngoài chạy n lượt. Ở mỗi lượt, vòng trong có thể chạy tối đa n lần nhưng luôn gặp điều kiện break ngay ở lượt đầu. Với thân chi phí hằng số, thời gian là bao nhiêu?

**Đáp án tham khảo:** Mỗi lượt ngoài chỉ có một lượt thân vòng trong, nên tổng là \(\Theta(n)\). Cận \(O(n^2)\) vẫn là cận trên nhưng không chặt. Nếu điều kiện break không luôn đúng mà phụ thuộc dữ liệu, phải phân tích theo loại bảo đảm yêu cầu.

## 16. Ghi nhớ

Hai vòng lặp lồng nhau không mặc nhiên có độ phức tạp bậc hai. Kết quả phụ thuộc số lượt thực tế của vòng ngoài, số lượt vòng trong ở từng lượt ngoài, việc biến điều khiển có được đặt lại hay không, các điều kiện dừng sớm và chi phí của thân vòng lặp.

Nếu mỗi lượt ngoài thực hiện \(\Theta(n)\) lượt trong và thân có chi phí hằng số, tổng là \(\Theta(n^2)\). Nếu vòng trong chạy hằng số lượt, tổng có thể là \(\Theta(n)\); nếu chạy \(\Theta(\log n)\) lượt, tổng có thể là \(\Theta(n\log n)\); nếu cận trong là \(i^2\), tổng có thể là \(\Theta(n^3)\). Hãy lập tổng theo từng lượt ngoài, tính đúng chi phí thân và chứng minh cận trên, cận dưới cần thiết trước khi kết luận độ phức tạp.
