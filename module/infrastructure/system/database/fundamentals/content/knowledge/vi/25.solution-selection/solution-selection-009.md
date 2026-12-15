# Thử nghiệm bằng dữ liệu cùng tình huống sử dụng thực tế trước khi quyết định

Một nhóm dự án cần chọn hệ quản trị cơ sở dữ liệu cho nền tảng bán hàng mới. Một phương án có thể truy vấn danh sách sản phẩm rất nhanh; phương án khác xử lý giao dịch đặt hàng và cập nhật tồn kho thuận tiện hơn. Một giải pháp có chi phí bản quyền thấp nhưng cần nhiều máy chủ và công sức vận hành. Nếu chỉ xem bảng tính năng, chạy một câu SELECT đơn giản hoặc nghe một bài benchmark quảng cáo, nhóm có thể chọn nhầm công nghệ và phải trả giá khi hệ thống đã vận hành.

**Thử nghiệm bằng dữ liệu và tình huống sử dụng thực tế** là cách kiểm chứng một giải pháp trong điều kiện gần với công việc thật trước khi cam kết triển khai. Thử nghiệm cần trả lời: giải pháp có lưu và truy xuất đúng dữ liệu không, có đáp ứng tải hiện tại và dự báo không, có xử lý được lỗi và khôi phục không, có bảo đảm an toàn dữ liệu không, và tổng chi phí sở hữu có phù hợp không?

Một thử nghiệm có giá trị không nhất thiết phải xây dựng toàn bộ sản phẩm. Nó cần một tập dữ liệu đại diện, một nhóm workload phản ánh nghiệp vụ, tiêu chí đo lường được xác định trước và cách so sánh công bằng. Kết quả phải đủ rõ để người ra quyết định hiểu cả lợi ích, giới hạn và rủi ro của từng lựa chọn.

Bài thuộc chương **Lựa chọn giải pháp** của module **DATABASE_FUNDAMENTALS**. Nội dung tập trung vào lựa chọn hệ quản trị và kiến trúc dữ liệu, với ví dụ PostgreSQL và một hệ lưu trữ tài liệu để minh họa. Không có một công nghệ luôn thắng trong mọi tình huống; quyết định phụ thuộc vào dữ liệu, workload, yêu cầu nhất quán, kỹ năng đội ngũ và môi trường vận hành.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao cần thử nghiệm bằng dữ liệu và workload đại diện trước khi chọn giải pháp database.
2. Chuyển yêu cầu nghiệp vụ thành các giả thuyết và tiêu chí kiểm chứng.
3. Tạo hoặc chọn dữ liệu thử nghiệm phản ánh quy mô, phân bố và đặc điểm dữ liệu thật.
4. Xây dựng workload bao gồm truy vấn đọc, ghi, giao dịch, báo cáo và tác vụ nền.
5. Thiết kế PoC (Proof of Concept) và benchmark công bằng, có thể lặp lại.
6. Đo tính đúng đắn, latency, throughput, tài nguyên, độ ổn định và chi phí.
7. Kiểm tra các tình huống đồng thời, lỗi, backup, restore và mở rộng.
8. Phân tích kết quả, nhận biết sai lệch và tránh kết luận từ một chỉ số đơn lẻ.
9. Dùng scorecard và điều kiện bắt buộc để đưa ra quyết định có căn cứ.
10. Ghi lại giả định, rủi ro, giới hạn và kế hoạch xác minh sau khi triển khai.

## 2. Vì sao không nên quyết định chỉ từ tính năng hoặc benchmark có sẵn?

Bảng tính năng cho biết một sản phẩm hỗ trợ SQL, JSON, replication, index hay transaction. Nhưng nó không trả lời chính xác giải pháp có phù hợp với cách tổ chức sử dụng dữ liệu hay không.

Một benchmark công bố có thể dùng:

- Dataset nhỏ hơn nhiều so với dữ liệu dự kiến.
- Truy vấn đơn giản, không có JOIN hoặc cập nhật đồng thời.
- Phần cứng, cấu hình và phiên bản khác môi trường của tổ chức.
- Cache đã nóng hoặc dữ liệu nằm hoàn toàn trong RAM.
- Chỉ số throughput cao nhưng không đo p95/p99 latency.
- Mô hình dữ liệu đã được tối ưu cho một sản phẩm cụ thể.
- Cấu hình mặc định chưa được tinh chỉnh công bằng cho các phương án.

Do đó, benchmark bên ngoài hữu ích để tạo giả thuyết hoặc tìm hiểu giới hạn kỹ thuật, nhưng không thay thế thử nghiệm trên workload của chính hệ thống.

### 2.1. Ví dụ về kết luận sai

Giả sử nhóm chỉ thử truy vấn lấy một sản phẩm theo ID. Hệ lưu trữ tài liệu trả kết quả nhanh hơn hệ quan hệ. Nhóm kết luận hệ tài liệu tốt hơn và chọn nó cho nền tảng bán hàng.

Khi đưa vào nghiệp vụ thực tế, hệ thống cần:

- Tạo đơn hàng gồm nhiều sản phẩm.
- Kiểm tra và giữ tồn kho.
- Ghi đơn, chi tiết đơn và thanh toán.
- Ngăn hai khách hàng cùng mua vượt số lượng tồn.
- Truy vấn doanh thu theo ngày và nhóm sản phẩm.
- Đối soát đơn hàng với thanh toán.

Truy vấn lấy một document theo ID không đại diện cho các giao dịch trên. Kết luận ban đầu đã bỏ qua tính đúng đắn, transaction và báo cáo.

### 2.2. Thử nghiệm cần trả lời câu hỏi quyết định

Trước khi tạo môi trường thử nghiệm, hãy viết rõ câu hỏi:

- Giải pháp có đáp ứng yêu cầu chức năng bắt buộc không?
- Có thể duy trì tính toàn vẹn khi nhiều người ghi cùng lúc không?
- p95 latency có đạt SLA ở tải dự kiến không?
- Khi dữ liệu tăng gấp ba, chi phí và hiệu năng thay đổi thế nào?
- Backup/restore có đáp ứng RPO và RTO không?
- Đội ngũ có thể giám sát, nâng cấp, xử lý lỗi và khôi phục không?
- Tổng chi phí trong 3 năm có nằm trong ngân sách không?

Nếu không thể nói kết quả nào sẽ làm thay đổi quyết định, tiêu chí thử nghiệm có thể chưa đủ cụ thể.

## 3. Chuyển yêu cầu nghiệp vụ thành giả thuyết kiểm chứng

Một yêu cầu như “database phải nhanh” không thể dùng làm tiêu chí nghiệm thu. Cần chuyển nó thành hành vi và ngưỡng đo được.

