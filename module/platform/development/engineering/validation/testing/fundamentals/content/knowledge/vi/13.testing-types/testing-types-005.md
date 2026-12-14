# Kiểm thử độ tin cậy và khả năng duy trì hoặc khôi phục hoạt động

## 1. Một hệ thống “đang chạy” có thực sự đáng tin cậy?

Một ứng dụng đặt phòng họp có thể vượt qua các test chức năng: người dùng đăng nhập, tìm phòng, tạo booking và nhận xác nhận. Nhưng trong ngày họp quan trọng, một instance API bị dừng, database chuyển vùng, mạng chập chờn hoặc queue thông báo bị nghẽn. Người dùng có còn đặt được phòng không? Booking đã xác nhận có bị mất không? Dịch vụ phục hồi trong bao lâu? Khi hoạt động trở lại, dữ liệu có nhất quán không?

Đó là những câu hỏi về **độ tin cậy (reliability)** và **khả năng duy trì hoặc khôi phục hoạt động (resilience/recoverability)**. Kiểm thử không chỉ xem một thao tác có đúng trong điều kiện bình thường, mà còn đánh giá hệ thống duy trì dịch vụ, phản ứng trước lỗi, giới hạn tác động và trở lại trạng thái có thể sử dụng như thế nào.

Trong chương **Các loại kiểm thử** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài học này tập trung vào kiểm thử độ tin cậy và khả năng khôi phục. Người học sẽ biết xác định failure mode, mục tiêu phục hồi, thiết kế tình huống lỗi, kiểm tra backup/restore và failover, thu thập bằng chứng vận hành, cũng như đánh giá rủi ro còn lại.

Sau bài học, bạn có thể:

1. Phân biệt reliability, availability, resilience, fault tolerance, recoverability và durability.
2. Giải thích các chỉ số MTTF, MTBF, MTTR, RTO và RPO, đồng thời biết giới hạn của từng chỉ số.
3. Chuyển yêu cầu về tính sẵn sàng và phục hồi thành tiêu chí có thể đo hoặc quan sát.
4. Xác định failure mode và thiết kế kiểm thử theo mức ảnh hưởng, khả năng xảy ra và khả năng phát hiện.
5. Thực hiện hoặc lập kế hoạch kiểm thử soak/endurance, failover, recovery, backup/restore và fault injection trong môi trường được phép.
6. Kiểm tra tính toàn vẹn dữ liệu, hành vi retry, xử lý giao dịch dở dang và trạng thái sau phục hồi.
7. Báo cáo thời gian gián đoạn, dữ liệu bị ảnh hưởng, giới hạn kiểm thử và rủi ro còn lại.

**Tình huống xuyên suốt (giả định học tập):** hệ thống đặt phòng họp nội bộ gồm web UI, Booking API, database, message broker, Calendar Provider và Notification Worker. Các mục tiêu thời gian, tải và số liệu trong bài là ví dụ minh họa; dự án thực tế phải được chủ sở hữu nghiệp vụ và vận hành xác nhận.

## 2. Hiểu đúng các thuộc tính liên quan

### 2.1. Reliability — Độ tin cậy

**Độ tin cậy** là khả năng hệ thống thực hiện chức năng được yêu cầu trong những điều kiện đã xác định và trong một khoảng thời gian xác định. Nói cách khác, ta quan tâm hệ thống có tiếp tục cung cấp kết quả đúng và ổn định trong quá trình vận hành hay không.

Ví dụ:

- Booking API xử lý đúng các yêu cầu đặt phòng trong tải tham chiếu.
- Dữ liệu booking đã xác nhận không bị mất khi tiến trình ứng dụng khởi động lại.
- Worker không tạo thông báo trùng khi broker giao lại một event.
- Hệ thống không suy giảm liên tục sau nhiều giờ hoạt động.

Reliability không có nghĩa hệ thống không bao giờ gặp lỗi. Điều cần kiểm tra là **tần suất failure, tác động, khả năng phát hiện, khả năng tiếp tục phục vụ và phục hồi** theo mục tiêu đã thống nhất.

### 2.2. Availability — Tính sẵn sàng

**Availability** mô tả mức độ hệ thống sẵn sàng cung cấp dịch vụ khi cần. Một dịch vụ có thể đang chạy process nhưng vẫn không khả dụng nếu người dùng không thể hoàn thành thao tác quan trọng.

Ví dụ, API trả HTTP 200 cho health endpoint nhưng database không ghi được booking. Nếu tiêu chí availability được định nghĩa theo khả năng đặt phòng thành công, health endpoint đơn lẻ không đủ để kết luận dịch vụ sẵn sàng.

Cần định nghĩa:

- Dịch vụ nào được đo?
- Người dùng cần hoàn thành thao tác nào?
- Khoảng thời gian và cửa sổ đo là bao lâu?
- Downtime bao gồm những lỗi nào?
- Các lần bảo trì có được tính hay loại trừ?
- Có đo theo người dùng, request, transaction hay phút dịch vụ?

### 2.3. Resilience — Khả năng chống chịu và duy trì dịch vụ

**Resilience** là khả năng hệ thống chịu được gián đoạn hoặc điều kiện bất lợi, duy trì chức năng thiết yếu ở mức chấp nhận được, rồi thích nghi hoặc phục hồi.

Ví dụ:

- Calendar Provider tạm thời không phản hồi nhưng Booking API vẫn lưu booking nội bộ và ghi trạng thái đồng bộ đang chờ.
- Một worker dừng nhưng các worker còn lại tiếp tục xử lý queue.
- Một instance API bị lỗi, load balancer chuyển traffic sang instance khỏe.
- Dịch vụ giảm chức năng không thiết yếu để bảo vệ luồng đặt phòng cốt lõi.

Resilience thường bao gồm nhiều cơ chế: redundancy, failover, retry có giới hạn, circuit breaker, queue buffering, graceful degradation, backup và recovery.

### 2.4. Recoverability — Khả năng khôi phục

**Recoverability** là khả năng đưa hệ thống hoặc dữ liệu trở lại trạng thái hoạt động phù hợp sau sự cố. Kiểm thử recoverability xem:

- Có thể khởi động lại hoặc chuyển sang thành phần dự phòng không?
- Dữ liệu có được khôi phục đến điểm chấp nhận được không?
- Giao dịch đang xử lý dở được giải quyết thế nào?
- Người dùng có thể tiếp tục công việc mà không tạo dữ liệu trùng hoặc sai không?
- Thời gian khôi phục có đáp ứng RTO không?
- Mức mất dữ liệu có nằm trong RPO không?

### 2.5. Fault tolerance và durability

- **Fault tolerance — Khả năng chịu lỗi:** hệ thống tiếp tục cung cấp dịch vụ hoặc chức năng được định nghĩa khi một số lỗi xảy ra.
- **Durability — Tính bền vững dữ liệu:** dữ liệu đã được xác nhận ghi nhận vẫn được bảo toàn theo cam kết, kể cả khi có lỗi hoặc khởi động lại.

