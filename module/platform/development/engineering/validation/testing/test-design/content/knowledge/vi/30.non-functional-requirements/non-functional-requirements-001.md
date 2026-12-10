# Chuyển yêu cầu chất lượng thành điều kiện và chỉ số có thể kiểm tra

Yêu cầu phi chức năng thường được diễn đạt bằng những từ như nhanh, ổn định, an toàn, dễ sử dụng hoặc có khả năng mở rộng. Những mục tiêu này quan trọng, nhưng chưa đủ rõ để thiết kế test. Hai người có thể hiểu “nhanh” theo hai cách khác nhau; một endpoint phản hồi trong một giây có thể được xem là tốt trong lúc tải thấp nhưng không chấp nhận được khi có hàng nghìn người dùng. Một hệ thống “ổn định” cũng chưa có nghĩa cụ thể nếu không xác định thời gian hoạt động, tỷ lệ lỗi, cách phục hồi và khoảng thời gian đo.

**Chuyển yêu cầu chất lượng thành điều kiện có thể kiểm tra** là quá trình làm rõ mục tiêu, ngữ cảnh, tải, môi trường, chỉ số, ngưỡng chấp nhận và bằng chứng. Kết quả phải giúp nhóm phát triển, kiểm thử, vận hành và chủ sở hữu sản phẩm cùng hiểu điều gì được đo, đo trong điều kiện nào và khi nào được xem là đạt.

Yêu cầu phi chức năng không phải lúc nào cũng là một con số đơn lẻ. Chất lượng có thể phụ thuộc nhiều chiều: thời gian phản hồi, thông lượng, tỷ lệ lỗi, tài nguyên, khả năng phục hồi, quyền truy cập, khả năng tiếp cận, tính tương thích hoặc khả năng bảo trì. Một tiêu chí có thể cần kết hợp nhiều phép đo và điều kiện để tránh tối ưu một chỉ số nhưng làm hỏng trải nghiệm hoặc rủi ro nghiệp vụ.

Bài học này trình bày cách biến phát biểu chất lượng mơ hồ thành kịch bản có thể kiểm chứng; chọn chỉ số và ngưỡng phù hợp; xác định tải, dữ liệu, môi trường và cửa sổ quan sát; thiết kế oracle PASS/FAIL; và quản lý các giả định chưa được xác nhận. Ví dụ xuyên suốt sử dụng nền tảng học tập với các chức năng đăng nhập, tìm khóa học, ghi danh, nộp bài và xem kết quả.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt yêu cầu chức năng và yêu cầu phi chức năng.
- Nhận diện các phát biểu chất lượng chưa thể kiểm thử trực tiếp.
- Chuyển mục tiêu như nhanh, ổn định, an toàn hoặc dễ dùng thành kịch bản đo được.
- Mô tả nguồn kích hoạt, điều kiện môi trường, phản hồi mong đợi và thước đo.
- Chọn chỉ số phù hợp với thuộc tính chất lượng.
- Xác định đơn vị, ngưỡng, percentile, cửa sổ đo và mẫu số.
- Phân biệt SLI, SLO và SLA trong ngữ cảnh vận hành.
- Thiết kế tiêu chí chấp nhận và bằng chứng cho từng yêu cầu.
- Phân biệt kiểm thử hiệu năng, tải, stress, endurance, phục hồi và bảo mật.
- Xác định dữ liệu, tải và cấu hình cần thiết để kết quả có ý nghĩa.
- Quản lý xung đột giữa các mục tiêu chất lượng và ghi rõ giả định.
- Truy vết yêu cầu phi chức năng đến test, chỉ số và kết quả.

## 1. Yêu cầu phi chức năng là gì?

Yêu cầu chức năng mô tả hệ thống phải làm gì: người học có thể ghi danh khóa học, giảng viên có thể chấm bài hoặc hệ thống gửi thông báo. Yêu cầu phi chức năng mô tả hệ thống cần thực hiện những chức năng đó với chất lượng, giới hạn hoặc điều kiện nào.

Ví dụ:

- Chức năng: người học tìm kiếm khóa học theo từ khóa.
- Yêu cầu chất lượng: kết quả tìm kiếm phải xuất hiện nhanh trong điều kiện tải đã xác định.
- Chức năng: người học nộp bài.
- Yêu cầu chất lượng: dữ liệu bài nộp phải được lưu bền vững và có thể phục hồi sau lỗi.
- Chức năng: người dùng đăng nhập.
- Yêu cầu chất lượng: thông tin xác thực phải được bảo vệ và các lần đăng nhập bất thường phải được kiểm soát.

### 1.1. Các thuộc tính chất lượng thường gặp

| Thuộc tính | Câu hỏi chất lượng |
|---|---|
| Hiệu năng | Hệ thống phản hồi nhanh đến mức nào dưới tải cụ thể? |
| Khả năng mở rộng | Khi tải tăng, hệ thống duy trì chất lượng ra sao? |
| Độ tin cậy | Hệ thống thực hiện đúng và nhất quán trong thời gian dài không? |
| Tính sẵn sàng | Người dùng có thể sử dụng chức năng trong khoảng thời gian cam kết không? |
| Khả năng phục hồi | Hệ thống trở lại hoạt động sau lỗi trong bao lâu và mất bao nhiêu dữ liệu? |
| Bảo mật | Hệ thống ngăn truy cập, sửa đổi và tiết lộ dữ liệu trái phép thế nào? |
| Khả năng sử dụng | Người dùng hoàn thành tác vụ chính xác và thuận tiện đến mức nào? |
| Khả năng tiếp cận | Người dùng với các nhu cầu và công nghệ hỗ trợ khác nhau có sử dụng được không? |
| Tương thích | Hệ thống hoạt động đúng trên môi trường, trình duyệt và phiên bản được hỗ trợ không? |
| Khả năng bảo trì | Thay đổi và chẩn đoán lỗi có thể thực hiện an toàn, hiệu quả không? |
| Tính toàn vẹn dữ liệu | Dữ liệu có chính xác, đầy đủ và nhất quán qua các thao tác không? |
| Khả năng quan sát | Vận hành có thể phát hiện, định vị và điều tra vấn đề không? |