### 3.1. Xác định tình huống sử dụng

Liệt kê những luồng nghiệp vụ quan trọng, ví dụ:

| Tình huống | Dữ liệu được dùng | Hành động chính | Điều cần chứng minh |
|---|---|---|---|
| Xem danh sách sản phẩm | Product, category, inventory | Lọc, sắp xếp, phân trang | Đúng kết quả và latency đạt yêu cầu |
| Xem hồ sơ khách hàng | Customer, address, preferences | Đọc nhiều nhóm dữ liệu | Truy vấn quan hệ hoặc document có hiệu quả |
| Đặt hàng | Order, order_item, inventory | Kiểm tra tồn và ghi đơn | Không mất đơn, không bán vượt tồn |
| Cập nhật trạng thái | Order, payment, shipment | Nhiều bước ghi | Transaction và xử lý lỗi nhất quán |
| Báo cáo doanh thu | Order, item, payment | JOIN, GROUP BY, tổng hợp | Thời gian báo cáo và độ chính xác |
| Nhập dữ liệu hàng loạt | Product, customer, inventory | Bulk load/upsert | Tốc độ, khả năng retry và đối soát |
| Khôi phục sau lỗi | Backup, log, replica | Restore/failover | Đạt RPO/RTO đã cam kết |

Không nhất thiết thử mọi chức năng. Ưu tiên luồng có tần suất cao, tác động kinh doanh lớn, dữ liệu nhạy cảm hoặc rủi ro kỹ thuật cao.

### 3.2. Viết giả thuyết có thể bác bỏ

Ví dụ:

- H1: Phương án A có p95 của thao tác xem đơn dưới 150 ms ở 300 request/giây.
- H2: Hai giao dịch đồng thời không thể làm tồn kho âm.
- H3: Batch nhập 1 triệu sản phẩm hoàn tất trong 20 phút và không tạo mã sản phẩm trùng.
- H4: Có thể khôi phục dữ liệu trong vòng 30 phút và mất không quá 5 phút dữ liệu đã xác nhận.
- H5: Chi phí hạ tầng và vận hành hàng tháng nằm trong ngân sách đã duyệt.

Mỗi giả thuyết phải có cách đo, dữ liệu cần thiết, điều kiện chạy và ngưỡng đạt/không đạt. Con số ví dụ phải được thay bằng yêu cầu thực của dự án.

### 3.3. Phân biệt điều kiện bắt buộc và tiêu chí có thể đánh đổi

Có những yêu cầu không nên bù bằng điểm hiệu năng cao:

- Tính đúng đắn của giao dịch.
- Bảo mật và phân quyền.
- Tuân thủ quy định hoặc hợp đồng.
- Khả năng khôi phục dữ liệu.
- Tương thích với hệ thống hiện hữu.
- Ngưỡng RPO/RTO bắt buộc.

Đây là các **hard gates**. Nếu một giải pháp không đạt điều kiện bắt buộc, điểm hiệu năng hoặc giá thấp không làm nó trở thành lựa chọn hợp lệ.

Các tiêu chí như độ trễ, throughput, chi phí, độ dễ vận hành và tốc độ phát triển có thể được so sánh bằng trọng số sau khi các hard gates đã đạt.

## 4. Chuẩn bị dữ liệu thử nghiệm đại diện

Chất lượng dữ liệu thử nghiệm quyết định mức độ tin cậy của kết quả. Một bảng có vài trăm dòng ngẫu nhiên không thể đại diện cho hệ thống có hàng chục triệu bản ghi và phân bố dữ liệu lệch.

### 4.1. Dùng dữ liệu thật đã được bảo vệ hoặc dữ liệu tổng hợp

Có thể chọn:

- **Dữ liệu thật đã ẩn danh:** giữ được một phần phân bố và mối tương quan, nhưng phải loại bỏ hoặc biến đổi thông tin định danh theo quy trình được phê duyệt.
- **Dữ liệu tổng hợp:** tạo dữ liệu mới theo schema và quy tắc phân bố đã biết.
- **Dữ liệu lai:** dùng thống kê từ production để tạo dữ liệu tổng hợp gần với thực tế.

Không sao chép dữ liệu cá nhân, thông tin thanh toán, mật khẩu, token hoặc bí mật production vào môi trường PoC không được bảo vệ. Masking cần xét cả dữ liệu trong JSON, log, file đính kèm và các trường có thể tái định danh.

### 4.2. Giữ đặc điểm phân bố

Dữ liệu thử nghiệm nên mô phỏng:

- Số lượng bản ghi và tốc độ tăng.
- Tỷ lệ bản ghi mới, cập nhật và xóa.
- Tỷ lệ NULL và trường tùy chọn.
- Độ dài văn bản và kích thước document.
- Số quan hệ một-nhiều và độ sâu quan hệ.
- Phân bố khóa và mức độ trùng lặp.
- Skew: một số khách hàng hoặc sản phẩm có lượng truy cập vượt trội.
- Hot key: nhiều request cùng đọc hoặc ghi một số khóa.
- Dữ liệu lịch sử và dữ liệu gần đây.
- Các trường hợp biên như chuỗi dài, số lớn, timestamp cùng thời điểm và dữ liệu thiếu.

Dữ liệu phân bố đều thường làm benchmark đẹp hơn thực tế. Ví dụ, một sản phẩm bán chạy có thể nhận 30% lượt cập nhật tồn kho; đây là tình huống cạnh tranh khóa mà dữ liệu ngẫu nhiên đều không thể hiện.

### 4.3. Thử ở nhiều quy mô

Nên có ít nhất ba mức:

| Mức | Mục đích | Ví dụ quy mô |
|---|---|---|
| Nhỏ | Kiểm tra chức năng, mapping và luồng dữ liệu | 100 nghìn bản ghi |
| Dự kiến | Đánh giá tải vận hành gần thời điểm triển khai | 10 triệu bản ghi |
| Tăng trưởng | Đánh giá khả năng đáp ứng dự báo | 30 triệu bản ghi |

Các con số chỉ để minh họa. Hãy chọn quy mô dựa trên số liệu hiện tại và dự báo 12–36 tháng. Với một số hệ thống, dung lượng byte và phân bố quan trọng hơn số hàng.

### 4.4. Tạo cùng một tập dữ liệu logic

Khi so sánh hai giải pháp, phải bảo đảm chúng đại diện cho cùng thông tin nghiệp vụ:

- Cùng tập khách hàng, đơn hàng, sản phẩm và thanh toán.
- Cùng khóa nghiệp vụ và quan hệ tham chiếu.
- Cùng số lượng bản ghi hợp lệ.
- Cùng giá trị và quy tắc nghiệp vụ.
- Cùng tập dữ liệu lịch sử và phân bố truy cập.

