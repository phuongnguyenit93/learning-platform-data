# Đối chiếu năng lực hỗ trợ với lưu lượng và phạm vi phát hành dự kiến

Một dịch vụ có thể đủ tài nguyên compute để nhận traffic nhưng vẫn chưa sẵn sàng vận hành nếu không có đủ người trực, chuyên môn, công cụ và khả năng hỗ trợ khách hàng khi lưu lượng tăng hoặc lỗi xuất hiện. Ngược lại, một nhóm có lịch trực đầy đủ vẫn có thể bị quá tải nếu phạm vi phát hành mở quá rộng, nhiều tenant cùng chuyển đổi, dependency chưa ổn định hoặc alert tạo ra quá nhiều công việc thủ công. Vì vậy, readiness phải đối chiếu cả năng lực kỹ thuật lẫn năng lực hỗ trợ với nhu cầu dự kiến trong từng giai đoạn phát hành.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, bài toán này giúp nhóm trả lời liệu dịch vụ có thể tiếp nhận lưu lượng, xử lý sự cố và duy trì mức hỗ trợ đã cam kết khi release được mở rộng hay không. Nhóm cần dự báo traffic và workload nghiệp vụ, ước lượng demand hỗ trợ, xác minh coverage và kỹ năng, tính đến dependency/vendor, rồi giới hạn phạm vi rollout theo năng lực thực tế. Operational Readiness Review (ORR) cần xem các giả định, phép đo, phương án quá tải, owner và tiêu chí go/no-go.

Đối chiếu không chỉ là đếm số người trực hoặc so CPU với peak request. Nó là việc ghép ba yếu tố: lượng công việc dịch vụ sẽ nhận, lượng công việc vận hành phát sinh từ công việc đó và năng lực có thể huy động đúng thời điểm. Phạm vi phát hành phải được điều chỉnh nếu một trong các yếu tố chưa đáp ứng.

## 1. Phân biệt traffic, operational demand và support capacity

Ba khái niệm có liên quan nhưng không thể thay thế cho nhau:

| Khái niệm | Nội dung | Ví dụ |
|---|---|---|
| Traffic/workload | Lưu lượng request, transaction, event, batch hoặc người dùng mà hệ thống xử lý | 2.000 request/giây, 300 giao dịch/phút, 50.000 event/giờ |
| Operational demand | Công việc phát sinh để giữ dịch vụ ổn định và hỗ trợ người dùng | Alert, incident, ticket, escalation, manual recovery, vendor case |
| Support capacity | Năng lực người, quy trình, công cụ và nhà cung cấp có thể đáp ứng demand | Primary/secondary on-call, specialist, service desk, incident commander, support entitlement |

Một release tăng gấp đôi traffic không nhất thiết làm số incident tăng gấp đôi; nhưng có thể làm xác suất lỗi, số ticket hoặc độ phức tạp điều tra tăng nhanh nếu dependency gần giới hạn. Tương tự, số người trong roster không phản ánh số người thực sự sẵn sàng: họ có thể đang xử lý incident khác, thiếu quyền truy cập hoặc không có kỹ năng phù hợp.

### Ba câu hỏi phải trả lời cùng lúc

- **Can the system serve it?** Compute, storage, network, database, broker, quota và dependency có đủ capacity không?
- **Can the team operate it?** Người trực, specialist, runbook, observability và escalation có thể xử lý demand không?
- **Can the release contain it?** Nếu có lỗi, phạm vi rollout, blast radius và tốc độ mở rộng có thể dừng hoặc thu hẹp không?

Chỉ khi cả ba câu hỏi có bằng chứng phù hợp mới có cơ sở mở rộng release.

## 2. Xác định phạm vi phát hành trước khi dự báo

Support demand phụ thuộc trực tiếp vào phạm vi thay đổi và cách mở traffic. Trước khi ước lượng năng lực, cần xác định release sẽ tác động tới ai, ở đâu và trong bao lâu.

Các thông tin cần chốt:

- Service, component, API, job hoặc business journey thay đổi.
- Environment, region, availability zone và cluster đích.
- Số tenant, khách hàng, người dùng hoặc account nằm trong cohort.
- Tỷ lệ traffic dự kiến ở từng bước rollout.
- Loại thao tác được bật: read, write, payment, upload, export, background job.
- Feature flag, migration và dependency mới.
- Thời gian release, ngày trong tuần, múi giờ và yếu tố mùa vụ.
- Các nhóm nội bộ, khách hàng hoặc đối tác cần hỗ trợ.
- Mức độ có thể rollback, pause hoặc disable feature.
- Thời gian hypercare và điều kiện kết thúc.

### Phạm vi kỹ thuật và phạm vi hỗ trợ

Phạm vi kỹ thuật cho biết workload được chuyển tới đâu. Phạm vi hỗ trợ cho biết ai có thể bị ảnh hưởng và ai phải sẵn sàng xử lý. Ví dụ, một API chỉ mở cho 5% traffic nhưng cohort gồm các khách hàng lớn, tích hợp phức tạp và giao dịch giá trị cao có thể cần support coverage lớn hơn tỷ lệ traffic gợi ý.

### Xác định criticality

Đánh giá hành trình nghiệp vụ theo:

- Mức ảnh hưởng khi ngừng hoặc suy giảm.
- Giá trị giao dịch và nghĩa vụ với khách hàng.
- Số tenant và người dùng bị ảnh hưởng.
- Khả năng workaround.
- Data integrity, security và privacy impact.
- Thời gian khách hàng có thể chờ.
- Thời gian cần để khôi phục hoặc đối soát.

