# Thiết lập dấu hiệu dừng phát hành và ngưỡng quay lui

Một đợt phát hành có thể bắt đầu bình thường nhưng gây lỗi sau khi traffic tăng, cache thay đổi, một nhóm tenant sử dụng chức năng mới hoặc dependency nhận tải khác trước. Nếu nhóm chỉ kiểm tra dashboard bằng cảm nhận, quyết định tiếp tục hay quay lui sẽ chậm và thiếu nhất quán. Ngược lại, một ngưỡng quá nhạy có thể dừng nhầm release vì dao động bình thường hoặc lỗi không liên quan đến phiên bản mới.

**Dấu hiệu dừng phát hành (release stop signal)** là điều kiện cho biết rollout không nên tiếp tục mở rộng. **Ngưỡng quay lui (rollback threshold)** là điều kiện đã được xác định trước để đưa traffic hoặc hệ thống về trạng thái an toàn hơn khi có bằng chứng release gây suy giảm. Hai quyết định có liên quan nhưng không giống nhau: dừng rollout có thể chỉ cần giữ nguyên tỷ lệ canary để điều tra; rollback cần một hành động thay đổi trạng thái đã triển khai.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, thiết lập dấu hiệu dừng và ngưỡng rollback là một phần của đánh giá mức sẵn sàng vận hành trước production. Module bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy mỗi release cần có tín hiệu đo được, người có quyền quyết định, hành động tương ứng và bằng chứng xác minh sau hành động. Operational Readiness Review (ORR) cần kiểm tra các điều kiện này trước khi cho phép triển khai.

Không có một bộ ngưỡng phần trăm dùng chung cho mọi dịch vụ. Ngưỡng phải dựa trên SLO, baseline, lưu lượng, mức độ quan trọng, khả năng quan sát và mức rủi ro của thay đổi. Các con số trong ví dụ chỉ minh họa cách thiết kế, không phải mặc định để sao chép vào production.

## 1. Phân biệt các quyết định trong một đợt phát hành

Một quy trình release nên định nghĩa rõ những quyết định có thể xảy ra khi quan sát tín hiệu.

| Quyết định | Ý nghĩa | Hành động thường gặp |
|---|---|---|
| Continue | Tín hiệu nằm trong giới hạn và đủ bằng chứng | Tiếp tục sang bước rollout tiếp theo |
| Hold/Pause | Chưa đủ bằng chứng hoặc có tín hiệu bất thường cần kiểm tra | Giữ nguyên tỷ lệ traffic, không mở rộng thêm |
| Abort current step | Bước đang chạy có lỗi hoặc không đạt gate | Dừng rollout hiện tại, giữ phiên bản ổn định |
| Rollback | Có bằng chứng release gây rủi ro và phiên bản trước còn an toàn | Đưa traffic/artifact/config về trạng thái trước |
| Mitigate/Forward-fix | Rollback không an toàn hoặc không giải quyết nguyên nhân | Tắt feature, giảm tải, sửa nóng hoặc triển khai bản vá |
| Escalate | Tác động vượt quyền quyết định thông thường | Kích hoạt incident process và người chỉ huy sự cố |

**Dừng rollout không đồng nghĩa luôn phải rollback.** Nếu canary có một cảnh báo chưa rõ nguyên nhân, giữ nguyên tỷ lệ để thu thập dữ liệu có thể là hành động đúng. Nếu release làm sai dữ liệu hoặc gây lỗi nghiêm trọng trên toàn bộ traffic, cần hành động khẩn cấp theo runbook và quyền đã được phê duyệt.

### 1.1. Ba lớp điều kiện

- **Pre-deployment gate:** điều kiện phải đạt trước khi bắt đầu, ví dụ artifact đã ký, migration tương thích, dashboard và rollback plan sẵn sàng.
- **Progression gate:** điều kiện phải đạt trước khi tăng tỷ lệ traffic hoặc chuyển sang nhóm tiếp theo.
- **Rollback trigger:** điều kiện buộc đưa hệ thống về trạng thái an toàn hơn vì rủi ro release đã vượt mức chấp nhận.

Tách ba lớp giúp tránh dùng một ngưỡng duy nhất cho mọi giai đoạn. Một lỗi nhỏ trong môi trường test có thể chặn phát hành trước production; một tín hiệu ở canary có thể chỉ yêu cầu pause; một lỗi toàn hệ thống có thể kích hoạt rollback ngay.

## 2. Bắt đầu từ SLI, SLO và mức độ quan trọng

Ngưỡng release phải phản ánh tác động lên người dùng và nghiệp vụ. Metric hạ tầng hữu ích để chẩn đoán, nhưng không nên thay thế SLI mô tả chất lượng dịch vụ.

### 2.1. Xác định SLI liên quan đến thay đổi

Các SLI thường dùng:

| SLI | Cách đo | Ví dụ tác động release |
|---|---|---|
| Availability/success rate | Request hợp lệ hoàn tất thành công / tổng request hợp lệ | Tăng 5xx hoặc lỗi nghiệp vụ |
| Latency | p50/p95/p99 thời gian hoàn tất | Query chậm, lock, serialization hoặc dependency call tăng |
| Correctness | Kết quả đúng theo invariant / tổng kết quả được kiểm tra | Response thành công nhưng dữ liệu sai |
| Freshness | Tuổi dữ liệu hoặc độ trễ đồng bộ | Consumer lag hoặc projection không cập nhật |
| Completion | Công việc hoàn tất trước deadline / tổng công việc đến hạn | Job hoặc workflow bị kẹt |
| Saturation | Mức sử dụng tài nguyên có liên hệ đến năng lực | Pool, CPU, queue hoặc connection chạm giới hạn |

