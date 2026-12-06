# Chọn hằng số, ngưỡng cơ sở và giả thuyết quy nạp đủ mạnh

Giải một hệ thức truy hồi thường bắt đầu bằng việc dự đoán tốc độ tăng trưởng của nghiệm, nhưng dự đoán đúng chưa đủ để có một chứng minh tiệm cận. Ta còn phải chọn hằng số phù hợp, xác định ngưỡng từ đó bất đẳng thức cần chứng minh có hiệu lực, xử lý đầy đủ các trường hợp cơ sở và xây dựng giả thuyết quy nạp đủ mạnh để thay vào mọi lời gọi đệ quy.

Một lỗi thường gặp là đoán đúng \(T(n)=O(g(n))\), rồi viết một bước quy nạp không khép kín. Chẳng hạn, với \(T(n)=2T(n/2)+n\), giả thuyết \(T(n)\leq cn\) dẫn đến \(T(n)\leq cn+n\), không thể suy ra \(T(n)\leq cn\) với bất kỳ c cố định nào. Vấn đề ở đây không phải chọn c lớn hơn; dự đoán tuyến tính quá nhỏ. Ta cần dự đoán \(n\log n\). Ở một truy hồi khác, nghiệm thực sự là tuyến tính nhưng giả thuyết \(T(n)\leq cn\) vẫn có thể thiếu độ dư để hấp thụ hằng số cộng. Khi đó, bổ sung một số hạng hằng như \(cn-d\) giúp phép quy nạp khép kín.

Bài học này trình bày cách biến một dự đoán tiệm cận thành chứng minh quy nạp có thể kiểm tra được. Ta sẽ phân biệt hằng số trong cận trên và cận dưới, chọn ngưỡng cơ sở, dùng quy nạp mạnh khi có nhiều kích thước bài toán con, và xem các ví dụ có nghiệm \(n\log n\), tuyến tính và bậc hai.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Giải truy hồi** và tập trung vào việc chọn hằng số, ngưỡng cơ sở và giả thuyết quy nạp đủ mạnh.

Sau bài học, bạn có thể:

- Phát biểu cận \(O\), \(\Omega\) và \(\Theta\) bằng hằng số cùng ngưỡng.
- Giải thích vì sao một dự đoán đúng vẫn có thể đi kèm một giả thuyết quy nạp quá yếu.
- Chọn ngưỡng cơ sở để công thức truy hồi và bất đẳng thức quy nạp cùng có hiệu lực.
- Chọn hằng số c cho cận trên và hằng số d cho cận dưới.
- Viết giả thuyết quy nạp mạnh bao phủ mọi kích thước bài toán con nhỏ hơn n.
- Chứng minh cận \(O(n\log n)\) cho truy hồi chia đôi.
- Tăng cường giả thuyết bằng số hạng cộng hoặc trừ khi cần độ dư.
- Chứng minh cận \(\Theta(n)\) và \(\Theta(n^2)\) qua quy nạp.
- Xử lý ngưỡng, làm tròn và các trường hợp cơ sở hữu hạn.
- Chẩn đoán một bước quy nạp thất bại và quyết định nên đổi dự đoán hay tăng cường giả thuyết.

## 1. Từ hệ thức truy hồi đến mệnh đề cần chứng minh

Một hệ thức truy hồi mô tả đại lượng của bài toán kích thước n qua các bài toán nhỏ hơn. Ví dụ:

\[
T(n)=2T(n/2)+n
\]

mô tả hai bài toán con kích thước n/2 cùng với n đơn vị công việc bên ngoài đệ quy.

Để chứng minh tốc độ tăng trưởng, ta không chỉ biến đổi công thức. Ta cần đưa ra một mệnh đề có lượng từ rõ ràng, rồi chứng minh mệnh đề đó bằng quy nạp.

### 1.1. Cận trên Big-O

Ta muốn chứng minh:

\[
T(n)=O(g(n))
\]

Theo định nghĩa, cần tồn tại hai hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\leq T(n)\leq c\,g(n)
\quad\text{với mọi }n\geq n_0
\]

Trong đó:
- c là hệ số nhân cố định, không phụ thuộc n.
- \(n_0\) là ngưỡng từ đó bất đẳng thức phải đúng.
- g(n) là hàm tăng trưởng được dự đoán.
- Các giá trị nhỏ hơn \(n_0\) không quyết định ký hiệu Big-O, nhưng vẫn phải được xử lý nếu dùng chúng trong bước quy nạp.

Chứng minh không cần tìm c nhỏ nhất. Chỉ cần tìm một c hữu hạn thỏa tất cả điều kiện.

### 1.2. Cận dưới Big-Omega

Để chứng minh:

\[
T(n)=\Omega(g(n))
\]

ta cần các hằng số \(d>0\) và \(n_0\) sao cho:

\[
T(n)\geq d\,g(n)\geq0
\quad\text{với mọi }n\geq n_0
\]

Hằng số d thường được chọn nhỏ đủ để bất đẳng thức đúng ở cả bước quy nạp và các trường hợp cơ sở.

### 1.3. Cận chặt Theta

Ta có:

\[
T(n)=\Theta(g(n))
\]

khi chứng minh được cả hai phía:

\[
d\,g(n)\leq T(n)\leq c\,g(n)
\quad\text{với mọi }n\geq n_0
\]

Có thể dùng hai ngưỡng khác nhau cho hai chứng minh rồi lấy ngưỡng lớn hơn. Không bắt buộc hằng số c và d phải bằng nhau.

### 1.4. Hằng số không được phụ thuộc kích thước đầu vào

Trong một chứng minh Big-O, c phải là một hằng số cố định. Không thể chọn \(c=n\) trong bước quy nạp rồi gọi đó là một cận tuyến tính.

Tương tự, \(n_0\) phải là một số cố định. Một phát biểu chỉ đúng khi ngưỡng tăng theo chính n không phải là chứng minh Big-O.

### 1.5. Tại sao phải ghi rõ lượng từ?

Hai phát biểu sau khác nhau:

- Với mỗi n, tồn tại một c có thể phụ thuộc n sao cho \(T(n)\leq c g(n)\).
- Tồn tại một c cố định sao cho \(T(n)\leq c g(n)\) với mọi n đủ lớn.

Chỉ phát biểu thứ hai chứng minh Big-O. Khi dùng quy nạp, ta đang chứng minh một mệnh đề có cùng hằng số c cho tất cả kích thước thuộc phạm vi.

## 2. Ba thành phần của một chứng minh quy nạp

