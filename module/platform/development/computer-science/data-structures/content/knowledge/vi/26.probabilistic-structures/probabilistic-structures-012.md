# Đánh giá sai số, mức tin cậy và tác động đến ứng dụng

Cấu trúc dữ liệu xác suất giúp xử lý tập dữ liệu lớn bằng cách giữ một bản tóm tắt nhỏ thay vì lưu toàn bộ trạng thái chính xác. Bloom filter sàng lọc khả năng tồn tại của phần tử, Count-Min Sketch ước lượng tần suất, HyperLogLog ước lượng số phần tử phân biệt và Count Sketch hỗ trợ luồng có cập nhật tăng lẫn giảm. Những cấu trúc này tiết kiệm bộ nhớ và thường có thao tác nhanh, nhưng kết quả có sai số hoặc xác suất thất bại nhất định.

Khi đưa chúng vào một ứng dụng, câu hỏi quan trọng không chỉ là “sai số bao nhiêu phần trăm?”. Ta cần hiểu sai số được định nghĩa thế nào, bảo đảm đúng trong điều kiện nào, mức tin cậy áp dụng cho một truy vấn hay nhiều truy vấn, và một kết quả sai sẽ gây ra chi phí gì. Một sai số nhỏ có thể chấp nhận được cho biểu đồ tổng quan nhưng không phù hợp cho quyết định thanh toán, chặn tài khoản hoặc kiểm soát hạn mức.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để chọn cấu trúc phù hợp. Việc đánh giá cấu trúc xác suất cũng dựa trên tư duy đó: xác định thao tác, bất biến, chi phí và điều kiện mà kết quả có thể được tin cậy.

## 1. Những loại sai số cần phân biệt

Không phải cấu trúc xác suất nào cũng sai theo cùng một cách. Trước khi đọc một con số sai số, hãy xác định loại kết quả mà cấu trúc trả về.

### 1.1. Dương tính giả và âm tính giả

Với bài toán kiểm tra thành viên, kết quả có thể được đối chiếu với trạng thái thật:

| Kết quả của bộ lọc | Thực tế có phần tử | Thực tế không có phần tử |
|---|---|---|
| Báo có thể tồn tại | Dương tính đúng | Dương tính giả |
| Báo chắc chắn không tồn tại | Âm tính giả | Âm tính đúng |

Bloom filter chuẩn được khởi tạo, cập nhật và truy vấn đúng cách có thể tạo dương tính giả nhưng không tạo âm tính giả. Nếu một bit cần kiểm tra bằng 0, phần tử chưa được thêm vào filter. Nếu tất cả bit đều bằng 1, phần tử có thể tồn tại vì các phần tử khác đã bật những bit đó.

Hai tỷ lệ thường dùng là:

~~~text
FPR = false_positives / (false_positives + true_negatives)
FNR = false_negatives / (false_negatives + true_positives)
~~~

Mẫu số phải phản ánh đúng nhóm trường hợp đang đánh giá. FPR đo tỷ lệ truy vấn thực sự vắng mặt nhưng bị báo có thể tồn tại; FNR đo tỷ lệ truy vấn thực sự có mặt nhưng bị báo vắng mặt. Với Bloom filter chuẩn, FNR lý thuyết bằng 0 khi các điều kiện vận hành được giữ nguyên, nhưng lỗi đồng bộ, mất cập nhật hoặc dùng sai cấu hình có thể làm hệ thống thực tế vi phạm điều kiện đó.

### 1.2. Sai số ước lượng

Với cấu trúc ước lượng số lượng hoặc tần suất, kết quả thường là một con số gần đúng. Gọi giá trị thật là **x**, giá trị ước lượng là **x_hat**:

~~~text
absolute_error = |x_hat - x|
relative_error = |x_hat - x| / |x|
~~~

