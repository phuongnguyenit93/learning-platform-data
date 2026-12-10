# Trục thời gian từ trước sự cố đến sau phục hồi

Một báo cáo kiểm thử độ tin cậy cần cho thấy hệ thống đã ở trạng thái nào trước sự cố, sự cố bắt đầu khi nào, ai hoặc thành phần nào phát hiện, các biện pháp ứng phó diễn ra theo thứ tự nào, dịch vụ phục hồi ở thời điểm nào và dữ liệu được xác minh ra sao. Nếu chỉ ghi thời điểm bắt đầu và kết thúc, báo cáo không giải thích được khoảng thời gian mất dịch vụ, độ trễ phát hiện, tác động đến người dùng, thời gian failover hay phần dữ liệu cần đối soát.

Trục thời gian (timeline) nối các sự kiện từ trước sự cố đến sau phục hồi thành một chuỗi có thể kiểm chứng. Timeline tốt kết hợp log, metric, trace, audit event, deployment record, dữ liệu nghiệp vụ và ghi nhận của người vận hành. Mỗi mốc phải có nguồn, thời gian, đối tượng, ý nghĩa và mức độ tin cậy. Những thời điểm chưa xác định cần được đánh dấu là ước lượng hoặc khoảng thời gian, không được trình bày như sự thật chính xác.

Trong kiểm thử độ tin cậy, timeline giúp đánh giá SLI/SLO, thời gian phát hiện và khôi phục, RTO/RPO, thứ tự failover, backlog, tính nhất quán dữ liệu và hiệu quả của runbook. Bài học này hướng dẫn cách dựng timeline xuyên suốt vòng đời sự cố, đồng bộ thời gian, liên kết bằng chứng và chuyển timeline thành kết luận có thể hành động.

## 1. Timeline trả lời những câu hỏi nào?

Một timeline phục vụ ít nhất năm mục tiêu:

1. **Tái dựng diễn biến:** điều gì xảy ra, ở thành phần nào và theo thứ tự nào.
2. **Đo tác động:** người dùng bắt đầu gặp lỗi khi nào, ảnh hưởng kéo dài bao lâu và phạm vi nào bị tác động.
3. **Đánh giá phản ứng:** phát hiện, xác nhận, giảm thiểu, failover và phục hồi mất bao lâu.
4. **Xác minh dữ liệu:** giao dịch nào đã được xác nhận, giao dịch nào chưa rõ kết quả, dữ liệu nào cần replay hoặc reconciliation.
5. **Rút ra cải tiến:** mốc nào bị chậm, bước nào thiếu bằng chứng, cảnh báo nào không hiệu quả và runbook nào cần sửa.

Timeline không chỉ là danh sách log được sắp xếp theo timestamp. Nó là mô hình sự kiện có quan hệ nhân quả và bối cảnh. Hai log có timestamp gần nhau chưa chắc liên quan; một sự kiện được ghi muộn có thể mô tả một việc xảy ra sớm hơn. Cần phân biệt thời điểm sự việc thực sự diễn ra với thời điểm hệ thống ghi nhận hoặc người vận hành biết đến nó.

## 2. Các giai đoạn của trục thời gian

Một báo cáo nên bao phủ các giai đoạn sau:

| Giai đoạn | Phạm vi | Câu hỏi chính |
|---|---|---|
| Trước sự cố | Baseline và điều kiện ban đầu | Hệ thống khỏe ra sao, đang chạy phiên bản nào, tải và backlog thế nào? |
| Khởi phát | Fault hoặc điều kiện gây lỗi xuất hiện | Thành phần nào thay đổi trước, thời điểm nào và bằng chứng nào xác nhận? |
| Phát hiện | Alert, probe hoặc người dùng nhận ra vấn đề | Khi nào hệ thống phát hiện, khi nào người trực nhận thông tin? |
| Xác nhận và phân loại | Triage và xác định phạm vi | Lỗi nào được xác nhận, ảnh hưởng tới dịch vụ hoặc dữ liệu nào? |
| Giảm thiểu | Throttle, rollback, failover, disable feature | Hành động nào làm giảm tác động và có rủi ro gì? |
| Khôi phục kỹ thuật | Process, node, dependency hoặc dữ liệu hoạt động lại | Thành phần nào đã sẵn sàng, thành phần nào còn lag? |
| Xác minh dịch vụ | Smoke test và SLI | Người dùng có thực hiện được luồng nghiệp vụ không? |
| Đối soát sau phục hồi | Backlog, transaction, dữ liệu và side effect | Có mất, trùng, stale hoặc trạng thái chưa xác định không? |
| Theo dõi ổn định | Cửa sổ quan sát sau phục hồi | SLI có duy trì ổn định, backlog có giảm và lỗi có tái diễn không? |

