# Cận dưới

## Cây quyết định và số khả năng phải phân biệt

Một thuật toán phải thu thập đủ thông tin để chọn đúng kết quả. Nếu có nhiều đầu vào khác nhau đòi hỏi các đầu ra khác nhau, thuật toán cần thực hiện các phép kiểm tra để phân biệt chúng. **Cây quyết định** mô hình hóa quá trình này: mỗi nút trong biểu diễn một phép kiểm tra, mỗi nhánh biểu diễn một kết quả có thể, và mỗi lá biểu diễn kết luận mà thuật toán đưa ra.

Từ số lượng lá cần có, ta suy ra cận dưới cho số phép kiểm tra trong trường hợp xấu nhất. Nếu mỗi phép kiểm tra có nhiều nhất b kết quả và thuật toán phải phân biệt k trường hợp, thì độ sâu lớn nhất h của cây phải thỏa:

\[
b^h\ge k
\quad\Longrightarrow\quad
\boxed{h\ge\lceil\log_b k\rceil}
\]

Đây là nguyên lý đếm thông tin: một phép kiểm tra chỉ cung cấp một lượng thông tin hữu hạn. Cây quyết định không thể có đủ lá để phân biệt mọi trường hợp nếu độ sâu quá nhỏ.

Bài học thuộc chương **Cận dưới** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời nghiên cứu cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Cây quyết định giúp chứng minh một số giới hạn thời gian không chỉ đến từ cách cài đặt mà còn đến từ lượng thông tin tối thiểu mà bài toán buộc thuật toán phải thu thập.

Sau bài học, người học có thể:

- Mô hình hóa thuật toán xác định bằng cây quyết định.
- Phân biệt nút kiểm tra, nhánh kết quả, lá và độ sâu của cây.
- Xác định số trường hợp đầu vào thực sự cần phân biệt.
- Chứng minh cận dưới \(\lceil\log_b k\rceil\) từ số lá.
- Áp dụng cây quyết định cho tìm kiếm và sắp xếp dựa trên so sánh.
- Suy ra cận dưới \(\Omega(n\log n)\) cho sắp xếp so sánh.
- Phân biệt cận trường hợp xấu nhất với cận trung bình.
- Dùng entropy và bất đẳng thức Kraft để chặn số phép kiểm tra kỳ vọng.
- Nhận biết khi lập luận đếm lá còn yếu và cần thêm cấu trúc của phép kiểm tra.
- Hiểu giới hạn của cận dưới trong mô hình so sánh và khi thuật toán dùng phép toán khác.
- Trình bày rõ tập đầu vào, mô hình phép kiểm tra và kết luận được chứng minh.

## 1. Vì sao cần cận dưới?

Phân tích độ phức tạp thường tìm một cận trên: thuật toán cần không quá bao nhiêu phép toán hoặc bao nhiêu bộ nhớ. Cận dưới trả lời câu hỏi khác: mọi thuật toán thuộc một mô hình tính toán nhất định đều phải tốn ít nhất bao nhiêu tài nguyên cho bài toán đó?

Một cận dưới có ý nghĩa khi nó áp dụng cho mọi thuật toán trong mô hình, không chỉ cho một cách cài đặt cụ thể.

Ví dụ:

- Nếu một thuật toán phải phân biệt k kết quả và mỗi phép kiểm tra có tối đa hai kết quả, cần ít nhất \(\lceil\log_2 k\rceil\) phép kiểm tra trong trường hợp xấu nhất.
- Nếu phải sắp xếp n khóa phân biệt bằng so sánh từng cặp khóa, cần \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất.
- Nếu phải tìm một khóa trong mảng đã sắp xếp và biết khóa không trùng phần tử nào, cần ít nhất \(\lceil\log_2(n+1)\rceil\) phép so sánh trong trường hợp xấu nhất.

Cận dưới giúp đánh giá liệu một thuật toán đã gần tối ưu hay còn khoảng trống để cải thiện.

### 1.1. Cận dưới phụ thuộc mô hình

Không có một cận dưới độc lập với mô hình tính toán. Cận \(\Omega(n\log n)\) cho sắp xếp áp dụng cho mô hình sắp xếp bằng so sánh. Nếu khóa là số nguyên thuộc miền nhỏ và thuật toán được phép dùng phép truy cập mảng theo giá trị khóa, counting sort có thể chạy trong O(n+U), với U là kích thước miền giá trị.

Do đó, khi phát biểu cận dưới, phải nêu:

- Tập đầu vào được xét.
- Kết quả nào cần được trả về.
- Phép toán hoặc phép kiểm tra mà thuật toán được phép dùng.
- Đại lượng chi phí đang đo.
- Cận áp dụng cho trường hợp xấu nhất, trung bình hay một phân bố cụ thể.

### 1.2. Cận dưới không phải thời gian chạy chính xác

Nếu chứng minh \(T(n)=\Omega(n\log n)\), điều đó nói mọi thuật toán trong mô hình cần ít nhất một lượng công việc tăng theo n log n, tới hằng số nhân và từ một kích thước đầu vào đủ lớn.

Nó không khẳng định thuật toán cần đúng n log n phép toán. Thuật toán có thể cần \(2n\log n\), \(10n\log n\) hoặc một biểu thức lớn hơn mà vẫn phù hợp với cận dưới.

## 2. Mô hình cây quyết định

Cây quyết định là một cây có hướng dùng để mô tả chuỗi phép kiểm tra mà thuật toán thực hiện.

- **Nút trong:** một phép kiểm tra hoặc câu hỏi về đầu vào.
- **Nhánh:** một kết quả có thể của phép kiểm tra.
- **Lá:** kết luận hoặc đầu ra mà thuật toán trả về.
- **Độ sâu của lá:** số phép kiểm tra trên đường đi từ gốc đến lá đó.
- **Chiều cao cây:** độ sâu lớn nhất của mọi lá, tương ứng số phép kiểm tra tối đa trong trường hợp xấu nhất.

Với một thuật toán xác định, đường đi được quyết định bởi đầu vào. Hai đầu vào tạo cùng chuỗi kết quả kiểm tra sẽ đi đến cùng một lá.

### 2.1. Ví dụ cây nhị phân đơn giản

