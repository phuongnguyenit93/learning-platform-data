# Phân tích nhiều tham số và các miền mà mỗi thuật toán có lợi

Một bài toán thực tế thường không được mô tả đầy đủ chỉ bằng số phần tử n. Hiệu năng của thuật toán có thể còn phụ thuộc vào số cạnh của đồ thị, miền giá trị của khóa, số truy vấn, số phần tử khác không, độ dài bit của dữ liệu, dung lượng bộ nhớ hoặc số bộ xử lý. Khi bỏ qua những đại lượng này, một kết luận như “thuật toán A nhanh hơn thuật toán B” có thể chỉ đúng trên một phần miền đầu vào.

Ví dụ, duyệt đồ thị bằng danh sách kề có thời gian O(V+E), còn duyệt bằng ma trận kề có thời gian O(V^2). Với đồ thị thưa, E gần tuyến tính theo V nên danh sách kề thường tiết kiệm cả thời gian lẫn bộ nhớ. Với đồ thị dày, E có bậc V^2 nên hai cách có cùng bậc thời gian, và ma trận có thể phù hợp hơn khi cần kiểm tra cạnh liên tục. Tương tự, counting sort có thể nhanh hơn comparison sort khi miền khóa nhỏ, nhưng có thể lãng phí bộ nhớ nếu miền khóa rất lớn.

Phân tích nhiều tham số mô tả chi phí bằng hàm của nhiều biến, xác định quan hệ giữa các biến, rồi chia không gian đầu vào thành những miền mà mỗi thuật toán có lợi. Mục tiêu không phải tìm một thuật toán thắng trong mọi trường hợp, mà là hiểu rõ điều kiện để lựa chọn có căn cứ.

Bài học thuộc chương **Tham số và dữ liệu** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện các tham số độc lập hoặc phụ thuộc mô tả một đầu vào.
- Viết và diễn giải độ phức tạp theo nhiều biến.
- So sánh hai hàm chi phí và xác định miền mà mỗi thuật toán có lợi.
- Phân tích các ví dụ đồ thị thưa/dày, sắp xếp theo miền khóa và tìm kiếm nhiều truy vấn.
- Tách chi phí thời gian, bộ nhớ, bit, I/O và song song.
- Thiết kế benchmark theo nhiều chiều đầu vào và tránh kết luận từ một kích thước duy nhất.

## 1. Vì sao một tham số n thường chưa đủ?

n thường biểu diễn số lượng phần tử, nhưng hai đầu vào có cùng n vẫn có thể có cấu trúc và chi phí xử lý rất khác nhau.

Ví dụ:

- Hai đồ thị có cùng V đỉnh nhưng một đồ thị có E = V-1 cạnh, đồ thị kia có E gần V(V-1)/2 cạnh.
- Hai mảng có cùng n phần tử nhưng khóa của mảng thứ nhất nằm trong miền 0 đến 100, còn khóa của mảng thứ hai là số nguyên 64 bit trải trên miền rất lớn.
- Hai hệ thống có cùng n bản ghi nhưng số truy vấn q khác nhau nhiều lần.
- Hai ma trận cùng kích thước nhưng một ma trận có gần như mọi phần tử khác 0, ma trận kia chỉ có vài phần tử khác 0.
- Hai số nguyên có cùng giá trị về mặt toán học có thể có biểu diễn với số bit khác nhau nếu định dạng lưu trữ khác nhau.

Do đó, thời gian có thể là T(V,E), T(n,K), T(n,q), T(r,c,z) hoặc T(N,M,B), thay vì chỉ T(n). Bộ nhớ cũng có thể phụ thuộc vào các tham số khác nhau với thời gian.

### Cùng n, khác miền đầu vào

Giả sử hai đồ thị đều có 10.000 đỉnh. Nếu đồ thị thứ nhất có khoảng 10.000 cạnh, việc quét danh sách kề gần tuyến tính theo số đỉnh. Nếu đồ thị thứ hai có hàng chục triệu cạnh, thuật toán phải xử lý lượng cạnh lớn hơn nhiều. Chỉ ghi “V = 10.000” không đủ để dự đoán công việc.

Một tham số phụ không phải chi tiết trang trí. Nó có thể quyết định thuật toán nào phù hợp, cấu trúc dữ liệu nào tiết kiệm bộ nhớ và tài nguyên nào trở thành nút thắt.

## 2. Xác định các tham số của đầu vào

Trước khi lập công thức, hãy mô tả đầu vào và liệt kê các đại lượng có thể ảnh hưởng đến chi phí.

### 2.1. Tham số về số lượng và cấu trúc

Một số tham số thường gặp:

| Bài toán hoặc dữ liệu | Tham số | Ý nghĩa |
| --- | --- | --- |
| Đồ thị | V, E | Số đỉnh và số cạnh |
| Mảng khóa | n, K | Số phần tử và kích thước miền khóa |
| Tìm kiếm | n, q | Số phần tử và số truy vấn |
| Ma trận | r, c, z | Số hàng, số cột và số phần tử khác 0 |
| Chuỗi | n, m, sigma | Độ dài văn bản, độ dài mẫu và kích thước bảng chữ cái |
| Số nguyên | w | Số bit cần biểu diễn một giá trị |
| External-memory | N, M, B | Số phần tử, sức chứa RAM và kích thước khối I/O |
| Tính toán song song | W, D, P | Work, span và số bộ xử lý |

Không phải lúc nào cũng cần giữ tất cả tham số. Chỉ giữ những biến có thể làm thay đổi thời gian, bộ nhớ hoặc miền áp dụng của thuật toán.

