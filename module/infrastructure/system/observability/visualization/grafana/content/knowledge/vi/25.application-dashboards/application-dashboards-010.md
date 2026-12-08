# Biểu diễn trạng thái thiếu dữ liệu thay vì suy diễn dịch vụ khỏe

## Mục tiêu bài học

Một dashboard ứng dụng hiển thị request error rate bằng `0%` và latency bằng `0 ms`. Người trực ca kết luận checkout-api đang khỏe. Nhưng thực tế panel không nhận được bất kỳ samples nào vì Prometheus scrape target đã biến mất sau một lần rollout. Dashboard đang hiển thị giá trị mặc định như thể đó là kết quả quan sát được.

Đây là một lỗi thiết kế nguy hiểm: **không có dữ liệu không đồng nghĩa với không có lỗi**. Một panel trống có thể là do không có traffic, telemetry bị mất, query sai, datasource lỗi, dữ liệu đã hết retention hoặc service không được instrument. Một giá trị zero có thể là số đo thực tế, nhưng cũng có thể do query ép kết quả rỗng thành zero.

Bài thuộc chương **Dashboard ứng dụng** của module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Phân biệt **zero, no data, null, query error, stale data và partial data**.
2. Giải thích vì sao panel không có datapoints không thể tự động được diễn giải là service healthy.
3. Phân biệt metric bằng zero với time series không tồn tại trong Prometheus.
4. Dùng `absent()`, `absent_over_time()`, `up` và các truy vấn freshness phù hợp để phát hiện thiếu telemetry.
5. Nhận diện log query rỗng trong Loki và trace không tìm thấy trong Tempo mà không kết luận service không phát sinh lỗi.
6. Cấu hình Grafana panels để hiển thị trạng thái thiếu dữ liệu rõ ràng, kèm thông điệp hướng dẫn điều tra.
7. Thiết kế dashboard phân biệt Healthy, Degraded, No data, Stale và Query error.
8. Cấu hình alerting cho trường hợp không có dữ liệu hoặc datasource/query lỗi.
9. Dùng heartbeat metrics, synthetic checks và telemetry pipeline signals để xác minh khả năng quan sát.
10. Kiểm thử dashboard với các tình huống dữ liệu bị thiếu, bị trễ, bằng zero và bị lỗi.

> **Nguyên tắc:** Chỉ hiển thị **Healthy** khi có bằng chứng telemetry đủ mới và đủ phạm vi để hỗ trợ kết luận đó. Nếu không có bằng chứng, hãy biểu diễn trạng thái **Unknown/No data** và chỉ rõ cần kiểm tra điều gì.

---

## 1. Sáu trạng thái dữ liệu không được đánh đồng

Trong dashboard, một con số không chỉ có giá trị số học. Nó còn có ý nghĩa về nguồn gốc, thời điểm và độ tin cậy.

| Trạng thái | Ý nghĩa | Ví dụ | Cách diễn giải |
| --- | --- | --- | --- |
| **Zero** | Có datapoint hợp lệ với giá trị 0 | Error count = 0 trong cửa sổ có traffic | Không quan sát thấy lỗi thuộc phép đo đó |
| **No data** | Query không trả datapoint/series phù hợp | Không có time series cho service | Chưa đủ bằng chứng để kết luận |
| **Null / missing value** | Một field hoặc điểm trong chuỗi không có giá trị | Một bucket không có sample | Không được tự động thay bằng 0 |
| **Query error** | Query không thực thi thành công | Timeout, permission denied | Kết quả không đáng tin; cần xử lý lỗi query |
| **Stale data** | Có dữ liệu nhưng quá cũ so với yêu cầu | Last sample cách đây 20 phút | Trạng thái hiện tại chưa được quan sát |
| **Partial data** | Chỉ một phần nguồn/series trả dữ liệu | Một trong ba clusters mất scrape | Kết quả tổng hợp có thể đánh giá thấp tình trạng |

Một số giao diện hoặc datasource có thể biểu diễn trạng thái theo cách riêng. Người thiết kế cần kiểm tra response/data frame thực tế thay vì chỉ nhìn con số trên panel.

### 1.1. Zero có ý nghĩa khi phép đo vẫn hoạt động

Ví dụ, trong 5 phút vừa qua:
- Có 12.000 requests.
- Có 0 requests trả lỗi 5xx.
- Metrics pipeline vẫn scrape thành công và sample còn mới.

Trong bối cảnh này, `0` có thể là một phép đo có nghĩa: không quan sát thấy 5xx trong cửa sổ đó.

Ngược lại, nếu request counter không tồn tại, không có traffic counter, hoặc scrape target biến mất, thì `0` có thể là giá trị giả được tạo ra bởi dashboard hoặc query.

### 1.2. No data không phải zero

Giả sử query trả:

~~~text
Query A: 0
Query B: No data
~~~

Hai kết quả khác nhau:

- Query A có một sample với giá trị bằng 0.
- Query B không có sample nào để đọc.

Nếu panel dùng `or vector(0)` hoặc transformation thay null thành zero, Query B có thể bị biến thành 0 và mất dấu hiệu thiếu dữ liệu.

### 1.3. Null khác với chuỗi không có series

Một time series có thể tồn tại nhưng thiếu sample ở một số thời điểm. Đó là khoảng trống trong chuỗi. Một query khác có thể không tạo ra series nào cho service đang chọn. Một field trong table cũng có thể có giá trị null dù row vẫn tồn tại.

Hãy phân biệt:
- Series tồn tại, có khoảng trống.
- Series không tồn tại.
- Query trả một frame nhưng field rỗng.
- Query không trả frame.
- Query thất bại.

### 1.4. Query error không phải No data

Nếu Prometheus trả timeout, Loki trả lỗi tenant, hoặc Tempo không kết nối được, panel có thể hiện lỗi hoặc trạng thái không có dữ liệu tùy cách datasource/plugin xử lý. Không diễn giải query error thành service healthy.

### 1.5. Stale data không phải dữ liệu hiện tại

Một panel có thể vẫn giữ giá trị gần nhất hoặc hiển thị một sample cũ trong time range rộng. Nếu dữ liệu không còn được cập nhật, dashboard cần chỉ ra thời điểm sample cuối cùng hoặc freshness age.

### 1.6. Partial data cần được hiển thị theo phạm vi

Nếu dashboard tổng hợp 5 clusters nhưng chỉ 4 clusters trả dữ liệu, tổng error count có thể thấp hơn thực tế. Nên có panel riêng cho coverage/availability của từng nguồn hoặc từng cluster.

---

## 2. Mô hình suy luận trạng thái dịch vụ

### 2.1. Không suy ra Healthy chỉ từ một panel