Một chứng minh quy nạp cho truy hồi thường có ba phần:

1. Mệnh đề quy nạp: phát biểu chính xác cận cần chứng minh.
2. Trường hợp cơ sở: xác minh mệnh đề ở một hoặc nhiều kích thước nhỏ.
3. Bước quy nạp: giả sử mệnh đề đúng cho các bài toán con rồi suy ra nó đúng cho kích thước hiện tại.

Với truy hồi có nhiều kích thước con khác nhau, quy nạp mạnh thường là cách viết tự nhiên nhất.

### 2.1. Mệnh đề cần chứng minh

Ví dụ, nếu dự đoán \(T(n)=O(n\log n)\), một mệnh đề cụ thể có thể là:

\[
P(n):\quad T(n)\leq c\,n\log_2 n
\]

Ta cần chọn miền n sao cho biểu thức bên phải có ý nghĩa và đủ lớn. Với n = 1, \(n\log_2 n=0\), trong khi T(1) thường dương. Vì vậy, có thể bắt đầu từ n = 2, hoặc dùng hàm dương như \(n\log_2(n+1)\) trong một phát biểu tổng quát.

### 2.2. Trường hợp cơ sở

Nếu truy hồi chỉ có hiệu lực khi n lớn hơn một ngưỡng, phải kiểm tra các kích thước trước ngưỡng đó.

Ví dụ, nếu công thức chỉ áp dụng cho n ≥ 4 và mỗi bài toán con có kích thước n/2, ta phải xác minh các kích thước nhỏ mà lời gọi đệ quy có thể chạm tới.

Không nên viết “các trường hợp nhỏ hiển nhiên” nếu cận đang dùng bằng 0, nếu có chia cho 0, hoặc nếu hằng số được chọn chưa đủ lớn để bao phủ chúng.

### 2.3. Bước quy nạp

Với quy nạp mạnh, tại bước n ta giả sử mệnh đề đúng cho mọi số nguyên m thỏa:

\[
1\leq m<n
\]

Sau đó dùng giả thuyết này cho từng kích thước bài toán con.

Ví dụ, nếu truy hồi chứa \(T(\lfloor n/2\rfloor)\) và \(T(\lceil n/2\rceil)\), cả hai chỉ số đều nhỏ hơn n khi n ≥ 2. Giả thuyết mạnh cung cấp cận cho cả hai lời gọi.

### 2.4. Kết luận

Sau khi chứng minh trường hợp cơ sở và bước quy nạp, ta kết luận mệnh đề đúng trên toàn miền đã chọn. Nếu mệnh đề là \(T(n)\leq c g(n)\), với c cố định, ta có cận Big-O tương ứng.

## 3. Vì sao quy nạp mạnh thường phù hợp với truy hồi?

Quy nạp thường giả sử mệnh đề đúng ở n−1 rồi chứng minh ở n. Quy nạp mạnh giả sử mệnh đề đúng cho mọi kích thước nhỏ hơn n.

### 3.1. Một bài toán con

Với:

\[
T(n)=T(n-1)+n
\]

giả thuyết ở n−1 thường đủ để thay trực tiếp vào truy hồi. Quy nạp mạnh vẫn hợp lệ, dù chưa cần dùng toàn bộ sức mạnh của nó.

### 3.2. Nhiều bài toán con

Với:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+f(n)
\]

ta cần cận cho cả hai kích thước. Quy nạp mạnh diễn đạt trực tiếp rằng mệnh đề đúng với mọi kích thước nhỏ hơn n.

### 3.3. Kích thước con không cố định theo một công thức duy nhất

Một thuật toán có thể tạo ra các bài toán con kích thước \(n_1,n_2,\ldots,n_k\), trong đó:

\[
0\leq n_i<n
\]

và tổng kích thước có thể bằng n hoặc nhỏ hơn n. Giả thuyết mạnh cho phép thay cận vào tất cả các \(T(n_i)\) mà không cần chứng minh riêng từng chuỗi bước quy nạp.

### 3.4. Điều kiện cần

Quy nạp mạnh chỉ dùng được khi mọi lời gọi đệ quy thực sự có kích thước nhỏ hơn n. Nếu một nhánh gọi lại kích thước n hoặc lớn hơn, truy hồi hoặc phép đo kích thước cần được xem xét lại.

## 4. Chọn hàm dự đoán trước khi chọn hằng số

Hằng số c không thể sửa một dự đoán tăng trưởng quá nhỏ.

### 4.1. Dự đoán từ cây đệ quy

Với truy hồi:

\[
T(n)=aT(n/b)+f(n)
\]

cây đệ quy gợi ý:
- Số mức xấp xỉ \(\log_b n\).
- Số nút ở mức i xấp xỉ \(a^i\).
- Kích thước mỗi nút ở mức i xấp xỉ \(n/b^i\).
- Công việc ở mỗi nút phụ thuộc f.

Tổng công việc các mức giúp chọn một hàm g(n) làm giả thuyết.

### 4.2. Dự đoán từ định lý Master

Khi truy hồi thỏa các giả định của định lý Master, định lý có thể cho một dự đoán tiệm cận. Sau đó, quy nạp là một cách chứng minh trực tiếp cận đã dự đoán.

Không phải mọi truy hồi đều thỏa điều kiện của định lý Master. Với kích thước con lệch, hệ số thay đổi hoặc số hạng không đều, có thể cần cây đệ quy, phép thế, Akra–Bazzi hoặc một phương pháp khác để đoán g(n).

### 4.3. Dự đoán phải đủ lớn để hấp thụ công việc ngoài đệ quy

Nếu tổng chi phí đệ quy đã ở bậc g(n), nhưng f(n) cũng có cùng bậc, giả thuyết cần có đủ độ dư để hấp thụ f(n).

Ví dụ, với \(T(n)=2T(n/2)+n\), nếu thử g(n)=n thì hai lời gọi con đã dùng hết ngân sách c n, còn số hạng +n vẫn chưa được tính. Không có c cố định nào giải quyết được bất đẳng thức đó.

### 4.4. Đừng nhầm dự đoán sai với giả thuyết yếu

Có hai tình huống:

- Hàm g(n) nhỏ hơn nghiệm thật: cần đổi dự đoán.
- Hàm g(n) đúng bậc nhưng dạng bất đẳng thức thiếu độ dư: cần tăng cường giả thuyết.

