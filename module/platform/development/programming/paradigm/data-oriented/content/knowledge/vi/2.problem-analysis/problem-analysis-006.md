# Ước lượng kích thước tập dữ liệu và mức độ biến động

Trong **Data-Oriented Programming (DOP)**, hiểu dữ liệu còn có nghĩa là hiểu dữ liệu có bao nhiêu, lớn đến đâu, thay đổi nhanh thế nào và phần nào của nó thường được xử lý cùng nhau. Những thông tin này ảnh hưởng trực tiếp đến hợp đồng dữ liệu, cách chia các phép xử lý, cách bố trí bộ nhớ và lựa chọn giữa xử lý theo lô với xử lý liên tục.

Một con số như “mỗi ngày có một triệu bản ghi” chưa đủ để thiết kế hệ thống. Một triệu bản ghi ngắn, cố định có đặc điểm rất khác một triệu bản ghi chứa chuỗi dài, mảng lồng nhau và nhiều trường tùy chọn. Tương tự, một triệu bản ghi đến đều trong một ngày khác với cùng số lượng dồn vào vài phút.

Sau bài học này, có thể phân tích một tập dữ liệu qua bốn góc nhìn:

1. **Quy mô:** số bản ghi, kích thước mỗi bản ghi, tổng dung lượng và phần dữ liệu cần giữ cùng lúc.
2. **Hình dạng:** kiểu trường, độ dài biến thiên, giá trị thiếu, mức độ thưa và phân bố khóa.
3. **Biến động:** tốc độ phát sinh, đỉnh tải, tăng trưởng, cập nhật, xóa và dữ liệu đến muộn.
4. **Cách sử dụng:** dữ liệu được đọc theo hàng hay theo cột, theo lô hay theo luồng, và phép xử lý cần bao nhiêu bộ nhớ trung gian.

## 1. “Kích thước dữ liệu” có nhiều nghĩa

Khi ước lượng, hãy xác định đang nói đến kích thước ở giai đoạn nào của vòng đời dữ liệu. Không nên dùng dung lượng JSON trên mạng để kết luận trực tiếp lượng RAM mà chương trình cần.

| Đại lượng | Ý nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| Số lượng bản ghi (`N`) | Số phần tử trong tập dữ liệu | Bao nhiêu bản ghi được tạo trong một khoảng thời gian và bao nhiêu bản ghi còn hiệu lực? |
| Kích thước tuần tự hóa | Số byte khi truyền hoặc lưu ở định dạng như JSON, CSV hay nhị phân | Có bao nhiêu byte trên mạng hoặc trong tệp? Có nén không? |
| Kích thước trong bộ nhớ | Dung lượng sau khi giải mã thành object, cấu trúc, mảng và chỉ mục | Runtime cần bao nhiêu RAM để giữ dữ liệu đã đọc? |
| Tập dữ liệu đang hoạt động (*working set*) | Phần dữ liệu thực sự cần truy cập trong một thời điểm | Một phép xử lý cần toàn bộ lịch sử hay chỉ cửa sổ gần đây? |
| Dữ liệu trung gian | Kết quả tạm tạo ra trong lúc lọc, biến đổi, sắp xếp, nhóm hoặc nối | Có tạo thêm bản sao hoặc giữ đồng thời đầu vào và đầu ra không? |
| Tốc độ dữ liệu | Số bản ghi hoặc byte đến trong một đơn vị thời gian | Hệ thống phải tiếp nhận và xử lý bao nhiêu mỗi giây? |

Ví dụ, một tệp JSON 100 MB sau khi giải mã có thể chiếm nhiều RAM hơn đáng kể do chuỗi, object, mảng và cấu trúc quản lý của runtime. Ngược lại, nếu chỉ đọc một cửa sổ nhỏ từ tệp lớn, bộ nhớ hoạt động có thể nhỏ hơn nhiều so với tổng dung lượng lưu trữ.