Một yêu cầu có thể liên quan nhiều thuộc tính. Ví dụ, nộp bài phải vừa phản hồi nhanh vừa bảo đảm tệp được lưu bền vững. Không nên gộp tất cả vào một tiêu chí chung như “nộp bài tốt”.

### 1.2. Yêu cầu phi chức năng vẫn phải kiểm chứng được

Các từ “nhanh”, “ổn định”, “bảo mật cao” hoặc “dễ dùng” có thể là mục tiêu ban đầu. Chúng chưa phải tiêu chí chấp nhận vì thiếu:

- Phạm vi chức năng hoặc tài nguyên được đo.
- Điều kiện và tải.
- Người dùng hoặc nguồn kích hoạt.
- Chỉ số và đơn vị.
- Ngưỡng hoặc hành vi mong đợi.
- Khoảng thời gian đo.
- Cách thu thập bằng chứng.

Nếu chưa có ngưỡng được chủ sở hữu xác nhận, hãy ghi rõ đó là giả định hoặc câu hỏi cần quyết định. Không tự đặt một con số rồi coi nó là yêu cầu chính thức.

## 2. Khung chuyển đổi mục tiêu chất lượng thành kịch bản kiểm thử

Một kịch bản chất lượng có thể được mô tả bằng sáu thành phần:

1. **Nguồn kích hoạt:** ai hoặc thành phần nào tạo ra sự kiện.
2. **Kích thích:** thao tác hoặc tải cụ thể xảy ra.
3. **Ngữ cảnh:** môi trường, dữ liệu, trạng thái và điều kiện vận hành.
4. **Phản hồi mong đợi:** hệ thống phải làm gì hoặc duy trì trạng thái nào.
5. **Thước đo:** chỉ số dùng để đánh giá phản hồi.
6. **Tiêu chí chấp nhận:** ngưỡng, cửa sổ đo và điều kiện PASS/FAIL.

Mẫu:

~~~text
NFR-ID:
Thuộc tính chất lượng:
Phạm vi chức năng:
Nguồn kích hoạt:
Kích thích / tải:
Ngữ cảnh và cấu hình:
Phản hồi mong đợi:
Chỉ số và đơn vị:
Ngưỡng chấp nhận:
Cửa sổ đo / cỡ mẫu:
Nguồn dữ liệu đo:
Điều kiện PASS/FAIL:
Giả định / ngoại lệ:
~~~

### 2.1. Ví dụ từ phát biểu mơ hồ

Phát biểu ban đầu: “Tìm kiếm khóa học phải nhanh.”

Các câu hỏi cần làm rõ:

- Đo endpoint tìm kiếm hay toàn bộ thời gian người dùng nhìn thấy kết quả?
- Tìm theo từ khóa, bộ lọc hay cả hai?
- Có bao nhiêu người dùng đồng thời?
- Dữ liệu có bao nhiêu khóa học và phân bố ra sao?
- Đo thời gian trung bình, p95 hay p99?
- Ngưỡng được tính từ lúc gửi request đến response hay từ thao tác đến khi UI hiển thị?
- Môi trường có cấu hình tương đương production không?

Sau khi có quyết định được xác nhận, yêu cầu có thể được viết thành:

~~~text
NFR-PERF-01
Trong môi trường staging có cấu hình tương đương production,
với tập dữ liệu đại diện và 300 người dùng ảo đồng thời thực hiện
tìm kiếm theo kịch bản đã thống nhất, p95 thời gian phản hồi API
không vượt quá ngưỡng T đã được chủ sở hữu sản phẩm phê duyệt
trong cửa sổ đo 15 phút sau giai đoạn warm-up.
Tỷ lệ request lỗi không vượt ngưỡng E.
~~~

T và E phải là giá trị được quyết định từ nhu cầu sản phẩm, SLO hoặc dữ liệu vận hành. Mẫu này minh họa cấu trúc, không đặt ra ngưỡng phổ quát.

### 2.2. Viết điều kiện đo có thể tái lập

Hai lần chạy chỉ có thể so sánh có ý nghĩa khi điều kiện quan trọng được kiểm soát hoặc ghi nhận:

- Phiên bản ứng dụng và dependency.
- Cấu hình máy, container, CPU, bộ nhớ và mạng.
- Cấu hình database, cache và broker.
- Dung lượng và phân bố dữ liệu.
- Số người dùng ảo, tốc độ gửi request và mô hình hành vi.
- Thời gian warm-up và thời gian đo.
- Trạng thái cache và dữ liệu nền.
- Vị trí chạy load generator.

Nếu môi trường khác nhau đáng kể, không nên so sánh kết quả như thể chúng tương đương.

## 3. Phân rã yêu cầu mơ hồ

Một phát biểu chất lượng thường chứa nhiều ý. Hãy tách thành yêu cầu nhỏ có thể đo và kiểm tra riêng.

### 3.1. “Hệ thống phải ổn định”

Có thể phân rã thành:

- Tỷ lệ request thành công trong cửa sổ đo.
- Số lỗi nghiêm trọng hoặc crash.
- Tỷ lệ tác vụ nền hoàn tất.
- Tỷ lệ dữ liệu sai hoặc mất.
- Thời gian phục hồi sau một lỗi thành phần.
- Số lượng request bị ảnh hưởng trong quá trình phục hồi.

### 3.2. “Hệ thống phải bảo mật”

Có thể phân rã thành:

- Người dùng không có quyền không đọc được tài nguyên.
- Dữ liệu nhạy cảm không xuất hiện trong log hoặc response ngoài phạm vi.
- Phiên đăng nhập hết hạn được từ chối.
- Credential được lưu theo cơ chế bảo vệ đã chọn.
- Endpoint nhạy cảm có giới hạn tốc độ hoặc kiểm soát lạm dụng.
- Thay đổi quyền có hiệu lực trong thời gian được xác định.

### 3.3. “Giao diện phải dễ sử dụng”

Có thể phân rã thành:

- Tỷ lệ người dùng hoàn thành tác vụ.
- Thời gian hoàn thành tác vụ.
- Tỷ lệ lỗi hoặc bước làm sai.
- Số lần cần trợ giúp.
- Mức độ hài lòng theo phương pháp khảo sát đã xác định.
- Khả năng hoàn thành bằng bàn phím và công nghệ hỗ trợ.

