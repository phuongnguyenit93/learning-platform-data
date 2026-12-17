# Kiểm tra schema, phạm vi giá trị và tính sẵn có của đặc trưng

## 1. Vì sao phải kiểm tra đặc trưng trước khi huấn luyện?

Một mô hình học máy chỉ có thể học từ dữ liệu mà pipeline cung cấp. Nếu một cột đổi kiểu dữ liệu, đơn vị đo bị thay đổi, giá trị vượt miền hợp lệ hoặc đặc trưng chỉ xuất hiện sau thời điểm cần dự đoán, mô hình có thể cho kết quả sai dù thuật toán và siêu tham số không thay đổi.

Những lỗi này thường khó nhận ra nếu chỉ xem vài dòng dữ liệu hoặc kiểm tra metric tổng thể. Ví dụ:

- `age` vốn là số nguyên nhưng nguồn mới gửi chuỗi `"34 years"`.
- `amount` được ghi bằng đồng ở train nhưng bằng nghìn đồng ở dữ liệu inference.
- Một trường tỷ lệ vốn nằm trong `[0, 1]` lại có giá trị `35` do hệ thống nguồn chuyển sang phần trăm.
- `last_payment_date` được cập nhật sau thời điểm tạo dự đoán, khiến pipeline vô tình dùng thông tin tương lai.
- Một đặc trưng được tính từ toàn bộ lịch sử khách hàng, bao gồm cả giao dịch xảy ra sau thời điểm dự đoán.

**Kiểm tra schema, phạm vi giá trị và tính sẵn có của đặc trưng** là quá trình xác định dữ liệu có đúng cấu trúc, đúng miền và thực sự có thể được biết tại thời điểm mô hình cần đưa ra dự đoán hay không.

Trong mô-đun **AI_MACHINE_LEARNING**, kiểm tra này là một phần của chuẩn bị dữ liệu và tái lập thực nghiệm. Nó giúp bảo đảm train, validation, test và inference tuân theo cùng hợp đồng dữ liệu; đồng thời ngăn data leakage do dùng đặc trưng không có sẵn tại thời điểm dự đoán.

Sau bài học, bạn có thể:

- Phân biệt schema validation, domain validation và statistical validation.
- Xây dựng hợp đồng schema cho dữ liệu học máy.
- Kiểm tra kiểu dữ liệu, trường bắt buộc, giá trị thiếu, miền số và danh mục.
- Kiểm tra đơn vị đo, độ chính xác, tính duy nhất và quan hệ giữa các trường.
- Phân biệt event time, ingestion time, available time và prediction time.
- Kiểm tra point-in-time correctness và freshness của đặc trưng.
- Nhận diện leakage do đặc trưng được tạo sau sự kiện hoặc dùng cửa sổ tương lai.
- Đặt kiểm tra trong pipeline train và inference.
- Lưu phiên bản schema, báo cáo vi phạm và xử lý thay đổi có kiểm soát.

## 2. Ba lớp kiểm tra dữ liệu

Không phải mọi kiểm tra dữ liệu đều trả lời cùng một câu hỏi. Có thể chia thành ba lớp bổ sung nhau.

| Lớp kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Schema validation | Dữ liệu có đúng cấu trúc và kiểu đã cam kết không? | Có cột `customer_id`, `age`? `age` là số? |
| Domain validation | Giá trị có hợp lệ theo định nghĩa và quy tắc nghiệp vụ không? | `age` nằm trong miền cho phép? `currency` có thuộc danh mục? |
| Statistical validation | Phân phối dữ liệu có thay đổi bất thường so với mốc tham chiếu không? | Tỷ lệ thiếu tăng mạnh? Phân phối `income` drift? |

Ví dụ, cột `age` có kiểu số và không chứa giá trị null có thể vượt qua schema validation. Nhưng nếu có tuổi `-5` hoặc `900`, dữ liệu vẫn vi phạm domain validation. Nếu toàn bộ giá trị tuổi tăng bất thường sau khi nguồn thay đổi cách tính, cần statistical validation hoặc kiểm tra drift.

### 2.1. Schema hợp lệ không có nghĩa dữ liệu đúng

Schema chỉ mô tả cấu trúc kỳ vọng. Nó không tự chứng minh dữ liệu được thu thập đúng, nhãn đúng hoặc đặc trưng có ý nghĩa. Một cột `income` có thể là `float64` và nằm trong miền không âm nhưng lại chứa giá trị tính theo đơn vị khác.

### 2.2. Phân phối ổn định không có nghĩa không leakage

Một đặc trưng tương lai có thể có phân phối gần giống đặc trưng hiện tại. Kiểm tra drift không thể thay thế việc xác minh thời điểm dữ liệu thực sự khả dụng. Cần kiểm tra lineage và timestamp theo từng bản ghi hoặc theo logic tạo đặc trưng.

## 3. Schema của dữ liệu học máy

Schema là hợp đồng mô tả các trường dữ liệu và quy tắc cấu trúc mà một tập dữ liệu hoặc API phải tuân thủ.

Một schema thực dụng nên ghi:

- Tên trường và ý nghĩa.
- Kiểu dữ liệu và cách mã hóa.
- Trường bắt buộc hay tùy chọn.
- Quy tắc null/missing.
- Miền giá trị hoặc danh mục hợp lệ.
- Đơn vị đo và độ chính xác.
- Khóa định danh và quy tắc duy nhất.
- Quan hệ giữa các trường.
- Thời điểm giá trị có sẵn.
- Phiên bản schema và chính sách tương thích.

### 3.1. Ví dụ schema cho dữ liệu giao dịch

| Trường | Kiểu | Bắt buộc | Miền / quy tắc | Đơn vị / ý nghĩa |
| --- | --- | --- | --- | --- |
| `transaction_id` | string | Có | Không rỗng, duy nhất trong phạm vi nguồn | Định danh giao dịch |
| `customer_id` | string | Có | Không rỗng | Định danh khách hàng |
| `amount_vnd` | numeric | Có | Lớn hơn hoặc bằng 0 | Đồng Việt Nam |
| `currency` | category | Có | `VND`, `USD`, `EUR` | Mã tiền tệ |
| `channel` | category | Có | Danh mục kênh đã công bố | Kênh giao dịch |
| `event_time` | datetime | Có | Timestamp có timezone | Thời điểm giao dịch xảy ra |
| `available_at` | datetime | Có | Không sớm hơn thời điểm nguồn phát hành | Thời điểm hệ thống có thể sử dụng trường |
| `is_fraud` | binary | Chỉ trong dữ liệu gán nhãn | `0` hoặc `1` | Nhãn mục tiêu, không phải feature |