### 2.2. Tham số độc lập và quan hệ ràng buộc

Các tham số có thể độc lập hoặc bị ràng buộc bởi cấu trúc dữ liệu.

Với đồ thị đơn vô hướng không có khuyên:

~~~text
0 <= E <= V(V - 1)/2
~~~

Với đồ thị có hướng không có khuyên, E <= V(V-1). Với mảng có n khóa nguyên thuộc miền K giá trị, số phần tử không vượt quá n nhưng K có thể nhỏ hơn, bằng hoặc lớn hơn n. Với ma trận r x c có z phần tử khác 0:

~~~text
0 <= z <= r*c
~~~

Quan hệ ràng buộc quyết định miền hợp lệ của các biến. Khi so sánh hàm chi phí, không được coi các biến bị ràng buộc là hoàn toàn độc lập.

### 2.3. Kích thước đầu vào và kích thước tham số

Cần phân biệt số phần tử với số bit dùng để mã hóa phần tử. Nếu có n số nguyên, mỗi số dài tối đa w bit, độ dài dữ liệu thô có thể tỷ lệ với n*w bit. Trong mô hình word-RAM, mỗi số có thể nằm trong một từ nếu w không vượt quá độ dài từ được giả định; trong mô hình bit, chi phí phép toán còn phụ thuộc w.

Một thuật toán có O(n) phép toán từ máy vì vậy không nhất thiết có O(n) thời gian bit. Hãy nêu rõ đơn vị kích thước mà phân tích đang sử dụng.

## 3. Độ phức tạp theo nhiều biến

Thay vì viết T(n), ta có thể viết T(n,k), T(V,E) hoặc T(n,q). Mỗi biến biểu diễn một chiều thay đổi của đầu vào.

Ví dụ:

~~~text
Duyệt đồ thị bằng danh sách kề: T(V,E) = Theta(V + E)
Duyệt đồ thị bằng ma trận kề:  T(V,E) = Theta(V^2)
Counting sort:                 T(n,K) = Theta(n + K)
Quét q truy vấn tuyến tính:    T(n,q) = Theta(n*q)
~~~

### 3.1. Ký hiệu tiệm cận nhiều biến

Phát biểu T(n,k) = O(f(n,k)) nghĩa là tồn tại hằng số c và một miền kích thước đủ lớn sao cho T(n,k) <= c*f(n,k) trên miền đó. Cần nêu miền hoặc quan hệ giữa các biến nếu điều đó ảnh hưởng đến kết luận.

Ví dụ, với 0 <= E <= V^2, ta có V+E = O(V^2). Nhưng nói T(V,E) = Theta(V+E) vẫn giữ thông tin tốt hơn O(V^2), đặc biệt khi E rất nhỏ so với V^2.

Nếu E = Theta(V), thì V+E = Theta(V). Nếu E = Theta(V^2), thì V+E = Theta(V^2). Cùng một công thức nhiều biến có thể rút gọn thành các bậc khác nhau trên những miền khác nhau.

### 3.2. Cận phải đúng trên miền đang xét

Một cận tiệm cận nhiều biến cần được hiểu trên miền hợp lệ. Chẳng hạn, nếu V >= 1 và E >= 0, V+E luôn là biểu thức tự nhiên cho duyệt danh sách kề. Nếu chỉ xét đồ thị liên thông, E >= V-1, nên V+E = Theta(E) với V >= 2. Nếu xét đồ thị bất kỳ, không thể tự ý thay V+E bằng Theta(E), vì đồ thị có thể có rất nhiều đỉnh cô lập.

### 3.3. Không xóa tham số chỉ vì một biến thường lớn hơn

Nếu trong một họ đầu vào ta có K <= n, thì n+K = Theta(n) trên họ đó. Nhưng nếu không có ràng buộc K <= n, việc bỏ K có thể che mất chi phí khởi tạo mảng đếm. Tương tự, V+E không thể luôn rút gọn thành E nếu đồ thị có thể có đỉnh cô lập.

Quy tắc thực hành: giữ biểu thức nhiều biến càng lâu càng tốt; chỉ rút gọn sau khi đã nêu rõ miền đầu vào hoặc quan hệ giữa các biến.

## 4. So sánh hàm chi phí và tìm miền có lợi

Giả sử hai thuật toán giải cùng một bài toán và cùng thỏa mãn yêu cầu đúng. Gọi T_A(x) và T_B(x) là chi phí của chúng theo bộ tham số x. Thuật toán A có lợi về tài nguyên đang xét trên miền mà:

~~~text
T_A(x) < T_B(x)
~~~

Để xác định miền này, ta có thể:

1. Viết chi phí của từng thuật toán theo cùng một mô hình và cùng đơn vị.
2. Đặt hai biểu thức bằng nhau để tìm đường biên hoặc điểm giao.
3. Xét dấu hiệu của hiệu T_A - T_B ở hai phía của đường biên.
4. Kiểm tra miền có thỏa các ràng buộc của đầu vào hay không.
5. Tính thêm bộ nhớ và các chi phí khác nếu chúng ảnh hưởng đến quyết định.

### Ví dụ tổng quát

Nếu:

~~~text
T_A(n,k) = n + k
T_B(n,k) = n*log_2(n)
~~~

thì đường biên theo mô hình này thỏa n+k = n log_2(n), tức k = n(log_2(n)-1). A có lợi về thời gian ở phía dưới đường biên, còn B có lợi ở phía trên. Đây là so sánh bậc tăng trưởng; hệ số hằng và chi phí khởi tạo có thể làm điểm giao thực tế khác đi.

### Bậc tiệm cận và điểm giao thực tế