Không nên kết thúc timeline ở thời điểm process khởi động hoặc node trở lại healthy. Phục hồi kỹ thuật, phục hồi dịch vụ và hoàn tất đối soát dữ liệu là các mốc khác nhau.

## 3. Xác định mốc thời gian trước sự cố

### 3.1. Baseline

Baseline mô tả trạng thái bình thường ngay trước fault. Ghi nhận:

- Phiên bản ứng dụng, cấu hình, feature flag và deployment gần nhất.
- Topology, số replica, leader và vùng đang phục vụ.
- Request rate, success rate, error rate và p50/p95/p99 latency.
- CPU, memory, file descriptor, connection pool và worker utilization.
- Queue depth, oldest message age, consumer lag và job đang chạy.
- Database health, replication lag, commit rate và connection count.
- Dependency health, timeout, retry và circuit breaker state.
- Các transaction hoặc canary record được xác nhận trước thử nghiệm.

Baseline cần bao phủ đủ thời gian để thấy biến động bình thường. Một ảnh chụp metric ở một thời điểm có thể bỏ qua chu kỳ batch, traffic peak hoặc tác vụ định kỳ.

### 3.2. Mốc tham chiếu của thử nghiệm

Trong fault injection có kế hoạch, ghi rõ:

- Thời điểm bắt đầu chuẩn bị.
- Thời điểm fault được cấu hình.
- Thời điểm fault thực sự được kích hoạt.
- Thời điểm fault được gỡ.
- Người hoặc hệ thống điều khiển thử nghiệm.
- Experiment ID và phạm vi tác động.

Thời điểm nhấn nút bắt đầu không nhất thiết là thời điểm lỗi bắt đầu ảnh hưởng. Ví dụ, rule network có thể được áp dụng trước nhưng chỉ tác động khi request tiếp theo đi qua đường truyền.

### 3.3. Điều kiện trước fault

Ghi rõ hệ thống đã sẵn sàng thử chưa: replica healthy, queue ở mức nào, dữ liệu thử đã được tạo, telemetry có hoạt động, điều kiện dừng đã đặt và rollback path có sẵn. Nếu baseline đã bất thường, cần đánh dấu vì kết quả có thể không phản ánh riêng fault đang thử.

## 4. Phân biệt các thời điểm trong giai đoạn sự cố

Các mốc thường bị gộp nhầm:

- **Fault start:** điều kiện gây lỗi bắt đầu tồn tại.
- **Impact start:** người dùng hoặc workload bắt đầu bị ảnh hưởng.
- **Detection time:** hệ thống hoặc con người phát hiện tín hiệu.
- **Acknowledgement time:** người chịu trách nhiệm xác nhận đã nhận cảnh báo.
- **Triage start:** bắt đầu phân loại và điều tra.
- **Mitigation start:** bắt đầu hành động giảm thiểu.
- **Mitigation effective:** tác động đã giảm theo số đo.
- **Technical recovery:** thành phần kỹ thuật hoạt động lại.
- **Service recovery:** luồng nghiệp vụ đạt tiêu chí phục vụ.
- **Data recovery complete:** dữ liệu và backlog trong phạm vi đã được đối soát.
- **Stable recovery:** SLI duy trì trong ngưỡng qua cửa sổ xác nhận.

Ví dụ, một database replica có thể được promote lúc 10:12, API có thể readiness lúc 10:14, nhưng request tạo đơn chỉ thành công ổn định từ 10:19 và reconciliation hoàn tất lúc 10:42. Nếu báo cáo ghi “phục hồi lúc 10:12”, thời gian phục hồi sẽ bị đánh giá thấp.

## 5. Đồng bộ thời gian và độ tin cậy của timestamp

### 5.1. Clock skew

Các máy trong hệ thống có thể lệch đồng hồ. Nếu node A nhanh hơn node B 800 ms, log của B có thể mang timestamp nhỏ hơn dù sự kiện thực tế xảy ra sau. Sắp xếp log theo wall-clock timestamp mà không xem clock skew có thể tạo thứ tự sai.

Ghi nhận:

- Nguồn đồng bộ thời gian và trạng thái đồng bộ.
- Sai lệch ước lượng giữa các node hoặc vùng.
- Timestamp gốc và timezone.
- Độ phân giải timestamp.
- Thời điểm thu thập log nếu khác thời điểm sự kiện.

NTP/PTP có thể giảm sai lệch nhưng không nên giả định mọi node luôn đồng bộ tuyệt đối. Khi cần chứng minh thứ tự trong một process, dùng monotonic clock hoặc sequence nội bộ thay vì dựa hoàn toàn vào wall clock.