Sai số tuyệt đối cho biết chênh lệch theo đơn vị nghiệp vụ, chẳng hạn 500 lượt truy cập. Sai số tương đối cho biết chênh lệch so với quy mô thật, chẳng hạn 2%. Không nên dùng sai số tương đối khi giá trị thật bằng 0; với giá trị rất nhỏ, tỷ lệ này cũng có thể phóng đại một chênh lệch nhỏ. Trong các trường hợp đó, hãy báo sai số tuyệt đối hoặc chuẩn hóa theo một ngưỡng có ý nghĩa.

Một số cấu trúc có sai số một phía. Count-Min Sketch với cập nhật không âm không đánh giá thấp tần suất thật; va chạm chỉ làm bộ đếm tăng thêm. HyperLogLog ước lượng số phần tử phân biệt và sai số có thể ở cả hai phía. Count Sketch dùng dấu ngẫu nhiên để xử lý cập nhật có dấu và có thể ước lượng cao hoặc thấp.

### 1.3. Sai lệch và độ phân tán

Hai hệ thống có cùng sai số trung bình vẫn có thể có hành vi rất khác nhau. **Sai lệch (bias)** cho biết ước lượng có xu hướng cao hoặc thấp có hệ thống hay không. **Độ phân tán (variance)** mô tả mức dao động giữa các lần chạy hoặc các mẫu dữ liệu.

Ví dụ, một bộ đếm luôn cao hơn thật 100 đơn vị có sai lệch dương rõ ràng. Một bộ đếm lúc cao 1.000, lúc thấp 1.000 nhưng trung bình gần giá trị thật có thể có bias thấp nhưng variance lớn. Với ứng dụng có ngưỡng quyết định, độ phân tán lớn vẫn có thể gây nhiều quyết định sai dù sai số trung bình nhỏ.

## 2. Mức tin cậy có nghĩa gì?

Từ “tin cậy” thường được dùng cho hai ý nghĩa khác nhau: bảo đảm xác suất của thuật toán và khoảng tin cậy thống kê từ phép đo. Cần tách chúng ra.

### 2.1. Bảo đảm xác suất của thuật toán

Một thuật toán có thể cam kết rằng một bất đẳng thức sai số đúng với xác suất ít nhất **1 - δ**, theo các giả định về hàm băm, dữ liệu và cách cập nhật. Khi đó δ là xác suất phần bảo đảm không đúng trong mô hình phân tích. δ càng nhỏ thì mức tin cậy càng cao, thường cần thêm bộ nhớ hoặc thời gian.

Ví dụ, Count-Min Sketch với cập nhật không âm có thể được cấu hình để với một khóa truy vấn cố định:

~~~text
Pr[f(x) <= estimate(x) <= f(x) + εN] >= 1 - δ
~~~

Ở đây N là tổng trọng số cập nhật, εN là sai số cộng cho phép và δ là xác suất vượt khỏi giới hạn đó. Đây là bảo đảm xác suất về một giới hạn sai số, không phải lời khẳng định rằng mọi ước lượng đều có sai số tương đối dưới δ.

### 2.2. Khoảng tin cậy của phép đo

Khi kiểm thử một cấu trúc bằng dữ liệu mẫu, ta quan sát FPR, sai số trung bình hoặc tỷ lệ kết quả vượt ngưỡng. Những con số quan sát được cũng có bất định vì chỉ đo trên một số lượng truy vấn hữu hạn.

Ví dụ, nếu thử 10.000 truy vấn vắng mặt và quan sát 100 dương tính giả, FPR thực nghiệm là 1%. Nhưng phép đo này không chứng minh FPR của mọi tập dữ liệu trong tương lai luôn bằng đúng 1%. Một khoảng tin cậy thống kê mô tả mức bất định của tỷ lệ thật dựa trên mẫu và mô hình lấy mẫu. Với tỷ lệ gần 0 hoặc gần 1, các khoảng như Wilson thường hữu ích hơn cách xấp xỉ đối xứng đơn giản.

Khoảng tin cậy 95% không có nghĩa là 95% truy vấn riêng lẻ chắc chắn đúng. Nó nói về quy trình ước lượng tham số qua lấy mẫu lặp lại theo giả định thống kê. Muốn đánh giá kết quả của một truy vấn cụ thể, cần dùng bảo đảm của cấu trúc hoặc nguồn dữ liệu xác thực.