Không dùng phần trăm traffic làm đại diện duy nhất cho business impact. Một cohort nhỏ có thể chứa một khách hàng hoặc workflow có criticality rất cao.

## 3. Dự báo traffic và workload

Forecast phải dựa trên dữ liệu đo được, giả định được ghi lại và các kịch bản có thể kiểm tra. Nếu dịch vụ mới chưa có production baseline, dùng benchmark, pilot, dữ liệu từ hệ thống tương tự hoặc ước lượng nghiệp vụ; ghi rõ độ tin cậy và khoảng sai số.

### Nguồn dữ liệu

- Metrics production của phiên bản hiện tại.
- Analytics về active user, transaction và request mix.
- Kế hoạch onboard tenant hoặc khách hàng.
- Campaign, seasonality, event và lịch batch.
- Dữ liệu từ hệ thống upstream/downstream.
- Load test, benchmark và pilot.
- Contract, quota và forecast của đối tác.
- Kế hoạch mở feature hoặc chuyển traffic.

### Các thành phần của workload

- Request rate trung bình, peak và burst.
- Concurrent users/connections.
- Transaction rate theo business journey.
- Read/write ratio và kích thước payload.
- Event/queue arrival rate.
- Batch job và scheduled workload.
- Background retry và replay.
- Data growth, storage và retention.
- Region/tenant distribution.
- Thời gian cao điểm và thời gian kéo dài.

### Không chỉ dự báo request/giây

Một request có thể tạo nhiều database query, event, provider call và background task. Để dự báo capacity, cần hiểu amplification factor của mỗi journey.

Ví dụ, một lần tạo đơn có thể tạo:

- Một request API.
- Một hoặc nhiều truy vấn database.
- Một lần gọi payment provider.
- Một event order-created.
- Một tác vụ fulfillment.
- Một notification.

Nếu mỗi transaction tạo ra nhiều side effect, peak request rate cần được chuyển thành workload theo từng dependency và queue.

## 4. Xây dựng kịch bản low, base và high

Không nên dùng một forecast duy nhất. Tối thiểu cần có kịch bản thấp, cơ sở và cao để hiểu mức nhạy của hệ thống và support team.

| Kịch bản | Cách xây dựng | Cách sử dụng |
|---|---|---|
| Low | Adoption hoặc traffic thấp hơn kỳ vọng, ít cohort | Xác định mức vận hành tối thiểu |
| Base | Dự báo hợp lý theo kế hoạch và baseline | Lập capacity và roster thông thường |
| High | Adoption nhanh, peak, campaign hoặc retry amplification | Kiểm tra headroom và điều kiện giới hạn rollout |
| Stress/edge | Dependency chậm, alert tăng, batch trùng peak hoặc provider quota thấp | Xác định overload control và stop condition |

### Ghi giả định

Mỗi kịch bản nên nêu:

- Traffic multiplier so với baseline.
- Tỷ lệ user/tenant tham gia.
- Request mix và transaction mix.
- Peak duration và burst profile.
- Error/retry assumption.
- Dependency availability/quota assumption.
- Ticket/incident rate assumption.
- Confidence range và nguồn dữ liệu.

Không biến kịch bản high thành một con số tùy ý. Hãy liên kết nó với growth plan, load test, historical peak hoặc failure scenario có cơ sở.

### Công thức forecast minh họa

~~~text
projected_peak_rps =
    measured_baseline_peak_rps
    * expected_traffic_growth_factor
    * rollout_or_campaign_factor

dependency_call_rate =
    business_transaction_rate
    * average_calls_to_dependency_per_transaction

effective_attempt_rate =
    original_attempt_rate
    + retry_attempt_rate
    + replay_attempt_rate
~~~

Các hệ số phải được đo hoặc ghi rõ là giả định. Không cộng các multiplier một cách máy móc nếu chúng đã phản ánh cùng một yếu tố tăng trưởng.

## 5. Tính workload theo phạm vi rollout

Khi traffic được mở theo cohort, cần dự báo tải của từng bước chứ không chỉ tải toàn bộ hệ thống.

Ví dụ minh họa:

| Giai đoạn | Cohort/traffic | Mục tiêu |
|---|---:|---|
| Internal pilot | Nhân viên/test tenant | Kiểm tra flow, logging và support path |
| Canary | 1% traffic đủ đại diện | Phát hiện regression với blast radius nhỏ |
| Early rollout | 5–10% traffic | Kiểm tra capacity và hành vi dependency |
| Expanded rollout | 25–50% traffic | Xác nhận hiệu năng ở quy mô gần mục tiêu |
| Full rollout | 100% traffic trong scope | Chuyển sang vận hành bình thường sau hypercare |

Tỷ lệ trên chỉ là ví dụ. Chọn cohort theo rủi ro, không chỉ theo phần trăm. Có thể bắt đầu bằng một nhóm tenant ít criticality nhưng đủ đa dạng về request mix; tránh cohort chỉ chứa traffic dễ.

### Kiểm tra tải đồng thời

Khi tăng cohort, workload mới cộng với workload cũ. Cần kiểm tra:

- Tổng traffic trên service.
- Tổng connection/query tới database.
- Tổng call tới vendor và quota.
- Queue arrival so với consumer throughput.
- Background job và batch overlap.
- Resource dùng chung với service khác.
- Support demand từ cả cohort cũ và mới.

### Mở rộng theo gate

Chỉ tăng phạm vi khi gate hiện tại đạt trong cửa sổ quan sát đã định. Gate cần bao gồm business success, latency, error, saturation, dependency health, data integrity và support readiness.

## 6. Chuyển traffic thành nhu cầu hỗ trợ