Ví dụ, nếu API trả trạng thái Confirmed, người dùng có thể kỳ vọng booking đã được lưu bền vững. Nếu process dừng ngay sau response và booking biến mất, đây là vấn đề về durability và contract của thao tác.

### 2.6. Maintainability khác recoverability

**Maintainability (khả năng bảo trì)** nói về mức dễ dàng phân tích, sửa đổi, kiểm thử và nâng cấp hệ thống. **Recoverability** tập trung vào việc khôi phục hoạt động hoặc dữ liệu sau lỗi.

Hai thuộc tính có liên quan: hệ thống dễ chẩn đoán và triển khai bản sửa có thể giảm thời gian phục hồi. Tuy nhiên, chúng không đồng nghĩa. Một ứng dụng dễ sửa vẫn có thể không có backup dùng được; một hệ thống có failover tự động vẫn có thể khó bảo trì.

### 2.7. Bảng so sánh

| Thuộc tính | Câu hỏi chính | Ví dụ bằng chứng |
| --- | --- | --- |
| Reliability | Hệ thống thực hiện đúng chức năng ổn định trong thời gian xác định không? | Failure rate, test chạy dài, kết quả giao dịch |
| Availability | Khi cần, người dùng có thể sử dụng dịch vụ không? | Successful transaction rate, uptime/downtime |
| Resilience | Khi một thành phần lỗi, hệ thống có duy trì chức năng thiết yếu không? | Fault injection, degraded-mode test |
| Recoverability | Sau sự cố, dịch vụ và dữ liệu có phục hồi trong mục tiêu không? | Recovery timeline, restore verification |
| Fault tolerance | Một lỗi đơn lẻ có làm ngừng chức năng quan trọng không? | Failover, redundancy test |
| Durability | Dữ liệu đã xác nhận có được giữ lại không? | Đối soát dữ liệu trước/sau restart hoặc restore |
| Maintainability | Có thể phân tích và thay đổi hệ thống hiệu quả không? | Review, thời gian chẩn đoán/sửa, chất lượng test |

## 3. Các chỉ số và mục tiêu phục hồi

### 3.1. MTTF, MTBF và MTTR

| Chỉ số | Diễn giải | Cách hiểu |
| --- | --- | --- |
| **MTTF — Mean Time To Failure** | Thời gian hoạt động trung bình đến khi xảy ra failure | Thường dùng cho thành phần hoặc đơn vị được xem là không sửa chữa trong mô hình đo |
| **MTBF — Mean Time Between Failures** | Thời gian trung bình giữa các failure của hệ thống có thể phục hồi | Cần định nghĩa cách tính thời gian hoạt động và failure |
| **MTTR — Mean Time To Repair/Recover** | Thời gian trung bình để sửa chữa hoặc khôi phục | Tổ chức phải nêu rõ mốc bắt đầu/kết thúc; Repair và Recovery có thể được định nghĩa khác nhau |

Không dùng các chỉ số này nếu chưa thống nhất cách đo. Ví dụ MTTR có thể bắt đầu từ lúc hệ thống phát sinh failure, lúc monitoring phát hiện, hay lúc đội vận hành xác nhận incident. Các cách tính khác nhau tạo ra số khác nhau.

### 3.2. Availability theo mô hình đơn giản

Trong mô hình đơn giản cho hệ thống có thể sửa chữa:

\[
Availability \approx \frac{MTBF}{MTBF + MTTR}
\]

Ví dụ giả định: MTBF là 1.000 giờ và MTTR là 1 giờ, availability xấp xỉ:

\[
\frac{1000}{1000+1} \approx 99{,}90\%
\]

Đây là phép tính minh họa, dựa trên giả định mô hình phù hợp và cách đo nhất quán. Availability thực tế còn chịu ảnh hưởng của bảo trì, phụ thuộc, lỗi từng phần, cửa sổ đo, redundancy và cách định nghĩa dịch vụ sẵn sàng.

### 3.3. RTO — Recovery Time Objective

**RTO** là khoảng thời gian mục tiêu tối đa để khôi phục dịch vụ sau gián đoạn theo định nghĩa đã thống nhất.

Ví dụ: sau khi Booking API hoặc database chính gặp sự cố nghiêm trọng, luồng đặt phòng cần hoạt động trở lại trong vòng 30 phút. RTO cần xác định:

- Thời điểm bắt đầu tính: sự cố xảy ra, được phát hiện hay được tuyên bố?
- Điểm kết thúc: process khởi động, health check thành công hay giao dịch người dùng hoàn tất?
- Dịch vụ nào cần khôi phục?
- Chức năng nào là thiết yếu?
- Có bao gồm thời gian phát hiện, quyết định và chuyển đổi không?

Một dashboard xanh chưa đủ nếu người dùng vẫn không thể đặt phòng.

### 3.4. RPO — Recovery Point Objective

**RPO** là mức mất dữ liệu tối đa có thể chấp nhận được, thường biểu diễn bằng khoảng thời gian dữ liệu có thể bị mất tính từ thời điểm sự cố.

Ví dụ: RPO 5 phút nghĩa là sau phục hồi, dữ liệu có thể thiếu tối đa lượng cập nhật tương ứng với khoảng 5 phút trước sự cố theo phương pháp đo đã thống nhất.

RPO không phải thời gian hệ thống phục hồi. RTO trả lời **“bao lâu dịch vụ hoạt động lại?”**; RPO trả lời **“có thể mất dữ liệu của khoảng thời gian nào?”**.

### 3.5. SLO, SLI và error budget

- **SLI (Service Level Indicator):** chỉ số đo dịch vụ, ví dụ tỷ lệ giao dịch đặt phòng thành công.
- **SLO (Service Level Objective):** mục tiêu nội bộ cho SLI trong cửa sổ đo, ví dụ 99,9% giao dịch đặt phòng thành công trong 30 ngày.
- **SLA (Service Level Agreement):** cam kết dịch vụ có tính thỏa thuận với khách hàng hoặc bên liên quan, có thể kèm hệ quả nếu không đạt.
- **Error budget:** phần lỗi/không sẵn sàng có thể xảy ra trong giới hạn SLO trước khi mục tiêu bị vi phạm.

Không nên nhầm SLO nội bộ với SLA hợp đồng. Test cần dùng đúng định nghĩa và cửa sổ đo.

### 3.6. Chuyển mục tiêu thành tiêu chí kiểm thử

Ví dụ mục tiêu giả định:

| Mục tiêu | Tiêu chí cần kiểm tra |
| --- | --- |
| RTO ≤ 30 phút | Từ mốc incident start đã thống nhất đến khi giao dịch đặt phòng thử nghiệm thành công không vượt 30 phút |
| RPO ≤ 5 phút | Sau restore/failover, đối chiếu các booking đã commit trước mốc sự cố; lượng mất dữ liệu không vượt phạm vi 5 phút theo cách đo đã duyệt |
| Availability SLO 99,9% | Tính successful transaction availability trong cửa sổ và theo định nghĩa SLI |
| Không mất booking Confirmed | Mọi booking được xác nhận trước sự cố vẫn tồn tại hoặc có trạng thái phục hồi được quy định |
| Queue không mất event đã xác nhận | Event đã được broker xác nhận theo contract có thể được xử lý hoặc đối soát sau phục hồi |

Ngưỡng phải được owner nghiệp vụ, kiến trúc và vận hành phê duyệt. Tester không tự đặt RTO/RPO hoặc SLO rồi dùng chúng làm tiêu chí bắt buộc.

## 4. Xác định failure mode trước khi thiết kế test

### 4.1. Failure mode là gì?

**Failure mode** mô tả cách một thành phần hoặc luồng có thể thất bại. Ví dụ:

- Process crash hoặc bị kill.
- Database mất kết nối hoặc chuyển sang read-only.
- Mạng bị phân đoạn hoặc độ trễ tăng.
- External provider timeout hoặc trả dữ liệu không hợp lệ.
- Queue backlog tăng, consumer dừng hoặc message bị giao lặp.
- Disk đầy, CPU/memory cạn hoặc connection pool bão hòa.
- Certificate hết hạn, token hết hạn hoặc DNS không phân giải.
- Dữ liệu bị hỏng, migration lỗi hoặc backup không dùng được.
- Một vùng hạ tầng không còn khả dụng.

### 4.2. Phân tích theo thành phần và tác động

| Thành phần | Failure mode | Tác động tiềm năng | Cách phát hiện |
| --- | --- | --- | --- |
| Booking API | Process crash | Không nhận request mới | Health check, request failure |
| Database | Primary unavailable | Không đọc/ghi booking | DB health, connection errors |
| Message broker | Queue unavailable | Event không được giao | Publish error, queue metrics |
| Notification Worker | Consumer crash | Thông báo bị trễ | Consumer lag, processing age |
| Calendar Provider | Timeout | Lịch ngoài chưa đồng bộ | Timeout/error rate, sync status |
| Network | Packet loss/partition | Giao tiếp không ổn định | Network telemetry, timeout |
| Storage | Disk full | Không ghi log hoặc dữ liệu | Disk utilization, write errors |
| Identity Provider | Outage | Người dùng không đăng nhập được | Authentication error rate |

Không phải failure mode nào cũng có cùng xác suất hoặc tác động. Hãy ưu tiên theo rủi ro, kiến trúc và lịch sử sự cố.

### 4.3. Failure, fault và error

Trong phân tích độ tin cậy, có thể phân biệt:

- **Fault:** nguyên nhân hoặc khiếm khuyết có khả năng tạo ra sai lệch, ví dụ một ổ đĩa hỏng.
- **Error:** trạng thái nội bộ không đúng, ví dụ dữ liệu trong bộ nhớ không nhất quán.
- **Failure:** dịch vụ biểu hiện không đáp ứng hành vi được yêu cầu, ví dụ người dùng không truy vấn được booking.

Một fault có thể tồn tại mà chưa tạo error; error có thể được phát hiện và sửa trước khi gây failure. Kiểm thử fault injection cố ý tạo một số điều kiện lỗi để đánh giá hệ thống có phát hiện, cô lập và phục hồi phù hợp không.

### 4.4. FMEA và ưu tiên rủi ro

FMEA (Failure Mode and Effects Analysis) là một cách phân tích failure mode, hậu quả và biện pháp kiểm soát. Nhóm có thể ghi:

- Failure mode.
- Effect — hậu quả.
- Cause — nguyên nhân có thể.
- Existing control — kiểm soát hiện có.
- Severity — mức nghiêm trọng.
- Occurrence — khả năng/tần suất xảy ra.
- Detection — khả năng phát hiện.
- Action/owner — hành động và người chịu trách nhiệm.

Một số quy trình dùng RPN (Risk Priority Number) từ các thang điểm. Điểm số này chỉ hỗ trợ ưu tiên tương đối, không phải xác suất khoa học chính xác. Rủi ro có hậu quả đặc biệt nghiêm trọng vẫn cần xem xét riêng, kể cả khi occurrence được đánh giá thấp.

## 5. Các loại kiểm thử độ tin cậy và phục hồi

### 5.1. Reliability/stability testing

Kiểm tra hệ thống thực hiện chức năng trong điều kiện vận hành đã xác định và không xuất hiện failure vượt tiêu chí.

Có thể bao gồm:

- Chạy workload đại diện trong một khoảng thời gian.
- Theo dõi error rate và successful transaction rate.
- Kiểm tra dữ liệu cuối và các invariant.
- Quan sát restart, connection pool, queue và resource.
- Đánh giá suy giảm theo thời gian.

### 5.2. Soak/endurance testing

**Soak test** hoặc **endurance test** chạy hệ thống trong thời gian dài với tải ổn định hoặc biến thiên theo kịch bản.

Mục tiêu thường là tìm:

- Memory leak hoặc tăng trưởng tài nguyên không kiểm soát.
- Connection không được giải phóng.
- Queue backlog tăng dần.
- Log/storage phình to.
- Token, session hoặc certificate hết hạn trong thời gian chạy.
- Lỗi hiếm xuất hiện theo chu kỳ hoặc theo thời gian.

Soak test không chỉ là chạy load test lâu hơn. Cần xác định workload, dữ liệu, thời lượng, warm-up, metric theo thời gian và tiêu chí dừng.

### 5.3. Failover testing

**Failover test** kiểm tra hệ thống chuyển từ thành phần chính sang thành phần dự phòng khi có lỗi hoặc mất khả năng phục vụ.

Ví dụ:

- Database primary mất kết nối, replica được promote.
- Một instance API dừng, load balancer chuyển traffic.
- Một node broker mất, cluster tiếp tục xử lý.

Cần kiểm tra:

- Chuyển đổi có xảy ra trong mục tiêu không?
- Request đang chạy được xử lý thế nào?
- Có mất hoặc nhân đôi dữ liệu không?
- Client có retry an toàn không?
- DNS, connection pool và cache có cập nhật không?
- Khi primary quay lại, failback có an toàn không?

### 5.4. Recovery testing

**Recovery test** xác minh hệ thống phục hồi sau sự cố và trở lại trạng thái đáp ứng yêu cầu.

Có thể kiểm tra:

- Khởi động lại process.
- Khôi phục database từ backup.
- Replay message còn tồn đọng.
- Đối soát giao dịch đang ở trạng thái Pending.
- Khôi phục cấu hình hoặc secret.
- Khởi động lại worker và xử lý công việc chưa hoàn tất.

Điểm kết thúc cần là một tiêu chí người dùng hoặc nghiệp vụ có thể kiểm tra, không chỉ “process đã chạy”.

