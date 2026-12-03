# Chi phí duy trì bản tóm tắt dữ liệu trong mô hình dòng

Trong mô hình dòng dữ liệu, thuật toán không lưu toàn bộ lịch sử đầu vào mà duy trì một bản tóm tắt (summary) đủ để trả lời một nhóm truy vấn. Bản tóm tắt phải được cập nhật mỗi khi phần tử mới đến; vì vậy chi phí không chỉ là lượng bộ nhớ đang giữ mà còn gồm thời gian cập nhật, thời gian truy vấn, sai số và chi phí kết hợp các bản tóm tắt.

Một summary nhỏ có thể tiết kiệm bộ nhớ nhưng làm tăng sai số hoặc khiến truy vấn đắt hơn. Ngược lại, giảm sai số thường đòi hỏi thêm bộ đếm, mẫu hoặc trạng thái. Phân tích đúng phải xem các tài nguyên này cùng lúc và nêu rõ bảo đảm chính xác của kết quả.

Bài học xây dựng mô hình chi phí duy trì summary, phân biệt cập nhật worst-case/amortized/expected, phân tích các ví dụ bộ đếm, reservoir sampling và Count-Min Sketch, cùng các vấn đề merge, cửa sổ trượt và cập nhật xóa.

## 1. Bản tóm tắt trạng thái

Cho dòng dữ liệu:

~~~text
S = (a_1, a_2, ..., a_n)
~~~

Summary sau khi xử lý t phần tử được ký hiệu S_t. Thuật toán khởi tạo S_0 và cập nhật:

~~~text
S_t = Update(S_(t-1), a_t)
~~~

Truy vấn được trả lời từ summary:

~~~text
answer = Query(S_t, q)
~~~

Summary có thể là bộ đếm, tập mẫu, bảng băm rút gọn, sketch xác suất, heap nhỏ hoặc một cấu trúc kết hợp nhiều thành phần. Nó không nhất thiết giữ đủ thông tin để tái tạo dòng ban đầu; mục tiêu là giữ đủ thông tin cho truy vấn đã xác định.

## 2. Các thành phần chi phí cần đo

Một bản tóm tắt streaming nên được mô tả bằng ít nhất các đại lượng sau:

1. **Space:** số bit hoặc word cần để lưu trạng thái.
2. **Update time:** thời gian xử lý một phần tử mới và sửa summary.
3. **Query time:** thời gian trả lời một truy vấn từ summary.
4. **Error:** sai số cộng, sai số tương đối, sai số hạng hoặc xác suất thất bại.
5. **Merge cost:** chi phí kết hợp các summary từ nhiều phân vùng dữ liệu, nếu thuật toán hỗ trợ.
6. **Initialization and finalization:** chi phí tạo cấu trúc, cấp phát bộ nhớ và xuất kết quả cuối.

Nếu dòng có n phần tử, thời gian duy trì tổng thể thường được viết:

~~~text
T_total = T_init + sum_(t=1)^n T_update(t) + T_query
~~~

Không nên chỉ báo cáo kích thước summary mà bỏ qua thời gian cập nhật. Một summary nhỏ nhưng mỗi phần tử đến phải quét toàn bộ trạng thái có thể rất đắt.

## 3. Space và update time

### 3.1. Bộ nhớ theo bit

Nếu summary có k bộ đếm, mỗi bộ đếm cần b bit, riêng phần bộ đếm đã dùng k*b bit. Cần cộng thêm seed hàm băm, chỉ số, bộ đếm số phần tử, metadata và vùng đệm nếu chúng thuộc mô hình.

Một phần tử thuộc miền U cần khoảng log_2(U) bit để lưu chính xác. Vì vậy lưu k khóa thường cần O(k log U) bit, không phải O(k) bit.

Khi so sánh hai summary, phải dùng cùng đơn vị: bit, byte, word hoặc số ô. O(k) counters không có nghĩa là O(k) bits.

Các cận thời gian cập nhật O(1) trong những ví dụ sau được hiểu theo mô hình word-RAM, với word đủ rộng để chứa chỉ số và bộ đếm đang xét, đồng thời phép băm được giả định có thời gian hằng số. Nếu phân tích bit complexity, cần tính chi phí thao tác theo số bit của toán hạng.

### 3.2. Worst-case, amortized và expected update time

Chi phí cập nhật có thể được công bố theo ba cách:

- **Worst-case:** mỗi phần tử mới đều được xử lý trong tối đa một số thao tác đã nêu.
- **Amortized:** tổng chi phí trên mọi chuỗi n cập nhật được chặn, dù một số cập nhật riêng lẻ có thể đắt.
- **Expected:** chi phí trung bình theo lựa chọn ngẫu nhiên của thuật toán hoặc hàm băm.

