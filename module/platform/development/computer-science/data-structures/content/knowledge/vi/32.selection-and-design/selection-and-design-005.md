# Đánh đổi giữa bảo đảm xấu nhất, kỳ vọng và khấu hao

Khi chọn một cấu trúc dữ liệu hoặc thuật toán, chỉ nhìn vào một con số độ phức tạp có thể dẫn tới quyết định sai. Một thao tác có thể rất nhanh trong phần lớn trường hợp nhưng đôi lúc chậm; một thao tác khác có thể chậm riêng lẻ nhưng rẻ khi xét cả chuỗi thao tác. Vì vậy cần phân biệt ba kiểu bảo đảm:

- **Bảo đảm xấu nhất (worst-case):** giới hạn chi phí cho trường hợp tốn kém nhất.
- **Bảo đảm kỳ vọng (expected):** giới hạn chi phí trung bình theo một nguồn ngẫu nhiên hoặc phân bố xác suất đã nêu rõ.
- **Bảo đảm khấu hao (amortized):** giới hạn chi phí trung bình trên một chuỗi thao tác, kể cả khi có thao tác riêng lẻ rất đắt.

Ba khái niệm này trả lời những câu hỏi khác nhau. Worst-case giúp đặt giới hạn cho độ trễ; expected mô tả hiệu năng khi giả định về ngẫu nhiên hoặc dữ liệu được đáp ứng; amortized giải thích vì sao một thao tác đắt hiếm gặp vẫn có thể làm cho cả chuỗi thao tác rẻ. Một thuật toán có thể đồng thời có nhiều loại bảo đảm, chẳng hạn thao tác append trên hash table có thể có chi phí khấu hao O(1) cho việc mở rộng bảng và thời gian kỳ vọng O(1) cho xử lý va chạm khi hàm băm phân bố tốt.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Việc hiểu rõ ba loại bảo đảm giúp chọn cấu trúc theo yêu cầu thực tế: giới hạn độ trễ, thông lượng, tính ổn định và chi phí của cả vòng đời dữ liệu.

## 1. Ba câu hỏi khác nhau khi đọc độ phức tạp

Giả sử một ứng dụng thực hiện m thao tác trên cấu trúc dữ liệu. Ta cần hỏi:

1. **Một thao tác tệ nhất có thể tốn bao nhiêu?** Đây là câu hỏi worst-case.
2. **Nếu có ngẫu nhiên hoặc một phân bố đầu vào cụ thể, chi phí trung bình là bao nhiêu?** Đây là câu hỏi expected hoặc average-case.
3. **Tổng chi phí của cả chuỗi m thao tác bị chặn thế nào?** Đây là câu hỏi amortized.

Không nên thay thế câu trả lời của câu hỏi này bằng câu trả lời của câu hỏi khác. Một thao tác có expected O(1) không có nghĩa mọi lần gọi đều mất O(1). Một thao tác có amortized O(1) cũng có thể mất O(n) ở một lần cụ thể. Ngược lại, worst-case O(log n) cho mỗi thao tác là một bảo đảm mạnh hơn về độ trễ từng lần, nhưng cấu trúc đạt bảo đảm đó có thể cần nhiều metadata hoặc thao tác cập nhật phức tạp hơn.

### 1.1. Ví dụ trực quan: mảng động

Mảng động giữ một vùng nhớ liên tục có sức chứa capacity. Khi còn chỗ, append chỉ ghi một phần tử mới. Khi mảng đầy, nó cấp phát vùng lớn hơn, sao chép các phần tử cũ rồi thêm phần tử mới.

~~~text
Trước khi đầy:
capacity = 4
[A, B, C, D]

Append E:
capacity = 8
[A, B, C, D, E, _, _, _]
~~~

Lần append làm mảng đầy có thể phải sao chép n phần tử, nên chi phí riêng lẻ là O(n). Nhưng việc mở rộng chỉ xảy ra sau một số lượng append tăng theo cấp số nhân. Trên một chuỗi append, tổng số phần tử được sao chép là O(m), vì thế chi phí khấu hao mỗi append là O(1).

Ví dụ này cho thấy tại sao cần nói rõ loại bảo đảm. Nếu chỉ viết append là O(1), người đọc có thể hiểu nhầm đó là worst-case cho từng lần gọi.

## 2. Bảo đảm xấu nhất (worst-case)

Worst-case của một thao tác là chi phí lớn nhất có thể xảy ra trong phạm vi đầu vào và trạng thái mà ta xét. Với đầu vào kích thước n, nếu thao tác có worst-case O(log n), ta có một giới hạn tăng theo logarit ngay cả trong trường hợp bất lợi nhất.

### 2.1. Khi nào worst-case quan trọng?