Một service có thể có:
- Request rate bằng 0 vì không có traffic.
- Error rate bằng 0 vì không có request.
- Latency không có sample.
- Logs query rỗng.
- Không tìm thấy trace trong Tempo.

Tập hợp này không chứng minh service khỏe. Nó chỉ nói dashboard chưa có bằng chứng về request hoặc telemetry trong phạm vi đã chọn.

### 2.2. Bốn câu hỏi trước khi gán trạng thái

1. **Có dữ liệu không?** Query có trả sample/series/rows không?
2. **Dữ liệu có mới không?** Sample cuối cùng có nằm trong freshness window không?
3. **Dữ liệu có đủ phạm vi không?** Có đủ targets, instances, clusters và services mong đợi không?
4. **Dữ liệu có hợp lệ không?** Query và datasource có thành công, schema/labels có đúng không?

Chỉ sau khi trả lời các câu hỏi này mới đánh giá ngưỡng nghiệp vụ như error ratio hoặc latency.

### 2.3. Ma trận trạng thái đề xuất

| Trạng thái dashboard | Điều kiện minh họa | Cách trình bày |
| --- | --- | --- |
| **Healthy** | Telemetry mới, coverage đạt, phép đo hoạt động, SLI trong ngưỡng | Xanh/Healthy cùng thời điểm cập nhật |
| **Degraded** | Có dữ liệu mới nhưng một hoặc nhiều SLI vượt ngưỡng | Vàng/Degraded, nêu metric vi phạm |
| **No data / Unknown** | Không có sample cần thiết hoặc chưa xác minh được traffic | Trung tính, nêu rõ thiếu dữ liệu |
| **Stale** | Có sample nhưng vượt freshness threshold | Cảnh báo dữ liệu cũ và thời điểm cuối |
| **Partial** | Một phần targets/clusters/services không có telemetry | Nêu coverage, liệt kê phạm vi thiếu |
| **Query error** | Datasource/query lỗi hoặc quyền truy cập thất bại | Lỗi kỹ thuật, không kết luận service |
| **No traffic** | Có bằng chứng pipeline hoạt động nhưng không có requests | Hiển thị riêng, không tự gắn Healthy |

Các trạng thái là mô hình trình bày đề xuất. Tổ chức cần xác định threshold, freshness window và coverage target theo SLO, scrape interval, ingestion delay và loại ứng dụng.

### 2.4. Tách Service health khỏi Telemetry health

Nên có ít nhất hai khái niệm:

- **Service health:** request outcomes, latency, availability, dependency failures và SLI/SLO.
- **Telemetry health:** scrape/ingestion/exporter status, freshness, target coverage, collector queue/drop và datasource query health.

Service health không thể đáng tin nếu telemetry health không đạt. Dashboard có thể hiển thị hai trạng thái song song để người xem biết đang đánh giá service hay đang mất khả năng quan sát.

### 2.5. Ví dụ quyết định

Một service có error ratio 0% nhưng request count không có dữ liệu:
- Không hiển thị Healthy.
- Hiển thị No data hoặc No traffic pending verification.
- Kiểm tra `up`, target discovery, request counter và heartbeat.
- Nếu telemetry vẫn hoạt động và có bằng chứng không có traffic, hiển thị No traffic.
- Nếu service có traffic nhưng request metrics mất, hiển thị Telemetry gap/Partial.


---

## 3. Grafana: No data, null và giá trị hiển thị

### 3.1. No data trong panel

Khi query trả về rỗng, Grafana có thể hiển thị thông báo No data hoặc trạng thái trống tùy visualization, datasource và cấu hình panel. Nội dung này không giống một datapoint zero.

Trong panel editor, xem query response, data frame/fields, visualization type, no value/empty state, transformations và Query inspector để phân biệt empty response với lỗi.

### 3.2. Null value trong Time series

Một time series có thể có null/missing datapoints. Cách nối các khoảng trống ảnh hưởng trực quan:
- **Never:** giữ khoảng trống.
- **Always:** nối qua khoảng trống.
- **Threshold:** nối nếu khoảng trống đủ nhỏ theo cấu hình.

Tên tùy chọn có thể thay đổi theo Grafana version. Với dashboard giám sát, nối qua khoảng trống có thể làm người xem tưởng telemetry liên tục. Chỉ dùng khi có lý do hiển thị rõ và không che mất outage.

### 3.3. No value trong Stat/Gauge

Stat hoặc Gauge có thể có tùy chọn text hiển thị khi không có giá trị, thường gọi là **No value**. Có thể đặt thành:
- `No data`
- `Unknown`
- `Waiting for telemetry`
- `Not enough samples`

Tránh đặt No value thành `0` cho panel error count hoặc latency nếu zero không được query chứng minh.

### 3.4. Value mappings không thay thế logic dữ liệu

Value mapping có thể đổi 0 thành "No errors", 1 thành "Healthy", 2 thành "Degraded". Nhưng nếu query không trả datapoint và panel mặc định no value thành 0, mapping có thể biến No data thành "No errors". Hãy bảo đảm mapping áp dụng cho sample thực, còn no data giữ trạng thái riêng.

### 3.5. Thresholds chỉ đánh giá giá trị có mặt

Thresholds tô màu dựa trên giá trị. Nếu không có sample, threshold không tự chứng minh Healthy hay Alerting. Cần thiết kế empty state, no value và telemetry freshness riêng.

### 3.6. Transformations có thể che mất No data

Một số transformations có thể filter rows, join frames, reduce series, organize fields, replace values hoặc convert fields. Sau transformation, frame có thể rỗng dù query ban đầu có dữ liệu; hoặc null bị thay bằng 0.

Khi panel bất ngờ hiển thị zero/empty:
1. Xem query response ban đầu.
2. Tắt transformations từng bước.
3. Kiểm tra join keys và filter conditions.
4. Kiểm tra null replacement.
5. Xem frame sau mỗi transformation nếu phiên bản hỗ trợ inspect.

### 3.7. Không dùng "Connect null values" để lấp dữ liệu thiếu

Nối đường qua null là lựa chọn trực quan, không phải phép nội suy dữ liệu. Với availability/error signals, khoảng trống có thể chính là dấu hiệu quan trọng. Với counter rate, nối qua khoảng mất sample có thể gây hiểu nhầm về xu hướng. Mặc định an toàn cho panel health là thể hiện khoảng trống rõ ràng.

---

## 4. Prometheus: phân biệt zero với series không tồn tại

### 4.1. Time series chỉ xuất hiện khi có samples

Prometheus lưu time series theo metric name và label set. Một label set không có series trong query result có thể do target không được scrape, application chưa expose metric, series chỉ được tạo sau lần đầu có event, label value không khớp, series stale, metric bị đổi tên/relabel hoặc query selector sai.

Một query trả rỗng không tự nói nguyên nhân nào đúng.