Không phải mọi trường trong bảng đều được đưa vào mô hình. `transaction_id`, `customer_id`, timestamp và nhãn có thể phục vụ join, chia dữ liệu hoặc audit. Cần chỉ rõ trường nào là feature, trường nào là metadata và trường nào là target.

### 3.2. Schema ở cấp cột và cấp bản ghi

Kiểm tra cấp cột gồm dtype, null, miền số và danh mục. Kiểm tra cấp bản ghi gồm quan hệ giữa nhiều cột, ví dụ:

- `event_time <= available_at` nếu nguồn chỉ phát hành sau khi sự kiện xảy ra.
- `amount_vnd >= 0`.
- `start_time <= end_time`.
- `currency == "VND"` khi `amount_vnd` được định nghĩa là giá trị VND.
- Mỗi `transaction_id` chỉ có một bản ghi trong bảng snapshot đã khử trùng.

Một cột riêng lẻ có thể hợp lệ nhưng tổ hợp các cột lại mâu thuẫn. Vì vậy cần kiểm tra cả hai cấp.

## 4. Kiểm tra kiểu dữ liệu và ép kiểu an toàn

Kiểu dữ liệu ảnh hưởng trực tiếp đến cách thuật toán xử lý đặc trưng. Một cột số bị đọc thành chuỗi có thể khiến phép tính thất bại hoặc bị mã hóa như biến phân loại. Một timestamp không có timezone có thể gây nhầm lẫn khi ghép dữ liệu theo thời gian.

### 4.1. Những kiểu thường gặp

| Kiểu logic | Ví dụ | Kiểm tra cần có |
| --- | --- | --- |
| Integer | Số lần giao dịch | Không có phần thập phân ngoài quy tắc cho phép |
| Float / Decimal | Số tiền, tỷ lệ | Miền giá trị, độ chính xác, đơn vị |
| Boolean | Cờ có/không | Quy tắc ánh xạ rõ ràng, không nhầm `"false"` thành `True` |
| Category / string | Kênh, loại sản phẩm | Danh mục, chuẩn hóa khoảng trắng và chữ hoa/thường |
| Datetime | Thời điểm sự kiện | Timezone, định dạng, độ trễ |
| Identifier | Mã khách hàng | Không dùng như số đo liên tục nếu chỉ là mã |
| Text | Nội dung yêu cầu | Encoding, độ dài, ký tự bất thường, chính sách dữ liệu |

### 4.2. Không ép kiểu rồi bỏ qua lỗi

Ép kiểu có thể biến dữ liệu lỗi thành missing hoặc cắt mất thông tin. Ví dụ, `pd.to_numeric(errors="coerce")` biến chuỗi không chuyển được thành `NaN`. Cần đo số lượng và tỷ lệ bị chuyển thành missing trước khi quyết định xử lý.

Không nên âm thầm:

- Xóa ký tự hoặc đơn vị mà không xác nhận quy tắc.
- Chuyển giá trị không hợp lệ thành 0.
- Cắt phần thập phân của biến liên tục.
- Chuyển timestamp có timezone thành naive datetime mà không quy định múi giờ.
- Mã hóa mọi giá trị lạ thành một danh mục phổ biến mà không ghi nhận.

### 4.3. Identifier không phải đại lượng số

Mã khách hàng `1002` lớn hơn `1001` không có nghĩa khách hàng đó có mức độ hoặc thứ tự cao hơn. Nếu ID được dùng như số liên tục, mô hình có thể học quan hệ giả. Cần phân biệt numeric measurement với identifier.

## 5. Phạm vi giá trị và quy tắc nghiệp vụ

Phạm vi giá trị (value range) mô tả những giá trị được phép hoặc hợp lý cho một trường. Có thể gồm giới hạn cứng, giới hạn mềm và danh mục.

### 5.1. Giới hạn cứng và giới hạn mềm

- **Giới hạn cứng:** giá trị không thể hợp lệ theo định nghĩa, ví dụ số lượng âm khi trường biểu diễn số món hàng.
- **Giới hạn mềm:** giá trị hiếm nhưng có thể xảy ra, ví dụ giao dịch có giá trị rất lớn.

Không nên loại bỏ một giá trị chỉ vì nó nằm ngoài percentile thông thường. Giá trị ngoại lệ có thể là sự kiện thật hoặc nhóm quan trọng. Cần xác định giới hạn dựa trên định nghĩa, quy trình nguồn và chuyên môn miền.

### 5.2. Range checks

Với biến số \(x_j\), có thể xác định:

\[
L_j\leq x_j\leq U_j,
\]

trong đó \(L_j\) và \(U_j\) là giới hạn hợp lệ đã được xác nhận. Nếu không có giới hạn cứng, có thể kiểm tra cảnh báo theo percentile, IQR hoặc ngưỡng drift nhưng không tự động xem đó là lỗi.

### 5.3. Category checks

Với biến phân loại, cần định nghĩa danh mục hợp lệ, cách xử lý giá trị mới và phân biệt missing với unknown. Ví dụ, `channel="other"` là một danh mục có chủ đích, còn `channel="MOBLIE"` có thể là lỗi chính tả.

### 5.4. Precision và rounding

Số tiền hoặc tỷ lệ có thể bị làm tròn ở các bước khác nhau. Cần ghi số chữ số thập phân có ý nghĩa và quy tắc rounding. Không nên so sánh số thực bằng phép bằng tuyệt đối nếu có sai số dấu phẩy động; dùng tolerance phù hợp.

## 6. Missing values và tính đầy đủ

Missing có thể biểu thị nhiều tình huống khác nhau:

- Trường chưa được thu thập.
- Trường không áp dụng.
- Nguồn chưa cập nhật.
- Người dùng từ chối cung cấp.
- Lỗi truyền dữ liệu.
- Giá trị bị ẩn theo chính sách.

