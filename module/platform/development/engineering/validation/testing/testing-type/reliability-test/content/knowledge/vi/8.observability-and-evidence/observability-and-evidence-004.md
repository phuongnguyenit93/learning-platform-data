# Ghi thời điểm gây lỗi, phát hiện, xử lý và phục hồi

Một thí nghiệm kiểm thử độ tin cậy chỉ có thể đưa ra kết luận đáng tin khi nhóm biết chính xác điều gì đã xảy ra và xảy ra khi nào. Nếu chỉ lưu dòng log “dependency timeout” hoặc thời điểm test runner bắt đầu, nhóm khó xác định sự cố bắt đầu ảnh hưởng người dùng lúc nào, monitoring phát hiện sau bao lâu, hành động xử lý có hiệu lực khi nào và dịch vụ thực sự phục hồi lúc nào.

Ghi nhận thời điểm tạo thành một timeline (dòng thời gian) có thể kiểm chứng. Timeline liên kết hành động tiêm lỗi, tín hiệu quan sát, alert, thao tác vận hành, thay đổi trạng thái hệ thống và kết quả nghiệp vụ. Nó hỗ trợ tính MTTD, thời gian phản ứng, thời gian giảm thiểu, thời gian khôi phục, RTO/RPO và phân tích nguyên nhân sau thí nghiệm.

Bài học này thuộc chương **Quan sát và bằng chứng** của module **kiểm thử độ tin cậy**. Mục tiêu là thiết kế cách ghi timestamp nhất quán, phân biệt các mốc sự kiện, đồng bộ thời gian, liên kết log/metric/trace và xác minh bằng chứng trước, trong và sau sự cố.

## 1. Vì sao timeline là bằng chứng quan trọng?

Một timeline tốt trả lời được các câu hỏi:

- Fault injection thực sự có hiệu lực lúc nào và trên thành phần nào?
- Hệ thống bắt đầu suy giảm hoặc người dùng bắt đầu bị ảnh hưởng lúc nào?
- Monitoring phát hiện dấu hiệu bất thường và phát cảnh báo lúc nào?
- Người trực tiếp nhận và bắt đầu hành động xử lý lúc nào?
- Biện pháp giảm thiểu có hiệu lực lúc nào?
- Failover hoặc restore bắt đầu và hoàn tất lúc nào?
- Hành trình nghiệp vụ đầu tiên hoạt động lại lúc nào?
- Khi nào các SLI ổn định trở lại và dữ liệu được đối soát?
- Có sự kiện nào xảy ra trước hoặc sau mà log không giải thích được?

Không có timestamp đáng tin, nhóm có thể tính sai thời gian phục hồi hoặc quy kết nhầm nguyên nhân. Ví dụ, test runner ghi thời điểm bắt đầu fault lúc 10:00, nhưng network rule chỉ được áp dụng đến target lúc 10:02. Nếu lấy 10:00 làm impact start mà chưa xác minh fault có hiệu lực, thời gian ảnh hưởng bị tính thừa. Ngược lại, nếu chỉ dùng thời điểm alert được tạo lúc 10:04, nhóm có thể bỏ qua hai phút người dùng đã bị ảnh hưởng.

Timeline cũng giúp phân biệt thời điểm thao tác với thời điểm kết quả xuất hiện. Lệnh failover được gửi lúc 10:05 không có nghĩa replica mới đã nhận traffic lúc đó; việc khôi phục cần được xác minh qua sự kiện nền tảng và hành trình người dùng.

## 2. Chuẩn hóa các mốc thời gian

Trước khi chạy thí nghiệm, hãy thống nhất tên, ý nghĩa và nguồn phát sinh của từng mốc. Một incident hoặc experiment có thể có các mốc sau:

| Mốc | Ý nghĩa | Nguồn bằng chứng gợi ý |
|---|---|---|
| experiment_started_at | Người điều hành bắt đầu phiên thử | Test orchestrator |
| fault_requested_at | Công cụ gửi yêu cầu tiêm lỗi | Fault controller |
| fault_applied_at | Fault thực sự có hiệu lực trên target | Agent/target acknowledgement, network rule hoặc platform event |
| impact_started_at | SLI hoặc hành trình người dùng bắt đầu suy giảm | Synthetic transaction, metric, trace, client observation |
| detected_at | Hệ thống hoặc con người nhận ra dấu hiệu sự cố | Monitoring event, ticket hoặc incident record |
| alert_fired_at | Alert được phát đến hệ thống trực | Alert manager |
| acknowledged_at | Người trực xác nhận đã tiếp nhận | On-call platform |
| first_effective_action_at | Hành động xử lý đầu tiên có tác động | Deployment, rollback, routing hoặc operator audit |
| mitigated_at | Tác động đã giảm đến tiêu chí giảm thiểu | SLI, traffic và trạng thái nghiệp vụ |
| recovery_started_at | Quy trình failover/restore bắt đầu | Orchestrator hoặc recovery log |
| service_restored_at | Hành trình quan trọng phục hồi ổn định | Synthetic transaction và SLI |
| data_reconciled_at | Đối soát dữ liệu hoàn tất | Audit/reconciliation job |
| experiment_ended_at | Thí nghiệm kết thúc và môi trường an toàn | Test orchestrator |
| resolved_at | Biện pháp sửa chữa lâu dài được xác minh, nếu theo dõi đến mức này | Change record và incident review |

Không phải thí nghiệm nào cũng cần mọi mốc. Chỉ ghi những mốc phù hợp với giả thuyết, nhưng phải phân biệt rõ các mốc được dùng để tính chỉ số.

### 2.1. Phân biệt yêu cầu tiêm lỗi và lỗi đã có hiệu lực

Fault controller có thể gửi lệnh thành công nhưng target chưa nhận, rule chưa được áp dụng hoặc traffic thử không đi qua đường bị tác động. Vì vậy cần tách:

- Thời điểm yêu cầu tiêm lỗi được gửi.
- Thời điểm target xác nhận fault đã được áp dụng.
- Thời điểm có bằng chứng quan sát cho thấy hành vi lỗi thực sự xuất hiện.

Ví dụ, một lệnh tạo packet loss trả về thành công lúc 10:00:00, nhưng agent trên node xác nhận rule lúc 10:00:03. Synthetic request đầu tiên bị ảnh hưởng lúc 10:00:04. Ba mốc trả lời ba câu hỏi khác nhau. Đừng dùng thời điểm gửi lệnh thay cho thời điểm fault có hiệu lực nếu chưa xác minh.

### 2.2. Phân biệt detected, alert và acknowledged

Detected là lúc hệ thống hoặc con người nhận ra dấu hiệu bất thường. Alert fired là lúc cảnh báo được phát theo rule. Acknowledged là lúc người trực xác nhận đã nhận trách nhiệm. Các mốc này có thể khác nhau:

- Metric bắt đầu vượt ngưỡng lúc 10:01.
- Rule phát alert lúc 10:02.
- On-call xác nhận lúc 10:04.

Nếu nhóm gộp cả ba thành một timestamp, sẽ không thể xác định chậm trễ nằm ở khâu phát hiện, cấu hình cảnh báo hay tiếp nhận của người trực.

### 2.3. Phân biệt mitigation và restoration

Mitigation (giảm thiểu) làm giảm tác động, nhưng có thể chưa khôi phục hoàn toàn. Ví dụ, chuyển traffic sang replica khỏe giúp tỷ lệ lỗi giảm từ 30% xuống 3%, nhưng latency vẫn vượt SLO và backlog chưa được xử lý.

Service restored chỉ được ghi khi tiêu chí phục hồi đã định được đáp ứng. Có thể yêu cầu hành trình nghiệp vụ thành công, SLI trở lại ngưỡng, queue ổn định và dữ liệu không còn sai lệch. Nếu không tách hai mốc, báo cáo sẽ đánh giá thời gian ảnh hưởng ngắn hơn thực tế.

## 3. Đồng bộ và biểu diễn thời gian

Timestamp chỉ có thể so sánh khi các nguồn dùng quy ước thời gian rõ ràng.

### 3.1. Dùng UTC cho sự kiện phân tán

Nên lưu timestamp tuyệt đối theo UTC với định dạng ISO 8601 có hậu tố Z, ví dụ:

~~~text
2026-12-10T03:14:15.234Z
~~~

Khi trình bày cho đội ở múi giờ địa phương, có thể chuyển đổi sang giờ địa phương ở lớp hiển thị. Không nên lưu một số nguồn theo UTC, nguồn khác theo giờ máy cục bộ mà không có offset. Việc đổi giờ mùa hè, cấu hình timezone hoặc cách diễn giải chuỗi timestamp không có offset có thể làm timeline sai.

