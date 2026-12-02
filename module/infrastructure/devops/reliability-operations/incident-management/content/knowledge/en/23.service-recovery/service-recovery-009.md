# Theo dõi trong khoảng thời gian phù hợp với đặc điểm sự cố

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt thời điểm thay đổi đã được yêu cầu, thời điểm thay đổi có hiệu lực, thời điểm bắt đầu quan sát và thời điểm Incident Commander xác nhận phục hồi.
- Chọn **observation window** dựa trên cơ chế lỗi, tần suất tái diễn, lưu lượng, cỡ mẫu, độ trễ đo lường, deadline nghiệp vụ, lịch batch và chu kỳ dependency.
- Thiết kế các cửa sổ theo dõi nhiều tầng: tín hiệu tức thời, SLI/SLO, kết quả nghiệp vụ trễ và các tác vụ định kỳ.
- Xác định baseline, cohort, denominator, maturity lag và độ tin cậy của telemetry; nhận diện trường hợp “không có dữ liệu” khác với “không có lỗi”.
- Đặt điều kiện ADVANCE, HOLD, EXTEND, STOP, ROLLBACK và xác nhận phục hồi; tránh kết thúc quá sớm hoặc giữ incident mở chỉ vì một bộ đếm không liên quan.
- Điều phối người trực, chuyên gia, observer và truyền thông trong giai đoạn enhanced monitoring.
- Viết kế hoạch quan sát, runbook, postmortem không đổ lỗi và game day cho **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Vì sao thời gian theo dõi sau giảm thiểu phải phù hợp với sự cố?

Sau khi rollback một phiên bản API, error rate có thể trở lại bình thường trong vài phút. Nhưng nếu lỗi chỉ xuất hiện khi một batch chạy mỗi 30 phút, hoặc khi một tenant lớn gửi tải theo giờ, 5 phút xanh chưa đủ để kết luận sự cố đã được xử lý.

Một lỗi khác có thể chỉ xuất hiện khi:
- Cache hết warm state sau một khoảng thời gian.
- Connection pool đạt ngưỡng sau một đợt traffic tăng.
- Retry queue tới thời điểm retry tiếp theo.
- Một webhook trễ vượt business deadline.
- Job reconciliation chạy theo lịch.
- Failover chuyển tải sang region khác.
- Một tác vụ ghi dữ liệu hoàn tất nhưng kết quả đối soát đến muộn.

**Observation window** là khoảng thời gian có chủ đích mà đội tiếp tục quan sát các tín hiệu đã chọn sau khi một biện pháp giảm thiểu hoặc sửa lỗi có hiệu lực. Cửa sổ phải đủ dài để cơ chế lỗi có cơ hội bộc lộ lại và để các outcome cần thiết trở nên trưởng thành (mature), nhưng vẫn gắn với rủi ro và quyết định cụ thể.

Nếu chọn quá ngắn, đội có thể tuyên bố phục hồi trước khi chu kỳ lỗi kế tiếp xảy ra. Nếu chọn quá dài mà không có tiêu chí, đội sẽ kéo dài trực incident, gây mệt mỏi và làm mờ ranh giới giữa xác nhận phục hồi với theo dõi vận hành thường lệ.

Trong module **DEVOPS_INCIDENT_MANAGEMENT**, theo dõi sau mitigation phục vụ ba câu hỏi:

1. **Tác động có còn xảy ra không?** Người dùng và các journey bị ảnh hưởng có tiếp tục gặp lỗi?
2. **Nguyên nhân có thể tái xuất hiện trong điều kiện liên quan không?** Tải, batch, retry, failover, dependency hoặc dữ liệu có tái tạo được cơ chế lỗi?
3. **Có đủ bằng chứng để xác nhận và bàn giao không?** Telemetry, business outcomes và các nhóm công việc trễ đã được kiểm tra trong cửa sổ phù hợp chưa?

> **Nguyên tắc:** Không chọn “30 phút” hoặc “1 giờ” theo thói quen. Chọn khoảng thời gian từ cách sự cố phát sinh, cách nó được quan sát, thời gian để outcome trưởng thành và chu kỳ nghiệp vụ mà đội cần kiểm chứng.

### 1.1. Phân biệt các mốc thời gian

| Mốc | Ý nghĩa | Vì sao cần ghi |
| --- | --- | --- |
| T0 | Sự cố bắt đầu theo bằng chứng hiện có | Mốc tính thời lượng và tác động |
| T_detect | Đội phát hiện/nhận cảnh báo | Đo detection latency |
| T_mitigate | Bắt đầu hoặc hoàn tất biện pháp giảm thiểu theo định nghĩa nội bộ | Phân biệt hành động với hiệu quả |
| T_apply | Thời điểm thay đổi được yêu cầu/triển khai | Ghi nhận thao tác |
| T_effective | Thời điểm thay đổi thực sự có hiệu lực trên traffic/workload liên quan | Điểm bắt đầu đánh giá hiệu quả |
| T_observe_start | Bắt đầu cửa sổ quan sát đã định nghĩa | Tránh tính thời gian khi thay đổi chưa có hiệu lực |
| T_observe_end | Kết thúc cửa sổ dự kiến hoặc cửa sổ được gia hạn | Ghi nhận đủ chu kỳ và mẫu |
| T_recovered | IC xác nhận tiêu chí phục hồi trong scope đã nêu | Mốc phục hồi có bằng chứng |
| T_handoff | Bàn giao phần residual sang owner vận hành | Tránh mất trách nhiệm sau incident |

T_apply và T_effective có thể khác nhau đáng kể. Ví dụ lệnh đổi routing chạy lúc 10:00 nhưng cache/routing propagation mất 4 phút; traffic thực sự chuyển lúc 10:04. Không tính bốn phút propagation là bốn phút hệ thống đã được kiểm chứng dưới cấu hình mới.

T_observe_start thường bằng hoặc sau T_effective, tùy thời gian để toàn bộ instance, region, queue hoặc cohort nhận thay đổi. Nếu rollout từng vùng, ghi T_effective riêng theo vùng và chỉ kết luận cho phạm vi đã thực sự nhận cấu hình.

### 1.2. Observation window không phải một bộ đếm thời gian đơn giản

Một cửa sổ hữu ích có:
- **Scope:** service, journey, region, tenant tier, version, queue hoặc job class.
- **Hypothesis:** cơ chế lỗi nào có thể tái diễn?
- **Signals:** leading indicators, user outcomes, business outcomes và safety signals.
- **Maturity lag:** cần chờ bao lâu sau khi request/job xảy ra để biết kết quả cuối?
- **Coverage:** workload/chu kỳ nào cần xuất hiện trong khoảng này?
- **Sample requirement:** cần bao nhiêu requests, jobs hoặc events để kết luận?
- **Decision rules:** điều kiện nào cho phép tiếp tục, kéo dài, dừng hoặc xác nhận?
- **Owner:** ai quan sát, ai ra quyết định và ai nhận bàn giao?

Nếu thiếu một trong các yếu tố này, “đã theo dõi 30 phút” không nói được đội đã kiểm chứng điều gì.

## 2. Bắt đầu từ cơ chế sự cố, không bắt đầu từ con số phút

### 2.1. Phân loại cách lỗi xuất hiện

| Dạng sự cố | Cách biểu hiện | Điều cần bao phủ trong cửa sổ |
| --- | --- | --- |
| Liên tục | Error/latency cao trong mọi request | Một số cửa sổ ngắn liên tiếp và đủ mẫu |
| Gián đoạn/intermittent | Lỗi theo burst, không xuất hiện liên tục | Khoảng tái diễn lịch sử, burst pattern và nhiều cohort |
| Theo tải | Chỉ lỗi ở peak/concurrency cao | Peak hoặc tải đại diện đã được kiểm soát |
| Theo lịch | Batch, cron, settlement, backup, rotation | Ít nhất chu kỳ liên quan; thường cần hơn một chu kỳ |
| Theo tuổi tài nguyên | Cache, token, connection, certificate hoặc lease hết hạn | Thời gian tới lần expiry/refresh tiếp theo |
| Theo dependency | Provider throttle, DNS, region failover | Chu kỳ gọi, quota reset, retry và recovery của dependency |
| Theo dữ liệu | Sai lệch chỉ lộ ra sau aggregation/reconciliation | Thời gian để dữ liệu tới, được xử lý và đối soát |
| Theo cohort | Chỉ một tenant, region, version hoặc loại giao dịch bị ảnh hưởng | Cửa sổ và mẫu riêng của cohort đó |
| Theo thao tác con người | Lỗi khi rotation, deploy, handoff hoặc đổi ca | Lần thực hiện quy trình liên quan và kiểm tra handoff |

