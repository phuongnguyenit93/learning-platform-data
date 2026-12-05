# Kỳ vọng theo ngẫu nhiên nội tại với một đầu vào đã cố định

Một thuật toán ngẫu nhiên có thể chạy nhanh trong phần lớn lần thực hiện nhưng chậm hơn ở một số lần khác, dù đầu vào không thay đổi. Khi phân tích loại thuật toán này, ta cần xác định rõ yếu tố nào được xem là ngẫu nhiên. Trong bài học này, đầu vào được cố định trước; chỉ các lựa chọn ngẫu nhiên bên trong thuật toán thay đổi giữa các lần chạy. Ta lấy kỳ vọng của chi phí theo những lựa chọn ngẫu nhiên đó.

Cách nhìn này khác với phân tích trung bình trên một tập đầu vào ngẫu nhiên. Nếu một thuật toán sắp xếp được chạy trên cùng một mảng cố định nhưng chọn pivot ngẫu nhiên, thời gian có thể khác nhau giữa các lần chạy. Kỳ vọng đang xét là trung bình theo các pivot được chọn, không phải trung bình trên nhiều mảng đầu vào.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, xác suất, hệ thức truy hồi, phân tích khấu hao và các mô hình tài nguyên. Bảo đảm kỳ vọng giúp mô tả chi phí của thuật toán ngẫu nhiên khi dữ liệu đầu vào đã được ấn định. Nó đặc biệt hữu ích khi thuật toán dùng lấy mẫu, chọn pivot, băm ngẫu nhiên hoặc các phép thử ngẫu nhiên.

Sau bài học, bạn có thể:

- Mô hình hóa một thuật toán ngẫu nhiên trên đầu vào cố định bằng biến ngẫu nhiên.
- Viết kỳ vọng chi phí theo các bit ngẫu nhiên hoặc các lựa chọn ngẫu nhiên nội tại.
- Phân biệt kỳ vọng theo ngẫu nhiên của thuật toán với trung bình theo phân phối đầu vào.
- Hiểu ý nghĩa của bảo đảm thời gian kỳ vọng cho mọi đầu vào cố định.
- Tính kỳ vọng của số lần thử bằng phân phối hình học.
- Phân tích số phép so sánh kỳ vọng của Quicksort chọn pivot ngẫu nhiên.
- Phân biệt thuật toán Las Vegas và Monte Carlo, đồng thời hiểu giới hạn của một kết luận chỉ dựa trên kỳ vọng.

## 1. Cố định đầu vào, để thuật toán tự tạo ngẫu nhiên

Một thuật toán ngẫu nhiên nhận đầu vào \(x\) và sử dụng các lựa chọn ngẫu nhiên trong quá trình chạy. Ta có thể mô hình hóa nó bằng:

\[
A(x;r)
\]

Trong đó:

- \(x\) là đầu vào.
- \(r\) là chuỗi bit ngẫu nhiên hoặc toàn bộ các lựa chọn ngẫu nhiên của lần chạy.
- \(A(x;r)\) là hành vi thực tế của thuật toán khi dùng đầu vào \(x\) và chuỗi ngẫu nhiên \(r\).

Gọi \(C(x;r)\) là chi phí của lần chạy đó. Chi phí có thể là thời gian, số phép so sánh, số lần truy cập bộ nhớ, lượng bộ nhớ sử dụng hoặc một đại lượng không âm khác.

Khi đầu vào \(x\) đã cố định, chi phí vẫn là biến ngẫu nhiên vì nó phụ thuộc vào \(r\). Kỳ vọng cần xét là:

\[
\mathbb{E}_{r}[C(x;r)]
\]

Ký hiệu chỉ số dưới \(r\) nhấn mạnh rằng ta lấy trung bình theo ngẫu nhiên nội tại của thuật toán. Đầu vào \(x\) không được lấy mẫu lại.

### 1.1. Không gian xác suất

Giả sử thuật toán dùng một lựa chọn ngẫu nhiên có thể nhận các giá trị \(r_1,r_2,\ldots\), với xác suất tương ứng \(p_1,p_2,\ldots\). Khi đầu vào cố định, kỳ vọng chi phí là:

\[
\mathbb{E}_{r}[C(x;r)]
=
\sum_j p_j C(x;r_j)
\]

Nếu thuật toán dùng nhiều bước ngẫu nhiên, \(r\) đại diện cho toàn bộ chuỗi lựa chọn đó. Ta không nhất thiết phải liệt kê mọi chuỗi bit; có thể xây dựng biến ngẫu nhiên cho từng quyết định hoặc từng nhóm thao tác rồi tính kỳ vọng bằng các quy tắc xác suất.