Giả sử thuật toán cần xác định một bit x là 0 hay 1. Nó hỏi:

    x == 0?

Nếu kết quả là đúng, thuật toán trả 0; nếu sai, thuật toán trả 1.

Cây quyết định:

    hỏi: x == 0?
       /       \
     đúng      sai
      |          |
    trả 0      trả 1

Có hai lá, mỗi lá tương ứng một kết quả cần phân biệt. Một phép kiểm tra nhị phân đủ để phân biệt hai trường hợp.

### 2.2. Phép kiểm tra có nhiều kết quả

Một phép so sánh tổng quát giữa hai giá trị có thể trả về:

- Nhỏ hơn.
- Bằng.
- Lớn hơn.

Đây là phép kiểm tra có tối đa ba nhánh. Nếu bài toán chỉ xét các khóa phân biệt, kết quả bằng không thể xảy ra, nên phép so sánh giữa hai khóa có hai kết quả khả dĩ.

Không nên tự động chọn b = 2 hoặc b = 3 mà không xem xét phép kiểm tra và tập đầu vào cụ thể.

### 2.3. Thuật toán có thể dừng sớm

Không phải mọi đường đi đều có cùng độ dài. Một số đầu vào có thể được xác định sau ít phép kiểm tra, trong khi đầu vào khác cần nhiều hơn.

Cây quyết định biểu diễn được điều đó bằng các lá ở độ sâu khác nhau. Chiều cao cây đo số phép kiểm tra lớn nhất; độ sâu kỳ vọng của lá đo chi phí trung bình theo phân bố đầu vào.

## 3. Các đầu vào nào phải dẫn đến những lá khác nhau?

Muốn đếm số lá cần thiết, trước hết phải xác định những đầu vào nào đòi hỏi kết luận khác nhau.

Gọi X là tập đầu vào hợp lệ. Hai đầu vào x và y cần được phân biệt nếu đáp án đúng của bài toán trên x khác đáp án đúng trên y.

Nếu hai đầu vào luôn có cùng đáp án và thuật toán không cần cung cấp thêm thông tin để phân biệt chúng, có thể xem chúng thuộc cùng một lớp tương đương đối với bài toán.

Cây quyết định phải có đủ lá để phân biệt các lớp đầu vào có kết quả khác nhau.

### 3.1. Lá phải xác định một đáp án đúng

Giả sử hai đầu vào x và y đi đến cùng một lá. Vì thuật toán xác định và lá chứa một kết luận cố định, thuật toán sẽ trả cùng đáp án cho cả hai đầu vào.

Nếu đáp án đúng trên x và y khác nhau, ít nhất một trong hai lần chạy sẽ sai. Vì vậy, hai đầu vào như vậy không thể đi đến cùng một lá trong cây của thuật toán đúng.

### 3.2. Số lớp cần phân biệt

Gọi k là số lớp đầu vào mà mỗi lớp yêu cầu một kết quả khác nhau. Khi đó cây phải có ít nhất k lá.

Ví dụ:

- Phân loại một bit có hai kết quả cần phân biệt, nên k = 2.
- Tìm vị trí của một phần tử trong n vị trí, nếu phần tử chắc chắn tồn tại và mọi vị trí đều có thể là đáp án, thì k = n.
- Tìm vị trí chèn của một khóa không xuất hiện trong mảng đã sắp xếp n phần tử, có n+1 khoảng chèn, nên k = n+1.
- Sắp xếp n bản ghi có khóa phân biệt cần phân biệt n! thứ tự đầu vào.

Không được lấy số lượng cách mã hóa đầu vào làm k một cách máy móc. Phải đếm những khả năng thực sự đòi hỏi đầu ra khác nhau.

## 4. Đếm số lá và cận độ sâu trường hợp xấu nhất

Giả sử mỗi nút trong có nhiều nhất b nhánh, với b ≥ 2. Một cây có chiều cao h có nhiều nhất:

\[
1+b+b^2+\cdots+b^h
\]

nút nếu tính cả các mức. Tuy nhiên, số lá ở độ sâu không quá h có thể chặn đơn giản hơn bởi \(b^h\): nếu mở rộng mọi đường đi ngắn hơn bằng các nhánh giả đến độ sâu h, số vị trí lá tối đa là \(b^h\).

Nếu cây cần ít nhất k lá:

\[
k\le b^h
\]

Lấy log cơ số b:

\[
\log_b k\le h
\]

Vì h là số nguyên:

\[
\boxed{h\ge\lceil\log_b k\rceil}
\]

Đây là cận dưới theo số khả năng cần phân biệt.

### 4.1. Ví dụ

Một thuật toán cần xác định một trong 1.000 kết quả và mỗi phép kiểm tra có tối đa hai kết quả. Khi đó:

\[
h\ge\lceil\log_2 1000\rceil=10
\]

Ít nhất một đầu vào cần 10 phép kiểm tra hoặc nhiều hơn.

Nếu mỗi phép kiểm tra có tối đa b = 4 kết quả:

\[
h\ge\lceil\log_4 1000\rceil=5
\]

Cận này chỉ dựa trên số nhánh tối đa. Nó chưa tính đến việc một số phép kiểm tra có thể không phân chia các trường hợp một cách cân bằng.

### 4.2. Cây không cân bằng

Một cây có thể có nhiều lá ở độ sâu nhỏ và một số lá rất sâu. Điều đó không vi phạm cận: chiều cao vẫn phải đủ lớn để chứa mọi lá cần thiết.

Ví dụ, cây nhị phân có một nhánh kết thúc ngay tại gốc có thể dành nhánh còn lại cho nhiều kết quả khác. Nếu cần phân biệt nhiều trường hợp ở nhánh còn lại, đường đi dài nhất phải tăng tương ứng.

### 4.3. Khi nào đạt cận?

Nếu k là lũy thừa của b và có thể chia các trường hợp cân bằng ở mọi nút, cây đầy đủ có thể đạt chiều cao \(\log_b k\).

Với k không phải lũy thừa của b, cây gần cân bằng có thể đạt chiều cao \(\lceil\log_b k\rceil\) nếu phép kiểm tra cho phép chia các lớp theo cách phù hợp.

