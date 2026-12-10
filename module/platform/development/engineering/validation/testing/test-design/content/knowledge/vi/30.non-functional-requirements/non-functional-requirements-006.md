# Thiết kế tình huống độ tin cậy, gián đoạn và khôi phục

Độ tin cậy của hệ thống thể hiện ở khả năng thực hiện đúng chức năng trong điều kiện vận hành dự kiến và tiếp tục phục vụ hoặc phục hồi có kiểm soát khi gặp sự cố. Một hệ thống có thể hoạt động tốt khi mọi dịch vụ đều khỏe, nhưng vẫn thất bại khi database mất kết nối, một vùng triển khai bị ngắt, hàng đợi bị tồn đọng, tiến trình khởi động lại giữa giao dịch hoặc dữ liệu cần được khôi phục từ bản sao lưu.

Thiết kế test độ tin cậy cần chuyển các cam kết phi chức năng thành tình huống có thể thực thi và đo lường. Test phải chỉ rõ sự cố nào được mô phỏng, hệ thống được kỳ vọng phản ứng ra sao, dữ liệu nào phải được bảo toàn, dịch vụ nào có thể suy giảm, thời gian khôi phục được tính như thế nào và bằng chứng nào chứng minh hệ thống đã trở lại trạng thái an toàn.

Bài học này tập trung vào cách thiết kế tình huống độ tin cậy, gián đoạn và khôi phục. Nội dung bao gồm yêu cầu đo lường được, phân tích lỗi và tác động, fault injection, backup và restore, failover, retry, idempotency, graceful degradation, kiểm tra dữ liệu sau phục hồi, mục tiêu RTO/RPO, giám sát và tiêu chí nghiệm thu.

## 1. Độ tin cậy trong kiểm thử phi chức năng

Độ tin cậy (reliability) là khả năng hệ thống thực hiện chức năng đúng trong một khoảng thời gian và điều kiện vận hành xác định. Kiểm thử độ tin cậy xem xét cả hoạt động bình thường lẫn cách hệ thống phát hiện, cô lập, xử lý và phục hồi sau lỗi.

Một hệ thống có độ tin cậy tốt cần:

- Thực hiện đúng chức năng trong điều kiện đã cam kết.
- Phát hiện lỗi và thông báo trạng thái có ý nghĩa.
- Giới hạn phạm vi ảnh hưởng khi một thành phần hỏng.
- Bảo vệ dữ liệu khỏi mất mát, trùng lặp hoặc hư hỏng.
- Duy trì chức năng quan trọng khi có thể suy giảm có kiểm soát.
- Khôi phục dịch vụ trong mục tiêu thời gian đã thống nhất.
- Khôi phục dữ liệu tới điểm phù hợp với mục tiêu mất dữ liệu cho phép.
- Cho phép vận hành viên xác định nguyên nhân và trạng thái phục hồi.

### 1.1. Phân biệt reliability, availability và resilience

Ba khái niệm liên quan nhưng mô tả các khía cạnh khác nhau:

| Khái niệm | Ý nghĩa | Câu hỏi kiểm thử |
|---|---|---|
| Reliability | Khả năng hoạt động đúng theo thời gian và điều kiện xác định | Trong khoảng chạy, hệ thống có thực hiện đúng và không gặp lỗi ngoài mức cho phép không? |
| Availability | Khả năng dịch vụ sẵn sàng khi được yêu cầu | Người dùng có thể sử dụng chức năng trong khoảng thời gian cam kết không? |
| Resilience | Khả năng chịu lỗi, thích nghi và phục hồi | Khi thành phần hỏng, hệ thống có giới hạn tác động và tiếp tục hoặc phục hồi an toàn không? |
| Recoverability | Khả năng đưa dịch vụ và dữ liệu về trạng thái hoạt động phù hợp | Có thể phục hồi trong mục tiêu thời gian và dữ liệu không? |

Một dịch vụ có thể có availability cao trong một giai đoạn ngắn nhưng vẫn có lỗi dữ liệu nghiêm trọng. Ngược lại, một thành phần có thể tạm thời không sẵn sàng nhưng toàn hệ thống vẫn duy trì chức năng quan trọng nhờ failover hoặc degraded mode.

Không nên dùng một chỉ số duy nhất để đại diện cho mọi khía cạnh độ tin cậy.

### 1.2. Phân biệt lỗi, sự cố và gián đoạn

- **Fault:** nguyên nhân hoặc trạng thái lỗi bên trong một thành phần, ví dụ disk đầy hoặc cấu hình sai.
- **Error:** trạng thái nội bộ không đúng, ví dụ dữ liệu trong bộ nhớ khác với dữ liệu đã commit.
- **Failure:** hệ thống không cung cấp hành vi được yêu cầu, ví dụ request trả lỗi hoặc dữ liệu bị mất.
- **Interruption:** khoảng thời gian dịch vụ hoặc một chức năng bị gián đoạn.
- **Recovery:** quá trình đưa dịch vụ, dữ liệu và các phụ thuộc trở lại trạng thái vận hành chấp nhận được.

Một fault không phải lúc nào cũng tạo ra failure nhìn thấy được. Ví dụ, một node có thể hỏng nhưng load balancer chuyển request sang node khác. Test cần xác minh cả việc fault được cô lập và người dùng vẫn nhận hành vi đúng.

## 2. Chuyển yêu cầu độ tin cậy thành tiêu chí kiểm thử

Yêu cầu phi chức năng cần có điều kiện, phép đo và ngưỡng chấp nhận. Câu như “hệ thống phải ổn định” không đủ để tạo test case.

Một yêu cầu có thể mô tả:

- Chức năng hoặc thành phần nằm trong phạm vi.
- Điều kiện tải và môi trường.
- Loại sự cố hoặc gián đoạn.
- Hành vi cần được duy trì.
- Mức suy giảm được phép.
- Thời gian phát hiện và khôi phục.
- Mức mất dữ liệu tối đa.
- Điều kiện xác nhận phục hồi.
- Nguồn đo và cách thu thập bằng chứng.

### 2.1. Ví dụ yêu cầu có thể kiểm thử

Yêu cầu mơ hồ:

> Hệ thống phải phục hồi nhanh khi database gặp sự cố.

Yêu cầu có thể kiểm thử hơn:

> Khi primary database không thể phục vụ truy vấn ghi, hệ thống phải phát hiện lỗi, chuyển sang node dự phòng theo chính sách đã cấu hình, duy trì tính nhất quán của giao dịch đã xác nhận và khôi phục chức năng ghi trong thời gian không vượt quá mục tiêu RTO đã phê duyệt. Các giao dịch chưa được xác nhận phải có trạng thái có thể tra cứu và không được ghi nhận hai lần khi client retry.

Từ yêu cầu này có thể tạo test cho:

- Phát hiện database mất kết nối.
- Failover.
- Thời gian ngừng ghi.
- Tính toàn vẹn giao dịch.
- Trạng thái request đang xử lý.
- Retry sau khi dịch vụ trở lại.
- Bằng chứng về RTO.

### 2.2. Phân biệt SLI, SLO và SLA

Các khái niệm đo lường thường được dùng để định nghĩa mục tiêu:

- **SLI (Service Level Indicator):** chỉ số đo thực tế, ví dụ tỷ lệ request thành công hoặc độ trễ.
- **SLO (Service Level Objective):** mục tiêu nội bộ cho một SLI trong khoảng thời gian xác định.
- **SLA (Service Level Agreement):** cam kết dịch vụ với khách hàng hoặc bên sử dụng, có thể kèm điều khoản xử lý khi không đạt.

Test cần biết đang xác minh chỉ số nào và cách tính. Ví dụ, tỷ lệ availability có thể tính theo request thành công, thời gian dịch vụ sẵn sàng hoặc các phép đo tổng hợp khác. Không được tự chọn công thức nếu hợp đồng đã quy định.

### 2.3. Viết tiêu chí chấp nhận có thể đo

| Thành phần | Ví dụ tiêu chí |
|---|---|
| Phạm vi | API tạo đơn và truy vấn trạng thái |
| Điều kiện | Tải ổn định theo profile được phê duyệt |
| Fault | Một application instance bị dừng |
| Hành vi | Request mới được xử lý bởi instance còn khỏe |
| Dữ liệu | Không mất đơn đã xác nhận |
| Thời gian | Thời gian gián đoạn không vượt ngưỡng được phê duyệt |
| Bằng chứng | Request trace, health check, database record và metric |
| Điều kiện kết thúc | Dịch vụ ổn định sau failover và backlog được xử lý |

