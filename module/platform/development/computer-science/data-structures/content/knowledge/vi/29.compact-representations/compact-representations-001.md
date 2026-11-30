# Đo bộ nhớ theo bit và giới hạn thông tin tối thiểu

Khi đánh giá một cấu trúc dữ liệu, số phần tử không cho biết đầy đủ lượng bộ nhớ cần dùng. Một tập hợp gồm một triệu số nguyên có thể được lưu bằng mảng số nguyên, bitmap, danh sách chênh lệch hoặc cấu trúc cây; mỗi cách có chi phí khác nhau. Để so sánh công bằng, cần tách **số bit mang thông tin**, **metadata phục vụ thao tác** và **chi phí thực tế của môi trường chạy**.

Lượng thông tin tối thiểu cần lưu phụ thuộc vào số trạng thái khác nhau mà hệ thống phải phân biệt. Nếu một cấu trúc cần biểu diễn M trạng thái có thể xảy ra mà không mất thông tin, nó cần ít nhất **ceil(log2(M)) bit** trong trường hợp xấu nhất. Đây là giới hạn thông tin; cấu trúc dữ liệu thực tế có thể cần thêm bit để hỗ trợ truy cập, cập nhật, đồng bộ và quản lý phiên bản nhanh.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Đo bộ nhớ theo bit giúp hiểu chi phí thật của từng cách biểu diễn và nhận ra khi nào có thể nén dữ liệu mà vẫn giữ được các thao tác cần thiết.

## 1. Đơn vị bộ nhớ và cách đo

Máy tính thường cấp phát bộ nhớ theo byte, nhưng thông tin có thể cần ít hơn hoặc nhiều hơn một byte cho mỗi phần tử. Một byte có 8 bit. Khi tính toán:

| Đơn vị | Số bit | Số byte |
|---|---:|---:|
| 1 bit | 1 | 1/8 |
| 1 byte | 8 | 1 |
| 1 KiB | 8.192 | 1.024 |
| 1 MiB | 8.388.608 | 1.048.576 |
| 1 GiB | 8.589.934.592 | 1.073.741.824 |

Khi có B bit cần lưu liên tục, số byte tối thiểu là:

~~~text
bytes = ceil(B / 8)
~~~

Ví dụ, 10 bit cần 2 byte nếu cấp phát theo byte, vì byte thứ hai chỉ dùng 2 bit và còn 6 bit chưa dùng. Nếu nhiều trường bit được đóng gói cạnh nhau, phần bit dư có thể được dùng cho trường kế tiếp; không nhất thiết mỗi trường phải bắt đầu ở một byte mới.

### 1.1. Bit, byte và phần tử không giống nhau

Một phần tử Boolean về mặt thông tin chỉ có hai trạng thái, nên có thể mã hóa bằng 1 bit. Tuy nhiên, kiểu Boolean trong một ngôn ngữ lập trình thường được lưu bằng ít nhất một byte hoặc một ô có kích thước khác tùy triển khai. Một mảng Boolean thông thường không tự động là bitmap.

Muốn lưu nhiều cờ thật sự theo bit, chương trình thường gom chúng vào các từ máy và dùng AND, OR, XOR, NOT cùng dịch bit. Cách này giảm bộ nhớ nhưng cần tính toán chỉ số bit, che các bit dư và xử lý cập nhật đồng thời trên cùng một từ.

### 1.2. Ba lớp chi phí

Khi đo một cấu trúc dữ liệu, nên phân tách:

1. **Payload:** bit dùng để mã hóa dữ liệu gốc, ví dụ khóa, giá trị hoặc trạng thái.
2. **Metadata và chỉ mục:** kích thước, con trỏ, độ dài, bitmap hiện diện, bảng định tuyến, bộ đếm, thông tin cân bằng hoặc nén.
3. **Chi phí runtime:** header đối tượng, căn chỉnh, padding, allocator metadata, dung lượng cấp phát dư và phân mảnh bộ nhớ.