### 5.5. Backup and restore testing

Kiểm thử backup/restore xác minh bản backup có thể được sử dụng để khôi phục dữ liệu và hệ thống trong điều kiện mục tiêu.

Các câu hỏi quan trọng:

- Backup có hoàn tất và được kiểm tra tính toàn vẹn không?
- Có đủ backup full, incremental và log cần thiết không?
- Có khôi phục được encryption key và cấu hình cần thiết không?
- Restore có đúng thời điểm và đúng môi trường không?
- Dữ liệu sau restore có nhất quán không?
- Có đáp ứng RTO/RPO không?
- Người vận hành có thể thực hiện quy trình theo runbook không?

**Có backup không đồng nghĩa có khả năng phục hồi.** Chỉ một lần restore có kiểm chứng mới cung cấp bằng chứng rằng quy trình và bản backup có thể dùng trong điều kiện đã thử.

### 5.6. Disaster recovery testing

**Disaster recovery (DR) test** đánh giá khả năng khôi phục dịch vụ sau sự cố diện rộng, ví dụ mất một vùng triển khai hoặc hạ tầng chính.

DR test có thể gồm:

- Chuyển sang vùng dự phòng.
- Khôi phục dữ liệu tại địa điểm khác.
- Khôi phục DNS, secret, network và quyền.
- Xác minh tích hợp với các dependency.
- Thực hiện kiểm tra giao dịch quan trọng.
- Đánh giá thời gian và mức mất dữ liệu.

DR test thường cần phối hợp nhiều nhóm và kế hoạch được phê duyệt. Không tự ý mô phỏng mất vùng trên production.

### 5.7. Fault tolerance và graceful degradation testing

Kiểm tra hệ thống có tiếp tục cung cấp chức năng thiết yếu khi một phần phụ thuộc bị lỗi hay không.

Ví dụ:

- Notification Service ngừng hoạt động nhưng booking vẫn được lưu và thông báo ở trạng thái chờ.
- Calendar Provider timeout nhưng hệ thống không xác nhận đồng bộ thành công giả.
- Một worker dừng nhưng queue giữ event để worker khác xử lý.
- Dịch vụ tìm kiếm phụ trợ chậm nhưng chức năng xem booking đã có vẫn hoạt động.

Graceful degradation không có nghĩa bỏ qua lỗi. Hệ thống phải thể hiện trạng thái hạn chế rõ ràng và không làm hỏng dữ liệu.

### 5.8. Fault injection và chaos engineering

**Fault injection** cố ý tạo lỗi có kiểm soát để quan sát phản ứng hệ thống: delay, packet loss, process termination, dependency failure hoặc disk pressure trong môi trường được phê duyệt.

**Chaos engineering** là cách tiếp cận có giả thuyết, quan sát trạng thái ổn định và thử nghiệm có kiểm soát để tìm điểm yếu của hệ thống phân tán. Nó không phải hành động gây lỗi ngẫu nhiên không giới hạn.

Một thử nghiệm cần:

- Giả thuyết rõ.
- Phạm vi và blast radius được giới hạn.
- Metric và điều kiện dừng.
- Cách rollback/khôi phục.
- Người giám sát và quyền phê duyệt.
- Ghi nhận kết quả và bài học.

## 6. Thiết kế mục tiêu và oracle cho kiểm thử phục hồi

### 6.1. Xác định trạng thái bình thường (steady state)

Trước khi tạo lỗi, phải biết hệ thống bình thường hoạt động thế nào:

- Successful booking rate.
- Latency và error rate.
- Queue depth/consumer lag.
- Database replication lag.
- Số booking Confirmed và các invariant.
- CPU, memory, disk, connection pool.
- Health của external dependencies.

Đây là baseline để so sánh khi lỗi xảy ra. Nếu không biết trạng thái ổn định, khó xác định hệ thống đã suy giảm hay phục hồi.

### 6.2. Định nghĩa failure injection

Mỗi test nên xác định:

- Thành phần bị tác động.
- Loại fault: stop, delay, reject, partition, resource pressure.
- Phạm vi và thời gian tác động.
- Tải và dữ liệu trong lúc tác động.
- Điều kiện quan sát.
- Expected behavior trong lúc lỗi.
- Expected recovery sau khi fault kết thúc.
- Stop condition và rollback.

### 6.3. Định nghĩa tiêu chí Pass/Fail

Ví dụ test failover database:

- **Pass:** trong thời gian không vượt RTO đã chốt, giao dịch đặt phòng thử nghiệm thành công trở lại; dữ liệu đã commit trước sự cố được bảo toàn trong giới hạn RPO; không có booking Confirmed trùng.
- **Fail:** thời gian phục hồi vượt RTO, dữ liệu đã xác nhận mất vượt RPO, hoặc trạng thái cuối vi phạm invariant.
- **Blocked:** không thể chạy vì môi trường/backup/quyền hoặc điều kiện an toàn chưa sẵn sàng.
- **Not Run:** chưa thực hiện trong phạm vi báo cáo.

Không được đánh dấu Pass chỉ vì process đã restart nếu chức năng người dùng vẫn không hoạt động hoặc dữ liệu chưa được xác minh.

### 6.4. Kiểm tra invariant nghiệp vụ sau phục hồi

Ví dụ invariant của Booking System:

- Mỗi booking có ID duy nhất.
- Không có hai booking Confirmed chồng lấn cho cùng phòng có một suất.
- Booking đã xác nhận trước sự cố không bị mất.
- Booking bị hủy không tự quay về Confirmed.
- Mỗi event xác nhận chỉ tạo side effect theo quy tắc idempotency.
- Calendar event liên kết đúng booking, hoặc trạng thái đồng bộ thể hiện Pending/Failed.
- Không có dữ liệu tenant này xuất hiện ở tenant khác.

Sau recovery, cần đối chiếu dữ liệu và trạng thái, không chỉ đo thời gian.

## 7. Kiểm thử khởi động lại, failover và failback

### 7.1. Restart test

Restart test kiểm tra hành vi khi một process hoặc service được khởi động lại.

Các tình huống:

- Restart khi không có request đang xử lý.
- Restart khi request đang chạy.
- Restart khi worker đang xử lý message.
- Restart sau khi database đã commit nhưng trước khi client nhận response.
- Restart khi cache chứa dữ liệu cũ.
- Restart nhiều lần theo lịch hoặc trong thời gian soak.

Expected cần xác định request đang dở được hoàn tất, retry, rollback hay đưa về trạng thái cần đối soát. Không giả định mọi request đều có thể tự chạy lại.

### 7.2. Failover test

Một kịch bản failover có thể gồm:

1. Ghi baseline và trạng thái dữ liệu ban đầu.
2. Gửi giao dịch kiểm tra định kỳ.
3. Tạo fault được phê duyệt trên primary.
4. Quan sát phát hiện và chuyển đổi.
5. Tiếp tục giao dịch trong thời gian failover.
6. Kiểm tra dữ liệu và invariant.
7. Khôi phục primary hoặc giữ hệ thống ở chế độ dự phòng theo runbook.
8. Đánh giá thời gian gián đoạn, RTO và RPO.

