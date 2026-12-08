# Liên kết thay đổi trạng thái với mốc triển khai hoặc sự cố

> **Chương:** Phân bố và trạng thái  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Bối cảnh:** Sử dụng Grafana để nối trạng thái dịch vụ với các mốc deployment, incident, rollback và thay đổi cấu hình. Bài tập trung vào State timeline, Status history, annotations và điều tra bằng Prometheus, Loki, Tempo hoặc nguồn tương thích; kết hợp Explore, panels, variables, transformations, data links, phân quyền và provisioning.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **trạng thái vận hành**, **mốc thay đổi hệ thống** và **giả thuyết về nguyên nhân**.
2. Chọn **State timeline** hoặc **Status history** để làm rõ thời điểm và thời lượng của các trạng thái Healthy, Degraded, Down, Recovering và Unknown.
3. Gắn annotation cho deployment started/completed, rollback, incident declared/resolved với đúng thời gian, service và môi trường.
4. Đồng bộ time range, timezone và variables để so sánh trước–trong–sau rollout.
5. Dùng PromQL, LogQL, TraceQL để đối chiếu một status transition với 5xx ratio, traffic, latency, lỗi ứng dụng và traces.
6. Nhận biết độ trễ giữa event source, scrape, ingestion, query và thời điểm người dùng nhìn thấy biểu đồ.
7. Xử lý **No data, stale sample, flapping, lỗi nhãn, sai step và sai cửa sổ rate** mà không suy diễn thành trạng thái khỏe.
8. Lập timeline sự cố có bằng chứng truy vết, diễn đạt chính xác mức tin cậy của kết luận.
9. Thiết kế dashboard có đường điều tra cho người trực và có thể bảo trì bằng provisioning, phân quyền thích hợp.

**Câu hỏi trọng tâm:** “Trạng thái đổi lúc nào, thay đổi nào đã diễn ra gần mốc đó, và dữ liệu có đủ để kết luận một sự kiện gây ra sự kiện kia không?”

## 2. Ba lớp thông tin khác nhau trên một trục thời gian

Một dashboard hiệu quả cần có **ba lớp**:

| Lớp | Ví dụ | Nguồn thường có | Điều có thể kết luận |
|---|---|---|---|
| **Health / trạng thái dịch vụ** | Healthy → Degraded → Down | Prometheus metrics, probe, SLI, state rule | Quy tắc health nào được đáp ứng tại mốc nào |
| **Event / thay đổi** | Deploy start, deploy complete, feature flag, rollback | CI/CD, GitOps, annotation, change log | Một tác động hệ thống đã được ghi nhận khi nào |
| **Evidence / tín hiệu điều tra** | 5xx tăng, p95 tăng, payment timeout, slow span | Prometheus, Loki, Tempo | Hệ thống thay đổi ra sao và những giả thuyết nào được hỗ trợ |

Đừng trộn những nhãn này. **Deploy successful** là trạng thái công việc của pipeline, **service Healthy** là đánh giá về ứng dụng, và **incident Resolved** là kết quả của quy trình ứng cứu. Ba loại trạng thái có thể xảy ra ở những thời điểm khác nhau.

~~~mermaid
flowchart LR
    A["CI/CD, GitOps, incident tool"] --> B["Deployment và incident events"]
    C["Application, exporter, synthetic probe"] --> D["Prometheus metrics"]
    C --> E["Loki logs"]
    C --> F["Tempo traces"]
    B --> G["Grafana annotations/event table"]
    D --> H["State timeline + Time series"]
    E --> I["Explore logs"]
    F --> J["Explore traces"]
    G --> K["Đối chiếu cùng trục thời gian"]
    H --> K
    I --> K
    J --> K
    K --> L["Giả thuyết và hành động theo runbook"]
~~~

Để trả lời **“tại sao trạng thái đổi?”**, cần đi từ các mốc được nhìn thấy đến dữ liệu gốc, không chỉ so màu của biểu đồ.

## 3. Định nghĩa trạng thái trước khi tô màu

Một state code chỉ có ý nghĩa nếu có nguồn và điều kiện sinh ra nó.

| Nguồn đo | Có thể suy ra | Không tự chứng minh |
|---|---|---|
| **up** của Prometheus | Endpoint metrics được scrape thành công/thất bại | Giao dịch checkout thành công |
| **probe_success** | Synthetic probe đã thành công/thất bại | Mọi đường nghiệp vụ đều khỏe |
| **HTTP 5xx ratio** | Tỷ lệ lỗi theo request trong cửa sổ | Lỗi nào là nguyên nhân gốc |
| **p95 latency** | Mức trễ theo histogram và cửa sổ tính | Mọi request đều có latency bằng p95 |
| **Alert state** | Rule cụ thể đã đạt điều kiện firing/pending | Toàn bộ trạng thái business của hệ thống |
| **Incident status** | Nhóm trực đang investigating/mitigating/resolved | Hệ thống chắc chắn phục hồi ở thời điểm đóng ticket |
| **Rollout status** | Deployment đang chạy, hoàn tất hoặc thất bại | Dịch vụ không bị regression |

### 3.1. Bảng trạng thái minh họa

| State code | Tên | Điều kiện do nhóm vận hành cần định nghĩa |
|---:|---|---|
| 0 | Healthy | Telemetry đủ mới, đủ traffic và SLI trong giới hạn |
| 1 | Degraded | Error ratio hoặc latency vượt ngưỡng trong thời lượng được chỉ định |
| 2 | Down | Business probe thất bại hoặc mất khả năng phục vụ đã xác nhận |
| 3 | Recovering | Tín hiệu đang cải thiện nhưng chưa qua thời gian quan sát ổn định |
| 4 | Unknown | Thiếu dữ liệu, stale, lỗi đo lường hoặc không đủ điều kiện đánh giá |

Đây là schema **gợi ý cho bài lab**, không phải chuẩn bắt buộc của Grafana. Trạng thái Unknown cần được giữ tách biệt, không ánh xạ thành Healthy để dashboard luôn xanh.

**Có thể có nhiều khái niệm health:** scrape health, endpoint health, business SLI health. Mỗi panel phải ghi rõ mình thể hiện loại nào.

