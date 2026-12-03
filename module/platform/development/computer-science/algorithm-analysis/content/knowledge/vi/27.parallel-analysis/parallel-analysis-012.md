# Vì sao giảm độ sâu không tự bảo đảm giảm thời gian chạy thực

Trong phân tích thuật toán song song, độ sâu (depth hoặc span) đo chiều dài đường phụ thuộc dài nhất trong đồ thị tính toán. Giảm độ sâu làm tăng mức song song tiềm năng, nhưng không đồng nghĩa chương trình chắc chắn chạy nhanh hơn trên máy thật.

Thời gian thực còn phụ thuộc vào tổng công việc, số bộ xử lý hữu dụng, chi phí tạo và lập lịch tác vụ, giao tiếp, đồng bộ, truy cập bộ nhớ, tranh chấp tài nguyên và mất cân bằng tải. Một thuật toán có độ sâu nhỏ hơn vẫn có thể chậm hơn nếu nó làm nhiều công việc hơn hoặc phát sinh overhead lớn.

Bài học phân biệt work, depth và wall-clock time; dùng mô hình work–depth và định luật Amdahl để hiểu giới hạn lý tưởng; sau đó phân tích các chi phí phần cứng và cách đo hiệu năng thực tế.

## 1. Work, depth và thời gian chạy

### 1.1. Work

Work W là tổng số thao tác của thuật toán nếu thực hiện tuần tự, thường được tính bằng số nút trong đồ thị tính toán hoặc tổng chi phí các thao tác.

### 1.2. Depth hoặc span

Depth D là số thao tác trên đường phụ thuộc dài nhất của đồ thị tính toán, giả sử mỗi thao tác có chi phí đơn vị. Một thao tác chỉ có thể bắt đầu sau khi các đầu vào phụ thuộc của nó sẵn sàng.

Depth mô tả đường găng (critical path). Nó là giới hạn dưới của thời gian trong mô hình lý tưởng vì các thao tác trên đường găng không thể chạy đồng thời.

### 1.3. Thời gian trên P bộ xử lý

Trong mô hình lý tưởng với P bộ xử lý, mỗi thao tác có chi phí đơn vị:

~~~text
T_P >= max(W/P, D)
~~~

Vế W/P là giới hạn do tổng công việc phải được chia cho P bộ xử lý. Vế D là giới hạn do phụ thuộc tuần tự. Vì vậy, giảm D chỉ có thể giúp khi đường găng đang là yếu tố chi phối; nếu W/P lớn hơn nhiều, nút thắt nằm ở tổng công việc.

Một dạng kết quả lập lịch gần tối ưu thường được biểu diễn bởi định lý Brent:

~~~text
T_P = O(W/P + D)
~~~

Đây là mô hình lý tưởng, không bao gồm đầy đủ chi phí giao tiếp, bộ nhớ, đồng bộ và hệ điều hành. Nó là điểm xuất phát để hiểu song song hóa, không phải lời hứa về thời gian thực.

### 1.4. Parallelism

Mức song song trung bình được định nghĩa:

~~~text
Parallelism = W / D
~~~

Tỉ số này cho biết mức độ có thể khai thác song song trong mô hình work–depth. Nó không nói rằng máy có thể đạt đúng mức song song đó: số lõi, băng thông bộ nhớ, cấu trúc dữ liệu và overhead có thể làm mức song song hữu dụng thấp hơn nhiều.

## 2. Ví dụ: cộng một mảng

Cho mảng gồm n số. Cần tính tổng tất cả phần tử.

### 2.1. Cộng tuần tự

Một cách làm là cộng lần lượt từ trái sang phải:

~~~text
sum = 0
for i = 1 to n:
    sum = sum + A[i]
~~~

Thuật toán có work W = Theta(n) và depth D = Theta(n), vì mỗi phép cộng phụ thuộc vào kết quả phép cộng trước.

### 2.2. Cộng theo cây

Ta có thể cộng các cặp phần tử song song, rồi tiếp tục cộng các tổng trung gian theo từng tầng:

~~~text
while number_of_values > 1:
    add adjacent pairs in parallel
    carry an unpaired value to the next level
~~~

