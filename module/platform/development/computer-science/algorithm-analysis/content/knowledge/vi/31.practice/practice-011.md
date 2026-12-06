# So sánh hai thuật toán theo nhiều tham số và điểm giao thực tế

Hai thuật toán giải cùng một bài toán có thể tốt hơn nhau trong những vùng đầu vào khác nhau. Một thuật toán có độ phức tạp tiệm cận thấp hơn chưa chắc nhanh hơn ở kích thước nhỏ, vì chi phí khởi tạo, hệ số hằng, cấp phát và truy cập bộ nhớ có thể lớn. Ngược lại, một thuật toán đơn giản có thể thắng trên dữ liệu nhỏ hoặc dữ liệu có cấu trúc thuận lợi, nhưng mất lợi thế khi kích thước tăng.

Việc lựa chọn vì thế cần xét nhiều tham số: số phần tử, số cạnh, mật độ dữ liệu, số truy vấn, số luồng, dung lượng bộ nhớ, cách biểu diễn, phân bố đầu vào và chi phí I/O. **Điểm giao thực tế** là vùng mà lợi thế quan sát được chuyển từ thuật toán này sang thuật toán kia trong một môi trường và workload đã xác định. Điểm giao không phải một hằng số phổ quát; nó thay đổi theo mô hình chi phí và điều kiện chạy.

Bài học này hướng dẫn cách so sánh công bằng hai thuật toán, xây dựng mô hình chi phí nhiều tham số, dự đoán điểm giao bằng phương trình và xác nhận bằng benchmark. Ta sẽ dùng ví dụ sắp xếp để thấy tác động của hằng số, rồi dùng Dijkstra để phân tích cách mật độ đồ thị làm thay đổi lựa chọn cấu trúc dữ liệu.

Bài học thuộc chương **Thực hành tổng hợp** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định các tham số thực sự ảnh hưởng đến chi phí của một bài toán.
- So sánh hai thuật toán trên cùng hợp đồng đầu vào, đầu ra và điều kiện đúng đắn.
- Xây dựng mô hình thời gian và bộ nhớ với nhiều biến thay vì chỉ dùng n.
- Giải phương trình hoặc bất đẳng thức để ước lượng điểm giao.
- Giải thích vì sao điểm giao lý thuyết có thể khác điểm giao đo được.
- Phân tích thuật toán đồ thị theo số đỉnh, số cạnh và mật độ.
- Thiết kế benchmark để xác nhận vùng thắng của từng thuật toán.
- Chọn thuật toán dựa trên ràng buộc thời gian, bộ nhớ, I/O và độ trễ.

## 1. So sánh công bằng bắt đầu từ cùng một bài toán

Trước khi so tốc độ, cần xác nhận hai thuật toán giải cùng một bài toán với cùng tiêu chuẩn kết quả. Nếu một thuật toán trả nghiệm chính xác còn thuật toán kia trả nghiệm gần đúng, hoặc một thuật toán bỏ qua bước kiểm tra đầu vào, phép so sánh thời gian trực tiếp sẽ không công bằng.

### 1.1. Chuẩn hóa hợp đồng

Ghi rõ:

- **Đầu vào:** kiểu dữ liệu, kích thước, miền giá trị và các giả định.
- **Đầu ra:** định dạng, mức chính xác và các thuộc tính phải thỏa.
- **Tính đúng đắn:** điều kiện mà kết quả phải đáp ứng.
- **Trường hợp lỗi:** dữ liệu rỗng, dữ liệu trùng, đầu vào không hợp lệ hoặc không có nghiệm.
- **Phạm vi đo:** có tính tiền xử lý, cấp phát, chuyển đổi định dạng và xác minh kết quả hay không.

Ví dụ, khi so sánh hai thuật toán sắp xếp, cả hai phải nhận cùng dãy, trả cùng thứ tự tăng dần và xử lý phần tử trùng theo cùng yêu cầu ổn định nếu tính ổn định là một phần hợp đồng.

### 1.2. Chọn tham số đầu vào

Kích thước đầu vào không phải lúc nào cũng chỉ là n. Một bài toán có thể cần nhiều tham số độc lập:

| Bài toán | Các tham số quan trọng |
| --- | --- |
| Đồ thị | Số đỉnh V, số cạnh E, mật độ, số truy vấn |
| Chuỗi | Độ dài n, bảng chữ cái σ, số mẫu, số lần khớp |
| Ma trận | Số hàng m, số cột n, số phần tử khác 0 z |
| Cơ sở dữ liệu | Số bản ghi N, số trường, kích thước bản ghi, số truy vấn Q |
| Sắp xếp | Số phần tử n, số khóa phân biệt, mức độ gần có thứ tự |
| Thuật toán song song | Kích thước dữ liệu n, số luồng p, số nút, lượng trao đổi |
| Xử lý ngoài bộ nhớ | Số bản ghi N, RAM M, kích thước block B |

Nếu bỏ qua một tham số có ảnh hưởng lớn, mô hình có thể dự đoán sai vùng mà thuật toán thắng.

### 1.3. Phân biệt tham số đầu vào và tham số môi trường

Tham số đầu vào mô tả workload: n, E, số truy vấn, độ thưa hoặc phân bố. Tham số môi trường mô tả nơi chạy: số lõi, tốc độ bộ nhớ, dung lượng cache, loại ổ đĩa, runtime và cấu hình.