Một cấu trúc có payload rất nhỏ vẫn có thể tiêu thụ nhiều RAM nếu mỗi phần tử nằm trong một đối tượng riêng có header và con trỏ. Vì vậy, phân tích lý thuyết theo bit cần được bổ sung bằng phép đo bộ nhớ thực tế của ngôn ngữ và thư viện đang dùng.

## 2. Giới hạn thông tin tối thiểu

Giả sử cần mã hóa một trạng thái thuộc tập có M khả năng khác nhau. Với B bit, ta chỉ tạo được tối đa:

~~~text
2^B trạng thái
~~~

Muốn phân biệt đủ M trạng thái, phải có:

~~~text
2^B >= M
B >= log2(M)
B_min = ceil(log2(M))
~~~

Đây là lập luận đếm trạng thái (counting argument). Nếu dùng ít bit hơn, nguyên lý Dirichlet cho biết ít nhất hai trạng thái khác nhau phải có cùng mã. Khi đó không thể giải mã chính xác trạng thái ban đầu.

### 2.1. Ví dụ: một mã trạng thái

Nếu hệ thống có 10 trạng thái hợp lệ, cần ít nhất:

~~~text
ceil(log2(10)) = 4 bits
~~~

4 bit biểu diễn được 16 mẫu, đủ cho 10 trạng thái; 6 mẫu còn lại không được dùng. Nếu có 256 trạng thái, cần đúng 8 bit. Nếu chỉ có 3 trạng thái, 2 bit là đủ dù một số kiểu dữ liệu phổ biến có thể dùng cả byte hoặc nhiều byte.

### 2.2. Ví dụ: chuỗi bit bất kỳ

Một chuỗi bit dài N có đúng 2^N khả năng. Vì vậy, muốn lưu mọi chuỗi N bit và khôi phục chính xác, cần ít nhất N bit trong trường hợp xấu nhất.

Điều này giải thích vì sao không thể có thuật toán nén không mất dữ liệu luôn làm mọi tệp nhỏ hơn. Nếu mọi chuỗi N bit đều được mã hóa thành chuỗi ngắn hơn N bit, số mã ngắn hơn sẽ ít hơn 2^N; theo nguyên lý đếm, một số chuỗi đầu vào phải trùng mã.

Nén không mất dữ liệu vẫn rất hữu ích khi dữ liệu thực tế có cấu trúc hoặc phân bố không đều. Nó tận dụng việc một số loại dữ liệu xuất hiện thường xuyên hơn các loại khác, hoặc nhiều giá trị có quan hệ với nhau.

## 3. Giới hạn cho các kiểu dữ liệu thường gặp

### 3.1. Một dãy có thứ tự

Giả sử mỗi phần tử là một trong U giá trị và dãy có n vị trí. Nếu thứ tự và giá trị từng vị trí đều quan trọng, số dãy có thể có là:

~~~text
M = U^n
bits_min = ceil(log2(U^n))
        = ceil(n × log2(U))
~~~

Nếu U là lũy thừa của 2, mỗi phần tử cần đúng log2(U) bit trong biểu diễn cố định. Ví dụ, một dãy 1.000 số nguyên trong miền 0 đến 255 cần tối thiểu 8.000 bit cho payload nếu mọi dãy đều có thể xuất hiện và thứ tự có ý nghĩa.

Nếu phần tử có miền lớn hơn nhưng dữ liệu thực tế chỉ dùng một khoảng nhỏ, có thể lưu giá trị tương đối, offset hoặc mã hóa theo phân bố. Tuy nhiên, cần lưu đủ thông tin để giải mã chính xác.

### 3.2. Một tập hợp không có thứ tự

Với tập có đúng n phần tử lấy từ miền U phần tử, số tập khác nhau là tổ hợp:

~~~text
M = C(U, n)
bits_min = ceil(log2(C(U, n)))
~~~

Không cần lưu thứ tự vì {2, 5, 9} và {9, 2, 5} là cùng một tập. Đây là lý do giới hạn thông tin cho tập hợp có thể thấp hơn nhiều so với dãy có thứ tự gồm cùng các khóa.