Với dịch vụ bất đồng bộ, HTTP success rate có thể vẫn tốt trong khi queue backlog và oldest message age tăng. Với dịch vụ tài chính, response 200 không chứng minh giao dịch đúng. Chọn SLI phù hợp với hành vi mà release có thể ảnh hưởng.

### 2.2. Liên kết ngưỡng với SLO

Nếu SLO availability là 99,9% trong cửa sổ 30 ngày, error budget tương ứng là 0,1% số sự kiện/request được tính theo định nghĩa SLI. Release không nên tiêu thụ một phần lớn error budget trong thời gian ngắn mà không có quyết định rõ.

Ngưỡng có thể dùng:

- Mức vi phạm SLO trực tiếp.
- Tốc độ tiêu thụ error budget (error budget burn rate).
- Mức suy giảm so với baseline trước release.
- Mức chênh lệch giữa canary và control/stable cohort.
- Một invariant nghiệp vụ không được phép vi phạm, bất kể SLO tổng.

SLO là mục tiêu dịch vụ trong một cửa sổ dài hơn; release guardrail cần phản ứng nhanh hơn khi có regression. Không đợi hết cửa sổ SLO mới quyết định dừng rollout.

### 2.3. Phân loại mức độ nghiêm trọng

Một ma trận severity có thể giúp thống nhất phản ứng:

| Mức | Ví dụ tín hiệu | Hành động |
|---|---|---|
| Critical | Mất dữ liệu, giao dịch sai, lộ quyền truy cập, lỗi diện rộng hoặc SLI quan trọng sụp đổ | Dừng rollout và kích hoạt rollback/mitigation khẩn cấp theo runbook |
| High | Error/latency vượt ngưỡng nghiêm trọng và có tương quan với release | Pause ngay; rollback nếu điều kiện xác nhận đạt |
| Medium | Suy giảm cục bộ, một cohort hoặc một dependency có dấu hiệu bất thường | Hold rollout, điều tra và đánh giá thêm |
| Low | Dao động nhỏ, không vượt guardrail, không có tác động người dùng rõ | Tiếp tục quan sát hoặc ghi nhận, không tự động rollback |

Severity phải gắn với tác động và phạm vi, không chỉ với tên metric. Một lỗi nhỏ ở luồng thanh toán có thể nghiêm trọng hơn một mức tăng CPU lớn nhưng chưa ảnh hưởng người dùng.

## 3. Xây dựng baseline trước release

Không thể xác định regression nếu không biết trạng thái bình thường của dịch vụ.

### 3.1. Baseline cần đại diện

Thu thập baseline trong các điều kiện phù hợp:

- Cùng khung giờ và mô hình traffic có tính mùa vụ.
- Cùng region, tenant class, endpoint và workload class.
- Có cả thời điểm bình thường và peak hợp lý.
- Bao gồm các percentile latency, không chỉ average.
- Bao gồm error rate, throughput, queue age và saturation.
- Có đủ mẫu để tránh kết luận từ vài request.
- Ghi nhận các thay đổi dependency hoặc hạ tầng xảy ra cùng thời điểm.

Nếu baseline của một endpoint là 20 request/phút, một lỗi đơn lẻ có thể làm tỷ lệ lỗi biến động lớn. Khi volume thấp, dùng cửa sổ dài hơn, synthetic probe hoặc tiêu chí hard failure cụ thể; không tự động áp dụng cùng quy tắc thống kê với endpoint có hàng nghìn request/giây.

### 3.2. Dùng baseline tương đương

So sánh canary với stable cohort trong cùng khoảng thời gian nếu có thể. Điều này giúp tách tác động của release khỏi traffic toàn hệ thống, dependency outage hoặc sự kiện bên ngoài. Nếu không có control cohort, so sánh với baseline gần nhất có cùng điều kiện và ghi rõ hạn chế.

### 3.3. Baseline phải được version hóa

Ghi thời điểm và nguồn metric, cấu hình dashboard/query, traffic filter, phiên bản ứng dụng, hạ tầng và các ngoại lệ. Khi SLO hoặc cách tính SLI thay đổi, cần cập nhật guardrail và giải thích sự khác biệt; không âm thầm thay ngưỡng trong lúc rollout.

## 4. Chọn tín hiệu dừng phát hành

Tín hiệu tốt phải đo được, có nguồn dữ liệu đáng tin cậy, liên quan đến thay đổi và gắn với một hành động.

### 4.1. Tín hiệu người dùng

- Success rate hoặc error rate của API quan trọng.
- p95/p99 latency và timeout.
- Tỷ lệ giao dịch hoàn tất đúng.
- Tỷ lệ thanh toán, đặt hàng hoặc đăng nhập thất bại.
- Freshness và thời gian hoàn tất workflow.
- Tỷ lệ người dùng gặp lỗi theo cohort/region/tenant.

Đây thường là nhóm guardrail quan trọng nhất vì phản ánh kết quả cuối cùng. Cần lọc request không hợp lệ hoặc traffic bot theo định nghĩa SLI đã công bố, tránh làm metric bị nhiễu bởi lưu lượng ngoài phạm vi.

### 4.2. Tín hiệu kỹ thuật và dependency

- Database query latency, lock wait, deadlock và connection pool wait.
- HTTP/gRPC dependency error, timeout, rate limit và circuit breaker state.
- Queue depth, oldest message age, consumer lag và DLQ.
- CPU throttling, memory pressure, GC pause và restart/OOM.
- Thread pool saturation, rejected task và event-loop delay.
- DNS/TLS failure, connection reset và network retransmit.
- Replication lag, transaction log growth và storage latency.

Các tín hiệu này thường giúp phát hiện nguyên nhân trước khi SLI người dùng suy giảm nghiêm trọng. Tuy nhiên, một metric kỹ thuật tăng không phải lúc nào cũng yêu cầu rollback. Ví dụ CPU tăng sau release có thể là tải tăng hợp lệ; cần kiểm tra headroom và tác động SLI.