Có thể gộp cả hai vào mô hình thời gian, nhưng khi báo cáo cần ghi rõ nhóm nào có thể thay đổi theo dữ liệu và nhóm nào thuộc môi trường thực thi.

## 2. Mô hình chi phí nhiều tham số

Thay vì viết T(n), hãy biểu diễn thời gian của thuật toán A bằng một hàm có các biến liên quan:

~~~text
T_A(n, m, q, p; H, W)
~~~

Trong đó n, m, q, p có thể là tham số workload; H mô tả phần cứng/runtime; W mô tả phân bố hoặc cấu trúc dữ liệu. Thuật toán B có mô hình tương tự. Dấu chấm phẩy chỉ giúp phân tách tham số workload và môi trường, không phải phép toán đặc biệt.

### 2.1. Tách các thành phần chi phí

Một mô hình thực tế có thể phân rã:

~~~text
T_total = T_setup
        + T_preprocess
        + T_core
        + T_memory
        + T_IO
        + T_sync
        + T_output
~~~

Không phải thành phần nào cũng độc lập hoặc cộng tuyến tính trong mọi hệ thống, nhưng cách phân rã giúp đặt câu hỏi đúng: thuật toán nhanh hơn ở phần lõi có bị mất lợi thế vì tiền xử lý hoặc I/O không?

Ví dụ, thuật toán A có thể cần xây chỉ mục mất O(n log n), nhưng sau đó trả lời Q truy vấn rất nhanh. Thuật toán B trả lời từng truy vấn chậm hơn nhưng không có bước xây chỉ mục. Nếu Q nhỏ, B có thể thắng; nếu Q lớn, chi phí chuẩn bị của A được phân bổ trên nhiều truy vấn.

### 2.2. Thời gian theo số truy vấn

Giả sử:

~~~text
T_A(n, q) = P_A(n) + q * C_A(n)
T_B(n, q) = P_B(n) + q * C_B(n)
~~~

P là chi phí tiền xử lý, C là chi phí mỗi truy vấn. Điểm giao theo q thỏa:

~~~text
P_A(n) + q*C_A(n) = P_B(n) + q*C_B(n)
q* = (P_B(n) - P_A(n)) / (C_A(n) - C_B(n))
~~~

Công thức chỉ có ý nghĩa nếu mẫu số khác 0 và q* thuộc miền q hợp lệ. Nếu một thuật toán vừa tiền xử lý rẻ hơn vừa xử lý mỗi truy vấn rẻ hơn, nó có thể trội ở mọi q; nếu chi phí mỗi truy vấn của A cao hơn, giao điểm có thể không dương hoặc không tồn tại trong miền quan tâm.

### 2.3. Thời gian và bộ nhớ là hai trục

Một thuật toán có thể nhanh hơn nhưng cần nhiều RAM hơn. Ta nên lập vector chi phí:

~~~text
Cost_A = (time, peak_memory, persistent_storage, IO, latency)
~~~

Không nên gộp tất cả thành một con số nếu ứng dụng có giới hạn cứng, ví dụ không được vượt 2 GB RAM hoặc phải trả lời trong 50 ms. Một thuật toán vượt giới hạn bộ nhớ không phải lựa chọn khả thi chỉ vì thời gian trung bình thấp.

### 2.4. Chi phí cố định và chi phí biến đổi

Chi phí cố định gồm khởi tạo runtime, tạo cấu trúc dữ liệu, cấp phát vùng lớn hoặc nạp thư viện. Chi phí biến đổi tăng theo workload, như số phép so sánh, số cạnh duyệt hoặc số byte đọc.

Ở n nhỏ, chi phí cố định có thể chi phối. Ở n lớn, thành phần tăng theo n hoặc n log n thường chi phối. Đây là một nguyên nhân phổ biến khiến điểm giao xuất hiện.

## 3. Điểm giao lý thuyết và điểm giao thực tế

Điểm giao lý thuyết được suy ra từ các hàm chi phí đã mô hình hóa. Điểm giao thực tế được quan sát trong benchmark. Hai điểm này có thể khác nhau vì mô hình bỏ qua hằng số, cache, allocator, nhánh, vectorization, I/O và tải hệ thống.

### 3.1. Định nghĩa điểm giao

Với hai thuật toán A và B trên cùng workload x, nếu T_A(x) và T_B(x) là thời gian chạy, điểm giao xảy ra tại vùng x mà:

~~~text
T_A(x) = T_B(x)
~~~

Nếu chỉ có một tham số n, có thể tìm n*. Nếu có nhiều tham số, điểm giao thường là một đường hoặc một mặt trong không gian tham số, chứ không phải một số duy nhất.

Ví dụ, với đồ thị, ngưỡng lựa chọn có thể phụ thuộc cả V và E. Cùng số đỉnh V, đồ thị thưa và đồ thị dày có thể nằm ở hai phía khác nhau của vùng giao.

### 3.2. Điểm giao không nhất thiết duy nhất

Hai hàm chi phí có thể giao nhau nhiều lần nếu có các thành phần dao động hoặc các pha xử lý khác nhau. Ví dụ, thuật toán có cache blocking có thể nhanh hơn trong một khoảng kích thước phù hợp cache nhưng lại chịu chi phí chuyển pha khi dữ liệu vượt một ngưỡng.

Vì vậy, không nên giả định chỉ có một n* nếu chưa kiểm tra hình dạng hàm chi phí và miền đầu vào.