Mỗi bản ghi nên giữ timezone hoặc chuẩn hóa ngay khi ghi. Nếu hệ thống nhận timestamp từ bên ngoài, lưu cả giá trị gốc và giá trị đã chuẩn hóa khi cần kiểm toán.

### 3.2. Đồng bộ đồng hồ giữa các host

Các máy chủ, container host, database, worker và công cụ quan sát cần đồng bộ đồng hồ bằng cơ chế time synchronization phù hợp, thường là NTP hoặc dịch vụ đồng bộ thời gian của nền tảng. Cần theo dõi:

- Clock offset: độ lệch so với nguồn thời gian tham chiếu.
- Clock drift: tốc độ đồng hồ lệch dần theo thời gian.
- Sync status: máy có đang đồng bộ hay không.
- Nguồn thời gian và độ tin cậy của nguồn.
- Sự kiện đồng hồ nhảy hoặc điều chỉnh lớn.

Nếu host A nhanh hơn host B 4 giây, log có thể cho thấy B gọi A trước khi A gửi request. Điều đó tạo ra thứ tự nhân quả sai. Nên lưu metric về clock offset và cảnh báo khi độ lệch vượt giới hạn phù hợp với độ chính xác timeline cần thiết.

Đồng bộ thời gian không loại bỏ mọi sai số. Network delay, buffering, batch log và timestamp được tạo ở các tầng khác nhau vẫn có thể gây khác biệt. Khi cần phân tích chính xác, hãy lưu nguồn timestamp và sai số ước lượng.

### 3.3. Wall clock và monotonic clock

Hai loại đồng hồ phục vụ mục đích khác nhau:

- **Wall clock (đồng hồ thời gian thực):** biểu diễn thời điểm lịch như UTC; phù hợp để liên kết sự kiện giữa nhiều hệ thống và đối chiếu với incident timeline.
- **Monotonic clock (đồng hồ đơn điệu):** chỉ tăng theo thời gian tiến triển, không bị lùi do điều chỉnh giờ hệ thống; phù hợp để đo duration trong cùng một process hoặc host.

Để đo thời lượng trong một process, nên dùng monotonic clock thay vì lấy hiệu hai wall-clock timestamp có thể bị điều chỉnh. Để liên kết sự kiện giữa nhiều host, cần timestamp tuyệt đối và thông tin đồng bộ đồng hồ.

Không so sánh trực tiếp giá trị monotonic từ hai host khác nhau vì mỗi host có mốc gốc riêng. Hãy dùng wall-clock timestamp đã đồng bộ cho timeline liên máy, đồng thời dùng monotonic duration tại nơi thực hiện phép đo.

### 3.4. Độ chính xác và độ phân giải

Độ phân giải (resolution) là bước nhỏ nhất đồng hồ hoặc hệ thống log có thể ghi; độ chính xác (accuracy) là mức gần với thời gian thực. Timestamp có phần mili giây không có nghĩa đồng hồ chính xác đến mili giây.

Hãy chọn độ chính xác phù hợp với câu hỏi. Nếu cần đo failover vài giây, timestamp chỉ chính xác đến phút là không đủ. Nếu cần phân tích thứ tự giữa hai sự kiện cách nhau vài mili giây, phải xem clock offset và độ trễ ghi log. Ghi thêm uncertainty hoặc clock offset khi sai số có thể ảnh hưởng kết luận.

## 4. Ghi nhận thời điểm ở đúng nơi phát sinh

Một timeline tốt lấy timestamp từ nguồn gần sự kiện nhất có thể, thay vì chỉ dựa vào thời điểm một hệ thống khác nhận được log.

| Sự kiện | Nơi nên tạo timestamp | Lưu ý |
|---|---|---|
| Fault requested | Fault controller | Ghi request ID và target |
| Fault applied | Agent hoặc nền tảng ở target | Có acknowledgement và trạng thái rule |
| Request started | Client hoặc ingress | Có correlation ID và trace context |
| Dependency call started/ended | Service gọi dependency | Ghi timeout, retry và kết quả |
| Alert evaluated/fired | Monitoring/alert manager | Lưu rule version và threshold |
| Alert acknowledged | On-call system | Ghi actor hoặc automation identity |
| Failover initiated/completed | Orchestrator, database hoặc control plane | Phân biệt lệnh và kết quả |
| First successful transaction | Synthetic client hoặc business audit | Xác minh hành trình thật |
| Data reconciliation completed | Job đối soát | Lưu số bản ghi và sai lệch |