Nếu tất cả được mã hóa thành một `NaN`, mô hình và quy trình giám sát có thể mất thông tin quan trọng. Khi cần, giữ thêm missing reason hoặc cờ biểu thị nguyên nhân.

### 6.1. Kiểm tra tỷ lệ thiếu

Với cột \(j\):

\[
MissingRate_j=\frac{\#\{i:x_{ij}\text{ missing}\}}{N}.
\]

Không chỉ tính tỷ lệ thiếu toàn tập; nên kiểm tra theo nguồn, thời gian, nhóm và phiên bản schema. Tỷ lệ thiếu tăng đột ngột có thể là dấu hiệu upstream bị lỗi.

### 6.2. Missingness không phải lúc nào cũng ngẫu nhiên

Việc thiếu dữ liệu có thể liên quan đến nhóm hoặc kết quả. Ví dụ, một trường thu nhập có thể thiếu nhiều hơn ở một kênh tiếp nhận. Khi đó imputation đơn giản có thể che giấu khác biệt có ý nghĩa. Cần phân tích nguyên nhân thiếu và đánh giá tác động theo nhóm.

### 6.3. Kiểm tra trước và sau imputation

Imputer phải được fit trên training data trong từng fold. Không tính median hoặc mode trên toàn bộ dữ liệu trước khi chia train/test. Giá trị missing được điền phải được ghi nhận để pipeline inference dùng đúng phép biến đổi đã fit.

## 7. Đơn vị đo và chuẩn hóa ý nghĩa

Một lỗi schema nguy hiểm là cùng tên cột nhưng khác đơn vị. Ví dụ `amount=1000` có thể là 1.000 đồng, 1.000 nghìn đồng hoặc 1.000 USD.

Với mỗi đặc trưng số, nên ghi:

- Đơn vị chuẩn.
- Quy tắc chuyển đổi từ nguồn.
- Tỷ giá và thời điểm quy đổi nếu có tiền tệ.
- Quy tắc timezone cho thời gian.
- Độ chính xác và rounding.
- Phạm vi giá trị sau chuyển đổi.

Không nên chỉ dựa vào tên cột để suy ra đơn vị. Đơn vị cần là một phần của data contract hoặc metadata có phiên bản.

### 7.1. Ví dụ lỗi đơn vị

Train lưu `weight_kg` với giá trị `65.0`, nhưng nguồn inference gửi số cân theo pound `143.3` mà vẫn dùng cùng tên cột. Schema dtype và range có thể vẫn qua kiểm tra nếu miền cho phép rộng, nhưng ý nghĩa đặc trưng đã thay đổi.

Giải pháp:

1. Ghi đơn vị trong tên hoặc metadata.
2. Chuyển đổi tại ranh giới ingestion bằng quy tắc có kiểm thử.
3. Kiểm tra giá trị sau chuyển đổi.
4. Theo dõi phân phối để phát hiện thay đổi bất thường.
5. Từ chối hoặc cách ly payload nếu không xác định được đơn vị.

## 8. Quan hệ giữa các trường

Một schema tốt cần mô tả các bất biến và quan hệ liên cột.

Ví dụ:

- `subtotal + tax - discount = total` trong tolerance cho phép.
- `event_time <= available_at`.
- `quantity >= 0` và `unit_price >= 0`.
- `end_date >= start_date`.
- `numerator <= denominator` nếu hai trường có định nghĩa tương ứng.
- Các tỷ trọng thành phần cộng gần bằng 1.
- `country_code` và `currency` phải thuộc tổ hợp được phép theo quy tắc nghiệp vụ.

Những quan hệ này cần được xác nhận từ định nghĩa nghiệp vụ. Không áp dụng quy tắc suy đoán cho dữ liệu mà các trường có thể được tính theo cách khác.

## 9. Tính duy nhất, khóa và bản ghi trùng

Trùng lặp có thể làm một quan sát xuất hiện nhiều lần trong train và test, dẫn tới đánh giá quá lạc quan. Tuy nhiên, không phải mọi bản ghi giống nhau đều là duplicate; hai giao dịch hợp lệ có thể có cùng số tiền và timestamp gần nhau.

Phân biệt:

- **Duplicate key:** cùng một định danh bản ghi xuất hiện nhiều lần.
- **Exact duplicate:** toàn bộ các trường giống nhau.
- **Near duplicate:** nội dung gần giống hoặc bản ghi lặp do retry.
- **Repeated event:** nhiều sự kiện thực sự xảy ra giống nhau.

Quy tắc khử trùng cần dựa trên khóa và ngữ nghĩa nghiệp vụ, không chỉ `drop_duplicates()` toàn bảng. Nếu nhiều bản ghi của cùng người dùng là hợp lệ, cần giữ cấu trúc nhóm khi chia dữ liệu.

## 10. Tính sẵn có của đặc trưng theo thời gian

Một đặc trưng chỉ hợp lệ nếu giá trị đó thực sự có thể được biết tại thời điểm mô hình cần dự đoán. Đây là điều kiện khác với việc cột tồn tại trong bảng dữ liệu lịch sử.

Gọi:

- \(t_{event}\): thời điểm sự kiện tạo ra giá trị xảy ra.
- \(t_{available}\): thời điểm giá trị được hệ thống ghi nhận và có thể sử dụng.
- \(t_{prediction}\): thời điểm mô hình cần tạo dự đoán.

Một điều kiện cơ bản là:

\[
t_{available}\leq t_{prediction}.
\]

Nếu giá trị được tổng hợp từ nhiều sự kiện, mọi sự kiện đóng góp phải có thời điểm khả dụng không muộn hơn thời điểm dự đoán. Chỉ kiểm tra timestamp của bản ghi tổng hợp có thể chưa đủ nếu lineage không chính xác.

### 10.1. Event time và ingestion time

- **Event time:** khi sự kiện xảy ra trong thế giới thực.
- **Ingestion time:** khi hệ thống nhận được bản ghi.
- **Available time:** khi đặc trưng đã được xử lý và sẵn sàng cho mô hình.
- **Prediction time:** khi quyết định/dự đoán cần được tạo.

Các thời điểm này có thể khác nhau. Ví dụ, giao dịch xảy ra lúc 10:00, được nguồn gửi lúc 10:03 và feature store cập nhật lúc 10:05. Một dự đoán lúc 10:02 không thể dùng đặc trưng đó dù `event_time` đã trước thời điểm dự đoán.

### 10.2. Point-in-time correctness

Point-in-time correctness yêu cầu mỗi giá trị feature trong tập huấn luyện được tái tạo đúng như trạng thái có thể quan sát tại thời điểm dự đoán tương ứng.

Ví dụ, khi tạo feature `customer_txn_count_30d` cho một giao dịch tại thời điểm \(t\), chỉ đếm các giao dịch đã khả dụng trước hoặc tại \(t\), trong cửa sổ thời gian được định nghĩa. Không được dùng các giao dịch đến sau \(t\), kể cả khi chúng có `event_time` nằm trong cửa sổ nhưng được ingestion muộn.

### 10.3. Cửa sổ feature và target window

Với dự đoán churn trong 30 ngày tới tại thời điểm \(t\):

- Feature window có thể là 90 ngày trước hoặc đến \(t\).
- Target window là khoảng \((t,t+30d]\).
- Nhãn được xác định từ sự kiện xảy ra trong target window.

Không dùng sự kiện trong target window để tạo feature. Cần có khoảng cách thời gian hoặc embargo phù hợp nếu dữ liệu có độ trễ nhãn, cửa sổ chồng lấp hoặc đối tượng lặp lại.

## 11. Freshness và tuổi của đặc trưng

Ngay cả khi đặc trưng đã tồn tại trước prediction time, nó có thể quá cũ để sử dụng.

Độ tuổi dữ liệu tại thời điểm dự đoán:

\[
Age=t_{prediction}-t_{available}.
\]

Freshness policy có thể yêu cầu:

\[
0\leq Age\leq TTL,
\]

trong đó TTL (time to live) là thời gian tối đa mà giá trị được xem là đủ mới cho mục đích cụ thể.

TTL không phải hằng số phổ quát. Một số đặc trưng hồ sơ có thể hợp lệ trong nhiều tháng; trạng thái tồn kho hoặc số dư tài khoản có thể cần cập nhật gần thời gian thực. TTL phải được xác định theo tốc độ thay đổi của thuộc tính và chi phí dùng giá trị cũ.

Nếu giá trị quá cũ, hệ thống cần có chính sách: cập nhật lại, đánh dấu stale, dùng giá trị dự phòng, chuyển người xử lý hoặc từ chối dự đoán. Không nên âm thầm dùng dữ liệu cũ như thể dữ liệu mới.

## 12. Data leakage do đặc trưng không sẵn có

Data leakage xảy ra khi thông tin không hợp lệ lọt vào quá trình huấn luyện hoặc đánh giá, khiến metric cao hơn khả năng triển khai thực tế.

### 12.1. Target leakage

Một feature chứa trực tiếp hoặc gián tiếp thông tin của nhãn. Ví dụ, dùng `refund_issued` để dự đoán một giao dịch có bị hoàn tiền hay không, trong khi hoàn tiền chỉ xảy ra sau quyết định.

### 12.2. Temporal leakage

Một feature được tạo từ dữ liệu sau prediction time. Ví dụ, dùng tổng số khiếu nại cuối tháng để dự đoán rủi ro ở đầu tháng.

### 12.3. Aggregation leakage

Một feature tổng hợp được tính trên toàn bộ lịch sử mà không cắt tại thời điểm dự đoán. Ví dụ, `customer_avg_spend` được tính bằng cả giao dịch trong tương lai của khách hàng.

### 12.4. Preprocessing leakage

Thống kê chuẩn hóa, imputation, chọn đặc trưng hoặc mã hóa được fit trên toàn bộ dữ liệu trước khi chia fold. Thông tin từ validation/test đã ảnh hưởng pipeline.

### 12.5. Entity leakage

Các bản ghi của cùng một người dùng, thiết bị hoặc tổ chức xuất hiện trong cả train và test dù mục tiêu là khái quát hóa sang entity mới. Đây không nhất thiết là leakage theo thời gian, nhưng làm thiết kế đánh giá không khớp với mục tiêu.

## 13. Kiểm tra schema và miền giá trị bằng Python

Ví dụ dưới đây dùng pandas để kiểm tra một DataFrame giao dịch. Hàm trả về danh sách lỗi theo cột và quy tắc, thay vì âm thầm sửa dữ liệu. Miền giá trị là ví dụ minh họa và phải được thay bằng hợp đồng thực tế.

~~~python
import pandas as pd
from pandas.api.types import is_numeric_dtype


REQUIRED_COLUMNS = {
    "transaction_id",
    "customer_id",
    "amount_vnd",
    "currency",
    "event_time",
    "available_at",
}

ALLOWED_CURRENCIES = {"VND", "USD", "EUR"}


def validate_transactions(df):
    df = df.copy()
    issues = []
    missing_columns = REQUIRED_COLUMNS.difference(df.columns)
    if missing_columns:
        return [{
            "rule": "required_columns",
            "column": None,
            "count": len(missing_columns),
            "details": sorted(missing_columns),
        }]

    # Null checks
    for column in ["transaction_id", "customer_id", "amount_vnd", "currency"]:
        count = int(df[column].isna().sum())
        if count:
            issues.append({
                "rule": "not_null",
                "column": column,
                "count": count,
            })

    # Type checks
    if not is_numeric_dtype(df["amount_vnd"]):
        issues.append({
            "rule": "numeric_dtype",
            "column": "amount_vnd",
            "count": len(df),
        })

    for column in ["event_time", "available_at"]:
        if not isinstance(df[column].dtype, pd.DatetimeTZDtype):
            issues.append({
                "rule": "timezone_aware_datetime_required",
                "column": column,
                "count": len(df),
            })
        else:
            # Chuẩn hóa timestamp có timezone về UTC trước khi so sánh.
            df[column] = df[column].dt.tz_convert("UTC")

    # Range and category checks only run when the dtype is usable.
    if is_numeric_dtype(df["amount_vnd"]):
        invalid = df["amount_vnd"].notna() & (df["amount_vnd"] < 0)
        if invalid.any():
            issues.append({
                "rule": "non_negative",
                "column": "amount_vnd",
                "count": int(invalid.sum()),
            })

    invalid_currency = df["currency"].notna() & ~df["currency"].isin(ALLOWED_CURRENCIES)
    if invalid_currency.any():
        issues.append({
            "rule": "allowed_category",
            "column": "currency",
            "count": int(invalid_currency.sum()),
            "examples": df.loc[invalid_currency, "currency"].astype(str).head(5).tolist(),
        })

    duplicate_id = df["transaction_id"].notna() & df["transaction_id"].duplicated(keep=False)
    if duplicate_id.any():
        issues.append({
            "rule": "unique_key",
            "column": "transaction_id",
            "count": int(duplicate_id.sum()),
        })

    # Cross-field time rule. Skip comparison if types are invalid.
    if (
        isinstance(df["event_time"].dtype, pd.DatetimeTZDtype)
        and isinstance(df["available_at"].dtype, pd.DatetimeTZDtype)
    ):
        comparable = df["event_time"].notna() & df["available_at"].notna()
        invalid_time = comparable & (df["available_at"] < df["event_time"])
        if invalid_time.any():
            issues.append({
                "rule": "available_after_event",
                "column": "available_at",
                "count": int(invalid_time.sum()),
            })

    return issues


issues = validate_transactions(transactions)
if issues:
    for issue in issues:
        print(issue)
else:
    print("Schema và các quy tắc đã khai báo đều đạt.")
~~~

### 13.1. Lưu ý khi dùng kiểm tra kiểu datetime

`is_datetime64_any_dtype` kiểm tra kiểu datetime của pandas, nhưng chưa bảo đảm hai cột có timezone tương thích hoặc cùng quy ước UTC. Trong hệ thống thực, nên chuẩn hóa timestamp về timezone xác định, thường là UTC, tại ranh giới ingestion và kiểm tra rõ timezone trước khi so sánh.

Nếu dữ liệu có nhiều nguồn, không nên tự gán UTC cho timestamp naive nếu chưa biết múi giờ gốc. Hãy xác định timezone theo hợp đồng nguồn.

## 14. Kiểm tra tính sẵn có theo prediction time

Ví dụ sau kiểm tra mỗi giá trị feature đã khả dụng tại thời điểm dự đoán và chưa quá TTL. Đây là kiểm tra cho feature có một timestamp availability tương ứng. Với feature tổng hợp từ nhiều bản ghi, cần kiểm tra lineage của các bản ghi nguồn hoặc tạo feature bằng truy vấn point-in-time correct.

~~~python
import pandas as pd


def validate_feature_availability(
    df,
    prediction_time_col,
    available_time_col,
    ttl=None,
):
    required = {prediction_time_col, available_time_col}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Thiếu cột timestamp: {sorted(missing)}")

    prediction_time = pd.to_datetime(df[prediction_time_col], errors="coerce")
    available_time = pd.to_datetime(df[available_time_col], errors="coerce")

    # Không tự gán UTC cho timestamp naive vì không biết timezone nguồn.
    if not isinstance(prediction_time.dtype, pd.DatetimeTZDtype):
        raise ValueError(f"{prediction_time_col} phải có timezone rõ ràng")
    if not isinstance(available_time.dtype, pd.DatetimeTZDtype):
        raise ValueError(f"{available_time_col} phải có timezone rõ ràng")

    prediction_time = prediction_time.dt.tz_convert("UTC")
    available_time = available_time.dt.tz_convert("UTC")

    invalid_timestamp = prediction_time.isna() | available_time.isna()
    future_feature = available_time > prediction_time
    stale_feature = pd.Series(False, index=df.index)

    if ttl is not None:
        age = prediction_time - available_time
        stale_feature = age > pd.Timedelta(ttl)

    return pd.DataFrame({
        "invalid_timestamp": invalid_timestamp,
        "future_feature": future_feature,
        "stale_feature": stale_feature,
    }, index=df.index)


availability = validate_feature_availability(
    examples,
    prediction_time_col="prediction_time",
    available_time_col="feature_available_at",
    ttl="7D",
)

print("Timestamp không hợp lệ:", int(availability["invalid_timestamp"].sum()))
print("Feature đến sau prediction time:", int(availability["future_feature"].sum()))
print("Feature quá TTL:", int(availability["stale_feature"].sum()))
~~~

### 14.1. Không được bỏ qua timestamp lỗi

Trong ví dụ, timestamp lỗi được đánh dấu riêng. Không nên thay timestamp lỗi bằng thời điểm hiện tại vì hành động đó có thể khiến feature tương lai hoặc thiếu dữ liệu trông như hợp lệ. Cần cách ly bản ghi hoặc áp dụng chính sách fallback đã được phê duyệt.

## 15. Tạo feature point-in-time correct

Giả sử có bảng giao dịch với `customer_id`, `event_time`, `available_at` và `amount`. Ta muốn tạo tổng số tiền giao dịch trong 30 ngày trước mỗi `prediction_time`.

Điều kiện lấy mẫu phải thỏa cả hai:

\[
prediction\_time-30d < event\_time \leq prediction\_time
\]

và:

\[
available\_at\leq prediction\_time.
\]

Điều kiện thứ hai quan trọng khi dữ liệu được gửi trễ. Một giao dịch xảy ra trước thời điểm dự đoán nhưng chỉ đến hệ thống sau thời điểm đó không thể được dùng trong dự đoán lịch sử.

~~~python
import pandas as pd


def customer_amount_30d_asof(predictions, transactions):
    """Tạo feature lịch sử chỉ từ giao dịch đã khả dụng tại prediction_time.

    predictions: customer_id, prediction_time
    transactions: customer_id, event_time, available_at, amount
    """
    pred = predictions.copy()
    tx = transactions.copy()

    for frame, columns in [
        (pred, ["prediction_time"]),
        (tx, ["event_time", "available_at"]),
    ]:
        for column in columns:
            parsed = pd.to_datetime(frame[column], errors="raise")
            if not isinstance(parsed.dtype, pd.DatetimeTZDtype):
                raise ValueError(f"{column} phải có timezone rõ ràng")
            frame[column] = parsed.dt.tz_convert("UTC")

    result = []
    for row in pred.itertuples(index=False):
        prediction_time = row.prediction_time
        customer_tx = tx[
            (tx["customer_id"] == row.customer_id)
            & (tx["event_time"] > prediction_time - pd.Timedelta(days=30))
            & (tx["event_time"] <= prediction_time)
            & (tx["available_at"] <= prediction_time)
        ]
        result.append(float(customer_tx["amount"].sum()))

    pred["customer_amount_30d"] = result
    return pred
~~~

Đây là cách minh họa dễ đọc, chưa tối ưu cho dữ liệu lớn. Với production, nên dùng truy vấn temporal join hoặc feature store hỗ trợ point-in-time retrieval. Cần bảo đảm truy vấn dùng cùng quy tắc thời gian khi tạo train features và khi phục vụ online.

### 15.1. Tránh sai lệch do ranh giới cửa sổ

Phải định nghĩa rõ cửa sổ đóng hay mở ở mỗi đầu. Ví dụ `(t-30d, t]` khác `[t-30d, t]` ở bản ghi đúng ranh giới. Cũng cần quy định timezone, daylight saving nếu áp dụng và cách xử lý sự kiện có cùng timestamp.

## 16. Đặt kiểm tra trong pipeline huấn luyện

Kiểm tra schema nên chạy trước khi fit mô hình. Các bước học tham số từ dữ liệu như imputation, scaling, encoding, feature selection và resampling phải nằm trong pipeline để được fit riêng trên training fold.

Ví dụ với scikit-learn:

~~~python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression


numeric_features = ["age", "amount_vnd", "customer_txn_count_30d"]
categorical_features = ["channel", "currency"]

numeric_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
    ("scaler", StandardScaler()),
])