Nếu T_A = Theta(f) và T_B = Theta(g), ta có thể so sánh bậc khi các tham số tiến đến vô hạn theo miền đã nêu. Nhưng ký hiệu Theta không cho biết hằng số. Với dữ liệu vừa phải, một thuật toán có bậc tiệm cận tốt hơn vẫn có thể chậm hơn do chi phí khởi tạo, cấp phát, cache hoặc nhánh.

Vì vậy, cần phân biệt:

- **Miền thắng theo mô hình tiệm cận:** nơi một hàm chi phí có bậc nhỏ hơn hàm kia.
- **Ngưỡng thực nghiệm:** nơi thời gian đo được của hai cài đặt đổi thứ tự trên một máy và workload cụ thể.

Không được dùng một điểm giao đo trên một máy để khẳng định một định lý tiệm cận cho mọi hệ thống.

## 5. Ví dụ 1: đồ thị thưa và đồ thị dày

Một đồ thị có V đỉnh và E cạnh. Độ dày của đồ thị có thể được mô tả bằng tỷ lệ giữa E và số cạnh tối đa có thể có. Với đồ thị đơn vô hướng, số cạnh tối đa là V(V-1)/2.

Với V >= 2, có thể định nghĩa mật độ cạnh rho = 2E/(V(V-1)). Đồ thị có rho nhỏ khi số cạnh ít so với số cạnh tối đa; nếu E = O(V), đồ thị thuộc miền thưa theo nghĩa thường dùng. Nếu rho bị chặn dưới bởi một hằng số dương khi V tăng, E = Theta(V^2) và đồ thị là dày.

### 5.1. Danh sách kề

Danh sách kề lưu các láng giềng của từng đỉnh. Tổng số mục láng giềng là 2E với đồ thị vô hướng và E với đồ thị có hướng.

- Bộ nhớ: Theta(V+E).
- Duyệt BFS hoặc DFS toàn đồ thị (duyệt mọi thành phần liên thông): Theta(V+E), nếu mỗi đỉnh và mỗi cạnh được xử lý số lần hằng. Nếu chỉ duyệt từ một nguồn, chi phí phụ thuộc số đỉnh và cạnh thực sự đạt tới.
- Liệt kê láng giềng của một đỉnh u: Theta(deg(u)).
- Kiểm tra có cạnh (u,v) hay không: thường cần quét danh sách của u, hoặc dùng cấu trúc phụ nếu cần truy vấn nhanh.

Danh sách kề phù hợp với đồ thị thưa, nơi E nhỏ so với V^2. Nó không phải lưu những cặp đỉnh không có cạnh.

### 5.2. Ma trận kề

Ma trận kề dùng V x V ô để ghi có cạnh giữa từng cặp đỉnh hay không.

- Bộ nhớ: Theta(V^2).
- Duyệt toàn bộ láng giềng của một đỉnh: Theta(V), vì phải kiểm tra cả hàng.
- BFS hoặc DFS quét ma trận: Theta(V^2).
- Kiểm tra cạnh (u,v): Theta(1) bằng một lần truy cập ô.

Ma trận kề phù hợp khi đồ thị dày hoặc ứng dụng liên tục hỏi có cạnh giữa hai đỉnh hay không. Với đồ thị rất thưa, phần lớn ô ma trận chứa giá trị “không có cạnh” nhưng vẫn chiếm bộ nhớ.

### 5.3. Miền nào có lợi?

| Miền đồ thị | Danh sách kề | Ma trận kề |
| --- | --- | --- |
| E = O(V) | BFS/DFS Theta(V), bộ nhớ Theta(V) | BFS/DFS Theta(V^2), bộ nhớ Theta(V^2) |
| E = Theta(V^2) | BFS/DFS Theta(V^2), bộ nhớ Theta(V^2) | BFS/DFS Theta(V^2), bộ nhớ Theta(V^2) |
| Truy vấn cạnh rất thường xuyên | Cần tìm trong danh sách hoặc thêm chỉ mục | Kiểm tra Theta(1) |

Với đồ thị thưa, danh sách kề thường có lợi rõ rệt. Với đồ thị dày, hai biểu diễn có cùng bậc thời gian duyệt; ma trận có lợi cho truy vấn cạnh hằng số, còn danh sách kề có thể tiết kiệm hằng số bộ nhớ nếu đồ thị không quá dày.

### 5.4. Dijkstra trên đồ thị thưa và dày

Với trọng số không âm, Dijkstra có thể cài bằng hàng đợi ưu tiên dạng binary heap trên danh sách kề với thời gian O((V+E) log V). Một cách cài khác dùng ma trận kề và quét tuyến tính để chọn đỉnh chưa xử lý có khoảng cách nhỏ nhất, tốn O(V^2).

- Nếu E = O(V), bản binary heap có thời gian O(V log V), thường có lợi cho đồ thị thưa.
- Nếu E = Theta(V^2), bản binary heap có cận O(V^2 log V), còn bản ma trận có O(V^2), nên bản ma trận có bậc tốt hơn trong mô hình cài đặt này.

Đây là so sánh hai cách cài đặt cụ thể. Các cấu trúc hàng đợi ưu tiên khác, chẳng hạn Fibonacci heap trong mô hình phù hợp, cho cận khác; vì vậy phải ghi rõ cấu trúc dữ liệu khi nêu độ phức tạp.

## 6. Ví dụ 2: sắp xếp theo số phần tử và miền khóa

Gọi n là số khóa cần sắp xếp và K là số giá trị nguyên có thể xuất hiện.

### 6.1. Comparison sort