Khi một sự kiện được gửi qua nhiều tầng, có thể lưu nhiều timestamp: thời điểm event xảy ra, thời điểm producer ghi, thời điểm collector nhận và thời điểm backend lưu. Điều này giúp phát hiện buffering hoặc ingestion delay.

### 4.1. Event time và ingestion time

- **Event time:** thời điểm sự kiện xảy ra ở nguồn.
- **Ingestion time:** thời điểm hệ thống thu thập nhận được sự kiện.
- **Processing time:** thời điểm hệ thống xử lý hoặc lưu kết quả.

Ví dụ, log được tạo lúc 10:00:02 nhưng agent mất kết nối và chỉ gửi lên collector lúc 10:00:20. Nếu dùng ingestion time làm thời điểm sự kiện, nhóm sẽ kết luận sự cố xảy ra muộn 18 giây.

Nên lưu event time và ingestion time riêng biệt. Với pipeline streaming, cần ghi rõ phép đo hoặc dashboard đang dùng loại thời gian nào.

## 5. Liên kết sự kiện bằng ID và trace context

Timestamp một mình không đủ để ghép các sự kiện thuộc cùng một request hoặc incident. Cần có định danh xuyên suốt:

- **experiment_id:** định danh thí nghiệm.
- **run_id:** định danh lần chạy.
- **incident_id:** định danh sự cố hoặc tình huống được điều tra.
- **fault_id:** định danh lần tiêm lỗi.
- **correlation_id:** định danh luồng nghiệp vụ hoặc request liên quan.
- **trace_id/span_id:** định danh trace và span trong distributed tracing.
- **transaction_id:** định danh giao dịch nghiệp vụ.
- **tenant_id:** định danh phạm vi người dùng hoặc dữ liệu thử.

Các ID cần được truyền qua ingress, service, worker, message broker và dependency khi có thể. Nếu một message được xử lý bất đồng bộ, message header hoặc metadata cần giữ correlation/trace context để nối producer với consumer.

Không nên dùng một ID cho mọi mục đích. Run ID liên kết toàn bộ phiên thử; trace ID thường liên kết một trace hoặc một luồng request; transaction ID liên kết nghiệp vụ. Sự phân biệt này giúp lọc dữ liệu mà không tạo ID quá rộng hoặc mất khả năng truy vết.

### 5.1. Trace và timeline

Distributed trace thể hiện các span và quan hệ cha-con trong một luồng request. Nó giúp xác định service nào chậm, dependency nào timeout và thời gian bị tiêu thụ ở đâu. Tuy nhiên, trace thường chỉ bao phủ request được instrument và có thể bị sampling; nó không thay thế event timeline của thao tác vận hành hoặc fault injection.

Nên kết hợp:

- Trace để xem đường đi và thời lượng của request.
- Log để xem chi tiết sự kiện và ngữ cảnh.
- Metric để xem xu hướng, tỷ lệ và mức độ lan rộng.
- Audit/event record để xác nhận thao tác, cấu hình và failover.
- Synthetic/business transaction để xác minh trải nghiệm người dùng.

## 6. Ghi nhận timeline trước, trong và sau sự cố

### 6.1. Trước sự cố

Trước khi tiêm lỗi, lưu:

- Experiment ID, Run ID, scenario ID và phiên bản kịch bản.
- Phiên bản ứng dụng, cấu hình, topology và danh sách dependency.
- Tải, concurrency, dataset/seed và trạng thái cache.
- SLI baseline, resource usage, queue depth và replication lag.
- Trạng thái đồng bộ đồng hồ và nguồn timestamp.
- Thời điểm bắt đầu cửa sổ steady-state.
- Kết quả synthetic transaction và invariant dữ liệu ban đầu.

Baseline cho biết trạng thái nào được coi là bình thường. Nếu không lưu baseline, nhóm khó xác định SLI bắt đầu suy giảm lúc nào và có trở lại trạng thái ban đầu sau sự cố hay không.

### 6.2. Trong sự cố