- Hệ thống điều khiển hoặc thời gian thực cần giới hạn độ trễ.
- API công khai phải chống đầu vào được tạo có chủ đích để làm chậm hệ thống.
- Hệ thống có deadline, SLA hoặc ngân sách thời gian nghiêm ngặt.
- Tác vụ chạy trong vòng lặp cần tránh một lần dừng quá lâu.
- Ta cần chứng minh hiệu năng độc lập với phân bố đầu vào.

Worst-case không đảm bảo thời gian chạy thực tế luôn giống nhau. Nó chỉ giới hạn mức tăng theo mô hình phân tích. Hệ số hằng, cache miss, cấp phát, I/O và lập lịch vẫn ảnh hưởng thời gian đo được.

### 2.2. Ví dụ: cây tìm kiếm cân bằng

AVL tree và Red-Black tree duy trì bất biến cân bằng để chiều cao luôn là O(log n). Tìm kiếm, chèn và xóa có worst-case O(log n), nếu tính các thao tác trên cây và tái cân bằng theo mô hình chuẩn.

Một cây nhị phân tìm kiếm không cân bằng có thể trở thành một chuỗi:

~~~text
10
  \
   20
     \
      30
        \
         40
~~~

Khi đó tìm kiếm có thể phải đi qua n nút, tức O(n). Cây cân bằng trả thêm chi phí xoay và duy trì metadata để tránh trường hợp suy biến này.

### 2.3. Worst-case không phải lúc nào cũng là lựa chọn nhanh nhất

Một cấu trúc có worst-case tốt có thể có:

- Nút lớn hơn và nhiều metadata hơn.
- Nhiều nhánh điều kiện hơn trong mỗi thao tác.
- Chi phí cấp phát hoặc cập nhật cao hơn.
- Locality bộ nhớ kém hơn một cấu trúc đơn giản.

Ví dụ, hash table thường có truy cập kỳ vọng rất nhanh, trong khi cây cân bằng cho giới hạn O(log n) ổn định. Với tập khóa phù hợp và không có đầu vào đối kháng, hash table có thể nhanh hơn trên thực tế. Nếu đầu vào không đáng tin cậy hoặc cần giới hạn rõ ràng, cây cân bằng có thể là lựa chọn phù hợp hơn.

## 3. Bảo đảm kỳ vọng (expected)

Expected complexity là kỳ vọng toán học của chi phí theo một nguồn ngẫu nhiên được xác định. Nguồn ngẫu nhiên có thể đến từ:

- Thuật toán chọn ngẫu nhiên một pivot hoặc thứ tự xử lý.
- Cấu trúc được xây dựng bằng các mức ngẫu nhiên.
- Mô hình xác suất của dữ liệu đầu vào.
- Hàm băm hoặc seed ngẫu nhiên được giả định phân bố tốt.

Nếu T là biến ngẫu nhiên biểu diễn chi phí, kỳ vọng là:

~~~text
E[T] = sum over outcomes (probability(outcome) × cost(outcome))
~~~

Một giới hạn expected O(f(n)) nói rằng giá trị trung bình theo mô hình xác suất đang dùng tăng không nhanh hơn f(n). Nó không loại trừ một kết quả riêng lẻ có chi phí lớn hơn nhiều.

### 3.1. Expected khác average-case như thế nào?

Hai cách gọi này thường bị dùng lẫn nhau, nhưng nên nêu rõ biến nào được lấy trung bình:

- **Expected theo ngẫu nhiên của thuật toán:** giữ đầu vào cố định, lấy kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán.
- **Average-case theo phân bố đầu vào:** lấy trung bình theo một phân bố đầu vào đã chọn, thuật toán có thể hoàn toàn xác định.

Ví dụ, randomized quicksort có expected O(n log n) với một đầu vào cố định nếu pivot được chọn ngẫu nhiên độc lập theo quy tắc phù hợp. Average-case của quicksort xác định lại phụ thuộc phân bố thứ tự đầu vào và cách chọn pivot.

Nếu không nêu giả định xác suất, câu “trung bình O(1)” không đủ chính xác để đánh giá một cấu trúc dữ liệu.

### 3.2. Ví dụ: hash table

Với chaining, mỗi bucket giữ một danh sách các phần tử có cùng chỉ số băm. Gọi n là số khóa và m là số bucket; hệ số tải là:

~~~text
alpha = n / m
~~~

Nếu hàm băm phân bố khóa tương đối đều, độ dài bucket kỳ vọng tỷ lệ với alpha. Khi giữ alpha ở mức hằng số, tìm kiếm, chèn và xóa có thời gian kỳ vọng O(1).

Nhưng nếu mọi khóa rơi vào cùng một bucket, thao tác có thể phải duyệt n phần tử, tức worst-case O(n). Vì vậy:

- Expected O(1) dựa trên giả định phân bố băm phù hợp.
- Worst-case vẫn có thể là O(n).
- Giữ hệ số tải thấp và mở rộng bảng giúp duy trì hiệu năng thường gặp, nhưng không tự chứng minh worst-case O(1).

Với dữ liệu do người dùng kiểm soát, các khóa có thể được chọn để tạo nhiều va chạm nếu hàm băm yếu hoặc seed công khai. Hàm băm có khóa ngẫu nhiên làm giảm khả năng tấn công có chủ đích, nhưng cần chọn thư viện và chính sách phù hợp; không nên xem đó là chứng minh tuyệt đối rằng không thể có va chạm.

### 3.3. Ví dụ: randomized quicksort

Quicksort chọn pivot, phân hoạch mảng thành phần nhỏ hơn và lớn hơn pivot rồi đệ quy trên hai phần.

- Nếu pivot chia mảng gần cân bằng, độ sâu đệ quy khoảng O(log n).
- Nếu pivot liên tục là phần tử nhỏ nhất hoặc lớn nhất, tổng công việc có thể là O(n²).
- Nếu chọn pivot ngẫu nhiên, với một đầu vào cố định, expected số phép so sánh là O(n log n).

Kỳ vọng tốt không xóa bỏ trường hợp xấu. Một lần chạy cụ thể vẫn có thể gặp chuỗi pivot bất lợi.

### 3.4. Expected không mô tả đầy đủ độ trễ đuôi

Hai hệ thống có cùng expected latency vẫn có thể khác nhau nhiều ở p99 hoặc p99.9. Ví dụ, một thao tác thường mất 1 ms nhưng thỉnh thoảng mất 2 giây có thể có trung bình thấp trong workload nhẹ, nhưng gây timeout ở một số yêu cầu.

Khi đánh giá hệ thống tương tác hoặc dịch vụ, hãy xem cả phân vị độ trễ, tỷ lệ timeout và số lần xảy ra trường hợp chậm. Kỳ vọng là một đại lượng hữu ích, nhưng không thay thế phân tích worst-case hoặc tail latency.

## 4. Bảo đảm khấu hao (amortized)

Amortized analysis xem xét tổng chi phí của một chuỗi thao tác thay vì chỉ một thao tác riêng lẻ. Nếu mọi chuỗi gồm m thao tác có tổng chi phí O(m), ta nói chi phí khấu hao là O(1) cho mỗi thao tác.

~~~text
total_cost(operation_1, ..., operation_m) = O(m)
amortized_cost_per_operation = O(1)
~~~

Điểm quan trọng: amortized analysis không cần giả định xác suất. Nó có thể bảo đảm cho mọi chuỗi thao tác hợp lệ, kể cả chuỗi do đối thủ lựa chọn, miễn là các bất biến và mô hình chi phí được xác định.

Một thao tác riêng lẻ vẫn có thể tốn O(n). Bảo đảm khấu hao nói rằng các thao tác đắt đó không thể xuất hiện quá thường xuyên mà không được bù bởi nhiều thao tác rẻ trước hoặc sau.

### 4.1. Amortized không phải average-case

Average-case lấy trung bình theo một phân bố xác suất. Amortized lấy trung bình theo chuỗi thao tác và thường đưa ra giới hạn tổng cho mọi chuỗi.

Ví dụ:

- Mảng động append có amortized O(1) ngay cả khi không giả định người dùng append theo một phân bố ngẫu nhiên.
- Hash table lookup có expected O(1) dưới giả định về phân bố băm.
- Hash table resize có thể có amortized O(1) chi phí mở rộng trên chuỗi chèn, độc lập với việc mỗi lần lookup có phân bố xác suất nào.

Một hệ thống có thể có cả hai loại bảo đảm cùng lúc, nhưng phải phân tích từng nguồn chi phí riêng.

## 5. Ba phương pháp phân tích khấu hao

Ba kỹ thuật phổ biến là phương pháp tổng hợp (aggregate), phương pháp kế toán (accounting) và phương pháp thế năng (potential).

### 5.1. Phương pháp tổng hợp

Tính trực tiếp tổng chi phí của m thao tác rồi chia cho m. Nếu tổng chi phí luôn là O(m), chi phí khấu hao mỗi thao tác là O(1).

Phương pháp này thường dễ dùng khi có thể đếm số lần mỗi phần tử bị di chuyển hoặc xử lý.

### 5.2. Phương pháp kế toán

Gán cho mỗi thao tác một khoản phí khấu hao. Thao tác rẻ có thể trả nhiều hơn chi phí thực tế và để dành phần dư thành credit; thao tác đắt dùng credit đã tích lũy.

