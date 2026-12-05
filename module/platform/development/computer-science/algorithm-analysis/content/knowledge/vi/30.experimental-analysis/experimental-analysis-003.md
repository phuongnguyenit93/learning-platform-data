# Dữ liệu ngẫu nhiên, đã có thứ tự, lệch và đối kháng

Kết quả đo một thuật toán phụ thuộc vào cả thuật toán lẫn dữ liệu mà nó xử lý. Hai chương trình có cùng độ phức tạp tiệm cận vẫn có thể có thời gian chạy rất khác nhau trên dữ liệu đã sắp xếp, dữ liệu ngẫu nhiên, dữ liệu có nhiều giá trị lặp hoặc dữ liệu được tạo để kích hoạt đường đi xấu của một cách cài đặt cụ thể.

Vì vậy, một thí nghiệm đáng tin cậy phải mô tả đầu vào như một phần của mô hình. Chỉ ghi “chạy với một mảng gồm một triệu phần tử” là chưa đủ. Cần biết phần tử được lấy từ miền nào, có bao nhiêu giá trị phân biệt, thứ tự ra sao, tần suất có đồng đều không, có cấu trúc đặc biệt hay không và dữ liệu được tạo bằng cách nào.

Bài học này phân biệt bốn nhóm đầu vào thường dùng trong phân tích thực nghiệm: dữ liệu ngẫu nhiên, dữ liệu đã có thứ tự, dữ liệu lệch và dữ liệu đối kháng. Ta sẽ xem chúng tác động thế nào đến sắp xếp, tìm kiếm, bảng băm và thuật toán trên đồ thị; sau đó xây dựng quy trình sinh dữ liệu, đo thời gian, bộ nhớ và báo cáo kết quả sao cho có thể lặp lại.

## 1. Đầu vào là một phần của câu hỏi thực nghiệm

Giả sử cần so sánh hai thuật toán sắp xếp. Cả hai đều nhận một mảng có \(n\) phần tử, nhưng có thể có các trường hợp:

- Mảng chứa các khóa phân biệt và được xáo trộn đều.
- Mảng đã tăng dần.
- Mảng giảm dần.
- Mảng gần tăng dần, chỉ có một số ít phần tử lệch vị trí.
- Mảng có rất nhiều phần tử bằng nhau.
- Mảng gồm các đoạn tăng dần dài, xen kẽ những đoạn giảm dần.
- Mảng được sắp theo một mẫu khiến cách chọn pivot của một phiên bản quicksort liên tục chọn pivot rất xấu.

Kích thước \(n\) giống nhau nhưng số phép so sánh, số lần ghi, khả năng dự đoán nhánh và hành vi bộ nhớ có thể khác đáng kể.

Một kết quả đo nên gắn với một bộ mô tả đầu vào:

\[
\mathcal D=(n,\mathcal V,\mathcal O,\mathcal F,\mathcal S,\mathcal G),
\]

trong đó:

- \(n\): số phần tử hoặc kích thước đầu vào.
- \(\mathcal V\): miền giá trị và kiểu dữ liệu.
- \(\mathcal O\): thứ tự hoặc cấu trúc sắp xếp.
- \(\mathcal F\): phân phối tần suất của các giá trị.
- \(\mathcal S\): cấu trúc bổ sung, chẳng hạn số đoạn tăng hoặc hình dạng đồ thị.
- \(\mathcal G\): quy tắc sinh dữ liệu, seed và tham số của bộ sinh.

Khi thay đổi một thành phần, ta có thể đang đo một workload khác. Muốn so sánh công bằng, các thuật toán cần nhận cùng bộ dữ liệu hoặc các bộ dữ liệu tương đương theo đúng mục tiêu thí nghiệm.

## 2. Phân biệt ngẫu nhiên, thứ tự và độ lệch

Ba khái niệm này thường bị trộn lẫn:

**Ngẫu nhiên** mô tả cách chọn dữ liệu hoặc cách xáo trộn. Một hoán vị ngẫu nhiên của các khóa phân biệt có thứ tự ngẫu nhiên, nhưng tần suất mỗi khóa vẫn bằng một.

**Thứ tự** mô tả vị trí tương đối của các phần tử. Dữ liệu tăng dần, giảm dần, gần có thứ tự và dữ liệu có nhiều đoạn tăng là các cấu trúc thứ tự khác nhau.

**Độ lệch (skew)** mô tả tần suất xuất hiện không đồng đều. Một số ít giá trị có thể chiếm phần lớn số lần xuất hiện, trong khi nhiều giá trị khác chỉ xuất hiện rất ít.

Một bộ dữ liệu có thể vừa ngẫu nhiên vừa lệch: ta lấy mẫu các giá trị theo phân phối Zipf rồi xáo trộn thứ tự. Nó có thể vừa lệch vừa có thứ tự: ta sắp xếp các mẫu Zipf theo giá trị. Vì vậy, bốn nhãn trong bài học không phải bốn tập loại trừ nhau; chúng là các chiều mô tả khác nhau của workload.

## 3. Dữ liệu ngẫu nhiên

Dữ liệu ngẫu nhiên được sinh từ một quy tắc xác suất. Khi dùng từ “ngẫu nhiên”, cần nói rõ biến ngẫu nhiên nào được lấy mẫu và phân phối nào được dùng.

### 3.1. Hoán vị ngẫu nhiên của các khóa phân biệt

Tạo mảng:

\[
A=[0,1,\ldots,n-1]
\]

rồi xáo trộn bằng Fisher–Yates. Nếu mỗi bước chọn đều một vị trí trong phần chưa xử lý, mọi hoán vị có xác suất như nhau.

~~~text
FISHER-YATES(A):
    for i = length(A) - 1 down to 1:
        j = uniform_integer(0, i)
        swap(A[i], A[j])
~~~

Đây là workload phù hợp để kiểm tra thuật toán trên thứ tự ngẫu nhiên của các khóa phân biệt. Nó không đại diện cho dữ liệu có nhiều giá trị lặp, dữ liệu theo thời gian hoặc phân phối khóa lệch.

### 3.2. Các giá trị độc lập lấy từ phân phối đều

Ta có thể sinh \(n\) giá trị độc lập:

\[
X_i\sim\operatorname{Uniform}\{0,1,\ldots,U-1\}.
\]

Nếu \(U\) lớn hơn nhiều so với \(n\), số giá trị trùng có thể ít. Nếu \(U\) nhỏ, trùng lặp trở nên phổ biến. Vì thế, “số nguyên ngẫu nhiên đều” chưa xác định được đặc tính trùng lặp nếu không nêu \(U\).