Vì vậy, trước khi tính toán, cần thống nhất **đơn vị và ranh giới đo**: byte hay bản ghi, dữ liệu thô hay đã giải mã, toàn bộ thời gian lưu giữ hay chỉ phần đang hoạt động. Khi đổi đơn vị, phân biệt MB theo hệ thập phân (1 MB = 1.000.000 byte) với MiB theo hệ nhị phân (1 MiB = 1.048.576 byte).

## 2. Ước lượng số lượng và dung lượng

### 2.1. Ước lượng số bản ghi theo thời gian lưu giữ

Nếu dữ liệu phát sinh tương đối đều, có thể bắt đầu bằng:

\[
N_{\text{retained}} = R_{\text{period}} \times T_{\text{periods}}
\]

Trong đó:

- `R_period` là số bản ghi trung bình trong một khoảng thời gian, chẳng hạn một ngày.
- `T_periods` là số khoảng thời gian cần lưu giữ.
- `N_retained` là số bản ghi ước tính có trong toàn bộ thời gian lưu giữ.

Nếu đo tốc độ theo giây, công thức tương ứng là:

\[
N_{\text{retained}} = \lambda_{\text{avg}} \times T_{\text{seconds}}
\]

Đây là ước lượng ban đầu. Khi có xóa, cập nhật, khử trùng lặp, hết hạn hoặc nhập dữ liệu lịch sử, cần điều chỉnh theo quy tắc vòng đời thực tế. Với dữ liệu tăng trưởng theo thời gian, không nên giả định tốc độ hôm nay luôn đại diện cho các tháng sau.

### 2.2. Ước lượng kích thước tuần tự hóa

Nếu kích thước bản ghi tương đối đồng đều:

\[
B_{\text{serialized}} \approx N \times \overline{S}_{\text{record}}
\]

`S_record` là số byte trung bình của một bản ghi sau khi tuần tự hóa. Nếu bản ghi có nhiều loại hoặc kích thước thay đổi mạnh, chia thành nhóm để tính:

\[
B_{\text{serialized}} \approx \sum_{i=1}^{m} N_i \times \overline{S_i}
\]

Ví dụ, tập dữ liệu có 80% sự kiện ngắn trung bình 200 byte và 20% sự kiện dài trung bình 1.200 byte thì kích thước trung bình có trọng số là:

\[
0.8 \times 200 + 0.2 \times 1200 = 400\ \text{byte/bản ghi}
\]

Không nên lấy trung bình đơn giản của hai nhóm (700 byte) vì hai nhóm có số lượng khác nhau. Nếu phân bố có đuôi dài, hãy ghi thêm các phân vị như p50, p95 và p99 để thấy những bản ghi lớn bất thường.

### 2.3. Ước lượng bộ nhớ khi xử lý

Một cách mô hình hóa hữu ích là:

\[
M_{\text{process peak}} \approx M_{\text{runtime base}} + M_{\text{working}} + M_{\text{indexes}} + M_{\text{intermediate}} + M_{\text{buffers}} + M_{\text{concurrent}}
\]

Trong đó:

- `M_working`: dữ liệu đã giải mã mà phép xử lý cần truy cập.
- `M_runtime base`: bộ nhớ nền của runtime, mã thực thi và các cấu trúc cố định liên quan.
- `M_indexes`: chỉ mục, bảng băm, cấu trúc tra cứu và metadata bổ sung.
- `M_intermediate`: mảng hoặc tập kết quả tạm trong các bước biến đổi.
- `M_buffers`: bộ đệm đọc/ghi, hàng đợi và batch đang chờ.
- `M_concurrent`: dữ liệu bổ sung do các tác vụ đồng thời giữ lại, chưa được tính ở những thành phần trên.

