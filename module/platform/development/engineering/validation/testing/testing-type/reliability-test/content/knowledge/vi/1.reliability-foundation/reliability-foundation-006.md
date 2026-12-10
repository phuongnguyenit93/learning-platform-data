# Phân biệt reliability testing với kiểm thử tải, bảo mật và chaos engineering

Reliability testing (kiểm thử độ tin cậy) đánh giá liệu một hệ thống có tiếp tục cung cấp dịch vụ đúng mức đã cam kết trong điều kiện vận hành bình thường, tải biến động, lỗi thành phần và quá trình phục hồi hay không. Mục tiêu là xác minh các thuộc tính người dùng thực sự phụ thuộc vào: dịch vụ có sẵn, phản hồi đủ nhanh, xử lý dữ liệu chính xác, chịu được sự cố và khôi phục trong giới hạn cho phép.

Kiểm thử tải, kiểm thử bảo mật và chaos engineering đều có thể cung cấp bằng chứng cho độ tin cậy. Tuy nhiên, mỗi hoạt động trả lời một câu hỏi khác nhau. Phân biệt đúng giúp chọn kịch bản, chỉ số và tiêu chí đạt phù hợp, thay vì dùng một bài kiểm thử tải hoặc một lần ngắt dịch vụ để kết luận toàn hệ thống đáng tin cậy.

## 1. Reliability testing kiểm tra điều gì?

Độ tin cậy là khả năng hệ thống thực hiện chức năng cần thiết một cách nhất quán trong khoảng thời gian và điều kiện đã xác định. Trong thực tế, một hệ thống đáng tin cậy cần đáp ứng nhiều thuộc tính liên quan:

- **Availability (tính sẵn sàng):** người dùng có thể sử dụng chức năng khi cần.
- **Correctness (tính đúng đắn):** hệ thống trả về kết quả đúng, áp dụng đúng quy tắc nghiệp vụ và không làm sai lệch dữ liệu.
- **Performance under conditions (hiệu năng trong điều kiện xác định):** độ trễ và thông lượng vẫn nằm trong giới hạn chấp nhận được.
- **Resilience (khả năng chống chịu):** hệ thống có thể tiếp tục hoạt động hoặc suy giảm có kiểm soát khi một phần bị lỗi.
- **Recoverability (khả năng khôi phục):** dịch vụ và dữ liệu có thể được phục hồi trong mục tiêu RTO/RPO.
- **Durability and consistency (độ bền và tính nhất quán dữ liệu):** dữ liệu đã xác nhận được lưu giữ và các bản sao hoặc thành phần liên quan hội tụ theo quy tắc đã thiết kế.

Không phải mọi hệ thống đều cần cùng một mức độ cho từng thuộc tính. Hãy bắt đầu từ hành trình người dùng và cam kết dịch vụ, sau đó xác định thuộc tính nào có ý nghĩa với chức năng đó. Ví dụ, với thanh toán, việc trả về HTTP 200 nhưng tạo hai giao dịch cho một yêu cầu vẫn là lỗi nghiêm trọng. Với trang tra cứu công khai, một số chức năng phụ có thể được phép tạm thời suy giảm nếu chức năng chính vẫn dùng được.

Reliability testing là hoạt động kiểm chứng các mục tiêu độ tin cậy bằng những điều kiện và bằng chứng có thể quan sát. Nó có thể bao gồm kiểm thử chạy dài hạn, kiểm thử quá tải, mô phỏng lỗi phụ thuộc, failover, phục hồi bản sao lưu và kiểm tra tính nhất quán dữ liệu.

## 2. SLI và SLO biến kỳ vọng thành tiêu chí kiểm thử

Muốn kết luận một kịch bản đạt hay không, nhóm cần xác định cách đo trước khi chạy.