### 4.2. up là tín hiệu kiểm tra scrape

~~~promql
up{job="checkout-api"}
~~~

Diễn giải:
- `1`: lần scrape gần nhất của target thành công.
- `0`: target được biết nhưng lần scrape thất bại.
- Không có series: target có thể không còn được discovery, selector không khớp, hoặc dữ liệu không tồn tại trong phạm vi query.

`up = 1` chỉ chứng minh scrape target trả lời được; không chứng minh ứng dụng xử lý requests đúng.

### 4.3. Zero do metric được expose khác với metric không xuất hiện

Counter `http_requests_total` có thể chỉ được tạo khi có request đầu tiên, tùy instrumentation. Nếu không có traffic, series có thể vắng mặt thay vì tồn tại với giá trị zero.

~~~promql
rate(http_requests_total{service_name="checkout-api"}[5m])
~~~

Query có thể trả empty vector. Không nên tự động coi kết quả này là 0 requests/s. Hãy kiểm tra metric initialization, target health và một heartbeat/traffic signal độc lập.

### 4.4. absent() và absent_over_time()

~~~promql
absent(up{job="checkout-api"})
~~~

`absent()` trả về một vector có giá trị 1 nếu biểu thức đầu vào không có series, và trả empty vector nếu có ít nhất một series. Nó hữu ích cho một selector cụ thể, nhưng không tạo inventory đầy đủ các services đáng lẽ phải tồn tại.

~~~promql
absent_over_time(up{job="checkout-api"}[10m])
~~~

`absent_over_time()` trả về vector nếu trong cửa sổ không có samples khớp. Chọn cửa sổ theo scrape interval, evaluation interval và ingestion delay; không dùng 10 phút làm ngưỡng mặc định cho mọi hệ thống.

### 4.5. or vector(0) có thể che lỗi thiếu dữ liệu

~~~promql
sum(rate(http_requests_total{service_name="checkout-api"}[5m])) or vector(0)
~~~

Biểu thức tạo zero khi vế trái rỗng. Điều đó chỉ phù hợp nếu đã xác minh target/pipeline hoạt động và mục tiêu query thật sự là biểu diễn "không có event nào được đếm". Nó cũng có thể che metric bị mất, selector sai, target biến mất, instrumentation chưa expose metric hoặc schema đổi.

Nếu dùng zero fallback, cần panel riêng cho telemetry health/freshness và ghi rõ ý nghĩa của zero.

### 4.6. absent() không phải công cụ inventory hoàn chỉnh

PromQL không tự biết service nào đáng lẽ phải tồn tại. Để phát hiện từng service/cluster bị thiếu, cần nguồn expected inventory như metric từ platform control plane, service catalog/exporter, target discovery metrics, heartbeat per service hoặc synthetic check theo danh sách services.

### 4.7. Đo freshness của sample

~~~promql
time() - timestamp(up{job="checkout-api"})
~~~

Giá trị là khoảng cách giữa thời điểm evaluation và timestamp sample gần nhất của series được chọn. Chú ý scrape timestamp, staleness semantics và số series trả về. Có thể đặt freshness threshold lớn hơn vài lần scrape interval để tránh cảnh báo do jitter ngắn.

### 4.8. Không nhầm rate() bằng zero với không có samples

`rate()` cần đủ samples trong range để tính tốc độ. Nếu chỉ có một sample hoặc không có series, kết quả có thể empty. Một counter không tăng nhưng vẫn được scrape có thể cho rate zero khi đủ dữ liệu.

Hãy kiểm tra raw counter, target `up` và sample count trước khi kết luận traffic bằng zero.


---

## 5. Loki: query logs rỗng không chứng minh service khỏe

### 5.1. Vì sao Loki có thể không trả logs?

Một LogQL query trả rỗng có thể do:
- Không có log entries trong time range.
- Service không phát logs hoặc log level/filter loại hết entries.
- Agent/collector không đọc hoặc không gửi logs.
- Labels/environment/service selector không khớp.
- Timestamp sai hoặc log đến muộn ngoài query window.
- Tenant, permissions hoặc datasource UID sai.
- Retention đã xóa dữ liệu.
- Query trả lỗi hoặc timeout.

No logs có thể là một kết quả hợp lệ, nhưng chỉ khi ingestion và query path đã được xác minh.

### 5.2. Phân biệt không có log với không có log khớp

Query:

~~~logql
{service_name="checkout-api", environment="production"} |= "error"
~~~

Không có kết quả chỉ chứng minh không có entries khớp selector, filter và time range. Service có thể đang ghi INFO logs, hoặc labels thực tế khác với query.

Thử theo trình tự:
1. Bỏ line filter, giữ selector.
2. Kiểm tra labels/streams có tồn tại.
3. Mở rộng time range vừa đủ.
4. Kiểm tra environment và tenant.
5. Kiểm tra log pipeline/agent health.
6. So với heartbeat log hoặc ingestion metrics.

### 5.3. Log count bằng zero và log query empty

LogQL metric query có thể đếm entries:

~~~logql
sum(count_over_time({service_name="checkout-api"}[5m]))
~~~

Kết quả zero cần được diễn giải theo query semantics và khả năng tạo series của metric query. Nếu không có streams/series, query có thể trả empty thay vì một sample zero. Không dùng panel mặc định để thay empty thành zero nếu chưa kiểm tra ingestion.

### 5.4. Dùng heartbeat logs có chủ đích

Một ứng dụng hoặc collector có thể phát một heartbeat log định kỳ. Tuy nhiên, không nên tạo log giả gây nhiễu production chỉ để làm panel có dữ liệu. Nếu dùng heartbeat:
- Định nghĩa nguồn chịu trách nhiệm.
- Dùng message/label ổn định, volume thấp.
- Có thể phân biệt heartbeat từ ứng dụng và heartbeat từ collector.
- Theo dõi độ trễ ingestion.
- Giữ retention và tenant scope phù hợp.

Heartbeat của collector chứng minh pipeline nhận heartbeat; nó không chứng minh mọi application logs đã được thu thập.

### 5.5. Query error và empty stream

Dùng Query inspector hoặc datasource diagnostics để phân biệt:
- Query thành công nhưng không có streams/entries.
- Query bị timeout.
- Loki trả lỗi syntax.
- Lỗi authorization/tenant.
- Backend unavailable.

Không dùng một panel No data duy nhất để gộp mọi loại lỗi.

---

## 6. Tempo: không tìm thấy trace không đồng nghĩa request không xảy ra

### 6.1. Nguyên nhân không tìm thấy trace