Work vẫn là W = Theta(n), nhưng depth giảm còn D = Theta(log n). Với P bộ xử lý lý tưởng:

~~~text
T_P = O(n/P + log n)
~~~

Khi P nhỏ và n/P lớn hơn nhiều log n, thời gian vẫn chủ yếu bị chi phối bởi n/P. Giảm depth từ n xuống log n chưa chắc tạo ra mức tăng tốc tương ứng nếu máy chỉ có ít bộ xử lý.

### 2.3. Khi overhead làm mất lợi ích

Trên máy thật, phép cộng theo cây có thể cần tạo các nhóm tác vụ, đồng bộ giữa các tầng và di chuyển các tổng trung gian. Với mảng nhỏ, chi phí khởi tạo luồng hoặc hàng rào đồng bộ có thể lớn hơn thời gian tính toán tiết kiệm được.

Vì vậy, thư viện song song thường dùng ngưỡng kích thước: mảng nhỏ được cộng tuần tự; chỉ mảng đủ lớn mới chuyển sang cây song song. Ngưỡng phù hợp phụ thuộc phần cứng, kích thước phần tử, cách lưu trữ và chi phí runtime.

## 3. Giảm depth nhưng tăng work

Một thuật toán có thể giảm depth bằng cách tạo thêm công việc song song. Ví dụ, một cách tìm kiếm có thể thực hiện nhiều phép kiểm tra dư thừa cùng lúc để rút ngắn đường phụ thuộc, nhưng tổng số phép kiểm tra tăng.

Giả sử hai thiết kế có:

~~~text
Algorithm A: W_A = n,       D_A = n
Algorithm B: W_B = n log n, D_B = log n
~~~

Đây là ví dụ mô hình hóa để minh họa trade-off, không phải cặp thuật toán cụ thể. Với P bộ xử lý:

~~~text
T_A >= max(n/P, n)
T_B >= max(n log n/P, log n)
~~~

Trong mô hình có P hữu hạn, thuật toán B có thể chậm hơn vì work tăng theo log n, dù depth nhỏ hơn rất nhiều. Giảm depth có ích nhất khi work không tăng quá mức và có đủ tài nguyên để chạy các nhánh song song.

Một cách đánh giá hữu ích là xem đồng thời W, D, W/P và mức song song W/D thay vì chỉ nhìn vào depth.

## 4. Phần tuần tự và định luật Amdahl

Ngay cả khi phần lớn chương trình có thể chạy song song, một phần tuần tự vẫn giới hạn tốc độ tăng.

Giả sử tỷ lệ thời gian tuần tự là s, còn tỷ lệ có thể song song là 1 - s. Trên P bộ xử lý lý tưởng, speedup tối đa theo định luật Amdahl:

~~~text
Speedup(P) <= 1 / (s + (1 - s)/P)
~~~

Khi P tiến tới vô hạn:

~~~text
Speedup_max <= 1/s
~~~

Ví dụ, nếu 5% thời gian là tuần tự, speedup tối đa không vượt 20 lần, dù có thêm vô hạn bộ xử lý. Giảm depth của phần song song không loại bỏ phần tuần tự như khởi tạo, đọc dữ liệu, hợp nhất kết quả hoặc xử lý cuối.

### 4.1. Liên hệ giữa depth và phần tuần tự

Đường găng có thể chứa các thao tác bắt buộc nối tiếp nhau. Nếu thuật toán chỉ tối ưu một nhánh song song nhưng không rút ngắn đoạn tuần tự này, depth tổng thể có thể thay đổi rất ít.

Ngược lại, một phép biến đổi làm giảm depth lý thuyết có thể chuyển công việc sang giai đoạn tuần tự khác, chẳng hạn gom kết quả hoặc tái sắp xếp dữ liệu. Khi đó lợi ích thực tế nhỏ hơn dự đoán từ sơ đồ song song ban đầu.

## 5. Các chi phí không xuất hiện trong depth lý tưởng

Depth thường giả định thao tác có chi phí đơn vị và việc chuyển dữ liệu tức thời. Máy thật không có các giả định này.

### 5.1. Chi phí tạo và lập lịch tác vụ

