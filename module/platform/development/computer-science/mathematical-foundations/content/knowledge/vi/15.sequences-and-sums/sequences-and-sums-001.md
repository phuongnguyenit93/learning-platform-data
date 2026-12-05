# Dãy hữu hạn, dãy vô hạn và chỉ số

Một **dãy** là một danh sách các phần tử được sắp theo thứ tự, trong đó mỗi phần tử được gắn với một chỉ số. Dãy có thể kết thúc sau một số hữu hạn phần tử hoặc tiếp tục vô hạn. Chỉ số cho biết vị trí của phần tử trong dãy và là công cụ để mô tả, truy cập, so sánh, sinh và tính toán trên các phần tử.

Trong toán học rời rạc, dãy thường được xem như một hàm từ tập chỉ số vào tập giá trị. Cách nhìn này làm rõ sự khác nhau giữa dãy và tập hợp: dãy có thứ tự và có thể lặp giá trị, còn tập hợp không ghi nhận thứ tự hay số lần xuất hiện của một phần tử.

Trong khoa học máy tính, dãy xuất hiện dưới dạng mảng, danh sách, chuỗi ký tự, luồng dữ liệu, kết quả lặp của thuật toán và các trạng thái được đánh số theo thời gian. Hiểu đúng miền chỉ số giúp tránh lỗi lệch một vị trí, truy cập ngoài phạm vi và nhầm lẫn giữa số lượng phần tử với chỉ số cuối cùng.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Sau bài học, người học có thể:

- Định nghĩa dãy như một hàm trên tập chỉ số.
- Phân biệt dãy hữu hạn, dãy vô hạn và dãy rỗng.
- Đọc và sử dụng ký hiệu \(a_i\), chỉ số đầu, chỉ số cuối và độ dài dãy.
- Chuyển đổi chính xác giữa cách đánh chỉ số bắt đầu từ 0 và bắt đầu từ 1.
- Phân biệt dãy với tập hợp, tập giá trị và dãy con.
- Mô tả dãy bằng công thức tường minh hoặc công thức truy hồi.
- Sử dụng ký hiệu tổng cho dãy hữu hạn và tổng riêng phần của dãy vô hạn.
- Áp dụng chỉ số đúng trong mảng, vòng lặp và thuật toán.

## 1. Dãy là một hàm có chỉ số

Cho \(A\) là một tập hợp các giá trị. Một dãy trên \(A\) là một hàm từ tập chỉ số \(I\) vào \(A\):

\[
a:I\to A.
\]

Với mỗi chỉ số \(i\in I\), giá trị \(a(i)\) thường được viết gọn là:

\[
a_i.
\]

Ta gọi \(a_i\) là **số hạng** hoặc **phần tử thứ \(i\)** của dãy.

Ví dụ, xét công thức:

\[
a_n=2n+1,\qquad n\in\mathbb{N}_0,
\]

trong đó \(\mathbb{N}_0=\{0,1,2,\ldots\}\). Khi đó:

\[
a_0=1,\quad a_1=3,\quad a_2=5,\quad a_3=7,\ldots
\]

Dãy có thể được viết:

\[
(a_n)_{n\geq0}=(1,3,5,7,9,\ldots).
\]

Ký hiệu \((a_n)\) nhấn mạnh đây là cả dãy; ký hiệu \(a_n\) chỉ một số hạng tại chỉ số \(n\).

### 1.1. Thứ tự là một phần của dãy

Dãy ghi nhận cả giá trị lẫn vị trí của chúng. Chẳng hạn:

\[
(2,5,2)\ne(2,2,5).
\]

Hai dãy này có cùng tập giá trị \(\{2,5\}\), nhưng khác nhau vì giá trị ở từng vị trí không giống nhau.

Một giá trị có thể xuất hiện nhiều lần:

\[
(4,4,4,4)
\]

là dãy có bốn số hạng, dù chỉ có một giá trị phân biệt.

Vì thế, không được bỏ các phần tử lặp hoặc sắp xếp lại dãy nếu bài toán yêu cầu giữ nguyên thứ tự.

### 1.2. Dãy không nhất thiết gồm số

Tập giá trị \(A\) có thể chứa nhiều loại đối tượng:

- Số nguyên: \(0,1,2,3,\ldots\).
- Ký tự: \(c,a,t\).
- Trạng thái: idle, running, done.
- Cặp tọa độ: \((x_i,y_i)\).
- Các nút hoặc định danh trong một cấu trúc dữ liệu.

Ví dụ, dãy ký tự:

\[
(c_0,c_1,c_2,c_3)=(C,O,S,3)
\]