Với \(U\) hữu hạn, xác suất có ít nhất một cặp trùng tăng theo hiệu ứng sinh nhật. Khi \(n\) gần cỡ \(\sqrt U\), trùng lặp đã có thể xuất hiện đáng kể. Điều này quan trọng với thuật toán xử lý khóa trùng hoặc bảng băm.

### 3.3. Random seed và khả năng tái lập

Bộ sinh số giả ngẫu nhiên (PRNG) tạo ra chuỗi xác định từ seed. Cùng thuật toán PRNG và cùng seed sẽ tạo cùng chuỗi, giúp tái lập thí nghiệm.

Nên ghi:

- Tên hoặc loại PRNG và phiên bản thư viện.
- Seed của từng bộ dữ liệu.
- Tham số miền giá trị và phân phối.
- Cách chuyển số ngẫu nhiên thành dữ liệu.
- Phiên bản chương trình sinh dữ liệu nếu có.

Không nên đặt lại cùng một seed ở đầu mỗi lần lặp nếu mục tiêu là đo biến thiên qua nhiều bộ dữ liệu độc lập. Có thể dùng một danh sách seed cố định, mỗi seed tạo một dataset riêng, rồi chạy mọi thuật toán trên cùng danh sách đó.

### 3.4. Tránh sai lệch khi sinh số nguyên

Nếu lấy số nguyên ngẫu nhiên bằng cách lấy phần dư của một số ngẫu nhiên có miền không chia hết cho \(U\), một số giá trị có thể có xác suất cao hơn giá trị khác. Đây là modulo bias.

Hãy dùng hàm sinh số nguyên đều do thư viện chuẩn cung cấp, hoặc dùng rejection sampling để loại các giá trị nằm ngoài miền chia hết. Sai lệch nhỏ trong bộ sinh có thể ảnh hưởng đến tần suất khóa, collision và kết quả thực nghiệm.

## 4. Dữ liệu đã có thứ tự

Dữ liệu đã có thứ tự thường xuất hiện trong hệ thống thực tế: nhật ký theo thời gian, danh sách đã được sắp xếp trước, dữ liệu được nối từ các batch hoặc đầu ra của một bước xử lý trước.

### 4.1. Tăng dần

Mảng tăng dần thỏa:

\[
A[0]\le A[1]\le\cdots\le A[n-1].
\]

Đây là trường hợp tốt cho một số thuật toán:

- Insertion sort chỉ cần kiểm tra và dịch chuyển rất ít phần tử nếu mảng đã tăng dần.
- Timsort có thể nhận ra run tăng và khai thác cấu trúc sẵn có.
- Tìm kiếm nhị phân có thể hoạt động vì dữ liệu đã được sắp xếp.

Nhưng mảng tăng dần có thể là trường hợp xấu cho quicksort nếu cài đặt luôn chọn phần tử đầu làm pivot và không có cơ chế chống suy biến.

### 4.2. Giảm dần

Mảng giảm dần thỏa:

\[
A[0]\ge A[1]\ge\cdots\ge A[n-1].
\]

Đây là workload cần kiểm tra riêng. Với insertion sort, mỗi phần tử mới có thể phải dịch chuyển qua gần toàn bộ đoạn đã xử lý, dẫn đến \(\Theta(n^2)\) phép so sánh và dịch chuyển trong trường hợp các khóa phân biệt.

Quicksort chọn pivot cố định ở đầu hoặc cuối cũng có thể suy biến trên thứ tự này. Ngược lại, thuật toán có bảo đảm worst-case \(O(n\log n)\) như heapsort hoặc mergesort chuẩn vẫn giữ cận tiệm cận đó.

### 4.3. Gần có thứ tự

“Gần có thứ tự” cần được định nghĩa bằng một tham số, không chỉ bằng cảm giác. Có thể dùng:

- Số phép đổi chỗ cần thiết để sắp xếp.
- Số nghịch thế (inversions).
- Số phần tử bị dịch khỏi vị trí ban đầu.
- Số run tăng liên tiếp và độ dài từng run.
- Tỷ lệ phần tử nằm trong một cửa sổ vị trí quanh vị trí đúng.

Số nghịch thế của mảng là:

\[
I(A)=|\{(i,j):i<j,\ A[i]>A[j]\}|.
\]

Mảng tăng dần có \(I(A)=0\); mảng giảm dần gồm các khóa phân biệt có \(I(A)=n(n-1)/2\).

Insertion sort có số phép dịch chuyển tỷ lệ với số nghịch thế, nên dữ liệu có ít nghịch thế thường thuận lợi cho nó. Đo theo \(I(A)\) cho phép giải thích kết quả tốt hơn nhãn “gần sắp xếp”.

### 4.4. Các mẫu thứ tự khác

Ngoài tăng dần và giảm dần, có thể kiểm tra:

- **Run dài:** nhiều đoạn tăng dần dài được nối lại.
- **Xen kẽ:** phần tử lớn và nhỏ luân phiên.
- **Organ-pipe:** giá trị tăng đến giữa rồi giảm.
- **Sawtooth:** các giá trị lặp theo chu kỳ tăng ngắn.
- **Một phần tử lệch:** mảng đã sắp xếp nhưng một khóa bị chuyển đến đầu hoặc cuối.
- **Nhiều khối đã sắp xếp:** từng block có thứ tự nhưng thứ tự giữa các block không đồng nhất.

Những mẫu này hữu ích khi đánh giá thuật toán khai thác run, thuật toán phân vùng hoặc cấu trúc dữ liệu dựa trên thứ tự.

## 5. Dữ liệu lệch và phân phối tần suất

Dữ liệu lệch có một số giá trị xuất hiện thường xuyên hơn hẳn phần còn lại. Đây là tình huống phổ biến trong log, truy cập web, truy vấn cơ sở dữ liệu, từ ngữ và mạng xã hội.

### 5.1. Phân phối Zipf

Với \(U\) khóa được đánh thứ hạng từ 1 đến \(U\), phân phối Zipf có xác suất:

\[
P(X=i)=\frac{1/i^s}{H_{U,s}},
\qquad
H_{U,s}=\sum_{j=1}^{U}\frac1{j^s},
\]

trong đó \(s\ge0\) là tham số độ lệch.

- Khi \(s=0\), các khóa có xác suất bằng nhau.
- Khi \(s\) tăng, các khóa đứng đầu chiếm tỷ lệ lớn hơn.
- Khi \(s\) rất lớn, một số ít khóa có thể chi phối gần như toàn bộ luồng.

Zipf thích hợp để mô phỏng workload có một số khóa nóng và đuôi dài các khóa ít xuất hiện.