### 5.2. Wall clock và monotonic clock

Wall clock thể hiện ngày giờ theo lịch, phù hợp để liên hệ giữa hệ thống, người vận hành và lịch triển khai. Nó có thể bị điều chỉnh bởi đồng bộ thời gian hoặc thay đổi cấu hình.

Monotonic clock chỉ dùng để đo khoảng thời gian trong cùng môi trường thực thi; nó không nhất thiết có mốc ngày giờ dùng chung giữa các máy. Nó hữu ích để đo duration không bị ảnh hưởng bởi việc chỉnh đồng hồ hệ thống.

Trong báo cáo, có thể lưu cả:

- Timestamp UTC để liên kết các hệ thống.
- Duration đo bằng monotonic clock cho latency và thời gian xử lý.
- Sequence number, log offset hoặc trace span để suy luận thứ tự khi đồng hồ lệch.

Không so sánh trực tiếp giá trị monotonic giữa hai host khác nhau nếu không có cơ chế tương ứng.

### 5.3. Chuẩn hóa timezone và định dạng

Chuẩn hóa timeline về UTC để tránh nhầm lẫn khi các vùng dùng timezone khác nhau. Có thể hiển thị thêm giờ địa phương trong ngoặc nếu cần cho người trực. Luôn ghi rõ timezone, định dạng ngày giờ và độ chính xác.

Không trộn timestamp có timezone với timestamp không timezone. Nếu nguồn chỉ cung cấp local time, ghi rõ timezone suy ra từ cấu hình nguồn và mức tin cậy của phép chuyển đổi.

## 6. Event time, observation time và report time

Một sự kiện có thể có ba thời điểm:

1. **Event time:** khi sự việc xảy ra theo nguồn tạo sự kiện.
2. **Observation/ingestion time:** khi collector, monitoring hoặc hệ thống log nhận được sự kiện.
3. **Report time:** khi người phân tích thêm sự kiện vào timeline hoặc xác nhận ý nghĩa.

Ví dụ, một alert được gửi lúc 10:05 nhưng metric bắt đầu vượt ngưỡng từ 10:02. Nếu collector bị chậm, alert arrival không phải impact start. Một người trực có thể ghi nhận sự cố lúc 10:08 dù cảnh báo đã được gửi trước đó.

Nên lưu các trường riêng biệt thay vì chỉ một timestamp. Khi không biết event time, dùng observation time và ghi rõ đây là thời điểm quan sát, không phải thời điểm phát sinh.

## 7. Cấu trúc một timeline có thể kiểm chứng

Mỗi sự kiện nên có tối thiểu:

| Trường | Nội dung |
|---|---|
| Event ID | Định danh duy nhất của dòng sự kiện |
| Timestamp | Thời điểm chuẩn hóa, thường là UTC |
| Time type | Event time, observation time hoặc ước lượng |
| Relative time | Khoảng cách so với fault start hoặc mốc tham chiếu |
| Component | Service, node, region, database, broker hoặc actor |
| Event | Mô tả ngắn, cụ thể |
| State before/after | Trạng thái trước và sau nếu có |
| Evidence | Log, metric, trace, audit record, command output hoặc ticket |
| Correlation | Request ID, trace ID, workflow ID, transaction ID hoặc experiment ID |
| Confidence | Confirmed, estimated, inferred hoặc unknown |
| Impact | Ảnh hưởng đến người dùng, dữ liệu, SLI hoặc backlog |
| Owner/action | Người hoặc hệ thống thực hiện bước tiếp theo |

Một timeline tốt không đưa mọi dòng log vào báo cáo chính. Chọn các sự kiện giải thích được trạng thái và quyết định; giữ liên kết đến log/trace chi tiết để người đọc có thể kiểm tra sâu.

## 8. Phân biệt sự kiện xác nhận, ước lượng và suy luận

Không phải mốc nào cũng có bằng chứng trực tiếp.

- **Confirmed:** nguồn đáng tin cậy ghi nhận rõ sự kiện, ví dụ transaction commit record hoặc audit event.
- **Estimated:** thời điểm nằm trong khoảng giữa hai lần probe hoặc được ước tính từ metric.
- **Inferred:** suy ra từ nhiều bằng chứng, ví dụ node mất liên lạc trước khi alert xuất hiện.
- **Unknown:** không đủ bằng chứng để xác định.

Ví dụ, synthetic probe thành công lúc 10:00 và thất bại lúc 10:01. Impact start có thể nằm trong khoảng này; không nên khẳng định chính xác 10:00:30 nếu không có dữ liệu bổ sung.