### 4.3. Tín hiệu nghiệp vụ và dữ liệu

- Tỷ lệ giao dịch bị duplicate hoặc ở trạng thái không hợp lệ.
- Chênh lệch ledger, tổng tiền hoặc số lượng tồn kho.
- Tỷ lệ workflow pending quá hạn.
- Số message vào DLQ hoặc bị xử lý lại.
- Sai lệch schema, dữ liệu null bất thường hoặc invariant violation.
- Tỷ lệ request bị từ chối do quyền truy cập thay đổi.

Một số điều kiện nghiệp vụ phải là hard stop. Ví dụ, nếu release tạo giao dịch trùng hoặc làm sai số dư, không nên chờ đủ một cửa sổ latency mới quyết định dừng.

### 4.4. Tín hiệu quy trình và an toàn

- Health/readiness của canary không đạt.
- Smoke test hoặc synthetic transaction bắt buộc thất bại.
- Artifact, config hoặc schema version không đúng release plan.
- Migration vượt thời gian hoặc lock budget.
- Telemetry mất dữ liệu khiến không thể đánh giá guardrail.
- Rollback mechanism hoặc deployment controller không hoạt động như dự kiến.

Thiếu khả năng quan sát cũng có thể là điều kiện dừng. Nếu nhóm không thể xác nhận SLI quan trọng, không nên tiếp tục tăng exposure chỉ dựa trên giả định mọi thứ vẫn tốt.

## 5. Thiết kế ngưỡng tuyệt đối và ngưỡng tương đối

Hai loại ngưỡng bổ sung cho nhau.

### 5.1. Ngưỡng tuyệt đối

Ngưỡng tuyệt đối đặt giới hạn không được vượt, ví dụ:

- Error rate trên 3% trong 5 phút.
- p99 latency trên 1,5 giây trong 10 phút.
- Tỷ lệ giao dịch sai lớn hơn 0.
- Oldest message age vượt deadline nghiệp vụ.
- Database connection usage vượt mức an toàn đã được DBA xác nhận.

Ưu điểm là dễ hiểu và dễ tự động hóa. Nhược điểm là có thể không phù hợp với endpoint có tải và đặc tính khác nhau.

### 5.2. Ngưỡng tương đối

Ngưỡng tương đối so sánh với baseline hoặc stable cohort:

- Error rate canary cao hơn stable cohort một mức đã định.
- p99 latency tăng hơn 50% so với baseline tương đương.
- Throughput hoàn tất giảm trong khi arrival rate không đổi.
- Consumer lag tăng nhanh hơn mức bình thường.
- CPU hoặc connection usage tăng đáng kể sau release.

Ngưỡng tương đối giúp phát hiện regression nhỏ ở dịch vụ có SLO tốt, nhưng dễ bị sai khi baseline không đại diện hoặc control cohort cũng bị ảnh hưởng.

### 5.3. Kết hợp cả hai

Một guardrail có thể yêu cầu cả mức tuyệt đối lẫn mức tương đối để tránh false positive. Ví dụ: pause rollout nếu error rate canary lớn hơn stable cohort ít nhất 1 điểm phần trăm và vượt 2% trong hai cửa sổ liên tiếp. Điều kiện này chỉ là ví dụ; cần điều chỉnh theo traffic, SLO và độ trễ metric.

Với hard invariant như dữ liệu sai, lộ quyền hoặc giao dịch duplicate, không cần chờ điều kiện tương đối hay cửa sổ dài. Hành động có thể được kích hoạt ngay khi xác nhận tín hiệu đáng tin cậy.

## 6. Chọn cửa sổ đánh giá và độ tin cậy của tín hiệu

Ngưỡng không thể tách rời cửa sổ thời gian và số lượng mẫu.

### 6.1. Cửa sổ ngắn và dài

- Cửa sổ ngắn phát hiện spike nhanh, phù hợp với lỗi nghiêm trọng và dịch vụ có traffic cao.
- Cửa sổ dài giảm nhiễu và phát hiện suy giảm kéo dài, phù hợp với traffic thấp hoặc hành vi có chu kỳ.
- Multi-window yêu cầu tín hiệu xấu trong nhiều cửa sổ để giảm false positive nhưng vẫn phản ứng đủ nhanh.

Một lỗi mất dữ liệu hoặc quyền truy cập trái phép không nên chờ đủ 10 phút. Một mức tăng latency nhẹ trong vài giây có thể chỉ là dao động bình thường. Cần phân biệt hard stop với threshold có thời gian duy trì.

### 6.2. Minimum sample size

Percentile và tỷ lệ lỗi không đáng tin nếu số mẫu quá ít. Đặt minimum request count hoặc minimum event count cho mỗi cửa sổ. Nếu không đủ mẫu, trạng thái nên là `INSUFFICIENT_DATA`, không tự động coi là pass.

Với traffic thấp, bổ sung synthetic check hoặc test giao dịch an toàn. Synthetic test cần được đánh dấu riêng, không trộn vào SLI người dùng nếu định nghĩa SLI không bao gồm nó.

### 6.3. Độ trễ của telemetry

Metric có thể đến chậm do scrape interval, aggregation, streaming pipeline hoặc alert evaluation. Ghi rõ signal latency và thời gian từ sự kiện đến khi người trực nhận cảnh báo. Nếu telemetry pipeline bị lag, một cửa sổ vừa rồi có thể chưa đầy đủ.

Không tự động rollback chỉ vì dashboard trống. Trước tiên phân biệt không có traffic, mất telemetry và không có lỗi. Nhưng nếu telemetry bắt buộc cho release guardrail không hoạt động, dừng rollout cho đến khi có cách đánh giá thay thế được phê duyệt.