Nếu số phần tử không cố định mà chỉ biết tập là một tập con bất kỳ của U, số khả năng là 2^U và cần U bit trong trường hợp xấu nhất. Bitmap một bit cho mỗi khóa đạt đúng giới hạn này cho bài toán biểu diễn tập con bất kỳ.

### 3.3. Một đa tập

Nếu thứ tự không quan trọng nhưng một giá trị có thể xuất hiện nhiều lần, số đa tập có n phần tử lấy từ U giá trị là:

~~~text
M = C(U + n - 1, n)
bits_min = ceil(log2(C(U + n - 1, n)))
~~~

Đa tập cần giữ số lần xuất hiện của từng giá trị. Bitmap chỉ lưu có hoặc không nên không đủ để biểu diễn số lượng lặp nếu không có bộ đếm bổ sung.

### 3.4. Một hoán vị

Nếu có n phần tử phân biệt và cần lưu thứ tự của chúng, số hoán vị là n!, nên giới hạn thông tin là:

~~~text
bits_min = ceil(log2(n!))
~~~

Theo công thức Stirling:

~~~text
log2(n!) ≈ n log2(n) - n log2(e)
           + 0.5 log2(2πn)
~~~

Với n lớn, số bit cần xấp xỉ n log2(n) - 1,4427n cộng một số hạng nhỏ hơn. Một mảng lưu n chỉ số 32 bit có thể dùng 32n bit; giới hạn thông tin cho hoán vị thường thấp hơn, nhưng mã hóa gần giới hạn đó có thể làm truy cập và cập nhật phức tạp hơn.

## 4. Ví dụ tính giới hạn cho một tập số nguyên

Giả sử miền khóa có U = 1.000.000 giá trị và tập chứa đúng n = 100.000 khóa phân biệt. Số tập có thể có là:

~~~text
M = C(1,000,000, 100,000)
bits_min = ceil(log2(M))
~~~

Dùng xấp xỉ entropy nhị phân với p = n/U:

~~~text
log2(C(U, n)) ≈ U × H2(p)
H2(p) = -p log2(p) - (1-p) log2(1-p)
~~~

Với p = 0,1, H2(p) xấp xỉ 0,469. Giới hạn chính vào khoảng 469.000 bit, tương đương khoảng 57,3 KiB, chưa tính các hiệu chỉnh nhỏ và metadata.

So sánh một số cách biểu diễn:

| Cách biểu diễn | Payload xấp xỉ | Ghi chú |
|---|---:|---|
| Bitmap dày | 1.000.000 bit ≈ 122,1 KiB | Một bit cho mọi khóa trong miền |
| Mảng 100.000 khóa 32 bit | 3.200.000 bit ≈ 390,6 KiB | Chưa tính header; cần bảo đảm duy nhất hoặc sắp xếp nếu biểu diễn tập |
| Giới hạn thông tin của tập đúng 100.000 phần tử | Khoảng 469.000 bit ≈ 57,3 KiB | Mức tối thiểu trong trường hợp xấu nhất cho mã hóa tập hợp |

Bitmap dày đơn giản và hỗ trợ membership rất nhanh, nhưng dùng nhiều bit hơn giới hạn thông tin của tập có cardinality cố định. Một biểu diễn nén có thể tiến gần giới hạn hơn bằng cách mã hóa các vị trí bật hoặc khoảng cách giữa chúng. Đổi lại, truy vấn và cập nhật có thể tốn thêm thời gian.

## 5. Entropy và giới hạn trung bình

Giới hạn ceil(log2(M)) xét số trạng thái và trường hợp xấu nhất. Khi dữ liệu được sinh ra theo một phân bố xác suất, ta còn có thể xét **entropy** để mô tả lượng thông tin trung bình.

Với biến ngẫu nhiên X có các giá trị x_i và xác suất p_i:

~~~text
H(X) = -Σ p_i log2(p_i)
~~~