Nếu log của một node bị mất trong outage, có thể dùng broker offset, database log sequence và trace ở caller để dựng khoảng thời gian. Ghi rõ kết luận là suy luận và nêu nguồn hỗ trợ.

## 9. Liên kết timeline với SLI/SLO

Timeline cho biết khi nào SLI thay đổi và thay đổi kéo dài bao lâu. Các SLI thường cần đặt lên cùng trục:

- Request success rate.
- Error rate theo loại lỗi và endpoint.
- p50/p95/p99 latency.
- Availability hoặc tỷ lệ probe thành công.
- Queue age và consumer lag.
- Freshness của dữ liệu hoặc read model.
- Workflow completion rate.
- Replication lag.
- Tỷ lệ transaction cần reconciliation.

### 9.1. Impact window

Impact window là khoảng thời gian người dùng hoặc nghiệp vụ bị ảnh hưởng. Có thể gồm một số giai đoạn:

- Suy giảm nhưng chưa vượt SLO.
- Vượt SLO một phần.
- Mất khả năng phục vụ chức năng chính.
- Phục hồi một phần.
- Đạt lại SLO nhưng còn backlog hoặc dữ liệu chưa đối soát.

Không gộp tất cả thành một khoảng “downtime” nếu mức độ tác động thay đổi. Một dịch vụ có thể vẫn trả request nhưng thao tác thanh toán thất bại; availability kỹ thuật và success rate nghiệp vụ sẽ khác nhau.

### 9.2. Error budget

Nếu module sử dụng error budget, timeline cần thể hiện khoảng thời gian và tỷ lệ lỗi ảnh hưởng đến ngân sách. Dùng đúng cửa sổ SLO và mẫu số. Một đợt lỗi ngắn ở traffic peak có thể ảnh hưởng nhiều request hơn một đợt lỗi dài ở giờ ít tải.

### 9.3. Không suy luận SLO từ một probe

Một probe thành công không chứng minh toàn bộ người dùng đã phục hồi. Kết hợp metric từ traffic thật, synthetic check, luồng nghiệp vụ và các vùng/tenant liên quan. Nếu traffic thấp, ghi rõ cỡ mẫu và giới hạn kết luận.

## 10. Đo MTTD, MTTA, MTTR và các khoảng thời gian thành phần

Các chỉ số thời gian có thể được định nghĩa khác nhau giữa tổ chức. Báo cáo phải nêu công thức và mốc bắt đầu/kết thúc.

| Chỉ số | Một định nghĩa có thể dùng | Mốc cần ghi |
|---|---|---|
| MTTD | Thời gian trung bình từ impact/fault đến detection | Impact start và detection |
| MTTA | Thời gian từ alert đến khi người chịu trách nhiệm acknowledge | Alert sent/received và acknowledged |
| Time to triage | Thời gian từ acknowledge đến khi phạm vi/nguyên nhân ban đầu được phân loại | Acknowledged và triage decision |
| Time to mitigate | Thời gian từ impact hoặc detection đến khi tác động giảm | Impact/detection và mitigation effective |
| MTTR | Thời gian trung bình để khôi phục theo định nghĩa đã chọn | Start và recovery milestone |
| RTO | Mức thời gian phục hồi mục tiêu | Mốc bắt đầu và tiêu chí dịch vụ phục hồi |
| RPO | Mức mất dữ liệu tối đa chấp nhận | Recovery point và transaction đã xác nhận |

MTTR có thể được dùng với nghĩa repair, restore hoặc resolve time. Không so sánh MTTR giữa hai báo cáo nếu định nghĩa khác nhau. Nên ghi duration thành phần thay vì chỉ một con số tổng.

## 11. Timeline cho failover và phục hồi dữ liệu

Failover có nhiều mốc:

1. Primary bắt đầu không đáp ứng hoặc bị cô lập.
2. Health check hoặc quorum phát hiện trạng thái.
3. Quyết định promote hoặc chuyển traffic được đưa ra.
4. Fencing ngăn primary cũ tiếp tục ghi nếu kiến trúc cần.
5. Replica mới được promote hoặc dependency dự phòng được chọn.
6. Routing, connection pool và client discovery cập nhật.
7. Smoke test đọc/ghi đạt.
8. SLI trở lại mục tiêu.
9. Replica cũ catch-up hoặc được rebuild.
10. Dữ liệu và workflow chưa rõ kết quả được đối soát.

Không dùng thời điểm leader election làm thời điểm failover hoàn tất. Client có thể vẫn gọi endpoint cũ, connection pool còn giữ connection stale hoặc replica mới chưa đủ dữ liệu.