Tempo search hoặc trace ID lookup không trả kết quả có thể do:
- Request không được instrument.
- Trace context không được propagate.
- Sampling không giữ trace.
- SDK/Collector/exporter drop spans.
- Trace chưa được ingest hoặc chưa searchable.
- Trace đã hết retention.
- Trace ID format sai.
- Tenant/datasource/permissions không đúng.
- Query scope/time range hoặc attribute filter sai.

Vì vậy, "No traces found" chỉ mô tả kết quả tìm kiếm trong phạm vi và quyền hiện tại.

### 6.2. Sampling làm trace coverage khác request coverage

Nếu head/tail sampling chỉ giữ một phần traces, việc không tìm thấy một trace cụ thể không chứng minh request không xảy ra. Dashboard cần biết sampling policy và không dùng trace count như request count nếu chưa hiệu chỉnh.

### 6.3. Kiểm tra propagation

Nếu gateway có trace nhưng downstream không có spans, kiểm tra:
- W3C Trace Context headers.
- Instrumentation ở cả client và server.
- Async/message context propagation.
- Collector pipeline và exporter status.
- Sampling decisions giữa các services.

Một trace bị tách có thể xuất hiện dưới Trace ID khác hoặc thiếu quan hệ parent-child.

### 6.4. Trace search có thể trễ

Một trace mới gửi tới Tempo có thể chưa xuất hiện ngay trong search do ingest/indexing pipeline. So thời điểm event, export, backend ingest và search visibility trước khi đánh giá mất trace.

### 6.5. Không dùng trace absence làm service health signal duy nhất

Trace sampling và retention làm trace presence không nhất thiết đầy đủ. Dùng metrics/synthetic checks để đánh giá request population; dùng trace để điều tra một request cụ thể hoặc exemplar đã được giữ.


---

## 7. Heartbeat, synthetic checks và telemetry coverage

### 7.1. Heartbeat xác nhận một pipeline cụ thể

Một heartbeat metric có thể được cập nhật định kỳ bởi application, exporter hoặc collector. Ví dụ:

~~~promql
time() - app_heartbeat_timestamp_seconds{service_name="checkout-api"}
~~~

Giá trị gần 0 cho biết timestamp heartbeat gần thời điểm query. Nếu không có series, heartbeat metric cũng có thể bị mất; hãy theo dõi sự hiện diện của heartbeat và trạng thái scrape độc lập.

Một heartbeat do collector phát chỉ chứng minh collector hoạt động. Để xác minh ứng dụng, heartbeat phải được phát từ ứng dụng hoặc một synthetic request đi qua đường xử lý thực tế.

### 7.2. Synthetic checks

Synthetic check gửi request định kỳ tới một endpoint hoặc user journey:
- Kiểm tra DNS/TLS/network.
- Kiểm tra HTTP response.
- Đo latency.
- Xác nhận dependency quan trọng nếu phù hợp.
- Ghi kết quả vào metrics và/hoặc logs.

Synthetic check bổ sung bằng chứng khi không có traffic người dùng. Nó không thay thế real user monitoring và không chứng minh mọi request path đều khỏe.

### 7.3. Target coverage

Nếu có expected target inventory, tính coverage:

~~~text
coverage = observed healthy targets / expected targets
~~~

Ví dụ expected 10 targets, chỉ 8 target có series scrape success: coverage 80%. Dashboard nên hiển thị cả tử số/mẫu số và danh sách target thiếu nếu có thể.

Không chỉ tính tỷ lệ trên các targets đang được discovery; nếu discovery mất hẳn một nhóm, mẫu số cũng có thể giảm và tỷ lệ vẫn hiển thị 100%. Expected inventory cần đến từ một nguồn độc lập đủ tin cậy.

### 7.4. Theo dõi telemetry pipeline

Các tín hiệu nên cân nhắc:
- Prometheus scrape health và target discovery.
- OpenTelemetry Collector receiver/exporter accepted/refused/sent/failed spans.
- Queue size, retry và dropped telemetry.
- Loki ingestion rate, rejected entries và distributor/ingester health.
- Tempo received spans, failed exports, distributor/ingester health.
- Datasource query latency/error rate.

Tên metric cụ thể phụ thuộc component/version và deployment. Dùng metrics chính thức của từng thành phần, không giả định tên giống nhau ở mọi distribution.

### 7.5. Freshness phải đo tại đúng tầng

Có thể có nhiều độ trễ:
- Event tạo ra ở ứng dụng.
- Agent đọc log/SDK export telemetry.
- Collector nhận và gửi.
- Backend ingest.
- Query/index nhìn thấy dữ liệu.
- Grafana refresh và render.

Một dashboard chỉ đo thời điểm refresh không thể suy ra ingestion freshness. Nếu cần freshness end-to-end, dùng event/heartbeat timestamp từ nguồn và kiểm tra sample visibility.

---

## 8. Thiết kế dashboard biểu diễn trạng thái thiếu dữ liệu

### 8.1. Đặt telemetry coverage gần trạng thái service

Một dashboard ứng dụng nên hiển thị:
1. Service health/SLI.
2. Telemetry health/freshness.
3. Target/instance coverage.
4. Traffic/no traffic.
5. Logs/trace availability.
6. Query/data source errors.

Người xem cần biết trạng thái service được tính trên bao nhiêu dữ liệu và thời điểm cập nhật cuối.

### 8.2. Ví dụ bố cục

~~~text
Application dashboard: checkout-api

Header:
  Service: checkout-api
  Environment: production
  Time range: Last 1 hour
  Last telemetry update: 14:03:10

Row 1 — Service signals:
  Request rate
  Error ratio
  p95 latency
  Synthetic check

Row 2 — Telemetry coverage:
  Prometheus targets: 8 / 8
  Metrics freshness: 12s
  Loki heartbeat age: 18s
  Tempo ingest status: available

Row 3 — Diagnostics:
  Recent logs
  Error traces / exemplars
  Collector drops / scrape failures
~~~

Đây là bố cục tham khảo. Nếu Tempo có sampling, "trace availability" nên nói rõ là search/ingest status hoặc sample traces, không phải phần trăm toàn bộ requests có trace.

### 8.3. Thông điệp No data nên hướng dẫn hành động

Ví dụ:
- **No data:** Không có samples cho service/environment trong time range này. Kiểm tra traffic, labels và target discovery.
- **Stale:** Sample cuối cùng cách đây 12 phút; kiểm tra scrape/ingestion pipeline.
- **Partial:** 8/10 targets có dữ liệu; xem danh sách targets thiếu.
- **Query error:** Datasource trả lỗi; kiểm tra quyền, tenant, endpoint và query.
- **No traffic:** Synthetic check và telemetry heartbeat hoạt động, nhưng không ghi nhận user requests.

Tránh thông báo chung chung như "N/A" nếu người trực ca cần hành động tiếp theo.

### 8.4. Phân biệt No traffic và No telemetry