Cận đếm lá là cận cần thiết. Nó không đảm bảo rằng bài toán cụ thể có một thuật toán đạt cận đó, vì các câu hỏi hợp lệ có thể bị giới hạn.

## 5. Cây quyết định nhị phân và lượng thông tin

Một phép kiểm tra nhị phân có tối đa hai kết quả. Nó có thể cung cấp nhiều nhất một bit thông tin trong trường hợp lý tưởng, khi hai nhánh cân bằng.

Để phân biệt k trường hợp đồng khả năng, cần ít nhất:

\[
\log_2 k
\]

bit thông tin. Vì mỗi phép kiểm tra nhị phân cung cấp không quá một bit, cần ít nhất \(\log_2 k\) phép kiểm tra trong trường hợp xấu nhất.

Đây là cách diễn giải thông tin của cận đếm lá.

### 5.1. Ví dụ đoán một giá trị

Giả sử một giá trị bí mật có thể là một trong 16 khả năng đồng xác suất. Một câu hỏi có dạng đúng/sai có thể chia tập ứng viên thành hai nhóm.

Nếu mỗi câu hỏi chia cân bằng, sau một câu hỏi còn tối đa 8 khả năng; sau hai câu còn tối đa 4; sau bốn câu còn một khả năng.

Do đó cần ít nhất:

\[
\log_2 16=4
\]

câu hỏi nhị phân trong trường hợp xấu nhất.

Nếu câu hỏi luôn tạo một nhánh chứa 15 khả năng và một nhánh chứa 1 khả năng, ta có thể cần nhiều câu hỏi hơn. Số nhánh tối đa không tự bảo đảm câu hỏi thực tế có thể chia cân bằng.

### 5.2. Phép kiểm tra nhiều nhánh

Nếu một phép kiểm tra có tối đa b kết quả, lượng thông tin tối đa trong trường hợp cân bằng là \(\log_2 b\) bit. Vì vậy, cận số phép kiểm tra có thể viết:

\[
h\ge\frac{\log_2 k}{\log_2 b}=\log_b k
\]

Cách nhìn này hữu ích khi so sánh các mô hình phép kiểm tra có số kết quả khác nhau.

## 6. Ứng dụng: tìm kiếm trong mảng đã sắp xếp

Cho mảng:

\[
A[0],A[1],\ldots,A[n-1]
\]

đã được sắp xếp tăng nghiêm ngặt. Xét truy vấn một khóa x được đảm bảo không bằng bất kỳ phần tử nào trong mảng.

Khóa x có thể nằm trong một trong n+1 khoảng:

\[
(-\infty,A[0]),\ (A[0],A[1]),\ldots,
(A[n-2],A[n-1]),\ (A[n-1],+\infty)
\]

Mỗi khoảng tương ứng một vị trí chèn khác nhau. Thuật toán cần xác định chính xác khoảng chứa x.

### 6.1. Cận dưới

Một phép so sánh giữa x và một phần tử A[i] có hai kết quả khả dĩ vì x không bằng A[i]:

- x nhỏ hơn A[i].
- x lớn hơn A[i].

Cây quyết định có tối đa hai nhánh tại mỗi nút và cần ít nhất n+1 lá. Do đó:

\[
h\ge\lceil\log_2(n+1)\rceil
\]

Vậy mọi thuật toán so sánh xác định tìm vị trí chèn trong trường hợp xấu nhất cần ít nhất \(\lceil\log_2(n+1)\rceil\) phép so sánh.

### 6.2. Binary search đạt bậc tối ưu

Binary search liên tục chọn phần tử ở giữa khoảng ứng viên. Mỗi phép so sánh loại bỏ khoảng một nửa các vị trí còn lại.

Số phép so sánh trong trường hợp xấu nhất là O(log n), và cận dưới là \(\Omega(\log n)\). Vì vậy binary search là tối ưu theo bậc trong mô hình so sánh.

### 6.3. Nếu khóa có thể xuất hiện trong mảng

Nếu x có thể bằng một phần tử, một phép so sánh ba chiều có thể trả về nhỏ hơn, bằng hoặc lớn hơn. Nhánh bằng có thể kết thúc ngay.

Cận đếm lá chung với ba nhánh cho một cận thô hơn. Để có cận sát cho từng biến thể tìm kiếm, cần mô hình hóa đúng các kết quả cần trả về và cấu trúc các nhánh nhỏ hơn/lớn hơn. Bài học dùng trường hợp khóa không xuất hiện để có mô hình nhị phân rõ ràng.

## 7. Ứng dụng quan trọng: cận dưới sắp xếp so sánh

Xét bài toán sắp xếp n bản ghi có các khóa phân biệt. Thuật toán chỉ được phép thu thập thông tin về thứ tự bằng cách so sánh hai khóa.

Mỗi phép so sánh giữa hai khóa phân biệt có hai kết quả:

- Khóa thứ nhất nhỏ hơn khóa thứ hai.
- Khóa thứ nhất lớn hơn khóa thứ hai.

Vì vậy, thuật toán được mô hình hóa bằng cây quyết định nhị phân.

### 7.1. Có bao nhiêu thứ tự đầu vào?

Với n khóa phân biệt, có:

\[
n!
\]

hoán vị đầu vào có thể xảy ra.

Mỗi hoán vị tạo ra một thứ tự tương đối khác nhau. Để sắp xếp đúng, thuật toán phải xác định hoán vị nào đang có mặt, vì mỗi hoán vị yêu cầu một thứ tự chỉ số đầu ra khác nhau.

Do đó cây quyết định phải có ít nhất n! lá.

### 7.2. Cận số phép so sánh

Gọi h là số phép so sánh tối đa trong trường hợp xấu nhất. Cây nhị phân chiều cao h có nhiều nhất \(2^h\) lá. Vì cần ít nhất n! lá:

\[
2^h\ge n!
\]

Lấy log cơ số 2:

\[
\boxed{h\ge\lceil\log_2(n!)\rceil}
\]

Đây là cận dưới cho số phép so sánh trong trường hợp xấu nhất của mọi thuật toán sắp xếp dựa trên so sánh.

### 7.3. Dùng công thức Stirling

Công thức Stirling cho biết:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n
\]