## 7. Dùng error budget burn rate làm guardrail

Burn rate cho biết tốc độ tiêu thụ error budget so với tốc độ cho phép theo SLO. Nó hữu ích để phát hiện release đang làm suy giảm độ tin cậy nhanh hơn nhiều so với mức ngân sách dài hạn.

Nếu SLO cho phép tỷ lệ lỗi 0,1%, tỷ lệ lỗi quan sát 1% tương ứng burn rate 10 lần so với ngân sách. Tuy nhiên, phép tính cụ thể phụ thuộc định nghĩa SLI, cửa sổ SLO và loại sự kiện được tính.

Một policy có thể kết hợp:

- Burn rate cao trong cửa sổ ngắn để phát hiện sự cố nhanh.
- Burn rate vừa phải nhưng kéo dài trong cửa sổ dài để phát hiện suy giảm âm ỉ.
- Điều kiện minimum traffic để tránh tỷ lệ nhiễu.
- So sánh canary với stable cohort để xác định mức tăng thêm do release.

Burn rate không thay thế hard business invariant. Một giao dịch sai duy nhất có thể yêu cầu dừng ngay cả khi error budget gần như chưa bị tiêu thụ.

## 8. Đặt guardrail theo giai đoạn canary

Canary release giới hạn exposure ban đầu và tăng dần khi bằng chứng cho thấy phiên bản mới an toàn.

Ví dụ một progression:

```mermaid
flowchart TD
    A[Pre-deployment gates] --> B[Deploy to isolated canary]
    B --> C[Smoke and synthetic checks]
    C --> D{All hard gates pass?}
    D -->|No| X[Stop and investigate]
    D -->|Yes| E[1% traffic]
    E --> F[Evaluate guardrails]
    F --> G{Signals within limits?}
    G -->|No, uncertain| H[Pause at current exposure]
    G -->|Confirmed release regression| R[Rollback or mitigate]
    G -->|Yes| I[5% then 20%]
    I --> J[Repeat evaluation]
    J --> K{Pass?}
    K -->|No| H
    K -->|Yes| L[50% then 100%]
```

Các tỷ lệ chỉ minh họa. Release có rủi ro cao có thể cần bước nhỏ hơn; release nội bộ hoặc có feature flag có thể dùng cách khác. Mỗi bước phải có thời gian quan sát và số mẫu tối thiểu.

### 8.1. Không chỉ đánh giá tổng traffic

Một lỗi có thể chỉ ảnh hưởng:

- Một region hoặc availability zone.
- Một loại tenant hoặc customer tier.
- Một endpoint, operation hoặc payment method.
- Một phiên bản client hoặc một loại thiết bị.
- Một tập dữ liệu hoặc một trạng thái nghiệp vụ.

Dashboard phải hỗ trợ phân đoạn theo các chiều có ý nghĩa, đồng thời tránh cardinality quá cao. Tỷ lệ lỗi toàn hệ thống có thể che giấu lỗi nghiêm trọng ở một cohort nhỏ.

### 8.2. Thời gian giữ mỗi bước

Giữ canary đủ lâu để thu thập mẫu đại diện và bao phủ hành vi quan trọng. Với job chạy theo giờ, cần quan sát ít nhất chu kỳ job liên quan. Với cache warm-up, cần tính thời gian ổn định cache. Với thay đổi có hiệu ứng theo ngày hoặc theo chu kỳ thanh toán, một vài phút không đủ.

Nếu không đủ traffic để đánh giá, giữ exposure thấp và bổ sung synthetic test hoặc kiểm thử có kiểm soát. Không tăng traffic chỉ vì thời gian chờ đã hết.

## 9. Phân loại hard stop và soft stop

### 9.1. Hard stop

Hard stop là điều kiện phải dừng ngay khi tín hiệu được xác nhận đáng tin cậy. Ví dụ:

- Mất hoặc sai dữ liệu quan trọng.
- Giao dịch tài chính duplicate hoặc sai số tiền.
- Vi phạm quyền truy cập hoặc lộ secret.
- Không thể ghi/đọc dữ liệu thiết yếu.
- Một luồng nghiệp vụ critical không thể hoàn tất.
- Smoke test bắt buộc cho thao tác nguy hiểm thất bại.
- Migration vượt lock/time budget đã được phê duyệt và gây ảnh hưởng production.

Hard stop cần định nghĩa nguồn xác nhận và cách tránh hành động nhầm do telemetry lỗi. Nhưng khi sự kiện đã được xác nhận, không chờ đủ cửa sổ percentile.

### 9.2. Soft stop

Soft stop là tín hiệu yêu cầu pause và điều tra, thường có cửa sổ thời gian hoặc yêu cầu nhiều điều kiện kết hợp:

- p99 tăng nhẹ nhưng chưa vượt SLO.
- CPU hoặc connection pool tăng nhanh nhưng còn headroom.
- Error rate tăng trong một cửa sổ nhưng sample size thấp.
- Một dependency có latency tăng nhưng chưa gây lỗi người dùng.
- Queue backlog tăng trong thời gian warm-up nhưng vẫn trong deadline.

Soft stop thường giữ nguyên tỷ lệ rollout, không tiếp tục mở rộng. Sau khi xác minh nguyên nhân, nhóm có thể tiếp tục, thay đổi ngưỡng theo quy trình hoặc rollback.

### 9.3. Không dùng một tín hiệu kỹ thuật làm quyết định duy nhất

Ví dụ CPU tăng 30% có thể là regression, nhưng cũng có thể do canary nhận request phức tạp hơn. Kết hợp CPU với throughput, latency, throttling và stable cohort. Ngược lại, nếu invariant nghiệp vụ bị vi phạm, không cần chờ CPU hay latency thay đổi.