Các con số cụ thể phải lấy từ yêu cầu dự án. Không nên tự đặt một ngưỡng chung cho mọi hệ thống.

## 3. Phân tích rủi ro và phạm vi ảnh hưởng

Không thể thử mọi lỗi ở mọi thành phần và mọi thời điểm. Cần ưu tiên tình huống dựa trên xác suất, tác động và khả năng phát hiện.

### 3.1. Xác định tài sản và chức năng quan trọng

Liệt kê:

- Chức năng người dùng không thể thiếu.
- Dữ liệu có giá trị cao.
- Giao dịch cần tính nguyên tử.
- Dịch vụ phụ thuộc bên ngoài.
- Điểm đơn lỗi (single point of failure).
- Thành phần có trạng thái hoặc dữ liệu cục bộ.
- Các đường phục hồi và quyền vận hành.
- Hệ thống cần đồng bộ sau khi kết nối lại.

Ví dụ với nền tảng học tập:

- Đăng nhập và xác thực.
- Đăng ký khóa học.
- Ghi nhận tiến độ học.
- Thanh toán.
- Lưu kết quả đánh giá.
- Gửi thông báo.
- Báo cáo và export.

Thanh toán và ghi kết quả có thể cần mức bảo vệ dữ liệu cao hơn một chức năng hiển thị thông tin có thể tải lại.

### 3.2. Lập bản đồ phụ thuộc

Một chức năng có thể phụ thuộc nhiều thành phần:

~~~text
Client
  |
  v
API Gateway
  |
  +------> Identity Service
  |
  +------> Application Service
               |
               +------> Database
               |
               +------> Message Broker
               |
               +------> Payment Provider
               |
               +------> Object Storage
~~~

Khi một phụ thuộc hỏng, cần xác định:

- Chức năng nào bị ảnh hưởng?
- Có đường thay thế không?
- Request đang xử lý có thể tiếp tục không?
- Dữ liệu đã ghi có an toàn không?
- Hệ thống có thể trả lỗi có kiểm soát không?
- Có thể phục hồi tự động hay cần can thiệp?

### 3.3. Ưu tiên theo rủi ro

Có thể đánh giá từng tình huống theo:

- Mức nghiêm trọng nếu xảy ra.
- Khả năng xảy ra.
- Khả năng phát hiện.
- Phạm vi người dùng hoặc dữ liệu bị ảnh hưởng.
- Thời gian và chi phí phục hồi.
- Khả năng gây lỗi dây chuyền.

| Rủi ro | Tác động | Ưu tiên kiểm thử |
|---|---|---|
| Database mất kết nối | Không thể đọc/ghi dữ liệu | Cao |
| Payment provider timeout sau khi nhận giao dịch | Có thể ghi nhận thanh toán không rõ trạng thái | Cao |
| Message broker ngừng nhận message | Backlog tăng, xử lý trễ | Cao |
| Một worker bị dừng | Có thể retry hoặc phân phối lại | Trung bình đến cao |
| Cache bị mất | Tăng tải database, dữ liệu đọc lại | Theo mức phụ thuộc cache |
| Dịch vụ thông báo lỗi | Thông báo chậm nhưng nghiệp vụ chính có thể tiếp tục | Theo yêu cầu sản phẩm |
| Một node log bị lỗi | Giảm khả năng điều tra | Theo yêu cầu vận hành |

Bảng ưu tiên là ví dụ. Nhóm cần căn cứ vào kiến trúc, dữ liệu và tác động thực tế.

## 4. Mô hình hóa vòng đời sự cố

Một tình huống độ tin cậy nên mô tả đầy đủ trước, trong và sau sự cố.

Có thể dùng các giai đoạn:

1. **Healthy:** hệ thống hoạt động bình thường.
2. **Fault introduced:** một thành phần hoặc kết nối gặp lỗi.
3. **Detection:** health check, timeout hoặc monitor phát hiện.
4. **Containment:** cô lập thành phần lỗi, chặn retry hoặc chuyển tải.
5. **Degraded operation:** hệ thống tiếp tục chức năng được phép.
6. **Recovery:** thành phần được khôi phục hoặc thay thế.
7. **Reconciliation:** đồng bộ dữ liệu, xử lý backlog và kiểm tra sai lệch.
8. **Stable:** hệ thống trở lại trạng thái vận hành bình thường.

Không phải sự cố nào cũng đi qua mọi giai đoạn. Một lỗi có thể được failover ngay; một lỗi khác cần phục hồi từ backup và xác minh dữ liệu.

### 4.1. Mỗi giai đoạn cần có oracle

| Giai đoạn | Điều cần xác minh |
|---|---|
| Healthy | Baseline metric và dữ liệu ban đầu đúng |
| Fault introduced | Fault được áp dụng đúng phạm vi |
| Detection | Hệ thống phát hiện trong ngưỡng |
| Containment | Lỗi không lan sang thành phần độc lập |
| Degraded | Chức năng quan trọng vẫn theo hợp đồng |
| Recovery | Thành phần hoạt động trở lại |
| Reconciliation | Dữ liệu và backlog được đồng bộ đúng |
| Stable | Metric, error rate và invariant trở lại ngưỡng |

Nếu chỉ kiểm tra trạng thái cuối, có thể bỏ sót thời gian gián đoạn quá dài hoặc dữ liệu bị sai trong lúc phục hồi.

### 4.2. Ghi mốc thời gian

Nên ghi các mốc:

- T0: thời điểm bắt đầu fault.
- T1: thời điểm hệ thống phát hiện.
- T2: thời điểm bắt đầu failover hoặc containment.
- T3: thời điểm chức năng quan trọng phục vụ lại.
- T4: thời điểm dữ liệu được đối soát.
- T5: thời điểm hệ thống ổn định.

Các mốc cần dùng cùng nguồn thời gian hoặc có cách đồng bộ và sai số đã biết. Không dùng timestamp từ nhiều máy không đồng bộ để tính chính xác thời gian phục hồi.

## 5. Thiết kế ma trận tình huống gián đoạn

Một ma trận giúp bao phủ nhiều loại fault và cách hệ thống phản ứng.

| Nhóm | Fault hoặc gián đoạn | Hành vi cần xác minh |
|---|---|---|
| Process | Tiến trình bị dừng đột ngột | Restart và phục hồi request đang xử lý |
| Host | Máy chủ hoặc container bị mất | Scheduler hoặc load balancer chuyển tải |
| Network | Mất kết nối hoặc packet loss | Timeout, retry và trạng thái request |
| Database | Primary không phản hồi | Failover, transaction và dữ liệu |
| Storage | Storage chậm hoặc không ghi được | Backpressure, lỗi có kiểm soát và phục hồi |
| Broker | Queue không nhận hoặc không giao message | Backlog, retry và không mất message |
| Dependency | API bên ngoài timeout | Circuit breaker và degraded mode |
| Capacity | CPU, memory hoặc disk cạn | Giới hạn tác động và cảnh báo |
| Configuration | Cấu hình sai hoặc hết hạn | Phát hiện, rollback cấu hình |
| Deployment | Release mới lỗi khi khởi động | Rollback hoặc chuyển traffic |
| Region | Một vùng không sẵn sàng | Failover vùng và consistency |
| Data | Bản ghi hỏng hoặc thiếu | Phát hiện, cách ly và phục hồi |

Không nên tạo một test duy nhất mô phỏng nhiều fault cùng lúc nếu chưa xác định được nguyên nhân và oracle. Bắt đầu từ fault đơn, sau đó mới kết hợp các lỗi có tương tác rủi ro cao.

## 6. Kiểm thử fault injection

Fault injection là việc chủ động tạo một lỗi hoặc điều kiện bất lợi để quan sát cách hệ thống phản ứng. Nó có thể được thực hiện ở cấp ứng dụng, network, database, storage, container hoặc dependency.

Ví dụ fault có thể mô phỏng:

- Một request tới dependency bị timeout.
- Một kết nối database bị đóng.
- Một worker bị dừng trước khi ack.
- Một response bị mất sau khi server commit.
- Disk trả lỗi ghi.
- Một replica bị chậm.
- Một node bị loại khỏi load balancer.
- Một cấu hình mới khiến health check thất bại.

### 6.1. Xác định giả thuyết trước khi tiêm lỗi

Một thử nghiệm cần nêu:

- Giả thuyết về khả năng chịu lỗi.
- Thành phần bị tác động.
- Phạm vi người dùng hoặc dữ liệu.
- Điều kiện ban đầu.
- Fault được tạo và thời điểm.
- Hành vi mong đợi.
- Chỉ số theo dõi.
- Điều kiện dừng.
- Cách khôi phục môi trường.
- Bằng chứng cần thu thập.

Ví dụ:

**Giả thuyết:** Khi một application instance bị dừng, request mới được chuyển tới instance còn khỏe; request đã commit không bị xử lý lần hai.

**Fault:** Dừng một instance trong môi trường kiểm thử có tải đại diện.

**Oracle:** Không mất bản ghi đã xác nhận; không tạo duplicate; error rate và thời gian gián đoạn nằm trong ngưỡng đã định.

### 6.2. Kiểm tra fault có đúng phạm vi

Sau khi tiêm lỗi, xác minh:

- Thành phần mục tiêu thực sự bị lỗi.
- Thành phần ngoài phạm vi vẫn khỏe.
- Không vô tình làm hỏng môi trường dùng chung.
- Fault được ghi nhận với ID hoặc thời điểm.
- Có thể dừng và hoàn tác fault theo kế hoạch.

Nếu fault không được áp dụng, test không chứng minh được khả năng chịu lỗi dù kết quả vẫn Pass.

### 6.3. Fault injection không đồng nghĩa phá hoại tùy ý

Thử nghiệm cần có phạm vi, giới hạn và điều kiện dừng rõ ràng. Bắt đầu ở môi trường cô lập hoặc staging. Chỉ chạy trên production khi có quy trình được phê duyệt, giới hạn blast radius, quan sát trực tiếp và cơ chế dừng khẩn cấp.

Không nên tiêm lỗi không kiểm soát vào hệ thống dùng chung hoặc dữ liệu thật chỉ để tìm xem điều gì sẽ xảy ra.

## 7. Kiểm thử restart và crash recovery

Tiến trình có thể dừng vì crash, deploy, restart tự động hoặc bị hệ điều hành kết thúc. Cần xác minh hệ thống phục hồi đúng trạng thái sau khi khởi động lại.

### 7.1. Các điểm dừng quan trọng

Với một workflow gồm nhiều bước, hãy mô phỏng dừng:

- Trước khi nhận request.
- Sau khi nhận request nhưng trước khi ghi dữ liệu.
- Trong transaction trước commit.
- Sau commit nhưng trước khi trả response.
- Sau khi ghi dữ liệu nhưng trước khi ack message.
- Sau khi cập nhật checkpoint nhưng trước khi hoàn tất batch.
- Trong lúc flush buffer hoặc ghi file.
- Khi tiến trình đang drain request để shutdown.

Mỗi điểm dừng có thể dẫn tới trạng thái khác nhau.

### 7.2. Điều kiện sau restart

- Dịch vụ khởi động và vượt health check.
- Kết nối tới dependency được thiết lập lại.
- Request đã commit không bị thực hiện lần nữa.
- Request chưa commit được xử lý theo hợp đồng.
- Message chưa ack được giao lại hoặc khôi phục.
- Checkpoint không bỏ qua dữ liệu chưa xử lý.
- Cache hoặc trạng thái cục bộ được dựng lại đúng.
- Không còn transaction hoặc lock bị treo ngoài chính sách.
- Log và metric cho biết tiến trình đã phục hồi.

### 7.3. Graceful shutdown và abrupt termination

Graceful shutdown thường cho phép tiến trình ngừng nhận việc mới, hoàn tất hoặc hủy việc đang chạy theo chính sách, đóng kết nối và giải phóng tài nguyên.

Abrupt termination không có cơ hội chạy cleanup. Test cần bao phủ cả hai:

| Tình huống | Kỳ vọng |
|---|---|
| Graceful shutdown khi không có tải | Đóng sạch, restart được |
| Graceful shutdown khi có request | Request được hoàn tất hoặc trả trạng thái xác định |
| Abrupt termination trước commit | Không có dữ liệu một phần |
| Abrupt termination sau commit | Retry không tạo tác động lần hai |
| Restart khi có backlog | Message tiếp tục được xử lý đúng |
| Restart nhiều lần liên tiếp | Không làm hỏng checkpoint hoặc tăng lỗi |

Không giả định cleanup luôn chạy khi process bị kill.

## 8. Kiểm thử mất kết nối và lỗi mạng

Network failure có thể xuất hiện dưới nhiều dạng:

- Connection refused.
- Connection reset.
- Timeout.
- Packet loss.
- Latency cao.
- DNS không phân giải được.
- Kết nối chỉ mất theo một chiều.
- Kết nối chập chờn.
- Kết nối được khôi phục nhưng session cũ không còn hợp lệ.

### 8.1. Phân biệt lỗi trước và sau khi server xử lý

Client có thể timeout trước khi server nhận request, trong lúc server xử lý hoặc sau khi server đã commit. Các trường hợp này có hậu quả khác nhau.

Test nên kiểm tra:

- Request có tới server không?
- Server đã bắt đầu xử lý chưa?
- Transaction đã commit chưa?
- Client có nhận response không?
- Retry dùng cùng request ID hoặc idempotency key không?
- Có thể tra cứu kết quả bằng một API trạng thái không?

Một lỗi mạng không chứng minh thao tác nghiệp vụ chưa xảy ra.

### 8.2. Phục hồi kết nối

Sau khi mạng trở lại:

- Connection pool loại bỏ connection hỏng.
- Client tạo kết nối mới.
- DNS hoặc service discovery cập nhật theo chính sách.
- Request retry có giới hạn.
- Không gửi lại thao tác không idempotent nếu chưa xác định trạng thái.
- Queue và backlog được xử lý theo tốc độ an toàn.
- Error rate giảm về mức bình thường.

### 8.3. Kiểm tra timeout

Timeout cần được xác định theo từng phụ thuộc và loại thao tác. Timeout quá dài có thể giữ tài nguyên và làm cạn pool; timeout quá ngắn có thể tạo retry không cần thiết.

Test nên xác minh:

- Timeout được áp dụng ở đúng lớp.
- Request hết thời gian được kết thúc hoặc chuyển trạng thái theo hợp đồng.
- Tài nguyên được giải phóng.
- Retry không tạo bão request.
- Tổng thời gian người dùng chờ nằm trong mục tiêu.
- Timeout không bị nhầm với lỗi chắc chắn chưa commit.

## 9. Kiểm thử database failover và tính toàn vẹn giao dịch

Database thường lưu trạng thái có giá trị cao. Failover phải khôi phục khả năng đọc/ghi mà không tạo dữ liệu phân kỳ hoặc xác nhận giao dịch chưa bền vững.

### 9.1. Tình huống cần kiểm tra

- Primary mất kết nối.
- Primary dừng đột ngột.
- Replica bị chậm.
- Replica không nhận được log mới.
- Failover xảy ra khi có giao dịch đang chạy.
- Client còn giữ connection pool cũ.
- Node cũ quay lại sau khi node mới đã được thăng cấp.
- Có nguy cơ hai node cùng nhận ghi (split brain).

### 9.2. Kết quả cần xác minh

- Node dự phòng được chọn theo chính sách.
- Chỉ một writer hợp lệ được chấp nhận.
- Giao dịch đã xác nhận không bị mất vượt RPO.
- Giao dịch chưa xác nhận có trạng thái xác định hoặc có thể tra cứu.
- Unique constraint và foreign key vẫn được bảo đảm.
- Không có giao dịch được áp dụng hai lần.
- Connection pool kết nối lại node phù hợp.
- Ứng dụng phục vụ lại trong mục tiêu RTO.

### 9.3. Split brain và fencing

Split brain xảy ra khi nhiều node cùng tin rằng mình là primary hoặc cùng nhận ghi. Điều này có thể tạo hai lịch sử dữ liệu khác nhau.

Test cần xác minh cơ chế quorum, lease, fencing token hoặc cơ chế bảo vệ tương ứng ngăn writer cũ tiếp tục ghi sau khi failover. Chỉ kiểm tra rằng node mới nhận ghi là chưa đủ; phải xác minh node cũ không thể tạo nhánh dữ liệu cạnh tranh.

### 9.4. Kiểm tra giao dịch đang xử lý

Với giao dịch thanh toán hoặc đăng ký:

- Nếu commit đã thành công, dữ liệu phải còn sau failover.
- Nếu rollback, không được có tác động một phần.
- Nếu client không nhận response, trạng thái phải có thể tra cứu.
- Retry cùng idempotency key không tạo giao dịch thứ hai.
- Ledger hoặc bảng audit khớp với trạng thái nghiệp vụ.