### 2.3. Nhiều truy vấn làm thay đổi rủi ro tổng

Một giới hạn xác suất cho một truy vấn không tự động trở thành giới hạn tương tự cho hàng triệu truy vấn. Nếu mỗi truy vấn có xác suất xảy ra lỗi p và các truy vấn độc lập, xác suất có ít nhất một lỗi trong Q truy vấn là:

~~~text
P(at_least_one_error) = 1 - (1 - p)^Q
~~~

Ngay cả khi không giả định độc lập, bất đẳng thức hợp cho giới hạn trên:

~~~text
P(at_least_one_error) <= Qp
~~~

Giới hạn này có thể lỏng khi Qp lớn hơn 1, nhưng nhắc ta rằng rủi ro tích lũy tăng theo số lần sử dụng. Nếu cần bảo đảm tổng xác suất thất bại không quá δ_total cho Q truy vấn, một cách phân bổ bảo thủ là dùng δ_query = δ_total / Q cho từng truy vấn, rồi cấu hình thuật toán theo mức đó. Với truy vấn thích nghi hoặc dữ liệu đầu vào do đối thủ kiểm soát, cần kiểm tra giả định của bảo đảm thay vì áp dụng máy móc phép tính cho mọi tình huống.

## 3. Đọc sai số của các cấu trúc phổ biến

### 3.1. Bloom filter: xác suất dương tính giả

Bloom filter có m bit, k hàm băm và n phần tử được thêm. Với giả định băm phân bố đều, xác suất một bit vẫn bằng 0 xấp xỉ:

~~~text
P(bit = 0) ≈ e^(-kn/m)
~~~

Từ đó, xác suất dương tính giả được ước lượng bằng:

~~~text
p ≈ (1 - e^(-kn/m))^k
~~~

Với m và n cố định, số hàm băm gần tối ưu là:

~~~text
k ≈ (m / n) × ln(2)
~~~

Đây là ước lượng theo mô hình băm, không phải tỷ lệ sai được bảo đảm chính xác cho mọi dữ liệu. Khi số phần tử vượt sức chứa dự kiến, tỷ lệ bit bật tăng và FPR thực tế cũng tăng. Vì thế, cần theo dõi số phần tử, tỷ lệ bit bật và FPR được đo trên các truy vấn có trạng thái thật.

Bloom filter chỉ có thể loại bỏ truy vấn khi trả lời chắc chắn không tồn tại. Khi trả lời có thể tồn tại, hệ thống cần xác nhận bằng bảng băm, cơ sở dữ liệu hoặc nguồn chính xác nếu quyết định yêu cầu chắc chắn.

### 3.2. Count-Min Sketch: sai số cộng một phía

Với CMS chuẩn và cập nhật không âm, một cấu hình thường dùng là:

~~~text
w = ceil(e / ε)
d = ceil(ln(1 / δ))
~~~

Với xác suất ít nhất 1 - δ cho một truy vấn cố định, ước lượng thỏa:

~~~text
f(x) <= estimate(x) <= f(x) + εN
~~~

CMS không đánh giá thấp trong điều kiện trên, nhưng giới hạn sai số là sai số cộng theo tổng trọng số N. Nếu N rất lớn, εN vẫn có thể là một con số lớn đối với một khóa hiếm. Do đó, hãy diễn giải ε theo quy mô luồng và đơn vị nghiệp vụ, không xem ε là tỷ lệ sai số tương đối cho từng khóa.

### 3.3. HyperLogLog: sai số tương đối khi đếm phần tử phân biệt

HyperLogLog (HLL) ước lượng số phần tử phân biệt (cardinality) bằng cách chia giá trị băm thành nhiều nhóm và lưu thông tin về các chuỗi bit đầu hiếm gặp trong mỗi nhóm. Với m thanh ghi, sai số chuẩn tương đối điển hình ở vùng hoạt động thông thường xấp xỉ:

~~~text
RSE ≈ 1.04 / sqrt(m)
~~~

RSE là relative standard error, không phải giới hạn sai số tuyệt đối cho mọi lần chạy. Nếu m = 16.384, RSE xấp xỉ 0,81%. Trong điều kiện phân bố và xấp xỉ chuẩn phù hợp, khoảng ±1,96 lần RSE có thể được dùng như một khoảng tham khảo gần 95%, nhưng đây không phải cam kết cứng cho mọi cardinality hoặc mọi triển khai. Các biến thể HLL có hiệu chỉnh vùng nhỏ và vùng lớn; cần đọc đặc tả của thư viện đang dùng.

### 3.4. Count Sketch và dữ liệu có cập nhật âm

Count Sketch dùng các hàm băm và dấu ngẫu nhiên để giảm ảnh hưởng của va chạm trong luồng có cập nhật tăng và giảm. Khác với CMS chuẩn, ước lượng có thể cao hoặc thấp. Khi đọc tài liệu hoặc thư viện, cần xem rõ định nghĩa sai số, số hàng, số cột, giả định về cập nhật và mức xác suất. Không thể lấy trực tiếp giới hạn một phía của CMS rồi áp dụng cho Count Sketch.

### 3.5. So sánh cách diễn giải

| Cấu trúc | Kết quả gần đúng | Cách đọc sai số | Rủi ro chính |
|---|---|---|---|
| Bloom filter | Có thể tồn tại / chắc chắn vắng mặt | Xác suất dương tính giả | Tốn thêm lần tra cứu hoặc kết luận sai nếu tin dương tính như kết quả chính xác |
| Count-Min Sketch | Tần suất một khóa | Sai số cộng một phía với xác suất quy định | Đánh giá cao tần suất và gây cảnh báo vượt ngưỡng |
| HyperLogLog | Số phần tử phân biệt | Sai số chuẩn tương đối xấp xỉ theo số thanh ghi | Ước lượng cardinality cao hoặc thấp |
| Count Sketch | Tần suất có cập nhật dấu | Sai số theo thiết kế và giả định riêng | Ước lượng dao động hai phía |

## 4. Từ con số sai số đến tác động ứng dụng

Sai số chỉ có ý nghĩa khi gắn với quyết định mà hệ thống sẽ thực hiện. Cùng một sai số có thể vô hại trong báo cáo tổng quan nhưng nghiêm trọng trong kiểm soát giao dịch.

### 4.1. Xác định chi phí của từng loại sai

Với mỗi ứng dụng, hãy lập bảng chi phí:

| Tình huống | Hậu quả có thể xảy ra | Cách giảm tác động |
|---|---|---|
| Bloom filter dương tính giả | Gọi cơ sở dữ liệu thêm một lần dù khóa không tồn tại | Dùng nguồn chính xác để xác nhận; chọn FPR theo chi phí truy vấn |
| Bloom filter bị âm tính giả do mất đồng bộ | Bỏ qua bản ghi đã tồn tại | Đồng bộ cập nhật, quản lý phiên bản và chỉ dùng filter sau khi nạp đủ dữ liệu |
| CMS ước lượng cao | Cảnh báo sai hoặc đưa khóa vào danh sách cần điều tra | Dùng ngưỡng có vùng đệm và xác minh bằng log hoặc bộ đếm chính xác |
| HLL đếm cao hoặc thấp | Dự báo tải, dung lượng hoặc tăng trưởng sai | Dùng xu hướng, khoảng sai số và dữ liệu đối soát |
| Sketch bão hòa hoặc dùng sai cấu hình | Sai số tăng vượt dự kiến | Giám sát sức chứa, cấu hình, seed và tạo lại bản tóm tắt khi cần |

Một nguyên tắc quan trọng là đặt nguồn chính xác ở bước xác nhận khi hậu quả của quyết định sai lớn. Cấu trúc xác suất có thể sàng lọc, xếp hạng hoặc cảnh báo; nó không nên tự trở thành nguồn sự thật cho nghiệp vụ yêu cầu độ chính xác tuyệt đối.