## 10. Xác định rollback threshold

Rollback threshold cần trả lời rõ bốn điểm:

1. **Điều kiện:** metric, query hoặc sự kiện nào kích hoạt?
2. **Thời gian/mẫu:** cần kéo dài bao lâu hoặc bao nhiêu mẫu, trừ hard stop?
3. **Phạm vi:** canary, cohort, region hay toàn dịch vụ?
4. **Hành động:** rollback artifact, chuyển traffic, tắt feature, revert config hay forward-fix?

Một trigger nên đủ cụ thể để hai người trực khác nhau đưa ra cùng quyết định từ cùng một dữ liệu.

### 10.1. Ví dụ ngưỡng tham khảo

| Tín hiệu | Điều kiện pause/rollback minh họa | Ghi chú |
|---|---|---|
| HTTP 5xx | Canary vượt 2% trong 5 phút và cao hơn stable cohort rõ rệt | Cần minimum request count và loại trừ lỗi client |
| p99 latency | Vượt SLO hoặc tăng hơn 50% so với baseline trong 10 phút | Phân đoạn theo endpoint/operation |
| Business completion | Tỷ lệ hoàn tất giảm dưới ngưỡng domain | Dùng event hoàn tất, không chỉ HTTP response |
| Queue oldest age | Vượt deadline nghiệp vụ hoặc tăng liên tục | Đánh giá producer/consumer rate |
| DB pool | Pending acquire/timeout vượt ngưỡng và query latency tăng | Pool utilization cao đơn lẻ chưa đủ |
| Data invariant | Có một mismatch critical đã xác nhận | Hard stop, dừng ngay |
| Security | Một request trái phép thành công hoặc secret bị lộ | Hard stop và incident response |
| Telemetry | Mất toàn bộ tín hiệu bắt buộc trong rollout | Pause đến khi khôi phục khả năng đánh giá |

Các con số trên là ví dụ minh họa. Owner phải xác định threshold dựa trên baseline, SLO, traffic volume, rủi ro nghiệp vụ và thời gian phát hiện thực tế.

### 10.2. Ngưỡng phải có hành động tương ứng

Không tạo alert chỉ để hiển thị màu đỏ. Mỗi threshold phải chỉ rõ:

- Ai nhận và xác nhận tín hiệu.
- Có tự động pause/rollback hay cần quyết định thủ công.
- Cần xem dashboard hoặc log nào.
- Có thể tiếp tục rollout trong điều kiện nào.
- Điều kiện quay về stable state.
- Cách ghi nhận quyết định và thời điểm.

## 11. Phân biệt regression do release và sự cố bên ngoài

Không phải mọi lỗi xảy ra sau release đều do release gây ra. Dependency outage, traffic spike, network incident hoặc thay đổi hạ tầng có thể trùng thời điểm.

Để đánh giá quan hệ nhân quả:

- So sánh canary và stable cohort trong cùng khoảng thời gian.
- Kiểm tra thay đổi artifact, config, feature flag và infrastructure.
- Xác định endpoint/operation bị ảnh hưởng có nằm trong phạm vi code change không.
- Đối chiếu timeline của metric với thời điểm deploy và thời điểm tăng traffic.
- Kiểm tra dependency và provider status.
- Kiểm tra cùng loại lỗi trên phiên bản trước.
- Dùng trace, log và error fingerprint để tìm thay đổi mới.

Nếu toàn bộ phiên bản cùng lỗi do dependency ngoài, rollback có thể không giúp ích và còn tạo thêm tải. Nếu canary lỗi rõ rệt trong khi stable cohort bình thường, bằng chứng release regression mạnh hơn.

Khi chưa xác định được nguyên nhân nhưng tác động đang tăng, pause rollout trước. Trong sự cố nghiêm trọng, ưu tiên giảm tác động người dùng; điều tra quan hệ nhân quả có thể tiếp tục song song với mitigation.

## 12. Chọn rollback, feature disable hay forward-fix

Rollback là một lựa chọn trong recovery plan, không phải lúc nào cũng là hành động an toàn nhất.

| Tình huống | Hành động thường phù hợp | Điều cần xác minh |
|---|---|---|
| Binary mới gây lỗi, schema tương thích ngược | Rollback artifact/traffic về phiên bản trước | Artifact cũ, config và dependency còn tương thích |
| Feature flag mới gây lỗi, code nền vẫn an toàn | Tắt flag hoặc giảm exposure | Flag propagation và trạng thái dữ liệu đã ghi |
| Config mới gây lỗi | Revert config revision | Config cũ hợp lệ và được nạp lại trên mọi instance |
| Canary lỗi, stable chưa bị ảnh hưởng | Dừng canary và đưa traffic về stable | Traffic routing và session behavior |
| Migration đã thay đổi dữ liệu không thể đảo ngược | Forward-fix hoặc compensation | Data invariant, compatibility và owner phê duyệt |
| Security vulnerability nghiêm trọng | Disable path/credential và deploy bản sửa an toàn | Thu hồi credential, audit và phạm vi bị ảnh hưởng |
| Dependency bên ngoài lỗi trên mọi version | Giảm tải, circuit breaker hoặc degraded mode | Rollback không làm tăng tải hoặc phá trạng thái |

Trước release, xác định rollback compatibility giữa application, schema, event format, cache và config. Nếu phiên bản trước không đọc được dữ liệu mới hoặc event đã phát theo schema mới, rollback binary có thể làm hệ thống lỗi nặng hơn.

## 13. Chuẩn bị cơ chế rollback có thể thực thi

Một rollback plan cần cụ thể hơn câu “revert deployment”.

### 13.1. Các thành phần của rollback plan