### 3.2. Thiết kế điều kiện health

Khi thiết lập quy tắc chuyển trạng thái:

1. Xác định **đại lượng**: error rate, latency, availability hay probe.
2. Xác định **mẫu số** và traffic tối thiểu nếu dùng tỷ lệ.
3. Xác định **cửa sổ tính** và ngưỡng vào trạng thái xấu.
4. Xác định **thời lượng cần duy trì** và điều kiện trở lại Healthy.
5. Xác định **quy tắc khi không có data**.
6. Xác định **phạm vi** theo service, region, version.
7. Lưu version của định nghĩa state để đọc lại incident cũ.

Nếu thay ngưỡng state giữa hai ngày, cùng một giá trị metric có thể mang trạng thái khác. Dashboard cần có mô tả để người đọc không so màu thiếu ngữ cảnh.

## 4. State timeline và Status history khác nhau ra sao?

### 4.1. State timeline

State timeline phù hợp khi muốn thấy **trạng thái kéo dài bao lâu** và các đoạn chuyển từ trạng thái này sang trạng thái khác. Thường mỗi hàng là một service, region, instance hoặc group.

Ví dụ dạng khái niệm:

~~~text
Mốc UTC      14:00       14:05       14:10       14:15       14:20
              |-----------|-----------|-----------|-----------|
checkout      [Healthy---------][Degraded------][Recovering][Healthy]
payment       [Healthy--------------][Down------][Healthy--------]
checkout-B    [Healthy------------------------------------------]
~~~

Dữ liệu có thể là **số với Value mappings** hoặc các trường categorical được plugin hỗ trợ. Cách nối các khoảng bằng nhau, hiển thị khoảng null và cách xác định độ dài đoạn phụ thuộc phiên bản Grafana và định dạng dữ liệu.

**Không kéo dài state cuối vô hạn nếu telemetry đã mất.** Đoạn Healthy liên tục trong biểu đồ cần được giải thích bằng nguồn dữ liệu vẫn đủ mới hoặc một quy tắc carry-forward đã được công bố rõ.

### 4.2. Status history

Status history thường thể hiện **các ô/điểm trạng thái theo thời gian** và hữu ích khi muốn biết kết quả từng lần kiểm tra hoặc các khoảng kiểm tra rời rạc.

| Câu hỏi | Visualization nên cân nhắc |
|---|---|
| Một trạng thái kéo dài bao lâu? | State timeline |
| Probe từng phút trả thành công/thất bại ra sao? | Status history |
| Error ratio bắt đầu tăng và phục hồi khi nào? | Time series |
| Mốc deploy/rollback/incident nằm ở đâu? | Annotations |
| Trạng thái cuối từng region là gì? | Stat/Table, kèm freshness |
| Bằng chứng gốc của một chuyển đổi? | Explore Prometheus/Loki/Tempo |

Cả hai panel trạng thái đều cần **Range query** hoặc dữ liệu nhiều mốc nếu muốn hiện lịch sử, không chỉ Instant tại mốc cuối.

### 4.3. Time series hỗ trợ giải thích màu

Một dải Degraded không nói lên mức ảnh hưởng. Nên đặt thêm:

- RPS (requests/second) và tổng request.
- 5xx rate hoặc 5xx ratio.
- p95/p99 latency.
- Health probe success.
- Saturation của CPU, queue, database connections.
- Error log rate từ Loki, nếu pipeline có dữ liệu.

Một panel trạng thái là **tóm tắt của quy tắc**, còn Time series là **đường chứng cứ** để người trực đánh giá.

## 5. Lấy trạng thái từ Prometheus

Tất cả tên nhãn và metric ứng dụng trong bài là **ví dụ**, phải đối chiếu instrumentation thực tế trong Explore trước khi triển khai.

### 5.1. Kiểm tra scrape health

~~~promql
up{job="checkout"}
~~~

Giải thích:

- Giá trị **1**: scrape target tương ứng thành công ở sample được đánh giá.
- Giá trị **0**: scrape không thành công.
- **No data**: không có series hợp lệ, có thể sai job, target chưa tồn tại, mất mẫu hoặc staleness.

Một timeline từ up nên có nhãn **“Scrape health”**, không phải **“Checkout business availability”**.

### 5.2. Synthetic probe nghiệp vụ

Nếu môi trường có **probe_success** với labels tương ứng:

~~~promql
probe_success{service="checkout", environment="prod"}
~~~

Metric đo kết quả phép probe đã cấu hình. Một probe /health trả 1 không tự chứng minh quy trình thanh toán nhiều bước có thể hoàn thành. Để đo khả năng phục vụ người dùng, chọn probe/SLI phản ánh đúng luồng nghiệp vụ.

### 5.3. Tỷ lệ 5xx

Giả sử counter **http_requests_total** có nhãn **service**, **environment**, **status_code**:

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Giá trị **0.03** tương ứng 3% nếu ratio tính được. Khi tổng request bằng 0, numerator thiếu series hoặc không đủ mẫu cho rate, kết quả có thể không hợp lệ/No data. **Không tự biến thành 0% khỏe**.

### 5.4. Một rule trạng thái nhị phân minh họa

Giả sử nhóm đã tạo và kiểm thử recording rule **checkout_error_ratio_5m**:

~~~promql
checkout_error_ratio_5m{
  service="checkout", environment="prod"
} > bool 0.02
~~~

Với series tồn tại, query trả 1 khi vượt 2% và 0 khi không vượt; **thiếu series không được tự chuyển thành 0**. Rule trên chưa xử lý traffic tối thiểu, freshness hoặc Down. Muốn nhiều trạng thái cần mô hình đầy đủ và thứ tự ưu tiên.

### 5.5. Đảm bảo trạng thái có định nghĩa nhất quán

Một trình tự hợp lý:

1. Telemetry quá cũ hoặc lỗi truy vấn → **Unknown**.
2. Business probe đã xác nhận Down → **Down**.
3. SLI vượt ngưỡng có đủ mẫu → **Degraded**.
4. Mới phục hồi sau mitigation nhưng chưa đủ thời gian → **Recovering**.
5. Đủ dữ liệu và SLI trong giới hạn → **Healthy**.