Traffic không trực tiếp bằng số ticket hoặc incident. Cần sử dụng dữ liệu lịch sử hoặc pilot để ước lượng mối quan hệ giữa workload và operational demand.

Các nhóm demand:

- Alert tự động cần người xem xét.
- Incident cần điều tra hoặc phối hợp.
- Customer support ticket.
- Request hỗ trợ từ internal user hoặc partner.
- Manual operation, reconciliation hoặc replay.
- Vendor case và dependency escalation.
- Change/rollback task.
- Báo cáo trạng thái và communications.

### Các yếu tố làm tăng demand

- Release thay đổi behavior hoặc workflow.
- Khách hàng cần hướng dẫn hoặc cấu hình lại.
- Migration làm phát sinh dữ liệu pending.
- Dependency mới chưa quen thuộc với on-call.
- Alert chưa được tuning và tạo noise.
- Error message hoặc self-service chưa đủ rõ.
- Tài liệu/runbook chưa hoàn chỉnh.
- Rollout diễn ra ngoài giờ làm việc.
- Nhiều component được phát hành cùng lúc.

### Ước lượng ticket và incident

Có thể bắt đầu từ:

- Ticket trên mỗi 1.000 active user hoặc transaction.
- Incident trên mỗi release hoặc change.
- Alert page trên mỗi service-hour.
- Tỷ lệ alert cần escalation.
- Tỷ lệ ticket phải chuyển specialist.
- Thời gian xử lý trung bình theo loại vấn đề.

Các tỷ lệ này cần được tính từ dữ liệu nội bộ phù hợp hoặc pilot. Nếu chưa có dữ liệu, dùng khoảng ước lượng và tăng buffer; không trình bày giả định như số đo thực tế.

## 7. Mô hình hóa năng lực hỗ trợ

Support capacity là năng lực có thể huy động trong khoảng thời gian cần thiết, không phải tổng headcount của tổ chức. Cần xem người trực, kỹ năng, lịch, mức sẵn sàng, công cụ và quyền.

### Các thành phần

- Service desk hoặc L1 support.
- Primary và secondary on-call.
- Application/service specialist.
- Database, network, platform, security và data specialist.
- Incident commander và communications lead.
- Product/business owner.
- Vendor/partner support.
- Release/change operator.
- Tooling: paging, ticketing, incident bridge, dashboard và runbook.

### Skill coverage matrix

| Năng lực | Primary | Backup | Specialist | Cần có ngoài giờ? |
|---|---|---|---|---|
| Application/service | Có | Có | Service owner | Theo tier |
| Database/data | Theo kiến trúc | Có | Database/data owner | Nếu critical path |
| Platform/network | Theo kiến trúc | Có | Platform/network on-call | Nếu critical path |
| Security/IAM | Security route | Backup | Security on-call | Theo risk |
| Vendor integration | Integration owner | Backup | Vendor support | Theo entitlement |
| Incident command | IC roster | Alternate IC | Operations lead | Với incident nghiêm trọng |
| Customer communication | Support lead | Backup | Business owner | Theo customer commitment |

Ma trận phải chỉ ra người/nhóm cụ thể trong roster thực tế và cách liên hệ. Một ô ghi “Platform team” không đủ nếu người trực không biết ai nhận page.

### Coverage không đồng nghĩa availability

Người có tên trong lịch trực có thể đang nghỉ, bị mất kết nối hoặc xử lý incident khác. Cần có secondary, escalation manager, giới hạn số incident đồng thời và phương án khi nhiều service cùng bị ảnh hưởng.

## 8. Ước lượng effort hỗ trợ và utilization

Có thể dùng mô hình workload đơn giản để ước lượng giờ hỗ trợ cần thiết. Mô hình phải tính cả thời gian xử lý, phối hợp và context switching.

~~~text
support_hours =
    sum(expected_cases_by_type * average_handling_hours_by_type)
    + coordination_hours
    + release_watch_hours
    + reporting_and_handoff_hours

available_support_hours =
    scheduled_people_hours
    * effective_availability_factor

planned_utilization =
    support_hours / available_support_hours
~~~

Effective availability phải trừ thời gian nghỉ, họp, công việc khác, training, handoff và thời gian không thể nhận thêm incident. Không coi 8 giờ lịch làm việc là 8 giờ xử lý ticket.

### Tính tải theo skill

Tổng giờ hỗ trợ có thể thấp nhưng một kỹ năng hiếm vẫn là bottleneck. Ví dụ, nhiều ticket đơn giản có thể được L1 xử lý, trong khi chỉ một database specialist có quyền xử lý migration hoặc failover. Tính demand và capacity riêng theo nhóm kỹ năng.

### Không dùng utilization tối đa làm mục tiêu

On-call và incident response cần headroom. Nếu mọi người đã dùng hết capacity cho công việc dự kiến, một incident bất ngờ sẽ không có người xử lý. Xác định utilization target theo loại công việc và giữ buffer cho demand không dự báo được.

### Queueing và thời gian chờ

Khi arrival rate gần bằng service rate, hàng đợi có thể tăng nhanh dù số ticket chỉ tăng nhẹ. Theo dõi:

- Ticket/alert arrival rate.
- Số case đang mở.
- Age của case lâu nhất.
- Thời gian acknowledge và first response.
- Thời gian xử lý và handoff.
- Tỷ lệ case reopen.
- Tỷ lệ chuyển specialist.

Nếu backlog tăng liên tục, thêm người hoặc tăng thời gian làm việc có thể chưa đủ; cần giảm alert noise, sửa nguyên nhân lặp lại hoặc giới hạn rollout.

