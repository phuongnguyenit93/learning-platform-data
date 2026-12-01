# Nhận diện dữ liệu trễ hoặc thiếu thay vì hiển thị trạng thái khỏe không có căn cứ

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Nền tảng cũng cần cung cấp khả năng quan sát để developer và đội vận hành hiểu dịch vụ đang hoạt động ra sao. Tuy nhiên, dashboard chỉ có giá trị khi dữ liệu phía sau đủ mới, đủ đầy và đến từ nguồn đáng tin cậy. Nếu metric không được thu thập, log bị kẹt trong hàng đợi hoặc trace exporter ngừng gửi, một màn hình không có cảnh báo chưa chứng minh dịch vụ khỏe.

Một nguyên tắc quan trọng là **không có dữ liệu không đồng nghĩa với dữ liệu tốt**. Hệ thống cần phân biệt trạng thái sức khỏe của ứng dụng với trạng thái sức khỏe của telemetry. Nếu chưa có bằng chứng mới, giao diện nên thể hiện “không xác định”, “dữ liệu trễ” hoặc “không có dữ liệu” thay vì tiếp tục giữ màu xanh từ lần đo cuối. Điều này giúp tránh quyết định sai khi incident đang diễn ra nhưng tín hiệu quan sát đã ngừng đến.

## Phân biệt sức khỏe dịch vụ và sức khỏe dữ liệu quan sát

Hai câu hỏi cần được trả lời riêng:

- **Service health:** ứng dụng có đang đáp ứng yêu cầu và các mục tiêu vận hành hay không?
- **Observability data health:** metric, log, trace và event có được thu thập, chuyển tiếp, lưu trữ và truy vấn đầy đủ, đúng thời điểm hay không?

Một dịch vụ có thể đang khỏe nhưng telemetry bị lỗi. Ví dụ, API vẫn trả response bình thường nhưng collector không gửi metric. Ngược lại, telemetry có thể rất mới và đầy đủ trong khi ứng dụng đang trả HTTP 500. Cũng có thể cả hai cùng lỗi, chẳng hạn cluster mất kết nối và pipeline log ngừng hoạt động.

| Service health | Telemetry health | Cách diễn giải |
| --- | --- | --- |
| Healthy | Fresh và đủ coverage | Có bằng chứng mới cho thấy dịch vụ đang đáp ứng tiêu chí |
| Unhealthy | Fresh và đủ coverage | Dữ liệu mới cho thấy dịch vụ đang gặp lỗi |
| Healthy theo probe độc lập | Stale hoặc missing | Probe còn thành công nhưng không đủ dữ liệu để đánh giá toàn bộ dịch vụ |
| Unknown | Fresh | Dữ liệu đến đều nhưng chưa có rule hoặc ngưỡng đủ để kết luận sức khỏe |
| Unknown | Stale/missing | Không đủ bằng chứng hiện tại; cần kiểm tra cả dịch vụ và pipeline telemetry |
| Unhealthy | Stale/missing | Có tín hiệu lỗi đã biết, nhưng mức độ hiện tại có thể chưa xác định vì telemetry thiếu |

Không nên gộp hai chiều thành một boolean healthy. Có thể hiển thị một service status tổng hợp, nhưng phải giữ nguyên các thành phần và lý do tạo ra kết luận đó. Ví dụ: “Ứng dụng chưa ghi nhận lỗi trong 5 phút gần nhất; dữ liệu metric đã trễ 8 phút nên trạng thái tổng thể là Unknown”.

## Những dạng dữ liệu không đáng tin cậy

Các tín hiệu có thể gặp nhiều tình trạng khác nhau:

| Tình trạng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Fresh | Dữ liệu mới trong ngưỡng kỳ vọng | Metric được scrape đúng chu kỳ |
| Delayed | Dữ liệu vẫn đến nhưng trễ hơn mục tiêu | Log event xảy ra 2 phút trước mới được ingest |
| Stale | Dữ liệu mới nhất đã cũ hơn ngưỡng cho phép | Không có sample metric trong 15 phút |
| Missing | Không có dữ liệu hoặc nguồn phát tín hiệu được kỳ vọng | Một service instance không gửi heartbeat |
| Partial | Chỉ một phần nguồn hoặc instance gửi dữ liệu | 3/5 replica có metric |
| Out of order | Dữ liệu đến sai thứ tự thời gian hoặc sequence | Event cũ đến sau event mới |
| Duplicated | Cùng một event/sample được ghi nhận nhiều lần | Webhook retry tạo log duplicate |
| Invalid | Schema, timestamp, label hoặc giá trị không hợp lệ | Timestamp lệch quá xa hoặc metric có đơn vị sai |
| Unknown | Không đủ thông tin để xác định tình trạng | Inventory không biết service có cần phát signal hay không |
| No activity expected | Không có hoạt động theo thiết kế | Batch job chỉ chạy mỗi tuần và hiện chưa đến lịch |

No activity expected khác Missing. Một batch job không phát log trong thời gian chờ có thể hoàn toàn bình thường. Một API có traffic đều nhưng đột nhiên không còn metric lại là dấu hiệu cần điều tra. Để phân biệt, IDP cần biết loại workload, lịch chạy, expected signal và số instance dự kiến.

## Thời gian sự kiện và thời gian hệ thống nhận dữ liệu

Để nhận diện dữ liệu trễ, phải biết dữ liệu được tạo khi nào và được hệ thống quan sát nhận khi nào. Một record nên phân biệt ít nhất:

- **Event time:** thời điểm sự kiện thực sự xảy ra theo nguồn phát.
- **Observed/recorded time:** thời điểm agent hoặc collector quan sát và ghi nhận sự kiện.
- **Ingest time:** thời điểm backend nhận dữ liệu.
- **Processed time:** thời điểm dữ liệu được xử lý, index hoặc đưa vào query path.
- **Query time:** thời điểm dashboard hoặc alert đánh giá dữ liệu.

Ý nghĩa timestamp còn phụ thuộc signal. Với metric scrape-based, timestamp của sample thường phản ánh thời điểm scrape/quan sát; nó không tự động cho biết thời điểm một nghiệp vụ đã xảy ra. Với log và span, event/start timestamp thường do nguồn phát cung cấp, còn ingest time do backend ghi nhận. Vì vậy, hãy đo sample age cho metric theo timestamp sample và chỉ tính event-to-ingest lag khi nguồn có event timestamp đáng tin cậy. Không suy diễn event time từ ingest time.

Ví dụ, một request xảy ra lúc 10:00:00, collector ghi nhận lúc 10:00:01, backend ingest lúc 10:03:00 và dashboard query lúc 10:03:05. Dữ liệu đã có trong dashboard nhưng ingestion lag gần 3 phút. Nếu chỉ nhìn thời điểm query hoặc thời điểm backend nhận, người xem có thể tưởng đây là hoạt động vừa xảy ra.

Hai phép đo hữu ích:

\[
\text{Data age} = \text{now} - \text{latest event time}
\]

\[
\text{Ingestion lag} = \text{ingest time} - \text{event time}
\]

Data age cho biết bằng chứng mới nhất đã cũ bao lâu. Ingestion lag cho biết pipeline mất bao lâu để đưa sự kiện vào hệ thống. Cần đo cả hai: nếu event mới không được tạo thì ingestion lag có thể không có mẫu để tính, trong khi data age tăng liên tục.

### Đồng bộ đồng hồ

Timestamp chỉ có ý nghĩa khi clock được đồng bộ và độ lệch được biết. Host, container, browser và provider có thể có clock skew. Nên:

- Dùng UTC cho timestamp được lưu và trao đổi giữa hệ thống.
- Đồng bộ clock bằng NTP hoặc cơ chế time synchronization được tổ chức hỗ trợ.
- Ghi nhận clock offset hoặc chất lượng đồng hồ khi nguồn dữ liệu quan trọng.
- Dùng monotonic clock để đo duration trong cùng process, tránh ảnh hưởng khi wall clock bị chỉnh.
- Đặt tolerance cho event đến trễ hoặc timestamp hơi lệch.
- Không tự sửa timestamp sai mà không giữ lại giá trị gốc và dấu vết chuẩn hóa.

Nếu event time nằm trong tương lai xa so với ingest time, có thể là clock skew hoặc dữ liệu sai. Hệ thống nên đánh dấu invalid/suspect thay vì tính freshness âm và hiển thị như dữ liệu mới hơn hiện tại.

## Kiến trúc quan sát và các điểm có thể làm dữ liệu bị trễ

Một đường đi telemetry điển hình:

1. Ứng dụng phát metric, log, trace hoặc event.
2. SDK/agent nhận dữ liệu tại process hoặc node.
3. Collector xử lý, enrich, batch và lọc.
4. Queue hoặc message broker đệm dữ liệu.
5. Exporter gửi đến backend.
6. Backend ingest, index và lưu trữ.
7. Query engine đọc dữ liệu.
8. Dashboard và alert rule diễn giải kết quả.

~~~mermaid
flowchart LR
    A[Application instrumentation] --> B[SDK / Agent]
    B --> C[Collector]
    C --> Q[Queue / Buffer]
    Q --> E[Exporter]
    E --> S[Observability backend]
    S --> I[Index / Query engine]
    I --> D[Dashboard / Alert]
    C -. health metrics .-> H[Telemetry health monitor]
    Q -. lag / depth .-> H
    E -. failures .-> H
    S -. ingest lag .-> H
    H --> D
~~~

Mỗi chặng có thể gây thiếu hoặc trễ:

- Instrumentation bị tắt, lỗi SDK hoặc code path không phát signal.
- Agent bị crash, restart hoặc không được schedule trên node mới.
- Collector quá tải, cấu hình processor lỗi hoặc filter loại bỏ dữ liệu ngoài ý muốn.
- Queue đầy, consumer chậm, partition bị kẹt hoặc retry liên tục.
- Exporter bị rate limit, timeout, mất credential hoặc không phân giải được endpoint.
- Backend ingest chậm, index backlog hoặc storage gần đầy.
- Query engine dùng cache cũ, sai time range hoặc filter nhầm label.
- Dashboard giữ giá trị cuối cùng và không hiển thị tuổi dữ liệu.

Do đó, hệ thống observability cần tự quan sát chính pipeline telemetry. Nếu chỉ dùng chính metric từ collector đang lỗi để chứng minh collector khỏe, có thể tạo điểm mù. Cần có tín hiệu độc lập như health endpoint, synthetic telemetry, heartbeat từ agent hoặc monitor ở lớp ngoài.

## Xác định dữ liệu nào được kỳ vọng

Không thể kết luận một signal bị thiếu nếu chưa biết nguồn đó có trách nhiệm phát signal hay không. IDP/service catalog cần lưu hoặc tham chiếu:

- Service ID và environment ID.
- Loại workload: API, worker, batch, scheduled job, database hoặc service nền tảng.
- Số instance/replica dự kiến hoặc cách khám phá động.
- Loại signal bắt buộc: metrics, logs, traces, heartbeat, synthetic probe.
- Chu kỳ phát hoặc scrape dự kiến.
- Cửa sổ im lặng hợp lệ.
- Ngưỡng freshness và ingestion lag.
- Owner team và escalation path.
- Phiên bản instrumentation hoặc telemetry policy.