Lấy log cơ số 2:

\[
\log_2(n!)
=n\log_2 n-(\log_2 e)n
+\frac12\log_2(2\pi n)+o(1)
\]

Số hạng chi phối là \(n\log_2 n\). Vì vậy:

\[
\boxed{\log_2(n!)=\Theta(n\log n)}
\]

Suy ra:

\[
\boxed{\text{Số phép so sánh trong trường hợp xấu nhất}
=\Omega(n\log n)}
\]

### 7.4. Kết hợp cận dưới và thuật toán cụ thể

Merge sort và heapsort dùng O(n log n) phép so sánh trong trường hợp xấu nhất. Cận dưới cho biết mọi thuật toán so sánh đều cần \(\Omega(n\log n)\) phép so sánh.

Vì vậy, các thuật toán này đạt tối ưu tiệm cận trong mô hình so sánh:

\[
\Theta(n\log n)
\]

Kết luận này mạnh hơn việc chỉ quan sát một thuật toán chạy nhanh; nó chứng minh không thể có thuật toán so sánh tổng quát với số phép so sánh trường hợp xấu nhất là o(n log n).

### 7.5. Vì sao khóa phân biệt quan trọng?

Nếu các khóa trùng nhau, số hoán vị đầu vào có thể không tạo ra số thứ tự đầu ra khác nhau tương ứng. Chứng minh dùng tập con đầu vào có n khóa phân biệt. Nếu bài toán cho phép mọi đầu vào, tập con này vẫn nằm trong miền hợp lệ, nên cận trường hợp xấu nhất vẫn áp dụng.

## 8. Cận dưới cho trường hợp trung bình

Cây quyết định cũng giúp phân tích số phép kiểm tra trung bình, nhưng cần biết phân bố đầu vào.

Gọi các lá là \(L_1,\ldots,L_k\). Đặt:

- \(p_i\): xác suất đầu vào đi đến lá \(L_i\).
- \(d_i\): độ sâu của lá \(L_i\).

Số phép kiểm tra kỳ vọng là:

\[
E[D]=\sum_{i=1}^{k}p_id_i
\]

Một cây quyết định nhị phân có các đường đi đến lá tạo thành một bộ mã tiền tố: không đường đi nào là tiền tố của đường đi khác, vì một lá không thể là tổ tiên của lá khác.

### 8.1. Bất đẳng thức Kraft

Với độ sâu các lá \(d_i\) của cây nhị phân:

\[
\boxed{\sum_{i=1}^{k}2^{-d_i}\le1}
\]

Đây là bất đẳng thức Kraft cho mã tiền tố nhị phân.

Nó giới hạn số lá có thể đặt ở các độ sâu khác nhau. Đặt tất cả lá ở độ sâu nhỏ sẽ tiêu thụ nhiều “không gian mã”; muốn có nhiều lá, một số đường đi phải dài hơn.

### 8.2. Cận entropy

Entropy của phân bố lá là:

\[
H(P)=\sum_{i=1}^{k}p_i\log_2\frac1{p_i}
\]

Với mọi cây quyết định nhị phân:

\[
\boxed{E[D]\ge H(P)}
\]

Có thể thấy cận này từ bất đẳng thức Kraft. Đặt:

\[
K=\sum_i2^{-d_i}\le1,
\qquad
q_i=\frac{2^{-d_i}}{K}
\]

Các q_i tạo thành một phân bố xác suất. Dùng tính không âm của độ phân kỳ Kullback–Leibler:

\[
\sum_i p_i\log_2\frac{p_i}{q_i}\ge0
\]

ta có:

\[
\begin{aligned}
E[D]
&=\sum_i p_id_i\\
&=-\sum_i p_i\log_2(2^{-d_i})\\
&=-\log_2K+\sum_i p_i\log_2\frac1{q_i}\\
&\ge H(P)
\end{aligned}
\]

vì \(-\log_2K\ge0\) và entropy không lớn hơn cross-entropy. Như vậy, độ sâu kỳ vọng của cây không thể nhỏ hơn entropy của phân bố kết quả.

Có thể hiểu rằng để phân biệt các kết quả có xác suất p_i, thuật toán cần trung bình ít nhất lượng thông tin H(P) bit. Mỗi phép kiểm tra nhị phân cung cấp không quá một bit.

### 8.3. Trường hợp đồng xác suất

Nếu k kết quả có xác suất bằng nhau, \(p_i=1/k\), thì:

\[
H(P)=\sum_{i=1}^{k}\frac1k\log_2 k
=\log_2 k
\]

Do đó:

\[
E[D]\ge\log_2 k
\]

Với sắp xếp n khóa phân biệt và hoán vị đầu vào đồng đều:

\[
E[D]\ge\log_2(n!)=\Omega(n\log n)
\]

Đây là cận dưới số phép so sánh trung bình dưới phân bố hoán vị đồng đều.

### 8.4. Phân bố không đều

Nếu một kết quả có xác suất rất lớn và các kết quả khác rất nhỏ, thuật toán có thể đặt lá tương ứng với kết quả phổ biến ở độ sâu nhỏ. Chi phí trung bình có thể thấp hơn cận log k dựa trên số lượng kết quả.

Khi đó entropy H(P) phản ánh lượng thông tin trung bình cần phân biệt. Số lượng kết quả k một mình không đủ để xác định cận trung bình.

### 8.5. Phân biệt trung bình theo phân bố và trường hợp xấu nhất

- Cận trường hợp xấu nhất phụ thuộc số lá và chiều cao cây.
- Cận trung bình phụ thuộc xác suất đi đến từng lá.
- Một thuật toán có thể rất nhanh trên các đầu vào phổ biến nhưng chậm trên đầu vào hiếm.
- Một cận trung bình tốt theo một phân bố không tự động là cận tốt cho mọi phân bố.

## 9. Cây b-ary và entropy theo số nhánh

Nếu mỗi nút có tối đa b nhánh, các đường đi tạo thành mã tiền tố b-ary. Bất đẳng thức Kraft tổng quát:

\[
\sum_i b^{-d_i}\le1
\]

Định nghĩa entropy cơ số b:

\[
H_b(P)=\sum_i p_i\log_b\frac1{p_i}
\]