Cấu trúc lưu trữ có thể khác nhau theo mô hình quan hệ hoặc document, nhưng ý nghĩa dữ liệu và kết quả nghiệp vụ phải tương đương. Không bắt buộc dùng một schema vật lý giống hệt nếu điều đó làm một phương án bị thiết kế sai cách.

### 4.5. Ghi lại nguồn gốc và phiên bản dataset

Mỗi dataset nên có:

- Mã phiên bản hoặc batch ID.
- Cách tạo dữ liệu và seed ngẫu nhiên.
- Số hàng, kích thước file và checksum.
- Phiên bản schema.
- Ngày tạo và phạm vi thời gian dữ liệu.
- Các bước masking/transform.
- Quy tắc phân bố và các giả định.

Nhờ vậy, nhóm có thể chạy lại benchmark sau khi đổi cấu hình hoặc nâng phiên bản.

## 5. Xây dựng workload gần với tình huống thực tế

Workload là tập thao tác mà ứng dụng thực hiện trong một khoảng thời gian. Một benchmark chỉ chạy SELECT theo primary key thường không đủ cho ứng dụng có giao dịch và báo cáo.

### 5.1. Xác định tỷ lệ đọc/ghi

Ví dụ workload minh họa:

| Loại thao tác | Tỷ lệ request | Ví dụ |
|---|---:|---|
| Đọc danh sách/chi tiết | 55% | Xem sản phẩm, xem đơn |
| Tìm kiếm/lọc | 20% | Lọc theo trạng thái và ngày |
| Ghi giao dịch | 15% | Tạo đơn, cập nhật tồn kho |
| Báo cáo/tổng hợp | 5% | Doanh thu theo ngày |
| Tác vụ nền | 5% | Import, đồng bộ, đối soát |

Không dùng tỷ lệ này như mặc định cho mọi dự án. Hãy lấy từ access log, application metrics, API analytics hoặc phỏng vấn người dùng nghiệp vụ. Nếu chưa có dữ liệu production, ghi rõ giả định và thử nhiều kịch bản.

### 5.2. Tạo kịch bản giao dịch nhiều bước

Ví dụ đặt hàng:

1. Đọc sản phẩm và giá.
2. Kiểm tra tồn kho.
3. Tạo đơn hàng.
4. Tạo các dòng chi tiết.
5. Giữ hoặc trừ tồn kho.
6. Ghi trạng thái thanh toán ban đầu.
7. Commit và trả mã đơn.

Kịch bản phải kiểm tra điều gì xảy ra khi một bước thất bại. Nếu ghi đơn thành công nhưng trừ tồn kho thất bại, hệ thống có để lại trạng thái không hợp lệ không? Nếu client timeout sau commit rồi retry, có tạo đơn trùng không?

### 5.3. Kiểm thử cạnh tranh

Không chỉ chạy một user. Mô phỏng:

- Nhiều người cùng xem một sản phẩm.
- Nhiều đơn cùng mua sản phẩm sắp hết.
- Hai worker cùng cập nhật một khách hàng.
- Đọc báo cáo trong lúc giao dịch đang ghi.
- Import chạy đồng thời với API.
- Một truy vấn dài tranh chấp tài nguyên với request ngắn.

Đo cả kết quả nghiệp vụ và thời gian chờ. Một hệ thống có throughput cao nhưng tạo tồn kho âm hoặc đơn trùng là không đạt.

### 5.4. Tác vụ nền và vận hành

Workload thực tế còn có:

- Bulk import/export.
- Backup.
- Replication.
- Vacuum/maintenance hoặc compaction tùy hệ thống.
- Báo cáo chạy định kỳ.
- Migration schema.
- Đồng bộ dữ liệu với dịch vụ khác.

Chạy riêng từng tác vụ có thể cho kết quả tốt, nhưng hệ thống production thường phải xử lý nhiều tác vụ đồng thời. Cần thử ít nhất một số tổ hợp có khả năng xảy ra.

## 6. Thiết kế PoC và benchmark công bằng

PoC chứng minh một phương án có thể thực hiện một nhóm yêu cầu. Benchmark đo cách phương án hoạt động dưới workload đã xác định. Hai hoạt động có liên quan nhưng không đồng nhất.

### 6.1. PoC nên nhỏ nhưng đủ đại diện

Một PoC tốt nên kiểm chứng các rủi ro quyết định lớn nhất:

- Mô hình dữ liệu có biểu diễn được nghiệp vụ không?
- Transaction có giữ được invariant không?
- Truy vấn quan trọng có thể tối ưu không?
- Ứng dụng kết nối và xử lý lỗi được không?
- Backup/restore và phân quyền có triển khai được không?

Không cần xây dựng mọi màn hình hoặc mọi báo cáo nếu chúng không ảnh hưởng đến quyết định.

### 6.2. So sánh công bằng

Để so sánh các giải pháp:

- Dùng cùng phần cứng hoặc cấu hình tài nguyên tương đương.
- Ghi rõ phiên bản database, driver, OS và cấu hình.
- Dùng cùng dataset logic và cùng workload.
- Cho mỗi phương án cơ hội thiết kế schema, index và cấu hình phù hợp.
- Dành thời gian tuning tương đương và ghi lại các thay đổi.
- Dùng cùng cách đo từ client, tránh đo một phía ở server và phía kia ở ứng dụng.
- Chạy nhiều lần và báo cả biến động.
- Không trộn kết quả cold cache của một giải pháp với warm cache của giải pháp khác.

Công bằng không có nghĩa ép mọi hệ thống dùng cùng schema vật lý hoặc cấu hình mặc định. Công bằng là cho mỗi giải pháp được triển khai theo thực hành phù hợp, nhưng cùng đáp ứng một mục tiêu nghiệp vụ và ngân sách tài nguyên tương đương.

### 6.3. Phân biệt kiểm thử chức năng và benchmark tải

- Kiểm thử chức năng trả lời: kết quả có đúng không?
- Kiểm thử hiệu năng trả lời: hệ thống xử lý nhanh và nhiều đến mức nào?
- Kiểm thử độ bền trả lời: hệ thống có giữ được hành vi khi chạy lâu không?
- Kiểm thử lỗi trả lời: hệ thống phản ứng ra sao khi thành phần gặp sự cố?

Không chạy benchmark trước khi xác nhận các truy vấn và transaction tạo kết quả đúng. Tốc độ của một phép tính sai không có giá trị.

### 6.4. Giai đoạn chạy thử

Một lượt benchmark có thể gồm:

1. Khởi tạo môi trường và nạp dataset.
2. Xác minh số hàng và tính đúng dữ liệu.
3. Chạy warm-up để driver, cache và connection pool ổn định.
4. Ramp-up tải theo từng mức concurrency.
5. Giữ tải ổn định đủ lâu để quan sát.
6. Ghi metric phía client, database và hệ điều hành.
7. Kiểm tra lỗi và đối soát dữ liệu sau lượt chạy.
8. Reset hoặc phục hồi trạng thái theo quy trình trước lượt tiếp theo.

Không chỉ đo trong vài giây đầu. Một hệ thống có thể chạy nhanh lúc cache nóng nhưng chậm dần khi cache miss, WAL tăng, compaction diễn ra hoặc pool bão hòa.

### 6.5. Kiểm soát biến gây nhiễu

Ghi và cố định các yếu tố:

- CPU, RAM, loại disk, IOPS và network.
- Phiên bản OS, database và driver.
- Cấu hình memory, connection, timeout và replication.
- Số client, concurrency và think time.
- Dataset, index và thống kê.
- Cache state và thời gian warm-up.
- Các tiến trình khác đang chạy.
- Vị trí benchmark client so với database.

Nếu thay đổi một yếu tố, ghi rõ để người đọc hiểu vì sao kết quả khác.

## 7. Đo lường những gì?

Không nên chỉ nhìn vào thời gian trung bình hoặc số giao dịch mỗi giây. Một giải pháp tốt phải đáp ứng nhiều chiều.

### 7.1. Latency

Latency là thời gian từ lúc client gửi thao tác đến khi nhận kết quả theo ranh giới đo đã định.

Nên ghi:

- p50: một nửa request hoàn thành không quá thời gian này.
- p95: 95% request hoàn thành không quá thời gian này.
- p99: 99% request hoàn thành không quá thời gian này.
- Max hoặc tail latency để tìm các trường hợp rất chậm.
- Thời gian kết nối, thời gian chờ pool và thời gian thực thi nếu có thể tách.

Average có thể che giấu một nhóm request rất chậm. Với ứng dụng người dùng, p95/p99 thường quan trọng hơn chỉ nhìn average.

### 7.2. Throughput

Throughput là số thao tác hoàn thành trong một đơn vị thời gian, ví dụ request/giây hoặc transaction/giây.

Cần phân biệt:

- Request nhận vào.
- Request thành công.
- Transaction commit thành công.
- Request lỗi hoặc timeout.

Không tính request thất bại là throughput hữu ích. Khi tăng tải, throughput có thể tăng đến một ngưỡng rồi bão hòa; lúc đó latency và lỗi thường tăng nhanh.

### 7.3. Tỷ lệ lỗi và tính đúng đắn

Đo:

- Tỷ lệ timeout.
- Tỷ lệ lỗi kết nối.
- Deadlock và serialization failure.
- Duplicate hoặc constraint violation ngoài dự kiến.
- Giao dịch bị rollback.
- Sai lệch tổng số hàng hoặc tổng tiền.
- Vi phạm invariant như tồn kho âm.

Một giải pháp có tốc độ cao nhưng tỷ lệ lỗi hoặc sai dữ liệu không chấp nhận được phải bị loại.

### 7.4. Tài nguyên

Theo dõi ở cả database và hệ điều hành:

| Tài nguyên | Chỉ số |
|---|---|
| CPU | Mức sử dụng, thời gian chờ và saturation |
| RAM | RSS, cache, memory pressure, swap |
| Disk | IOPS, throughput, latency, free space |
| Network | Byte/s, packet, latency, retransmit |
| Database | Connections, buffer/cache, WAL, temp, lock wait |
| Ứng dụng | Pool wait, queue length, thread, heap và garbage collection |

Cần đo trong suốt lượt chạy, không chỉ chụp một ảnh tại thời điểm cuối.

### 7.5. Khả năng mở rộng

Thử ở nhiều mức tải và quy mô dữ liệu:

- Tăng concurrency 1x, 2x, 4x.
- Tăng dataset từ quy mô dự kiến lên mức tăng trưởng.
- Tăng số client hoặc worker.
- Tăng tốc độ ghi.
- Thêm replica hoặc node nếu kiến trúc hỗ trợ.

Quan sát khi nào latency tăng mạnh, throughput bão hòa, tài nguyên chạm trần hoặc chi phí tăng không tuyến tính.

### 7.6. Chi phí và công sức vận hành

Ghi nhận:

- Chi phí máy chủ, license, storage, network và backup.
- Chi phí môi trường dự phòng và DR.
- Chi phí dịch vụ quản lý nếu dùng managed database.
- Công sức cài đặt, giám sát, nâng cấp và xử lý sự cố.
- Kỹ năng cần có và chi phí đào tạo.
- Chi phí migration, tích hợp và vận hành song song.
- Chi phí mở rộng khi dữ liệu hoặc tải tăng.

Giá VM thấp không đồng nghĩa tổng chi phí thấp nếu cần nhiều node, nhiều bản sao, công cụ phụ trợ và đội ngũ chuyên trách.

## 8. Kiểm chứng tính đúng đắn và tính nhất quán

Hiệu năng phải được đánh giá sau khi xác nhận các phương án tạo ra cùng kết quả nghiệp vụ.

### 8.1. Định nghĩa invariant

Invariant là điều kiện phải luôn đúng. Ví dụ:

- Mỗi order có một mã duy nhất.
- Tổng tiền đơn bằng tổng các dòng hàng cộng/trừ theo quy tắc nghiệp vụ.
- Không bán vượt số tồn khả dụng.
- Một payment reference không được ghi nhận hai lần.
- Mọi order_item phải tham chiếu order tồn tại.
- Một giao dịch chuyển tiền phải trừ một tài khoản và cộng tài khoản kia theo cùng đơn vị nghiệp vụ.

Các điều kiện này nên được kiểm tra tự động sau mỗi kịch bản.

### 8.2. Kiểm thử giao dịch đồng thời

Ví dụ hai khách hàng cùng mua sản phẩm chỉ còn một đơn vị. Cả hai request cùng đọc tồn kho là 1 rồi cùng tạo đơn. Nếu thiết kế không có cơ chế đồng thời đúng, hệ thống có thể bán hai đơn vị dù chỉ còn một.

Với PostgreSQL, có thể minh họa cập nhật có điều kiện:

```sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 100
  AND quantity >= 1
RETURNING quantity;

-- Chỉ tạo order nếu UPDATE trả về đúng một hàng.

COMMIT;
```

Nếu UPDATE không trả hàng, không được tạo đơn. Trong ứng dụng thật, thao tác tạo đơn và thay đổi tồn phải nằm trong cùng transaction hoặc được điều phối bằng cơ chế nhất quán phù hợp.