### 4.2. Ví dụ: Bloom filter đứng trước cơ sở dữ liệu

Giả sử một dịch vụ nhận 1.000.000 truy vấn mỗi ngày, trong đó 70% khóa thực sự không tồn tại. Bloom filter có FPR mục tiêu 1%.

- Số truy vấn vắng mặt: 700.000.
- Số dương tính giả kỳ vọng: 700.000 × 1% = 7.000.
- Khoảng 7.000 truy vấn vắng mặt vẫn phải đi tới bước xác nhận chính xác.

Con số 7.000 là giá trị kỳ vọng theo giả định FPR 1%, không phải cam kết rằng mỗi ngày chính xác có 7.000 dương tính giả. Nếu mỗi lần xác nhận tốn 2 ms, tổng thời gian tra cứu cộng dồn tương ứng khoảng 14 giây; thời gian đồng hồ thực tế còn phụ thuộc mức song song và tải hệ thống.

Nếu chi phí một lần truy vấn cơ sở dữ liệu rất cao, FPR 1% có thể là lựa chọn hợp lý. Nếu dương tính giả khiến người dùng bị từ chối hoặc bị đánh dấu gian lận mà không có bước xác nhận, cùng tỷ lệ đó có thể không chấp nhận được.

### 4.3. Ví dụ: CMS cho giới hạn tốc độ

Một cổng API dùng CMS để ước lượng số yêu cầu theo khóa trong cửa sổ thời gian. Nếu ngưỡng cảnh báo là 10.000 yêu cầu và sai số cộng có thể lên tới 500, một khóa có tần suất thật 9.700 có thể bị ước lượng thành 10.100 và tạo cảnh báo.

Có thể giảm tác động bằng cách dùng CMS cho phát hiện sơ bộ, sau đó xác minh các khóa gần ngưỡng bằng bộ đếm chính xác hoặc log. Cũng có thể đặt ngưỡng cảnh báo cao hơn hoặc tạo vùng cảnh báo mềm, nhưng vùng đệm phải được chọn theo giới hạn sai số và chi phí của việc bỏ sót. Không nên dùng một ước lượng có sai số để tự động chặn khách hàng nếu chưa đánh giá cả hai loại quyết định sai.

### 4.4. Ví dụ: HLL cho bảng điều khiển tăng trưởng

Một sản phẩm dùng HLL để ước lượng số người dùng hoạt động theo ngày. Nếu cardinality là 1.000.000 và sai số chuẩn tương đối khoảng 0,81%, độ lệch chuẩn của ước lượng vào khoảng 8.100 người dùng. Chênh lệch vài nghìn giữa hai ngày có thể chỉ là dao động ước lượng; hệ thống nên xem xu hướng nhiều ngày, khoảng bất định và mức thay đổi có ý nghĩa trước khi kết luận tăng trưởng.

HLL hữu ích cho chỉ số tổng hợp quy mô lớn, nhưng không thể thay thế danh sách người dùng duy nhất nếu cần gửi thông báo, đối soát tài khoản hoặc xóa dữ liệu cá nhân.

## 5. Đánh giá bằng thực nghiệm

Phân tích lý thuyết cho biết điều gì có thể kỳ vọng dưới các giả định. Kiểm thử thực nghiệm cho biết cấu trúc hoạt động ra sao trên dữ liệu và tải thật của ứng dụng. Cần dùng cả hai.

### 5.1. Xây dựng bộ dữ liệu chuẩn

Tạo một tập dữ liệu có thể tính kết quả chính xác bằng phương pháp đối chiếu, chẳng hạn bảng băm hoặc truy vấn dữ liệu gốc. Tập kiểm thử nên đại diện cho:

- Phân bố khóa đồng đều và phân bố lệch, có một số khóa rất phổ biến.
- Khóa mới, khóa cũ, khóa trùng, khóa dài và dữ liệu có định dạng biên.
- Các giai đoạn tải thấp, tải cao và thời điểm phân bố thay đổi.
- Truy vấn có mặt và vắng mặt theo tỷ lệ gần với môi trường sản xuất.
- Các trường hợp dữ liệu được cập nhật đồng thời hoặc nhiều nút trao đổi bản tóm tắt.