cũng là một dãy hữu hạn. Chỉ số vẫn cho biết vị trí của từng ký tự.

## 2. Dãy hữu hạn

Một **dãy hữu hạn** có số lượng số hạng hữu hạn. Nếu dãy có \(n\) số hạng và đánh chỉ số từ 0, tập chỉ số là:

\[
I_n=\{0,1,\ldots,n-1\}.
\]

Dãy được viết:

\[
(a_0,a_1,\ldots,a_{n-1}).
\]

Số \(n\) là **độ dài** của dãy, ký hiệu \(|a|=n\) hoặc \(\operatorname{len}(a)=n\).

Ví dụ:

\[
a=(7,4,9,4,2)
\]

có độ dài 5. Theo cách đánh chỉ số từ 0:

| Chỉ số \(i\) | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Số hạng \(a_i\) | 7 | 4 | 9 | 4 | 2 |

Chỉ số cuối là 4, nhưng độ dài là 5. Hai đại lượng này khác nhau một đơn vị.

### 2.1. Dãy hữu hạn đánh chỉ số từ 1

Trong nhiều tài liệu toán học, dãy hữu hạn gồm \(n\) số hạng được đánh chỉ số từ 1:

\[
(a_1,a_2,\ldots,a_n).
\]

Tập chỉ số khi đó là:

\[
\{1,2,\ldots,n\}.
\]

Ví dụ, cùng dãy ở trên có thể được viết với:

\[
b_1=7,\ b_2=4,\ b_3=9,\ b_4=4,\ b_5=2.
\]

Giá trị dãy không đổi; chỉ quy ước tên chỉ số thay đổi. Khi làm bài, cần đọc rõ dãy bắt đầu từ chỉ số nào.

### 2.2. Dãy rỗng

Dãy hữu hạn có thể có độ dài 0. Dãy này gọi là **dãy rỗng**, thường ký hiệu \(()\) hoặc \(\varepsilon\) tùy ngữ cảnh.

Tập chỉ số của dãy rỗng là tập rỗng:

\[
I_0=\varnothing.
\]

Dãy rỗng không có số hạng đầu hay số hạng cuối. Độ dài của nó bằng 0:

\[
\operatorname{len}(())=0.
\]

Trong lập trình, mảng hoặc danh sách rỗng là cấu trúc hợp lệ. Cần kiểm tra độ dài trước khi truy cập phần tử đầu tiên hoặc phần tử cuối cùng.

### 2.3. Chỉ số hợp lệ và truy cập ngoài phạm vi

Với dãy có \(n>0\) số hạng, đánh chỉ số từ 0, chỉ số hợp lệ là:

\[
0\leq i<n.
\]

Chỉ số \(n\) không hợp lệ vì phần tử cuối có chỉ số \(n-1\).

Nếu đánh chỉ số từ 1, điều kiện hợp lệ là:

\[
1\leq i\leq n.
\]

Bảng sau minh họa cùng một dãy năm phần tử:

| Ý nghĩa | Đánh chỉ số từ 0 | Đánh chỉ số từ 1 |
|---|---:|---:|
| Số hạng đầu | \(a_0\) | \(a_1\) |
| Số hạng thứ hai | \(a_1\) | \(a_2\) |
| Số hạng cuối | \(a_4\) | \(a_5\) |
| Độ dài | 5 | 5 |
| Điều kiện chỉ số hợp lệ | \(0\leq i<5\) | \(1\leq i\leq5\) |

Độ dài không phụ thuộc quy ước đánh chỉ số.

## 3. Dãy vô hạn

Một **dãy vô hạn** có một số hạng cho mỗi chỉ số trong một tập chỉ số vô hạn, thường là:

\[
\mathbb{N}_0=\{0,1,2,\ldots\}
\]

hoặc:

\[
\mathbb{N}=\{1,2,3,\ldots\}.
\]

Ví dụ:

\[
a_n=n^2,\qquad n\in\mathbb{N}_0
\]

tạo thành dãy:

\[
0,1,4,9,16,25,\ldots
\]

Dãy này không có số hạng cuối. Với mỗi chỉ số \(n\), luôn tồn tại chỉ số lớn hơn \(n\), chẳng hạn \(n+1\).

### 3.1. Dãy bắt đầu từ chỉ số khác 0 hoặc 1

Không phải dãy nào cũng bắt đầu từ 0 hoặc 1. Một dãy có thể được xác định từ một chỉ số \(n_0\):

\[
(a_n)_{n\geq n_0}.
\]

Ví dụ:

\[
a_n=\frac{1}{n},\qquad n\geq1.
\]

Dãy là:

\[
1,\frac12,\frac13,\frac14,\ldots
\]

Một dãy trạng thái theo thời gian có thể bắt đầu tại thời điểm \(t=5\), khi đó các chỉ số là \(5,6,7,\ldots\). Khi viết định nghĩa, phải nêu rõ miền chỉ số thay vì ngầm hiểu luôn bắt đầu từ 0.

### 3.2. Mỗi dãy vô hạn có vô số số hạng, nhưng một số hạng vẫn hữu hạn

Dãy vô hạn không có nghĩa mỗi phần tử mang giá trị vô hạn. Chẳng hạn:

\[
a_n=\frac{1}{n+1},\qquad n\geq0
\]

có vô hạn số hạng, nhưng từng số hạng đều là một số thực hữu hạn.

Cần phân biệt:

- **Số lượng số hạng:** vô hạn.
- **Giá trị của một số hạng cụ thể:** được xác định bởi công thức tại chỉ số đó.
- **Tập giá trị:** có thể hữu hạn hoặc vô hạn, tùy dãy.

Ví dụ, dãy vô hạn:

\[
(1,1,1,1,\ldots)
\]

chỉ có một giá trị phân biệt là 1.

### 3.3. Dãy hữu hạn là một đoạn đầu của dãy vô hạn

Với dãy vô hạn \((a_n)_{n\geq0}\), ta có thể lấy \(n\) số hạng đầu để tạo thành dãy hữu hạn:

\[
(a_0,a_1,\ldots,a_{n-1}).
\]

Dãy hữu hạn này được gọi là **đoạn đầu độ dài \(n\)** hay tiền tố độ dài \(n\) của dãy vô hạn.

Ví dụ, với \(a_n=2^n\), năm số hạng đầu là:

\[
(1,2,4,8,16).
\]

Mỗi đoạn đầu là hữu hạn, dù dãy ban đầu vô hạn.

## 4. Hai quy ước đánh chỉ số thường gặp

Trong toán học và lập trình, hai quy ước phổ biến nhất là bắt đầu từ 1 và bắt đầu từ 0.

### 4.1. Chỉ số bắt đầu từ 1

Cách viết:

\[
a_1,a_2,\ldots,a_n.
\]

Thường gặp trong sách giáo khoa, ký hiệu dãy toán học và một số công thức tổng.

Ví dụ, cấp số cộng có số hạng tổng quát:

\[
a_n=a_1+(n-1)d,\qquad n\geq1.
\]

Ở đây \(a_1\) là số hạng đầu và \(d\) là công sai.

### 4.2. Chỉ số bắt đầu từ 0

Cách viết:

\[
a_0,a_1,\ldots,a_{n-1}.
\]

Thường gặp trong lập trình, mảng và các định nghĩa truy hồi.

Ví dụ, dãy lũy thừa của 2:

\[
a_n=2^n,\qquad n\geq0
\]

bắt đầu bằng \(a_0=1\).

### 4.3. Chuyển đổi giữa hai quy ước

Giả sử cùng một dãy được viết theo chỉ số từ 1 là \(a_1,a_2,\ldots\), và theo chỉ số từ 0 là \(b_0,b_1,\ldots\). Khi đó:

\[
\boxed{b_k=a_{k+1}\quad(k\geq0).}
\]

Ngược lại:

\[
\boxed{a_n=b_{n-1}\quad(n\geq1).}
\]

Ví dụ, nếu:

\[
a_n=3n+2,\qquad n\geq1,
\]

thì dãy bắt đầu:

\[
5,8,11,14,\ldots
\]

Theo chỉ số bắt đầu từ 0, cùng dãy được viết:

\[
b_k=3(k+1)+2=3k+5,\qquad k\geq0.
\]

Không được đổi chỉ số mà giữ nguyên công thức nếu công thức phụ thuộc vào vị trí.

### 4.4. Đổi chỉ số trong tổng

Nếu một dãy có các số hạng tương ứng, hai cách viết sau biểu diễn cùng tổng:

\[
\sum_{n=1}^{N}a_n
=
\sum_{k=0}^{N-1}a_{k+1}.
\]

Biến chỉ số \(n\) hoặc \(k\) chỉ là tên biến chạy; giới hạn và biểu thức số hạng mới quyết định các phần tử được cộng.

Đây là nguyên nhân cần đặc biệt cẩn thận khi chuyển công thức toán học sang vòng lặp trong chương trình.

## 5. Cách mô tả một dãy