Không nên dùng một chỉ số thay thế cho toàn bộ trải nghiệm. Thời gian thao tác ngắn có thể đạt được bằng cách bỏ qua bước xác nhận quan trọng, nhưng làm tăng lỗi nghiệp vụ.

### 3.4. Phân biệt mục tiêu, chỉ số và ngưỡng

| Thành phần | Ví dụ |
|---|---|
| Mục tiêu | Người học tìm được khóa học mà không phải chờ quá lâu |
| Chỉ số | p95 thời gian phản hồi API tìm kiếm |
| Điều kiện | 300 người dùng ảo, dữ liệu đại diện, môi trường staging |
| Ngưỡng | Giá trị tối đa do chủ sở hữu xác nhận |
| Cửa sổ | 15 phút sau warm-up |
| Bằng chứng | Báo cáo load test, trace và metric server |

Mục tiêu giải thích lý do. Chỉ số cho biết đo điều gì. Ngưỡng quyết định đạt hay không. Điều kiện và cửa sổ bảo đảm phép đo có ngữ cảnh.

## 4. Chọn chỉ số hiệu năng

Hiệu năng không thể được mô tả đầy đủ bằng một con số trung bình. Cần chọn chỉ số phù hợp với trải nghiệm và rủi ro của chức năng.

### 4.1. Latency và response time

Latency là thời gian từ một mốc bắt đầu đến mốc kết thúc được xác định. Cần nói rõ đang đo:

- Thời gian server xử lý.
- Thời gian từ client gửi đến khi nhận response.
- Thời gian end-to-end từ thao tác người dùng đến khi kết quả hiển thị.
- Thời gian của một bước trong pipeline.

Đơn vị thường dùng là mili giây hoặc giây. Cần thống nhất cách đo và đồng hồ.

### 4.2. Mean và percentile

Giá trị trung bình có thể che khuất một nhóm request rất chậm. Percentile cho biết một tỷ lệ quan sát nằm dưới ngưỡng đó.

Ví dụ:

- p50: một nửa request có thời gian không vượt quá giá trị này.
- p95: 95% request có thời gian không vượt quá giá trị này.
- p99: 99% request có thời gian không vượt quá giá trị này.

Nếu p95 là 400 ms, điều đó không có nghĩa mọi request đều hoàn tất trong 400 ms. Phần đuôi còn lại có thể chậm hơn nhiều. Với chức năng nhạy cảm, cần xem p95, p99 và số lượng timeout.

### 4.3. Throughput

Throughput đo lượng công việc hoàn thành trong một đơn vị thời gian, ví dụ:

- Request mỗi giây.
- Ghi danh mỗi phút.
- Message xử lý mỗi giây.
- Tệp được xử lý mỗi phút.

Phải phân biệt request được nhận với công việc thực sự hoàn tất. Một API trả 202 nhanh nhưng queue tăng liên tục không chứng minh hệ thống có thông lượng xử lý nền đủ.

### 4.4. Error rate

Tỷ lệ lỗi có thể được tính:

\[
Error\ Rate = \frac{Failed\ Requests}{Total\ Requests} \times 100\%
\]

Phải xác định lỗi nào được tính:

- HTTP 5xx.
- Timeout.
- Request bị từ chối do quá tải.
- Lỗi nghiệp vụ được xem là kết quả hợp lệ hay lỗi kỹ thuật.
- Lỗi từ dependency.

Ví dụ, một request ghi danh bị từ chối vì khóa học đã hết chỗ có thể là kết quả nghiệp vụ đúng, không nên tính như lỗi availability. Ngược lại, một response 200 chứa dữ liệu sai có thể là lỗi chất lượng dù không xuất hiện trong error rate HTTP.

### 4.5. Saturation và tài nguyên

Theo dõi mức sử dụng tài nguyên:

- CPU utilization.
- Bộ nhớ và garbage collection.
- Disk I/O và dung lượng.
- Connection pool.
- Queue depth và tuổi message lâu nhất.
- Số thread/worker đang hoạt động.
- Network throughput và lỗi kết nối.

Chỉ số tài nguyên cần được liên hệ với latency, throughput và error rate. CPU 90% không tự động là lỗi nếu hệ thống vẫn đáp ứng SLO và còn headroom phù hợp; CPU 40% cũng không bảo đảm hệ thống khỏe nếu một pool đã cạn.

## 5. Chỉ số độ tin cậy và tính sẵn sàng

Tính sẵn sàng mô tả khả năng người dùng truy cập và sử dụng một chức năng trong khoảng thời gian xác định. Định nghĩa “available” cần gắn với hành vi thực tế, không chỉ việc process đang chạy.

### 5.1. Availability

Một phép đo đơn giản:

\[
Availability = \frac{Available\ Time}{Total\ Time} \times 100\%
\]

Trong thực tế, cần xác định:

- Thành phần hoặc chức năng nào được đo.
- Probe hoặc giao dịch tổng hợp nào đại diện cho khả năng sử dụng.
- Lỗi nào tính là downtime.
- Cửa sổ đo.
- Cách xử lý bảo trì theo kế hoạch.
- Khu vực và nhóm người dùng.

Một health endpoint trả 200 không chứng minh người học có thể đăng nhập, tìm khóa học hoặc nộp bài. Synthetic transaction có thể kiểm tra luồng người dùng quan trọng hơn.

### 5.2. Reliability và failure rate

Độ tin cậy có thể được đánh giá qua tỷ lệ thao tác hoàn thành đúng, thời gian giữa các lỗi, số lần thất bại và tính toàn vẹn dữ liệu. Chỉ số cần phù hợp với loại hệ thống và hợp đồng.

Ví dụ, với tác vụ xử lý bài nộp:

- Tỷ lệ job hoàn tất thành công.
- Tỷ lệ job bị retry.
- Tỷ lệ job vào dead-letter queue.
- Số bài nộp bị mất hoặc xử lý trùng.
- Thời gian từ lúc nhận đến khi xử lý xong.

Không chỉ đo số job hoàn tất; phải xác minh kết quả có đúng và không bị trùng.