### 5.2. Phân phối Pareto và heavy tail

Phân phối Pareto là một mô hình heavy-tail thường dùng để mô tả kích thước hoặc tần suất có nhiều giá trị nhỏ và một số ít giá trị rất lớn. Với tham số hình dạng \(\alpha>0\) và ngưỡng \(x_m>0\), hàm phân phối tích lũy có dạng:

\[
P(X\le x)=1-\left(\frac{x_m}{x}\right)^\alpha,
\qquad x\ge x_m.
\]

Zipf thường mô tả xác suất theo thứ hạng rời rạc; Pareto thường mô tả biến liên tục hoặc kích thước. Cả hai có thể tạo ra độ lệch mạnh nhưng không thể thay thế nhau trong mọi workload.

### 5.3. Phân phối chuẩn và dữ liệu tập trung

Một workload có thể lấy giá trị quanh trung tâm theo phân phối chuẩn:

\[
X\sim\mathcal N(\mu,\sigma^2).
\]

Khi chuyển sang số nguyên hoặc miền hữu hạn, cần nói rõ cách làm tròn và xử lý giá trị ngoài miền. Phân phối chuẩn thường tạo dữ liệu tập trung quanh \(\mu\), khác với phân phối heavy-tail có đuôi dài.

### 5.4. Độ lệch trong bảng băm

Khóa nóng và collision là hai hiện tượng khác nhau:

- **Khóa nóng:** một số khóa được truy vấn hoặc cập nhật thường xuyên.
- **Collision:** hai khóa khác nhau ánh xạ vào cùng bucket hoặc cùng vị trí băm.

Một phân phối truy vấn lệch có thể tạo tải không đều dù hàm băm phân phối khóa tốt. Ngược lại, dữ liệu đều vẫn có thể gây collision nếu hàm băm kém hoặc miền bucket nhỏ.

Khi đo bảng băm, nên báo cáo riêng số khóa phân biệt, tần suất truy vấn, load factor, số collision, độ dài chuỗi hoặc probe và tỷ lệ truy cập khóa nóng.

## 6. Dữ liệu đối kháng

Dữ liệu đối kháng (adversarial input) được thiết kế có chủ đích để làm lộ điểm yếu của một thuật toán hoặc cách cài đặt. Nó khác với dữ liệu ngẫu nhiên xấu may mắn ở chỗ người tạo dữ liệu biết cơ chế xử lý và chọn đầu vào để kích hoạt hành vi bất lợi.

Một đầu vào chỉ đối kháng đối với một mục tiêu cụ thể. Cùng một dãy có thể là trường hợp xấu cho quicksort chọn pivot đầu tiên nhưng không xấu về bậc tiệm cận cho mergesort chuẩn.

### 6.1. Quicksort chọn pivot cố định

Giả sử quicksort luôn chọn phần tử đầu làm pivot và phân hoạch tốn \(\Theta(n)\) thời gian. Nếu mảng đã tăng dần với các khóa phân biệt, pivot là phần tử nhỏ nhất. Hai bài toán con có kích thước 0 và \(n-1\):

\[
T(n)=T(n-1)+\Theta(n).
\]

Khai triển:

\[
T(n)=\Theta(n)+\Theta(n-1)+\cdots+\Theta(1)
=\Theta(n^2).
\]

Đây là đầu vào đối kháng cho cách chọn pivot đó. Nếu pivot được chọn ngẫu nhiên độc lập với nội dung đầu vào, với một đầu vào cố định, kỳ vọng số phép so sánh vẫn là \(O(n\log n)\). Nếu cài đặt có introsort hoặc cơ chế fallback, hành vi xấu có thể bị chặn.

### 6.2. Insertion sort trên thứ tự ngược

Với các khóa phân biệt theo thứ tự giảm dần, khi chèn phần tử thứ \(i\), thuật toán phải dịch chuyển gần \(i\) phần tử đã có. Tổng số dịch chuyển là:

\[
\sum_{i=1}^{n-1}i
=\frac{n(n-1)}2
=\Theta(n^2).
\]

Đây là workload xấu cho insertion sort. Trái lại, dữ liệu tăng dần là trường hợp thuận lợi với số phép so sánh tuyến tính.

### 6.3. Collision có chủ đích

Nếu hàm băm công khai và không có cơ chế chống tấn công, một đối thủ có thể chọn nhiều khóa khác nhau cùng rơi vào một bucket. Với bảng băm dùng chaining, một thao tác tìm kiếm hoặc kiểm tra khóa trong bucket có thể tốn \(O(n)\). Nếu mỗi lần chèn phải kiểm tra khóa đã tồn tại hay chưa, chèn tuần tự \(n\) khóa va chạm có thể làm tổng thời gian đạt \(O(n^2)\); thao tác thêm trực tiếp vào đầu danh sách có thể có chi phí khác.

Trong hệ thống thực, hàm băm có salt bí mật hoặc hàm băm chống tấn công làm việc xây dựng collision khó hơn. Benchmark nên phân biệt collision tự nhiên, collision do hàm băm yếu và workload đối kháng có hiểu biết về hàm băm.

### 6.4. Đối kháng với thuật toán đồ thị

Hình dạng đồ thị có thể làm thay đổi số cạnh được duyệt, độ sâu tìm kiếm và kích thước frontier:

- Đường đi dài tạo độ sâu lớn cho DFS và hàng đợi BFS nhỏ.
- Đồ thị hình sao tạo một đỉnh có bậc rất lớn.
- Đồ thị dày có \(m=\Theta(n^2)\) cạnh, làm chi phí duyệt cạnh tăng mạnh.
- Đồ thị phân cấp hoặc có nhiều nhánh có thể tạo frontier BFS lớn.
- Đồ thị có thành phần liên thông nhỏ, nhiều thành phần hoặc nhiều cạnh song song kiểm tra các đường đi khác nhau trong cài đặt.

Không có một đồ thị “xấu nhất” cho mọi thuật toán. Cần gắn workload với thao tác và biểu diễn đồ thị đang đánh giá.

## 7. Vì sao phải kiểm tra cả dữ liệu tốt lẫn dữ liệu xấu?

Một thuật toán có thể có:

- **Best-case:** đầu vào làm ít công việc nhất.
- **Average-case:** kỳ vọng theo một phân phối đầu vào đã xác định.
- **Worst-case:** đầu vào hợp lệ làm công việc lớn nhất theo mô hình.
- **Smoothed hoặc perturbed behavior:** hành vi khi dữ liệu xấu bị nhiễu nhỏ theo một mô hình xác định.