Đây là mô hình để đặt câu hỏi và cộng các thành phần; không phải hệ số cố định dùng được cho mọi ngôn ngữ hoặc runtime. Mỗi vùng bộ nhớ chỉ được tính một lần: nếu nhiều bước cùng tham chiếu một buffer thì không cộng buffer đó lặp lại, còn nếu chúng tạo các bản sao độc lập thì phải tính riêng. Cách đáng tin cậy hơn là giải mã một mẫu đại diện trong chính môi trường triển khai, đo dung lượng thực tế và dùng kết quả đó để hiệu chỉnh ước lượng.

Một số phép xử lý tạo bản sao đáng kể. Chẳng hạn, nếu bước `map` tạo một mảng mới trong khi mảng cũ vẫn còn được tham chiếu, cả hai có thể cùng tồn tại. Sắp xếp, nhóm, nối và chuyển đổi định dạng cũng có thể cần bộ nhớ tạm. Vì thế, phải ước lượng **đỉnh bộ nhớ trong suốt pipeline**, không chỉ kích thước đầu vào.

## 3. Phân tích hình dạng và phân bố dữ liệu

Hai tập dữ liệu có cùng số bản ghi vẫn có thể có chi phí xử lý rất khác nhau. Hãy xem xét cấu trúc bên trong mỗi bản ghi và cách các giá trị phân bố.

| Đặc điểm | Ví dụ | Ảnh hưởng cần xem xét |
| --- | --- | --- |
| Trường có kích thước cố định | số nguyên, timestamp, cờ boolean | Dễ ước lượng dung lượng và truy cập theo cột. |
| Trường có kích thước biến đổi | tên, mô tả, nội dung văn bản | Kích thước phụ thuộc độ dài; cần đo phân vị và trường hợp cực đại hợp lệ. |
| Trường tùy chọn hoặc `null` | địa chỉ phụ, mã khuyến mãi | Tỷ lệ có giá trị ảnh hưởng dung lượng và nhánh xử lý. |
| Cấu trúc lồng nhau | danh sách mặt hàng trong đơn hàng | Một bản ghi ngoài có thể chứa số phần tử con rất khác nhau. |
| Khóa có cardinality cao | mã giao dịch gần như duy nhất | Chỉ mục hoặc nhóm theo khóa có thể cần nhiều mục. |
| Phân bố lệch (*skew*) | một khách hàng tạo phần lớn sự kiện | Một số nhóm trở thành điểm nóng về bộ nhớ và tải xử lý. |
| Dữ liệu thưa (*sparse*) | phần lớn thực thể không có thành phần tùy chọn | Lưu trữ dày và lưu trữ thưa có chi phí khác nhau. |
| Bản ghi trùng hoặc gần trùng | sự kiện được gửi lại sau timeout | Cần xác định có khử trùng và giữ khóa chống lặp hay không. |

### Lấy mẫu phải đại diện

Không nên đo 100 bản ghi đầu tiên rồi nhân với tổng số lượng nếu dữ liệu được sắp theo nguồn, thời gian hoặc loại. Mẫu tốt nên bao gồm:

- Nhiều thời điểm khác nhau: giờ bình thường, giờ cao điểm, ngày làm việc và ngày cuối tuần nếu có khác biệt.
- Nhiều nguồn hoặc nhóm dữ liệu: tenant, loại sự kiện, loại thực thể hay phiên bản schema.
- Bản ghi thông thường và bản ghi lớn nhưng vẫn hợp lệ; đo p50, p95, p99 hoặc giá trị cực đại theo quy tắc nghiệp vụ.
- Tỷ lệ trường thiếu, `null`, mảng rỗng và mảng có nhiều phần tử.
- Các khóa phổ biến và khóa hiếm để phát hiện phân bố lệch.

Khi mẫu thay đổi đáng kể giữa các nhóm, hãy lập ước lượng riêng cho từng nhóm thay vì ép tất cả vào một giá trị trung bình duy nhất.

## 4. Phân tích mức độ biến động

Quy mô mô tả dữ liệu đang có; biến động mô tả dữ liệu thay đổi như thế nào theo thời gian và theo từng nhóm. Với một hệ thống xử lý liên tục, đỉnh tải và tốc độ thay đổi thường quan trọng hơn số lượng trung bình.