Ví dụ, một bảng động có thể thỉnh thoảng phải cấp phát vùng nhớ mới và sao chép toàn bộ phần tử. Một lần cập nhật riêng lẻ có thể tốn O(k), nhưng tổng chi phí trên n lần chèn vẫn có thể là O(n), tức O(1) amortized mỗi lần.

Với thuật toán ngẫu nhiên, cần nói rõ kỳ vọng lấy theo nguồn ngẫu nhiên nào và có bảo đảm đồng đều với mọi dòng đầu vào hay không.

### 3.3. Update time có phụ thuộc kích thước summary?

Nếu summary có k phần tử, một cập nhật có thể:

- O(1) nếu chỉ tăng một bộ đếm.
- O(log k) nếu cập nhật heap hoặc cây cân bằng.
- O(k) nếu cần quét hoặc giảm tất cả bộ đếm.

Vì vậy, summary dùng ít bộ nhớ hơn không đảm bảo cập nhật nhanh hơn. Cần phân tích cấu trúc dữ liệu và đường đi của mỗi cập nhật.

## 4. Ví dụ 1: bộ đếm chính xác

Nếu chỉ cần đếm số phần tử đã đến, summary chỉ gồm một bộ đếm c:

~~~text
initialize: c = 0
update:     c = c + 1
query:      return c
~~~

Sau n phần tử, c = n chính xác. Bộ nhớ là O(log n) bit, update time O(1), query time O(1), không có sai số.

Nếu cần đếm tổng các số nguyên không âm không vượt U, bộ tích lũy có thể đạt nU, nên cần O(log(nU + 1)) bit. Đây là ví dụ cho thấy bộ nhớ phụ thuộc miền giá trị và độ dài dòng, không chỉ số lượng biến trạng thái.

## 5. Ví dụ 2: reservoir sampling

Reservoir sampling giữ một mẫu đều k phần tử từ dòng dài n mà không lưu toàn bộ dòng.

Chi phí chính:

- Space: O(k log U + log n) bit nếu mỗi phần tử thuộc miền U và cần bộ đếm vị trí.
- Passes: một lượt.
- Update time: O(1) expected mỗi phần tử cho thao tác chọn vị trí và thay thế.
- Query time: O(k) để xuất mẫu.
- Error: không có sai lệch lấy mẫu; mọi tập con kích thước k có xác suất như nhau, nhưng kết quả là mẫu chứ không phải toàn bộ dữ liệu.

Điểm quan trọng là mục tiêu truy vấn quyết định summary có đủ hay không. Reservoir phù hợp cho lấy mẫu, nhưng không thể trả lời chính xác tần suất của mọi khóa trong dòng.

## 6. Ví dụ 3: Count-Min Sketch

Count-Min Sketch xấp xỉ tần suất các khóa trong dòng insertion-only. Nó dùng d hàng, mỗi hàng w bộ đếm và một hàm băm cho hàng đó.

Với tham số sai số cộng epsilon và xác suất thất bại delta, một cấu hình chuẩn là:

~~~text
w = ceil(e / epsilon)
d = ceil(ln(1 / delta))
~~~

Các chi phí:

- Space: O((1/epsilon) log(1/delta)) bộ đếm.
- Nếu mỗi bộ đếm cần O(log n) bit, phần bộ nhớ bộ đếm là O((1/epsilon) log(1/delta) log n) bit.
- Update time: O(log(1/delta)) vì mỗi phần tử cập nhật một ô ở mỗi hàng.
- Query time: O(log(1/delta)) để lấy min trên các hàng.
- Error: với một khóa truy vấn cố định, ước lượng không nhỏ hơn tần suất thật và sai số cộng không vượt epsilon * ||f||_1 với xác suất ít nhất 1 - delta.

Giảm epsilon làm tăng chiều rộng w và bộ nhớ. Giảm delta làm tăng số hàng d, do đó tăng cả bộ nhớ, update time và query time. Sai số và xác suất thất bại là các tham số tài nguyên, không phải chỉ số phụ.

Count-Min Sketch chuẩn dựa trên tần suất không âm. Nếu dòng có cập nhật âm, cần cấu trúc khác hoặc một định lý được chứng minh cho mô hình turnstile tương ứng.

## 7. Mergeability và duy trì summary phân tán

Trong hệ thống phân tán, mỗi worker có thể duy trì summary cho một phần dòng. Nếu summary có phép merge, hệ thống kết hợp các trạng thái cục bộ mà không cần gửi toàn bộ dữ liệu thô.

Với Count-Min Sketch, hai bảng có cùng kích thước và cùng hàm băm có thể được gộp bằng cách cộng từng ô:

~~~text
Merged[r, c] = Sketch_A[r, c] + Sketch_B[r, c]
~~~

Chi phí merge là O(w*d) bộ đếm. Kết quả tương đương sketch tạo từ hợp hai dòng, vì các cập nhật không âm được cộng vào cùng ô. Nếu hai worker dùng seed hoặc hàm băm khác nhau, không thể cộng trực tiếp các bảng như trên; cấu hình hash phải tương thích.

Một summary mergeable giúp giảm giao tiếp dữ liệu thô nhưng vẫn có chi phí truyền trạng thái. Nếu có q worker, tổng dữ liệu summary truyền đi có thể cỡ q lần kích thước summary, trừ khi dùng cây gộp nhiều tầng.

Không phải summary nào cũng mergeable. Khi thiết kế summary cho pipeline phân tán, cần nêu phép merge, tính kết hợp, điều kiện tương thích và chi phí truyền dữ liệu.

## 8. Cửa sổ trượt và cập nhật xóa

Một số ứng dụng không cần thống kê toàn bộ lịch sử mà chỉ cần dữ liệu trong W phần tử hoặc W đơn vị thời gian gần nhất.

Summary insertion-only có thể không hỗ trợ loại bỏ phần tử đã hết hạn. Ví dụ, bộ đếm tổng tích lũy không thể khôi phục tổng của cửa sổ hiện tại nếu không biết đóng góp của phần tử đã rời cửa sổ.

Các cách tiếp cận thường gặp:

- Chia thời gian thành các pane và giữ summary riêng cho từng pane; khi pane hết hạn, loại bỏ toàn bộ summary của pane đó.
- Duy trì nhiều mức summary có kích thước tăng theo cấp số nhân để xấp xỉ cửa sổ trượt.
- Dùng sketch hỗ trợ cập nhật âm hoặc cấu trúc chuyên biệt cho sliding window.

Các cách này có chi phí bổ sung về số summary, bộ nhớ, merge, cập nhật biên cửa sổ và sai số do phần cửa sổ chỉ được xấp xỉ. Không được giả định một summary insertion-only tự động hỗ trợ xóa hoặc hết hạn dữ liệu.

## 9. Sai số là một phần của ngân sách tài nguyên

Một summary xấp xỉ cần định nghĩa rõ loại sai số:

- **Sai số cộng:** |estimate - value| <= epsilon * scale.
- **Sai số tương đối:** |estimate - value| <= epsilon * |value|, thường cần xử lý riêng khi value gần 0.
- **Sai số hạng hoặc thứ hạng:** kết quả có thể lệch tối đa một số vị trí hoặc một tỷ lệ phần tử.
- **Xác suất thất bại:** delta là xác suất bảo đảm sai số không được thỏa.

Hai summary cùng dùng số bit như nhau nhưng có thể cung cấp bảo đảm khác nhau. Vì vậy, không thể so sánh chi phí chỉ bằng space mà bỏ qua chất lượng câu trả lời.

### 9.1. Nhiều truy vấn

Nếu một summary bảo đảm xác suất lỗi không quá delta cho một truy vấn cố định, thực hiện q truy vấn có thể làm xác suất có ít nhất một truy vấn sai tăng. Dùng union bound:

~~~text
P(any query fails) <= q * delta
~~~

Muốn xác suất lỗi toàn bộ không vượt delta_total, có thể cấp ngân sách delta_total/q cho mỗi truy vấn, nếu các giả định của bảo đảm cho phép. Với truy vấn thích nghi, cần kiểm tra riêng vì một số bảo đảm chỉ áp dụng cho truy vấn cố định.

### 9.2. Merge và ngân sách sai số

Khi gộp các summary, phải chứng minh phép merge giữ nguyên bảo đảm sai số. Với Count-Min Sketch cùng kích thước và cùng hàm băm, cộng từng ô tương ứng với việc cộng vector tần suất. Chuẩn tổng tần suất ||f||_1 cũng tăng theo tổng khối lượng dữ liệu, vì vậy cận sai số cộng được diễn giải theo summary đã gộp.

Nếu mỗi worker dùng cấu hình hash khác nhau hoặc loại summary khác nhau, không thể mặc định phép cộng trạng thái giữ nguyên bảo đảm.

### 9.3. Ví dụ chọn tham số

Giả sử cần epsilon = 0.01 và delta = 0.001. Khi đó:

~~~text
w = ceil(e / 0.01) = 272
d = ceil(ln(1000)) = 7
number of counters = 272 * 7 = 1904
~~~