Thí nghiệm chỉ dùng dữ liệu ngẫu nhiên không chứng minh worst-case. Ngược lại, chỉ dùng một đầu vào đối kháng không mô tả hiệu năng thường gặp nếu workload thực tế không có cấu trúc đó.

Khi báo cáo, hãy tách câu hỏi:

1. Thuật toán chạy thế nào trên workload phổ biến?
2. Nó nhạy với thứ tự hoặc phân phối nào?
3. Có đầu vào hợp lệ nào làm nó suy biến không?
4. Nếu đầu vào đến từ người dùng không tin cậy, đối thủ có thể tạo mẫu đó không?

## 8. Ví dụ so sánh các thuật toán sắp xếp

Giả sử so sánh insertion sort, quicksort và mergesort. Dùng cùng kích thước \(n\), nhưng tạo nhiều họ đầu vào.

| Họ dữ liệu | Insertion sort | Quicksort pivot đầu tiên | Mergesort chuẩn |
|---|---|---|---|
| Ngẫu nhiên, khóa phân biệt | Thường \(\Theta(n^2)\) | Kỳ vọng \(\Theta(n\log n)\) | \(\Theta(n\log n)\) |
| Tăng dần | \(\Theta(n)\) | Có thể \(\Theta(n^2)\) | \(\Theta(n\log n)\) |
| Giảm dần | \(\Theta(n^2)\) | Có thể \(\Theta(n^2)\) | \(\Theta(n\log n)\) |
| Gần có thứ tự, ít nghịch thế | Có thể gần tuyến tính | Phụ thuộc pivot và cấu trúc | Thường vẫn \(\Theta(n\log n)\) |
| Nhiều khóa trùng | Phụ thuộc cách xử lý khóa bằng nhau | Phụ thuộc phân hoạch 2-way/3-way | \(\Theta(n\log n)\) với cách cài đặt chuẩn |

Bảng là mô tả hành vi tiệm cận điển hình, không thay thế việc đo một cài đặt cụ thể. Quicksort 3-way xử lý nhiều khóa bằng nhau khác đáng kể quicksort phân hoạch hai phía; Timsort khai thác run; introsort chuyển sang heapsort khi độ sâu đệ quy vượt ngưỡng.

Một thí nghiệm tốt phải ghi rõ biến thể thuật toán và các lựa chọn cài đặt này.

## 9. Ví dụ so sánh tìm kiếm

Tìm kiếm tuyến tính và tìm kiếm nhị phân nhạy với các thuộc tính khác nhau.

### 9.1. Tìm kiếm tuyến tính

Nếu tìm khóa có mặt và vị trí mục tiêu phân bố đều trên \(n\) vị trí, số phép so sánh kỳ vọng xấp xỉ:

\[
\frac{n+1}{2}.
\]

Nếu khóa không tồn tại, thuật toán thường phải kiểm tra đủ \(n\) phần tử. Vì thế, benchmark cần phân biệt truy vấn thành công và không thành công, đồng thời mô tả phân phối vị trí hoặc tần suất truy vấn.

### 9.2. Tìm kiếm nhị phân

Tìm kiếm nhị phân yêu cầu mảng đã được sắp xếp. Với mảng tăng dần hợp lệ, số phép so sánh là \(O(\log n)\) cho cả trường hợp tìm thấy và không tìm thấy.

Thứ tự đầu vào không tạo ra trường hợp \(\Theta(n)\) cho tìm kiếm nhị phân chuẩn; nó cần được sắp xếp để thuật toán đúng. Tuy nhiên, vị trí khóa, mẫu truy vấn, cache và cách cài đặt vẫn có thể ảnh hưởng hằng số thực nghiệm.

### 9.3. Workload truy vấn lệch

Một ứng dụng có thể tìm cùng một nhóm khóa rất thường xuyên. Nếu hệ thống có cache hoặc chỉ mục phụ, các khóa nóng có thể được phục vụ nhanh hơn. Nếu benchmark chỉ sinh truy vấn đều, nó sẽ bỏ qua hiệu ứng locality này.

Ngược lại, nếu mục tiêu là đo worst-case của cấu trúc dữ liệu, cần cố ý chọn truy vấn ít có cache hit hoặc làm phát sinh nhiều lần truy cập.

## 10. Thiết kế bộ dữ liệu cho từng thuật toán

Không có bộ dữ liệu tổng quát duy nhất. Hãy tạo workload dựa trên thao tác thực tế.

| Thuật toán hoặc cấu trúc | Các chiều dữ liệu nên kiểm tra |
|---|---|
| Sorting | Thứ tự, số nghịch thế, số khóa phân biệt, run, kích thước |
| Searching | Tìm thấy/không thấy, vị trí mục tiêu, tần suất truy vấn, locality |
| Hash table | Load factor, miền khóa, skew, collision, cập nhật và xóa |
| Heap | Thứ tự chèn, tỷ lệ insert/delete/extract, khóa trùng |
| Graph traversal | Số đỉnh/cạnh, độ thưa, bậc đỉnh, thành phần, đường kính |
| Dynamic programming | Kích thước bảng, mật độ trạng thái có thể đạt tới, độ dài chuỗi và mẫu trùng |
| String matching | Độ dài chuỗi, bảng chữ cái, tỷ lệ khớp, tiền tố lặp, vị trí mẫu |

Nếu thuật toán xử lý đồ thị, chỉ ghi số đỉnh là chưa đủ. Hai đồ thị có cùng \(n\) nhưng một đồ thị là đường đi, đồ thị kia là đầy đủ, có số cạnh và hành vi duyệt rất khác.

## 11. Xây dựng ma trận workload

Thay vì tạo một tệp dữ liệu lớn rồi gọi đó là benchmark, hãy xác định ma trận thí nghiệm. Ví dụ với sắp xếp:

| Chiều | Giá trị mẫu |
|---|---|
| Kích thước \(n\) | \(10^3,10^4,10^5,10^6\) |
| Thứ tự | Ngẫu nhiên, tăng, giảm, gần tăng |
| Cardinality | \(n\), \(n/10\), 10 khóa |
| Phân phối | Đều, Zipf với \(s=1\), Zipf với \(s=2\) |
| Seed | Nhiều seed được ghi lại |
| Lặp đo | Nhiều lần cho mỗi bộ dữ liệu |

Không nhất thiết phải chạy toàn bộ tích Descartes của các chiều nếu số tổ hợp quá lớn. Có thể dùng thiết kế thí nghiệm theo giai đoạn:

1. Chọn các workload đại diện cho hành vi chính.
2. Đo sơ bộ để tìm kích thước và tham số nhạy cảm.
3. Bổ sung các tổ hợp có khả năng làm thay đổi kết luận.
4. Chạy kiểm tra đối kháng riêng.
5. Công bố rõ tổ hợp nào đã được chạy và tổ hợp nào chưa.