### 4.1. Tốc độ đến và đỉnh tải

Tốc độ trung bình:

\[
\lambda_{\text{avg}} = \frac{N_{\text{period}}}{T_{\text{period}}}
\]

Tuy nhiên, không nên dùng tốc độ trung bình để thay cho tốc độ đỉnh. Hãy đo theo cửa sổ thời gian đủ nhỏ để thấy burst (đợt tăng đột biến), đồng thời ghi p95/p99 của tốc độ nếu phù hợp. Một hệ thống nhận 60.000 sự kiện mỗi giờ có trung bình khoảng 16,7 sự kiện/giây; nếu phần lớn sự kiện dồn vào 10 phút, tải thực tế trong khoảng đó cao hơn nhiều.

Đối với luồng dữ liệu, hãy xác định:

- Tốc độ trung bình và tốc độ cao nhất theo cửa sổ 1 giây, 1 phút hoặc khoảng thời gian phù hợp với ứng dụng.
- Burst kéo dài bao lâu và xuất hiện với tần suất nào.
- Hệ thống có thể tạm lưu hàng đợi không; hàng đợi tối đa bao nhiêu byte hoặc bản ghi.
- Khi tốc độ đến lớn hơn tốc độ xử lý, chính sách là backpressure, giảm tải, ghi đệm, bỏ dữ liệu hay báo lỗi.

Nếu tốc độ đến là `λ_in` và tốc độ xử lý đo được là `μ_process`, khi `λ_in` liên tục lớn hơn `μ_process`, hàng đợi sẽ tăng. Tăng bộ đệm chỉ trì hoãn thời điểm đầy; nó không giải quyết tình trạng thiếu năng lực xử lý kéo dài.

### 4.2. Tăng trưởng theo thời gian

Phân biệt tăng trưởng tuyến tính với tăng trưởng theo tỷ lệ:

- Tuyến tính: `N(t) = N0 + r × t`, khi mỗi khoảng thời gian tăng thêm gần như cùng một số bản ghi.
- Theo tỷ lệ: `N(t) = N0 × (1 + g)^t`, khi mỗi khoảng tăng theo một tỷ lệ `g` gần ổn định.

Các công thức này chỉ mô tả kịch bản. Dữ liệu thực có thể chịu ảnh hưởng của mùa vụ, chiến dịch, số lượng người dùng, chính sách lưu trữ hoặc thay đổi sản phẩm. Nên lập ít nhất ba kịch bản **thấp, kỳ vọng và cao**, rồi cập nhật dự báo bằng số liệu mới.

### 4.3. Tỷ lệ thêm, sửa và xóa

Một bảng có một triệu hàng và gần như bất biến có chi phí khác bảng có cùng số hàng nhưng liên tục được cập nhật. Hãy ước lượng riêng:

- Số bản ghi mới trong một đơn vị thời gian.
- Số bản ghi bị sửa hoặc thay thế.
- Số bản ghi bị xóa, hết hạn hoặc chuyển sang lưu trữ lạnh.
- Số sự kiện gửi lại, sự kiện đến trễ và thao tác khử trùng.

Tỷ lệ biến động này ảnh hưởng đến việc có thể xử lý theo batch, giữ snapshot, tính lại toàn bộ hay chỉ cập nhật phần thay đổi. Nếu dữ liệu đầu vào bất biến và mỗi bước tạo kết quả mới, cần tính cả dung lượng của các phiên bản cùng tồn tại. Nếu cập nhật tại chỗ, phải xác định rõ quyền sở hữu và nơi được phép thay đổi để không phá vỡ hợp đồng dữ liệu.

### 4.4. Độ lệch và thay đổi cấu trúc

Phân bố dữ liệu có thể thay đổi dù tổng số bản ghi gần như không đổi. Ví dụ, một mã khách hàng đột nhiên nhận phần lớn sự kiện; một loại bản ghi bắt đầu có trường mô tả rất dài; hoặc một phiên bản schema mới làm tăng số trường tùy chọn.