Nếu dùng Grafana transformations hoặc value mappings để tạo mã trạng thái, cần kiểm tra logic trên mẫu **0**, **No data**, threshold boundary, nhiều series và thay đổi variables.

## 6. Sự kiện deployment và incident đến từ đâu?

Mốc sự kiện cần được tạo từ **nguồn độc lập** có thể truy lại:

- CI/CD pipeline hoặc release controller.
- GitOps commit/sync và Kubernetes rollout events.
- Feature flags, thay đổi cấu hình, database migrations.
- Change management và maintenance windows.
- Incident management: detected, declared, acknowledged, mitigated, resolved.
- Grafana annotation thủ công hoặc annotation do workflow gửi.
- Event log của service deployment nếu có schema/timestamp đáng tin.

### 6.1. Event tức thời và event có khoảng kéo dài

**Mốc tức thời:** deploy completed ở 14:08:32 UTC.

**Khoảng thời gian:** rollout started 14:03 và completed 14:08:32; sự cố active 14:09–14:19.

Với rollout canary, nên ghi các thời điểm **canary created, traffic shifted, scale-up, completed**, không chỉ một dấu mốc “deploy done”. Người dùng có thể bắt đầu gặp ảnh hưởng khi traffic được chuyển trước khi pipeline báo complete.

### 6.2. Metadata cần giữ

| Trường | Ví dụ | Mục đích |
|---|---|---|
| Event ID | deploy-lab-017 | Truy lại sự kiện |
| Event type | deployment_completed | Phân biệt start/end/rollback |
| Service | checkout | Lọc đúng ứng dụng |
| Environment | prod | Không trộn staging |
| Region/cluster | ap-southeast-1 | Xác định phạm vi |
| Version/revision | v2.8.4 | So traffic theo phiên bản |
| Occurred at | 2026-12-08T14:08:32Z | Thời gian tuyệt đối |
| Source | CI/CD, operator, incident tool | Nguồn chứng cứ |
| Incident ID | INC-042 | Liên kết quy trình |
| Safe link | Runbook/deploy details | Điều tra sâu |

Không ghi password, token, payload nhạy cảm hoặc thông tin cá nhân trong annotation text/tags. Tên phiên bản và event ID trong bài chỉ là dữ liệu minh họa.

## 7. Grafana annotations để đánh dấu mốc

Grafana annotations thường giúp đặt các dấu mốc hoặc khoảng trên dashboard có hỗ trợ chức năng này. Cách sử dụng có thể gồm:

1. **Tạo thủ công** khi người trực ghi một mốc và nguyên nhân nghi vấn.
2. **Tạo từ CI/CD hoặc incident automation** qua API/tích hợp đã được phê duyệt.
3. **Annotation query** từ datasource hỗ trợ dữ liệu event.

Tên menu và tính năng phụ thuộc phiên bản Grafana, quyền và plugin.

### 7.1. Một annotation có thể mang gì?

~~~json
{
  "time": 1796738912000,
  "tags": [
    "deployment",
    "service:checkout",
    "env:prod",
    "region:ap-southeast-1",
    "version:v2.8.4"
  ],
  "text": "Illustrative checkout rollout completed; event deploy-lab-017"
}
~~~

Đây là **ví dụ về hình dạng dữ liệu**, không phải response đã lấy từ hệ thống. Với Grafana annotations API, các thời điểm thường có dạng **Unix milliseconds**; một tích hợp thực tế cần theo đúng contract, credentials và quyền của phiên bản đang dùng.

Nếu API/UI hỗ trợ **timeEnd**, annotation có thể biểu thị khoảng thời gian. Nếu không, dùng hai sự kiện start và complete.

### 7.2. Các loại mốc nên phân biệt

| Loại | Label đề xuất | Cần nêu |
|---|---|---|
| Deployment | DEPLOY | Version, start, complete, region |
| Traffic shift | ROLLOUT | Canary 5% → 20% → 100% nếu có |
| Rollback | ROLLBACK | Version trước/sau, mốc hoàn tất |
| Config change | CONFIG | Flag, rule, component |
| Incident | INCIDENT | Detected, declared, mitigated, resolved |
| Maintenance | MAINT | Planned window và expected impact |
| External dependency | DEPENDENCY | Vendor incident, bằng chứng đã xác minh |

Cần lọc annotations theo service/env/region. Một dashboard checkout/prod không nên hiện tất cả deploy staging của mọi team, vì vạch không liên quan dễ gây suy luận nhân quả sai.

### 7.3. Annotation timestamp khác creation timestamp

Operator tạo annotation lúc 15:00 cho sự kiện xảy ra 14:05: **annotation creation time** không nên được dùng thay **actual event time**. Nếu sự kiện được thêm sau, ghi lại nguồn và lý do chỉnh thời điểm.

## 8. Thiết kế dashboard chung trục thời gian

~~~text
┌────────────────────────────────────────────────────────────────────────┐
│ Checkout / prod / region=A | Last 2h | timezone=UTC | refresh=30s    │
├────────────────────────────────────────────────────────────────────────┤
│ Annotations: deploy start | traffic shift | incident | rollback       │
├────────────────────────────────────────────────────────────────────────┤
│ State timeline: Checkout Health  [Healthy][Degraded][Recovering]      │
│ State timeline: Payment dependency  [Healthy][Down][Healthy]         │
├────────────────────────────────────────────────────────────────────────┤
│ Time series: 5xx ratio + request rate                                 │
│ Time series: p95 latency + health probe                               │
├────────────────────────────────────────────────────────────────────────┤
│ Table: service / version / region / state / last sample timestamp    │
├────────────────────────────────────────────────────────────────────────┤
│ Links: Explore Prometheus | Loki logs | Tempo traces | Runbook       │
└────────────────────────────────────────────────────────────────────────┘
~~~

Nếu một State timeline panel không hiển thị annotations theo cách mong đợi, đặt mốc sự kiện trên **Time series** tương thích hoặc trong event table bên cạnh. Quan trọng là bối cảnh thời gian thống nhất, không ép một plugin làm điều nó không hỗ trợ.