### 7.3. Failback test

**Failback** là chuyển hoạt động trở lại thành phần hoặc vùng chính sau khi sự cố được xử lý. Đây là một bước riêng, có rủi ro riêng:

- Primary cũ có dữ liệu mới hơn hoặc cũ hơn?
- Có split-brain, tức hai phía cùng nhận ghi, không?
- Replica đã bắt kịp chưa?
- Có cần đồng bộ hoặc đối soát trước khi chuyển?
- Kết nối client và cache được cập nhật ra sao?
- Giao dịch đang chạy có bị ngắt hoặc lặp không?

Một hệ thống failover thành công nhưng failback sai vẫn có thể gây mất dữ liệu hoặc gián đoạn lần nữa.

### 7.4. Kiểm tra split-brain và replication lag

Trong hệ thống phân tán, hai node có thể cùng nghĩ mình là primary hoặc replica chưa bắt kịp dữ liệu.

Test cần xác minh:

- Cơ chế chọn leader/primary.
- Quorum hoặc điều kiện quyền ghi.
- Hành vi khi network partition.
- Replication lag trước khi promote/failback.
- Cách ngăn hai phía ghi đồng thời.
- Quy trình đối soát dữ liệu sau khi kết nối trở lại.

Không chỉ kiểm tra node dự phòng đã lên; cần xác minh **quyền ghi và tính nhất quán**.

## 8. Kiểm thử backup và restore

### 8.1. Các dạng backup

Tùy nền tảng, backup có thể gồm:

- Full backup.
- Incremental/differential backup.
- Snapshot.
- Transaction log hoặc point-in-time recovery.
- Backup cấu hình, secret metadata và infrastructure definition.

Cần biết loại nào được dùng, lịch chạy, retention, encryption và dependency. Snapshot hoặc replica không tự động thay thế một bản backup độc lập, có thể khôi phục khi dữ liệu nguồn bị xóa/hỏng.

### 8.2. Quy trình restore test

1. Chọn bản backup theo chính sách và ghi nhận thời điểm.
2. Xác định môi trường đích cô lập, quyền truy cập và dữ liệu được phép.
3. Khôi phục database và thành phần cần thiết theo runbook.
4. Khởi động dịch vụ với cấu hình phù hợp.
5. Chạy health check và giao dịch nghiệp vụ kiểm chứng.
6. Đối chiếu số lượng, khóa, quan hệ và invariant dữ liệu.
7. Đo thời gian thực tế và điểm dữ liệu phục hồi.
8. Ghi lỗi, thao tác thủ công và các bước chưa tự động hóa.
9. Dọn môi trường test theo quy trình.

### 8.3. Đánh giá RPO bằng dữ liệu có mốc thời gian

Giả sử mỗi booking thử có createdAt và ID tuần tự hoặc một marker có thể đối soát. Khi restore:

- Xác định thời điểm sự cố theo test plan.
- Xác định bản ghi mới nhất còn tồn tại.
- Xác định bản ghi đã được xác nhận trước sự cố nhưng không có sau restore.
- Tính khoảng dữ liệu bị mất theo định nghĩa RPO.
- Kiểm tra dữ liệu không bị duplicate hoặc đảo trạng thái.

Không dùng timestamp của client không đồng bộ làm nguồn duy nhất. Nên có clock tham chiếu và ID/marker đáng tin cậy.

### 8.4. Đánh giá RTO bằng giao dịch thật

Đặt mốc bắt đầu và kết thúc rõ ràng:

- Bắt đầu: thời điểm test plan xác định fault hoặc incident declaration.
- Kết thúc: giao dịch đại diện hoàn thành thành công, dữ liệu cuối đúng và người dùng có thể tiếp tục.
- Ghi riêng thời gian phát hiện, quyết định, chuyển đổi, restore và validation nếu cần.

Nếu chỉ đo thời gian database process khởi động, đó không phải RTO của toàn bộ dịch vụ đặt phòng.

## 9. Kiểm tra lỗi phụ thuộc và suy giảm có kiểm soát

### 9.1. External dependency unavailable

Khi Calendar Provider hoặc Identity Provider không hoạt động, cần kiểm tra:

- SUT phát hiện lỗi trong thời gian phù hợp.
- Timeout không giữ thread/connection vô hạn.
- Retry có giới hạn và không tạo tải dây chuyền.
- Circuit breaker/fallback hoạt động nếu thiết kế có.
- Người dùng nhận trạng thái đúng, không báo thành công giả.
- Dữ liệu nội bộ và external sync được đối soát sau khi provider phục hồi.

### 9.2. Queue backlog

Khi Notification Worker dừng:

- Event có còn trong queue theo retention không?
- Backlog có tăng nhưng không mất message?
- Khi worker khởi động lại, message có được xử lý đúng thứ tự cần thiết không?
- Duplicate delivery có tạo thông báo lặp không?
- Dead-letter queue có nhận message không xử lý được?
- Có alert khi age/lag vượt ngưỡng không?

### 9.3. Graceful degradation

Ví dụ khi Notification Service không sẵn sàng:

- Booking vẫn được lưu nếu nghiệp vụ cho phép.
- Trạng thái thông báo là Pending.
- Người dùng vẫn xem được booking.
- Không hiển thị “Email đã gửi” khi chưa có xác nhận.
- Khi dịch vụ trở lại, worker xử lý các thông báo đang chờ theo chính sách.

Expected phải được product owner xác nhận. Với một hệ thống khác, thông báo có thể là chức năng bắt buộc và booking không được phép Confirmed khi chưa gửi được.

## 10. Chuẩn bị môi trường và kiểm soát an toàn

### 10.1. Điều kiện trước khi chạy

- Có phê duyệt và owner cho fault injection hoặc DR exercise.
- Môi trường tách biệt, dữ liệu thử và tài khoản thử đã sẵn sàng.
- Backup/restore point đã được xác nhận.
- Monitoring, alert và log hoạt động.
- Có người theo dõi và quyền dừng thử nghiệm.
- Có runbook rollback/recovery.
- Có tiêu chí stop condition.
- External dependency được mô phỏng hoặc sandbox theo phạm vi.
- Không có dữ liệu người dùng thật vượt quá quyền sử dụng.

### 10.2. Blast radius và stop condition

**Blast radius** là phạm vi hệ thống/người dùng có thể bị ảnh hưởng khi tạo fault. Cần giới hạn:

- Chỉ tác động instance hoặc môi trường đã định.
- Không gây lỗi cho tenant hoặc người dùng ngoài thử nghiệm.
- Đặt thời gian fault tối đa.
- Có thể tắt thử nghiệm ngay.
- Dừng nếu error rate, data integrity hoặc latency vượt ngưỡng an toàn.
- Dừng nếu monitoring mất khả năng quan sát hoặc rollback không còn chắc chắn.