Ví dụ truy hồi chia đôi có nghiệm \(n\log n\), nên giả thuyết O(n) là dự đoán sai. Truy hồi cộng hai nửa và thêm 1 có nghiệm tuyến tính, nhưng dạng \(T(n)\leq cn\) có thể thiếu độ dư; dạng \(T(n)\leq cn-d\) khắc phục được.

## 5. Khuôn mẫu chọn hằng số cho cận trên

Xét truy hồi tổng quát:

\[
T(n)=\sum_{i=1}^{k} a_i T(n_i)+f(n)
\]

trong đó \(a_i\geq0\), mọi \(n_i<n\), và f(n) không âm trong miền đang xét.

Ta muốn chứng minh:

\[
T(n)\leq c\,g(n)
\]

### 5.1. Thay giả thuyết quy nạp

Giả sử với mọi m < n:

\[
T(m)\leq c\,g(m)
\]

Khi đó:

\[
T(n)\leq c\sum_{i=1}^{k}a_i g(n_i)+f(n)
\]

Muốn suy ra \(T(n)\leq c g(n)\), chỉ cần chứng minh:

\[
c\left(g(n)-\sum_{i=1}^{k}a_i g(n_i)\right)\geq f(n)
\]

### 5.2. Phần dư của hàm dự đoán

Đặt:

\[
\Delta(n)=g(n)-\sum_{i=1}^{k}a_i g(n_i)
\]

Nếu \(\Delta(n)>0\), điều kiện bước quy nạp trở thành:

\[
c\geq\frac{f(n)}{\Delta(n)}
\]

Ta cần một c cố định đủ lớn để bất đẳng thức đúng với mọi n trong miền quy nạp.

Nếu tồn tại một hằng số C sao cho:

\[
\frac{f(n)}{\Delta(n)}\leq C
\]

với mọi n đủ lớn, ta có thể chọn c ≥ C.

### 5.3. Chọn c từ trường hợp cơ sở

Giả sử ta muốn mệnh đề đúng cho mọi n ≥ 1 và g(n)>0. Với tập cơ sở hữu hạn \(1\leq n<N\), chọn:

\[
c\geq
\max_{1\leq n<N}\frac{T(n)}{g(n)}
\]

Sau đó tăng c nếu cần để thỏa điều kiện bước quy nạp.

Khi đó một c duy nhất bao phủ cả trường hợp cơ sở và bước quy nạp.

### 5.4. Khi phần dư không dương

Nếu \(\Delta(n)\leq0\) trong khi f(n)>0, phép thế đơn giản không thể chứng minh cận bằng dạng giả thuyết đã chọn.

Có ba khả năng:
- Dự đoán g(n) quá nhỏ.
- Dạng giả thuyết thiếu một số hạng phụ để tạo độ dư.
- Cần một phương pháp chứng minh khác.

Không nên tiếp tục tăng c vô hạn. Nếu phần dư không dương, tăng c không làm bất đẳng thức tốt hơn.

### 5.5. Hằng số và ngưỡng

Có thể chọn c và ngưỡng N theo hai cách:
- Tìm một ngưỡng N để các bất đẳng thức đại số đúng, rồi chọn c đủ lớn để bao phủ các trường hợp cơ sở.
- Chọn c trước, sau đó tìm N sao cho bước quy nạp đúng từ N trở đi.

Cả hai cách đều hợp lệ nếu cuối cùng có một c và N cố định, và mọi trường hợp nhỏ hơn N được kiểm tra.

## 6. Chọn ngưỡng cơ sở n₀

Ngưỡng cơ sở không phải một con số trang trí. Nó bảo đảm các điều kiện toán học cần cho truy hồi và phép quy nạp.

### 6.1. Truy hồi bắt đầu từ đâu?

Một thuật toán thường dừng đệ quy khi n ≤ n_base. Công thức truy hồi chỉ áp dụng cho n lớn hơn ngưỡng đó.

Ta phải kiểm tra riêng mọi giá trị trong miền dừng hoặc miền ngoại lệ.

### 6.2. Bảo đảm bài toán con nhỏ hơn n

Với truy hồi chia đôi, n ≥ 2 bảo đảm \(\lfloor n/2\rfloor<n\) và \(\lceil n/2\rceil<n\). Với truy hồi \(T(n-1)\), cần n ≥ 2.

Nếu có các lời gọi kích thước n−c, n/b hoặc \(\lfloor n/b\rfloor\), cần xác minh chúng hợp lệ và nhỏ hơn n trong miền đã chọn.

### 6.3. Bảo đảm hàm g dương

Nếu chứng minh dùng tỉ số \(T(n)/g(n)\), cần g(n)>0 trên miền cơ sở. Với \(g(n)=n\log n\), tại n=1 giá trị bằng 0. Có thể:
- Bắt đầu mệnh đề từ n ≥ 2.
- Xử lý T(1) như một trường hợp cơ sở riêng.
- Dùng một hàm tương đương tiệm cận như \(n\log(n+1)\), dương với n ≥ 1.

### 6.4. Bảo đảm bất đẳng thức phụ

Có thể cần n đủ lớn để:
- \(\log n\geq1\).
- \(n^p\) lớn hơn một số hạng bậc thấp.
- Một mẫu số dương.
- Một hàm đơn điệu trong miền xét.
- Bỏ qua phần làm tròn hoặc hấp thụ sai số làm tròn.

Hãy ghi rõ điều kiện như \(n\geq n_0\), không dùng một bất đẳng thức chỉ đúng “khi n lớn” mà không chỉ ra ngưỡng tồn tại.

### 6.5. Các trường hợp cơ sở phải khớp với giả thuyết

Nếu giả thuyết là:

\[
T(n)\leq c\,n\log_2 n
\]

thì kiểm tra tại n=2, n=4 hoặc các giá trị nhỏ được dùng làm cơ sở. Nếu giả thuyết mạnh hơn:

\[
T(n)\leq c\,n\log_2 n+d n
\]

phải kiểm tra đúng dạng này, với cùng c và d ở mọi kích thước.

## 7. Ví dụ 1: Chứng minh O(n log n) cho truy hồi chia đôi

Xét:

\[
T(n)=2T(n/2)+n
\]

với n là lũy thừa của 2, \(T(1)=1\), và công thức truy hồi áp dụng cho n ≥ 2.

Ta dự đoán:

\[
T(n)=O(n\log n)
\]

### 7.1. Đổi biến để dùng quy nạp

Vì n là lũy thừa của 2, đặt:

\[
n=2^k
\]

và:

\[
U(k)=T(2^k)
\]

Khi đó:

\[
U(k)=2U(k-1)+2^k
\]

với \(U(0)=1\).

Mục tiêu tương đương là chứng minh:

\[
U(k)=O(k2^k)
\]

### 7.2. Chọn giả thuyết

Ta thử mệnh đề:

\[
P(k):\quad U(k)\leq c\,k2^k
\]

với k ≥ 1.

Dùng k thay vì n giúp biểu thức không gặp vấn đề \(\log 1=0\) ở trường hợp cơ sở k=0. Ta bắt đầu từ k=1 và xử lý U(0) khi thay vào bước đầu nếu cần.

### 7.3. Trường hợp cơ sở

Tính:

\[
U(1)=2U(0)+2=2\cdot1+2=4
\]

Mệnh đề tại k=1 yêu cầu:

\[
4\leq c\cdot1\cdot2
\]

Do đó cần:

\[
c\geq2
\]

### 7.4. Bước quy nạp

Giả sử với mọi j thỏa \(1\leq j<k\):

\[
U(j)\leq c\,j2^j
\]

Với k ≥ 2, truy hồi cho:

\[
U(k)=2U(k-1)+2^k
\]

Áp dụng giả thuyết tại k−1:

\[
U(k)\leq2\left(c(k-1)2^{k-1}\right)+2^k
\]

Rút gọn:

\[
U(k)\leq c(k-1)2^k+2^k
\]

\[
U(k)\leq(c(k-1)+1)2^k
\]

Muốn có:

\[
U(k)\leq ck2^k
\]

chỉ cần:

\[
c(k-1)+1\leq ck
\]

tương đương:

\[
1\leq c
\]

### 7.5. Chọn hằng số

Điều kiện cơ sở yêu cầu c ≥ 2. Điều kiện bước quy nạp yêu cầu c ≥ 1.

Chọn:

\[
c=2
\]

thỏa cả hai.

Vậy:

\[
U(k)\leq2k2^k
\]

Thay \(2^k=n\) và \(k=\log_2 n\):

\[
T(n)\leq2n\log_2 n
\]

Do đó:

\[
\boxed{T(n)=O(n\log n)}
\]

### 7.6. Điều gì làm chứng minh khép kín?

- Hàm dự đoán \(k2^k\) đủ lớn để hấp thụ số hạng \(2^k\).
- Hằng số c được chọn sau khi xét cả cơ sở và bước quy nạp.
- Giả thuyết được dùng cho kích thước nhỏ hơn k.
- Mỗi bất đẳng thức được suy ra từ một điều kiện rõ ràng.

### 7.7. Chứng minh cận dưới để có Theta

Ta cũng có thể chứng minh:

\[
U(k)=\Omega(k2^k)
\]

Chọn hằng số d>0 và giả thuyết:

\[
U(k)\geq d\,k2^k
\]

Trường hợp cơ sở k=1 yêu cầu:

\[
4\geq2d
\]

nên d ≤ 2.

Giả sử \(U(k-1)\geq d(k-1)2^{k-1}\). Khi đó:

\[
U(k)=2U(k-1)+2^k
\]

\[
U(k)\geq d(k-1)2^k+2^k
\]

\[
U(k)\geq(d(k-1)+1)2^k
\]

Muốn suy ra \(U(k)\geq dk2^k\), cần:

\[
d(k-1)+1\geq dk
\]

hay:

\[
1\geq d
\]

Chọn d=1 thỏa cả cơ sở lẫn bước quy nạp. Do đó:

\[
U(k)\geq k2^k
\]

Kết hợp hai phía:

\[
\boxed{T(n)=\Theta(n\log n)}
\]

trên miền n là lũy thừa của 2. Các biến thể làm tròn có thể được xử lý bằng quy nạp trên n với một ngưỡng và các hằng số phù hợp.

## 8. Vì sao giả thuyết O(n) thất bại trong ví dụ trên?

Giả sử ta thử:

\[
T(n)\leq cn
\]

với truy hồi:

\[
T(n)=2T(n/2)+n
\]

Thay giả thuyết vào hai bài toán con:

\[
T(n)\leq2c(n/2)+n
\]

\[
T(n)\leq cn+n
\]

Để suy ra \(T(n)\leq cn\), ta cần:

\[
cn+n\leq cn
\]

Điều này tương đương n ≤ 0, không đúng với n dương.

### 8.1. Tăng c không giúp

Dù c là 10, 100 hay một triệu, số hạng +n vẫn còn nguyên sau khi thay giả thuyết. Không có c cố định nào làm \(cn+n\leq cn\).

### 8.2. Kết luận đúng

Bước quy nạp thất bại ở đây là dấu hiệu dự đoán O(n) quá nhỏ. Cây đệ quy cũng cho thấy mỗi mức có tổng công việc bậc n và có khoảng log n mức, nên \(n\log n\) là dự đoán phù hợp hơn.

### 8.3. Cách chẩn đoán

Khi bước quy nạp thất bại, hãy hỏi theo thứ tự:
1. Hằng số c có xuất hiện trong phần dư với hệ số dương không?
2. Có thể chọn c lớn hơn để hấp thụ số hạng phụ không?
3. Nếu tăng c vẫn không giúp, hàm g(n) có quá nhỏ không?
4. Nếu g(n) đúng bậc, giả thuyết có cần thêm số hạng phụ không?

Không được mặc định mọi bước quy nạp thất bại đều do chọn c chưa đủ lớn.

## 9. Ví dụ 2: Tăng cường giả thuyết tuyến tính bằng số hạng trừ

Xét truy hồi:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+1
\]

với \(T(1)=1\), áp dụng cho n ≥ 2.

Ta dự đoán nghiệm tuyến tính vì tổng kích thước hai bài toán con bằng n và mỗi nút chỉ thêm một đơn vị công việc.

### 9.1. Thử giả thuyết đơn giản

Giả sử:

\[
T(m)\leq cm
\quad\text{với mọi }m<n
\]

Đặt:

\[
a=\lfloor n/2\rfloor,\quad b=\lceil n/2\rceil
\]

Ta có a+b=n. Thay giả thuyết:

\[
T(n)\leq ca+cb+1
\]

\[
T(n)\leq cn+1
\]

Kết quả này chưa cho \(T(n)\leq cn\). Phần dư +1 không được hấp thụ.

Điều đó không chứng minh nghiệm không tuyến tính. Nó chỉ cho thấy dạng giả thuyết hiện tại không có độ dư.

### 9.2. Tăng cường mệnh đề

Ta thử một dạng mạnh hơn:

\[
P(n):\quad T(n)\leq cn-d
\]

trong đó c và d là hằng số dương.

Giả sử mệnh đề đúng cho mọi m<n. Với a và b như trên:

\[
T(n)\leq(ca-d)+(cb-d)+1
\]

Vì a+b=n:

\[
T(n)\leq cn-2d+1
\]

Muốn suy ra:

\[
T(n)\leq cn-d
\]

chỉ cần:

\[
cn-2d+1\leq cn-d
\]

tương đương:

\[
d\geq1
\]

### 9.3. Chọn c từ trường hợp cơ sở

Với n=1, mệnh đề yêu cầu:

\[
1=T(1)\leq c-d
\]

Do đó:

\[
c\geq d+1
\]

Chọn d=1 và c=2. Khi đó:

\[
T(n)\leq2n-1
\]

cho mọi n≥1.

### 9.4. Kết quả chính xác

Trong truy hồi này, đẳng thức thực tế là:

\[
T(n)=2n-1
\]

Ta có thể kiểm tra:
- T(1)=1.
- Nếu hai bài toán con có tổng kích thước n và mỗi bài toán con có giá trị \(2m-1\), thì:

\[
T(n)=(2a-1)+(2b-1)+1
\]

\[
T(n)=2(a+b)-1=2n-1
\]

Vậy giả thuyết tăng cường vừa đủ để chứng minh nghiệm tuyến tính.

### 9.5. Bài học

Một giả thuyết quy nạp mạnh hơn có thể chứa số hạng phụ không làm thay đổi bậc tiệm cận. Dạng \(2n-1\) vẫn là O(n), nhưng có đủ độ dư để hấp thụ hằng số cộng ở mỗi nút.

## 10. Ví dụ 3: Chứng minh Theta(n²) cho truy hồi tuyến tính

Xét:

\[
T(n)=T(n-1)+n
\]

với \(T(1)=1\).

Dự đoán:

\[
T(n)=\Theta(n^2)
\]

Ta sẽ chứng minh cận trên và cận dưới riêng biệt.

### 10.1. Cận trên

Muốn chứng minh O(n²), thử:

\[
T(n)\leq cn^2
\]

với c>0.

Trường hợp cơ sở n=1 yêu cầu:

\[
1\leq c
\]

Chọn c≥1.

Giả sử:

\[
T(n-1)\leq c(n-1)^2
\]

Khi đó:

\[
T(n)=T(n-1)+n
\]

\[
T(n)\leq c(n-1)^2+n
\]

Khai triển:

\[
T(n)\leq cn^2-2cn+c+n
\]

Muốn có \(T(n)\leq cn^2\), cần:

\[
n\leq c(2n-1)
\]

Với n≥1, ta có \(n\leq2n-1\). Do đó c≥1 là đủ.

Vậy:

\[
T(n)\leq n^2
\]

với lựa chọn c=1, và \(T(n)=O(n^2)\).

### 10.2. Cận dưới

Muốn chứng minh \(\Omega(n^2)\), thử:

\[
T(n)\geq dn^2
\]

với d>0.

Trường hợp cơ sở n=1 yêu cầu:

\[
1\geq d
\]

Giả sử:

\[
T(n-1)\geq d(n-1)^2
\]

Ta có:

\[
T(n)\geq d(n-1)^2+n
\]

Muốn suy ra \(T(n)\geq dn^2\), cần:

\[
d(n-1)^2+n\geq dn^2
\]

Rút gọn:

\[
n\geq d(2n-1)
\]

Vì:

\[
\frac{n}{2n-1}\geq\frac12
\]

với n≥1, chọn d=1/2 là đủ.

Do đó:

\[
T(n)\geq\frac12n^2
\]

và \(T(n)=\Omega(n^2)\).

### 10.3. Kết luận

Kết hợp hai phía:

\[
\boxed{T(n)=\Theta(n^2)}
\]

Ta không cần tìm nghiệm đóng để chứng minh bậc tăng trưởng. Quy nạp với các hằng số thích hợp đã đủ.

## 11. Chọn hằng số cho cận dưới

Cận dưới dùng logic tương tự cận trên nhưng chiều bất đẳng thức đảo lại.

Xét truy hồi:

\[
T(n)=\sum_{i=1}^{k}a_iT(n_i)+f(n)
\]

với các hệ số và chi phí không âm.

Ta muốn chứng minh:

\[
T(n)\geq d\,g(n)
\]

### 11.1. Thay giả thuyết

Giả sử với mọi m<n:

\[
T(m)\geq d\,g(m)
\]

Khi đó:

\[
T(n)\geq d\sum_{i=1}^{k}a_i g(n_i)+f(n)
\]

Muốn suy ra \(T(n)\geq d g(n)\), cần:

\[
f(n)\geq d\left(g(n)-\sum_{i=1}^{k}a_i g(n_i)\right)
\]

Nếu phần dư \(\Delta(n)\) dương, điều kiện tương đương:

\[
d\leq\frac{f(n)}{\Delta(n)}
\]

### 11.2. Chọn d từ miền quy nạp

Ta chọn d đủ nhỏ để:
- Mệnh đề đúng trên các trường hợp cơ sở.
- Điều kiện bước quy nạp đúng với mọi n trong miền xét.

Nếu g(n)>0 trên miền cơ sở hữu hạn, có thể yêu cầu:

\[
d\leq
\min_{1\leq n<N}\frac{T(n)}{g(n)}
\]

rồi giảm d thêm nếu cần.

### 11.3. Không chọn d bằng 0

Một bất đẳng thức \(T(n)\geq0\) không chứng minh \(\Omega(g(n))\) với g tăng không bị chặn. Hằng số d phải dương và cố định.

### 11.4. Cận dưới không tự suy ra từ cận trên

Chứng minh O(g(n)) không chứng minh \(\Omega(g(n))\). Cần một lập luận độc lập cho cận dưới, hoặc một nghiệm chính xác đủ mạnh để suy ra cả hai.

## 12. Cách xử lý ngưỡng và các bài toán con nhỏ

Một truy hồi thường có dạng:

\[
T(n)=
\begin{cases}
\text{chi phí cơ sở}, & n\leq n_b\\
\text{biểu thức truy hồi}, & n>n_b
\end{cases}
\]

Ngưỡng dừng đệ quy \(n_b\) và ngưỡng chứng minh \(n_0\) có liên quan nhưng không nhất thiết bằng nhau.

### 12.1. Ngưỡng dừng của thuật toán