Ví dụ:

| Workload | Signal kỳ vọng | Cách diễn giải khi không có dữ liệu |
| --- | --- | --- |
| HTTP API có traffic liên tục | Request rate, error rate, latency, heartbeat | Thiếu request metric cần kiểm tra app và collector |
| Worker xử lý queue | Processed count, queue lag, heartbeat | Không có processed event có thể là idle; heartbeat vẫn phải đến |
| Batch chạy hằng đêm | Job start/end, duration, result | Không có event ban ngày là bình thường; thiếu run sau lịch dự kiến là bất thường |
| Scheduled job hằng tuần | Heartbeat hoặc run result theo lịch | Không dùng ngưỡng 5 phút như API; kiểm tra theo lịch job |
| Preview environment | Deployment status, resource health, TTL | Có thể kết thúc hợp lệ; catalog phải ghi lifecycle và expiry |
| Database | Connection, availability, storage, replication và backup status | Cần phân biệt database idle với telemetry agent ngừng hoạt động |

Expected signal nên là hợp đồng có version, không chỉ là một danh sách metric ngầm định trong dashboard. Khi service đổi từ API liên tục sang batch job, policy freshness cần thay đổi theo loại workload.

## Tính freshness và coverage

Một evaluator có thể đánh giá freshness theo từng signal và tổng hợp theo service. Quy trình khái quát:

1. Lấy inventory service, environment và instance dự kiến từ catalog/runtime discovery.
2. Xác định signal và cadence theo workload profile.
3. Tìm sample/event mới nhất cho từng source.
4. Tính data age và ingestion lag.
5. Kiểm tra heartbeat, scrape result, collector/exporter health và queue lag.
6. Đếm số nguồn/instance có dữ liệu hợp lệ so với số nguồn được kỳ vọng.
7. Áp dụng ngưỡng theo signal và môi trường.
8. Gán trạng thái Fresh, Delayed, Stale, Missing, Partial hoặc Unknown.
9. Lưu evidence, thời điểm đánh giá và policy version.

Coverage có thể biểu diễn:

\[
\text{Coverage} =
\frac{\text{Số nguồn có dữ liệu hợp lệ trong cửa sổ}}
{\text{Số nguồn được kỳ vọng trong cửa sổ}}
\times 100\%
\]

Ví dụ, service có 5 replica nhưng chỉ 3 replica gửi heartbeat trong cửa sổ 2 phút thì coverage là 60%. Nếu chỉ nhìn metric tổng hợp từ 3 replica, dashboard có thể vẫn hiển thị traffic và latency bình thường dù 2 replica đã mất telemetry hoặc không hoạt động.

Coverage phải dựa trên inventory độc lập. Nếu mẫu số được tính từ chính những nguồn còn gửi dữ liệu, các instance mất tín hiệu sẽ biến mất khỏi cả tử số lẫn mẫu số và coverage có thể vẫn là 100%.

### Ngưỡng phải phù hợp với cadence

Giả sử metric được scrape mỗi 30 giây. Ngưỡng stale 2 phút có thể phù hợp nếu có tolerance cho vài lần scrape thất bại. Nhưng với batch job chạy hằng ngày, ngưỡng 2 phút sẽ báo thiếu dữ liệu hầu như cả ngày.

Có thể định nghĩa:

- expected_interval: chu kỳ phát/scrape dự kiến.
- allowed_missed_intervals: số chu kỳ được phép bỏ lỡ.
- max_event_age: tuổi tối đa của dữ liệu mới nhất.
- max_ingestion_lag: độ trễ ingest tối đa.
- min_coverage: tỷ lệ nguồn tối thiểu có dữ liệu.
- grace_period: thời gian sau deploy/scale để nguồn mới bắt đầu gửi signal.

Ví dụ minh họa: với heartbeat mỗi 30 giây, cho phép bỏ lỡ 2 chu kỳ và thêm 15 giây tolerance; trạng thái chuyển stale khi không có heartbeat hợp lệ trong khoảng 75 giây. Giá trị thật cần dựa trên latency thực tế và mức độ quan trọng của signal.

## Mô hình trạng thái cho telemetry

Một mô hình dễ hiểu có thể gồm:

| Trạng thái | Điều kiện ví dụ | Hành vi giao diện |
| --- | --- | --- |
| FRESH | Data age và ingestion lag trong ngưỡng; coverage đạt | Hiển thị thời điểm cập nhật và tín hiệu |
| DELAYED | Dữ liệu đến nhưng ingestion lag vượt mục tiêu | Cảnh báo dữ liệu có thể chưa phản ánh hiện tại |
| STALE | Dữ liệu mới nhất cũ hơn max event age | Không dùng dữ liệu đó để khẳng định trạng thái hiện tại |
| MISSING | Không có dữ liệu từ nguồn bắt buộc trong cửa sổ | Hiển thị nguồn hoặc signal bị thiếu |
| PARTIAL | Coverage dưới ngưỡng nhưng còn một phần dữ liệu | Hiển thị tỷ lệ và instance thiếu |
| INVALID | Timestamp/schema/value không hợp lệ | Loại khỏi đánh giá sức khỏe, đưa vào telemetry error |
| UNKNOWN | Không có inventory, policy hoặc bằng chứng đủ tin cậy | Không đưa ra kết luận khỏe |
| NOT_EXPECTED | Signal không được yêu cầu ở trạng thái/lịch hiện tại | Không cảnh báo missing |

Trạng thái tổng hợp nên giữ nguyên các chi tiết. Ví dụ, metrics FRESH, logs DELAYED, traces PARTIAL không nên bị rút gọn thành một nhãn FRESH. Có thể hiển thị “Telemetry degraded” cùng bảng từng signal.