### 3.3. Độ rộng vùng giao

Trong dữ liệu thực, hai thuật toán có thể gần như ngang nhau trong một khoảng n. Nếu chênh lệch nhỏ hơn độ nhiễu đo, không nên khẳng định một thuật toán thắng rõ ràng.

Có thể báo một vùng chuyển tiếp [n_low, n_high], trong đó kết quả không phân biệt ổn định, thay vì ép thành một ngưỡng chính xác duy nhất.

## 4. Ví dụ điểm giao: thuật toán bậc hai và n log n

Giả sử hai thuật toán sắp xếp đều trả kết quả đúng. Một thuật toán đơn giản A có chi phí mô hình hóa:

~~~text
T_A(n) = 3n^2 + 20n
~~~

Một thuật toán chia để trị B có chi phí:

~~~text
T_B(n) = 80n log2(n) + 200n
~~~

Các hệ số chỉ là ví dụ giả định để minh họa cách tìm điểm giao; chúng không phải số đo của một thư viện cụ thể.

### 4.1. Lập phương trình

Điểm giao thỏa:

~~~text
3n^2 + 20n = 80n log2(n) + 200n
~~~

Với n > 0, chia hai vế cho n:

~~~text
3n + 20 = 80 log2(n) + 200
3n - 180 = 80 log2(n)
~~~

Phương trình có thể giải số vì n xuất hiện cả tuyến tính và trong logarit. Ta không cần nghiệm đóng để sử dụng; có thể tìm khoảng chứa nghiệm bằng thử giá trị hoặc tìm kiếm nhị phân nếu hiệu hai vế đơn điệu trong miền xét.

### 4.2. Ước lượng vùng giao

Tại n = 256:

~~~text
T_A(256) = 3*256^2 + 20*256 = 201,728
T_B(256) = 80*256*8 + 200*256 = 215,040
~~~

A nhanh hơn theo mô hình tại n = 256. Tại n = 512:

~~~text
T_A(512) = 3*512^2 + 20*512 = 796,672
T_B(512) = 80*512*9 + 200*512 = 471,040
~~~

B nhanh hơn theo mô hình tại n = 512. Tại n = 276, T_A ≈ 234.048 và T_B ≈ 234.236; tại n = 277, T_A ≈ 235.727 và T_B ≈ 235.201. Điểm giao nằm giữa 276 và 277, xấp xỉ n = 276,3 theo nội suy cục bộ của mô hình giả định.

### 4.3. Diễn giải

Kết luận không phải “A tốt hơn khi n nhỏ, B tốt hơn khi n lớn” trong mọi môi trường. Kết luận đúng là: với các hàm chi phí giả định ở trên, A có chi phí thấp hơn tại n = 256 và B thấp hơn tại n = 512; vùng giao xấp xỉ quanh 276.

Nếu thay CPU, kiểu dữ liệu, compiler hoặc phân bố đầu vào, các hệ số có thể thay đổi và điểm giao cũng thay đổi. Benchmark phải xác nhận điểm giao cho môi trường mục tiêu.

## 5. Ví dụ nhiều tham số: Dijkstra với mảng và binary heap

Xét bài toán đường đi ngắn nhất từ một đỉnh nguồn trên đồ thị có trọng số cạnh không âm. Hai cách cài đặt Dijkstra phổ biến khác nhau ở cách chọn đỉnh chưa xử lý có khoảng cách tạm thời nhỏ nhất.

- **Bản dùng quét mảng:** mỗi bước quét các đỉnh chưa xử lý để tìm khoảng cách nhỏ nhất.
- **Bản dùng binary heap:** dùng heap ưu tiên để lấy đỉnh có khóa nhỏ nhất và cập nhật khóa khi tìm được đường đi tốt hơn.

Cả hai phải dùng cùng biểu diễn đồ thị hoặc ghi rõ khác biệt biểu diễn, cùng cách xử lý cạnh trùng và cùng điều kiện trọng số không âm.

### 5.1. Các tham số V và E

Gọi V là số đỉnh và E là số cạnh. Với danh sách kề:

- Quét mảng chọn đỉnh có chi phí O(V) cho mỗi đỉnh, tổng O(V²).
- Duyệt các cạnh để relaxation tổng O(E).
- Binary heap hỗ trợ extract-min và decrease-key hoặc insert phiên bản mới; với cách cài đặt chuẩn, cận thường dùng là O((V+E) log V).

Do đó, hai mô hình tổng quát là:

~~~text
T_array(V,E) = a*V^2 + b*E + c*V
T_heap(V,E)  = d*(V+E)*log2(V) + e*V
~~~

Các hệ số a,b,c,d,e phụ thuộc cài đặt, phần cứng, kiểu dữ liệu và cách quản lý heap. Đây là mô hình chi phí, không phải định luật với hệ số cố định cho mọi máy.

### 5.2. Mật độ đồ thị

Với đồ thị vô hướng đơn, số cạnh tối đa là V(V-1)/2. Có thể mô tả mật độ:

~~~text
density = 2E / (V*(V-1))
~~~

Đồ thị thưa có E gần O(V); đồ thị dày có E gần O(V²). Với đồ thị có hướng, công thức chuẩn hóa có thể dùng E/[V(V-1)]. Cần nêu rõ loại đồ thị khi dùng mật độ.