Một thuật toán như mergesort hoặc heapsort có worst-case O(n log n) phép so sánh, không cần miền khóa nhỏ. Nó phù hợp với khóa tổng quát chỉ hỗ trợ phép so sánh.

### 6.2. Counting sort

Counting sort đếm số lần xuất hiện của từng giá trị trong miền khóa, sau đó dùng các số đếm để xác định vị trí đầu ra.

- Thời gian: O(n+K).
- Bộ nhớ phụ: O(K), ngoài vùng lưu đầu ra hoặc dữ liệu tùy cách cài đặt.
- Điều kiện: khóa ánh xạ được vào miền hữu hạn đã biết hoặc có thể cấp phát vùng đếm tương ứng.

Counting sort có lợi về thời gian tiệm cận so với comparison sort khi K = o(n log n), vì khi đó n+K = o(n log n). Nếu K = Theta(n log n), hai biểu thức cùng bậc n log n; nếu K lớn hơn nhiều n log n, chi phí khởi tạo và quét miền đếm có thể làm counting sort kém phù hợp.

Ngay cả khi K = o(n log n), bộ nhớ O(K) có thể không khả thi nếu K quá lớn so với RAM thực tế. Một thuật toán không chỉ được chọn theo thời gian.

### 6.3. Radix sort và độ dài biểu diễn

Nếu khóa là số nguyên w bit và xử lý b bit mỗi lượt, số lượt chữ số là d = ceil(w/b). Một dạng radix sort có thể có thời gian O(d(n + 2^b)) và bộ nhớ phụ O(n + 2^b), tùy cách triển khai và cơ số.

Tham số w và b làm rõ đánh đổi: b lớn giảm số lượt d nhưng làm bảng đếm 2^b lớn hơn; b nhỏ giảm bộ nhớ bảng nhưng tăng số lượt. Khi khóa chỉ có một từ máy cố định, w có thể xem là hằng trong một mô hình; khi độ dài khóa tăng theo đầu vào, không được bỏ w.

### 6.4. Bảng chọn nhanh

| Điều kiện | Lựa chọn thường phù hợp | Lý do chính |
| --- | --- | --- |
| Khóa tổng quát, miền không giới hạn | Comparison sort | Không cần mảng đếm theo miền khóa |
| K = O(n) và đủ bộ nhớ | Counting sort | O(n+K) = O(n) |
| Khóa số nguyên có biểu diễn w bit | Radix sort có thể phù hợp | Chi phí phụ thuộc số lượt chữ số và cơ số |
| K rất lớn so với n | Comparison sort thường phù hợp hơn | Tránh khởi tạo và quét miền đếm lớn |

## 7. Ví dụ 3: tìm kiếm với nhiều truy vấn

Giả sử có mảng n phần tử chưa được sắp xếp và cần trả lời q truy vấn tìm khóa. Lựa chọn tốt phụ thuộc vào cả n và q, cũng như việc dữ liệu có được phép tiền xử lý hay không.

### 7.1. Quét tuyến tính từng truy vấn

Mỗi truy vấn quét tối đa n phần tử:

~~~text
T_linear(n,q) = O(n*q)
~~~

Cách này không cần sắp xếp trước và có thể dừng sớm nếu tìm thấy khóa. Nó phù hợp khi q nhỏ, mảng thay đổi thường xuyên hoặc chỉ cần một vài truy vấn.

### 7.2. Sắp xếp một lần rồi tìm nhị phân

Nếu dữ liệu ổn định và có thể tiền xử lý, ta sắp xếp mảng một lần với O(n log n), sau đó mỗi truy vấn dùng binary search O(log n):

~~~text
T_sorted(n,q) = O(n log n + q log n)
~~~

Cách này thường có lợi khi q đủ lớn để bù chi phí sắp xếp. So sánh hai biểu thức:

~~~text
n*q  versus  n*log(n) + q*log(n)
~~~

Nếu dùng log cơ số 2 trong mô hình đếm phép toán, điểm giao của hai biểu thức thỏa q*n = n*log_2(n) + q*log_2(n), hay q = n*log_2(n)/(n-log_2(n)). Với n lớn, ngưỡng này có bậc Theta(log n). Nếu q nhỏ hơn đáng kể log n, quét trực tiếp thường ít công việc hơn theo mô hình này; nếu q lớn hơn đáng kể log n, tiền xử lý sắp xếp có thể có lợi. Điểm giao thực tế phụ thuộc hằng số, chi phí di chuyển dữ liệu và việc có cần giữ thứ tự ban đầu hay không.

### 7.3. Dữ liệu thay đổi

Nếu mỗi lần cập nhật phần tử lại phải duy trì mảng đã sắp xếp, chi phí cập nhật cũng cần được tính. Một lựa chọn có thể tốt cho q truy vấn trên dữ liệu tĩnh nhưng kém phù hợp khi có nhiều thao tác chèn, xóa hoặc sửa khóa.

Nếu dùng hash table, thời gian xây dựng thường O(n) kỳ vọng và truy vấn thường O(1) kỳ vọng trong mô hình băm phù hợp, nhưng cần bộ nhớ bổ sung và phải nêu giả định về hàm băm, tải bảng và xử lý va chạm. Không thể coi O(1) kỳ vọng là bảo đảm worst-case cho mọi bảng băm.

## 8. Ví dụ 4: ma trận dày và ma trận thưa

Với ma trận A có r hàng và c cột, gọi z là số phần tử khác 0. Ta có 0 <= z <= r*c.

### 8.1. Lưu trữ dày

Lưu toàn bộ ma trận cần Theta(r*c) ô. Nhân ma trận với vector có c phần tử cần Theta(r*c) phép nhân-cộng nếu duyệt toàn bộ ô, kể cả những ô bằng 0.