### Quy tắc tổng hợp service status

Một policy có thể dùng logic:

- Nếu có bằng chứng lỗi dịch vụ mới và hợp lệ, service health là UNHEALTHY dù telemetry khác đang stale.
- Nếu mọi điều kiện sức khỏe đạt và coverage telemetry bắt buộc đủ, service health có thể là HEALTHY.
- Nếu không có lỗi đã biết nhưng một signal bắt buộc missing/stale, service health là UNKNOWN hoặc DEGRADED theo chính sách.
- Nếu chỉ có synthetic probe thành công nhưng application telemetry thiếu, hiển thị probe healthy và application telemetry missing; không kết luận toàn bộ service healthy.
- Nếu workload không có hoạt động theo lịch, hiển thị NO_ACTIVITY_EXPECTED và kiểm tra heartbeat/health signal phù hợp.

Không nên để dữ liệu stale duy trì màu xanh vô thời hạn. Một last-known-good value có thể được giữ để tham khảo, nhưng phải ghi rõ thời điểm và không được dùng như bằng chứng hiện tại.

## Ví dụ trạng thái telemetry có cấu trúc

Một bản ghi đánh giá có thể lưu trạng thái và evidence:

~~~json
{
  "serviceId": "svc-7f31",
  "environmentId": "env-prod-01",
  "evaluatedAt": "2026-12-01T10:05:00Z",
  "serviceHealth": "UNKNOWN",
  "telemetryHealth": "DEGRADED",
  "signals": {
    "metrics": {
      "status": "STALE",
      "lastEventAt": "2026-12-01T09:56:00Z",
      "lastIngestedAt": "2026-12-01T09:56:03Z",
      "ageSeconds": 540,
      "coverage": 0.6
    },
    "logs": {
      "status": "DELAYED",
      "ingestionLagSecondsP95": 95
    },
    "traces": {
      "status": "PARTIAL",
      "coverage": 0.4
    },
    "syntheticProbe": {
      "status": "FRESH",
      "result": "SUCCESS"
    }
  },
  "reasons": [
    "metrics-age-exceeded",
    "replica-coverage-below-threshold"
  ],
  "policyVersion": "observability-policy-4"
}
~~~

Payload chỉ là ví dụ. ageSeconds, coverage và evaluatedAt phải được tính từ nguồn dữ liệu thực, không nhập thủ công. Nên giữ lastEventAt và lastIngestedAt riêng vì hai timestamp trả lời hai câu hỏi khác nhau.

## Nhận diện thiếu metric

Metric có thể bị thiếu do scrape target biến mất, exporter không hoạt động, label thay đổi, query sai hoặc ứng dụng không còn phát metric. Dashboard cần phân biệt các nguyên nhân.

### Kiểm tra scrape và target inventory

Trong hệ thống scrape-based, có thể theo dõi trạng thái scrape của từng target. Ví dụ với Prometheus, metric up thường cho biết scrape target có thành công hay không. Tuy nhiên:

- up = 0 thường chỉ ra scrape thất bại đối với target đã được khám phá.
- Không có series up có thể do target biến mất khỏi discovery, cấu hình bị xóa hoặc label selector không khớp.
- Không có metric ứng dụng nhưng up = 1 có thể là instrumentation bị lỗi hoặc metric chưa được phát.
- up = 1 không chứng minh mọi metric hoặc mọi replica đều có mặt.

Ví dụ truy vấn minh họa:

~~~promql
time() - timestamp(http_server_requests_total)
~~~

Truy vấn này có thể giúp quan sát tuổi sample của series đang tồn tại. Nó không tự phát hiện mọi target bị mất; cần đối chiếu với inventory kỳ vọng hoặc metric discovery/scrape.

Một truy vấn absent() có thể phát hiện một series không tồn tại trong phạm vi selector, nhưng kết quả cần được diễn giải cùng inventory. Nếu service không có traffic hoặc metric chỉ được tạo khi có request, absence có thể là hợp lệ. Với metric quan trọng, nên phát heartbeat hoặc dùng metric có giá trị zero được phát định kỳ để phân biệt “không có request” với “không có telemetry”.

### Không biến null thành zero

Zero là một giá trị đo hợp lệ. Null/absent nghĩa là không có sample. Nếu dashboard chuyển mọi giá trị null thành 0, nó có thể hiển thị:

- Error rate = 0% khi pipeline metric đã ngừng.
- Request rate = 0 khi target không còn scrape.
- Queue lag = 0 khi exporter không gửi dữ liệu.

Đây là kết luận sai. Chỉ dùng zero-fill khi semantics cho biết absence thực sự tương đương zero, ví dụ một counter được định nghĩa phát định kỳ và nguồn vẫn được xác nhận healthy. Trong các trường hợp khác, hiển thị “No data” và freshness state.

## Nhận diện log bị trễ hoặc thiếu

Log pipeline thường có queue và nhiều bước xử lý nên event có thể đến sau thời điểm xảy ra. Cần theo dõi:

- Số log event theo service/instance trong cửa sổ.
- Thời điểm event mới nhất và ingestion lag.
- Agent/collector heartbeat.
- Queue depth, consumer lag và retry count.
- Tỷ lệ parse/schema failure và dropped record.
- Backpressure hoặc throttling từ backend.
- Log volume thay đổi bất thường so với baseline.

Log im lặng không nhất thiết là lỗi nếu service không phát sinh event. Nhưng một service có request traffic và không có access log trong khi instrumentation contract yêu cầu access log là dấu hiệu thiếu dữ liệu. Có thể dùng heartbeat log riêng hoặc metric đếm log record để xác nhận pipeline.