### 8.1. Cùng bộ lọc, đúng scope

Các panel và annotation queries phải đồng nhất:

- service=checkout,
- environment=prod,
- region thực sự bị ảnh hưởng,
- version/cluster khi phân tích rollout,
- time range phủ cả **baseline**, **đoạn suy giảm** và **phục hồi**.

Một panel dùng time shift hôm qua hoặc time override 5 phút sẽ không thể đối chiếu trực tiếp với mốc deploy hiện tại nếu không chú thích rõ.

### 8.2. Hàng status theo service hay pod?

Kubernetes rollout có thể hủy pod cũ, tạo pod mới. Nếu timeline nhóm theo **pod**, một hàng biến mất và hàng khác xuất hiện, nhưng **dịch vụ logic** vẫn có thể phục vụ traffic.

Có thể chia:

- Health theo service để đánh giá tác động người dùng.
- Health theo region/version để khoanh vùng rollout.
- Scrape health theo pod/instance để chẩn đoán kỹ thuật.

Không gọi series của pod cũ biến mất là outage toàn service nếu metric service-level và probe không xác nhận.

## 9. Thời gian nguồn, thời gian ingest và thời gian query

~~~text
T0 CI/CD ghi rollout change event
    ↓
T1 Version mới nhận request và sinh metrics/logs/spans
    ↓
T2 Prometheus scrape hoặc agent/Collector ingest dữ liệu
    ↓
T3 Grafana query rồi vẽ trạng thái và các annotations
    ↓
T4 Người trực declared incident hoặc bổ sung ghi chú
~~~

T0 đến T4 khác nhau và có thể bị trễ ở nhiều tầng:

- Prometheus scrape 15s/30s/60s; browser refresh không làm scrape nhanh hơn.
- Log agent có batch/backlog; sự kiện cũ có thể đến Loki muộn.
- Tempo có batch export và sampling; không phải request nào cũng có trace.
- Alert có interval/pending period nên fired sau first symptom.
- Người trực có thể declared incident sau nhiều phút điều tra.

### 9.1. UTC và timezone

Nên lưu event time bằng **ISO 8601 có timezone**, ví dụ **2026-12-08T14:05:00Z**. Grafana có thể hiển thị theo timezone của dashboard hoặc browser.

Trong báo cáo, ghi rõ timezone, không chỉ “14:05”. Khi so logs/annotations/traces, chuyển về cùng mốc thời gian tuyệt đối và kiểm tra lệch đồng hồ/NTP.

### 9.2. Step và range window ảnh hưởng thời điểm thấy đổi trạng thái

Giả sử Prometheus scrape 15 giây, Grafana Range query step 60 giây và error ratio dùng **rate(...[5m])**:

- Một thay đổi ở 14:05:17 có thể được biểu diễn tại mốc 14:06 hoặc mốc sau.
- Rate 5 phút làm mượt tín hiệu và phản ánh cửa sổ cuộn, không phải thời gian request lỗi đầu tiên.
- Một sự kiện rất ngắn có thể bị bỏ sót nếu step quá thưa.
- Giảm step không khôi phục dữ liệu raw mà backend chưa thu.

Khi muốn xác minh first bad request, tìm **timestamp trong log/trace** hoặc các sample chi tiết, không đọc duy nhất điểm giao nhau của đường màu.

## 10. Trạng thái Unknown, No data và flapping

### 10.1. Thiếu mẫu không phải Healthy

Với **up**:

- 1 là scrape thành công,
- 0 là scrape thất bại,
- không có series có thể do sai nhãn, target biến mất hoặc staleness.

Nếu reducer **Last not null** giữ số 1 từ 20 phút trước, panel có thể còn xanh dù pipeline ngừng. Cần hiển thị freshness, không tự nối đoạn Healthy qua khoảng thiếu data.

### 10.2. Flapping

Flapping là việc status thay đổi liên tục, ví dụ Up/Down/Up/Down trong một khoảng ngắn. Có thể do:

- Endpoint lỗi chập chờn.
- Probe mạng không ổn định.
- Threshold sát mức nhiễu.
- Label/pod thay đổi do rollout.
- Query step hoặc rate window không phù hợp.
- Mất telemetry từng lúc.

Có thể dùng **hysteresis** (ngưỡng vào xấu khác ngưỡng phục hồi), pending period hoặc yêu cầu ổn định để tránh false positives. Nhưng không làm mượt tới mức che một outage thực sự.

### 10.3. Một ví dụ chống flapping

Quy tắc giả định:

- Vào Degraded nếu error ratio >2% ở **ba** cửa sổ đánh giá liên tiếp, với đủ traffic.
- Chuyển Recovering sau mitigation khi ratio xuống dưới 1%.
- Trở lại Healthy sau khi dưới 1% ổn định 10 phút và telemetry vẫn mới.
- Nếu pipeline thiếu mẫu hoặc series stale → Unknown.

Đây là lựa chọn **phải được hiệu chỉnh theo SLO và dữ liệu thực**, không phải cấu hình mặc định của Grafana.

## 11. Alert fired và incident declared là hai mốc khác nhau

Nếu Prometheus có alerting rules, một ví dụ về trạng thái firing:

~~~promql
ALERTS{
  alertname="CheckoutHighErrorRate",
  alertstate="firing"
}
~~~

Metric này dành cho alert rules được Prometheus biểu diễn. **Không được** suy rằng nó bao gồm mọi Grafana-managed alert; phải kiểm tra hệ thống alerting thật sự đang dùng.

| Mốc UTC | Loại | Ý nghĩa |
|---|---|---|
| 14:07:30 | Alert fired | Rule đạt điều kiện firing |
| 14:09:00 | Incident declared | Nhóm trực tạo incident |
| 14:12:00 | Rollback started | Biện pháp xử lý bắt đầu |
| 14:16:00 | Rollback completed | Quy trình rollback báo xong |
| 14:19:00 | Health recovered | SLI về mức kỳ vọng theo metric |
| 14:25:00 | Incident resolved | Đã kiểm tra ổn định và đóng quy trình |