### 8.2. Lưu trữ thưa

Một biểu diễn thưa chỉ lưu tọa độ và giá trị của z phần tử khác 0. Bộ nhớ lưu dữ liệu tỷ lệ Theta(z), cộng chỉ mục hoặc metadata của biểu diễn.

Nhân ma trận thưa với vector có thể thực hiện bằng cách khởi tạo vector đầu ra r phần tử rồi duyệt từng phần tử khác 0 và cập nhật hàng tương ứng. Thời gian là O(r+z) nếu truy cập vector và cập nhật đầu ra có chi phí hằng số trong mô hình RAM.

### 8.3. Miền có lợi

- Nếu z = Theta(r*c), biểu diễn thưa không giảm bậc bộ nhớ và có thể thêm chi phí chỉ mục; biểu diễn dày thường đơn giản và có locality tốt.
- Nếu z = o(r*c), biểu diễn thưa có thể giảm đáng kể bộ nhớ và số phép toán vì không duyệt các số 0.
- Nếu ma trận thay đổi liên tục, cần tính thêm chi phí cập nhật cấu trúc thưa và chi phí duy trì chỉ mục.

Số phần tử khác 0 là tham số quyết định. Chỉ nói ma trận có kích thước r x c không đủ để chọn thuật toán hoặc biểu diễn.

## 9. Ví dụ 5: xử lý chuỗi và độ dài mẫu

Cho văn bản độ dài n và mẫu độ dài m, với 1 <= m <= n. Thuật toán tìm mẫu trực tiếp có thể thử mọi vị trí bắt đầu và so sánh tối đa m ký tự tại mỗi vị trí, nên worst-case là O((n-m+1)m), thường viết O(nm).

Thuật toán KMP tiền xử lý mẫu trong O(m), sau đó quét văn bản trong O(n), tổng O(n+m).

| Miền | Tìm trực tiếp | KMP |
| --- | --- | --- |
| m nhỏ và chỉ một truy vấn | Có thể đơn giản, chi phí thực tế thấp | Tiền xử lý có thể không đáng kể hoặc chưa cần |
| n và m cùng tăng | Worst-case O(nm) | O(n+m) |
| Cần bảo đảm worst-case tuyến tính | Không bảo đảm | Có bảo đảm O(n+m) |

Nếu tìm nhiều mẫu trong cùng văn bản, số mẫu và tổng độ dài mẫu trở thành tham số. Khi đó có thể cần thuật toán nhiều mẫu như Aho-Corasick; không thể suy ra lựa chọn tốt chỉ từ n.

## 10. Tham số bit và phép toán số học

Trong bài toán số học, kích thước đầu vào nên tính theo số bit chứ không chỉ theo giá trị số.

Nếu một số nguyên x có độ dài bit w, phép cộng hai số w bit có thể thực hiện trong O(w) thời gian bit bằng cách xử lý từng bit và carry. Phép nhân số nguyên có các thuật toán với chi phí phụ thuộc w; mô hình tính toán và thuật toán nhân cụ thể quyết định bậc.

Một phép toán được xem là O(1) trong word-RAM chỉ khi các toán hạng nằm trong số từ máy được mô hình cho phép và phép toán đó được tính là nguyên thủy. Với số nguyên tùy ý dài, giả định này không còn đúng.

### Ví dụ: số phần tử và độ dài khóa

Giả sử có n số nguyên, mỗi số dài tối đa w bit. Nếu w cố định theo kiến trúc máy, một số có thể vừa trong một từ và việc so sánh có thể được xem là O(1) trong word-RAM. Nếu w tăng theo n, đọc, so sánh hoặc sao chép khóa có thể tốn O(w) bit operations. Khi đó chi phí sắp xếp theo phép so sánh khóa có thể cần thêm hệ số phụ thuộc w.

Hãy ghi rõ đang phân tích số lần so sánh khóa hay số bước bit để tránh trộn hai mô hình.

## 11. Tham số bộ nhớ ngoài: N, M và B

Khi dữ liệu không vừa trong RAM, số phép toán CPU có thể không còn phản ánh thời gian thực tế. Truyền dữ liệu giữa RAM và thiết bị lưu trữ thường đắt hơn nhiều so với xử lý một phần tử đã nằm trong RAM.

Mô hình external-memory dùng:

- N: tổng số phần tử dữ liệu.
- M: số phần tử có thể giữ trong bộ nhớ trong.
- B: số phần tử được truyền trong một khối I/O.

Quét tuần tự N phần tử cần Theta(1 + N/B) lần I/O trong mô hình truyền theo khối. Một thuật toán đọc từng phần tử từ vị trí ngẫu nhiên có thể gây gần N lần I/O nếu mỗi lần truy cập nằm trên một khối khác nhau.

Với external-memory comparison sorting, một cận I/O điển hình dưới điều kiện N >= M >= 2B là:

~~~text
Theta((N/B) * log_(M/B)(N/B)) I/Os
~~~

Cận này cho thấy thuật toán sắp xếp ngoài bộ nhớ nên tạo và trộn các run theo khối, tận dụng khả năng chứa M phần tử thay vì đọc ghi rời rạc từng phần tử. Khi chọn thuật toán, hãy xét N, M, B và kiểu truy cập; không chỉ xét số phép so sánh.

## 12. Tham số song song: W, D và P

Một thuật toán song song có ít nhất ba đại lượng cần phân biệt:

- W: work, tổng số thao tác nếu cộng công việc của mọi bộ xử lý.
- D: span, độ dài đường phụ thuộc dài nhất, hay số bước tối thiểu với số bộ xử lý không giới hạn trong mô hình lý tưởng.
- P: số bộ xử lý thực tế có sẵn.