### 11.1. RPO từ transaction đã xác nhận

Ghi các transaction có ID và thứ tự rõ trước fault. Sau recovery:

- Xác định transaction cuối cùng được client xác nhận.
- Kiểm tra transaction đó còn trong dữ liệu có thẩm quyền không.
- Liệt kê transaction đã xác nhận nhưng thiếu.
- Phân biệt request timeout với request đã xác nhận.
- Kiểm tra event và side effect liên quan.

Timestamp của backup chỉ là một phần bằng chứng. RPO phải được đối chiếu với dữ liệu thực tế và semantics acknowledgment.

### 11.2. RTO đến mốc dịch vụ phục vụ

Đo riêng:

- Thời gian phát hiện.
- Thời gian quyết định failover.
- Thời gian promote.
- Thời gian cập nhật routing.
- Thời gian khởi động ứng dụng.
- Thời gian readiness.
- Thời gian smoke test và business validation.
- Thời gian SLI ổn định.

Chọn mốc cuối theo định nghĩa RTO đã thống nhất. Nếu RTO yêu cầu dịch vụ có thể phục vụ luồng chính, không dừng đồng hồ ở lúc process vừa khởi động.

## 12. Ví dụ timeline minh họa

Giả sử một dịch vụ đơn hàng có database primary và một replica. Kiểm thử tạo network partition khiến primary không thể phục vụ. Các thời điểm dưới đây chỉ là ví dụ để minh họa cách trình bày.

| UTC | Tương đối | Sự kiện | Bằng chứng | Độ tin cậy |
|---|---:|---|---|---|
| 09:55:00 | T-5m | Baseline SLI ổn định, queue thấp | Dashboard và probe | Confirmed |
| 10:00:00 | T0 | Fault partition được kích hoạt | Experiment controller | Confirmed |
| 10:00:18 | T+18s | Request timeout bắt đầu tăng | Gateway metric và trace | Confirmed |
| 10:01:00 | T+1m | Alert availability được phát | Alert event | Confirmed |
| 10:02:10 | T+2m10s | On-call acknowledge | Incident record | Confirmed |
| 10:04:00 | T+4m | Xác định primary mất kết nối với quorum | Cluster log | Confirmed |
| 10:06:00 | T+6m | Promote replica theo runbook | Operator audit và database log | Confirmed |
| 10:08:30 | T+8m30s | API readiness đạt | Health probe | Confirmed |
| 10:10:00 | T+10m | Smoke test tạo/đọc đơn thử thành công | Test run và transaction ID | Confirmed |
| 10:13:00 | T+13m | Success rate và p99 trở lại SLO | SLI dashboard | Confirmed |
| 10:22:00 | T+22m | Replica cũ bắt kịp log | Replication metric | Confirmed |
| 10:28:00 | T+28m | Reconciliation hoàn tất | Reconciliation report | Confirmed |
| 10:35:00 | T+35m | Cửa sổ ổn định kết thúc | SLI và synthetic probe | Confirmed |

Trong ví dụ này, impact bắt đầu khoảng 10:00:18; alert xuất hiện lúc 10:01; người trực acknowledge lúc 10:02:10; API readiness đạt lúc 10:08:30; luồng nghiệp vụ được xác minh lúc 10:10; SLI đạt mục tiêu lúc 10:13; dữ liệu đối soát xong lúc 10:28. RTO cần dùng mốc theo hợp đồng phục hồi, còn data recovery complete là một mốc riêng.

## 13. Thu thập bằng chứng từ nhiều nguồn

Các nguồn thường dùng:

| Nguồn | Bằng chứng | Giới hạn cần lưu ý |
|---|---|---|
| Application log | Lỗi, state transition, request và dependency call | Có thể mất log khi process bị kill |
| Distributed trace | Đường đi request, span duration và lỗi từng service | Sampling có thể bỏ qua request quan trọng |
| Metrics | SLI, latency, queue, resource và replication lag | Aggregation có thể che mất outlier |
| Audit log | Ai thực hiện thay đổi, deployment, failover hoặc quyền truy cập | Có thể ghi thời điểm nhận thay vì thời điểm tác động |
| Database log | Commit, rollback, sequence và replication | Cần hiểu semantics của engine |
| Broker log | Offset, delivery, ack và consumer group | Có thể không phản ánh tác dụng nghiệp vụ cuối |
| Orchestrator event | Restart, eviction, readiness và scheduling | Event retention có thể ngắn |
| Deployment system | Version, rollout, rollback và config | Không chứng minh app đã phục vụ được |
| Synthetic probe | Góc nhìn người dùng giả lập | Chỉ đại diện cho route, vùng và tài khoản được thử |
| Business ledger | Giao dịch và trạng thái nghiệp vụ | Cần đối chiếu với hệ thống có thẩm quyền |
| Operator notes | Quyết định và thao tác thủ công | Có thể ghi trễ hoặc thiếu timestamp chính xác |