categorical_pipeline = Pipeline([
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("onehot", OneHotEncoder(handle_unknown="ignore")),
])

preprocessor = ColumnTransformer([
    ("numeric", numeric_pipeline, numeric_features),
    ("categorical", categorical_pipeline, categorical_features),
])

model = Pipeline([
    ("preprocess", preprocessor),
    ("classifier", LogisticRegression(max_iter=2000)),
])

# X_train/y_train đã được kiểm tra schema và tách khỏi validation/test.
model.fit(X_train, y_train)
~~~

`handle_unknown="ignore"` giúp OneHotEncoder không lỗi khi gặp category mới, nhưng không thay thế việc giám sát category mới. Nếu category mới có ý nghĩa nghiệp vụ hoặc biểu thị nguồn dữ liệu sai, cần cảnh báo hoặc từ chối theo data contract.

### 16.1. Resampling phải nằm trong training fold

Nếu dùng SMOTE hoặc sampler của imbalanced-learn, hãy đặt sampler trong `imblearn.pipeline.Pipeline`. Không resample trước khi chia train/validation/test. Việc này vừa tránh leakage vừa bảo đảm validation và test giữ phân phối cần đánh giá.

## 17. Kiểm tra schema ở thời điểm inference

Schema ở inference cần tương thích với schema dùng khi huấn luyện. Có thể cho phép một số thay đổi tương thích, nhưng cần chính sách rõ ràng.