Ở đồ thị thưa, log V thường khiến binary heap có lợi thế tiệm cận so với V². Ở đồ thị dày, E có bậc V²; phần xử lý cạnh đã lớn, và chi phí heap có thể chịu thêm hệ số log V. Quét mảng có thể cạnh tranh hoặc thắng trong một số vùng mật độ cao.

### 5.3. Ước lượng điểm giao

Đặt hai mô hình bằng nhau:

~~~text
a*V^2 + b*E + c*V
    = d*(V+E)*log2(V) + e*V
~~~

Thay E = ρV² cho một đồ thị có mật độ tương đối cố định theo tỷ lệ cạnh trên V²:

~~~text
a*V^2 + b*ρ*V^2 + c*V
    = d*(V + ρ*V^2)*log2(V) + e*V
~~~

Phương trình cho thấy điểm giao phụ thuộc cả V và ρ, cùng các hệ số đo được. Không thể đưa ra một ngưỡng V duy nhất mà không nói mật độ hoặc workload.

### 5.4. Biểu diễn đồ thị và bộ nhớ

Nếu dùng danh sách kề, dung lượng dữ liệu thường là O(V+E). Nếu dùng ma trận kề, dung lượng là O(V²), đổi lại kiểm tra một cạnh có thể thực hiện trong O(1).

Binary heap cần thêm cấu trúc ưu tiên với tối đa O(V) phần tử nếu triển khai decrease-key theo vị trí, hoặc có thể chứa nhiều entry hơn nếu dùng lazy deletion. Bộ nhớ đỉnh, khoảng cách, trạng thái và predecessor thường là O(V).

Vì vậy, khi V lớn và RAM hạn chế, lựa chọn biểu diễn có thể quyết định thuật toán có chạy được hay không. Một thuật toán có thời gian tốt nhưng cần ma trận V² byte/ô có thể không khả thi với đồ thị rất lớn.

### 5.5. Một ví dụ quyết định theo mật độ

Giả sử một hệ thống cần chạy Dijkstra trên hai nhóm:

- Nhóm S: V lớn, E xấp xỉ 3V, đồ thị thưa.
- Nhóm D: V vừa, E gần V²/3, đồ thị dày.

Với nhóm S, binary heap thường là lựa chọn ban đầu hợp lý vì số cạnh thấp so với V². Với nhóm D, quét mảng có thể cạnh tranh do tránh thao tác heap lặp lại. Nhưng quyết định cuối cùng phải dựa trên đo thời gian và bộ nhớ trong môi trường mục tiêu.

Không được dùng một kết quả benchmark của nhóm S để khẳng định heap luôn tốt hơn trên mọi đồ thị.

## 6. Điểm giao do tiền xử lý và số truy vấn

Một trường hợp khác thường gặp là chọn giữa thuật toán xử lý trực tiếp và thuật toán xây cấu trúc phụ trợ trước.

### 6.1. Ví dụ: tìm kiếm tuyến tính và xây chỉ mục

Giả sử có N bản ghi và Q truy vấn tìm khóa.

- Cách A quét tuyến tính mỗi truy vấn: chi phí khoảng O(N) mỗi truy vấn.
- Cách B xây chỉ mục một lần, chi phí xây khoảng O(N log N), rồi mỗi truy vấn tìm kiếm khoảng O(log N).

Mô hình:

~~~text
T_A(N,Q) = alpha*N*Q
T_B(N,Q) = beta*N*log2(N) + gamma*Q*log2(N)
~~~

Điểm giao theo Q thỏa:

~~~text
alpha*N*Q
    = beta*N*log2(N) + gamma*Q*log2(N)
~~~

Sắp xếp lại:

~~~text
Q* = beta*N*log2(N)
     / (alpha*N - gamma*log2(N))
~~~

Nếu mẫu số dương, Q* là ngưỡng ước lượng mà trên đó chi phí xây chỉ mục có thể được bù bởi các truy vấn rẻ hơn. Nếu mẫu số không dương, theo mô hình này không có điểm giao dương hữu hạn theo Q.

### 6.2. Cập nhật dữ liệu làm thay đổi điểm giao

Chỉ mục cần được cập nhật khi bản ghi thay đổi. Nếu workload có U lần cập nhật, mô hình phải thêm chi phí cập nhật:

~~~text
T_B(N,Q,U) = build(N)
           + Q*query_cost(N)
           + U*update_cost(N)
~~~

Nếu dữ liệu thay đổi liên tục, chi phí duy trì chỉ mục có thể làm cách B kém hấp dẫn. Vì vậy, Q không phải tham số duy nhất; tỷ lệ truy vấn/cập nhật cũng quan trọng.

### 6.3. Ví dụ: nhiều truy vấn trên đồ thị

Nếu một đồ thị tĩnh được dùng cho hàng nghìn truy vấn, có thể chấp nhận tiền xử lý tốn kém để giảm chi phí mỗi truy vấn. Nếu đồ thị thay đổi sau mỗi truy vấn, tiền xử lý phải chạy lại hoặc cập nhật, và điểm giao thay đổi đáng kể.

## 7. Các tham số cấu trúc của dữ liệu

Hai đầu vào có cùng kích thước n vẫn có thể tạo thời gian khác nhau vì cấu trúc khác nhau.

### 7.1. Số phần tử và mức độ có thứ tự

Với sắp xếp, ngoài n còn có thể quan tâm:

- Số nghịch thế hoặc mức độ gần có thứ tự.
- Số khóa phân biệt và số phần tử trùng.
- Phân bố khóa và độ lệch.
- Kiểu dữ liệu, chi phí so sánh và kích thước phần tử.

Một thuật toán adaptive có thể tận dụng các đoạn đã có thứ tự. Một thuật toán khác có thể có thời gian ít phụ thuộc cấu trúc hơn. Nếu chỉ benchmark dữ liệu ngẫu nhiên đồng đều, ta chưa đánh giá được lợi thế trên dữ liệu gần có thứ tự hoặc nhiều phần tử trùng.

### 7.2. Ma trận thưa

Với ma trận m×n có z phần tử khác 0:

- Biểu diễn dense lưu O(mn) phần tử.
- Biểu diễn sparse lưu O(z) giá trị cùng chỉ mục, cộng metadata.

Nếu z gần mn, cấu trúc sparse có thể tốn thêm chi phí chỉ mục và truy cập gián tiếp. Nếu z rất nhỏ so với mn, nó tiết kiệm bộ nhớ và tránh duyệt phần tử 0.

Điểm giao phụ thuộc mật độ z/(mn), kích thước giá trị, kiểu chỉ mục, cache và phép toán thực hiện. Cùng một ma trận, phép nhân vector có thể có ngưỡng khác phép cộng hai ma trận.

### 7.3. Chuỗi và bảng chữ cái

Thuật toán xử lý chuỗi có thể phụ thuộc cả tổng độ dài n và kích thước bảng chữ cái σ. Cấu trúc trie, suffix array, hashing hoặc automaton có chi phí tiền xử lý và bộ nhớ khác nhau. Nếu σ nhỏ, có thể dùng mảng trực tiếp; nếu σ lớn hoặc dữ liệu thưa, hash map có thể tiết kiệm bộ nhớ nhưng tăng overhead.

### 7.4. Dữ liệu phân bố lệch

Trong bài toán hashing, phân bố khóa và collision có thể làm thay đổi thời gian. Trong cây tìm kiếm, thứ tự chèn có thể tạo cây cân bằng hoặc suy biến nếu không có cơ chế tự cân bằng. Trong thuật toán ngẫu nhiên, seed có thể ảnh hưởng một lần chạy cụ thể.

Cần tạo nhiều lớp workload thay vì chỉ chọn một bộ dữ liệu trung bình.

## 8. Tham số phần cứng và chi phí thực thi

Mô hình lý thuyết thường giả định chi phí thao tác đơn giản. Phần cứng thực có nhiều tầng tài nguyên, vì thế điểm giao có thể dịch chuyển.

### 8.1. Cache và locality

Một thuật toán có số phép toán nhiều hơn nhưng truy cập tuần tự có thể nhanh hơn thuật toán ít phép toán nhưng nhảy ngẫu nhiên trong bộ nhớ. Cache miss, TLB miss và bandwidth có thể chi phối.

Khi so sánh, nên ghi working set có vừa L1/L2/L3 hay không, và đo cả các kích thước nằm dưới, gần và vượt cache.

### 8.2. Vectorization và branch prediction

Một vòng lặp tuyến tính dễ vector hóa có thể xử lý nhiều phần tử mỗi lệnh SIMD. Một thuật toán có nhiều nhánh khó dự đoán có thể bị branch misprediction dù số phép toán thấp.

Compiler, kiểu dữ liệu và cách bố trí bộ nhớ ảnh hưởng khả năng vector hóa. Cần dùng cùng mức tối ưu hóa và kiểm tra mã máy/profiler nếu đây là giả thuyết quan trọng.

### 8.3. Số luồng và chi phí đồng bộ

Thuật toán song song có thể giảm thời gian phần lõi nhưng phải trả chi phí tạo luồng, chia việc, đồng bộ và trao đổi dữ liệu. Với n nhỏ, overhead có thể lớn hơn phần việc được chia.

Một mô hình đơn giản:

~~~text
T_parallel(n,p) = T_serial_part(n)
                + T_parallel_work(n,p)
                + T_startup(p)
                + T_sync(n,p)
                + T_communication(n,p)
~~~

Điểm giao giữa tuần tự và song song phụ thuộc n và p. Không có nghĩa tăng p luôn làm nhanh hơn.

### 8.4. RAM, I/O và kích thước block

Nếu dữ liệu vượt RAM, thuật toán có thể chuyển từ memory-bound sang I/O-bound. Số lượt đọc, kích thước block, tính tuần tự và locality có thể quan trọng hơn số phép toán CPU.

Khi so sánh, hãy xác định benchmark chạy trên dữ liệu đã ở RAM hay bao gồm đọc/ghi thiết bị. Đừng so một thuật toán tính cả I/O với một thuật toán chỉ đo phần xử lý trong bộ nhớ.


## 9. Thiết kế benchmark để tìm điểm giao

Không nên chỉ benchmark một kích thước rồi suy ra ngưỡng chung. Cần khảo sát một miền tham số có chủ đích và xác định điểm giao trong điều kiện có thể tái lập.

### 9.1. Xây dựng ma trận workload

Với mỗi tham số quan trọng, chọn các mức đại diện. Ví dụ cho Dijkstra:

| Trục | Các mức gợi ý |
| --- | --- |
| Số đỉnh V | Nhỏ, vừa, lớn theo RAM mục tiêu |
| Mật độ E/V² | Thưa, trung bình, dày |
| Phân bố bậc | Đều, hub lớn, lệch mạnh |
| Số truy vấn | Một nguồn, nhiều nguồn |
| Cấu hình | Một luồng, nhiều luồng nếu có |

Không cần thử mọi tổ hợp nếu số lượng quá lớn. Có thể dùng pilot để tìm vùng thay đổi, sau đó tăng mật độ mẫu quanh vùng chuyển tiếp.

### 9.2. Đo nhiều lần ở mỗi điểm

Mỗi cấu hình nên có nhiều lần chạy độc lập hoặc một thiết kế lấy mẫu phù hợp. Ghi thời gian, bộ nhớ đỉnh, số phép toán nếu có thể, I/O và trạng thái môi trường.

Nếu hai thuật toán có thời gian gần nhau, khoảng bất định rất quan trọng. Một mẫu cho thấy A nhanh hơn 2% không đủ để kết luận nếu độ biến động giữa các lần chạy là 5%.

### 9.3. Ước lượng điểm giao bằng hiệu số

Định nghĩa hiệu số:

~~~text
D(x) = T_A(x) - T_B(x)
~~~

- D(x) < 0: A nhanh hơn B theo thước đo thời gian.
- D(x) > 0: B nhanh hơn A.
- D(x) gần 0: hai thuật toán gần hòa hoặc chưa phân biệt được trong nhiễu.

Nếu chỉ có tham số n và D đổi dấu từ âm sang dương, điểm giao nằm giữa hai giá trị n liên tiếp đã quan sát. Có thể đo thêm tại các giá trị trung gian để thu hẹp khoảng.

### 9.4. Không ép đường cong qua mọi điểm

Có thể fit mô hình thời gian như a n² + b n, c n log n + d n hoặc một hàm theo V và E. Nhưng mô hình chỉ nên được chọn khi có lý do từ cấu trúc thuật toán hoặc dữ liệu.

Một đường cong fit tốt trên vài điểm không chứng minh nó đúng ngoài miền đã đo. Hãy kiểm tra residual, dùng dữ liệu xác nhận riêng nếu cần và báo miền mà mô hình được dùng.

### 9.5. Xác định vùng giao thay vì một con số giả chính xác

Nếu các lần đo ở n=260 cho A nhanh hơn nhẹ, còn n=300 cho B nhanh hơn nhẹ nhưng khoảng bất định chồng lấn, có thể báo vùng chuyển tiếp từ 260 đến 300. Chỉ thu hẹp thành một điểm nếu số đo và mô hình đủ hỗ trợ.

Một báo cáo nên nêu:

- Ngưỡng ước lượng hoặc khoảng giao.
- Môi trường và workload dùng để tìm ngưỡng.
- Chỉ số dùng để xác định thắng/thua.
- Độ bất định và số lần lặp.
- Các yếu tố có thể làm ngưỡng dịch chuyển.

## 10. Chọn thuật toán dưới nhiều ràng buộc

Thuật toán nhanh nhất theo thời gian không nhất thiết là lựa chọn phù hợp nhất. Trước khi chọn, hãy kiểm tra các giới hạn cứng và đánh đổi.

### 10.1. Ràng buộc cứng

Một phương án có thể bị loại nếu:

- Bộ nhớ đỉnh vượt giới hạn.
- Độ trễ p99 vượt SLA.
- Thời gian tiền xử lý vượt ngân sách.
- Số lượt I/O hoặc dung lượng lưu trữ vượt giới hạn.
- Không đáp ứng yêu cầu chính xác, ổn định hoặc khả năng cập nhật.

Các thuật toán không thỏa ràng buộc cứng không nên được xếp hạng như lựa chọn hợp lệ chỉ vì một chỉ số khác tốt.

### 10.2. Pareto frontier

Nếu không có một thuật toán tốt nhất trên mọi tiêu chí, có thể so sánh theo Pareto. A trội hơn B nếu A không tệ hơn B ở mọi tiêu chí và tốt hơn ở ít nhất một tiêu chí.

Ví dụ:

| Thuật toán | Thời gian (ms) | RAM đỉnh (MB) | I/O (MB) |
| --- | ---: | ---: | ---: |
| A | 80 | 900 | 100 |
| B | 100 | 300 | 80 |
| C | 120 | 700 | 150 |

A nhanh nhất nhưng tốn RAM; B dùng ít RAM và I/O hơn. B trội C trên cả ba tiêu chí, còn A và B không trội nhau vì mỗi thuật toán có một đánh đổi khác nhau. Nếu giới hạn RAM là 512 MB, A không khả thi và B là lựa chọn phù hợp hơn trong các phương án còn lại.

### 10.3. Trọng số và utility

Nếu cần một điểm tổng hợp, có thể chuẩn hóa các tiêu chí rồi gán trọng số:

~~~text
score = w_t * normalized_time
      + w_m * normalized_memory
      + w_i * normalized_IO
~~~

Cần giải thích trọng số và chiều tối ưu. Một cách tổng hợp tùy tiện có thể che khuất ràng buộc cứng hoặc làm kết quả phụ thuộc đơn vị đo.

### 10.4. Chính sách chọn thích nghi

Một hệ thống có thể chọn thuật toán theo tham số đầu vào:

~~~text
if graph_is_sparse(V, E) and memory_available:
    use_binary_heap_dijkstra()