Mỗi nguồn nên có tên hệ thống, phạm vi, timezone, độ phân giải và cách truy cập lại. Giữ nguyên dữ liệu gốc hoặc tham chiếu bất biến để người review có thể kiểm chứng.

## 14. Correlation và quan hệ nhân quả

Timeline xuyên nhiều service cần liên kết sự kiện bằng:

- Trace ID và span ID.
- Request/correlation ID.
- Workflow ID và business key.
- Transaction ID và idempotency key.
- Message/event ID và partition/offset.
- Node, pod, process và deployment ID.
- Experiment ID hoặc incident ID.

Correlation ID giúp tìm các sự kiện có liên quan nhưng không tự chứng minh quan hệ nhân quả. Một request có thể kích hoạt nhiều event; một event có thể được xử lý lại; nhiều request có thể cùng dùng một business key.

Để suy luận quan hệ nhân quả, kết hợp trace parent-child, sequence, log position, state transition và bằng chứng commit. Khi chỉ biết hai sự kiện xảy ra gần nhau, ghi là tương quan thời gian chứ không kết luận sự kiện thứ nhất gây ra sự kiện thứ hai.

## 15. Khoảng trống dữ liệu và sự kiện không có timestamp

Trong sự cố thật, log collector, node hoặc network có thể bị ảnh hưởng. Timeline có thể có khoảng trống.

Khi thiếu dữ liệu:

1. Ghi rõ khoảng thời gian không có telemetry.
2. Liệt kê nguồn thay thế đã kiểm tra.
3. Xác định mốc trước và sau có bằng chứng.
4. Trình bày khoảng thời gian có thể xảy ra thay vì chọn một timestamp giả chính xác.
5. Ghi mức tin cậy và giả định.
6. Nêu hành động cải thiện observability nếu khoảng trống cản trở kết luận.

Không tự tạo sự kiện để lấp khoảng trống. Nếu thời điểm chính xác không thể xác định, dùng “trong khoảng từ A đến B” và nêu vì sao.

## 16. Timeline và quyết định của người vận hành

Timeline cần ghi cả quyết định và kết quả:

- Ai quyết định rollback, failover hoặc disable feature.
- Quyết định dựa trên bằng chứng nào.
- Hành động bắt đầu và hoàn tất lúc nào.
- Có bước phê duyệt hoặc kiểm tra an toàn không.
- Tác động đo được sau hành động là gì.
- Có tác dụng phụ hoặc rủi ro mới không.

Phân biệt hành động được đề xuất, hành động đã bắt đầu và hành động đã hoàn tất. Một ticket được tạo không có nghĩa mitigation đã xảy ra. Một command được gửi không có nghĩa hệ thống đã áp dụng thành công.

Đánh giá timeline tập trung vào hệ thống, quy trình và thông tin sẵn có tại thời điểm quyết định. Không dùng kết quả sau sự cố để gán lỗi cá nhân cho người vận hành.

## 17. Chuyển timeline thành đánh giá SLO và phục hồi

Sau khi dựng timeline, tính các duration:

| Khoảng thời gian | Công thức khái quát | Ý nghĩa |
|---|---|---|
| Detection delay | Detection - impact start | Hệ thống mất bao lâu để phát hiện tác động |
| Acknowledgement delay | Acknowledge - alert time | Cảnh báo mất bao lâu để được tiếp nhận |
| Triage duration | Triage decision - acknowledge | Thời gian phân loại và xác định phạm vi |
| Mitigation duration | Mitigation effective - mitigation start | Thời gian để hành động giảm tác động có hiệu lực |
| Technical recovery | Technical recovery - impact start | Thời gian đến khi thành phần kỹ thuật hoạt động lại |
| Service recovery | SLI recovery - impact start | Thời gian đến khi dịch vụ đạt tiêu chí phục vụ |
| Data reconciliation | Reconciliation complete - technical recovery | Thời gian đối soát sau phục hồi kỹ thuật |
| Stability window | Stable recovery - SLI recovery | Thời gian xác nhận hệ thống ổn định |

Nếu một mốc là ước lượng, duration tính từ mốc đó cũng phải mang mức tin cậy tương ứng. Không báo cáo số phút với độ chính xác đến giây khi nguồn chỉ có độ phân giải một phút.

### 17.1. SLO theo cửa sổ

Đặt SLI trên cùng trục thời gian với event. Xác định:

- Khi nào SLI bắt đầu suy giảm.
- Khi nào vượt ngưỡng SLO.
- Khi nào trở lại ngưỡng.
- Có tái suy giảm trong cửa sổ ổn định không.
- Backlog hoặc data freshness còn vi phạm không.

Một endpoint có thể phục hồi trước nhưng một workflow phụ vẫn lỗi. Báo cáo cần nêu phạm vi SLO được đo và chức năng chưa được xác minh.

### 17.2. RTO và RPO

Đặt mốc RTO/RPO mục tiêu cạnh kết quả thực tế. Với RTO, nêu tiêu chí dịch vụ phục hồi. Với RPO, liệt kê giao dịch đã xác nhận, giao dịch còn tồn tại, giao dịch thiếu và trạng thái chưa xác định.

Không kết luận RPO bằng 0 chỉ vì không thấy bản ghi thiếu trong một truy vấn mẫu. Cần xác định tập transaction được xác nhận trước sự cố và đối soát đầy đủ trong phạm vi thử.

## 18. Chất lượng timeline và cách trình bày

Một timeline dễ review nên:

- Sắp xếp theo UTC và hiển thị relative time.
- Có phân nhóm giai đoạn hoặc lane theo component.
- Mô tả sự kiện bằng động từ cụ thể.
- Tách event time và observation time khi cần.
- Gắn nguồn và confidence cho từng mốc quan trọng.
- Đánh dấu impact window và recovery milestones.
- Nêu rõ mốc ước lượng, khoảng trống và giả định.
- Không trộn mọi log chi tiết vào bảng chính.
- Có liên kết tới bằng chứng gốc.

Có thể dùng swimlane để thể hiện song song các thành phần:

| Thời điểm | Client/API | Database | Broker/Worker | Vận hành |
|---|---|---|---|---|
| T0 | Request timeout | Primary mất kết nối | Consumer lag tăng | Fault được kích hoạt |
| T1 | Error rate tăng | Quorum không đạt | Message chờ | Alert phát |
| T2 | Traffic bị giới hạn | Replica được promote | Consumer pause | Failover được xác nhận |
| T3 | Smoke test thành công | Read/write đạt | Worker resume | Mở traffic có kiểm soát |
| T4 | SLI ổn định | Replica catch-up | Backlog drain | Đối soát hoàn tất |

Swimlane giúp thấy các hoạt động diễn ra song song, tránh hiểu nhầm mọi bước diễn ra tuần tự. Nếu hai bước chồng lấn, ghi rõ khoảng thời gian thay vì ép thành một thứ tự không có bằng chứng.

## 19. Quy trình dựng timeline sau một bài kiểm thử

**Bước 1 — Xác định câu hỏi và phạm vi.** Chọn service, dependency, failure domain, luồng nghiệp vụ, SLI/SLO và mục tiêu RTO/RPO.

**Bước 2 — Thu baseline.** Lưu version, topology, traffic, resource, queue, replica lag và transaction canary trước fault.

**Bước 3 — Ghi mốc thử nghiệm.** Lưu experiment ID, fault start, fault removal và cấu hình được áp dụng.

**Bước 4 — Thu sự kiện tự động.** Lấy log, metric, trace, audit, orchestrator, database và broker event trong cửa sổ trước/sau sự cố.

**Bước 5 — Thu quyết định vận hành.** Ghi alert, acknowledge, triage, mitigation, failover và rollback cùng bằng chứng.

**Bước 6 — Chuẩn hóa thời gian.** Chuyển timestamp về UTC, ghi clock skew, event time, observation time và độ phân giải.

**Bước 7 — Liên kết sự kiện.** Dùng trace ID, request ID, transaction ID, workflow ID, node ID và sequence.

**Bước 8 — Phân loại confidence.** Đánh dấu confirmed, estimated, inferred hoặc unknown.

**Bước 9 — Đối chiếu dữ liệu.** Xác minh transaction đã xác nhận, message, backlog, replication và side effect.

**Bước 10 — Tính duration và kết luận.** Đo detection, mitigation, service recovery, RTO/RPO và cửa sổ ổn định.

**Bước 11 — Review độc lập.** Để người khác lần theo nguồn và xác minh các mốc quan trọng.

## 20. Các lỗi thường gặp khi dựng timeline