## 10. Backup, restore và point-in-time recovery

Backup chỉ có giá trị khi có thể khôi phục và dữ liệu khôi phục đáp ứng yêu cầu. Một file backup tồn tại hoặc job backup báo thành công không chứng minh quy trình phục hồi hoạt động.

### 10.1. Các loại backup

Tùy hệ thống có thể có:

- Full backup.
- Incremental backup.
- Differential backup.
- Snapshot của volume hoặc database.
- Backup log giao dịch.
- Export dữ liệu ở cấp ứng dụng.
- Replication sang vùng khác.

Mỗi loại có cách khôi phục, thời gian và điểm phục hồi khác nhau. Test phải theo đúng chiến lược được sử dụng.

### 10.2. Kiểm tra khả năng restore

Một bài test restore nên xác minh:

- Backup đúng nguồn và đúng phiên bản.
- File hoặc snapshot có thể đọc.
- Mã hóa và quyền truy cập hoạt động.
- Khóa giải mã có sẵn theo quy trình.
- Restore hoàn tất trong mục tiêu thời gian.
- Schema và dữ liệu nhất quán.
- Index, constraint và quan hệ được khôi phục.
- Ứng dụng có thể kết nối và đọc/ghi.
- Bằng chứng phục hồi được lưu lại.

### 10.3. Point-in-time recovery

Point-in-time recovery (PITR) cho phép khôi phục dữ liệu về một thời điểm trong phạm vi log và backup còn hiệu lực.

Test cần xác minh:

- Có thể chọn thời điểm mục tiêu.
- Dữ liệu trước thời điểm đó được khôi phục.
- Giao dịch sau thời điểm đó không xuất hiện trong trạng thái phục hồi.
- Giao dịch đã commit trước thời điểm đó không bị thiếu.
- Timezone và độ chính xác thời gian được hiểu đúng.
- Các bước mở lại ghi và chuyển traffic tuân theo quy trình.

Ví dụ, nếu một thao tác xóa nhầm xảy ra lúc T, test PITR cần chứng minh có thể phục hồi tới thời điểm ngay trước thao tác đó theo độ chính xác mà nền tảng hỗ trợ. Không giả định có thể chọn chính xác từng mili giây nếu công cụ chỉ hỗ trợ granularity lớn hơn.

### 10.4. Backup nhất quán với ứng dụng

Backup từng database hoặc file riêng lẻ có thể không tạo thành một trạng thái nhất quán nếu dữ liệu liên quan được cập nhật ở nhiều nơi.

Cần xác định:

- Snapshot có đồng bộ transaction không?
- File và database có cùng điểm thời gian không?
- Message đang nằm trong queue được xử lý thế nào?
- Dữ liệu object storage có versioning hoặc manifest không?
- Có cần dừng ghi hoặc tạo checkpoint trước backup không?

Test restore phải kiểm tra các quan hệ xuyên hệ thống, không chỉ từng thành phần riêng.

## 11. RTO và RPO trong thiết kế test

RTO và RPO là hai mục tiêu phục hồi khác nhau:

- **RTO (Recovery Time Objective):** khoảng thời gian tối đa được chấp nhận để khôi phục dịch vụ hoặc chức năng.
- **RPO (Recovery Point Objective):** mức dữ liệu tối đa có thể mất, thường được biểu diễn bằng khoảng thời gian dữ liệu trước thời điểm sự cố.

RTO đo thời gian dịch vụ không thể thực hiện chức năng theo định nghĩa; RPO đo điểm dữ liệu có thể phục hồi. Một hệ thống có thể đạt RTO nhưng không đạt RPO, hoặc ngược lại.

### 11.1. Xác định cách đo RTO

Cần quy định:

- Bắt đầu tính từ khi fault xảy ra, khi được phát hiện hay khi dịch vụ mất khả năng phục vụ.
- Kết thúc khi health check xanh hay khi giao dịch nghiệp vụ thật sự thành công.
- Chức năng nào được xem là đã phục hồi.
- Có tính thời gian đối soát và xử lý backlog không.
- Phục hồi một phần có được tính là phục hồi không.

Một định nghĩa thực dụng thường kết thúc khi chức năng quan trọng có thể thực hiện thành công theo hợp đồng và hệ thống đáp ứng ngưỡng ổn định đã định, không chỉ khi tiến trình đã khởi động.

### 11.2. Xác định cách đo RPO

Cần làm rõ:

- Mốc dữ liệu cuối cùng được xác nhận bền vững.
- Thời điểm sự cố.
- Nguồn timestamp hoặc transaction sequence.
- Giao dịch đã nhận response thành công có phải được bảo toàn tuyệt đối không.
- Giao dịch đang xử lý được phân loại thế nào.
- Dữ liệu phát sinh ở hệ thống phụ có được tính không.

Nếu một request nhận xác nhận commit, hợp đồng có thể yêu cầu dữ liệu đó không được mất dù RPO tổng thể cho phép mất một khoảng dữ liệu gần nhất. Phải ghi rõ ngoại lệ và quy tắc bền vững.

### 11.3. Ví dụ đánh giá RTO/RPO

Giả sử yêu cầu đã phê duyệt:

- Chức năng ghi đơn phải phục hồi trong thời gian tối đa RTO được chỉ định.
- Mất dữ liệu giao dịch không vượt RPO được chỉ định.
- Mọi đơn đã trả response thành công phải còn sau phục hồi.

Trong test:

1. Ghi nhận thời điểm và sequence của giao dịch.
2. Tạo fault.
3. Ghi nhận thời điểm chức năng ghi ngừng phục vụ.
4. Thực hiện failover hoặc restore.
5. Gửi probe nghiệp vụ.
6. Ghi nhận thời điểm probe thành công ổn định.
7. Đối soát các giao dịch trước và sau điểm phục hồi.
8. Tính RTO và khoảng dữ liệu mất.
9. So sánh với mục tiêu đã phê duyệt.

Không dùng số liệu giả định của ví dụ làm ngưỡng mặc định cho hệ thống khác.

## 12. Retry, backoff và circuit breaker

Retry giúp vượt qua lỗi tạm thời, nhưng retry không có giới hạn có thể làm hệ thống quá tải hơn khi sự cố đang xảy ra.

### 12.1. Retry có kiểm soát

Test cần xác minh:

- Chỉ retry lỗi được phân loại là tạm thời.
- Số lần retry tối đa được tuân thủ.
- Có backoff phù hợp.
- Có jitter nếu thiết kế cần tránh nhiều client retry cùng thời điểm.
- Request không idempotent không bị gửi lại mù quáng.
- Tổng thời gian retry nằm trong giới hạn.
- Lỗi cuối cùng được trả về hoặc đưa vào xử lý tiếp theo theo hợp đồng.

### 12.2. Exponential backoff

Một chính sách có thể tăng thời gian chờ sau mỗi lần retry:

\[
delay_n = \min(delay_{max}, delay_{base} \times 2^n)
\]

Có thể thêm jitter để phân tán thời điểm retry. Công thức và giới hạn thực tế phải theo cấu hình của hệ thống.

Test nên kiểm tra xu hướng và giới hạn thời gian, tránh so sánh timestamp quá chính xác nếu scheduler hoặc network tạo sai số.

### 12.3. Circuit breaker

Circuit breaker có thể chuyển qua các trạng thái:

- Closed: request được chuyển tới dependency.
- Open: tạm chặn request khi dependency liên tục lỗi.
- Half-open: cho phép một số probe để kiểm tra phục hồi.

Test cần xác minh:

- Ngưỡng mở circuit được áp dụng.
- Khi open, request được xử lý theo fallback hoặc lỗi có kiểm soát.
- Không tạo tải lớn lên dependency đang lỗi.
- Sau thời gian chờ, probe được giới hạn.
- Dependency phục hồi thì circuit đóng lại.
- Một probe thất bại không gây chuyển trạng thái sai.
- Metric và log thể hiện trạng thái circuit.

### 12.4. Tránh retry storm

Một retry storm xảy ra khi nhiều client đồng loạt retry, làm dependency quá tải hơn. Có thể kiểm tra:

- Số request tới dependency trong thời gian fault.
- Tác động của backoff và jitter.
- Hạn mức retry toàn hệ thống.
- Queue và connection pool.
- Khả năng phục hồi sau khi dependency trở lại.
- Không tạo backlog vượt khả năng xử lý.