Tổng credit không được âm. Vì vậy, tổng phí khấu hao luôn đủ chi trả tổng chi phí thực tế.

### 5.3. Phương pháp thế năng

Định nghĩa một hàm thế năng Phi phản ánh lượng công việc hoặc chi phí tiềm ẩn đang tích lũy trong cấu trúc. Thế năng phải được chọn sao cho không âm, hoặc có một cận dưới hằng số phù hợp.

Với trạng thái D_i sau thao tác i:

~~~text
amortized_cost_i = actual_cost_i + Phi(D_i) - Phi(D_(i-1))
~~~

Tổng qua m thao tác:

~~~text
sum(amortized_cost_i)
  = sum(actual_cost_i) + Phi(D_m) - Phi(D_0)
~~~

Nếu Phi(D_m) không nhỏ hơn một cận dưới cố định, tổng chi phí thực tế được chặn bởi tổng chi phí khấu hao cộng một hằng số ban đầu. Một thao tác rẻ có thể làm thế năng tăng; thao tác đắt làm thế năng giảm để trả cho phần công việc đã tích lũy.

## 6. Ví dụ đầy đủ: append trên mảng động

Giả sử mảng có capacity C và size n. Khi n nhỏ hơn C, append ghi phần tử mới với chi phí O(1). Khi n = C, mảng cấp phát capacity 2C, sao chép C phần tử cũ và ghi phần tử mới.

### 6.1. Tổng số phần tử được sao chép

Nếu bắt đầu với capacity 1 và thực hiện m lần append, các lần mở rộng xảy ra ở kích thước:

~~~text
1, 2, 4, 8, 16, ...
~~~

Tổng số phần tử đã sao chép trước khi đạt kích thước m bị chặn bởi:

~~~text
1 + 2 + 4 + ... + 2^k < 2^(k+1) = O(m)
~~~

Mỗi append còn có một thao tác ghi phần tử mới, tổng cộng O(m). Vì vậy, tổng chi phí m lần append là O(m), và chi phí khấu hao mỗi append là O(1).

### 6.2. Phân tích bằng thế năng

Gọi C là capacity và n là số phần tử hiện có. Chọn hàm thế năng:

~~~text
Phi(n, C) = max(0, 2n - C)
~~~

Khi append không cần mở rộng:

- Chi phí thực tế là 1 lần ghi.
- n tăng 1, C giữ nguyên.
- Thế năng tăng nhiều nhất 2.
- Chi phí khấu hao không vượt quá 3.

Khi mảng đầy, n = C:

- Chi phí thực tế gồm C lần sao chép và 1 lần ghi, tức C + 1.
- Sau khi mở rộng, capacity mới là 2C và size là C + 1.
- Thế năng cũ là C; thế năng mới là 2.
- Chi phí khấu hao là (C + 1) + 2 - C = 3.

Do đó, chi phí khấu hao của append bị chặn bởi hằng số trong mô hình này, dù một lần mở rộng riêng lẻ có chi phí O(n).

### 6.3. Điều mà amortized O(1) không nói

Amortized O(1) không có nghĩa:

- Mọi lần append đều hoàn thành trong cùng một khoảng thời gian.
- Không có lần cấp phát lớn hoặc pause do allocator.
- Không có giới hạn bộ nhớ do capacity tăng.
- Mọi API append trong mọi ngôn ngữ đều có cùng chính sách tăng capacity.

Nó chỉ mô tả tổng số công việc theo mô hình phân tích. Nếu một request có deadline cứng, độ trễ O(n) của lần resize vẫn có thể không chấp nhận được.

## 7. Ví dụ: stack có multipop

Stack hỗ trợ:

- push(x): thêm một phần tử.
- pop(): bỏ một phần tử trên đỉnh.
- multipop(k): bỏ tối đa k phần tử trên đỉnh.

Một lần multipop(k) có thể bỏ k phần tử, nên chi phí riêng lẻ là O(k), tối đa O(n).

Nhưng với chuỗi thao tác bắt đầu từ stack rỗng, mỗi phần tử được push đúng một lần và chỉ có thể bị pop một lần. Vì vậy, tổng số lần bỏ phần tử trong tất cả multipop không vượt tổng số lần push:

~~~text
total_push_work <= m
total_pop_work <= total_push_work
total_cost = O(m)
~~~

Chi phí khấu hao của push, pop và multipop là O(1) mỗi thao tác. Kết luận vẫn đúng cho mọi chuỗi thao tác hợp lệ, không cần giả định xác suất về số lần gọi multipop.

### 7.1. Phân tích bằng thế năng

Chọn Phi = số phần tử hiện có trong stack.