## 12. Sinh dữ liệu có thể tái lập

Một bộ sinh dữ liệu nên nhận cấu hình tường minh thay vì ẩn các tham số trong mã.

~~~text
GENERATE-DATA(n, family, seed, parameters):
    rng = PRNG(seed)

    if family == "permutation":
        A = [0, 1, ..., n - 1]
        FISHER-YATES(A, rng)

    else if family == "uniform-values":
        A = [uniform_integer(rng, 0, U - 1) for each of n items]

    else if family == "ascending":
        A = [0, 1, ..., n - 1]

    else if family == "descending":
        A = [n - 1, n - 2, ..., 0]

    else if family == "few-swaps":
        A = [0, 1, ..., n - 1]
        repeat k times:
            swap two positions selected by rng

    else if family == "zipf":
        A = sample n keys from Zipf(U, s) using rng

    return A
~~~

Tệp cấu hình hoặc báo cáo nên lưu family, n, seed, U, tham số phân phối, số lần đổi chỗ và checksum của dữ liệu đã sinh. Checksum giúp xác nhận hai thuật toán thực sự chạy trên cùng đầu vào.

Với dữ liệu lớn, có thể lưu dataset thành tệp nhị phân để tránh khác biệt giữa các lần sinh. Khi đó cần ghi định dạng, thứ tự byte, kiểu số và phiên bản bộ sinh.

## 13. Tách thời gian tạo dữ liệu khỏi thời gian thuật toán

Nếu mục tiêu là đo riêng thuật toán, không nên đưa chi phí sinh dữ liệu vào vùng được bấm giờ.

Quy trình cơ bản:

1. Sinh dữ liệu trước khi bắt đầu bộ đếm thời gian.
2. Tạo bản sao hoặc khôi phục trạng thái đầu vào nếu thuật toán làm thay đổi dữ liệu.
3. Bắt đầu đồng hồ ngay trước thao tác cần đo.
4. Chạy thuật toán.
5. Dừng đồng hồ ngay sau thao tác.
6. Kiểm tra kết quả ngoài vùng đo nếu chi phí kiểm tra không thuộc mục tiêu.

Nếu muốn đo thời gian đầu-cuối của cả pipeline, hãy đo riêng một chỉ số khác bao gồm đọc dữ liệu, giải mã, tạo dữ liệu, tiền xử lý và thuật toán.

Không được so sánh thời gian sorting có tính cả bước tạo bản sao với một thuật toán không tính bước đó. Quy tắc đo phải giống nhau và được ghi rõ.

### 13.1. Tránh đo nhầm dữ liệu đã bị biến đổi

Sắp xếp tại chỗ làm thay đổi mảng. Nếu chạy lặp trên cùng một mảng, lần đầu có thể nhận dữ liệu ngẫu nhiên nhưng các lần sau nhận mảng đã tăng dần. Kết quả đo sẽ không còn đại diện cho cùng workload.

Mỗi lần chạy cần một bản sao mới từ dữ liệu gốc hoặc một cách khôi phục đã được kiểm chứng. Nếu chi phí sao chép không thuộc mục tiêu, đặt thao tác sao chép ngoài vùng đo.

## 14. Thiết kế các lần lặp và thứ tự chạy

Thời gian chạy có thể biến động do lịch CPU, tiến trình nền, nhiệt độ, tần số CPU, cache, bộ cấp phát và hệ thống tệp.

Để giảm thiên lệch:

- Chạy warm-up trước khi ghi số liệu chính nếu môi trường có JIT, cache hoặc khởi tạo lười.
- Dùng cùng cấu hình máy, phiên bản compiler/runtime và tham số chạy.
- Đảo thứ tự các thuật toán giữa các lượt để tránh một thuật toán luôn chạy khi máy còn mát.
- Dùng nhiều seed độc lập cho dữ liệu ngẫu nhiên.
- Tách lần chạy lỗi, timeout hoặc bị gián đoạn và ghi rõ lý do.
- Không chỉ giữ lần chạy nhanh nhất.

Nếu so sánh hai thuật toán trên cùng bộ dữ liệu, có thể dùng thiết kế paired: đo cả hai trên từng dataset và so sánh chênh lệch hoặc tỷ số theo từng cặp. Cách này giảm ảnh hưởng của việc một dataset khó hơn dataset khác.

## 15. Đo thời gian và độ biến thiên

Một phép đo thời gian đơn lẻ không đủ để kết luận. Với các lần chạy \(t_1,\ldots,t_r\), nên báo cáo:

- Trung vị (median), ít nhạy với một số lần chạy bất thường.
- Phân vị p90 hoặc p95 nếu độ trễ đuôi quan trọng.
- Trung bình và độ lệch chuẩn nếu phân phối và mục tiêu phân tích phù hợp.
- Khoảng tin cậy hoặc khoảng bootstrap khi cần thể hiện độ không chắc chắn.
- Số lần chạy và số dataset độc lập.

Không nên gộp mọi lần chạy trên cùng một dataset thành nhiều mẫu độc lập nếu chúng chỉ phản ánh nhiễu đo trên một đầu vào duy nhất. Cần phân biệt biến thiên giữa các dataset với biến thiên giữa các lần chạy cùng dataset.

### 15.1. Trung bình hay trung vị?

Trung bình hữu ích khi muốn ước lượng kỳ vọng và dữ liệu đo không có đuôi quá nặng. Trung vị hữu ích để mô tả lần chạy điển hình khi có ngoại lệ hoặc nhiễu đột biến.

Nếu ứng dụng quan tâm thời gian đáp ứng xấu, p95 hoặc p99 có thể quan trọng hơn trung vị. Hãy chọn thống kê theo câu hỏi thực nghiệm, không chọn vì một thống kê tạo ra kết quả đẹp hơn.

### 15.2. Đơn vị và đồng hồ

Ghi đơn vị rõ ràng: ns, µs, ms, s hoặc số chu kỳ CPU nếu phép đo được hỗ trợ đáng tin cậy. Dùng đồng hồ đơn điệu có độ phân giải phù hợp, tránh đồng hồ lịch có thể nhảy do đồng bộ thời gian.

Với tác vụ quá ngắn, có thể đo một batch gồm nhiều lần gọi rồi chia cho số lần, nhưng phải kiểm tra overhead vòng lặp, tối ưu hóa của compiler và việc loại bỏ kết quả không dùng đến.

## 16. Đo bộ nhớ và tài nguyên phụ