else:
    use_array_scan_dijkstra()
~~~

Ngưỡng trong chính sách phải được suy ra từ benchmark trên môi trường triển khai và có khoảng an toàn. Nếu điểm giao dao động theo tải hoặc phiên bản runtime, nên dùng vùng chuyển tiếp và kiểm tra lại định kỳ.

### 10.5. Chi phí chọn thuật toán

Nếu hệ thống phải đo đặc điểm đầu vào hoặc xây thống kê trước khi chọn, bước quyết định cũng có chi phí. Một bộ phân loại quá phức tạp có thể làm mất lợi ích của việc chọn thuật toán.

Hãy cộng chi phí phân tích đầu vào, chuyển đổi biểu diễn và chuẩn bị cấu trúc vào tổng thời gian.

## 11. Quy trình thực hành từ đặc tả đến quyết định

Có thể dùng quy trình sau khi so sánh hai thuật toán trong dự án:

1. **Chuẩn hóa bài toán:** xác định đầu vào, đầu ra, tính đúng đắn và trường hợp biên.
2. **Liệt kê tham số:** n, m, q, mật độ, số luồng, cấu trúc dữ liệu và các biến môi trường.
3. **Lập mô hình:** phân tích thời gian, bộ nhớ, I/O, tiền xử lý và chi phí mỗi truy vấn.
4. **Tìm vùng dự đoán:** giải bất đẳng thức hoặc phương trình chi phí để tìm nơi lợi thế có thể đổi.
5. **Xác định workload:** chọn các cấu hình đại diện và trường hợp biên.
6. **Thiết kế benchmark:** kiểm soát build, warm-up, thứ tự chạy, số mẫu và trạng thái dữ liệu.
7. **Đo vector chi phí:** thời gian, latency, throughput, RAM, allocation, I/O và năng lượng nếu cần.
8. **Ước lượng vùng giao:** dùng hiệu số và khoảng bất định, không ép kết quả thành một ngưỡng chính xác giả.
9. **Kiểm tra ràng buộc:** loại phương án không đáp ứng SLA, RAM hoặc yêu cầu đúng đắn.
10. **Chọn chính sách:** chọn một thuật toán hoặc chính sách thích nghi theo tham số.
11. **Ghi giới hạn:** nêu môi trường, workload và giả định chưa được kiểm chứng.
12. **Theo dõi sau triển khai:** đo workload thực và cập nhật ngưỡng khi môi trường thay đổi.

### 11.1. Mẫu bảng tổng hợp

| Tham số | Thuật toán A | Thuật toán B | Ghi chú |
| --- | --- | --- | --- |
| Miền input | ... | ... | Cùng hợp đồng |
| Thời gian lý thuyết | ... | ... | Theo từng tham số |
| Bộ nhớ đỉnh | ... | ... | RAM/heap/native |
| Tiền xử lý | ... | ... | Một lần hay mỗi truy vấn |
| I/O | ... | ... | Số byte/lượt đọc |
| Vùng thắng | ... | ... | Theo workload |
| Điểm giao | ... | ... | Ước lượng và bất định |
| Ràng buộc | ... | ... | SLA/RAM/chính xác |

### 11.2. Mẫu báo cáo kết luận

~~~text
Task and correctness contract: ...
Input parameters: n=..., m=..., q=..., density=...
Environment: CPU=..., RAM=..., runtime=..., build=...
Cost model A: ...
Cost model B: ...
Predicted crossover: ...
Measured crossover interval: ...
Primary metric and uncertainty: ...
Memory / I/O / latency trade-offs: ...
Selection rule: ...
Unverified assumptions and limits: ...
~~~

## 12. Những lỗi thường gặp

- **Chỉ so Big-O:** bỏ qua hệ số hằng, chi phí khởi tạo và cấu trúc đầu vào.
- **Chỉ dùng n:** bỏ qua E, Q, mật độ, số luồng hoặc tham số quyết định khác.
- **So sánh hai hợp đồng khác nhau:** một thuật toán có thể làm ít công việc hơn vì bỏ qua yêu cầu.
- **Nhầm điểm giao lý thuyết với điểm giao phổ quát:** ngưỡng phụ thuộc hệ số, phần cứng và workload.
- **Dùng một workload đại diện cho mọi dữ liệu:** bỏ qua trường hợp thưa/dày, có thứ tự/ngẫu nhiên hoặc lệch.
- **Bỏ qua tiền xử lý:** thuật toán truy vấn nhanh có thể không có lợi khi số truy vấn ít.
- **Bỏ qua cập nhật:** chỉ mục hoặc cấu trúc phụ trợ có chi phí duy trì.
- **Chỉ đo thời gian:** bỏ qua RAM, I/O, tail latency và tính khả thi.
- **Đo một lần:** không lượng hóa biến động và độ bất định.
- **Ngoại suy quá xa:** fit mô hình trong miền nhỏ rồi khẳng định cho mọi n.
- **Ép một ngưỡng duy nhất:** vùng giao có thể rộng hoặc phụ thuộc nhiều tham số.
- **Bỏ qua chi phí chọn thuật toán:** phân tích input và chuyển đổi dữ liệu cũng tốn thời gian.
- **Chọn theo benchmark cũ:** môi trường hoặc workload đã thay đổi.

## 13. Bài tập tự kiểm tra

### Bài 1: Điểm giao theo mô hình