Không nên dùng số lượng log tuyệt đối làm health indicator duy nhất. Một ứng dụng khỏe có thể giảm log sau khi tối ưu; một ứng dụng lỗi có thể tạo quá nhiều log. Cần kết hợp với expected signal, traffic, source heartbeat và ingestion pipeline health.

## Nhận diện trace bị thiếu hoặc lấy mẫu

Trace không nhất thiết ghi lại mọi request. Sampling có thể được cấu hình để giảm chi phí và tải. Vì vậy, không thấy một trace cụ thể không chứng minh request chưa xảy ra.

Để đánh giá trace coverage, cần biết:

- Sampling policy và tỷ lệ kỳ vọng theo route hoặc service.
- Số request/operation được đo độc lập.
- Số span được tạo, export và ingest.
- Tỷ lệ trace có root span và các span dependency cần thiết.
- Context propagation qua HTTP, RPC và message queue.
- Collector/exporter queue, drop và retry.

Nếu ứng dụng có request count cao nhưng trace count đột ngột giảm về zero, cần kiểm tra sampling config, SDK, propagation và exporter. Nếu sampling rate thay đổi theo policy, dashboard phải hiển thị tỷ lệ mới để tránh so sánh sai.

Synthetic trace hoặc canary transaction có thể xác nhận đường đi instrumentation độc lập với traffic người dùng. Tuy nhiên, synthetic trace thành công chỉ chứng minh luồng kiểm tra của nó hoạt động; nó không thay thế coverage của mọi route và dependency.

## Phân biệt không có traffic với mất telemetry

Một service có thể không nhận request trong khoảng thời gian quan sát. Nếu không có traffic, request rate bằng zero là kết quả hợp lệ khi có bằng chứng từ nguồn độc lập hoặc metric zero được phát đúng cách. Nếu series biến mất hoàn toàn, không thể suy ra traffic bằng zero.

Một số cách phân biệt:

- Dùng heartbeat định kỳ từ process/agent để xác nhận telemetry source vẫn sống.
- So sánh access log, load balancer metric, ingress metric và application metric.
- Dùng synthetic probe độc lập để xác nhận endpoint có thể truy cập.
- Đối chiếu expected replica với số nguồn telemetry đang gửi.
- Theo dõi target discovery và scrape success.
- Với batch job, so sánh với lịch chạy và expected completion event.

Ví dụ:

| Tình huống | Bằng chứng | Kết luận phù hợp |
| --- | --- | --- |
| Không có request | Heartbeat mới, ingress metric mới, request count bằng 0 | Không có traffic trong cửa sổ |
| Mất application metric | Ingress có request, application heartbeat stale | Telemetry ứng dụng bị thiếu |
| Service không chạy theo lịch | Batch schedule chưa đến hạn, owner và runtime state hợp lệ | No activity expected |
| Service đáng lẽ có traffic | Load balancer ghi request nhưng app access log không đến | Điều tra log instrumentation/collector |
| Không có metric và không có heartbeat | Không xác nhận được source còn hoạt động | Telemetry missing; service health không xác định |

## Freshness của dashboard và API

Dashboard nên hiển thị tuổi dữ liệu ngay tại nơi người dùng đọc số liệu:

- “Cập nhật 12 giây trước” cho dữ liệu fresh.
- “Dữ liệu trễ 2 phút” cho ingestion delayed.
- “Không có sample trong 10 phút” cho stale/missing.
- “3/5 replica gửi telemetry” cho partial coverage.
- “Không có hoạt động dự kiến trong thời gian này” cho batch/idle hợp lệ.

Không nên đặt timestamp ở một góc nhỏ rồi để người dùng suy ra freshness. Với metric quan trọng, hiển thị freshness badge hoặc trạng thái cạnh giá trị. Khi dashboard query cache, cần phân biệt thời điểm sample mới nhất với thời điểm cache được tạo.

API nên trả cả dữ liệu và metadata freshness:

~~~json
{
  "serviceId": "svc-7f31",
  "metric": "http_error_rate",
  "value": null,
  "unit": "ratio",
  "dataStatus": "MISSING",
  "lastEventAt": null,
  "lastIngestedAt": null,
  "evaluatedAt": "2026-12-01T10:05:00Z",
  "reason": "no-sample-in-required-window"
}
~~~

Nếu API chỉ trả value bằng 0, client có thể hiểu nhầm là error rate bằng zero. dataStatus và reason giúp client không phải suy diễn từ null một cách tùy tiện.

### Last-known-good và cache

Có thể giữ giá trị cuối cùng để người vận hành tham khảo trong lúc backend gián đoạn. Nhưng cần:

- Hiển thị rõ timestamp của sample.
- Đánh dấu là historical/last known good.
- Không dùng giá trị cũ để tính service health hiện tại sau khi vượt freshness threshold.
- Không cập nhật timestamp chỉ vì dashboard vừa đọc cache.
- Có thời hạn tối đa cho việc giữ dữ liệu cũ.

Cache freshness và source freshness là hai đại lượng khác nhau. Cache vừa được refresh từ một source đã stale vẫn chứa dữ liệu stale.

## Alerting khi telemetry bị thiếu

Alerting cần tách cảnh báo ứng dụng khỏi cảnh báo pipeline telemetry:

- **Service alert:** error rate, latency, saturation hoặc business SLI vượt ngưỡng.
- **Telemetry alert:** heartbeat mất, scrape fail, ingestion lag, queue backlog hoặc dropped data tăng.
- **Coverage alert:** một phần instance hoặc signal bắt buộc không còn dữ liệu.
- **Data quality alert:** timestamp sai, schema invalid, duplicate hoặc out-of-order bất thường.

