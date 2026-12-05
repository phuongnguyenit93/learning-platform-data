# Trường hợp tốt nhất, xấu nhất và trung bình

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Các loại bảo đảm**. Cùng một thuật toán có thể thực hiện số thao tác rất khác nhau trên các đầu vào có cùng kích thước. Một mảng đã có thứ tự có thể khiến thuật toán sắp xếp kết thúc nhanh; một mảng đảo ngược có thể buộc nó dịch chuyển nhiều phần tử. Để mô tả những khác biệt đó, ta phân tích trường hợp tốt nhất, trường hợp xấu nhất và trường hợp trung bình.

Ba trường hợp này là ba cách xây dựng hàm chi phí từ tập đầu vào. Sau khi xác định hàm nào đang xét, ta mới dùng ký hiệu \(O\), \(\Omega\) hoặc \(\Theta\) để mô tả cận tiệm cận. Phân biệt đúng hai bước giúp tránh nhầm “Big O là xấu nhất” hay “trung bình là trung bình cộng của tốt nhất và xấu nhất”.

## 1. Mô hình chi phí cho các đầu vào cùng kích thước

Giả sử thuật toán A nhận đầu vào x. Ta chọn một đại lượng đo kích thước, ký hiệu n, và xét tập \(I_n\) gồm tất cả đầu vào hợp lệ có kích thước n.

Gọi:

\[
C_A(x)
\]

là chi phí khi chạy A trên đầu vào x. Chi phí có thể là số phép so sánh, số phép toán cơ bản, thời gian chạy, số lần truy cập bộ nhớ, số lần đọc/ghi khối hoặc một tài nguyên khác. Khi phân tích, cần chọn một loại chi phí rõ ràng.

Với một n cố định, các đầu vào trong \(I_n\) có cùng kích thước nhưng nội dung khác nhau. Chính nội dung đó có thể khiến số thao tác khác nhau.

Ví dụ, với mảng n phần tử:

- Vị trí của phần tử cần tìm có thể khác nhau.
- Mảng có thể đã sắp xếp, đảo ngược hoặc chứa nhiều phần tử trùng.
- Một điều kiện trong thuật toán có thể đúng sớm hoặc chỉ đúng sau nhiều lần lặp.
- Một nhánh đệ quy có thể tạo ra các bài toán con có kích thước khác nhau.

Do đó, chỉ biết n chưa chắc đã xác định được số thao tác chính xác. Ta cần xem xét cách chi phí thay đổi trên toàn bộ tập \(I_n\).

### 1.1. Xác định kích thước trước khi phân tích

Kích thước n phải phản ánh lượng dữ liệu mà thuật toán xử lý. Chẳng hạn:

| Bài toán | Đại lượng kích thước có thể dùng |
|---|---|
| Tìm kiếm trong mảng | Số phần tử n |
| Xử lý chuỗi | Số byte hoặc số ký tự |
| Đồ thị | Số đỉnh V và số cạnh E |
| Sắp xếp các bản ghi có khóa chuỗi | Số bản ghi n và độ dài khóa L |
| Xử lý nhiều truy vấn | Kích thước dữ liệu n và số truy vấn q |
| Số học số nguyên lớn | Số bit biểu diễn toán hạng |

Nếu chi phí phụ thuộc nhiều chiều, hãy giữ nhiều tham số. Ví dụ, thời gian xử lý đồ thị có thể là \(T(V,E)\), không nên tự động gộp thành \(T(n)\) nếu chưa nêu quan hệ giữa V và E.

Các định nghĩa tốt nhất, xấu nhất và trung bình chỉ có ý nghĩa sau khi miền đầu vào và kích thước đã được xác định.

## 2. Trường hợp tốt nhất

**Trường hợp tốt nhất** là chi phí nhỏ nhất mà thuật toán có thể đạt được trên các đầu vào hợp lệ cùng kích thước n.

Với một tập đầu vào hữu hạn \(I_n\), ta định nghĩa:

\[
T_A^{\mathrm{best}}(n)
=\min_{x\in I_n} C_A(x)
\]

Nó trả lời câu hỏi:

> Trong các đầu vào hợp lệ có kích thước n, đầu vào thuận lợi nhất khiến thuật toán tốn ít chi phí nhất là trường hợp nào?

Trường hợp tốt nhất hữu ích để hiểu khả năng kết thúc sớm, hành vi khi dữ liệu có cấu trúc thuận lợi và mức chi phí tối thiểu có thể đạt được.

