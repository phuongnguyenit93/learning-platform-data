# Ngưỡng cảnh báo, xu hướng tăng trưởng và ngân sách lỗi trong giám sát Redis

## 1. Từ biểu đồ Redis đến quyết định vận hành

Trong nền tảng học tập sử dụng Redis để cache nội dung, session, Redis Streams, bộ đếm và Sorted Set, dashboard có thể hiển thị hàng trăm chỉ số. Nhưng người trực vận hành vẫn phải trả lời ba câu hỏi:

1. **Có cần hành động ngay không?** Ví dụ API không đọc được cache và đang timeout, Stream worker mất khả năng ACK, hay Redis primary đã chuyển vai.
2. **Có rủi ro trong tương lai không?** Ví dụ memory tăng đều 3 GiB/tuần, AOF phình nhanh hơn khả năng cấp đĩa hoặc backlog job dài hơn theo từng ngày.
3. **Hệ thống đang tiêu bao nhiêu mức lỗi được phép?** Một spike 30 giây có thể nằm trong ngân sách lỗi; một tình trạng lỗi nhỏ nhưng kéo dài có thể đốt hết ngân sách trong vài giờ.

Một ngưỡng đơn lẻ như `used_memory > 80%` không tự nói lên mức nghiêm trọng. Cache có eviction chủ động có thể bình thường ở mức sử dụng RAM cao; Redis Stream chứa nhiệm vụ không được mất có thể rủi ro ngay cả khi RAM mới đạt 60% nhưng tăng rất nhanh.

**Mục tiêu học tập**

- Xác định **SLI**, **SLO**, **SLA**, **error budget** và sự khác nhau giữa triệu chứng người dùng với tín hiệu hạ tầng.
- Thiết kế ngưỡng cảnh báo tĩnh, động, đa điều kiện và theo **tốc độ tiêu hao ngân sách lỗi** (*burn rate*).
- Dùng các lệnh Redis và metrics từ ứng dụng Java để giám sát latency, lỗi, bộ nhớ, eviction, replication, persistence, Stream backlog.
- Phân tích tăng trưởng theo ngày/tuần, dự báo thời điểm chạm ngưỡng và cảnh báo còn bao nhiêu **thời gian để hành động**.
- Hạn chế nhiễu, cardinality, thiếu dữ liệu giám sát và cảnh báo trùng lặp.
- Viết cảnh báo có người sở hữu, runbook và điều kiện kết thúc; gắn lựa chọn ngưỡng với tác động nghiệp vụ.
- Thiết kế bài thực hành đọc metrics, lập dashboard, cảnh báo và báo cáo error budget.

Phạm vi: module `DATABASE_ENGINE_KEY_VALUE_REDIS`, ngôn ngữ `vi`. Tham số và tên metric của Prometheus exporter phụ thuộc exporter, Redis version, edition và cấu hình; các số minh họa **không phải ngưỡng mặc định cho mọi Redis**.

## 2. Phân biệt giám sát hạ tầng và trải nghiệm nghiệp vụ

Một Redis node có thể trả `PONG` trong khi API học bài bị timeout. Ngược lại, một replica lag 200 ms có thể chưa ảnh hưởng người dùng nếu API quan trọng chỉ đọc primary.

```text
Redis process / infrastructure
  |- CPU, RSS, used_memory, maxmemory
  |- clients, input/output buffers
  |- keyspace, hit/miss, eviction
  |- replication lag, links
  |- AOF/RDB, disk, fsync
  |- Cluster/Sentinel states
           |
           v
Java Redis client
  |- pool wait, connect errors, timeout
  |- GET/HGET/ZRANGE/XREADGROUP latency
  |- retries, MOVED/ASK, circuit breaker
           |
           v
Ứng dụng / nghiệp vụ
  |- API success / error
  |- p95/p99 theo endpoint
  |- tỷ lệ đọc nội dung học thành công
  |- thời gian xử lý job và tỷ lệ job hoàn tất
           |
           v
SLI -> SLO -> error budget -> alert / quyết định
```

**Triệu chứng trực tiếp** (*symptom*) thường là người dùng không thể học, đăng nhập hoặc nhận kết quả. **Nguyên nhân tiềm năng** (*cause*) có thể là OOM, Redis role change, network packet loss, chậm fsync hoặc Java connection pool cạn.

Thiết kế tốt dùng **SLI hướng người dùng để kích hoạt cảnh báo quan trọng**; metrics Redis giúp định vị nguyên nhân và tạo cảnh báo sớm phù hợp. Không đặt hàng chục pager alert cho mỗi fluctuation của CPU nếu không gắn với một vấn đề cần hành động.

### Ví dụ ba loại Redis workload

| Workload | Điều người dùng thực sự cần | Tín hiệu Redis để hỗ trợ |
| --- | --- | --- |
| Cache danh mục khóa học | API trả kết quả đúng và nhanh | Hit ratio, GET latency, eviction, Redis errors, database fallback |
| Session đăng nhập | Đăng nhập/duy trì phiên hợp lệ, không mất phiên bất thường | Key expiration, noeviction, memory, replication, Java errors |
| Stream gửi thông báo học tập | Job được xử lý trong thời hạn, không mất/không làm trùng tác dụng | Stream lag, PEL, pending age, retry/DLQ, worker health |

Một SLO chung cho cả ba có thể che vấn đề quan trọng: lỗi gửi email cần đo **thời gian hoàn tất và tính đúng**, không chỉ thời gian `XADD` thành công.

## 3. SLI, SLO, SLA và error budget

**SLI (Service Level Indicator)** là phép đo chất lượng dịch vụ, ví dụ tỷ lệ API đáp ứng thành công hoặc tỷ lệ job hoàn thành dưới một ngưỡng thời gian.

**SLO (Service Level Objective)** là mức mục tiêu được đặt trên SLI trong một **cửa sổ đo** cụ thể, ví dụ ít nhất 99,9% các API đọc tài liệu hợp lệ thành công trong 30 ngày trượt.

**SLA (Service Level Agreement)** là thỏa thuận dịch vụ, có thể kèm nghĩa vụ/hệ quả theo hợp đồng. Không dùng SLA như từ đồng nghĩa với một ngưỡng cảnh báo kỹ thuật.

**Error budget** là lượng trải nghiệm không đạt SLO mà dịch vụ **được phép tiêu** trong cửa sổ đánh giá trước khi vi phạm mục tiêu.

Ví dụ:

```text
Service: learning-api
SLI: successful eligible HTTP responses / eligible requests
SLO: >= 99.9% over a rolling 30-day window
Allowed bad fraction = 1 - 0.999 = 0.001 = 0.1%

1,000,000 eligible requests
=> budget = 1,000 bad requests

Observed bad requests = 300
=> remaining budget = 700 requests (70%)
=> consumed = 30%
```

**Điều kiện bắt buộc:** phải thống nhất thế nào là request hợp lệ/eligible, thế nào là lỗi, cách xử lý retries, cancellation, client errors, vùng dịch vụ và thời điểm tính. 400 Bad Request do người dùng nhập sai thường không nên tính như lỗi vận hành API, còn timeout và HTTP 5xx do dịch vụ nên được tính theo chính sách SLI.

### Dữ liệu ít thì ngân sách request khác ý nghĩa thời gian

Với một **time-based availability SLO** 99,9% trên 30 ngày (giả sử 30×24 giờ):

```text
Total window = 30 × 24 × 60 = 43,200 minutes
Error budget = 0.1% × 43,200 = 43.2 minutes
```

Đây là ngân sách thời gian **chỉ cho SLI đo theo phút**, không thể tự động đổi 1.000 bad requests thành 43,2 phút downtime. Hai mô hình có mẫu số và ý nghĩa khác nhau.

| SLO 30 ngày | Tỷ lệ lỗi được phép | Ngân sách thời gian tương đương nếu đo mọi thời điểm |
| --- | ---: | ---: |
| 99,0% | 1,0% | 7 giờ 12 phút |
| 99,9% | 0,1% | 43 phút 12 giây |
| 99,95% | 0,05% | 21 phút 36 giây |
| 99,99% | 0,01% | 4 phút 19,2 giây |

Những số này chỉ minh họa công thức và **không phải SLO mặc định của Redis**.

## 4. Chọn SLI phù hợp cho Redis và ứng dụng Java

Một SLI tốt cần có **tử số, mẫu số, cửa sổ** và ý nghĩa nghiệp vụ rõ ràng.

### Availability SLI theo request

```text
Good requests = eligible requests completed successfully
Bad requests  = eligible requests not completed successfully

availability SLI =
  good requests / (good requests + bad requests)
```

Định nghĩa bad request có thể bao gồm Redis timeout làm API 5xx, không bao gồm client 4xx hợp lệ và traffic kiểm thử, tùy hợp đồng.

### Latency SLI theo ngưỡng

Thay vì dùng một p99 rời rạc làm numerator, có thể định nghĩa:

```text
Good latency events =
  eligible requests with end-to-end latency <= 200 ms

Latency SLI =
  good latency events / eligible requests
```

Ví dụ mục tiêu **99% các request hợp lệ hoàn tất dưới 200 ms** trong 30 ngày. Hình thức *threshold-based event SLI* này thuận tiện để đếm good/bad events và tính error budget.

**p99 và threshold event SLI không hoàn toàn cùng cách tổng hợp:** p99 của một vài phút là quantile từ phân phối; SLO dựa trên sự kiện tốt/xấu có thể cộng số lượng theo thời gian/instance chính xác nếu có counters phù hợp.

### Freshness/processing SLI cho Redis Streams

```text
Good jobs =
  eligible jobs completed with expected effect within 60 seconds

Stream processing SLI =
  good jobs / eligible jobs
```

Cần quyết định cách xử lý job mới tạo chưa đủ 60 giây, duplicate, DLQ, pending recovery và source of truth. Chỉ đếm `XREADGROUP` thành công hoặc `XACK` trả 1 **không chứng minh** email đã đến người dùng.

### SLI có thể dựa trên synthetic probes

Synthetic check có thể liên tục gọi API học bài hoặc ghi/đọc key thử nghiệm, đo thành công/latency từ các vùng mạng. Phải ghi rõ đây là **synthetic availability**, không mặc nhiên bằng tỷ lệ request thật của toàn bộ người dùng.

## 5. Chọn ngưỡng cảnh báo theo rủi ro và khả năng hành động

Một cảnh báo tốt phải mô tả: **vấn đề gì, ảnh hưởng gì, mức độ nào, ai xử lý, trong bao lâu phải hành động, và cách xác minh khôi phục**.

### Ba tầng ngưỡng

| Tầng | Khi nào dùng | Ví dụ |
| --- | --- | --- |
| **Thông tin/dashboard** | Diễn biến cần theo dõi, chưa đòi hành động. | Redis used_memory tăng sau khi nạp dataset. |
| **Warning/ticket** | Rủi ro còn thời gian xử lý theo giờ/ngày. | Dự báo dung lượng còn 7 ngày trước ngưỡng. |
| **Critical/page** | Ảnh hưởng đang xảy ra hoặc sắp ảnh hưởng, cần phản ứng tức thì. | API SLO burn nhanh, Redis primary không ghi được, job deadline liên tục thất bại. |

Không gán `used_memory > 80%` là critical cho mọi server. Với cache `allkeys-lru`, eviction có thể là hoạt động mong muốn; với job queue `noeviction`, áp lực memory và ghi lỗi có thể là sự cố ngay lập tức.

### Ngưỡng tĩnh, động và phối hợp

**Ngưỡng tĩnh:** `p99 API > 200 ms` trong ít nhất 10 phút; đơn giản nhưng có thể bỏ qua đặc điểm tải.

**Ngưỡng theo baseline:** tỷ lệ lỗi hiện tại vượt nhiều lần mức bình thường ở cùng khung giờ. Dễ hữu ích cho cảnh báo phụ, nhưng baseline của một hệ thống đang lỗi kéo dài cũng có thể bị “bình thường hóa”.

**Ngưỡng có nhiều điều kiện:** memory > 85% **và** tốc độ tăng nhanh **và** không còn headroom RSS; hoặc Stream pending age > 5 phút **và** tỷ lệ xử lý đang giảm.

**Ngưỡng theo ngân sách lỗi:** Page nếu phần trăm error budget đang bị tiêu ở tốc độ khiến dịch vụ có nguy cơ vi phạm SLO trước khi kịp phục hồi.

Ưu tiên tổ hợp **symptom + evidence** khi quyết định gửi pager; theo dõi chỉ số nguyên nhân để root-cause và capacity planning.

## 6. Ngưỡng có điều kiện và chống nhiễu

Một cảnh báo tĩnh:

```text
Redis memory use > 85%
```

sẽ liên tục bật/tắt nếu metric dao động quanh 85%. Các kỹ thuật giảm nhiễu:

1. **For/persistence:** chỉ bắn cảnh báo nếu điều kiện kéo dài 5–10 phút theo yêu cầu.
2. **Hysteresis:** bật cảnh báo tại 90%, chỉ đóng sau khi giảm dưới 80%, nếu hệ thống alerting có mô hình phù hợp.
3. **Gating theo traffic:** chỉ cảnh báo p99 hoặc error ratio khi số quan sát đủ lớn.
4. **Multi-window:** kết hợp cửa sổ dài và ngắn để phân biệt vấn đề bền vững với spike.
5. **Grouping/dedup:** nếu cùng primary làm 30 Java instances lỗi, đừng page 30 lần với cùng incident.
6. **Maintenance context:** ghi nhận kế hoạch failover/reshard, không tắt mọi cảnh báo SLO nếu người dùng thật đang bị ảnh hưởng.

`for: 5m` trong Prometheus yêu cầu biểu thức tiếp tục thỏa trong thời gian đó theo evaluation cadence; nó không phải lệnh Redis và không thể được dùng như timeout cho kết nối.

**Cảnh báo không báo kết thúc được là cảnh báo chưa hoàn chỉnh.** Phải có điều kiện recover và cách xác minh (ví dụ error budget burn trở lại ngưỡng, Stream age giảm, API p99 phục hồi), không chỉ một notification mở.

## 7. Tính error budget và phần đã tiêu

Giả sử SLO request-based là 99,9% trong 30 ngày. Số request eligible là `N`, bad requests là `B`:

```text
AllowedBadRatio = 1 - 0.999 = 0.001
BudgetCount = N × AllowedBadRatio
ConsumedFraction = B / BudgetCount
RemainingFraction = max(0, 1 - ConsumedFraction)
```

Ví dụ:

```text
N = 2,000,000 eligible requests
B = 1,400 bad requests

BudgetCount = 2,000
Consumed = 1,400 / 2,000 = 70%
Remaining = 600 requests = 30%
```

Trong một **rolling 30-day window**, cả N và B thay đổi khi traffic mới đi vào và dữ liệu cũ rời cửa sổ. Vì vậy budget count không cố định theo tháng khi số requests thay đổi; dashboard phải tính dựa trên tập dữ liệu thực tế.

### Trường hợp budget âm

Nếu B > BudgetCount, budget còn lại về mặt số học là số âm, nghĩa là SLO đã bị vượt quá. Dashboard có thể hiển thị **remaining = 0%** và **overspend = 20%** riêng để người dùng không nhầm “đã âm thì không cần hành động nữa”.

### Một ngân sách chung hay nhiều ngân sách?

Một nền tảng học tập có thể có SLO khác nhau cho login, reading API, Stream job freshness và payment workflow. **Không dùng cùng một budget** để bù lỗi payment bằng thời gian cache hoạt động tốt. Mỗi SLO cần owner, eligible population, cửa sổ và chính sách vận hành riêng.

## 8. Burn rate: tốc độ tiêu ngân sách lỗi

Burn rate so sánh **tỷ lệ lỗi thực tế** với **tỷ lệ lỗi được phép theo SLO**:

```text
BurnRate = ObservedBadEventRatio / AllowedBadEventRatio

SLO = 99.9%
AllowedBadEventRatio = 0.001

Actual bad ratio 0.001 = 0.1% -> burn = 1×
Actual bad ratio 0.006 = 0.6% -> burn = 6×
Actual bad ratio 0.0144 = 1.44% -> burn = 14.4×
```

Burn rate `1×` nghĩa là tại tốc độ lỗi hiện tại, hệ thống đang tiêu ngân sách **đúng tốc độ trung bình được phép**; không có nghĩa SLO đang thất bại ngay. Burn `14.4×` cho thấy nếu kéo dài, ngân sách cạn nhanh hơn nhiều.

### Ước lượng phần budget bị đốt trong một cửa sổ

Khi traffic tương đối ổn định và mẫu số là thời gian (hoặc request arrival rate gần như đều), có thể ước lượng:

```text
BudgetConsumedFraction ≈
  BurnRate × WindowDuration / SLOEvaluationDuration

Ví dụ rolling 30 ngày = 720 giờ
Burn 14.4× trong 1 giờ:
  14.4 × 1 / 720 = 0.02 = 2% budget

Burn 6× trong 6 giờ:
  6 × 6 / 720 = 0.05 = 5% budget
```

**Cảnh báo quan trọng:** với SLO **request-based** và traffic biến thiên mạnh, công thức dựa trên thời gian chỉ là **xấp xỉ**. Cách chính xác hơn là đếm bad events và tổng eligible events trong cửa sổ liên quan, chia cho budget count thực tế. Không gắn cứng “burn 14.4× trong 1h = đúng 2% bad request budget” cho một workload có traffic mỗi giờ chênh nhau 100 lần.

## 9. Multi-window burn-rate alert: phát hiện cả lỗi nhanh và lỗi kéo dài