### 5.3. SLI, SLO và SLA

| Khái niệm | Ý nghĩa |
|---|---|
| SLI | Chỉ số đo thực tế một khía cạnh dịch vụ |
| SLO | Mục tiêu nội bộ cho SLI trong một cửa sổ xác định |
| SLA | Cam kết dịch vụ với khách hàng hoặc bên liên quan, có thể kèm hệ quả khi không đạt |

Ví dụ minh họa:

- SLI: tỷ lệ request tìm kiếm thành công trong một cửa sổ.
- SLO: mục tiêu tỷ lệ thành công được nhóm vận hành phê duyệt.
- SLA: cam kết trong thỏa thuận dịch vụ với khách hàng.

Không tự coi một SLO là SLA hoặc ngược lại. Ngưỡng và hệ quả cần được phê duyệt bởi chủ sở hữu.

### 5.4. Error budget

Nếu SLO cho phép một tỷ lệ lỗi nhất định trong cửa sổ, phần lỗi được phép còn lại có thể được xem là error budget. Đây là công cụ quản trị độ tin cậy, không phải lý do để bỏ qua lỗi dữ liệu hoặc sự cố bảo mật.

Test có thể xác minh SLI được tính đúng và cảnh báo được kích hoạt khi mức tiêu thụ error budget vượt chính sách.

## 6. Chỉ số khả năng phục hồi và khôi phục

Khả năng phục hồi mô tả cách hệ thống tiếp tục hoặc trở lại hoạt động khi thành phần bị lỗi.

### 6.1. RTO và RPO

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ sau sự cố.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu.

Ví dụ, một chức năng nộp bài có thể yêu cầu khôi phục trong thời hạn RTO đã được phê duyệt và không mất các bài nộp đã xác nhận lưu trước thời điểm sự cố theo RPO.

RTO và RPO là mục tiêu cần được chủ sở hữu nghiệp vụ và vận hành xác nhận. Không tự đặt số phút hoặc số giờ làm tiêu chí chính thức.

### 6.2. Các điều kiện phục hồi cần kiểm tra

- Mất một instance ứng dụng.
- Database tạm thời không truy cập được.
- Broker ngừng nhận message.
- Worker bị dừng giữa xử lý.
- Mất kết nối sau khi dependency đã nhận request.
- Khôi phục từ backup.
- Chuyển vùng hoặc failover nếu kiến trúc hỗ trợ.

Mỗi tình huống cần ghi trạng thái trước lỗi, cách kích hoạt lỗi, điều kiện phục hồi, dữ liệu kỳ vọng và chỉ số thời gian.

### 6.3. Đo thời gian phục hồi

Phân biệt:

- Thời điểm sự cố được tạo.
- Thời điểm hệ thống phát hiện.
- Thời điểm bắt đầu khôi phục.
- Thời điểm dịch vụ nhận request lại.
- Thời điểm dữ liệu và tác dụng phụ nhất quán.

Chỉ đo process healthy có thể kết thúc quá sớm. Hãy xác định “phục hồi” theo chức năng mà người dùng cần sử dụng.

### 6.4. Kiểm tra dữ liệu sau phục hồi

Đối với bài nộp, thanh toán hoặc ghi danh, cần xác minh:

- Dữ liệu đã commit trước sự cố còn tồn tại.
- Giao dịch chưa commit không tạo trạng thái nửa chừng.
- Retry không tạo bản ghi hoặc thanh toán trùng.
- Event và projection có thể được đồng bộ lại.
- Audit trail phản ánh đúng sự kiện.

## 7. Chuyển yêu cầu bảo mật thành tiêu chí kiểm thử

“Bảo mật” là một mục tiêu rộng. Cần phân rã theo tài sản, tác nhân, ranh giới tin cậy, hành vi tấn công và hậu quả.

### 7.1. Kịch bản bảo mật

Một kịch bản có thể mô tả:

- Tài sản cần bảo vệ.
- Tác nhân và quyền của họ.
- Điểm truy cập.
- Điều kiện hoặc hành vi trái phép.
- Phản hồi hệ thống.
- Bằng chứng và tiêu chí chấp nhận.

Ví dụ:

~~~text
NFR-SEC-01
Tài sản: bài nộp riêng tư của người học.
Tác nhân: người học không sở hữu bài nộp.
Kích thích: gọi API tải bài nộp bằng ID hợp lệ nhưng không thuộc quyền.
Ngữ cảnh: phiên đăng nhập còn hiệu lực.
Phản hồi: hệ thống từ chối theo chính sách truy cập.
Đo/kiểm tra: status và payload; không trả nội dung tệp;
không ghi dữ liệu nhạy cảm vào log.
~~~

### 7.2. Các tiêu chí có thể kiểm tra

- Người dùng chỉ đọc được tài nguyên thuộc phạm vi quyền.
- Quyền được kiểm tra ở server, không chỉ ẩn nút trên UI.
- Session hết hạn bị từ chối.
- Token sai chữ ký hoặc sai audience bị từ chối.
- Dữ liệu nhạy cảm không xuất hiện trong response hoặc log không được phép.
- Thông tin xác thực được lưu theo chính sách bảo vệ đã xác định.
- Các thao tác nhạy cảm có audit record theo yêu cầu.
- Rate limit và khóa tạm thời hoạt động theo chính sách.

### 7.3. Chỉ số bảo mật không thay thế kiểm tra hành vi

Số lượng lỗ hổng được quét hoặc số cảnh báo không phải bằng chứng đầy đủ rằng chức năng an toàn. Cần kết hợp:

- Test quyền truy cập.
- Test xác thực và session.
- Kiểm tra input validation.
- SAST, DAST và dependency scanning.
- Penetration testing theo phạm vi.
- Kiểm tra cấu hình và secret handling.

Tiêu chí PASS phải gắn với phạm vi, phiên bản công cụ, mức độ nghiêm trọng và chính sách chấp nhận rủi ro.

## 8. Chuyển yêu cầu khả năng sử dụng thành phép đo

Khả năng sử dụng không thể được đại diện đầy đủ bằng số lần click hoặc thời gian thao tác. Cần định nghĩa người dùng, nhiệm vụ, bối cảnh và kết quả mong đợi.