### 17.1. Kiểm tra đầu vào trước khi gọi model

- Có đủ trường bắt buộc không?
- Có trường thừa hoặc trường chưa được hỗ trợ không?
- Kiểu và đơn vị có đúng không?
- Danh mục mới có được phép không?
- Timestamp có hợp lệ và feature có đủ mới không?
- Giá trị có vượt miền cứng không?
- Có quan hệ liên cột bị vi phạm không?

Không nên tự động bỏ mọi trường thừa nếu trường đó có thể biểu thị một thay đổi upstream quan trọng. Có thể cho phép trường bổ sung nhưng phải ghi log và theo dõi.

### 17.2. Fail fast hay graceful degradation?

| Loại vi phạm | Hành động thường phù hợp |
| --- | --- |
| Thiếu feature bắt buộc | Từ chối request hoặc chuyển fallback an toàn |
| Sai kiểu không thể chuyển đổi | Từ chối/cách ly và ghi lỗi nguồn |
| Giá trị vượt giới hạn cứng | Từ chối hoặc yêu cầu xác minh |
| Category mới nhưng được phép mở rộng | Áp dụng xử lý unknown và cảnh báo |
| Feature quá cũ | Refresh, dùng fallback đã phê duyệt hoặc abstain |
| Feature đến sau prediction time | Loại bỏ và điều tra leakage/temporal join |
| Trường tùy chọn thiếu | Dùng imputer đã fit và theo dõi tỷ lệ thiếu |