## 13. Graceful degradation và chức năng dự phòng

Graceful degradation là khả năng duy trì chức năng quan trọng khi một phần hệ thống không sẵn sàng, bằng cách giảm hoặc tạm ngừng chức năng ít quan trọng theo hợp đồng.

Ví dụ:

- Khi dịch vụ gợi ý khóa học lỗi, người dùng vẫn xem được danh sách khóa học.
- Khi dịch vụ thông báo lỗi, đăng ký vẫn được ghi nhận và thông báo được xếp hàng.
- Khi analytics không sẵn sàng, giao dịch chính vẫn hoàn tất.
- Khi cache mất, hệ thống đọc database với giới hạn tải hoặc chế độ bảo vệ.
- Khi dịch vụ tìm kiếm lỗi, người dùng vẫn có thể truy cập nội dung qua danh mục cơ bản.

### 13.1. Xác định chức năng cốt lõi và phụ trợ

| Chức năng | Khi dependency lỗi | Hành vi cần xác minh |
|---|---|---|
| Đăng nhập | Identity provider lỗi | Lỗi rõ ràng hoặc dùng cơ chế dự phòng được phê duyệt |
| Đăng ký khóa học | Notification lỗi | Đăng ký vẫn đúng; thông báo được xử lý sau |
| Thanh toán | Provider không rõ trạng thái | Không xác nhận sai; cho phép tra cứu hoặc reconciliation |
| Gợi ý | Recommendation service lỗi | Ẩn hoặc dùng fallback |
| Báo cáo | Analytics lỗi | Thông báo chưa sẵn sàng; không ảnh hưởng ghi dữ liệu |
| Tìm kiếm | Search index lỗi | Dùng fallback nếu hợp đồng cho phép |

Không được biến degraded mode thành cách bỏ qua quy tắc bảo mật hoặc dữ liệu. Ví dụ, nếu identity provider lỗi, không được tự động cho phép người dùng chưa xác thực.

### 13.2. Kiểm tra fallback

Fallback cần có oracle rõ:

- Nội dung thay thế có hợp lệ không?
- Có đánh dấu dữ liệu cũ hoặc chưa cập nhật không?
- Có giới hạn chức năng nào được hiển thị không?
- Có tránh trả dữ liệu nhạy cảm từ cache không?
- Có thể quay lại chức năng đầy đủ khi dependency phục hồi không?

### 13.3. Kiểm tra phục hồi sau degraded mode

Sau khi dependency trở lại:

- Request mới được xử lý theo luồng bình thường.
- Queue hoặc backlog được xử lý đúng.
- Dữ liệu fallback không ghi đè dữ liệu chính xác.
- Cache được làm mới theo chính sách.
- Không phát lại tác động phụ ngoài ý muốn.
- Metric degraded mode trở về trạng thái bình thường.

## 14. Bulkhead và cô lập lỗi

Bulkhead chia tài nguyên thành các vùng độc lập để lỗi hoặc quá tải ở một phần không làm sập toàn hệ thống.

Ví dụ:

- Connection pool riêng cho payment và reporting.
- Thread pool riêng cho tác vụ nền.
- Giới hạn concurrency cho từng dependency.
- Queue riêng cho thông báo và giao dịch.
- Hạn mức theo tenant hoặc nhóm request.

### 14.1. Tình huống kiểm thử

- Một dependency chậm làm cạn pool của chính nó.
- Một tenant tạo tải lớn.
- Một queue có backlog lớn.
- Worker của tác vụ nền bị treo.
- Request reporting tiêu thụ nhiều CPU.
- Một nhóm request hết quota.

### 14.2. Kết quả mong đợi

- Tác vụ quan trọng vẫn có tài nguyên.
- Lỗi không lan sang pool độc lập.
- Request bị giới hạn nhận phản hồi rõ ràng.
- Không tạo starvation cho tenant hoặc chức năng khác.
- Khi tải giảm, tài nguyên được giải phóng và hệ thống phục hồi.

Test cần xác định giới hạn nào là cam kết. Không chỉ kiểm tra một request lỗi mà phải quan sát cả các chức năng độc lập.

## 15. Kiểm thử storage và dung lượng tài nguyên

Storage có thể đầy, chậm, chỉ đọc hoặc mất kết nối. CPU và memory có thể cạn khiến hệ thống không phản hồi dù dependency vẫn khỏe.

### 15.1. Disk và object storage

Tình huống cần xem xét:

- Không thể ghi file.
- Đọc file chậm.
- Object storage timeout.
- Upload hoàn tất nhưng response mất.
- File tạm còn lại sau crash.
- Dung lượng đạt ngưỡng cảnh báo.
- Quyền ghi thay đổi.
- Checksum file không khớp.

Test cần xác minh:

- Dữ liệu chưa hoàn chỉnh không được công bố như file hoàn tất.
- Upload retry không tạo object trùng ngoài chính sách.
- File tạm được dọn hoặc có thể tiếp tục.
- Checksum và metadata khớp.
- Cảnh báo dung lượng được phát.
- Dịch vụ không ghi đè file hợp lệ bằng file lỗi.

### 15.2. CPU và memory pressure

Có thể mô phỏng tải CPU hoặc memory có kiểm soát trong môi trường test. Xác minh:

- Health check phản ánh đúng trạng thái.
- Timeout và queue không tăng vô hạn.
- Memory leak được nhận diện trong bài chạy đủ dài.
- Worker bị giới hạn theo tài nguyên.
- OOM hoặc restart không làm mất dữ liệu đã commit.
- Khi tải giảm, hệ thống phục hồi mà không cần trạng thái thủ công sai lệch.

Không chỉ đo trung bình. P95/P99 latency, error rate và thời gian hồi phục có thể quan trọng hơn trong thời gian fault.

## 16. Kiểm thử message broker và backlog recovery

Message broker có thể ngừng nhận message, ngừng giao message hoặc hoạt động chậm. Khi phục hồi, backlog cần được xử lý mà không làm hệ thống quá tải.

### 16.1. Các tình huống

- Broker không nhận publish.
- Consumer mất kết nối.
- Message được giao nhưng worker crash trước ack.
- Broker failover.
- Partition bị mất leader.
- Backlog tăng vượt ngưỡng.
- Message độc hại hoặc sai schema liên tục retry.
- Dead-letter queue đầy.

### 16.2. Kết quả cần xác minh

- Message đã xác nhận publish không bị mất theo delivery guarantee.
- Message chưa được ack được giao lại theo chính sách.
- Consumer idempotent.
- Thứ tự trong phạm vi được cam kết được giữ.
- Poison message không chặn vô hạn queue.
- Backlog giảm sau khi broker và consumer phục hồi.
- Tốc độ drain không làm cạn database hoặc downstream service.
- Dead-letter và retry có thể truy vết.

### 16.3. Backlog drain

Một hệ thống có thể phục hồi kết nối nhưng backlog mất nhiều giờ để xử lý. Test cần đo:

- Số message tồn đọng.
- Throughput xử lý sau phục hồi.
- Error rate.
- Tỷ lệ retry.
- Độ trễ từ lúc publish đến lúc hoàn tất.
- Tác động lên database và các dependency.

Tiêu chí backlog cần dựa trên SLA xử lý và capacity. Không nên tăng worker vô hạn để xóa backlog nhanh vì có thể gây sự cố thứ cấp.

## 17. Kiểm thử deployment và rollback phiên bản

Một release mới có thể gây lỗi khởi động, lỗi schema hoặc tăng error rate. Khả năng rollback ứng dụng cần được kiểm tra cùng khả năng tương thích dữ liệu.

### 17.1. Các tình huống

- Phiên bản mới không vượt startup health check.
- Một phần instance lỗi sau deploy.
- Schema mới không tương thích với phiên bản cũ.
- Config hoặc secret bị thiếu.
- Readiness probe thất bại.
- Rollback code trong khi migration dữ liệu đã chạy.
- Phiên bản cũ và mới cùng hoạt động trong giai đoạn rolling deploy.

### 17.2. Tiêu chí

- Traffic không được chuyển tới instance chưa sẵn sàng.
- Instance lỗi bị loại khỏi load balancer.
- Release có thể dừng hoặc rollback theo quy trình.
- Dữ liệu được tạo bởi phiên bản mới vẫn đọc được bởi phiên bản được rollback nếu hợp đồng yêu cầu.
- Không mất giao dịch đã commit.
- Không chạy migration phá vỡ tương thích ngược ngoài kế hoạch.
- Version và cấu hình được ghi nhận rõ.