## 9. Đối chiếu năng lực kỹ thuật với traffic

Năng lực compute và nền tảng phải được đo theo workload dự kiến, bao gồm cả tải phát sinh khi một phần hệ thống lỗi.

### Compute và runtime

- CPU/memory request, limit và headroom.
- Replica/node capacity và autoscaling delay.
- Thread, worker, connection pool.
- Startup time và cold start.
- JVM/runtime heap, GC hoặc tương đương.
- Scheduling capacity và pod placement.

### Data và storage

- Database query/transaction throughput.
- Connection limit và lock contention.
- IOPS, storage latency và growth.
- Cache capacity, hit ratio và invalidation.
- Object storage request/quota.
- Replication lag và backup workload.

### Network và dependency

- Bandwidth, connection tracking và NAT capacity.
- DNS, TLS handshake và certificate path.
- Vendor quota/rate limit/concurrency.
- Timeout, retry, circuit breaker và bulkhead.
- Region/zone failure headroom.
- Egress cost và provider throttling.

### Async processing

- Queue arrival rate và consumer throughput.
- Partition/consumer concurrency.
- Backlog capacity và retention.
- Oldest message age.
- DLQ growth và replay rate.
- Backpressure và drain time sau outage.

### Capacity khi lỗi

Không chỉ kiểm tra tất cả dependency hoạt động. Cần xem service xử lý ra sao khi một region, node hoặc provider mất khả năng phục vụ. Traffic có dồn sang phần còn lại và làm quá tải không? Retry có khuếch đại request không? Support team có phải thao tác thủ công để giảm tải không?

## 10. Đối chiếu support coverage với thời gian và múi giờ

Traffic có thể tăng vào thời điểm nhóm hỗ trợ không có đủ coverage. Cần đối chiếu release window với lịch trực, ngày nghỉ và support hours của vendor.

Kiểm tra:

- Primary và secondary có mặt trong toàn bộ release window không?
- Specialist cần thiết có thể phản hồi ngoài giờ không?
- Incident commander/alternate có sẵn sàng không?
- Support desk có thể nhận customer ticket không?
- Vendor có 24x7 support hay chỉ business hours?
- Có khoảng trống khi chuyển ca hoặc qua múi giờ không?
- Release có trùng holiday, campaign hoặc change freeze không?
- Nếu incident kéo dài nhiều giờ, ca tiếp theo tiếp quản thế nào?

### Follow-the-sun

Nếu dùng nhiều múi giờ, xác định điểm chuyển giao, thời gian overlap và người chịu trách nhiệm khi không có overlap. Không mặc định nhóm ở múi giờ khác sẽ nhận incident ngay nếu lịch trực không ghi rõ.

### Giới hạn incident đồng thời

Một on-call có thể xử lý một incident nghiêm trọng hiệu quả nhưng không thể đồng thời điều tra nhiều sự cố phức tạp. Xác định escalation khi primary đang bận, secondary tiếp quản hay manager phân bổ lại. Với release lớn, cân nhắc dedicated launch support để không lấy toàn bộ năng lực từ vận hành thường ngày.

## 11. Đối chiếu vendor và dependency support

Service có thể có đủ người nội bộ nhưng vẫn phụ thuộc vào response của cloud provider, identity service, payment gateway hoặc SaaS. Support capacity phải bao gồm cả quyền hỗ trợ bên ngoài.

Xác minh:

- Product, account và support tier.
- 24x7 hay business-hours coverage.
- Severity mapping và response target.
- Hotline/emergency case channel.
- Technical account manager hoặc escalation manager.
- Quota và entitlement có đủ cho rollout không?
- Vendor maintenance window có trùng release không?
- Data/evidence nào được phép chia sẻ?
- Internal owner nào mở và theo dõi case?
- Workaround khi vendor không phản hồi là gì?

Response target không đồng nghĩa resolution target. Kế hoạch cần giả định vendor có thể chỉ acknowledge mà chưa khôi phục được service. Internal team vẫn chịu trách nhiệm với customer impact, workaround và incident coordination.

## 12. Đánh giá release scope theo năng lực hỗ trợ

Phạm vi rollout cần phản ánh cả technical headroom lẫn support headroom. Nếu năng lực chưa đủ, có thể giảm cohort, tách feature hoặc chia release thành nhiều đợt.

### Các lựa chọn điều chỉnh

- Giảm tỷ lệ traffic hoặc số tenant trong cohort.
- Chỉ bật một business journey trước.
- Tách migration dữ liệu khỏi feature rollout.
- Giới hạn region hoặc loại request.
- Tạm hoãn workload có rủi ro cao.
- Bổ sung dedicated on-call hoặc specialist.
- Kéo dài hypercare và tăng monitoring.
- Chỉ phát hành trong khung giờ có đủ coverage.
- Giữ feature flag/kill switch để disable nhanh.

### Không chọn cohort chỉ vì dễ vận hành

Cohort phải đại diện đủ cho traffic và các trường hợp dữ liệu. Nếu chỉ chọn tenant đơn giản, test có thể không phát hiện vấn đề ở tenant lớn, tích hợp phức tạp hoặc request mix khác. Cân bằng giữa blast radius nhỏ và tính đại diện.

### Release waves

Mỗi wave cần:

- Scope/cohort và tỷ lệ traffic.
- Entry criteria.
- Duration/stability window.
- Metric và support signal cần theo dõi.
- Người quyết định tiếp tục/dừng.
- Điều kiện rollback hoặc disable.
- Thời gian nghỉ giữa các wave nếu cần.

