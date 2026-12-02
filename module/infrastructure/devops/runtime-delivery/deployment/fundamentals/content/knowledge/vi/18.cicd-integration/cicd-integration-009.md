# Xác minh sau triển khai và truyền kết quả về quy trình chuyển giao

## 1. Vì sao cần xác minh sau triển khai?

Một pipeline có thể triển khai artifact thành công nhưng ứng dụng vẫn chưa phục vụ đúng. Container đã chạy, deployment controller báo hoàn tất, endpoint trả HTTP 200, nhưng người dùng vẫn có thể gặp lỗi đăng nhập, không tạo được đơn hàng, dữ liệu chưa đồng bộ hoặc một worker nền chưa xử lý message. Vì vậy, trạng thái “deploy thành công” chỉ xác nhận một phần của quá trình phát hành.

Xác minh sau triển khai (post-deployment verification) là tập hợp kiểm tra được thực hiện sau khi artifact và cấu hình đã được đưa vào môi trường đích. Mục tiêu là chứng minh phiên bản mới đã khởi động, nhận traffic đúng, thực hiện được các luồng quan trọng, không làm suy giảm SLO và có đủ bằng chứng để bàn giao cho nhóm chịu trách nhiệm vận hành.

Kết quả xác minh cần được truyền trở lại pipeline và quy trình chuyển giao (handoff). Pipeline dùng kết quả để quyết định tiếp tục rollout, mở rộng traffic, dừng phát hành hoặc rollback. Nhóm vận hành, on-call và service owner dùng bằng chứng đó để hiểu phiên bản nào đang chạy, thay đổi gì đã được áp dụng, rủi ro nào còn tồn tại và cần theo dõi điều gì sau khi release.

Một quy trình hoàn chỉnh cần trả lời:

- Artifact và cấu hình nào đã thực sự được triển khai?
- Tất cả replica, worker và thành phần liên quan đã đạt trạng thái mong muốn chưa?
- Các kiểm tra kỹ thuật và luồng nghiệp vụ quan trọng có thành công không?
- Error rate, latency, throughput và saturation có thay đổi bất thường không?
- Database migration, message processing và tác vụ nền đã hoàn tất hoặc đạt checkpoint chưa?
- Có lỗi nào cần dừng rollout, rollback hoặc chuyển sang xử lý thủ công không?
- Bằng chứng nào được lưu cùng release và ai nhận thông tin bàn giao?
- Kết quả có thể được máy đọc để pipeline và hệ thống release ra quyết định nhất quán không?

Xác minh sau triển khai không phải một lần mở dashboard xem màu xanh. Đây là một gate có phạm vi, tiêu chí, thời gian quan sát, bằng chứng và người chịu trách nhiệm rõ ràng.

## 2. Phân biệt deploy completion, verification và release acceptance

Ba trạng thái này cần được tách riêng:

| Trạng thái | Điều được xác nhận | Ví dụ |
|---|---|---|
| Deployment completion | Nền tảng đã áp dụng tài nguyên và đạt điều kiện rollout ở mức điều phối | Deployment controller đã cập nhật đủ replica |
| Post-deployment verification | Ứng dụng và các luồng cần thiết hoạt động theo tiêu chí kiểm tra | Smoke test, synthetic transaction và metric đạt ngưỡng |
| Release acceptance / handoff | Kết quả, rủi ro và trách nhiệm vận hành đã được ghi nhận và chuyển giao | Release record đầy đủ, dashboard/runbook sẵn sàng, owner nhận bàn giao |

Deployment completion có thể thành công trong khi verification thất bại. Ví dụ, tất cả Pod đều ready nhưng endpoint thanh toán trả lỗi do secret hoặc quyền database sai. Verification có thể đạt nhưng handoff chưa hoàn tất nếu chưa có release note, runbook hoặc owner nhận thông tin cần thiết.

Cũng cần phân biệt trạng thái của từng thành phần. API có thể đạt nhưng worker chưa xử lý message; web frontend có thể được phát hành nhưng CDN vẫn phục vụ bundle cũ ở một số vùng. Release acceptance nên phản ánh phạm vi hệ thống thực tế thay vì lấy một tín hiệu đơn lẻ đại diện cho tất cả.

## 3. Xây dựng kế hoạch xác minh trước khi triển khai

Không nên chờ đến sau khi deploy mới nghĩ xem cần kiểm tra gì. Verification plan cần được xác định từ change record hoặc release manifest trước khi chạy pipeline.

Một kế hoạch tốt mô tả:

| Trường | Nội dung |
|---|---|
| Release identity | Release ID, Change ID, artifact digest và source revision |
| Target | Service, environment, region, cluster và namespace |
| Version scope | Phiên bản cũ, phiên bản mới và compatibility window |
| Critical paths | Các endpoint hoặc luồng nghiệp vụ phải hoạt động |
| Technical checks | Startup, readiness, routing, dependency và resource checks |
| Business checks | Giao dịch mẫu, tạo đơn, thanh toán, xử lý job hoặc dữ liệu đầu ra |
| SLI/SLO | Error rate, latency, throughput, saturation và ngưỡng cảnh báo |
| Observation window | Thời gian theo dõi sau khi chuyển traffic |
| Stop conditions | Điều kiện dừng rollout hoặc rollback |
| Evidence | Kết quả test, metric snapshot, log/trace reference và người thực hiện |
| Handoff recipients | Service owner, on-call, operations và nhóm liên quan |
| Expiry/validity | Thời điểm hoặc điều kiện khiến bằng chứng không còn đại diện |