Một dãy có thể được mô tả theo nhiều cách. Cách chọn phụ thuộc vào việc có công thức trực tiếp cho số hạng hay số hạng mới được xác định từ các số hạng trước.

### 5.1. Liệt kê các số hạng

Với dãy hữu hạn, có thể liệt kê toàn bộ:

\[
(3,6,9,12,15).
\]

Với dãy vô hạn, chỉ liệt kê một số hạng đầu và dùng dấu ba chấm:

\[
(3,6,9,12,15,\ldots).
\]

Dấu ba chấm chỉ gợi ý quy luật tiếp tục; nếu quy luật chưa rõ, cần nêu thêm công thức hoặc quy tắc sinh dãy.

### 5.2. Công thức tường minh

Một công thức tường minh cho phép tính trực tiếp \(a_n\) từ chỉ số \(n\), không cần tính toàn bộ các số hạng trước đó.

Ví dụ:

\[
a_n=5n-2,\qquad n\geq0.
\]

Ta tính được:

\[
a_{10}=5\cdot10-2=48
\]

mà không cần liệt kê \(a_0,a_1,\ldots,a_9\).

Một ví dụ khác:

\[
b_n=2^n,\qquad n\geq0.
\]

Số hạng tại chỉ số 20 là \(b_{20}=2^{20}\), có thể tính trực tiếp bằng lũy thừa.

### 5.3. Công thức truy hồi

Một **công thức truy hồi** xác định số hạng mới từ một hoặc nhiều số hạng trước đó. Để xác định duy nhất một dãy, công thức truy hồi cần có các giá trị ban đầu phù hợp.

Ví dụ:

\[
a_0=2,\qquad a_{n+1}=3a_n\quad(n\geq0).
\]

Ta tính lần lượt:

\[
a_0=2,\quad a_1=6,\quad a_2=18,\quad a_3=54,\ldots
\]

Công thức \(a_{n+1}=3a_n\) mà không có giá trị ban đầu thì chưa xác định được một dãy duy nhất.

### 5.4. Ví dụ dãy Fibonacci

Dãy Fibonacci được xác định bởi:

\[
F_0=0,\qquad F_1=1
\]

và:

\[
F_n=F_{n-1}+F_{n-2},\qquad n\geq2.
\]

Các số hạng đầu:

\[
0,1,1,2,3,5,8,13,21,\ldots
\]

Để tính một số hạng, ta cần hai số hạng đứng trước. Vì truy hồi phụ thuộc hai số hạng, cần cung cấp hai giá trị ban đầu.

### 5.5. So sánh công thức tường minh và truy hồi

| Tiêu chí | Tường minh | Truy hồi |
|---|---|---|
| Cách xác định | Tính trực tiếp từ chỉ số | Dựa trên số hạng trước |
| Giá trị ban đầu | Không cần nếu công thức đủ xác định | Cần đủ điều kiện ban đầu |
| Tính một số hạng xa | Thường trực tiếp | Có thể phải tính các số hạng trung gian |
| Ví dụ | \(a_n=2^n\) | \(a_0=1,\ a_{n+1}=2a_n\) |
| Ứng dụng | Tính trực tiếp, phân tích công thức | Mô phỏng, quy hoạch động, sinh trạng thái |

Hai cách mô tả có thể tương đương về mặt toán học. Chẳng hạn, truy hồi \(a_0=1,\ a_{n+1}=2a_n\) tạo ra cùng dãy với công thức tường minh \(a_n=2^n\).

## 6. Dãy bằng nhau, đoạn đầu và dãy con

### 6.1. Hai dãy bằng nhau

Hai dãy có cùng tập chỉ số được xem là bằng nhau nếu các số hạng tương ứng bằng nhau tại mọi chỉ số.

Với hai dãy \(a:I\to A\) và \(b:I\to A\):

\[
\boxed{
a=b\iff \forall i\in I,\ a_i=b_i.
}
\]

Đối với dãy hữu hạn, hai dãy bằng nhau phải có cùng độ dài và cùng giá trị ở từng vị trí.

Ví dụ:

\[
(1,3,5)=(1,3,5),
\]

nhưng:

\[
(1,3,5)\ne(5,3,1).
\]

Nếu hai dãy dùng hai quy ước chỉ số khác nhau, cần đổi chỉ số về cùng miền trước khi so sánh.

### 6.2. Đoạn đầu của một dãy

Với dãy:

\[
a=(a_0,a_1,\ldots,a_{n-1}),
\]

đoạn đầu độ dài \(k\), trong đó \(0\leq k\leq n\), là:

\[
(a_0,a_1,\ldots,a_{k-1}).
\]