Một chiến lược thường dùng cho SLO 30 ngày là phối hợp **cửa sổ dài** và **cửa sổ ngắn**, tránh page vì một spike quá ngắn nhưng vẫn phát hiện outage thật.

Ví dụ mang tính thiết kế ban đầu:

| Cấp cảnh báo | Burn rate | Cửa sổ dài + ngắn | Ý tưởng |
| --- | ---: | --- | --- |
| Critical fast burn | > 14,4× | 1 giờ và 5 phút | Tìm sự cố tiêu budget rất nhanh. |
| Critical sustained burn | > 6× | 6 giờ và 30 phút | Tìm lỗi kéo dài nhiều giờ. |
| Warning slow burn | > 3× | 1 ngày và 2 giờ | Tạo ticket để xử lý trước khi cạn budget. |
| Warning chronic | > 1× | 3 ngày và 6 giờ | Nhận ra lỗi nhỏ nhưng dai dẳng. |

Các cặp trên là **ví dụ chiến lược SRE thường gặp**, cần điều chỉnh theo quy mô traffic, giờ trực, tác động nghiệp vụ, evaluation window và thời gian có thể phản ứng. Với dịch vụ volume thấp, burn-rate ratio có thể rất dao động; cần lượng mẫu tối thiểu và có thể thêm synthetic probes/longer windows.

### Vì sao cần hai cửa sổ?

- Cửa sổ **dài** chứng minh tác động có ý nghĩa trong một khoảng đáng kể.
- Cửa sổ **ngắn** xác nhận sự cố **vẫn đang diễn ra**, tránh page do một lỗi lớn đã kết thúc.

Ví dụ lỗi 100% kéo dài 10 phút rồi tự phục hồi: cửa sổ 1 giờ còn tỷ lệ lỗi cao, nhưng 5 phút mới nhất sau phục hồi có thể đã sạch; **không nên đánh thức trực ca chỉ vì cửa sổ dài vẫn xấu** nếu không còn việc cần làm.

### Đừng chỉ dựa vào burn rate khi không có request

Một dịch vụ ngừng nhận traffic có thể có error ratio không xác định do denominator bằng 0, trong khi outage rất nghiêm trọng. Cần **black-box probe**, traffic drop monitor hoặc availability checks độc lập để không “biến mất khỏi dashboard” khi không có yêu cầu nào được ghi nhận.

## 10. Ví dụ Prometheus: tạo tỷ lệ lỗi và burn-rate rules

Giả sử Java service xuất counter **đã chuẩn hóa và xác thực**:

```text
learning_api_requests_total{service="learning-api", outcome="success"}
learning_api_requests_total{service="learning-api", outcome="error"}
```

Tên metric chỉ là **đề xuất cho bài học**, không phải tên mặc định của Spring Boot, Micrometer hay Redis exporter. Ứng dụng phải định nghĩa success/error và tập eligible thống nhất; không tính các requests không eligible vào denominator.

Ví dụ Prometheus recording rules:

```yaml
groups:
  - name: learning-api-slo
    interval: 30s
    rules:
      - record: learning_api:bad_ratio:rate5m
        expr: |
          sum(rate(learning_api_requests_total{service="learning-api",outcome="error"}[5m]))
          /
          clamp_min(sum(rate(learning_api_requests_total{service="learning-api"}[5m])), 1e-9)

      - record: learning_api:bad_ratio:rate1h
        expr: |
          sum(rate(learning_api_requests_total{service="learning-api",outcome="error"}[1h]))
          /
          clamp_min(sum(rate(learning_api_requests_total{service="learning-api"}[1h])), 1e-9)

      - alert: LearningApiFastErrorBudgetBurn
        expr: |
          (learning_api:bad_ratio:rate1h > 14.4 * 0.001)
          and
          (learning_api:bad_ratio:rate5m > 14.4 * 0.001)
        for: 2m
        labels:
          severity: critical
          service: learning-api
        annotations:
          summary: "Learning API đang tiêu error budget quá nhanh"
          description: "Kiểm tra API SLI và Redis/Java dependencies"
```

**Phải review trước khi dùng production:**

- Ví dụ này giả định các counter success/error là **toàn bộ request eligible**; nếu exporter còn gắn `outcome="cancelled"`, hãy quyết định đúng SLI.
- `clamp_min(..., 1e-9)` tránh phép chia cho 0 nhưng không tạo dữ liệu hợp lệ khi traffic bằng 0. Cần **gating theo tổng request**, health probes và alert missing metrics riêng.
- Đây chỉ là **nhánh fast-burn**; triển khai đủ chiến lược còn các cặp 6h/30m, 1d/2h và rule slow-burn/ticket.
- Khi dùng nhiều region/tenant, phải xác định SLO có cần alert theo từng vùng/tenant hay aggregate; một vùng lỗi có thể bị vùng lớn khỏe che mất.
- Counter reset do JVM restart phải được xử lý bằng các hàm phù hợp như `rate`, không dùng hiệu trực tiếp của counter raw.
- Cần thử rule bằng historical data, synthetic faults và kiểm tra Alertmanager routing trước khi kích hoạt paging.

### Volume gating minh họa

Có thể thêm điều kiện lượt request trong 5 phút:

```promql
sum(increase(learning_api_requests_total{service="learning-api"}[5m])) > 100
```

**100** là số ví dụ tùy mức traffic. `increase` có thể nội suy theo khoảng scrape, nên không coi nó là một truy vấn chính xác tuyệt đối số sự kiện nguyên. Tránh đặt gate khiến một vùng ít người dùng có outage toàn phần bị bỏ qua; dùng black-box checks và chính sách cho low-traffic services.

## 11. Ngưỡng cho Redis: symptom, saturation và nguyên nhân

Redis có nhiều metrics quan trọng, nhưng ngưỡng cần xuất phát từ hành vi nghiệp vụ và capacity test.

| Vùng giám sát | Tín hiệu | Ngưỡng/điều kiện khởi đầu để thử |
| --- | --- | --- |
| Khả dụng | Redis exporter/probe không kết nối được | Page nếu API SLI cũng lỗi hoặc node primary critical; monitor mất dữ liệu telemetry riêng. |
| Client latency | Redis command RTT p95/p99 ở Java | So với baseline/SLO của operation, gate bằng sample count. |
| Memory | used_memory/maxmemory và RSS/cgroup memory | Warning tại headroom giảm; critical khi có OOM/noeviction hoặc nguy cơ gần hạn. |
| Eviction | Rate của evicted keys | Chấp nhận được cho cache; nghiêm trọng cho state không được mất. |
| Expiration | expired keys, TTL pattern | Không tự là lỗi; cảnh báo nếu expiration bất thường gây mất phiên. |
| CPU | CPU main thread/host, command rate | Kết hợp p99, queueing và expected load. |
| Connections | connected clients, blocked clients, rejected connections | Cảnh báo cùng timeout/pool exhaustion. |
| Replication | replica link/lag, failover state | Tùy RPO/RTO và khả năng promote; quan trọng cho queue/state. |
| AOF/RDB | bgsave/rewrite errors, fsync delays | Alert dữ liệu có yêu cầu durability; review disk và backup. |
| Streams | pending/oldest pending/consumer lag | Theo deadline processing và tỷ lệ hoàn tất job. |
| Cluster | slot coverage, FAIL/PFAIL, MOVED/ASK | Phân biệt resharding có kế hoạch và mất khả dụng. |

Một cảnh báo Redis hạ tầng không nên được dùng để **thay thế** SLI end-to-end. Nếu Java pool chờ connection 500 ms, p99 API tăng mà Redis command runtime vẫn nhỏ, tập trung điều tra client/pool chứ không tự tăng Redis CPU.

## 12. Ngưỡng bộ nhớ: dùng headroom thật, không chỉ phần trăm maxmemory

Redis có `used_memory`, `used_memory_rss`, `used_memory_peak`, `maxmemory` và `mem_not_counted_for_evict`. Khi lập cảnh báo phải phân biệt:

- **maxmemory**: giới hạn eviction theo semantics Redis, không phải trần RSS/cgroup tuyệt đối.
- **used_memory**: allocation Redis hạch toán, có một số buffers không được tính vào ngưỡng eviction.
- **RSS/cgroup**: RAM thực tế resident và hạn container có thể chịu allocator fragmentation/COW.
- **headroom**: phần trống còn đủ cho spikes, AOF rewrite, replication resync, RDB fork và Java/network load.