Mỗi kiểm tra cần có owner, timeout, retry policy và cách diễn giải kết quả. Một test không chạy được vì môi trường kiểm thử không truy cập được phải được phân biệt với test đã chạy và phát hiện lỗi ứng dụng.

### Chọn kiểm tra theo rủi ro thay đổi

Thay đổi giao diện tĩnh có thể cần xác minh asset, CDN và luồng tải trang. Thay đổi database cần thêm kiểm tra schema, query, migration và dữ liệu. Thay đổi authentication cần kiểm tra login, token refresh, quyền truy cập và luồng thu hồi. Thay đổi worker cần xác minh queue, consumer lag, retry và kết quả xử lý.

Không cần chạy mọi kiểm tra có thể tưởng tượng sau mỗi lần deploy. Hãy chọn tập kiểm tra bao phủ các rủi ro của change, cộng với smoke checks chung và các SLI quan trọng của service.

## 4. Các lớp kiểm tra sau triển khai

Nên tổ chức kiểm tra thành nhiều lớp từ nhanh đến sâu. Lớp đầu phát hiện lỗi cơ bản sớm; lớp sau xác nhận hành vi và tác động thực tế.

| Lớp kiểm tra | Mục tiêu | Ví dụ |
|---|---|---|
| Infrastructure/deployment | Tài nguyên đã được tạo và cấu hình đúng | Replica count, Pod state, service endpoint, image digest |
| Startup/readiness | Ứng dụng khởi tạo và có thể nhận request | Startup probe, readiness endpoint |
| Smoke test | Các chức năng cơ bản hoạt động | Health endpoint, truy vấn đọc đơn giản |
| Functional/API test | Contract và hành vi nghiệp vụ đúng | Tạo rồi đọc một bản ghi thử |
| Synthetic end-to-end | Luồng người dùng qua nhiều thành phần hoạt động | Đăng nhập thử, tạo đơn kiểm thử |
| Dependency test | Kết nối và năng lực phụ thuộc phù hợp | Database, cache, broker, API ngoài |
| Data/migration check | Schema và dữ liệu ở trạng thái mong đợi | Migration version, invariant, row count sample |
| Performance/capacity | Không có suy giảm vượt ngưỡng | p95 latency, throughput, CPU, connection pool |
| Security/configuration | Quyền, secret và cấu hình được áp dụng đúng | Authentication, authorization, certificate |
| Operational readiness | Đủ điều kiện để vận hành và bàn giao | Dashboard, alert, runbook, on-call owner |

### Smoke test

Smoke test là tập kiểm tra nhỏ, chạy nhanh, xác nhận ứng dụng có thể thực hiện một số thao tác cơ bản. Smoke test nên tập trung vào các đường đi có giá trị cao và không tạo tác động không kiểm soát.

Ví dụ:

- Gọi endpoint version hoặc health nội bộ.
- Đọc một đối tượng thử nghiệm đã biết.
- Kiểm tra kết nối đến database bằng truy vấn nhẹ.
- Kiểm tra broker hoặc queue có thể nhận và xác nhận message kiểm thử.
- Xác minh static asset hoặc API contract chính được phục vụ.

HTTP 200 từ một endpoint không chứng minh mọi chức năng đều hoạt động. Smoke test cần chọn endpoint có ý nghĩa và xác minh nội dung hoặc kết quả, không chỉ mã phản hồi.

### Functional và synthetic test

Functional test kiểm tra hành vi cụ thể của API hoặc service. Synthetic test mô phỏng một luồng người dùng từ đầu đến cuối, có thể đi qua gateway, authentication, nhiều service và dependency.

Synthetic test cần dùng tenant hoặc dữ liệu thử nghiệm riêng, có cách dọn dữ liệu hoặc đánh dấu giao dịch kiểm thử, và không kích hoạt email, thanh toán hay tác động thật ngoài ý muốn. Nếu luồng không thể chạy an toàn trên production, cần xác minh từng bước bằng contract và health checks trong môi trường đại diện.

## 5. Xác minh trạng thái của toàn bộ workload

Một release có thể bao gồm API, worker, cron job, scheduler, sidecar và migration job. Cần xác định đúng workload nào phải được cập nhật, workload nào có thể chạy phiên bản cũ trong compatibility window và workload nào chỉ chạy theo lịch.

Các kiểm tra nên bao gồm:

- Desired replica count và actual replica count.
- Số instance ready, not ready, restarting hoặc pending.
- Image digest và application version trên từng instance.
- Deployment revision hoặc rollout generation.
- Worker version, consumer group và trạng thái subscription.
- CronJob/scheduled job có đang chạy nhầm phiên bản hoặc bị bỏ lỡ không.
- Service discovery và load balancer có backend đúng không.
- Các instance cũ đã drain và dừng theo kế hoạch chưa.
- Pod/VM có bị phân bố sai fault domain hoặc thiếu capacity không.

Không nên chỉ kiểm tra controller báo rollout complete. Hãy đối chiếu version/digest thực tế trên các instance và xác nhận không còn instance cũ ngoài compatibility window.

### Kiểm tra traffic routing

Một replica ready chưa chắc đã nhận traffic. Ngược lại, một replica đang drain có thể vẫn nhận request do propagation delay hoặc connection dài. Cần xác minh:

- Endpoint/backend membership đã cập nhật.
- Request mới đến phiên bản đúng.
- Traffic giữa các vùng hoặc tenant theo đúng chính sách.
- Sticky session hoặc routing theo capability không làm sai cohort.
- Không còn route đến instance đã bị loại.
- Kết nối dài và WebSocket/gRPC được drain theo chính sách.

Có thể dùng response header hoặc trace attribute chứa release/version để xác nhận request được xử lý bởi phiên bản nào. Không đưa thông tin nhạy cảm vào header công khai.

## 6. Kiểm tra database, migration và tính đúng đắn dữ liệu

Triển khai ứng dụng thường đi cùng thay đổi schema hoặc dữ liệu. Migration job báo exit code 0 chưa đủ để chứng minh dữ liệu đã sẵn sàng.

Cần xác minh:

- Schema version hiện tại và migration revision đã áp dụng.
- Migration có hoàn tất, có thể chạy lại an toàn và không còn job dở dang không.
- Các cột, index, constraint hoặc trigger mới có trạng thái mong đợi.
- Backfill đã đạt checkpoint và không còn backlog bất thường.
- Read path và write path của phiên bản mới trả kết quả đúng.
- Phiên bản cũ còn chạy có thể tiếp tục đọc/ghi dữ liệu trong compatibility window.
- Replication lag, lock wait và transaction latency không vượt ngưỡng.
- Các invariant nghiệp vụ quan trọng vẫn đúng.

### Kiểm tra dữ liệu bằng invariant

Thay vì chỉ đếm số dòng, hãy xác minh các điều kiện nghiệp vụ. Ví dụ tổng tiền đơn hàng phải bằng tổng các dòng hàng cộng thuế/phí theo quy tắc; mỗi payment record phải có order tương ứng; trạng thái shipment không được chuyển lùi; khóa định danh không bị trùng.

Nếu dữ liệu lớn, dùng kiểm tra theo mẫu, checksum theo partition hoặc đối soát theo batch. Cần ghi rõ phạm vi đã kiểm tra và giới hạn. Một sample pass không chứng minh toàn bộ bảng không có lỗi.

### Migration bất đồng bộ

Backfill hoặc migration dài có thể tiếp tục sau khi ứng dụng đã nhận traffic. Khi đó verification cần kiểm tra tiến độ, tốc độ xử lý, lỗi và điều kiện hoàn tất. Không đánh dấu migration hoàn tất chỉ vì job đã được tạo. Cần xác định liệu release có thể được chấp nhận trong trạng thái migration đang chạy hay phải chờ tới checkpoint cụ thể.

## 7. Kiểm tra dependency và tác vụ nền

Một API có thể trả response thành công trong khi dependency hoặc worker đang suy giảm. Cần kết hợp dependency health với kết quả thực tế của request path.

Kiểm tra phù hợp có thể gồm:

- Database connection pool wait, rejected connection và query latency.
- Cache hit/miss, eviction, memory headroom và network.
- Broker producer error, consumer lag, queue depth và oldest message age.
- API ngoài: timeout, 429, retry và quota còn lại.
- Object storage: quyền đọc/ghi và latency.
- Secret manager: khả năng lấy secret và thời điểm credential hết hạn.
- DNS, certificate, service mesh và network policy.
- Worker: throughput, retry rate, dead-letter queue và job completion.

Không nên yêu cầu mọi dependency phải ở trạng thái healthy tuyệt đối nếu service có degraded mode đã được chấp thuận. Verification cần so sánh với hợp đồng phục vụ: dependency nào là critical, tính năng nào có fallback, và ảnh hưởng đến người dùng là gì.

### Kiểm tra queue và consumer

Với hệ thống bất đồng bộ, request API có thể thành công vì message đã được ghi vào queue, trong khi consumer chưa xử lý. Cần xác minh message thử nghiệm đi qua đầy đủ chuỗi producer → broker → consumer → kết quả bền vững.

Theo dõi queue depth, oldest message age, consumer lag, processing rate và dead-letter count. Nếu release thay đổi schema event, kiểm tra cả message mới và message cũ còn tồn đọng. Không xóa queue để làm cho dashboard xanh.

## 8. Theo dõi SLI/SLO trong observation window

Sau khi smoke và functional checks đạt, cần quan sát hệ thống dưới traffic thật trong một khoảng thời gian đủ đại diện. Observation window có thể vài phút với service ít phụ thuộc hoặc dài hơn với hệ thống có batch, queue và lưu lượng theo chu kỳ.