- push có chi phí thực tế 1 và làm Phi tăng 1, nên chi phí khấu hao là 2.
- pop có chi phí thực tế 1 và làm Phi giảm 1, nên chi phí khấu hao là 0.
- multipop bỏ k phần tử có chi phí thực tế k và làm Phi giảm k, nên chi phí khấu hao là 0.

Thế năng không âm vì kích thước stack không âm. Phần công việc bỏ phần tử đã được trả trước bởi các thao tác push.

## 8. Ví dụ bảo đảm trên các cấu trúc dữ liệu

| Cấu trúc / thao tác | Worst-case | Expected hoặc average-case | Amortized |
|---|---:|---:|---:|
| Mảng động: get(i) | O(1) | O(1) | O(1) |
| Mảng động: append | O(n) khi resize | Không cần giả định ngẫu nhiên | O(1) |
| Danh sách liên kết đơn: truy cập vị trí i | O(n) | O(n) với vị trí bất kỳ không có phân bố đặc biệt | Không cải thiện chỉ nhờ khấu hao |
| Hash table: tìm khóa | O(n) | O(1) dưới giả định băm phù hợp và hệ số tải bị chặn | Không tự biến worst-case va chạm thành O(1) |
| Hash table: chèn có mở rộng | O(n) trong một lần rehash hoặc va chạm | O(1) kỳ vọng nếu băm phân bố tốt | Mở rộng hình học có chi phí O(1) khấu hao |
| AVL / Red-Black tree: tìm, chèn, xóa | O(log n) | O(log n) | O(log n) |
| Treap / Skip list: tìm kiếm | O(n) | O(log n) theo ngẫu nhiên cấu trúc | Không phải amortized O(log n) chỉ từ expected bound |
| Binary heap: insert / extract-min | O(log n) | O(log n) | O(log n) |
| Union-Find với union by rank và path compression | Một thao tác có thể đi qua O(log n) nút theo rank invariant | Không cần giả định ngẫu nhiên | O(alpha(n)) khấu hao cho mỗi thao tác trong giới hạn chuỗi chuẩn |

Bảng này dùng mô hình chi phí chuẩn và giả định được ghi trong từng ô. Không được suy ra rằng một thao tác có cả ba bảo đảm chỉ vì một cột có độ phức tạp nhỏ.

### 8.1. AVL và Red-Black tree

Cây cân bằng có worst-case O(log n) cho tìm kiếm và cập nhật. Đây là bảo đảm xác định, không phụ thuộc seed ngẫu nhiên hoặc phân bố khóa.

### 8.2. Treap và Skip list

Treap và Skip list dùng ngẫu nhiên để tạo chiều cao hoặc mức phân tầng có kỳ vọng tốt. Thao tác thường có expected O(log n), nhưng một cấu hình ngẫu nhiên bất lợi vẫn có thể tạo cấu trúc suy biến và chi phí O(n).

### 8.3. Union-Find

Union-Find với union by rank/size và path compression có tổng chi phí O((n + m) alpha(n)) khi tính n thao tác khởi tạo và m thao tác union/find; nếu n đã được tính trong tổng số thao tác, thường viết O(m alpha(n)). Đây là bảo đảm khấu hao rất tốt, không phải expected bound dựa trên dữ liệu ngẫu nhiên. Hàm alpha là inverse Ackermann và tăng cực kỳ chậm.

### 8.4. Heap nhị phân

Với mảng heap có n phần tử, insert và extract-min có worst-case O(log n) vì mỗi thao tác đi qua tối đa chiều cao cây. Peek-min là O(1). Không cần ngẫu nhiên hoặc phân tích khấu hao để đạt các giới hạn này.

## 9. Ví dụ thuật toán: chọn QuickSort, MergeSort hay HeapSort

Các thuật toán sắp xếp thể hiện rõ đánh đổi giữa tốc độ thường gặp, giới hạn xấu nhất và bộ nhớ phụ.

| Thuật toán | Worst-case thời gian | Expected / average thời gian | Bộ nhớ phụ điển hình |
|---|---:|---:|---:|
| Randomized QuickSort | O(n²) | O(n log n) expected với pivot ngẫu nhiên | O(log n) stack kỳ vọng; có thể O(n) trong trường hợp xấu |
| MergeSort | O(n log n) | O(n log n) | O(n) cho mảng phụ trong cách cài đặt phổ biến |
| HeapSort | O(n log n) | O(n log n) | O(1) ngoài mảng nếu cài đặt in-place |

Nếu cần hiệu năng nhanh trong nhiều workload và chấp nhận xác suất hiếm gặp, randomized QuickSort có thể hấp dẫn. Nếu cần giới hạn worst-case rõ ràng và bộ nhớ phụ ổn định, HeapSort hoặc MergeSort có thể phù hợp hơn.