```redis
INFO memory
INFO persistence
MEMORY STATS
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

### Hai ngưỡng khác nhau cho hai workload

**Cache có `allkeys-lru`:** used_memory có thể gần maxmemory trong trạng thái ổn định; một mức eviction thấp cùng cache hit ratio tốt vẫn có thể chấp nhận. Cảnh báo quan trọng hơn khi hit rate giảm, database fallback quá tải hoặc API p99 xấu.

**Stream job queue với `noeviction`:** khi memory tiến sát maxmemory, write mới có thể lỗi OOM. Page sớm khi growth rate + time to limit nhỏ hơn thời gian đội vận hành có thể tăng capacity; ưu tiên SLI xử lý job và số write rejected.

### Khi maxmemory bằng 0

Trên một số cấu hình Redis, `maxmemory=0` nghĩa là **không đặt giới hạn maxmemory theo Redis** (có khác biệt ở các bản/kiến trúc cũ). Khi đó **không chia used_memory/maxmemory**; phải theo dõi RSS và memory limit của OS/container.

### Tỷ lệ không là toàn bộ câu chuyện

```text
Node A: used_memory/maxmemory = 92%
        tăng 0.1%/tuần, cache hit tốt, eviction theo policy

Node B: used_memory/maxmemory = 65%
        tăng 5%/giờ, AOF rewrite sắp chạy, noeviction

Node B có thể cần hành động sớm hơn A.
```

## 13. Ngưỡng connection, output buffer và blocked clients

Redis cần quản lý số client, query buffers, output buffers và connections phục vụ Pub/Sub/replica. Các lệnh đọc hữu ích:

```redis
INFO clients
CLIENT LIST
INFO memory
CONFIG GET maxclients
CONFIG GET client-output-buffer-limit
```

**Tín hiệu warning/critical cần xét:**

| Metric/triệu chứng | Ý nghĩa | Hành động |
| --- | --- | --- |
| connected_clients tăng nhanh | Connection leak hoặc traffic tăng | So sánh app instances, pool config, reconnects. |
| rejected_connections tăng | Redis từ chối kết nối do giới hạn/tài nguyên | Kiểm tra maxclients, file descriptors, API errors. |
| blocked_clients cao | Nhiều lệnh blocking như XREADGROUP/BLPOP hoặc chờ khác | Phân biệt blocking **dự kiến** với thiếu capacity. |
| client output buffer tăng | Client/replica/PubSub consumer đọc quá chậm | Giảm payload, backpressure, xử lý slow consumer. |
| Java pool wait tăng | Pool không đủ/chia sẻ sai hoặc traffic spike | Đo contention, không chỉ tăng maxclients. |

**Không alert chỉ vì `blocked_clients > 0`** nếu hệ thống có 100 worker đang sử dụng `XREADGROUP BLOCK` như thiết kế. Alert khi tỷ lệ vượt baseline bất thường, job latency tăng hoặc throughput xử lý giảm.

Pub/Sub subscriber quá chậm có thể bị Redis ngắt do output-buffer limits, sau đó **mất thông báo khi offline**; nếu delivery bắt buộc cần dùng Stream/queue với cơ chế recovery thay vì chỉ tăng buffer vô hạn.

## 14. Replication, failover và durability: cảnh báo theo RPO/RTO

Replication ở Redis thường bất đồng bộ. Replica lag có thể làm tăng nguy cơ mất write đã ACK nếu primary lỗi. Nhưng metric lag một mình không cho biết số write mất chắc chắn; cần đối soát RPO trong diễn tập.

```redis
INFO replication
INFO persistence
INFO server
```

**Nên theo dõi:**

- Replica link up/down, offset/lag và số replica khỏe/đủ điều kiện promote.
- Primary role thay đổi, Sentinel/Cluster failover events.
- `rdb_last_bgsave_status`, lỗi snapshot và thời gian snapshot gần nhất.
- AOF enabled, rewrite status, fsync pending/delayed, disk saturation.
- Backup age, backup checksum/restore drill và offsite copy status.
- API reconnect/timeout, observed business RTO và dữ liệu write đã ACK còn hay mất.

### Những cảnh báo đáng phân cấp

**Page ngay:** API không thể ghi vào Redis state quan trọng; Redis Cluster thiếu slot và phục vụ lỗi; failover thất bại khiến ứng dụng vi phạm SLO.

**Warning/ticket:** replica lag tăng liên tục hoặc backup age vượt chính sách nhưng API đang khỏe; có đủ thời gian xử lý theo RPO/DR plan.

**Không page chỉ vì một sự kiện RDB save bắt đầu:** đó có thể là hoạt động bình thường. Page nếu thất bại kéo dài, ảnh hưởng SLO, hay mất khả năng bảo vệ dữ liệu theo RPO cam kết.

### Redis Sentinel và Cluster không giống nhau

- Sentinel theo dõi nhóm primary–replica và bầu primary mới qua quorum/majority.
- Redis Cluster chia keyspace theo hash slots và tự có failover/membership.
- Cảnh báo Cluster cần xét `cluster_state`, `cluster_slots_fail/pfail`; Sentinel cần kiểm `SENTINEL CKQUORUM` và tình trạng replica.
- **Không dùng một metric Sentinel cho Cluster không chạy Sentinel**, hoặc coi một Sentinel healthy là bằng chứng API đang phục vụ tốt.

## 15. Stream backlog, consumer group và thời gian chờ xử lý

Redis Streams có hai nhóm số liệu cần phân biệt:

1. **Entry còn lưu:** `XLEN` hoặc metadata Stream cho biết có bao nhiêu entry trong key.
2. **Entry đang chờ hoàn tất của consumer group:** `XPENDING` và `XINFO GROUPS/CONSUMERS` cung cấp thông tin delivery/pending/consumer.

```redis
XLEN lab:monitor:jobs
XINFO STREAM lab:monitor:jobs
XINFO GROUPS lab:monitor:jobs
XINFO CONSUMERS lab:monitor:jobs group:worker
XPENDING lab:monitor:jobs group:worker
```

**Các lệnh cần key/group thực sự tồn tại.** Ví dụ trên minh họa namespace lab; không chạy `XINFO CONSUMERS` hoặc `XPENDING` với group không có.

### Vì sao XLEN không bằng backlog chưa xử lý?

`XLEN` là **số entry còn trong Stream**. Một entry đã được `XACK` vẫn có thể nằm trong Stream tới khi trim/delete, nên `XLEN=1.000.000` không có nghĩa group còn 1 triệu job chưa xử lý. Ngược lại, một entry có thể bị trim nhưng group vẫn có thông tin pending ID tùy phiên bản/chính sách xóa, khiến việc phục hồi payload trở nên khó khăn.

### Cảnh báo phù hợp với job queue

- **Oldest unprocessed job age** vượt thời hạn nghiệp vụ (ví dụ email cần xử lý trong 2 phút).
- **Pending idle time** tăng quá ngưỡng recovery khi một consumer biến mất.
- **Retry rate**, số job vào DLQ, failure của handler và tỷ lệ job hoàn tất.
- **Consumer lag/growth** so với arrival rate, có xét Redis version và cách XINFO tính lag.
- **Retention horizon** còn đủ cho consumer chậm nhất; không trim bừa để dashboard đẹp.

Nếu process xử lý chậm nhưng còn khỏe, chỉ tăng worker có thể làm nghẽn database hoặc email provider. Cần đo throughput bên ngoài Redis và giới hạn concurrency, retry/backoff, idempotency.

## 16. Xu hướng tăng trưởng: đừng chỉ xem giá trị hiện tại

Một Redis instance có thể hôm nay chạy tốt nhưng sẽ chạm giới hạn trong 10 ngày. Việc giám sát chỉ giá trị hiện tại như `used_memory = 70%` thường không cho biết **thời gian còn lại để hành động**.

Những tín hiệu nên lập chuỗi thời gian:

| Tài nguyên/trạng thái | Chỉ số hiện tại | Xu hướng cần biết |
| --- | --- | --- |
| RAM | used_memory, RSS, maxmemory | Tăng bytes/ngày, đỉnh theo giờ, thay đổi sau deploy |
| Keyspace | số key, key sizes, TTL distribution | Tăng số key/ngày, hot key, tenant phát triển |
| AOF/RDB | file size, fsync delays, backup age | Tăng dung lượng disk/tuần, thời gian restore |
| Streams | XLEN, pending, oldest job age | Arrival rate trừ processing rate, retention horizon |
| Clients | connected_clients, output-buffer memory | Số kết nối theo instances/tenants và peak concurrency |
| Replication | lag/offset, reconnects, full resync | Tăng network load, giảm khả năng failover |
| Redis Cluster | memory/CPU theo primary, slot distribution | Hot shard hoặc một vùng tăng nhanh hơn |
| Java | pool wait, p95/p99, retry/error | Latency tăng theo traffic và saturation |

### Phân biệt growth với seasonality

Một hệ thống học tập có thể có traffic gấp 5 lần trong giờ học buổi tối và gần như rảnh vào ban đêm. Nếu chỉ lấy hai điểm 9:00 và 21:00, sẽ nhầm **dao động theo mùa/giờ** với **xu hướng tăng dài hạn**.

Cách tiếp cận:

1. Đo trên ít nhất một số chu kỳ có ý nghĩa (ngày/tuần), phù hợp lịch workload.
2. So sánh cùng khung giờ, hoặc so weekly percentile/rolling medians.
3. Gắn mốc deploy, backfill dữ liệu, thay đổi TTL/retention, shard movement.
4. Phân tách **growth do dữ liệu thật** với memory leak, exporter reset hoặc tăng buffers.
5. Không dùng mô hình tuyến tính làm chân lý khi nhu cầu tăng theo sự kiện chiến dịch/ra mắt khóa học.

### Một chuỗi số liệu minh họa

```text
Week 1 (same weekday peak):  4.0 GiB
Week 2 (same weekday peak):  4.7 GiB
Week 3 (same weekday peak):  5.4 GiB
Week 4 (same weekday peak):  6.1 GiB