Entropy có đơn vị bit trên một ký hiệu. Nó thấp khi một số giá trị xuất hiện rất thường xuyên và cao khi xác suất phân bố gần đều.

### 5.1. Ví dụ nguồn nhị phân lệch

Giả sử một cờ Boolean bằng 1 với xác suất 1% và bằng 0 với xác suất 99%. Entropy trên mỗi cờ là:

~~~text
H2(0.01) =
    -0.01 log2(0.01)
    -0.99 log2(0.99)
    ≈ 0.0808 bits
~~~

Nếu có một triệu cờ độc lập theo phân bố này, lượng thông tin trung bình theo mô hình xấp xỉ 80.800 bit, nhỏ hơn nhiều so với bitmap cố định một triệu bit. Một mã hóa entropy có thể dùng mã ngắn cho giá trị phổ biến và mã dài cho giá trị hiếm.

Đây là giới hạn trung bình theo phân bố, không có nghĩa mọi chuỗi cụ thể đều có thể mã hóa bằng 0,0808 bit cho mỗi cờ. Mã hóa độ dài biến đổi phải tự mô tả đủ để giải mã, và chuỗi bất thường có thể dài hơn mức trung bình.

### 5.2. Mã độ dài biến đổi

Mã Huffman gán mã ngắn hơn cho ký hiệu có xác suất cao và mã dài hơn cho ký hiệu hiếm. Với một nguồn rời rạc và mã tiền tố, độ dài trung bình của mã Huffman nằm trong khoảng:

~~~text
H(X) <= L < H(X) + 1
~~~

Giới hạn này áp dụng cho mã ký hiệu tiền tố đơn giản. Mã số học hoặc range coding có thể tiến gần entropy hơn bằng cách mã hóa chuỗi ký hiệu thay vì gán một mã nguyên bit riêng cho mỗi ký hiệu.

### 5.3. Tương quan giữa các phần tử

Entropy của từng phần tử chưa phản ánh đầy đủ khi dữ liệu có tương quan. Ví dụ, trong bitmap đánh dấu các ID liên tiếp, nếu một bit bằng 1 thì các bit lân cận cũng có thể có xác suất bằng 1 cao hơn. Mã hóa theo run (độ dài chuỗi bit giống nhau), delta hoặc block có thể khai thác tương quan này.

Với chuỗi X1, X2, ..., Xn, lượng thông tin có điều kiện có thể mô tả bằng:

~~~text
H(X1, ..., Xn)
  = H(X1) + H(X2 | X1) + ... + H(Xn | X1, ..., Xn-1)
~~~

Nếu phần tử sau dễ dự đoán từ phần tử trước, entropy có điều kiện thấp hơn entropy riêng lẻ. Bộ nén khai thác mối quan hệ đó có thể dùng ít bit hơn mã hóa từng phần tử độc lập.

## 6. Từ giới hạn thông tin đến biểu diễn gọn

Giới hạn thông tin cho biết cần ít nhất bao nhiêu bit để phân biệt trạng thái. Nó chưa nói cách truy cập phần tử nhanh hoặc cập nhật một vị trí mà không giải mã toàn bộ dữ liệu.

Một biểu diễn gọn thường phải cân bằng:

- Số bit dùng để lưu payload.
- Số bit phụ để định vị hoặc giải mã.
- Thời gian truy vấn, cập nhật và duyệt.
- Khả năng cập nhật cục bộ hay phải giải mã một khối lớn.
- Chi phí xây dựng, nén lại và truyền dữ liệu.

### 6.1. Bitmap dày

Với miền U khóa và một bit cho mỗi khóa, bitmap cần U bit, không phụ thuộc số bit 1. Membership, add và remove đều có thể thực hiện bằng O(1) phép toán từ máy sau khi tính chỉ số. Hợp, giao và hiệu hai bitmap cần O(U / w) phép toán nếu từ máy có w bit.