Ví dụ, một thuật toán chọn ngẫu nhiên một phần tử trong mảng làm pivot. Với cùng một mảng, mỗi phần tử có thể được chọn làm pivot ở lần chạy khác nhau. Chi phí phân hoạch và các bài toán con phụ thuộc vào pivot, nên tổng số phép so sánh là một biến ngẫu nhiên.

### 1.2. Đầu vào cố định có thể rất bất lợi

Đầu vào cố định không có nghĩa đầu vào phải thuận lợi. Ta có thể chọn bất kỳ đầu vào hợp lệ nào, kể cả một thứ tự khiến thuật toán xác định hoạt động rất chậm.

Điểm khác biệt là thuật toán vẫn có thể dùng ngẫu nhiên để tránh bị mắc kẹt ở hành vi xấu trên đầu vào đó. Khi chứng minh một bảo đảm kỳ vọng cho mọi đầu vào, ta phải giữ \(x\) tùy ý nhưng cố định trong toàn bộ phép tính kỳ vọng.

## 2. Bảo đảm kỳ vọng cho một đầu vào

Một thuật toán có bảo đảm thời gian kỳ vọng \(O(f(n))\) trên mọi đầu vào nếu tồn tại hằng số \(c>0\) và ngưỡng \(n_0\) sao cho:

\[
\mathbb{E}_{r}[T_A(x;r)]\leq c f(n)
\]

với mọi đầu vào hợp lệ \(x\) có kích thước \(n\geq n_0\).

Ở đây, cùng một cặp hằng số phải áp dụng cho mọi đầu vào có kích thước tương ứng. Kỳ vọng được tính riêng theo ngẫu nhiên nội tại sau khi chọn đầu vào.

Có thể diễn đạt đây là **thời gian kỳ vọng trong trường hợp xấu nhất theo đầu vào**:

\[
\max_{|x|=n}\mathbb{E}_{r}[T_A(x;r)]
\]

Với miền đầu vào hữu hạn ở mỗi kích thước, ta có thể dùng giá trị lớn nhất; trong mô hình tổng quát, dùng supremum nếu cần. Biểu thức này lấy kỳ vọng trước, sau đó xét đầu vào gây kỳ vọng lớn nhất.

### 2.1. Phân biệt với trung bình theo phân phối đầu vào

Nếu đầu vào \(X\) cũng là biến ngẫu nhiên có phân phối \(D\), ta có thể xét:

\[
\mathbb{E}_{X\sim D}\left[\mathbb{E}_{r}[T_A(X;r)]\right]
\]

Đây là kỳ vọng trên cả hai nguồn ngẫu nhiên: đầu vào và lựa chọn của thuật toán. Nó khác với:

\[
\max_{|x|=n}\mathbb{E}_{r}[T_A(x;r)]
\]

Bảng sau tóm tắt hai mô hình:

| Mô hình | Điều gì được lấy ngẫu nhiên? | Câu hỏi |
|---|---|---|
| Kỳ vọng trên đầu vào cố định | Lựa chọn ngẫu nhiên của thuật toán | Với một đầu vào cụ thể, thuật toán tốn bao nhiêu trung bình qua các lần chạy? |
| Phân tích trung bình theo đầu vào | Đầu vào theo phân phối đã cho; có thể thêm ngẫu nhiên nội tại | Với dữ liệu được sinh theo phân phối đó, chi phí trung bình là bao nhiêu? |
| Trường hợp xấu nhất theo đầu vào, kỳ vọng theo thuật toán | Đầu vào được chọn bất lợi nhất; thuật toán vẫn dùng ngẫu nhiên | Đầu vào nào làm chi phí kỳ vọng lớn nhất? |

Một kết quả trung bình theo phân phối đầu vào có thể tốt vì phân phối ít khi sinh ra trường hợp khó. Nó không tự động bảo đảm tốt cho từng đầu vào cố định. Ngược lại, nếu ta chứng minh được một cận kỳ vọng đồng đều cho mọi đầu vào, kết quả đó không cần giả định dữ liệu được sinh ngẫu nhiên.

### 2.2. Thứ tự lấy cực đại và kỳ vọng

Hai biểu thức sau không nên bị nhầm lẫn:

\[
\max_x \mathbb{E}_{r}[T(x;r)]
\]

và:

\[
\mathbb{E}_{r}\left[\max_x T(x;r)\right]
\]

Biểu thức thứ nhất cho phép mỗi đầu vào có phân phối chi phí riêng rồi chọn đầu vào có kỳ vọng lớn nhất. Biểu thức thứ hai, với mỗi chuỗi ngẫu nhiên, chọn đầu vào gây chi phí lớn nhất rồi mới lấy kỳ vọng. Nói chung, chúng không bằng nhau; biểu thức thứ hai có thể lớn hơn.