Không phải sự cố nào cũng cần chờ một ngày. Một lỗi cấu hình khiến mọi request trả 500 có thể được xác nhận bằng một khoảng ngắn sau khi thay đổi có hiệu lực và đủ lượng traffic đại diện. Một lỗi chỉ xảy ra mỗi tuần cần phương án khác: mô phỏng/kiểm thử điều kiện, kiểm tra leading signals và theo dõi residual qua nhiều ngày với owner rõ ràng.

### 2.2. Viết giả thuyết có thể kiểm chứng

Ví dụ yếu: “Theo dõi xem hệ thống có ổn không.”

Ví dụ tốt:
- “Sau khi giảm concurrency của worker, DB pool wait p95 phải dưới ngưỡng trong giờ peak; queue age không tăng và checkout SLI vẫn đạt.”
- “Sau khi sửa consumer, hai lần chạy reconciliation kế tiếp phải không tạo duplicate payment, không tăng UNKNOWN và hoàn tất trong SLA.”
- “Sau khi đổi DNS/routing, mọi region phải phân giải endpoint mới; không còn request tới target cũ sau thời gian propagation.”
- “Sau khi khôi phục cache, tỷ lệ miss và origin load phải ổn định qua ít nhất một chu kỳ TTL/refresh.”
- “Sau khi sửa certificate rotation, lần refresh kế tiếp phải thành công và không có handshake failures.”

Một giả thuyết tốt nói rõ:
1. Điều gì đã thay đổi?
2. Tín hiệu nào chứng minh hiệu quả?
3. Trong workload/cohort nào?
4. Khi nào outcome có thể được đánh giá?
5. Điều gì sẽ làm đội dừng hoặc gia hạn?

### 2.3. Phân biệt triệu chứng, cơ chế và tác động

- **Triệu chứng:** p99 tăng, 5xx tăng, queue age tăng.
- **Cơ chế:** connection pool cạn, retry đồng loạt, cache stampede, batch lock contention.
- **Tác động:** thanh toán trễ, đơn không được cập nhật, người dùng không đăng nhập được.

Một cửa sổ chỉ quan sát triệu chứng có thể bỏ sót tác động trễ. Ví dụ API trả 200 nhưng payment status không cập nhật tới khi reconciliation chạy. Kế hoạch phải theo dõi cả cơ chế lẫn kết quả nghiệp vụ.

## 3. Thiết kế các tầng tín hiệu và thời gian trưởng thành

### 3.1. Tín hiệu nhanh (fast signals)

Tín hiệu nhanh thường xuất hiện trong vài giây hoặc vài phút:
- 5xx/timeout, connection reset, queue reject.
- p50/p95/p99 latency.
- CPU, memory, thread/worker saturation.
- DB connection pool wait, lock wait, active connections.
- Queue depth, in-flight, consumer lag.
- Provider 429/5xx, circuit breaker state.
- Health check, heartbeat, routing/version distribution.

Các tín hiệu này giúp phát hiện tái diễn sớm và dừng một thay đổi nguy hiểm. Nhưng chúng không đủ để xác nhận business recovery nếu kết quả cuối có độ trễ.

### 3.2. Tín hiệu vận hành (service signals)

Tín hiệu vận hành cho biết hệ thống có hoạt động ổn định theo thời gian:
- Arrival và completion rate.
- Queue oldest age, retry backlog, DLQ.
- Throughput theo job class/tenant/region.
- Connection churn, cache hit/miss, autoscaling lag.
- Error budget burn rate theo cửa sổ phù hợp.
- Dependency quota và thời gian phục hồi.

Cần xác định metric đo theo event time hay ingest time. Nếu telemetry đến muộn, cửa sổ vừa kết thúc có thể chưa đủ dữ liệu để quyết định.

### 3.3. Tín hiệu nghiệp vụ (business outcomes)

Ví dụ:
- Payment capture/authorization được xác nhận.
- Order state chuyển đúng transition.
- Inventory reservation/release khớp.
- Login/session được tạo và dùng thành công.
- Webhook được đối tác chấp nhận.
- Export/report đủ record và checksum.
- Customer request hoàn tất trước deadline.

Business outcome thường có maturity lag. Một request lúc 10:00 có deadline 5 phút và ingest lag 2 phút thì chỉ có thể phân loại đáng tin cậy khoảng 10:07, tùy semantics và pipeline thực tế. Không coi request chưa có kết quả là thành công chỉ vì chưa có failure event.

### 3.4. Safety và correctness signals

Một số tín hiệu cần phản ứng ngay, không đợi cửa sổ:
- Duplicate payment/side effect.
- Wrong-tenant data access.
- Mất hoặc sai dữ liệu đã commit.
- Authorization bypass.
- Corruption hoặc ordering violation.
- Fencing token cũ vẫn ghi được.
- Data reconciliation mismatch nghiêm trọng.

Đây là hard stop signals. Một cửa sổ dài không được dùng làm lý do trì hoãn phản ứng với sự cố an toàn dữ liệu hoặc bảo mật.

### 3.5. Bảng maturity của tín hiệu

| Tín hiệu | Khi có thể quan sát | Khi đủ trưởng thành | Quyết định phù hợp |
| --- | --- | --- | --- |
| CPU/pool wait | Gần thời gian thực | Theo scrape/aggregation lag | Early warning/stop |
| HTTP 5xx | Khi request kết thúc | Sau ingest/aggregation | Fast service gate |
| p99 latency | Khi đủ request trong cửa sổ | Khi mẫu đủ và không quá sparse | Performance gate |
| Payment final status | Sau provider response/callback | Sau reconciliation lag | Business gate |
| Webhook accepted | Sau partner response | Sau retry/deadline window | Integration gate |
| Batch reconciliation | Khi batch chạy | Sau batch và downstream processing | Periodic gate |
| Data mismatch | Khi đối soát | Sau đủ dữ liệu và watermark | Correctness gate |
| Certificate refresh | Khi tới thời điểm rotation | Sau handshake từ các client/region | Lifecycle gate |

Một tín hiệu có thể “xanh” nhưng chưa trưởng thành. Dashboard nên phân biệt `PENDING`, `MATURE`, `MISSING` và `INVALID`, thay vì chỉ xanh/đỏ.

## 4. Chọn observation window bằng các ràng buộc đo được

### 4.1. Cửa sổ phải bao phủ các yếu tố cần kiểm chứng

Xác định các khoảng tối thiểu:
- W_signal: thời gian để thấy tín hiệu lỗi có cơ hội tái diễn.
- W_sample: thời gian để thu đủ số mẫu cần thiết.
- W_latency: deadline + xử lý + ingest/reconciliation lag.
- W_periodic: chu kỳ batch, cron, refresh, rotation hoặc quota reset.
- W_dependency: chu kỳ retry/failover/recovery của dependency.
- W_business: chu kỳ nghiệp vụ hoặc cohort quan trọng.

Một cách lập kế hoạch khái niệm:

```text
W_required = max(
  W_signal,
  W_sample,
  W_latency,
  W_periodic,
  W_dependency,
  W_business
)
T_observe_end = T_observe_start + W_required
```

Đây là cách tổng hợp các ràng buộc, không phải công thức thay thế đánh giá rủi ro. Nếu có nhiều chu kỳ độc lập hoặc lỗi hiếm, cần quan sát lâu hơn hoặc dùng kiểm thử có kiểm soát để tăng bằng chứng.

### 4.2. Dựa trên khoảng tái diễn lịch sử