Khi so sánh giải pháp khác, triển khai theo cách đúng của nền tảng đó rồi kiểm tra cùng invariant. Không yêu cầu các hệ thống dùng cùng cú pháp hoặc cùng mô hình lưu trữ.

### 8.3. Kiểm tra retry và lỗi giữa chừng

Mô phỏng:

- Client mất kết nối trước khi nhận response.
- Server lỗi sau khi ghi một phần.
- Transaction bị deadlock.
- Retry cùng request ID.
- Worker chạy lại batch đã hoàn thành.
- Replica bị trễ hoặc tạm mất kết nối.

Kiểm tra xem ứng dụng có tạo dữ liệu trùng, mất cập nhật hoặc báo thành công sai hay không. Idempotency key và unique constraint có thể giúp xử lý retry, nhưng cần kiểm chứng trong luồng thực tế.

### 8.4. Đối soát giữa các phương án

Sau khi chạy cùng một workload, so sánh:

- Số đơn tạo thành công.
- Tổng giá trị đơn.
- Số sản phẩm và số lượng tồn.
- Số payment được ghi nhận.
- Số lỗi và rollback.
- Các invariant và ràng buộc.
- Bản ghi thiếu, trùng hoặc sai tham chiếu.

Không chỉ so sánh row count. Hai hệ thống có cùng số hàng nhưng giá trị khác nhau vẫn là kết quả sai.

## 9. Ví dụ thực hành: thử nghiệm hai phương án cho hệ thống bán hàng

Giả sử nhóm cần chọn giữa:

- **Phương án A:** hệ quản trị quan hệ, lưu order, order_item, customer và inventory thành các bảng có khóa và ràng buộc.
- **Phương án B:** hệ lưu trữ document, lưu một số dữ liệu đơn hàng trong document và thiết kế cập nhật tồn kho theo khả năng transaction của nền tảng.

Đây là ví dụ mô hình hóa, không phải kết luận rằng một loại database luôn tốt hơn loại còn lại.

### 9.1. Tập dữ liệu

Dùng cùng dữ liệu logic:

| Thực thể | Số lượng minh họa |
|---|---:|
| Khách hàng | 500.000 |
| Sản phẩm | 100.000 |
| Đơn hàng | 5.000.000 |
| Dòng đơn hàng | 20.000.000 |
| Giao dịch thanh toán | 5.000.000 |
| Bản ghi tồn kho | 100.000 |

Tạo dữ liệu có:

- Một số khách hàng mua nhiều hơn mức trung bình.
- Một số sản phẩm có lượng truy cập và cập nhật rất cao.
- Đơn hàng có từ 1 đến 30 dòng.
- Trạng thái đơn phân bố theo vòng đời thực.
- Lịch sử nhiều tháng và dữ liệu mới tập trung trong vài ngày gần nhất.
- Tỷ lệ hủy, hoàn tiền và thanh toán thất bại.

### 9.2. Các kịch bản

| Kịch bản | Thao tác | Kiểm tra chính |
|---|---|---|
| S1 - Product browsing | Lọc category, giá, trạng thái và phân trang | p95, số hàng, đúng filter |
| S2 - Order detail | Đọc order, items và payment | Latency và số round trip |
| S3 - Place order | Ghi order, items và cập nhật inventory | Transaction và invariant |
| S4 - Hot inventory | Nhiều request cùng mua một SKU | Không bán vượt tồn |
| S5 - Sales report | Tổng hợp doanh thu theo ngày/category | Đúng tổng và thời gian |
| S6 - Bulk import | Nhập danh mục sản phẩm mới | Thời gian, lỗi và retry |
| S7 - Recovery | Khôi phục từ backup hoặc failover | RPO/RTO và đối soát |

### 9.3. Chạy tải

Một kịch bản tải có thể:

1. Warm-up 5 phút.
2. Tăng từ 50 lên 100, 200 rồi 300 concurrent users.
3. Giữ mỗi mức tải 10 phút.
4. Chạy hỗn hợp S1–S6 theo tỷ lệ đã quan sát hoặc giả định được ghi lại.
5. Chạy riêng S4 để kiểm tra hot key.
6. Chạy S7 trong môi trường thử nghiệm riêng.
7. Lặp lại ít nhất ba lượt sau khi reset trạng thái.

Các thời lượng và số user chỉ minh họa. Tải thực tế phải dựa vào số request/giây, concurrency, think time và mô hình burst của ứng dụng.

### 9.4. Ghi nhận kết quả

Bảng kết quả nên có:

| Chỉ số | Phương án A | Phương án B | Ngưỡng yêu cầu |
|---|---:|---:|---:|
| Product browse p95 | Đo thực tế | Đo thực tế | Theo SLA |
| Order detail p95 | Đo thực tế | Đo thực tế | Theo SLA |
| Place order p95 | Đo thực tế | Đo thực tế | Theo SLA |
| Successful transactions/s | Đo thực tế | Đo thực tế | Theo tải dự kiến |
| Error rate | Đo thực tế | Đo thực tế | Dưới ngưỡng |
| Inventory invariant failures | Đo thực tế | Đo thực tế | 0 |
| Peak memory | Đo thực tế | Đo thực tế | Trong ngân sách |
| Storage after load | Đo thực tế | Đo thực tế | Trong ngân sách |
| Restore time | Đo thực tế | Đo thực tế | Đạt RTO |
| Monthly total cost | Ước tính có căn cứ | Ước tính có căn cứ | Trong ngân sách |

Không điền số giả định vào cột kết quả rồi xem đó là bằng chứng. Mỗi số phải gắn với log hoặc báo cáo đo được, cấu hình và lần chạy.

### 9.5. Đọc kết quả

Giả sử phương án B có p95 đọc sản phẩm tốt hơn, nhưng thao tác đặt hàng cần nhiều bước phối hợp và có tỷ lệ lỗi cao hơn khi nhiều người cùng mua SKU nóng. Phương án A có p95 đọc cao hơn một chút nhưng giữ invariant dễ chứng minh và báo cáo tổng hợp thuận tiện hơn.

Nhóm phải quay lại yêu cầu nghiệp vụ: đặt hàng và tồn kho có phải luồng cốt lõi không? Mức chênh lệch đọc có ảnh hưởng SLA không? Có thể cải thiện bằng index, cache hoặc read replica không? Phương án nào cần nhiều công sức vận hành hơn?

Kết luận phải dựa trên trọng số và hard gates đã thống nhất trước, không dựa trên việc chọn chỉ số đẹp nhất sau khi đã thấy kết quả.

## 10. Scorecard và ma trận quyết định

### 10.1. Xác định trọng số

Ví dụ trọng số:

| Tiêu chí | Trọng số minh họa |
|---|---:|
| Tính đúng đắn và transaction | 25% |
| Hiệu năng workload chính | 20% |
| Khả năng mở rộng | 15% |
| Khả năng vận hành và khôi phục | 15% |
| Bảo mật và quản trị | 10% |
| Tổng chi phí sở hữu | 10% |
| Tích hợp và kỹ năng đội ngũ | 5% |
| **Tổng** | **100%** |

Trọng số phải do chủ sở hữu nghiệp vụ, kiến trúc, vận hành và bảo mật thống nhất. Một hệ thống tài chính có thể đặt tính đúng đắn và audit cao hơn; hệ thống phân tích có thể đặt throughput đọc và chi phí lưu trữ cao hơn.

### 10.2. Chấm điểm có bằng chứng

Có thể dùng thang 1–5:

- 1: Không đáp ứng hoặc rủi ro rất cao.
- 2: Đáp ứng một phần, cần nhiều workaround.
- 3: Đạt yêu cầu cơ bản.
- 4: Đáp ứng tốt, có dự phòng.
- 5: Vượt yêu cầu và đã được kiểm chứng.

Điểm phải kèm nguồn bằng chứng, không chỉ là cảm nhận.

Ví dụ scorecard minh họa:

| Tiêu chí | Trọng số | A (1–5) | B (1–5) |
|---|---:|---:|---:|
| Đúng đắn/giao dịch | 25% | 5 | 3 |
| Hiệu năng workload | 20% | 4 | 5 |
| Mở rộng | 15% | 4 | 4 |
| Vận hành/khôi phục | 15% | 4 | 3 |
| Bảo mật/quản trị | 10% | 4 | 4 |
| TCO | 10% | 3 | 4 |
| Tích hợp/kỹ năng | 5% | 4 | 3 |

Điểm có trọng số = tổng của `trọng số × điểm` cho từng tiêu chí. Nếu dùng trọng số phần trăm, có thể chia tổng cho 100 để đưa về thang 1–5.

Điểm số chỉ hỗ trợ thảo luận. Một giải pháp vi phạm hard gate vẫn không được chọn dù tổng điểm cao.

### 10.3. Ghi rõ độ tin cậy của bằng chứng

Với mỗi điểm, đánh dấu:

- Đã đo trực tiếp trên workload đại diện.
- Đã thử trong PoC nhưng chưa đủ tải.
- Ước tính từ tài liệu hoặc báo giá.
- Chưa kiểm chứng.

Một tiêu chí quan trọng nhưng chưa kiểm chứng nên tạo thành rủi ro hoặc việc cần làm trước khi quyết định cuối.

## 11. Kiểm thử khả năng vận hành, phục hồi và bảo mật

Một database không chỉ phục vụ truy vấn trong điều kiện bình thường. Nó phải có thể được vận hành trong nhiều năm.

### 11.1. Backup và restore

Thử khôi phục thật, không chỉ kiểm tra job backup báo thành công:

- Backup có đầy đủ schema và dữ liệu không?
- Restore sang môi trường sạch có thành công không?
- Thời gian restore có đạt RTO không?
- Mức mất dữ liệu có đạt RPO không?
- Sau restore, constraint, index, sequence và quyền có đúng không?
- Ứng dụng có kết nối và thực hiện giao dịch được không?

Một bản backup chưa từng restore thử không phải bằng chứng đủ mạnh về khả năng khôi phục.

### 11.2. Failover và replication

Nếu kiến trúc dùng replica hoặc cluster, thử:

- Replica lag khi ghi tăng.
- Mất kết nối giữa primary và replica.
- Failover có tự động hay cần thao tác.
- Ứng dụng có reconnect đúng không.
- Có nguy cơ ghi vào node cũ hoặc split brain không.
- Sau failover, dữ liệu đã commit có còn không.
- Thời gian phục hồi và công sức vận hành.

Không thử phá hoại trên production. Dùng môi trường kiểm thử có giới hạn và kịch bản được phê duyệt.

### 11.3. Bảo mật và phân quyền

Tạo các role đại diện cho ứng dụng, báo cáo và quản trị. Kiểm tra:

- Người dùng chỉ đọc được dữ liệu thuộc phạm vi được phép.
- Tài khoản ứng dụng không có quyền quản trị.
- Secret không xuất hiện trong log hoặc file export.
- Kết nối mã hóa theo chính sách.
- Audit log ghi nhận hành động quan trọng.
- Backup và file export được bảo vệ.
- Quy trình cấp/thu hồi quyền có thể thực hiện.

### 11.4. Nâng cấp và migration

Thử một thay đổi schema đại diện:

- Thêm cột hoặc index.
- Thay đổi kiểu hoặc cấu trúc document.
- Chuyển đổi dữ liệu cũ.
- Tương thích ứng dụng phiên bản cũ và mới.
- Rollback hoặc forward-fix khi migration thất bại.
- Thời gian lock và ảnh hưởng request.

Một giải pháp có hiệu năng tốt nhưng migration gây downtime dài có thể không phù hợp với yêu cầu sẵn sàng.

## 12. Tối ưu hợp lý trước khi kết luận

Benchmark đầu tiên thường cho thấy cơ hội cải thiện. Không nên loại ngay một phương án chỉ vì cấu hình PoC ban đầu chưa tốt; cũng không nên tuning vô hạn để cứu một giải pháp không phù hợp.

### 12.1. Quy trình tuning

1. Chọn một truy vấn hoặc workload có vấn đề.
2. Đo baseline và lưu cấu hình.
3. Kiểm tra query plan, index, cardinality và thống kê.
4. Thay đổi một nhóm yếu tố có giả thuyết rõ.
5. Chạy lại cùng workload và dataset.
6. Đo hiệu năng, tài nguyên và tính đúng đắn.
7. Ghi lại lợi ích, chi phí và tác dụng phụ.