Các thay đổi này có thể làm tăng kích thước trung bình, tạo điểm nóng khi nhóm theo khóa, làm mất cân bằng giữa các worker hoặc thay đổi tỷ lệ dữ liệu phải xử lý. Vì thế, nên theo dõi không chỉ tổng số mà cả phân bố theo loại, nguồn, khóa và kích thước bản ghi.

## 5. Quy trình ước lượng trước khi chọn cách tổ chức dữ liệu

Có thể thực hiện theo trình tự sau để kết quả đủ rõ cho quyết định thiết kế:

1. **Khoanh ranh giới bài toán.** Xác định nguồn, đầu ra, khoảng thời gian lưu giữ, dữ liệu nào cần xử lý cùng lúc và dữ liệu nào có thể đọc theo từng phần.
2. **Định nghĩa đơn vị đo.** Ghi rõ bản ghi, byte tuần tự hóa, byte trong bộ nhớ, bản ghi/giây, byte/giây và cửa sổ thời gian.
3. **Lập hồ sơ hình dạng dữ liệu.** Liệt kê trường, kiểu, đơn vị, trường tùy chọn, độ dài biến thiên, khóa và quan hệ giữa các bản ghi.
4. **Đo mẫu đại diện.** Đo số byte khi truyền/lưu và dung lượng sau giải mã; thống kê trung bình cùng p50/p95/p99 cho các trường biến thiên.
5. **Ước lượng vòng đời và tốc độ.** Tính số lượng theo thời gian lưu giữ, tốc độ trung bình, đỉnh tải, burst, tỷ lệ cập nhật và kịch bản tăng trưởng.
6. **Vẽ pipeline xử lý.** Đánh dấu bước lọc, ánh xạ, nhóm, sắp xếp, nối và các bản sao hoặc buffer có thể tồn tại đồng thời.
7. **Tính tập hoạt động và đỉnh bộ nhớ.** Ước lượng phần dữ liệu thực sự cần trong RAM, chỉ mục, batch, hàng đợi và tác vụ đồng thời.
8. **Kiểm tra bằng phép đo.** Chạy một mẫu có kích thước và phân bố gần thực tế, đo thời gian, bộ nhớ, throughput và độ dài hàng đợi; hiệu chỉnh giả định.

Kết quả cuối cùng nên là một **dải ước lượng có giả định**, không chỉ một con số duy nhất. Ví dụ: dung lượng lưu giữ kỳ vọng là 600 MB dữ liệu tuần tự hóa, kịch bản cao là 1,2 GB; working set dự kiến 40 MB nhưng có thể đạt 90 MB khi burst và các batch chồng lấp. Con số phải đi kèm nguồn đo và điều kiện để người khác có thể kiểm tra lại.

## 6. Ví dụ: ước lượng tập sự kiện trong 14 ngày

Giả sử một dịch vụ ghi nhận sự kiện có các giả định ban đầu:

| Thông số | Giá trị giả định |
| --- | ---: |
| Sự kiện trung bình mỗi ngày | 120.000 |
| Thời gian lưu giữ | 14 ngày |
| Kích thước JSON trung bình mỗi sự kiện | 360 byte |
| Hệ số burst để lập kịch bản tải cao | 4 lần tốc độ trung bình |
| Cửa sổ dữ liệu nóng cần truy cập | 2 giờ |
| Hệ số heap đo từ prototype | 2,2 lần kích thước tuần tự hóa |
| Chỉ mục bổ sung trong working set | 25% phần heap đã giải mã |

### 6.1. Dung lượng lưu giữ

Số sự kiện cần lưu:

\[
N = 120000 \times 14 = 1.680.000\ \text{sự kiện}
\]

Dung lượng tuần tự hóa ước tính:

\[
B = 1.680.000 \times 360 = 604.800.000\ \text{byte}
\]

Tức khoảng **604,8 MB** theo hệ thập phân, hay khoảng **576,8 MiB**. Con số này chưa bao gồm phần nén thực tế, metadata, chỉ mục lưu trữ, bản sao dự phòng hoặc log của hệ thống lưu trữ.

### 6.2. Tốc độ trung bình và kịch bản burst

Một ngày có 86.400 giây:

\[
\lambda_{\text{avg}} = \frac{120000}{86400} \approx 1,39\ \text{sự kiện/giây}
\]

Với hệ số burst 4 lần:

\[
\lambda_{\text{peak}} \approx 1,39 \times 4 = 5,56\ \text{sự kiện/giây}
\]

Nếu dùng giả định bảo thủ rằng cửa sổ nóng 2 giờ duy trì ở tốc độ đỉnh, số sự kiện trong cửa sổ là:

\[
N_{\text{hot}} \approx 5,56 \times 7200 \approx 40000
\]

Dung lượng tuần tự hóa của cửa sổ đó là `40.000 × 360 = 14,4 MB`. Với hệ số heap 2,2 đã đo từ prototype, phần dữ liệu giải mã ước tính khoảng `31,68 MB`. Chỉ mục chiếm thêm 25% phần này, tương đương `7,92 MB`. Tổng working set ước tính khoảng **39,6 MB**, chưa tính buffer đọc/ghi và các batch khác đang chạy đồng thời.

Hệ số 2,2 và 25% là giả định của ví dụ, không phải quy tắc chung cho JavaScript hay cho mọi cấu trúc dữ liệu. Khi triển khai thật, cần đo bằng bản ghi đại diện và runtime thực tế. Nếu dữ liệu có chuỗi dài hơn, mảng lồng nhau hoặc chỉ mục khác, kết quả có thể thay đổi rõ rệt.

### 6.3. Ý nghĩa đối với thiết kế

Ví dụ cho thấy ba con số trả lời ba câu hỏi khác nhau:

- 604,8 MB mô tả dung lượng tuần tự hóa của toàn bộ dữ liệu lưu trong 14 ngày.
- 39,6 MB là ước lượng working set cho cửa sổ nóng 2 giờ theo các giả định đã nêu.
- 5,56 sự kiện/giây mô tả tốc độ đầu vào của kịch bản burst, từ đó cần kiểm tra khả năng xử lý và hàng đợi.

Không được lấy một con số thay cho cả ba. Một chương trình có thể lưu toàn bộ lịch sử ở thiết bị lưu trữ nhưng chỉ nạp từng batch nhỏ vào bộ nhớ; một dịch vụ khác có thể giữ nhiều giờ dữ liệu cùng các chỉ mục để truy vấn nhanh.

## 7. Liên hệ với batch, SoA, ECS và SIMD

Ước lượng quy mô và biến động giúp lựa chọn cách tổ chức dữ liệu dựa trên kiểu truy cập thực tế.

### Xử lý theo lô và xử lý liên tục

Với batch có `B` bản ghi và kích thước trong bộ nhớ trung bình `S_heap`, riêng dữ liệu của một batch có thể cần xấp xỉ:

\[
M_{\text{batch}} \approx B \times S_{\text{heap}}
\]

Nếu pipeline giữ đồng thời batch đầu vào, batch kết quả và một buffer sắp xếp, bộ nhớ thực tế sẽ lớn hơn phép nhân trên. Batch lớn có thể giảm overhead gọi hàm hoặc I/O trên từng bản ghi, nhưng cũng làm tăng bộ nhớ và thời gian chờ trước khi phát kết quả. Batch nhỏ giảm working set nhưng có thể tăng chi phí điều phối.

Với xử lý liên tục, cần theo dõi tốc độ đến, tốc độ xử lý, độ dài hàng đợi và độ trễ. Nếu phép tính chỉ cần dữ liệu gần đây, cửa sổ thời gian hoặc cửa sổ số lượng có thể giới hạn working set. Nếu kết quả cần toàn bộ lịch sử, phải xác định cách lưu trữ và truy vấn phần lịch sử đó.