Nếu lỗi từng tái diễn mỗi 20–25 phút khi retry queue tăng, một cửa sổ 5 phút không bao phủ được điều kiện đó. Đội có thể:
- Quan sát ít nhất hai khoảng tái diễn dự kiến nếu tải tự nhiên xuất hiện.
- Kiểm tra retry/queue leading signals trong suốt thời gian chờ.
- Dùng controlled replay/load test trong môi trường phù hợp nếu không thể chờ workload tự nhiên.
- Ghi rõ nếu điều kiện kích hoạt chưa xuất hiện; không kết luận đã kiểm chứng.

Với lỗi theo lịch, hãy dùng chu kỳ thật: batch 30 phút, token refresh 60 phút, certificate rotation hàng ngày, settlement cuối ngày. Nếu sự cố liên quan tới một lần chạy hàng ngày, quan sát 10 phút sau deploy không xác nhận được đường chạy đó.

### 4.3. Dựa trên xác suất thấy lỗi hiếm

Nếu một lỗi độc lập có tốc độ xuất hiện trung bình là lambda sự kiện/phút, mô hình Poisson đơn giản cho xác suất không thấy sự kiện nào trong W phút:

```text
P(no event in W) = exp(-lambda * W)
P(at least one event) = 1 - exp(-lambda * W)
W for 95% chance of >= 1 event = -ln(0.05) / lambda
                                  approx 3 / lambda
```

Ví dụ, nếu lịch sử cho thấy trung bình 1 sự kiện mỗi 20 phút (lambda = 0,05/phút), cần khoảng 60 phút để có xác suất xấp xỉ 95% thấy ít nhất một sự kiện theo mô hình này.

Giới hạn:
- Sự kiện thực tế có thể theo burst/cluster, không độc lập.
- Tốc độ có thể thay đổi theo tải hoặc thời gian trong ngày.
- Không thấy sự kiện không chứng minh xác suất bằng 0.
- Mô hình không áp dụng máy móc cho dữ liệu phụ thuộc hoặc event bị sampling.

Dùng mô hình như một cách diễn giải lịch sử, không phải cam kết chắc chắn.

### 4.4. Dựa trên cỡ mẫu cho tỷ lệ thành công

Một tỷ lệ SLI như on-time success cần denominator đủ lớn. Với 100 requests, một vài lỗi làm tỷ lệ thay đổi mạnh; với 10 requests, p99 gần như không có ý nghĩa.

Ước lượng cỡ mẫu đơn giản cho tỷ lệ p với sai số biên E ở mức tin cậy xấp xỉ 95%:

```text
n approx z^2 * p * (1 - p) / E^2
z = 1.96 for an approximate 95% confidence level
```

Ví dụ đào tạo: nếu p dự kiến 0,99 và muốn sai số khoảng 0,005 (0,5 điểm phần trăm), phép xấp xỉ cho khoảng 1.522 quan sát độc lập. Đây chỉ là ước lượng ban đầu; dùng Wilson/exact interval khi báo cáo chính thức, và tăng cỡ mẫu khi requests có tương quan, traffic không đồng nhất hoặc có nhiều cohort.

Đối với p99 latency:
- Cần đủ observations để phần đuôi có số điểm quan sát hữu ích.
- 100 samples chỉ có khoảng một điểm ở 1% tail; percentile có thể dao động mạnh.
- Tách cohort theo route/region/tenant khi có nguyên nhân khác nhau.
- Kết hợp histogram/bucket với raw exemplars/traces nếu có thể.
- Không tuyên bố p99 ổn định khi traffic thấp hoặc scrape window quá ngắn.

### 4.5. Dựa trên deadline và ingest lag

Giả sử:
- Business deadline: 5 phút từ lúc request bắt đầu.
- Event processing lag tối đa theo giả định: 2 phút.
- Aggregation/report lag: 1 phút.

Một cohort kết thúc tại 10:00 chỉ có thể được xem là trưởng thành sau khoảng 10:08. Nếu đội quyết định lúc 10:02, nhiều requests vẫn PENDING. Phải:
- Gắn event time và outcome maturity.
- Chờ cohort đủ hạn trước khi tính SLI cuối.
- Theo dõi leading signals trong lúc chờ.
- Không đưa PENDING vào denominator như success hoặc failure nếu semantics chưa cho phép.

### 4.6. Dựa trên lịch batch và business cycle

Cửa sổ phải bao phủ các hoạt động có liên quan:
- Một hoặc nhiều lần batch chạy.
- Một chu kỳ reconciliation/settlement.
- Một đợt traffic peak hoặc tenant cohort.
- Một lần autoscaling/scale-down.
- Một lần token/certificate/cache refresh.
- Một lần provider quota reset hoặc retry schedule.
- Một lần handoff/rotation nếu incident liên quan quy trình trực.

Nếu chu kỳ 24 giờ nhưng không thể giữ incident command liên tục 24 giờ, có thể tách:
1. Xác nhận fast signals và service recovery.
2. Handoff enhanced monitoring cho owner trực vận hành.
3. Theo dõi batch/chu kỳ dài với alert, owner và điều kiện tái mở rõ ràng.

Không giữ một IC trực liên tục chỉ để chờ batch nếu rủi ro đã được chuyển giao có kiểm soát.

## 5. Phân tầng cửa sổ quan sát

### 5.1. Fast guard window

Mục đích: phát hiện ngay việc mitigation làm hệ thống xấu hơn hoặc nguyên nhân vẫn còn.

Ví dụ:
- 1–5 phút cho pool wait, 5xx, saturation.
- 5–15 phút cho latency và throughput khi đủ traffic.
- Quan sát liên tục hard safety signals.

Không dùng các con số ví dụ như mặc định. Fast window phụ thuộc scrape interval, traffic rate, propagation và thời gian để một failure xuất hiện.

### 5.2. Service behavior window

Mục đích: xác nhận SLI, capacity và dependency ổn định qua một số cửa sổ liên tiếp.

Ví dụ:
- 15–30 phút khi lỗi có thể tái diễn theo burst.
- Bao gồm traffic tăng/giảm và autoscaling.
- Đo arrival/completion, retry, queue age, error budget burn.

Nếu service chỉ nhận traffic theo giờ, 30 phút vắng traffic không chứng minh behavior ổn định.

### 5.3. Business outcome window

Mục đích: chờ kết quả cuối của requests/jobs, callback và reconciliation.

Ví dụ:
- Business deadline 5 phút + ingest lag 2 phút.
- Webhook retry window 15 phút.
- Batch settlement 30 phút.
- Job export cần checksum sau khi hoàn tất.

Khi có nhiều loại outcome, có thể dùng nhiều cohort riêng thay vì một cửa sổ chung làm mọi thứ bị chờ theo loại chậm nhất.

### 5.4. Periodic/soak window

Mục đích: bao phủ điều kiện chỉ xuất hiện theo lịch hoặc sau khi tài nguyên tích lũy.

Ví dụ:
- Hai chu kỳ batch nếu incident gắn với batch.
- Một lần cache TTL/refresh.
- Một lần token/certificate rotation.
- Một chu kỳ autoscaling và scale-down.
- Một peak period đại diện.

Một lần chạy thành công có thể là may mắn; số chu kỳ cần quan sát phụ thuộc tính quyết định, mức rủi ro và bằng chứng lịch sử.

### 5.5. Enhanced monitoring sau T_recovered

Khi IC xác nhận phục hồi, một số rủi ro residual vẫn có thể tồn tại. Handoff cần:
- Dashboard/alerts và link runbook.
- Owner trực tiếp và backup.
- Ngưỡng tái mở incident/escalation.
- Residual jobs/data reconciliation còn chờ.
- Thời gian/chu kỳ phải theo dõi tiếp.
- Cách ghi nhận và cập nhật customer/stakeholder nếu cần.

Enhanced monitoring không phải tiếp tục incident command vô thời hạn. Nó là trạng thái vận hành có owner và tiêu chí rõ.

## 6. Baseline, cohort và điều kiện so sánh

### 6.1. Baseline phải tương đương