Ghi từng mốc sự kiện ngay khi xảy ra, không chờ đến cuối phiên mới nhập lại theo trí nhớ. Các mốc có thể gồm:

1. Fault controller gửi yêu cầu.
2. Target xác nhận fault đã áp dụng.
3. Metric hoặc synthetic transaction đầu tiên cho thấy ảnh hưởng.
4. Monitoring phát hiện và alert được gửi.
5. Người trực tiếp nhận.
6. Hành động phản ứng đầu tiên.
7. Mitigation có hiệu lực.
8. Failover hoặc restore bắt đầu và hoàn tất.
9. Hành trình nghiệp vụ đầu tiên thành công trở lại.

Nếu timestamp phải được ước lượng hồi cứu, đánh dấu rõ là estimated và lưu cách suy ra. Không trình bày thời điểm ước lượng như dữ kiện chính xác.

### 6.3. Sau sự cố

Ghi nhận:

- Thời điểm gỡ fault và xác nhận target trở lại bình thường.
- Thời điểm backlog bắt đầu giảm và trở về ngưỡng.
- Thời điểm replication lag hoặc replica state đạt mục tiêu.
- Thời điểm dữ liệu được đối soát xong.
- Thời điểm hành trình người dùng phục hồi và duy trì ổn định.
- Thời điểm môi trường được cleanup và kiểm tra an toàn.
- Những metric còn khác baseline và các tác vụ hậu kiểm chưa hoàn tất.

Một lần synthetic request thành công có thể chỉ là dấu hiệu phục hồi ban đầu. Hãy định nghĩa cửa sổ ổn định, ví dụ SLI nằm trong ngưỡng liên tục trong một khoảng thời gian và các giao dịch pending đã được đối soát.

## 7. Tính các khoảng thời gian từ timeline

Sau khi các mốc được định nghĩa, có thể tính duration. Phải dùng đúng cặp sự kiện và cùng quy ước cho mọi run.

| Chỉ số | Cách tính | Ý nghĩa |
|---|---|---|
| Fault activation delay | fault_applied_at − fault_requested_at | Độ trễ từ yêu cầu đến khi fault có hiệu lực |
| Time to impact | impact_started_at − fault_applied_at | Thời gian từ fault đến khi thấy ảnh hưởng |
| MTTD của một run | detected_at − impact_started_at | Thời gian phát hiện |
| MTTA của một run | acknowledged_at − alert_fired_at | Thời gian tiếp nhận cảnh báo |
| First response time | first_effective_action_at − detected_at | Thời gian đến hành động có hiệu lực |
| Time to mitigate | mitigated_at − impact_started_at | Thời gian đến khi giảm thiểu |
| Time to restore | service_restored_at − impact_started_at | Thời gian đến khi dịch vụ phục hồi ổn định |
| Data reconciliation time | data_reconciled_at − recovery_started_at | Thời gian hoàn tất đối soát dữ liệu |

Các tên viết tắt như MTTD, MTTA và MTTR có thể được dùng khác nhau giữa các tổ chức. Báo cáo cần ghi rõ mốc bắt đầu và kết thúc, đặc biệt với MTTR có thể được hiểu là repair, restore, recover hoặc resolve.

### 7.1. Ví dụ timeline

Giả sử một dependency bị tiêm timeout và các mốc được ghi như sau:

| Sự kiện | Timestamp UTC | Thời gian tính từ impact |
|---|---|---:|
| Fault requested | 03:00:00 | — |
| Fault applied | 03:00:02 | — |
| Impact started | 03:00:04 | 0 giây |
| Detected | 03:00:09 | 5 giây |
| Alert fired | 03:00:10 | 6 giây |
| Acknowledged | 03:00:14 | 10 giây |
| First effective action | 03:00:18 | 14 giây |
| Mitigated | 03:00:30 | 26 giây |
| Recovery started | 03:00:32 | 28 giây |
| Service restored | 03:00:50 | 46 giây |
| Data reconciled | 03:01:05 | 61 giây |

Từ các mốc này:

- Time to impact = 2 giây.
- MTTD = 5 giây.
- MTTA = 4 giây.
- First response time = 9 giây.
- Time to mitigate = 26 giây.
- Time to restore = 46 giây.
- Đối soát hoàn tất sau 33 giây kể từ lúc recovery bắt đầu.