Không tự ý dừng dịch vụ production, làm đầy disk, gây tải lớn, xóa dữ liệu hoặc mô phỏng mất vùng khi chưa có phê duyệt và runbook.

### 10.3. Test data và cleanup

Dữ liệu test nên cho phép xác minh trước/sau:

- Booking ID và external reference riêng.
- Timestamp theo clock tham chiếu.
- Trạng thái trước fault.
- Số lượng bản ghi và quan hệ dữ liệu.
- Marker cho event đã publish/consume.
- Dữ liệu backup/restore có thể nhận diện.

Cleanup phải tránh xóa dữ liệu không thuộc test. Ghi lại các bản ghi đã tạo và phương thức dọn.

## 11. Observability: phải nhìn được hệ thống trong lúc lỗi

### 11.1. Metrics

Một số metric hữu ích:

| Nhóm | Metric |
| --- | --- |
| Service | Successful transaction rate, error rate, latency percentiles |
| Infrastructure | CPU, memory, disk, network, connection pool |
| Database | Replication lag, connection errors, transaction rollback, recovery progress |
| Queue | Queue depth, oldest message age, consumer lag, retry count, DLQ count |
| Recovery | Time to detect, time to failover, time to restore, time to validate |
| Data | Booking count, duplicate count, missing record count, invariant violations |

Metric phải gắn với mục tiêu và cách đo. CPU thấp không chứng minh dịch vụ khỏe; queue depth bằng 0 cũng không tốt nếu producer không publish được event.

### 11.2. Logs và traces

Nên thu thập:

- Timestamp chuẩn và timezone.
- Correlation ID/request ID.
- Service, instance, region/zone.
- Error category và dependency.
- Retry attempt, event ID, booking ID.
- Failover state và recovery action.
- Kết quả health check và giao dịch kiểm chứng.

Không ghi token, password, secret hoặc dữ liệu cá nhân nhạy cảm vào log. Cần quyền truy cập và thời hạn lưu phù hợp.

### 11.3. Synthetic transaction

Một synthetic transaction là giao dịch thử có kiểm soát, chạy định kỳ để kiểm tra khả năng hoàn thành một hành trình đại diện.

Ví dụ: dùng tài khoản test tạo booking giả lập, đọc lại trạng thái và dọn dữ liệu theo quy trình. Synthetic test có thể phát hiện sự cố sớm, nhưng phải cô lập khỏi dữ liệu thật và không tạo thông báo tới người dùng thật.

## 12. Thiết kế test case và ví dụ thực hành

### 12.1. Test case: API instance dừng

**TC-REL-API-FAILOVER-01 — Duy trì giao dịch khi một instance API dừng**

- **Test basis:** mục tiêu giả định: khi một instance API lỗi, hệ thống tiếp tục nhận booking qua instance còn lại.
- **Preconditions:** môi trường resilience-test có ít nhất hai instance; monitoring và load balancer hoạt động; dataset test cô lập.
- **Workload:** gửi giao dịch đặt phòng định kỳ trong tải tham chiếu.
- **Steps:** ghi baseline → xác định instance mục tiêu → tạo fault đã phê duyệt → tiếp tục giao dịch → quan sát chuyển traffic → khôi phục instance → đối chiếu dữ liệu.
- **Expected:** giao dịch thành công trở lại trong mục tiêu; không có booking Confirmed mất hoặc duplicate; lỗi trong giai đoạn chuyển đổi không vượt tiêu chí đã thống nhất.
- **Evidence:** request ID, timestamps, instance logs, load balancer events, booking records, latency/error metrics.
- **Status ban đầu:** Not Run.

### 12.2. Test case: restore database

**TC-RECOVERY-DB-RESTORE-01 — Khôi phục booking từ backup**

- **Test basis:** RTO/RPO và yêu cầu bảo toàn booking đã xác nhận.
- **Preconditions:** bản backup đã được chọn; môi trường restore cô lập; marker dữ liệu được ghi nhận.
- **Steps:** tạo tập booking test → xác nhận dữ liệu đã commit → thực hiện backup theo lịch → mô phỏng mất database trong môi trường được phép → restore → khởi động dịch vụ → chạy giao dịch kiểm chứng → đối soát dữ liệu.
- **Expected:** dữ liệu còn lại phù hợp RPO; luồng đặt phòng phục hồi trong RTO; invariant không bị vi phạm.
- **Evidence:** backup ID, thời điểm, restore log, recovery timeline, record reconciliation, transaction result.
- **Status:** Not Run trước khi thực thi.

### 12.3. Test case: queue worker restart

**TC-REL-QUEUE-RESTART-01 — Worker tiếp tục xử lý message sau restart**

- **Preconditions:** queue có message test; worker đang xử lý; message ID và trạng thái được ghi nhận.
- **Steps:** gửi event BookingConfirmed → xác nhận broker nhận event → dừng worker trong môi trường test theo kịch bản → khởi động lại worker → chờ xử lý → kiểm tra Notification test sink.
- **Expected:** message được xử lý theo delivery guarantee; không mất event đã được broker xác nhận; duplicate không tạo thông báo ngoài quy tắc; queue backlog giảm.
- **Evidence:** message ID, delivery count, worker logs, notification sink, queue metrics.
- **Status:** Not Run.

### 12.4. Bảng tổng hợp kịch bản

| ID | Failure mode | Loại test | Điểm kiểm tra chính |
| --- | --- | --- | --- |
| REL-01 | API process crash | Failover/recovery | Giao dịch và thời gian chuyển đổi |
| REL-02 | DB primary unavailable | Failover | RTO, RPO, consistency |
| REL-03 | Worker crash | Restart/recovery | Message durability và duplicate |
| REL-04 | Queue backlog | Resilience/soak | Lag, drain rate, alert |
| REL-05 | Calendar Provider timeout | Dependency resilience | Pending state, retry, reconciliation |
| REL-06 | Backup restore | Recovery | Data integrity, RTO/RPO |
| REL-07 | Network partition | Fault injection | Quorum, split-brain, degraded behavior |
| REL-08 | Long-running workload | Soak/endurance | Memory, connection, error trend |
| REL-09 | Zone outage | Disaster recovery | Service restoration, data loss |
| REL-10 | Failback | Recovery | Replication, write ownership, consistency |

## 13. Đánh giá kết quả và báo cáo vấn đề

### 13.1. Không chỉ báo “đã phục hồi”

Một báo cáo recovery cần có:

- Failure được tạo hoặc quan sát là gì?
- Mốc thời gian bắt đầu và kết thúc theo định nghĩa nào?
- Người dùng có thể hoàn thành giao dịch nào trong thời gian lỗi?
- Có dữ liệu nào bị mất, lặp hoặc sai trạng thái không?
- RTO/RPO thực tế so với mục tiêu thế nào?
- Có bước thủ công nào cần người vận hành không?
- Monitoring có phát hiện và cảnh báo đúng không?
- Có rủi ro hoặc giới hạn chưa được kiểm tra?