### 17.3. Readiness và liveness

- **Liveness:** tiến trình còn sống và không bị kẹt theo tiêu chí health.
- **Readiness:** instance có thể nhận traffic.
- **Startup probe:** cho phép ứng dụng có thời gian khởi động trước khi đánh giá health thường xuyên.

Test cần xác minh probe phản ánh đúng trạng thái. Một instance có process sống nhưng chưa kết nối database không nhất thiết đã sẵn sàng nhận request.

## 18. Kiểm tra tính toàn vẹn dữ liệu trong và sau phục hồi

Phục hồi dịch vụ mà dữ liệu sai vẫn là thất bại. Cần xác minh trạng thái nghiệp vụ trước và sau sự cố.

### 18.1. Các loại dữ liệu cần đối soát

- Bản ghi đã xác nhận.
- Bản ghi đang xử lý.
- Giao dịch đã commit.
- Giao dịch rollback.
- Message đã publish và đã ack.
- Checkpoint và offset.
- Quan hệ cha-con.
- Số dư, tồn kho và số chỗ.
- File và checksum.
- Audit log và lịch sử trạng thái.

### 18.2. Phân loại request trong thời điểm fault

| Trạng thái request | Kỳ vọng cần xác minh |
|---|---|
| Chưa tới server | Không có tác động nghiệp vụ |
| Đã nhận nhưng chưa commit | Rollback hoặc tiếp tục theo hợp đồng |
| Đã commit, response thành công | Tác động phải còn |
| Đã commit, response bị mất | Có thể tra cứu; retry không tạo duplicate |
| Đã rollback | Không còn tác động một phần |
| Chưa rõ trạng thái | Có cơ chế reconciliation hoặc truy vấn trạng thái |

### 18.3. Invariant sau phục hồi

Ví dụ:

- Tổng debit và credit khớp theo quy tắc ledger.
- Không có đơn trùng idempotency key.
- Không có đăng ký vượt sức chứa.
- Không có message bị mất trong phạm vi delivery guarantee.
- Mọi quan hệ đều trỏ tới bản ghi tồn tại.
- Trạng thái workflow không lùi trái hợp đồng.
- Dữ liệu sau phục hồi không chứa phiên bản cũ ghi đè phiên bản mới.

Không chỉ kiểm tra count. Một tập dữ liệu có thể đúng số lượng nhưng sai chủ sở hữu hoặc sai trạng thái.

## 19. Kiểm thử bảo mật trong tình huống phục hồi

Quy trình phục hồi thường cần quyền cao, backup và dữ liệu trung gian. Test cần xác minh việc phục hồi không làm giảm bảo mật.

- Chỉ vai trò được phép mới khởi chạy restore hoặc failover.
- Backup và bản sao dữ liệu được mã hóa theo chính sách.
- Secret và khóa mã hóa có thể truy cập qua quy trình được phê duyệt.
- Quyền truy cập sau restore không rộng hơn trước.
- Tenant boundary được giữ.
- Log không ghi nội dung nhạy cảm.
- Bản sao tạm được dọn theo chính sách.
- Audit ghi nhận ai thực hiện và phạm vi thao tác.
- Quarantine không bị truy cập bởi người dùng không có quyền.

Một restore thành công nhưng mở quyền đọc toàn bộ dữ liệu cho mọi tenant là một lỗi nghiêm trọng.

## 20. Observability trong kiểm thử độ tin cậy

Không thể đánh giá phát hiện, containment và phục hồi nếu không có bằng chứng quan sát được.

### 20.1. Các nguồn quan sát

- Metrics.
- Structured logs.
- Distributed traces.
- Health checks.
- Event hoặc audit records.
- Database transaction log.
- Queue depth và consumer lag.
- Deployment và orchestration events.
- Alert history.

### 20.2. Metric hữu ích

| Metric | Mục đích |
|---|---|
| Request success/error rate | Đo tác động tới người dùng |
| Latency percentiles | Phát hiện suy giảm hiệu năng |
| Availability | Đo khả năng phục vụ theo định nghĩa |
| Restart count | Nhận diện tiến trình không ổn định |
| Queue depth | Theo dõi backlog |
| Consumer lag | Đo độ trễ xử lý |
| Connection pool usage | Phát hiện cạn kết nối |
| Database replication lag | Đánh giá nguy cơ mất dữ liệu khi failover |
| Retry count | Phát hiện retry tăng bất thường |
| Circuit state | Xác định dependency bị cô lập |
| Recovery duration | Đo thời gian phục hồi |
| Data reconciliation errors | Phát hiện sai lệch dữ liệu |

Metric cần có đơn vị, nhãn và cách tính rõ. Tránh cardinality quá cao hoặc đưa dữ liệu nhạy cảm vào label.

### 20.3. Kiểm tra cảnh báo

- Fault quan trọng có tạo alert không?
- Alert có phát hiện trong ngưỡng không?
- Có phân biệt lỗi một request với lỗi toàn dịch vụ không?
- Alert có bị lặp quá nhiều gây fatigue không?
- Khi phục hồi, alert có được resolve đúng không?
- Có alert cho backlog, replication lag hoặc RPO risk không?
- Hướng dẫn xử lý có đúng thành phần và hành động không?

Test cảnh báo cần xác minh cả tín hiệu và ngữ cảnh, không chỉ kiểm tra có một notification.

## 21. Chaos engineering và giới hạn an toàn

Chaos engineering là cách kiểm tra giả thuyết về khả năng chịu lỗi bằng cách tạo gián đoạn có kiểm soát trong hệ thống thực tế hoặc môi trường đại diện.

Một thử nghiệm chaos tốt cần:

- Giả thuyết rõ.
- Phạm vi tác động nhỏ lúc bắt đầu.
- Baseline trước thử nghiệm.
- Metric và điều kiện dừng.
- Quyền thực hiện phù hợp.
- Kế hoạch phục hồi.
- Ghi lại fault và kết quả.
- Mở rộng dần khi đã có bằng chứng.

### 21.1. Phân biệt chaos experiment và test case có kiểm soát

Test case thường có dữ liệu, bước và expected result cụ thể để xác minh một yêu cầu. Chaos experiment có thể thăm dò hành vi của một hệ thống phức tạp, nơi không phải mọi chi tiết đều biết trước.

Cả hai cần oracle hoặc giả thuyết có thể đánh giá. Chaos không phải lý do để tiêm lỗi tùy ý rồi chỉ quan sát dashboard.

### 21.2. Blast radius

Blast radius là phạm vi người dùng, dữ liệu hoặc thành phần bị ảnh hưởng bởi một fault.

Có thể giới hạn bằng:

- Một instance.
- Một worker.
- Một partition.
- Một tenant thử nghiệm.
- Một vùng staging.
- Một dependency giả lập.
- Một tỷ lệ traffic nhỏ trong thử nghiệm được phê duyệt.

Mở rộng phạm vi chỉ khi kết quả trước đó an toàn và có cơ chế dừng đáng tin cậy.

### 21.3. Điều kiện dừng

Dừng thử nghiệm nếu:

- Dữ liệu có nguy cơ mất hoặc hỏng ngoài phạm vi.
- Error rate vượt ngưỡng dừng.
- Chức năng quan trọng không còn phục vụ.
- Fault lan ra ngoài blast radius.
- Không thể quan sát trạng thái hệ thống.
- Cơ chế rollback hoặc phục hồi không hoạt động.
- Tác động tới người dùng vượt phạm vi được phê duyệt.

Điều kiện dừng cần được định nghĩa trước khi chạy.

## 22. Ví dụ thực hành: database failover

Giả sử ứng dụng có primary database và một replica đủ điều kiện failover. Hệ thống cam kết giao dịch đã xác nhận không bị mất và chức năng ghi phục hồi trong RTO đã được phê duyệt.

### 22.1. Tiền điều kiện

- Dữ liệu test có khóa và số dư ban đầu đã biết.
- Replication lag được ghi nhận.
- Ứng dụng đang xử lý tải đại diện.
- Có request tạo giao dịch và request đọc.
- Có công cụ theo dõi health, transaction và thời gian.
- Có quy trình khôi phục môi trường sau test.

### 22.2. Các bước