Approx weekly growth = 0.7 GiB/week
```

Đây là một xu hướng **gần tuyến tính** trong bốn điểm giả định. Nếu sau khi đổi TTL Redis tăng thêm 1,5 GiB nhưng từ đó ổn định, không nên kéo đường thẳng qua tất cả điểm rồi dự báo mãi.

## 17. Dự báo thời điểm chạm ngưỡng: time-to-exhaustion

Một công thức đơn giản cho chỉ số tăng gần tuyến tính:

```text
UsedNow = lượng đang dùng
Limit = ngưỡng cần tránh
GrowthPerDay = tốc độ tăng dương bình quân sau làm sạch dữ liệu

TimeToLimitDays =
  (Limit - UsedNow) / GrowthPerDay
```

Ví dụ giả định:

```text
UsedNow = 6 GiB
SafeOperationalLimit = 12 GiB
GrowthPerDay = 0.5 GiB/day

Headroom = 12 - 6 = 6 GiB
TimeToLimit = 6 / 0.5 = 12 days
```

Nếu đội vận hành cần ít nhất 7 ngày để mua RAM, di chuyển shard hoặc thay schema, **cảnh báo trước 7 ngày không phải thừa**: nó là điều kiện để tránh chạm giới hạn trước khi xử lý xong.

### Bẫy của công thức

- Khi `GrowthPerDay <= 0`, phép chia không có ý nghĩa dự báo “hết dung lượng” kiểu này.
- Khi workload có peaks theo ngày, dùng **peak baseline** phù hợp chứ không chỉ lấy giá trị trung bình.
- Nếu Redis có eviction bình thường, used_memory có thể không tăng dù key churn/DB fallback tăng.
- `maxmemory` không phải trần OS RSS; AOF/RDB COW và buffers có thể tạo memory peak vượt mức dự đoán.
- Nếu chỉ số đang gần limit và growth không ổn định, cần cảnh báo từ **giá trị hiện tại + sai số dự báo** thay vì chờ model đủ mẫu.

### PromQL predict_linear

Trong Prometheus có thể dùng:

```promql
predict_linear(redis_memory_used_bytes{job="redis"}[7d], 14 * 24 * 3600)
```

Hàm dự đoán giá trị của chuỗi tại thời điểm **14 ngày trong tương lai** theo hồi quy tuyến tính trên 7 ngày lịch sử. Metric `redis_memory_used_bytes` là ví dụ phổ biến ở một số Redis exporter; cần xác nhận tên và labels thực tế.

Không dùng dự báo này để **tự động scale vô điều kiện**. Nó có thể bị lệch do restart, memory churn, reset metric, reshard, snapshot hoặc thay đổi workload. Với Redis Cluster, phân tích **từng primary/shard** thay vì cộng tổng rồi che mất hot shard.

## 18. Dự báo không chỉ cho RAM: AOF, Streams và connection pools

### AOF và disk

Theo dõi dung lượng AOF (thường qua `INFO persistence`) cùng dung lượng đĩa còn trống trên host/container. AOF có thể tăng nhanh trước rewrite rồi giảm sau compact, nên dự báo đơn giản từ file size hiện tại có thể gây báo động giả.

Các điều kiện nguy hiểm:

- Disk free giảm đều, time-to-full ngắn hơn thời gian mở rộng.
- AOF rewrite thất bại, file lớn mãi không được compact theo policy.
- Fsync delays tăng, write p99 xấu cùng disk saturation.
- RDB backup snapshot tốn disk nhưng không còn headroom cho rewrite/temp files.

**Không đặt alert chỉ theo `aof_current_size` tuyệt đối** khi các instance có dataset khác nhau. Theo dõi growth, disk headroom, restore time và lỗi persistence.

### Streams và backlog

Giả sử arrival rate là 8.000 events/minute, worker processing rate là 7.500 events/minute:

```text
Net backlog growth ≈ 8,000 - 7,500 = 500 events/minute
After 60 minutes: 30,000 additional unprocessed events
```

Đây là phép tính đúng khi arrival và processing được đo theo cùng khái niệm event và không có retry/dup gây nhiễu. **Không lấy `XLEN` thay cho unprocessed backlog** nếu Stream giữ cả các entry đã ACK.

Nên đo:

- Arrival rate từ producer.
- Completion rate của worker **sau side effect hợp lệ**.
- Oldest unprocessed age và deadline jobs.
- Retry/DLQ rate.
- Stream retention và pending state.
- Sức chứa hệ thống đích (email provider, SQL, object storage), không chỉ Redis CPU.

### Connection pools

Theo dõi số Java instances × max pool size và số kết nối Redis server đang thấy. Sau scale-out, mỗi instance mới có thể thêm nhiều connection; dự báo tổng kết nối theo số pod/VM và thiết kế pool. Đừng chỉ tăng `maxclients` nếu RAM client buffers hoặc file descriptors đang là giới hạn thực.

## 19. Prometheus: ví dụ quy tắc cảnh báo Redis theo hạ tầng

Dưới đây là **ví dụ có điều kiện** sử dụng tên metric thường thấy ở một số Redis exporter. Phải đối chiếu endpoint `/metrics` thực tế: metric names, labels, counter/gauge semantics và cách exporter thu thập có thể khác.

```yaml
groups:
  - name: redis-capacity
    rules:
      - alert: RedisMemoryHeadroomLow
        expr: |
          (redis_memory_max_bytes{job="redis"} > 0)
          and on(instance)
          (
            redis_memory_used_bytes{job="redis"}
            /
            redis_memory_max_bytes{job="redis"}
            > 0.90
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Redis memory gần maxmemory"
          description: "Kiểm tra policy, RSS/COW, trend và SLO ứng dụng"

      - alert: RedisMemoryForecastHigh
        expr: |
          (redis_memory_max_bytes{job="redis"} > 0)
          and on(instance)
          (
            predict_linear(redis_memory_used_bytes{job="redis"}[7d], 7 * 24 * 3600)
            > 0.95 * redis_memory_max_bytes{job="redis"}
          )
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Dự báo Redis chạm 95% maxmemory trong 7 ngày"
          description: "Review growth, workload, headroom và kế hoạch mở rộng"
```

### Giải thích giới hạn ví dụ

- Các rule là **mẫu tham khảo**, không bảo đảm parser của mọi bản Prometheus/exporter có cùng labels, hoặc metric `redis_memory_max_bytes` luôn tồn tại.
- Toán tử `and on(instance)` yêu cầu series có cùng nhãn `instance`; nếu nhiều Redis jobs cùng instance/port, labels cần đủ để không ghép nhầm. Tốt hơn là dùng labels thống nhất như `cluster`/`instance`/`role` hoặc recording rules được cấu hình riêng.
- Đối với `maxmemory=0` không dùng tỉ lệ; cảnh báo khác phải dựa trên RSS/container limits.
- `predict_linear` trên 7 ngày yêu cầu historical samples phù hợp; nếu mới scrape 10 phút, kết quả không có ý nghĩa dự báo 7 ngày.
- Threshold 90%, 95%, 7 ngày là **ví dụ**, không phải khuyến cáo an toàn chung.
- Prometheus không thay một **công cụ kiểm tra cấu hình và rule tests**; phải chạy kiểm thử trên hệ thống thật trước khi bật paging.

### Counter rate và gauge trend

Dùng `rate(counter[5m])` cho số sự kiện tích lũy như connection rejections, evictions hay API errors; dùng giá trị hiện tại, `avg_over_time`, `max_over_time` hoặc dự báo cho **gauges** như used_memory, connected_clients.

**Đừng áp `rate` trực tiếp vào gauge dung lượng** rồi coi đó là counter semantics. Nếu cần slope của gauge, dùng `deriv`/regression hoặc tính delta với giả định rõ ràng; đánh dấu reset/reshard và xu hướng âm không nên được diễn giải là “sự kiện âm”.

## 20. Redis metrics exporter không thay thế lệnh gốc và kiểm tra chất lượng dữ liệu

Các nguồn Redis trực tiếp:

```redis
INFO server
INFO stats
INFO memory
INFO clients
INFO persistence
INFO replication
INFO commandstats
LATENCY HISTOGRAM
SLOWLOG GET 10
```

Trong Redis Cluster:

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
```

Trong Redis Sentinel (gửi tới **Sentinel port**):

```redis
SENTINEL CKQUORUM mymaster
SENTINEL MASTER mymaster
```

Không dùng tất cả lệnh ở mỗi scrape nếu exporter đã thu đủ thông tin: cần tính chi phí thu thập, quyền ACL, tần suất và khả năng version. Một số lệnh có kết quả lớn, gây overhead khi thu thập quá thường xuyên.

### Chất lượng telemetry cũng cần SLO

- Scrape endpoint có hoạt động? Có bị thiếu samples trong lúc Redis/Exporter chết?
- Timestamp/clock giữa Java, Redis, Prometheus, Alertmanager có đủ đồng bộ?
- Target labels có ổn định qua restart, failover/reshard không?
- Exporter có đo primary/replica chính xác khi role đổi không?
- Các counters có reset hoặc bị “đếm lại” sau exporter restart không?
- Metrics có bị drop vì cardinality, scrape timeout hay config giới hạn?
- Trạng thái `up=0` là lỗi exporter/network hay Redis thật sự down?

**Không mặc định metric biến mất = giá trị 0.** Nếu không scrape được, dashboard có thể trông như lỗi bằng 0 trong khi hệ thống đang mất khả năng quan sát. Cần alert **no data** và black-box probes riêng.

## 21. Java Micrometer: gắn Redis với SLI của ứng dụng

Trong service Java/Spring, có thể ghi các counters và timers của nghiệp vụ bằng Micrometer (hoặc instrumentation tương đương). Ví dụ minh họa:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.TimeUnit;

public class LearningApiTelemetry {
    private final MeterRegistry registry;
    private final Counter successes;
    private final Counter failures;
    private final Timer redisReadTimer;

    public LearningApiTelemetry(MeterRegistry registry) {
        this.registry = registry;
        this.successes = Counter.builder("learning.api.requests")
                .tag("service", "learning-api")
                .tag("outcome", "success")
                .register(registry);
        this.failures = Counter.builder("learning.api.requests")
                .tag("service", "learning-api")
                .tag("outcome", "error")
                .register(registry);

        this.redisReadTimer = Timer.builder("learning.redis.read")
                .description("Client-observed Redis read latency")
                .publishPercentileHistogram()
                .tag("operation", "get_course")
                .register(registry);
    }

    public String readCourse(RedisReadOperation operation) {
        long startNs = System.nanoTime();
        try {
            String result = operation.execute();
            // Only mark request as successful here if the business contract
            // considers this operation a successful eligible request.
            successes.increment();
            return result;
        } catch (RuntimeException ex) {
            failures.increment();
            throw ex;
        } finally {
            redisReadTimer.record(
                    System.nanoTime() - startNs, TimeUnit.NANOSECONDS);
        }
    }

    @FunctionalInterface
    public interface RedisReadOperation {
        String execute();
    }
}
```

### Cách đọc ví dụ

- Metrics `learning.api.requests` và `learning.redis.read` thường được Prometheus registry đổi sang tên/suffix theo quy tắc Micrometer, ví dụ `learning_api_requests_total`; phải kiểm tra output thật thay vì suy từ tên Java.
- Đây là **demo instrumentation** cho một thao tác GET. Ở hệ thống thật, SLI phải đo tại **HTTP/service boundary**; đếm thành công ngay sau một Redis GET chưa đủ chứng minh toàn bộ API response đã thành công.
- Trong `finally`, Timer ghi **latency cả lần gọi Redis lỗi** trong ví dụ; khi biểu diễn dashboard phải có thêm trạng thái outcome hoặc timer riêng theo success/failure nếu cần.
- Không gắn `userId`, `sessionId`, `requestId`, `redisKey` duy nhất lên metric labels: cardinality bùng nổ, tăng chi phí và có thể rò dữ liệu nhạy cảm.
- Với Java framework đã có automatic instrumentation cho Redis client, tránh **đếm trùng** một lời gọi cùng nhiều timers rồi lấy tổng throughput sai.
- Histogram được kích hoạt bằng `publishPercentileHistogram()` nhưng export buckets và tên label phụ thuộc registry/config; cần soát số bucket, boundary, memory overhead và precision của p99.

### Timing pool wait và API latency

Nếu muốn phân tích p99, ngoài Timer Redis command nên đo **connection acquisition wait**, client retries/backoff và API end-to-end. Những phần này có thể giải thích vì sao Redis server latency thấp nhưng người dùng gặp timeout.

## 22. Hạn chế high-cardinality labels và chi phí giám sát

Redis keys thường chứa tenant, course ID, user ID, session ID, email, hoặc UUID. Nếu gắn toàn bộ key vào metric label:

```text
redis_get_duration_seconds{key="session:user:1"}
redis_get_duration_seconds{key="session:user:2"}
...
redis_get_duration_seconds{key="session:user:1000000"}
```

Một triệu series có thể làm Prometheus/TSDB quá tải, tăng RAM/disk và độ trễ query. Cần dùng **nhóm khóa** hoặc loại operation:

```text
key_class="session"
key_class="course_cache"
key_class="leaderboard"
operation="get"
service="learning-api"
cluster="learning-prod"
region="region-a"
```

Những dimensions này vẫn phải được kiểm soát để tổng số combinations không quá lớn. Redis Cluster có thể có nhiều slot, nhưng **không nhất thiết gắn slotId làm label cho từng request**; có thể aggregate theo primary/shard hoặc một tập slot được giám sát chuyên biệt.

### Dữ liệu chi tiết để tìm lỗi ở đâu?

- Metrics: số đo tổng hợp với cardinality thấp.
- Traces: request cụ thể, Redis span với dữ liệu đã làm sạch.
- Logs: lỗi và workflow ID phù hợp retention/ACL, không log token hoặc plaintext nhạy cảm.
- Profiling: xác định CPU/allocator/GC hotspots khi cần.

Không dùng Prometheus label như một nơi lưu log chi tiết. Ngược lại, chỉ có metrics aggregate cũng không thể xác định nguyên nhân một message độc nhất bị kẹt.

## 23. Ngưỡng theo mùa, phát hiện bất thường và thời gian phản ứng

Một cảnh báo ví dụ:

```text
Memory > 80% trong 5 phút -> warning
Memory > 90% trong 5 phút -> critical
```

có thể tạo nhiễu khi app thường đạt 90% vào 20:00 rồi giảm xuống 50% sau TTL expiry. Một giải pháp tốt hơn:

- Dùng baseline theo thứ/ngày/khung giờ khi có seasonality mạnh.
- Kết hợp **mức hiện tại**, **độ dốc**, **headroom**, **time-to-limit** và **SLO symptoms**.
- Xem các thay đổi có kế hoạch: backfill, release, reshard, BGSAVE, AOF rewrite.
- Đặt cảnh báo theo **lead time cần thiết**: 30 phút để failover, 2 ngày để tune TTL, 14 ngày để đặt thêm RAM/cluster node.
- Kiểm chứng false-positive/false-negative dựa trên incident history.

**Tuy nhiên**, baseline của một lỗi kéo dài có thể trở thành “bình thường” nếu adaptive threshold cập nhật liên tục. Giữ một số **ngưỡng tuyệt đối bảo vệ an toàn** như disk free minimum, error budget burn, no data và job deadline; adaptive detection chỉ là lớp hỗ trợ.

### Time-to-action quan trọng hơn một con số đẹp

```text
TimeToLimit = 5 ngày
OperationalLeadTime = 7 ngày
=> Cần tạo ticket/escalation NGAY, dù used_memory mới 72%.

TimeToLimit = 60 ngày
OperationalLeadTime = 7 ngày
=> Có thể theo dõi tăng trưởng, chưa cần page.
```

Khi growth không ổn định hoặc dữ liệu ít, báo “độ tin cậy dự báo thấp” và hành động dựa trên headroom thực hơn là tin một đường hồi quy.

## 24. Error budget policy: ngân sách lỗi dùng để quyết định điều gì?

Error budget không chỉ là dashboard “đã tiêu 40%”. Nó giúp cân bằng **tốc độ phát triển tính năng** với **độ tin cậy** dựa trên mục tiêu đã thống nhất.

Một chính sách tổ chức có thể quy định:

| Mức sử dụng budget | Hành động vận hành phù hợp |
| --- | --- |
| Budget còn dồi dào, burn ổn | Tiếp tục release bình thường, cải tiến độ tin cậy theo backlog. |
| Burn tăng hoặc mất phần lớn budget trong thời gian ngắn | Điều tra nguyên nhân, đẩy cảnh báo và hotfix đúng mức. |
| Budget gần cạn trước khi hết cửa sổ | Tăng kiểm soát thay đổi rủi ro cao, ưu tiên sửa vấn đề ảnh hưởng SLI. |
| Budget đã bị vượt | Incident review, cân nhắc tạm dừng release rủi ro, ưu tiên khôi phục chất lượng; xử lý ngoại lệ có chủ đích. |

Đây là **ví dụ policy**, không phải một quy tắc bắt buộc với mọi đội. Những thay đổi phục vụ bảo mật, khắc phục lỗi nghiêm trọng hoặc yêu cầu pháp lý vẫn cần được đánh giá theo rủi ro, ngay cả khi budget đã cạn.

### Tránh “chơi số” để giữ SLO đẹp

Không loại các request thất bại thật khỏi denominator sau sự cố chỉ để budget trông ít bị tiêu. Không tăng timeout đến 30 giây để giảm số lỗi 5xx nếu SLO latency và trải nghiệm người dùng bị phá. Không tự chuyển một sự cố “không có dữ liệu scrape” thành tỷ lệ lỗi bằng 0.

Một SLI tốt phải có **định nghĩa ổn định**, kiểm toán được và có history cho thay đổi định nghĩa.

## 25. Alertmanager: routing, grouping, inhibition và runbook

Alertmanager nhận cảnh báo từ Prometheus và điều phối notification theo mức nghiêm trọng, nhóm, lịch trực và trạng thái đang xử lý.

### Ví dụ logic điều phối

```text
Critical burn-rate (learning-api)
        |
        v
Page primary on-call + incident channel
        |
        +-- group service=learning-api, cluster=redis-learning
        |
        +-- dedupe nhiều pod cùng lỗi
        |
        +-- link dashboard, runbook, trace exemplar
        |
        +-- sau phục hồi: close + incident review

Warning forecast headroom low
        |
        v
Ticket / Slack ops channel, không page lúc 2 giờ sáng
```

**Không nên page và ticket cùng sự cố cho 30 pods độc lập** nếu cùng một Redis primary làm chúng lỗi. Grouping/inhibition giúp giảm trùng lặp, nhưng không được che một lỗi riêng biệt nghiêm trọng.

### Mỗi alert nên có annotations hữu dụng

Một alert đáng dùng cần:

- Tên/tác động rõ ràng, ví dụ “API học bài đang tiêu budget 14.4×”.
- Link dashboard được lọc theo service/cluster/region.
- Link runbook và người/đội sở hữu.
- SLI và time window, current value/threshold, sample count.
- Các kiểm tra đầu tiên và tiêu chí escalation.
- Cách xác minh recover, không chỉ “restart Redis”.

Alerting configuration là **production code**: kiểm tra syntax, rule evaluation và gửi thử notifications. Không bật paging từ một YAML mẫu chưa được hiệu chỉnh và kiểm thử.

## 26. Runbook mẫu: API chậm do Redis, lỗi burn nhanh

**Trigger:** learning-api error-budget burn vượt ngưỡng fast-burn; Redis client p99 cũng tăng.

### Mục tiêu đầu tiên

Xác định người dùng có bị ảnh hưởng thật không, độ rộng phạm vi, tình trạng lỗi hiện tại và điều kiện khôi phục. Không bắt đầu bằng `FLUSHALL`, restart mọi Redis nodes hoặc tăng `maxmemory` tùy tiện.

### Các bước điều tra

1. **SLI:** xác minh tỷ lệ lỗi, latency, số requests, vùng, endpoints, bắt đầu từ lúc nào.
2. **Java:** connection pool wait, retries, GC, Redis client reconnect, timeout và số inflight.
3. **Redis:** `INFO stats`, `INFO clients`, `INFO memory`, `LATENCY HISTOGRAM`, `SLOWLOG GET 10`.
4. **Storage/persistence:** `INFO persistence`, AOF fsync, snapshot/rewrite, OS disk latency.
5. **Replication/cluster:** `INFO replication`; trong Cluster xem `CLUSTER INFO`, slot coverage/FAIL và MOVED/ASK; Sentinel xem quorum từ Sentinel endpoints nếu dùng.
6. **Workload:** hot keys, batch sizes, Lua/Function, `HGETALL`/`LRANGE` lớn, Stream pending và timeouts.
7. **Mitigation an toàn:** rate limit, rollback deployment, giảm concurrency, xử lý pool, failover theo runbook nếu có, tăng capacity có kiểm chứng.
8. **Verify:** API SLI và burn-rate trở lại ngưỡng, Redis/Java p95/p99 hồi phục, các job chưa xử lý được đối soát.
9. **Post-incident:** ghi số budget đã tiêu, root cause, timeline, action items và cập nhật alert thresholds.

Đặc biệt chú ý: restart Redis có thể làm mất cache, tăng DB load, thay đổi pending job state và kéo dài RTO. Không coi restart là bước sửa mọi loại p99.

## 27. Runbook mẫu: dung lượng Redis tăng nhanh

**Trigger:** dự báo chạm ngưỡng RAM/disk trong 7 ngày, hoặc thực tế còn ít headroom hơn lead time cần thiết.

### Điều tra theo nhóm

```redis
INFO memory
MEMORY STATS
INFO keyspace
INFO clients
INFO replication
INFO persistence
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Câu hỏi cần trả lời:

- Tăng `used_memory_dataset` hay chỉ RSS/fragmentation/buffers?
- Key count và size distribution thay đổi do retention, TTL hoặc release mới?
- Stream chưa trim, pending chưa ACK hay Pub/Sub subscriber chậm?
- Replica resync/AOF rewrite có đang tăng memory tạm thời không?
- Một Redis Cluster primary có nhiều hot slots hơn các primary khác?
- Eviction là bình thường hay đang ảnh hưởng hit rate/SLI?
- Có thể giảm retention an toàn mà vẫn không mất job quan trọng?

### Biện pháp theo thời gian

| Trước mắt | Sau đó | Dài hạn |
| --- | --- | --- |
| Giảm backlog do lỗi, giới hạn burst, xác minh không mất dữ liệu. | Tối ưu encoding/key schema, TTL/retention, output buffer và pool. | Thêm RAM/primary, reshard, tách cache khỏi state quan trọng, quản trị capacity. |

Không chọn `allkeys-lru` cho Redis chứa Stream nhiệm vụ quan trọng chỉ để “hạ used_memory”. Nếu loại key job chưa xử lý, hệ thống có thể mất dữ liệu nghiệp vụ.

## 28. Báo cáo tuần: xu hướng, SLO và rủi ro dung lượng

Một bảng tổng hợp tuần có thể gồm:

| Nhóm | Chỉ số cần báo | Cách đánh giá |
| --- | --- | --- |
| SLO | Availability SLI, latency SLI, error budget remaining | Có đạt rolling window? Burn-rate/incident nào tiêu nhiều budget? |
| Throughput | API requests/s, Redis ops/s | Tăng trưởng so với tuần trước; tải đỉnh? |
| Latency | p50/p95/p99 theo endpoint/Redis command | Đuôi tăng khi traffic tăng hay do deploy? |
| Reliability | Replica lag/failovers, persistence/backup status | Có vượt RPO/RTO hoặc mất khả năng recovery? |
| Capacity | Memory/RSS/maxmemory, disk, connections, COW | Time-to-limit so với lead time? |
| Cache | Hit ratio, eviction, downstream fallback load | Eviction có làm xấu API SLI? |
| Streams | Oldest pending age, completion rate, DLQ | Có backlog lâu hơn deadline? |
| Alert quality | Pages hữu ích, false positives, MTTD/MTTR | Có cần chỉnh threshold hoặc runbook? |

**Ví dụ phần kết luận của báo cáo tuần:**

> Learning API vẫn đạt availability SLO 99,9% nhưng đã tiêu 65% error budget do hai đợt timeout. Redis memory tăng trung bình 0,4 GiB/ngày trên primary B; với giới hạn vận hành đang chọn, dự báo còn 9 ngày. Nhóm ưu tiên sửa connection-pool contention và rà soát TTL/retention trước khi mở rộng capacity. Đây là tình huống giả định để minh họa định dạng báo cáo, không phải số liệu của một hệ thống thật.

Một báo cáo hữu ích phải gắn **đề xuất với owner, deadline và bằng chứng**. Tránh dashboard có hàng trăm biểu đồ nhưng không có kết luận hoặc quyết định được giao.

## 29. Bài thực hành: thiết kế cảnh báo theo bằng chứng

Chỉ dùng Redis lab/staging được phép. Không gây failover, tăng tải rất lớn, chỉnh eviction/persistence hoặc xóa dữ liệu trên production/shared Redis để thử cảnh báo.

### Bài A — Tính error budget

SLO là 99,9% trên 30 ngày với 3 triệu requests eligible. Trong cửa sổ có 1.800 bad requests.

1. Tính budget count và phần còn lại.
2. Tính budget đã tiêu theo phần trăm.
3. Nếu thêm 1.500 bad requests trước khi những request cũ rời cửa sổ, SLO còn đạt không, giả sử tổng eligible requests không đổi?
4. Vì sao không được dùng 43,2 phút downtime để thay cho ngân sách bad request count?

**Đáp án hướng dẫn:** budget count 3.000; đã tiêu 60%, còn 1.200. Nếu tổng bad thành 3.300 và N vẫn 3 triệu, budget vượt 300 bad requests, không đạt.

### Bài B — Tính burn rate

SLO là 99,9%. Trong 1 giờ đo được 0,6% bad events.

1. Allowed bad ratio bằng bao nhiêu?
2. Burn rate bao nhiêu?
3. Nếu workload ổn định và error rate kéo dài 6 giờ trên cửa sổ 30 ngày, ước lượng phần budget tiêu đi?
4. Vì sao tính theo time fraction có thể sai nếu traffic đột biến theo giờ?

**Đáp án:** allowed ratio 0,1%; burn 6×; 6×6/720=5% budget theo giả định tốc độ/traffic ổn định.

### Bài C — Multi-window alert

Một sự cố API trả 5xx liên tục trong 10 phút rồi hồi phục. Thiết kế logic:

- Cửa sổ dài 1 giờ kiểm tra burn > 14,4×.
- Cửa sổ ngắn 5 phút kiểm tra burn > 14,4×.
- Có volume gate và no-data probe.
- Quy định severity, owner và cách xác minh đóng cảnh báo.

Vì sao chỉ xem 1 giờ có thể tiếp tục báo sự cố đã hết, còn chỉ xem 5 phút có thể quá nhạy khi ít request?

### Bài D — Dự báo memory

Một Redis primary dùng 6 GiB, operational limit 12 GiB và tăng gần tuyến tính 0,5 GiB/ngày.

1. Tính headroom.
2. Tính time-to-limit.
3. Nếu mở rộng mất 7 ngày, cảnh báo nên tạo ticket khi còn bao nhiêu ngày?
4. Kể ra ít nhất ba giả định có thể làm dự báo không còn đúng.

**Đáp án:** headroom 6 GiB, 12 ngày; ticket phải có lead time đủ dài trước khi chạm limit, tối thiểu 7 ngày cộng margin theo rủi ro.

### Bài E — Cache eviction và Stream backlog

Một node cache có `used_memory/maxmemory=95%`, eviction tăng nhưng API p99, cache hit rate ổn. Một node khác giữ Stream queue ở 70% nhưng job backlog tăng 500/min và oldest pending vượt deadline.

Chọn cảnh báo nào nên Page, cái nào nên tạo Ticket. Giải thích lý do từ **user-facing SLI** và loại dữ liệu, không chỉ so 95% > 70%.

### Bài F — PromQL và no data

Dựng một sơ đồ exporter → Prometheus → Alertmanager → on-call. Viết các biểu thức/logic cho:

1. Tỷ lệ API 5xx trong 5 phút.
2. Burn-rate 14,4× với cửa sổ dài 1h + ngắn 5m.
3. Warning memory dự báo vượt 95% trong 7 ngày.
4. Alert scrape Redis mất dữ liệu; phân biệt exporter down với Redis down.
5. Giới hạn nhãn `service`, `cluster`, `instance`, `operation` để không nổ cardinality.

Kiểm tra rule trên dữ liệu giả lập, không áp dụng thẳng production.

### Bài G — Incident review và budget policy

Cho incident timeline giả định:

```text
09:00  API 5xx bắt đầu tăng
09:04  Fast burn alert mở
09:06  On-call xác nhận Redis pool exhausted
09:14  Rollback release
09:18  API SLI hồi phục
09:30  Redis client p99 trở lại baseline
```

Hãy tính MTTD theo mốc phát hiện giả định, thời gian tới mitigation, đề xuất cách lưu timeline và nêu một biện pháp ngăn tái diễn. Nếu SLO bị tiêu mất 40% budget trong một incident, release policy có nên thay đổi không? Giải thích theo rủi ro.

## 30. Câu hỏi tự kiểm tra

1. SLI, SLO, SLA và error budget khác nhau thế nào?
2. Vì sao Redis `PING` thành công chưa chứng minh API đáp ứng SLO?
3. Với SLO request-based, denominator có nên bao gồm mọi HTTP 4xx do người dùng gây ra không?
4. Latency SLI threshold-based khác p99 trong một dashboard điểm nào?
5. SLO 99,9% trong 30 ngày có bao nhiêu phút ngân sách lỗi time-based?
6. Tại sao ngân sách time-based không tự bằng request-based?
7. Burn rate 1× và 14,4× có ý nghĩa gì?
8. Vì sao một burn alert nên dùng cửa sổ dài và ngắn?
9. Cửa sổ dài còn lỗi nhưng cửa sổ ngắn khỏe thì nên xử lý paging ra sao?
10. Vì sao low-traffic service cần volume gating và synthetic probe?
11. `used_memory` khác RSS và maxmemory thế nào?
12. Tại sao used_memory/maxmemory 95% đôi khi bình thường với cache?
13. Tại sao 70% memory vẫn có thể nguy hiểm với queue noeviction?
14. Redis `expired_keys` tăng có luôn là lỗi không?
15. Blocked clients có thể là bình thường ở workload nào?
16. Vì sao `XLEN` không đồng nghĩa số Stream jobs chưa xử lý?
17. Cần đo gì ngoài `XPENDING` để biết job thực sự hoàn tất?
18. Khi một primary Redis Cluster nóng, vì sao tổng memory Cluster có thể đánh lừa?
19. `predict_linear` giả định gì khi dự báo time-to-exhaustion?
20. Tại sao AOF rewrite làm file size dự báo tuyến tính kém chính xác?
21. Tại sao metrics scrape bị mất không được tính như tỷ lệ lỗi bằng 0?
22. Chỉ số nào phân biệt Redis node down và exporter down?
23. Vì sao không đặt `userId` hay tên đầy đủ Redis key vào metric label?
24. Global p99 có thể tính bằng trung bình p99 của các JVM không?
25. Tại sao Alertmanager nên group và dedupe các pod cùng lỗi?
26. Một cảnh báo cần runbook và owner vì lý do gì?
27. Khi budget gần cạn, doanh nghiệp có thể thay release policy như thế nào?
28. Vì sao không nên bỏ requests lỗi khỏi SLI để dashboard đẹp hơn?
29. Khi p99 Java xấu mà Redis server execution nhanh, nên tìm vấn đề ở đâu?
30. Báo cáo tuần cần gì để biến một xu hướng tăng thành hành động cụ thể?

## 31. Tổng kết

**Giám sát Redis hiệu quả không dừng ở những ngưỡng CPU, RAM và số lượng connections.** Bắt đầu từ **SLI hướng người dùng**, thống nhất SLO theo cửa sổ và tập request/job, từ đó tính **error budget** và **burn rate** để phân biệt sự cố phải phản ứng ngay với biến động nhỏ đã kết thúc. Với lỗi nghiêm trọng, cảnh báo đa cửa sổ và volume gating giúp giảm false positives mà vẫn phát hiện tiêu ngân sách nhanh.

Với **xu hướng tăng trưởng**, quan sát tốc độ tăng memory/RSS, backlog Stream, AOF/disk, replica lag và số kết nối theo chu kỳ nghiệp vụ. Dự báo **time-to-limit** cùng lead time mở rộng quan trọng hơn một giá trị hiện tại đơn lẻ; không tin tuyệt đối vào đường hồi quy khi có seasonality, reshard hoặc thay đổi workload.

Kết hợp Redis `INFO`, `MEMORY STATS`, `LATENCY HISTOGRAM`, `CLUSTER INFO`, Stream metrics với Java request/Redis client instrumentation, Prometheus/Alertmanager và runbooks. Mỗi alert cần **tác động, severity, owner, ngưỡng/cửa sổ, nguồn số liệu, cách xử lý và điều kiện khôi phục**. Tối ưu theo **độ tin cậy, tính đúng của dữ liệu và khả năng hành động**, không tối ưu để dashboard có nhiều tín hiệu xanh.

### Tài liệu tham khảo

- Redis Docs — [INFO command](https://redis.io/docs/latest/commands/info/): thống kê Redis server, clients, stats, memory, replication, persistence.
- Redis Docs — [LATENCY HISTOGRAM](https://redis.io/docs/latest/commands/latency-histogram/) và [Latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/).
- Redis Docs — [Memory optimization](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/memory-optimization/) và [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/).
- Redis Docs — [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/) và [XINFO GROUPS](https://redis.io/docs/latest/commands/xinfo-groups/).
- Redis Docs — [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) và [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).
- Prometheus documentation — [Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/), [Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/), [Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
- Google SRE Workbook — [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) và [Error Budget Policy](https://sre.google/workbook/error-budget-policy/).
- Micrometer — [Documentation](https://docs.micrometer.io/micrometer/reference/): Java counters, timers, histograms và exporter instrumentation.