Bitmap dày không phải luôn đạt giới hạn thấp nhất cho tập có cardinality cố định, nhưng nó rất dễ truy cập và phù hợp khi miền nhỏ hoặc mật độ khóa cao.

### 6.2. Danh sách vị trí bật

Một cách lưu tập thưa là giữ danh sách các chỉ số đang bật. Nếu có n khóa, mỗi chỉ số dùng w bit thì payload là n × w bit. Có thể sắp xếp danh sách để tìm kiếm nhị phân O(log n), hoặc dùng delta encoding để lưu chênh lệch giữa các khóa liên tiếp.

Khi khóa phân bố gần nhau, các delta thường nhỏ hơn khóa tuyệt đối và có thể dùng mã biến độ dài. Tuy nhiên, chèn một khóa ở giữa có thể làm thay đổi phần mã hóa tiếp theo; việc cập nhật ngẫu nhiên thường phức tạp hơn bitmap dày.

### 6.3. Run-length encoding

Nếu dữ liệu có các đoạn liên tiếp, lưu mỗi đoạn bằng điểm bắt đầu và độ dài có thể tiết kiệm bộ nhớ. Ví dụ, tập:

~~~text
{100, 101, 102, 103, 104, 900, 901, 902}
~~~

có thể lưu thành hai đoạn:

~~~text
(start=100, length=5)
(start=900, length=3)
~~~

Thay vì tám khóa, ta lưu bốn số. Nếu có hàng nghìn khóa liên tiếp, lợi ích có thể lớn. Nếu khóa rải rác, mỗi khóa có thể trở thành một đoạn riêng và metadata khiến biểu diễn kém hiệu quả.

### 6.4. Elias-Fano và tập số nguyên tăng dần

Elias-Fano là một cách mã hóa gọn dãy số nguyên tăng dần trong miền có giới hạn. Nó tách mỗi giá trị thành phần thấp có độ rộng cố định và phần cao được biểu diễn bằng bitmap đơn điệu. Với n số nguyên tăng dần trong miền tối đa U, dung lượng điển hình gần:

~~~text
n × (ceil(log2(U / n)) + 2) bits
~~~

theo dạng mã hóa cơ bản và bỏ qua một số chi tiết làm tròn. Cách mã hóa này có thể hỗ trợ truy vấn chọn phần tử thứ i và một số dạng tìm kiếm hiệu quả, tùy biến thể. Nó đặc biệt hữu ích cho ID, offset hoặc vị trí đã được sắp xếp và có mật độ thưa.

Không nên áp dụng Elias-Fano cho dữ liệu không có thứ tự nếu chưa sắp xếp và xác định cách khôi phục thứ tự ban đầu. Chi phí sắp xếp hoặc lưu hoán vị có thể làm mất lợi ích nén.

## 7. Succinct, compressed và compact data structures

Các thuật ngữ này mô tả những mục tiêu gần nhau nhưng không hoàn toàn giống nhau:

- **Compressed:** dùng một mô hình dữ liệu hoặc phân bố để giảm số bit so với biểu diễn thô; có thể cần giải mã và truy cập phức tạp.
- **Succinct:** dùng số bit gần giới hạn thông tin tối thiểu, thường chỉ thêm một lượng dư nhỏ để hỗ trợ các thao tác truy vấn.
- **Compact:** thuật ngữ rộng, thường chỉ cấu trúc dùng bộ nhớ ít hơn cách biểu diễn trực tiếp; mức độ gần giới hạn thông tin không nhất thiết được bảo đảm.

Một cấu trúc succinct thường có dạng:

~~~text
space = information_lower_bound + redundancy
~~~

Trong nhiều kết quả lý thuyết, redundancy có thể là o(n) bit hoặc một lượng nhỏ hơn bậc chính của payload. Nhưng để hỗ trợ rank, select, tìm kiếm hoặc cập nhật nhanh, cấu trúc có thể cần thêm chỉ mục và bảng phụ.

### 7.1. Rank và select trên bitmap

Với bitmap B:

- **rank1(i)** trả về số bit 1 trong các vị trí từ đầu đến i (theo một quy ước biên nhất quán).
- **select1(k)** trả về vị trí của bit 1 thứ k.

Quét bitmap từ đầu để tính rank tốn O(U) trong trường hợp xấu. Một cấu trúc rank hỗ trợ truy vấn nhanh có thể lưu tổng số bit 1 theo từng block và một số metadata bổ sung. Select có thể dùng chỉ mục tương tự hoặc kỹ thuật tìm kiếm trên các block.

Phần chỉ mục làm tăng bộ nhớ so với bitmap thuần, nhưng đổi lại truy vấn có thể nhanh hơn nhiều. Một thiết kế succinct cố gắng giữ phần dư nhỏ so với U bit trong khi vẫn hỗ trợ rank/select với giới hạn thời gian tốt.

### 7.2. Thông tin tối thiểu không quyết định độ phức tạp thao tác

Hai cách mã hóa có thể dùng gần cùng số bit nhưng có chi phí truy cập rất khác. Một mã hóa entropy toàn cục có thể nhỏ nhưng phải giải mã từ đầu để đọc phần tử thứ i. Một biểu diễn có thêm chỉ mục block dùng nhiều bit hơn nhưng định vị trực tiếp tới vùng cần giải mã.

Vì vậy, mục tiêu của cấu trúc dữ liệu không chỉ là đạt số bit tối thiểu. Cần đạt mức bộ nhớ phù hợp với các thao tác mà ứng dụng thực sự cần.

## 8. Đo bộ nhớ của các cấu trúc dữ liệu thông dụng

### 8.1. Mảng số nguyên

Mảng chứa n số nguyên có độ rộng cố định w bit có payload:

~~~text
payload_bits = n × w
~~~

Một triệu số nguyên 32 bit cần 32 triệu bit, tương đương khoảng 3,81 MiB payload. Mảng liên tục thường có locality tốt và không cần con trỏ cho từng phần tử. Bộ nhớ thực tế còn có header mảng, capacity dư và căn chỉnh.

### 8.2. Danh sách liên kết

Danh sách liên kết đơn có n nút. Nếu mỗi nút lưu giá trị w bit và con trỏ p bit:

~~~text
payload_and_links = n × (w + p)
~~~

Đây mới là phần trường dữ liệu và liên kết. Kích thước nút thật có thể lớn hơn do padding, alignment, header cấp phát và allocator metadata. Nếu w = 32 và p = 64, riêng giá trị cộng con trỏ đã là 96 bit mỗi nút, chưa tính chi phí khác. So với mảng 32 bit, danh sách có overhead đáng kể nhưng hỗ trợ chèn/xóa cục bộ thuận tiện khi đã có tham chiếu tới nút.

### 8.3. Cây tìm kiếm

Một nút cây nhị phân thường có khóa, hai con trỏ con và có thể có con trỏ cha, màu, chiều cao hoặc hệ số cân bằng. Nếu khóa w bit và hai con trỏ p bit:

~~~text
node_fields ≈ w + 2p + metadata_bits
~~~

Trong thực tế, căn chỉnh có thể khiến kích thước nút tăng lên bội số của 8, 16 hoặc 32 byte tùy ABI. Vì vậy, không nên ước lượng bộ nhớ cây chỉ bằng kích thước khóa.

### 8.4. Hash table

Hash table có thể cấp phát nhiều slot hơn số phần tử để giữ hệ số tải α = n / capacity. Nếu mỗi slot cần lưu khóa, giá trị và trạng thái, payload xấp xỉ:

~~~text
capacity ≈ n / α
memory ≈ capacity × slot_size
~~~

Một bảng dùng open addressing còn có thể cần control byte hoặc bit để phân biệt ô trống, đã dùng và tombstone. Bảng dùng chaining có thêm con trỏ và nút cho mỗi phần tử. Hệ số tải thấp hơn có thể cải thiện hiệu năng nhưng tăng bộ nhớ trên mỗi phần tử.

### 8.5. Bitmap và bitset