- Khi \(k=0\), ta có dãy rỗng.
- Khi \(k=n\), ta có toàn bộ dãy.
- Khi \(0<k<n\), ta có một đoạn đầu thực sự ngắn hơn dãy ban đầu.

Ví dụ, với \(a=(4,7,2,9,5)\), đoạn đầu độ dài 3 là \((4,7,2)\).

### 6.3. Dãy con

Một **dãy con** được tạo bằng cách chọn một số vị trí theo thứ tự tăng dần, không bắt buộc các vị trí phải liên tiếp.

Với dãy \(a_0,a_1,a_2,\ldots\), chọn các chỉ số:

\[
i_0<i_1<i_2<\cdots
\]

thì dãy:

\[
(a_{i_0},a_{i_1},a_{i_2},\ldots)
\]

là một dãy con.

Ví dụ, từ:

\[
a=(2,5,7,5,9,4)
\]

ta có thể chọn các vị trí 0, 2, 4 để tạo dãy con:

\[
(2,7,9).
\]

Dãy con giữ thứ tự tương đối của các phần tử đã chọn. Nó không được hoán đổi vị trí.

### 6.4. Dãy con và đoạn con liên tiếp trong lập trình

Trong lập trình, cần phân biệt:

- **Dãy con (subsequence):** chọn các phần tử theo thứ tự, có thể bỏ qua phần tử ở giữa.
- **Đoạn con liên tiếp (subarray):** chọn các phần tử ở những chỉ số liên tiếp.

Với dãy \((2,5,7,5,9,4)\):

- \((2,7,9)\) là dãy con.
- \((5,7,5)\) là một đoạn con liên tiếp.
- \((2,7,5)\) là dãy con nhưng không phải đoạn con liên tiếp.

Sự phân biệt này rất quan trọng trong bài toán tìm dãy con tăng dài nhất, tổng lớn nhất của đoạn liên tiếp và xử lý chuỗi.

## 7. Ký hiệu tổng trên dãy

Dãy là một danh sách có thứ tự; khi cộng các số hạng, ta dùng ký hiệu tổng Sigma:

\[
\sum_{i=m}^{n}a_i.
\]

Ký hiệu này có nghĩa là cộng các số hạng \(a_i\) khi chỉ số \(i\) chạy từ \(m\) đến \(n\), bao gồm cả hai đầu mút.

Ví dụ:

\[
\sum_{i=1}^{4}i=1+2+3+4=10.
\]

Với dãy đánh chỉ số từ 0:

\[
\sum_{i=0}^{3}2^i=1+2+4+8=15.
\]

### 7.1. Tổng của dãy hữu hạn

Với dãy \(a_1,\ldots,a_n\), tổng của toàn bộ dãy là:

\[
S=\sum_{i=1}^{n}a_i.
\]

Nếu dùng chỉ số từ 0:

\[
S=\sum_{i=0}^{n-1}a_i.
\]

Hai công thức cộng cùng \(n\) số hạng nếu cách đánh chỉ số được chuyển đổi chính xác.

### 7.2. Tổng rỗng

Nếu cận dưới lớn hơn cận trên, không có số hạng nào được cộng. Theo quy ước:

\[
\sum_{i=m}^{n}a_i=0\qquad\text{khi }m>n.
\]

Đây gọi là **tổng rỗng**. Quy ước này phù hợp với vai trò của 0 là phần tử trung hòa của phép cộng.

Ví dụ:

\[
\sum_{i=1}^{0}a_i=0.
\]

Trong chương trình, vòng lặp không chạy lần nào cũng tạo ra tổng 0 nếu biến tích lũy được khởi tạo bằng 0.

### 7.3. Tổng riêng phần của dãy vô hạn

Với dãy vô hạn \((a_n)\), ta có thể xét tổng của \(n\) số hạng đầu:

\[
S_n=\sum_{i=0}^{n-1}a_i.
\]

Dãy \((S_n)\) được gọi là **dãy tổng riêng phần**.

Ví dụ, với \(a_n=1\) cho mọi \(n\geq0\):

\[
S_n=\sum_{i=0}^{n-1}1=n.
\]

Dãy tổng riêng phần là:

\[
0,1,2,3,4,\ldots
\]

trong đó \(S_0=0\), \(S_1=1\), \(S_2=2\), v.v.

Một dãy vô hạn không tự động có một tổng hữu hạn. Muốn nói về tổng vô hạn hoặc chuỗi hội tụ, cần nghiên cứu giới hạn của dãy tổng riêng phần; đây là vấn đề riêng với việc chỉ định nghĩa dãy số hạng.