Một số thư viện dùng Introsort: bắt đầu bằng quicksort, theo dõi độ sâu đệ quy và chuyển sang heapsort khi nguy cơ suy biến xuất hiện. Cách kết hợp này giữ hiệu năng thường gặp của quicksort đồng thời bảo đảm worst-case O(n log n) cho phần sắp xếp. Chi tiết triển khai và lựa chọn thuật toán phụ thuộc thư viện.

### 9.1. Quickselect

Quickselect tìm phần tử thứ k mà không sắp xếp toàn bộ mảng:

- Expected O(n) nếu chọn pivot ngẫu nhiên theo mô hình chuẩn.
- Worst-case O(n²) nếu liên tục phân hoạch rất lệch.

Median of Medians có thể đạt worst-case O(n), nhưng hệ số hằng và độ phức tạp triển khai thường lớn hơn. Nếu đầu vào không đáng tin cậy và giới hạn worst-case quan trọng, đây là một đánh đổi cần cân nhắc.

## 10. Khi một thao tác có cả expected và amortized

Một hash table thường kết hợp nhiều cơ chế:

1. Hàm băm phân phối khóa vào bucket hoặc slot.
2. Hệ số tải được theo dõi để giữ bảng không quá đầy.
3. Khi vượt ngưỡng, bảng được cấp phát lớn hơn và các khóa được chèn lại.

Ta có thể phân tích hai nguồn chi phí riêng:

- **Va chạm:** tìm kiếm hoặc chèn có expected O(1) dưới giả định phân bố băm tốt và hệ số tải bị chặn.
- **Mở rộng:** một lần rehash có thể tốn O(n), nhưng mở rộng theo cấp số nhân làm tổng chi phí rehash trên m lần chèn là O(m), tức O(1) khấu hao mỗi lần chèn.

Vì thế, trong mô hình thông thường, thao tác chèn có expected amortized O(1). Cách nói này cần nêu rõ cả hai giả định: phân bố băm cho chi phí va chạm và chính sách tăng capacity hình học cho chi phí mở rộng.

Nếu kẻ tấn công tạo được nhiều va chạm, phần expected về băm có thể không còn phù hợp. Amortized bound của việc mở rộng bảng vẫn có thể đúng, nhưng nó không cứu được chi phí duyệt một bucket dài O(n).

## 11. Randomized guarantee và adversary

Expected bound của thuật toán ngẫu nhiên phụ thuộc vào cách mô hình hóa đối thủ.

- **Oblivious adversary:** chọn đầu vào trước khi biết các lựa chọn ngẫu nhiên của thuật toán.
- **Adaptive adversary:** có thể quan sát hành vi hoặc kết quả trước đó rồi chọn bước tiếp theo.

Một chứng minh expected O(log n) cho Skip list hoặc Treap thường giả định các mức hoặc priority được chọn ngẫu nhiên độc lập với thứ tự khóa đầu vào. Nếu đối thủ biết seed hoặc có thể điều khiển priority, giả định đó có thể bị phá vỡ.

Một số hệ thống dùng seed bí mật hoặc tái tạo ngẫu nhiên để làm khó việc tạo đầu vào đối kháng. Dù vậy, nếu cần giới hạn độ trễ tuyệt đối, cấu trúc có worst-case xác định thường dễ lập luận hơn.

### 11.1. Ngẫu nhiên hóa không sửa được mọi worst-case

Randomized quicksort có xác suất rất thấp gặp chuỗi pivot xấu khi n lớn, nhưng xác suất không bằng 0. Expected O(n log n) không phải cam kết rằng mọi lần chạy đều có thời gian O(n log n).

Nếu hệ thống phải đáp ứng deadline cứng, có thể chọn thuật toán worst-case tốt, dùng fallback xác định hoặc giới hạn kích thước đầu vào.

## 12. Độ trễ từng lần, thông lượng và chi phí khấu hao

Ba loại bảo đảm có ý nghĩa vận hành khác nhau:

- **Worst-case per operation:** hữu ích khi mỗi request có deadline.
- **Expected per operation:** hữu ích khi đánh giá hiệu năng trung bình theo mô hình xác suất.
- **Amortized over a sequence:** hữu ích khi thao tác đắt hiếm gặp được bù bởi nhiều thao tác rẻ.

Một mảng động có thể đạt thông lượng append cao vì chi phí tổng thấp, nhưng một lần resize có thể làm một request chậm. Nếu các lần append nằm trên đường xử lý yêu cầu thời gian thực, có thể cần:

- Dự trữ capacity trước khi vào giai đoạn deadline.
- Chia nhỏ việc chuyển dữ liệu qua nhiều bước (incremental migration).
- Dùng cấu trúc không cần resize toàn bộ tại một thời điểm.
- Chấp nhận thêm metadata hoặc locality kém hơn để có giới hạn từng thao tác tốt hơn.