Trong bảo đảm kỳ vọng theo đầu vào cố định, cách đặt thông dụng là chọn đầu vào trước, lấy kỳ vọng theo ngẫu nhiên của thuật toán, rồi xét trường hợp xấu nhất của đầu vào.

### 2.3. Mô hình đầu vào cố định và đối thủ

Ta thường giả sử đầu vào được chọn trước khi các bit ngẫu nhiên của thuật toán được sinh ra. Đây là mô hình đối thủ không quan sát trước các lựa chọn ngẫu nhiên.

Nếu một đối thủ có thể quan sát các bit ngẫu nhiên rồi mới quyết định đầu vào hoặc thay đổi dữ liệu trong lúc thuật toán chạy, mô hình đã khác. Bảo đảm đã chứng minh cho đầu vào cố định không nhất thiết còn đúng trước một đối thủ thích nghi như vậy. Khi đó cần phát biểu rõ thông tin mà đối thủ được quan sát và chứng minh lại theo mô hình mới.

## 3. Tính kỳ vọng của chi phí

Với biến ngẫu nhiên rời rạc \(C\) nhận các giá trị \(c_i\) với xác suất \(p_i\), kỳ vọng là:

\[
\mathbb{E}[C]=\sum_i p_i c_i
\]

Trong thuật toán, \(C\) thường đếm số phép toán. Ta có thể chia chi phí thành các biến chỉ báo để tránh phải liệt kê toàn bộ đường chạy.

### 3.1. Biến chỉ báo

Với một sự kiện \(E\), định nghĩa biến chỉ báo:

\[
I_E=
\begin{cases}
1 & \text{nếu }E\text{ xảy ra}\\
0 & \text{nếu }E\text{ không xảy ra}
\end{cases}
\]

Khi đó:

\[
\mathbb{E}[I_E]=\Pr(E)
\]

Nếu tổng chi phí là số lần một tập sự kiện xảy ra, ta có thể viết:

\[
C=I_1+I_2+\cdots+I_m
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[C]
=
\mathbb{E}[I_1]+\cdots+\mathbb{E}[I_m]
=
\sum_{j=1}^{m}\Pr(E_j)
\]

Điều quan trọng: tính tuyến tính của kỳ vọng không yêu cầu các biến chỉ báo độc lập. Chỉ cần tổng có số hạng hữu hạn hoặc các điều kiện hội tụ thích hợp.

### 3.2. Ví dụ chọn một vị trí ngẫu nhiên

Một mảng cố định có \(n\) vị trí, trong đó đúng \(m\) vị trí chứa phần tử thỏa điều kiện. Thuật toán chọn một chỉ số đều ngẫu nhiên, kiểm tra vị trí đó và lặp lại với các lựa chọn độc lập cho đến khi tìm thấy vị trí phù hợp.

Đầu vào không thay đổi: tập \(m\) vị trí tốt đã cố định. Xác suất thành công trong mỗi lần thử là:

\[
p=\frac{m}{n}
\]

Gọi \(X\) là số lần thử cho đến thành công đầu tiên. Khi đó \(X\) có phân phối hình học:

\[
\Pr(X=k)=(1-p)^{k-1}p,\quad k=1,2,\ldots
\]

Kỳ vọng:

\[
\mathbb{E}[X]=\frac{1}{p}=\frac{n}{m}
\]

Nếu mỗi lần thử tốn \(O(1)\), thời gian kỳ vọng là \(O(n/m)\).

Kết quả này đúng với mọi cách bố trí cố định của \(m\) vị trí tốt, vì mỗi lần chọn chỉ số đều ngẫu nhiên. Vị trí tốt nằm đầu mảng, cuối mảng hay xen kẽ đều không thay đổi xác suất thành công.

Điều kiện \(m\geq1\) là thiết yếu. Nếu \(m=0\), không có vị trí nào thỏa điều kiện và vòng lặp không thể thành công.

## 4. Ví dụ phân phối hình học và đuôi xác suất

Trong ví dụ trên, xác suất chưa thành công sau \(k\) lần thử là:

\[
\Pr(X>k)=(1-p)^k
\]

Vì \(0<p\leq1\), biểu thức này tiến về 0 khi \(k\) tăng. Do đó, thuật toán kết thúc với xác suất 1.

Tuy nhiên, số lần thử không có cận trên hữu hạn cố định: với mọi \(k\), vẫn có xác suất dương \((1-p)^k\) để cần nhiều hơn \(k\) lần thử. Vì vậy:

- Thuật toán kết thúc gần như chắc chắn.
- Số lần thử kỳ vọng hữu hạn bằng \(1/p\).
- Không tồn tại cận xấu nhất hữu hạn cho số lần thử trên mọi chuỗi lựa chọn ngẫu nhiên.

Ba phát biểu này có thể đồng thời đúng.

### 4.1. Xác suất thành công sau một số lần thử

Xác suất tìm được vị trí tốt trong tối đa \(k\) lần thử là:

\[
\Pr(X\leq k)=1-(1-p)^k
\]

Nếu muốn xác suất thất bại không vượt quá \(\delta\), cần chọn \(k\) sao cho:

\[
(1-p)^k\leq\delta
\]

Lấy logarit hai vế:

\[
k\geq\frac{\ln\delta}{\ln(1-p)}
\]

Vì cả hai logarit đều âm khi \(0<\delta<1\) và \(0<p<1\), vế phải dương. Công thức cho biết cần bao nhiêu lần thử để đạt mức tin cậy mong muốn.

Đây là một bảo đảm xác suất sau số lần thử hữu hạn, khác với kỳ vọng \(1/p\). Kỳ vọng và xác suất vượt một ngưỡng là hai cách mô tả khác nhau về phân phối chi phí.

## 5. Ví dụ chính: số phép so sánh kỳ vọng của Quicksort ngẫu nhiên

Quicksort chọn pivot, phân hoạch mảng thành phần nhỏ hơn và lớn hơn pivot, rồi đệ quy trên hai phần. Nếu pivot được chọn ngẫu nhiên đều trong mỗi đoạn con, số phép so sánh trở thành biến ngẫu nhiên.

Ta sẽ chứng minh số phép so sánh kỳ vọng là \(O(n\log n)\) với **mọi mảng đầu vào cố định có các khóa phân biệt**.

### 5.1. Xếp hạng các khóa

Gọi các khóa theo thứ tự tăng dần là:

\[
z_1<z_2<\cdots<z_n
\]

Thứ tự ban đầu trong mảng có thể là bất kỳ và đã được cố định. Quicksort chọn pivot ngẫu nhiên đều trong từng đoạn con.

Với mỗi cặp khóa \(z_i,z_j\), trong đó \(i<j\), định nghĩa:

\[
X_{ij}=
\begin{cases}
1 & \text{nếu Quicksort so sánh }z_i\text{ với }z_j\\
0 & \text{nếu không}
\end{cases}
\]

Tổng số phép so sánh giữa các cặp khóa là:

\[
C=\sum_{1\leq i<j\leq n}X_{ij}
\]

Do đó, theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[C]
=
\sum_{1\leq i<j\leq n}\mathbb{E}[X_{ij}]
=
\sum_{1\leq i<j\leq n}\Pr(X_{ij}=1)
\]

Ta chỉ cần tính xác suất mỗi cặp được so sánh.

### 5.2. Khi nào một cặp được so sánh?

Xét hai khóa \(z_i\) và \(z_j\), với \(i<j\). Các khóa nằm giữa chúng theo thứ tự giá trị là:

\[
z_i,z_{i+1},\ldots,z_j
\]

Cặp \(z_i,z_j\) được so sánh khi và chỉ khi một trong hai khóa này là pivot đầu tiên được chọn trong nhóm khóa từ \(z_i\) đến \(z_j\).

Lý do:

- Nếu \(z_i\) hoặc \(z_j\) được chọn trước mọi khóa ở giữa, pivot đó được so sánh với khóa còn lại trong bước phân hoạch.
- Nếu một khóa ở giữa được chọn trước, nó phân hoạch hai đầu vào hai nhánh khác nhau. Sau đó \(z_i\) và \(z_j\) không còn cùng một đoạn con nên sẽ không được so sánh với nhau.

Vì pivot được chọn đều ngẫu nhiên trong nhóm có \(j-i+1\) khóa, xác suất khóa đầu tiên được chọn là một trong hai đầu mút bằng:

\[
\Pr(X_{ij}=1)=\frac{2}{j-i+1}
\]

Xác suất này chỉ phụ thuộc khoảng cách thứ hạng giữa hai khóa, không phụ thuộc thứ tự ban đầu của mảng.

### 5.3. Cộng xác suất của mọi cặp

Thay vào tổng kỳ vọng:

\[
\mathbb{E}[C]
=
\sum_{1\leq i<j\leq n}\frac{2}{j-i+1}
\]

Ta có thể nhóm các cặp theo khoảng cách \(d=j-i\). Với mỗi \(d\), có \(n-d\) cặp. Vì vậy:

\[
\mathbb{E}[C]
=
2\sum_{d=1}^{n-1}\frac{n-d}{d+1}
\]

