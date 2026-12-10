# Đặt giả thuyết về hành vi trước, trong và sau sự cố

Một bài kiểm thử độ tin cậy có giá trị cần trả lời một câu hỏi có thể kiểm chứng: khi một điều kiện lỗi xuất hiện, hệ thống sẽ duy trì chức năng nào, suy giảm ra sao, phát hiện và phản ứng thế nào, rồi phục hồi đến trạng thái ổn định trong bao lâu? Nếu chỉ ghi “hệ thống phải chịu được lỗi” thì nhóm chưa có tiêu chí để chọn cách tiêm lỗi, xác định tín hiệu cần quan sát hoặc kết luận thử nghiệm đạt hay không.

Thiết kế thí nghiệm bắt đầu bằng một giả thuyết rõ ràng về hành vi **trước, trong và sau sự cố**. Giả thuyết dựa trên kiến trúc, SLI/SLO, dependency, cơ chế dự phòng, RTO/RPO và yêu cầu nghiệp vụ. Sau đó nhóm xác định trạng thái ổn định ban đầu, điều kiện thử, phạm vi tác động, tín hiệu quan sát, tiêu chí dừng, cách khôi phục và bằng chứng cần lưu.

Bài học này thuộc chương **Thiết kế thí nghiệm** của module **kiểm thử độ tin cậy**. Nội dung tập trung vào cách viết giả thuyết có thể bác bỏ hoặc xác nhận, tổ chức thí nghiệm an toàn và phân tích hành vi của hệ thống trong toàn bộ vòng đời sự cố.

## 1. Giả thuyết kiểm thử độ tin cậy là gì?

Giả thuyết (hypothesis) là một phát biểu dự đoán hành vi có thể quan sát được của hệ thống khi một điều kiện cụ thể xảy ra. Một giả thuyết tốt nêu rõ:

- **Điều kiện kích hoạt:** lỗi hoặc thay đổi nào sẽ được đưa vào, ví dụ dependency timeout, một replica dừng hoặc độ trễ mạng tăng.
- **Phạm vi:** service, endpoint, tenant, tỷ lệ traffic, node hoặc vùng nào bị tác động.
- **Hành vi dự kiến:** hệ thống tiếp tục phục vụ, chuyển dự phòng, giới hạn retry, suy giảm có kiểm soát hoặc từ chối an toàn như thế nào.
- **Chỉ số và bằng chứng:** SLI, metric, log, trace, sự kiện điều phối và kiểm tra dữ liệu nào dùng để đánh giá.
- **Tiêu chí đạt:** ngưỡng định lượng hoặc điều kiện nghiệp vụ cần thỏa mãn.
- **Điều kiện bác bỏ và dừng:** dấu hiệu nào cho thấy giả thuyết sai hoặc thí nghiệm phải dừng để bảo vệ môi trường.

Ví dụ, phát biểu “circuit breaker hoạt động tốt” chưa phải giả thuyết đủ rõ. Có thể viết:

> Khi inventory service timeout trong 3 phút ở 10% traffic thử nghiệm, order service mở circuit breaker trong ngưỡng đã cấu hình, giữ tỷ lệ hoàn tất đơn trong mục tiêu degraded-mode, không tạo đơn trùng và phục hồi luồng đặt hàng sau khi dependency hoạt động lại.

Giả thuyết này có thể kiểm tra bằng thời gian mở circuit breaker, tỷ lệ lỗi, latency, số lần retry, số đơn tạo mới và trạng thái sau phục hồi. Nếu bất kỳ điều kiện nào không đạt, nhóm có dữ liệu để xác định giả định nào cần sửa.

Giả thuyết không cần khẳng định trước kết quả chắc chắn. Nó cần mô tả dự đoán đủ cụ thể để kết quả có thể xác nhận, bác bỏ hoặc cho thấy chưa đủ bằng chứng.

## 2. Phân tích hành vi theo ba giai đoạn

Một thí nghiệm reliability nên xem xét ba giai đoạn liên tiếp. Chỉ quan sát thời điểm tiêm lỗi có thể bỏ sót vấn đề tích lũy trước sự cố hoặc lỗi còn tồn tại sau khi điều kiện lỗi đã được gỡ bỏ.