### 8.1. Kịch bản tác vụ

Ví dụ: người học tìm một khóa học bắt buộc và ghi danh.

- Người tham gia thuộc nhóm người dùng mục tiêu.
- Tác vụ và thông tin cần tìm được mô tả thống nhất.
- Thiết bị, trình duyệt và điều kiện mạng được ghi lại.
- Người tham gia thực hiện mà không được hướng dẫn từng bước nếu mục tiêu là đánh giá khả năng tự sử dụng.
- Người quan sát ghi thời gian, lỗi và yêu cầu trợ giúp.

### 8.2. Chỉ số có thể dùng

- Tỷ lệ hoàn thành tác vụ.
- Thời gian hoàn thành.
- Tỷ lệ hoàn thành không cần trợ giúp.
- Số lỗi hoặc thao tác quay lại.
- Tỷ lệ bỏ dở.
- Điểm đánh giá sau tác vụ theo thang đo được xác định.

Mẫu khảo sát và cách chấm điểm cần nhất quán. Không so sánh điểm trung bình từ hai nhóm người dùng rất khác nhau mà không ghi rõ khác biệt.

### 8.3. Cân bằng tốc độ và độ chính xác

Một giao diện có thể giúp người dùng hoàn tất nhanh hơn nhưng tăng tỷ lệ ghi danh nhầm. Do đó, cần đo cả:

- Thời gian hoàn thành.
- Tỷ lệ hoàn thành đúng.
- Tỷ lệ sửa hoặc hủy thao tác.
- Mức độ hiểu rõ thông tin trước khi xác nhận.

Mục tiêu chất lượng cần phản ánh kết quả người dùng, không chỉ tốc độ thao tác.

## 9. Khả năng tiếp cận và tương thích

### 9.1. Khả năng tiếp cận

Yêu cầu “giao diện dễ tiếp cận” cần được gắn với tiêu chuẩn hoặc tiêu chí cụ thể:

- Điều hướng bằng bàn phím.
- Thứ tự focus hợp lý.
- Nhãn và tên accessible cho control.
- Tương phản màu theo tiêu chuẩn đã chọn.
- Thông báo lỗi có thể được công nghệ hỗ trợ nhận biết.
- Nội dung không chỉ truyền đạt bằng màu sắc.
- Phóng to và reflow không làm mất nội dung quan trọng.
- Hỗ trợ screen reader cho luồng chính.

Nếu dự án chọn WCAG, phải ghi phiên bản và mức phù hợp cần đạt. Không chỉ nói “đạt WCAG” mà không xác định tiêu chuẩn, phạm vi trang và loại nội dung.

### 9.2. Tương thích trình duyệt và thiết bị

Ghi rõ:

- Trình duyệt và phiên bản tối thiểu.
- Hệ điều hành và thiết bị.
- Kích thước viewport.
- Cách xử lý khi tính năng không được hỗ trợ.
- Các luồng quan trọng cần chạy trên từng tổ hợp.

Không cần kiểm tra mọi tổ hợp thiết bị nếu số lượng quá lớn. Chọn theo mức sử dụng, rủi ro và chính sách hỗ trợ; ghi rõ tổ hợp không được hỗ trợ.

## 10. Khả năng mở rộng và giới hạn tải

Khả năng mở rộng mô tả cách hệ thống duy trì chất lượng khi lượng người dùng, dữ liệu hoặc công việc tăng.

### 10.1. Mô hình tải

Phải xác định tải theo hành vi thực:

- Số người dùng đồng thời.
- Request mỗi giây.
- Tỷ lệ đọc/ghi.
- Kích thước payload.
- Phân bố endpoint.
- Thời gian think time giữa thao tác.
- Đỉnh tải và thời gian duy trì.
- Tốc độ tăng tải.

“1000 người dùng” chưa đủ rõ nếu không biết họ gửi bao nhiêu request và thao tác nào.

### 10.2. Load, stress, spike và endurance

| Loại test | Mục tiêu | Điều kiện |
|---|---|---|
| Load test | Đánh giá ở tải dự kiến | Tải đại diện trong cửa sổ đo |
| Stress test | Tìm giới hạn và cách suy giảm | Tăng tải vượt mức dự kiến có kiểm soát |
| Spike test | Đánh giá phản ứng khi tải tăng đột ngột | Tăng nhanh từ nền thấp lên đỉnh |
| Endurance/soak test | Phát hiện suy giảm theo thời gian | Duy trì tải trong thời gian dài |
| Capacity test | Xác định năng lực tối đa đáp ứng tiêu chí | Tăng tải và xác định điểm không còn đạt |

Các loại test này trả lời câu hỏi khác nhau. Không dùng kết quả load test ngắn để kết luận không có memory leak trong chạy dài.

### 10.3. Tiêu chí mở rộng

Ví dụ yêu cầu có thể quy định:

- Khi tăng số worker từ N lên 2N, throughput tăng theo mức mục tiêu trong giới hạn sai số đã thống nhất.
- p95 latency không vượt ngưỡng tại tải đích.
- Queue depth không tăng liên tục trong giai đoạn tải ổn định.
- CPU và memory còn trong giới hạn vận hành.
- Khi scale down, không mất job đang xử lý.

Không mặc định throughput phải tăng tuyến tính. Database, lock, network hoặc dependency có thể là bottleneck. Mục tiêu phải được xác nhận theo kiến trúc và chi phí.

## 11. Tính toàn vẹn dữ liệu và khả năng quan sát

### 11.1. Tính toàn vẹn dữ liệu

Yêu cầu “dữ liệu phải chính xác” cần được chuyển thành bất biến:

- Không có ghi danh trùng cho cùng người học và khóa học nếu chính sách cấm.
- Số tiền giao dịch bằng tổng các thành phần theo quy tắc làm tròn.
- Một bài nộp đã xác nhận không bị mất sau phục hồi trong phạm vi RPO.
- Trạng thái đơn hàng không chuyển ngược trái phép.
- Tổng số chỗ còn lại và số reservation khớp với mô hình nghiệp vụ.