Tuy nhiên, nó không mô tả lượng công việc mà thuật toán phải bảo đảm cho mọi đầu vào. Một thuật toán có trường hợp tốt nhất rất nhanh vẫn có thể rất chậm trên các đầu vào khác.

### 2.1. Ví dụ tìm kiếm tuyến tính

Xét thuật toán tìm x trong mảng A:

~~~text
LINEAR-SEARCH(A, n, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Giả sử n lớn hơn 0 và mỗi phép so sánh có chi phí hằng số.

Nếu x nằm ở phần tử đầu tiên, thuật toán chỉ cần một phép so sánh rồi trả về. Vì vậy:

\[
T^{\mathrm{best}}(n)=\Theta(1)
\]

Đây là trường hợp tốt nhất. Nó xảy ra khi dữ liệu khiến điều kiện tìm thấy được thỏa mãn ngay lần kiểm tra đầu tiên.

Nếu mảng rỗng, thuật toán không thực hiện phép so sánh nào. Trường hợp n = 0 cần được xử lý riêng khi mô tả miền kích thước; kết luận \(\Theta(1)\) ở trên nói về n đủ lớn và n dương.

### 2.2. Trường hợp tốt nhất có ích trong tình huống nào?

Trường hợp tốt nhất có thể quan trọng nếu ứng dụng thường xuyên cung cấp dữ liệu thuận lợi và ta có lý do rõ ràng để kỳ vọng điều kiện kết thúc sớm. Ví dụ:

- Một phần tử thường nằm ở vị trí đầu vì dữ liệu được sắp theo mức độ phổ biến.
- Một truy vấn thường khớp ngay với phần tử đầu trong cache.
- Thuật toán có thể phát hiện dữ liệu đã được sắp xếp và dừng sau một lượt kiểm tra.
- Một phép tính có thể trả kết quả ngay khi gặp trường hợp đặc biệt đơn giản.

Dù vậy, phải phân biệt “có thể chạy nhanh” với “thường chạy nhanh”. Trường hợp tốt nhất chỉ xét đầu vào thuận lợi nhất, không cho biết tần suất đầu vào đó xuất hiện.

## 3. Trường hợp xấu nhất

**Trường hợp xấu nhất** là chi phí lớn nhất mà thuật toán có thể phải trả trên các đầu vào hợp lệ cùng kích thước n.

Ta định nghĩa:

\[
T_A^{\mathrm{worst}}(n)
=\max_{x\in I_n} C_A(x)
\]

Nó trả lời câu hỏi:

> Với kích thước n, đầu vào hợp lệ nào khiến thuật toán tốn nhiều chi phí nhất?

Trường hợp xấu nhất thường được dùng để đưa ra một bảo đảm an toàn: nếu chứng minh được chi phí xấu nhất không vượt quá một cận, mọi đầu vào hợp lệ trong phạm vi mô hình đều được cận đó bao phủ.

Ví dụ, nếu:

\[
T_A^{\mathrm{worst}}(n)\in O(n^2)
\]

thì tồn tại các hằng số thích hợp sao cho với mọi đầu vào đủ lớn, số chi phí của thuật toán không vượt quá một bội cố định của \(n^2\).

### 3.1. Tìm kiếm tuyến tính trong trường hợp xấu nhất

Với thuật toán tìm kiếm tuyến tính, nếu x nằm ở vị trí cuối cùng hoặc không xuất hiện trong mảng, thuật toán phải kiểm tra tất cả n phần tử.

Do đó:

\[
T^{\mathrm{worst}}(n)=\Theta(n)
\]

Kết luận này cho biết chi phí xấu nhất tăng tuyến tính theo số phần tử.

Trường hợp xấu nhất hữu ích khi:

- Cần giới hạn độ trễ hoặc tài nguyên trong mọi trường hợp hợp lệ.
- Đầu vào có thể do người dùng hoặc đối thủ kiểm soát.
- Hệ thống có giới hạn thời gian, bộ nhớ hoặc số thao tác.
- Muốn chứng minh một bảo đảm không phụ thuộc vào phân phối dữ liệu.

### 3.2. Ví dụ insertion sort

Insertion sort duy trì một đoạn đầu đã sắp xếp và lần lượt chèn phần tử tiếp theo vào vị trí thích hợp:

~~~text
INSERTION-SORT(A, n):
    for i = 1 to n - 1:
        key = A[i]
        j = i - 1

        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1

        A[j + 1] = key
~~~

Trong trường hợp xấu nhất, mảng ban đầu được sắp xếp theo thứ tự ngược. Ở lượt chèn thứ i, phần tử mới có thể phải đi qua i phần tử đứng trước.

Tổng số lần dịch chuyển có dạng:

\[
1+2+\cdots+(n-1)
=\frac{n(n-1)}{2}
\]

Vì vậy:

\[
T^{\mathrm{worst}}(n)=\Theta(n^2)
\]

Đây là cận chặt cho thời gian xấu nhất của insertion sort. Nếu chỉ viết \(O(n^2)\), ta mới nêu cận trên; nếu chỉ viết \(\Omega(n^2)\), ta mới nêu cận dưới. Kết hợp cả hai cho ta \(\Theta(n^2)\).

### 3.3. Đầu vào xấu nhất không nhất thiết là đầu vào thường gặp

Trường hợp xấu nhất có thể rất hiếm trong workload thực tế. Tuy nhiên, nếu hệ thống phải bảo đảm không vượt giới hạn trên mọi đầu vào hợp lệ, nó vẫn là thông tin quan trọng.

Ngược lại, một thuật toán có cận xấu nhất cao không nhất thiết chạy chậm trên mọi dữ liệu. Insertion sort có cận xấu nhất \(\Theta(n^2)\), nhưng với mảng gần như đã sắp xếp, số lần dịch chuyển có thể nhỏ và thời gian thực tế gần tuyến tính.

Vì vậy, trường hợp xấu nhất là một bảo đảm về giới hạn, không phải dự đoán mặc định cho mọi lần chạy.

## 4. Trường hợp trung bình

**Trường hợp trung bình** là chi phí kỳ vọng trên các đầu vào có cùng kích thước, theo một phân phối xác suất đã xác định.

Gọi \(D_n\) là phân phối trên tập \(I_n\). Khi đó:

\[
T_A^{\mathrm{avg}}(n)
=\mathbb{E}_{x\sim D_n}[C_A(x)]
\]

Nếu tập đầu vào hữu hạn và xác suất của mỗi đầu vào x là \(p_x\), ta có:

\[
T_A^{\mathrm{avg}}(n)
=\sum_{x\in I_n}p_x C_A(x)
\]

với:

\[
p_x\geq 0,\qquad
\sum_{x\in I_n}p_x=1
\]

Nếu giả sử mọi đầu vào trong \(I_n\) có xác suất như nhau, công thức trở thành trung bình cộng:

\[
T_A^{\mathrm{avg}}(n)
=\frac{1}{|I_n|}
\sum_{x\in I_n}C_A(x)
\]

Nhưng phân phối đều chỉ là một giả định cụ thể. Trong ứng dụng thực tế, các đầu vào có thể xuất hiện với xác suất rất khác nhau.

### 4.1. Ví dụ tìm kiếm tuyến tính khi vị trí phân bố đều

Giả sử x luôn tồn tại trong mảng n phần tử, và vị trí chứa x được chọn đồng xác suất trong n vị trí.

Nếu x ở vị trí thứ nhất, thuật toán cần một phép so sánh. Nếu ở vị trí thứ hai, cần hai phép so sánh. Cứ tiếp tục như vậy, số phép so sánh có thể là 1, 2, ..., n với xác suất \(1/n\).

Kỳ vọng là:

\[
\begin{aligned}
E[C]
&=\frac1n(1+2+\cdots+n)\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\frac{n+1}{2}
\end{aligned}
\]

Do đó:

\[
T^{\mathrm{avg}}(n)=\Theta(n)
\]

Kết quả này phụ thuộc giả định mục tiêu luôn tồn tại và vị trí của nó đồng xác suất. Nếu mục tiêu thường nằm ở đầu mảng, kỳ vọng có thể thấp hơn. Nếu mục tiêu thường không tồn tại, thuật toán phải quét hết mảng trong những truy vấn đó.

### 4.2. Thay đổi phân phối làm thay đổi kết quả trung bình

Giả sử xác suất mục tiêu nằm ở vị trí i là \(p_i\). Nếu mục tiêu luôn tồn tại, kỳ vọng số phép so sánh là:

\[
E[C]=\sum_{i=1}^{n}i\,p_i
\]

với:

\[
\sum_{i=1}^{n}p_i=1
\]

Nếu xác suất tập trung vào các vị trí đầu, kỳ vọng nhỏ hơn trường hợp phân phối đều. Nếu xác suất tập trung về cuối, kỳ vọng lớn hơn.

Vì thế, phát biểu “tìm kiếm tuyến tính có thời gian trung bình bằng n/2” không hoàn toàn chính xác nếu thiếu giả định phân phối. Với mục tiêu tồn tại và vị trí đồng xác suất, kỳ vọng chính xác là \((n+1)/2\), có bậc \(\Theta(n)\).

### 4.3. Trung bình không phải trung điểm của tốt nhất và xấu nhất

Không thể tính trường hợp trung bình bằng cách lấy:

\[
\frac{T^{\mathrm{best}}(n)+T^{\mathrm{worst}}(n)}2
\]

Trung bình phải được tính theo xác suất của từng đầu vào hoặc từng lớp đầu vào. Nếu trường hợp xấu nhất rất hiếm, nó có thể ảnh hưởng ít đến kỳ vọng. Nếu các đầu vào xấu xuất hiện thường xuyên, kỳ vọng có thể gần cận xấu nhất.

Cần nêu rõ phân phối trước khi đưa ra kết luận trung bình.

## 5. So sánh ba trường hợp qua một thuật toán

Bảng sau tóm tắt ví dụ tìm kiếm tuyến tính, giả sử n dương:

| Trường hợp | Điều kiện đầu vào | Số phép so sánh | Bậc tiệm cận |
|---|---|---:|---|
| Tốt nhất | Mục tiêu ở vị trí đầu | 1 | \(\Theta(1)\) |
| Xấu nhất | Mục tiêu ở cuối hoặc không có | n | \(\Theta(n)\) |
| Trung bình | Mục tiêu tồn tại, vị trí đồng xác suất | \((n+1)/2\) | \(\Theta(n)\) |

Ta có thể thấy trường hợp trung bình cùng bậc với trường hợp xấu nhất, dù số phép so sánh kỳ vọng chỉ bằng khoảng một nửa số phép so sánh xấu nhất trong giả định này.

Ký hiệu tiệm cận bỏ qua hằng số nhân, vì vậy cả hai đều là \(\Theta(n)\). Nếu cần so sánh số phép toán cụ thể, phải giữ biểu thức chính xác hơn thay vì chỉ nhìn bậc tăng trưởng.

## 6. Ví dụ insertion sort ở ba trường hợp

Insertion sort là ví dụ rõ về việc cùng một thuật toán có các hàm chi phí khác nhau tùy cấu trúc dữ liệu.

### 6.1. Tốt nhất: mảng đã sắp xếp

Nếu mảng đã tăng dần, mỗi phần tử mới được kiểm tra với phần tử ngay trước nó và không cần dịch chuyển. Vòng lặp ngoài thực hiện n - 1 lượt, mỗi lượt có công việc hằng số:

\[
T^{\mathrm{best}}(n)=\Theta(n)
\]

### 6.2. Xấu nhất: mảng đảo ngược

Nếu mảng đảo ngược, phần tử ở lượt i phải dịch chuyển qua i phần tử trước đó. Tổng số lần dịch chuyển là:

\[
\sum_{i=1}^{n-1}i=\frac{n(n-1)}2
\]

Do đó:

\[
T^{\mathrm{worst}}(n)=\Theta(n^2)
\]

### 6.3. Trung bình: hoán vị ngẫu nhiên các phần tử phân biệt

Giả sử mọi hoán vị của n phần tử phân biệt có xác suất như nhau. Số nghịch thế là số cặp chỉ số \(i<j\) nhưng \(A[i]>A[j]\).

Mỗi cặp có xác suất \(1/2\) là nghịch thế. Có \(n(n-1)/2\) cặp, nên số nghịch thế kỳ vọng là:

\[
E[\mathrm{Inv}]
=\frac12\cdot\frac{n(n-1)}2
=\frac{n(n-1)}4
\]

Insertion sort dịch chuyển phần tử theo số nghịch thế, nên số lần dịch chuyển kỳ vọng có bậc \(\Theta(n^2)\). Các phép so sánh cũng có bậc này trong mô hình đang xét. Vì vậy:

\[
T^{\mathrm{avg}}(n)=\Theta(n^2)
\]

Kết quả trung bình cùng bậc với trường hợp xấu nhất, nhưng điều đó không có nghĩa mọi hoán vị đều tốn cùng số thao tác. Một mảng đã sắp xếp vẫn có thời gian tuyến tính.

## 7. Ví dụ quicksort và vai trò của lựa chọn pivot

Quicksort chọn một pivot, phân hoạch các phần tử thành hai phía rồi sắp xếp đệ quy từng phía.

Nếu mỗi lần pivot chia mảng thành hai phần gần bằng nhau, độ sâu cây đệ quy gần \(\log n\), và mỗi mức có tổng công việc phân hoạch tuyến tính. Khi đó:

\[
T(n)=2T(n/2)+\Theta(n)
\]

suy ra:

\[
T(n)=\Theta(n\log n)
\]

Nếu pivot luôn là phần tử nhỏ nhất hoặc lớn nhất, một phía có n - 1 phần tử và phía còn lại rỗng. Truy hồi có dạng:

\[
T(n)=T(n-1)+\Theta(n)
\]

nên:

\[
T(n)=\Theta(n^2)
\]

Vì vậy, đối với một cách chọn pivot xác định, cấu trúc đầu vào có thể quyết định phân hoạch cân bằng hay lệch.

### 7.1. Trung bình với hoán vị ngẫu nhiên

Nếu đầu vào là một hoán vị ngẫu nhiên và pivot được chọn theo quy tắc phù hợp, quicksort có thời gian kỳ vọng \(\Theta(n\log n)\). Nếu thuật toán chọn pivot ngẫu nhiên độc lập, với một đầu vào cố định gồm các khóa phân biệt, thời gian kỳ vọng theo các lựa chọn pivot cũng có bậc \(\Theta(n\log n)\).

Cần nói rõ đang lấy kỳ vọng theo dữ liệu đầu vào hay theo lựa chọn ngẫu nhiên của thuật toán. Đây là hai mô hình xác suất khác nhau, dù trong một số phân tích chúng có thể dẫn đến cùng bậc tăng trưởng.

### 7.2. Cận xấu nhất vẫn tồn tại

Việc quicksort ngẫu nhiên có thời gian kỳ vọng tốt không xóa bỏ đường chạy xấu. Một chuỗi lựa chọn pivot đặc biệt vẫn có thể tạo ra phân hoạch lệch và thời gian \(\Theta(n^2)\).

Do đó, nếu yêu cầu bảo đảm thời gian xấu nhất, cần dùng một chiến lược có cận xấu nhất phù hợp hoặc một thuật toán khác. Nếu workload cho phép đánh giá theo kỳ vọng, quicksort ngẫu nhiên có thể là lựa chọn hiệu quả.

## 8. Ba trường hợp và ký hiệu O, Ω, Θ

Trường hợp tốt nhất, xấu nhất và trung bình xác định **hàm chi phí**. Các ký hiệu tiệm cận xác định **quan hệ giữa hàm chi phí đó với một hàm tăng trưởng khác**.

Ví dụ, với insertion sort:

\[
T^{\mathrm{best}}(n)=\Theta(n)
\]

\[
T^{\mathrm{worst}}(n)=\Theta(n^2)
\]

\[
T^{\mathrm{avg}}(n)=\Theta(n^2)
\]

Từ đó, các phát biểu cận dưới hoặc cận trên có thể được viết riêng cho từng hàm:

\[
T^{\mathrm{worst}}(n)\in O(n^2)
\]

\[
T^{\mathrm{worst}}(n)\in\Omega(n^2)
\]

Hai phát biểu kết hợp thành cận chặt \(\Theta(n^2)\).

Không nên nói đơn giản “Big O là xấu nhất” hoặc “Big Ω là tốt nhất”. Một hàm tốt nhất cũng có thể được chặn trên bằng O và chặn dưới bằng Ω. Tương tự, hàm xấu nhất cũng có thể có cận chặt Θ.

### 8.1. Cận dưới của trường hợp xấu nhất

Nếu:

\[
T^{\mathrm{worst}}(n)\in\Omega(g(n))
\]

thì ở mỗi kích thước đủ lớn, có ít nhất một đầu vào khiến thuật toán tốn ít nhất một bội hằng số của g(n). Phát biểu này không nói mọi đầu vào đều tốn ít nhất như vậy.

### 8.2. Cận dưới của trường hợp tốt nhất

Nếu:

\[
T^{\mathrm{best}}(n)\in\Omega(g(n))
\]

thì ngay cả đầu vào thuận lợi nhất cũng cần ít nhất một bội hằng số của g(n). Vì hàm tốt nhất là chi phí nhỏ nhất, điều này kéo theo mọi đầu vào cùng kích thước cũng có chi phí ít nhất như vậy.

Đây là một bảo đảm mạnh hơn nhiều so với cận dưới của hàm xấu nhất. Hãy xác định hàm trước khi diễn giải cận.

## 9. Trường hợp trung bình và thuật toán ngẫu nhiên

Có hai nguồn ngẫu nhiên cần phân biệt.

**Ngẫu nhiên từ đầu vào:** thuật toán là xác định, nhưng ta giả định đầu vào được lấy theo một phân phối. Kỳ vọng được tính trên dữ liệu đầu vào.

**Ngẫu nhiên từ thuật toán:** đầu vào có thể cố định, nhưng thuật toán sử dụng lựa chọn ngẫu nhiên như pivot, lấy mẫu hoặc băm ngẫu nhiên. Kỳ vọng được tính trên các kết quả ngẫu nhiên nội bộ.

Gọi r là kết quả ngẫu nhiên của thuật toán và \(C_A(x,r)\) là chi phí. Với đầu vào x cố định, thời gian kỳ vọng là:

\[
\mathbb{E}_r[C_A(x,r)]
\]

Nếu muốn bảo đảm kỳ vọng cho mọi đầu vào, ta có thể xét:

\[
T^{\mathrm{exp-worst}}(n)
=\max_{x\in I_n}\mathbb{E}_r[C_A(x,r)]
\]

Đây là thời gian kỳ vọng xấu nhất theo đầu vào. Nó khác với trường hợp xấu nhất trên cả đầu vào lẫn mọi kết quả ngẫu nhiên:

\[
\max_{x\in I_n,r}C_A(x,r)
\]

Một thuật toán có thể có kỳ vọng tốt cho mọi đầu vào nhưng vẫn có một số chuỗi lựa chọn ngẫu nhiên dẫn đến thời gian lớn. Vì vậy, cần nêu rõ loại bảo đảm đang được dùng.

## 10. Trường hợp trung bình khác với phân tích khấu hao

Trung bình và khấu hao đều có thể tạo ra một chi phí “trên mỗi thao tác”, nhưng cách lập luận khác nhau.

- **Phân tích trung bình:** dùng xác suất trên các đầu vào hoặc lựa chọn ngẫu nhiên. Kết quả phụ thuộc phân phối xác suất.
- **Phân tích khấu hao:** xét tổng chi phí của một chuỗi thao tác và chứng minh cận cho tổng đó, không cần giả định xác suất.

Ví dụ, thêm phần tử vào mảng động thường rẻ. Khi mảng hết chỗ, một lần thêm có thể phải cấp phát mảng lớn hơn và sao chép nhiều phần tử. Phân tích khấu hao chứng minh rằng tổng chi phí của một chuỗi n lần thêm có thể là \(O(n)\), dù một thao tác riêng lẻ đôi khi tốn \(O(n)\).

Không thể gọi kết quả đó là thời gian trung bình theo phân phối đầu vào nếu không có mô hình xác suất. Khấu hao là bảo đảm cho chuỗi thao tác theo cấu trúc, còn trung bình là kỳ vọng theo một phân phối.

## 11. Chọn loại phân tích phù hợp với câu hỏi

Không có một loại trường hợp luôn tốt hơn các loại còn lại. Cần chọn theo yêu cầu của hệ thống.

| Mục tiêu | Loại phân tích nên chú ý |
|---|---|
| Bảo đảm không vượt giới hạn trên | Trường hợp xấu nhất |
| Hiểu mức chi phí thuận lợi nhất | Trường hợp tốt nhất |
| Dự đoán chi phí theo workload có phân phối rõ | Trường hợp trung bình |
| Đánh giá thuật toán ngẫu nhiên | Thời gian kỳ vọng và xác suất vượt ngưỡng |
| Đánh giá chuỗi thao tác có chi phí đột biến | Phân tích khấu hao |
| Đánh giá độ trễ dịch vụ | Phân vị, trường hợp xấu và workload thực tế |
| Đánh giá dữ liệu do đối thủ kiểm soát | Cận xấu nhất hoặc phân tích đối kháng |

Ví dụ, một dịch vụ xử lý yêu cầu từ người dùng không nên chỉ dựa vào trường hợp tốt nhất. Một hệ thống chạy batch với dữ liệu có phân phối ổn định có thể cần cả kỳ vọng lẫn cận xấu nhất. Một cấu trúc dữ liệu động cần phân tích khấu hao cho chuỗi cập nhật.

## 12. Đo thực nghiệm ba trường hợp

Khi benchmark, ta có thể xây dựng các bộ dữ liệu đại diện cho ba loại hành vi:

- **Tốt nhất:** dữ liệu kích hoạt đường chạy thuận lợi, chẳng hạn mục tiêu ở đầu mảng hoặc mảng đã sắp xếp với insertion sort.
- **Xấu nhất:** dữ liệu kích hoạt nhiều thao tác nhất, chẳng hạn mục tiêu ở cuối hoặc không tồn tại trong tìm kiếm tuyến tính, mảng đảo ngược với insertion sort.
- **Trung bình:** dữ liệu được sinh theo phân phối đã nêu, chẳng hạn hoán vị ngẫu nhiên đồng xác suất.

Cần ghi rõ cách sinh dữ liệu và seed ngẫu nhiên. Nếu chỉ tạo một vài mảng ngẫu nhiên rồi lấy trung bình, kết quả không tự động đại diện cho phân phối đầu vào thực tế.

Một quy trình benchmark phù hợp:

1. Xác định n và các đặc điểm dữ liệu ảnh hưởng đến thuật toán.
2. Xác định tiêu chí tốt nhất, xấu nhất và phân phối cho trường hợp trung bình.
3. Tạo nhiều đầu vào độc lập theo từng nhóm.
4. Chạy nhiều lần và ghi lại thời gian, số thao tác hoặc bộ nhớ.
5. Báo cáo trung vị, trung bình và độ phân tán khi phù hợp.
6. Đối chiếu số đo với phân tích lý thuyết.
7. Ghi rõ môi trường, cấu hình và giới hạn của kết quả.

Đo thực nghiệm giúp kiểm tra giả định và phát hiện khác biệt giữa mô hình với bản cài đặt. Nó không chứng minh rằng đã tìm được trường hợp xấu nhất trên mọi đầu vào, trừ khi miền hữu hạn được duyệt đầy đủ và có phương pháp xác định chi phí đúng.

## 13. Những lỗi thường gặp

**Đồng nhất tốt nhất với cận dưới Ω.** Tốt nhất là phép lấy min trên đầu vào; Ω là quan hệ cận dưới của hàm kết quả. Hai khái niệm thuộc hai bước khác nhau.

**Đồng nhất xấu nhất với cận trên O.** Xấu nhất là phép lấy max. Hàm xấu nhất có thể được chặn trên bằng O, chặn dưới bằng Ω và mô tả chặt bằng Θ.

**Tính trung bình mà không nêu phân phối.** Kỳ vọng không xác định nếu không có mô hình xác suất hoặc giả định về tần suất đầu vào.

**Lấy trung bình của hai đầu mút.** Trung bình phải cộng chi phí theo xác suất từng trường hợp, không phải lấy trung điểm số học giữa tốt nhất và xấu nhất.

**Coi một trường hợp tốt nhất là hành vi phổ biến.** Đầu vào thuận lợi nhất có thể rất hiếm trong thực tế.

**Coi cận xấu nhất là dự đoán cho mọi lần chạy.** Cận xấu nhất bảo đảm giới hạn, nhưng nhiều đầu vào có thể chạy nhanh hơn đáng kể.

**Bỏ qua chi phí tiền xử lý.** Khi so sánh thuật toán trên nhiều truy vấn, phải tính cả chi phí chuẩn bị dữ liệu nếu ứng dụng thực sự phải trả khoản đó.

**Nhầm kỳ vọng của thuật toán ngẫu nhiên với trung bình trên đầu vào.** Cần xác định kỳ vọng được lấy theo lựa chọn ngẫu nhiên nội bộ, phân phối đầu vào hay cả hai.

**Dùng kết quả benchmark để thay thế chứng minh.** Benchmark chỉ đo những lần chạy đã thực hiện; chứng minh và phân tích toán học mới xác lập cận trong phạm vi mô hình.

## 14. Quy trình phân tích một thuật toán

Với một thuật toán mới, có thể làm theo trình tự:

1. **Định nghĩa miền đầu vào:** n đo gì và những đầu vào nào hợp lệ?
2. **Chọn tài nguyên:** thời gian, phép so sánh, bộ nhớ, I/O hay tài nguyên khác?
3. **Xây dựng hàm chi phí:** xác định \(C_A(x)\) cho một đầu vào cụ thể.
4. **Tìm trường hợp tốt nhất:** xác định chi phí nhỏ nhất trên các đầu vào cùng kích thước.
5. **Tìm trường hợp xấu nhất:** xác định chi phí lớn nhất trên các đầu vào cùng kích thước.
6. **Chọn phân phối nếu phân tích trung bình:** nêu xác suất của đầu vào hoặc lớp đầu vào.
7. **Tính kỳ vọng:** dùng tổng có trọng số xác suất.
8. **Áp dụng ký hiệu tiệm cận:** tìm O, Ω hoặc Θ cho từng hàm chi phí.
9. **Kiểm tra giả định:** mô hình có tính đến tiền xử lý, dữ liệu nghiệp vụ và kích thước biểu diễn không?
10. **Đối chiếu thực nghiệm:** đo workload phù hợp và nêu giới hạn của phép đo.

Một kết luận nên viết rõ cả trường hợp lẫn cận. Ví dụ: “Với tìm kiếm tuyến tính, số phép so sánh xấu nhất là \(\Theta(n)\); nếu vị trí mục tiêu luôn tồn tại và đồng xác suất, số phép so sánh kỳ vọng cũng là \(\Theta(n)\).”

## 15. Bài tập tự kiểm tra

**Bài 1.** Với tìm kiếm tuyến tính trên mảng n phần tử, hãy nêu đầu vào tạo ra trường hợp tốt nhất và xấu nhất. Số phép so sánh tương ứng là bao nhiêu?

**Bài 2.** Giả sử vị trí mục tiêu trong mảng được chọn đồng xác suất và mục tiêu luôn tồn tại. Hãy tính số phép so sánh kỳ vọng.

**Bài 3.** Với insertion sort, vì sao mảng đã sắp xếp tạo ra thời gian \(\Theta(n)\), còn mảng đảo ngược tạo ra thời gian \(\Theta(n^2)\)?

**Bài 4.** Một tài liệu nói “thời gian trung bình của thuật toán là \(O(n\log n)\)”. Cần biết thêm thông tin gì để diễn giải phát biểu này chính xác?

**Bài 5.** Phân biệt thời gian kỳ vọng của quicksort ngẫu nhiên trên một đầu vào cố định với thời gian trung bình của quicksort trên các hoán vị đầu vào.

**Bài 6.** Vì sao phân tích khấu hao của mảng động không đồng nghĩa với phân tích trung bình theo xác suất?

**Bài 7.** Một thuật toán có trường hợp tốt nhất \(\Theta(1)\) và xấu nhất \(\Theta(n^2)\). Có thể kết luận trường hợp trung bình là \(\Theta(n)\) không? Giải thích.

### Gợi ý đáp án

1. Tốt nhất: mục tiêu ở vị trí đầu, một phép so sánh, \(\Theta(1)\). Xấu nhất: mục tiêu ở cuối hoặc không tồn tại, n phép so sánh, \(\Theta(n)\).
2. \(E[C]=(1+2+\cdots+n)/n=(n+1)/2\), do đó có bậc \(\Theta(n)\).
3. Mảng đã sắp xếp không cần dịch chuyển phần tử, mỗi lượt ngoài chỉ làm công việc hằng số. Mảng đảo ngược tạo tổng số dịch chuyển \(1+2+\cdots+(n-1)=\Theta(n^2)\).
4. Cần biết hàm chi phí đang đo, phân phối đầu vào, thuật toán có ngẫu nhiên hay không, và O đang là cận trên của kỳ vọng nào.
5. Với đầu vào cố định, quicksort ngẫu nhiên lấy kỳ vọng theo các lựa chọn pivot. Với đầu vào ngẫu nhiên, thuật toán xác định lấy kỳ vọng theo phân phối hoán vị. Hai mô hình có thể cho kết quả tương tự nhưng không phải cùng một phát biểu.
6. Khấu hao chứng minh tổng chi phí của mọi chuỗi thao tác được chặn theo cấu trúc, không cần phân phối xác suất. Phân tích trung bình tính kỳ vọng theo phân phối đã chọn.
7. Không thể kết luận. Trường hợp trung bình phụ thuộc phân phối đầu vào và chi phí trên từng trường hợp. Nó có thể có nhiều bậc khác nhau giữa hai cực trị.

## Kết luận

Trường hợp tốt nhất, xấu nhất và trung bình là ba cách tổng hợp chi phí trên các đầu vào cùng kích thước. Tốt nhất lấy chi phí nhỏ nhất, xấu nhất lấy chi phí lớn nhất, còn trung bình tính kỳ vọng theo một phân phối được xác định.

Sau khi chọn đúng hàm chi phí, ta mới dùng O, Ω và Θ để mô tả cận trên, cận dưới và cận chặt. Trình bày rõ kích thước đầu vào, tài nguyên, phân phối và loại trường hợp giúp kết luận có ý nghĩa, có thể kiểm tra và phù hợp với yêu cầu thực tế của thuật toán.