1. Ghi nhận baseline và sequence của các giao dịch.
2. Gửi các giao dịch có idempotency key duy nhất.
3. Tạo fault khiến primary không thể phục vụ.
4. Quan sát detection và failover.
5. Tiếp tục gửi probe nghiệp vụ theo chính sách.
6. Tra cứu các request có response không xác định.
7. Xác minh writer duy nhất sau failover.
8. Đối soát giao dịch đã xác nhận và giao dịch đang xử lý.
9. Kiểm tra replica cũ khi nó quay lại không tạo split brain.
10. Đo thời gian phục hồi và dữ liệu có thể mất.
11. Xác minh hệ thống ổn định sau khi tải bình thường trở lại.

### 22.3. Test case đại diện

| Test ID | Mục tiêu | Kết quả mong đợi |
|---|---|---|
| TC-REL-DB-01 | Phát hiện primary lỗi | Alert và failover bắt đầu theo ngưỡng |
| TC-REL-DB-02 | Bảo toàn giao dịch đã xác nhận | Giao dịch có response thành công vẫn tồn tại |
| TC-REL-DB-03 | Retry request không rõ trạng thái | Không tạo giao dịch trùng |
| TC-REL-DB-04 | Writer duy nhất | Node cũ không thể tiếp tục ghi sau fencing |
| TC-REL-DB-05 | Phục hồi trong RTO | Probe nghiệp vụ thành công trong ngưỡng |
| TC-REL-DB-06 | Kiểm tra RPO | Điểm dữ liệu phục hồi nằm trong mục tiêu |
| TC-REL-DB-07 | Đối soát sau failover | Count, ledger và quan hệ nhất quán |

### 22.4. Test case chi tiết

**TC-REL-DB-02 — Giao dịch đã xác nhận không bị mất sau failover**

- **Requirement ID:** NFR-DB-DURABILITY-01.
- **Mục tiêu:** Xác minh dữ liệu đã được xác nhận bền vững sau khi primary gặp sự cố.
- **Tiền điều kiện:** Database hoạt động bình thường; tài khoản thử nghiệm có số dư đã biết; replication và durability policy được cấu hình theo môi trường.
- **Bước thực hiện:** Gửi giao dịch với idempotency key; đợi response thành công; ghi nhận transaction ID và giá trị ledger; tạo fault trên primary; chờ failover; truy vấn transaction trên writer mới.
- **Kết quả mong đợi:** Transaction đã xác nhận vẫn tồn tại đúng một lần; số dư và ledger khớp; request tra cứu trả trạng thái đã commit.
- **Assertion:** Transaction ID tồn tại; idempotency key không tạo bản ghi thứ hai; tổng debit/credit đúng; không có writer cạnh tranh.
- **Bằng chứng:** Request/response, transaction ID, sequence, replication metric, failover event và kết quả đối soát.

## 23. Ví dụ thực hành: message broker gián đoạn

Giả sử ứng dụng ghi nhận đăng ký học viên và phát event để gửi thông báo. Nếu broker tạm thời không sẵn sàng, đăng ký vẫn phải được lưu; event được lưu qua outbox hoặc cơ chế tương đương để gửi sau.

### 23.1. Hợp đồng

- Đăng ký thành công khi dữ liệu nghiệp vụ đã commit.
- Event tương ứng không bị mất.
- Khi broker phục hồi, event được phát.
- Consumer xử lý idempotent.
- Thông báo không gửi trùng ngoài chính sách.
- Backlog được xử lý trong mục tiêu thời gian đã định.

### 23.2. Test case

**TC-REL-MSG-01 — Broker lỗi không làm mất đăng ký hoặc event**

- **Tiền điều kiện:** Broker không nhận publish; database và API vẫn khỏe.
- **Hành động:** Gửi request đăng ký hợp lệ.
- **Kết quả mong đợi:** Đăng ký được commit; event được ghi vào outbox hoặc hàng đợi bền vững theo thiết kế.
- **Assertion:** Có đúng một đăng ký; có đúng một event logic; response không tuyên bố gửi thông báo thành công nếu chưa gửi.
- **Phục hồi:** Khôi phục broker và cho dispatcher tiếp tục.
- **Assertion sau phục hồi:** Event được phát và consumer xử lý; không có đăng ký hoặc thông báo trùng.

### 23.3. Kiểm tra backlog

Ghi nhận số event trước fault, trong fault và sau phục hồi. Xác minh:

- Không mất event đã được commit.
- Backlog tăng theo lượng phát sinh.
- Backlog giảm khi consumer hoạt động.
- Throughput không làm quá tải database.
- Message lỗi được retry hoặc dead-letter theo chính sách.
- Độ trễ xử lý trở lại ngưỡng chấp nhận.

## 24. Kiểm thử restore từ backup

Giả sử cần phục hồi database từ backup và log giao dịch tới một điểm thời gian đã chọn.

### 24.1. Chuẩn bị dữ liệu

Tạo tập dữ liệu có:

- Bản ghi trước thời điểm backup.
- Bản ghi sau backup nhưng trước điểm restore.
- Bản ghi sau điểm restore.
- Quan hệ cha-con.
- Một số giao dịch có ledger.
- Một số bản ghi đã cập nhật nhiều lần.
- Một thao tác xóa có thể kiểm tra PITR.

Ghi lại snapshot và sequence của dữ liệu.

### 24.2. Tiêu chí

- Restore đúng backup.
- Log giao dịch được áp dụng tới điểm mục tiêu.
- Bản ghi đã commit trước điểm mục tiêu tồn tại.
- Bản ghi sau điểm mục tiêu không xuất hiện trong trạng thái phục hồi.
- Quan hệ và constraint hợp lệ.
- Ứng dụng kết nối và thực hiện probe thành công.
- RTO đạt mục tiêu.
- RPO nằm trong giới hạn.
- Bản sao và log tạm được xử lý theo chính sách.

### 24.3. Không kết thúc test ở bước database online

Database online chỉ chứng minh tiến trình phục hồi database đã hoàn tất ở một mức. Cần kiểm tra ứng dụng có thể đọc/ghi, các job nền hoạt động, quyền đúng và dữ liệu nghiệp vụ nhất quán.

## 25. Test case độ tin cậy và truy vết

Một test case cần nối yêu cầu, fault, phản ứng, kết quả dữ liệu và bằng chứng.

| Trường | Nội dung |
|---|---|
| Test ID | Mã test |
| NFR ID | Yêu cầu độ tin cậy nguồn |
| Risk ID | Rủi ro được giảm thiểu |
| Component | Thành phần bị tác động |
| Initial state | Trạng thái ban đầu |
| Workload | Tải và thao tác đang chạy |
| Fault | Sự cố được tạo |
| Fault scope | Phạm vi và blast radius |
| Expected behavior | Hành vi khi lỗi |
| Allowed degradation | Chức năng được phép suy giảm |
| Data invariant | Điều kiện dữ liệu phải giữ |
| Recovery action | Failover, restart, retry hoặc restore |
| RTO/RPO | Mục tiêu áp dụng |
| Observability | Metric, log, trace và alert |
| Stop condition | Điều kiện dừng thử nghiệm |
| Evidence | Dữ liệu và báo cáo |
| Result | Pass, Fail hoặc Blocked |

### 25.1. Truy vết hai chiều

Từ yêu cầu NFR, cần tìm được:

- Tình huống fault.
- Test case.
- Chỉ số và ngưỡng.
- Bằng chứng.
- Rủi ro còn lại.

Từ một test thất bại, cần truy ngược được:

- Thành phần và fault.
- Yêu cầu bị vi phạm.
- Dữ liệu hoặc người dùng bị ảnh hưởng.
- Metric và trace liên quan.
- Quyết định xử lý và test hồi quy.

Không đánh dấu một yêu cầu độ tin cậy đã được kiểm tra chỉ vì có một test tên gần giống. Cần có kết quả đo phù hợp với chính cam kết đó.

## 26. Quy trình thiết kế tình huống độ tin cậy

Có thể áp dụng quy trình sau:

1. **Đọc NFR:** xác định chức năng, điều kiện vận hành và cam kết độ tin cậy.
2. **Làm rõ phép đo:** xác định SLI, SLO, SLA, RTO và RPO liên quan.
3. **Lập bản đồ phụ thuộc:** tìm thành phần, điểm đơn lỗi và luồng dữ liệu.
4. **Phân tích rủi ro:** ưu tiên lỗi theo tác động và khả năng xảy ra.
5. **Chọn fault:** xác định loại lỗi, điểm tiêm và phạm vi.
6. **Xác định baseline:** ghi trạng thái, tải, dữ liệu và metric ban đầu.
7. **Viết giả thuyết:** mô tả hành vi dự kiến khi fault xảy ra.
8. **Xác định oracle:** response, invariant, availability, thời gian và dữ liệu.
9. **Thiết lập guardrail:** điều kiện dừng, blast radius và cách phục hồi.
10. **Thực thi fault:** tạo sự cố có kiểm soát và ghi thời điểm.
11. **Quan sát phản ứng:** detection, containment, degraded mode và recovery.
12. **Đối soát:** kiểm tra giao dịch, message, file và quan hệ dữ liệu.
13. **Đo mục tiêu:** tính RTO/RPO và các SLI có liên quan.
14. **Kiểm tra ổn định:** tiếp tục probe sau khi phục hồi.
15. **Lưu bằng chứng:** trace, metric, log, snapshot và báo cáo.
16. **Tạo regression test:** giữ lại tình huống gây lỗi và xác minh sau sửa.

### 26.1. Mẫu giả thuyết fault

Có thể ghi theo cấu trúc:

- **Bối cảnh:** hệ thống đang phục vụ chức năng nào?
- **Fault:** thành phần nào gặp lỗi và theo cách nào?
- **Tác động dự kiến:** chức năng nào có thể bị ảnh hưởng?
- **Hành vi mong đợi:** hệ thống phát hiện, cô lập hoặc suy giảm thế nào?
- **Invariant:** dữ liệu hoặc trạng thái nào không được vi phạm?
- **Recovery:** điều kiện nào chứng minh đã phục hồi?
- **Measurement:** chỉ số và ngưỡng nào được dùng?
- **Stop condition:** khi nào phải dừng thử nghiệm?

## 27. Phân loại kết quả kiểm thử

Không phải mọi thử nghiệm không hoàn tất đều là Pass hoặc Fail.

| Kết quả | Ý nghĩa |
|---|---|
| Pass | Fault được áp dụng đúng, oracle được kiểm tra và mọi tiêu chí đạt |
| Fail | Có bằng chứng hệ thống vi phạm yêu cầu hoặc invariant |
| Blocked | Không thể thực hiện vì môi trường, quyền hoặc dependency chưa sẵn sàng |
| Inconclusive | Fault không được kích hoạt đúng, bằng chứng thiếu hoặc oracle không đủ rõ |
| Aborted | Dừng theo điều kiện an toàn hoặc sự cố ngoài dự kiến |

Nếu fault injection thất bại và hệ thống không thực sự gặp fault, không thể ghi Pass cho khả năng chịu lỗi. Nếu test bị dừng để bảo vệ môi trường, cần ghi rõ lý do và phạm vi chưa kiểm tra.

### 27.1. Phân biệt lỗi sản phẩm và lỗi môi trường

Một lần test có thể thất bại do:

- Fault không được áp dụng.
- Môi trường test thiếu tài nguyên.
- Đồng hồ không đồng bộ.
- Dependency ngoài phạm vi gặp lỗi.
- Test harness mất kết nối.
- Metric hoặc log bị thiếu.
- Sản phẩm thật sự không phục hồi đúng.

Cần giữ bằng chứng để phân loại, không tự quy lỗi cho sản phẩm hoặc môi trường khi chưa đủ dữ liệu.

## 28. Những sai sót thường gặp

**Chỉ kiểm tra health endpoint:** Health xanh không chứng minh chức năng nghiệp vụ hoạt động. Hãy gửi probe thực hiện luồng quan trọng và xác minh dữ liệu.

**Chỉ kiểm tra process restart:** Process sống lại không chứng minh request, transaction, queue và cache đã phục hồi đúng.

**Coi backup thành công là restore thành công:** Phải thực hiện restore rehearsal và kiểm tra dữ liệu sau phục hồi.

**Không định nghĩa RTO/RPO:** Không thể kết luận “phục hồi nhanh” hoặc “mất ít dữ liệu” nếu thiếu điểm bắt đầu, điểm kết thúc và cách đo.

**Dùng RTO thay cho RPO:** Dịch vụ có thể phục hồi nhanh nhưng mất dữ liệu vượt mức cho phép. Cần đo riêng.

**Không phân biệt request đã commit và chưa commit:** Timeout có thể xảy ra sau commit. Cần tra cứu trạng thái và kiểm tra idempotency.

**Retry không giới hạn:** Retry có thể tạo tải dây chuyền. Hãy kiểm tra backoff, giới hạn và circuit breaker.

**Chỉ test một thành phần:** Một lỗi dependency có thể làm cạn thread pool hoặc connection pool của toàn hệ thống. Hãy kiểm tra blast radius và bulkhead.

**Không kiểm tra degraded mode:** Dịch vụ có thể tiếp tục nhưng trả dữ liệu sai hoặc bỏ qua quy tắc bảo mật. Hãy xác định chức năng nào được phép suy giảm.

**Không đối soát backlog:** Queue có thể hoạt động trở lại nhưng message bị mất, trùng hoặc xử lý sai thứ tự.

**Dùng sleep để chờ phục hồi:** Sleep cố định dễ tạo flaky test. Hãy poll trạng thái theo điều kiện và deadline rõ.

**Không lưu baseline:** Thiếu số liệu trước fault khiến khó xác định mức suy giảm và thời gian phục hồi.

**Tiêm nhiều fault cùng lúc quá sớm:** Không biết nguyên nhân của kết quả. Bắt đầu bằng fault đơn rồi tăng dần độ phức tạp.

**Không có điều kiện dừng:** Thử nghiệm có thể lan rộng ngoài phạm vi. Hãy xác định blast radius và kill condition trước.

**Kết thúc khi metric vừa xanh:** Hệ thống có thể còn backlog, dữ liệu sai hoặc lỗi lặp. Hãy xác minh trạng thái ổn định và reconciliation.

**Không kiểm tra quyền sau restore:** Phục hồi dữ liệu có thể làm thay đổi owner, tenant hoặc ACL. Hãy kiểm tra bảo mật cùng dữ liệu.

## 29. Checklist nghiệm thu độ tin cậy, gián đoạn và khôi phục

- Yêu cầu độ tin cậy đã có điều kiện và phép đo rõ chưa?
- Reliability, availability và resilience đã được phân biệt chưa?
- SLI/SLO/SLA liên quan đã được xác định chưa?
- Chức năng quan trọng và dữ liệu trọng yếu đã được lập danh sách chưa?
- Dependency và điểm đơn lỗi đã được xác định chưa?
- Fault scenario có phạm vi và giả thuyết rõ chưa?
- Baseline và trạng thái ban đầu đã được ghi chưa?
- Fault được áp dụng có thể xác minh không?
- Detection và containment có nằm trong ngưỡng không?
- Degraded mode có giữ đúng quy tắc nghiệp vụ và bảo mật không?
- Restart và crash recovery đã được kiểm tra tại các điểm commit quan trọng chưa?
- Retry, backoff, circuit breaker và idempotency đã được kiểm tra chưa?
- Database failover có writer duy nhất và dữ liệu nhất quán không?
- Backup đã được restore thử chưa?
- PITR có khôi phục đúng điểm dữ liệu không?
- RTO và RPO được tính theo định nghĩa đã phê duyệt chưa?
- Queue backlog và message retry có được đối soát không?
- Dữ liệu, ledger, quan hệ và audit trail có invariant đúng không?
- Quyền, tenant và dữ liệu nhạy cảm có được bảo vệ sau phục hồi không?
- Metric, log, trace và alert có đủ bằng chứng không?
- Có điều kiện dừng và quy trình phục hồi môi trường không?
- Hệ thống đã ổn định sau recovery và backlog drain chưa?
- Test thất bại có trace và dữ liệu để tái hiện không?
- Rủi ro chưa được kiểm tra đã được ghi nhận chưa?

## Kết luận

Thiết kế tình huống độ tin cậy cần bắt đầu từ cam kết đo lường được và rủi ro của chức năng, dữ liệu cùng các phụ thuộc. Mỗi test phải mô tả fault, phạm vi tác động, phản ứng mong đợi, bất biến dữ liệu, cách phục hồi và bằng chứng đo lường. Kiểm tra restart, failover, backup/restore, retry, degraded mode và backlog cần xác minh cả khả năng phục vụ lẫn tính toàn vẹn sau sự cố. Khi RTO, RPO, điều kiện ổn định và tiêu chí dừng được định nghĩa rõ, nhóm có thể đánh giá khả năng chịu lỗi và phục hồi bằng kết quả tái hiện được thay vì chỉ dựa vào trạng thái health hoặc thông báo job hoàn tất.