### AoS và SoA

Giả sử mỗi thực thể có vị trí và vận tốc:

```ts
// Array of Structures (AoS): các trường của một thực thể nằm cùng nhau.
const entities = [
  { x: 1, y: 2, vx: 0.1, vy: 0.2 },
  { x: 3, y: 4, vx: 0.3, vy: 0.4 },
];

// Structure of Arrays (SoA): mỗi trường được lưu thành một mảng.
const positionsX = new Float32Array([1, 3]);
const positionsY = new Float32Array([2, 4]);
const velocitiesX = new Float32Array([0.1, 0.3]);
const velocitiesY = new Float32Array([0.2, 0.4]);
```

- AoS thuận tiện khi mỗi phép xử lý thường đọc nhiều trường của cùng một thực thể.
- SoA có thể phù hợp khi quét hàng loạt một vài trường, ví dụ cập nhật tất cả tọa độ `x` bằng vận tốc `vx`.
- Nếu chỉ một phần thực thể có một thành phần, cần tính tỷ lệ hiện diện và chi phí lưu trữ thưa trước khi chọn cách biểu diễn.

Không có bố trí nào luôn nhanh hơn. Cần đo với số lượng, kích thước bản ghi, phân bố trường và mẫu truy cập gần thực tế.

### ECS và phân bố thành phần

Trong ECS (Entity Component System), số thực thể tổng không nói lên toàn bộ chi phí truy vấn. Một hệ thống chỉ xử lý thực thể có cả `Position` và `Velocity`; do đó cần biết:

- Tổng số thực thể.
- Tỷ lệ thực thể có từng thành phần và tỷ lệ có đồng thời tổ hợp thành phần mà hệ thống cần.
- Số nhóm/archetype hoặc chunk phát sinh từ các tổ hợp thành phần.
- Tần suất thực thể được thêm, xóa hoặc chuyển nhóm khi thành phần thay đổi.

Ví dụ, một triệu thực thể nhưng chỉ 15% có cả `Position` và `Velocity` thì truy vấn cập nhật chuyển động có tập ứng viên khoảng 150.000 thực thể. Nếu tỷ lệ này thay đổi theo thời gian, dung lượng và chi phí truy vấn cũng thay đổi. Ước lượng theo tổng thực thể mà bỏ qua phân bố thành phần sẽ dễ dẫn đến quyết định sai.

### SIMD và kiểu dữ liệu số

SIMD (Single Instruction, Multiple Data) có thể áp dụng một phép toán lên nhiều phần tử số trong một lệnh vector. Để đánh giá khả năng này, cần biết dữ liệu có nằm thành các dãy số liên tục hay không, batch có đủ lớn không, kiểu số nào được dùng và có phụ thuộc giữa các phần tử hay không.

Mảng số có kiểu như `Float32Array` có thể giúp biểu diễn dữ liệu gọn và thuận lợi cho xử lý liên tiếp trên nền tảng hỗ trợ. Tuy nhiên, viết một vòng lặp trên mảng không đảm bảo runtime sẽ tự động vector hóa. Cần benchmark trong môi trường mục tiêu, đồng thời kiểm tra sai số số thực và tính đúng đắn của kết quả.