So sánh với:
- Cùng thứ trong tuần/giờ trong ngày nếu tải theo mùa.
- Cùng route, region, tenant tier và job class.
- Cùng loại traffic (interactive, batch, internal).
- Cùng định nghĩa SLI và deadline.
- Cùng sampling/aggregation pipeline.

Không so một giờ peak với một giờ ban đêm rồi kết luận p99 tốt hơn. Nếu baseline đã bị ảnh hưởng bởi incident kéo dài, cần chọn một giai đoạn lành mạnh khác và ghi rõ.

### 6.2. Phân cohort để tránh aggregate che lỗi

Một aggregate SLI 99,9% có thể che một region hoặc tenant bị lỗi hoàn toàn nếu cohort đó nhỏ. Tối thiểu cân nhắc:
- Region/zone.
- API route hoặc user journey.
- Service version/configuration.
- Tenant tier hoặc cohort có SLA riêng.
- Job class/priority.
- Dependency/provider.
- New vs existing sessions nếu liên quan.

Không đưa raw user ID, order ID hoặc tenant ID cardinality cao vào metric labels. Dùng structured logs/traces/audit có phân quyền cho điều tra chi tiết.

### 6.3. Traffic mix thay đổi

Sau mitigation, routing có thể chuyển phần lớn traffic sang region khác hoặc một nhóm request nặng không còn đến. SLI aggregate tốt lên nhưng chỉ vì denominator/mix đã đổi.

Ghi:
- Traffic share theo region/version/cohort.
- Request volume và operation type.
- Admission control/rejection count.
- Sampling/telemetry coverage.
- Tỷ lệ request bị bỏ hoặc defer.

Một SLI đẹp do từ chối phần lớn traffic không chứng minh phục hồi. Cần đo cả **successful service** và **demand rejected/deferred**.

### 6.4. No-data không phải zero

Nếu metric series biến mất:
- Target có thể down.
- Exporter/scraper có thể lỗi.
- Label có thể đổi.
- Ingest pipeline có thể trễ.
- Queue không có traffic.
- Dashboard có thể đang hiển thị null như zero.

Trạng thái nên phân biệt:
- **PASS:** dữ liệu đầy đủ và nằm trong ngưỡng.
- **FAIL:** dữ liệu đủ và vượt ngưỡng.
- **PENDING:** outcome chưa trưởng thành.
- **MISSING:** dữ liệu không đến.
- **INVALID:** schema, denominator hoặc scope sai.

Chỉ PASS mới đóng được gate. MISSING/INVALID thường yêu cầu HOLD hoặc nguồn bằng chứng thay thế đã được chấp thuận.

## 7. Điều kiện bắt đầu, gia hạn và kết thúc cửa sổ

### 7.1. Điều kiện bắt đầu

Trước khi bắt đầu đếm:
1. Thay đổi đã có hiệu lực ở đúng scope.
2. Routing/replicas/queues đã hội tụ hoặc có T_effective riêng.
3. Telemetry hoạt động và coverage được xác minh.
4. Baseline, SLI, hard gates và cohort đã chốt.
5. Tất cả outcome có maturity lag đã được tính.
6. Owner, observer và IC biết cửa sổ bắt đầu/kết thúc dự kiến.
7. Có stop condition và rollback path.

Nếu rollout chỉ áp dụng 80% instances, ghi rõ scope 80% và phần 20% còn lại. Không dùng cửa sổ quan sát để che việc cấu hình chưa áp dụng đồng đều.

### 7.2. ADVANCE hoặc kết thúc theo kế hoạch

Có thể kết thúc cửa sổ khi:
- Tất cả hard safety gates PASS.
- Service SLI đạt trong số cửa sổ liên tiếp đã định.
- Mẫu đủ và denominator đúng.
- Cohort business outcomes đã trưởng thành.
- Periodic tasks/chu kỳ bắt buộc đã chạy thành công.
- Không có xu hướng xấu ở retry, queue age, dependency hoặc residual.
- Telemetry coverage đạt.
- Các residual có owner và tiêu chí handoff.

Không cần chờ tất cả metric có thể tưởng tượng được. Chỉ cần kiểm chứng các giả thuyết và rủi ro đã xác định trong scope, đồng thời ghi rõ phần nào chưa được quan sát.

### 7.3. HOLD và EXTEND

HOLD khi:
- Chưa đủ sample.
- Outcome còn PENDING do deadline/ingest lag.
- Một batch hoặc chu kỳ chưa tới thời điểm chạy.
- Traffic chưa đại diện cho cohort liên quan.
- Telemetry MISSING/INVALID.
- Dependency chưa qua recovery/retry cycle.
- SLI đạt nhưng có xu hướng xấu hoặc variance bất thường.

EXTEND cần ghi:
- Lý do cụ thể và giả thuyết còn chưa kiểm chứng.
- Tín hiệu/chu kỳ cần chờ.
- Thời lượng gia hạn và mốc review tiếp theo.
- Người chịu trách nhiệm trong thời gian chờ.
- Ngưỡng dừng hoặc chuyển sang enhanced monitoring.

Không gia hạn chỉ vì “muốn chắc hơn” nếu không có rủi ro hoặc bằng chứng mới để kiểm tra.

### 7.4. STOP và ROLLBACK

Dừng/rollback ngay khi:
- Hard safety gate vi phạm.
- User/business SLI vượt ngưỡng dừng.
- Error budget burn tăng bất thường.
- DB/provider/queue saturation đe dọa foreground.
- Duplicate, data mismatch, wrong-tenant hoặc authorization issue xuất hiện.
- Thay đổi mới có tương quan rõ với suy giảm.
- Telemetry mất khiến đội không thể bảo đảm điều kiện an toàn và không có nguồn thay thế.

Rollback không phải lúc nào cũng là đảo ngược mọi side effect. IC và owner cần chọn hành động bảo vệ an toàn, giữ evidence và kiểm tra trạng thái thực tế sau rollback.

### 7.5. T_recovered và handoff

T_recovered là lúc IC xác nhận:
- Phạm vi tác động đã được kiểm tra.
- Tiêu chí phục hồi trong scope đã đạt.
- Cửa sổ phù hợp đã hoàn tất hoặc residual đã được bàn giao theo policy.
- Owner và escalation threshold rõ ràng.

Có thể xác nhận **service recovered** trong khi **residual processing remains under enhanced monitoring**. Truyền thông phải nói rõ hai trạng thái này, không gộp thành “mọi thứ đã hoàn tất”.

## 8. Thiết kế lịch quan sát và phân công vai trò

### 8.1. Observation plan

Một kế hoạch tối thiểu:

| Trường | Ví dụ nội dung |
| --- | --- |
| Incident/scope | Service, region, journey, cohort |
| Hypothesis | Cơ chế lỗi cần xác nhận không tái diễn |
| T_effective | Thời điểm thay đổi thực sự áp dụng |
| Planned window | Bắt đầu, kết thúc, lý do chọn duration |
| Fast signals | Error, latency, saturation, health |
| Service signals | SLI, throughput, retry, queue age |
| Business signals | Outcome, deadline, reconciliation |
| Periodic events | Batch, refresh, rotation, peak |
| Sample/denominator | Cỡ mẫu và scope |
| Maturity lag | Deadline + ingest/reconciliation delay |
| Hard gates | Điều kiện STOP |
| Exit criteria | Điều kiện xác nhận |
| Owner/observer | Người quan sát và người quyết định |
| Handoff | Residual, dashboard, escalation |

### 8.2. Phân vai

- **Incident Commander (IC):** chốt scope, duration, quyết định HOLD/EXTEND/STOP/T_recovered.
- **Operations/technical lead:** giải thích trạng thái hệ thống, T_effective, dependency và rollback.
- **Signal owner:** theo dõi dashboard/alert và kiểm tra coverage.
- **Business/data owner:** xác nhận business outcome, cohort và deadline.
- **Scribe:** ghi timeline, mẫu, quyết định, bằng chứng và lý do.
- **Handoff owner:** nhận residual monitoring sau khi incident command kết thúc.