Chính sách phụ thuộc mức rủi ro. Không nên thay giá trị lỗi bằng 0 hoặc giá trị trung bình một cách âm thầm.

## 18. Quản lý phiên bản schema và thay đổi tương thích

Schema thay đổi theo thời gian. Một data contract nên có version và chính sách tương thích để train, batch scoring và online inference không dùng các định nghĩa khác nhau.

### 18.1. Thay đổi tương thích và không tương thích

| Thay đổi | Tác động thường gặp | Cách xử lý |
| --- | --- | --- |
| Thêm trường optional | Có thể tương thích với consumer cũ | Kiểm tra consumer bỏ qua trường chưa biết |
| Thêm trường required | Consumer cũ có thể không gửi | Version mới hoặc rollout có giai đoạn |
| Xóa trường | Pipeline cũ có thể lỗi | Deprecation và migration |
| Đổi kiểu dữ liệu | Có thể làm hỏng parse/model input | Version mới và chuyển đổi có kiểm soát |
| Đổi đơn vị | Cùng kiểu nhưng đổi ý nghĩa | Thường là thay đổi không tương thích; đổi tên/metadata version |
| Đổi định nghĩa feature | Làm train-serving skew | Tăng feature version và đánh giá lại mô hình |
| Mở rộng category | Có thể hợp lệ nhưng thay đổi phân phối | Quy định unknown handling và monitoring |

### 18.2. Schema version không thay thế model version

Model version định danh artifact và quy trình huấn luyện; schema version định danh hợp đồng dữ liệu. Một mô hình có thể cần hỗ trợ một hoặc nhiều schema version, nhưng mapping phải được kiểm thử và ghi rõ.

Nếu định nghĩa feature thay đổi, không nên chỉ cập nhật schema mà giữ nguyên tên feature như thể ngữ nghĩa không đổi. Cần version hóa feature hoặc pipeline để tránh trộn dữ liệu có ý nghĩa khác nhau.