Tạo thread, task, future hoặc work item đều có chi phí. Nếu tác vụ quá nhỏ, thời gian quản lý có thể lớn hơn thời gian tính toán.

Ví dụ, tạo một task cho mỗi phần tử mảng có thể sinh ra hàng triệu task nhỏ. Gom nhiều phần tử vào một chunk thường giảm overhead và cải thiện locality.

### 5.2. Giao tiếp và di chuyển dữ liệu

Các bộ xử lý phải trao đổi kết quả qua cache, bộ nhớ chung hoặc mạng. Một thuật toán giảm số tầng phụ thuộc có thể làm tăng số byte cần truyền hoặc số lần gửi thông điệp.

Trong hệ phân tán, độ trễ mạng, băng thông và chi phí serialize/deserialize có thể chi phối thời gian. Một bước tính toán song song rất ngắn không có ích nếu mỗi bước phải chờ một vòng giao tiếp đắt đỏ.

### 5.3. Đồng bộ và hàng rào

Barrier, lock, atomic operation và rendezvous buộc các luồng chờ nhau. Nếu một luồng chậm, các luồng khác có thể phải đứng đợi tại điểm đồng bộ.

Giảm số tầng tính toán không đảm bảo giảm tổng số lần đồng bộ hoặc thời gian chờ. Một thuật toán có ít tầng hơn nhưng mỗi tầng cần barrier toàn cục có thể chậm hơn thuật toán có nhiều bước cục bộ ít đồng bộ.

### 5.4. Băng thông bộ nhớ và hệ thống cache

Nhiều thuật toán bị giới hạn bởi tốc độ đưa dữ liệu từ bộ nhớ vào bộ xử lý, không phải số phép toán số học. Khi nhiều lõi cùng đọc hoặc ghi, băng thông bộ nhớ có thể bão hòa.

Nếu tăng số luồng nhưng tổng lượng dữ liệu phải đọc không đổi, thời gian có thể gần như không giảm sau khi đạt giới hạn băng thông. Thậm chí, truy cập ngẫu nhiên hoặc ghi vào các vị trí gần nhau có thể làm cache miss và false sharing tăng.

False sharing xảy ra khi các luồng cập nhật những biến khác nhau nhưng các biến nằm trên cùng cache line. Phần cứng phải liên tục chuyển quyền sở hữu cache line giữa các lõi, dù về mặt logic các biến không chia sẻ.

### 5.5. NUMA và vị trí dữ liệu

Trên hệ thống NUMA, thời gian truy cập bộ nhớ phụ thuộc vào bộ nhớ nằm gần hay xa socket đang chạy luồng. Chia việc không tính đến vị trí dữ liệu có thể khiến nhiều luồng truy cập bộ nhớ từ xa, làm độ trễ và lưu lượng liên kết tăng.

Phân vùng dữ liệu theo nơi thực thi, giữ locality và hạn chế di chuyển dữ liệu có thể quan trọng hơn việc giảm thêm một tầng depth.

### 5.6. Mất cân bằng tải và tác vụ đuôi dài

Depth của DAG không phản ánh đầy đủ thời gian thực nếu các nhánh có thời lượng không đồng đều hoặc phụ thuộc dữ liệu. Một số worker có thể hoàn thành sớm trong khi một worker còn xử lý một nhánh lớn.

Thời gian hoàn tất bị quyết định bởi worker chậm nhất ở những điểm phải chờ đồng bộ. Work stealing và lập lịch động có thể giảm mất cân bằng, nhưng bản thân chúng cũng có chi phí.

### 5.7. Tranh chấp tài nguyên

Các luồng có thể tranh chấp lock, hàng đợi, bộ cấp phát bộ nhớ, bộ đệm I/O hoặc thiết bị tăng tốc. Khi tranh chấp tăng, thêm luồng có thể làm throughput giảm thay vì tăng.

Do đó, mức song song hữu dụng thường thấp hơn số lõi vật lý hoặc số task có thể tạo ra.

## 6. Một mô hình chẩn đoán thời gian thực

Khi phân tích chương trình thực tế, có thể phân rã thời gian quan sát thành các nhóm chi phí:

~~~text
T_real ~= T_compute + T_schedule + T_communication
         + T_synchronization + T_memory + T_imbalance