Thời gian chạy T_P phải thỏa:

~~~text
T_P >= max(W/P, D)
~~~

W/P là giới hạn do tổng công việc; D là giới hạn do phụ thuộc tuần tự. Một thuật toán có work nhỏ nhưng span lớn có thể không tăng tốc tốt khi tăng P. Một thuật toán có span nhỏ nhưng work quá lớn có thể lãng phí tài nguyên.

### Ví dụ chia tổng mảng

Tính tổng n số có thể dùng cây reduction:

- Work: Theta(n), vì mỗi phần tử tham gia số phép cộng tuyến tính.
- Span: Theta(log n), vì các phép cộng được tổ chức thành cây cân bằng.
- Với P bộ xử lý, thời gian lý tưởng có cận dưới max(n/P, log n).

Khi P tăng vượt quá mức song song hữu ích, tốc độ không thể tăng vô hạn vì vẫn có giới hạn work và span. Giao tiếp, đồng bộ và phân phối dữ liệu còn làm thời gian thực tế lớn hơn.

## 13. Một trường hợp riêng: phân tích theo tham số nhỏ k

Trong phân tích thuật toán, đôi khi một tham số k nhỏ quyết định độ khó dù kích thước tổng thể n lớn. Đây là ý tưởng của parameterized complexity.

Một thuật toán được gọi là fixed-parameter tractable (FPT) theo k nếu thời gian có dạng:

~~~text
T(n,k) = f(k) * n^c
~~~

Trong đó c là hằng số không phụ thuộc k, còn f(k) chỉ phụ thuộc k. Với k cố định, thuật toán vẫn là đa thức theo n, dù f(k) có thể tăng nhanh.

Một dạng yếu hơn thường gặp là XP:

~~~text
T(n,k) = n^(f(k))
~~~

Ở XP, số mũ của n phụ thuộc k; vì vậy khi k tăng, bậc đa thức cũng có thể tăng.

### Ví dụ: Vertex Cover theo kích thước nghiệm k

Vertex Cover hỏi có thể chọn tối đa k đỉnh sao cho mỗi cạnh có ít nhất một đầu mút được chọn hay không. Một thuật toán nhánh đơn giản chọn một cạnh (u,v): mọi vertex cover phải chứa u hoặc v. Ta thử hai nhánh, mỗi nhánh giảm ngân sách k đi một đơn vị.

Cây tìm kiếm có nhiều nhất 2^k lá. Mỗi nút có thể tìm cạnh và cập nhật trạng thái trong thời gian đa thức theo V+E, nên một cận đơn giản là:

~~~text
T(V,E,k) = O(2^k * (V + E))
~~~

Đây là FPT theo k. Nếu chỉ ghi O(2^k(V+E)) rồi coi k là một phần của n, ta sẽ bỏ mất thông tin quan trọng rằng bài toán dễ xử lý khi nghiệm k nhỏ.

Phân tích nhiều tham số nói chung là biểu diễn chi phí theo mọi biến có ảnh hưởng. Parameterized complexity là một khung lý thuyết cụ thể tập trung vào việc tách tham số nhỏ k khỏi kích thước tổng n.

## 14. Đánh đổi giữa thời gian, bộ nhớ và các tài nguyên khác

Hai thuật toán không nhất thiết có một thứ tự tốt hơn duy nhất. Một thuật toán có thể nhanh hơn nhưng dùng nhiều bộ nhớ; thuật toán khác có thể chậm hơn nhưng đọc dữ liệu tuần tự và ít I/O hơn.

Ví dụ:

- Counting sort giảm thời gian khi K nhỏ nhưng cần vùng đếm tỷ lệ K.
- Ma trận kề cho phép kiểm tra cạnh O(1) nhưng cần O(V^2) bộ nhớ.
- Danh sách kề tiết kiệm bộ nhớ trên đồ thị thưa nhưng kiểm tra một cạnh riêng lẻ có thể cần tìm trong danh sách.
- Hash table có truy vấn kỳ vọng O(1) nhưng cần bộ nhớ phụ và phụ thuộc giả định băm.
- Thuật toán song song có thể giảm thời gian bằng cách dùng nhiều bộ xử lý, đổi lại work tổng thể hoặc chi phí giao tiếp có thể tăng.

### Pareto frontier

Nếu một phương án không tốt hơn phương án khác ở bất kỳ tài nguyên nào và còn tệ hơn ít nhất một tài nguyên, nó bị phương án kia trội hơn. Các phương án không bị trội tạo thành Pareto frontier.

Khi so sánh, có thể lập bảng:

| Phương án | Thời gian | Bộ nhớ | I/O | Điều kiện có lợi |
| --- | --- | --- | --- | --- |
| A | Thấp | Cao | Trung bình | RAM đủ lớn, ưu tiên độ trễ |
| B | Trung bình | Thấp | Thấp | Bộ nhớ hạn chế, dữ liệu tuần tự |
| C | Thấp khi P lớn | Trung bình | Phụ thuộc phân phối | Có nhiều bộ xử lý và dữ liệu chia được |

Các nhãn trong bảng chỉ là minh họa. Khi đánh giá một hệ thống thật, cần điền chi phí đo hoặc cận đã chứng minh cho workload cụ thể.

## 15. Cách xác định miền mà mỗi thuật toán có lợi

Một quy trình thực tế có thể thực hiện theo thứ tự sau:

1. **Xác định yêu cầu đúng:** đầu ra, tính ổn định, thứ tự, giới hạn độ trễ và điều kiện cập nhật dữ liệu.
2. **Mô tả đầu vào:** số lượng, cấu trúc, miền giá trị, mật độ, số truy vấn, độ dài bit và phân bố dữ liệu nếu có.
3. **Chọn mô hình:** RAM, bit, comparison, external-memory, streaming hoặc parallel.
4. **Viết hàm chi phí:** giữ lại các tham số có ảnh hưởng đến thời gian, bộ nhớ và I/O.
5. **So sánh cùng đơn vị:** không so số phép so sánh của một thuật toán với số lần I/O của thuật toán khác.
6. **Tìm đường biên:** giải phương trình chi phí bằng nhau hoặc tìm miền bất đẳng thức.
7. **Áp dụng ràng buộc:** loại các vùng tham số không thể xảy ra hoặc không đáp ứng giới hạn bộ nhớ.
8. **Đo thực nghiệm:** kiểm tra hằng số, chi phí khởi tạo, cache, phân bổ bộ nhớ và chi phí giao tiếp.
9. **Viết rõ kết luận:** thuật toán nào có lợi, trên miền nào, theo tài nguyên nào và dưới giả định nào.

### Ví dụ bảng quyết định tổng hợp

| Bài toán | Tham số quyết định | Phương án thường có lợi | Miền điển hình |
| --- | --- | --- | --- |
| Duyệt đồ thị | V, E | Danh sách kề | Đồ thị thưa |
| Kiểm tra cạnh liên tục | V, E, số truy vấn cạnh | Ma trận kề hoặc chỉ mục | Đồ thị dày hoặc truy vấn cạnh dày đặc |
| Sắp xếp khóa nguyên | n, K, w | Counting/radix sort | Miền khóa hoặc số lượt chữ số phù hợp |
| Nhiều truy vấn tìm kiếm | n, q | Tiền xử lý rồi tìm nhị phân hoặc băm | Dữ liệu ổn định, q đủ lớn |
| Nhân ma trận với vector | r, c, z | Biểu diễn thưa | z nhỏ so với r*c |
| Xử lý dữ liệu lớn hơn RAM | N, M, B | Thuật toán external-memory | N lớn, I/O là nút thắt |

Bảng chỉ là điểm khởi đầu. Cấu trúc cập nhật, tính ổn định, giới hạn độ trễ và yêu cầu bộ nhớ có thể thay đổi lựa chọn.

## 16. Thiết kế benchmark theo nhiều chiều

Một benchmark chỉ tăng n trong khi giữ mọi yếu tố khác cố định có thể bỏ qua đúng tham số quyết định thuật toán nào có lợi. Hãy thiết kế ma trận thí nghiệm theo các biến quan trọng.

### 16.1. Chọn trục thí nghiệm

Ví dụ với đồ thị, có thể giữ V cố định và thay đổi E từ O(V) đến Theta(V^2), sau đó lặp lại ở nhiều giá trị V. Với sắp xếp, thay đổi đồng thời n và K/n. Với tìm kiếm, thay đổi n và q, đồng thời đo riêng thời gian tiền xử lý.

| Bài toán | Trục nên thay đổi | Đại lượng nên đo |
| --- | --- | --- |
| Đồ thị | V, E/V hoặc mật độ cạnh | Thời gian duyệt, bộ nhớ, thời gian truy vấn cạnh |
| Sắp xếp | n, K/n, w | Thời gian, số phép so sánh, bộ nhớ phụ |
| Tìm kiếm | n, q, số lần cập nhật | Tổng thời gian, chi phí tiền xử lý, độ trễ truy vấn |
| Ma trận thưa | r, c, z/(r*c) | Thời gian phép nhân, bộ nhớ, chi phí cập nhật |
| External-memory | N, M, B | Số lần đọc/ghi khối, thời gian I/O |
| Song song | W, D, P | Thời gian, speedup, hiệu suất sử dụng bộ xử lý |

### 16.2. Giữ các yếu tố khác có kiểm soát

- Dùng cùng dữ liệu đầu vào khi so sánh hai cài đặt có thể áp dụng cho cùng workload.
- Ghi rõ seed nếu dữ liệu hoặc thuật toán có ngẫu nhiên.
- Tách chi phí tiền xử lý khỏi chi phí mỗi truy vấn; báo cáo cả tổng chi phí và chi phí sau tiền xử lý.
- Đo bộ nhớ đỉnh và bộ nhớ đã cấp phát, không chỉ số phần tử đang sử dụng.
- Lặp lại phép đo và báo cáo trung vị hoặc phân vị phù hợp nếu thời gian dao động.
- Không suy ra cận worst-case từ một tập mẫu ngẫu nhiên hữu hạn.

### 16.3. Tìm ngưỡng chuyển đổi thực tế

Nếu hai phương án có công thức tiệm cận khác nhau, benchmark có thể xác định ngưỡng kích thước mà hằng số thực tế làm thứ tự thời gian đổi chiều. Ngưỡng này chỉ có ý nghĩa với máy, trình biên dịch, thư viện, cấu trúc dữ liệu và workload đã đo.

Có thể dùng một bộ chọn thuật toán theo miền, chẳng hạn:

~~~text
if graph_density is low:
    use adjacency_list
else:
    use adjacency_matrix
~~~

Trong mã thực tế, ngưỡng không nhất thiết là một mật độ cố định cho mọi V. Hãy đo trên kích thước và kiểu truy vấn đại diện, rồi ghi lại điều kiện áp dụng.

## 17. Những lỗi thường gặp