Đặt số điều hòa:

\[
H_n=1+\frac12+\frac13+\cdots+\frac1n
\]

Rút gọn tổng cho kết quả:

\[
\mathbb{E}[C]=2(n+1)H_n-4n
\]

Mà:

\[
H_n=\Theta(\log n)
\]

nên:

\[
\mathbb{E}[C]=\Theta(n\log n)
\]

Như vậy, với mọi mảng cố định có \(n\) khóa phân biệt, Quicksort chọn pivot ngẫu nhiên có số phép so sánh kỳ vọng \(O(n\log n)\).

### 5.4. Điều gì đã được chứng minh?

Chứng minh trên không giả định mảng đầu vào là một hoán vị ngẫu nhiên. Ta có thể cố định một thứ tự bất kỳ trước khi thuật toán chạy; xác suất ở đây chỉ đến từ lựa chọn pivot.

Đây là bảo đảm kỳ vọng theo ngẫu nhiên nội tại với đầu vào cố định. Nếu ta thay vào đó giả định mảng đầu vào là hoán vị ngẫu nhiên và dùng Quicksort xác định, đó là một mô hình phân tích trung bình theo đầu vào khác.

Với khóa trùng nhau, cần xác định rõ cách xử lý. Có thể gắn thêm chỉ số duy nhất để tạo thứ tự toàn phần hoặc dùng phân hoạch ba vùng để xử lý các khóa bằng nhau. Chứng minh cặp ở trên được trình bày cho các khóa phân biệt để xác suất không mơ hồ.

## 6. Kỳ vọng tốt không loại bỏ trường hợp chạy rất chậm

Quicksort ngẫu nhiên có thời gian kỳ vọng \(O(n\log n)\), nhưng vẫn có chuỗi lựa chọn pivot dẫn đến phân hoạch rất lệch ở nhiều mức. Trong trường hợp đó, tổng số phép so sánh có thể là \(\Theta(n^2)\).

Do đó, cần phân biệt:

| Bảo đảm | Ý nghĩa |
|---|---|
| Thời gian xấu nhất theo mọi chuỗi ngẫu nhiên | Cận áp dụng cho cả lựa chọn pivot thuận lợi và bất lợi |
| Thời gian kỳ vọng trên đầu vào cố định | Trung bình theo lựa chọn ngẫu nhiên, với đầu vào đã chọn |
| Thời gian với xác suất cao | Xác suất chi phí vượt một cận cụ thể rất nhỏ |
| Thời gian trung bình theo đầu vào | Trung bình theo một phân phối dữ liệu được nêu rõ |

Một bảo đảm kỳ vọng tốt không có nghĩa mọi lần chạy đều gần giá trị kỳ vọng. Một phân phối có thể có phần lớn lần chạy nhanh nhưng một số ít lần chạy rất chậm.

### 6.1. Từ kỳ vọng suy ra một cận xác suất đơn giản

Với biến ngẫu nhiên không âm \(T\), bất đẳng thức Markov cho biết:

\[
\Pr(T\geq a)\leq\frac{\mathbb{E}[T]}{a}
\]

với \(a>0\).

Nếu \(\mathbb{E}[T]\leq c f(n)\), đặt \(a=kcf(n)\), ta có:

\[
\Pr(T\geq kcf(n))\leq\frac1k
\]

Ví dụ, xác suất thời gian vượt \(10cf(n)\) không quá \(1/10\). Đây là một cận tổng quát nhưng có thể khá yếu. Muốn có cận xác suất mạnh hơn, ta thường cần phân tích thêm phương sai, tính độc lập hoặc dùng các bất đẳng thức tập trung như Chernoff hay Hoeffding khi điều kiện áp dụng được thỏa mãn.

Không được suy ra một bảo đảm “với xác suất cao” mạnh chỉ từ câu nói rằng thời gian kỳ vọng là \(O(f(n))\).

## 7. Las Vegas và Monte Carlo

Hai nhóm thuật toán ngẫu nhiên thường được phân biệt theo cách ngẫu nhiên ảnh hưởng đến tính đúng đắn.

### 7.1. Thuật toán Las Vegas

Thuật toán Las Vegas luôn trả về kết quả đúng khi kết thúc, nhưng thời gian hoặc lượng tài nguyên có thể phụ thuộc vào lựa chọn ngẫu nhiên.

Ví dụ, Quicksort chọn pivot ngẫu nhiên vẫn sắp xếp đúng mọi đầu vào hợp lệ. Lựa chọn pivot chỉ ảnh hưởng cấu trúc phân hoạch và số phép so sánh. Ta phân tích thời gian kỳ vọng để mô tả chi phí.