Các chỉ số quan trọng:

- **Availability/error rate:** tỷ lệ request thành công và lỗi theo endpoint.
- **Latency:** p50, p95, p99 và timeout.
- **Traffic:** request rate, throughput và phân bố theo vùng/tenant.
- **Saturation:** CPU, memory, thread, connection pool, queue và storage I/O.
- **Dependency health:** lỗi, timeout, quota, lag và latency của hệ thống phụ thuộc.
- **Business outcomes:** thanh toán thành công, đơn hàng tạo được, job hoàn tất hoặc tỷ lệ đăng nhập thành công.

Cần so sánh với baseline trước deploy và SLO hiện hành. Một metric riêng lẻ có thể gây hiểu nhầm: CPU giảm có thể vì traffic không vào được; error rate thấp có thể vì request bị từ chối ở gateway; latency trung bình tốt có thể che p99 tăng mạnh.

### Chọn observation window

Thời gian quan sát cần đủ để:

- Thu thập đủ số request có ý nghĩa thống kê.
- Bao phủ traffic peak hoặc một chu kỳ hoạt động đại diện.
- Quan sát job nền, queue và retry.
- Phát hiện lỗi có độ trễ sau khi dữ liệu hoặc cache thay đổi.
- Cho phép dependency phản ánh tải sau khi chuyển traffic.

Nếu traffic thấp, có thể cần synthetic checks hoặc thời gian dài hơn. Không nên kết luận release ổn định chỉ vì không có lỗi trong vài phút khi hầu như không có request.

### Baseline và so sánh

Baseline nên được ghi trước khi rollout, cùng khoảng thời gian và điều kiện tương tự nếu có thể. So sánh theo endpoint, version, region và cohort để tách ảnh hưởng của phiên bản mới khỏi thay đổi traffic hoặc sự cố dependency khác.

Ngưỡng cụ thể phải dựa trên SLO và lịch sử service. Ví dụ, nhóm có thể yêu cầu p95 latency không tăng quá một tỷ lệ đã thống nhất và error rate không vượt budget trong observation window. Các con số này là policy của từng service, không có một ngưỡng chung cho mọi ứng dụng.

## 9. Progressive delivery và xác minh theo từng checkpoint

Khi rollout theo canary hoặc tăng traffic theo từng bước, verification cần diễn ra ở mỗi checkpoint. Không đợi đến khi 100% traffic đã chuyển mới đánh giá.

Một chuỗi điển hình:

1. Triển khai phiên bản mới với traffic bằng 0 hoặc tỷ lệ nhỏ.
2. Xác minh startup, readiness, routing và smoke test.
3. Chuyển một tỷ lệ nhỏ traffic đến phiên bản mới.
4. Quan sát error rate, latency, saturation và business metrics.
5. So sánh cohort mới với baseline hoặc cohort đối chứng.
6. Nếu đạt, tăng traffic theo bước đã định.
7. Nếu không đạt, dừng mở rộng, giữ traffic hiện tại hoặc rollback theo policy.
8. Sau khi chuyển hoàn tất, tiếp tục observation window và handoff.

~~~mermaid
flowchart TD
    A[Deploy artifact và cấu hình] --> B[Kiểm tra workload, startup và readiness]
    B --> C{Deployment completion đạt?}
    C -->|Không| X[Dừng rollout và xử lý]
    C -->|Có| D[Smoke và functional checks]
    D --> E{Các kiểm tra đạt?}
    E -->|Không| X
    E -->|Có| F[Chuyển traffic canary]
    F --> G[Quan sát SLI, dependency và business metrics]
    G --> H{Đạt checkpoint?}
    H -->|Không| I[Dừng mở rộng hoặc rollback]
    H -->|Có| J[Tăng traffic theo bước]
    J --> K{Đã hoàn tất rollout?}
    K -->|Chưa| G
    K -->|Rồi| L[Hoàn tất observation window]
    L --> M[Tạo verification report và handoff]
~~~

Mỗi checkpoint cần ghi tỷ lệ traffic, thời gian bắt đầu/kết thúc, version/digest, metric snapshot, test result và quyết định. Nếu có nhiều region, không giả định một vùng đạt đồng nghĩa các vùng khác đạt.

## 10. Định nghĩa kết quả kiểm tra và quyết định pipeline

Kết quả verification cần có trạng thái rõ ràng để pipeline không diễn giải tùy ý.

| Trạng thái | Ý nghĩa | Hành động gợi ý |
|---|---|---|
| PASS | Tất cả kiểm tra bắt buộc đạt, metric trong ngưỡng | Cho phép bước rollout hoặc handoff tiếp theo |
| PASS WITH LIMITS | Có giới hạn đã biết nhưng được policy chấp nhận | Bàn giao rủi ro, giới hạn traffic hoặc tăng giám sát |
| BLOCKED | Thiếu điều kiện hoặc bằng chứng để tiếp tục | Chờ dữ liệu, owner hoặc điều kiện môi trường |
| FAIL | Có kiểm tra bắt buộc thất bại hoặc ngưỡng rủi ro bị vượt | Dừng rollout, rollback hoặc forward-fix |
| UNKNOWN | Không thể xác định trạng thái do thiếu telemetry hoặc lỗi hệ thống kiểm tra | Không coi là PASS; khôi phục khả năng xác minh |