Không nên chỉ kiểm thử dữ liệu ngẫu nhiên đồng đều nếu sản xuất có phân bố Zipf hoặc các cụm khóa nóng. Hàm băm và cách chuẩn hóa khóa có thể phản ứng khác nhau trước những mẫu dữ liệu đó.

### 5.2. Chọn chỉ số đo

Với Bloom filter, đo FPR trên truy vấn vắng mặt, FNR trên truy vấn có mặt, tỷ lệ bit bật, số phần tử đã thêm và số lần phải xác nhận bằng nguồn chính xác.

Với CMS hoặc cấu trúc ước lượng tần suất, đo sai số tuyệt đối, sai số tương đối ở các khóa đủ lớn, bias, phân vị sai số và tỷ lệ khóa bị xếp nhầm quanh ngưỡng. Với HLL, đo sai số tương đối của cardinality trên nhiều tập có kích thước khác nhau.

Với mọi cấu trúc, đo thêm:

- Bộ nhớ thực tế, gồm cả phần phụ trợ.
- Độ trễ cập nhật và truy vấn ở các phân vị p50, p95, p99.
- Thông lượng khi chạy đơn luồng và nhiều luồng.
- Chi phí đồng bộ, hợp nhất, nạp lại và phục hồi sau lỗi.
- Mức độ ổn định khi kích thước hoặc phân bố dữ liệu thay đổi.

### 5.3. Lặp lại và báo cáo độ bất định

Với cấu trúc có ngẫu nhiên trong hàm băm hoặc lấy mẫu, hãy chạy nhiều seed độc lập và ghi lại cấu hình cho từng lần. Báo cáo trung bình cùng độ phân tán hoặc phân vị, không chỉ chọn lần chạy tốt nhất. Với tỷ lệ lỗi như FPR, hãy ghi rõ số truy vấn vắng mặt đã thử và số lỗi quan sát được; khi cần kết luận về tỷ lệ thật, tính khoảng tin cậy thống kê phù hợp.

Nếu không quan sát thấy lỗi trong một mẫu nhỏ, không thể kết luận xác suất lỗi bằng 0. Chẳng hạn, kiểm tra 100 truy vấn không thấy dương tính giả vẫn chưa đủ chứng minh FPR rất nhỏ. Muốn đo tỷ lệ thấp, cần số lượng mẫu lớn và cách lấy mẫu đại diện.

### 5.4. Kiểm thử điều kiện phá vỡ bảo đảm

Hãy chủ động kiểm tra:

- Bộ lọc bị thiếu một phần cập nhật hoặc hai nút dùng seed khác nhau.
- Bộ đếm tràn, mất cập nhật do tranh chấp hoặc hợp nhất sketch sai cấu hình.
- Số phần tử vượt sức chứa dự kiến.
- Dữ liệu có khóa lặp dày đặc hoặc đầu vào cố tình gây va chạm.
- Quy tắc chuẩn hóa thay đổi giữa thời điểm ghi và đọc.
- Truy vấn được chọn thích nghi theo kết quả các lần truy vấn trước.

Mục tiêu là xác định rõ điều kiện nào khiến kết quả không còn đáng tin cậy và cơ chế giám sát nào phát hiện được sự cố đó.

## 6. Chọn cấu hình theo ngân sách rủi ro

Quy trình thiết kế nên bắt đầu từ tác động ứng dụng rồi mới chọn tham số:

1. **Xác định quyết định:** cấu trúc chỉ dùng cho biểu đồ, cảnh báo, sàng lọc truy vấn hay tự động chặn một hành động?
2. **Xác định sai số có thể chịu:** sai số tuyệt đối, sai số tương đối, FPR hoặc xác suất vượt giới hạn tối đa là bao nhiêu?
3. **Ước lượng quy mô và tải:** số phần tử, tổng trọng số, số truy vấn mỗi ngày, tỷ lệ truy vấn có mặt và tần suất cập nhật.
4. **Chọn cấu trúc và tham số:** tính kích thước bit, số hàng, số thanh ghi hoặc ngân sách xác suất theo công thức của cấu trúc.
5. **Tính chi phí kỳ vọng:** số lần xác nhận thêm, số cảnh báo sai, số quyết định cần rà soát và lượng bộ nhớ/CPU tiêu thụ.
6. **Kiểm chứng bằng dữ liệu thật:** đối chiếu với nguồn chính xác, đo độ trễ và sai số theo phân bố thực tế.
7. **Đặt ngưỡng vận hành:** theo dõi sức chứa, độ trễ, tỷ lệ lỗi, phiên bản cấu hình và điều kiện cần tạo lại sketch.

Không nên chọn tham số chỉ vì một thư viện đặt đó làm mặc định. Tham số mặc định có thể phù hợp với trường hợp phổ biến nhưng không nhất thiết đáp ứng lưu lượng, ngân sách bộ nhớ hoặc chi phí sai của ứng dụng đang xây dựng.

## 7. Các nguyên tắc vận hành để duy trì mức tin cậy

### Giữ cấu hình nhất quán

Các nút cập nhật và truy vấn phải dùng cùng thuật toán băm, seed, số hàng, số cột, cách chuẩn hóa và phiên bản định dạng. Khi thay đổi cấu hình, cần quản lý phiên bản rõ ràng và có kế hoạch nạp lại hoặc chuyển đổi bản tóm tắt.

### Theo dõi mức bão hòa

Bloom filter cần theo dõi tỷ lệ bit bật và sức chứa. CMS cần theo dõi tổng trọng số, độ rộng bộ đếm và dấu hiệu tràn. HLL cần theo dõi cấu hình thanh ghi, trạng thái nạp và giới hạn của triển khai. Khi vượt điều kiện thiết kế, phải tính lại sai số thay vì tiếp tục công bố mức tin cậy cũ.

### Không che giấu nguồn gốc của con số

Khi xuất kết quả, nên ghi rõ đây là ước lượng, tên cấu trúc, cấu hình chính, thời điểm cập nhật gần nhất và sai số dự kiến. Một con số như “1,2 triệu người dùng” dễ bị hiểu là chính xác; cách ghi “ước lượng 1,2 triệu, sai số chuẩn tương đối khoảng 0,8% theo cấu hình hiện tại” giúp người đọc hiểu giới hạn.

### Có đường lui chính xác

Nếu kết quả gần ngưỡng quyết định hoặc hậu quả sai lớn, hãy xác minh bằng nguồn chính xác, tăng kích thước cấu trúc, chạy lại trên dữ liệu đầy đủ hoặc yêu cầu bước kiểm tra của con người. Đường lui cần được thiết kế trước khi phát hành, không đợi đến khi sketch báo kết quả bất thường.

## 8. Kết luận

Đánh giá cấu trúc dữ liệu xác suất cần phân biệt dương tính giả, âm tính giả, sai số tuyệt đối, sai số tương đối, bias và variance. Đồng thời, phải phân biệt bảo đảm xác suất của thuật toán với khoảng tin cậy thống kê của phép đo. Bloom filter thường được đánh giá bằng FPR; Count-Min Sketch dùng giới hạn sai số cộng một phía khi cập nhật không âm; HyperLogLog thường được mô tả bằng sai số chuẩn tương đối; các cấu trúc khác có giả định và bảo đảm riêng.

Con số sai số chỉ có giá trị khi đặt cạnh quyết định của ứng dụng. Hãy xác định chi phí của cảnh báo sai, truy vấn thừa hoặc bỏ sót, chọn tham số theo ngân sách rủi ro, kiểm chứng trên dữ liệu đại diện và giám sát điều kiện vận hành. Khi hậu quả của một kết quả sai lớn, hãy dùng cấu trúc xác suất để sàng lọc hoặc ước lượng rồi xác nhận bằng nguồn chính xác.