Nếu telemetry pipeline hỏng, không nên tạo hàng loạt alert “service healthy” hoặc “service unhealthy” dựa trên dữ liệu không còn mới. Có thể phát một alert cấp cao “observability blind spot” cho service/environment và một alert riêng cho collector/backend.

### Ngưỡng và chống alert storm

- Dùng for/grace period để tránh báo động do một lần scrape thất bại ngắn.
- Gộp alert theo service, environment và signal khi nguyên nhân là một collector chung.
- Ưu tiên alert cho nguồn quan trọng và coverage giảm sâu.
- Dùng inhibition để giảm alert downstream khi biết telemetry backend đang outage.
- Không silence cảnh báo thiếu dữ liệu quá lâu mà không có expiry và owner.
- Giữ cảnh báo service health độc lập nếu còn nguồn khác đáng tin cậy.

Một alert nên nói rõ: signal nào thiếu, source nào bị ảnh hưởng, sample cuối cùng lúc nào, ingestion lag bao nhiêu, coverage còn lại, service có synthetic probe hay không và owner cần kiểm tra đâu.

## Tách SLO về dịch vụ và SLO về observability

Một tổ chức có thể đặt SLO riêng cho telemetry platform và cho khả năng quan sát của từng service.

| SLO | Phép đo | Owner chính |
| --- | --- | --- |
| Metrics freshness | Tỷ lệ evaluation có sample mới trong max age | Observability/platform team |
| Log ingestion latency | P95/P99 từ event time đến ingest time | Logging platform |
| Trace export success | Tỷ lệ span được export/ingest thành công theo sampling policy | Observability + application |
| Telemetry coverage | Tỷ lệ expected instance/signal có dữ liệu hợp lệ | Shared |
| Dashboard query availability | Tỷ lệ truy vấn dashboard thành công | Observability platform |
| Application availability | Tỷ lệ request hợp lệ thành công | Application owner |
| Application latency | P95/P99 latency theo SLI đã định nghĩa | Application owner |

Ví dụ mục tiêu minh họa: 99% metric evaluation có sample mới hơn 2 phút đối với API liên tục; P95 log ingestion lag dưới 60 giây; 99% expected service instances có heartbeat trong cửa sổ 3 phút. Các con số phải dựa trên cadence, yêu cầu vận hành và dữ liệu thực tế; không áp dụng một ngưỡng chung cho API, batch và preview environment.

Không nên tính availability bằng cách coi thời gian không có telemetry là thời gian không có lỗi. Nếu nguồn dữ liệu thiếu, SLI có thể trở thành unknown hoặc loại khỏi phép tính theo quy tắc đã công bố; đồng thời phải đo telemetry coverage để tránh che giấu khoảng mù.

## Điều tra khi dashboard đột nhiên không có dữ liệu

Một runbook có thể đi theo thứ tự từ nguồn phát đến nơi hiển thị:

1. **Xác minh phạm vi:** một service, một environment, một signal hay toàn bộ tenant bị ảnh hưởng?
2. **Kiểm tra expected inventory:** service/instance có còn tồn tại và có cần phát signal ở thời điểm này không?
3. **Kiểm tra source:** process, SDK, agent hoặc exporter có hoạt động không?
4. **Kiểm tra collector:** receiver, processor, queue và exporter có lỗi hoặc backlog không?
5. **Kiểm tra network/identity:** endpoint ingest có truy cập được; credential có hết hạn hoặc bị từ chối không?
6. **Kiểm tra backend:** ingest rate, index lag, storage, partition và query service có khỏe không?
7. **Kiểm tra timestamp/schema:** clock skew, label cardinality, schema mismatch hoặc filter có làm mất dữ liệu không?
8. **So sánh nguồn độc lập:** synthetic probe, ingress/load balancer metric hoặc runtime event còn hoạt động không?
9. **Khôi phục và backfill:** replay dữ liệu nếu pipeline hỗ trợ, tránh duplicate và giữ timestamp gốc.
10. **Xác minh dashboard:** freshness và coverage trở lại ngưỡng trước khi chuyển telemetry health về FRESH.

Không nên chuyển trạng thái về healthy ngay khi một sample mới xuất hiện. Cần xác nhận sample hợp lệ, coverage phục hồi và pipeline ổn định qua một khoảng thời gian theo policy.

## Xử lý dữ liệu đến muộn và backfill

Một số hệ thống có thể gửi event trễ sau khi queue hoặc network được khôi phục. Dữ liệu đến muộn vẫn hữu ích cho điều tra lịch sử, nhưng không nên làm dashboard hiện tại lùi thời gian hoặc xóa trạng thái cảnh báo mới hơn.

Quy tắc xử lý:

- Giữ event time gốc và ingest time thực tế.
- Dùng event ID hoặc sequence để deduplicate.
- Xử lý late arrival trong cửa sổ cho phép.
- Dùng watermark để xác định dữ liệu đến muộn đến mức nào thì phép tính window có thể được xem là ổn định.
- Recompute historical aggregation khi backfill, nhưng không ghi đè current health bằng dữ liệu cũ.
- Đánh dấu dashboard hoặc báo cáo đã được backfill nếu số liệu lịch sử thay đổi.
- Lưu audit về replay job, phạm vi thời gian và nguồn dữ liệu.

Ví dụ, log của 10:00 được ingest lúc 10:20. Nó có thể bổ sung báo cáo lịch sử 10:00, nhưng không chứng minh ứng dụng đang khỏe lúc 10:20. Current health phải dựa trên dữ liệu mới và các probe hiện tại.