Một thuật toán lấy mẫu lặp lại cho đến khi tìm thấy phần tử thỏa điều kiện cũng là kiểu Las Vegas nếu điều kiện dừng bảo đảm kết quả được kiểm tra chính xác. Thời gian có thể không có cận xấu nhất hữu hạn, nhưng có thể kết thúc với xác suất 1 và có kỳ vọng hữu hạn.

### 7.2. Thuật toán Monte Carlo

Thuật toán Monte Carlo có thời gian chạy được giới hạn theo thiết kế, nhưng có thể trả lời sai với xác suất nhỏ.

Ta thường phát biểu:

\[
\Pr(\text{kết quả sai})\leq\delta
\]

với \(\delta\) là xác suất lỗi được kiểm soát. Việc lặp độc lập và kết hợp kết quả có thể giảm xác suất lỗi, tùy cấu trúc thuật toán.

Với Monte Carlo, ta cần phân tích cả chi phí lẫn xác suất đúng. Với Las Vegas, kết quả luôn đúng khi thuật toán kết thúc, còn đại lượng ngẫu nhiên chính thường là thời gian.

### 7.3. Không đồng nhất hai loại bảo đảm

| Thuộc tính | Las Vegas | Monte Carlo |
|---|---|---|
| Tính đúng của kết quả | Luôn đúng khi kết thúc | Có thể sai với xác suất bị chặn |
| Thời gian | Ngẫu nhiên; thường phân tích kỳ vọng | Thường có cận thời gian đã định |
| Đại lượng xác suất chính | Chi phí hoặc thời gian | Xác suất sai, đôi khi cả chi phí |
| Ví dụ | Quicksort pivot ngẫu nhiên | Thuật toán kiểm tra ngẫu nhiên có xác suất lỗi được kiểm soát |

Một thuật toán có thể được mô tả bằng nhiều bảo đảm cùng lúc, chẳng hạn thời gian kỳ vọng và xác suất lỗi. Cần nêu rõ từng đại lượng thay vì chỉ gọi chung là “ngẫu nhiên”.

## 8. Tính tuyến tính của kỳ vọng trong phân tích thuật toán

Tính tuyến tính của kỳ vọng là công cụ đặc biệt hữu ích vì nó cho phép tách một chi phí phức tạp thành nhiều phần nhỏ.

Nếu:

\[
C=X_1+X_2+\cdots+X_m
\]

thì:

\[
\mathbb{E}[C]=\sum_{i=1}^{m}\mathbb{E}[X_i]
\]

Điều này đúng ngay cả khi các \(X_i\) phụ thuộc lẫn nhau.

### 8.1. Ví dụ số lần va chạm trong băm

Giả sử có \(n\) khóa cố định được ánh xạ ngẫu nhiên độc lập vào \(m\) ô băm. Với mỗi cặp khóa, đặt biến chỉ báo bằng 1 nếu hai khóa rơi vào cùng ô.

Xác suất một cặp va chạm là \(1/m\). Gọi \(X\) là tổng số cặp va chạm:

\[
X=\sum_{1\leq i<j\leq n}X_{ij}
\]

Theo tính tuyến tính:

\[
\mathbb{E}[X]
=
\binom n2\frac1m
=
\frac{n(n-1)}{2m}
\]

Kết quả là kỳ vọng trên phép băm ngẫu nhiên, trong khi tập khóa đã cố định. Ta không cần giả định các sự kiện va chạm giữa các cặp độc lập; thực tế nhiều sự kiện có thể phụ thuộc vì cùng sử dụng một khóa.

Ví dụ này cũng cho thấy phải phát biểu mô hình ngẫu nhiên cụ thể. Nếu hàm băm không phân phối đều hoặc các giá trị băm phụ thuộc theo cách khác, xác suất \(1/m\) có thể không còn đúng.

### 8.2. Khi nào cần tính phụ thuộc?

Tính tuyến tính của kỳ vọng không cần độc lập. Tuy nhiên, nếu muốn tính phương sai, xác suất đồng thời hoặc dùng một bất đẳng thức tập trung, quan hệ phụ thuộc có thể rất quan trọng.

Vì vậy, trong bài toán kỳ vọng, hãy ưu tiên biểu diễn tổng chi phí bằng biến chỉ báo. Chỉ cần xác suất của từng sự kiện để tính kỳ vọng tổng. Khi câu hỏi chuyển sang độ phân tán hoặc xác suất vượt ngưỡng, cần thêm thông tin về sự phụ thuộc.

## 9. Kỳ vọng của thời gian, bộ nhớ và các tài nguyên khác