- **Chỉ dùng timestamp của alert:** impact có thể bắt đầu trước khi alert được phát.
- **Coi thời điểm ghi log là thời điểm sự kiện:** collector hoặc buffer có thể làm log đến muộn.
- **Không xử lý clock skew:** thứ tự sự kiện giữa node có thể bị đảo.
- **Trộn timezone:** người đọc hiểu sai khoảng thời gian hoặc thứ tự.
- **Dừng ở process startup:** bỏ qua readiness, business validation và SLI.
- **Dừng ở SLI recovery:** bỏ qua backlog và reconciliation còn tồn tại.
- **Gộp mọi lỗi thành downtime:** che khuất suy giảm một phần và phạm vi chức năng.
- **Không ghi mốc ước lượng:** tạo cảm giác chính xác giả.
- **Dùng correlation như causal proof:** hai sự kiện liên quan không nhất thiết có quan hệ nhân quả.
- **Chỉ ghi thao tác vận hành:** bỏ qua kết quả thực tế của thao tác.
- **Không lưu nguồn gốc:** reviewer không thể xác minh timeline.
- **Không ghi khoảng trống telemetry:** kết luận có thể bỏ qua thời gian quan trọng.
- **Tính RTO từ thời điểm failover:** dịch vụ có thể chưa phục vụ được.
- **Suy RPO từ backup timestamp:** không chứng minh giao dịch đã xác nhận còn tồn tại.

## 21. Checklist cho báo cáo

| Nhóm | Câu hỏi xác minh |
|---|---|
| Scope | Service, dependency, region, workload và business flow có rõ không? |
| Baseline | Version, topology, SLI, resource, queue và data marker đã được ghi chưa? |
| Start | Fault start và impact start có được phân biệt không? |
| Detection | Alert, observation và acknowledgement có mốc riêng không? |
| Mitigation | Hành động bắt đầu, hoàn tất và hiệu quả đo được có tách biệt không? |
| Recovery | Technical, readiness, business, SLI và data recovery có mốc riêng không? |
| Time quality | UTC, timezone, clock skew, precision và event/observation time có rõ không? |
| Correlation | Trace, request, transaction, workflow và experiment ID có liên kết được không? |
| Confidence | Mốc nào confirmed, estimated, inferred hoặc unknown? |
| SLI/SLO | Impact window và thời gian trở lại SLO có được đo đúng mẫu số không? |
| RTO/RPO | Mốc phục vụ và transaction đã xác nhận có được đối chiếu không? |
| Data | Backlog, replica, event, duplicate và reconciliation đã hoàn tất chưa? |
| Evidence | Mỗi mốc quan trọng có nguồn gốc và khả năng truy xuất không? |
| Stability | SLI có ổn định qua cửa sổ xác nhận không? |

## 22. Mẫu timeline và kết luận

**Phạm vi:** [service, dependency, region, workload, business flow và experiment ID].

**Baseline:** [version, topology, SLI/SLO, resource, queue, replica lag và data marker].

**Fault:** [loại fault, phạm vi, thời điểm kích hoạt và thời điểm gỡ].

**Impact window:** [impact start/end, chức năng bị ảnh hưởng, tenant/region và cỡ mẫu].

**Detection/response:** [alert, acknowledge, triage, mitigation start/effective].

**Recovery milestones:** [technical recovery, readiness, smoke test, SLI recovery, data reconciliation và stable recovery].

**Time quality:** [UTC, timezone, clock skew, precision, event/observation time và confidence].

**Data correctness:** [transaction đã xác nhận, transaction thiếu/unknown, queue, event, replica và invariant].

**RTO/RPO:** [định nghĩa mốc, mục tiêu, kết quả và bằng chứng].

**Gaps and assumptions:** [telemetry thiếu, mốc ước lượng, giới hạn và giả định].

**Kết luận:** [đạt/không đạt, nguyên nhân có bằng chứng, tác động, hành động và owner].

## 23. Ghi nhớ

Timeline phải kể được toàn bộ hành trình từ baseline trước sự cố đến khi dịch vụ và dữ liệu ổn định sau phục hồi. Cần phân biệt fault start, impact start, detection, acknowledgement, mitigation, technical recovery, service recovery, data reconciliation và stable recovery. Mỗi mốc quan trọng phải có nguồn và mức độ tin cậy.

Đồng bộ thời gian, chuẩn hóa UTC, phân biệt event time với observation time và dùng sequence/correlation phù hợp giúp tránh dựng sai thứ tự. Timeline cần liên kết metric SLI/SLO với quyết định vận hành, failover, transaction đã xác nhận, backlog và đối soát dữ liệu. RTO phải đo đến tiêu chí phục vụ đã định; RPO phải được chứng minh bằng dữ liệu sau recovery. Khi có khoảng trống, hãy nêu rõ thay vì tạo timestamp chính xác giả. Một timeline có thể truy xuất nguồn gốc giúp reviewer hiểu điều gì đã xảy ra, hệ thống phục hồi đến đâu và cần cải thiện bước nào.