- **SLI (Service Level Indicator):** chỉ số đo một khía cạnh của dịch vụ, chẳng hạn tỷ lệ yêu cầu thành công, độ trễ p95, tỷ lệ lỗi, độ mới của dữ liệu hoặc thời gian khôi phục.
- **SLO (Service Level Objective):** mục tiêu định lượng cho một SLI trong một cửa sổ thời gian cụ thể.
- **SLA (Service Level Agreement):** cam kết dịch vụ mang tính thỏa thuận với khách hàng hoặc bên sử dụng. SLO thường là mục tiêu vận hành nội bộ để quản lý việc đáp ứng cam kết; SLA có thể quy định hệ quả khi không đạt.

Ví dụ minh họa cho một API đặt hàng:

| SLI | Cách đo | SLO minh họa |
|---|---|---|
| Tỷ lệ yêu cầu hợp lệ thành công | Số yêu cầu hợp lệ hoàn tất đúng / tổng yêu cầu hợp lệ | Ít nhất 99,9% trong cửa sổ 30 ngày |
| Độ trễ | Phân vị p95 của thời gian phản hồi | p95 không quá 300 ms trong giờ cao điểm |
| Tính đúng đắn đơn hàng | Số đơn được tạo đúng một lần và đúng tổng tiền | Không có đơn trùng hoặc sai tổng tiền trong tập kiểm thử |
| Thời gian khôi phục | Thời gian từ lúc sự cố bắt đầu đến khi chức năng nghiệp vụ phục hồi | Không quá 15 phút |
| Mất dữ liệu | Khoảng thời gian dữ liệu đã xác nhận nhưng không thể khôi phục | Không quá 5 phút |

Các con số trên chỉ nhằm minh họa cách viết mục tiêu. Dự án phải thay bằng yêu cầu nghiệp vụ, kiến trúc, mức rủi ro và cam kết thực tế. Với SLI dạng tỷ lệ, cần định nghĩa rõ mẫu số: có tính yêu cầu bị người dùng hủy, request không hợp lệ hoặc lỗi do phía khách hàng hay không? Với độ trễ, cần ghi rõ phân vị, phạm vi endpoint, cửa sổ đo và cách xử lý request timeout.

Một SLO cũng cần gắn với hành trình quan trọng. Nếu chỉ đo tình trạng tiến trình hoặc số lần máy chủ phản hồi, nhóm có thể bỏ sót trường hợp dịch vụ vẫn “up” nhưng người dùng không thể hoàn tất thanh toán. Vì vậy, nên đo từ góc nhìn người dùng hoặc qua synthetic transaction, đồng thời đối chiếu với metric, log và trace ở bên trong hệ thống.

Khi SLO được đặt trong một cửa sổ thời gian, phần mức lỗi hoặc thời gian gián đoạn được phép còn lại thường được gọi là **error budget**. Kiểm thử độ tin cậy có thể dùng mục tiêu và ngân sách này để đánh giá mức rủi ro của thay đổi, nhưng một lần chạy kiểm thử ngắn không tự chứng minh SLO dài hạn đã đạt trong thực tế.

## 3. Reliability testing khác các hoạt động liên quan như thế nào?

| Hoạt động | Câu hỏi chính | Trọng tâm thường đo | Quan hệ với độ tin cậy |
|---|---|---|---|
| Reliability testing | Dịch vụ có duy trì đúng hành vi và phục hồi theo mục tiêu trong các điều kiện đã định không? | SLI/SLO, lỗi, tính đúng đắn, failover, RTO/RPO, độ ổn định theo thời gian | Đánh giá kết quả độ tin cậy trên nhiều điều kiện |
| Load testing | Hệ thống xử lý tải dự kiến hoặc tải tăng cao với hiệu năng nào? | Throughput, latency, CPU, memory, queue depth, saturation | Cho biết năng lực và điểm suy giảm; là một nguồn bằng chứng cho độ tin cậy |
| Security testing | Hệ thống có chống được việc truy cập, khai thác hoặc thao tác trái phép không? | Lỗ hổng, quyền truy cập, tính bí mật, toàn vẹn và khả năng chống tấn công | Bảo vệ các thuộc tính có thể ảnh hưởng đến độ tin cậy; có phần giao nhau nhưng mục tiêu riêng |
| Chaos engineering | Các giả thuyết về hành vi khi có gián đoạn có đúng trong điều kiện thực nghiệm không? | Hành vi khi tiêm lỗi, mức ảnh hưởng, phát hiện, giới hạn lan truyền, phục hồi | Một phương pháp thực nghiệm có kiểm soát để khám phá điểm yếu về độ tin cậy |