## 19. Theo dõi chất lượng dữ liệu và feature drift

Sau khi triển khai, kiểm tra dữ liệu không dừng lại. Các nguồn upstream có thể thay đổi schema, đơn vị, tần suất cập nhật hoặc phân phối.

Các chỉ báo cần theo dõi:

- Tỷ lệ request vi phạm schema.
- Tỷ lệ missing theo feature và nhóm.
- Tỷ lệ category mới hoặc unknown.
- Min/max, quantile và phân phối của feature.
- Tỷ lệ feature stale hoặc không có sẵn.
- Độ trễ từ event time đến available time.
- Tỷ lệ lỗi join và bản ghi trùng.
- Drift giữa train reference và dữ liệu inference.
- Tỷ lệ prediction bị abstain/fallback.

### 19.1. Data quality alert

Alert nên phân biệt lỗi chặn xử lý và cảnh báo cần điều tra:

- **Critical:** thiếu trường bắt buộc, sai đơn vị, feature tương lai hoặc khóa bị hỏng.
- **Warning:** tỷ lệ missing tăng, category mới tăng hoặc phân phối dịch chuyển.
- **Informational:** có schema version mới tương thích đã được phê duyệt.

Ngưỡng cảnh báo cần dựa trên baseline và rủi ro. Không nên đặt cùng một ngưỡng missing cho mọi feature vì vai trò và khả năng thay thế khác nhau.

## 20. Báo cáo kiểm tra và xử lý vi phạm

Một báo cáo validation nên có:

- Schema version và thời điểm kiểm tra.
- Nguồn dữ liệu, batch ID hoặc request ID có thể truy xuất.
- Số hàng và số cột được kiểm tra.
- Quy tắc đã chạy và kết quả pass/fail.
- Số lượng, tỷ lệ và ví dụ đã ẩn danh của vi phạm.
- Mức độ nghiêm trọng và hành động xử lý.
- Người/nhóm chịu trách nhiệm và trạng thái khắc phục.
- Phiên bản code hoặc cấu hình validation.

Không đưa dữ liệu cá nhân vào log lỗi nếu không cần thiết. Dùng ID đã giả danh hoặc mẫu tổng hợp, và áp dụng quyền truy cập phù hợp.

## 21. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra dtype | Bỏ sót sai đơn vị và miền giá trị | Bổ sung domain, unit và cross-field checks |
| Ép kiểu lỗi thành NaN mà không báo cáo | Che giấu lỗi nguồn và tăng missingness | Đếm, lưu ví dụ và đặt ngưỡng xử lý |
| Coi mọi giá trị ngoại lệ là sai | Loại bỏ sự kiện thật hoặc nhóm hiếm | Phân biệt giới hạn cứng và cảnh báo mềm |
| Dùng ID như biến số liên tục | Mô hình học quan hệ số học giả | Đánh dấu identifier và loại/mã hóa đúng mục đích |
| Không ghi đơn vị | Cùng cột nhưng khác ý nghĩa giữa train và inference | Đưa unit vào data contract và kiểm tra chuyển đổi |
| Chỉ dùng event time để kiểm tra sẵn có | Dùng dữ liệu đến trễ sau prediction time | Kiểm tra available time và lineage |
| Tính aggregate trên toàn bộ lịch sử | Temporal leakage và metric quá lạc quan | Tạo feature point-in-time correct |
| Fit imputer/scaler trước khi chia fold | Leakage từ validation/test | Đặt bước học trong pipeline |
| Resample toàn bộ dữ liệu trước split | Rò rỉ mẫu và đánh giá sai prevalence | Resample trong training fold |
| Dùng `drop_duplicates()` tùy tiện | Xóa sự kiện hợp lệ hoặc giữ leakage theo entity | Định nghĩa khóa và ngữ nghĩa duplicate |
| Không version hóa feature | Train-serving skew khó truy vết | Gắn schema/feature version và changelog |
| Chỉ kiểm tra offline | Lỗi upstream xuất hiện sau triển khai không được phát hiện | Thêm runtime validation và monitoring |
| Thay timestamp lỗi bằng hiện tại | Che giấu dữ liệu thiếu hoặc đến muộn | Cách ly, fallback hoặc abstain theo chính sách |

## 22. Bài tập tự luyện

### Bài 1 — Phát hiện lỗi schema và miền giá trị

Một pipeline nhận dữ liệu khách hàng với các trường `age`, `income_vnd`, `channel` và `created_at`. Schema quy định `age` là số nguyên trong miền nghiệp vụ đã phê duyệt, `income_vnd` là số không âm theo đơn vị VND, `channel` thuộc danh mục đã công bố và `created_at` là timestamp UTC.

Một batch có các vấn đề:

- `age` chứa chuỗi `"34 years"` ở 2% số hàng.
- `income_vnd` có giá trị âm ở 3 hàng.
- `channel` xuất hiện giá trị mới `"MOBLIE"`.
- `created_at` có timestamp không timezone ở một số hàng.

1. Phân loại từng vấn đề theo schema hay domain validation.
2. Vấn đề nào có thể xử lý bằng chuyển đổi có kiểm soát?
3. Vì sao không nên thay `income_vnd` âm bằng 0 mà không điều tra?
4. Cần ghi những thông tin nào vào báo cáo vi phạm?

### Bài 2 — Đơn vị và ý nghĩa feature

Train dùng `weight_kg` với giá trị khoảng 50–100. Inference nhận cùng tên cột nhưng nguồn mới gửi pound. Dtype vẫn là số và không có null.

1. Vì sao schema dtype chưa phát hiện lỗi?
2. Nêu hai biện pháp ở data contract hoặc ingestion để ngăn lỗi.
3. Nếu đã triển khai, cần đánh giá lại những phần nào?

### Bài 3 — Tính sẵn có theo thời gian

Một dự đoán được tạo lúc 10:02. Một giao dịch có `event_time=10:00`, `ingestion_time=10:03` và `feature_available_at=10:05`.

1. Giao dịch có xảy ra trước prediction time không?
2. Feature có khả dụng tại 10:02 không?
3. Có được dùng giao dịch này khi tạo feature lịch sử cho dự đoán lúc 10:02 không? Giải thích.
4. Timestamp nào cần dùng để kiểm tra point-in-time correctness?