- Phiên bản artifact/container image đã xác minh.
- Release ID và commit/config revision tương ứng.
- Cách chuyển traffic hoặc restore replica set.
- Feature flag/config revision cần khôi phục.
- Tương thích schema, migration và event contract.
- Cách xử lý request đang chạy, session và queue.
- Điều kiện dừng trong lúc rollback.
- Người có quyền kích hoạt và người thực hiện.
- Thời gian dự kiến và tiêu chí xác minh hoàn tất.
- Forward-fix/compensation nếu rollback không an toàn.

### 13.2. Kiểm tra rollback trước production

Trong môi trường phù hợp, diễn tập:

1. Deploy phiên bản mới và tạo traffic đại diện.
2. Kích hoạt điều kiện rollback có kiểm soát.
3. Chuyển traffic về phiên bản trước.
4. Xác minh readiness, success rate, latency và dependency.
5. Kiểm tra dữ liệu đã ghi trong giai đoạn canary.
6. Kiểm tra queue, event và background worker.
7. Đo thời gian rollback thực tế.
8. Xác nhận dashboard và audit ghi nhận đúng release.

Rollback test phải kiểm tra cả hành vi sau rollback, không chỉ trạng thái deployment controller báo thành công.

### 13.3. Rollback không xóa dấu vết

Ghi lại trigger, thời điểm, người quyết định, release ID, hành động, trạng thái trước/sau và kết quả xác minh. Nếu có data correction hoặc compensation, liên kết với incident/change record.

## 14. Tự động hóa pause và rollback

Automation có thể giảm thời gian phản ứng, nhưng chỉ nên tự động hóa khi tín hiệu đáng tin và hành động có thể đảo ngược an toàn.

### 14.1. Khi nào tự động pause

Pause rollout thường an toàn hơn rollback tự động vì nó ngăn exposure tăng mà không nhất thiết thay đổi traffic đã chuyển. Có thể tự động pause khi:

- Progression guardrail vượt ngưỡng.
- Minimum sample size chưa đạt.
- Telemetry bắt buộc không khả dụng.
- Health/readiness hoặc smoke test thất bại.
- Deployment controller không xác nhận trạng thái đúng.

### 14.2. Khi nào tự động rollback

Chỉ tự động rollback khi:

- Trigger có định nghĩa rõ và độ tin cậy cao.
- Release có thể rollback mà không gây mất dữ liệu hoặc vi phạm schema compatibility.
- Phiên bản trước đã được kiểm tra và còn khả dụng.
- Hành động rollback không làm tăng tải dependency hoặc gây reconnect storm.
- Có cơ chế xác minh sau rollback và escalation nếu thất bại.
- Có audit và thông báo cho người chịu trách nhiệm.

Hard stop về security hoặc correctness có thể yêu cầu hành động khẩn cấp, nhưng cần policy rõ về disable feature, revoke credential hoặc rollback. Không tự động rollback dựa trên một metric noisy mà không có minimum sample, hysteresis hoặc xác nhận phù hợp.

### 14.3. Tránh automation flapping

Nếu threshold dao động quanh ranh giới, controller có thể pause/resume hoặc rollback lặp lại. Dùng hysteresis, cooldown, minimum hold time và trạng thái terminal cho một release attempt. Sau khi rollback, không tự động deploy lại cùng artifact nếu chưa có quyết định mới.

## 15. Xây dựng decision matrix

Decision matrix giúp người trực áp dụng thống nhất trong áp lực thời gian.

| Tình huống | Quyết định | Bằng chứng tiếp theo |
|---|---|---|
| Tất cả guardrail đạt, đủ mẫu | Continue | Quan sát bước traffic tiếp theo |
| Chưa đủ mẫu hoặc telemetry chậm | Hold | Chờ dữ liệu hoặc khôi phục telemetry |
| Soft threshold vượt một cửa sổ | Pause | So sánh stable cohort, baseline và dependency |
| Soft threshold vượt nhiều cửa sổ, canary regression rõ | Rollback hoặc mitigation theo plan | Xác minh service phục hồi |
| Hard business/security invariant vi phạm | Stop ngay, incident + rollback/disable theo plan | Đánh giá phạm vi và dữ liệu bị ảnh hưởng |
| Dependency lỗi trên cả stable và canary | Hold/mitigate dependency | Không rollback nếu release không phải nguyên nhân |
| Rollback không tương thích schema/data | Forward-fix/disable feature/compensation | Xác minh trạng thái dữ liệu và contract |
| Rollback thất bại | Escalate incident | Chuyển traffic/mitigation theo recovery plan |

Decision matrix cần có người chịu trách nhiệm cuối cùng. Trong incident, Incident Commander điều phối; Service Owner và domain owner xác nhận rủi ro nghiệp vụ; on-call thực thi theo quyền được cấp.

## 16. Ví dụ thiết kế guardrail cho một API giao dịch

Giả sử một release thay đổi luồng tạo đơn và gọi payment provider. SLO của API là success rate 99,9% theo cửa sổ đã định và p99 latency dưới 800 ms. Baseline 30 phút tương đương cho stable cohort có 5xx là 0,2%, p99 là 420 ms. Các giá trị này chỉ dùng cho ví dụ.

### 16.1. Guardrail minh họa

| Tín hiệu | Pause rollout | Rollback trigger |
|---|---|---|
| 5xx canary | Trên 1% trong 5 phút với đủ mẫu | Trên 2% trong 5 phút và cao hơn stable rõ rệt |
| p99 latency | Trên 700 ms trong 10 phút | Trên 800 ms trong 10 phút hoặc tăng mạnh kèm timeout |
| Payment correctness | Bất kỳ duplicate/amount mismatch đã xác nhận | Hard stop; disable payment path và rollback/mitigate theo data plan |
| Provider errors | 429/5xx tăng so với baseline | Pause nếu provider quota/capacity không đủ; xác định release có làm tăng call rate không |
| DB pool | Pending acquire kéo dài | Rollback nếu release gây pool exhaustion và ảnh hưởng SLI |
| Telemetry | Không có metric canary trong cửa sổ đánh giá | Pause cho đến khi có tín hiệu đáng tin |