Cần phân biệt FAIL với UNKNOWN. Nếu test chạy và phát hiện lỗi nghiệp vụ, đó là FAIL. Nếu hệ thống kiểm tra không truy cập được environment hoặc metric backend, kết quả là UNKNOWN. Việc biến UNKNOWN thành PASS có thể cho phép phát hành khi không có bằng chứng.

### Required và advisory checks

Không phải mọi cảnh báo đều phải chặn release. Phân loại trước:

- **Required gate:** kiểm tra bắt buộc, thất bại sẽ dừng pipeline.
- **Advisory check:** cung cấp thông tin, không tự động chặn nhưng cần owner xem xét.
- **Post-release follow-up:** việc cần theo dõi sau khi handoff.
- **Manual decision:** yêu cầu người có thẩm quyền đánh giá theo policy.

Một cảnh báo dependency optional có thể là PASS WITH LIMITS nếu fallback đang hoạt động. Một lỗi xác thực hoặc sai dữ liệu có thể là FAIL dù mọi health probe đều xanh.

## 11. Truyền kết quả trở lại pipeline

Pipeline cần nhận kết quả theo định dạng máy đọc được thay vì chỉ parse log tự do. Verification runner nên trả về trạng thái tổng hợp, từng check, bằng chứng và metadata liên kết với release.

Một payload minh họa:

~~~json
{
  "releaseId": "rel-2026-1202-042",
  "changeId": "CHG-1842",
  "service": "orders-api",
  "environment": "production",
  "artifact": {
    "version": "4.7.0",
    "digest": "sha256:example-digest",
    "sourceRevision": "abc1234"
  },
  "verification": {
    "status": "PASS_WITH_LIMITS",
    "startedAt": "2026-12-02T09:30:00Z",
    "completedAt": "2026-12-02T09:42:00Z",
    "observationWindowSeconds": 600,
    "checks": [
      {
        "name": "readiness",
        "status": "PASS",
        "evidenceRef": "check-001"
      },
      {
        "name": "checkout-smoke",
        "status": "PASS",
        "evidenceRef": "check-002"
      },
      {
        "name": "worker-lag",
        "status": "PASS_WITH_LIMITS",
        "detail": "Consumer lag above baseline but below stop threshold"
      }
    ]
  },
  "decision": {
    "action": "CONTINUE_WITH_MONITORING",
    "owner": "orders-oncall",
    "followUp": "Review consumer lag after 30 minutes"
  }
}
~~~

Payload chỉ minh họa cấu trúc. Trong hệ thống thật, evidenceRef phải trỏ đến nơi lưu kết quả có quyền truy cập phù hợp; không nên đưa token, secret, dữ liệu khách hàng hoặc log chứa thông tin nhạy cảm vào payload.

### Contract cho verification result

Một schema ổn định nên có:

- Release ID, Change ID và target environment.
- Service, region và workload scope.
- Artifact digest, source revision và configuration revision.
- Timestamp, observation window và thời điểm dữ liệu được lấy.
- Trạng thái tổng hợp và trạng thái từng check.
- Ngưỡng áp dụng, giá trị đo và kết quả so sánh.
- Evidence reference và test runner identity.
- Decision/action và người chịu trách nhiệm.
- Danh sách giới hạn, lỗi đã biết và follow-up.
- Schema version để consumer cũ có thể xử lý payload mới.

Nếu thêm field mới, consumer cũ nên bỏ qua field tùy chọn hoặc có default. Không đổi ý nghĩa của status đang được pipeline sử dụng mà không version hóa contract.

### Tránh race condition giữa test và pipeline

Pipeline cần đợi verification run hoàn tất hoặc đạt checkpoint được định nghĩa. Không đọc một report đang ghi dở rồi kết luận PASS. Kết quả phải gắn với đúng release ID và artifact digest; report của lần deploy trước không được dùng cho lần hiện tại.

Có thể dùng correlation ID hoặc idempotency key để tránh ghi trùng report khi runner retry. Nếu một check được chạy lại, lưu attempt và kết quả cuối cùng theo quy tắc rõ ràng thay vì ghi đè mất lịch sử.

## 12. Handoff cho operations, on-call và service owner

Handoff là bước chuyển thông tin và trách nhiệm từ nhóm phát triển/phát hành sang nhóm vận hành hoặc owner chịu trách nhiệm tiếp tục theo dõi. Handoff có thể diễn ra tự động khi các điều kiện đã đạt, hoặc cần xác nhận của người nhận với service rủi ro cao.

Một gói bàn giao tối thiểu gồm:

| Nội dung | Thông tin cần bàn giao |
|---|---|
| Release identity | Release ID, Change ID, service, environment và thời điểm |
| Artifact | Version, immutable digest, source revision |
| Deployment scope | Region, cluster, namespace, replica/worker đã cập nhật |
| Change summary | Chức năng, cấu hình, schema, dependency hoặc routing đã thay đổi |
| Verification outcome | PASS/PASS WITH LIMITS/BLOCKED/FAIL/UNKNOWN và từng check |
| Observed metrics | Error rate, latency, traffic, saturation và business outcomes |
| Known risks | Giới hạn, dependency degraded, migration đang chạy hoặc compatibility concern |
| Rollback/forward-fix | Trigger, cách thực hiện, giới hạn dữ liệu và owner |
| Monitoring | Dashboard, alert, synthetic checks và observation window còn lại |
| Runbook | Hướng xử lý sự cố, escalation và liên hệ |
| Ownership | Service owner, on-call và người quyết định tiếp theo |
| Follow-up | Việc còn mở, deadline và người nhận trách nhiệm |

Không nên chỉ gửi một thông báo “deploy thành công”. Người nhận cần biết điều gì đã được kiểm tra, điều gì chưa kiểm tra, giới hạn nào đã được chấp nhận và cần theo dõi thêm bao lâu.

### Handoff phải có người nhận và trạng thái

Một thông điệp đã được gửi không đồng nghĩa trách nhiệm đã được nhận. Có thể dùng các trạng thái:

- **PREPARED:** gói bàn giao đã được tạo.
- **SENT:** thông tin đã được chuyển tới kênh hoặc hệ thống đích.
- **ACKNOWLEDGED:** owner/on-call đã xác nhận nhận trách nhiệm.
- **NEEDS_ACTION:** người nhận yêu cầu bổ sung thông tin hoặc xử lý vấn đề.
- **CLOSED:** các follow-up bắt buộc đã hoàn tất theo policy.

Với dịch vụ có on-call rõ ràng, có thể tự động gán owner dựa trên service catalog. Với thay đổi rủi ro cao, yêu cầu acknowledgement trước khi đóng release workflow. Với dịch vụ ít rủi ro, handoff có thể tự động ghi nhận và đưa vào dashboard ca trực.

## 13. Feedback loop từ vận hành về CI/CD

Handoff không phải điểm kết thúc của thông tin. Kết quả vận hành sau release cần quay lại hệ thống CI/CD để cải thiện lần phát hành tiếp theo.

Các tín hiệu có thể được phản hồi:

- Tỷ lệ rollback hoặc forward-fix theo service và loại thay đổi.
- Check nào thường xuyên false positive hoặc mất ổn định.
- Thời gian từ deploy đến phát hiện lỗi.
- Thời gian từ phát hiện đến quyết định dừng/rollback.
- Error budget tiêu thụ trong rollout.
- Số lần verification bị UNKNOWN do thiếu telemetry.
- Dependency nào thường xuyên trở thành bottleneck.
- Thời gian consumer lag hoặc migration hoàn tất.
- Các follow-up còn mở sau handoff.
- Incident liên quan đến thay đổi và nguyên nhân gốc.

Feedback loop giúp nhóm điều chỉnh test suite, threshold, observation window, rollout batch size, capacity budget và runbook. Ví dụ, nếu nhiều release gặp lỗi do consumer lag tăng sau khi đổi event schema, có thể bổ sung replay test và gate kiểm tra oldest message age vào pipeline.

Không nên tự động học ngưỡng từ một lần release hoặc hạ gate chỉ vì nhiều lần bị block. Mọi thay đổi policy cần có owner, bằng chứng và review để tránh làm giảm mức bảo vệ mà không nhận ra.

### Liên kết release với incident

Khi có incident sau deploy, cần xác định release nào đã thay đổi service, artifact digest nào đang chạy, verification nào đã đạt và giới hạn nào đã được chấp nhận. Correlation giữa release ID, deployment event, trace, metric và incident giúp rút ngắn điều tra.

Sau incident, có thể cập nhật:

- Regression test hoặc synthetic scenario.
- Stop threshold và rollback trigger.
- Compatibility matrix.
- Pre-deployment check.
- Handoff template hoặc runbook.
- Owner và quy trình escalation.

## 14. Xử lý khi verification thất bại

Khi một kiểm tra bắt buộc thất bại, pipeline cần dừng theo đúng policy và giữ bằng chứng. Không tiếp tục tăng traffic chỉ vì deployment controller đã hoàn tất.

Một quy trình xử lý:

1. Đóng băng bước rollout tiếp theo hoặc giữ traffic ở mức hiện tại.
2. Ghi lại release ID, artifact digest, config revision và thời điểm lỗi.
3. Phân loại FAIL hay UNKNOWN; xác định check, phạm vi và mức ảnh hưởng.
4. Kiểm tra metric, log, trace, dependency và version routing.
5. Xác định lỗi có thể xử lý bằng tắt feature flag, rollback, forward-fix hay cần can thiệp thủ công.
6. Đánh giá tương thích dữ liệu và schema trước khi rollback.
7. Thực hiện hành động đã được policy cho phép.
8. Chạy lại verification trên trạng thái mới.
9. Ghi quyết định cuối cùng, owner và follow-up vào release record.