### Bài 4 — Cửa sổ feature và target

Một mô hình dự đoán khách hàng rời bỏ trong 30 ngày tới tại thời điểm \(t\). Nhóm tạo `support_ticket_count_30d` từ 30 ngày trước đến 30 ngày sau \(t\).

1. Feature này có vấn đề gì?
2. Viết lại cửa sổ feature hợp lệ.
3. Target window nên được định nghĩa như thế nào?
4. Nếu nhãn được xác nhận trễ 7 ngày, cần xem xét gì khi tạo tập train và validation?

### Bài 5 — Chính sách xử lý vi phạm

Một request inference có feature bắt buộc `account_age_days` bị thiếu; một request khác có `channel` mới chưa nằm trong danh mục; request thứ ba có feature tổng hợp đã quá TTL.

1. Vì sao không nên áp dụng cùng một cách xử lý cho cả ba trường hợp?
2. Đề xuất hành động cho từng request.
3. Những trường hợp nào cần cảnh báo upstream?
4. Cần ghi lại những gì để điều tra sau này?

### Đáp án tự đối chiếu

**Bài 1:** Chuỗi `"34 years"` vi phạm kiểu schema; cần xác định định dạng nguồn rồi chuyển đổi có kiểm soát, đếm lỗi chuyển đổi và không âm thầm coerce. `income_vnd` âm vi phạm domain. `MOBLIE` là category ngoài danh mục; có thể là typo hoặc category mới, cần xác minh. Timestamp không timezone vi phạm hợp đồng thời gian; phải xác định timezone nguồn trước khi chuẩn hóa UTC. Không thay số tiền âm bằng 0 vì có thể che giấu lỗi tính toán hoặc hoàn tiền. Báo cáo cần schema version, nguồn/batch, số hàng vi phạm, quy tắc, tỷ lệ, ví dụ đã ẩn danh và hành động xử lý.

**Bài 2:** Dtype chỉ xác nhận số học, không xác nhận đơn vị. Ghi unit trong tên/metadata và chuẩn hóa tại ingestion; kiểm tra miền sau chuyển đổi và version hóa feature nếu ngữ nghĩa đổi. Sau khi sửa cần đánh giá lại pipeline, phân phối feature, calibration/metric và tương thích train-serving; nếu mô hình đã học theo đơn vị cũ, cần chuyển đổi tương thích hoặc huấn luyện/đánh giá lại.

**Bài 3:** Giao dịch xảy ra lúc 10:00, trước prediction time 10:02, nhưng chỉ ingestion lúc 10:03 và feature available lúc 10:05. Vì vậy nó chưa khả dụng tại 10:02 và không được dùng cho dự đoán đó. Cần kiểm tra `available_at` hoặc thời điểm feature thực sự sẵn sàng, không chỉ `event_time`.

**Bài 4:** Feature window đang dùng dữ liệu sau thời điểm dự đoán nên bị temporal leakage. Có thể dùng `(t-30d, t]` hoặc một quy tắc ranh giới được định nghĩa rõ, đồng thời chỉ lấy sự kiện đã available tại `t`. Target window là `(t, t+30d]`. Nếu nhãn trễ 7 ngày, cần bảo đảm nhãn đã trưởng thành trước khi đưa vào tập huấn luyện/đánh giá, dùng cutoff hoặc embargo để tránh nhãn chưa hoàn tất và leakage giữa các cửa sổ.

**Bài 5:** Feature bắt buộc thiếu có thể làm mô hình không hoạt động đúng nên cần từ chối hoặc fallback an toàn; category mới có thể là thay đổi hợp lệ hoặc lỗi nguồn nên cần chính sách unknown và cảnh báo; feature quá TTL cần refresh hoặc abstain theo yêu cầu freshness. Cả ba cần được ghi nhận với request/batch ID, schema version, feature name, timestamp, rule, hành động và phiên bản validator, đồng thời tránh log dữ liệu nhạy cảm.

## 23. Bảng ghi nhớ

| Khái niệm | Ý chính |
| --- | --- |
| Schema validation | Kiểm tra cấu trúc, kiểu, trường và quy tắc dữ liệu |
| Domain validation | Kiểm tra miền giá trị và quy tắc nghiệp vụ |
| Statistical validation | Kiểm tra phân phối và thay đổi bất thường |
| Data contract | Hợp đồng về tên, kiểu, đơn vị, miền, thời điểm và version của dữ liệu |
| Feature availability | Thời điểm feature thực sự có thể được dùng |
| Event time | Thời điểm sự kiện xảy ra |
| Ingestion time | Thời điểm hệ thống nhận dữ liệu |
| Available time | Thời điểm feature sẵn sàng cho mô hình |
| Prediction time | Thời điểm cần tạo dự đoán |
| Point-in-time correctness | Feature phản ánh đúng thông tin có thể biết tại prediction time |
| Freshness / TTL | Giới hạn tuổi dữ liệu được phép sử dụng |
| Temporal leakage | Dùng thông tin xảy ra hoặc khả dụng sau thời điểm dự đoán |
| Train-serving skew | Khác biệt về định nghĩa hoặc xử lý feature giữa train và inference |
| Schema versioning | Quản lý thay đổi hợp đồng dữ liệu theo phiên bản |

**Kết luận:** Kiểm tra schema, phạm vi giá trị và tính sẵn có của đặc trưng bảo vệ toàn bộ quy trình học máy khỏi lỗi cấu trúc, sai ngữ nghĩa và data leakage. Cần xác định hợp đồng dữ liệu có kiểu, đơn vị, miền, quan hệ và phiên bản rõ ràng; kiểm tra riêng dữ liệu thiếu, giá trị ngoại lệ và thay đổi phân phối; đồng thời xác minh mỗi feature đã thực sự khả dụng tại prediction time và còn đủ mới. Các bước tiền xử lý phải được fit trong training fold, feature lịch sử phải được tạo point-in-time correct, và inference cần có chính sách xử lý vi phạm cùng giám sát. Chỉ khi train và serving dùng cùng định nghĩa feature, kết quả thực nghiệm mới có cơ sở để tái lập và áp dụng.