Có thể kiểm tra bằng đối chiếu dữ liệu, checksum, invariant, event reconciliation hoặc truy vấn độc lập.

### 11.2. Khả năng quan sát

Yêu cầu “dễ vận hành” có thể bao gồm:

- Mỗi request có correlation ID.
- Log có cấu trúc và mức độ phù hợp.
- Metric cho latency, error rate và saturation.
- Trace nối được các bước qua dịch vụ.
- Alert phát hiện vi phạm SLO.
- Dashboard cho biết trạng thái queue và worker.

Test cần xác minh dữ liệu quan sát thực sự được phát và liên kết đúng, đồng thời không ghi secret hoặc dữ liệu cá nhân ngoài chính sách.

### 11.3. Khả năng chẩn đoán

Một test có thể tạo lỗi xác định rồi kiểm tra:

- Alert được phát trong thời hạn.
- Log chứa mã lỗi và correlation ID.
- Trace cho thấy dependency gây chậm.
- Dashboard hiển thị metric liên quan.
- Thông tin nhạy cảm được che hoặc loại bỏ.

Không đánh giá “log tốt” bằng số lượng log. Chất lượng phụ thuộc khả năng trả lời câu hỏi vận hành mà không gây rò rỉ hoặc quá tải.

## 12. Định nghĩa ngưỡng và tiêu chí PASS/FAIL

Một chỉ số chỉ trở thành tiêu chí kiểm thử khi có ngưỡng và cách tính rõ.

### 12.1. Đơn vị và phạm vi

Ghi đơn vị:

- ms hoặc s cho thời gian.
- request/s hoặc job/min cho thông lượng.
- % cho tỷ lệ.
- byte, MB hoặc GB cho dung lượng.
- CPU core hoặc % utilization.
- số lượng cho queue depth hoặc lỗi.

Ghi phạm vi:

- Một endpoint hay toàn hệ thống.
- Một tenant hay toàn bộ người dùng.
- Một region hay nhiều region.
- Một loại thiết bị hay toàn bộ nền tảng hỗ trợ.

### 12.2. Percentile và cỡ mẫu

Percentile từ một số ít mẫu có thể không ổn định. Ghi:

- Số lượng request hoặc mẫu tối thiểu.
- Thời gian warm-up.
- Cửa sổ đo.
- Phương pháp tính percentile.
- Cách xử lý request timeout hoặc bị hủy.

Nếu chỉ có 20 request, p99 không cung cấp nhiều thông tin đáng tin cậy. Cỡ mẫu cần đủ cho chỉ số và mục tiêu đo.

### 12.3. Cửa sổ đo

Một SLO có thể được đánh giá trong 5 phút, 1 giờ hoặc 30 ngày. Một load test có thể dùng warm-up 5 phút rồi đo 15 phút. Đây là các cửa sổ khác nhau và không thể thay thế nhau.

Ghi rõ:

- Thời điểm bắt đầu đo.
- Thời điểm kết thúc.
- Warm-up có tính vào kết quả không.
- Cách xử lý khoảng downtime do chuẩn bị môi trường.
- Có yêu cầu đạt liên tục hay chỉ đạt trung bình toàn cửa sổ.

### 12.4. Tiêu chí kết hợp

Một test hiệu năng có thể yêu cầu đồng thời:

- p95 latency không vượt ngưỡng.
- Error rate không vượt ngưỡng.
- Throughput đạt tối thiểu.
- Queue depth không tăng không kiểm soát.
- Không có lỗi dữ liệu.

Chỉ đạt latency nhưng throughput thấp không đáp ứng mục tiêu. Chỉ đạt throughput nhưng error rate cao cũng không đạt.

### 12.5. Ngưỡng cứng và ngưỡng cảnh báo

Phân biệt:

- Ngưỡng PASS/FAIL của test.
- Ngưỡng cảnh báo vận hành.
- Ngưỡng mục tiêu dài hạn.
- Ngưỡng dừng an toàn của load test.

Không dùng alert threshold làm tiêu chí phát hành nếu chưa được quyết định. Một hệ thống có thể phát cảnh báo trước khi vi phạm SLO để có thời gian xử lý.

## 13. Ví dụ hoàn chỉnh: yêu cầu hiệu năng cho tìm kiếm khóa học

### 13.1. Phát biểu ban đầu

“Tìm kiếm phải nhanh và chịu được nhiều người dùng.”

### 13.2. Làm rõ

- Chức năng: API tìm kiếm khóa học.
- Dữ liệu: số lượng khóa học, phân bố từ khóa, bộ lọc và tenant đại diện.
- Tải: số người dùng ảo, tỷ lệ request và think time.
- Môi trường: cấu hình ứng dụng, database, cache và network.
- Chỉ số: p50, p95, p99 latency, throughput và error rate.
- Cửa sổ: warm-up và thời gian đo.
- Ngưỡng: được product owner và vận hành phê duyệt.

### 13.3. Kịch bản

~~~text
NFR-SEARCH-PERF-01
Nguồn: người học đã đăng nhập.
Kích thích: tìm kiếm khóa học theo từ khóa và bộ lọc.
Tải: mô hình người dùng ảo và tốc độ request đã thống nhất.
Ngữ cảnh: dữ liệu đại diện, cache và cấu hình staging tương đương production.
Phản hồi: trả đúng tập kết quả và phân trang theo hợp đồng.
Chỉ số: p95, p99 latency, throughput, error rate.
Ngưỡng: các giá trị T95, T99, R và Q đã được phê duyệt.
Cửa sổ: warm-up W, đo trong M phút.
Bằng chứng: báo cáo load test, trace, metric ứng dụng và database.
~~~

### 13.4. Điều kiện PASS

- p95 không vượt T95.
- p99 không vượt T99.
- Throughput đạt tối thiểu Q.
- Error rate không vượt R.
- Không có sai khác về dữ liệu hoặc phân trang.
- Queue và tài nguyên không tăng liên tục ngoài giới hạn.

Nếu bất kỳ điều kiện bắt buộc nào thất bại, test không đạt. Không lấy trung bình của các chỉ số để bù cho một tiêu chí quan trọng bị vi phạm.

## 14. Ví dụ hoàn chỉnh: yêu cầu độ bền cho bài nộp