### 2.1. Trước sự cố: trạng thái ổn định và điều kiện nền

Trước khi tiêm lỗi, hệ thống phải ở trạng thái đủ ổn định để làm baseline. Nhóm cần xác minh:

- Các service và dependency quan trọng đang healthy.
- Hành trình nghiệp vụ mẫu hoạt động đúng, không chỉ health check ở cấp process.
- Tỷ lệ thành công, latency, throughput và saturation nằm trong phạm vi baseline.
- Queue depth, consumer lag, connection pool và tài nguyên không tăng bất thường.
- Dữ liệu thử có thể đối soát; các invariant nghiệp vụ đang được thỏa mãn.
- Monitoring, alert, log, trace và timestamp hoạt động.
- Tải, phiên bản, cấu hình và topology được ghi lại.
- Điều kiện dừng, người điều hành và quy trình khôi phục đã sẵn sàng.

**Steady state (trạng thái ổn định)** là trạng thái vận hành được dùng làm mốc so sánh. Nó không nhất thiết có nghĩa mọi metric đứng yên; tải thực tế có thể dao động. Điều quan trọng là các tín hiệu nằm trong dải bình thường đã xác định và không có xu hướng suy giảm khiến kết quả thử nghiệm bị nhiễu.

Baseline nên bao gồm cả tín hiệu kỹ thuật và tín hiệu nghiệp vụ. Ví dụ, API có thể có CPU thấp và latency tốt nhưng số đơn tạo thành công lại thấp do lỗi logic hoặc dữ liệu. Vì vậy cần đo từ góc nhìn người dùng, kết hợp metric nội bộ.

### 2.2. Trong sự cố: phản ứng và giới hạn lan truyền

Khi điều kiện lỗi được tiêm vào, nhóm quan sát hệ thống phát hiện, phản ứng và bảo vệ các thành phần khác như thế nào.

Các câu hỏi cần đặt ra:

- Monitoring phát hiện dấu hiệu bất thường sau bao lâu?
- Alert có được phát đúng ngưỡng và định tuyến đến đúng người không?
- Timeout, retry, backoff, jitter và circuit breaker có hoạt động như thiết kế không?
- Load balancer hoặc scheduler có chuyển traffic khỏi thành phần lỗi không?
- Replica còn lại có đủ capacity khi nhận tải bổ sung không?
- Backpressure hoặc load shedding có bảo vệ chức năng quan trọng không?
- Người dùng nhìn thấy trạng thái rõ ràng và có thể thử lại an toàn không?
- Có ghi trùng, mất, sai thứ tự hoặc cập nhật một phần dữ liệu không?
- Lỗi có lan sang service hoặc failure domain khác không?

Nên ghi timestamp cho các mốc quan trọng: impact start, detected, alert fired, acknowledged, first effective action, mitigated và service restored. Việc ghi mốc cho phép tính thời gian phát hiện, phản ứng, giảm thiểu và phục hồi sau này.

Trong giai đoạn này, nhóm cần so sánh tín hiệu quan sát với tiêu chí đạt và điều kiện dừng. Nếu hệ thống vượt ngưỡng an toàn, dữ liệu có nguy cơ sai hoặc traffic thử bắt đầu ảnh hưởng tenant ngoài phạm vi, phải dừng theo quy trình đã định.

### 2.3. Sau sự cố: khôi phục và xác minh

Gỡ fault injection không đồng nghĩa thí nghiệm đã hoàn tất. Sau khi điều kiện lỗi kết thúc, hệ thống có thể vẫn còn backlog, retry, replica lag, connection cũ, dữ liệu chưa đối soát hoặc cấu hình tạm thời.

Cần xác minh:

- Dependency đã trở lại trạng thái bình thường và các kết nối được tái lập an toàn.
- Circuit breaker chuyển trạng thái đúng; retry không tạo một đợt quá tải mới.
- Queue và backlog được xử lý theo giới hạn; consumer lag trở lại mục tiêu.
- Dữ liệu không bị mất, ghi trùng hoặc sai lệch; giao dịch đang chờ được đối soát.
- Replica và các bản sao dữ liệu hội tụ theo quy tắc consistency.
- Hành trình nghiệp vụ đạt SLI/SLO và duy trì ổn định trong cửa sổ xác nhận.
- Failback hoặc phục hồi topology không tạo split-brain hay ghi đồng thời ngoài dự kiến.
- RTO/RPO thực tế được tính từ timestamp và dữ liệu phục hồi.
- Mọi thay đổi tạm thời trong thí nghiệm đã được hoàn tác hoặc ghi nhận rõ.

**Recovery validation (xác minh phục hồi)** phải dựa trên hành vi nghiệp vụ và bằng chứng dữ liệu. Một health check xanh chỉ cho biết một thành phần đáp ứng kiểm tra đó; nó không chứng minh người dùng đã hoàn tất được hành trình hoặc dữ liệu đã nhất quán.

## 3. Cấu trúc của một giả thuyết có thể kiểm chứng

Có thể dùng mẫu sau để viết giả thuyết:

> Khi **[điều kiện lỗi]** xảy ra với **[phạm vi và tải]**, hệ thống **[hành vi dự kiến]**, giữ **[SLI hoặc invariant]** trong **[ngưỡng]**, và sau khi lỗi được gỡ sẽ **[điều kiện phục hồi]** trong **[thời gian]**.

Một giả thuyết nên có những thành phần sau:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| Trigger | Ta tạo hoặc mô phỏng điều kiện gì? | Inventory API timeout trong 3 phút |
| Scope | Tác động đến đâu? | 10% traffic của test tenant |
| Load | Điều kiện tải nào được dùng? | Tải đại diện giờ cao điểm |
| Expected behavior | Hệ thống được dự đoán phản ứng thế nào? | Circuit breaker mở, request được xử lý theo degraded mode |
| SLI/invariant | Điều gì phải được giữ? | Không tạo đơn trùng; tỷ lệ hoàn tất nằm trong mục tiêu |
| Guardrail | Điều gì không được vượt qua? | Không ảnh hưởng tenant khác; không chấp nhận giao dịch chưa xác nhận |
| Recovery | Khi bỏ lỗi, điều gì phải xảy ra? | Backlog được xử lý, đơn được đối soát, latency trở lại baseline |
| Time target | Phải phục hồi trong bao lâu? | Trong RTO đã phê duyệt |
| Evidence | Dùng dữ liệu nào để kết luận? | Metric, trace, log, transaction audit và timeline |

Cần phân biệt **expected behavior** với **acceptance criteria**. Expected behavior mô tả điều nhóm dự đoán; acceptance criteria xác định điều kiện đo được để quyết định đạt hay không. Ví dụ, dự đoán “retry có giới hạn” cần được chuyển thành tiêu chí như “không quá N lần retry cho một request trong cửa sổ T”, theo cấu hình và yêu cầu của hệ thống.

## 4. Đặt giả thuyết từ yêu cầu và failure mode

Giả thuyết cần xuất phát từ yêu cầu dịch vụ và failure mode thực tế, không chọn lỗi ngẫu nhiên chỉ vì công cụ có thể tiêm lỗi đó.

Một quy trình hữu ích:

1. Chọn hành trình người dùng quan trọng.
2. Xác định SLI/SLO, RTO/RPO và invariant dữ liệu liên quan.
3. Vẽ dependency và failure domain của hành trình.
4. Chọn failure mode có thể làm vi phạm yêu cầu.
5. Viết dự đoán hành vi trước, trong và sau lỗi.
6. Xác định tín hiệu đo và ngưỡng chấp nhận.
7. Xác định điều kiện dừng và cách phục hồi.
8. Kiểm tra giả thuyết có thể được xác nhận hoặc bác bỏ bằng dữ liệu thu thập hay không.

Ví dụ với dịch vụ thanh toán:

- **Yêu cầu:** không ghi nhận thanh toán thành công khi nhà cung cấp chưa xác nhận.
- **Failure mode:** payment provider timeout sau khi đã nhận request nhưng trước khi client nhận phản hồi.
- **Rủi ro:** client retry có thể tạo khoản thu trùng hoặc đơn hàng sai trạng thái.
- **Giả thuyết:** cùng một idempotency key chỉ tạo tối đa một khoản thu; đơn chưa có kết quả xác nhận ở trạng thái pending/unknown; khi provider phục hồi, hệ thống đối soát và đưa đơn về trạng thái đúng.
- **Bằng chứng:** payment transaction ID, idempotency key, request/response log, callback, trạng thái đơn và kết quả đối soát.

Giả thuyết này kiểm tra cả lúc lỗi xảy ra và sau khi dependency phục hồi. Nếu chỉ xác minh API trả timeout, nhóm chưa biết liệu giao dịch đã được nhà cung cấp xử lý hay chưa.

## 5. Chọn tín hiệu và tiêu chí đạt

Một thí nghiệm cần đo đúng thuộc tính mà giả thuyết đề cập. Không nên thu thập thật nhiều metric nhưng không biết metric nào quyết định kết luận.

### 5.1. Tín hiệu từ góc nhìn người dùng

- Tỷ lệ hoàn tất hành trình.
- Tỷ lệ request hợp lệ thành công.
- Latency p50, p95, p99 theo endpoint hoặc hành trình.
- Tỷ lệ timeout và lỗi có thể quan sát ở client.
- Số giao dịch pending, bị từ chối hoặc cần thử lại.
- Tính đúng đắn của kết quả nghiệp vụ.

### 5.2. Tín hiệu bên trong hệ thống

- CPU, memory, disk I/O, network throughput và packet loss.
- Thread pool, connection pool, file descriptor và số lượng process.
- Queue depth, consumer lag, retry count và dead-letter queue.
- Circuit breaker state, timeout, rate limit và load shedding.
- Replica health, replication lag, quorum và failover event.
- Metric từ dependency và dịch vụ bên ngoài.

### 5.3. Bằng chứng về dữ liệu và phục hồi

- Transaction ID, idempotency key và audit log.
- Số bản ghi trước và sau thí nghiệm.
- Invariant nghiệp vụ và kết quả reconciliation.
- Checkpoint, log sequence number hoặc message offset khi phù hợp.
- Timestamp sự cố, phát hiện, failover, phục hồi và giao dịch thành công đầu tiên.
- Kết quả đo RTO/RPO.

Một tiêu chí đạt nên cụ thể. Ví dụ:

- Tỷ lệ hoàn tất hành trình đặt hàng không thấp hơn ngưỡng thử nghiệm đã phê duyệt.
- p95 không vượt mục tiêu degraded-mode.
- Retry không vượt giới hạn và không tạo retry storm.
- Không có giao dịch trùng cho cùng idempotency key.
- Không xác nhận thanh toán chưa được provider xác nhận.
- Sau khi gỡ lỗi, backlog trở về mức mục tiêu và dữ liệu được đối soát.
- Hành trình quan trọng phục hồi trong RTO; mức dữ liệu mất không vượt RPO.

Các ngưỡng phải lấy từ SLO, yêu cầu nghiệp vụ hoặc kế hoạch thử nghiệm đã được thống nhất. Không nên lấy ví dụ trong tài liệu làm cam kết mặc định cho production.

## 6. Phân biệt giả thuyết, giả định và tiêu chí dừng

Ba loại phát biểu này có vai trò khác nhau:

- **Giả thuyết:** điều nhóm dự đoán và muốn kiểm chứng.
- **Giả định:** điều đang coi là đúng để thiết kế thí nghiệm, ví dụ traffic thử được cô lập hoặc dependency simulator phản ánh đúng timeout của hệ thống.
- **Tiêu chí dừng (abort/stop condition):** điều kiện bắt buộc dừng thí nghiệm để bảo vệ người dùng, dữ liệu hoặc môi trường.

Ví dụ:

| Loại | Phát biểu |
|---|---|
| Giả thuyết | Một replica dừng không làm tỷ lệ hoàn tất đơn vượt ngưỡng lỗi đã định |
| Giả định | Ba replica đang phân bố trên ba host riêng biệt |
| Tiêu chí đạt | Hai replica còn lại tiếp tục phục vụ, latency và error rate nằm trong mục tiêu |
| Tiêu chí dừng | Replica còn lại tiến gần ngưỡng saturation nguy hiểm hoặc phát hiện dữ liệu đơn bị ghi trùng |

Stop condition phải được định nghĩa trước khi bắt đầu. Nếu đợi đến khi hệ thống đã mất ổn định mới quyết định dừng, nhóm có thể làm phạm vi ảnh hưởng lớn hơn dự kiến.

Một số guardrail thường dùng:

- Error rate vượt ngưỡng an toàn trong thời gian quy định.
- Hành trình thanh toán hoặc ghi dữ liệu cốt lõi bị sai.
- Replica còn lại không đủ capacity hoặc có dấu hiệu cascading failure.
- Traffic thử vượt khỏi tenant, namespace hoặc vùng được phép.
- Dependency production ngoài phạm vi thử bị ảnh hưởng.
- Không thể khôi phục fault injection theo quy trình.
- Người điều hành mất khả năng quan sát hoặc liên lạc.

## 7. Thiết kế nhóm đối chứng và kiểm soát yếu tố gây nhiễu

Khi có thể, hãy giữ một luồng hoặc nhóm không bị tiêm lỗi làm đối chứng (control). So sánh nhóm thử nghiệm (treatment) với control giúp phân biệt ảnh hưởng của fault injection với biến động tự nhiên như tải tăng, deploy đồng thời hoặc dependency bên ngoài.

Ví dụ, 10% traffic của một test tenant đi qua dependency simulator có độ trễ; phần traffic còn lại dùng dependency bình thường. Nếu nhóm thử có latency tăng trong khi control ổn định, giả thuyết về tác động của dependency có thêm bằng chứng.

Tuy nhiên, nhóm đối chứng không phải lúc nào cũng khả thi:

- Lỗi cấp host hoặc zone có thể ảnh hưởng mọi workload cùng failure domain.
- Một thí nghiệm dữ liệu có thể không an toàn nếu dùng chung database.
- Traffic treatment và control có thể không tương đương về endpoint, tenant hoặc kích thước request.
- Các nhóm có thể chia sẻ cache, connection pool hoặc queue nên tác động lan sang control.

Nếu không có control, có thể dùng baseline trước thí nghiệm, một môi trường staging tương đương hoặc chạy lặp lại với cùng điều kiện. Phải ghi rõ giới hạn so sánh.

Để giảm yếu tố gây nhiễu:

- Tránh thay đổi nhiều thành phần cùng lúc nếu mục tiêu là xác định tác động của một fault.
- Ghi lại deploy, autoscaling, batch job, backup, traffic spike và thao tác vận hành trong cửa sổ thử.
- Giữ cùng cấu hình, tải và dữ liệu giữa các lần chạy khi cần so sánh.
- Lặp lại thí nghiệm đủ số lần để đánh giá độ ổn định, nếu môi trường cho phép.
- Ghi nhận các sai khác giữa lần chạy thay vì bỏ qua chúng.

## 8. Trình tự thực hiện một thí nghiệm reliability

Một thí nghiệm có thể tổ chức thành các bước sau:

### Bước 1: Chuẩn bị

- Chọn hành trình và failure mode.
- Viết giả thuyết trước–trong–sau.
- Chốt SLI/SLO, invariant, RTO/RPO và tiêu chí đạt.
- Xác định môi trường, tenant, traffic, dependency và người điều hành.
- Chuẩn bị fault injection, dashboard, log, trace và cách gỡ lỗi.
- Kiểm tra stop condition và runbook phục hồi.

### Bước 2: Xác minh baseline

- Chạy hành trình nghiệp vụ bình thường.
- Ghi metric và trạng thái dữ liệu.
- Kiểm tra hệ thống đang ổn định trong cửa sổ quan sát.
- Xác nhận không có sự kiện khác làm nhiễu thí nghiệm.
- Lưu phiên bản, cấu hình và timestamp.