Ví dụ này cho thấy dịch vụ có thể được giảm thiểu trước khi phục hồi hoàn toàn và dữ liệu có thể cần thêm thời gian để đối soát sau khi người dùng đã sử dụng lại được chức năng.

## 8. Xác minh RTO và RPO bằng timestamp cùng dữ liệu

**RTO (Recovery Time Objective)** là thời gian gián đoạn tối đa nghiệp vụ chấp nhận. Khi kiểm thử, cần định nghĩa mốc bắt đầu là thời điểm nào, thường là impact start hoặc thời điểm disaster được xác nhận theo kế hoạch. Mốc kết thúc cần là thời điểm hành trình nghiệp vụ đã phục hồi ổn định, không chỉ là lúc hạ tầng khởi động xong.

**RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa có thể chấp nhận, thường được biểu diễn bằng khoảng thời gian dữ liệu trước sự cố mà hệ thống có thể không khôi phục được. RPO không thể xác minh chỉ bằng thời gian restore; cần so sánh dữ liệu trước và sau phục hồi.

Ví dụ:

- Sự cố ảnh hưởng bắt đầu lúc 03:00:00 UTC.
- Hành trình nghiệp vụ phục hồi ổn định lúc 03:08:00 UTC.
- Giao dịch cuối cùng trước sự cố có thể khôi phục được ghi nhận lúc 02:58:30 UTC.
- Giao dịch đã xác nhận gần nhất trước sự cố xảy ra lúc 02:59:40 UTC.

RTO thực tế theo định nghĩa impact-to-restore là 8 phút. Khoảng cách giữa giao dịch đã xác nhận cuối cùng và điểm dữ liệu khôi phục là 70 giây; cần đối chiếu với cách tổ chức định nghĩa RPO và dữ liệu nào được xem là committed. Không nên lấy timestamp backup job làm RPO thực tế nếu chưa kiểm tra dữ liệu phục hồi.

Bằng chứng RPO nên bao gồm transaction ID, commit timestamp, database log/LSN, replication offset hoặc message offset phù hợp với kiến trúc. Cần kiểm tra cả dữ liệu mất, dữ liệu trùng và dữ liệu sai thứ tự.

## 9. Đảm bảo chất lượng timestamp và xử lý sai lệch

Một timeline có thể sai dù mọi hệ thống đều ghi log. Các lỗi thường gặp:

- Host không đồng bộ đồng hồ.
- Container dùng timezone khác host hoặc ghi timestamp không có offset.
- Collector nhận log trễ nhưng dashboard dùng ingestion time.
- Timestamp bị làm tròn đến giây trong khi cần độ chính xác mili giây.
- Đồng hồ bị điều chỉnh khiến wall clock nhảy lùi hoặc tiến đột ngột.
- Một hệ thống ghi thời điểm bắt đầu thao tác, hệ thống khác ghi thời điểm hoàn tất.
- Event bị gửi lại nhiều lần nhưng không có event ID để nhận diện duplicate.
- Log thiếu correlation ID hoặc Run ID nên ghép nhầm sự kiện.

Các biện pháp:

1. Đồng bộ đồng hồ và theo dõi clock offset.
2. Lưu timestamp UTC cùng nguồn phát sinh.
3. Phân biệt event time, ingestion time và processing time.
4. Dùng monotonic clock để đo duration nội bộ khi phù hợp.
5. Lưu độ phân giải và sai số ước lượng nếu ảnh hưởng kết luận.
6. Dùng event ID để nhận diện sự kiện trùng.
7. Ghi rõ timestamp chính xác hay estimated.
8. Không suy ra quan hệ nhân quả chỉ từ thứ tự timestamp khi sai số đồng hồ lớn hơn khoảng cách giữa các sự kiện.

Nếu hai sự kiện xảy ra cách nhau 2 ms nhưng clock offset giữa hai host có thể tới 10 ms, không thể kết luận chắc chắn sự kiện nào xảy ra trước chỉ bằng timestamp wall clock. Cần thêm trace parent/child, acknowledgement hoặc quan hệ sự kiện từ hệ thống tạo ra chúng.

## 10. Thiết kế event record và incident timeline

Một event record nên có cấu trúc ổn định để có thể lọc, tổng hợp và đối chiếu:

- Event ID duy nhất.
- Experiment ID, Run ID và Incident ID.
- Event name/type.
- Event time UTC.
- Ingestion time nếu có.
- Source service/host/region.
- Actor hoặc component tạo sự kiện.
- Target và fault ID nếu liên quan.
- Correlation ID, trace ID, transaction ID.
- Severity và trạng thái.
- Metadata cần thiết để hiểu sự kiện.
- Timestamp quality hoặc estimated flag.

Ví dụ manifest sự kiện:

~~~yaml
experiment_id: REL-OBS-TIMELINE-004
run_id: REL-OBS-TIMELINE-004-R01
incident_id: INC-REL-004-R01
events:
  - event_id: evt-001
    name: fault_requested
    event_time_utc: "2026-12-10T03:00:00.000Z"
    source: fault-controller
    fault_id: fault-004
  - event_id: evt-002
    name: fault_applied
    event_time_utc: "2026-12-10T03:00:02.000Z"
    source: target-agent
    fault_id: fault-004
  - event_id: evt-003
    name: impact_started
    event_time_utc: "2026-12-10T03:00:04.000Z"
    source: synthetic-check
    correlation_id: checkout-probe-018
  - event_id: evt-004
    name: alert_fired
    event_time_utc: "2026-12-10T03:00:10.000Z"
    source: alert-manager
    incident_id: INC-REL-004-R01
  - event_id: evt-005
    name: service_restored
    event_time_utc: "2026-12-10T03:00:50.000Z"
    source: business-probe
    incident_id: INC-REL-004-R01
timestamp_policy:
  timezone: UTC
  event_time_required: true
  ingestion_time_recorded: true
  clock_sync_source: approved-time-service
  estimated_events_must_be_marked: true
evidence:
  metrics: metrics/run-R01
  logs: logs/run-R01
  traces: traces/run-R01
  reconciliation: audit/run-R01
~~~

Event record trên là ví dụ về cấu trúc. Tên trường và định dạng có thể thay theo nền tảng, nhưng ý nghĩa của event time, nguồn, ID và timestamp quality cần được giữ rõ.

## 11. Trình bày timeline để điều tra và review

Timeline nên có cả thứ tự thời gian và liên kết bằng chứng. Có thể trình bày thành bảng hoặc sơ đồ:

~~~mermaid
flowchart TD
    A[Baseline ổn định] --> B[Fault được yêu cầu]
    B --> C[Target xác nhận fault]
    C --> D[Impact bắt đầu]
    D --> E[Monitoring phát hiện]
    E --> F[Alert được gửi và tiếp nhận]
    F --> G[Hành động phản ứng]
    G --> H[Giảm thiểu]
    H --> I[Failover hoặc restore]
    I --> J[Hành trình phục hồi ổn định]
    J --> K[Đối soát dữ liệu và lưu bằng chứng]
~~~

Sơ đồ mô tả chuỗi sự kiện khái quát. Trong thực tế, một số sự kiện có thể xảy ra song song hoặc lặp lại; timeline chi tiết cần thể hiện nhánh, retry, alert trùng và các lần phục hồi chưa thành công.

Khi review, nên cho phép người đọc chuyển từ một mốc đến bằng chứng nguồn: metric quanh thời điểm đó, log có correlation ID, trace liên quan, sự kiện deployment hoặc audit thao tác. Mỗi kết luận cần truy ngược được đến nguồn dữ liệu.

## 12. Bằng chứng cần lưu cùng timeline

Không chỉ lưu timestamp. Mỗi mốc quan trọng cần có bằng chứng hỗ trợ:

| Mốc cần chứng minh | Bằng chứng |
|---|---|
| Fault đã có hiệu lực | Fault controller response, target acknowledgement, platform/network event |
| Impact bắt đầu | Synthetic transaction, client error, SLI breach, trace |
| Được phát hiện | Alert evaluation, monitoring event, incident record |
| Được tiếp nhận | On-call acknowledgement và actor |
| Hành động xử lý | Deployment/rollback event, routing change, operator audit |
| Đã giảm thiểu | Metric và business transaction sau mitigation |
| Failover/restore | Orchestrator/database event, replica state, recovery log |
| Dịch vụ phục hồi | Synthetic journey, request success, latency trong stable window |
| Dữ liệu được phục hồi | Reconciliation report, transaction audit, checkpoint/offset |
| Thí nghiệm kết thúc an toàn | Fault rule removed, cleanup record, final health check |