Một người có thể kiêm nhiệm trong incident nhỏ, nhưng quyết định và evidence phải rõ.

### 8.3. Nhịp cập nhật

Đặt cadence dựa trên tín hiệu:
- Fast guardrails: liên tục hoặc mỗi vài phút.
- Service SLI: mỗi cửa sổ 5–15 phút khi đủ mẫu.
- Business outcomes: khi cohort trưởng thành.
- Periodic tasks: sau mỗi lần chạy và khi reconciliation hoàn tất.
- Stakeholder update: theo impact, thay đổi đáng kể và cadence đã cam kết.

Không gửi một báo cáo “mọi thứ xanh” nếu batch chưa chạy hoặc telemetry chưa trưởng thành.

## 9. Case study giả định: chọn cửa sổ cho lỗi provider và reconciliation định kỳ

> **Dịch vụ, số liệu, ngưỡng, lịch chạy và quyết định trong case này là giả định đào tạo.** Không dùng trực tiếp làm SLO hoặc policy production.

### 9.1. Bối cảnh

Một payment API gặp lỗi 429 và latency tăng khi worker reconciliation chạy đồng thời với traffic checkout. Đội giảm concurrency worker, điều chỉnh provider rate limit và xác nhận cấu hình mới có hiệu lực.

Các đặc điểm đã biết:
- Lỗi provider có xu hướng xuất hiện theo burst khoảng 20–25 phút trong incident trước.
- Reconciliation job chạy mỗi 30 phút.
- Payment outcome có business deadline 10 phút.
- Ingest/reconciliation reporting lag giả định tối đa 2 phút sau deadline.
- Traffic bình thường trong khoảng quan sát giả định khoảng 240 requests/phút.
- Baseline là SLI on-time success 99,7%, p99 430 ms; ngưỡng đào tạo là SLI tối thiểu 99,5%, p99 tối đa 500 ms.
- Hard safety: duplicate capture mới phải bằng 0; wrong payment/order link hoặc ledger mismatch nghiêm trọng phải STOP.

### 9.2. Tính cửa sổ

Đội xác định:
- Burst recurrence: cần bao phủ ít nhất hai khoảng 25 phút, tức khoảng 50 phút.
- Reconciliation: hai chu kỳ 30 phút, tức 60 phút.
- Sample: mục tiêu ít nhất 5.000 requests; ở 240 requests/phút, khoảng 20,8 phút.
- Business maturity: deadline 10 phút + ingest lag 2 phút; kết quả cuối của batch thứ hai cần chờ thêm 12 phút sau khi batch hoàn tất.

Do đó chọn cửa sổ 60 phút sau T_effective để bao phủ hai chu kỳ reconciliation và nhiều hơn hai khoảng tái diễn dự kiến. Đây là lựa chọn của case giả định, không phải quy tắc “mọi incident phải chờ một giờ”.

### 9.3. Timeline và kết quả

Giả định T_effective = 14:20. Hai batch bắt đầu lúc 14:30 và 15:00, mỗi batch xử lý 1.000 operations.

| Giờ | Quan sát/hành động | Kết quả |
| --- | --- | --- |
| 14:20 | Cấu hình rate/concurrency mới có hiệu lực | Bắt đầu cửa sổ 60 phút |
| 14:25 | Fast window 1: 1.200 requests | 1.195 on-time (99,58%); p99 480 ms; không có hard gate |
| 14:30 | Reconciliation cycle 1 bắt đầu | Theo dõi worker/dependency |
| 14:37 | Batch 1 hoàn tất 1.000 operations | Không có duplicate; chờ outcome maturity |
| 14:40 | Fast/service window 2: 3.600 requests | 3.590 on-time (99,72%); p99 455 ms |
| 14:49 | Outcome batch 1 trưởng thành (10 phút deadline + 2 phút lag) | 1.000/1.000 được đối soát |
| 15:00 | Reconciliation cycle 2 bắt đầu | Theo dõi retry/DB/provider |
| 15:07 | Batch 2 hoàn tất 1.000 operations | Không có duplicate; chờ outcome maturity |
| 15:19 | Outcome batch 2 trưởng thành | 1.000/1.000 được đối soát |
| 15:20 | Kết thúc cửa sổ 60 phút | Đủ hai batch và sample |
| 15:25 | IC review và xác nhận | T_recovered trong scope giả định |

Tổng requests trong cửa sổ:
- 14:20–14:25: 1.200 requests, 1.195 on-time.
- 14:25–14:40: 3.600 requests, 3.590 on-time.
- 14:40–15:20: 9.600 requests, 9.572 on-time.

Tổng:

```text
Total requests = 1,200 + 3,600 + 9,600 = 14,400
On-time = 1,195 + 3,590 + 9,572 = 14,357
On-time SLI = 14,357 / 14,400 * 100 = 99.701%
Late/failed = 14,400 - 14,357 = 43
```

Kết quả service window:
- On-time SLI 99,70%, đạt ngưỡng đào tạo 99,5%.
- p99 cuối cửa sổ 445 ms, dưới ngưỡng 500 ms.
- Provider 429 trong budget, retry amplification không tăng.
- Hai batch, tổng 2.000 operations, đều được đối soát.
- Duplicate capture mới = 0; không có ledger mismatch nghiêm trọng.
- Telemetry coverage đạt ở các region/cohort thuộc scope.

IC xác nhận phục hồi lúc 15:25 sau khi xem xét bằng chứng. Nếu batch thứ hai hoàn tất 15:07 nhưng outcome chỉ mature 15:19, quyết định lúc 15:10 sẽ là HOLD; không được coi các operations còn PENDING là thành công.

### 9.4. Nếu một tín hiệu không đạt thì sao?

- Nếu p99 tăng ở phút 45 nhưng SLI vẫn đạt, IC kiểm tra cohort/route, queue và dependency; có thể HOLD/EXTEND nếu xu hướng có nguyên nhân.
- Nếu batch thứ hai chưa chạy, cửa sổ 60 phút chưa bao phủ điều kiện bắt buộc; EXTEND hoặc bàn giao có điều kiện nếu policy cho phép.
- Nếu có duplicate capture, STOP ngay, mở nhánh data/payment safety; không chờ hết 60 phút.
- Nếu telemetry mất trong 10 phút cuối, không tính phần đó là PASS; khôi phục telemetry hoặc dùng nguồn audit thay thế được duyệt.
- Nếu traffic thực tế chỉ 500 requests thay vì 14.400, sample requirement chưa đạt; cần thêm traffic đại diện, replay an toàn hoặc đánh dấu giới hạn kết luận.

### 9.5. Truyền thông theo trạng thái

**Sau khi thay đổi có hiệu lực nhưng đang quan sát:**

> Cấu hình giảm tải đã có hiệu lực. Các chỉ số nhanh đang trong ngưỡng; đội tiếp tục quan sát qua các chu kỳ reconciliation và chờ kết quả payment trưởng thành trước khi xác nhận phục hồi.

**Khi phải gia hạn:**

> Các giao dịch mới hiện đáp ứng ngưỡng quan sát, nhưng chu kỳ reconciliation thứ hai chưa hoàn tất/đối soát. Đội đang giữ trạng thái theo dõi và sẽ cập nhật sau khi có kết quả cuối; các tín hiệu an toàn vẫn được giám sát liên tục.

**Khi xác nhận phục hồi và bàn giao:**

> Các tiêu chí phục hồi trong phạm vi đã nêu đã đạt qua hai chu kỳ reconciliation và cửa sổ traffic đại diện. Dịch vụ được xác nhận phục hồi; nhóm vận hành tiếp tục enhanced monitoring cho các residual đã được bàn giao với owner và ngưỡng tái mở rõ ràng.

## 10. Ngưỡng và quyết định trong observation window

### 10.1. Đừng chỉ nhìn giá trị tức thời

Một metric có thể dao động tự nhiên. Dùng:
- Hard threshold cho điều kiện an toàn.
- Rolling window cho SLI/latency.
- Consecutive windows khi cần xác nhận ổn định.
- Trend/slope để phát hiện suy giảm dần.
- Baseline theo cùng cohort/giờ.
- Burn rate cho SLO có cửa sổ phù hợp.
- Event count và sample maturity.