### 3.1. So với kiểm thử tải (load testing)

Load testing tập trung vào phản ứng của hệ thống khi có một mức tải xác định. Các dạng thường gặp gồm:

- **Load test:** chạy ở tải dự kiến hoặc tải cao điểm để xác minh hiệu năng.
- **Stress test:** tăng tải vượt ngưỡng dự kiến để tìm giới hạn và cách hệ thống suy giảm.
- **Spike test:** thay đổi tải đột ngột để kiểm tra khả năng thích ứng.
- **Soak test (endurance test):** duy trì tải trong thời gian dài để phát hiện vấn đề tích lũy như rò rỉ bộ nhớ, cạn connection pool hoặc tăng dần độ sâu hàng đợi.

Load test có thể cho thấy API vẫn đáp ứng ở 2.000 request/giây, nhưng chưa chứng minh được hệ thống xử lý đúng khi database mất kết nối, một node bị dừng hoặc dữ liệu cần được khôi phục. Ngược lại, reliability testing có thể dùng cùng một mức tải để kiểm tra liệu dịch vụ vẫn đáp ứng SLO khi một dependency chậm hoặc khi một instance bị failover.

Soak test là ví dụ về vùng giao nhau: nó thường được xếp vào nhóm kiểm thử hiệu năng, nhưng kết quả cũng cung cấp bằng chứng về độ ổn định dài hạn. Tên loại kiểm thử không quan trọng bằng mục tiêu, điều kiện và tiêu chí đạt được ghi trong kế hoạch.

### 3.2. So với kiểm thử bảo mật (security testing)

Security testing đánh giá hệ thống trước các mối đe dọa và hành vi trái phép. Nó có thể kiểm tra xác thực, phân quyền, quản lý bí mật, lỗ hổng đầu vào, mã hóa, phân tách tenant và khả năng chống tấn công từ chối dịch vụ.

Độ tin cậy và bảo mật giao nhau ở một số thuộc tính:

- Tấn công từ chối dịch vụ có thể làm giảm availability.
- Quyền truy cập sai có thể làm dữ liệu bị sửa hoặc xóa, ảnh hưởng integrity và recoverability.
- Lỗi xác thực hoặc quản lý chứng thư có thể khiến dịch vụ hợp lệ không thể kết nối dependency.
- Cơ chế bảo vệ quá tải có thể làm dịch vụ từ chối cả người dùng hợp lệ nếu cấu hình sai.

Tuy nhiên, một hệ thống chịu tải tốt không có nghĩa là an toàn trước truy cập trái phép. Tương tự, việc kiểm thử bảo mật không thay thế kiểm thử failover hoặc phục hồi dữ liệu. Kế hoạch reliability nên phối hợp với kế hoạch security ở các tình huống có ảnh hưởng đến availability, integrity và khả năng phục hồi, đồng thời giữ tiêu chí bảo mật riêng.

### 3.3. So với chaos engineering

Chaos engineering là cách kiểm tra giả thuyết về hành vi hệ thống bằng cách chủ động tạo ra gián đoạn có kiểm soát. Một thí nghiệm thường có các thành phần:

1. Xác định trạng thái ổn định cần quan sát, ví dụ tỷ lệ hoàn tất đơn hàng và độ trễ p95.
2. Đưa ra giả thuyết có thể kiểm chứng, ví dụ: “Nếu một instance của dịch vụ tồn kho dừng, người dùng vẫn có thể đặt hàng trong SLO”.
3. Giới hạn phạm vi tác động và điều kiện dừng.
4. Tiêm một lỗi có kiểm soát.
5. Quan sát metric, log, trace và hành vi nghiệp vụ.
6. Khôi phục môi trường, phân tích kết quả và chuyển phát hiện thành cải tiến.