## Bảo vệ dữ liệu quan sát

Telemetry có thể chứa thông tin nhạy cảm: user ID, email, request payload, URL query, token hoặc dữ liệu nghiệp vụ. Cải thiện freshness không được đánh đổi bằng việc gửi mọi dữ liệu thô vào một backend không kiểm soát.

Các nguyên tắc:

- Redact hoặc loại bỏ secret và dữ liệu cá nhân không cần thiết trước khi export.
- Phân quyền đọc log/trace theo service, environment và vai trò.
- Mã hóa dữ liệu khi truyền và lưu trữ.
- Đặt retention theo signal và classification.
- Giới hạn cardinality của label để tránh backend quá tải.
- Audit truy cập và export telemetry nhạy cảm.
- Không đưa raw payload vào alert notification.
- Bảo vệ endpoint ingest và credential của collector.

Nếu một filter loại bỏ dữ liệu vì policy, hệ thống cần phân biệt intentionally_filtered với unexpected_drop. Nếu không, dashboard có thể báo missing mà đội vận hành không biết đó là hành vi đúng theo privacy policy hay lỗi pipeline.

## Kiến trúc và trách nhiệm vận hành

Trong IDP, trách nhiệm thường được chia như sau:

| Vai trò | Trách nhiệm |
| --- | --- |
| Nhóm phát triển | Instrument ứng dụng, định nghĩa signal cần thiết, bảo đảm timestamp/label đúng, cung cấp heartbeat và xử lý lỗi instrumentation |
| Đội observability/platform | Vận hành collector, queue, exporter, backend, query, retention, freshness monitor và telemetry SLO |
| Đội runtime platform | Cung cấp discovery, node/cluster health, workload identity, network và runtime events |
| IDP/control plane | Liên kết service/environment/owner, lưu expected signal policy, tổng hợp freshness và hiển thị trạng thái |
| Security/data governance | Định nghĩa classification, access, redaction, retention và audit requirement |

Service catalog nên ghi owner ứng dụng, owner telemetry capability, profile quan sát, policy version và liên kết dashboard/runbook. Khi một signal stale, IDP cần định tuyến cảnh báo đến đúng owner: lỗi instrumentation có thể thuộc app team; queue backlog có thể thuộc observability platform; agent không chạy trên node có thể thuộc runtime team.

## Ví dụ end-to-end: metric bị ngừng gửi nhưng API vẫn đáp ứng

Order-api có 4 replica. Load balancer tiếp tục nhận request và synthetic probe trả HTTP 200. Tuy nhiên, một bản cập nhật collector khiến hai replica không export metric. Dashboard vẫn hiển thị request rate tổng hợp từ hai replica còn lại và màu xanh do query giữ last-known-good.

Một hệ thống freshness-aware sẽ:

1. So sánh 4 replica kỳ vọng trong runtime inventory với 2 nguồn metric đang đến.
2. Tính coverage 50%, thấp hơn policy.
3. Nhận heartbeat của hai replica bị thiếu đã quá ngưỡng.
4. Đánh dấu metrics là PARTIAL hoặc STALE.
5. Hiển thị synthetic probe HEALTHY nhưng application telemetry DEGRADED.
6. Đặt service health tổng hợp thành DEGRADED hoặc UNKNOWN theo policy.
7. Phát alert observability blind spot cho owner telemetry và service owner.
8. Sau khi collector được sửa, chờ coverage và freshness phục hồi ổn định rồi mới đóng alert.

~~~mermaid
sequenceDiagram
    participant A as Application replicas
    participant C as Collector
    participant B as Telemetry backend
    participant F as Freshness evaluator
    participant I as IDP dashboard
    A->>C: Metrics + heartbeat
    C->>B: Export samples
    Note over A,C: Hai replica ngừng export
    B-->>F: Samples từ 2/4 replica
    F->>F: Compare inventory, age and coverage
    F-->>I: PARTIAL / STALE, coverage 50%
    I-->>I: Probe HEALTHY, telemetry DEGRADED
    I-->>I: Không khẳng định service HEALTHY
~~~

Ví dụ cho thấy probe thành công là một tín hiệu hữu ích nhưng không đủ để kết luận mọi thành phần của dịch vụ khỏe. Dashboard phải trình bày bằng chứng và khoảng mù còn lại.

## Đo chất lượng freshness và coverage

Các chỉ số cần theo dõi ở cả nguồn, pipeline và service:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Latest sample age | Tuổi của sample/event mới nhất theo nguồn |
| Ingestion lag P50/P95/P99 | Độ trễ từ event time đến ingest time |
| Expected source coverage | Tỷ lệ instance/signal có dữ liệu hợp lệ |
| Missing signal duration | Thời gian một signal bắt buộc không có dữ liệu |
| Collector heartbeat coverage | Tỷ lệ agent/collector gửi heartbeat đúng hạn |
| Export success rate | Tỷ lệ batch/span/log export thành công |
| Queue depth and oldest age | Độ sâu queue và tuổi message lâu nhất |
| Dropped data count | Số record/span/sample bị loại hoặc mất |
| Parse/schema failure rate | Tỷ lệ dữ liệu không hợp lệ |
| Out-of-order/duplicate rate | Tỷ lệ event sai thứ tự hoặc trùng |
| Dashboard stale view rate | Tỷ lệ dashboard đang hiển thị dữ liệu vượt freshness threshold |
| Unknown service health duration | Thời gian service không đủ bằng chứng để kết luận |
| False healthy rate | Tỷ lệ lần hiển thị healthy khi coverage/freshness không đạt |