Nếu mỗi bộ đếm dùng 32 bit và tổng tần suất không vượt giới hạn biểu diễn của nó, riêng bảng bộ đếm cần 1904 * 4 = 7616 byte, chưa tính seed hàm băm và metadata. Mỗi phần tử mới cập nhật 7 bộ đếm; mỗi truy vấn đọc 7 bộ đếm. Nếu dòng dài hơn giới hạn bộ đếm, cần dùng bộ đếm rộng hơn. Giảm epsilon hoặc delta sẽ làm bảng lớn hơn và tăng chi phí cập nhật/truy vấn.

## 10. Quy trình đánh giá chi phí summary

1. Xác định truy vấn mà summary cần hỗ trợ và loại dòng dữ liệu.
2. Nêu rõ summary có chính xác hay xấp xỉ; xác định metric sai số và xác suất thất bại.
3. Đếm số biến trạng thái, đổi sang bit/byte/word và tính seed, bộ đếm, metadata.
4. Phân tích một lần update: số ô đọc/ghi, phép băm, phép so sánh, cấp phát hoặc tái cấu trúc.
5. Nêu update time theo worst-case, amortized hay expected.
6. Phân tích query time và chi phí xuất kết quả.
7. Nếu có nhiều truy vấn, tính ngân sách lỗi toàn cục.
8. Nếu chạy phân tán, kiểm tra summary có mergeable không và tính chi phí truyền/merge.
9. Nếu có cửa sổ trượt hoặc xóa, xác định summary hỗ trợ cập nhật âm hay cần cấu trúc khác.
10. So sánh các cấu hình tham số để thể hiện trade-off giữa space, update, query và error.

## 11. Những lỗi thường gặp

- **Chỉ báo cáo số bộ đếm mà không đổi sang bit.** Kích thước mỗi bộ đếm phụ thuộc giới hạn giá trị và độ dài dòng.
- **Chỉ đo space mà bỏ update time.** Một summary nhỏ có thể cần quét toàn bộ trạng thái cho mỗi phần tử.
- **Nhầm worst-case với amortized hoặc expected.** Một cập nhật hiếm khi đắt không biến thành worst-case O(1).
- **Bỏ qua query time.** Summary có thể cập nhật nhanh nhưng truy vấn cần quét nhiều ô hoặc nhiều mẫu.
- **Không nêu metric sai số.** Sai số cộng, tương đối, thứ hạng và xác suất thất bại không thể thay thế cho nhau.
- **Giảm epsilon hoặc delta mà không tính chi phí.** Các tham số này thường làm tăng số bộ đếm, update time và query time.
- **Giả định mọi summary đều mergeable.** Cần chứng minh phép merge và điều kiện tương thích của trạng thái.
- **Gộp sketch dùng hàm băm khác nhau.** Các ô không còn đại diện cho cùng nhóm khóa.
- **Dùng summary insertion-only cho cửa sổ trượt hoặc cập nhật xóa.** Trạng thái tích lũy có thể không thể hoàn tác.
- **Bỏ qua số lượng truy vấn.** Bảo đảm xác suất cho một truy vấn không tự động là bảo đảm cho hàng triệu truy vấn.
- **Quên chi phí seed, metadata và bộ đệm.** Những phần này có thể đáng kể khi summary rất nhỏ.

## 12. Câu hỏi tự kiểm tra

1. Một summary streaming cần giữ thông tin nào và loại thông tin nào có thể bỏ?
2. Vì sao phải tính bộ nhớ theo bit thay vì chỉ đếm số phần tử hoặc số bộ đếm?
3. Worst-case update time khác amortized và expected update time như thế nào?
4. Vì sao một summary ít bộ nhớ vẫn có thể có chi phí cập nhật lớn?
5. Bộ đếm chính xác và Count-Min Sketch khác nhau về bảo đảm kết quả ra sao?
6. Epsilon và delta ảnh hưởng đến kích thước Count-Min Sketch như thế nào?
7. Vì sao query time cần được phân tích riêng với update time?
8. Điều kiện nào cho phép gộp hai Count-Min Sketch bằng cách cộng từng ô?
9. Vì sao summary insertion-only không tự động hỗ trợ cửa sổ trượt?
10. Nếu có q truy vấn, xác suất lỗi toàn cục liên hệ với delta của từng truy vấn như thế nào?
11. Khi nào reservoir sampling là summary phù hợp, và khi nào nó không đủ?
12. Một báo cáo chi phí summary cần nêu những thành phần nào ngoài space?

Chi phí duy trì summary là tổng hợp của bộ nhớ, thời gian cập nhật, thời gian truy vấn, sai số, xác suất thất bại và khả năng merge hoặc xử lý xóa. Một thiết kế streaming tốt không chỉ nhỏ mà còn phải có chi phí cập nhật phù hợp với tốc độ dòng, trả lời đúng loại truy vấn và công bố rõ chất lượng xấp xỉ.