## 8. Những sai lầm thường gặp khi ước lượng

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ đếm số bản ghi | Bỏ qua bản ghi dài, trường lồng nhau và khóa cardinality cao | Đo kích thước theo nhóm và phân vị. |
| Dùng kích thước JSON làm RAM | Ước lượng thiếu heap, object, chỉ mục và buffer | Đo sau giải mã trong runtime thật. |
| Chỉ tính tốc độ trung bình | Không dự phòng burst và hàng đợi | Đo đỉnh theo cửa sổ thời gian và kịch bản tải cao. |
| Giả định dữ liệu phân bố đều | Bỏ qua khóa nóng và nhóm quá lớn | Kiểm tra độ lệch theo nguồn, tenant và khóa. |
| Chỉ tính đầu vào, bỏ qua bản sao | Thiếu bộ nhớ ở bước `map`, `sort`, `join` hoặc `group by` | Vẽ pipeline và xác định thời điểm các vùng dữ liệu cùng tồn tại. |
| Dùng một hệ số overhead cố định | Dự báo sai giữa các runtime và cấu trúc khác nhau | Hiệu chỉnh bằng prototype và phép đo. |
| Chọn SoA/ECS/SIMD chỉ vì tập dữ liệu lớn | Tăng độ phức tạp mà không cải thiện đúng nút thắt | Đo kiểu truy cập và benchmark trước khi đổi bố trí. |
| Không dự báo tăng trưởng và lưu giữ | Hệ thống vượt giới hạn sau một thời gian | Lập kịch bản thấp, kỳ vọng và cao; xem lại định kỳ. |

## 9. Mẫu ghi nhận để dùng cho bài toán thực tế

Trước khi chốt thiết kế, có thể điền mẫu sau:

```text
Tên tập dữ liệu / mục đích sử dụng:
Nguồn và ranh giới đo:
Đơn vị đo: bản ghi, byte, bản ghi/giây, byte/giây:
Số bản ghi hiện tại:
Số bản ghi trung bình theo ngày/giờ:
Tốc độ trung bình và tốc độ đỉnh theo cửa sổ:
Thời gian lưu giữ và chính sách hết hạn:
Kích thước tuần tự hóa: trung bình, p50, p95, p99:
Kích thước sau giải mã: đo trên mẫu nào, bằng runtime nào:
Trường biến thiên, trường tùy chọn, cấu trúc lồng nhau:
Cardinality khóa, tỷ lệ trùng, tỷ lệ dữ liệu thưa và độ lệch:
Tỷ lệ thêm / sửa / xóa / gửi lại / đến muộn:
Working set cần giữ đồng thời:
Các bước tạo bản sao, chỉ mục, batch, buffer và dữ liệu trung gian:
Số tác vụ đồng thời và ngân sách bộ nhớ:
Kịch bản thấp / kỳ vọng / cao và giả định của từng kịch bản:
Phép đo cần thực hiện để kiểm chứng:
```

**Bài tập áp dụng.** Một hệ thống nhận 50.000 bản ghi mỗi ngày và lưu 30 ngày. Bản ghi thông thường có kích thước JSON 500 byte; 5% bản ghi có mảng chi tiết làm tổng kích thước của chúng gấp 8 lần bản ghi thông thường. Giả sử tỷ lệ 5% này đúng ở cả giờ bình thường và giờ cao điểm. Hãy tính số bản ghi và dung lượng tuần tự hóa trung bình có trọng số. Tiếp đó, giả sử một giờ trong cửa sổ xử lý hai giờ có tốc độ đến gấp 6 lần trung bình, còn giờ kia ở mức trung bình; hãy ước lượng số bản ghi trong working set. Cuối cùng, liệt kê những phép đo cần có để ước lượng RAM sau giải mã và giải thích vì sao không thể suy ra RAM chỉ từ kích thước JSON.

Ước lượng kích thước và mức độ biến động là một phần của phân tích bài toán, không phải bước tối ưu sau cùng. Khi biết dữ liệu có bao nhiêu, hình dạng ra sao, thay đổi với tốc độ nào và pipeline giữ những phần nào cùng lúc, ta có cơ sở để viết hợp đồng rõ ràng, giới hạn trạng thái biến đổi và chọn cách xử lý phù hợp. Những phép đo đó cũng cho biết khi nào nên giữ thiết kế đơn giản, khi nào cần batch, bố trí SoA, ECS hoặc xem xét SIMD để cân bằng giữa khả năng hiểu và hiệu năng.