### Bước 3: Tiêm lỗi có kiểm soát

- Bắt đầu với phạm vi nhỏ nhất có thể kiểm tra giả thuyết.
- Tạo đúng fault đã định, không thêm lỗi ngoài kế hoạch.
- Ghi timestamp bắt đầu và xác nhận fault thực sự có hiệu lực.
- Theo dõi guardrail liên tục.
- Không mở rộng phạm vi khi kết quả chưa rõ hoặc tín hiệu an toàn không đạt.

### Bước 4: Quan sát trong sự cố

- Đối chiếu metric với steady state.
- Ghi thời điểm phát hiện, alert và hành động phản ứng.
- Kiểm tra timeout, retry, circuit breaker, failover và degraded mode.
- Kiểm tra ảnh hưởng đến dependency và các service liên quan.
- Kiểm tra dữ liệu, request đang xử lý và queue.

### Bước 5: Loại bỏ lỗi và khôi phục

- Gỡ fault injection theo trình tự đã định.
- Xác minh dependency trở lại bình thường.
- Theo dõi retry và backlog.
- Đối soát dữ liệu, replica và transaction.
- Xác minh hành trình người dùng phục hồi ổn định.
- Đo RTO/RPO nếu thí nghiệm có yêu cầu.

### Bước 6: Kết luận và lưu bằng chứng

- Phân loại giả thuyết: xác nhận, bác bỏ hoặc chưa đủ bằng chứng.
- Nêu điều kiện thực tế đã chạy và khác biệt với kế hoạch.
- Lưu metric, log, trace, timeline, cấu hình và kết quả đối soát.
- Ghi vấn đề phát hiện, mức rủi ro và hành động cải tiến.
- Hoàn tác thay đổi tạm thời và xác nhận môi trường an toàn.

## 9. Ví dụ hoàn chỉnh: dependency timeout trước, trong và sau sự cố

Giả sử order service gọi inventory service để xác nhận tồn kho. Nhóm muốn xác minh rằng khi inventory service chậm, hệ thống không giữ tài nguyên vô hạn và không tạo đơn sai.

**Giả thuyết**

Khi inventory service timeout trong 3 phút ở 10% traffic của test tenant, order service giới hạn thời gian chờ và retry, mở circuit breaker theo cấu hình, giữ hành vi người dùng trong mục tiêu degraded-mode và không tạo đơn trùng. Sau khi dependency phục hồi, các yêu cầu pending được xử lý hoặc trả trạng thái có thể đối soát; hành trình đặt hàng trở lại baseline trong RTO đã xác định.

**Trước sự cố**

- Ba replica order service healthy.
- Inventory simulator phản hồi bình thường.
- Tải đại diện và SLI baseline được ghi.
- Số đơn, transaction ID và trạng thái tồn kho có thể đối soát.
- Dashboard hiển thị latency, timeout, retry, circuit breaker và resource usage.
- Test tenant được cô lập.

**Trong sự cố**

- Tiêm timeout vào inventory simulator.
- Ghi thời điểm fault có hiệu lực.
- Theo dõi request success, p95, retry count, circuit breaker state, thread pool và connection pool.
- Xác minh người dùng nhận trạng thái phù hợp, không nhận xác nhận thành công khi tồn kho chưa được xác nhận.
- Dừng thí nghiệm nếu lỗi vượt guardrail hoặc có đơn trùng.

**Sau sự cố**

- Gỡ timeout.
- Xác minh circuit breaker phục hồi và retry trở về giới hạn.
- Xử lý pending request theo chính sách.
- Đối soát đơn, reservation và tồn kho.
- Xác minh hành trình đặt hàng ổn định trong cửa sổ xác nhận.
- Ghi thời gian từ impact start đến service restored và so với RTO.

**Kết luận có thể có**

- **Confirmed:** các tiêu chí đều đạt, dữ liệu không sai và phục hồi trong mục tiêu.
- **Rejected:** retry làm cạn thread pool hoặc có đơn được xác nhận khi inventory chưa rõ.
- **Inconclusive:** fault simulator không tạo timeout như dự kiến hoặc thiếu trace để xác định request đã được xử lý đến đâu.