Không đặt mọi metric cùng một kiểu threshold. Duplicate payment có thể hard stop ngay; p99 tăng nhẹ một phút có thể cần xác minh mẫu và cohort.

### 10.2. Cửa sổ liên tiếp và hysteresis

Nếu alert bật ở 500 ms và tắt ở 499 ms, hệ thống có thể flapping. Có thể dùng:
- Different thresholds for enter/exit.
- Minimum duration above/below threshold.
- Consecutive windows.
- Cooldown sau thay đổi.
- Explicit reset condition.

Ví dụ đào tạo: STOP nếu p99 vượt 800 ms trong 2 cửa sổ 5 phút hoặc vượt 1.500 ms bất kỳ lúc nào. PASS nếu p99 dưới 500 ms trong 3 cửa sổ liên tiếp và các business gates mature. Các con số phải lấy từ SLO/capacity thật.

### 10.3. Phân biệt “không có lỗi” với “không có cơ hội xảy ra lỗi”

Nếu không có traffic, không có provider call hoặc batch chưa chạy, không thấy lỗi không chứng minh recovery. Ghi rõ:
- Event volume.
- Số requests/jobs trong cohort.
- Số operations mature.
- Số lần periodic event đã xảy ra.
- Điều kiện kích hoạt có xuất hiện hay không.

Khi điều kiện chưa xuất hiện, có thể kết luận “không có regression trong workload đã quan sát”, không kết luận “đã kiểm chứng chu kỳ batch”.

### 10.4. Chọn điểm kết thúc bằng evidence

Một checklist quyết định:
1. Tất cả fast hard gates PASS?
2. Đủ sample và cohort?
3. SLI/latency đạt qua số cửa sổ liên tiếp đã định?
4. Các outcome có deadline đã mature?
5. Chu kỳ periodic cần kiểm chứng đã chạy?
6. Dependency và retry state ổn?
7. Telemetry coverage hợp lệ?
8. Residual đã có owner và escalation?
9. Stakeholders đã nhận trạng thái chính xác?

Nếu một mục không liên quan, ghi N/A cùng lý do. Nếu chưa đủ bằng chứng, HOLD/EXTEND hoặc handoff theo policy; không tự đánh dấu PASS.

## 11. Theo dõi sau phục hồi và handoff

### 11.1. Phân tầng sau khi IC xác nhận

Có thể dùng ba trạng thái vận hành:

| Trạng thái | Ý nghĩa | Owner |
| --- | --- | --- |
| Incident active | Tác động còn xảy ra hoặc chưa đủ điều kiện phục hồi | IC và incident team |
| Recovered, enhanced monitoring | SLI phục hồi trong scope; residual/risk tiếp tục được theo dõi | Service owner/on-call |
| Normal operations | Enhanced window kết thúc, residual đã xử lý hoặc chấp nhận theo policy | Service owner |

Các tên trạng thái có thể khác trong quy trình nội bộ. Quan trọng là trách nhiệm không bị bỏ trống giữa incident team và vận hành.

### 11.2. Handoff package

Bàn giao phải gồm:
- T_effective, T_observe_start/end và T_recovered.
- Scope đã kiểm chứng và scope chưa kiểm chứng.
- Dashboard/alert, query và log/traces liên quan.
- Baseline, sample, denominator và cohort.
- Các chu kỳ batch/dependency đã quan sát.
- Residual jobs, UNKNOWN, DLQ hoặc reconciliation pending.
- Owner, backup, deadline và ETA nếu có.
- Re-escalation thresholds và cách tái mở incident.
- Những giả thuyết chưa được xác nhận.

Không chuyển một danh sách alert mà không có owner; cũng không chuyển trách nhiệm mơ hồ kiểu “đội sau theo dõi tiếp”.

### 11.3. Re-escalation threshold

Ví dụ:
- SLI on-time dưới 99,5% trong 2 cửa sổ 5 phút.
- Provider 429 vượt budget trong 5 phút.
- Queue oldest age tăng liên tục qua 3 cửa sổ.
- Batch reconciliation mismatch lớn hơn 0 trong scope nhạy cảm.
- Một duplicate payment hoặc wrong-tenant event được xác nhận.
- Telemetry coverage mất ở region trọng yếu quá thời gian cho phép.

Đây là ví dụ đào tạo. Threshold thực tế phải khớp service SLO, business risk và incident policy. Hard safety events không cần đợi số cửa sổ.

## 12. Truy vấn và chỉ số minh họa

Các metric/label dưới đây là ví dụ. Xác minh semantics, units, scrape/ingest lag, cardinality và retention trước khi dùng. Không chạy query nặng trên production đang suy giảm.

### 12.1. Request volume và on-time ratio

```promql
sum by (service, region, route) (
  increase(requests_total[15m])
)
```

```promql
sum by (service, region, route) (
  increase(requests_on_time_total[15m])
)
/
clamp_min(
  sum by (service, region, route) (
    increase(requests_total[15m])
  ),
  1
)
```

Hai counter cần cùng cohort, cùng event semantics và cùng scope. Nếu outcome chưa mature, numerator phải chỉ đếm cohort đã đủ deadline; không chia kết quả đã trưởng thành cho denominator gồm request mới hơn chưa đủ thời gian.

### 12.2. p99 latency và error rate

```promql
histogram_quantile(
  0.99,
  sum by (le, service, route) (
    rate(request_duration_seconds_bucket[10m])
  )
)
```

```promql
sum by (service, route) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
clamp_min(
  sum by (service, route) (
    rate(http_requests_total[5m])
  ),
  1e-6
)
```

Histogram phải có đủ observations và bucket phù hợp. p99 trên volume thấp có thể không ổn định; xem count cùng percentile.

### 12.3. Batch cycle và business maturity

```promql
time() - last_successful_reconciliation_timestamp_seconds
```

Metric timestamp phải phản ánh lần batch thành công đã đối soát, không phải lần worker bắt đầu. Nếu exporter mất, series có thể stale; kiểm tra heartbeat và audit ledger.

### 12.4. Queue age và dependency signals

```promql
max by (queue, job_class) (
  oldest_unresolved_job_age_seconds
)
```

```promql
sum by (dependency, outcome) (
  rate(dependency_requests_total[5m])
)
```

Phân biệt dependency call count với logical operations; retry có thể làm call rate tăng mà số business jobs không tăng.

### 12.5. Phát hiện thiếu telemetry

```promql
absent_over_time(
  requests_total{service="payment-api"}[5m]
)
```

Absence có thể là service không có traffic hoặc scrape failure. Kết hợp target health, synthetic probe, gateway counter và audit source trước khi kết luận. Không biến no-data thành zero.

## 13. Mẫu observation runbook

Mẫu YAML phục vụ đào tạo, không phải cấu hình production:

```yaml
service: payment-api
purpose: "TRAINING_ONLY"
scope:
  journeys:
    - checkout-payment
  regions:
    - region-a
    - region-b
  cohorts:
    - standard-payment
    - high-value-payment
timing:
  t_apply: "recorded"
  t_effective: "verified on actual traffic"
  observe_start: "at or after effective propagation"
  planned_window: "derived from recurrence, sample, latency and batch cadence"
signals:
  fast:
    - http_5xx
    - p99_latency
    - provider_429
    - db_pool_wait
  service:
    - on_time_success
    - retry_amplification
    - oldest_queue_age
  business:
    - payment_final_status
    - order_state_reconciliation
    - duplicate_capture
maturity:
  business_deadline: "service-defined"
  ingest_lag: "measured"
  batch_cycles_required: "incident-specific"
decision:
  pass: "all scoped gates mature and within thresholds"
  hold: "sample, cohort, telemetry or outcome is pending"
  extend: "a named recurrence/cycle remains unobserved"
  stop: "hard safety or user-impact threshold breached"
  rollback: "approved safe action with effective-state verification"
handoff:
  owner: "named service on-call"
  backup: "named backup"
  residuals: "listed with deadline"
  re_escalation: "explicit threshold and contact path"
audit:
  window_start_end: "recorded"
  sample_and_denominator: "recorded"
  evidence_links: "recorded"
  decisions_and_owners: "recorded"
```