Không có gì bắt buộc biến ngẫu nhiên phải là thời gian chạy. Ta có thể lấy kỳ vọng của:

- Số phép so sánh.
- Số lần truy cập bộ nhớ.
- Số lần đọc hoặc ghi khối dữ liệu.
- Dung lượng bộ nhớ đồng thời được giữ.
- Số thông điệp gửi giữa các bộ xử lý.
- Năng lượng tiêu thụ trong một mô hình đo cụ thể.

Tuy nhiên, phải định nghĩa rõ đại lượng đo. Ví dụ, bộ nhớ đỉnh là giá trị lớn nhất trong suốt một lần chạy; kỳ vọng bộ nhớ đỉnh khác với bộ nhớ trung bình theo thời gian.

Nếu \(M(x;r)\) là bộ nhớ đỉnh trên đầu vào cố định \(x\), ta có thể xét:

\[
\mathbb{E}_r[M(x;r)]
\]

Nếu mục tiêu là bảo đảm bộ nhớ không bao giờ vượt giới hạn, kỳ vọng có thể không đủ. Một lần chạy hiếm gặp vẫn có thể vượt giới hạn dù bộ nhớ kỳ vọng nhỏ. Khi đó cần cận xấu nhất hoặc cận xác suất vượt ngưỡng.

## 10. Cách trình bày một chứng minh kỳ vọng hoàn chỉnh

Một lập luận tốt cần làm rõ mô hình trước khi tính toán. Có thể dùng quy trình sau:

1. **Cố định đầu vào.** Nêu \(x\) là một đầu vào hợp lệ bất kỳ có kích thước \(n\).
2. **Xác định nguồn ngẫu nhiên.** Nêu thuật toán chọn ngẫu nhiên gì, theo phân phối nào và các lần chọn có độc lập hay không.
3. **Định nghĩa biến chi phí.** Chẳng hạn \(T(x;r)\) là số phép so sánh hoặc số bước.
4. **Chọn cách phân rã.** Dùng biến chỉ báo, phân phối hình học, hệ thức truy hồi kỳ vọng hoặc tổng theo các trạng thái.
5. **Tính kỳ vọng.** Dùng định nghĩa, tính tuyến tính hoặc các quy tắc xác suất phù hợp.
6. **Đưa ra cận đồng đều.** Nếu cần bảo đảm cho mọi đầu vào, chứng minh cận không phụ thuộc vào cấu trúc cụ thể của \(x\).
7. **Nêu chính xác loại bảo đảm.** Đó là kỳ vọng, xác suất cao, cận xấu nhất hay trung bình theo phân phối đầu vào?
8. **Kiểm tra trường hợp biên.** Xác định điều gì xảy ra nếu xác suất thành công bằng 0, đầu vào rỗng hoặc một nhánh không thể kết thúc.

Một chứng minh chỉ nói “do chọn ngẫu nhiên nên trung bình nhanh” là chưa đủ. Cần nêu phân phối, biến ngẫu nhiên và phép tính tạo ra cận.

## 11. Những lỗi thường gặp

**Nhầm ngẫu nhiên nội tại với đầu vào ngẫu nhiên.** Một mảng cố định và một pivot ngẫu nhiên là mô hình khác với một mảng được sinh ngẫu nhiên rồi chạy thuật toán xác định.

**Không cố định đầu vào trong chứng minh.** Nếu đầu vào thay đổi theo từng lần chạy, ta có thể đang tính kỳ vọng trên cả dữ liệu và lựa chọn thuật toán mà không nhận ra.

**Chỉ tính một trường hợp đại diện.** Muốn có bảo đảm cho mọi đầu vào cố định, phải chứng minh cận đồng đều, không chỉ với một thứ tự thuận lợi.

**Cho rằng kỳ vọng là thời gian của một lần chạy điển hình.** Kỳ vọng là trung bình có trọng số xác suất; phân phối có thể lệch và có đuôi dài.

**Cho rằng kỳ vọng hữu hạn đồng nghĩa có cận xấu nhất hữu hạn.** Phân phối hình học có kỳ vọng hữu hạn nhưng số lần thử không bị chặn trên bởi một hằng số cố định.

**Đòi hỏi độc lập khi chỉ dùng tính tuyến tính.** Tính tuyến tính của kỳ vọng vẫn đúng với các biến phụ thuộc. Độc lập thường cần cho những kết luận mạnh hơn.

**Dùng cận kỳ vọng như cận xác suất cao.** Muốn khẳng định xác suất vượt ngưỡng nhỏ, phải áp dụng Markov hoặc một công cụ xác suất thích hợp và nêu rõ điều kiện.