Bitmap dày có U bit, không phụ thuộc số bit 1. Nó rất tiết kiệm so với một Boolean lưu bằng byte cho từng phần tử, nhưng có thể lãng phí khi miền khóa lớn và tập rất thưa. Bitmap nén thay đổi biểu diễn theo mật độ và các đoạn liên tiếp.

## 9. Từ số bit lý thuyết đến RAM thực tế

Một phép tính theo payload không đủ để dự đoán chính xác RAM của chương trình. Cần xem thêm:

### Căn chỉnh và padding

CPU thường truy cập dữ liệu hiệu quả hơn khi trường được căn theo ranh giới nhất định. Trình biên dịch có thể chèn byte đệm giữa các trường hoặc cuối struct. Ví dụ, một struct có 32 bit dữ liệu và 64 bit con trỏ có thể chiếm 16 byte thay vì 12 byte tùy thứ tự trường và ABI.

### Header đối tượng và allocator

Ngôn ngữ có runtime quản lý đối tượng có thể lưu header cho kiểu, độ dài, trạng thái GC hoặc metadata khác. Allocator có thể cấp phát theo lớp kích thước, khiến một đối tượng 17 byte chiếm một block 24 hoặc 32 byte.

### Dung lượng dư

Mảng động thường cấp phát capacity lớn hơn size để append không phải cấp phát lại mỗi lần. Phần dư là chi phí có chủ đích nhằm giảm số lần sao chép và cấp phát.

### Phân mảnh

Các block nhỏ nằm rải rác trong heap có thể tạo khoảng trống không dùng được cho yêu cầu cấp phát khác. Dung lượng allocator giữ lại từ hệ điều hành cũng có thể lớn hơn tổng kích thước đối tượng đang sống.

### Bản sao tạm và lịch sử phiên bản

Thuật toán nén, sắp xếp hoặc cập nhật persistent có thể giữ đồng thời dữ liệu cũ, dữ liệu mới và vùng tạm. Bộ nhớ đỉnh trong lúc chuyển đổi có thể lớn hơn đáng kể kích thước trạng thái cuối.

### Cache và bộ nhớ không đồng nghĩa

Một biểu diễn nén có thể giảm RAM nhưng tăng số phép giải mã và truy cập ngẫu nhiên. Dữ liệu nhỏ hơn có thể vừa cache tốt hơn; ngược lại, giải mã phức tạp có thể làm chậm truy vấn. Cần đo cả memory footprint, cache miss, thông lượng và độ trễ.

## 10. Quy trình tính và đo bộ nhớ

Khi đánh giá một cấu trúc, hãy làm theo trình tự:

1. **Xác định trạng thái cần biểu diễn:** dãy có thứ tự, tập hợp, đa tập, ánh xạ hay đồ thị?
2. **Đếm số khả năng:** xác định M để tính giới hạn ceil(log2(M)) bit trong trường hợp xấu nhất.
3. **Mô tả phân bố dữ liệu:** có miền nhỏ, giá trị lặp, khoảng liên tiếp, tương quan hoặc phân bố lệch không?
4. **Tính payload:** số phần tử nhân số bit mỗi phần tử, bitmap, delta hoặc mã hóa phù hợp.
5. **Tính metadata:** con trỏ, độ dài, chỉ mục, trạng thái ô, header logic và thông tin phiên bản.
6. **Tính chi phí runtime:** padding, alignment, allocator, capacity và bản sao tạm.
7. **Đánh giá thao tác:** truy cập ngẫu nhiên, tìm kiếm, cập nhật, duyệt, hợp/giao và giải mã tốn bao nhiêu?
8. **Đo trên triển khai thật:** dùng profiler hoặc công cụ đo heap/RSS phù hợp với runtime; đo cả trạng thái ổn định và bộ nhớ đỉnh.
9. **So sánh trên cùng dữ liệu:** dùng cùng tập đầu vào, cùng số phần tử, cùng thao tác và cùng thời điểm đo.