Thời gian không phải tài nguyên duy nhất. Với mỗi workload, có thể đo:

- Bộ nhớ phụ cực đại (peak auxiliary memory).
- Tổng số byte cấp phát và số lần cấp phát.
- Resident Set Size (RSS) hoặc heap đang dùng.
- Số lần đọc/ghi đĩa.
- Số lần cache miss hoặc branch miss nếu bộ đếm phần cứng khả dụng.
- Số luồng, mức sử dụng CPU và thời gian chờ I/O.

Phải phân biệt bộ nhớ của đầu vào với bộ nhớ phụ của thuật toán. Nếu đo tổng RSS của tiến trình, hãy nêu rõ đầu vào đã nằm trong RAM và có được tính vào con số đó không.

Một thuật toán có thể nhanh hơn nhưng dùng thêm bộ nhớ tỷ lệ với \(n\). Kết luận thực nghiệm nên thể hiện trade-off thay vì chỉ xếp hạng theo thời gian.

## 17. Đánh giá tốc độ tăng khi kích thước tăng

Một mục tiêu quan trọng của phân tích thực nghiệm là kiểm tra xu hướng tăng trưởng.

Nếu:

\[
T(n)\approx c n^p,
\]

thì khi tăng kích thước gấp đôi:

\[
\frac{T(2n)}{T(n)}\approx2^p.
\]

Ta có thể ước lượng số mũ thực nghiệm:

\[
\widehat p=
\frac{\log(T(2n)/T(n))}{\log 2}.
\]

Ví dụ, tỷ số gần 2 gợi ý tăng trưởng gần tuyến tính; tỷ số gần 4 gợi ý gần bậc hai. Đây chỉ là ước lượng trong miền kích thước đã đo, không phải chứng minh độ phức tạp.

### 17.1. Khi có thừa số logarit

Nếu:

\[
T(n)\approx c n^p\log^q n,
\]

thì tỷ số khi tăng gấp đôi không chỉ là \(2^p\):

\[
\frac{T(2n)}{T(n)}
\approx2^p
\left(\frac{\log(2n)}{\log n}\right)^q.
\]

Với kích thước vừa phải, thừa số log có thể làm tỷ số lệch đáng kể. Không nên kết luận \(p\) chỉ từ hai điểm đo.

### 17.2. Đường biểu diễn log-log

Với mô hình lũy thừa, vẽ \(\log T(n)\) theo \(\log n\). Nếu mô hình phù hợp, độ dốc của đường gần bằng \(p\). Cần chọn miền kích thước mà thuật toán đã qua giai đoạn chi phí cố định nhưng chưa bị giới hạn bởi RAM, cache hoặc I/O theo cách khác.

## 18. Kiểm soát các yếu tố gây nhiễu

Một benchmark có thể cho kết quả sai lệch dù dữ liệu đúng nếu môi trường đo không ổn định.

### 18.1. Compiler và runtime

Ghi phiên bản compiler, cờ tối ưu hóa, runtime, thư viện và cấu hình build. Không so sánh bản debug của thuật toán này với bản release của thuật toán kia.

Với JIT, cần warm-up đủ để mã được biên dịch tối ưu. Nếu đo thời gian khởi động ứng dụng, warm-up có thể không phù hợp; khi đó hãy xác định rõ mục tiêu là cold-start hay steady-state.

### 18.2. Cache và locality

Chạy lặp trên cùng dữ liệu có thể khiến dữ liệu nằm trong cache. Nếu workload thật thường truy cập dữ liệu mới, kết quả warm-cache có thể quá lạc quan.

Cần phân biệt:

- Warm-cache: dữ liệu đã được truy cập trước đó.
- Cold-cache hoặc cache state được kiểm soát: cố gắng giảm lợi thế từ cache đã nóng.
- Streaming access: truy cập tuần tự qua dữ liệu lớn.
- Random access: truy cập vị trí không liên tục.

Không phải lúc nào cũng có thể làm cache hoàn toàn lạnh. Hãy mô tả phương pháp và giới hạn đo thay vì tuyên bố cold-cache tuyệt đối.

### 18.3. CPU, nhiệt độ và tiến trình nền

Tần số CPU có thể thay đổi theo tải và nhiệt độ. Tiến trình nền gây tranh chấp CPU hoặc bộ nhớ. Với phép đo nhạy, cần giữ môi trường ổn định, ghi cấu hình phần cứng và tránh chạy nhiều benchmark nặng đồng thời.

### 18.4. I/O và dữ liệu lớn hơn RAM

Nếu dataset lớn hơn RAM, phép đo có thể chủ yếu phản ánh đọc/ghi đĩa. Đây không phải lỗi nếu đó là workload cần đánh giá, nhưng phải phân biệt với phép đo thuật toán thuần CPU.

Có thể báo cáo riêng:

- Thời gian đọc đầu vào.
- Thời gian xử lý trong bộ nhớ.
- Thời gian ghi đầu ra.
- Số byte I/O và kích thước block.

## 19. Kiểm tra tính đúng đắn của dữ liệu và kết quả

Một benchmark nhanh nhưng xử lý sai dữ liệu không có giá trị.

Trước khi chạy:

- Kiểm tra số phần tử, miền giá trị và số khóa phân biệt.
- Kiểm tra thứ tự tăng/giảm nếu workload yêu cầu.
- Kiểm tra tham số phân phối và seed.
- Kiểm tra checksum hoặc hash của dataset.
- Kiểm tra dữ liệu không bị thay đổi ngoài dự kiến.

Sau khi chạy:

- Xác minh đầu ra đúng bằng oracle hoặc kiểm tra bất biến.
- Với sorting, kiểm tra thứ tự và bảo toàn đa tập phần tử.
- Với searching, kiểm tra chỉ số trả về hoặc xác nhận không tồn tại.
- Với hash table, kiểm tra mọi khóa có thể truy vấn lại đúng giá trị.
- Với graph algorithm, kiểm tra điều kiện cấu trúc hoặc kết quả tham chiếu trên đồ thị nhỏ.

Nếu bước kiểm tra tốn thời gian, đặt nó ngoài vùng đo nhưng không được bỏ qua.

## 20. Phân biệt kết quả trung bình thực nghiệm với phân tích average-case

Average-case analysis là phân tích toán học kỳ vọng của chi phí theo một phân phối đầu vào được xác định:

\[
\mathbb E_{X\sim\mathcal D}[T(X)].
\]

Trung bình của một số lần benchmark chỉ là ước lượng thực nghiệm cho kỳ vọng đó. Độ tin cậy phụ thuộc vào:

- Phân phối sinh dữ liệu có đúng với \(\mathcal D\) không.
- Số dataset độc lập có đủ không.
- Bộ sinh có sai lệch không.
- Cách đo có bị nhiễu hoặc thiên lệch không.
- Kích thước đầu vào có nằm trong miền cần kết luận không.

Nếu workload sản xuất có phân phối khác benchmark, trung bình thực nghiệm không đại diện cho workload sản xuất. Hãy dùng trace đã ẩn danh hoặc mô hình workload được xác định từ dữ liệu vận hành khi có thể.

## 21. Chọn workload theo câu hỏi cần trả lời

Một số mục tiêu và workload tương ứng:

| Câu hỏi | Workload phù hợp |
|---|---|
| Hiệu năng phổ biến trên dữ liệu không có cấu trúc đặc biệt | Nhiều seed ngẫu nhiên và nhiều kích thước |
| Thuật toán khai thác dữ liệu gần có thứ tự không? | Tăng dần, giảm dần, ít nghịch thế, run dài |
| Có nhạy với khóa trùng không? | Cardinality thấp, phân phối đều và lệch |
| Có thể bị đầu vào xấu làm suy biến không? | Mẫu đối kháng gắn với cơ chế cài đặt |
| Truy vấn nóng có cải thiện cache không? | Phân phối truy vấn lệch và truy cập lặp |
| Thuật toán đồ thị phụ thuộc hình dạng không? | Path, star, grid, dense, sparse, scale-free |
| Hiệu năng có mở rộng theo \(n\) không? | Dãy kích thước tăng theo cấp số nhân |

Không nên tạo dữ liệu đối kháng rồi dùng nó làm ước lượng hiệu năng trung bình. Cũng không nên chỉ dùng dữ liệu ngẫu nhiên để khẳng định thuật toán có bảo đảm worst-case.

## 22. Ví dụ thiết kế một thí nghiệm sắp xếp

Mục tiêu: so sánh ba cài đặt sorting trên dữ liệu có nhiều dạng cấu trúc.

**Bước 1 — Xác định thuật toán.** Chọn insertion sort, quicksort với pivot đầu tiên và mergesort. Ghi rõ cách xử lý khóa bằng nhau và ngưỡng chuyển thuật toán nếu có.

**Bước 2 — Xác định kích thước.** Chọn một dãy \(n\) tăng dần theo hệ số 2, bắt đầu từ kích thước đủ lớn để chi phí đo ổn định và kết thúc trước khi vượt giới hạn bộ nhớ.

**Bước 3 — Xác định workload.**

- Hoán vị ngẫu nhiên của khóa phân biệt.
- Mảng tăng dần.
- Mảng giảm dần.
- Mảng có một tỷ lệ nhỏ phép đổi chỗ.
- Mảng có 10 khóa khác nhau, lấy mẫu đều.
- Mảng Zipf với hai mức độ lệch.
- Mẫu được tạo riêng để kiểm tra pivot cố định.

**Bước 4 — Tạo dataset.** Dùng seed cố định và lưu cấu hình. Với mỗi tổ hợp \(n\) và workload, tạo nhiều dataset độc lập.

**Bước 5 — Đo.** Sinh dữ liệu và sao chép ngoài vùng đo. Đảo thứ tự chạy các thuật toán. Chạy warm-up khi phù hợp, sau đó ghi thời gian và bộ nhớ.

**Bước 6 — Kiểm tra.** Xác minh kết quả sau mỗi lần chạy. Nếu thuật toán làm thay đổi mảng, khôi phục từ bản gốc trước lần chạy tiếp theo.

**Bước 7 — Báo cáo.** Trình bày median, p95, độ biến thiên, số seed, kích thước, loại workload và phiên bản cài đặt. Vẽ thời gian theo \(n\) cho từng workload, không gộp tất cả vào một đường duy nhất.

Kết quả có thể cho thấy quicksort nhanh trên dữ liệu ngẫu nhiên nhưng suy biến trên mảng tăng dần; insertion sort có thể rất tốt trên dữ liệu gần có thứ tự; mergesort ổn định hơn giữa các loại dữ liệu nhưng cần bộ nhớ phụ. Kết luận phải dựa trên số liệu thực tế của các cài đặt đã đo.

## 23. Cách đọc và trình bày kết quả

Một bảng benchmark nên có tối thiểu:

| Trường | Ví dụ nội dung |
|---|---|
| Algorithm | Tên và biến thể |
| Input family | random-permutation, ascending, Zipf, adversarial |
| \(n\) | Số phần tử |
| Domain \(U\) | Kích thước miền khóa |
| Parameters | Tỷ lệ đổi chỗ, Zipf \(s\), load factor... |
| Seed | Seed hoặc mã dataset |
| Repetitions | Số lần đo |
| Time | Median và phân vị đã chọn |
| Memory | Peak auxiliary memory hoặc RSS |
| Correctness | PASS/FAIL |
| Environment | CPU, RAM, OS, compiler/runtime |

Khi vẽ biểu đồ:

- Dùng trục log khi kích thước trải qua nhiều bậc.
- Giữ cùng đơn vị và cách tổng hợp giữa các thuật toán.
- Ghi số mẫu và khoảng biến thiên.
- Tách workload bằng màu hoặc biểu đồ riêng, có chú giải rõ.
- Không cắt trục theo cách làm phóng đại chênh lệch.
- Không nối các điểm nếu chúng thuộc các phân phối hoặc cấu hình khác nhau.

### 23.1. So sánh bằng tỷ số

Nếu hai thuật toán \(A\) và \(B\) chạy trên cùng dataset, tỷ số:

\[
R=\frac{T_A}{T_B}
\]

giúp diễn giải mức nhanh/chậm tương đối. \(R<1\) nghĩa là \(A\) nhanh hơn trong phép đo đó; \(R>1\) nghĩa là \(B\) nhanh hơn.

Với nhiều workload, cần báo cáo tỷ số theo từng workload hoặc dùng cách tổng hợp phù hợp. Trung bình cộng của các tỷ số có thể bị chi phối bởi outlier; trung bình nhân thường phù hợp hơn khi tổng hợp các hệ số tốc độ độc lập theo thang tỷ lệ.

## 24. Các sai lầm phổ biến khi tạo và đo dữ liệu