Nên lưu cấu hình, phiên bản script, profile tải và điều kiện môi trường cùng với timeline. Nếu chỉ có một ảnh dashboard, người khác có thể không biết metric được lọc theo run nào hoặc dashboard đã thay đổi truy vấn sau thí nghiệm.

Bằng chứng cần có retention phù hợp để phục vụ review. Không đưa secret, token hoặc dữ liệu cá nhân không cần thiết vào log hay manifest.

## 13. Những sai lầm thường gặp

- **Dùng fault_requested_at làm impact start:** lệnh gửi đi chưa chứng minh target đã bị ảnh hưởng.
- **Gộp detected, alert fired và acknowledged:** không biết chậm trễ nằm ở monitoring hay quy trình trực.
- **Dùng ingestion time thay event time:** log đến muộn làm timeline sai.
- **So sánh timestamp từ host chưa đồng bộ:** thứ tự sự kiện có thể bị đảo.
- **Dùng wall clock để đo duration nội bộ khi đồng hồ có thể bị điều chỉnh:** thời lượng có thể âm hoặc sai.
- **Coi health check xanh là service restored:** hành trình nghiệp vụ và dữ liệu có thể vẫn chưa phục hồi.
- **Không tách mitigation và restoration:** thời gian ảnh hưởng bị báo cáo thấp hơn thực tế.
- **Không lưu Run ID/correlation ID:** metric, log, trace và transaction không ghép được với đúng thí nghiệm.
- **Ghi timestamp hồi cứu mà không đánh dấu estimated:** độ chính xác bị trình bày quá mức.
- **Chỉ giữ mốc đầu và cuối:** bỏ qua khoảng phát hiện, phản ứng, failover và đối soát.
- **Không lưu dữ liệu RPO:** không thể chứng minh mức mất dữ liệu thực tế.
- **Dựa vào một nguồn duy nhất:** alert hoặc dashboard có thể bị lỗi; cần đối chiếu nguồn độc lập khi sự kiện quan trọng.

## 14. Checklist ghi nhận thời điểm và bằng chứng

- [ ] Đã định nghĩa fault requested, fault applied và impact started.
- [ ] Đã phân biệt detected, alert fired, acknowledged và first effective action.
- [ ] Đã tách mitigated, service restored và data reconciled.
- [ ] Tất cả timestamp dùng UTC hoặc có timezone/offset rõ ràng.
- [ ] Host và công cụ liên quan được đồng bộ thời gian; clock offset được theo dõi.
- [ ] Event time và ingestion time được lưu riêng khi cần.
- [ ] Duration nội bộ dùng monotonic clock khi phù hợp.
- [ ] Event có Experiment ID, Run ID, Incident ID và ID liên kết cần thiết.
- [ ] Nguồn phát sinh timestamp và mức độ chính xác được ghi lại.
- [ ] Timestamp ước lượng được đánh dấu và có phương pháp suy ra.
- [ ] Timeline liên kết được metric, log, trace, audit và synthetic transaction.
- [ ] RTO được đo đến khi hành trình nghiệp vụ phục hồi ổn định.
- [ ] RPO được xác minh bằng dữ liệu, transaction hoặc checkpoint.
- [ ] Bằng chứng được lưu trước cleanup và có retention phù hợp.
- [ ] Kết luận nêu rõ giới hạn, sai số và khoảng thời gian chưa xác định.

## 15. Ghi nhớ

Timeline reliability cần ghi riêng thời điểm yêu cầu tiêm lỗi, fault có hiệu lực, impact bắt đầu, phát hiện, alert, tiếp nhận, hành động xử lý, giảm thiểu, failover, phục hồi và đối soát dữ liệu. Các mốc này giúp tính thời gian phát hiện, phản ứng, giảm thiểu, khôi phục và xác minh RTO/RPO.

Hãy lưu timestamp UTC từ nguồn phát sinh, đồng bộ đồng hồ, phân biệt wall clock với monotonic clock và event time với ingestion time. Liên kết mọi sự kiện bằng Experiment ID, Run ID, Incident ID, correlation ID và trace context. Một kết luận đáng tin phải truy ngược được từ timeline đến metric, log, trace, audit và bằng chứng nghiệp vụ; nếu timestamp chỉ là ước lượng hoặc nguồn có sai số, hãy ghi rõ giới hạn đó.