Nên phân đoạn theo signal type, service tier, environment, collector version và backend. P95 ingestion lag thấp có thể che giấu một tenant hoặc một region bị mất dữ liệu hoàn toàn; do đó cần đo coverage và phân vị theo từng nhóm.

False healthy rate đặc biệt hữu ích để đánh giá logic tổng hợp. Mục tiêu không chỉ là giảm độ trễ mà còn bảo đảm giao diện không hiển thị một kết luận chắc chắn khi bằng chứng đã cũ hoặc thiếu.

## Các lỗi thiết kế thường gặp

- **Không có alert nghĩa là healthy:** telemetry có thể đã ngừng trước khi alert được đánh giá.
- **Giữ màu xanh từ sample cuối:** last-known-good không còn phản ánh trạng thái hiện tại.
- **Chuyển null thành zero:** absence bị diễn giải thành không có lỗi hoặc không có traffic.
- **Không có expected inventory:** instance mất tín hiệu biến mất khỏi cả tử số và mẫu số coverage.
- **Dùng một freshness threshold cho mọi workload:** batch và API có cadence khác nhau.
- **Chỉ theo dõi backend, bỏ qua agent/collector:** không biết dữ liệu mất ở đâu.
- **Dùng telemetry pipeline tự giám sát chính nó:** khi pipeline hỏng, monitor cũng mất theo.
- **Không phân biệt event time và ingest time:** dữ liệu đến muộn bị coi là hoạt động mới.
- **Coi trace absence là request absence:** sampling và propagation làm trace coverage không đầy đủ.
- **Không hiển thị tuổi dữ liệu:** người xem không biết dashboard đang stale.
- **Đánh giá service bằng một probe duy nhất:** probe thành công không chứng minh dependency, traffic và business path đều khỏe.
- **Backfill ghi đè current state:** event cũ làm dashboard lùi trạng thái.
- **Không ghi lý do policy filter:** intentional drop bị nhầm với lỗi pipeline hoặc ngược lại.
- **Không có owner cho telemetry capability:** cảnh báo missing data không được xử lý.

## Lộ trình triển khai

1. **Chuẩn hóa service metadata:** service ID, environment, workload type, expected instance và owner.
2. **Định nghĩa telemetry contract:** signal bắt buộc, cadence, freshness threshold, coverage và retention.
3. **Bổ sung timestamp rõ ràng:** event time, observed time, ingest time và processed time.
4. **Theo dõi pipeline health:** collector heartbeat, queue lag, exporter failure, backend ingest lag và dropped data.
5. **Xây freshness evaluator:** phân loại fresh/delayed/stale/missing/partial/unknown theo policy.
6. **Cập nhật dashboard/API:** hiển thị data age, coverage, source và lý do trạng thái.
7. **Tách service health khỏi telemetry health:** không để missing data biến thành healthy.
8. **Thiết lập alert và runbook:** định tuyến theo owner và tránh alert storm.
9. **Kiểm thử failure mode:** dừng collector, chặn egress, tạo queue backlog, làm clock skew, tắt instrumentation và mô phỏng no-traffic.
10. **Đo false healthy và SLO telemetry:** điều chỉnh threshold theo workload, không chỉ theo backend trung bình.

Nên triển khai trước với một nhóm service đại diện cho API, worker và batch. So sánh dashboard cũ với trạng thái freshness-aware trong chế độ chỉ quan sát (shadow mode) để tìm false positive trước khi dùng kết quả mới để kích hoạt hành động tự động.

## Checklist đánh giá

1. Service health và telemetry health có được lưu/hiển thị riêng không?
2. Mỗi signal có expected cadence, max age và owner không?
3. Có inventory độc lập để biết những instance nào đáng lẽ phải gửi dữ liệu không?
4. Event time, ingest time và query/cache time có được phân biệt không?
5. Có xử lý clock skew và timestamp bất hợp lệ không?
6. Có phân loại FRESH, DELAYED, STALE, MISSING, PARTIAL, INVALID và UNKNOWN không?
7. Dashboard có hiển thị tuổi dữ liệu và coverage cạnh giá trị không?
8. Null/absent có bị chuyển thành zero một cách vô căn cứ không?
9. Có heartbeat hoặc synthetic signal độc lập để xác nhận pipeline không?
10. Metrics, logs và traces có freshness/coverage policy phù hợp riêng không?
11. Có theo dõi queue lag, exporter failure, dropped data và backend ingest lag không?
12. Webhook/event duplicate, out-of-order và late arrival có được xử lý không?
13. Last-known-good có được đánh dấu lịch sử và loại khỏi đánh giá health sau ngưỡng không?
14. Alert missing telemetry có owner và không che khuất service incident không?
15. Có SLO cho freshness, ingestion lag và telemetry coverage không?
16. Có kiểm thử mất dữ liệu và đo false healthy rate không?

## Kết luận

Nhận diện dữ liệu trễ hoặc thiếu là điều kiện để khả năng quan sát đưa ra kết luận đáng tin cậy. IDP cần phân biệt sức khỏe ứng dụng với sức khỏe telemetry, xác định dữ liệu nào được kỳ vọng, đo data age và ingestion lag, kiểm tra coverage theo inventory độc lập và phân loại rõ fresh, delayed, stale, missing, partial hoặc unknown.

Dashboard và API phải hiển thị tuổi dữ liệu, nguồn, coverage và lý do trạng thái; không chuyển absence thành zero hoặc giữ màu xanh từ sample cũ. Khi pipeline telemetry tự được giám sát, alert có owner và trạng thái service không được khẳng định vượt quá bằng chứng, developer và đội vận hành có thể nhận biết khoảng mù trước khi đưa ra quyết định triển khai, khắc phục hoặc tuyên bố dịch vụ đang khỏe.