**Alert time không nhất thiết là lúc xảy ra request lỗi đầu tiên.** Incident resolved cũng có thể muộn hơn health recovered vì nhóm trực cần thêm thời gian xác minh.

## 12. Trùng mốc thời gian chưa chứng minh quan hệ nhân quả

Khi một đoạn trạng thái đỏ bắt đầu gần annotation deploy, hãy kiểm tra các giả thuyết:

1. Regression ở phiên bản mới.
2. Config/feature flag hoặc database migration thay đổi.
3. Dependency bên ngoài (payment provider, DNS, storage) lỗi độc lập.
4. Traffic spike hoặc sự thay đổi traffic mix.
5. Hạ tầng autoscaling/rescheduling/network policy.
6. Metric label hoặc instrumentation thay đổi khiến dữ liệu bị hiểu sai.
7. Sampling, collector hoặc scrape health tạo hiện tượng giả.
8. Một incident khác đồng thời xảy ra ở vùng khác.

### 12.1. Bằng chứng ủng hộ nguyên nhân do deploy

- Lỗi tăng ở **version mới**, version cũ cùng thời điểm và traffic phù hợp không tăng.
- Logs version mới có error signature xuất hiện ngay sau traffic shift.
- Traces lỗi có spans hoặc dependency mới phù hợp thay đổi code/config.
- Giảm canary traffic hoặc rollback khiến lỗi giảm trong điều kiện so sánh hợp lý.
- Release record cho thấy component thay đổi nằm trong đường request lỗi.

Các bằng chứng trên giúp **tăng mức tin cậy** chứ không tự chứng minh dòng code cụ thể gây lỗi.

### 12.2. Bằng chứng đi ngược giả thuyết

- Lỗi đã tăng trước khi version mới nhận request.
- Version cũ và mới cùng gặp lỗi trên shared dependency.
- Một vendor incident có bằng chứng độc lập trùng thời gian.
- Metrics khác nhãn sau rollout nhưng số request lỗi nghiệp vụ không đổi.
- Rollback không cải thiện tín hiệu, dù cần xét migration hoặc tác dụng tồn dư.

Nên ghi mức kết luận: **“có tương quan thời gian”**, **“giả thuyết được logs/traces hỗ trợ”** hoặc **“đã xác minh qua kiểm thử và đối chiếu version”**, không gọi tất cả là root cause.

## 13. Khung điều tra trước – trong – sau

### 13.1. Trước deployment

Ghi:

- SLI baseline: 5xx ratio, RPS, latency p95/p99.
- Version/region đang phục vụ traffic.
- Health state và alert state.
- Scrape/log/trace pipeline đang hoạt động.
- Các sự kiện khác trong khoảng so sánh.

### 13.2. Trong deployment và lúc state đổi

Ghi các mốc:

- Rollout started và **traffic shifted**.
- Rollout completed.
- First bad symptom từ telemetry (nếu xác định được).
- State transition theo rule đang dùng.
- Alert fired, incident declared.
- Scope: route, region, version, dependency.

### 13.3. Sau mitigation

Kiểm tra:

- Version/traffic đã chuyển đúng trạng thái mong muốn.
- SLI trở lại trong giới hạn đủ **thời gian ổn định**.
- Request rate có đủ lớn để tỷ lệ đáng tin.
- Không có collector/scrape outage làm biểu đồ có vẻ trở lại xanh.
- Incident resolved được ghi sau khi xác minh, không phải chỉ khi bấm rollback.

### 13.4. Bảng timeline minh họa

| Thời điểm UTC | Sự kiện | Nguồn kiểm chứng | Giới hạn |
|---|---|---|---|
| 14:00 | Healthy baseline | SLI và probe | Chỉ trong khoảng đã xét |
| 14:03 | Deploy started | CI/CD event | Chưa chuyển traffic |
| 14:06 | New version nhận traffic | Controller/labels | Cần xem canary split |
| 14:08 | 5xx tăng | Prometheus và logs | Rate có cửa sổ làm mượt |
| 14:09 | Degraded | State rule | Phụ thuộc ngưỡng và sample |
| 14:11 | Incident declared | Incident record | Không phải first symptom |
| 14:16 | Rollback completed | CI/CD + traffic label | Chưa tự chứng minh đã phục hồi |
| 14:19 | SLI ổn định trở lại | Time series | Cần quan sát đủ lâu |
| 14:25 | Resolved | Incident report | Kết luận theo quy trình |

Các mốc trong bảng chỉ là **kịch bản thực hành**, không mô tả một deployment thực tế.

## 14. Truy vấn Prometheus để kiểm tra trước/sau

### 14.1. Error ratio