**Fault injection (tiêm lỗi)** là kỹ thuật tạo lỗi như timeout, mất kết nối, phản hồi lỗi, độ trễ hoặc dừng tiến trình. Một bài fault injection đơn lẻ chưa nhất thiết là chaos engineering đầy đủ. Chaos engineering bổ sung giả thuyết, trạng thái ổn định, kiểm soát phạm vi, quan sát và học hỏi từ kết quả.

Reliability testing có thể dùng fault injection hoặc một thí nghiệm chaos để xác minh mục tiêu độ tin cậy. Nhưng hai khái niệm không đồng nghĩa: reliability testing là phạm vi đánh giá rộng hơn, còn chaos engineering là một phương pháp thực nghiệm cụ thể. Có thể kiểm thử độ tin cậy bằng kiểm tra khôi phục backup, soak test hoặc kiểm tra tính nhất quán mà không cần chạy chaos experiment.

## 4. Những nhóm kịch bản thường dùng trong reliability testing

Một bộ kịch bản tốt bao phủ cả trước, trong và sau sự cố. Các nhóm dưới đây nên được chọn theo kiến trúc và rủi ro thực tế.

### 4.1. Lỗi dependency và dịch vụ bên ngoài

Ví dụ: dịch vụ thanh toán, database, cache, message broker hoặc API của nhà cung cấp bị timeout, trả lỗi hoặc mất kết nối.

Cần kiểm tra:

- Timeout có giới hạn rõ ràng và phù hợp với ngân sách độ trễ đầu cuối không?
- Retry có giới hạn số lần, có backoff và jitter, tránh tạo retry storm không?
- Circuit breaker có ngắt lời gọi khi dependency lỗi kéo dài và cho phép thử lại có kiểm soát không?
- Chức năng có thể suy giảm an toàn không? Ví dụ hiển thị trạng thái đang xử lý thay vì xác nhận thanh toán thành công khi chưa có kết quả.
- Yêu cầu có idempotency key hoặc cơ chế tương đương để retry không tạo giao dịch trùng không?
- Khi dependency phục hồi, hàng đợi và request tồn đọng có được xử lý mà không gây quá tải lần nữa không?

Tiêu chí đạt phải gắn với hành vi nghiệp vụ. Chẳng hạn, khi cổng thanh toán timeout, hệ thống có thể trả trạng thái “chưa xác định” và cho phép truy vấn lại kết quả. Hệ thống không được tự suy diễn rằng thanh toán thất bại rồi tạo giao dịch mới, cũng không được báo thành công khi chưa có xác nhận.

### 4.2. Quá tải và suy giảm có kiểm soát

Quá tải xảy ra khi nhu cầu vượt khả năng xử lý của một hoặc nhiều thành phần. Tăng số lượng request chỉ là một cách tạo tải; nhóm cũng nên quan sát CPU, bộ nhớ, connection pool, thread pool, giới hạn file descriptor, queue depth và tốc độ tiêu thụ hàng đợi.

Cần kiểm tra:

- Hệ thống có phát hiện saturation trước khi toàn bộ dịch vụ mất khả năng phản hồi không?
- Backpressure, rate limit hoặc load shedding có bảo vệ thành phần cốt lõi không?
- Chức năng ưu tiên cao có tiếp tục hoạt động khi chức năng phụ bị giới hạn không?
- Request bị từ chối có trả lỗi rõ ràng và có thể thử lại an toàn không?
- Khi tải giảm, hệ thống có trở lại trạng thái ổn định hay bị backlog kéo dài?
- Retry từ client và worker có làm đỉnh tải thứ hai sau khi hệ thống bắt đầu phục hồi không?

Không nên chỉ đánh giá bằng việc máy chủ không bị dừng. Một hệ thống từ chối có kiểm soát một phần request có thể đáng tin cậy hơn hệ thống cố nhận mọi request rồi làm mất dữ liệu hoặc treo toàn bộ chức năng.

### 4.3. Chạy dài hạn (soak/endurance)