### 16.2. Quy trình đánh giá

1. Deploy vào canary cô lập và chạy smoke test không tạo thanh toán thật.
2. Mở 1% traffic có kiểm soát, yêu cầu tối thiểu số request đủ tin cậy.
3. Đánh giá 5xx, p99, payment correctness, provider quota và DB pool.
4. Nếu soft threshold vượt, giữ ở 1% và kiểm tra stable cohort/dependency.
5. Nếu canary regression được xác nhận, rollback hoặc tắt feature theo compatibility plan.
6. Sau hành động, xác minh request mới thành công, giao dịch không bị duplicate và queue không tăng.
7. Chỉ mở 5%, 20%, 50% và 100% khi mỗi progression gate đạt.

Một payment mismatch đã xác nhận là hard stop dù 5xx vẫn thấp. Điều này minh họa vì sao guardrail phải bao gồm correctness, không chỉ availability và latency.

## 17. Runbook khi release vượt ngưỡng

Runbook cần cho người trực biết hành động đầu tiên, cách xác nhận và cách phục hồi.

Trình tự tham khảo:

1. Ghi release ID, artifact, config revision, canary cohort và thời điểm phát hiện.
2. Xác nhận metric/query, cửa sổ, sample size và telemetry freshness.
3. Nếu progression gate không đạt, pause rollout ngay.
4. Đánh giá tác động người dùng, nghiệp vụ, dữ liệu và phạm vi region/tenant.
5. So sánh canary với stable cohort và dependency để xác định khả năng liên quan đến release.
6. Nếu hard stop hoặc regression đã xác nhận, thực hiện rollback/disable/mitigation theo plan và quyền được cấp.
7. Theo dõi deployment controller, traffic routing, feature flag và trạng thái replica.
8. Xác minh SLI, dependency, queue, connection pool và correctness sau hành động.
9. Nếu rollback không an toàn hoặc thất bại, kích hoạt forward-fix/incident escalation.
10. Ghi quyết định, người phê duyệt, timestamp, evidence và action item.
11. Giữ release ở trạng thái blocked cho đến khi có review và quyết định mới.

### 17.1. Những điều không nên làm

- Không tiếp tục rollout chỉ vì một dashboard tổng thể vẫn xanh.
- Không thay ngưỡng trong lúc sự cố để biến trạng thái đỏ thành xanh.
- Không rollback mù khi dependency bên ngoài đang lỗi trên mọi phiên bản.
- Không rollback binary nếu schema/event/data không tương thích mà chưa có plan.
- Không tắt alert hoặc synthetic check mà không có thời hạn và owner.
- Không deploy lại cùng artifact ngay sau rollback khi chưa có điều tra và phê duyệt.
- Không đóng incident trước khi xác minh dữ liệu và hành vi người dùng.

## 18. Ghi nhận release decision và bằng chứng

Mỗi quyết định continue, hold, abort hoặc rollback cần có record.

Thông tin nên lưu:

- Release ID, artifact digest, commit và config revision.
- Environment, region, cohort và tỷ lệ traffic.
- Guardrail name, query/version, threshold và evaluation window.
- Observed value, sample size và telemetry timestamp.
- Baseline/control cohort và kết quả so sánh.
- Quyết định, lý do, actor, approver và timestamp.
- Hành động thực hiện và kết quả.
- SLI trước/sau, dữ liệu hoặc workflow bị ảnh hưởng.
- Incident/change reference và action item còn mở.

Không chỉ lưu ảnh dashboard. Lưu query hoặc link dashboard có version, thời gian và filter để reviewer có thể tái tạo kết quả. Nếu log chứa dữ liệu nhạy cảm, dùng secure reference và masking.

### 18.1. Mẫu YAML release guardrails

~~~yaml
release_guardrails:
  release_id: "[release identifier]"
  service: "[service name]"
  owner: "[service owner]"
  baseline:
    window: "[comparable baseline window]"
    cohort: stable
    evidence: "[dashboard/query reference]"
  progression:
    stages: [1, 5, 20, 50, 100]
    minimum_sample_count: "[approved count per stage]"
    minimum_observation_window: "[approved duration]"
  signals:
    - name: api_error_rate
      type: soft
      pause_threshold: "[approved threshold]"
      rollback_threshold: "[approved threshold]"
      evaluation_window: "[duration]"
      comparison: canary_vs_stable
      owner: "[on-call team]"
    - name: payment_correctness
      type: hard
      trigger: confirmed_invariant_violation
      action: stop_and_mitigate
      owner: "[payment domain owner]"
  actions:
    insufficient_data: pause
    soft_breach: pause_and_investigate
    confirmed_regression: rollback_or_approved_mitigation
  rollback:
    target_release: "[last known good release]"
    schema_compatible: true
    feature_flag_plan: "[flag reference]"
    verification: "[post-rollback checks]"
  decision:
    approver: "[authorized role/person]"
    runbook: "[runbook reference]"
~~~

Mẫu này mô tả cấu trúc; threshold, sample count, window và stage phải được xác định từ SLO/baseline thực tế. Không dùng `schema_compatible: true` nếu chưa có kiểm thử tương thích.

## 19. Liên kết release guardrail với observability

Để guardrail có thể vận hành, telemetry cần sẵn sàng trước khi deploy:

- Metric có tên, đơn vị, label và semantics rõ.
- Dashboard tách canary và stable cohort.
- Query có thể tái sử dụng trong alert và release controller.
- Alert có owner, severity, notification path và runbook.
- Trace/log có release ID hoặc version tag an toàn để phân tích.
- Synthetic check kiểm tra các hành vi critical.
- Telemetry pipeline có cảnh báo khi scrape/export bị mất.
- Có cách quan sát phiên bản, config và feature flag trên từng instance.

Tránh gắn user ID, request ID hoặc giá trị tự do làm metric label vì cardinality cao. Dùng trace/log để điều tra chi tiết và metric tổng hợp để đánh giá guardrail.

### 19.1. Tách signal và diagnostic metric

Signal quyết định release có tiếp tục hay không cần ổn định và có định nghĩa rõ. Diagnostic metric giúp giải thích nguyên nhân. Ví dụ, API success rate là signal; CPU, GC, pool wait và query latency là diagnostic. Một số diagnostic có thể trở thành hard guardrail nếu chúng trực tiếp đại diện giới hạn an toàn như disk sắp đầy hoặc database connection saturation.

## 20. Quản lý thay đổi ngưỡng

Ngưỡng có thể cần thay đổi khi traffic, kiến trúc, SLO hoặc cách đo thay đổi. Nhưng sửa threshold trong lúc release đang gặp sự cố có thể che giấu regression.

Mọi thay đổi threshold nên có:

- Lý do và dữ liệu chứng minh threshold cũ không còn phù hợp.
- Baseline/SLO mới và ảnh hưởng đến error budget.
- Owner và reviewer độc lập khi rủi ro cao.
- Kiểm thử alert/query với dữ liệu lịch sử hoặc môi trường test.
- Version, effective time và audit record.
- Kế hoạch quay lại ngưỡng trước nếu phát hiện sai.

Trong một release đang chạy, nếu threshold không hợp lý, pause rollout và tạo quyết định thay đổi có lưu vết. Không sửa trực tiếp query để bỏ qua cảnh báo rồi tiếp tục deploy.

## 21. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ dùng CPU/memory làm guardrail | Bỏ sót lỗi nghiệp vụ và correctness | Dùng SLI người dùng và invariant domain |
| Chỉ nhìn metric tổng | Lỗi canary/cohort nhỏ bị che khuất | Phân đoạn canary/stable, region và operation |
| Không có baseline | Không biết mức tăng có phải regression | Thu thập baseline tương đương và version hóa |
| Dùng percentile với quá ít mẫu | False positive hoặc false negative | Minimum sample và trạng thái insufficient data |
| Không tính telemetry delay | Quyết định từ dữ liệu chưa đầy đủ | Ghi signal freshness và pause khi mất telemetry |
| Dùng một threshold cho mọi stage | Không phản ánh mức exposure/rủi ro | Tách pre-deploy, progression và rollback gate |
| Rollback vì mọi alert đỏ | Tạo thay đổi phụ khi lỗi do dependency | Xác định phạm vi và quan hệ với release |
| Chỉ pause nhưng không có owner | Rollout bị treo hoặc tiếp tục tùy tiện | Gắn owner, SLA quyết định và escalation |
| Rollback không kiểm tra schema/data | Phiên bản cũ không tương thích | Expand-and-contract và rollback rehearsal |
| Automation flapping | Pause/rollback liên tục | Hysteresis, cooldown và state machine |
| Thay threshold trong lúc sự cố | Che giấu regression, mất audit | Change control và approval |
| Không xác minh sau rollback | Controller báo xong nhưng người dùng vẫn lỗi | Post-action SLI, correctness và dependency checks |

## 22. Checklist ORR cho dấu hiệu dừng và ngưỡng rollback

Reviewer cần xác nhận:

1. SLI/SLO liên quan đến release và hành vi critical đã được xác định.
2. Baseline có tính đại diện, nguồn và cửa sổ đo rõ.
3. Có signal người dùng, correctness, dependency, capacity và security phù hợp.
4. Hard stop và soft stop được phân biệt.
5. Ngưỡng tuyệt đối/tương đối, evaluation window và minimum sample được định nghĩa.
6. Burn rate hoặc error budget được xem xét khi phù hợp.
7. Canary/stable cohort có thể so sánh và dashboard hỗ trợ phân đoạn.
8. Mỗi progression stage có gate và thời gian quan sát.
9. Insufficient data hoặc telemetry failure dẫn đến hành động an toàn.
10. Rollback threshold chỉ rõ điều kiện, phạm vi và hành động.
11. Rollback artifact/config/feature flag/schema đã được kiểm tra tương thích.
12. Có lựa chọn forward-fix/mitigation khi rollback không an toàn.
13. Automation có guard chống flapping và lưu audit.
14. Runbook có owner, quyền quyết định, escalation và post-action verification.
15. Có bằng chứng diễn tập pause/rollback và kết quả phục hồi SLI.

Các thiếu sót có thể chặn phát hành gồm: không có SLI/correctness signal cho luồng quan trọng; không có baseline hoặc telemetry đáng tin; không xác định được ai có quyền dừng; rollback chưa được thử hoặc không tương thích với schema/data; và không có cách xác minh sau hành động. Ngoại lệ phải có người chấp nhận rủi ro đúng thẩm quyền, biện pháp giảm thiểu và thời hạn.

Khi dấu hiệu dừng và ngưỡng rollback được thiết kế dựa trên SLO, baseline và rủi ro nghiệp vụ, nhóm có thể quyết định nhất quán khi release có dấu hiệu suy giảm. Guardrail giúp giới hạn exposure, bảo vệ người dùng, giảm thời gian phản ứng và cung cấp bằng chứng rõ ràng cho ORR trước khi dịch vụ đi vào production.