## 8. Dãy trong thuật toán và cấu trúc dữ liệu

### 8.1. Mảng có chỉ số từ 0

Nhiều ngôn ngữ lập trình đánh chỉ số mảng từ 0. Với mảng có \(n\) phần tử:

- Phần tử đầu có chỉ số 0.
- Phần tử cuối có chỉ số \(n-1\).
- Điều kiện hợp lệ là \(0\leq i<n\).

Ví dụ Python:

~~~python
values = [7, 4, 9, 4, 2]

n = len(values)
for i in range(n):
    print(i, values[i])
~~~

Vòng lặp range(n) tạo các chỉ số 0 đến \(n-1\). Khi \(n=0\), vòng lặp không chạy, nên không truy cập phần tử ngoài phạm vi.

### 8.2. Duyệt từ 1 trong mô hình toán học

Nếu công thức toán học dùng \(a_1,\ldots,a_n\), có thể chuyển sang mảng 0-based bằng:

\[
\text{values}[i]=a_{i+1}.
\]

Ví dụ Python:

~~~python
# Mathematical terms: a_1, a_2, ..., a_n
values = [5, 8, 11, 14, 17]

# values[0] represents a_1
for i in range(len(values)):
    mathematical_index = i + 1
    print(mathematical_index, values[i])
~~~

Tên biến mathematical_index làm rõ chỉ số theo công thức toán học, tránh nhầm với chỉ số mảng.

### 8.3. Lỗi lệch một đơn vị

Một lỗi phổ biến là nhầm số lượng phần tử với chỉ số cuối cùng.

Với mảng dài \(n=5\), chỉ số hợp lệ là 0, 1, 2, 3, 4. Vòng lặp sau sẽ bỏ qua phần tử đầu và cố truy cập chỉ số 5 ở lượt cuối:

~~~python
for i in range(1, n + 1):
    print(values[i])
~~~

Cách đúng nếu muốn duyệt toàn bộ mảng:

~~~python
for i in range(n):
    print(values[i])
~~~

Nếu muốn duyệt chỉ số toán học từ 1 đến \(n\), dùng:

~~~python
for i in range(1, n + 1):
    print(values[i - 1])
~~~

### 8.4. Dãy trạng thái theo thời gian

Một thuật toán lặp có thể tạo ra dãy trạng thái:

\[
x_0,x_1,x_2,\ldots
\]

trong đó \(x_0\) là trạng thái ban đầu, \(x_1\) là trạng thái sau lần cập nhật đầu tiên, v.v.

Nếu quy tắc chuyển trạng thái là:

\[
x_{n+1}=F(x_n),
\]

thì đây là một dãy xác định bằng truy hồi. Dãy này giúp mô tả quá trình thực thi và chứng minh tính chất của thuật toán theo từng bước.

Ví dụ, số lượng phần tử trong một hàng đợi có thể được ghi thành dãy \(q_0,q_1,\ldots\), mỗi số hạng là số phần tử sau một thao tác. Chỉ số là số bước đã thực hiện, không nhất thiết là vị trí phần tử trong hàng đợi.

## 9. Chỉ số và chứng minh bằng quy nạp

Dãy thường được định nghĩa trên các số nguyên không âm hoặc số nguyên dương, nên quy nạp toán học là công cụ tự nhiên để chứng minh một mệnh đề đúng với mọi số hạng.

Ví dụ, xét dãy:

\[
a_n=2n+1,\qquad n\geq0.
\]

Ta muốn chứng minh mọi số hạng đều là số lẻ.

- **Cơ sở:** với \(n=0\), \(a_0=1\), là số lẻ.
- **Bước quy nạp:** giả sử \(a_n=2n+1\). Khi đó:
  \[
  a_{n+1}=2(n+1)+1=2n+3=a_n+2.
  \]
  Tổng của một số lẻ và 2 vẫn là số lẻ.

Do đó mọi số hạng \(a_n\) đều là số lẻ.

### 9.1. Quy nạp và chỉ số bắt đầu

Nếu dãy bắt đầu từ \(n=0\), cơ sở quy nạp thường là \(n=0\). Nếu dãy bắt đầu từ \(n=1\), cơ sở thường là \(n=1\).

Ví dụ, dãy Fibonacci dùng hai giá trị ban đầu \(F_0,F_1\) và truy hồi bắt đầu từ \(n=2\). Khi chứng minh mệnh đề về Fibonacci, cần chọn cơ sở đủ để bao phủ số lượng giá trị ban đầu mà truy hồi sử dụng.