Khi đó số phép kiểm tra kỳ vọng thỏa:

\[
E[D]\ge H_b(P)
\]

Với k kết quả đồng xác suất:

\[
E[D]\ge\log_b k
\]

Trong trường hợp xấu nhất, ta cũng có:

\[
h\ge\lceil\log_b k\rceil
\]

### 9.1. Ví dụ phép kiểm tra ba kết quả

Một phép so sánh tổng quát có ba kết quả. Nếu thuật toán phải phân biệt 81 trường hợp và mỗi phép kiểm tra có tối đa ba nhánh:

\[
h\ge\log_3 81=4
\]

Ít nhất một đầu vào cần bốn phép so sánh hoặc nhiều hơn.

### 9.2. Số nhánh tối đa không phải số nhánh luôn đạt được

Một phép kiểm tra có thể có ba kết quả về mặt cú pháp, nhưng trên một tập đầu vào cụ thể chỉ một hoặc hai kết quả có thể xảy ra. Khi đó số nhánh thực tế thấp hơn.

Cận nên dùng số kết quả khả dĩ tối đa trên miền đầu vào đang xét. Nếu một nhánh không thể xảy ra, không được tính nó như một khả năng thực.

## 10. Đếm lá và cấu trúc phép kiểm tra

Cận \(\log_b k\) là một cận thông tin tổng quát. Nó có thể chưa đủ mạnh nếu các phép kiểm tra được phép quá hạn chế.

Một cây có thể có đủ số lá về mặt toán học, nhưng không tồn tại chuỗi câu hỏi hợp lệ để phân chia các đầu vào theo cách cần thiết.

### 10.1. Ví dụ tìm kiếm trong mảng chưa sắp xếp

Giả sử có n phần tử chưa sắp xếp và cần xác định một khóa x có xuất hiện hay không. Mỗi phép kiểm tra chỉ được hỏi “A[i] có bằng x không?”.

Có n+1 kết quả cần phân biệt: x nằm ở một trong n vị trí, hoặc không xuất hiện. Đếm lá cho cận \(\Omega(\log n)\), nhưng cận này chưa thể hiện độ khó thực tế.

Trong trường hợp x không xuất hiện, đối thủ có thể trả lời “không bằng” cho từng vị trí đã kiểm tra. Nếu thuật toán dừng trước khi kiểm tra một phần tử, đầu vào có x tại phần tử chưa kiểm tra vẫn chưa bị loại trừ. Vì vậy, trong trường hợp x vắng mặt, cần kiểm tra cả n phần tử.

Cận trường hợp xấu nhất là n phép so sánh, đạt bởi tìm kiếm tuyến tính.

### 10.2. Bài toán tìm giá trị lớn nhất

Có n phần tử phân biệt và cần xác định phần tử lớn nhất. Số đáp án có thể là n, nên đếm lá cho cận:

\[
\Omega(\log n)
\]

Nhưng cận mạnh hơn là n-1 phép so sánh.

Mỗi phép so sánh giữa hai phần tử có thể chứng minh rằng ít nhất một trong hai không phải cực đại. Để xác định một phần tử là cực đại, tất cả n-1 phần tử còn lại phải bị loại khỏi khả năng cực đại. Một phép so sánh loại được nhiều nhất một ứng viên cực đại, nên cần ít nhất n-1 phép so sánh.

### 10.3. Bài học từ các ví dụ

Số lá cho biết lượng thông tin tối thiểu cần thu thập, nhưng cấu trúc của các câu hỏi quyết định liệu có thể đạt cận đó hay không.

Khi cận đếm lá quá yếu, có thể dùng:

- Lập luận đối thủ (adversary argument).
- Bất biến về số ứng viên chưa bị loại.
- Đếm số phép so sánh bắt buộc.
- Phân tích cấu trúc các nhánh hợp lệ.
- Cận entropy hoặc cận tổ hợp mạnh hơn.

## 11. Lập luận đối thủ trong cây quyết định

Lập luận đối thủ mô tả cách chọn câu trả lời cho các phép kiểm tra sao cho thuật toán phải tiếp tục làm việc, trong khi vẫn duy trì ít nhất một đầu vào hợp lệ phù hợp với các câu trả lời đã nhận.

Đối thủ không nhất thiết là một chương trình thật. Đây là cách chứng minh rằng thuật toán không thể dừng sớm mà vẫn đúng.

### 11.1. Duy trì tập ứng viên

Một chiến lược đối thủ thường gồm:

1. Bắt đầu với toàn bộ tập đầu vào hợp lệ.
2. Khi thuật toán đặt câu hỏi, chọn một kết quả trả lời.
3. Loại bỏ các đầu vào không phù hợp với câu trả lời.
4. Chọn câu trả lời sao cho còn đủ nhiều đầu vào có thể xảy ra.
5. Tiếp tục cho đến khi thuật toán buộc phải phân biệt được đáp án.

Nếu sau một số ít phép kiểm tra vẫn còn hai đầu vào đòi hỏi kết quả khác nhau nhưng tạo cùng lịch sử trả lời, thuật toán chưa thể dừng đúng.

### 11.2. Đối thủ cho tìm kiếm tuyến tính

Khi tìm x trong mảng chưa sắp xếp, đối thủ trả lời “không bằng” cho mỗi vị trí được kiểm tra. Sau n-1 lần trả lời như vậy, vẫn còn khả năng phần tử cuối cùng chưa kiểm tra bằng x.

Thuật toán chưa thể kết luận x không tồn tại. Nó phải kiểm tra phần tử cuối cùng hoặc có thông tin khác loại trừ khả năng đó.

### 11.3. Đối thủ và tính nhất quán

Các câu trả lời của đối thủ phải nhất quán với ít nhất một đầu vào hợp lệ. Không thể chọn câu trả lời mâu thuẫn khiến không còn đầu vào nào phù hợp rồi dùng trạng thái đó để chứng minh.

Một chứng minh đối thủ tốt nêu rõ tập ứng viên còn lại và chứng minh nó không rỗng sau mỗi câu trả lời.

## 12. Cận dưới cho sắp xếp: diễn giải qua thông tin