### 13.1. Mẫu nhật ký cửa sổ

```text
Incident / service / scope:
Hypothesis and recurrence mechanism:
T_apply / T_effective / T_observe_start:
Planned window / reason for duration:
Fast signals / service signals / business signals:
Baseline / cohort / sample / denominator:
Business deadline / ingest lag / outcome maturity:
Periodic tasks / cycles observed:
Hard gates / pass criteria / extension criteria:
Telemetry coverage / missing or invalid sources:
Window result: PASS / FAIL / PENDING / MISSING / INVALID:
Decision: ADVANCE / HOLD / EXTEND / STOP / ROLLBACK:
IC / signal owner / business owner / scribe:
T_observe_end / T_recovered / T_handoff:
Residual / owner / deadline / re-escalation:
```

## 14. Truyền thông trong thời gian quan sát

### 14.1. Đang trong observation window

> Biện pháp giảm thiểu đã có hiệu lực trong phạm vi hiện tại. Các tín hiệu tức thời đang trong ngưỡng; đội tiếp tục kiểm tra kết quả nghiệp vụ và các chu kỳ xử lý liên quan trước khi xác nhận phục hồi. Chúng tôi sẽ cập nhật khi các kết quả đã đủ thời gian trưởng thành.

### 14.2. Gia hạn do chưa qua chu kỳ

> Các chỉ số phục vụ hiện đạt tiêu chí, nhưng chu kỳ xử lý định kỳ liên quan chưa hoàn tất/đối soát. Đội đang gia hạn theo dõi để kiểm chứng điều kiện này; các ngưỡng an toàn tiếp tục được giám sát trong thời gian chờ.

### 14.3. Telemetry thiếu

> Một nguồn đo quan trọng hiện chưa cung cấp đủ dữ liệu để xác nhận kết quả. Đội đang kiểm tra pipeline quan sát và đối chiếu nguồn độc lập; trạng thái phục hồi trong phạm vi tín hiệu này vẫn đang chờ xác minh.

### 14.4. Xác nhận phục hồi và handoff

> Các tiêu chí phục hồi trong phạm vi đã nêu đã đạt qua cửa sổ và chu kỳ liên quan. Incident được xác nhận phục hồi; phần theo dõi tăng cường còn lại đã được bàn giao cho owner vận hành với ngưỡng tái mở và thời hạn rõ ràng.

Truyền thông phải nêu scope và residual. Không nói “toàn hệ thống ổn định” nếu chỉ một region hoặc một route đã được kiểm chứng.

## 15. Postmortem không đổ lỗi và cải tiến

### 15.1. Câu hỏi hồi cứu

- Cơ chế lỗi có tần suất tái diễn theo burst, lịch hay điều kiện tải nào?
- Observation window được chọn dựa trên dữ liệu nào?
- T_effective có được xác minh hay đội bắt đầu tính từ T_apply?
- Sample/denominator có đủ và đúng cohort?
- Business outcomes đã mature trước khi quyết định?
- Batch, quota reset, token refresh hoặc peak liên quan có được quan sát?
- Có no-data/stale telemetry bị hiểu nhầm thành zero?
- Aggregate metrics có che một region/tenant/route bị lỗi?
- Có hard safety signal nào bị trì hoãn vì chờ hết cửa sổ?
- EXTEND có giả thuyết và mốc review cụ thể?
- Handoff có owner, backup, alert và re-escalation threshold?
- Incident team có duy trì trực quá lâu dù residual có thể chuyển sang enhanced monitoring?

Không viết “đội theo dõi chưa đủ lâu” như kết luận duy nhất. Hãy tìm hiểu vì sao không có recurrence model, business maturity lag, periodic job inventory, telemetry coverage hoặc handoff owner.

### 15.2. Hành động cải tiến có thể kiểm định

| Phát hiện | Cải tiến | Cách xác minh |
| --- | --- | --- |
| Cửa sổ cố định không bao phủ burst | Lưu recurrence interval và window rationale trong runbook | Game day phát lỗi theo burst |
| Batch chưa chạy khi IC kết luận | Catalog periodic jobs và exit gate theo chu kỳ | Mô phỏng batch trễ |
| Outcome còn pending bị tính PASS | Gắn maturity state và deadline/ingest lag | Test cohort có event đến muộn |
| Sample quá nhỏ | Ghi denominator/sample floor theo SLI | Load test low-volume và peak |
| Aggregate che cohort lỗi | Dashboard theo region/route/tier | Inject lỗi một region |
| No-data bị coi là zero | Alert telemetry heartbeat/coverage | Dừng exporter có kiểm soát |
| T_effective không rõ | Ghi propagation/actual traffic version | Rollout staged và xác minh từng vùng |
| Handoff thiếu owner | Template owner/backup/re-escalation | Tabletop đổi ca |
| Cửa sổ kéo dài vô hạn | Bắt buộc hypothesis, end criteria và review time | Game day yêu cầu EXTEND |
| Hard safety chờ hết window | Tách hard stop khỏi statistical gates | Inject duplicate/data mismatch |

### 15.3. Game day chọn thời gian quan sát

Trong staging/sandbox hoặc phạm vi được phê duyệt:

1. Tạo lỗi liên tục ở một route và lỗi burst mỗi 20 phút ở route khác.
2. Tạo batch 30 phút, webhook có deadline và ingest lag.
3. Khôi phục cấu hình nhưng trì hoãn propagation ở một region.
4. Yêu cầu đội xác định T_effective riêng theo region.
5. Đưa traffic thấp để tạo sample không đủ và làm metric p99 dao động.
6. Làm mất exporter trong 5 phút để kiểm tra MISSING/no-data.
7. Đưa batch outcome đến muộn sau deadline.
8. Yêu cầu IC chọn W_signal, W_sample, W_latency và W_periodic.
9. Inject một duplicate/data safety event để kiểm tra hard stop không chờ window.
10. Yêu cầu đội HOLD/EXTEND có lý do, owner và mốc review.
11. Kết thúc bằng handoff residual, re-escalation và postmortem.

Không tạo lỗi hoặc tăng tải gây ảnh hưởng production nếu chưa có authorization, scope, stop conditions và rollback được duyệt.

## 16. Checklist trực on-call

- [ ] Scope service/region/route/tenant/job class đã rõ.
- [ ] Giả thuyết tái diễn và cơ chế lỗi đã được viết cụ thể.
- [ ] T_apply và T_effective được phân biệt; propagation đã xác minh.
- [ ] T_observe_start không sớm hơn hiệu lực thực tế trong scope.
- [ ] Window rationale gồm recurrence, sample, latency, batch, dependency và business cycle.
- [ ] Fast, service, business và safety signals được phân tầng.
- [ ] Baseline tương đương theo giờ, ngày, route, region và traffic mix.
- [ ] Denominator, sample size, cohort và maturity lag được ghi.
- [ ] PENDING/MISSING/INVALID không bị tính là PASS.
- [ ] Periodic tasks liên quan đã chạy đủ số chu kỳ yêu cầu hoặc được bàn giao rõ.
- [ ] Hard safety gates dừng ngay, không đợi hết observation window.
- [ ] EXTEND có giả thuyết chưa kiểm chứng, duration và review time.
- [ ] Dashboard/alerts và telemetry coverage được kiểm tra.
- [ ] Owner/observer/IC/scribe đã được phân công.
- [ ] T_observe_end, T_recovered và T_handoff được ghi riêng.
- [ ] Residual, owner, backup, deadline và re-escalation threshold rõ.
- [ ] Stakeholder update phân biệt service recovered với enhanced monitoring.

## 17. Bài tập tự kiểm tra và gợi ý đáp án

**Bài 1 – Lỗi theo burst.** Lỗi tái diễn khoảng 20–25 phút một lần. Theo dõi 5 phút xanh có đủ xác nhận không?