Đây là lý do miền chỉ số phải được ghi rõ trong định nghĩa dãy và trong phát biểu định lý.

## 10. Quy trình đọc và xây dựng một dãy

Khi gặp một bài toán về dãy, có thể làm theo các bước:

1. **Xác định tập giá trị:** các số hạng thuộc số nguyên, số thực, ký tự, trạng thái hay tập đối tượng nào?
2. **Xác định miền chỉ số:** bắt đầu từ 0, 1 hay một chỉ số \(n_0\); dãy hữu hạn hay vô hạn?
3. **Xác định độ dài nếu hữu hạn:** nếu có \(n\) số hạng, đánh chỉ số từ 0 thì chỉ số cuối là \(n-1\).
4. **Đọc cách định nghĩa:** dãy được liệt kê, cho bằng công thức tường minh hay truy hồi?
5. **Kiểm tra dữ liệu ban đầu:** với truy hồi, đã có đủ số hạng ban đầu chưa?
6. **Tính một vài số hạng:** thay chỉ số vào công thức hoặc áp dụng truy hồi theo đúng thứ tự.
7. **Kiểm tra quy ước chỉ số:** khi chuyển sang mảng hoặc vòng lặp, ánh xạ chỉ số toán học sang chỉ số chương trình.
8. **Phân biệt thao tác:** đoạn đầu, dãy con và đoạn con liên tiếp có ý nghĩa khác nhau.
9. **Khi tính tổng:** ghi rõ cận dưới, cận trên và số hạng nào được bao gồm.

Ví dụ, nếu đề bài cho \(a_n=3n+1\) với \(0\leq n<4\), thì tập chỉ số là \(\{0,1,2,3\}\), độ dài bằng 4 và dãy là:

\[
(1,4,7,10).
\]

Không có số hạng \(a_4\) trong dãy hữu hạn được chỉ định, dù công thức có thể tính giá trị \(a_4\) nếu mở rộng miền.

## 11. Những nhầm lẫn thường gặp

**Nhầm chỉ số với giá trị số hạng.** Trong \(a_3=10\), số 3 là chỉ số; số 10 là giá trị số hạng.

**Nhầm độ dài với chỉ số cuối.** Dãy 5 phần tử đánh chỉ số từ 0 có chỉ số cuối bằng 4, không phải 5.

**Cho rằng dãy và tập hợp giống nhau.** Dãy giữ thứ tự và số lần lặp; tập hợp không giữ hai thông tin đó.

**Cho rằng dãy vô hạn phải có vô hạn giá trị phân biệt.** Dãy hằng \(1,1,1,\ldots\) có vô hạn số hạng nhưng chỉ một giá trị phân biệt.

**Dùng dấu ba chấm khi quy luật chưa rõ.** Dấu ba chấm không thay thế định nghĩa; cần cho công thức hoặc quy tắc sinh dãy khi có thể có nhiều cách tiếp tục.

**Viết truy hồi nhưng thiếu điều kiện ban đầu.** Một công thức phụ thuộc số hạng trước thường cần đủ số hạng ban đầu để xác định duy nhất dãy.

**Chuyển từ 1-based sang 0-based mà không đổi công thức.** Nếu \(a_n\) bắt đầu từ 1, mảng 0-based cần ánh xạ \(\text{values}[i]=a_{i+1}\).

**Dùng điều kiện vòng lặp sai.** Với mảng 0-based dài \(n\), điều kiện \(i<n\) an toàn hơn \(i\leq n\).

**Nhầm dãy con với đoạn con liên tiếp.** Dãy con được phép bỏ qua vị trí ở giữa; đoạn con liên tiếp thì không.

**Cho rằng dãy vô hạn luôn có tổng hữu hạn.** Tổng riêng phần tạo thành một dãy mới; tổng vô hạn cần xét giới hạn của dãy tổng riêng phần.

## 12. Bài tập tự kiểm tra

**Bài 1 — Đọc chỉ số.** Cho dãy \(a_n=2n+3\) với \(0\leq n\leq4\). Viết toàn bộ dãy, cho biết độ dài và chỉ số cuối.

**Bài 2 — Chuyển quy ước.** Dãy được cho bởi \(b_n=4n-1\), \(n\geq1\). Viết ba số hạng đầu. Viết lại cùng dãy bằng chỉ số bắt đầu từ 0.

**Bài 3 — Dãy hữu hạn hay vô hạn.** Phân loại các mô tả sau:
- \(a_n=n^2\), \(n\geq0\).
- \((3,6,9,12)\).
- \(c_n=1\), \(n\geq0\).
- Dãy rỗng.