Sắp xếp n khóa phân biệt phải xác định một trong n! thứ tự tương đối. Lượng thông tin cần thiết là:

\[
\log_2(n!)
\]

Theo công thức Stirling, lượng thông tin tăng theo n log n.

Một phép so sánh nhị phân cung cấp không quá một bit. Do đó, cần ít nhất n log n phép so sánh theo bậc tiệm cận.

### 12.1. Ví dụ n = 4

Có:

\[
4!=24
\]

thứ tự đầu vào cần phân biệt. Cây nhị phân có chiều cao h cần:

\[
2^h\ge24
\]

Suy ra:

\[
h\ge\lceil\log_2 24\rceil=5
\]

Mọi thuật toán sắp xếp so sánh với bốn khóa phân biệt cần ít nhất năm phép so sánh trong trường hợp xấu nhất.

### 12.2. Tại sao một lá không thể đại diện nhiều hoán vị?

Nếu hai hoán vị khác nhau đi đến cùng lá, thuật toán có cùng kết quả so sánh trên cả hai đầu vào. Nó phải đưa ra cùng thứ tự đầu ra.

Nhưng hai hoán vị khác nhau có thứ tự các bản ghi khác nhau. Cùng một đầu ra không thể đúng cho cả hai. Do đó mỗi hoán vị cần một lá riêng.

### 12.3. Cận dưới không cấm mọi thuật toán sắp xếp nhanh hơn

Cận \(\Omega(n\log n)\) áp dụng cho thuật toán chỉ dùng so sánh để thu thập thông tin về thứ tự. Counting sort, radix sort hoặc bucket sort dùng thêm giả định về miền khóa, biểu diễn số hoặc phân bố dữ liệu. Chúng nằm ngoài mô hình so sánh cơ bản hoặc cần tính thêm tham số khác.

## 13. Cận trung bình bằng entropy: ví dụ sắp xếp

Giả sử mọi hoán vị của n khóa phân biệt có xác suất bằng nhau. Mỗi hoán vị cần một lá riêng trong cây quyết định nhị phân.

Xác suất mỗi lá:

\[
p_i=\frac1{n!}
\]

Entropy:

\[
\begin{aligned}
H(P)
&=\sum_{i=1}^{n!}\frac1{n!}
\log_2(n!)\\
&=\log_2(n!)
\end{aligned}
\]

Vì số phép so sánh kỳ vọng không nhỏ hơn entropy:

\[
E[D]\ge\log_2(n!)=\Omega(n\log n)
\]

Vậy ngay cả số phép so sánh trung bình dưới phân bố hoán vị đồng đều cũng có cận dưới bậc n log n.

### 13.1. Phân bố đầu vào khác

Nếu một số thứ tự xuất hiện thường xuyên hơn, thuật toán có thể thiết kế đường đi ngắn cho các trường hợp đó. Cận trung bình khi ấy phụ thuộc entropy của phân bố, không chỉ số hoán vị.

### 13.2. Trường hợp tốt nhất

Một thuật toán có thể dừng nhanh trên một số đầu vào đặc biệt. Ví dụ, một thuật toán sắp xếp có thể phát hiện mảng đã có thứ tự sau ít thao tác phụ trợ. Điều này không mâu thuẫn với cận trường hợp xấu nhất hoặc cận trung bình theo phân bố đồng đều.

Cần phân biệt:

- Best case: chi phí nhỏ nhất trên một đầu vào.
- Worst case: chi phí lớn nhất trên các đầu vào cùng kích thước.
- Average case: kỳ vọng theo phân bố đầu vào cụ thể.

## 14. Cây quyết định cho thuật toán xác định và ngẫu nhiên

Cây quyết định cơ bản mô tả thuật toán xác định: với cùng đầu vào, chuỗi kết quả kiểm tra và đường đi luôn giống nhau.

Thuật toán ngẫu nhiên còn có các lựa chọn nội bộ. Có thể cố định toàn bộ lựa chọn ngẫu nhiên để thu được một thuật toán xác định tương ứng, nhưng cận dưới cần được phát biểu theo đúng mô hình và cách lượng hóa.

### 14.1. Cận cho mọi cây xác định

Nếu với mỗi cách cố định ngẫu nhiên, thuật toán phải đúng trên mọi đầu vào và cây quyết định tương ứng có ít nhất k lá, cận đếm lá áp dụng cho cây đó.

Tuy nhiên, với thuật toán Monte Carlo cho phép sai với xác suất nhỏ, một cây cố định có thể không đúng trên mọi đầu vào. Không thể dùng nguyên xi chứng minh cây đúng tuyệt đối mà bỏ qua xác suất lỗi.

### 14.2. Cận cho thuật toán ngẫu nhiên

Để chứng minh cận dưới cho thuật toán ngẫu nhiên, thường cần thêm lập luận phân bố đầu vào hoặc đối thủ. Một công cụ phổ biến là nguyên lý Yao: chọn một phân bố đầu vào thích hợp, rồi chứng minh mọi thuật toán xác định có chi phí kỳ vọng lớn dưới phân bố đó. Kết quả có thể suy ra cận cho thuật toán ngẫu nhiên trong mô hình tương ứng.

Không cần áp dụng Yao cho mọi bài toán; điểm quan trọng là phân biệt cận cho thuật toán xác định với cận cho chiến lược ngẫu nhiên.

### 14.3. Cận trên và cận dưới phải dùng cùng mô hình

Nếu cận dưới được chứng minh cho mô hình so sánh nhưng cận trên dùng counting sort với miền khóa giới hạn, hai kết quả không mâu thuẫn: chúng nói về hai mô hình khác nhau.

## 15. Từ số phép kiểm tra đến thời gian chạy

Cây quyết định trực tiếp đếm số phép kiểm tra. Để suy ra cận thời gian, cần liên hệ chi phí phép kiểm tra với mô hình máy.

Nếu mỗi phép kiểm tra có chi phí O(1) và mọi thuật toán phải thực hiện ít nhất h phép kiểm tra trong trường hợp xấu nhất, thì thời gian cũng có cận dưới \(\Omega(h)\).

Nếu một phép kiểm tra có chi phí phụ thuộc n, cần tính chi phí đó riêng. Cây quyết định không tự động đếm:

- Chi phí truy cập bộ nhớ.
- Chi phí di chuyển dữ liệu.
- Chi phí I/O.
- Chi phí tính toán bên trong phép kiểm tra.
- Chi phí khởi tạo cấu trúc dữ liệu.

### 15.1. Sắp xếp so sánh

Trong mô hình RAM thông thường, một phép so sánh khóa có chi phí O(1). Cận \(\Omega(n\log n)\) phép so sánh vì vậy cho cận thời gian \(\Omega(n\log n)\) trong mô hình đó.

Nếu khóa là chuỗi dài hoặc số nguyên nhiều từ, một phép so sánh có thể không còn O(1). Khi đó số phép so sánh vẫn có cận dưới, nhưng thời gian bit hoặc thời gian thực thi cần phân tích thêm.

### 15.2. Bộ nhớ

Số lá không trực tiếp cho cận bộ nhớ của thuật toán. Cây quyết định mô tả lượng thông tin thu thập và số phép kiểm tra. Muốn chứng minh cận bộ nhớ, cần lập luận riêng về lượng trạng thái phải lưu hoặc lượng thông tin cần giữ.

### 15.3. Thuật toán song song

Một cây quyết định tuần tự đo số phép kiểm tra trên một đường đi. Với thuật toán song song, nhiều phép kiểm tra có thể diễn ra đồng thời. Cần phân biệt:

- Work: tổng số phép toán.
- Depth/span: độ dài đường găng hoặc số vòng phụ thuộc tuần tự.
- Processor count: số bộ xử lý.

Cận số phép kiểm tra có thể chặn work, nhưng không tự động cho cùng cận đối với span nếu nhiều kiểm tra có thể song song hóa.

## 16. Mẫu chứng minh cận dưới bằng cây quyết định

Một chứng minh rõ ràng có thể đi theo trình tự:

1. Xác định mô hình thuật toán và loại phép kiểm tra được phép.
2. Xác định tập đầu vào hợp lệ.
3. Xác định các đầu vào nào cần kết quả khác nhau.
4. Chứng minh mỗi lớp kết quả cần một lá riêng.
5. Đếm số lá tối thiểu k.
6. Xác định số nhánh tối đa b của mỗi nút.
7. Gọi h là số phép kiểm tra lớn nhất trên một đường đi.
8. Dùng \(k\le b^h\).
9. Suy ra \(h\ge\lceil\log_b k\rceil\).
10. Nếu cần cận thời gian, liên hệ chi phí phép kiểm tra với mô hình máy.
11. Nêu rõ phạm vi: worst-case, average-case, deterministic hay randomized.

### 16.1. Mẫu chứng minh cho sorting

- Chọn tập đầu vào gồm n khóa phân biệt.
- Có n! hoán vị khác nhau.
- Mỗi phép so sánh có tối đa hai kết quả.
- Một lá không thể đại diện hai hoán vị khác nhau vì thứ tự đầu ra phải khác.
- Cây cần ít nhất n! lá.
- Nếu chiều cao là h, số lá không vượt quá \(2^h\).
- Do đó \(2^h\ge n!\).
- Suy ra \(h\ge\log_2(n!)=\Omega(n\log n)\).

## 17. Những lỗi thường gặp

1. **Đếm mọi đầu vào thay vì các kết quả cần phân biệt.** Chỉ những lớp đầu vào đòi hỏi đáp án khác nhau mới bắt buộc có lá riêng.
2. **Quên nêu mô hình phép kiểm tra.** Số nhánh phụ thuộc câu hỏi và miền đầu vào.
3. **Dùng b = 3 cho mọi phép so sánh.** Với khóa phân biệt, so sánh hai khóa chỉ có hai kết quả khả dĩ.
4. **Dùng b = 2 khi phép kiểm tra có ba kết quả thực sự khả dĩ.** Cần mô hình đúng số nhánh.
5. **Nhầm số lá với chiều cao.** Cần quan hệ \(k\le b^h\), không phải h = k.
6. **Cho rằng cây phải cân bằng.** Cận trường hợp xấu nhất vẫn đúng với cây không cân bằng.
7. **Dùng cận đếm lá làm cận chặt cho mọi bài toán.** Cấu trúc phép kiểm tra có thể làm cận thực tế mạnh hơn.
8. **Nhầm cận trường hợp xấu nhất với cận trung bình.** Trung bình cần phân bố xác suất của các lá.
9. **Dùng entropy mà không nêu phân bố.** Entropy phụ thuộc xác suất đầu vào.
10. **Nhầm độc lập với đồng xác suất.** Một tập kết quả đồng xác suất không tự động là các biến cố độc lập.
11. **Áp dụng cận sorting so sánh cho counting sort.** Hai thuật toán thuộc các mô hình khác nhau.
12. **Quên điều kiện khóa phân biệt.** Số hoán vị đầu vào và số thứ tự cần phân biệt thay đổi khi có khóa trùng.
13. **Dùng cận số phép so sánh để kết luận cận bộ nhớ.** Cần lập luận riêng cho bộ nhớ.
14. **Áp dụng cây tuần tự cho thời gian song song mà không phân biệt work và span.** Nhiều phép kiểm tra có thể diễn ra đồng thời.
15. **Áp dụng cận deterministic trực tiếp cho thuật toán Monte Carlo.** Cần xử lý xác suất lỗi hoặc dùng một lập luận như Yao.
16. **Không chứng minh một lá không thể đại diện nhiều đáp án.** Đây là bước then chốt của đếm lá.

## 18. Bài tập tự kiểm tra

### Bài 1: Cận nhị phân

Một thuật toán phải phân biệt 64 kết quả và mỗi phép kiểm tra có tối đa hai nhánh. Cận dưới số phép kiểm tra trường hợp xấu nhất là bao nhiêu?

**Đáp án:**

\[
h\ge\lceil\log_2 64\rceil=6
\]

### Bài 2: Cận ba nhánh

Một cây quyết định có tối đa ba nhánh mỗi nút và cần phân biệt 100 khả năng. Cận dưới chiều cao là bao nhiêu?

**Đáp án:**

\[
h\ge\lceil\log_3 100\rceil=5
\]