| Bằng chứng | Trạng thái phù hợp |
| --- | --- |
| Synthetic check thành công, scrape/heartbeat mới, request count bằng 0 | No traffic |
| Scrape target mất, heartbeat stale, request metrics rỗng | Telemetry gap/Unknown |
| Một số instances có dữ liệu, số khác mất | Partial coverage |
| Query lỗi authorization/timeout | Query error |
| Có requests và SLI trong ngưỡng, coverage đầy đủ | Healthy |
| Có dữ liệu mới và SLI vượt ngưỡng | Degraded |

### 8.5. Gắn thời điểm cập nhật cuối

Nếu hiển thị "Last updated", cần xác định đó là:
- Grafana panel refresh time.
- Timestamp sample cuối cùng.
- Event time.
- Backend ingest/receive time.

Đừng dùng dashboard refresh time thay cho data freshness. Hai thời điểm này trả lời hai câu hỏi khác nhau.

### 8.6. Dùng State timeline/Status history khi phù hợp

State timeline hoặc Status history có thể biểu diễn Healthy/Degraded/No data/Unknown theo thời gian. Chuyển đổi trạng thái nên dựa trên một query đã xác định rõ missing-data semantics.

Không để null bị ép thành giá trị enum "Healthy". Khi thiếu state, hãy để khoảng trống hoặc map thành Unknown theo quy tắc có chủ đích.

### 8.7. Giữ màu sắc nhất quán

Một quy ước ví dụ:
- Green: Healthy, có telemetry mới.
- Yellow: Degraded hoặc Partial.
- Red: Confirmed failure/critical SLI breach.
- Gray: Unknown/No data.
- Purple/neutral: Query error hoặc trạng thái kỹ thuật riêng, nếu design system quy định.

Màu phải đi cùng label text/icon và mô tả; không chỉ dựa vào màu vì dashboard có thể được xem trong điều kiện accessibility khác nhau.

### 8.8. Không để panel trống mà không có context

Mỗi panel quan trọng nên:
- Có title nêu metric/scope.
- Hiển thị đơn vị và time range.
- Có no-value message.
- Có link tới datasource/Explore hoặc runbook.
- Có query error được xử lý rõ.
- Có note về sampling/aggregation khi cần.

---

## 9. Grafana alerting: No Data và Error là trạng thái riêng

### 9.1. Alert condition khác data availability

Một alert condition đánh giá biểu thức và ngưỡng. Nếu query không trả dữ liệu, Grafana không có giá trị để so sánh threshold. Nếu query lỗi, biểu thức cũng không được đánh giá thành công.

Do đó alert rule cần xử lý riêng:
- Normal/Healthy condition.
- Alerting condition.
- No Data.
- Error.

### 9.2. No Data state

Trong Grafana-managed alert rules, có cấu hình cho hành vi khi query trả No Data. Các lựa chọn thường gặp gồm:
- **No Data:** giữ trạng thái No Data và phát notification theo routing policy.
- **Alerting:** coi No Data như trạng thái alerting.
- **Normal/OK:** coi No Data như normal — chỉ dùng nếu có lý do rõ và rủi ro đã được chấp nhận.
- **Keep Last State:** giữ trạng thái trước đó trong một số cấu hình/phiên bản.

Tên hiển thị và lựa chọn có thể thay đổi theo Grafana version. Với alert giám sát service critical, không nên mặc định No Data thành Normal vì có thể che mất telemetry outage.

### 9.3. Error state

Khi query evaluation gặp lỗi như timeout, datasource unavailable hoặc permission error, alert rule có thể có cấu hình riêng cho execution error. Giữ Error/Alerting hoặc Keep Last State tùy quy trình vận hành; không biến query error thành một phép đo zero.

### 9.4. Missing series và No Data không luôn giống nhau

Một query trả một số series nhưng thiếu một label set cụ thể có thể không được xem là toàn bộ query No Data. Ví dụ 9 services có dữ liệu, service thứ 10 biến mất. Alert rule cần biết danh sách services mong đợi để phát hiện từng instance/service bị thiếu.

Dùng expected inventory hoặc heartbeat per service thay vì chỉ kiểm tra query tổng có trả bất kỳ series nào.

### 9.5. Alert cho target scrape failure

Ví dụ:

~~~promql
up{job="checkout-api"} == 0
~~~

Phát hiện target đã được discovery nhưng scrape thất bại. Để phát hiện không còn series:

~~~promql
absent(up{job="checkout-api"})
~~~

Hai trường hợp cần alert/triage khác nhau. Query thứ hai không thay thế inventory nếu có nhiều targets/instances.

### 9.6. Alert cho telemetry stale

Có thể tạo rule dựa trên heartbeat age:

~~~promql
time() - app_heartbeat_timestamp_seconds{service_name="checkout-api"} > 120
~~~

Ngưỡng 120 giây chỉ là ví dụ. Chọn theo heartbeat cadence, evaluation interval và độ trễ cho phép. Cũng cần phát hiện series heartbeat biến mất hoàn toàn bằng inventory/absence check.

### 9.7. Alert cho missing telemetry riêng với service SLI

Nên có các rule riêng:
- Service error ratio/latency vượt SLO.
- Prometheus target scrape failure.
- Application heartbeat stale/missing.
- Collector export failures/drop.
- Loki ingestion gap.
- Tempo ingestion/export health.
- Datasource/query error nếu nền tảng hỗ trợ.

Khi telemetry mất, gửi cảnh báo "observability data unavailable" để người trực ca biết không thể xác nhận service health.

### 9.8. No Data notification cần có owner và runbook

Notification nên nói:
- Datasource/rule nào không có dữ liệu.
- Service/environment/cluster liên quan.
- Thời gian bắt đầu.
- Query/labels được kiểm tra.
- Link dashboard và runbook.
- Owner xử lý telemetry pipeline.

Không gửi alert No Data chung cho mọi panel mà thiếu scope; dễ tạo noise và không xác định được ai xử lý.


---

## 10. Quy trình chẩn đoán khi panel hiển thị No data hoặc zero bất thường

### 10.1. Xác nhận trạng thái query trước

1. Mở panel editor.
2. Xem datasource và query text.
3. Mở Query inspector.
4. Kiểm tra request, response, status và error.
5. Xác định query trả empty, null, zero hay lỗi.
6. Tạm tắt transformations để xem kết quả gốc.
7. Kiểm tra time range và dashboard variables.

Không bắt đầu bằng cách đổi No value thành 0 hoặc sửa threshold.

### 10.2. Kiểm tra labels và scope

Với Prometheus: xem metric có tồn tại không, kiểm tra label names/values, so selector sau variable interpolation, kiểm tra scrape target và `up`.

Với Loki: bỏ line filters trước, kiểm tra streams/labels, environment, tenant, timestamp và ingestion/collector status.