**Bài 4 — Dãy không phải tập hợp.** Giải thích vì sao \((1,2,1)\) khác \((1,1,2)\), dù hai dãy có cùng tập giá trị.

**Bài 5 — Truy hồi.** Cho \(a_0=3\), \(a_{n+1}=2a_n+1\). Tính \(a_1,a_2,a_3\).

**Bài 6 — Fibonacci.** Cho \(F_0=0,F_1=1\) và \(F_n=F_{n-1}+F_{n-2}\) với \(n\geq2\). Tính \(F_2,F_3,F_4,F_5,F_6\).

**Bài 7 — Dãy con.** Cho \(a=(4,7,2,9,5,8)\). Dãy \((4,2,5)\) có phải dãy con không? Có phải đoạn con liên tiếp không? Giải thích.

**Bài 8 — Tổng hữu hạn.** Tính:

\[
\sum_{i=0}^{4}(i+1).
\]

**Bài 9 — Tổng rỗng.** Theo quy ước tổng rỗng, giá trị của \(\sum_{i=3}^{2}a_i\) là bao nhiêu? Vì sao?

**Bài 10 — Chỉ số mảng.** Một mảng có 8 phần tử và đánh chỉ số từ 0. Chỉ số hợp lệ nhỏ nhất và lớn nhất là bao nhiêu? Điều kiện tổng quát để truy cập hợp lệ là gì?

**Bài 11 — Ánh xạ chỉ số.** Dãy toán học có \(a_1=10,a_2=20,a_3=30\). Nếu lưu trong mảng 0-based, các phần tử được đặt ở chỉ số nào?

**Bài 12 — Chứng minh theo chỉ số.** Với \(a_n=5n\), \(n\geq0\), giải thích vì sao mọi số hạng đều chia hết cho 5.

**Đáp án gợi ý:**

1. Dãy là \((3,5,7,9,11)\), độ dài 5, chỉ số cuối là 4.
2. Ba số hạng đầu là 3, 7, 11. Đổi chỉ số \(k=n-1\), ta có \(c_k=b_{k+1}=4k+3\), \(k\geq0\).
3. Dãy \(n^2\) là vô hạn; \((3,6,9,12)\) là hữu hạn độ dài 4; dãy hằng \(c_n=1\) là vô hạn; dãy rỗng là hữu hạn độ dài 0.
4. Vì số hạng ở từng vị trí khác nhau: chỉ số 1 của dãy thứ nhất là 2, còn chỉ số 1 của dãy thứ hai là 1.
5. \(a_1=7\), \(a_2=15\), \(a_3=31\).
6. \(F_2=1,F_3=2,F_4=3,F_5=5,F_6=8\).
7. Có. Chọn các vị trí 0, 2, 4 để được \((4,2,5)\). Không phải đoạn con liên tiếp vì các chỉ số được chọn không liên tiếp.
8. \(1+2+3+4+5=15\).
9. Bằng 0 vì cận dưới lớn hơn cận trên nên không có số hạng nào được cộng.
10. Chỉ số nhỏ nhất là 0, lớn nhất là 7; điều kiện hợp lệ là \(0\leq i<8\).
11. values[0] = 10, values[1] = 20, values[2] = 30.
12. Với mọi \(n\geq0\), \(a_n=5n\) là bội của 5 theo định nghĩa chia hết.

## 13. Kết luận học tập

Dãy là một hàm trên tập chỉ số, nên việc xác định miền chỉ số là một phần của định nghĩa. Dãy hữu hạn có độ dài xác định, dãy vô hạn không có số hạng cuối, và dãy rỗng có độ dài 0. Dãy giữ thứ tự và số lần xuất hiện của các giá trị, vì vậy không thể xem nó như một tập hợp.

Chỉ số có thể bắt đầu từ 0, từ 1 hoặc từ một giá trị khác được nêu rõ. Khi chuyển đổi quy ước, phải đổi cả chỉ số lẫn công thức để giữ nguyên số hạng tương ứng. Công thức tường minh cho phép tính trực tiếp; công thức truy hồi cần dữ liệu ban đầu và quy tắc sinh số hạng mới.

Trong khoa học máy tính, hiểu đúng độ dài, chỉ số hợp lệ, đoạn đầu, dãy con và tổng trên dãy giúp thiết kế vòng lặp và xử lý mảng chính xác. Khi đọc hoặc xây dựng một dãy, hãy ghi rõ tập giá trị, miền chỉ số, cách xác định số hạng và quy ước đánh chỉ số trước khi thực hiện phép tính.