Kịch bản chạy dài hạn giữ tải và điều kiện môi trường trong một khoảng thời gian đủ để bộc lộ vấn đề tích lũy. Thời lượng phải dựa trên chu kỳ vận hành, tốc độ tăng trưởng tài nguyên và mức rủi ro; chạy vài phút thường không đủ để kết luận về hành vi sau nhiều giờ hoặc nhiều ngày.

Theo dõi xu hướng thay vì chỉ nhìn giá trị tại thời điểm cuối:

- Bộ nhớ, heap và số lượng đối tượng có tăng liên tục không?
- Connection hoặc thread có bị rò rỉ hay không được giải phóng không?
- Queue depth có tăng dù throughput đầu vào và đầu ra gần cân bằng không?
- Tỷ lệ lỗi và latency có xấu dần theo thời gian không?
- Token, session, chứng thư, cache entry hoặc lease hết hạn có làm phát sinh lỗi theo chu kỳ không?
- Log, file tạm hoặc dữ liệu telemetry có làm đầy dung lượng không?

Cần lưu baseline, metric theo thời gian, tải đầu vào, cấu hình và các sự kiện xảy ra trong suốt lần chạy. Nếu chỉ chụp một ảnh metric ở cuối, nhóm khó xác định vấn đề bắt đầu lúc nào và có liên quan đến thay đổi tải hay không.

### 4.4. Failover và chuyển đổi dự phòng

Failover xác minh hệ thống có chuyển từ thành phần đang lỗi sang thành phần dự phòng theo thiết kế hay không. Đối tượng có thể là instance ứng dụng, node, availability zone, database primary hoặc tuyến mạng.

Kịch bản cần xác định trước:

- Lỗi nào kích hoạt failover và cơ chế phát hiện mất bao lâu?
- Có gián đoạn trong lúc bầu chọn hoặc chuyển quyền sở hữu không?
- Client có kết nối lại và tiếp tục request an toàn không?
- Có nguy cơ split-brain, hai primary cùng ghi hoặc mất thứ tự xử lý không?
- Dữ liệu giữa primary và replica có độ trễ bao nhiêu tại thời điểm chuyển đổi?
- Sau failover, hệ thống có đáp ứng SLI/SLO và có thể failback an toàn không?

Failover thành công không chỉ có nghĩa là một node mới đã hoạt động. Cần kiểm tra các giao dịch đang xử lý, dữ liệu đã xác nhận, tính nhất quán sau chuyển đổi và hành trình người dùng quan trọng.

### 4.5. Tính nhất quán và toàn vẹn dữ liệu

Sự cố phân tán có thể tạo ra ghi trùng, ghi thiếu, sai thứ tự, cập nhật một phần hoặc dữ liệu giữa các bản sao tạm thời khác nhau. Kịch bản cần kiểm tra cả dữ liệu tức thời và trạng thái sau khi hệ thống hội tụ.

Ví dụ với luồng đặt hàng:

- Một request được gửi lại nhiều lần do client không nhận được phản hồi.
- Worker nhận cùng một message nhiều lần sau khi timeout hoặc khởi động lại.
- Message đến sai thứ tự hoặc bị xử lý sau một message cập nhật mới hơn.
- Một giao dịch thành công ở database nhưng bước phát message thất bại.
- Replica chậm đồng bộ trong lúc failover.
- Tiến trình phục hồi chạy lại một batch đã xử lý một phần.

Xác định các **invariant (điều kiện bất biến nghiệp vụ)** để đối chiếu, chẳng hạn: một idempotency key chỉ tạo tối đa một đơn; tổng tiền đơn bằng tổng các dòng hàng và thuế; số dư không âm; mọi giao dịch đã xác nhận đều có dấu vết đối soát. Với eventual consistency, ghi rõ thời gian hội tụ cho phép và trạng thái cuối cùng phải đạt. “Dữ liệu sẽ tự đồng bộ” không phải tiêu chí đạt nếu không có giới hạn thời gian hoặc cách chứng minh.

### 4.6. Phục hồi sau sự cố và backup/restore