- **Chỉ dùng một dataset ngẫu nhiên.** Một seed có thể tạo trường hợp dễ hoặc khó bất thường.
- **Không ghi miền giá trị.** Hai mảng đều ngẫu nhiên nhưng cardinality khác nhau có hành vi khác.
- **Nhầm hoán vị với mẫu có lặp.** Hai workload này có phân phối khóa khác nhau.
- **Gọi dữ liệu là gần sắp xếp mà không định nghĩa.** Hãy ghi số nghịch thế, số phép đổi chỗ hoặc run.
- **Dùng dữ liệu tăng dần làm đại diện cho mọi đầu vào.** Nó chỉ là một họ workload.
- **Dùng một đầu vào xấu để ước lượng average-case.** Worst-case và kỳ vọng theo phân phối là hai câu hỏi khác nhau.
- **Sinh lại dữ liệu trong vùng đo.** Thời gian generator có thể lấn át thuật toán.
- **Chạy lặp trên đầu vào đã bị biến đổi.** Những lần sau có thể đo một workload khác.
- **Không đảo thứ tự thuật toán.** Nhiệt độ và tải hệ thống có thể tạo thiên lệch.
- **Chỉ báo cáo lần chạy nhanh nhất.** Giá trị nhỏ nhất thường che giấu biến thiên.
- **Bỏ qua kiểm tra đúng đắn.** Một kết quả nhanh nhưng sai không phải kết quả benchmark hợp lệ.
- **Không kiểm tra bộ sinh.** Modulo bias hoặc tham số sai làm phân phối lệch khỏi mục tiêu.
- **Đánh đồng skew và collision.** Tần suất khóa và chất lượng hàm băm là hai yếu tố riêng.
- **Không mô tả đối thủ.** Một mẫu đối kháng chỉ có ý nghĩa khi nói rõ nó khai thác giả định nào.
- **Ngoại suy quá xa.** Xu hướng ở kích thước nhỏ có thể thay đổi khi cache, RAM hoặc I/O trở thành nút thắt.

## 25. Quy trình thực nghiệm có thể tái lập

Trước khi chạy benchmark, hãy lập một bản mô tả ngắn gồm:

1. Câu hỏi cần trả lời và giả thuyết.
2. Thuật toán, phiên bản và cấu hình.
3. Kích thước \(n\) và miền giá trị \(U\).
4. Họ dữ liệu: ngẫu nhiên, có thứ tự, lệch hoặc đối kháng.
5. Tham số phân phối, mức độ trùng lặp và cấu trúc thứ tự.
6. Bộ sinh, PRNG, seed và checksum dataset.
7. Số lần chạy, warm-up và thứ tự thực thi.
8. Vùng được tính giờ và cách xử lý bản sao đầu vào.
9. Chỉ số thời gian, bộ nhớ, I/O và tính đúng đắn.
10. Môi trường phần cứng, hệ điều hành, compiler/runtime.
11. Thống kê sẽ báo cáo và cách biểu diễn biểu đồ.
12. Giới hạn của kết luận và workload chưa được thử.

Giữ cấu hình và dataset để người khác có thể chạy lại. Nếu dữ liệu có thông tin nhạy cảm, chỉ lưu dữ liệu đã ẩn danh hoặc bộ sinh tổng hợp có cùng đặc tính thống kê.

## 26. Bài tập tự kiểm tra

**Câu 1.** Hoán vị ngẫu nhiên của \(n\) khóa phân biệt có đồng nghĩa với dữ liệu lấy mẫu có lặp từ miền \(U\) không?

**Đáp án:** Không. Hoán vị chứa mỗi khóa đúng một lần; lấy mẫu có lặp có thể tạo nhiều phần tử giống nhau và phụ thuộc vào \(U\).

**Câu 2.** Vì sao cần ghi seed khi sinh dữ liệu ngẫu nhiên?

**Đáp án:** Để tái tạo chính xác dataset và kiểm tra lại kết quả thực nghiệm.

**Câu 3.** Với insertion sort, dữ liệu tăng dần và giảm dần khác nhau thế nào?

**Đáp án:** Tăng dần cần \(\Theta(n)\) công việc; giảm dần với khóa phân biệt có \(\Theta(n^2)\) phép dịch chuyển.

**Câu 4.** Phân phối Zipf mô tả đặc điểm gì?

**Đáp án:** Tần suất giảm theo thứ hạng, tạo một số ít khóa rất phổ biến và nhiều khóa hiếm.

**Câu 5.** Vì sao dữ liệu lệch không nhất thiết tạo collision trong bảng băm?

**Đáp án:** Skew mô tả tần suất sử dụng khóa; collision mô tả nhiều khóa khác nhau ánh xạ vào cùng vị trí.

**Câu 6.** Quicksort chọn phần tử đầu làm pivot có thể suy biến thế nào trên mảng tăng dần?

**Đáp án:** Mỗi lần phân hoạch tạo một bài toán con gần kích thước \(n-1\), dẫn đến truy hồi \(T(n)=T(n-1)+\Theta(n)\) và thời gian \(\Theta(n^2)\).

**Câu 7.** Vì sao không nên đo thời gian tạo dữ liệu chung với thời gian sorting khi mục tiêu là so sánh thuật toán sắp xếp?

**Đáp án:** Vì chi phí generator có thể che khuất hoặc làm sai lệch thời gian của thao tác sorting; hai phần cần đo riêng.

**Câu 8.** Nếu thuật toán thay đổi mảng đầu vào, cần làm gì giữa các lần đo?

**Đáp án:** Khôi phục hoặc tạo bản sao mới từ dataset gốc để mọi lần chạy nhận cùng workload.

**Câu 9.** Trung vị và p95 trả lời hai câu hỏi nào?

**Đáp án:** Trung vị mô tả lần chạy điển hình; p95 mô tả ngưỡng mà 95% phép đo không vượt qua, hữu ích khi quan tâm độ trễ đuôi.

**Câu 10.** Benchmark trên dữ liệu ngẫu nhiên có chứng minh thuật toán có worst-case tốt không?

**Đáp án:** Không. Cần phân tích worst-case hoặc xây dựng workload đối kháng phù hợp với thuật toán.

---

Dữ liệu ngẫu nhiên, dữ liệu có thứ tự, dữ liệu lệch và dữ liệu đối kháng kiểm tra những khía cạnh khác nhau của một thuật toán. Một benchmark có ý nghĩa phải mô tả miền giá trị, thứ tự, tần suất, cấu trúc và cách sinh dữ liệu; dùng seed để tái lập; tách chi phí tạo dữ liệu khỏi vùng đo; khôi phục đầu vào giữa các lần chạy; và báo cáo cả độ biến thiên lẫn tài nguyên sử dụng. Kết quả thực nghiệm chỉ hỗ trợ kết luận trong các workload đã thử. Muốn đánh giá đầy đủ, cần kết hợp dữ liệu đại diện cho hoạt động thường ngày với các trường hợp biên và đối kháng, đồng thời đối chiếu với phân tích lý thuyết.