\(n_b\) là kích thước mà thuật toán xử lý trực tiếp, không gọi đệ quy nữa. Ví dụ, một thuật toán chia để trị có thể chuyển sang sắp xếp trực tiếp khi đoạn có tối đa 16 phần tử.

### 12.2. Ngưỡng của bất đẳng thức

\(n_0\) là kích thước từ đó cận tiệm cận được yêu cầu đúng. Ta có thể chọn \(n_0\) lớn hơn \(n_b\) nếu cần bất đẳng thức phụ.

### 12.3. Kiểm tra tất cả trường hợp cơ sở

Nếu truy hồi dừng khi n≤16, chứng minh quy nạp cần bao phủ mọi kích thước cơ sở mà giả thuyết áp dụng, không chỉ n=1.

Nếu thuật toán có nhiều trường hợp theo chẵn/lẻ, phải kiểm tra mỗi nhánh hoặc chứng minh một cận chung bao phủ tất cả.

### 12.4. Làm tròn kích thước

Với truy hồi:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+f(n)
\]

hai kích thước con có thể khác nhau một đơn vị. Ta cần thay cận cho cả hai, không được tự ý thay cả hai bằng n/2 nếu điều đó làm mất một phần chi phí hoặc sai chiều bất đẳng thức.

### 12.5. Bảo đảm mọi chỉ số nằm trong miền giả thuyết

Nếu giả thuyết chỉ được phát biểu cho m≥n0 nhưng một lời gọi đệ quy có m<n0, không thể áp dụng giả thuyết cho lời gọi đó. Có hai cách:
- Phát biểu giả thuyết cho mọi m≥1 và chọn hằng số bao phủ các trường hợp nhỏ.
- Tách riêng các lời gọi nhỏ và dùng cận cơ sở trực tiếp.

Cách thứ nhất thường ngắn hơn nếu hàm g dương trên toàn miền.

## 13. Giả thuyết mạnh hơn có thể gồm nhiều số hạng

Không phải lúc nào dạng \(c g(n)\) cũng tạo đủ độ dư. Ta có thể thử:

\[
T(n)\leq c g(n)+h(n)
\]

hoặc:

\[
T(n)\leq c g(n)-h(n)
\]

với h(n) có bậc thấp hơn g(n), hoặc là một hằng số.

### 13.1. Số hạng cộng

Dạng:

\[
T(n)\leq c g(n)+d h(n)
\]

có thể hữu ích nếu truy hồi sinh ra một phần dư dương chưa được g(n) hấp thụ.

Ví dụ, khi một phép chia có làm tròn, số hạng O(1) hoặc O(log n) có thể xuất hiện. Một giả thuyết chứa số hạng phụ giúp theo dõi phần này.

### 13.2. Số hạng trừ

Dạng:

\[
T(n)\leq c g(n)-d
\]

có thể tạo độ dư cố định để hấp thụ hằng số cộng ở mỗi bước, như ví dụ \(2n-1\).

### 13.3. Thêm nhiều thành phần

Trong một số chứng minh, ta dùng:

\[
T(n)\leq c_1g_1(n)+c_2g_2(n)+\cdots+c_rg_r(n)
\]

Mỗi thành phần xử lý một nguồn tăng trưởng khác nhau. Cần chọn các hệ số sao cho hệ bất đẳng thức ở bước quy nạp đồng thời đúng.

### 13.4. Không làm giả thuyết phức tạp vô ích

Giả thuyết mạnh hơn cần giúp bước quy nạp dễ chứng minh hơn. Nếu thêm nhiều tham số mà không tạo ra bất đẳng thức khép kín, nó chỉ làm chứng minh khó đọc.

Hãy thêm số hạng phụ dựa trên phần dư cụ thể xuất hiện sau khi thay giả thuyết, không thêm tùy tiện.

## 14. Quy nạp mạnh với truy hồi có nhiều kích thước con

Xét một truy hồi tổng quát:

\[
T(n)=T(n_1)+T(n_2)+\cdots+T(n_k)+f(n)
\]

trong đó mỗi \(n_i<n\).

Một giả thuyết mạnh phù hợp là:

\[
P(n):\quad T(m)\leq c g(m)
\quad\text{với mọi }1\leq m\leq n
\]

Ở bước chứng minh cho n, ta dùng phần giả thuyết cho các \(n_i\).

### 14.1. Không chỉ giả sử tại n−1

Nếu n có các bài toán con kích thước \(\lfloor n/3\rfloor\), \(\lfloor 2n/3\rfloor\), hoặc các kích thước phụ thuộc dữ liệu, giả thuyết tại đúng n−1 không thể thay trực tiếp cho tất cả nếu không có một lập luận bổ sung.

Quy nạp mạnh giải quyết điều này bằng cách giả sử mệnh đề đúng cho toàn bộ miền nhỏ hơn n.

### 14.2. Tổng kích thước không nhất thiết bằng n

Một thuật toán có thể tạo các bài toán con chồng lấp dữ liệu hoặc có tổng kích thước lớn hơn n. Khi đó, không thể dùng riêng \(n_1+\cdots+n_k=n\) nếu đẳng thức không đúng.

Ta phải giữ các kích thước thực trong biểu thức:

\[
\sum_i g(n_i)
\]

rồi chứng minh bất đẳng thức phù hợp.

### 14.3. Bài toán con có thể có kích thước 0

Nếu một lời gọi có kích thước 0, cần định nghĩa T(0) hoặc xử lý nhánh đó như trường hợp cơ sở. Không được áp dụng công thức có \(\log 0\) hay chia cho 0.

### 14.4. Đệ quy nhiều nhánh và hệ số

Nếu có a lời gọi cùng kích thước n/b, tổng đóng góp là \(aT(n/b)\). Không được quên hệ số a khi thay giả thuyết; đây là nguyên nhân phổ biến làm cận bị đánh giá thấp.

## 15. Dùng cây đệ quy để chọn giả thuyết rồi dùng quy nạp để chứng minh

Cây đệ quy và quy nạp là hai công cụ bổ trợ.

### 15.1. Cây đệ quy trả lời câu hỏi dự đoán

Ta tính:
- Chi phí mỗi nút.
- Số nút mỗi mức.
- Số mức.
- Tổng chi phí các lá.
- Phần việc ngoài đệ quy.

Từ đó dự đoán g(n).

### 15.2. Quy nạp trả lời câu hỏi cận có đúng không