~~~

Đây là khung chẩn đoán, không phải đẳng thức chính xác cho mọi hệ thống. Các thành phần có thể chồng lấn: ví dụ, một luồng chờ dữ liệu đồng thời cũng là một phần thời gian không sử dụng CPU.

Một cách nhìn khác là xác định nút thắt chính:

- Nếu CPU luôn bận và work lớn, tổng công việc có thể đang chi phối.
- Nếu CPU nhàn rỗi nhưng worker chờ nhau, đường găng hoặc đồng bộ có thể chi phối.
- Nếu băng thông bộ nhớ gần bão hòa, thêm luồng khó cải thiện thời gian.
- Nếu task rất ngắn và số lượng quá lớn, chi phí lập lịch có thể chi phối.
- Nếu một vài worker chạy lâu hơn phần còn lại, mất cân bằng tải có thể là nguyên nhân.

Giảm depth chỉ trực tiếp tác động đến một phần trong các nguyên nhân này.

## 7. Đo lường speedup và hiệu suất song song

Gọi T_1 là thời gian chạy tuần tự và T_P là thời gian chạy trên P bộ xử lý. Speedup và hiệu suất song song:

~~~text
Speedup(P) = T_1 / T_P
Efficiency(P) = Speedup(P) / P
~~~

Hiệu suất gần 1 cho thấy các bộ xử lý được sử dụng hiệu quả so với mức tăng tốc lý tưởng tuyến tính. Hiệu suất thấp có thể đến từ phần tuần tự, overhead, giao tiếp, đồng bộ, tranh chấp bộ nhớ hoặc mất cân bằng tải.

### 7.1. Strong scaling và weak scaling

- **Strong scaling:** giữ nguyên kích thước bài toán và tăng P. Mục tiêu là giảm thời gian hoàn tất cùng một công việc.
- **Weak scaling:** tăng kích thước bài toán cùng với P để giữ lượng công việc trên mỗi bộ xử lý gần ổn định. Mục tiêu là xem hệ thống xử lý bài toán lớn hơn ra sao.

Một thuật toán có depth thấp có thể thể hiện tốt trong strong scaling ở một miền P nhưng không mở rộng tốt khi P tăng tiếp vì băng thông hoặc giao tiếp đã bão hòa.

### 7.2. Quy trình đo đáng tin cậy

1. Chọn cùng một tập đầu vào và cùng tiêu chí đúng đắn cho mọi phiên bản.
2. Đo thời gian wall-clock, không chỉ đếm số phép toán hoặc CPU time.
3. Chạy nhiều lần, tách thời gian khởi tạo, biên dịch, warm-up và thời gian xử lý nếu phù hợp.
4. Báo cáo median hoặc phân vị cùng độ phân tán; tránh chỉ chọn lần chạy nhanh nhất.
5. Thử nhiều giá trị P và nhiều kích thước đầu vào.
6. Đo throughput, speedup và efficiency.
7. Khi có thể, quan sát CPU utilization, cache miss, memory bandwidth, context switch, lock contention và lưu lượng giao tiếp.
8. So sánh với phiên bản tuần tự đã được tối ưu, không dùng một baseline tuần tự yếu làm chuẩn.

Đo lường nên giải thích được vì sao thời gian thay đổi, không chỉ đưa ra một con số speedup.

## 8. Granularity và ngưỡng song song hóa

Granularity là kích thước công việc trong mỗi task. Task quá lớn làm ít bộ xử lý có việc; task quá nhỏ làm chi phí tạo, xếp hàng và chuyển task chiếm tỷ lệ lớn.

Một mẫu chia để trị thường dùng ngưỡng:

~~~text
parallelSolve(input):
    if size(input) <= cutoff:
        return solveSequentially(input)
    split input into left and right
    run parallelSolve(left) and parallelSolve(right)
    combine the two results
~~~

Ngưỡng cutoff điều chỉnh trade-off:

- Cutoff quá lớn: số task ít, có thể không khai thác hết P bộ xử lý.
- Cutoff quá nhỏ: số task tăng, scheduler và đồng bộ tốn nhiều thời gian.
- Cutoff phù hợp: task đủ lớn để amortize overhead nhưng đủ nhiều để giữ các worker bận.