Incremental migration phân tán việc sao chép qua nhiều thao tác, nhưng làm tăng độ phức tạp truy cập vì dữ liệu có thể nằm ở vùng cũ và vùng mới trong giai đoạn chuyển tiếp. Cần xác định bất biến và quy tắc tìm kiếm trong cả hai vùng.

## 13. Đánh đổi về bộ nhớ và độ phức tạp triển khai

Đạt worst-case tốt thường cần duy trì metadata hoặc bất biến cấu trúc. Expected bound có thể cần random seed, bộ sinh số ngẫu nhiên hoặc hàm băm được chọn cẩn thận. Amortized bound có thể dựa vào capacity dư, credit hoặc cấu trúc lưu trữ phụ.

| Mục tiêu | Lợi ích | Chi phí hoặc giới hạn |
|---|---|---|
| Worst-case chặt | Giới hạn độ trễ và dễ chứng minh | Có thể thêm metadata, thao tác cân bằng hoặc hệ số hằng |
| Expected tốt | Hiệu năng trung bình cao trong mô hình phù hợp | Phụ thuộc giả định xác suất; vẫn có tail chậm |
| Amortized tốt | Tổng chi phí chuỗi thao tác thấp | Một số thao tác riêng lẻ vẫn đắt |
| Kết hợp nhiều bảo đảm | Phù hợp workload phức tạp | Phân tích và triển khai khó hơn |

Không nên chọn cấu trúc chỉ dựa trên ký hiệu O. Hãy đo hệ số hằng, cấp phát, cache locality, số lần I/O, tail latency và lượng bộ nhớ phụ trên dữ liệu đại diện.

## 14. Quy trình lựa chọn bảo đảm phù hợp

1. **Xác định deadline:** có cần giới hạn thời gian cho từng thao tác hay chỉ cần thông lượng trung bình?
2. **Xác định nguồn ngẫu nhiên:** kỳ vọng đến từ thuật toán, dữ liệu hay hàm băm? Ai kiểm soát seed và đầu vào?
3. **Xác định chuỗi thao tác:** có thao tác resize, rebuild, compaction hoặc batch nào tạo chi phí lớn theo chu kỳ không?
4. **Tách các nguồn chi phí:** tìm kiếm, cập nhật, cấp phát, resize, va chạm và I/O cần được phân tích riêng.
5. **Xác định đối thủ:** đầu vào có thể bị tạo có chủ đích để làm suy giảm hiệu năng không?
6. **Đánh giá bộ nhớ:** capacity dư, metadata, bản sao tạm và cấu trúc phụ tốn bao nhiêu?
7. **Đo tail latency:** ngoài trung bình, xem p95, p99, p99.9 và tỷ lệ timeout.
8. **Chọn cấu trúc:** cây cân bằng cho worst-case, hash table cho expected lookup dưới giả định phù hợp, mảng động cho append amortized, hoặc cấu trúc kết hợp.
9. **Kiểm chứng giả định:** thử dữ liệu đã sắp xếp, khóa va chạm, workload burst và chuỗi thao tác dài.

### 14.1. Ma trận quyết định

| Yêu cầu chính | Hướng lựa chọn thường phù hợp |
|---|---|
| Deadline cứng cho từng thao tác | Ưu tiên worst-case chặt, tránh resize hoặc rebuild không kiểm soát |
| Nhiều truy vấn khóa, đầu vào đáng tin cậy | Hash table với giả định băm và hệ số tải được quản lý |
| Nhiều truy vấn khóa, cần giới hạn rõ ràng | AVL, Red-Black tree hoặc B-tree |
| Append liên tục, cần thông lượng cao | Mảng động với amortized O(1) |
| Cập nhật theo chuỗi và chi phí nén/cân bằng theo chu kỳ | Phân tích amortized, cân nhắc incremental work |
| Dữ liệu có thể đối kháng | Tránh phụ thuộc vào giả định phân bố không được bảo vệ |
| Cần độ trễ đuôi thấp | Đo p99/p99.9 và chọn cấu trúc có giới hạn từng thao tác phù hợp |

Ma trận chỉ là điểm bắt đầu. Cấu trúc cuối cùng cần phù hợp với cả thao tác chính, kích thước dữ liệu, phân bố khóa và giới hạn bộ nhớ.

## 15. Các lỗi thường gặp

### Gọi amortized O(1) là worst-case O(1)

Append của mảng động có thể sao chép cả mảng ở một lần resize. Hãy ghi rõ O(1) khấu hao và worst-case O(n) cho một lần append.

### Gọi expected O(1) là O(1) vô điều kiện