**Gợi ý:** Không. Cửa sổ chưa bao phủ khoảng tái diễn. Cần quan sát qua khoảng liên quan hoặc kiểm thử điều kiện tái diễn có kiểm soát; ghi rõ nếu workload chưa xuất hiện.

**Bài 2 – Batch 30 phút.** Incident liên quan batch chạy mỗi 30 phút. Chọn cửa sổ 10 phút sau mitigation có đủ không?

**Gợi ý:** Không xác nhận được batch path. Cần bao phủ lần chạy liên quan và chờ outcome maturity; có thể cần hai chu kỳ tùy rủi ro và bằng chứng lịch sử.

**Bài 3 – T_apply và T_effective.** Lệnh routing chạy lúc 10:00, propagation hoàn tất lúc 10:04. Bắt đầu tính observation từ lúc nào?

**Gợi ý:** Từ 10:04 trong scope đã nhận routing mới, hoặc theo từng cohort/region nếu propagation khác nhau.

**Bài 4 – Business maturity.** Deadline 5 phút, ingest lag 2 phút. Cohort kết thúc 10:00 trưởng thành khoảng khi nào?

**Gợi ý:** Khoảng 10:07 theo giả định này. Cohort chưa trưởng thành phải là PENDING.

**Bài 5 – Cỡ mẫu.** Traffic 240 requests/phút; cần 5.000 requests. Cần bao lâu tối thiểu theo tốc độ đều?

**Gợi ý:** 5.000/240 = 20,83 phút, khoảng 20 phút 50 giây. Nếu traffic không đều, phải đo actual denominator.

**Bài 6 – SLI case.** 14.357 on-time trên 14.400 requests. Tỷ lệ là bao nhiêu?

**Gợi ý:** 14.357/14.400 × 100 ≈ **99,70%**.

**Bài 7 – Lỗi hiếm.** Một sự kiện trung bình 1 lần/20 phút, giả định Poisson độc lập. Cửa sổ 60 phút có xác suất khoảng bao nhiêu để thấy ít nhất một sự kiện?

**Gợi ý:** lambda = 0,05/phút; P(at least one) = 1 − exp(−3) ≈ **95,0%**. Đây là mô hình giả định, không phải bảo đảm.

**Bài 8 – No traffic.** Error rate bằng 0 nhưng request count cũng bằng 0. Có thể kết luận PASS?

**Gợi ý:** Không. Không có cơ hội quan sát lỗi; gate là MISSING/INSUFFICIENT_SAMPLE, không phải PASS.

**Bài 9 – p99 với 100 samples.** Có nên tin p99 từ 100 requests?

**Gợi ý:** Rất thận trọng; phần 1% tail chỉ tương đương khoảng một quan sát. Xem count, histogram, thời gian dài hơn và cohort.

**Bài 10 – Aggregate che region.** SLI toàn cầu 99,9% nhưng một region lỗi 100%. Cần xem gì?

**Gợi ý:** Phân tách region/route/cohort và traffic share. Aggregate không được che cohort có tác động nghiêm trọng.

**Bài 11 – Outcome pending.** Dashboard báo 99,8% success nhưng 20% requests chưa hết deadline. Có thể đóng gate?

**Gợi ý:** Không. Tính outcome trên cohort mature hoặc HOLD cho đến khi đủ deadline/ingest lag.

**Bài 12 – Provider quota reset.** Lỗi chỉ xảy ra sau khi quota reset mỗi giờ. Cửa sổ 15 phút có đủ?

**Gợi ý:** Không bao phủ chu kỳ quota. Cần theo dõi lần reset liên quan hoặc kiểm thử an toàn trong môi trường phù hợp.

**Bài 13 – Hard safety.** Trong phút thứ 3 của window, phát hiện duplicate payment. Có đợi hết 30 phút?

**Gợi ý:** Không. Hard stop ngay, bảo toàn evidence, điều tra và thực hiện quy trình payment/data safety.

**Bài 14 – Telemetry mất.** Exporter mất 10 phút cuối, không có alert lỗi service. Cửa sổ có PASS?

**Gợi ý:** Không cho phần tín hiệu thiếu. Trạng thái MISSING; phục hồi telemetry hoặc dùng nguồn độc lập được duyệt.

**Bài 15 – Gia hạn.** Batch thứ hai chưa chạy, mọi fast metrics đều xanh. IC nên làm gì?

**Gợi ý:** HOLD/EXTEND nếu batch là giả thuyết cần kiểm chứng; ghi thời điểm chạy, owner và review. Hoặc handoff theo policy với residual rõ.

**Bài 16 – Traffic mix.** SLI tăng vì admission control từ chối 40% requests nặng. Có thể kết luận recovery?

**Gợi ý:** Không. Đo demand rejected/deferred và user journey; SLI thành công trên phần được nhận có thể gây hiểu nhầm.

**Bài 17 – Cache TTL.** Incident do cache refresh mỗi 45 phút. Cửa sổ 10 phút có đủ?

**Gợi ý:** Không bao phủ refresh. Cần kiểm chứng ít nhất chu kỳ refresh liên quan hoặc test có kiểm soát và handoff nếu không thể chờ.

**Bài 18 – Maturity của batch.** Batch kết thúc 15:07, deadline 10 phút và ingest lag 2 phút. Khi nào outcome đủ trưởng thành?

**Gợi ý:** Khoảng 15:19 theo giả định. Trước đó kết quả còn PENDING.

**Bài 19 – Hai cohort.** Region A đã đủ sample, region B chưa có traffic. Có thể xác nhận toàn bộ service?

**Gợi ý:** Chỉ xác nhận scope region A. Region B là chưa kiểm chứng; cần synthetic/controlled evidence hoặc handoff rõ.

**Bài 20 – Extend vô hạn.** Mỗi lần review đều gia hạn “thêm 30 phút để chắc chắn” nhưng không có giả thuyết mới. Vấn đề?

**Gợi ý:** Không có exit criteria và decision owner rõ. Phải nêu rủi ro chưa kiểm chứng, bằng chứng cần chờ và chuyển enhanced monitoring nếu phù hợp.

**Bài 21 – Burn rate.** Error rate 5 phút tăng nhưng 1 giờ vẫn đạt. Có bỏ qua được không?

**Gợi ý:** Không tự động. Xem hard thresholds, impact, trend và burn rate đa cửa sổ; fast spike có thể là early signal dù long window còn tốt.

**Bài 22 – T_recovered.** Batch đã chạy nhưng outcome chưa đối soát. Có thể ghi T_recovered không?

**Gợi ý:** Chưa nếu batch outcome là exit gate. Có thể ghi service behavior recovered nhưng business confirmation pending; handoff chỉ khi policy cho phép và owner rõ.

**Bài 23 – Handoff.** Nêu bốn thông tin cần chuyển cho on-call sau khi IC đóng incident.

**Gợi ý:** Dashboard/alerts; residual và owner/deadline; re-escalation threshold; scope/chưa kiểm chứng và các chu kỳ tiếp tục theo dõi. Kèm T_effective/T_recovered.

**Bài 24 – Viết cập nhật.** Soạn một câu thông báo khi fast signals xanh nhưng đang chờ batch reconciliation thứ hai.

**Gợi ý:** “Các chỉ số phục vụ hiện đạt tiêu chí; đội đang chờ kết quả đối soát của chu kỳ thứ hai trước khi xác nhận phục hồi trong phạm vi nghiệp vụ này. Các ngưỡng an toàn tiếp tục được giám sát.”

---

**Ghi nhớ:** **Theo dõi trong khoảng thời gian phù hợp với đặc điểm sự cố** là kiểm chứng một giả thuyết qua đủ tín hiệu, mẫu, độ trễ và chu kỳ liên quan. Bắt đầu từ T_effective; phân biệt fast signals với business outcomes còn PENDING; bao phủ recurrence, sample, batch và dependency cadence; coi MISSING/INVALID là chưa đủ bằng chứng. Hard safety gates luôn có quyền dừng ngay. IC chỉ xác nhận phục hồi trong scope đã được chứng minh, còn residual phải có owner, deadline, alert và ngưỡng tái mở trước khi bàn giao.