## 10. Mẫu đặc tả thí nghiệm

Mẫu YAML sau thể hiện cách ghi giả thuyết và toàn bộ ba giai đoạn. Các giá trị chỉ minh họa, cần thay bằng ngưỡng được phê duyệt của môi trường.

~~~yaml
experiment_id: REL-EXP-ORDER-001
title: Inventory dependency timeout
objective: Verify order flow behavior before, during, and after dependency failure

hypothesis:
  trigger: Inventory service times out for 3 minutes
  scope: 10 percent of traffic from an isolated test tenant
  expected_during:
    - Order requests use bounded timeout and retry
    - Circuit breaker follows the configured policy
    - Unconfirmed inventory is not reported as confirmed
    - No duplicate order is created
  expected_after:
    - Pending requests are reconciled safely
    - Queue and resource usage return to baseline
    - Critical order journey is stable within the approved recovery target

before:
  steady_state_window: 10m
  checks:
    - All order replicas are healthy
    - Inventory simulator responds normally
    - Baseline SLI and resource metrics are recorded
    - Test data and transaction IDs are reconcilable

during:
  injection:
    target: inventory-simulator
    fault: timeout
    duration: 3m
    traffic_scope: test-tenant
  observations:
    - order_success_rate
    - order_latency_p95
    - inventory_timeout_rate
    - retry_count
    - circuit_breaker_state
    - thread_pool_usage
    - connection_pool_usage
    - duplicate_order_count

after:
  recovery:
    - Remove injected timeout
    - Verify dependency health
    - Reconcile pending requests and inventory reservations
    - Verify order journey and data invariants
  acceptance:
    - SLI remains within the approved degraded-mode target
    - No duplicate order or invalid inventory confirmation
    - Service returns to stable baseline within the approved RTO

guardrails:
  stop_conditions:
    - Critical error rate exceeds the approved threshold
    - Duplicate order or data inconsistency is detected
    - Traffic escapes the isolated test tenant
    - Remaining replicas approach unsafe saturation

evidence:
  - Metrics and dashboard snapshots
  - Logs and distributed traces
  - Fault injection timestamps
  - Order and inventory reconciliation
  - Experiment configuration and run identifier

result:
  hypothesis_status: pending
  findings: []
  follow_up_actions: []
~~~

Mẫu tách riêng `before`, `during` và `after` để người đọc biết phải chuẩn bị, quan sát và xác minh điều gì. Trường `result` chỉ được điền sau khi thí nghiệm hoàn tất; không đánh dấu giả thuyết confirmed chỉ vì fault injection chạy thành công.

## 11. Cách kết luận: confirmed, rejected hay inconclusive

Một thí nghiệm không chỉ có kết quả pass/fail. Có ba kết luận hữu ích:

| Kết luận | Khi nào sử dụng | Hành động tiếp theo |
|---|---|---|
| Confirmed | Điều kiện thử được tạo đúng, tín hiệu đủ và mọi tiêu chí quan trọng đạt | Lưu bằng chứng, ghi phạm vi xác nhận và duy trì kiểm tra định kỳ |
| Rejected | Thí nghiệm hợp lệ nhưng hành vi quan sát khác giả thuyết hoặc vi phạm tiêu chí | Phân tích nguyên nhân, cập nhật thiết kế/runbook và chạy lại sau khi sửa |
| Inconclusive | Fault không được tạo đúng, dữ liệu thiếu, yếu tố gây nhiễu lớn hoặc điều kiện thử không đại diện | Sửa cách đo hoặc thiết kế thí nghiệm; không kết luận hệ thống an toàn |

Nếu một tiêu chí đạt nhưng tiêu chí khác không đạt, cần ghi kết quả theo từng tiêu chí. Ví dụ, failover thành công nhưng dữ liệu sau chuyển đổi có sai lệch thì giả thuyết về availability có thể được xác nhận một phần, còn giả thuyết về integrity bị bác bỏ. Không gộp mọi kết quả thành một nhãn pass duy nhất.