Không tự động mở wave kế tiếp chỉ vì hết thời gian. Phải kiểm tra gate.

## 13. Hypercare và launch support

Hypercare là giai đoạn hỗ trợ tăng cường ngay sau khi release hoặc mở rộng phạm vi. Nó cần có mục tiêu, thời hạn và điều kiện kết thúc.

### Thành phần hypercare

- Dedicated release/on-call channel.
- Primary/secondary và specialist roster.
- Incident commander hoặc launch lead.
- Dashboard và synthetic monitoring.
- Ticket triage và customer communication.
- Vendor escalation contact.
- Change freeze hoặc kiểm soát thay đổi.
- Nhịp cập nhật trạng thái.
- Exit criteria và handoff về vận hành bình thường.

### Xác định thời lượng

Thời lượng hypercare dựa trên:

- Criticality của service và release.
- Thời gian để quan sát peak/batch/settlement.
- Mức độ thay đổi và độ mới của dependency.
- Lịch sử incident và khả năng phát hiện muộn.
- Thời gian khách hàng phản hồi.
- Kết quả stability window.

Không kết thúc hypercare chỉ vì không có page trong vài giờ nếu các batch quan trọng chưa chạy hoặc traffic chưa đạt peak.

### Exit criteria

- SLI/SLO ổn định trong cửa sổ đã định.
- Ticket/incident backlog trong ngưỡng.
- Không còn defect blocker hoặc unknown data state.
- Alert routing và runbook đã được xác minh.
- On-call team thường trực nhận handoff.
- Vendor/dependency case đã có owner.
- Residual risk và action còn lại được ghi.

## 14. Đặt guardrail khi demand vượt capacity

Khi traffic hoặc support demand cao hơn dự báo, nhóm cần có cách giảm tải trước khi chất lượng dịch vụ suy giảm nghiêm trọng.

### Technical guardrail

- Rate limit theo tenant/client.
- Queue admission control và backpressure.
- Giới hạn concurrency và worker pool.
- Circuit breaker và retry budget.
- Tạm dừng batch/replay không thiết yếu.
- Autoscaling có quota/headroom.
- Shed load theo priority.
- Degrade hoặc tắt feature không cốt lõi.

### Operational guardrail

- Giới hạn cohort hoặc dừng wave tiếp theo.
- Gọi secondary/specialist theo escalation policy.
- Kích hoạt incident commander khi nhiều nhóm cần phối hợp.
- Tạm dừng thay đổi không thiết yếu.
- Tăng cadence status update.
- Chuyển ticket theo severity và business impact.
- Gọi vendor theo support entitlement.

### Customer/business guardrail

- Công bố degraded mode hoặc giới hạn chức năng.
- Ưu tiên giao dịch cốt lõi.
- Hướng dẫn workaround đã được phê duyệt.
- Dừng onboarding cohort mới.
- Thông báo nếu SLA/SLO hoặc cam kết bị ảnh hưởng.

Guardrail cần được định nghĩa trước release. Không chờ đến khi on-call quá tải mới quyết định cách giảm traffic.

## 15. Thiết lập metric và ngưỡng cảnh báo

Đo cả sức khỏe hệ thống lẫn sức khỏe của quy trình hỗ trợ.

### System metrics

- Request/transaction rate và concurrency.
- Availability, success rate và error budget burn.
- Latency p50/p95/p99.
- CPU, memory, disk, IOPS và network saturation.
- Database pool, lock và query latency.
- Queue depth, oldest age và consumer lag.
- Dependency latency, quota và error rate.
- Retry, timeout, circuit breaker và fallback count.

### Support metrics

- Page/alert volume theo service và severity.
- Acknowledge time và first action time.
- Incident count và concurrent incident count.
- Ticket arrival rate, backlog và oldest ticket age.
- Escalation rate và time to specialist.
- On-call interruption và after-hours load.
- Handoff delay và unowned incident.
- Vendor response time và open case age.
- Hypercare action backlog.

### Release metrics

- Traffic/tenant scope hiện tại.
- Wave completion và stability window.
- Error/latency theo cohort.
- Rollback/disable event.
- Defect và support case theo release.
- Customer contact rate sau rollout.

### Ngưỡng phải dẫn tới hành động

Một dashboard không có owner hoặc response action không phải guardrail. Với mỗi ngưỡng, ghi:

- Metric và nguồn.
- Window và threshold.
- Severity.
- Owner/notification route.
- Hành động đầu tiên.
- Điều kiện pause/rollback.

## 16. Quy trình khi demand vượt dự báo

Khi ticket, alert hoặc incident tăng nhanh hơn capacity, người điều phối cần quyết định ưu tiên và giảm nguồn phát sinh.

1. Xác nhận tín hiệu là demand thật hay alert noise.
2. Phân loại severity và customer/business impact.
3. Đếm concurrent incident và năng lực còn lại theo skill.
4. Gọi secondary/specialist hoặc incident commander.
5. Tạm dừng mở rộng rollout nếu gate không còn đạt.
6. Giảm traffic, concurrency hoặc workload không cốt lõi theo guardrail.
7. Ưu tiên ticket và incident theo impact.
8. Thông báo support/business/customer theo policy.
9. Ghi quyết định, owner và thời điểm đánh giá lại.
10. Chỉ resume rollout khi capacity và support backlog trở lại ngưỡng.

### Tránh chỉ bổ sung nhân sự

Nếu alert storm hoặc defect lặp lại là nguyên nhân, cần sửa alert rule hoặc sản phẩm. Thêm người vào một quy trình nhiều false positive có thể làm tăng chi phí mà không tăng khả năng phục hồi.