Ví dụ PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 501
ORDER BY created_at DESC, order_id DESC
LIMIT 25;
```

Có thể xem liệu index hỗ trợ filter và sort có giúp giảm số hàng đọc và thời gian hay không. Không tạo index chỉ vì thấy một truy vấn chậm; index làm tăng chi phí ghi, dung lượng và bảo trì.

### 12.2. Cùng một ngân sách tuning

Khi so sánh các phương án, ghi lại:

- Thời gian kỹ sư dành cho mỗi hệ thống.
- Số vòng tuning.
- Cấu hình và schema thay đổi.
- Mức độ chuyên môn cần thiết.
- Hiệu năng đạt được sau tuning.
- Tác động tới write latency, storage và backup.

Một hệ thống cần nhiều ngày chuyên gia để đạt SLA trong khi hệ khác đạt ngay với cấu hình đơn giản có thể tạo khác biệt lớn về chi phí vận hành.

### 12.3. Tránh tuning quá mức

Nếu phải tạo nhiều workaround, nhiều bản sao dữ liệu hoặc logic ứng dụng phức tạp chỉ để đạt một use case phổ biến, hãy tính chi phí đó vào đánh giá. Đừng tối ưu một truy vấn hiếm đến mức làm giảm hiệu năng hoặc độ an toàn của workload chính.

## 13. Những sai lầm thường gặp khi thử nghiệm

| Sai lầm | Vì sao gây sai lệch | Cách khắc phục |
|---|---|---|
| Dataset quá nhỏ | Không thể hiện index, cache và storage thực tế | Dùng nhiều mức quy mô và dự báo tăng trưởng |
| Dữ liệu phân bố đều | Bỏ qua hot key và skew | Giữ phân bố gần production |
| Chỉ thử một SELECT | Bỏ qua giao dịch, ghi và báo cáo | Dùng workload hỗn hợp |
| Không kiểm tra kết quả | Tốc độ có thể đến từ việc làm sai nghiệp vụ | Kiểm tra invariant và đối soát |
| Chỉ đo average | Che giấu tail latency | Ghi p50/p95/p99 |
| Chỉ chạy một lượt | Kết quả có thể do nhiễu | Warm-up và lặp lại nhiều lượt |
| Phần cứng không tương đương | So sánh tài nguyên khác nhau | Chuẩn hóa hoặc quy đổi ngân sách |
| Một phương án được tuning nhiều hơn | Kết quả phản ánh công sức không cân bằng | Ghi thời gian tuning và quy trình |
| Bỏ qua backup/restore | Không thấy rủi ro vận hành | Thử phục hồi thực tế |
| Chỉ tính phí license | Bỏ qua compute, storage, DR và nhân lực | Tính TCO theo thời gian |
| Không thử lỗi | Không biết hệ thống phản ứng khi sự cố | Fault scenario trong môi trường an toàn |
| Thay tiêu chí sau khi thấy kết quả | Dễ thiên lệch để chọn phương án ưa thích | Chốt tiêu chí và trọng số trước |
| Không lưu cấu hình và dataset | Không thể tái lập kết quả | Version hóa kịch bản và dữ liệu |
| Chọn theo điểm tổng duy nhất | Có thể che giấu hard gate thất bại | Tách điều kiện bắt buộc khỏi điểm trọng số |

## 14. Kế hoạch thử nghiệm mẫu

Một kế hoạch PoC ngắn có thể chia theo giai đoạn:

| Giai đoạn | Hoạt động | Kết quả cần có |
|---|---|---|
| 1. Chuẩn bị | Chốt yêu cầu, hard gates, dataset và workload | Test plan được duyệt |
| 2. Dựng môi trường | Cài hai phương án, ghi cấu hình và version | Môi trường có thể tái lập |
| 3. Kiểm tra chức năng | Schema, CRUD, transaction, constraint | Kết quả nghiệp vụ đúng |
| 4. Kiểm thử tải | Ramp-up, steady-state, concurrency | Latency, throughput, error rate |
| 5. Kiểm thử vận hành | Backup/restore, failover, migration | RPO/RTO và runbook |
| 6. TCO và rủi ro | Hạ tầng, license, nhân lực, tích hợp | Ước tính chi phí và rủi ro |
| 7. Đánh giá | Scorecard, bằng chứng, khoảng trống | Khuyến nghị có điều kiện |

### 14.1. Tiêu chí dừng

Dừng hoặc loại một phương án khi:

- Vi phạm điều kiện bảo mật hoặc tuân thủ bắt buộc.
- Không thể bảo đảm invariant nghiệp vụ.
- Không đạt SLA sau ngân sách tuning hợp lý.
- Không có cách khôi phục đạt RPO/RTO.
- Có giới hạn kỹ thuật không thể khắc phục trong thời gian dự án.
- TCO vượt ngân sách và không có phương án giảm hợp lý.

Nếu thiếu dữ liệu hoặc môi trường thử nghiệm chưa đại diện, kết quả nên được đánh dấu **chưa đủ bằng chứng**, không tự động xem là đạt hoặc không đạt.

### 14.2. Hồ sơ quyết định

Bản ghi quyết định nên có:

- Bối cảnh và phạm vi.
- Các phương án đã xem xét.
- Hard gates và trọng số.
- Dataset, workload, cấu hình và phiên bản.
- Kết quả đo kèm log/báo cáo.
- Điểm số và độ tin cậy của bằng chứng.
- Rủi ro, giới hạn và giả định còn mở.
- Quyết định, người phê duyệt và thời điểm xem xét lại.
- Kế hoạch xác minh sau pilot hoặc production rollout.

## 15. Checklist trước khi quyết định

- [ ] Đã chuyển yêu cầu nghiệp vụ thành giả thuyết có ngưỡng đo.
- [ ] Đã xác định hard gates về tính đúng đắn, bảo mật và phục hồi.
- [ ] Dataset đại diện về quy mô, phân bố, skew và kích thước bản ghi.
- [ ] Dữ liệu thử nghiệm đã được ẩn danh hoặc tổng hợp an toàn.
- [ ] Các phương án dùng cùng dữ liệu logic và cùng workload.
- [ ] Workload có đọc, ghi, transaction, báo cáo và tác vụ nền.
- [ ] Đã thử concurrency và hot key.
- [ ] Đã kiểm tra invariant và đối soát kết quả.
- [ ] Đã đo p50/p95/p99, throughput, error rate và tài nguyên.
- [ ] Đã chạy nhiều lượt và ghi lại warm-up/cache state.
- [ ] Đã cho mỗi phương án thời gian tuning hợp lý và tương đương.
- [ ] Đã thử backup/restore, failover và migration quan trọng.
- [ ] Đã tính compute, storage, network, license, DR và nhân lực.
- [ ] Đã ghi rủi ro, giới hạn và tiêu chí chưa kiểm chứng.
- [ ] Đã chốt scorecard trước khi lựa chọn và có người chịu trách nhiệm quyết định.

## 16. Bài tập tự kiểm tra

### Bài 1. Benchmark một câu SELECT

Nhóm chỉ benchmark truy vấn lấy sản phẩm theo ID và thấy phương án B nhanh hơn.

**Hỏi:** Có đủ cơ sở chọn B cho hệ thống bán hàng không?

**Đáp án:** Không. Cần workload đại diện gồm đọc, ghi, giao dịch nhiều bước, báo cáo, import và đồng thời. Truy vấn theo ID không phản ánh các yêu cầu khác.

### Bài 2. Dataset quá nhỏ

Một hệ thống dự kiến có 20 triệu đơn hàng nhưng PoC chỉ có 10.000 đơn.

**Hỏi:** Kết quả có thể sai lệch ở đâu?

**Đáp án:** Index và cache có thể vừa trong RAM, storage và query plan không giống quy mô thật; phân bố và hot key cũng chưa được mô phỏng. Cần thử nhiều mức quy mô gần hiện tại và dự báo.

### Bài 3. Dữ liệu thử nghiệm

Nhóm muốn sao chép toàn bộ production database sang laptop để benchmark.

**Hỏi:** Cần xử lý gì trước?

**Đáp án:** Không đưa dữ liệu cá nhân hoặc bí mật production vào môi trường không được bảo vệ. Cần được phê duyệt, masking/ẩn danh hoặc tạo dữ liệu tổng hợp giữ phân bố cần thiết.

### Bài 4. So sánh công bằng

Phương án A dùng index phù hợp và warm cache; phương án B dùng cấu hình mặc định và cache lạnh.

**Hỏi:** Có thể so sánh kết quả trực tiếp không?

**Đáp án:** Không. Cần điều kiện tài nguyên, warm-up/cache state và mức tuning tương đương; đồng thời cho mỗi phương án schema/index phù hợp với cách vận hành của nó.

### Bài 5. Average latency

Average latency là 50 ms nhưng p99 là 3 giây.

**Hỏi:** Điều này cho biết gì?

**Đáp án:** Phần lớn request có thể nhanh nhưng một nhóm nhỏ rất chậm. Cần xem p95/p99, phân loại truy vấn và xác định nguyên nhân tail latency.

### Bài 6. Throughput và lỗi

Phương án A đạt 2.000 request/s nhưng 5% request timeout; phương án B đạt 1.500 request/s và hầu như không lỗi.

**Hỏi:** Nên so sánh throughput thế nào?

**Đáp án:** Dùng số giao dịch thành công và tỷ lệ lỗi cùng latency. Request timeout không phải throughput hữu ích; cần xác định SLA và mức lỗi cho phép.

### Bài 7. Hot key tồn kho

Benchmark tạo sản phẩm ngẫu nhiên và mỗi user cập nhật một SKU khác nhau.

**Hỏi:** Vì sao chưa đủ cho hệ thống có sản phẩm bán chạy?

**Đáp án:** Không mô phỏng cạnh tranh trên hot key. Cần nhiều transaction cùng đọc/ghi một số SKU để kiểm tra lock, contention và invariant tồn kho.

### Bài 8. Tính đúng đắn

Một phương án nhanh hơn nhưng đôi lúc tạo hai payment cho cùng một request retry.

**Hỏi:** Có nên bù bằng điểm hiệu năng không?

**Đáp án:** Không nếu idempotency và tính đúng đắn là yêu cầu bắt buộc. Đây là hard gate; phải sửa và kiểm thử lại trước khi xét điểm hiệu năng.

### Bài 9. Backup

Job backup báo SUCCESS nhưng chưa từng restore thử.

**Hỏi:** Có thể kết luận RTO đạt không?

**Đáp án:** Không. Phải khôi phục trong môi trường thử nghiệm, đo thời gian và kiểm tra dữ liệu, schema, quyền và khả năng ứng dụng hoạt động.

### Bài 10. Tuning

Một truy vấn chậm và nhóm thêm index. Read latency giảm nhưng write latency tăng.

**Hỏi:** Đánh giá thay đổi thế nào?

**Đáp án:** Đo lại workload hỗn hợp và chi phí storage/write. Index có lợi cho đọc nhưng tăng chi phí ghi và bảo trì; quyết định dựa trên tỷ trọng nghiệp vụ thực tế.

### Bài 11. Scorecard

Một phương án có điểm tổng cao nhưng không đạt yêu cầu mã hóa dữ liệu bắt buộc.

**Hỏi:** Có nên chọn phương án đó?

**Đáp án:** Không. Điều kiện bắt buộc là hard gate, không được bù bằng điểm của tiêu chí khác.

### Bài 12. Trắc nghiệm

Phát biểu nào mô tả một thử nghiệm đáng tin cậy nhất?

A. Chạy một truy vấn nổi bật trên dataset nhỏ và chọn hệ thống có thời gian thấp nhất.

B. Dùng dữ liệu và workload đại diện, kiểm tra tính đúng đắn, đo nhiều chỉ số trong điều kiện công bằng, lặp lại và ghi rõ giới hạn.

C. Dùng cấu hình mặc định cho mọi hệ thống và không cho phép tuning.

D. Chọn phương án có license rẻ nhất nếu benchmark đọc nhanh.

**Đáp án:** **B**. A bỏ qua workload và quy mô; C không công bằng nếu cấu hình mặc định không phù hợp; D bỏ qua TCO, correctness và vận hành.

## 17. Tổng kết

Thử nghiệm bằng dữ liệu cùng tình huống sử dụng thực tế giúp biến lựa chọn công nghệ thành quyết định dựa trên bằng chứng. Một PoC hoặc benchmark chỉ có giá trị khi dataset, workload, tiêu chí và điều kiện đo phản ánh những gì hệ thống sẽ thực sự làm.

- **Bắt đầu từ nghiệp vụ:** chọn các luồng quan trọng, viết giả thuyết và ngưỡng đo trước khi chạy.
- **Dữ liệu phải đại diện:** giữ quy mô, phân bố, skew, hot key, kích thước và quan hệ; bảo vệ dữ liệu thật bằng masking hoặc tổng hợp.
- **Workload phải đa dạng:** thử đọc, ghi, giao dịch, báo cáo, import, đồng thời và tác vụ nền.
- **So sánh công bằng:** cùng ngân sách tài nguyên, cùng dữ liệu logic, cùng workload, thời gian tuning tương đương và điều kiện cache được ghi lại.
- **Đo nhiều chiều:** p50/p95/p99, throughput thành công, lỗi, tài nguyên, mở rộng, khôi phục và tổng chi phí.
- **Kiểm tra tính đúng đắn:** invariant, constraint, retry, transaction và đối soát phải đạt trước khi xét hiệu năng.
- **Không bỏ qua vận hành:** restore, failover, migration, bảo mật và khả năng đội ngũ quản trị đều là một phần của lựa chọn.
- **Ghi rõ bằng chứng và khoảng trống:** scorecard hỗ trợ quyết định nhưng không thay thế hard gates hoặc trách nhiệm phê duyệt.

Giải pháp phù hợp là giải pháp đáp ứng yêu cầu nghiệp vụ và giới hạn rủi ro trong điều kiện dữ liệu, tải và vận hành dự kiến. Thử nghiệm có phương pháp giúp nhóm hiểu được điều đó trước khi đầu tư lớn và đưa dữ liệu quan trọng vào hệ thống.