Sau khi có g(n), chọn c, n0 và mệnh đề. Quy nạp kiểm tra rằng cận được bảo toàn khi đi từ các bài toán con lên bài toán kích thước n.

### 15.3. Khi hai phương pháp không khớp

Nếu cây đệ quy gợi ý g(n) nhưng quy nạp đơn giản không khép kín, hãy kiểm tra:
- Việc làm tròn.
- Số hạng ở lá.
- Chi phí tại mỗi mức.
- Hằng số cộng.
- Giả thuyết có đủ độ dư không.

Có thể cần đổi dạng mệnh đề mà không đổi bậc tăng trưởng.

## 16. Các lỗi chứng minh thường gặp

### 16.1. Chọn c phụ thuộc n

Nếu c tăng theo n, nó không phải hằng số của Big-O. Hãy tìm một c cố định bao phủ toàn bộ miền.

### 16.2. Chỉ kiểm tra một trường hợp cơ sở

Nếu truy hồi chỉ có hiệu lực từ n≥4 hoặc có nhánh chẵn/lẻ, một trường hợp cơ sở có thể chưa đủ. Kiểm tra toàn bộ kích thước nhỏ cần thiết.

### 16.3. Bỏ qua lời gọi đệ quy thứ hai

Với truy hồi chia thành hai phần không bằng nhau, phải thay cận cho cả hai phần. Chỉ xử lý một nhánh sẽ làm thiếu công việc.

### 16.4. Dùng giả thuyết tại n−1 cho kích thước khác

Nếu một bài toán con có kích thước \(\lceil n/2\rceil\), hãy nêu rõ nó nhỏ hơn n và dùng quy nạp mạnh. Đừng thay nó bằng n−1 nếu không có lý do.

### 16.5. Quên số hạng ngoài đệ quy

Khi thay cận cho các lời gọi con, phải giữ nguyên f(n). Đây thường là phần tạo ra nhu cầu tăng cường giả thuyết.

### 16.6. Tăng c khi phần dư sai dấu

Nếu \(g(n)-\sum_i a_i g(n_i)\leq0\) nhưng f(n)>0, tăng c không giúp chứng minh cận theo dạng đó. Hãy đổi g hoặc bổ sung số hạng.

### 16.7. Bỏ qua n nhỏ

Một cận tiệm cận chỉ cần đúng từ n0, nhưng nếu dùng quy nạp từ một cơ sở nhỏ hơn n0, các giá trị trung gian vẫn phải được kiểm soát.

### 16.8. Dùng log không xác định

Nếu g(n)=n log n, hãy xử lý n=1 riêng hoặc chọn một hàm tương đương dương trên toàn miền như n log(n+1).

### 16.9. Chứng minh O rồi kết luận Theta

Cận trên không đủ để kết luận Theta. Cần một cận dưới độc lập.

### 16.10. Không nêu miền n

Nếu truy hồi chỉ áp dụng cho lũy thừa của 2, kết luận trực tiếp chỉ bao phủ miền đó. Muốn mở rộng sang mọi n nguyên dương, cần xử lý biến thể làm tròn hoặc so sánh với kích thước lân cận.

## 17. Quy trình thực hành để khép kín chứng minh

Khi cần chứng minh một nghiệm truy hồi có bậc g(n), hãy làm theo quy trình sau.

1. **Viết chính xác truy hồi.** Ghi trường hợp cơ sở, miền áp dụng, phép làm tròn và số lượng lời gọi.
2. **Dự đoán g(n).** Dùng cây đệ quy, phép thế hoặc định lý phù hợp.
3. **Chọn dạng mệnh đề.** Bắt đầu với \(T(n)\leq c g(n)\); nếu phần dư không đủ, xem xét số hạng phụ.
4. **Chọn miền quy nạp.** Xác định n0 để công thức truy hồi và các bất đẳng thức phụ có hiệu lực.
5. **Viết giả thuyết mạnh.** Giả sử mệnh đề đúng với mọi kích thước nhỏ hơn n.
6. **Thay từng lời gọi.** Không bỏ sót nhánh hoặc hệ số.
7. **Rút gọn phần dư.** Tách phần chứa c khỏi f(n).
8. **Tìm điều kiện của c.** Xác định c phải lớn hơn hoặc nhỏ hơn đại lượng nào.
9. **Kiểm tra trường hợp cơ sở.** Chọn c để cùng lúc thỏa các giá trị nhỏ.
10. **Chứng minh bước quy nạp.** Nêu rõ bất đẳng thức nào bảo đảm kết luận.
11. **Lặp lại cho cận dưới.** Dùng d>0 và chiều bất đẳng thức phù hợp.
12. **Kết luận đúng ký hiệu.** Chỉ kết luận O, Omega hoặc Theta theo những cận đã chứng minh.
13. **Kiểm tra phạm vi.** Nêu rõ kết quả cho lũy thừa của b, mọi số nguyên hay một miền tham số cụ thể.

## 18. Mẫu trình bày một chứng minh

Có thể dùng khuôn sau để viết lời giải rõ ràng:

**Mục tiêu.** Chứng minh \(T(n)=O(g(n))\).

**Giả thuyết.** Chọn c>0 và chứng minh \(T(m)\leq c g(m)\) với mọi m trong miền quy nạp.

**Cơ sở.** Kiểm tra từng m trong tập cơ sở. Từ đó thu được điều kiện \(c\geq C_0\).

**Bước quy nạp.** Giả sử cận đúng với mọi kích thước nhỏ hơn n. Thay các cận này vào truy hồi:

\[
T(n)\leq c\sum_i a_i g(n_i)+f(n)
\]

**Điều kiện hằng số.** Chứng minh:

\[
f(n)\leq c\left(g(n)-\sum_i a_i g(n_i)\right)
\]

với mọi n≥n0. Chọn c đủ lớn để đồng thời thỏa cơ sở và bước quy nạp.

**Kết luận.** Suy ra \(T(n)\leq c g(n)\) cho mọi n trong miền đã chứng minh, nên \(T(n)=O(g(n))\).

Đối với cận dưới, thay dấu và chọn d>0 theo điều kiện tương ứng. Đối với Theta, trình bày hai chứng minh riêng.

## 19. Bài tập tự kiểm tra

### Bài 1: Định nghĩa Big-O

Muốn chứng minh \(T(n)=O(g(n))\), cần chọn những gì?

**Đáp án tham khảo:** Hai hằng số cố định c>0 và n0 sao cho \(T(n)\leq c g(n)\) với mọi n≥n0.

### Bài 2: Hằng số phụ thuộc n