## 17. Lập kế hoạch release window và change collision

Một release có thể trùng với các thay đổi khác làm tăng rủi ro và support demand.

Trước khi chốt lịch, kiểm tra:

- Release khác trên cùng service hoặc dependency.
- Database migration hoặc schema change.
- Network/IAM/certificate rotation.
- Vendor maintenance.
- Backup, restore, batch hoặc settlement window.
- Campaign, billing cycle hoặc peak business.
- Holiday, weekend và coverage của team.
- Change freeze và incident đang mở.

Không lên lịch nhiều thay đổi có blast radius chung trong cùng cửa sổ nếu không thể phân biệt nguyên nhân khi có lỗi. Nếu buộc phải kết hợp, cần integration plan, owner tổng và rollback sequence.

## 18. Rehearsal năng lực hỗ trợ

Roster và capacity model cần được kiểm chứng bằng diễn tập. Một nhóm có thể có tên trong schedule nhưng không có quyền, công cụ hoặc thời gian để thực hiện nhiệm vụ.

### Kịch bản diễn tập

| Kịch bản | Cách thử | Kết quả cần xác minh |
|---|---|---|
| Peak traffic | Load test theo forecast high | System capacity và on-call dashboard đủ quan sát |
| Alert tăng đột biến | Simulation có kiểm soát | Routing, deduplication và triage hoạt động |
| Primary đang bận | Tabletop hoặc test escalation | Secondary tiếp quản đúng hạn |
| Specialist không có mặt | Diễn tập fallback | Backup skill/contact được huy động |
| Vendor chậm phản hồi | Tabletop theo support plan | Internal workaround và escalation hoạt động |
| Nhiều tenant báo lỗi | Support simulation | Ticket triage và customer communication có owner |
| Queue backlog | Load/fault exercise | Backpressure, drain và support monitoring đạt |
| Release rollback | Game day | Quyết định, quyền và người thực thi rõ |
| Handoff qua ca | Incident giả lập kéo dài | Context, owner và next action được bàn giao |
| Hypercare kết thúc | Review exit criteria | Service team nhận ownership và residual action |

### Tiêu chí pass

- Traffic profile được tái tạo hoặc mô phỏng có cơ sở.
- Dashboard hiển thị system và support signals.
- Primary/secondary nhận page đúng.
- Specialist và vendor contact có thể tiếp cận.
- Ticket/incident được phân loại và giao owner.
- Có thể pause rollout và giảm tải theo runbook.
- Incident commander điều phối được nhiều workstream.
- Handoff không làm mất ownership.
- Hypercare exit criteria có thể kiểm chứng.
- Action sau diễn tập có owner và deadline.

## 19. Runbook đối chiếu năng lực trước release

### Giai đoạn A: xác định scope và forecast

1. Chốt service, release, component và cohort.
2. Thu thập baseline traffic và request mix.
3. Xây low/base/high và stress scenario.
4. Tính dependency call, queue và data growth.
5. Xác định customer/business criticality.
6. Ghi assumption và độ tin cậy của forecast.

### Giai đoạn B: tính demand hỗ trợ

1. Ước lượng alert, incident, ticket và manual work.
2. Dùng lịch sử hoặc pilot để ước lượng rate.
3. Tính effort theo loại case và skill.
4. Kiểm tra support backlog hiện tại.
5. Tính concurrency và demand ngoài giờ.
6. Xác định vendor support và response target.

### Giai đoạn C: xác minh capacity

1. Chạy load/performance test theo forecast.
2. Kiểm tra headroom, quota và dependency.
3. Xác minh primary/secondary/specialist coverage.
4. Kiểm tra quyền, dashboard, runbook và paging.
5. Diễn tập escalation và support workflow.
6. Xác định guardrail khi overload.

### Giai đoạn D: quyết định rollout

1. So sánh system capacity với traffic forecast.
2. So sánh support capacity với operational demand.
3. Chọn cohort và wave phù hợp.
4. Đặt gate, stability window và stop condition.
5. Chỉ định launch lead, IC và hypercare roster.
6. Xin sign-off theo từng domain.

### Giai đoạn E: theo dõi và handoff

1. Theo dõi traffic, SLI/SLO và support metrics.
2. Dừng wave nếu gate không đạt.
3. Kích hoạt overload guardrail nếu demand tăng.
4. Ghi incident/ticket và quyết định.
5. Đánh giá hypercare exit criteria.
6. Bàn giao ownership và residual action.

## 20. Ví dụ: mở rộng dịch vụ đặt hàng theo cohort

Một order service chuẩn bị mở tính năng checkout mới cho nhiều tenant. Baseline hiện tại có traffic ổn định nhưng checkout mới gọi thêm payment provider và phát event tới fulfillment. Nhóm dự kiến mở theo các wave trong vài ngày.

**Forecast:** Product team cung cấp kế hoạch tenant và active user. Engineering chuyển forecast thành request rate, payment call rate, event arrival rate và queue drain requirement. Kịch bản high tính cả retry khi payment provider chậm và traffic tăng vào khung giờ cao điểm.

**System capacity:** Load test cho thấy API và database còn headroom ở mức cohort đầu, nhưng payment quota và consumer throughput là giới hạn. Nhóm đặt rate limit và theo dõi oldest message age; batch không thiết yếu được tránh chạy trùng peak.

**Support demand:** Nhóm ước lượng ticket về payment pending, checkout failure và trạng thái đơn dựa trên pilot. Primary/secondary checkout on-call, database specialist, payment integration owner và support lead được xếp lịch. Vendor support tier và hotline được xác minh.