Với Tempo: thử tìm theo Trace ID trực tiếp, kiểm tra TraceQL scope, sampling, retention, permissions và xác nhận trace đã ingest/searchable.

### 10.3. Kiểm tra freshness

Đối chiếu timestamp sample cuối, scrape interval, export/ingestion delay, dashboard time range, refresh interval và backend query visibility.

Một time range rộng có thể hiển thị dữ liệu cũ. Chọn Last 5 minutes nhưng query chỉ có sample 30 phút trước cần được biểu diễn là stale/no data theo freshness rule, không phải healthy.

### 10.4. Kiểm tra expected inventory

Nếu panel tổng hợp nhiều services:
- Lấy danh sách service/targets mong đợi từ nguồn độc lập.
- So với danh sách thực tế có series.
- Tìm service hoặc cluster bị mất.
- Tính coverage theo expected set.
- Phân biệt "không có service nào" với "một service bị mất".

Query tổng có dữ liệu không chứng minh mọi thành phần đều có dữ liệu.

### 10.5. Kiểm tra transformations

Nếu query response có dữ liệu nhưng panel trống:
1. Kiểm tra frame names và field names.
2. Kiểm tra Join by field có key tương ứng không.
3. Kiểm tra Filter data by values.
4. Kiểm tra Reduce/Group by.
5. Kiểm tra Replace values có thay null/empty không.
6. Bật lại từng transformation và so kết quả.

Không để join failure hoặc filter mismatch bị hiển thị như service không có traffic.

### 10.6. Ghi lại kết luận có mức độ tin cậy

Một incident note nên ghi panel/query và datasource, service/environment/time range, query status và response type, sample timestamp/freshness, target/instance coverage, signals độc lập đã đối chiếu, kết luận và bằng chứng còn thiếu.

---

## 11. Quy trình thực hành A — Phân biệt zero và No data

**Mục tiêu:** Xác nhận panel không ép query rỗng thành zero.

1. Tạo panel Stat trong dashboard test.
2. Query một metric có sample bằng zero.
3. Xác nhận panel hiển thị zero.
4. Chọn một label selector không tồn tại.
5. Xác nhận query trả empty/no data.
6. Đặt No value thành "Unknown".
7. Thêm value mapping cho zero sample.
8. Kiểm tra empty result vẫn hiển thị Unknown.
9. Thử transformation Replace values.
10. Ghi lại khác biệt giữa zero sample và empty result.

**Tiêu chí đạt:** Không dùng value mapping hoặc no-value default để biến empty result thành zero.

## 12. Quy trình thực hành B — Phát hiện scrape target mất

**Mục tiêu:** Phân biệt target down với target biến mất khỏi discovery.

1. Chọn một job Prometheus trong staging.
2. Query `up{job="..."}`.
3. Ghi nhận target có sample 1.
4. Làm cho endpoint test không scrape được theo quy trình staging.
5. Quan sát `up = 0`.
6. Tạm dừng target discovery hoặc dùng target test riêng để quan sát trường hợp series biến mất.
7. So với `absent(up{job="..."})`.
8. Kiểm tra expected target inventory.
9. Thiết kế hai cảnh báo riêng cho scrape failure và missing target.
10. Khôi phục target và xác nhận trạng thái phục hồi.

**Tiêu chí đạt:** Phân biệt target được biết nhưng scrape fail với selector không còn series.

## 13. Quy trình thực hành C — Thiết kế dashboard No data/Partial/Stale

**Mục tiêu:** Tạo trạng thái dễ hiểu cho người trực ca.

1. Tạo panel request rate, error ratio và p95 latency.
2. Thêm panel telemetry heartbeat/freshness.
3. Thêm panel target coverage.
4. Cấu hình No value text là Unknown/No data.
5. Chọn null handling giữ khoảng trống cho health signals.
6. Tạo trạng thái Partial khi coverage thấp hơn mục tiêu.
7. Hiển thị timestamp sample cuối.
8. Thêm link tới Prometheus/Loki/Tempo Explore.
9. Thử query empty, stale và partial trong staging.
10. Review wording và màu sắc với người vận hành.

**Tiêu chí đạt:** Người xem phân biệt được service failure với observability gap.

## 14. Quy trình thực hành D — Kiểm tra alert No Data và Error

**Mục tiêu:** Xác minh alert rule không coi thiếu dữ liệu là bình thường.

1. Tạo alert rule test với metric có dữ liệu.
2. Xác định behavior khi query trả No Data.
3. Cấu hình No Data state theo policy.
4. Tạo tình huống query không trả series.
5. Kiểm tra notification/state history.
6. Tạo tình huống query error hoặc datasource unavailable ở môi trường test.
7. Kiểm tra execution error state.
8. Xác nhận notification chỉ rõ datasource/rule/service.
9. Thêm runbook link và owner.
10. Khôi phục datasource/query và xác nhận trạng thái trở lại bình thường.

**Tiêu chí đạt:** No Data và Error được xử lý riêng, không âm thầm trở thành Healthy.

---

## 15. Case study 1 — Error rate 0% vì metrics mất

### Bối cảnh

Một dashboard hiển thị error rate 0%. Request rate và target health đều trống sau rollout.

### Nguyên nhân

Query dùng zero fallback nên empty vector bị biến thành 0. Scrape target đã biến mất khỏi discovery.

### Cách xử lý

- Bỏ zero fallback khỏi panel health.
- Kiểm tra up và target inventory.
- Thêm heartbeat/freshness panel.
- Biểu diễn No data/Telemetry gap.
- Tạo alert missing target.

**Bài học:** 0% chỉ có ý nghĩa khi query có dữ liệu hợp lệ và coverage đủ.

---

## 16. Case study 2 — Không có traffic trong đêm

### Bối cảnh

Một internal service không có user requests trong khoảng 02:00–04:00. Dashboard hiện No data.

### Điều tra

- Synthetic check vẫn thành công.
- Prometheus scrape và heartbeat mới.
- Target coverage đủ.
- Request counter không tăng hoặc không có series do instrumentation khởi tạo theo event.
- Logs pipeline vẫn nhận heartbeat.

### Kết luận

Có thể hiển thị No traffic khi các bằng chứng telemetry độc lập đều khỏe. Không gắn Healthy chỉ vì error rate zero.

---

## 17. Case study 3 — Một cluster mất telemetry nhưng tổng vẫn xanh

### Bối cảnh

Dashboard gộp 3 clusters. Hai cluster có metrics bình thường, cluster thứ ba mất scrape. Error ratio tổng vẫn dưới threshold.

### Nguyên nhân

Aggregation chỉ tính những series còn tồn tại, không biết cluster bị mất khỏi kết quả.

### Cải tiến