### Khi nào rollback?

Rollback phù hợp khi phiên bản mới gây lỗi và phiên bản cũ vẫn tương thích với dữ liệu, schema, config và dependency hiện tại. Nếu migration đã thực hiện thay đổi không thể đảo ngược hoặc dữ liệu mới không được phiên bản cũ hiểu, có thể cần forward-fix hoặc compensation.

### Khi nào chỉ dừng rollout?

Nếu canary chưa đạt nhưng phiên bản cũ vẫn phục vụ tốt, dừng mở rộng traffic và giữ trạng thái hiện tại có thể an toàn hơn rollback ngay. Cần tránh để phiên bản mới tiếp tục nhận thêm traffic ngoài phạm vi đã đánh giá.

### Khi verification không chạy được

Nếu metric backend, test runner hoặc môi trường xác minh không truy cập được, kết quả là UNKNOWN. Có thể chờ hệ thống phục hồi hoặc yêu cầu người có thẩm quyền quyết định theo quy trình ngoại lệ. Không ghi PASS chỉ vì không quan sát thấy lỗi.

## 15. Bảo đảm chất lượng của chính hệ thống verification

Verification cũng là phần mềm và có thể lỗi. Test có thể flaky, endpoint kiểm tra có thể không đại diện cho request thật, metric có thể trễ hoặc dashboard có thể dùng sai environment.

Cần quản lý chất lượng verification:

- Test có timeout và retry giới hạn.
- Test được thiết kế idempotent hoặc có cơ chế cleanup.
- Dữ liệu kiểm thử không tạo tác động nghiệp vụ thật.
- Kết quả gắn với đúng release, environment và artifact digest.
- Metric có timestamp, freshness và nguồn rõ ràng.
- Threshold được version hóa và có owner.
- Test flaky được theo dõi riêng, không tự động bỏ qua vô thời hạn.
- Runner có quyền tối thiểu và không chứa credential trong log.
- Hệ thống report có schema validation và lưu lịch sử.
- Có kiểm tra độc lập cho các gate quan trọng, tránh chỉ dựa vào một endpoint do chính ứng dụng kiểm soát.

### Chống false positive và false negative

False positive xảy ra khi hệ thống báo lỗi dù service vẫn hoạt động; false negative xảy ra khi gate báo đạt nhưng người dùng vẫn gặp lỗi. Để giảm:

- Dùng nhiều tín hiệu độc lập: health, synthetic, business metrics và dependency metrics.
- Kiểm tra response body hoặc side effect, không chỉ status code.
- So sánh theo baseline và cohort.
- Đặt đủ số mẫu trước khi tính tỷ lệ.
- Hiển thị metric freshness và missing data.
- Kiểm tra chính test runner và kết nối tới environment.
- Review lại threshold sau incident và sau thay đổi traffic pattern.

Không nên retry vô hạn để làm test cuối cùng thành công. Retry có thể che lỗi tạm thời hoặc tạo tải phụ; cần lưu mọi attempt và áp dụng quy tắc rõ ràng.

## 16. Bảo mật và quản lý bằng chứng

Verification report thường liên kết tới log, trace, test data, deployment metadata và thông tin vận hành. Đây có thể là dữ liệu nhạy cảm.

Cần:

- Chỉ lưu thông tin cần thiết để chứng minh kết quả.
- Redact token, password, personal data và payload nhạy cảm.
- Dùng quyền truy cập theo role cho report và evidence store.
- Ghi audit khi report được sửa, thay thế hoặc chấp nhận ngoại lệ.
- Dùng immutable artifact digest để tránh nhầm artifact cùng tag nhưng nội dung khác.
- Bảo vệ integrity của report bằng signature hoặc metadata nguồn tin cậy nếu yêu cầu.
- Đặt retention phù hợp với chính sách change management và audit.
- Không cho pipeline sửa kết quả của một test runner độc lập mà không lưu lịch sử.

Evidence reference nên là định danh ổn định hoặc URL nội bộ có quyền kiểm soát, không phải đường dẫn tạm thời trên runner. Nếu report được lưu ngoài pipeline, cần bảo đảm nó còn truy cập được trong thời gian audit yêu cầu.

## 17. Ví dụ end-to-end: xác minh và bàn giao một release

Một nhóm phát hành orders-api phiên bản 4.7.0 lên production. Thay đổi gồm thêm trường delivery_window, cập nhật logic tạo đơn và phát event OrderUpdated v2. Deployment dùng canary 5% rồi tăng dần.

Trước khi deploy, nhóm định nghĩa các gate:

- Tất cả replica mới phải chạy đúng artifact digest.
- Readiness và smoke test phải đạt.
- API create-order và read-order phải trả kết quả hợp lệ.
- Database schema đã expanded và tương thích với 4.6.2.
- Consumer cần xử lý OrderUpdated v2 đã được xác nhận tương thích.
- Error rate, p95 latency, payment/order success và consumer lag phải nằm trong ngưỡng đã duyệt.
- Có dashboard, runbook, rollback plan và owner nhận handoff.

