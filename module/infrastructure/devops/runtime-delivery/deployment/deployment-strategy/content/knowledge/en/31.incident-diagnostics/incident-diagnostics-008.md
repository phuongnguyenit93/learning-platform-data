# Điều tra số liệu trung bình tốt nhưng một vùng hoặc tenant bị ảnh hưởng

Dashboard toàn hệ thống có thể hiển thị availability 99,95%, error rate thấp và latency trung bình ổn định trong khi một vùng địa lý hoặc một nhóm tenant đang gặp lỗi nghiêm trọng. Nguyên nhân là số liệu tổng hợp gộp nhiều nhóm có quy mô khác nhau: phần lớn request thành công có thể che khuất một cohort nhỏ nhưng quan trọng đang thất bại. Trong quá trình triển khai phiên bản mới, lỗi định tuyến, cấu hình theo vùng, feature flag theo tenant, data locality hoặc dependency riêng cũng có thể chỉ tác động tới một phân khúc.

Bài học này thuộc chương **Sự cố và chẩn đoán** của DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Người học sẽ điều tra khi chỉ một region hoặc tenant bị ảnh hưởng dù metric trung bình tốt, phân rã telemetry theo cohort, đối chiếu release và routing, xác định dependency/data locality, khoanh vùng blast radius, chọn hành động giảm tác động và xác minh kết quả sau khắc phục.

## 1. Vì sao số liệu trung bình có thể che giấu sự cố?

Metric tổng hợp trả lời câu hỏi về toàn hệ thống, nhưng không nhất thiết trả lời câu hỏi liệu mọi nhóm người dùng có trải nghiệm tương đương hay không. Một region lớn có thể hoạt động rất tốt và kéo trung bình toàn hệ thống lên, trong khi một region nhỏ bị lỗi gần như hoàn toàn.

Ví dụ:

| Region | Request | Request lỗi | Error rate |
| --- | ---: | ---: | ---: |
| ap-southeast-1 | 900.000 | 900 | 0,1% |
| ap-northeast-1 | 90.000 | 180 | 0,2% |
| eu-west-1 | 10.000 | 4.000 | 40% |
| **Toàn hệ thống** | **1.000.000** | **5.080** | **0,508%** |

Error rate toàn hệ thống khoảng 0,508%, có thể vẫn nằm dưới alert threshold 1%. Tuy nhiên, eu-west-1 có 40% request lỗi. Nếu tenant lớn hoặc giao dịch quan trọng tập trung tại region này, tác động kinh doanh có thể rất nghiêm trọng.

### Aggregation làm mất thông tin nào?

- Phân bố theo region, zone, tenant hoặc tenant tier.
- Khác biệt giữa route/API operation.
- Khác biệt giữa phiên bản ứng dụng.
- Khác biệt theo dependency, database shard hoặc cache cluster.
- Khác biệt giữa request mới và request retry.
- Tác động chỉ xuất hiện ở một loại dữ liệu, account configuration hoặc feature flag.
- Tail latency bị che khuất bởi latency trung bình.

Metric tổng vẫn hữu ích để biết phạm vi chung, nhưng phải có khả năng drill down theo các chiều phù hợp để phát hiện cohort bị ảnh hưởng.

## 2. Phân biệt mean, rate, percentile và sample size

Một dashboard có thể cho thấy nhiều số liệu “trung bình tốt” nhưng mỗi loại số liệu có ý nghĩa khác nhau.

| Số liệu | Nó trả lời câu hỏi nào? | Cạm bẫy khi đọc |
| --- | --- | --- |
| Mean latency | Thời gian trung bình của request là bao nhiêu? | Một số request rất chậm có thể bị che bởi nhiều request nhanh |
| p50 latency | Một nửa request nhanh hơn hoặc bằng mức nào? | Không thể hiện tail của nhóm còn lại |
| p95/p99 latency | Phần request chậm nhất có trải nghiệm ra sao? | Histogram/bucket và sample size phải đủ tốt |
| Error rate | Tỷ lệ request lỗi trong nhóm là bao nhiêu? | Mẫu nhỏ có thể dao động lớn; lỗi nghiệp vụ có thể không thành HTTP 5xx |
| Availability | Tỷ lệ thời gian hoặc request đáp ứng điều kiện availability? | Phụ thuộc định nghĩa SLI và cách tính |
| Throughput | Bao nhiêu request/operation được hoàn tất? | RPS cao không đồng nghĩa nghiệp vụ thành công |
| Sample count | Có bao nhiêu quan sát? | Không có count thì khó đánh giá độ tin cậy của tỷ lệ |

Không kết luận region khỏe chỉ từ mean latency. Cần xem p95/p99, error count, request count, timeout, business success và cửa sổ thời gian.

### Rate phải đi cùng denominator

Một error rate 50% từ 2 request khác với 50% từ 200.000 request. Khi báo cáo theo cohort, luôn hiển thị:

- Tổng số request/operation.
- Số request thành công.
- Số request lỗi.
- Error rate.
- Cửa sổ thời gian.
- Định nghĩa lỗi đang dùng.

Nếu cohort có mẫu nhỏ, đánh dấu mức tin cậy và tiếp tục thu thập dữ liệu. Không loại bỏ cohort nhỏ chỉ vì mẫu nhỏ; với tenant quan trọng, một vài request thất bại cũng có thể là tín hiệu cần điều tra.

## 3. Weighted average và Simpson's paradox

Khi tổng hợp latency hoặc error rate, cần tính theo đúng trọng số của từng quan sát. Trung bình đơn giản của các regional error rate không tương đương error rate toàn hệ thống.

Error rate tổng:

\[
R_{all} = \frac{\sum_i Errors_i}{\sum_i Requests_i}
\]

Tương đương weighted average:

\[
R_{all} = \sum_i \left(\frac{Requests_i}{Requests_{all}}\right) R_i
\]

Nếu lấy trung bình không trọng số của ba region trong ví dụ trước:

\[
\frac{0,1\% + 0,2\% + 40\%}{3} \approx 13,43\%
\]

Con số 13,43% không phản ánh error rate request thực tế của toàn hệ thống vì ba region có volume rất khác nhau. Ngược lại, weighted average 0,508% là đúng cho request tổng nhưng che khuất region có error rate 40%.

Đây là lý do phải giữ cả hai góc nhìn:

- Weighted aggregate để hiểu trải nghiệm của request toàn hệ thống.
- Segmented metric để phát hiện bất bình đẳng hoặc lỗi tập trung.

Simpson's paradox có thể xuất hiện khi xu hướng trong từng nhóm khác với xu hướng tổng hợp do phân bố mẫu giữa các nhóm thay đổi. Ví dụ, sau deploy traffic chuyển nhiều hơn sang region có latency thấp; mean toàn hệ thống giảm dù latency của một số route trong từng region tăng. Luôn so sánh cùng cohort và cùng loại traffic trước/sau release.

## 4. Chọn chiều phân rã phù hợp

Không cần gắn mọi label vào mọi metric. Hãy bắt đầu từ triệu chứng và phân rã theo những chiều có khả năng giải thích khác biệt.

### Các chiều thường hữu ích

| Chiều | Câu hỏi điều tra |
| --- | --- |
| Region | Lỗi tập trung ở vùng địa lý nào? |
| Availability zone | Chỉ một zone hoặc subnet bị ảnh hưởng? |
| Tenant/tenant tier | Một khách hàng hoặc nhóm khách hàng bị ảnh hưởng? |
| Route/API operation | Endpoint nào thất bại? |
| Application version | Lỗi có bắt đầu sau khi một version nhận traffic? |
| Config revision | Một cấu hình theo vùng/tenant có khác biệt? |
| Feature flag | Cohort bật feature mới có lỗi không? |
| Database shard/cluster | Lỗi tập trung theo nơi lưu dữ liệu? |
| Cache/broker/dependency | Một dependency cụ thể có lỗi hoặc quá tải? |
| Client type/SDK version | Một loại client gửi request không tương thích? |
| Request class | Upload, read, write, batch hay background job? |

### Phân rã theo thứ tự

Một trình tự thực tế:

1. Region hoặc zone để xác định phạm vi địa lý.
2. Route/operation để xác định chức năng bị lỗi.
3. Version/config revision để liên kết với release.
4. Dependency/shard để tìm bottleneck.
5. Tenant tier/cohort để xác định phạm vi khách hàng.
6. Request trace cụ thể để tái dựng một trường hợp lỗi.

Nếu triệu chứng bắt đầu từ một tenant, có thể đảo thứ tự: tenant → route → region → version/config → dependency.

## 5. Bảo vệ privacy và cardinality khi phân rã theo tenant

Tenant ID có thể có cardinality rất cao và có thể là dữ liệu nhạy cảm. Không nên đưa raw tenant ID vào label metric Prometheus cho mọi request nếu số tenant lớn. Điều này làm tăng series, chi phí memory và query, đồng thời có thể để lộ thông tin khách hàng.

Các lựa chọn:

- Dùng tenant tier, tenant class hoặc cohort đã được phê duyệt làm metric label.
- Dùng region, plan, shard group hoặc routing class.
- Ghi tenant reference đã pseudonymize trong structured logs/traces có access control.
- Dùng exemplars hoặc trace link để đi từ metric aggregate tới request cụ thể.
- Truy vấn tenant cụ thể qua hệ thống analytics/log search được bảo vệ.
- Giới hạn retention và quyền truy cập theo data classification.

Không băm tenant ID rồi mặc định coi đó là dữ liệu vô danh. Hash ổn định vẫn có thể liên kết hoạt động của cùng tenant và có thể bị đối chiếu ngược nếu không gian ID dễ đoán. Áp dụng chính sách privacy của tổ chức.

### Metric và trace có vai trò khác nhau

- Metric cho biết xu hướng và tỷ lệ ở quy mô lớn.
- Log cho biết sự kiện cụ thể và context.
- Trace nối các bước xử lý qua nhiều service.
- Business event cho biết nghiệp vụ thực sự thành công hay thất bại.

Không đưa toàn bộ payload hoặc PII vào metric label. Dùng trace/log có kiểm soát để điều tra một tenant cụ thể.

## 6. Quy trình điều tra khi dashboard tổng thể vẫn xanh

Một quy trình có thể lặp lại:

~~~text
Alert / customer report
          |
          v
Confirm symptom and time window
          |
          v
Segment by region / tenant / route
          |
          v
Compare counts, rates and percentiles
          |
          v
Correlate release / config / routing
          |
          v
Inspect traces and dependencies
          |
          v
Identify affected cohort and blast radius
          |
          v
Contain impact / pause promotion / rollback
          |
          v
Verify business recovery by cohort
          |
          v
Record evidence and follow-up
~~~

### Bước 1 — Xác nhận triệu chứng

Ghi nhận:

- Ai báo lỗi: monitoring, support, customer hay internal operator.
- Tenant/region/route nào được nêu.
- Thời điểm bắt đầu và thời điểm gần nhất còn hoạt động bình thường.
- Hành động người dùng đang cố thực hiện.
- Error code/message hoặc business outcome.
- Tần suất và tỷ lệ request bị ảnh hưởng.
- Có ảnh hưởng tới ghi dữ liệu, thanh toán hoặc side effect không.

Phân biệt “không thể truy cập”, “chậm”, “một thao tác lỗi” và “dữ liệu sai”. Đây là các triệu chứng khác nhau, cần bằng chứng khác nhau.