Một lời giải chọn \(c=n\) để chứng minh \(T(n)\leq c n\). Đây có phải chứng minh O(n) không?

**Đáp án tham khảo:** Không. Hằng số của Big-O không được phụ thuộc n.

### Bài 3: Quy nạp mạnh

Vì sao truy hồi có hai bài toán con kích thước \(\lfloor n/2\rfloor\) và \(\lceil n/2\rceil\) thường dùng quy nạp mạnh?

**Đáp án tham khảo:** Ta cần giả thuyết đúng cho mọi kích thước nhỏ hơn n để áp dụng cho cả hai lời gọi. Quy nạp mạnh diễn đạt trực tiếp điều đó.

### Bài 4: Dự đoán quá nhỏ

Với \(T(n)=2T(n/2)+n\), vì sao giả thuyết O(n) không khép kín?

**Đáp án tham khảo:** Thay \(T(n/2)\leq c(n/2)\) cho hai nhánh cho \(T(n)\leq cn+n\), không thể suy ra \(T(n)\leq cn\) với c cố định. Dự đoán đúng là O(n log n).

### Bài 5: Chọn c

Trong chứng minh O(n log n) cho truy hồi chia đôi ở bài học, điều kiện bước quy nạp yêu cầu c ít nhất bao nhiêu?

**Đáp án tham khảo:** c≥1; điều kiện cơ sở k=1 yêu cầu c≥2, nên chọn c=2 thỏa cả hai.

### Bài 6: Chọn ngưỡng

Nếu truy hồi chỉ đúng với n≥8, có thể bắt đầu bước quy nạp tại n=2 không?

**Đáp án tham khảo:** Không, trừ khi có một công thức hoặc lập luận khác cho miền 2 đến 7. Cần xử lý các trường hợp cơ sở và chọn ngưỡng phù hợp với miền truy hồi.

### Bài 7: Giả thuyết tăng cường

Với \(T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+1\), vì sao dạng \(T(n)\leq cn\) chưa đủ?

**Đáp án tham khảo:** Phép thế cho \(T(n)\leq cn+1\). Số hạng +1 không được hấp thụ. Dạng \(T(n)\leq cn-d\) tạo độ dư.

### Bài 8: Chọn d

Trong dạng \(T(n)\leq cn-d\) của ví dụ trên, bước quy nạp yêu cầu điều kiện nào trên d?

**Đáp án tham khảo:** \(d\geq1\), vì hai bài toán con tạo ra phần trừ 2d còn truy hồi cộng 1.

### Bài 9: Cận dưới

Muốn chứng minh \(T(n)=\Omega(g(n))\), hằng số d phải có tính chất gì?

**Đáp án tham khảo:** d phải dương, cố định và làm cho \(T(n)\geq d g(n)\) đúng từ một ngưỡng trở đi.

### Bài 10: Cận Theta

Đã chứng minh \(T(n)=O(n^2)\). Có thể kết luận \(T(n)=\Theta(n^2)\) chưa?

**Đáp án tham khảo:** Chưa. Cần chứng minh thêm \(T(n)=\Omega(n^2)\).

### Bài 11: Truy hồi tuyến tính

Với \(T(n)=T(n-1)+n\), dự đoán tăng trưởng nào phù hợp?

**Đáp án tham khảo:** \(\Theta(n^2)\), vì tổng các số hạng từ 1 đến n có bậc hai.

### Bài 12: Làm tròn

Trong truy hồi có floor và ceil, tại sao không nên thay cả hai kích thước con bằng n/2 mà không giải thích?

**Đáp án tham khảo:** Vì kích thước con thực tế có thể lệch một đơn vị; cần chứng minh bất đẳng thức vẫn đúng sau khi làm tròn.

### Bài 13: Phần dư

Đặt \(\Delta(n)=g(n)-\sum_i a_i g(n_i)\). Với cận trên, điều kiện cơ bản nào cần kiểm tra?

**Đáp án tham khảo:** Cần có \(c\Delta(n)\geq f(n)\). Nếu \(\Delta(n)\leq0\) trong khi f(n)>0, phép thế đơn giản không thể khép kín.

### Bài 14: Cơ sở hữu hạn

Nếu g(n)>0 và có một tập cơ sở hữu hạn, có thể chọn c như thế nào để bao phủ các trường hợp đó?

**Đáp án tham khảo:** Chọn c không nhỏ hơn \(\max T(n)/g(n)\) trên tập cơ sở, rồi tăng c nếu cần cho bước quy nạp.

### Bài 15: Phạm vi kết luận

Một chứng minh chỉ xét n là lũy thừa của 2. Có thể tự động kết luận cùng cận cho mọi số nguyên dương không?

**Đáp án tham khảo:** Không. Cần xử lý truy hồi làm tròn hoặc so sánh kích thước bất kỳ với các lũy thừa của 2 lân cận.

## 20. Ghi nhớ

Một chứng minh truy hồi tiệm cận cần ba thành phần được phối hợp: dự đoán hàm tăng trưởng đúng, chọn hằng số cố định và chọn ngưỡng cơ sở phù hợp. Cận Big-O yêu cầu \(T(n)\leq c g(n)\) từ một ngưỡng trở đi; cận Big-Omega yêu cầu \(T(n)\geq d g(n)\) với d>0; Theta cần cả hai.

Quy nạp mạnh phù hợp khi một bước truy hồi gọi nhiều bài toán con có kích thước khác nhau. Giả thuyết phải bao phủ mọi kích thước nhỏ hơn n, và mọi trường hợp cơ sở phải được kiểm tra với cùng các hằng số.

Nếu phép thế tạo ra một phần dư không đủ, hãy xác định nguyên nhân. Dự đoán quá nhỏ cần được thay bằng hàm tăng trưởng phù hợp, như chuyển từ n sang \(n\log n\) trong truy hồi chia đôi. Nếu bậc tăng trưởng đúng nhưng thiếu độ dư, có thể tăng cường giả thuyết bằng số hạng phụ, như \(cn-d\) cho truy hồi chia hai nửa và cộng 1.

Cuối cùng, hãy chọn c và d từ cả điều kiện cơ sở lẫn bước quy nạp; chọn n0 để công thức, logarit, phép làm tròn và các bất đẳng thức phụ đều hợp lệ. Một lời giải chỉ hoàn tất khi hằng số không phụ thuộc n, mọi lời gọi đệ quy được bao phủ và kết luận O, Omega hoặc Theta khớp chính xác với những gì đã chứng minh.