Trình tự:

| Giai đoạn | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Deployment complete | Replica, image digest, config revision | Đúng phiên bản và đủ replica |
| Smoke | Health, read API, create test record | Các thao tác cơ bản thành công |
| Canary 5% | Error rate, p95, business success, dependency load | Không vượt stop threshold |
| Tăng traffic | Lặp kiểm tra theo từng checkpoint | Mỗi bước ổn định trước khi tăng |
| Async verification | Consumer lag, event deserialize, job completion | Message mới và cũ đều được xử lý |
| Observation window | SLI/SLO và business metrics | Không có suy giảm vượt policy |
| Handoff | Release report, dashboard, runbook, owner acknowledgement | Operations nhận đủ bối cảnh và follow-up |

Trong canary, smoke test đạt nhưng consumer lag tăng nhanh. Pipeline đánh dấu PASS WITH LIMITS hoặc BLOCKED theo ngưỡng đã định và không tăng traffic. Nhóm kiểm tra throughput consumer, database connection và event processing. Nếu lag vẫn trong ngưỡng phục hồi đã chấp nhận, có thể giữ canary và theo dõi; nếu vượt stop threshold, dừng mở rộng và xử lý.

Khi mọi gate đạt, pipeline tạo verification report gắn với release ID, artifact digest, metric snapshot và evidence reference. Handoff gửi summary cho service owner và on-call, bao gồm việc theo dõi consumer lag trong observation window tiếp theo. Người nhận xác nhận và follow-up được gán owner, deadline.

Nếu sau đó incident xuất hiện, incident record có thể truy ngược release, các check, ngưỡng và quyết định đã thực hiện. Kết quả điều tra được chuyển thành test hoặc gate mới cho các lần phát hành tiếp theo.

## 18. Checklist xác minh và chuyển giao sau triển khai

**Kế hoạch và định danh:**

- [ ] Verification plan được xác định trước khi deploy.
- [ ] Release ID, Change ID, artifact digest và source revision nhất quán.
- [ ] Environment, region, workload và compatibility window được ghi rõ.
- [ ] Required, advisory và manual checks được phân loại.
- [ ] Observation window và stop conditions đã được định nghĩa.

**Sau deployment:**

- [ ] Replica, worker, job và image digest đúng mong đợi.
- [ ] Startup, readiness và routing đã được xác minh.
- [ ] Smoke và functional checks bao phủ critical paths.
- [ ] Database schema, migration và data invariant được kiểm tra.
- [ ] Dependency, queue, consumer lag và tác vụ nền trong ngưỡng.
- [ ] Error rate, latency, throughput, saturation và business metrics được so sánh với baseline.
- [ ] Canary hoặc progressive rollout đã qua từng checkpoint.
- [ ] Metric có timestamp và freshness phù hợp.

**Kết quả và pipeline:**

- [ ] Report có trạng thái PASS/PASS WITH LIMITS/BLOCKED/FAIL/UNKNOWN.
- [ ] Mỗi check có status, timestamp, threshold và evidence reference.
- [ ] Report gắn đúng release ID và artifact digest.
- [ ] Pipeline không dùng report cũ hoặc report chưa hoàn tất.
- [ ] FAIL và UNKNOWN không bị tự động chuyển thành PASS.
- [ ] Quyết định continue, hold, rollback hoặc forward-fix được ghi rõ.

**Handoff và feedback:**

- [ ] Release summary và change impact được gửi đến đúng owner.
- [ ] Dashboard, alert, runbook và rollback instructions có thể truy cập.
- [ ] Known risks và follow-up có owner cùng deadline.
- [ ] Người nhận xác nhận khi policy yêu cầu.
- [ ] Evidence được lưu theo retention và access policy.
- [ ] Incident, false positive và feedback được đưa về backlog cải tiến CI/CD.

## 19. Kết nối xác minh sau triển khai với vòng đời CI/CD

Xác minh sau triển khai khép kín vòng lặp giữa việc đưa artifact vào môi trường và việc chấp nhận release để vận hành. Deployment completion xác nhận nền tảng đã áp dụng phiên bản; verification chứng minh các luồng kỹ thuật và nghiệp vụ hoạt động; handoff chuyển bằng chứng, giới hạn và trách nhiệm cho owner tiếp theo.

Kết quả nên được trả về pipeline theo contract máy đọc được, gắn với release ID và artifact digest. Pipeline dùng trạng thái cùng stop conditions để tiếp tục rollout, giữ canary, chặn release hoặc kích hoạt rollback/forward-fix. Hệ thống vận hành nhận cùng report để theo dõi, xử lý follow-up và truy nguyên khi có incident.

Khi verification plan được xác định trước, kiểm tra theo rủi ro, quan sát đủ lâu, lưu bằng chứng có thể truy xuất và truyền kết quả theo một contract ổn định, CI/CD không chỉ tự động triển khai mà còn có thể chứng minh phiên bản mới đã sẵn sàng cho vận hành và cải thiện chất lượng qua từng lần phát hành.