### Bước 2 — Xác định blast radius

Xác định:

- Tất cả tenant hay chỉ một tenant/cohort?
- Một region, một zone hay một shard?
- Một route hay mọi API?
- Một version hay mọi version?
- Request mới, request retry hay background job?
- Chỉ read hay cả write?
- Có dữ liệu bị sai hoặc side effect lặp không?

Không thu hẹp phạm vi quá sớm dựa trên một ticket. Dùng telemetry để kiểm tra liệu các tenant khác trong cùng region hoặc cùng dependency có gặp triệu chứng tương tự.

### Bước 3 — So sánh cohort với baseline

Chọn baseline cùng giờ/ngày hoặc cùng traffic pattern nếu có seasonality. So sánh:

- Error count/rate.
- p50/p95/p99 latency.
- Request volume và business completion.
- Retry/timeout.
- Dependency latency/error.
- Capacity/saturation.
- Version/config/route.

So sánh cùng route và request class để tránh traffic mix khác nhau làm kết luận sai.

## 7. Xác định thời điểm bắt đầu và tương quan với deployment

Incident chỉ xảy ra ở một region hoặc tenant có thể liên quan đến một rollout phân phối không đồng đều.

Đối chiếu timeline:

- Release start/end.
- Thời điểm candidate bắt đầu nhận traffic.
- Traffic weight theo region/cohort.
- Image digest hoặc function version.
- Config/secret revision.
- Feature flag activation.
- Database migration hoặc index change.
- DNS/load balancer/service discovery update.
- Autoscaling event và node replacement.

### Những câu hỏi cần đặt ra

1. Cohort lỗi có nhận phiên bản mới sớm hơn các cohort khác không?
2. Region đó có route tới một candidate pool riêng không?
3. Tenant đó có bật feature flag mới hoặc cấu hình riêng không?
4. Một số instance có config revision khác với phần còn lại?
5. Lỗi có bắt đầu đúng lúc traffic weight tăng?
6. Release đã được promote toàn bộ hay vẫn đang Canary?
7. Có một batch/zone bị thiếu readiness hoặc chạy image cũ?
8. Rollback đã thực sự chuyển request của cohort đó về version ổn định chưa?

### Không giả định correlation là causation

Nếu lỗi xuất hiện sau deploy, release là giả thuyết mạnh nhưng chưa phải bằng chứng. Cần kiểm tra dependency, traffic pattern, data issue, quota, network và thay đổi bên ngoài. Trong lúc điều tra, có thể pause promotion để giữ blast radius ổn định.

## 8. Điều tra routing và traffic distribution

Một region hoặc tenant có thể bị ảnh hưởng vì request được gửi tới backend khác với dự kiến:

- Geo-DNS hoặc global load balancer chọn sai region.
- Weighted routing không áp dụng đồng nhất.
- Sticky session giữ một cohort trên backend cũ/lỗi.
- Tenant affinity hoặc shard routing bị lệch.
- Service discovery cache chưa cập nhật.
- Một proxy/edge node vẫn dùng config revision cũ.
- Retry policy chuyển request sang region khác nhưng session/state không tương thích.

### Kiểm tra route thực tế

Đối chiếu:

- Client resolver/DNS result.
- Edge/gateway region và backend target.
- Request log có backend instance/version.
- Service mesh route/cluster/endpoint.
- Tenant-to-region mapping.
- Database shard/partition mapping.
- Retry/failover history.

Đừng chỉ đọc desired routing configuration. Cần xác minh request thực tế đã đi qua backend nào.

### Ví dụ route log

~~~json
{
  "timestamp": "2026-11-30T09:15:24Z",
  "request_id": "req-7812",
  "region": "eu-west-1",
  "route": "POST /v1/orders",
  "tenant_cohort": "enterprise",
  "release_id": "checkout-2026-11-30.2",
  "application_version": "v5.2.1",
  "config_revision": "R42",
  "backend_pool": "checkout-green",
  "status_code": 503,
  "duration_ms": 2400
}
~~~

Ví dụ dùng tenant cohort thay raw tenant ID. Request ID chỉ nên xuất hiện trong log/trace có access control, không dùng làm metric label.

## 9. Điều tra khác biệt cấu hình theo region và tenant

Một artifact giống nhau không bảo đảm runtime giống nhau. Cấu hình có thể thay đổi theo:

- Region/zone.
- Tenant tier hoặc tenant-specific override.
- Environment/cluster.
- Secret/certificate revision.
- Feature flag.
- Endpoint của dependency.
- Quota/rate limit.
- Timezone/locale/currency.
- Network route/firewall.

### Configuration drift

Kiểm tra desired revision và observed revision:

| Thành phần | Cần đối chiếu |
| --- | --- |
| Application image | Digest thực tế so với release record |
| Config | Revision và hash của non-secret config |
| Secret | Version reference và trạng thái mount/load |
| Feature flag | Giá trị theo region/tenant/cohort và thời điểm đổi |
| Certificate | Issuer, expiry, chain và trust store |
| Endpoint | Host/region/port của dependency |
| Quota | Limit thực tế theo account/region/tenant |
| Runtime | OS/runtime/library và startup flags |

Không dump secret để so sánh. So sánh secret version/reference, metadata và kết quả xác thực truy cập. Nếu cần kiểm tra nội dung, dùng quy trình security được phê duyệt.

### Feature flag chỉ bật cho một tenant

Nếu một tenant là cohort thử nghiệm, kiểm tra:

- Flag key và revision.
- Rule evaluation context.
- Tenant allowlist/segment.
- Percentage rollout salt/consistent hashing.
- Thời điểm flag đổi.
- Flag cache TTL/refresh.
- Fallback khi flag service unavailable.