~~~promql
sum(
  rate(http_requests_total{
    service="checkout", environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Chạy **Range query**, chọn khoảng có cả trước/sau deploy. Kiểm tra mẫu số traffic và nhãn trước khi khẳng định tỷ lệ có ý nghĩa.

### 14.2. Lỗi chia theo version

~~~promql
sum by (version) (
  rate(http_requests_total{
    service="checkout", environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (version) (
  rate(http_requests_total{
    service="checkout", environment="prod"
  }[5m])
)
~~~

Hai vế phải có nhãn version nhất quán và cùng phạm vi. Nếu không có label version, query này không giúp so rollout và cần điều chỉnh instrumentation hoặc dùng nguồn khác. Đặt cạnh traffic theo version để tránh suy luận từ nhóm có rất ít requests.

### 14.3. p95 latency theo version từ classic histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, version) (
    rate(http_request_duration_seconds_bucket{
      service="checkout", environment="prod"
    }[5m])
  )
)
~~~

Đây là ví dụ với **classic histogram**, đơn vị giây và label version đã được phát. Native histogram cần query phù hợp. Không lấy trung bình các p95 version để suy p95 toàn service.

### 14.4. Freshness

~~~promql
time() - timestamp(up{job="checkout"})
~~~

Có thể cho tuổi sample up (giây) nếu series còn được chọn. Khi series đã stale/outside lookback, kết quả có thể **trống**. Dùng target scrape status và cấu hình để giải thích missing data, không tự gán healthy.

## 15. Dùng Loki để đối chiếu khi health đổi

Nếu Loki có stream labels **service_name**, **env**, logs JSON có trường **level**:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

Trong Explore:

1. Chọn time range bao phủ trước và sau mốc Degraded.
2. Kiểm tra nhãn service/env/version nếu có.
3. Tìm error signature mới, dependency timeout, connection failures.
4. Đối chiếu log của version cũ và mới, cùng traffic và khu vực.
5. Ghi event timestamp và, nếu biết, ingestion delay.
6. Nếu log có trace_id, theo data link/correlation sang Tempo.

**Một dòng error log không bằng một HTTP request lỗi.** Một request có thể ghi nhiều log; log của collector/exporter khác log nghiệp vụ. Không thay request counter bằng số log entries khi tính error ratio.

### 15.1. Khi log xuất hiện trễ

Một log được Loki ingest lúc 14:15 có thể mang timestamp của sự kiện 14:05 do agent buffer. Người trực không nên dùng thời điểm log vừa hiện trong Explore làm mốc request lỗi nếu timestamp gốc có thể đối chiếu.

### 15.2. Khi không có log

Không có log trong khoảng không chứng minh không có sự cố. Có thể do filter sai, log ingestion bị hỏng, retention, parser, backend limit hoặc ứng dụng không ghi log ở luồng đó.

## 16. Dùng Tempo để xem traces lỗi và chậm

TraceQL minh họa tìm traces checkout dài hơn 500 ms:

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

Khả năng TraceQL cụ thể phụ thuộc backend và instrumentation.

Kiểm tra:

- Trace ID và start time.
- Service/resource attributes, env/version khi có.
- Span payment/database/network nào chậm hoặc lỗi.
- So trace trước deploy với trace trong sự cố trên cùng kiểu request.
- Có logs cùng trace_id hay không.
- Sampling/retention có làm trace bị thiếu không.

**Không thấy trace không đồng nghĩa request không xảy ra.** Nếu Tempo có sampling, trace lỗi không nhất thiết đại diện toàn bộ traffic.

### 16.1. Exemplars

Một số metrics/histograms có thể mang exemplars kèm trace ID, cho phép mở trace từ điểm metric nếu hệ thống instrument và cấu hình datasource tương thích. Đây là tùy chọn hỗ trợ điều tra, **không mặc định xuất hiện** chỉ vì có Prometheus và Tempo.

## 17. Data links và variables: giữ nguyên ngữ cảnh

Dashboard có thể dùng variables **service**, **environment**, **region**, **version**. Khi drill down, link nên giữ:

- Datasource đúng và quyền truy vấn.
- Khoảng thời gian quanh transition.
- Service/env/region/version cần quan sát.
- Query/filter tương ứng và trace ID nếu có.

Không tự tạo một URL chứa secret hoặc token. Kiểm tra link thực trong vai trò Viewer/on-call; link lỗi do permission khác với missing telemetry.

### 17.1. Chọn khoảng quanh transition

Ví dụ status chuyển Degraded ở 14:10. Mở Explore từ **14:00 tới 14:30** để giữ baseline 10 phút trước và phần sau. Khoảng thực tế tùy scrape interval, rollout duration, incident severity và thời gian ingest.

Một link chỉ mở một timestamp có thể bỏ mất nguyên nhân xuất hiện vài phút trước.

## 18. Phân quyền và provisioning

Một dashboard incident cần đủ lặp lại và ít phụ thuộc thao tác thủ công.

- Dashboard/datasource provisioning giúp giữ query, mappings, variables, links và descriptions nhất quán.
- **Provisioning không tự tạo telemetry hoặc event**: CI/CD và incident tool vẫn cần phát event, applications vẫn phải gửi metrics/logs/traces.
- Viewers nên được xem dashboard, query datasource phù hợp; quyền tạo annotations hoặc quản trị plugin cần phân riêng.
- Nếu logs/traces có thông tin nhạy cảm, áp dụng RBAC/tenant và chính sách dữ liệu.
- Mỗi annotation có event source/ID và retention phù hợp để truy được incident cũ.

### 18.1. Schema sự kiện minh họa

~~~yaml
event_id: deploy-lab-017
event_type: deployment_completed
service: checkout
environment: prod
region: ap-southeast-1
version: v2.8.4
occurred_at: "2026-12-08T14:08:32Z"
source: cicd
incident_id: null
description: "Illustrative rollout completed"
~~~

Schema này chỉ dùng để giải thích **những trường cần giữ**, không phải file YAML mà Grafana tự động đọc để tạo annotation. Việc tích hợp phải theo API/backend/permissions thật.

## 19. Bài lab: kết hợp State timeline và annotations

### 19.1. Điều kiện đầu vào

Có Grafana query được Prometheus, có quyền tạo dashboard lab. Nếu Loki, Tempo, demo checkout chưa có, ghi rõ phần nào **chưa kiểm chứng**; không tự nhận dữ liệu tồn tại.

Không tạo outage/rollback production cho bài tập. Có thể dùng event giả lập có nhãn **LAB / SYNTHETIC**.

### 19.2. Bước A — Kiểm tra state nguồn

Trong Explore, chạy:

~~~promql
up
~~~

Chọn một series có dữ liệu và ghi job, instance, time range, sample timestamps. Nếu dùng up, gọi state là **scrape success/failure**, không gọi business health.

### 19.3. Bước B — Tạo panel trạng thái

1. Tạo dashboard trong lab và panel State timeline/Status history.
2. Chọn Range query, ví dụ up của job được xác minh.
3. Chọn time range **Last 1h**.
4. Đặt Value mappings 1=Scrape OK, 0=Scrape Failed.
5. Kiểm tra cách hiển thị null, missing series và ghép trạng thái.
6. Ghi lại ý nghĩa từng hàng (job/instance/service/region).
7. So dữ liệu gốc trong Explore để không nối khoảng thiếu telemetry sai.

### 19.4. Bước C — Tạo event giả lập

Nếu tài khoản có quyền:

- Thêm annotation **LAB ONLY: simulated deployment started**.
- Thêm annotation **LAB ONLY: simulated deployment completed**.
- Gắn tags lab, synthetic, service:checkout, env:lab.
- Dùng thời điểm nằm trong khoảng dashboard.

Nếu bản Grafana hỗ trợ annotation region, có thể biểu diễn khoảng start–complete. **Không khẳng định** hệ thống CI/CD production đã phát event giả.

### 19.5. Bước D — Thêm Time series

Thêm Time series cho up hoặc metric demo checkout; đặt gần panel trạng thái và annotations.

- Giữ cùng time range/timezone.
- Kiểm tra sample timestamp, query step và refresh.
- Nếu trạng thái không thay đổi gần event giả, ghi nhận **“không có tác động quan sát được”**, không cố đưa ra quan hệ nhân quả.
- Nếu lab có một sự kiện thử thật, kiểm chứng nguồn bằng logs/traces khi có.

### 19.6. Bước E — Truy vấn Loki/Tempo (nếu có)

Với dữ liệu lab đã ingest:

1. Mở Loki và tìm logs trong khoảng transition.
2. Mở Tempo theo trace ID hoặc service/time.
3. Ghi lại IDs, timestamps, version/region nếu được instrument.
4. Nêu rõ bước nào do data link hỗ trợ và bước nào kiểm tra thủ công.

Nếu pipeline chưa có dữ liệu, ghi **NOT_VERIFIED** và dependency thiếu; không bịa log/trace.

### 19.7. Bước F — Ghi bảng nghiệm thu

| Mốc | Loại | Bằng chứng | Nhận xét |
|---|---|---|---|
| Trước event | Scrape state | Query Prometheus | Sample còn mới? |
| Simulated deploy | Annotation | Event LAB | Có tag synthetic? |
| Transition nếu có | State timeline | Raw time series | Step có làm sai mốc? |
| Log trong cùng khoảng | Loki | Event timestamp | Có log ứng dụng thật? |
| Trace trong cùng khoảng | Tempo | Trace ID | Sampling có hạn chế? |
| Kết luận | Quan sát/giả thuyết | Evidence links | Không suy nhân quả khi thiếu dữ liệu |

**Tiêu chí đạt:** người học phân biệt dữ liệu thật và giả lập, kiểm tra được state gốc và annotation time, mô tả chính xác điều đã/ chưa được chứng minh.

## 20. Case study: canary rollout rồi state Degraded

Kịch bản giả định:

- **14:00:** baseline checkout/prod ổn định.
- **14:03:** canary version mới bật ở region A.
- **14:06:** traffic version mới tăng từ 5% lên 20%.
- **14:08:** error ratio ở A tăng; region B bình thường.
- **14:10:** state A chuyển Degraded.
- **14:12:** Loki ghi payment timeout ở phiên bản mới.
- **14:14:** Tempo traces chậm có span payment.
- **14:16:** canary traffic giảm về 0% sau mitigation.
- **14:19:** SLI của A phục hồi.
- **14:25:** incident resolved sau thời gian ổn định.

### 20.1. Sơ đồ điều tra

~~~mermaid
flowchart TD
    A["Annotation: canary traffic shifted"] --> B["State timeline: A Degraded, B Healthy"]
    B --> C["Prometheus: errors, RPS, p95 theo version"]
    C --> D["Loki: payment timeout và error signatures"]
    D --> E["Tempo: spans chậm theo service/version"]
    E --> F{"Bằng chứng phù hợp giả thuyết deploy?"}
    F -->|Có| G["Mitigation theo runbook, so sau rollback"]
    F -->|Chưa đủ| H["Kiểm tra vendor, traffic, config và telemetry"]
    G --> I["Kiểm chứng phục hồi & đóng incident"]
    H --> I
~~~

### 20.2. Kết luận hợp lệ

Có **tương quan thời gian** giữa canary rollout và suy giảm health ở region A. Giả thuyết một thay đổi ở version mới gây timeout sẽ mạnh hơn nếu lỗi chỉ xuất hiện trên traffic version mới và giảm khi chuyển traffic khỏi version đó.

Chưa được kết luận **dòng code cụ thể** gây lỗi nếu chưa truy source, dependencies và loại trừ nguyên nhân thay thế. Tắt canary và hết lỗi cũng có thể đồng thời tác động đến cache, routing hoặc traffic pattern.

### 20.3. Nếu State timeline vẫn Healthy?

Kiểm tra:

- Rule health chỉ đo scrape up, không đo 5xx.
- Threshold quá cao hoặc pending period quá dài.
- Query gộp A+B làm loãng lỗi ở riêng A.
- Traffic canary quá thấp để SLI đáng tin.
- Mất nhãn version/region.
- Step/cửa sổ rate bỏ sót spike.

Không tự đổi trạng thái theo kỳ vọng; sửa định nghĩa state hoặc query khi có bằng chứng.

## 21. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không thấy deploy annotation | Chưa gửi event, tags sai, time range sai, quyền | Kiểm tra event source, query, tags và scope |
| Annotation lệch vài giờ | UTC/local timezone | So timestamp có timezone và cấu hình dashboard |
| State Healthy dù 5xx tăng | State chỉ dựa trên up | Đọc định nghĩa, bổ sung SLI và traffic |
| State chuyển sau deploy vài phút | Rate window, step, alert pending, ingestion delay | So raw samples và event time |
| State nhảy liên tục | Flapping, threshold nhiễu, mất mẫu | Xem raw probes, hysteresis, freshness |
| State vẫn xanh khi datasource chết | Last not null/carry-forward che missing | Dùng Unknown/No data và sample timestamp |
| State “Down” sau pod thay | Group theo pod, không phải service | So service-level SLI và rollout labels |
| Incident declared muộn hơn lỗi | Detection/triage delay | Ghi first symptom và declared riêng |
| Rollback complete nhưng errors còn cao | Traffic chưa chuyển, dependency lỗi, trễ ingest | So traffic theo version và SLI |
| Tempo không có trace | Sampling, Collector, query time, retention | Truy producer → OTLP → Tempo |
| Loki không có log | Parser, filter, agent, backlog, retention | Kiểm tra stream/time/ingestion |
| Link log → trace lỗi | UID, trace_id, time range, permissions | Kiểm tra correlation/data links |
| Hàng state nhiều đoạn rỗng | Stale series, step hoặc thiếu sample | Kiểm tra raw, query and time settings |
| Dashboard dài hạn che outage | Step/downsampling/window smoothing | Thu hẹp range, xét raw retention |
| Deploy khác env xuất hiện | Annotation thiếu filter env | Đồng bộ tags service/env/region |
| Không có deploy gần incident | Vendor/config/traffic changes khác | Kiểm tra nguồn change khác thay vì ép nguyên nhân |

## 22. Bài tập tự đánh giá

### Bài tập A — Phân biệt nguồn

Phân loại “up=1”, “deploy successful”, “incident resolved”, “probe_success=0”, “5xx ratio=5%” thành **trạng thái scrape**, **trạng thái rollout**, **trạng thái quy trình**, **synthetic probe**, **SLI nghiệp vụ**. Nêu ít nhất một điều **chưa được chứng minh** bởi mỗi tín hiệu.

### Bài tập B — Chọn panel

Chọn State timeline, Status history, Time series, Stat, Table hoặc annotation:

1. Health của 12 services thay đổi trong 24 giờ.
2. Probe mỗi phút thành công/thất bại.
3. Error ratio tăng lúc nào.
4. Deploy start/complete xảy ra khi nào.
5. Version đang phục vụ traffic tại mốc cuối.
6. Bảng incident events và người ghi nhận.

Giải thích cách giữ cùng time range và variables.

### Bài tập C — Độ trễ

Annotation deploy complete ở 14:05, State timeline Degraded ở 14:10. Prometheus scrape 30 giây, query step 1 phút, error ratio dùng rate 5 phút. Hãy giải thích vì sao chưa thể nói request đầu tiên lỗi lúc 14:10; nêu cách dùng logs/traces/raw samples để xác minh.

### Bài tập D — No data hay Down?

Series up của checkout không còn được trả về sau 14:20, nhưng panel Last not null giữ màu xanh từ 14:15. Hãy đề xuất cách hiển thị Unknown, cách kiểm tra target, sample timestamp và telemetry freshness trước khi kết luận service Down.

### Bài tập E — Nhân quả

Error ratio tăng ba phút sau deploy. Liệt kê ít nhất năm giả thuyết cạnh tranh và một phép kiểm tra cho từng giả thuyết bằng Prometheus, Loki, Tempo hoặc deployment records.

### Bài tập F — Bản thiết kế dashboard

Đề xuất dashboard checkout gồm State timeline theo region, Time series 5xx/RPS/p95, annotations deployment/rollback/incident, một bảng event source/time/version và links đến Loki/Tempo. Nêu quy tắc Unknown khi thiếu dữ liệu và cách xem SLI trước/sau.

### Bài tập G — Viết kết luận có giới hạn

Dữ kiện: deploy complete 14:05; lỗi tăng 14:09; rollback complete 14:16; lỗi giảm 14:19; logs có payment timeout; chưa xem traces. Hãy viết:

- Một câu **quan sát đã chứng minh**.
- Một câu **giả thuyết** còn phải kiểm tra.

Không ghi “đã xác định root cause là code mới” khi chưa có bằng chứng.

### Bài tập H — Timestamp

CI/CD lưu **2026-12-08T14:05:00Z**; Grafana trình bày theo timezone địa phương. Hãy giải thích tại sao một ảnh chụp chỉ có giờ không đủ để so với logs, và cách ghi giờ trong postmortem.

## 23. Checklist nghiệm thu dashboard trạng thái

- [ ] Mỗi state có định nghĩa rõ và nguồn telemetry.
- [ ] Phân biệt service health, deployment status và incident lifecycle.
- [ ] Panel có labels service/env/region/version phù hợp.
- [ ] Value mappings không đánh đồng Unknown và Healthy.
- [ ] Trạng thái cuối có kiểm tra freshness, không che No data bằng Last not null.
- [ ] Annotation deployment/incident có nguồn, event ID và timestamp tin cậy.
- [ ] Phân biệt started, traffic shifted, completed, rollback nếu cần.
- [ ] Annotations được lọc đúng environment/region, tránh mốc ngoại lai.
- [ ] Timezone UTC/local được xác minh.
- [ ] Query step và rate window đủ cho độ dài sự cố.
- [ ] Có baseline trước, đoạn xấu nhất và khoảng sau mitigation.
- [ ] Error ratio kèm request count/RPS để nhận biết low traffic.
- [ ] Logs Loki được tìm trong khoảng trạng thái đổi.
- [ ] Traces Tempo được đối chiếu khi có instrumentation/sampling phù hợp.
- [ ] Data links mang đúng time range, variables và quyền.
- [ ] Có so version/region để kiểm tra giả thuyết deploy.
- [ ] Incident timeline lưu cả event type, source, confidence và evidence.
- [ ] Hiểu độ trễ giữa event time, scrape/ingest và Grafana query.
- [ ] Có cách xử lý flapping, stale metrics và mất chuỗi.
- [ ] Provisioning dashboard không bị coi là nguồn tạo event thật.
- [ ] Không đưa credentials hoặc dữ liệu nhạy cảm vào annotations.
- [ ] Báo cáo không khẳng định nhân quả chỉ dựa vào hai vạch gần nhau.

## 24. Ghi nhớ

**Liên kết thay đổi trạng thái với deployment hoặc incident là đặt các sự kiện đã xác minh trên cùng một trục thời gian với tín hiệu health có định nghĩa rõ.** State timeline và Status history chỉ ra **trạng thái chuyển đổi và thời lượng**; annotations chỉ ra **mốc thay đổi**; Prometheus, Loki và Tempo cung cấp chứng cứ về **mức ảnh hưởng, luồng lỗi và phạm vi**.

Vạch deployment nằm gần đoạn Degraded **không tự chứng minh deployment gây sự cố**. Hãy kiểm tra timestamp, timezone, service/env/version, query step, cửa sổ rate, dữ liệu thiếu, traffic, logs, traces và giả thuyết thay thế. Dashboard tốt giúp phân biệt **đã quan sát được gì**, **đang nghi ngờ điều gì** và **cần kiểm chứng điều gì trước quyết định**.