vì \(3^4=81<100\) và \(3^5=243\).

### Bài 3: Số lá của sorting

Có 5 khóa phân biệt. Cây quyết định sắp xếp cần ít nhất bao nhiêu lá?

**Đáp án:**

\[
5!=120
\]

Mỗi hoán vị yêu cầu một thứ tự đầu ra khác nhau.

### Bài 4: Cận phép so sánh sorting

Với 5 khóa phân biệt, cận dưới số phép so sánh trường hợp xấu nhất từ đếm lá là bao nhiêu?

**Đáp án:**

\[
h\ge\lceil\log_2 120\rceil=7
\]

### Bài 5: Tăng kích thước đầu vào

Vì sao \(\log_2(n!)=\Theta(n\log n)\)?

**Đáp án:**

Theo Stirling:

\[
\log_2(n!)=
n\log_2n-(\log_2e)n+O(\log n)
\]

Số hạng chi phối là \(n\log n\).

### Bài 6: Vị trí chèn

Một mảng đã sắp xếp có n phần tử phân biệt. Một khóa truy vấn được đảm bảo không xuất hiện. Có bao nhiêu vị trí chèn có thể có?

**Đáp án:**

Có n+1 khoảng chèn, từ trước phần tử đầu đến sau phần tử cuối.

### Bài 7: Cận tìm kiếm nhị phân

Dùng cây nhị phân, cận dưới số so sánh trường hợp xấu nhất để tìm vị trí chèn trong mảng đã sắp xếp là gì?

**Đáp án:**

\[
h\ge\lceil\log_2(n+1)\rceil
\]

### Bài 8: Cận lá yếu

Bài toán tìm phần tử lớn nhất trong n phần tử có n ứng viên có thể là cực đại. Đếm lá cho cận nào?

**Đáp án:**

\[
h\ge\lceil\log_2 n\rceil
\]

Đây là cận đúng nhưng yếu hơn cận n-1 từ lập luận loại ứng viên.

### Bài 9: Tìm cực đại

Vì sao cần ít nhất n-1 phép so sánh để tìm phần tử lớn nhất trong n phần tử phân biệt?

**Đáp án:**

Mỗi phép so sánh loại được nhiều nhất một phần tử khỏi khả năng là cực đại. Cần loại n-1 phần tử không phải cực đại, nên cần ít nhất n-1 phép so sánh.

### Bài 10: Entropy đồng đều

Có 8 kết quả đồng xác suất trong cây nhị phân. Cận dưới số phép kiểm tra kỳ vọng là bao nhiêu?

**Đáp án:**

\[
H=\log_2 8=3
\]

Do đó số phép kiểm tra kỳ vọng ít nhất là 3.

### Bài 11: Entropy không đều

Một kết quả có xác suất 1/2 và hai kết quả còn lại có xác suất 1/4 mỗi kết quả. Tính entropy.

**Đáp án:**

\[
H=\frac12\log_2 2+
2\cdot\frac14\log_2 4
=\frac12+\frac12+\frac12=1.5
\]

Số phép kiểm tra kỳ vọng của cây nhị phân ít nhất là 1,5.

### Bài 12: Cận đếm lá có cần độc lập không?

Khi dùng số lá để chặn chiều cao cây quyết định, có cần các kết quả đầu vào độc lập không?

**Đáp án:**

Không. Đây là lập luận tổ hợp về số lớp đầu vào cần phân biệt và số nhánh của phép kiểm tra, không phải giả định xác suất độc lập.

### Bài 13: Counting sort

Cận \(\Omega(n\log n)\) của sorting so sánh có trực tiếp áp dụng cho counting sort không?

**Đáp án:**

Không. Counting sort sử dụng giả định về miền khóa và truy cập theo giá trị khóa, nằm ngoài mô hình chỉ so sánh hai khóa.

### Bài 14: Work và span

Một thuật toán song song thực hiện 1.000 phép kiểm tra độc lập cùng lúc. Cây quyết định tuần tự cho biết trực tiếp đại lượng nào?

**Đáp án:**

Nó mô tả số phép kiểm tra trên một đường đi và tổng cấu trúc phụ thuộc của quá trình quyết định. Cần phân tích riêng để suy ra span nếu các phép kiểm tra có thể thực hiện song song.

## 19. Kết luận về cây quyết định và số khả năng phải phân biệt

Cây quyết định mô hình hóa thuật toán xác định bằng các nút kiểm tra, nhánh kết quả và lá kết luận. Nếu mỗi phép kiểm tra có tối đa b kết quả và bài toán cần phân biệt k lớp đầu vào, cây phải có ít nhất k lá. Với chiều cao h, số lá không vượt quá \(b^h\), nên:

\[
h\ge\lceil\log_b k\rceil
\]

Lập luận này cho cận dưới trường hợp xấu nhất. Với phân bố đầu vào đã biết, bất đẳng thức Kraft và entropy cho cận trung bình:

\[
E[D]\ge H(P)
\]

Ứng dụng nổi bật là sắp xếp so sánh. n khóa phân biệt có n! thứ tự đầu vào cần phân biệt, mỗi phép so sánh có hai kết quả, nên số phép so sánh trường hợp xấu nhất ít nhất \(\log_2(n!)=\Omega(n\log n)\). Binary search cũng đạt cận \(\Theta(\log n)\) cho việc tìm vị trí chèn trong mảng đã sắp xếp.

Cận đếm lá có thể yếu nếu không tận dụng cấu trúc của phép kiểm tra. Tìm kiếm tuyến tính trên mảng chưa sắp xếp và tìm cực đại là những ví dụ cần thêm lập luận đối thủ hoặc đếm số ứng viên bị loại. Vì vậy, một chứng minh cận dưới tốt phải nêu rõ mô hình, xác định các kết quả thực sự cần phân biệt, chứng minh số lá tối thiểu và giải thích giới hạn của phép kiểm tra được phép dùng.

Cây quyết định là nền tảng để hiểu vì sao một số bài toán có giới hạn thông tin không thể vượt qua trong một mô hình tính toán. Khi kết hợp với cận trên của thuật toán cụ thể, nó giúp xác định liệu giải pháp đã tối ưu tiệm cận hay chưa.

