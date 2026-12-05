# Phân tích quicksort ngẫu nhiên bằng số cặp phần tử được so sánh

Quicksort ngẫu nhiên chọn pivot ngẫu nhiên trong mỗi đoạn đang xử lý, phân hoạch các phần tử nhỏ hơn và lớn hơn pivot sang hai phía, rồi đệ quy sắp xếp hai phía. Một lần phân hoạch có thể so sánh pivot với nhiều phần tử, nên đếm trực tiếp số phép so sánh theo các lời gọi đệ quy đôi khi khá rối. Một cách phân tích gọn hơn là hỏi: **với hai khóa bất kỳ, xác suất chúng bị so sánh với nhau là bao nhiêu?**

Giả sử các khóa phân biệt và được xếp theo thứ hạng tăng dần z_1 < z_2 < ... < z_n. Cặp z_i và z_j, với i < j, chỉ được so sánh nếu một trong hai đầu mút trở thành pivot đầu tiên được chọn trong đoạn thứ hạng từ i đến j. Vì pivot được chọn đều, xác suất cặp đó được so sánh là 2/(j-i+1). Cộng xác suất trên mọi cặp cho ta số phép so sánh kỳ vọng chính xác:

~~~text
E[C_n] = 2(n + 1)H_n - 4n
~~~

Trong đó H_n = 1 + 1/2 + ... + 1/n là số điều hòa thứ n. Vì H_n = ln(n) + O(1), số phép so sánh kỳ vọng là Theta(n log n), dù trường hợp xấu nhất của quicksort vẫn là Theta(n^2).

Bài học thuộc chương **Thuật toán ngẫu nhiên** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài này tập trung vào cách dùng biến chỉ thị và số cặp được so sánh để phân tích thời gian kỳ vọng của một thuật toán ngẫu nhiên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả cách quicksort ngẫu nhiên chọn pivot và phân hoạch.
- Định nghĩa biến chỉ thị cho sự kiện hai khóa được so sánh.
- Chứng minh xác suất một cặp khóa được so sánh là 2/(j-i+1).
- Dùng tính tuyến tính của kỳ vọng để tính tổng số phép so sánh kỳ vọng.
- Suy ra công thức chính xác và cận tiệm cận Theta(n log n).
- Phân biệt số phép so sánh kỳ vọng với trường hợp xấu nhất và độ sâu đệ quy.
- Nhận biết giả định về khóa phân biệt, cách chọn pivot và mô hình đếm phép so sánh.

## 1. Quicksort ngẫu nhiên hoạt động như thế nào?

Quicksort sắp xếp một dãy bằng cách chọn một phần tử làm pivot, phân hoạch dãy thành các phần tử nhỏ hơn pivot và lớn hơn pivot, rồi đệ quy sắp xếp hai phần.

Quicksort ngẫu nhiên chọn pivot bằng một phép lấy mẫu đều từ đoạn hiện tại. Mỗi lần gọi đệ quy có thể chọn một pivot khác nhau, tùy kết quả ngẫu nhiên.

~~~text
randomized_quicksort(A, low, high):
    if low >= high:
        return

    p = uniformly_random_index(low, high)
    swap(A[p], A[high])

    q = partition(A, low, high)
    randomized_quicksort(A, low, q - 1)
    randomized_quicksort(A, q + 1, high)
~~~

Giả mã giả định partition đặt pivot về vị trí cuối cùng q và phân chia các phần tử còn lại theo khóa. Một lần phân hoạch đoạn có k phần tử thường thực hiện k-1 phép so sánh giữa pivot và các phần tử còn lại.

### Vì sao chọn pivot ngẫu nhiên?

Nếu luôn chọn phần tử đầu hoặc cuối làm pivot, đầu vào đã có thứ tự tăng hoặc giảm có thể tạo ra các phân hoạch rất lệch. Khi đó một phía có (n-1) phần tử, phía kia rỗng, và tổng số phép so sánh có thể là:

\[
(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2
=\Theta(n^2)
\]

Chọn pivot ngẫu nhiên làm cho thứ tự đầu vào cố định không còn quyết định trực tiếp pivot ở mỗi bước. Nó tạo ra bảo đảm kỳ vọng tốt đối với mọi đầu vào cố định có các khóa phân biệt.

### Mô hình được phân tích

Trong bài này, ta giả định:

- Có n khóa phân biệt.
- Mỗi lần gọi quicksort trên một đoạn không rỗng chọn đều một pivot trong đoạn đó.
- Phép phân hoạch so sánh pivot với từng phần tử khác trong đoạn đúng một lần.
- Chi phí đang đếm là số phép so sánh giữa các khóa.

Các giả định này cho phép biểu diễn tổng số phép so sánh bằng tổng các biến chỉ thị theo cặp. Các triển khai xử lý khóa trùng hoặc dùng sơ đồ phân hoạch khác cần điều chỉnh mô hình đếm.

## 2. Xếp hạng các khóa để phân tích

Ta không cần biết giá trị cụ thể của các khóa. Chỉ cần xếp chúng theo thứ tự tăng dần:

\[
z_1<z_2<\cdots<z_n
\]

Chỉ số i là thứ hạng của khóa (z_i). Ví dụ, với đầu vào:

~~~text
[42, 17, 31, 8, 25]
~~~

Thứ tự tăng dần là:

~~~text
z1=8, z2=17, z3=25, z4=31, z5=42
~~~

Quicksort có thể nhận các giá trị theo bất kỳ thứ tự ban đầu nào. Tuy nhiên, khi phân tích số cặp so sánh, ta gắn nhãn cho mỗi khóa theo thứ hạng và chỉ quan tâm quan hệ thứ tự.

Có:

\[
\binom n2=\frac{n(n-1)}2
\]

cặp khóa phân biệt. Mỗi cặp có thể được so sánh tối đa một lần trong quicksort chuẩn: sau khi hai khóa bị tách sang hai phân đoạn khác nhau, chúng không còn nằm trong cùng một lời gọi đệ quy.

## 3. Khi nào hai khóa được so sánh?

Xét cặp (z_i,z_j) với (i<j). Xem đoạn thứ hạng:

\[
I_{ij}=\{z_i,z_{i+1},\ldots,z_j\}
\]

Trong quá trình quicksort, các khóa trong đoạn này ban đầu còn nằm trong cùng một đoạn con cho đến khi một pivot thuộc đoạn (I_{ij}) được chọn.

Có ba khả năng:

1. Phần tử đầu tiên được chọn làm pivot trong (I_{ij}) là (z_i).
2. Phần tử đầu tiên được chọn làm pivot trong (I_{ij}) là (z_j).
3. Phần tử đầu tiên được chọn làm pivot trong (I_{ij}) là một khóa nằm giữa (z_i) và (z_j).

Nếu trường hợp 1 xảy ra, pivot là (z_i). Vì (z_j>z_i), cả hai nằm trong cùng đoạn trước khi phân hoạch, và phép phân hoạch so sánh pivot (z_i) với (z_j). Cặp được so sánh.

Nếu trường hợp 2 xảy ra, pivot là (z_j). Tương tự, (z_i) được so sánh với pivot (z_j).

Nếu trường hợp 3 xảy ra, pivot (z_k) với (i<k<j). Phân hoạch đặt (z_i) về một phía và (z_j) về phía còn lại. Sau đó chúng thuộc hai lời gọi đệ quy khác nhau, nên không bao giờ được so sánh với nhau.

Do đó:

\[
\boxed{z_i\text{ và }z_j\text{ được so sánh}
\iff
\text{pivot đầu tiên chọn trong }I_{ij}
\text{ là }z_i\text{ hoặc }z_j}
\]

### Minh họa với một cặp

Giả sử xét (z_2) và (z_5). Đoạn liên quan là:

~~~text
z2, z3, z4, z5
~~~

- Nếu z3 hoặc z4 được chọn đầu tiên, hai khóa z2 và z5 bị tách về hai phía, nên không được so sánh với nhau.
- Nếu z2 được chọn đầu tiên, phép phân hoạch so sánh z2 với z5.
- Nếu z5 được chọn đầu tiên, phép phân hoạch so sánh z5 với z2.

Vì vậy xác suất cặp này được so sánh là (2/4=1/2).

## 4. Xác suất một cặp được so sánh

Đoạn I_ij có đúng j-i+1 khóa. Do mỗi pivot được chọn đều trong đoạn hiện tại, phần tử đầu tiên được chọn làm pivot trong tập I_ij là đều trên các khóa của tập này. Có hai kết quả thuận lợi để cặp z_i và z_j được so sánh: chọn z_i đầu tiên hoặc chọn z_j đầu tiên.

Có thể lý giải tính đều bằng cách gán cho mỗi khóa một số ưu tiên ngẫu nhiên liên tục, độc lập và cùng phân bố. Trong một đoạn hiện tại, phần tử có ưu tiên nhỏ nhất được chọn làm pivot. Khi một pivot nằm ngoài I_ij được chọn, nó không tách các khóa trong I_ij; tất cả các khóa đó tiếp tục nằm trong cùng một đoạn con.

Xét riêng các ưu tiên của các khóa trong I_ij. Vì chúng độc lập và cùng phân bố liên tục, mỗi khóa có xác suất như nhau để có ưu tiên nhỏ nhất. Do có j-i+1 khóa, xác suất mỗi khóa là phần tử đầu tiên được chọn trong tập này bằng 1/(j-i+1). Cộng hai trường hợp đầu mút cho xác suất 2/(j-i+1).

Vì vậy, xác suất cặp này được so sánh là:

~~~text
P(z_i và z_j được so sánh) = 2 / (j - i + 1)
~~~

Xác suất này chỉ phụ thuộc khoảng cách thứ hạng j-i. Hai khóa gần nhau có xác suất được so sánh cao hơn hai khóa cách xa nhau.

### Ví dụ xác suất theo khoảng cách

| Khoảng cách j-i | Số khóa trong đoạn I_ij | Xác suất được so sánh |
| ---: | ---: | ---: |
| 1 | 2 | 2/2 = 1 |
| 2 | 3 | 2/3 |
| 3 | 4 | 2/4 = 1/2 |
| 4 | 5 | 2/5 |
| n-1 | n | 2/n |

Hai khóa có thứ hạng liền kề luôn được so sánh: không có khóa nào nằm giữa để có thể làm pivot tách chúng trước. Với hai khóa ở hai đầu dãy, chỉ có xác suất 2/n chúng được so sánh.

## 5. Biến chỉ thị cho từng cặp

Để cộng số phép so sánh, ta định nghĩa biến chỉ thị cho mỗi cặp khóa.

Với 1 ≤ i < j ≤ n, đặt:

~~~text
X_ij = 1, nếu z_i và z_j được so sánh
X_ij = 0, nếu không được so sánh
~~~

Mỗi biến chỉ thị chỉ nhận hai giá trị 0 và 1. Tổng số phép so sánh giữa các khóa là:

~~~text
C_n = sum(X_ij), với mọi cặp 1 ≤ i < j ≤ n
~~~

Vì mỗi cặp được so sánh tối đa một lần, tổng này đếm đúng số phép so sánh của quicksort theo mô hình đã nêu.

Kỳ vọng của biến chỉ thị bằng xác suất biến đó nhận giá trị 1:

~~~text
E[X_ij] = P(X_ij = 1) = 2 / (j - i + 1)
~~~

### Tính tuyến tính của kỳ vọng

Lấy kỳ vọng hai vế của tổng biến chỉ thị:

~~~text
E[C_n] = E[sum(X_ij)] = sum(E[X_ij])
~~~

Ta được phép đổi kỳ vọng của tổng thành tổng các kỳ vọng nhờ tính tuyến tính của kỳ vọng. Không cần các biến X_ij độc lập với nhau. Trong quicksort, các sự kiện so sánh giữa những cặp khác nhau thường phụ thuộc lẫn nhau, nhưng điều đó không ảnh hưởng đến phép cộng kỳ vọng.

Thay công thức xác suất vào:

~~~text
E[C_n] = sum over 1 ≤ i < j ≤ n of 2 / (j - i + 1)
~~~

Đây là biểu thức tổng quát trước khi rút gọn bằng số điều hòa.

## 6. Cộng theo khoảng cách thứ hạng

Ta đã có một số hạng cho mỗi cặp. Nhiều cặp có cùng khoảng cách thứ hạng d = j-i và do đó có cùng xác suất được so sánh.

Với khoảng cách d, các cặp là (z_1,z_(1+d)), (z_2,z_(2+d)), ..., (z_(n-d),z_n). Có đúng n-d cặp.

Vì mỗi cặp ở khoảng cách d được so sánh với xác suất 2/(d+1), đóng góp kỳ vọng của tất cả cặp ở khoảng cách đó là:

~~~text
(n - d) * 2/(d + 1)
~~~

Cộng trên mọi khoảng cách d từ 1 đến n-1:

~~~text
E[C_n] = 2 * sum_{d=1}^{n-1} (n - d)/(d + 1)
~~~

Đặt r = d+1. Khi d chạy từ 1 đến n-1, r chạy từ 2 đến n:

~~~text
E[C_n] = 2 * sum_{r=2}^{n} (n + 1 - r)/r

     = 2 * [(n + 1) * sum_{r=2}^{n} 1/r - sum_{r=2}^{n} 1]

     = 2 * [(n + 1) * (H_n - 1) - (n - 1)]

     = 2(n + 1)H_n - 4n
~~~

Trong đó H_n là số điều hòa:

~~~text
H_n = 1 + 1/2 + 1/3 + ... + 1/n
~~~

Vậy số phép so sánh kỳ vọng chính xác của quicksort ngẫu nhiên trên n khóa phân biệt, theo mô hình đã nêu, là:

~~~text
E[C_n] = 2(n + 1)H_n - 4n
~~~

## 7. Từ số điều hòa đến cận tiệm cận

Số điều hòa có xấp xỉ:

~~~text
H_n = ln(n) + gamma + O(1/n)
~~~

Trong đó gamma là hằng số Euler–Mascheroni. Thay vào công thức kỳ vọng:

~~~text
E[C_n] = 2(n + 1)H_n - 4n
       = 2n ln(n) + O(n)
       = Theta(n log n)
~~~

Nếu dùng log cơ số 2, hệ số của hạng dẫn đầu là 2 ln(2):

~~~text
E[C_n] = 2 ln(2) * n * log_2(n) + O(n)
       ≈ 1.386 * n * log_2(n) + O(n)
~~~

Kết quả này cho biết số phép so sánh kỳ vọng tăng theo n log n. Nó cũng cho hệ số dẫn đầu cụ thể trong mô hình đếm cặp, hữu ích khi so sánh với các phép đo thực nghiệm.

## 8. Kiểm tra kết quả bằng hệ thức truy hồi

Có thể suy ra cùng kết quả bằng cách xét vị trí pivot đầu tiên. Gọi c_n = E[C_n] là số phép so sánh kỳ vọng trên n khóa phân biệt, với c_0 = c_1 = 0.

Lần phân hoạch đầu tiên so sánh pivot với n-1 khóa còn lại. Vì pivot được chọn đều, số khóa ở bên trái có thể là r với xác suất 1/n, trong đó r chạy từ 0 đến n-1. Bên phải có n-1-r khóa.

Do đó:

~~~text
c_n = (n - 1) + (1/n) *
      sum_{r=0}^{n-1} (c_r + c_(n-1-r))
~~~

Hai tổng con có cùng miền chỉ số, nên:

~~~text
c_n = (n - 1) + (2/n) * sum_{r=0}^{n-1} c_r
~~~

Giải hệ thức này với c_0 = c_1 = 0 thu được:

~~~text
c_n = 2(n + 1)H_n - 4n
~~~

Phương pháp theo cặp và phương pháp truy hồi là hai cách nhìn khác nhau:

- Phân tích theo cặp giải thích vì sao một cặp có xác suất được so sánh cụ thể.
- Hệ thức truy hồi chia bài toán theo kích thước hai phân đoạn sau pivot.

Cả hai cho cùng công thức, giúp kiểm tra kết quả và hiểu sâu hơn cấu trúc của quicksort.

## 9. Ví dụ tính tay với n nhỏ

### Hai khóa

Với n=2, chỉ có một cặp (z_1,z_2). Hai khóa luôn được so sánh vì pivot đầu tiên phải là một trong hai khóa:

~~~text
P(X_12 = 1) = 2/2 = 1
E[C_2] = 1
~~~

Công thức số điều hòa cũng cho:

~~~text
2(2 + 1)H_2 - 4*2 = 6*(3/2) - 8 = 1
~~~

### Ba khóa

Với n=3:

- Hai cặp kề nhau (z_1,z_2) và (z_2,z_3) mỗi cặp được so sánh chắc chắn.
- Cặp (z_1,z_3) có xác suất được so sánh là 2/3.

Do đó:

~~~text
E[C_3] = 1 + 1 + 2/3 = 8/3
~~~

Có thể kiểm tra bằng pivot đầu tiên: nếu pivot là z_2, chỉ có 2 phép so sánh; nếu pivot là z_1 hoặc z_3, có 3 phép so sánh. Mỗi trường hợp có xác suất 1/3:

~~~text
E[C_3] = (2 + 3 + 3)/3 = 8/3
~~~

### Bốn khóa

Với n=4, có ba cặp kề nhau, hai cặp cách nhau hai bậc và một cặp ở hai đầu:

~~~text
E[C_4] = 3*(1) + 2*(2/3) + 1*(1/2)
       = 29/6
       ≈ 4.833
~~~

Ví dụ này cho thấy không phải mọi cặp đều có cùng xác suất được so sánh. Cặp càng xa nhau theo thứ hạng thì xác suất càng nhỏ.

## 10. Kỳ vọng tốt không xóa trường hợp xấu nhất

Công thức 2(n+1)H_n - 4n là kỳ vọng trên các lựa chọn pivot ngẫu nhiên. Nó không phải số phép so sánh trong mọi lần chạy.

Nếu các pivot liên tiếp đều là phần tử nhỏ nhất hoặc lớn nhất của đoạn hiện tại, phân hoạch luôn lệch. Một nhánh có n-1 phần tử, nhánh kia rỗng. Khi đó số phép so sánh là:

~~~text
C_worst(n) = (n - 1) + (n - 2) + ... + 1
           = n(n - 1)/2
           = Theta(n^2)
~~~

Kết quả này vẫn có thể xảy ra với quicksort ngẫu nhiên; chỉ là các chuỗi lựa chọn pivot tạo ra phân hoạch cực lệch có xác suất thấp. Vì vậy cần phân biệt:

- **Worst-case:** số phép so sánh lớn nhất trên mọi kết quả ngẫu nhiên có thể xảy ra, là Theta(n^2).
- **Expected:** trung bình theo các lựa chọn pivot ngẫu nhiên, là Theta(n log n).
- **Best-case:** khi các pivot chia gần cân bằng ở mỗi mức, số phép so sánh là Theta(n log n).

Không nên mô tả quicksort ngẫu nhiên là có thời gian O(n log n) trong mọi lần chạy. Bảo đảm chuẩn là kỳ vọng O(n log n) cho số phép so sánh trên đầu vào cố định có khóa phân biệt.

## 11. Đầu vào cố định và nguồn ngẫu nhiên

Giả sử đầu vào đã được cố định trước khi thuật toán sinh các lựa chọn pivot. Vì mỗi đoạn chọn đều một pivot, thứ hạng pivot đầu tiên trong mọi tập con còn chung đoạn là đều. Do đó công thức kỳ vọng không phụ thuộc thứ tự ban đầu của các khóa phân biệt.

Điều này khác với việc dùng quicksort xác định, luôn chọn một vị trí cố định làm pivot, rồi giả định đầu vào là một hoán vị ngẫu nhiên. Hai cách có thể cho phân tích kỳ vọng tương tự trong một số mô hình, nhưng nguồn ngẫu nhiên khác nhau:

- Quicksort ngẫu nhiên: đầu vào có thể cố định; thuật toán ngẫu nhiên hóa lựa chọn pivot.
- Quicksort xác định trên hoán vị ngẫu nhiên: thuật toán cố định; giả định thứ tự đầu vào được lấy ngẫu nhiên.

Nếu một đối thủ biết trước toàn bộ kết quả ngẫu nhiên và có thể chọn đầu vào thích ứng theo chúng, mô hình phân tích có thể khác. Bảo đảm thông thường xét đầu vào cố định hoặc đối thủ không biết trước các lựa chọn ngẫu nhiên tương lai.

### Chọn pivot có đều thật sự không?

Để dùng xác suất 2/(j-i+1), pivot phải được chọn đều trong đoạn hiện tại. Nếu bộ sinh số ngẫu nhiên bị lệch, chỉ lấy mẫu từ một tập con, hoặc tái sử dụng một vị trí cố định, xác suất của từng khóa không còn bằng nhau và công thức phải được điều chỉnh.

Một cách mô hình hóa hữu ích là gán cho mỗi khóa một độ ưu tiên ngẫu nhiên độc lập, rồi xem khóa có độ ưu tiên nhỏ nhất trong đoạn hiện tại là pivot. Thứ tự ưu tiên ngẫu nhiên đều tạo ra thứ tự pivot tương đương với việc chọn đều ở từng lời gọi đệ quy.

## 12. Khóa trùng và giới hạn của công thức theo cặp

Công thức chính xác ở trên giả định mọi khóa phân biệt. Khi có khóa trùng, khái niệm thứ hạng duy nhất z_1 < ... < z_n không còn áp dụng trực tiếp cho từng phần tử.

Nếu dùng partition hai phía và đặt mọi phần tử bằng pivot về cùng một phía, đầu vào gồm toàn khóa bằng nhau có thể tạo ra phân hoạch lệch gần như hoàn toàn. Khi đó số phép so sánh có thể là Theta(n^2), dù pivot được chọn ngẫu nhiên theo vị trí.

Một cách xử lý phù hợp với nhiều dữ liệu trùng là **three-way partition**: chia đoạn thành ba vùng nhỏ hơn pivot, bằng pivot và lớn hơn pivot. Vùng bằng pivot được hoàn tất ngay, không cần đệ quy tiếp. Cách này tránh lặp lại công việc trên một nhóm khóa bằng nhau.

Nếu muốn dùng lập luận theo thứ hạng, có thể gắn mã định danh duy nhất cho từng phần tử để tạo thứ tự toàn phần. Tuy nhiên, khi đó ta đang phân tích so sánh theo cặp khóa ghép (giá trị, mã định danh), chứ không còn là mô hình chỉ so sánh giá trị gốc. Phải xác định rõ điều kiện bằng nhau và quy tắc partition trước khi áp dụng công thức.

## 13. Số phép so sánh, thời gian chạy và độ sâu đệ quy

Số phép so sánh là một thước đo chi phí quan trọng, nhưng thời gian chạy còn có các thao tác khác:

- Chọn chỉ số pivot và hoán đổi pivot vào vị trí thuận tiện.
- Quét đoạn và di chuyển phần tử trong partition.
- Tạo lời gọi đệ quy và quản lý khung ngăn xếp.
- Xử lý điều kiện dừng và vùng con rỗng.

Trong partition chuẩn, số lần quét và di chuyển thường cùng bậc với số phần tử được xử lý. Vì vậy, khi chi phí mỗi phép so sánh và mỗi lần di chuyển là hằng số, kỳ vọng tổng thời gian vẫn là Theta(n log n). Nếu phép so sánh khóa có chi phí phụ thuộc độ dài khóa, phải nhân hoặc phân tích riêng chi phí đó.

### Độ sâu đệ quy

Số phép so sánh và độ sâu đệ quy là hai đại lượng khác nhau. Một cây đệ quy có thể có tổng số nút hoặc tổng công việc lớn nhưng chiều cao nhỏ; ngược lại, một chuỗi phân hoạch lệch tạo chiều cao lớn.

Với pivot ngẫu nhiên độc lập và đều, độ sâu đệ quy kỳ vọng là O(log n), nhưng trường hợp xấu nhất vẫn O(n). Vì vậy, bộ nhớ ngăn xếp đệ quy kỳ vọng thường là O(log n), còn worst-case có thể là O(n).

Một kỹ thuật triển khai là đệ quy trên phân đoạn nhỏ hơn và dùng vòng lặp để xử lý phân đoạn lớn hơn. Kỹ thuật này giới hạn độ sâu ngăn xếp tường minh ở O(log n), ngay cả khi một phân hoạch rất lệch, miễn cách viết vòng lặp được thực hiện đúng. Nó không làm giảm số phép so sánh worst-case của thuật toán.

### Bộ nhớ phụ

Ngoài mảng đầu vào, quicksort thường cần bộ nhớ cho ngăn xếp đệ quy. Bản thân partition có thể thực hiện tại chỗ, nên không cần mảng phụ kích thước n như merge sort. Tuy nhiên, “in-place” không có nghĩa bộ nhớ phụ bằng 0: ngăn xếp đệ quy vẫn cần được tính.

## 14. Đo thực nghiệm số phép so sánh

Kết quả kỳ vọng có thể kiểm tra bằng cách chạy quicksort nhiều lần với các seed khác nhau và đếm số phép so sánh giữa khóa. Một phép đo đơn lẻ không đủ để kiểm chứng kỳ vọng vì mỗi seed tạo ra một cây phân hoạch khác nhau.

### Thiết kế phép đo

1. Tạo một dãy n khóa phân biệt và giữ nguyên dãy gốc cho mọi lần chạy.
2. Với mỗi lần chạy, sao chép dãy gốc rồi chạy quicksort với một seed ngẫu nhiên khác.
3. Tăng bộ đếm đúng tại vị trí thuật toán thực hiện phép so sánh khóa.
4. Lặp lại đủ nhiều lần để tính trung bình mẫu.
5. So sánh trung bình mẫu với giá trị lý thuyết 2(n+1)H_n - 4n.
6. Tăng n qua nhiều mức để quan sát tốc độ tăng gần n log n.

Không nên thay đổi dãy đầu vào giữa các lần chạy nếu mục tiêu là cô lập ảnh hưởng của lựa chọn pivot. Cũng cần xác định rõ bộ đếm có tính so sánh trong kiểm tra partition, so sánh khóa trùng, hoặc các phép so sánh phụ trong mã hay không.

### Bảng kết quả nên ghi

| Đại lượng | Ý nghĩa |
| --- | --- |
| n | Số khóa phân biệt |
| Seed | Trạng thái bộ sinh số ngẫu nhiên |
| Comparisons | Số phép so sánh khóa của một lần chạy |
| Sample mean | Trung bình số phép so sánh qua các lần chạy |
| Theoretical mean | 2(n+1)H_n - 4n |
| Maximum observed | Số phép so sánh lớn nhất đã quan sát trong mẫu |
| Runtime | Thời gian thực thi, đo riêng với bộ đếm nếu bộ đếm gây overhead |

Trung bình mẫu không nhất thiết bằng chính xác kỳ vọng lý thuyết. Chênh lệch giảm dần khi số lần chạy tăng, nhưng mức độ dao động còn phụ thuộc n và số mẫu. Maximum observed chỉ là cực đại trong các lần đã đo, không phải worst-case toán học.

### So sánh với quicksort pivot cố định

Có thể chạy thêm quicksort luôn chọn phần tử cuối làm pivot trên cùng dãy tăng dần, dãy giảm dần và dãy đã xáo trộn. Thí nghiệm này minh họa rằng thuật toán xác định có thể nhạy với thứ tự đầu vào, trong khi quicksort ngẫu nhiên có kỳ vọng số phép so sánh không phụ thuộc thứ tự cố định của các khóa phân biệt.

## 15. Những lỗi thường gặp khi phân tích

- **Đếm mọi cặp với xác suất như nhau:** cặp có khoảng cách thứ hạng d có xác suất 2/(d+1), không phải cùng một xác suất cho mọi cặp.
- **Dùng 2/n cho mọi cặp:** xác suất 2/n chỉ áp dụng cho cặp ở hai đầu toàn bộ dãy; với cặp z_i,z_j phải dùng 2/(j-i+1).
- **Cộng số cặp thay vì cộng kỳ vọng:** tổng số cặp là n(n-1)/2, nhưng không phải tất cả cặp đều được so sánh.
- **Yêu cầu các biến chỉ thị độc lập:** tính tuyến tính của kỳ vọng không cần giả định độc lập.
- **Quên số cặp ở mỗi khoảng cách:** với khoảng cách d có n-d cặp, không phải n cặp.
- **Nhầm kỳ vọng với worst-case:** kỳ vọng là Theta(n log n), worst-case vẫn Theta(n^2).
- **Bỏ qua giả định khóa phân biệt:** khóa trùng có thể làm phân hoạch hai phía mất cân bằng; cần phân tích riêng hoặc dùng three-way partition.
- **Không nói rõ sơ đồ partition:** công thức đếm cặp dựa trên mô hình mỗi pivot được so sánh với từng khóa khác trong đoạn đúng một lần.
- **Đồng nhất số phép so sánh với mọi chi phí:** thời gian thực tế còn có hoán đổi, truy cập bộ nhớ, lời gọi đệ quy và chi phí bộ sinh số ngẫu nhiên.
- **Kết luận một lần chạy phải gần kỳ vọng:** một seed có thể tạo số phép so sánh cao hơn nhiều; kỳ vọng mô tả trung bình trên các lựa chọn ngẫu nhiên.

## 16. Quy trình phân tích bằng số cặp

Khi áp dụng kỹ thuật này cho một thuật toán ngẫu nhiên khác, hãy đi theo các bước:

1. Xác định các đối tượng hoặc cặp đối tượng có thể tương tác trong quá trình chạy.
2. Định nghĩa biến chỉ thị cho sự kiện một cặp tương tác hoặc được so sánh.
3. Tìm điều kiện cần và đủ để sự kiện xảy ra.
4. Tính xác suất của sự kiện dựa trên lựa chọn ngẫu nhiên.
5. Biểu diễn tổng chi phí bằng tổng các biến chỉ thị.
6. Dùng tính tuyến tính của kỳ vọng để đổi kỳ vọng tổng thành tổng kỳ vọng.
7. Gom các số hạng tương đương và rút gọn tổng.
8. Dùng cận tiệm cận phù hợp để diễn giải kết quả.
9. Nêu rõ giả định, trường hợp ngoại lệ và loại bảo đảm đang chứng minh.

Với quicksort, đối tượng tương tác là cặp khóa; sự kiện là cặp đó được so sánh; điều kiện xảy ra là một đầu mút được chọn làm pivot đầu tiên trong đoạn thứ hạng giữa hai khóa. Cấu trúc này dẫn trực tiếp đến công thức xác suất và tổng điều hòa.

## Kết luận

Phân tích quicksort ngẫu nhiên bằng số cặp phần tử biến một quá trình đệ quy phức tạp thành tổng các sự kiện đơn giản. Với hai khóa có thứ hạng i và j, chúng được so sánh khi một trong hai là pivot đầu tiên được chọn trong đoạn từ i đến j. Xác suất đó bằng 2/(j-i+1).

Dùng biến chỉ thị và tính tuyến tính của kỳ vọng, ta thu được số phép so sánh kỳ vọng chính xác 2(n+1)H_n - 4n, tức Theta(n log n). Kết quả này không yêu cầu các biến chỉ thị độc lập, nhưng dựa trên giả định khóa phân biệt, pivot được chọn đều và mô hình partition đã nêu.

Quicksort ngẫu nhiên vẫn có worst-case Theta(n^2), dù kỳ vọng là Theta(n log n). Khi đọc hoặc thiết kế một phân tích ngẫu nhiên, cần luôn phân biệt loại bảo đảm, xác định nguồn ngẫu nhiên, nêu mô hình chi phí và kiểm tra các giả định về dữ liệu.