Hai thuật toán có thời gian mô hình hóa T_A(n)=2n²+10n và T_B(n)=50n log₂n+100n. Hãy lập phương trình tìm điểm giao và giải thích vì sao không thể chỉ so hệ số bậc cao ở n nhỏ.

**Gợi ý trả lời:** đặt hai biểu thức bằng nhau, với n>0 chia cho n được 2n+10=50log₂n+100. Hệ số của n² và n log n cho biết xu hướng tiệm cận, nhưng hằng số tuyến tính và hệ số 50 ảnh hưởng điểm giao hữu hạn.

### Bài 2: Dijkstra theo mật độ

Một đồ thị có V=100.000 và E≈3V. Nên bắt đầu benchmark bản Dijkstra nào? Nếu E gần V²/4 thì giả thuyết lựa chọn thay đổi ra sao?

**Gợi ý trả lời:** với đồ thị thưa, binary heap là ứng viên tự nhiên vì O((V+E)logV) so với O(V²+E). Với đồ thị dày, quét mảng có thể cạnh tranh vì heap xử lý số cạnh rất lớn và thêm hệ số logV. Cần đo để xác nhận.

### Bài 3: Tiền xử lý và truy vấn

Một chỉ mục tốn 20 giây để xây, nhưng mỗi truy vấn tiết kiệm 2 ms so với quét trực tiếp. Bỏ qua cập nhật và các chi phí khác, cần khoảng bao nhiêu truy vấn để bù thời gian xây chỉ mục?

**Gợi ý trả lời:** 20 giây = 20.000 ms; 20.000/2 = 10.000 truy vấn. Từ truy vấn thứ 10.001 trở đi, tổng thời gian lý thuyết của cách có chỉ mục thấp hơn nếu giả định tiết kiệm 2 ms mỗi truy vấn giữ đúng.

### Bài 4: Nhiều tham số

Một thuật toán đồ thị chạy nhanh theo V nhưng chậm khi E lớn. Vì sao báo cáo chỉ theo V có thể gây hiểu nhầm?

**Gợi ý trả lời:** số cạnh quyết định số lần relaxation và dung lượng dữ liệu. Hai đồ thị cùng V nhưng mật độ khác nhau có E và chi phí rất khác nhau.

### Bài 5: Thời gian và RAM

A mất 50 ms và 2 GB RAM; B mất 65 ms và 500 MB RAM. Ứng dụng có giới hạn RAM 1 GB. Thuật toán nào khả thi?

**Gợi ý trả lời:** A vi phạm giới hạn RAM nên không khả thi trong môi trường này. B chậm hơn nhưng thỏa giới hạn và là lựa chọn khả thi.

### Bài 6: Vùng giao không chắc chắn

Ở n=1.000, A nhanh hơn B 1%; ở n=1.200, B nhanh hơn A 1%. Độ biến động mỗi lần chạy khoảng 3%. Có thể khẳng định điểm giao nằm chính xác ở n=1.100 không?

**Gợi ý trả lời:** không. Chênh lệch nhỏ hơn độ biến động; cần thêm mẫu, kiểm soát nhiễu và có thể báo một vùng chuyển tiếp rộng. Nội suy tuyến tính không được hỗ trợ nếu chưa có mô hình phù hợp.

### Bài 7: Chính sách thích nghi

Một hệ thống chọn heap Dijkstra khi đồ thị thưa và quét mảng khi đồ thị dày. Nêu hai chi phí của bước quyết định.

**Gợi ý trả lời:** cần đo hoặc ước lượng V/E và mật độ; có thể phải chuyển đổi biểu diễn hoặc chuẩn bị cấu trúc. Chi phí này phải cộng vào tổng thời gian.

### Bài 8: Đánh giá công bằng

A được đo trên dữ liệu đã ở RAM, B được đo cùng lúc đọc dữ liệu từ SSD. Có thể kết luận A nhanh hơn B không?

**Gợi ý trả lời:** không. Phạm vi đo khác nhau. Cần đo cùng phần công việc hoặc báo riêng thời gian I/O và thời gian xử lý để so sánh công bằng.

## Kết luận

So sánh hai thuật toán cần bắt đầu từ cùng hợp đồng đúng đắn và một mô hình có đủ tham số quan trọng. Thời gian có thể phụ thuộc n, E, Q, mật độ, số luồng và cấu trúc dữ liệu; lựa chọn còn bị ràng buộc bởi bộ nhớ, I/O, độ trễ và chi phí tiền xử lý.

Điểm giao được dự đoán bằng cách cân bằng các hàm chi phí, nhưng điểm giao thực tế phải được xác nhận bằng benchmark trong môi trường và workload mục tiêu. Hệ số hằng, cache, allocator, compiler, scheduler và cấu trúc đầu vào có thể làm ngưỡng dịch chuyển hoặc tạo ra một vùng chuyển tiếp thay vì một giá trị duy nhất.

Một quyết định vững chắc kết hợp phân tích tiệm cận, mô hình nhiều tham số, đo lặp có kiểm soát và đánh giá vector tài nguyên. Khi cần, hãy dùng chính sách thích nghi theo tham số đầu vào, nhưng phải tính cả chi phí nhận diện workload và chuyển đổi cấu trúc. Kết luận cuối cùng cần nêu vùng áp dụng, giới hạn môi trường và các giả định chưa kiểm chứng.