### 14.1. Phát biểu ban đầu

“Bài nộp không được mất.”

### 14.2. Làm rõ

- Mốc nào được xem là đã xác nhận lưu?
- Sự cố nào thuộc phạm vi: process crash, database failover hay mất cả vùng?
- Bài nộp đã xác nhận có được phục hồi từ backup hoặc replica không?
- RPO và RTO được phê duyệt là bao nhiêu?
- Có chấp nhận mất bản nháp chưa xác nhận không?
- Retry có tạo bản ghi trùng không?

### 14.3. Kịch bản

~~~text
NFR-SUB-DUR-01
Nguồn: người học nộp tệp và nhận xác nhận lưu thành công.
Kích thích: database primary bị gián đoạn sau mốc xác nhận.
Ngữ cảnh: môi trường phục hồi được cấu hình theo kiến trúc hỗ trợ.
Phản hồi: bài nộp đã xác nhận vẫn có thể đọc lại sau phục hồi;
request retry không tạo bản ghi trùng.
Chỉ số: số bản ghi mất, thời gian phục hồi, số bản ghi trùng.
Ngưỡng: RPO/RTO và chính sách dữ liệu đã được phê duyệt.
Bằng chứng: ID bài nộp, hash tệp, audit log và báo cáo phục hồi.
~~~

### 14.4. Điều kiện PASS

- Không mất bài nộp đã xác nhận trong phạm vi RPO.
- Hash nội dung sau phục hồi khớp với dữ liệu đã xác nhận.
- Không tạo bản ghi hoặc event trùng ngoài hợp đồng.
- Chức năng đọc và nộp bài hoạt động lại trong RTO.
- Trạng thái bài nộp và lịch sử nhất quán.

## 15. Xung đột giữa các thuộc tính chất lượng

Tối ưu một thuộc tính có thể làm giảm thuộc tính khác:

- Cache cải thiện latency nhưng có thể làm dữ liệu cũ.
- Retry tăng tỷ lệ thành công nhưng có thể tạo tác dụng phụ trùng.
- Mã hóa tăng bảo vệ dữ liệu nhưng tăng CPU hoặc latency.
- Thêm bước xác nhận tăng an toàn nghiệp vụ nhưng làm thao tác dài hơn.
- Tăng worker cải thiện throughput nhưng tăng tranh chấp database.
- Log chi tiết hỗ trợ chẩn đoán nhưng có thể làm lộ dữ liệu nhạy cảm.

### 15.1. Ghi rõ ưu tiên

Khi có xung đột, chủ sở hữu cần quyết định:

- Thuộc tính nào là bắt buộc.
- Mức suy giảm có thể chấp nhận.
- Điều kiện nào được phép ngoại lệ.
- Có cần phân biệt luồng quan trọng và luồng thông thường không.
- Rủi ro nào cần được chấp nhận có chủ đích.

Không tự giảm yêu cầu bảo mật hoặc tính toàn vẹn để đạt mục tiêu latency nếu chưa có quyết định có thẩm quyền.

### 15.2. Kiểm thử nhiều tiêu chí cùng lúc

Ví dụ, test tải cho ghi danh phải đồng thời xác minh:

- p95 latency.
- Throughput.
- Error rate.
- Không vượt sức chứa.
- Không ghi danh trùng.
- Không thu phí trùng.

Một hệ thống xử lý nhanh nhưng tạo ghi danh sai vẫn thất bại.

## 16. Quản lý giả định và yêu cầu chưa rõ

Không phải yêu cầu nào cũng có đủ ngưỡng ngay từ đầu. Hãy quản lý phần chưa rõ một cách minh bạch.

### 16.1. Trạng thái đề xuất

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Draft | Mục tiêu ban đầu, chưa đủ điều kiện đo | Làm rõ với chủ sở hữu |
| Proposed | Đã có chỉ số và ngưỡng đề xuất | Chờ phê duyệt |
| Approved | Điều kiện và ngưỡng đã được xác nhận | Dùng làm tiêu chí kiểm thử |
| Implemented | Đã có phép đo hoặc test tương ứng | Chạy và lưu bằng chứng |
| Reviewed | Kết quả và phạm vi đã được xem xét | Duy trì hoặc điều chỉnh theo quyết định |
| Deprecated | Không còn áp dụng | Giữ truy vết và lý do thay thế |

### 16.2. Câu hỏi cần đặt

- Ai sở hữu quyết định ngưỡng?
- Ngưỡng đến từ SLO, SLA, nghiên cứu người dùng hay giới hạn kỹ thuật?
- Đo ở môi trường nào?
- Tải và dữ liệu có đại diện không?
- Lỗi nào được tính và lỗi nào là kết quả nghiệp vụ hợp lệ?
- Có ngoại lệ hoặc cửa sổ bảo trì không?
- Điều gì xảy ra khi không đạt?
- Khi nào cần rà soát lại ngưỡng?

### 16.3. Không biến giả định thành tiêu chí chính thức

Nếu nhóm tạm chọn p95 dưới 500 ms để bắt đầu đo, hãy ghi rõ đây là ngưỡng thử nghiệm. Chỉ chuyển thành yêu cầu được phê duyệt sau khi có dữ liệu, quyết định sản phẩm và sự thống nhất với vận hành.

## 17. Truy vết yêu cầu đến test và bằng chứng

Mỗi yêu cầu phi chức năng nên có mã và liên kết đến:

- Mục tiêu chất lượng.
- Chức năng hoặc tài sản chịu ảnh hưởng.
- Chỉ số và cách tính.
- Điều kiện môi trường và tải.
- Ngưỡng và cửa sổ đo.
- Test case hoặc kịch bản kiểm thử.
- Công cụ và nguồn thu thập.
- Kết quả, thời điểm và phiên bản.
- Chủ sở hữu và quyết định chấp nhận.

Ví dụ bảng truy vết:

| NFR-ID | Yêu cầu | Chỉ số | Test | Bằng chứng |
|---|---|---|---|---|
| NFR-SEARCH-01 | Tìm kiếm đáp ứng latency mục tiêu | p95/p99, error rate | PERF-SEARCH-01 | Load report và trace |
| NFR-SUB-02 | Bài đã xác nhận không bị mất | Record loss, RPO, RTO | REC-SUB-02 | Hash, audit và recovery report |
| NFR-SEC-03 | Không đọc được bài của người khác | Unauthorized access result | SEC-SUB-03 | API response và audit log |
| NFR-UX-04 | Người học hoàn thành ghi danh chính xác | Task success, time, error | UX-ENROLL-04 | Observation sheet |

### 17.1. Quản lý thay đổi

Khi ngưỡng hoặc môi trường thay đổi:

- Ghi phiên bản yêu cầu.
- Xác định test bị ảnh hưởng.
- Xem xét baseline cũ có còn so sánh được không.
- Lưu lý do thay đổi và người phê duyệt.
- Không âm thầm sửa ngưỡng sau khi test thất bại.

## 18. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng từ nhanh, ổn định, an toàn làm tiêu chí cuối | Không có cách PASS/FAIL thống nhất | Chuyển thành kịch bản và chỉ số |
| Chỉ đo latency trung bình | Che khuất request chậm ở đuôi | Dùng percentile và timeout |
| Không ghi tải và dữ liệu | Kết quả không tái lập hoặc không đại diện | Ghi workload và dataset |
| Không xác định mẫu số error rate | Các nhóm báo cáo khác nhau | Định nghĩa request nào được tính |
| Dùng health check thay cho trải nghiệm | Process healthy nhưng chức năng hỏng | Dùng synthetic transaction |
| Chỉ đo response 202 | Job nền có thể không hoàn tất | Đo trạng thái và throughput xử lý |
| Chỉ kiểm tra process phục hồi | Dữ liệu có thể vẫn sai hoặc thiếu | Kiểm tra chức năng và dữ liệu sau phục hồi |
| Đặt ngưỡng tùy tiện | Tiêu chí không phản ánh nhu cầu | Lấy quyết định từ chủ sở hữu và dữ liệu |
| Chỉ đo tốc độ thao tác UI | Có thể tăng lỗi người dùng | Đo cả tỷ lệ hoàn thành đúng |
| Dùng schema scan thay cho test bảo mật | Bỏ sót lỗi quyền và hành vi | Kết hợp test truy cập và đánh giá bảo mật |
| Chỉ tối ưu một thuộc tính | Gây suy giảm chất lượng khác | Đặt tiêu chí đa chiều và ưu tiên |
| Sửa ngưỡng sau khi test đỏ mà không có quyết định | Che giấu regression | Quản lý thay đổi và phê duyệt |

## 19. Quy trình chuyển yêu cầu chất lượng thành test

1. Thu thập phát biểu chất lượng từ yêu cầu, người dùng và vận hành.
2. Xác định thuộc tính chất lượng và chức năng chịu ảnh hưởng.
3. Làm rõ nguồn kích hoạt, tải, dữ liệu và môi trường.
4. Xác định phản hồi hoặc trạng thái cần bảo đảm.
5. Chọn chỉ số có đơn vị và cách tính rõ.
6. Xác định ngưỡng, cửa sổ, cỡ mẫu và ngoại lệ.
7. Xác nhận ngưỡng với chủ sở hữu.
8. Thiết kế test và nguồn thu thập bằng chứng.
9. Xác định điều kiện PASS/FAIL và tiêu chí dừng an toàn.
10. Chạy thử để kiểm tra chất lượng phép đo.
11. Lưu baseline, phiên bản, cấu hình và kết quả.
12. Rà soát lại khi tải, kiến trúc, dữ liệu hoặc nhu cầu thay đổi.

## 20. Checklist rà soát yêu cầu phi chức năng

- [ ] Yêu cầu mô tả một thuộc tính chất lượng và phạm vi cụ thể.
- [ ] Phát biểu mơ hồ đã được chuyển thành kịch bản có ngữ cảnh.
- [ ] Nguồn kích hoạt và hành vi cần quan sát được xác định.
- [ ] Môi trường, cấu hình và dữ liệu đo được ghi rõ.
- [ ] Workload hoặc nhóm người dùng được mô tả đủ chi tiết.
- [ ] Chỉ số có đơn vị và cách tính rõ ràng.
- [ ] Percentile, mẫu số và cửa sổ đo phù hợp.
- [ ] Ngưỡng được chủ sở hữu xác nhận hoặc được đánh dấu là đề xuất.
- [ ] Điều kiện PASS/FAIL không mâu thuẫn và có thể tái lập.
- [ ] Lỗi nghiệp vụ hợp lệ được phân biệt với lỗi kỹ thuật.
- [ ] Các thuộc tính chất lượng xung đột đã được xem xét.
- [ ] Có bằng chứng và nguồn dữ liệu đo đáng tin cậy.
- [ ] Test có thể phát hiện hành vi sai dù metric tổng thể vẫn đạt.
- [ ] Rủi ro phục hồi và tính toàn vẹn dữ liệu được kiểm tra khi liên quan.
- [ ] Bảo mật và quyền riêng tư được đưa vào tiêu chí phù hợp.
- [ ] Yêu cầu, test, metric và kết quả có liên kết truy vết.
- [ ] Giả định, ngoại lệ và quyết định chấp nhận rủi ro được ghi rõ.
- [ ] Ngưỡng và baseline có phiên bản để quản lý thay đổi.

## Kết luận

Yêu cầu chất lượng chỉ trở thành tiêu chí kiểm thử khi nêu rõ phạm vi, ngữ cảnh, tải, phản hồi, chỉ số, ngưỡng và cách thu thập bằng chứng. Hãy phân rã các từ như nhanh, ổn định, an toàn và dễ sử dụng thành những kịch bản cụ thể; chọn chỉ số phù hợp; xác định đơn vị, mẫu số, percentile và cửa sổ đo; rồi xác nhận ngưỡng với chủ sở hữu. Một yêu cầu phi chức năng tốt không chỉ cho biết hệ thống cần đạt điều gì mà còn cho phép nhóm khác tái lập phép đo và giải thích kết quả. Truy vết từ mục tiêu đến test và bằng chứng giúp duy trì tiêu chí khi sản phẩm, tải và kiến trúc thay đổi.