Kiểm thử phục hồi xác minh tổ chức có thể đưa chức năng và dữ liệu trở lại trạng thái chấp nhận được sau sự cố. Nên thực hiện restore trên môi trường phù hợp, kiểm tra bản backup có thể đọc và dùng được, xác minh quyền truy cập, cấu hình, khóa mã hóa, thứ tự khôi phục dependency và các bước đối soát.

Phải đo thời gian thực tế và mức mất dữ liệu thực tế để so với RTO/RPO. Một bản backup tạo thành công chưa chứng minh rằng có thể phục hồi từ bản backup đó. Cần thực hiện restore và xác minh dữ liệu sau phục hồi bằng kiểm tra kỹ thuật lẫn kiểm tra nghiệp vụ.

## 5. Hiểu và đo RTO/RPO

**RTO (Recovery Time Objective)** là khoảng thời gian gián đoạn tối đa mà nghiệp vụ chấp nhận trước khi dịch vụ cần được khôi phục. Trong kiểm thử, nhóm phải thống nhất mốc bắt đầu đo, ví dụ thời điểm sự cố bắt đầu gây ảnh hưởng, và mốc kết thúc, ví dụ hành trình nghiệp vụ quan trọng đã hoạt động ổn định trở lại.

**RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng khoảng thời gian giữa thời điểm sự cố và điểm dữ liệu gần nhất có thể khôi phục. RPO 5 phút nghĩa là nghiệp vụ chấp nhận tối đa khoảng 5 phút dữ liệu trước sự cố không thể phục hồi theo định nghĩa đã thống nhất. RPO bằng 0 yêu cầu không mất dữ liệu đã thuộc phạm vi cam kết.

| Thuộc tính | Câu hỏi cần trả lời | Bằng chứng kiểm thử |
|---|---|---|
| RTO | Mất bao lâu để chức năng nghiệp vụ hoạt động trở lại? | Timestamp sự cố, phát hiện, bắt đầu khôi phục, hoàn tất failover/restore và xác minh giao dịch đầu tiên thành công |
| RPO | Có thể mất bao nhiêu dữ liệu đã được ghi nhận trước sự cố? | Mốc giao dịch cuối cùng trước sự cố, log/offset/LSN hoặc checkpoint phục hồi, kết quả đối soát giao dịch bị thiếu |

Ví dụ: một dịch vụ có RTO mục tiêu 15 phút và RPO mục tiêu 5 phút. Khi thử phục hồi, nhóm ghi lại thời điểm lỗi bắt đầu, thời điểm người trực nhận cảnh báo, thời điểm database được phục hồi, thời điểm API và hành trình đặt hàng hoạt động ổn định. Sau đó, nhóm so sánh các giao dịch đã xác nhận trước sự cố với dữ liệu sau phục hồi để xác định khoảng dữ liệu thiếu. Nếu dịch vụ hoạt động lại sau 10 phút nhưng mất 12 phút dữ liệu, RTO đạt còn RPO không đạt.

Không nhầm RTO với thời gian máy chủ khởi động, cũng không nhầm RPO với thời gian backup chạy. RTO/RPO phải phản ánh khả năng phục hồi của nghiệp vụ và dữ liệu. Nếu dịch vụ trả lời được health check nhưng người dùng chưa thể đọc đơn hàng hoặc hoàn tất thanh toán, chức năng nghiệp vụ chưa được xem là phục hồi.

## 6. Thiết kế một kịch bản reliability test có thể kiểm chứng

Mỗi kịch bản nên mô tả mục tiêu, giả thuyết, điều kiện ban đầu, cách tạo lỗi, phạm vi ảnh hưởng, chỉ số quan sát, tiêu chí đạt và cách dừng/khôi phục. Có thể dùng trình tự sau:

1. **Chọn hành trình quan trọng:** ví dụ tạo đơn, thanh toán, tra cứu số dư hoặc xử lý một message.
2. **Gắn mục tiêu:** xác định SLI/SLO liên quan và các invariant dữ liệu.
3. **Thiết lập baseline:** chạy luồng bình thường, ghi nhận tải, latency, tỷ lệ thành công và trạng thái dữ liệu.
4. **Chọn một điều kiện lỗi:** ví dụ dependency timeout, một instance dừng, queue tăng nhanh hoặc database failover.
5. **Giới hạn phạm vi và đặt điều kiện dừng:** xác định môi trường, tenant, tỷ lệ traffic, thời lượng, ngưỡng lỗi và người có quyền dừng.
6. **Tạo lỗi và quan sát:** ghi nhận metric, log, trace, alert, hành vi client và kết quả nghiệp vụ.
7. **Khôi phục và xác minh:** bỏ lỗi, xử lý backlog, kiểm tra failback nếu có, đối soát dữ liệu và đo RTO/RPO.
8. **Lưu bằng chứng và hành động tiếp theo:** ghi lại cấu hình, phiên bản, timestamp, kết quả, sai lệch và biện pháp khắc phục.

Ví dụ dưới đây minh họa cấu trúc một kịch bản. Các giá trị cần được thay theo môi trường và SLO đã phê duyệt.

```yaml
scenario: payment-dependency-timeout
objective: Verify order flow remains safe when payment provider is slow
hypothesis: >
  When the payment provider times out, the order service does not
  create duplicate charges and reports an explicit pending state.
preconditions:
  - Test environment uses a payment-provider simulator
  - Baseline order success rate and latency are recorded
injection:
  fault: latency-and-timeout
  target: payment-provider
  duration: 5m
  affected_traffic: 10%
observations:
  - order_success_rate
  - payment_timeout_rate
  - request_latency_p95
  - retry_count
  - pending_payment_count
  - duplicate_charge_count
acceptance:
  - No duplicate charge is created for the same idempotency key
  - Unconfirmed payments are not reported as successful
  - Pending orders can be reconciled after the provider recovers
  - User-facing behavior remains within the approved degraded-mode objective
stop_conditions:
  - Error rate exceeds the agreed safety threshold
  - Duplicate charge is detected
  - Test traffic affects unrelated tenants
recovery:
  - Remove injected latency and timeout
  - Reconcile pending payment attempts
  - Verify order and payment records
evidence:
  - Metrics, logs, traces, timestamps, and reconciliation output
```

Một kịch bản tốt phải có kết quả quan sát được. “Hệ thống chịu được lỗi” là mô tả quá mơ hồ. “Khi payment provider timeout trong 5 phút, cùng một idempotency key không tạo quá một khoản thu; đơn chưa có xác nhận được giữ ở trạng thái pending; sau khi provider phục hồi, đối soát hoàn tất trong giới hạn đã định” là giả thuyết có thể kiểm tra.

## 7. Đọc kết quả và xác định phạm vi kết luận

Khi kết thúc một lần chạy, hãy đánh giá kết quả theo từng mục tiêu:

- **SLI/SLO:** chỉ số có nằm trong ngưỡng trong suốt khoảng đo được yêu cầu không? Có cần đánh giá cả thời gian suy giảm và thời gian phục hồi không?
- **Hành vi nghiệp vụ:** giao dịch có đúng, không trùng, không mất và có thể đối soát không?
- **Cơ chế bảo vệ:** timeout, retry, circuit breaker, rate limit, backpressure và failover có hoạt động theo thiết kế không?
- **Phát hiện sự cố:** cảnh báo có được kích hoạt, định tuyến đến đúng người và cung cấp đủ thông tin để xử lý không?
- **Khả năng phục hồi:** thời gian thực tế và dữ liệu bị mất có nằm trong RTO/RPO không?
- **Độ lặp lại:** kết quả có ổn định qua nhiều lần chạy và với cấu hình/tải đại diện không?

Bằng chứng nên kết hợp nhiều nguồn: dashboard metric, log có correlation ID, distributed trace, sự kiện của nền tảng, kết quả truy vấn đối soát và timestamp của thao tác vận hành. Chỉ có ảnh chụp dashboard hoặc dòng “test passed” thường không đủ để chứng minh dữ liệu không bị mất hoặc không có giao dịch trùng.