**Rollout:** Wave đầu chỉ mở cho một nhóm tenant đại diện nhưng không gồm các account có quy trình settlement đặc biệt. Mỗi wave có stability window và gate theo payment success, queue lag, support ticket rate và acknowledge time. Launch lead có quyền dừng wave.

**Overload:** Nếu ticket payment pending hoặc queue oldest age vượt ngưỡng, nhóm dừng mở rộng, giảm concurrency consumer theo runbook, kiểm tra provider status và gọi integration specialist. Business owner quyết định có tạm tắt checkout mới hay chuyển về flow cũ.

**Hypercare:** Nhóm duy trì launch channel qua một chu kỳ peak và settlement. Khi SLI ổn định, backlog trong ngưỡng, ticket có owner và on-call team thường trực nhận handoff, hypercare mới kết thúc.

Ví dụ cho thấy rollout an toàn phụ thuộc cả quota/provider, consumer throughput, support demand và coverage. Traffic nhỏ không tự động đồng nghĩa rủi ro nhỏ.

## 21. Mẫu support capacity assessment

Mẫu YAML dưới đây giúp ghi forecast, demand, coverage và quyết định theo từng kịch bản. Các số liệu phải được thay bằng phép đo hoặc giả định đã được phê duyệt.

~~~yaml
support_capacity_assessment:
  service: "order-service"
  release_id: "[release ID]"
  owner: "[service owner]"
  forecast:
    baseline_peak_rps: "[measured value]"
    scenarios:
      low:
        traffic_factor: "[assumption]"
        rollout_scope: "[cohort]"
      base:
        traffic_factor: "[assumption]"
        rollout_scope: "[cohort]"
      high:
        traffic_factor: "[assumption]"
        rollout_scope: "[cohort]"
    dependency_call_rate: "[measured or estimated]"
    queue_arrival_rate: "[measured or estimated]"
  support_demand:
    expected_alerts_per_hour: "[estimate]"
    expected_incidents_per_release: "[estimate]"
    expected_tickets_per_1000_users: "[measured or estimated]"
    specialist_escalation_rate: "[estimate]"
    hypercare_hours: "[planned duration]"
  capacity:
    primary_oncall: "[schedule reference]"
    secondary_oncall: "[schedule reference]"
    specialist_coverage: "[skill matrix reference]"
    incident_commander: "[roster reference]"
    support_desk: "[coverage reference]"
    vendor_support: "[entitlement reference]"
    concurrent_incident_limit: "[approved limit]"
  guardrails:
    pause_rollout_if: "[approved thresholds]"
    traffic_limit: "[approved limit]"
    feature_kill_switch: "[control reference]"
    escalation_policy: "[policy reference]"
  decision:
    approved_scope: "[cohort/wave]"
    approver: "[decision authority]"
    status: "pending"
~~~

## 22. Mẫu rollout wave và hypercare plan

~~~yaml
release_support_plan:
  release_id: "[release ID]"
  launch_lead: "[role/reference]"
  waves:
    - name: "canary"
      scope: "[tenant/cohort]"
      traffic_share: "[approved percentage]"
      observation_window: "[duration]"
      gates:
        business_success: "[threshold]"
        p95_latency: "[threshold]"
        error_rate: "[threshold]"
        queue_oldest_age: "[threshold]"
        support_ticket_rate: "[threshold]"
      decision_owner: "[owner]"
    - name: "expanded"
      scope: "[next cohort]"
      traffic_share: "[approved percentage]"
      observation_window: "[duration]"
      gates: "[same or stricter approved gates]"
      decision_owner: "[owner]"
  hypercare:
    start: "[timestamp]"
    planned_end: "[timestamp]"
    primary_roster: "[schedule reference]"
    specialist_roster: "[schedule reference]"
    incident_channel: "[channel reference]"
    customer_update_cadence: "[policy]"
    exit_criteria:
      - "SLI stable for agreed window"
      - "support backlog within target"
      - "no unowned critical incident"
      - "operations handoff accepted"
  overload_actions:
    - "pause next rollout wave"
    - "apply approved rate limit"
    - "disable noncritical feature"
    - "escalate to incident commander"
  status: "planned"
~~~

Các trường threshold là placeholder. Không dùng các giá trị chưa đo hoặc chưa được phê duyệt làm cam kết release.

## 23. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh lưu lượng và phạm vi phát hành được dự báo có cơ sở, năng lực kỹ thuật đủ đáp ứng, và support organization có thể xử lý operational demand.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Release scope | Release plan, cohort, region, feature và change list | Biết chính xác ai và thành phần nào bị ảnh hưởng không? |
| Traffic forecast | Baseline, low/base/high, workload mix và nguồn dữ liệu | Forecast có cơ sở và có nêu uncertainty không? |
| Dependency workload | Call amplification, quota, queue và batch profile | Dependency có chịu được tải và retry không? |
| System capacity | Load test, headroom, quota và failure capacity | Hệ thống có đủ capacity ở từng wave không? |
| Support demand | Ticket/alert/incident forecast và assumption | Biết lượng công việc vận hành có thể phát sinh không? |
| Skill coverage | Roster, skill matrix, primary/secondary và backup | Có đúng chuyên môn ở đúng thời điểm không? |
| Time coverage | Lịch trực, timezone, holiday và vendor support hours | Có khoảng trống ngoài giờ hoặc khi handoff không? |
| Support tooling | Paging, ticketing, dashboard, bridge và runbook | Người trực có thể phát hiện và xử lý không? |
| Concurrency | Concurrent incident limit, backlog và availability factor | Nhóm có thể xử lý nhiều sự cố đồng thời không? |
| Rollout gates | Wave plan, stability window, stop condition và approver | Có thể dừng mở rộng dựa trên evidence không? |
| Hypercare | Launch roster, duration, exit criteria và handoff | Hỗ trợ tăng cường có đủ và kết thúc có kiểm soát không? |
| Vendor/dependency | Entitlement, hotline, escalation path và workaround | Có thể huy động hỗ trợ bên ngoài không? |
| Overload plan | Rate limit, backpressure, kill switch và pause action | Có thể giảm demand trước khi mất kiểm soát không? |
| Exercise | Load test, alert drill, escalation và handoff result | Forecast và support model đã được kiểm chứng chưa? |
| Decision | Capacity assessment, residual risk và sign-off | Phạm vi phát hành được phê duyệt có phù hợp năng lực không? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi mở rộng production, cần chứng minh:

- Release scope, cohort và traffic profile được xác định.
- Forecast low/base/high có nguồn dữ liệu và assumption.
- Workload theo dependency, queue, batch và retry đã được tính.
- Load/capacity test đạt mục tiêu và có headroom.
- Operational demand được ước lượng theo alert, incident và ticket.
- Primary, secondary, specialist và incident commander có coverage.
- Skill matrix và contact route được xác minh.
- Vendor support entitlement và ngoài giờ được kiểm tra.
- Ticketing, paging, dashboard và runbook hoạt động.
- Concurrent incident và overload guardrail được xác định.
- Rollout wave có entry/exit gate, stop condition và decision owner.
- Hypercare có roster, duration, exit criteria và handoff.
- Residual risk và giới hạn forecast có owner/approver.

Nếu system capacity đạt nhưng không có support coverage phù hợp, cần giảm phạm vi hoặc bổ sung năng lực trước khi release. Nếu support team đủ người nhưng workload chưa được kiểm chứng, chưa thể kết luận dịch vụ sẵn sàng nhận traffic dự kiến.

## 24. Những sai lầm thường gặp

**Chỉ so CPU và memory với traffic.** Operational demand còn gồm ticket, alert, incident và phối hợp. Đo cả system lẫn support capacity.

**Dùng traffic trung bình.** Peak, burst, retry và batch có thể tạo tải cao hơn nhiều. Dự báo theo profile và kịch bản.

**Coi headcount là support capacity.** Người có thể thiếu kỹ năng, quyền, lịch trực hoặc đang bận incident khác. Xác minh roster và skill coverage.

**Không tính dependency amplification.** Một request có thể tạo nhiều call/event. Ước lượng workload theo từng dependency.

**Không tính support demand từ release mới.** Khách hàng có thể cần hướng dẫn, trạng thái pending hoặc migration help. Dùng pilot và historical rate.

**Rollout theo phần trăm mà không xét cohort.** Một cohort nhỏ có thể có criticality cao hoặc request mix đặc biệt. Chọn cohort đại diện và phù hợp rủi ro.

**Mở wave tiếp theo chỉ vì hết giờ.** Thời gian không chứng minh gate đạt. Yêu cầu metric và support signal đạt.

**Không có secondary khi primary bận.** Một incident đồng thời có thể làm mất coverage. Định nghĩa concurrency và fallback.

**Giả định vendor 24x7.** Support tier có thể chỉ bao phủ giờ làm việc. Kiểm tra entitlement và hotline thực tế.

**Kết thúc hypercare quá sớm.** Batch, settlement hoặc peak có thể chưa diễn ra. Dùng stability window theo chu kỳ nghiệp vụ.

**Chỉ thêm người khi alert tăng.** Alert noise hoặc defect lặp lại cần được sửa. Giảm nguồn phát sinh demand và cải thiện automation.

**Không có overload action.** Nhóm có thể biết đang quá tải nhưng không biết ai dừng rollout hoặc giảm traffic. Đặt owner và quyền pause rõ.

## 25. Checklist kết thúc đánh giá

Trước khi ORR xác nhận năng lực hỗ trợ phù hợp với traffic và phạm vi phát hành, hãy kiểm tra:

- Scope release, cohort, region và business journey đã xác định.
- Traffic baseline và low/base/high forecast có nguồn và assumption.
- Request mix, concurrency, dependency calls, queue, batch và retry được tính.
- Capacity test có workload đại diện và headroom.
- Quota/provider limits và failure capacity đã kiểm tra.
- Alert, incident, ticket và manual support demand được ước lượng.
- Support effort được phân theo skill và thời gian.
- Primary, secondary, specialist, IC và support desk có coverage.
- Lịch trực bao phủ release window, múi giờ và handoff.
- Vendor support hours, entitlement và escalation path được xác minh.
- Ticketing, paging, dashboard và runbook sẵn sàng.
- Concurrent incident limit và overload actions rõ ràng.
- Rollout wave có gate, stability window, stop condition và approver.
- Hypercare có launch roster, duration, exit criteria và handoff.
- Load test, support drill và escalation rehearsal đã đạt.
- Residual risk, forecast limitation và action có owner/deadline.

Đối chiếu năng lực hỗ trợ với lưu lượng và phạm vi phát hành giúp nhóm chọn quy mô release mà hệ thống và con người đều có thể duy trì. Khi forecast được gắn với workload thực, demand hỗ trợ được ước lượng theo kỹ năng và thời gian, còn rollout có gate cùng overload control, quyết định go/no-go sẽ phản ánh đúng khả năng vận hành. Một release sẵn sàng là release có thể tiếp nhận traffic dự kiến, xử lý được tình huống xấu và có người chịu trách nhiệm cho từng bước mở rộng.