Một flag có thể bật cho đúng tenant nhưng rule phụ thuộc region/plan khiến một số request đánh giá khác nhau. Ghi kết quả evaluation an toàn trong trace để tái dựng quyết định.

## 10. Điều tra dependency và data locality

Một region có thể chạy application khỏe nhưng dependency gần đó lỗi hoặc chậm:

- Database primary/replica tại region.
- Cross-region database call.
- Cache cluster hoặc Redis shard.
- Queue/broker partition.
- Object storage endpoint.
- DNS resolver hoặc certificate authority path.
- External payment/identity API.
- Network peering, NAT, firewall hoặc service mesh egress.

### Kiểm tra latency theo hop

Phân rã thời gian request:

\[
T_{total} = T_{edge} + T_{app} + T_{db} + T_{cache} + T_{external} + T_{queue}
\]

Đây là mô hình khái niệm; các khoảng thời gian có thể chồng lấp khi xử lý song song. Dùng distributed trace để xem span thực tế, không cộng máy móc các span song song.

### Các dấu hiệu theo dependency

| Triệu chứng | Hướng điều tra |
| --- | --- |
| App latency cao, DB span cao | Connection pool, query plan, lock, replica lag |
| App latency cao, external span cao | Rate limit, timeout, route/endpoint, provider incident |
| Cache miss tăng riêng region | Cache cold, key version, eviction hoặc cluster lỗi |
| Queue age tăng riêng cohort | Consumer lag, partition skew, poison message |
| TLS handshake lỗi | Certificate, trust chain, clock skew, SNI |
| Chỉ write lỗi | Primary routing, permission, schema constraint, transaction |
| Chỉ read lỗi | Replica lag, stale cache, read routing |
| Cross-region latency tăng | Data locality, routing và replication path |

### Tenant-to-shard skew

Một tenant lớn có thể tập trung dữ liệu trên một shard hoặc partition. Khi tenant đó tăng tải, shard riêng có thể quá tải trong khi database cluster trung bình vẫn khỏe. Kiểm tra:

- Request/operation count theo shard.
- CPU/IOPS/connection/lock theo shard.
- Data size và hot key.
- Query latency theo tenant cohort.
- Partition/consumer lag.
- Rebalancing hoặc migration gần đây.

Không chuyển tenant sang shard khác khi chưa hiểu consistency, migration và routing semantics. Hành động đó có thể gây split-brain hoặc dữ liệu không đồng nhất.

## 11. Điều tra latency tail và error theo cohort

Mean latency tốt không chứng minh tail latency tốt. Nếu chỉ một tenant gặp query chậm, p99 toàn hệ thống có thể không thay đổi đáng kể.

Ví dụ:

| Cohort | Request | p50 | p95 | p99 |
| --- | ---: | ---: | ---: | ---: |
| General tenants | 990.000 | 80 ms | 180 ms | 350 ms |
| Tenant cohort X | 10.000 | 120 ms | 4.000 ms | 8.000 ms |

Nếu metric tổng được tính từ toàn bộ request, 1% tenant cohort X có thể không đủ ảnh hưởng rõ lên p99 toàn hệ thống tùy cách tổng hợp và phân bố. Nhưng đối với tenant X, p95/p99 đã vượt ngưỡng nghiêm trọng.

### Histogram aggregation

Để tính percentile đúng trên nhiều instance, cần aggregate histogram buckets rồi mới tính quantile; không lấy trung bình các p95 instance. Ví dụ PromQL với histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, region, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Để xem request rate theo region:

~~~promql
sum by (region) (
  rate(http_requests_total[5m])
)
~~~

Để xem error ratio theo region:

~~~promql
sum by (region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (region) (
  rate(http_requests_total[5m])
)
~~~

Tên metric/label chỉ là ví dụ. Cần xác minh instrumentation hiện tại, status semantics và cách xử lý zero denominator. Với tenant cụ thể, ưu tiên log/trace analytics hoặc cohort đã được phê duyệt thay raw tenant ID làm label metric.

## 12. Business metric có thể phát hiện lỗi mà HTTP metric bỏ sót

Một API có thể trả HTTP 200 nhưng nghiệp vụ không hoàn tất:

- Đơn hàng tạo nhưng không có payment intent.
- Payment authorization thành công nhưng order state không cập nhật.
- File upload trả accepted nhưng object chưa finalize.
- User đăng nhập thành công nhưng không đọc được profile.
- Event được ack nhưng downstream consumer chưa xử lý.

Vì vậy, cần xác định business SLI:

- Checkout completion rate.
- Payment authorization/capture success.
- Order state transition success.
- Login/session establishment success.
- Data read/write correctness.
- Job completion rate.
- Notification delivery/acknowledgement.

### Định nghĩa numerator và denominator

Ví dụ checkout completion rate:

\[
CheckoutSuccessRate =
\frac{CompletedOrders}{ValidCheckoutAttempts}
\]

Không dùng tổng số HTTP request làm denominator nếu một checkout có nhiều request. Định nghĩa một business attempt duy nhất và cách loại bỏ test/cancelled flow.

### Đối chiếu dữ liệu

Khi nghi ngờ lỗi ghi dữ liệu:

1. Chọn một số business operation ID có thể truy vết an toàn.
2. Kiểm tra trạng thái ở service nguồn và dependency.
3. Đối chiếu event/outbox/queue.
4. Xác định operation đã commit, pending hay không rõ kết quả.
5. Tránh chạy lại thao tác tạo side effect khi chưa xác minh.
6. Ghi reconciliation result và owner.

## 13. Correlate deployment strategy với phân khúc lỗi

Các chiến lược triển khai tạo ra những kiểu phân bố version khác nhau. Điều tra cần hiểu strategy đang dùng.

| Strategy | Mẫu lỗi theo cohort có thể gặp | Bằng chứng cần đối chiếu |
| --- | --- | --- |
| Recreate | Region được restart vào thời điểm khác, hoặc một pool chưa phục hồi | Restart timeline, readiness, routing và startup |
| Rolling Update | Một số Pod/zone đã lên version mới, số khác còn version cũ | Pod/instance version, batch timeline, readiness và error theo version |
| Blue-Green | Một region/route chuyển sang Green nhưng region khác còn Blue | Backend pool, listener rule, traffic convergence và Green health |
| Canary | Chỉ cohort/tenant/region được chọn nhận candidate | Cohort rule, traffic weight thực tế, sample size và candidate metrics |

### Rolling Update: version skew

Trong rollout, Pod cũ và mới có thể cùng phục vụ. Nếu lỗi chỉ xuất hiện ở request đi qua Pod mới, phân rã theo image digest/version. Nếu lỗi chỉ xuất hiện khi request đi qua cả hai version trong cùng workflow, kiểm tra schema/API/session compatibility.

### Blue-Green: route lệch giữa vùng

Một global router có thể chuyển region A sang Green nhưng region B vẫn tới Blue. Nếu hai version ghi shared state khác nhau, lỗi có thể chỉ xảy ra khi user chuyển vùng hoặc request retry qua region khác.

### Canary: cohort rule sai

Canary có thể nhắm tenant tier, region hoặc percentage hash. Kiểm tra cohort membership thực tế và traffic share; không chỉ đọc cấu hình rule. Một lỗi hash/salt hoặc cache flag có thể làm tenant ngoài cohort cũng nhận candidate.

## 14. Dùng distributed tracing để tìm điểm khác biệt

Trace giúp nối request từ edge qua gateway, service, database và dependency. Khi điều tra region/tenant, cần giữ các thuộc tính an toàn để phân nhóm:

- region và availability zone.
- service name và route.
- release ID/application version.
- config revision.
- backend pool hoặc target group.
- tenant cohort hoặc pseudonymous reference khi được phép.
- dependency name và region.
- error type/status.
- retry attempt.

### Trace nên trả lời

1. Request được nhận ở edge/region nào?
2. Router chọn backend pool nào?
3. Backend instance chạy version/config nào?
4. Span nào chiếm nhiều thời gian?
5. Dependency nào trả lỗi?
6. Có retry hoặc failover sang region khác không?
7. Business operation đã commit chưa?

### Trace sampling

Head-based sampling có thể bỏ qua request lỗi nếu tỷ lệ sampling thấp. Tail-based sampling có thể ưu tiên giữ trace lỗi/chậm nhưng cần pipeline và capacity phù hợp. Trong incident, có thể tăng sampling có kiểm soát cho cohort/route bị ảnh hưởng theo policy, tránh bật trace toàn bộ payload nhạy cảm.

Không giả định trace thiếu đồng nghĩa request không xảy ra. Dùng request count, log, gateway metrics và business record để kiểm tra sampling gap.

## 15. Khoanh vùng bằng so sánh đối chứng

Chọn cohort bị ảnh hưởng và một cohort tương tự đang hoạt động tốt. So sánh cùng route, cùng khoảng thời gian và mức tải gần nhau.

Ví dụ:

| Thuộc tính | Cohort lỗi | Cohort đối chứng |
| --- | --- | --- |
| Region | eu-west-1 | ap-southeast-1 |
| Route | POST /orders | POST /orders |
| App version | v5.2.1 | v5.2.1 |
| Config revision | R42 | R42 |
| Feature flag | checkout-v2 on | checkout-v2 on |
| DB shard | shard-17 | shard-03 |
| Error rate | 35% | 0,2% |
| DB p95 | 2.8 s | 90 ms |

Trong ví dụ, cùng version/config/route nhưng shard khác nhau và DB latency chênh lớn. Đây là bằng chứng hướng điều tra tới data locality/shard, nhưng vẫn cần kiểm tra query mix, tenant size, lock và load.

### Chọn đối chứng phù hợp

- Cùng route và request class.
- Cùng version/config nếu đang kiểm tra region.
- Cùng region nhưng tenant khác nếu đang kiểm tra tenant-specific issue.
- Cùng tenant nhưng region/backend khác nếu đang kiểm tra locality/routing.
- Cùng thời điểm hoặc traffic window tương đương.

Không so sánh hai cohort khác hoàn toàn về traffic mix rồi kết luận nguyên nhân từ một metric.

## 16. Quyết định containment theo blast radius

Trong incident, ưu tiên giảm tác động và giữ dữ liệu an toàn trước khi tìm root cause đầy đủ.

Các hành động có thể cân nhắc:

- Pause traffic ramp hoặc promotion.
- Tắt feature flag bị nghi ngờ cho cohort cụ thể.
- Chuyển traffic khỏi region/zone lỗi nếu failover path đã được kiểm chứng.
- Route tenant về pool ổn định nếu session/data compatibility cho phép.
- Giảm concurrency để bảo vệ shared dependency.
- Tạm dừng consumer/job gây lỗi hoặc retry storm.
- Tăng capacity cho shard/dependency nếu thiếu tài nguyên đã được xác nhận.
- Rollback version/config nếu bằng chứng cho thấy regression và rollback an toàn.
- Bật maintenance/read-only mode nếu nguy cơ ghi sai dữ liệu cao.

### Chọn hành động theo loại lỗi

| Bằng chứng | Hành động ban đầu có thể phù hợp |
| --- | --- |
| Candidate lỗi riêng, stable khỏe | Pause/rollback candidate theo cohort |
| Một region dependency quá tải | Giảm traffic, failover có kiểm soát hoặc scale dependency |
| Tenant config sai | Khôi phục config revision/flag cho tenant và xác minh |
| Database shard lỗi | Bảo vệ write, xử lý shard theo runbook data platform |
| Routing lệch | Sửa route/endpoint và xác minh traffic thực tế |
| Data correctness không rõ | Ngăn retry/side effect gây thêm lỗi, reconciliation trước |
| Network partition | Giữ consistency policy, tránh split-brain và failover mù |

Không chuyển traffic sang region khác chỉ vì region đó có metric xanh. Kiểm tra capacity, data replication lag, session affinity, write ownership và khả năng xử lý dữ liệu trước failover.

## 17. Rollback theo cohort và giới hạn của rollback

Rollback có thể là:

- Chuyển traffic một cohort về version ổn định.
- Đổi alias/route cho một region.
- Revert config/feature flag của tenant.
- Roll back toàn bộ release.
- Roll-forward một bản sửa tương thích.

Trước khi rollback, kiểm tra:

- Version cũ có đọc được state do version mới ghi không?
- Schema migration có backward compatible không?
- Event mới đã phát tới queue/consumer cũ chưa?
- Session/token/cache format có tương thích không?
- Side effect payment/email/shipment đã xảy ra chưa?
- Traffic có còn tới candidate qua connection cũ hoặc cache route không?

Nếu chỉ một tenant bị ảnh hưởng, rollback toàn bộ có thể tạo rủi ro không cần thiết cho các cohort khỏe. Nhưng rollback riêng tenant cũng cần route/feature flag có thể kiểm soát và không làm vỡ shared state.

### Sau rollback

1. Xác minh traffic thực tế về version/config mục tiêu.
2. Theo dõi error/latency/business metric riêng cohort.
3. Kiểm tra request in-flight và retry.
4. Đối soát dữ liệu/side effect.
5. Giữ telemetry và evidence của candidate để điều tra.
6. Không xóa candidate/config record trước khi hoàn tất incident review.

## 18. Các truy vấn metric minh họa

Các ví dụ sau dùng Prometheus-style metric. Tên metric/label cần thay bằng schema thực tế của hệ thống.

### Error rate theo region

~~~promql
sum by (region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (region) (
  rate(http_requests_total[5m])
)
~~~

### Error count và request count theo region

~~~promql
sum by (region) (
  increase(http_requests_total{status=~"5.."}[15m])
)
~~~

~~~promql
sum by (region) (
  increase(http_requests_total[15m])
)
~~~

### p95 latency theo region và route

~~~promql
histogram_quantile(
  0.95,
  sum by (le, region, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

### Request rate theo application version

~~~promql
sum by (region, application_version) (
  rate(http_requests_total[5m])
)
~~~

### Candidate error ratio

~~~promql
sum(
  rate(http_requests_total{release_track="candidate",status=~"5.."}[5m])
)
/
sum(
  rate(http_requests_total{release_track="candidate"}[5m])
)
~~~

Nếu denominator bằng 0, query có thể trả NaN hoặc không có series. Dashboard cần thể hiện “không có mẫu” thay vì hiển thị 0% lỗi.

### Lưu ý về label

Label như region, route, application_version và release_track thường có cardinality có thể kiểm soát. Raw tenant ID, request ID, user ID hoặc order ID có thể tạo cardinality rất lớn. Dùng logs/traces/analytics có kiểm soát cho truy vấn tenant cụ thể.

## 19. Truy vấn dữ liệu nghiệp vụ để kiểm tra cohort

Metric HTTP có thể tốt trong khi nghiệp vụ thất bại. Có thể dùng bảng aggregate/warehouse để tính completion rate theo region/tenant cohort.

~~~sql
SELECT
    region,
    tenant_tier,
    COUNT(*) AS attempts,
    SUM(CASE WHEN status = 'COMPLETED' THEN 1 ELSE 0 END) AS completed,
    SUM(CASE WHEN status = 'FAILED' THEN 1 ELSE 0 END) AS failed,
    1.0 * SUM(CASE WHEN status = 'COMPLETED' THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0) AS completion_rate
FROM checkout_attempts
WHERE created_at >= :window_start
  AND created_at < :window_end
GROUP BY region, tenant_tier
ORDER BY completion_rate ASC;
~~~

Truy vấn chỉ là ví dụ; cần xác định trạng thái hợp lệ, loại bỏ test data và bảo đảm mỗi business attempt chỉ được đếm một lần. Không chạy query phân tích nặng trực tiếp trên primary production database trong incident nếu có thể làm tăng tải; ưu tiên replica/warehouse hoặc query có giới hạn.

## 20. Dashboard cho sự cố theo region/tenant

Một dashboard hữu ích nên có các hàng:

### Hàng 1 — Tổng quan

- Overall availability/error rate.
- Overall p50/p95/p99 latency.
- Request count và business completion.
- Active incident và deployment annotation.

### Hàng 2 — Phân rã region/zone

- Error rate và error count theo region.
- p95/p99 theo region.
- Traffic share và routing destination.
- Healthy instance/Pod theo zone.
- Dependency health và cross-region latency.

### Hàng 3 — Phân rã release

- Request rate theo version/release track.
- Candidate/stable error và latency.
- Config revision/feature flag.
- Rollout batch, traffic weight và promotion event.
- Autoscaling desired/Ready/serving capacity.

### Hàng 4 — Dependency và business

- Database shard latency/connection/lock.
- Cache hit ratio và error.
- Queue lag/oldest age/DLQ.
- External API rate limit/latency.
- Business completion theo cohort.
- Data reconciliation exceptions.

### Hàng 5 — Điều tra chi tiết

- Trace links cho lỗi/chậm.
- Structured logs theo request ID.
- Tenant cohort lookup có access control.
- Recent config/routing changes.
- Incident timeline và operator actions.

## 21. Ví dụ điều tra: một region lỗi sau Canary

**Tình huống:** Checkout API v5 nhận 10% traffic Canary. Dashboard tổng thể báo error rate 0,4%, p95 180 ms và không có alert. Support báo khách hàng ở eu-west-1 không tạo được đơn; business completion rate của region giảm mạnh.

### Quan sát ban đầu

| Metric | Toàn hệ thống | eu-west-1 |
| --- | ---: | ---: |
| Request rate | 20.000 req/s | 400 req/s |
| Error rate | 0,4% | 28% |
| p95 latency | 180 ms | 2.400 ms |
| Checkout completion | 98,8% | 61% |

### Điều tra

1. Phân rã theo region xác nhận lỗi tập trung ở eu-west-1.
2. Phân rã theo version cho thấy request v5 ở region này có error cao hơn v4.
3. Trace cho thấy span Pricing Service bình thường, nhưng DB lookup tăng từ 40 ms lên 1,8 giây.
4. Kiểm tra routing cho thấy tenant enterprise trong region dùng shard-17.
5. Metric shard-17 cho thấy connection pool gần max và lock wait tăng sau một index migration.
6. Các region khác dùng shard khác nên không bị ảnh hưởng.

### Containment

1. Pause Canary promotion để không mở rộng blast radius.
2. Giảm candidate traffic tại eu-west-1 nếu routing cho phép.
3. Bảo vệ shard-17 khỏi query/retry storm.
4. Kiểm tra migration/index và áp dụng runbook database.
5. Chỉ route về v4 nếu schema/state vẫn tương thích.

### Xác minh

- Error rate và p95/p99 theo region trở về ngưỡng.
- Checkout completion được xác nhận qua business record.
- Queue/retry không còn backlog bất thường.
- Không có order/payment duplicate.
- Các region khác không bị ảnh hưởng bởi biện pháp khắc phục.

Ví dụ này cho thấy lỗi được kích hoạt sau Canary nhưng nguyên nhân trực tiếp có thể nằm ở data locality hoặc database capacity. Không nên chỉ rollback code mà bỏ qua trạng thái dependency.

## 22. Ví dụ điều tra: một tenant bị lỗi do cấu hình riêng

**Tình huống:** Chỉ tenant enterprise T-204 không thể xuất báo cáo sau release. Dashboard theo region, service và route vẫn bình thường.

### Hướng điều tra

1. Dùng log/trace có quyền truy cập để xác định tenant reference và request ID.
2. Xác nhận route export và region.
3. Đối chiếu application version với tenant hoạt động tốt.
4. Kiểm tra feature flag và config override của tenant.
5. Kiểm tra permission, quota và storage prefix.
6. Xem trace để xác định lỗi ở authorization, query hay object storage.
7. Kiểm tra dữ liệu/permission của tenant không bị thay đổi ngoài dự kiến.

### Khả năng phát hiện

- Tenant có flag mới bật sớm.
- Config override thiếu storage region.
- Role mapping không có permission mới.
- Tenant vượt quota export.
- Object storage policy chỉ sai với prefix của tenant.

### Khắc phục

- Khôi phục config/flag revision nếu có regression.
- Sửa permission/quota theo owner và approval.
- Chạy lại export bằng operation ID idempotent.
- Xác minh file và quyền truy cập đầu ra.
- Theo dõi tenant cohort sau fix.

Không mở rộng quyền hoặc bỏ kiểm tra authorization chỉ để làm export chạy lại. Cần sửa policy đúng scope và ghi evidence.

## 23. Phân biệt lỗi regional, tenant-specific và global

| Loại sự cố | Dấu hiệu | Hướng ưu tiên |
| --- | --- | --- |
| Global | Nhiều region/tenant cùng lỗi | Shared dependency, global release, identity/control plane |
| Regional | Nhiều tenant trong một region lỗi | Network, region capacity, regional dependency, route |
| Zone-specific | Một AZ/subnet/node pool lỗi | Infrastructure, network path, scheduler |
| Tenant-specific | Một tenant hoặc nhóm nhỏ lỗi ở nhiều route | Config, permission, quota, data/shard, feature flag |
| Route-specific | Một API operation lỗi ở nhiều cohort | Code path, schema, dependency riêng của route |
| Version-specific | Request tới candidate lỗi hơn stable | Artifact, config, compatibility, runtime |
| Interaction-specific | Chỉ một tổ hợp tenant + region + version lỗi | Cohort rule, routing, data locality và config intersection |

Một sự cố có thể thuộc nhiều nhóm. Ví dụ chỉ một tenant trong một region trên candidate version gặp lỗi; phân rã một chiều có thể không phát hiện. Khi cần, dùng bảng chéo region × version × route hoặc tenant cohort × region × feature flag.

## 24. Thiết kế alert để không bỏ sót cohort nhỏ

Alert chỉ dựa vào overall error rate có thể không phát hiện lỗi cục bộ. Kết hợp:

- Overall SLO alert.
- Region-level error/latency alert.
- Critical route-level business alert.
- Tenant tier/cohort alert.
- Candidate-vs-stable regression alert.
- Dependency/shard saturation alert.
- Minimum traffic/sample threshold.
- No-data alert cho cohort quan trọng.

### Tránh alert noise

Một cohort có traffic thấp có thể tạo tỷ lệ dao động lớn. Dùng:

- Minimum request count trong cửa sổ.
- Error count tuyệt đối cùng error ratio.
- Multi-window burn rate cho SLO.
- Điều kiện kéo dài đủ lâu.
- Critical business event alert không phụ thuộc volume.
- Synthetic probe cho region/route quan trọng.

Không đặt minimum sample quá cao khiến tenant ít traffic không bao giờ được cảnh báo. Có thể dùng synthetic check hoặc business-specific alert cho cohort đó.

### Alert không thay thế điều tra

Alert chỉ phát hiện tín hiệu. Runbook cần chỉ rõ dashboard, chiều phân rã, owner dependency, hành động containment và điều kiện rollback. Alert không nên tự động failover region hoặc rollback toàn bộ nếu chưa có safety guard.

## 25. Runbook điều tra số liệu tổng tốt nhưng cohort lỗi

### Triage ban đầu

1. Ghi incident ID, người báo, thời điểm và triệu chứng.
2. Xác định region/tenant/route và business operation.
3. Ghi overall metrics và cohort metrics cùng sample count.
4. Xác định read/write, latency/error/data correctness.
5. Đánh giá có side effect hoặc data corruption không.

### Phân rã và tương quan

1. Phân rã theo region/zone.
2. Phân rã theo route và request class.
3. Phân rã theo application version/release track.
4. So sánh config revision và feature flag.
5. Kiểm tra route/backend thực tế.
6. Kiểm tra database shard/cache/queue/external dependency.
7. Dùng trace/log để xác minh một số request lỗi.
8. So sánh với cohort đối chứng tương đương.

### Containment

1. Pause traffic ramp/promotion nếu candidate liên quan.
2. Chọn cohort nhỏ nhất có thể khoanh vùng an toàn.
3. Giảm hoặc chuyển traffic theo runbook đã kiểm thử.
4. Bảo vệ shared dependency và dữ liệu.
5. Tránh retry/replay mù khi kết quả side effect chưa rõ.
6. Thông báo service/dependency owner theo incident process.

### Recovery verification

1. Kiểm tra error/latency theo cohort.
2. Kiểm tra business completion và data correctness.
3. Kiểm tra queue lag, retry, duplicate và reconciliation.
4. Xác minh routing/version/config thực tế.
5. Kiểm tra các cohort khác không bị ảnh hưởng.
6. Duy trì quan sát trong soak window.
7. Ghi thời điểm phục hồi và evidence.

### Sau incident

1. Ghi root cause và contributing factors.
2. Ghi vì sao aggregate alert/dashboard không phát hiện.
3. Bổ sung segmentation/SLI/alert còn thiếu.
4. Bổ sung test theo region/tenant/route.
5. Kiểm tra deployment gate và rollout strategy.
6. Giao remediation owner và deadline.
7. Cập nhật runbook và diễn tập lại.

## 26. Những sai lầm thường gặp khi điều tra

| Sai lầm | Hệ quả | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ nhìn overall mean | Bỏ sót cohort lỗi | Xem rate, count, percentiles theo segment |
| Lấy trung bình các regional rate không trọng số | Sai lệch tỷ lệ toàn hệ thống | Tính tổng errors/tổng requests và giữ breakdown |
| So sánh p95 của từng instance bằng phép average | Percentile sai | Aggregate histogram bucket rồi tính quantile |
| Không hiển thị sample count | Diễn giải sai cohort ít traffic | Hiển thị numerator/denominator và sample size |
| Dùng raw tenant ID làm metric label | Cardinality cao và privacy risk | Cohort label; tenant lookup qua logs/traces có kiểm soát |
| Chỉ đọc desired route config | Không biết request thực tế đi đâu | Đối chiếu gateway/backend log và trace |
| Cho rằng deploy là root cause duy nhất | Bỏ sót dependency/data locality | Dùng timeline và đối chứng |
| Rollback toàn hệ thống quá sớm | Tăng blast radius và rủi ro cho cohort khỏe | Pause promotion, khoanh vùng và rollback có kiểm soát |
| Failover region mù quáng | Split-brain, stale data hoặc quá tải region đích | Kiểm tra replication, write ownership và capacity |
| Retry/replay khi side effect chưa rõ | Duplicate payment/order/event | Idempotency và reconciliation trước |
| Chỉ kiểm tra HTTP 5xx | Bỏ sót business failure | Đo business SLI và data correctness |
| Kết thúc incident khi dashboard tổng xanh | Cohort vẫn có thể lỗi | Xác minh recovery theo cohort bị ảnh hưởng |

## 27. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Giải thích vì sao aggregate metric tốt có thể che khuất lỗi regional/tenant.
2. Phân biệt mean, rate, percentile, sample count và weighted average.
3. Phân rã telemetry theo region, zone, route, version và dependency.
4. Điều tra tenant-specific issue mà không tạo metric cardinality/privacy risk.
5. Đối chiếu deployment, config, feature flag và traffic routing.
6. Tìm khác biệt dependency, database shard và data locality bằng trace.
7. Kiểm tra business completion và data correctness ngoài HTTP status.
8. Chọn cohort đối chứng tương đương và tránh kết luận từ traffic mix khác nhau.
9. Khoanh vùng blast radius và chọn containment phù hợp.
10. Đánh giá rollback/failover dựa trên compatibility, state và capacity.
11. Thiết kế dashboard/alert phát hiện cohort nhỏ nhưng quan trọng.
12. Thực hiện runbook triage, recovery verification và post-incident remediation.

Số liệu trung bình tốt chỉ mô tả trải nghiệm tổng hợp theo cách tính đã chọn; nó không chứng minh mọi region hay tenant đều khỏe. Điều tra đúng cần giữ numerator/denominator, percentile và sample count, phân rã theo cohort, liên kết request với version/config/route/dependency, rồi xác minh business outcome. Khi quyết định containment hoặc rollback, phải kiểm tra capacity, data locality và compatibility để xử lý đúng phạm vi mà không tạo thêm rủi ro cho các cohort đang hoạt động bình thường.