### 13.2. Ví dụ báo cáo defect

**BUG-RECOVERY-001 — Booking đã Confirmed biến mất sau khi database failover**

| Trường | Nội dung giả định |
| --- | --- |
| Test ID | TC-REL-DB-FAILOVER-01 |
| Build/environment | booking-rc-X, resilience-test |
| Precondition | Booking BK-900 đã được xác nhận và đọc lại thành công |
| Steps | Tạo booking → ghi nhận commit → kích hoạt failover DB → chờ hệ thống ổn định → truy vấn BK-900 |
| Expected | BK-900 còn tồn tại hoặc có trạng thái phục hồi theo quy tắc; không vượt RPO |
| Actual | Truy vấn không tìm thấy BK-900 sau failover |
| Evidence | Booking ID, commit timestamp, DB replication lag, failover logs, query result |
| Impact | Người dùng có thể mất lịch đã xác nhận |
| Suspected cause | Replica chưa nhận giao dịch trước khi promote; cần xác minh |
| Severity/Priority | Đề xuất High/Urgent tùy tiêu chí dự án |

Đây là ví dụ giả lập. Phải phân biệt **actual quan sát** với giả thuyết nguyên nhân. Một test có thể phát hiện failure mà chưa xác định root cause.

### 13.3. Phân biệt Pass, Fail, Blocked và Not Run

- **Pass:** hành vi phục hồi và các tiêu chí dữ liệu/thời gian đạt trong điều kiện test.
- **Fail:** RTO/RPO hoặc invariant bị vi phạm, hay dịch vụ không trở lại chức năng cần thiết.
- **Blocked:** thiếu môi trường, backup, quyền, monitoring hoặc phê duyệt để thực thi an toàn.
- **Not Run:** chưa chạy trong phạm vi báo cáo.

Không đánh dấu Pass chỉ vì một instance đã khởi động hoặc một health endpoint trả 200.

### 13.4. Test summary ví dụ

> Trên build booking-rc-X trong resilience-test, nhóm đã kiểm tra restart một API instance và restart Notification Worker. Các giao dịch booking mới tiếp tục thành công sau khi chuyển traffic; event trong queue được xử lý sau khi worker khởi động lại. Chưa chạy database restore và zone failover vì môi trường backup chưa được xác nhận. Kết quả hiện có hỗ trợ khả năng phục hồi của hai tình huống đã thử, nhưng chưa đủ bằng chứng cho RTO/RPO toàn hệ thống. Cần hoàn tất restore test, đối soát dữ liệu và review runbook trước quyết định phát hành.

## 14. Lựa chọn kiểm thử theo rủi ro và tiêu chí hoàn thành

### 14.1. Ưu tiên theo hậu quả và khả năng xảy ra

Một số câu hỏi giúp ưu tiên:

- Nếu database mất dữ liệu, hậu quả là gì?
- Có thể phục hồi từ backup không, đã thử chưa?
- Thành phần nào là điểm lỗi đơn (single point of failure)?
- Một dependency ngoài ngừng hoạt động có làm ngừng toàn bộ luồng không?
- Có retry gây duplicate hoặc khuếch đại tải không?
- Dữ liệu nào không thể tái tạo?
- Hệ thống có thể tiếp tục chức năng thiết yếu trong chế độ suy giảm không?
- Có thể phát hiện sự cố trước khi người dùng báo không?

### 14.2. Ma trận rủi ro minh họa

| Rủi ro | Hậu quả | Kiểm thử ưu tiên |
| --- | --- | --- |
| Mất booking đã xác nhận | Mất dữ liệu nghiệp vụ, xung đột lịch | Backup/restore, failover, data reconciliation |
| API instance dừng | Gián đoạn đặt phòng | Failover, restart, synthetic transaction |
| Worker dừng | Thông báo chậm hoặc mất | Queue durability, restart, duplicate handling |
| Provider ngoài timeout | Đồng bộ lịch chậm hoặc không rõ trạng thái | Timeout, retry, reconciliation |
| Queue backlog tăng | Event trễ, hệ thống suy giảm | Soak, backpressure, alert |
| Restore không dùng được | Không khôi phục được sau thảm họa | Restore drill, runbook verification |
| Failback sai | Mất dữ liệu hoặc split-brain | Failback, replication and consistency tests |

### 14.3. Tiêu chí hoàn thành

Một đợt reliability/recovery testing có thể kết thúc khi:

- Các failure mode ưu tiên cao có test hoặc biện pháp kiểm soát tương ứng.
- RTO/RPO/SLO có nguồn và cách đo đã thống nhất.
- Các kịch bản restart/failover/restore trong phạm vi đã chạy.
- Dữ liệu sau phục hồi được đối chiếu theo invariant.
- Defect nghiêm trọng được xử lý hoặc có quyết định rủi ro đúng thẩm quyền.
- Test Blocked/Not Run và lý do được báo cáo.
- Monitoring, alert, runbook và owner đã được xem xét.
- Giới hạn môi trường và tình huống chưa thử được nêu rõ.

Không có số test Pass cố định nào thay thế được đánh giá rủi ro. Một bài restore quan trọng chưa chạy có thể đáng quan tâm hơn nhiều test restart nhỏ đã Pass.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ kiểm tra process còn sống | Bỏ sót dịch vụ không hoàn thành giao dịch | Dùng synthetic transaction và kiểm tra dữ liệu cuối |
| Có backup nhưng chưa restore thử | Không biết backup có dùng được không | Lập lịch restore drill và xác minh integrity |
| Nhầm RTO với RPO | Đặt sai mục tiêu phục hồi | Ghi riêng thời gian phục hồi và mức mất dữ liệu |
| Chỉ thử restart bình thường | Bỏ sót failover, network partition và lỗi dữ liệu | Phân tích failure mode theo rủi ro |
| Chỉ kiểm tra primary chuyển sang replica | Bỏ sót failback và split-brain | Test cả chuyển đổi và trở lại |
| Retry vô hạn | Tạo tải dây chuyền hoặc duplicate | Giới hạn retry, backoff, idempotency và DLQ |
| Không đối soát dữ liệu sau recovery | Dịch vụ chạy nhưng dữ liệu sai | Kiểm tra invariant, record count và trạng thái |
| Fault injection không có stop condition | Có thể gây tác động vượt phạm vi | Phê duyệt, blast radius, rollback và người giám sát |
| Dùng sandbox làm bằng chứng production | Đánh giá quá mức độ tin cậy | Nêu giới hạn và bổ sung kiểm tra phù hợp |
| Báo cáo “phục hồi thành công” không có mốc đo | Không thể đánh giá RTO/RPO | Ghi timeline, định nghĩa mốc và giao dịch kiểm chứng |