Ngưỡng tốt phụ thuộc kích thước dữ liệu, chi phí mỗi thao tác, phần cứng và runtime. Không nên chọn cutoff chỉ từ công thức depth; cần benchmark và đo overhead thực tế.

### 8.1. Khi nào nên giữ tuần tự?

Với đầu vào nhỏ, chạy tuần tự thường nhanh hơn vì không phải khởi tạo worker, phân vùng dữ liệu hoặc đồng bộ. Một thư viện song song tốt thường có đường chạy tuần tự cho các trường hợp nhỏ và chỉ mở rộng song song khi lợi ích dự kiến vượt chi phí quản lý.

Điều này không mâu thuẫn với việc thuật toán song song có depth thấp hơn. Depth mô tả cấu trúc phụ thuộc; cutoff quyết định khi nào cấu trúc đó có lợi trên phần cứng thực.

## 9. Những lỗi thường gặp

- **Đồng nhất depth với thời gian thực.** Depth chỉ đo đường phụ thuộc trong mô hình tính toán lý tưởng.
- **Chỉ tối ưu D mà bỏ qua W.** Tổng công việc tăng có thể làm W/P trở thành nút thắt.
- **Giả định có P bộ xử lý nghĩa là luôn dùng hiệu quả P bộ xử lý.** Task ít, task nhỏ hoặc mất cân bằng tải có thể làm nhiều worker nhàn rỗi.
- **Bỏ qua phần tuần tự.** Định luật Amdahl giới hạn speedup ngay cả khi phần còn lại song song hoàn hảo.
- **Không tính giao tiếp và đồng bộ.** Ít tầng hơn nhưng nhiều dữ liệu truyền hoặc barrier đắt hơn vẫn có thể chậm.
- **Bỏ qua băng thông và locality bộ nhớ.** Nhiều luồng có thể bão hòa bộ nhớ, tăng cache miss hoặc false sharing.
- **Tạo task quá mịn.** Chi phí scheduler, queue và context switch có thể lớn hơn phần tính toán.
- **Bỏ qua NUMA và tranh chấp tài nguyên.** Vị trí dữ liệu, lock, allocator và I/O ảnh hưởng wall-clock time.
- **Đánh giá bằng một lần chạy.** Nhiễu hệ thống, warm-up và tải nền làm kết quả không ổn định.
- **Dùng baseline tuần tự yếu.** Speedup lớn không có ý nghĩa nếu phiên bản tuần tự chưa được tối ưu công bằng.

## 10. Câu hỏi tự kiểm tra

1. Work W và depth D đo hai khía cạnh nào của đồ thị tính toán?
2. Vì sao thời gian lý tưởng trên P bộ xử lý không thể nhỏ hơn W/P hoặc D?
3. Định lý Brent mô tả điều gì và bỏ qua những chi phí nào của máy thật?
4. Khi nào giảm depth không làm giảm thời gian vì W/P đang chi phối?
5. Vì sao giảm depth bằng cách tăng work có thể làm chương trình chậm hơn?
6. Định luật Amdahl giới hạn speedup như thế nào khi còn phần tuần tự?
7. Giao tiếp và đồng bộ có thể làm mất lợi ích của ít tầng tính toán ra sao?
8. Băng thông bộ nhớ bão hòa ảnh hưởng thế nào đến việc tăng số luồng?
9. False sharing và NUMA gây ra chi phí gì?
10. Granularity quá nhỏ hoặc quá lớn gây vấn đề gì?
11. Strong scaling khác weak scaling ở điểm nào?
12. Khi benchmark thuật toán song song, vì sao cần đo wall-clock, nhiều lần chạy và nhiều giá trị P?

Giảm depth làm tăng khả năng khai thác song song, nhưng thời gian chạy thực là kết quả của cả work, đường găng, phần tuần tự, lập lịch, giao tiếp, đồng bộ và hệ thống bộ nhớ. Muốn chứng minh chương trình nhanh hơn, cần kết hợp mô hình work–depth với phân tích phần cứng và phép đo wall-clock trên môi trường đại diện.