**Không xác định đối thủ có thấy bit ngẫu nhiên hay không.** Bảo đảm cho đầu vào cố định trước khi sinh ngẫu nhiên có thể không áp dụng cho đầu vào được chọn thích nghi sau khi quan sát các lựa chọn đó.

## 12. Bài tập tự kiểm tra

### Bài 1: Xác định nguồn ngẫu nhiên

Một mảng đã được cố định. Quicksort chọn pivot đều ngẫu nhiên trong mỗi đoạn con. Trong phân tích thời gian kỳ vọng, đại lượng nào được lấy ngẫu nhiên?

**Đáp án tham khảo:** Các lựa chọn pivot của thuật toán. Mảng đầu vào được giữ cố định; số phép so sánh thay đổi theo chuỗi pivot.

### Bài 2: Kỳ vọng số lần thử

Một tập cố định có \(m\) phần tử tốt trong tổng số \(n\) phần tử. Mỗi lần thuật toán chọn đều ngẫu nhiên một phần tử, độc lập với các lần trước, cho đến khi chọn được phần tử tốt. Tính số lần thử kỳ vọng.

**Đáp án tham khảo:** Xác suất thành công mỗi lần là \(p=m/n\). Số lần thử có phân phối hình học nên kỳ vọng là \(1/p=n/m\), với điều kiện \(m\geq1\).

### Bài 3: Kỳ vọng và trường hợp xấu nhất

Một thuật toán có thời gian kỳ vọng \(O(n\log n)\) trên mọi đầu vào cố định. Có thể kết luận mọi lần chạy đều mất \(O(n\log n)\) không?

**Đáp án tham khảo:** Không. Một số chuỗi ngẫu nhiên vẫn có thể gây thời gian \(\Theta(n^2)\). Cận kỳ vọng là trung bình theo lựa chọn ngẫu nhiên, không phải cận cho mọi lần chạy.

### Bài 4: Biến chỉ báo

Có \(n\) khóa cố định được băm độc lập đều vào \(m\) ô. Đặt \(X\) là số cặp khóa va chạm. Tính \(\mathbb{E}[X]\).

**Đáp án tham khảo:** Mỗi cặp va chạm với xác suất \(1/m\). Có \(\binom n2\) cặp, nên theo tính tuyến tính của kỳ vọng:

\[
\mathbb{E}[X]=\binom n2\frac1m
\]

### Bài 5: Kỳ vọng so với trung bình đầu vào

Một thuật toán xác định chạy nhanh trên phần lớn hoán vị nhưng chậm trên một số hoán vị đặc biệt. Một thuật toán khác dùng pivot ngẫu nhiên trên một hoán vị đã cố định. Hai phân tích kỳ vọng đang lấy trung bình theo điều gì?

**Đáp án tham khảo:** Trường hợp thứ nhất có thể lấy trung bình theo phân phối các hoán vị đầu vào. Trường hợp thứ hai lấy trung bình theo lựa chọn pivot ngẫu nhiên của thuật toán, trong khi hoán vị đầu vào được giữ nguyên.

### Bài 6: Từ kỳ vọng đến xác suất

Một biến ngẫu nhiên không âm \(T\) có \(\mathbb{E}[T]\leq 100\). Dùng bất đẳng thức Markov để chặn \(\Pr(T\geq1000)\).

**Đáp án tham khảo:**

\[
\Pr(T\geq1000)\leq\frac{\mathbb{E}[T]}{1000}
\leq\frac{100}{1000}=0.1
\]

Cận này không khẳng định xác suất bằng 0.1; nó chỉ cho biết xác suất không vượt quá 0.1.

## 13. Ghi nhớ

Kỳ vọng theo ngẫu nhiên nội tại được tính khi đầu vào đã cố định. Với đầu vào \(x\), chi phí \(C(x;r)\) thay đổi theo chuỗi lựa chọn ngẫu nhiên \(r\), và đại lượng cần phân tích là \(\mathbb{E}_r[C(x;r)]\). Một bảo đảm đồng đều cho mọi đầu vào có dạng \(\max_{|x|=n}\mathbb{E}_r[T(x;r)]\), khác với trung bình theo một phân phối đầu vào.

Biến chỉ báo và tính tuyến tính của kỳ vọng giúp phân tích chi phí mà không cần giả định mọi sự kiện độc lập. Phân phối hình học cho kỳ vọng số lần thử; Quicksort ngẫu nhiên minh họa cách chứng minh \(O(n\log n)\) phép so sánh trên từng đầu vào cố định. Cuối cùng, hãy phân biệt kỳ vọng với cận xấu nhất và bảo đảm xác suất cao: một giá trị trung bình tốt không loại bỏ những lần chạy chậm hiếm gặp.