Hash table phụ thuộc phân bố băm và hệ số tải. Nếu giả định không được bảo đảm, cần ghi rõ worst-case O(n).

### Nhầm average-case với amortized

Average-case phụ thuộc phân bố đầu vào; amortized phân tích tổng chi phí trên chuỗi thao tác. Một bảo đảm amortized có thể đúng cho mọi chuỗi hợp lệ mà không cần phân bố xác suất.

### Chỉ báo cáo giá trị trung bình

Một expected latency thấp có thể che giấu các lần chậm hiếm gặp. Hãy báo cáo phân vị và worst-case phù hợp với yêu cầu hệ thống.

### Bỏ qua giả định của đối thủ

Randomized structure có thể mất lợi thế nếu seed bị lộ hoặc đầu vào được điều khiển thích nghi. Hãy nêu rõ mô hình đối thủ và nguồn ngẫu nhiên.

### Cộng nhầm các bảo đảm

Một thao tác có chi phí tìm kiếm expected O(1) và resize amortized O(1) không tự động có worst-case O(1). Cần phân tích tổng theo đúng mô hình xác suất và chuỗi thao tác.

### Dùng Big-O thay cho benchmark

Hai cấu trúc cùng O(log n) có thể khác nhiều về số lần cấp phát, cache miss và hệ số hằng. Phân tích lý thuyết và đo thực nghiệm bổ sung cho nhau.

## 16. Bài tập tự kiểm tra

### Bài 1

Một mảng động có n phần tử. Lần append tiếp theo làm capacity tăng gấp đôi và phải sao chép n phần tử. Hãy nêu worst-case và amortized cost của append trên chuỗi thao tác.

**Đáp án:** Worst-case của lần append resize là O(n). Trên chuỗi m lần append với tăng capacity hình học, tổng số phần tử sao chép là O(m), nên amortized O(1) mỗi append.

### Bài 2

Một hash table có n khóa và mọi khóa cùng rơi vào một bucket. Chi phí tìm một khóa là bao nhiêu?

**Đáp án:** Worst-case O(n) với chaining. Expected O(1) chỉ đúng dưới giả định phân bố băm phù hợp và hệ số tải được giữ ở mức hằng số.

### Bài 3

Một stack hỗ trợ multipop(k). Một lần multipop có thể mất O(n). Vì sao chi phí khấu hao mỗi thao tác vẫn là O(1)?

**Đáp án:** Mỗi phần tử chỉ được push một lần và pop tối đa một lần. Tổng số lần bỏ phần tử trên mọi multipop không vượt tổng số lần push; tổng công việc của m thao tác là O(m).

### Bài 4

Randomized quicksort có expected O(n log n). Có thể kết luận thời gian của mọi lần chạy là O(n log n) không?

**Đáp án:** Không. Expected là trung bình theo lựa chọn pivot ngẫu nhiên. Một chuỗi pivot bất lợi vẫn có thể tạo worst-case O(n²).

### Bài 5

Một hệ thống có deadline 5 ms cho từng thao tác append. Mảng động có amortized O(1), nhưng resize có thể sao chép hàng triệu phần tử. Bảo đảm khấu hao có đủ không?

**Đáp án:** Không đủ để chứng minh deadline từng thao tác. Cần dự trữ capacity, dùng incremental migration hoặc chọn cấu trúc có giới hạn worst-case phù hợp.

### Bài 6

Union-Find với union by rank và path compression có O(alpha(n)) khấu hao mỗi thao tác trong chuỗi chuẩn. Có cần giả định các khóa được chọn ngẫu nhiên không?

**Đáp án:** Không. Đây là kết quả amortized dựa trên cấu trúc và chuỗi thao tác, không phải expected bound dựa trên phân bố đầu vào.

## 17. Ghi nhớ

Worst-case giới hạn chi phí của trường hợp tệ nhất cho từng thao tác hoặc đầu vào. Expected là kỳ vọng theo một nguồn ngẫu nhiên hay phân bố xác suất được nêu rõ. Amortized giới hạn tổng chi phí trên một chuỗi thao tác và không cần giả định xác suất; một thao tác riêng lẻ vẫn có thể rất đắt.

Mảng động append là ví dụ amortized O(1) nhưng worst-case O(n) ở lần resize. Hash table có lookup expected O(1) dưới giả định băm phù hợp nhưng worst-case O(n). Cây cân bằng có worst-case O(log n); Treap và Skip list thường có expected O(log n); Union-Find có amortized O(alpha(n)) cho chuỗi thao tác chuẩn. Khi thiết kế, hãy nêu rõ giả định, tách từng nguồn chi phí và chọn loại bảo đảm theo deadline, workload, khả năng bị đối kháng, bộ nhớ và độ trễ đuôi mà hệ thống cần.