- **Chỉ ghi T(n):** bỏ qua E, K, q, z, w, M, B hoặc P dù chúng quyết định chi phí.
- **Rút gọn quá sớm:** thay V+E bằng E khi đồ thị có thể có nhiều đỉnh cô lập.
- **So sánh ngoài miền hợp lệ:** coi E và V độc lập dù đồ thị đơn có E bị chặn bởi O(V^2).
- **Quên chi phí tiền xử lý:** so q lần binary search với q lần quét nhưng không tính thời gian sắp xếp ban đầu.
- **Chỉ so thời gian:** bỏ qua bộ nhớ O(K), O(V^2) hoặc chi phí I/O.
- **Nhầm mô hình:** dùng cận comparison sort để kết luận cho counting sort hoặc radix sort.
- **Bỏ độ dài bit:** xem số nguyên dài tùy ý là một từ máy có chi phí O(1).
- **Đồng nhất đồ thị thưa và dày:** chỉ dùng số đỉnh V để chọn biểu diễn mà không xét E.
- **Bỏ qua cập nhật:** dùng chi phí truy vấn của cấu trúc tĩnh cho workload có chèn và xóa thường xuyên.
- **Coi expected là worst-case:** dùng O(1) kỳ vọng của hash table như một bảo đảm tệ nhất.
- **Dùng điểm giao lý thuyết như ngưỡng thực tế:** bỏ qua hằng số, cache, cấp phát và chi phí khởi tạo.
- **Benchmark một chiều:** thay n nhưng giữ K, q hoặc mật độ ở một giá trị duy nhất rồi kết luận tổng quát.

## 18. Bài tập tự kiểm tra

### Bài 1: Đồ thị thưa và dày

Một đồ thị đơn vô hướng có V đỉnh. Hãy so sánh thời gian và bộ nhớ của danh sách kề và ma trận kề khi E = Theta(V) và khi E = Theta(V^2).

**Gợi ý trả lời:** danh sách kề dùng Theta(V+E) bộ nhớ và BFS/DFS Theta(V+E). Ma trận dùng Theta(V^2) bộ nhớ và duyệt Theta(V^2). Với E = Theta(V), danh sách kề có lợi rõ rệt. Với E = Theta(V^2), hai cách duyệt cùng bậc nhưng ma trận có truy vấn cạnh O(1).

### Bài 2: Sắp xếp theo K

Counting sort có thời gian O(n+K), comparison sort có O(n log n). Trên miền nào counting sort có bậc thời gian nhỏ hơn? Còn điều kiện nào ngoài thời gian cần kiểm tra?

**Gợi ý trả lời:** nếu K = o(n log n), n+K = o(n log n). Cần kiểm tra bộ nhớ O(K), khả năng ánh xạ khóa vào miền hữu hạn, chi phí khởi tạo mảng đếm và yêu cầu ổn định của kết quả.

### Bài 3: Số truy vấn

Mảng n phần tử chưa sắp xếp có q truy vấn tìm kiếm. So sánh q lần quét tuyến tính với sắp xếp một lần rồi tìm nhị phân.

**Gợi ý trả lời:** hai cận là O(nq) và O(n log n + q log n). Với n lớn và dữ liệu tĩnh, điểm giao theo bậc nằm quanh q = Theta(log n). Cần tính chi phí cập nhật nếu dữ liệu thay đổi.

### Bài 4: Ma trận thưa

Ma trận r x c có z phần tử khác 0. Khi nào biểu diễn thưa có lợi cho phép nhân ma trận với vector?

**Gợi ý trả lời:** biểu diễn thưa cần bộ nhớ tỷ lệ z cộng metadata và phép nhân có thể xử lý các phần tử khác 0, với chi phí O(r+z) nếu phải khởi tạo vector đầu ra r phần tử. Nó có lợi khi z nhỏ so với r*c; khi ma trận dày, biểu diễn dày có thể đơn giản và có locality tốt hơn.

### Bài 5: Work và span

Một thuật toán có W = 1.000.000 thao tác, D = 10.000 bước và chạy trên P = 100 bộ xử lý. Cận dưới lý tưởng nào áp dụng cho T_P?

**Gợi ý trả lời:** W/P = 10.000 và D = 10.000, nên T_P >= max(10.000, 10.000) = 10.000 bước trong mô hình lý tưởng. Thời gian thực tế có thể lớn hơn do giao tiếp và đồng bộ.

## Kết luận

Phân tích nhiều tham số giúp mô tả đúng sự phụ thuộc giữa chi phí thuật toán và cấu trúc đầu vào. Thay vì rút mọi thứ về một biến n, hãy giữ lại các đại lượng như V và E, n và K, n và q, r và c và z, độ dài bit w, hoặc N, M và B cho đến khi xác định rõ miền hợp lệ.

Không có thuật toán tốt nhất cho mọi miền. Danh sách kề thường có lợi trên đồ thị thưa; ma trận kề phù hợp khi đồ thị dày hoặc cần kiểm tra cạnh thường xuyên. Counting sort có lợi khi miền khóa nhỏ và đủ bộ nhớ; comparison sort phù hợp với khóa tổng quát. Tiền xử lý tìm kiếm chỉ có lợi khi số truy vấn đủ lớn và dữ liệu tương đối ổn định. Biểu diễn thưa có lợi khi số phần tử khác 0 nhỏ so với kích thước ma trận.

Để lựa chọn có căn cứ, hãy nêu tham số, mô hình, hàm chi phí, miền đầu vào, tài nguyên cần tối ưu và ngưỡng thực nghiệm. Khi các điều kiện đó được viết rõ, phân tích tiệm cận trở thành công cụ chọn thuật toán theo workload thay vì một bảng xếp hạng chung.