Kết luận cũng cần nêu giới hạn: môi trường, phiên bản, topology, tải, tỷ lệ traffic, loại lỗi, thời lượng, số lần lặp và các dependency đã mô phỏng. Một bài test staging không chứng minh toàn bộ production đã chịu được mọi loại sự cố.

## 12. Những lỗi thường gặp khi đặt giả thuyết

- **Giả thuyết quá chung:** “Hệ thống sẽ ổn định” không có chỉ số hoặc điều kiện đạt.
- **Chỉ mô tả hành vi trong lỗi:** bỏ qua trạng thái ban đầu, phát hiện và phục hồi sau khi lỗi kết thúc.
- **Không xác định steady state:** baseline đã suy giảm khiến so sánh không có ý nghĩa.
- **Nhầm fault được tiêm với tác động đã xảy ra:** công cụ báo inject thành công chưa chứng minh request người dùng đã đi qua đường lỗi đó.
- **Không có guardrail:** thí nghiệm có thể lan ra ngoài phạm vi hoặc gây tác động không chấp nhận được.
- **Đo quá nhiều metric nhưng thiếu SLI:** nhóm có dữ liệu hạ tầng nhưng không biết hành trình người dùng có đạt hay không.
- **Không kiểm tra dữ liệu:** request timeout có thể đã được xử lý ở phía server; retry có thể tạo giao dịch trùng.
- **Gỡ fault rồi kết thúc ngay:** backlog, retry, replica lag và dữ liệu pending có thể vẫn còn.
- **Không kiểm soát yếu tố gây nhiễu:** deploy hoặc batch job đồng thời có thể làm sai kết luận.
- **Đặt ngưỡng sau khi xem kết quả:** tiêu chí cần được thống nhất trước để tránh điều chỉnh theo kết quả mong muốn.
- **Khái quát vượt phạm vi:** một thí nghiệm một lần không chứng minh mọi dependency hoặc failure domain đều an toàn.

## 13. Checklist trước và sau thí nghiệm

- [ ] Đã chọn hành trình người dùng và failure mode có liên quan đến yêu cầu.
- [ ] Giả thuyết mô tả trigger, scope, hành vi dự kiến và điều kiện phục hồi.
- [ ] Đã xác định SLI/SLO, invariant, RTO/RPO và acceptance criteria.
- [ ] Đã xác minh steady state và lưu baseline.
- [ ] Phiên bản, cấu hình, tải, topology và test data được ghi lại.
- [ ] Fault injection có phạm vi rõ ràng và có thể gỡ bỏ.
- [ ] Control hoặc phương pháp so sánh được xác định khi phù hợp.
- [ ] Stop conditions và người có quyền dừng đã được xác định.
- [ ] Monitoring, alert, log, trace và timestamp hoạt động.
- [ ] Trong lỗi đã quan sát phát hiện, phản ứng, retry, failover và lan truyền.
- [ ] Sau lỗi đã kiểm tra backlog, consistency, transaction và hành trình nghiệp vụ.
- [ ] RTO/RPO được đo khi kịch bản yêu cầu phục hồi.
- [ ] Kết luận ghi confirmed/rejected/inconclusive cùng bằng chứng và giới hạn.
- [ ] Thay đổi tạm thời được hoàn tác và môi trường trở về trạng thái an toàn.

## 14. Ghi nhớ

Một giả thuyết reliability tốt dự đoán hành vi có thể quan sát trước, trong và sau một điều kiện lỗi. Trước sự cố, nhóm xác minh steady state và baseline. Trong sự cố, nhóm quan sát phát hiện, phản ứng, giới hạn lan truyền, hành vi nghiệp vụ và dữ liệu. Sau sự cố, nhóm xác minh dependency, backlog, tính nhất quán, hành trình người dùng và RTO/RPO.

Giả thuyết phải đi cùng tiêu chí đạt, guardrail, điều kiện dừng và bằng chứng. Kết quả chỉ xác nhận hoặc bác bỏ hành vi trong phạm vi đã thử; mọi giới hạn và giả định chưa kiểm chứng cần được ghi rõ để định hướng thí nghiệm tiếp theo.