- Dùng expected cluster inventory.
- Hiển thị coverage 2/3.
- Tách Partial khỏi Healthy.
- Alert cluster heartbeat/target absence.
- Drill-down tới cluster bị thiếu.

---

## 18. Case study 4 — Loki query rỗng do filter sai

### Bối cảnh

Logs panel không có dữ liệu nhưng Prometheus cho thấy service có traffic.

### Nguyên nhân

Loki dùng label service, dashboard query dùng service_name. Một line filter cũng loại hết logs vì ứng dụng ghi lowercase error trong khi query tìm ERROR.

### Cải tiến

- Xem labels thực tế.
- Bỏ line filter để xác nhận streams.
- Chuẩn hóa field mapping.
- Dùng filter không phân biệt hoa thường khi thật sự cần.
- Hiển thị query error/No data riêng.

---

## 19. Case study 5 — Tempo không tìm thấy trace vì sampling

### Bối cảnh

Một log record có trace ID nhưng Tempo lookup trả No trace found.

### Nguyên nhân có thể

Sampling đã loại trace, export bị drop, trace chưa searchable hoặc retention đã hết.

### Cách xử lý

- Kiểm tra sampling policy.
- So SDK/Collector export health.
- Xác minh Trace ID format.
- Kiểm tra time range/tenant/permissions.
- Dùng metrics để đánh giá traffic/error population.

**Bài học:** Không dùng trace absence để chứng minh request không xảy ra.

---

## 20. Case study 6 — Query error bị hiển thị như No data

### Bối cảnh

Một panel Loki không có dữ liệu sau khi datasource token hết hạn. Dashboard dùng chung thông điệp No data cho cả empty response và authorization error.

### Hậu quả

Người vận hành kiểm tra service và deployment trong khi lỗi thực tế nằm ở datasource credentials.

### Cải tiến

- Kiểm tra Query inspector và datasource error.
- Hiển thị Query error riêng.
- Đưa datasource UID/tenant vào context của notification.
- Giao owner cho credential/connection.
- Không đổi query error thành zero hoặc Healthy.

---

## 21. Case study 7 — Panel vẫn hiển thị sample cũ

### Bối cảnh

Dashboard time range rộng vẫn có một điểm metrics cuối cùng từ 40 phút trước. Người xem tưởng service đang khỏe.

### Nguyên nhân

Panel hiển thị sample gần nhất nhưng không có freshness check. Auto-refresh chạy lại query nhưng không tạo dữ liệu mới.

### Cải tiến

- Tính sample age.
- Đặt freshness threshold theo scrape cadence.
- Hiển thị timestamp sample cuối.
- Chuyển trạng thái sang Stale khi vượt ngưỡng.
- Theo dõi scrape/ingestion pipeline.

---

## 22. Case study 8 — Một service biến mất khỏi aggregation

### Bối cảnh

Dashboard tính error ratio bằng cách sum mọi services có series. Một service ngừng expose metrics nên bị loại khỏi cả numerator và denominator.

### Hậu quả

Tỷ lệ tổng vẫn thấp và không phản ánh service đã mất telemetry.

### Cải tiến

- So với expected service inventory.
- Tính coverage theo service.
- Hiển thị Partial khi thiếu service.
- Alert heartbeat/series absence cho từng service.
- Không dùng aggregation trên observed series làm bằng chứng đầy đủ.


---

## 23. Câu hỏi tự kiểm tra

### Câu 1 — Zero

Khi nào error count bằng zero là một phép đo có ý nghĩa?

### Câu 2 — No data

Query không trả series có đồng nghĩa giá trị metric bằng zero không?

### Câu 3 — Null

Null trong một datapoint khác gì với một query không trả frame?

### Câu 4 — Query error

Vì sao query timeout không được hiển thị như Healthy?

### Câu 5 — Stale data

Dashboard nên biểu diễn dữ liệu cũ thế nào?

### Câu 6 — Partial data

Một cluster mất telemetry nhưng hai cluster còn lại có dữ liệu. Có thể hiển thị tổng trạng thái Healthy không?

### Câu 7 — Service health

Service health khác Telemetry health thế nào?

### Câu 8 — No traffic

Cần bằng chứng nào để phân biệt No traffic với No telemetry?

### Câu 9 — Grafana No value

No value của Stat panel có nên mặc định thành 0 không?

### Câu 10 — Value mapping

Vì sao value mapping 0 thành Healthy có thể gây hiểu nhầm?

### Câu 11 — Null connection

Nối đường qua null có thể che giấu điều gì?

### Câu 12 — Transformations

Nếu query có data nhưng panel trống, cần kiểm tra gì?

### Câu 13 — Prometheus up

up = 0 khác với không có series up như thế nào?

### Câu 14 — absent()

Hàm absent() phát hiện điều gì?

### Câu 15 — absent_over_time()

Hàm absent_over_time() khác absent() ở điểm nào?

### Câu 16 — Zero fallback

Vì sao or vector(0) có thể che mất telemetry gap?

### Câu 17 — Rate

rate() trả empty có chứng minh traffic bằng zero không?

### Câu 18 — Loki

Loki query rỗng có chứng minh ứng dụng không ghi logs không?

### Câu 19 — Tempo

Không tìm thấy trace có chứng minh request không xảy ra không?

### Câu 20 — Sampling

Sampling ảnh hưởng cách diễn giải trace coverage thế nào?

### Câu 21 — Heartbeat

Heartbeat do collector phát chứng minh điều gì và không chứng minh điều gì?

### Câu 22 — Synthetic check

Synthetic check có thay thế real user traffic metrics không?

### Câu 23 — Expected inventory

Vì sao cần expected target/service inventory?

### Câu 24 — Freshness

Dashboard refresh time có giống timestamp sample cuối không?

### Câu 25 — Alert No Data

Alert rule nên xử lý No Data riêng với Error không?

### Câu 26 — Missing series

Query có 9/10 services trả dữ liệu có thể vẫn bị coi là có data tổng thể không?

### Câu 27 — Alert absence

up == 0 và absent(up) phát hiện hai tình huống nào?

### Câu 28 — Dashboard status

Điều kiện nào cần có trước khi gắn Healthy?

### Câu 29 — Logs heartbeat

Heartbeat logs có chứng minh mọi application logs đã được ingest không?

### Câu 30 — Trace health

Vì sao không nên dùng số trace tìm thấy làm request count nếu có sampling?

---

## 24. Đáp án tham khảo