## 16. Bài thực hành: kiểm tra khả năng khôi phục dịch vụ đặt phòng

### 16.1. Tình huống

Một release candidate có các mục tiêu giả định:

- RTO cho luồng đặt phòng không vượt 30 phút sau sự cố database chính.
- RPO không vượt 5 phút.
- Booking đã trả trạng thái Confirmed phải được bảo toàn theo chính sách dữ liệu.
- Nếu Notification Worker dừng, event đã được broker xác nhận không được mất.
- Khi dịch vụ chưa khôi phục hoàn toàn, UI không được báo đặt phòng thành công giả.

Một lần diễn tập giả định cho kết quả:

- Database failover hoàn tất sau 12 phút.
- API health endpoint trả 200 sau 13 phút.
- Giao dịch đặt phòng thử nghiệm đầu tiên thành công sau 19 phút.
- Một booking đã Confirmed trước sự cố không xuất hiện sau failover.
- Chưa có dữ liệu đủ tin cậy để xác định mốc commit và replication lag.
- Notification queue có backlog nhưng worker xử lý hết sau khi khởi động lại.

**Nhiệm vụ:**

1. Xác định RTO thực tế theo tiêu chí giao dịch người dùng, không dùng health endpoint.
2. Đánh giá RTO có đạt mục tiêu không.
3. Xác định có thể kết luận RPO đạt hay chưa và vì sao.
4. Phân biệt failure quan sát được với giả thuyết nguyên nhân.
5. Nêu bằng chứng cần bổ sung để điều tra booking bị mất.
6. Thiết kế một test restore độc lập để xác minh backup.
7. Thiết kế một test queue restart kiểm tra message durability và duplicate.
8. Viết test summary cho người ra quyết định.
9. Nêu điều kiện dừng nếu diễn tập tiếp tục gây ảnh hưởng tới môi trường.

### 16.2. Gợi ý lời giải

| Câu hỏi | Gợi ý |
| --- | --- |
| RTO thực tế | 19 phút, nếu mốc bắt đầu là lúc sự cố được tuyên bố và điểm kết thúc là giao dịch đặt phòng thành công |
| RTO đạt? | 19 ≤ 30 phút, đạt theo định nghĩa và mốc thời gian giả định |
| RPO đạt? | Chưa thể kết luận; một booking Confirmed bị thiếu là dấu hiệu vi phạm, nhưng cần xác minh commit time, backup/replication point và phạm vi dữ liệu |
| Failure | Booking Confirmed trước sự cố không xuất hiện sau failover |
| Giả thuyết | Replica lag hoặc transaction chưa replicate; cần log/LSN/commit evidence |
| Queue | Xác minh message đã được broker acknowledge, delivery count, notification sink và duplicate |
| Stop condition | Dừng nếu mất thêm dữ liệu, lỗi lan ra ngoài test scope, monitoring mất, hoặc rollback không còn chắc chắn |

### 16.3. Ví dụ kết luận

> Trong diễn tập database failover, giao dịch đặt phòng đầu tiên thành công sau 19 phút kể từ mốc incident start đã thống nhất, nằm trong RTO 30 phút. Tuy nhiên, một booking đã Confirmed trước sự cố không xuất hiện sau failover; hiện chưa đủ bằng chứng để xác định RPO và nguyên nhân mất dữ liệu. Queue notification đã được xử lý hết sau khi worker khởi động lại, nhưng cần đối chiếu event ID để xác nhận không mất hoặc gửi trùng. Chưa thể kết luận mục tiêu phục hồi dữ liệu đạt; cần điều tra commit/replication, chạy restore test và đánh giá lại trước khi chấp nhận rủi ro.

### 16.4. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Phân biệt đúng reliability, availability, resilience và recoverability.
- Dùng RTO/RPO theo định nghĩa rõ.
- Đo phục hồi bằng giao dịch thực tế và trạng thái dữ liệu.
- Tách observation khỏi root-cause hypothesis.
- Có test cho restart, failover, restore hoặc queue recovery theo rủi ro.
- Nêu điều kiện an toàn và stop condition.
- Kết luận không vượt quá bằng chứng.

## 17. Mẫu hồ sơ dùng trong dự án

### 17.1. Reliability test plan

~~~text
Test ID / Plan ID:
System / Build / Environment:
Reliability objective:
Failure mode:
Risk ID / Requirement:
Steady-state workload:
Fault injection / Trigger:
Expected behavior during failure:
Expected recovery behavior:
RTO / RPO / SLO:
Data integrity invariants:
Metrics / Logs / Traces:
Stop condition / Rollback:
Owner / Approver:
Evidence location:
Limitations / Residual risk:
~~~

### 17.2. Recovery timeline

~~~text
Incident / Test run ID:
Fault start:
Detection time:
Declaration time:
Mitigation start:
Failover / Restore start:
Service health restored:
First successful user transaction:
Data validation complete:
Failback complete:
RTO calculation:
RPO calculation:
Missing / duplicate / inconsistent records:
Evidence and owner:
~~~

### 17.3. Backup restore record

~~~text
Backup ID / Type:
Backup timestamp:
Restore target:
Restore start / end:
Encryption key / configuration verified:
Database/service version:
Data validation method:
Record reconciliation:
Business invariant checks:
Measured RTO:
Measured RPO:
Issues / manual steps:
Result:
Approver / follow-up:
~~~

## 18. Tổng kết: độ tin cậy cần được chứng minh cả trước, trong và sau sự cố

Kiểm thử độ tin cậy và khả năng khôi phục đánh giá hệ thống **duy trì chức năng, chịu lỗi, bảo toàn dữ liệu và trở lại hoạt động** như thế nào trong các điều kiện đã xác định. Một hệ thống không thể được xem là đáng tin cậy chỉ vì các test chức năng bình thường đều Pass hoặc process có thể khởi động lại.

Hãy kết nối các hoạt động:

1. **Xác định failure mode và rủi ro:** thành phần nào có thể lỗi, hậu quả ra sao?
2. **Chốt mục tiêu:** reliability, availability, RTO, RPO và tiêu chí dữ liệu nào áp dụng?
3. **Thiết kế phép thử an toàn:** restart, failover, backup/restore, dependency failure, queue recovery hoặc fault injection.
4. **Quan sát toàn luồng:** metric, log, trace, giao dịch người dùng và dữ liệu cuối.
5. **Đối chiếu sau phục hồi:** thời gian, mức mất dữ liệu, duplicate, trạng thái và invariant.
6. **Báo cáo giới hạn:** điều gì đã thử, điều gì chưa thử và ai sở hữu rủi ro còn lại.

Mục tiêu không phải chứng minh hệ thống không bao giờ lỗi. Mục tiêu là có bằng chứng rằng khi lỗi xảy ra, hệ thống phát hiện được, giới hạn tác động, bảo toàn dữ liệu trong cam kết và phục hồi theo mục tiêu đã thống nhất.