Kết luận cần giới hạn theo phạm vi đã thử. Ví dụ, nếu chỉ thử dừng một instance trong môi trường staging với 10% traffic, kết quả không chứng minh được khả năng chịu lỗi của toàn bộ vùng triển khai hoặc hành vi dưới tải cực đại. Ghi rõ phiên bản, topology, dữ liệu thử, mức tải, loại lỗi, thời lượng và giới hạn môi trường để người đọc hiểu kết quả áp dụng đến đâu.

## 8. Những nhầm lẫn thường gặp

- **Chỉ đo uptime:** tiến trình còn sống không đồng nghĩa người dùng hoàn tất được nghiệp vụ hoặc dữ liệu chính xác.
- **Dùng load test thay cho reliability test:** đạt throughput mục tiêu không chứng minh được failover, phục hồi hay xử lý lỗi dependency.
- **Gọi mọi fault injection là chaos engineering:** tiêm lỗi cần đi cùng giả thuyết, giới hạn tác động, quan sát và tiêu chí kết luận mới tạo thành một thí nghiệm chaos có ý nghĩa.
- **Chỉ kiểm tra failover đã kích hoạt:** cần xác minh request đang xử lý, dữ liệu, tính nhất quán, thời gian gián đoạn và khả năng quay lại trạng thái ổn định.
- **Coi backup thành công là phục hồi thành công:** chỉ restore và kiểm tra dữ liệu mới chứng minh quy trình phục hồi hoạt động.
- **Không định nghĩa mốc thời gian RTO/RPO:** các nhóm có thể đưa ra số liệu khác nhau dù quan sát cùng một sự cố.
- **Không kiểm tra sau khi lỗi kết thúc:** backlog, retry storm, replica lag hoặc dữ liệu chưa đối soát có thể tiếp tục gây lỗi sau khi dependency đã hoạt động lại.
- **Kết luận vượt quá phạm vi thử:** một kịch bản đạt chỉ chứng minh điều kiện đã được kiểm tra, không bảo đảm mọi loại sự cố đều được xử lý.

## 9. Checklist trước khi kết thúc một đợt kiểm thử

- [ ] Hành trình nghiệp vụ và thành phần nằm trong phạm vi đã được xác định.
- [ ] SLI, SLO, cửa sổ đo và cách tính đã rõ ràng.
- [ ] Baseline, tải, phiên bản và cấu hình môi trường đã được ghi lại.
- [ ] Kịch bản có giả thuyết, điều kiện lỗi, phạm vi ảnh hưởng và tiêu chí đạt.
- [ ] Có ngưỡng dừng an toàn và cách khôi phục môi trường.
- [ ] Đã quan sát latency, error rate, saturation, queue và các tín hiệu nghiệp vụ phù hợp.
- [ ] Đã kiểm tra retry, timeout, failover hoặc degraded mode theo kịch bản.
- [ ] Đã xác minh invariant và đối soát dữ liệu sau khi lỗi kết thúc.
- [ ] Đã đo RTO/RPO khi kịch bản có yêu cầu phục hồi.
- [ ] Bằng chứng có timestamp và đủ liên kết giữa metric, log, trace và dữ liệu.
- [ ] Kết luận nêu rõ điều kiện đã thử, giới hạn và vấn đề cần xử lý.

## 10. Ghi nhớ

Reliability testing đánh giá khả năng hệ thống duy trì hành vi nghiệp vụ và phục hồi theo mục tiêu đã xác định. Load testing tập trung vào năng lực xử lý tải; security testing tập trung vào chống truy cập và hành vi trái phép; chaos engineering dùng thí nghiệm có kiểm soát để kiểm chứng giả thuyết về hành vi khi có lỗi. Chúng có thể bổ trợ lẫn nhau, nhưng cần giữ rõ mục tiêu và tiêu chí của từng hoạt động.

Một chương trình kiểm thử độ tin cậy có giá trị khi bắt đầu từ SLI/SLO và hành trình người dùng, bao phủ cả điều kiện bình thường lẫn lỗi, kiểm tra dữ liệu sau sự cố, đo RTO/RPO khi cần và lưu bằng chứng đủ để người khác tái hiện cũng như đánh giá kết luận.