1. Khi query có samples mới, coverage đủ, traffic/denominator được xác minh và error count thực sự bằng zero.
2. Không. No series là không có datapoint; zero là một sample có giá trị 0.
3. Null là field/point thiếu trong frame hoặc series; query không trả frame là không có kết quả ở cấp query.
4. Timeout nghĩa là phép đo không được đánh giá thành công; không có bằng chứng về trạng thái service.
5. Hiển thị Stale, sample age/timestamp cuối và hướng kiểm tra ingestion.
6. Không. Cần hiển thị Partial và coverage, vì một phần hệ thống chưa được quan sát.
7. Service health đánh giá request/SLI; Telemetry health đánh giá khả năng thu thập và truy vấn bằng chứng.
8. Pipeline/heartbeat/synthetic check vẫn mới và target coverage đủ, đồng thời request counter thực sự không tăng.
9. Không, trừ khi query có zero sample thật và semantics đã rõ.
10. Empty result có thể bị panel mặc định thành zero rồi được map thành Healthy dù không có dữ liệu.
11. Khoảng mất telemetry hoặc outage trong chuỗi thời gian.
12. Query frames, join keys, filters, reduce/grouping, null replacement và transformations.
13. up=0 là target được discovery nhưng scrape thất bại; không có series có thể là target biến mất hoặc selector/range không khớp.
14. Không có series nào khớp biểu thức đầu vào tại evaluation.
15. absent_over_time kiểm tra không có samples trong một cửa sổ thời gian; absent kiểm tra vector hiện tại.
16. Nó biến empty vector thành zero và có thể che metric/target bị mất.
17. Không. rate cần đủ samples; empty có thể do thiếu series hoặc không đủ samples.
18. Không. Có thể do selector/filter/time range/tenant/retention hoặc ingestion pipeline.
19. Không. Sampling, propagation, export, retention và search delay có thể làm trace không xuất hiện.
20. Trace chỉ là sample theo policy, không nhất thiết bao phủ mọi requests.
21. Nó chứng minh thành phần phát heartbeat và đường pipeline nhận heartbeat; không chứng minh mọi application telemetry đều đến.
22. Không. Synthetic check bổ sung kiểm tra chủ động; real user traffic vẫn cần đo riêng.
23. Để biết thành phần nào đáng lẽ phải có dữ liệu nhưng đang biến mất khỏi kết quả.
24. Không. Refresh time là thời điểm Grafana chạy query; sample timestamp là thời điểm dữ liệu được ghi.
25. Có. No Data và query execution Error có nguyên nhân và cách xử lý khác nhau.
26. Có. Query tổng thể có thể có data dù một service bị mất; cần inventory và coverage.
27. up==0 phát hiện target được biết nhưng scrape fail; absent(up) phát hiện selector không còn series.
28. Telemetry mới, query thành công, coverage đạt, phép đo hoạt động và SLI nằm trong ngưỡng.
29. Không. Nó chỉ xác nhận nguồn heartbeat và pipeline của heartbeat; các log khác vẫn có thể bị drop.
30. Sampling có thể chỉ giữ một phần traces nên trace count không đại diện toàn bộ request population.

---

## 25. Checklist trước khi công bố dashboard ứng dụng

### Semantics dữ liệu

- [ ] Zero và No data được phân biệt rõ.
- [ ] Null/missing values không tự động thành zero.
- [ ] Query error có trạng thái riêng.
- [ ] Stale data có freshness threshold.
- [ ] Partial data có coverage indicator.
- [ ] No traffic chỉ được xác nhận bằng telemetry độc lập.

### Prometheus

- [ ] Có panel scrape target health.
- [ ] Phân biệt up=0 với series absence.
- [ ] absent/absent_over_time được dùng theo đúng mục tiêu.
- [ ] Zero fallback có lý do và có telemetry health panel hỗ trợ.
- [ ] Request/error rates có đủ samples và denominator.
- [ ] Freshness được đo theo sample timestamp.
- [ ] Expected targets/services được đối chiếu.

### Loki và Tempo

- [ ] Logs query empty được kiểm tra labels/filter/time range.
- [ ] Loki query error khác empty streams.
- [ ] Log heartbeat không bị coi là bằng chứng của mọi logs.
- [ ] Tempo sampling/retention/propagation được tính đến.
- [ ] Không dùng trace count thay request count khi sampling.
- [ ] Tenant/permissions/datasource UID được kiểm tra.

### Grafana panels

- [ ] No value có text như Unknown/No data.
- [ ] Value mappings không biến empty result thành Healthy.
- [ ] Null connection không che khoảng trống quan trọng.
- [ ] Transformations được kiểm tra với empty frames.
- [ ] Last sample timestamp được phân biệt với dashboard refresh time.
- [ ] Panel có message hướng dẫn điều tra và link phù hợp.

### Alerting và vận hành

- [ ] No Data và Error state được cấu hình riêng.
- [ ] Missing series được phát hiện theo expected inventory.
- [ ] Telemetry alerts tách khỏi service SLI alerts.
- [ ] Notification có service/environment/datasource/owner.
- [ ] Có runbook và quy trình xác minh/khôi phục.
- [ ] Dashboard được test với zero, empty, stale, partial và query error.
- [ ] Màu sắc đi cùng label text, không dựa riêng vào màu.

---

## 26. Tổng kết và tài liệu tham khảo

Dashboard ứng dụng cần biểu diễn trung thực mức độ quan sát được của hệ thống:

- **Zero** là một sample có giá trị 0; **No data** là không có sample phù hợp.
- **Null**, **Query error**, **Stale** và **Partial** có ý nghĩa khác nhau và cần trạng thái riêng.
- Prometheus `up`, `absent()` và `absent_over_time()` giúp phát hiện scrape failure hoặc series absence, nhưng expected inventory vẫn cần được xác định độc lập.
- Loki query rỗng có thể do filter, labels, ingestion, tenant, timestamp hoặc retention.
- Tempo trace không tìm thấy có thể do sampling, propagation, export, search delay hoặc retention.
- Grafana No value, value mappings, null handling và transformations phải giữ nguyên ý nghĩa của dữ liệu.
- Alerting cần xử lý No Data và Error riêng, đồng thời phát hiện missing services/targets theo expected inventory.
- Chỉ hiển thị Healthy khi telemetry đủ mới, đủ phạm vi, query thành công và SLI có bằng chứng.

Quy trình thiết kế nên là:

**Xác minh query semantics → kiểm tra freshness và coverage → tách Service health khỏi Telemetry health → biểu diễn No data/Unknown/Partial/Stale rõ ràng → cấu hình alert → kiểm thử các tình huống thiếu dữ liệu.**

Tài liệu tham khảo:

- [Grafana — No data and error states for alert rules](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/)
- [Grafana — Configure alert rule evaluation behavior](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/)
- [Grafana — Stat visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/stat/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Prometheus — Query functions: absent and absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Grafana Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/)
- [Grafana Loki — Query troubleshooting](https://grafana.com/docs/loki/latest/query/troubleshoot-query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Collector — Internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)


---