Khi báo cáo, ghi rõ đơn vị và phạm vi: payload bit, số byte cấp phát, heap đang dùng, RSS của tiến trình hay bộ nhớ đỉnh. Những chỉ số này trả lời các câu hỏi khác nhau và không thể thay thế lẫn nhau.

## 11. Ví dụ chọn biểu diễn theo yêu cầu

### Trường hợp A: tập mã trạng thái từ 0 đến 255

Miền chỉ có 256 giá trị. Nếu chỉ cần biết mã nào xuất hiện, bitmap 256 bit (32 byte) rất gọn và thao tác membership nhanh. Hash set có thể cần nhiều metadata hơn mà không đem lại lợi ích rõ ràng.

### Trường hợp B: tập ID 32 bit rất thưa

Nếu chỉ có vài nghìn ID trong miền 2^32, bitmap dày cần 512 MiB. Một hash set, danh sách ID đã sắp xếp, Elias-Fano hoặc Roaring Bitmap có thể phù hợp hơn tùy phân bố và thao tác. Nếu cần hợp/giao nhiều tập, bitmap nén thường đáng xem xét.

### Trường hợp C: dãy giá trị có thứ tự và nhiều giá trị lặp

Nếu thứ tự phải được giữ, không thể chỉ lưu một tập các giá trị. Có thể dùng run-length encoding cho các đoạn lặp, hoặc mã hóa delta nếu giá trị kế tiếp gần giá trị trước. Cần lưu đủ thông tin độ dài và vị trí để khôi phục đúng dãy.

### Trường hợp D: nhiều phiên bản của một cấu trúc

Nếu cần giữ lịch sử, không chỉ đo một phiên bản. Hãy tính số nút mới mỗi lần cập nhật, lượng cấu trúc được chia sẻ và số gốc phiên bản còn sống. Một cấu trúc persistent có thể tiết kiệm hơn snapshot đầy đủ, nhưng lịch sử dài vẫn có thể giữ nhiều nút trong bộ nhớ.

## 12. Những giới hạn cần nhớ

- Giới hạn thông tin không nói rằng một cấu trúc có thể hỗ trợ mọi thao tác trong cùng số bit tối thiểu.
- Entropy là giới hạn trung bình theo phân bố; không phải cam kết số bit cho mọi đầu vào.
- Mã hóa gần giới hạn thường cần thêm chi phí tính toán, chỉ mục hoặc giải mã.
- Không thể nén không mất dữ liệu mọi chuỗi đầu vào xuống ngắn hơn trong trường hợp xấu nhất.
- Dữ liệu mutable được tham chiếu từ nhiều phiên bản có thể làm mất ý nghĩa snapshot dù cấu trúc ngoài là bất biến.
- Bộ nhớ thực tế phụ thuộc runtime, ABI, allocator, căn chỉnh và hành vi cấp phát.
- So sánh hai cấu trúc phải tính cả bộ nhớ phụ và chi phí thời gian, không chỉ payload.

## 13. Ghi nhớ

Để lưu M trạng thái khác nhau mà không mất thông tin, cần ít nhất ceil(log2(M)) bit trong trường hợp xấu nhất. Dãy có thứ tự, tập hợp, đa tập và hoán vị có số trạng thái khác nhau nên có giới hạn thông tin khác nhau. Entropy mô tả lượng thông tin trung bình theo phân bố; mã hóa entropy, delta và run-length có thể tận dụng dữ liệu lệch hoặc tương quan.

Khi đánh giá cấu trúc dữ liệu, hãy tách payload, metadata và chi phí runtime. Bitmap dày dùng một bit cho mỗi khóa trong miền; danh sách liên kết trả thêm chi phí con trỏ; cây và hash table cần metadata để định vị; cấu trúc succinct cố gắng tiến gần giới hạn thông tin trong khi vẫn hỗ trợ truy vấn. Lựa chọn tốt là biểu diễn đáp ứng được cả ngân sách bộ nhớ lẫn thời gian thao tác mà ứng dụng yêu cầu.
