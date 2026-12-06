# Giới hạn thời gian, số mẫu và mức đồng thời của truy vấn

## 1. Vì sao cần giới hạn tài nguyên truy vấn Prometheus?

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics dạng time series từ scrape và service discovery, áp dụng relabeling, ghi vào TSDB, sau đó phục vụ PromQL cho dashboard Grafana, recording/alerting rules và các API clients. Khi số metrics, nhãn, instances và khoảng thời gian truy vấn tăng, một truy vấn có thể cần rất nhiều CPU, bộ nhớ và thao tác đọc TSDB.

Hãy tưởng tượng hệ thống có 50.000 series `http_requests_total`. Dashboard Grafana hiển thị chúng theo từng `route,method,code,instance` trong 30 ngày, bước thời gian 15 giây. Người trực mở đồng thời nhiều dashboard như vậy. Ngay cả khi mỗi truy vấn đều hợp lệ về cú pháp, Prometheus có thể quá tải, chậm trả lời các truy vấn khác và ảnh hưởng tới rule evaluation.

Để bảo vệ hệ thống, Prometheus có ba giới hạn quan trọng:

1. **Thời gian truy vấn** — một query được phép chạy bao lâu trước khi bị hủy?
2. **Số mẫu được nạp vào bộ nhớ** — một query được phép dùng bao nhiêu samples theo bộ đếm giới hạn của PromQL engine?
3. **Mức đồng thời** — tại một thời điểm có bao nhiêu queries được thực thi trong PromQL engine?

Đây là **ba rào chắn bổ sung nhau**, không phải ba cách diễn đạt của cùng một quota. Chỉnh một giới hạn không tự giải quyết hai giới hạn còn lại.

### Mục tiêu học tập

Sau bài thuộc chương **Hiệu năng**, bạn có thể:

- Giải thích `--query.timeout`, `--query.max-samples` và `--query.max-concurrency`, bao gồm giá trị mặc định thường gặp.
- Phân biệt **samples trả về client**, **samples được đọc/tính trong engine**, **peak samples trong bộ nhớ**, **số series** và **số request đồng thời**.
- Ước lượng kích thước kết quả `query_range` theo số series, khoảng thời gian và `step`, đồng thời biết vì sao phép tính này **không phải** dự báo chính xác memory/CPU.
- Phân biệt server timeout, API `timeout`, Grafana data source timeout, reverse-proxy/client timeout và thời gian chờ concurrency slot.
- Biết `limit` ở API chỉ giới hạn **số series trong kết quả**, không thay thế giới hạn số mẫu được engine xử lý.
- Tối ưu PromQL theo selector, cardinality, time range, step và recording rules trước khi tăng quotas.
- Đọc HTTP error, query statistics, query log và metrics để xây dựng runbook xử lý sự cố.
- Nhận biết khả năng **query-cost** ở các phiên bản Prometheus hỗ trợ và phân biệt nó với những giới hạn truyền thống.

**Bối cảnh bài:** các lệnh và tên jobs sau là ví dụ cho môi trường thử nghiệm. Không thay đổi giới hạn hoặc chạy load test trên production nếu chưa được chủ sở hữu hạ tầng cho phép.

## 2. Bốn tầng chi phí của một PromQL query

Một HTTP request tới `/api/v1/query_range` không đồng nghĩa chỉ có một thao tác đọc series rồi trả response. Có các tầng:

```mermaid
flowchart LR
    A["Grafana / API client"] --> B["HTTP endpoint<br/>query hoặc query_range"]
    B --> C["Chờ admission slot<br/>max-concurrency"]
    C --> D["PromQL engine<br/>parse/select/evaluate"]
    D --> E["TSDB / remote read<br/>series, chunks, samples"]
    E --> D
    D --> F["Vector / matrix result"]
    F --> G["Giới hạn kết quả<br/>API limit, encoding"]
    G --> H["HTTP JSON response"]
    T["Timeout deadline"] -.-> C
    T -.-> D
    M["Max samples in memory"] -.-> D
```

| Tầng | Câu hỏi cần hỏi | Một thước đo ví dụ |
| --- | --- | --- |
| **Đầu vào** | Selector chạm bao nhiêu series? Mỗi series có bao nhiêu mẫu trong cửa sổ? | Number of matching series, scan window |
| **Thực thi** | Có bao nhiêu bước đánh giá? Có join/subquery/range functions không? | Engine evaluation duration, query stats |
| **Bộ nhớ** | Query nạp/giữ bao nhiêu samples và intermediate vectors? | `--query.max-samples`, peak samples stats |
| **Kết quả** | Có bao nhiêu chuỗi/điểm được gửi qua JSON? | `series × evaluation steps`, response size |
| **Cạnh tranh tài nguyên** | Có bao nhiêu queries đang đợi/chạy? | Concurrency slots, queue time |

Nếu một query `sum(rate(counter[5m]))` cuối cùng trả **một số**, engine vẫn có thể phải đọc **rất nhiều series và samples** để tính số đó. Ngược lại, một query đơn giản có thể trả nhiều điểm JSON nhưng có chi phí tính toán thấp hơn một biểu thức phức tạp chứa joins hoặc nested subqueries. Không suy từ số phần tử kết quả ra số mẫu engine đã xử lý.

### 2.1. Truy vấn instant và truy vấn range

**Instant query**:

```http
GET /api/v1/query?query=<PromQL>
```

Đánh giá expression tại **một thời điểm**. Trả scalar, vector, matrix hoặc string tùy loại expression, nhưng đối với instant vector thường gồm giá trị của mỗi series phù hợp.

**Range query**:

```http
GET /api/v1/query_range?query=<PromQL>&start=...&end=...&step=...
```

Đánh giá expression nhiều lần tại các thời điểm:

```text
t0 = start
t1 = start + step
t2 = start + 2 × step
...
tk <= end
```

Theo API, `start` và `end` là các biên bao gồm, và `step` là độ phân giải đánh giá. Một request range **không có nghĩa** “chỉ đọc đúng samples được scrape ở những timestamp t0...tk”; range vector functions như `rate(metric[5m])` còn nhìn vào **cửa sổ trước mỗi bước**.

### 2.2. Không nhầm `step` và scrape interval

- **Scrape interval**: chu kỳ Prometheus lấy mẫu từ exporter, ví dụ 15 giây.
- **Query step**: khoảng cách giữa các thời điểm đánh giá trong `query_range`, ví dụ 60 giây.
- **Range-vector window**: số phút dữ liệu mà một function như `rate(metric[5m])` nhìn lại ở mỗi bước.
- **Evaluation interval**: chu kỳ Prometheus tự chạy recording/alerting rules, ví dụ 30 giây.

Chúng không tự đồng nhất. Tăng `step` có thể giảm số điểm kết quả, nhưng **không làm giảm scrape cardinality hoặc số series được lưu trong TSDB**. Ngược lại, đổi scrape interval ảnh hưởng chất lượng dữ liệu đầu vào, không phải một biện pháp an toàn để cứu một dashboard đang dùng query quá rộng.

### 2.3. Cùng một kết quả, chi phí khác nhau

Ví dụ truy vấn:

```promql
sum(
  rate(http_requests_total{job="checkout"}[5m])
)
```

Với một lần đánh giá, nó có thể trả duy nhất một giá trị **requests/second**. Nhưng nếu `job="checkout"` có 100.000 series khác nhau theo `route,method,code,instance`, engine vẫn phải đi qua những series được chọn để thực hiện `rate` và `sum`. Có thể giảm số series **trong kết quả cuối** xuống 1 nhưng không giảm số series **đầu vào** xuống 1.

Mô hình tư duy đúng:

```text
Result cardinality     ≠ Input cardinality
Returned sample count  ≠ Samples read by engine
Scrape sample limit    ≠ Query sample limit
Query rate limit       ≠ Query concurrency limit
```

## 3. Ba giới hạn cốt lõi của Prometheus

Theo tài liệu command-line Prometheus hiện hành, các giá trị mặc định phổ biến:

| Cờ chạy Prometheus | Mặc định | Áp dụng cho | Khi vượt giới hạn |
| --- | ---: | --- | --- |
| `--query.timeout` | `2m` | Thời gian tối đa một query được phép sử dụng | Query bị hủy với lỗi timeout |
| `--query.max-samples` | `50000000` | Số samples tối đa một query có thể nạp vào bộ nhớ trong quá trình thực thi | Query bị từ chối/hủy do vượt sample budget |
| `--query.max-concurrency` | `20` | Số queries được thực thi đồng thời trong engine | Query dư phải đợi admission slot; có thể timeout trong lúc chờ |

Các giá trị trên **không phải khuyến nghị phải đặt giống nhau cho mọi hệ thống**. Hãy kiểm tra **phiên bản và flags thực tế** vì server có thể đã được cấu hình khác hoặc được quản lý bởi Prometheus Operator/Helm, và những phiên bản mới có feature `query-cost` bổ sung loại giới hạn.

### 3.1. Ba câu hỏi khác nhau trong một ví dụ

Giả sử một truy vấn của Grafana:

```text
query_range:
  duration = 24h
  step = 15s
  selected series ≈ 20.000
  measured execution = 80s
  estimated peak samples = 25 million
  simultaneous active queries = 25
```

- Nếu **timeout = 60s**, truy vấn có thể thất bại do thời gian trước khi nhận kết quả.
- Nếu **max-samples = 10 million**, truy vấn có thể thất bại do sample budget dù timeout còn thời gian.
- Nếu **max-concurrency = 10**, chỉ mười queries được thực thi đồng thời; những query còn lại **chờ slot**, làm tăng tổng latency và nguy cơ timeout.
- Nếu tăng cả ba giới hạn cùng lúc mà không giảm chi phí query, server có thể phải gánh **nhiều queries lớn hơn** và tăng nguy cơ áp lực RAM/CPU.

Không điều chỉnh một cờ theo cảm giác; cần xác định truy vấn đang thất bại ở **tầng nào**.

## 4. Giới hạn thời gian: `--query.timeout`

`--query.timeout` giới hạn thời gian tối đa mà PromQL query được phép chạy trước khi bị hủy. Giá trị mặc định trong tài liệu Prometheus hiện hành là **2 phút**. Nó hoạt động như **deadline** cho truy vấn, không phải một lệnh giới hạn CPU tương ứng.

Ví dụ cấu hình **minh họa**, chỉ để đọc ý nghĩa của flags:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --query.timeout=45s
```

Lệnh trên **không được thực thi bởi bài học**. Khi Prometheus được quản lý bằng systemd, Kubernetes hoặc Operator, flags phải được thay đổi qua cơ chế triển khai đúng của tổ chức; đừng chạy một Prometheus thứ hai trỏ vào cùng TSDB directory của instance đang hoạt động.

### 4.1. Timeout là thời gian thực, không phải số điểm trả về

Một query nhỏ đôi khi vẫn chậm do:

- Query phải đợi trong hàng admission vì nhiều queries khác đang chiếm slots.
- Bộ nhớ/CPU đang bị cạnh tranh; garbage collection và I/O tăng.
- TSDB/remote read đang chậm, cache lạnh hoặc truy vấn chạm rất nhiều blocks.
- Regex label selector phải mở rộng nhiều series.
- PromQL join/subquery có số intermediate series rất lớn.
- Server đang compaction hay bị giới hạn CPU quota.

Một query chỉ trả một series vẫn có thể chạm timeout; một query trả hàng nghìn series có thể chạy nhanh khi dữ liệu ít và được chọn tốt.

### 4.2. Server timeout và request timeout là hai giới hạn

HTTP API `/api/v1/query` và `/api/v1/query_range` hỗ trợ tham số:

```text
timeout=15s
```

Nó đặt timeout cho **request đó**, nhưng không thể làm thời gian thực thi vượt quá mức trần server. Giả sử server có `--query.timeout=2m`:

| Request | Timeout hiệu lực thông thường |
| --- | --- |
| Không truyền `timeout` | Dùng trần server, ví dụ 2m |
| `timeout=15s` | Bị giới hạn ở 15 giây |
| `timeout=5m` | Không nâng vượt trần server 2m; bị cap về trần |

Trong các phiên bản có feature `query-cost` bật và cấu hình `global.query_max_duration`, giới hạn này có thể thay thế trần `--query.timeout`; xem mục 15.

### 4.3. HTTP client, Grafana và reverse proxy cũng có timeout

Một tuyến phổ biến:

```mermaid
flowchart LR
    U["Browser"] --> G["Grafana<br/>data source timeout"]
    G --> N["Reverse proxy / gateway<br/>request timeout"]
    N --> P["Prometheus HTTP API<br/>request timeout"]
    P --> Q["PromQL engine<br/>server query.timeout"]
```

**Thời hạn thực tế thường bị chặn bởi tầng sớm nhất hết hạn.** Ví dụ:

```text
Grafana timeout: 60s
Proxy timeout:   45s
Prometheus:     120s
```

Một panel có thể mất kết nối ở ~45 giây dù Prometheus cho phép chạy 120 giây. Tăng `--query.timeout` không giải quyết được proxy timeout. Ngược lại, tăng timeout ở Grafana không giúp query vượt trần server.

Các giá trị đều **chỉ là ví dụ cấu hình**. Không suy rằng mọi Grafana/reverse proxy dùng đúng các giá trị ấy.

### 4.4. Timeout có thể xảy ra khi chờ concurrency slot

Khi tất cả query slots đang được sử dụng, một request mới phải chờ. **Deadline có thể trôi qua ngay trong lúc xếp hàng**, nên error timeout không luôn có nghĩa query đã tiêu tốn toàn bộ khoảng thời gian cho thực thi PromQL.

Trong query log, trường như `execQueueTime` giúp phân biệt thời gian chờ admission với thời gian thực thi. Xem mục 12 để chẩn đoán.

### 4.5. Không xem timeout là giải pháp tối ưu truy vấn

Nếu chỉ tăng timeout từ 2m lên 10m:

- Dashboard có thể treo lâu hơn trước khi báo lỗi.
- Một query quá rộng có thể giữ bộ nhớ và CPU lâu hơn.
- Request lâu hơn có thể làm các client khác chờ nhiều hơn.
- Việc refresh tự động có thể chồng thêm workload dù người dùng không còn xem panel.

**Thứ tự xử lý:** thu hẹp query, rút khoảng thời gian, tăng step hợp lý, xem cardinality, áp dụng recording rules, đo thời gian thực tế; chỉ sau đó mới cân nhắc thay đổi timeout theo SLO và capacity.

## 5. Giới hạn số mẫu: `--query.max-samples`

`--query.max-samples` đặt số **samples tối đa mà một query có thể nạp vào bộ nhớ của PromQL engine**. Giá trị mặc định thông thường là **50.000.000**. Khi vượt hạn mức, query không được thực thi thành công, thay vì server tiếp tục giữ một lượng samples không giới hạn trong RAM.

Ví dụ cờ **minh họa, không chạy trên production**:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --query.max-samples=10000000
```

Đặt giới hạn thấp hơn có thể bảo vệ bộ nhớ nhưng cũng khiến những queries/rules đang chạy bình thường bắt đầu thất bại. Đặt giới hạn rất cao không đồng nghĩa server chắc chắn đủ RAM cho các native histograms, intermediate vectors hay nhiều queries đồng thời.

### 5.1. Max samples không phải số điểm hiển thị

Hãy tách bốn đại lượng:

| Đại lượng | Ý nghĩa | Có bằng `query.max-samples` không? |
| --- | --- | --- |
| **Series touched** | Số series đầu vào được selector/engine truy cập | **Không** |
| **Samples read** | Những mẫu engine đọc trong quá trình đánh giá | **Không nhất thiết** |
| **Peak/loaded samples** | Số mẫu mà engine đang nạp/giữ theo ngữ nghĩa budget bộ nhớ | **Liên quan trực tiếp** tới giới hạn truyền thống |
| **Returned samples** | Điểm xuất hiện trong HTTP response, thường matrix/vector | **Không đồng nhất** với samples được xử lý |

Ví dụ:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Nếu có 100.000 input series và mỗi series có khoảng 20 samples trong cửa sổ 5 phút, query vẫn có thể phải đọc lượng dữ liệu tương ứng **~2 triệu mẫu đầu vào** dù chỉ trả một hoặc vài series theo `service`. Mức sử dụng RAM thực tế phụ thuộc engine, kiểu samples, nén, cách iterator và thứ tự đánh giá — không lấy kết quả toán học này làm phép đo peak memory.

### 5.2. `--query.max-samples` khác `sample_limit` trong scrape job

Hai tên cờ dễ bị nhầm:

```yaml
scrape_configs:
  - job_name: checkout
    sample_limit: 100000
    static_configs:
      - targets: ["checkout-a:8080"]
```

`scrape_configs[].sample_limit` giới hạn **số samples chấp nhận trong một lần scrape** sau metric relabeling; vượt quá có thể khiến **toàn bộ scrape bị coi thất bại**. Trong khi đó, `--query.max-samples` giới hạn **tài nguyên của một lần đánh giá PromQL** trên dữ liệu đã ingest. Chúng nằm ở hai giai đoạn khác nhau:

```text
Exporter -> scrape sample_limit -> TSDB -> query.max-samples -> query result
```

Không giảm `sample_limit` để “tăng tốc PromQL” mà không đánh giá tác động mất dữ liệu, và không tăng `query.max-samples` với kỳ vọng nó giúp exporter gửi nhiều metrics hơn.

### 5.3. Tác động của regex, range vector và subquery

Các biểu thức sau có thể tạo chi phí rất khác:

**Truy vấn có scope:**

```promql
rate(http_requests_total{
  job="checkout",
  environment="production",
  service="checkout"
}[5m])
```

**Truy vấn rộng:**

```promql
rate(http_requests_total{job=~".*"}[1h])
```

Biểu thức rộng có thể chọn nhiều jobs, nhiều services và nhiều giá trị route/status. Hơn nữa, matcher `job=~".*"` có thể khớp cả series thiếu nhãn `job` theo ngữ nghĩa regex-match-empty của Prometheus; trong thực tế `job` thường có trên samples được scrape, nhưng không nên dùng regex All tùy tiện làm filter bảo vệ.

**Subquery nested:**

```promql
max_over_time(
  rate(http_requests_total{service="checkout"}[5m])[24h:15s]
)
```

Đây là kiểu biểu thức có thể đòi đánh giá một biểu thức con qua **24 giờ, cứ 15 giây một lần**, rồi tổng hợp kết quả. Với nhiều input series, chi phí có thể lớn hơn rất nhiều so với một instant rate. **Không mặc định chạy query này trên production**; mục tiêu là minh họa vì sao subquery resolution và khoảng thời gian ảnh hưởng trực tiếp tới sample budget.

### 5.4. Native histograms không có chi phí như float samples

Một native histogram sample có cấu trúc phức tạp hơn một float sample, có thể tiêu thụ nhiều bộ nhớ hơn tùy số bucket và cách lưu. Vì vậy:

- Không dùng phép nhân `N samples × 8 bytes` để dự báo RAM của engine.
- Không so một float counter sample và một native histogram sample như hai điểm có chi phí byte bằng nhau.
- Khi dùng feature query-cost, tài liệu mô tả sample accounting theo **engine sample units**, trong đó native histograms được quy đổi có trọng số theo kích thước bộ nhớ.

Những con số ước lượng trong bài đều là **mô hình học tập**, phải đối chiếu với stats/metrics của server thật.

### 5.5. Dấu hiệu lỗi vượt giới hạn

Một thông báo thường gặp ở API/Grafana:

```text
query processing would load too many samples into memory
```

hoặc thông báo tương tự tùy phiên bản. Khi gặp lỗi:

1. Xác nhận query thực tế được gửi đi, bao gồm selector đã nội suy từ Grafana.
2. Kiểm tra số series được match, cardinality theo `route/instance/pod`.
3. Giảm time range hoặc tăng `step` nếu mục tiêu là một biểu đồ lịch sử.
4. Kiểm tra range-vector windows/subqueries và phép join.
5. Chuyển biểu thức lặp lại thành recording rule khi phù hợp.
6. Chỉ tăng `query.max-samples` sau khi đo RAM/CPU và kiểm tra các rules phụ thuộc.

Đừng dùng HTTP API `limit=100` rồi kết luận query đã “chỉ dùng 100 samples”; giới hạn trả về **không hoạt động theo cách đó**.

## 6. Mức đồng thời: `--query.max-concurrency`

`--query.max-concurrency` là số **queries PromQL tối đa có thể được thực thi đồng thời**. Giá trị mặc định thường gặp là **20**. Đây là giới hạn admission toàn engine, không phải giới hạn “20 series cho mỗi query” hay “20 HTTP requests cho mỗi client”.

Ví dụ:

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --query.max-concurrency=10
```

**Không áp dụng flag mới vào instance đang chạy khi chưa đo và có kế hoạch rollout.** Cần bảo đảm các consumers như Grafana, rules và automation có thể đáp ứng khi số slot ít hơn.

### 6.1. Concurrency slots và hàng đợi

Giả sử server có `--query.max-concurrency=4`. Trong một giây, 10 người mở cùng dashboard:

```text
Queries đang chạy: Q1 Q2 Q3 Q4   (4 slots)
Queries chờ:        Q5 Q6 Q7 Q8 Q9 Q10
```

Các request mới có thể đợi slot được trả lại. Việc chờ không đồng nghĩa các queries đang tiêu tốn CPU ngay từ lúc nhận request, nhưng nó vẫn làm tăng **wall-clock latency** và có thể chạm deadline. Khi truy vấn trước quá chậm, những query nhẹ phía sau cũng có thể bị ảnh hưởng.

### 6.2. Mức đồng thời không phải thông lượng

**Concurrency** là số query cùng lúc ở trạng thái thực thi. **Throughput** là số query hoàn tất trên đơn vị thời gian. Một mô hình đơn giản trong hệ thống ổn định:

```text
Throughput ≈ concurrency / average service time
```

Ví dụ, nếu bốn slots luôn bận và mỗi query mất trung bình 2 giây để thực thi, thông lượng tối đa lý tưởng khoảng:

```text
4 / 2 = 2 queries/second
```

Đây là **ước lượng trực giác**, không phải SLO được Prometheus bảo đảm: query durations rất không đồng đều, thời gian chờ, cache, CPU, memory bandwidth và I/O tạo ra nhiều sai lệch.

### 6.3. Tăng max-concurrency có thể làm mọi query chậm hơn

Giả sử một máy có 4 vCPU, 8 GiB RAM mà mỗi query nặng có thể dùng rất nhiều RAM. Nếu tăng concurrency từ 20 lên 100:

- Nhiều queries tranh CPU và memory bandwidth.
- Peak memory có thể tăng mạnh khi intermediate vectors tồn tại đồng thời.
- Go GC có thể làm tăng CPU/latency.
- TSDB đọc nhiều blocks/chunks cùng lúc, tạo áp lực I/O/cache.
- Query timeout có thể tăng thay vì giảm.
- Rule evaluations và các dashboard quan trọng có thể bị ảnh hưởng.

**Không có công thức “max-concurrency = số cores × N” áp dụng cho mọi deployment.** Chọn dựa vào workload thật, kích thước queries, memory, SLO và mức sử dụng tài nguyên hiện có.

### 6.4. Max-concurrency khác số HTTP connections

Prometheus còn có cờ liên quan tới kết nối HTTP server như `--web.max-connections`. Giới hạn kết nối HTTP và giới hạn queries được engine thực thi là **hai cơ chế khác nhau**:

- Một browser có thể mở nhiều HTTP connections nhưng không đồng thời chạy PromQL trên tất cả.
- Một query evaluation có thể phục vụ một request nhưng phải đọc rất nhiều series.
- Các endpoints không chạy PromQL không nên bị coi là chiếm query execution slot theo cùng cách với `/query`.
- Remote read có giới hạn riêng về số calls concurrent và samples trên giao diện remote read.

Do đó số HTTP connections cao không tự chứng minh đã đầy `query.max-concurrency`; cần nhìn cả query log, engine metrics và trạng thái server.

### 6.5. Dashboard refresh và hiệu ứng dồn requests

Một dashboard có 25 panels, mỗi panel dùng 2 queries và refresh mỗi 10 giây có thể tạo:

```text
25 × 2 = 50 PromQL requests mỗi lần refresh
50 / 10 = trung bình 5 requests/second
```

Trên thực tế requests thường **đổ dồn gần nhau** vào đầu chu kỳ refresh, tạo burst cao hơn giá trị trung bình. Nếu nhiều người cùng xem hoặc repeat panels theo instance, số request có thể nhân lên. Đừng chỉ nhìn QPS trung bình rồi khẳng định concurrency không thể bị chạm.

## 7. Ước lượng số điểm của `query_range`

Với khoảng truy vấn từ `start` tới `end`, step cố định dương và không có khoảng thời gian lạ, số thời điểm đánh giá lý tưởng:

```text
K = floor((end - start) / step) + 1
```

Nếu expression trả **S series tại mọi bước**, số điểm trả về xấp xỉ:

```text
Returned points ≈ S × K
```

Đây là **ước lượng output matrix**, không phải số mẫu mà engine đã đọc/giữ trong bộ nhớ. Nó giả định mọi series có dữ liệu ở mỗi bước; thực tế staleness, NaN, sparse series và điều kiện lọc có thể làm số điểm ít hơn.

### 7.1. Ví dụ: 2.000 series trong 6 giờ

Cho:

```text
S = 2.000 series
Window = 6 giờ = 21.600 giây
Step = 15 giây
```

Tính:

```text
K = floor(21.600 / 15) + 1
  = 1.441 thời điểm đánh giá

Returned points ≈ 2.000 × 1.441
                = 2.882.000 điểm
```

Nếu người xem đổi step từ 15 giây lên 60 giây:

```text
K = floor(21.600 / 60) + 1 = 361
Returned points ≈ 2.000 × 361 = 722.000
```

Số **điểm kết quả** giảm từ 2,882 triệu xuống 722 nghìn, xấp xỉ **4 lần**. Nhưng số series trong TSDB vẫn là 2.000; việc giảm output không bảo đảm giảm chính xác 4 lần I/O, RAM hoặc thời gian.

### 7.2. Tại sao range-vector function đọc nhiều hơn K điểm?

Xét:

```promql
sum by (service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Nếu scrape interval = 15 giây thì một cửa sổ 5 phút có khoảng 20–21 samples per series. Mỗi lần engine đánh giá biểu thức tại mốc `tk`, nó cần nhìn **dữ liệu trong cửa sổ trước `tk`**, không chỉ sample đúng `tk`.

Nếu có 2.000 series, 1.441 bước, phép nhân **số sample-window uses** lý thuyết khoảng:

```text
2.000 series × 1.441 steps × 21 samples/window
≈ 60.522.000 sample-window uses
```

**Không đọc con số 60,5 triệu là lượng mẫu riêng biệt bắt buộc được nạp đồng thời**. Nhiều cửa sổ liền kề chồng lặp, engine có thể tái sử dụng iterators/dữ liệu và giải phóng intermediate values, còn metric nội bộ tính peak samples theo cách riêng. Cách đếm này chỉ giúp thấy **độ sâu của công việc**, không dùng nó để dự báo query chắc chắn vượt `--query.max-samples=50000000`.

### 7.3. Bước nhỏ chưa chắc mang thông tin mới

Nếu scrape mỗi 60 giây nhưng dashboard range-query step=1 giây, Prometheus vẫn thực thi biểu thức tại nhiều mốc đánh giá. Những bước sát nhau có thể nhìn **cùng một sample gần nhất** do lookback hoặc các range-vector windows gần như giống nhau.

Thay vì cho hàng triệu điểm mà không có thêm thông tin vận hành, chọn step phù hợp với:

- Scrape interval và loại metric.
- Time range đang xem.
- Số pixels/Max data points của panel.
- SLO cần phát hiện biến động nhanh tới mức nào.
- Khả năng xử lý và tỷ lệ samples rỗng/thiếu.

Không tăng step tới nhiều giờ khi người dùng đang điều tra outage kéo dài vài phút, vì như vậy có thể **bỏ qua tín hiệu**.

### 7.4. Bảng so sánh ảnh hưởng của step

| Range | Step | Số mốc đánh giá K | Điểm với S=2.000 | Nhận xét |
| --- | --- | ---: | ---: | --- |
| 1 giờ | 15s | 241 | 482.000 | Phù hợp điều tra ngắn nếu scrape đủ dày |
| 6 giờ | 15s | 1.441 | 2.882.000 | Output lớn |
| 6 giờ | 1m | 361 | 722.000 | Giảm output đáng kể |
| 24 giờ | 1m | 1.441 | 2.882.000 | Có thể vừa đủ cho biểu đồ ngày |
| 7 ngày | 5m | 2.017 | 4.034.000 | Vẫn lớn nếu giữ 2.000 series |
| 7 ngày | 1h | 169 | 338.000 | Nhẹ hơn nhưng có thể che spike ngắn |

Các con số giả định start/end khớp bội số step; dữ liệu thật có thể sparse và query có thể không trả đủ S series tại mọi mốc.

### 7.5. Return limit không thay thế step

Nếu `/api/v1/query_range` có `limit=10`, Prometheus giới hạn tối đa **10 series trong response**, **không phải 10 points**, và không áp dụng như phép chọn 10 series trước khi thực thi. Nếu mỗi series có 1.441 điểm, body vẫn có thể có tới khoảng 14.410 điểm. Engine có thể phải tính ra nhiều series trước khi giới hạn response.

Để giảm tài nguyên của query, phải thu hẹp selector, time range, step, range windows hoặc tối ưu biểu thức. Dùng `limit` chỉ giúp kiểm soát một phần kích thước output/API consumer; nó không phải giới hạn an toàn cho engine.

## 8. Điều khiển timeout và kết quả qua HTTP API


Prometheus hỗ trợ hai endpoint thực thi PromQL. Một số tham số điều khiển phạm vi và deadline ở tầng **request**, nhưng không thay đổi trần bảo vệ do server đặt.

```http
GET  /api/v1/query
POST /api/v1/query

GET  /api/v1/query_range
POST /api/v1/query_range
```

### 8.1. Instant query với timeout ngắn

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'timeout=10s'
```

Ý nghĩa: query được đánh giá tại một thời điểm, với deadline được yêu cầu 10 giây, miễn là không vượt trần server. `timeout=10s` không bắt query phải chạy đủ 10 giây.

### 8.2. Range query với step, timeout và limit

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'timeout=15s' \
  --data-urlencode 'limit=20'
```

Các mốc UTC trên chỉ là ví dụ; dữ liệu lab có thể không tồn tại vào ngày này. Trường hợp có series liên tục:

- `start/end`: khoảng một giờ.
- `step=60s`: 61 mốc đánh giá lý thuyết.
- `timeout=15s`: deadline tối đa 15 giây, không vượt trần server.
- `limit=20`: trả tối đa 20 **series**, không phải 20 samples và cũng không phải 20 series được “lọc trước khi tính”.

Không dùng `limit=20` để lấy “20 series tải cao nhất”. Nếu cần lựa chọn có ý nghĩa, dùng PromQL như `topk(20, ...)` với thước đo và labels phù hợp.

### 8.3. Query dài: POST form-urlencoded

Khi expression hoặc label selectors dài, URL có thể vượt giới hạn reverse proxy. API chấp nhận POST với form:

```bash
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/query_range' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (service) (rate(http_requests_total{job="checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'timeout=20s'
```

POST **không làm expression tiêu thụ ít CPU hơn**. Nó chỉ thay đổi cách đưa tham số vào HTTP request và có thể tránh giới hạn chiều dài URL. Không gửi body JSON tùy ý nếu endpoint mong chờ form-urlencoded.

### 8.4. Đọc lỗi HTTP và JSON

Một phản hồi lỗi dạng **minh họa**:

```json
{
  "status": "error",
  "errorType": "timeout",
  "error": "query timed out in expression evaluation",
  "data": null
}
```

Không yêu cầu thông báo lỗi của mọi phiên bản trùng nguyên văn. Theo hợp đồng HTTP API:

| HTTP status | Ý nghĩa thường gặp | Cách kiểm tra |
| --- | --- | --- |
| `400 Bad Request` | Tham số API không hợp lệ/thiếu | Kiểm tra query/start/end/step/duration |
| `422 Unprocessable Entity` | Expression không thể thực thi; một số cost limits | Xem `errorType` và message |
| `503 Service Unavailable` | Query timeout hoặc bị hủy | Phân biệt server deadline với mạng/gateway |
| `502/504` ở proxy | Upstream lỗi/quá hạn ở proxy | Kiểm tra logs proxy và backend, không chỉ query flags |

Luôn xem **HTTP code và `status/errorType/error`**. Nếu client timeout ở tầng Grafana hoặc proxy, Prometheus có thể không trả JSON lỗi cho client, hoặc request có thể bị hủy trước khi query kết thúc.

### 8.5. Sử dụng stats=all

HTTP API hỗ trợ thống kê trong response:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'stats=all' \
  | jq '.data.stats'
```

Trong tài liệu hiện hành, `stats=true` trả thống kê cơ bản và `stats=all` có thể bổ sung các statistics theo từng bước; các trường sẵn có tùy phiên bản, chế độ và tính năng. Các timings có thể bao gồm `evalTotalTime`, `execQueueTime`, `execTotalTime`; sample statistics giúp phân tích tổng số samples được đọc/giữ theo cơ chế engine.

**Không xem số samples trong query statistics là số phần tử response JSON.** Các số liệu đo những khái niệm khác nhau. Không hard-code một schema bất biến cho tất cả phiên bản Prometheus.

### 8.6. Giới hạn ở response không làm query “an toàn”

Ví dụ một query rất tốn tài nguyên với `limit=1` vẫn có thể phải đọc hàng triệu series và samples trước khi trả kết quả. Cần tối ưu **selector, time range, step, range windows, subqueries** hoặc biểu thức chứ không dựa vào `limit` để bảo vệ engine.

## 9. Kiểm tra giới hạn đang áp dụng trên server

Không nên suy flags từ Dockerfile/Helm chart cũ. Một hệ thống có thể chạy nhiều replicas với args khác nhau. API đọc trạng thái cho phép xem server **đang trả lời request**.

### 9.1. Status flags API

```http
GET /api/v1/status/flags
```

Ví dụ:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags' \
  | jq '.data | {
      timeout: ."query.timeout",
      maxSamples: ."query.max-samples",
      maxConcurrency: ."query.max-concurrency"
    }'
```

Các giá trị phụ thuộc cách server đang chạy. Nếu đi qua load balancer, request có thể trả kết quả của **một trong nhiều Prometheus replicas**; kiểm tra từng instance trong quá trình đối soát HA.

### 9.2. Cập nhật command-line flags

Ba flags truyền thống là **tham số chạy process**, thông thường cần sửa deployment/service args và rolling restart theo quy trình. Không giả định thêm dòng `query.max-concurrency: 20` tùy ý vào `prometheus.yml` sẽ có hiệu lực.

Trước thay đổi:

1. Đọc version, flags hiện hành và metric baseline.
2. Đánh giá RAM, CPU quota, memory limits, query duration và số request đồng thời.
3. Thử giá trị mới trên staging/replica được phép.
4. Xác minh recording/alerting rules không bị lỗi mới.
5. Rollout và xác minh `/api/v1/status/flags` sau thay đổi.
6. Có phương án rollback nếu query latency hoặc process memory trở nên xấu hơn.

Không chạy hai Prometheus processes cùng trỏ vào một TSDB local path.

### 9.3. Những cấu hình gần tên nhưng khác giai đoạn

| Cấu hình | Tầng áp dụng | Không nên nhầm với |
| --- | --- | --- |
| `--query.timeout` | Deadline query engine | Grafana/proxy/client timeout |
| `--query.max-samples` | Samples query nạp vào bộ nhớ | `scrape_configs[].sample_limit` |
| `--query.max-concurrency` | Queries thực thi đồng thời | `--web.max-connections` |
| `--query.lookback-delta` | Khoảng nhìn lại cho instant selector | Range query step |
| `--storage.remote.read-concurrent-limit` | Số calls remote-read đồng thời | Global PromQL concurrency |
| `--storage.remote.read-sample-limit` | Mẫu giao diện remote read | Query max-samples |
| `--rules.max-concurrent-evals` | Giới hạn đánh giá đồng thời của independent rules khi chế độ hỗ trợ | Slots cho HTTP query |
| `global.evaluation_interval` | Lịch chạy rule groups | Thời gian tối đa query được phép chạy |

Ghi **tên cờ đầy đủ, phiên bản và phạm vi**, không ghi mơ hồ “max=20” trong ticket vận hành.


## 10. Tối ưu PromQL trước khi tăng giới hạn

Khi query chậm, giảm lượng dữ liệu phải đọc thường tốt hơn tăng timeout hoặc RAM. Tuy nhiên mọi thay đổi phải giữ **đúng ý nghĩa của số liệu**, nhất là với counters, histograms và các nhãn định danh.

### 10.1. Chọn chính xác metric và nhãn

**Quá rộng:**

```promql
sum(rate(http_requests_total{job=~".*"}[1h]))
```

**Phù hợp hơn cho QPS checkout production:**

```promql
sum(
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
```

Selector hẹp có thể giảm số series input đáng kể **khi các labels thật sự có trên metric**. Nếu dữ liệu không có nhãn `environment`, query mới có thể rỗng; cần kiểm tra label coverage trước khi tối ưu.

### 10.2. Rate trước khi sum

```promql
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment="production"
  }[5m])
)
```

Hàm `rate()` phải chạy trên từng counter series trước khi aggregation, để xử lý reset ở từng instance. Tổng hợp counters trước rồi mới tính rate có thể che reset và làm sai số liệu.

**Nhưng lưu ý:** `sum by(service)` có thể giảm số series **đầu ra** mà engine vẫn phải đọc mọi series **đầu vào** được chọn. Để tránh tính lặp lại cho nhiều dashboards, có thể dùng recording rules.

### 10.3. Recording rules khi nhiều người xem cùng một thống kê

Ví dụ:

```yaml
groups:
  - name: service-query-performance
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (environment, service) (
            rate(http_requests_total{job="app"}[5m])
          )
```

Dashboard sau đó query:

```promql
service:http_requests:rate5m{
  environment="production",
  service="checkout"
}
```

Ưu điểm: dashboard không cần đọc/tính lại mọi raw HTTP series mỗi lần refresh. Đánh đổi:

- Rule engine vẫn phải tính biểu thức gốc theo lịch và chịu giới hạn tài nguyên tương ứng.
- Kết quả được ingest thành một tập series mới, tốn TSDB storage.
- Độ phân giải recording rule chịu `interval` của group; zoom xuống nhỏ hơn interval không tạo ra dữ liệu gốc đã bị tổng hợp.
- Nếu rule group chạy lâu hơn chu kỳ, lượt đánh giá tiếp theo có thể bị **bỏ lỡ**.
- Cần giữ nhãn `cluster/environment/service` đủ để không cộng lẫn nguồn dữ liệu.

Chỉ tạo recording rules cho những biểu thức được sử dụng nhiều và có định nghĩa ổn định.

### 10.4. Cẩn trọng với subqueries

```promql
max_over_time(
  rate(http_requests_total{job="app"}[5m])[7d:15s]
)
```

Nó có thể phải đánh giá rất nhiều bước trong subquery 7 ngày, rồi xử lý range vector kết quả. Trước khi chạy trên dữ liệu cardinality cao:

1. Query có cần 7 ngày với resolution 15 giây không?
2. Có thể thu hẹp `job/environment/service`?
3. Có thể dùng recording rule đã tổng hợp?
4. Có thể tăng resolution mà vẫn thấy các sự kiện cần điều tra?
5. Có joins với nhãn không duy nhất làm bùng intermediate vectors không?

Không “sửa” join many-to-many bằng cách drop nhãn phân biệt series tùy tiện. Phải xác định matching key đúng và giữ ý nghĩa nghiệp vụ.

### 10.5. Kiểm kê cardinality trong phạm vi nhỏ

```promql
count(http_requests_total{job="app"})
```

```promql
count by (service) (
  http_requests_total{job="app"}
)
```

Để xem số route values trong một metric có nhãn `route`:

```promql
count(
  count by (route) (
    http_requests_total{job="app",route!=""}
  )
)
```

Những queries này cũng có chi phí khi metric chứa quá nhiều series. Chạy có scope, không refresh liên tục trên toàn TSDB.

Một nguyên nhân thường gặp của cardinality quá cao là nhãn `route="/orders/12345"` thay vì route template `route="/orders/{id}"`, hoặc `user_id/request_id` trong labels. Giảm cardinality ở instrumentation làm giảm cả chi phí ingest, Head/WAL và query. Việc tăng `--query.max-samples` không giải quyết nguồn sinh series động.

### 10.6. Đổi time range/step theo SLO

Nếu panel chỉ cần theo dõi 5xx trong 6 giờ, tránh request 30 ngày với step 15 giây. Nhưng nếu điều tra outage dài 45 giây, step 30 phút có thể bỏ qua tín hiệu. Chọn range và step theo yêu cầu phân tích, scrape interval và độ rộng thực của panel.

## 11. Grafana: một dashboard có thể nhân rất nhiều queries

Mỗi panel, variable Query, row lặp và auto-refresh đều có thể gửi requests tới Prometheus.

### 11.1. Ví dụ bursts khi nhiều người mở dashboard

Giả sử:

```text
24 panels / dashboard
2 PromQL expressions / panel
Refresh interval = 15s
8 người đang xem
```

Số requests tiềm năng trong một lượt refresh:

```text
24 × 2 × 8 = 384 requests
384 / 15 = trung bình 25,6 requests/second
```

Trong thực tế các requests thường **đổ dồn gần một mốc refresh**, vì vậy peak concurrency có thể cao hơn QPS trung bình. Cache, browser tab ngủ và cách Grafana tổ chức requests có thể thay đổi con số thực. Đây là **kịch bản ước lượng**, không phải quan sát production.

### 11.2. Min step, Max data points và query type

Theo tài liệu Grafana Prometheus query editor:

- **Max data points** góp phần xác định resolution/step cần thiết cho panel.
- **Min step** đặt sàn cho khoảng cách giữa các data points.
- **Time range** càng dài khi giữ step nhỏ, càng nhiều evaluations.
- **Query type Range/Instant/Both** ảnh hưởng số và kiểu requests; Both có thể gửi cả instant và range.
- **Repeated panels** nhân workload theo số giá trị variable được chọn.

Một panel rộng 500 pixels không cần tự động 100.000 data points chỉ để hiển thị đường xu hướng. Tuy nhiên đừng đặt step quá lớn để che một sự cố ngắn.

### 11.3. Dùng `$__rate_interval` đúng chỗ

Một panel counter:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

Grafana tính `$__rate_interval` theo interval và scrape interval với mô hình thông dụng:

```text
max($__interval + scrape_interval, 4 × scrape_interval)
```

Nó giúp tránh range quá ngắn khi tính `rate()`, **không phải công cụ miễn phí để giảm mọi query cost**. Data source phải khai báo scrape interval phù hợp với thực tế. Không chép `$__rate_interval` vào Prometheus recording/alerting rules vì rule engine không có biến Grafana; dùng duration cố định phù hợp.

### 11.4. Grafana timeout khác Prometheus timeout

Ví dụ:

```text
Grafana data source timeout: 60s
Proxy timeout:               45s
Prometheus query timeout:   120s
```

Panel có thể thất bại ở khoảng 45 giây do proxy dù server cho phép 120 giây. Cần kiểm tra:

1. Timeout được Grafana data source cấu hình.
2. Deadline/gateway status của reverse proxy.
3. Tham số HTTP `timeout`.
4. Cờ server `--query.timeout` hoặc `query_max_duration` nếu feature tương ứng bật.
5. Thời gian chờ query slots và thời gian thực thi thực tế.

Không tăng tất cả timeout cùng lúc trước khi xác định tầng hết hạn.

### 11.5. Query inspector nhìn được query thật

Trong Grafana panel, dùng **Query inspector** để xem:

- Expression sau nội suy `${service:regex}` và `$__rate_interval`.
- Start/end/step và loại request (instant/range).
- HTTP status, thời gian phản hồi và response size.
- Data source UID, số series và trường hợp no-data.
- Mức độ All/regex khiến query bị mở rộng.

Nếu variable All mở toàn bộ services trong 30 ngày hoặc panel bỏ lọc `environment`, sửa selector và UI trước khi thay đổi query quotas.

### 11.6. Giới hạn refresh và repeat theo mục tiêu

Một dashboard tốt thường có **tổng quan per-service**, với drill-down per-instance chỉ khi cần. Tránh tự động tạo hàng trăm repeated panels và refresh mỗi giây. Dùng variable cha–con để chọn environment → service → instance, và đặt refresh tương xứng với scrape interval, SLO và số người dùng.

Grafana variables **không phải cơ chế phân quyền**: một người có quyền query data source có thể tự tạo expression rộng hơn, nên cần phân quyền tại backend/data source nếu có yêu cầu.


## 12. Quan sát query engine bằng metrics, statistics và query log

Muốn quyết định thay đổi giới hạn nào, trước hết phải biết query **đợi bao lâu, chạy bao lâu, đọc bao nhiêu dữ liệu và ai tạo workload**.

### 12.1. Query statistics không phải số điểm kết quả

Với `stats=all` trong HTTP API, một response có thể có những thông tin như:

```text
timings:
  evalTotalTime          thời gian engine evaluation
  execQueueTime          thời gian chờ admission slot
  execTotalTime          tổng phần thời gian execution
  queryPreparationTime   chuẩn bị query

samples:
  peakSamples            đỉnh số mẫu được engine hạch toán
  totalQueryableSamples  số mẫu được tính trong các range windows
  samplesRead            số mẫu đọc theo cách thống kê của engine
```

Danh sách trên là **diễn giải khái niệm**, không bảo đảm mọi trường có trên mọi phiên bản. Dữ liệu thống kê samples, native histograms và subqueries có thể được hạch toán khác nhau tùy release. Không coi `samplesRead` là số byte đọc, hay `peakSamples` là số series trả cho Grafana.

### 12.2. Các metric nội bộ thường hữu ích

Nếu Prometheus tự scrape endpoint `/metrics` của mình, có thể kiểm tra:

```promql
prometheus_engine_query_duration_seconds
```

Metric query duration thường có nhãn `slice` phân biệt giai đoạn; kiểm tra label values thực tế trước khi viết alert/graph về time queue hoặc execution.

```promql
prometheus_engine_queries
```

Trong các phiên bản có metric này, nó phản ánh số queries đang hoạt động theo cách hạch toán của engine. Xem đồng thời thông tin giới hạn concurrency và query log, không suy từ một snapshot metric rằng người dùng nào tạo mọi truy vấn.

Để xem sức khỏe process:

```promql
process_resident_memory_bytes{job="prometheus"}
```

```promql
rate(process_cpu_seconds_total{job="prometheus"}[5m])
```

Để quan sát cardinality của Head:

```promql
prometheus_tsdb_head_series
```

Các metrics process/TSDB này giúp nhìn xu hướng tài nguyên nhưng **không chỉ ra chính xác query nào** gây peak. Tùy version còn có những metrics cho query concurrency, timeout, rejections, GC và HTTP handlers. Hãy xác minh tên/labels qua `/metrics` của instance thật.

### 12.3. Query log và thời gian chờ slot

Prometheus có **query log**, có thể cấu hình trong `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  query_log_file: /prometheus/query.log
```

Đường dẫn trên chỉ là ví dụ; Prometheus cần quyền ghi đúng và cơ chế reload config. Query log có thể tạo I/O, chiếm disk và chứa các expressions có nhãn nhạy cảm. Phải có log rotation, quyền truy cập, retention và kế hoạch tắt sau khi điều tra.

Ví dụ một **bản ghi rút gọn** để minh họa cấu trúc:

```json
{
  "params": {
    "query": "sum by (job) (up)",
    "start": "2026-12-06T00:00:00Z",
    "end": "2026-12-06T01:00:00Z",
    "step": 60
  },
  "stats": {
    "timings": {
      "execQueueTime": 0.020,
      "evalTotalTime": 0.150
    }
  },
  "ts": "2026-12-06T01:00:01Z"
}
```

Đây là dữ liệu **mô phỏng**, không phải output của một server đã được đo. Query log có thể ghi thông tin HTTP client, phương thức, đường dẫn và với rules có thông tin `ruleGroup`. So:

- **`execQueueTime` cao:** query đợi admission slots nhiều, có thể do concurrency saturation.
- **Execution/evaluation cao:** query thực thi/đọc TSDB chậm; xem selector, subquery, storage, CPU/RAM.
- **Response chậm nhưng engine timings thấp:** có thể do network/proxy/serialization/client, không phải mọi latency nằm trong engine.

### 12.4. Nhận biết lỗi vượt sample budget

Thông báo dạng:

```text
query processing would load too many samples into memory
```

cho biết query chạm giới hạn memory-samples của engine hoặc điều kiện tương ứng tùy phiên bản. Kiểm tra cờ `query.max-samples` hiện hành, cardinality, window và nội dung query. Tăng max-samples chỉ sau khi kiểm chứng process RAM headroom và concurrency.

**Một query được phép nạp 50 triệu samples không có nghĩa 20 queries đồng thời chỉ dùng tổng 50 triệu samples.** Một giới hạn *per query* không phải một ngân sách RAM toàn process.

### 12.5. Sampling và tra cứu histogram

Một native histogram có chi phí bộ nhớ khác float sample. Khi đo query workload, phải biết các kiểu sample thật trong TSDB. Không dự báo RAM theo `number_of_samples × 8 bytes` cho mọi metric; memory thực tế gồm cấu trúc nhãn, vectors, iterators, histogram buckets, Go overhead và caching.

## 13. Tác động tới recording/alerting rules

Prometheus không chỉ phục vụ truy vấn từ HTTP clients. Recording và alerting rules cũng đánh giá PromQL định kỳ; một query nặng trong rule group có thể ảnh hưởng trực tiếp tới dữ liệu recording rules và cảnh báo.

### 13.1. Rule group chạy theo interval

Ví dụ:

```yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: checkout:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout"}[5m])
          )

      - alert: CheckoutRequestRateHigh
        expr: checkout:http_requests:rate5m > 1000
        for: 5m
        labels:
          severity: warning
```

Rule group có chu kỳ 30 giây; các rules trong group được đánh giá theo thứ tự quy định. Ngưỡng 1000 requests/s chỉ là số giả định, cần hiệu chỉnh theo SLO thực tế.

### 13.2. Khi rule group chạy lâu hơn chu kỳ

Nếu một rule group có interval 30 giây nhưng một lần đánh giá kéo dài 55 giây, các lần đến hạn trong lúc group chưa hoàn tất có thể bị **bỏ qua**. Prometheus docs mô tả metric:

```promql
rule_group_iterations_missed_total
```

Với những bản hỗ trợ và metrics đang được scrape, nó giúp nhận biết group lỡ nhịp. Kết quả có thể là:

- Recording rules tạo **khoảng trống dữ liệu** tại các chu kỳ bị bỏ qua.
- Alerts được kiểm tra trễ hơn dự kiến; `for`, tốc độ phát hiện và notification time có thể bị ảnh hưởng.
- Dashboard dùng recording rules có thể thấy series stale hoặc dữ liệu cập nhật chậm.
- Một thay đổi query timeout quá thấp có thể làm rules bắt đầu lỗi dù HTTP dashboards ít bị ảnh hưởng.

Không mặc định tăng evaluation interval để che query quá nặng, vì điều đó có thể làm chậm detection của alerts.

### 13.3. Concurrency của rules không hoàn toàn độc lập

Tùy phiên bản và feature flags, Prometheus có thể hỗ trợ đánh giá đồng thời các independent rules, với cờ liên quan `--rules.max-concurrent-evals`. Khi bật chế độ phù hợp, cần xem xét tương tác với `--query.max-concurrency` và memory budget tổng.

Dù không bật concurrent rule evaluation, các HTTP queries và rules có thể cùng cạnh tranh CPU, RAM và TSDB I/O. Trong một hệ thống quá tải, tăng query.max-concurrency cho Grafana có thể làm scheduling của rules khó ổn định hơn nếu máy không đủ tài nguyên.

### 13.4. Rule group limit khác max-samples

Một rule group có thể khai báo:

```yaml
groups:
  - name: limited-rule-output
    limit: 1000
    rules:
      - record: checkout:up:by_instance
        expr: up{job="checkout"}
```

Trong các bản hỗ trợ, `limit` ở rule group giới hạn **số output series của recording rules hoặc số alerts của alerting rules**. Nó **không đồng nghĩa** số input samples đọc từ TSDB bị giới hạn ở 1000. Vượt limit có thể làm evaluation thất bại và kết quả của rule không được ghi; cần đọc tài liệu phiên bản đang chạy.

Điều này khác hoàn toàn với `limit` ở HTTP API query và `--query.max-samples` của engine.

### 13.5. Cách bảo vệ alerting SLO

- Ưu tiên alert expressions gắn với **SLO/business impact** và có scope hẹp.
- Dùng recording rules được quản lý cẩn thận cho các phép tính dùng lại, không tạo thêm một tầng query cực nặng.
- Đo evaluation duration, missed iterations và failures.
- Giữ thời gian của evaluation đủ ngắn so với chu kỳ và yêu cầu phát hiện.
- Không tăng concurrency hoặc max-samples trước khi kiểm tra RAM/headroom và ảnh hưởng tới các query consumers khác.
- Đặt yêu cầu điều tra chậm/tốn dữ liệu lên nguồn hoặc cụm được chỉ định riêng nếu kiến trúc cho phép.

## 14. Nâng cao có điều kiện: tính năng `query-cost`

Các phiên bản Prometheus mới có thể hỗ trợ feature flag:

```text
--enable-feature=query-cost
```

**Tính năng này không phải mặc định có hoặc được bật trên mọi Prometheus.** Phải xác minh version, feature flags và API thực tế trước khi dùng. Nó bổ sung cơ chế **ước lượng chi phí query** và giới hạn theo số series/samples thực đọc, khác với sample-memory limit truyền thống.

### 14.1. So sánh mô hình truyền thống và query-cost

| Cơ chế | Tính/giới hạn gì? | Ý nghĩa |
| --- | --- | --- |
| `--query.max-samples` | Số samples một query có thể nạp vào bộ nhớ theo engine | Bảo vệ peak/intermediate memory |
| `query_max_series` | Số series được query nạp/đọc theo accounting của feature | Bảo vệ khỏi query quét quá nhiều series |
| `query_max_samples_read` | Số sample units thực đọc bởi query | Bảo vệ khỏi đọc quá nhiều samples qua các bước/cửa sổ |
| `query_max_duration` | Thời gian query tối đa nếu feature bật và cấu hình khác 0 | Có thể thay thế trần `--query.timeout` |
| `/api/v1/query_cost` | Ước lượng series/samples **không thực thi query result** | Giúp phân tích phạm vi trước khi chạy nhưng không phải bảo đảm |

**Không đồng nhất `query_max_samples_read` với `--query.max-samples`.** Một giới hạn đo lượng input được đọc; giới hạn kia áp dụng theo accounting mẫu trong bộ nhớ.

### 14.2. Cấu hình giới hạn có điều kiện

Trong các bản hỗ trợ và đã bật `query-cost`, cấu hình có thể đặt ở `global`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  query_max_series: 200000
  query_max_samples_read: 5000000
  query_max_duration: 45s
```

Đây là **ví dụ về các key và giá trị**, không phải khuyến nghị áp dụng vào production. Khi feature flag không bật, những giới hạn cost-specific này không được thực thi; phải kiểm tra config và behavior đúng phiên bản. Theo tài liệu, giá trị mặc định 0 cho series/samples-read nghĩa là không đặt trần mới; duration 0s dùng trần từ `--query.timeout`.

Tùy version, các giá trị trong `global` được reload khi cấu hình Prometheus được cập nhật hợp lệ, khác các command-line flags cần rollout process. Không viết code production dựa vào feature trước khi xác nhận server thực hỗ trợ.

### 14.3. Ước lượng chi phí trước khi thực thi

Với feature bật, có thể gọi:

```http
GET /api/v1/query_cost
GET /api/v1/query_range_cost
```

Ví dụ dành cho lab:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_cost' \
  --data-urlencode 'query=up{job="node"}' \
  | jq '.data.estimate'
```

Response mô phỏng:

```json
{
  "seriesTouched": 42,
  "samplesRead": 42
}
```

Đây là **ước lượng**, có thể cao hoặc thấp hơn thực tế vì dùng index enumeration và sampling dữ liệu chunk, đặc biệt với series thưa, native histograms hoặc remote read. Việc ước lượng **cũng tốn tài nguyên và chiếm query concurrency slot**, không miễn phí. **Ước lượng không tự quyết định query bị từ chối**; các giới hạn được kiểm tra dựa trên chi phí thực thi.

### 14.4. Client chỉ có thể siết chặt giới hạn

Khi `query-cost` bật, HTTP API có thể nhận các tham số:

```text
max_series
max_samples_read
max_query_duration
```

Chúng cho phép client **đặt trần thấp hơn** policy của operator cho request; không có quyền nâng vượt policy. Yêu cầu nâng cao hơn giới hạn có thể bị trả HTTP 400 theo quy tắc của API. Tham số `timeout` truyền thống vẫn có cách xử lý riêng: giá trị lớn hơn trần hiệu lực được **cap** về trần, không phải mặc định được nới.

Ví dụ lab chỉ để yêu cầu **hạn mức thấp hơn**:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'max_samples_read=10000' \
  --data-urlencode 'max_query_duration=10s'
```

Nếu feature không bật, những tham số cost-specific có thể bị bỏ qua theo hợp đồng; không suy rằng client đã được bảo vệ mà chưa kiểm tra feature status.

### 14.5. Lỗi query-cost

Khi một query thực thi vượt trần series hoặc samples-read, tài liệu phiên bản hỗ trợ mô tả phản hồi dạng **HTTP 422**, `errorType="cost_limit"`. Vượt thời gian thường là timeout, có thể HTTP 503; nếu deadline xảy ra khi nạp series từ storage, trường hợp lỗi thực thi có thể khác.

Các metrics feature như:

```promql
prometheus_engine_query_rejected_total
```

có thể giúp theo dõi lý do từ chối với nhãn `reason` như `max_series`, `max_samples_read` hoặc `max_duration`. Không áp đặt tên metrics mới cho server chưa bật query-cost; kiểm tra thật qua `/metrics` và `/api/v1/features` nếu được hỗ trợ.

**Tính năng nâng cao không thay thế nguyên tắc nền tảng:** chọn đúng selector, time range, step và cardinality trước khi mở rộng giới hạn.


## 15. Runbook: query timeout, vượt samples hoặc chờ quá lâu

Khi một panel hoặc API client lỗi, **đừng vội tăng cả ba cờ**. Hãy điều tra theo tuyến: **client → HTTP API → concurrency admission → PromQL execution → TSDB/remote read → response**.

```mermaid
flowchart TD
    A["Truy vấn chậm/lỗi"] --> B{"HTTP status và errorType?"}
    B -->|400| C["Kiểm tra PromQL/param time/step/limit"]
    B -->|422| D["Kiểm tra execution/cost/sample errors"]
    B -->|503, timeout| E["Đối chiếu deadline client/proxy/server"]
    B -->|200 nhưng chậm| F["Đọc stats và Query inspector"]
    D --> G{"Vượt sample/cost limit?"}
    G -->|Có| H["Giảm input series, window, subquery<br/>hoặc dùng recording rule"]
    G -->|Không| I["Kiểm tra vector matching, TSDB và logs"]
    E --> J{"execQueueTime cao?"}
    J -->|Có| K["Giảm burst, refresh, repeat panels;<br/>đánh giá concurrency slots"]
    J -->|Không| L["Kiểm tra eval time, storage I/O,<br/>CPU, RAM và query shape"]
    F --> M["So input vs output, step,<br/>cardinality, Query stats"]
```

### 15.1. Bước 1 — Xác định query thực tế

Trong Grafana Query inspector, ghi:

```text
Data source / Prometheus replica
PromQL sau nội suy variables
Request path: query hay query_range
start, end, step
timeout, limit, stats
HTTP status / JSON errorType
Response time, response size
Time range và refresh interval
```

Với API clients, log những tham số cần debug nhưng **không ghi token, credentials hay nhãn dữ liệu nhạy cảm**. Nếu query dùng recording rule, ghi cả rule name và data source.

### 15.2. Bước 2 — Tách lỗi API khỏi dữ liệu rỗng

- **HTTP 200 và `result=[]`**: query thành công nhưng không có series phù hợp tại thời điểm/range; kiểm tra selectors, staleness, target scrape. Không gọi đó là timeout.
- **HTTP 400**: tham số/syntax thường sai; tăng sample budget không sửa được.
- **HTTP 422**: xem `errorType` và message; có thể lỗi thực thi PromQL, sample budget hoặc cost limit.
- **HTTP 503**: có thể query timeout/abort; cần xác định deadline đã hết ở đâu.
- **HTTP 502/504 của proxy**: proxy/gateway có thể hủy trước khi Prometheus kịp trả response.
- **Client tự hủy**: người dùng đổi tab, Grafana đóng request hoặc client deadline hết; không kết luận server engine lỗi nếu chưa có logs/stats.

### 15.3. Bước 3 — So quyền hạn thời gian

Ghi rõ:

| Lớp | Ví dụ thời hạn | Câu hỏi |
| --- | --- | --- |
| Browser/client | 30s | Người dùng/app có tự hủy không? |
| Grafana data source | 60s | Client backend có giới hạn riêng không? |
| Reverse proxy | 45s | Có 504/499/cancelled trong proxy logs không? |
| HTTP API `timeout` | 20s | Request yêu cầu thời gian thấp hơn không? |
| `--query.timeout` | 120s | Server query timeout hiện hành là bao nhiêu? |
| `global.query_max_duration` | Tùy feature | Có `query-cost` bật và limit override không? |

Bảng chỉ là ví dụ. **Không cộng** các thời hạn này thành tổng thời gian được phép chạy. Trong phần lớn trường hợp, hạn sớm nhất chạm sẽ ngắt luồng.

### 15.4. Bước 4 — Phân biệt chờ slots và chạy query chậm

Khi query log/stats có:

```text
execQueueTime = 18s
evalTotalTime = 0.3s
```

thì query thực thi logic có thể khá nhanh nhưng mất nhiều thời gian **chờ đến lượt**. Kiểm tra số dashboard refresh, repeated panels, query-concurrency settings và các queries nặng chiếm slots.

Nếu:

```text
execQueueTime = 0.01s
evalTotalTime = 75s
```

thì chủ yếu chậm ở phần evaluation/TSDB; tăng concurrency không giúp nhiều và có thể làm tài nguyên căng hơn. Cần giảm selector cardinality, time range, subquery resolution, joins hoặc điều tra remote read.

Hai dòng đều là **giá trị minh họa**, không phải output đã được đo.

### 15.5. Bước 5 — Kiểm tra sample budget

Nếu gặp lỗi `query processing would load too many samples`:

1. Đọc `--query.max-samples` thực qua `/api/v1/status/flags`.
2. Kiểm tra query có hàng nghìn series theo route/pod/user ID không.
3. Ước lượng output `S × K` nhưng nhớ engine có thể đọc nhiều samples hơn.
4. Chạy selector hẹp hơn cho một service/instance và time range nhỏ để đối chiếu.
5. Nếu có `stats=all`, so sample statistics giữa những truy vấn an toàn.
6. Với `query-cost`, kiểm tra `cost_limit` và các giới hạn series/samples-read khác biệt.
7. Tối ưu expression/recording rule; chỉ khi đã kiểm tra RAM và workload khác mới cân nhắc nới cờ.

**Không sử dụng `limit=1` như một công tắc an toàn để chạy expression tốn tài nguyên.**

### 15.6. Bước 6 — Kiểm tra CPU, RAM và storage

Các nguồn bằng chứng:

- `process_resident_memory_bytes` và memory limit container.
- `rate(process_cpu_seconds_total[5m])` hoặc CPU metrics host.
- `prometheus_tsdb_head_series` và biến động cardinality.
- Engine query duration metrics và query log.
- Latency/health của remote storage, nếu có remote read.
- Disk I/O, cache/page faults, compaction và TSDB read activity theo môi trường.
- Metrics rule evaluation failures/missed iterations.

Nếu CPU throttling cao trong container, tăng query concurrency có thể làm nhiều queries tranh nhau ít CPU hơn. Nếu memory gần limit, tăng query.max-samples có thể đẩy process tới OOM.

### 15.7. Bước 7 — Tối ưu trước khi tuning cờ

Một thứ tự ưu tiên:

1. **Sửa lỗi selector** và loại những series ngoài câu hỏi.
2. Giảm **time range** từ 30d xuống 6h khi đủ cho điều tra.
3. Tăng **step** hợp lý theo pixels và scrape interval.
4. Loại **subqueries quá chi tiết** và vector joins không cần thiết.
5. Giảm labels động tại **instrumentation** để xử lý cardinality lâu dài.
6. Precompute biểu thức lặp lại qua **recording rules** sau khi đánh giá chi phí.
7. Điều chỉnh Grafana refresh, repeated panels và Query variables.
8. Nếu vẫn cần, đo capacity rồi mới thay cờ timeout/samples/concurrency và kiểm thử rollout.

### 15.8. Bước 8 — Xác nhận không làm giảm tính chính xác

Một tối ưu được coi là **đạt** khi:

- Giá trị mới giữ nguyên **đơn vị, ý nghĩa và scope** cần đo.
- Các nhãn `environment/service/cluster` phân biệt các nguồn còn đủ.
- Counter reset vẫn được xử lý đúng bằng `rate` trước `sum`.
- Histogram quantile không bị thay bằng trung bình các p95 per-instance.
- Không bỏ sót outage ngắn do step quá thưa.
- Error ratio không bị chia sai khi chọn nhiều services.
- Rules và notifications không bị trễ khi dashboard load.
- Response time và tài nguyên thực sự giảm trên workload tương đương.

## 16. Ma trận nguyên nhân và giải pháp

| Triệu chứng | Điều kiện có thể xảy ra | Kiểm tra đầu tiên | Hướng xử lý ưu tiên |
| --- | --- | --- | --- |
| Query timed out | Deadline client/proxy/engine | HTTP code, stats queue/eval, logs | Giảm query cost; xem đúng tầng timeout |
| `max samples limit reached` | Engine memory sample budget | Server max-samples, selector cardinality | Thu hẹp input, step/window, recording rules |
| HTTP 422 `cost_limit` | query-cost đang bật và limit bị vượt | `errorType`, feature flags, metrics reason | Giảm series/samples read; chỉ tăng policy sau đánh giá |
| Chờ lâu, eval nhanh | Query admission saturation | `execQueueTime`, dashboard bursts | Giảm concurrent requests và query duration |
| Eval lâu, queue ngắn | TSDB scan, joins, subqueries, I/O | Engine stats, query structure | Tối ưu expression/scope/time |
| Grafana timeout trước server | Data source/proxy timeout thấp | Query inspector, proxy logs | Sửa giới hạn đúng tầng sau tối ưu |
| Range query trả quá nhiều points | Step nhỏ, range dài, nhiều series | S × K và response bytes | Step/time range/aggregation phù hợp |
| `limit=10` nhưng query vẫn chậm | Limit chỉ giảm output | Query plan, engine stats | Giảm input, không dựa vào response limit |
| Prometheus dùng nhiều RAM | Nhiều heavy queries concurrent | Process memory, GC, max samples | Giảm queries, concurrency, cardinality |
| Query rất nhiều CPU | Regex rộng, joins hoặc subqueries | CPU + query log | Thu hẹp selector, precompute hợp lý |
| Recording rule có gaps | Evaluations vượt interval/limits | Missed iterations, failures | Tối ưu rules, đánh giá lịch/concurrency |
| Alert firing trễ | Rule expression/evaluation quá tải | Rule duration, queue, Prometheus health | Bảo vệ rule workload và phát hiện |
| Dashboard thay đổi khi zoom | Auto step/rate interval đổi | Query inspector, scrape interval | Cấu hình đúng Min step/rate interval |
| Source metric rỗng | Selector không khớp, stale data | Raw metric, `up`, Targets | Không gọi là timeout |
| Native histogram query tốn RAM | Histogram sample lớn | Sample type + engine memory | Tối ưu scope/cấu trúc histogram |
| All variable quét quá rộng | Regex `.*` và bỏ filter cha | Query sau interpolation | Environment/service scope chặt |
| Nhiều người mở dashboard gây lỗi | Bursty refresh/repeat panels | Request concurrency, queue time | Giảm refresh, panel count, caching |
| API response khác cấu trúc | Thay đổi version/stats fields | JSON status/data, version | Schema defensive, feature detection |
| Query-cost estimate khác actual | Ước lượng có sampling/gaps | Query_cost docs, cost=true/stats | Không dùng estimate làm hard budget |
| Tăng timeout làm tình hình tệ hơn | Queries nặng giữ tài nguyên lâu | p95 latency, memory, queue | Rollback, giảm query cost trước |


## 17. Bài lab an toàn: đo ảnh hưởng của step, timeout và selector

**Mục tiêu:** trên một Prometheus **lab hoặc staging được phép truy vấn**, so sánh số điểm kết quả, thời gian query và statistics khi đổi `step` hoặc selector. Bài lab **không** thay server flags, không tạo load test nhiều request đồng thời và không cần bật query-cost.

### 17.1. Điều kiện thực hiện

- Có một Prometheus được phép truy cập HTTP API, giả sử `http://127.0.0.1:9090`.
- Có metric `up` được scrape; nên dùng một job nhỏ như `job="prometheus"` hoặc job test thực tế.
- Có `curl` và tùy chọn `jq` để đọc JSON.
- Chọn khoảng thời gian có dữ liệu thật; các thời điểm dưới đây chỉ minh họa.
- Không lặp 100–1000 queries song song để “test concurrency” trong một hệ thống shared.
- Không tăng flags trên production hoặc chạy một Prometheus mới vào cùng data path.

### 17.2. Bước 1 — Xác minh instance và cấu hình

Gọi API trạng thái:

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags' \
  | jq '.data | {
      timeout: ."query.timeout",
      maxSamples: ."query.max-samples",
      maxConcurrency: ."query.max-concurrency"
    }'
```

**Ghi nhận:** giá trị thực thay vì dùng defaults trong tài liệu như một sự thật về deployment đang chạy. Kiểm tra mục tiêu của query trong Prometheus UI:

```promql
up{job="prometheus"}
```

Nếu job không có sample, dùng job test khác có ít series và thay mọi selector trong lab cho nhất quán.

### 17.3. Bước 2 — Baseline instant query

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'stats=all' \
  | jq '{status: .status, data: .data}'
```

Ghi lại:

- Có bao nhiêu series `up`?
- Query có trả `status="success"` không?
- `data.stats` có những trường nào trên phiên bản này?
- `evalTotalTime` và `execQueueTime` nếu có.
- Metric `up=1` nghĩa là scrape thành công; `up=0` là scrape lỗi. Không đồng nhất `up` rỗng với 0.

Đối với một job nhỏ, query có thể rất nhanh; mục tiêu không phải ép nó timeout mà là **biết cách đọc stats**.

### 17.4. Bước 3 — Range query với step 15 giây

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=15s' \
  --data-urlencode 'stats=all' \
  | jq '{
      status: .status,
      series: (.data.result | length),
      points: ([.data.result[].values | length] | add // 0),
      stats: .data.stats
    }'
```

**Lưu ý:** thời điểm trên chỉ là ví dụ và có thể không có dữ liệu. Chọn khoảng một giờ **có sample thật trong lab** trước khi so. Công thức lý thuyết cho một series liên tục:

```text
K15s = 3600/15 + 1 = 241 points
```

Nếu có hai series không rỗng trong toàn range, output dự kiến xấp xỉ `2 × 241 = 482` points. Series stale/sparse làm output thực tế ít hơn.

### 17.5. Bước 4 — Đổi step từ 15 giây thành 60 giây

Giữ **query/start/end/job** như bước 3, chỉ thay:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=60s' \
  --data-urlencode 'stats=all' \
  | jq '{
      status: .status,
      series: (.data.result | length),
      points: ([.data.result[].values | length] | add // 0),
      stats: .data.stats
    }'
```

Công thức:

```text
K60s = 3600/60 + 1 = 61
Tỷ số output (một series đủ mẫu): 241 / 61 ≈ 3,95
```

So:

- Số series có thể không đổi.
- Số điểm thường giảm theo K, nếu series xuất hiện ở mọi evaluation step.
- Thời gian query có thể giảm, nhưng không buộc giảm chính xác 3,95 lần.
- Một số sự kiện ngắn có thể không còn hiện rõ ở step 60 giây.
- Response size có thể giảm, còn chi phí TSDB/index có thể không tỷ lệ thuận.

### 17.6. Bước 5 — So time range 1 giờ và 6 giờ

Trong môi trường lab có dữ liệu, giữ `step=60s` nhưng dùng range 6 giờ thay vì một giờ. Tự dự đoán:

```text
K1h = 61
K6h = 361
K6h / K1h ≈ 5,92
```

Đối chiếu số output points, stats và thời gian. Không biến bài tập này thành chạy queries của mọi metrics trong 30 ngày trên một hệ thống đang được dùng chung.

### 17.7. Bước 6 — Đọc limit một cách an toàn

Trên một metric `up` có nhiều instance trong lab, thử:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="node"}' \
  --data-urlencode 'limit=1' \
  | jq '{status: .status, returnedSeries: (.data.result | length)}'
```

Nếu job không có dữ liệu, thay bằng job lab có hơn một series. Kết quả có tối đa **một series**, nhưng thử nghiệm này **không chứng minh** engine chỉ đọc một series. Để hiểu chi phí, dùng stats/selector và các kỹ thuật khác.

### 17.8. Bước 7 — Timeout ngắn không có nghĩa query phải lỗi

Thử một query nhẹ với `timeout=10s`:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum(up{job="prometheus"})' \
  --data-urlencode 'timeout=10s'
```

Kết quả thành công là bình thường nếu query chạy dưới 10 giây. **Không cố chế tạo timeout bằng query quét toàn TSDB** để “chứng minh limit có hiệu lực”. Với một query thực sự timeout trong staging, hãy phân tích log/stats sau sự cố thay vì tăng tải lab vô kiểm soát.

### 17.9. Bước 8 — Query log (tùy chọn, phải được phép)

Nếu platform owner đã bật query log trong lab, xem một bản ghi sau query ở bước 3–4:

```text
query, start, end, step
execQueueTime
evalTotalTime
client/source nếu có
```

So thời gian query từ stats và log. Không bật query log production chỉ để hoàn thành bài nếu chưa có kiểm soát quyền ghi và bảo vệ thông tin nhãn.

### 17.10. Bước 9 — Query-cost chỉ khi đã hỗ trợ

Nếu server **có bật feature** `query-cost`, có thể thử một estimate trên selector hẹp:

```bash
curl -fsS -G 'http://127.0.0.1:9090/api/v1/query_cost' \
  --data-urlencode 'query=up{job="prometheus"}' \
  | jq '.data.estimate'
```

Nếu endpoint không tồn tại/hạn chế hoặc feature tắt, ghi **“không áp dụng”**, không bật feature trên production vì một bài lab. So estimate `seriesTouched/samplesRead` với dữ liệu query stats khi có thể, và giải thích vì sao chúng không buộc bằng nhau.

### 17.11. Bảng ghi kết quả đối chứng

| Thử nghiệm | Selector | Range | Step | Series | Points | Queue time | Eval time |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| A | `up{job="prometheus"}` | 1h | 15s | Đo | Đo | Đo | Đo |
| B | Tương tự A | 1h | 60s | Đo | Đo | Đo | Đo |
| C | Tương tự A | 6h | 60s | Đo | Đo | Đo | Đo |
| D | Instant query | Một mốc | Không có | Đo | Đo | Đo | Đo |

Không điền số liệu tưởng tượng thành “đã đo”. Nếu `stats` thiếu trường, ghi rõ phiên bản và **N/A**, thay vì gán 0. Nếu một range không có dữ liệu, thay mốc test bằng khoảng có thật và ghi việc thay đổi đó.

### 17.12. Tiêu chí hoàn thành lab

Người học cần chứng minh được:

1. Đã đọc được cờ timeout, max-samples và max-concurrency **trên instance thật**.
2. Tính được K theo range/step trước khi chạy.
3. Đọc được số series và points từ response JSON, không nhầm hai số.
4. Giải thích tại sao tăng step giảm output nhưng không bảo đảm memory/CPU giảm cùng tỷ lệ.
5. Biết `limit` hạn chế số series response, không phải engine samples.
6. Phân biệt deadline request và server, queue và evaluation duration.
7. Không chạy destructive/admin operation hoặc uncontrolled concurrent load test.
8. Đề xuất tối ưu query/range trước khi xin tăng quotas.


## 18. Bài tập vận dụng có đáp án

### Bài 1 — Số bước của range query

Query từ 10:00 đến 16:00 cùng ngày, `step=30s`. Có bao nhiêu mốc đánh giá lý thuyết?

**Đáp án:**

```text
6 giờ = 21.600 giây
K = floor(21.600/30) + 1 = 721 mốc
```

Tính cả thời điểm start và end nếu khoảng đúng bội số step.

### Bài 2 — Số điểm trả về

Có 1.200 series luôn trả điểm tại mọi mốc, range 6h với step=30s. Ước lượng số điểm?

**Đáp án:**

```text
1.200 × 721 = 865.200 points
```

Đây là **ước lượng output**, không phải bộ đếm samples trong bộ nhớ của engine.

### Bài 3 — Một ngày với 7.500 series

Range 24 giờ, step 1 phút, biểu thức trả 7.500 series liên tục.

**Đáp án:**

```text
K = floor(86.400/60)+1 = 1.441
Points ≈ 7.500 × 1.441 = 10.807.500
```

Nếu người dùng chỉ có panel 1.000 pixels, cần cân nhắc tăng step, giảm số series hoặc tổng hợp theo chiều hữu ích.

### Bài 4 — Step lớn hơn có làm query nhẹ đúng bốn lần?

Một query 6h trả S series liên tục: step 15s → 1.441 bước; step 60s → 361 bước.

**Đáp án:** Số points đầu ra giảm với tỷ số `1441/361 ≈ 3,99`. **Không khẳng định RAM, CPU hay latency giảm đúng 3,99 lần**: TSDB vẫn chọn series, các range windows có thể đọc dữ liệu trùng và query expression có chi phí riêng.

### Bài 5 — Một giá trị kết quả có thể vượt sample limit?

Expression:

```promql
sum(rate(http_requests_total{job="app"}[1h]))
```

trả một scalar-like single-element vector. Có chắc không vượt `query.max-samples`?

**Đáp án:** **Không.** Engine có thể phải xử lý rất nhiều input series và samples để tính một giá trị. Result cardinality bằng 1 không chứng minh input/peak samples nhỏ.

### Bài 6 — `limit=10` là 10 điểm?

Range một giờ, step 30s, `limit=10` và mỗi series có đủ samples.

**Đáp án:** `limit=10` giới hạn **10 series trong response**; mỗi series có tới `3600/30+1=121` mốc, nên response có thể có khoảng **1.210 points**. Engine có thể đã làm nhiều việc hơn trước khi giới hạn response.

### Bài 7 — Tầng timeout nào thắng?

Client timeout 30s, proxy 45s, server query timeout 120s. Query cần 70s.

**Đáp án:** Client có thể hủy ở khoảng **30 giây**, trước khi proxy hoặc server query timeout. Tăng server timeout lên 300s không giải quyết client timeout. Thời gian thực tế còn phụ thuộc cách hủy và kết nối.

### Bài 8 — Queue time 18 giây, eval time 0,2 giây

Một query chậm 18 giây nhưng `execQueueTime≈18s`, `evalTotalTime≈0.2s`.

**Đáp án:** Nghi vấn chính là **chờ concurrency admission**, có thể do quá nhiều queries cùng lúc. Xem Grafana refresh/panels, queries lâu chiếm slots và concurrency settings. Không ưu tiên viết lại biểu thức nhỏ vốn chạy nhanh trước khi nhìn workload tổng.

### Bài 9 — Queue time nhỏ, eval time 75 giây

`execQueueTime≈0.01s`, `evalTotalTime≈75s`.

**Đáp án:** Không phải chờ slot là nút cổ chai chính; cần xem selector, cardinality, long range, subqueries, vector matching, TSDB/remote read, CPU/memory. Tăng max-concurrency có thể làm tình hình tệ hơn.

### Bài 10 — Giới hạn samples trong scrape và query khác nhau

Một job có `sample_limit: 100000`, Prometheus có `--query.max-samples=50000000`. Một scrape chứa 120.000 samples sau metric relabeling.

**Đáp án:** Scrape có thể **bị coi thất bại** do vượt sample_limit của job. Query max-samples không giúp scrape chấp nhận 120.000 samples. Hai limits phục vụ hai giai đoạn khác nhau.

### Bài 11 — Có nên tăng timeout từ 2m lên 10m ngay?

Dashboard chạy 30 ngày, step 15s, chọn All services, gặp timeout.

**Đáp án:** **Chưa nên.** Kiểm tra phạm vi All, time range/step, cardinality, expensive subquery, Query inspector, engine stats, queue và RAM. Tối ưu trước; chỉ nới timeout sau khi xác nhận truy vấn vẫn cần chạy lâu và có capacity/headroom.

### Bài 12 — Một dashboard có thể tạo bao nhiêu requests?

18 panels, mỗi panel 2 queries, 6 người xem, refresh 20s.

**Đáp án:**

```text
Requests tiềm năng trong một đợt = 18 × 2 × 6 = 216
Average nếu phân bổ đều = 216/20 = 10,8 requests/s
```

Mức **burst** có thể cao hơn vì refresh gần đồng thời. Cache/idle tabs/backend behavior có thể làm số thực tế khác.

### Bài 13 — Per-query budget có bảo vệ RAM toàn server không?

Server đặt max-samples 20 triệu, max-concurrency 20. Điều đó có nghĩa tổng queries chỉ dùng tối đa 20 triệu samples không?

**Đáp án:** **Không.** Max-samples là hạn mức **mỗi query**, còn nhiều queries có thể cùng tồn tại. Bộ nhớ thực còn chứa Head, WAL, cache, Go heap, histogram objects và overhead. Cần đo RSS/GC và concurrency trước khi nâng budget.

### Bài 14 — Query-cost và max-samples có cùng ý nghĩa?

Server mới bật `query-cost` với `query_max_samples_read`, đồng thời vẫn có `--query.max-samples`.

**Đáp án:** **Không.** Một giới hạn theo **samples được đọc** trong thực thi query; giới hạn truyền thống theo **samples được nạp vào bộ nhớ**. Cần biết cả hai cùng có thể áp dụng và không được suy chúng cộng/nhân theo một tỷ lệ cố định.

### Bài 15 — Client đòi timeout 5m khi server 2m

HTTP API request có `timeout=5m`, server `--query.timeout=2m` và chưa có `query_max_duration` override.

**Đáp án:** Request không thể nới trần server lên 5 phút; timeout hiệu lực bị cap về khoảng 2 phút. Nếu muốn query có deadline 20 giây, client có thể truyền `timeout=20s` để tự đặt trần thấp hơn.

### Bài 16 — Recording rule có thể thất bại vì query limit?

Rule group interval 30s, mỗi evaluation mất 45s hoặc vượt max-samples.

**Đáp án:** Có. Một rule evaluation có thể bị giới hạn/hủy, và group có thể **bỏ lỡ các lượt đánh giá tiếp theo** khi chu kỳ trước chưa hoàn tất. Kiểm tra rule evaluation failures và missed iterations, tối ưu expression, chỉ sau đó cân nhắc settings.

### Bài 17 — Vì sao `service=~".*"` có thể chọn thêm series?

Panel Grafana All dùng `service=~".*"`, một số series không có nhãn service.

**Đáp án:** Trong PromQL, regex khớp chuỗi rỗng có thể khớp series thiếu nhãn tương ứng. Muốn chọn các service có label không rỗng, cân nhắc `service=~".+"` khi thích hợp; tốt hơn là giới hạn job/environment và sửa label coverage ở instrumentation.

### Bài 18 — Counter reset và phép tổng hợp

Đồng nghiệp tạo recording rule cộng counters từ nhiều instances trước, sau đó tính rate của tổng.

**Đáp án:** Có thể che reset riêng lẻ và làm rate sai. Với counters, tính `rate()` trên từng series rồi `sum by(...)`. Tối ưu hiệu năng không được đổi thứ tự làm mất semantics.

### Bài 19 — `query_cost` không trả estimate khi feature tắt

Một script gọi `/api/v1/query_cost` trên server cũ và nhận lỗi endpoint không có.

**Đáp án:** Đây có thể là tình huống **tính năng chưa được hỗ trợ/bật**, không phải lỗi TSDB. Kiểm tra version, feature flags và tài liệu tương ứng; dùng `stats=true/all`, query log và các metrics hiện có. Không tự bật feature trên production chỉ để lấy estimate.

### Bài 20 — Chọn cách sửa một p95 quá nặng

Panel tính:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{job="app"}[5m])
  )
)
```

cho hàng trăm services, cả 30 ngày, step 15s. Hãy đề xuất hai cải tiến.

**Đáp án:** Có thể:

1. Giới hạn selector theo `environment/service` hoặc một nhóm service thật sự cần quan sát.
2. Tăng step phù hợp với time range/độ rộng panel; tạo recording rule tổng hợp bucket rate với labels hợp lệ nếu phép tính này lặp lại nhiều.
3. Chia dashboard tổng quan và drill-down, tránh render hàng nghìn series.
4. Kiểm tra thống nhất bucket boundaries, tránh gộp bucket sai và vẫn tính `rate` trước `sum by(service,le)`.

Không dùng `avg(p95_per_instance)` để thay p95 toàn service vì quantiles không cộng tuyến tính.

## 19. Checklist triển khai giới hạn query cho production

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Version và flags có được xác minh? | Đọc `/api/v1/status/flags` và ghi deployment/replica |
| Biết server timeout thật? | `--query.timeout` hoặc query_max_duration override được nhận diện |
| Biết client/proxy timeout? | Grafana data source, reverse proxy và API request được kiểm tra |
| Max-samples có phù hợp RAM? | Đo peak RSS/GC, native histogram và query workload |
| Concurrency có phù hợp CPU/RAM? | Có baseline queue time, throughput và latency |
| Không nhầm scrape sample_limit? | Ingest limits tách biệt query limits |
| Range/step có được tính toán? | Ước lượng K và output points trước khi mở query rộng |
| Input vs output cardinality rõ? | Không dùng ít series trả về làm bằng chứng query nhẹ |
| API `limit` hiểu đúng? | Chỉ giới hạn số series trong response, không giới hạn engine work |
| HTTP errors được phân loại? | 400/422/503 và proxy errors được phân biệt |
| Query statistics được sử dụng đúng? | Đọc eval/queue/samples theo schema thực tế |
| Query log an toàn? | Chỉ bật khi cần; log rotation/permissions/PII bảo vệ |
| Query-cost có điều kiện? | Chỉ dùng khi version/feature hỗ trợ |
| Per-query budget không thành quota global? | Có giám sát tổng memory/concurrent workload |
| Grafana refresh được kiểm soát? | Hạn chế burst, repeat panels và All variables |
| Query type và resolution rõ? | Instant/Range/Both, Max data points và Min step có chủ đích |
| `$__rate_interval` cấu hình đúng? | Data source scrape interval/Min step phù hợp |
| Recording rules đủ nhẹ? | Không có missed iterations/failures tăng sau rollout |
| Cardinality ở nguồn được kiểm tra? | Không có nhãn request_id/user_id động trong metric |
| Histogram semantics được giữ? | Gộp bucket trước quantile; không trung bình p95 sai |
| Time range không che sự cố? | Step đủ nhỏ cho sự kiện cần phát hiện |
| Có kế hoạch rollback? | Cờ được quản lý theo deployment và có baseline |
| Đã thử trên staging? | So sánh latency/RAM/query correctness trước khi áp dụng |
| Không chạy load test tùy tiện? | Có giới hạn an toàn và quyền của platform owner |
| Có runbook sự cố? | Theo dõi query errors, queue time, eval time và target/data source |

## 20. Tóm tắt

Ba giới hạn query cốt lõi của Prometheus giải quyết **ba rủi ro khác nhau**:

```text
1. query.timeout
   Query được phép chạy bao lâu?
             |
             v
2. query.max-samples
   Một query được nạp bao nhiêu samples vào bộ nhớ?
             |
             v
3. query.max-concurrency
   Bao nhiêu queries được thực thi cùng lúc?
```

Với bản mặc định Prometheus hiện hành được trình bày trong tài liệu:

```text
--query.timeout=2m
--query.max-samples=50000000
--query.max-concurrency=20
```

**Đây là defaults tham khảo, không phải đề xuất áp dụng nguyên xi.** Server thực có thể khác, và phiên bản có `query-cost` còn có giới hạn series/samples-read/duration riêng khi feature được bật.

Năm kết luận phải nhớ:

1. **Tối ưu chi phí query trước khi tăng giới hạn.** Selector, cardinality, time range, step, subqueries, joins và recording rules thường quan trọng hơn một cờ timeout lớn.
2. **Số samples đầu ra khác số samples engine đọc hoặc giữ.** Ước lượng `S × (floor(range/step)+1)` dùng cho số điểm output; không phải cách đo memory budget.
3. **HTTP `limit` chỉ giới hạn series response.** Nó không chọn trước số series để engine tính, không giúp một query quá nặng chắc chắn chạy an toàn.
4. **Concurrency có hàng đợi và ảnh hưởng chung.** Một dashboard nhiều panels/refresh có thể làm các query nhẹ chờ slots; tăng concurrency khi thiếu CPU/RAM có thể làm latency xấu hơn.
5. **Bảo vệ alerting và recording rules.** Query pressure có thể làm rule groups đánh giá chậm/miss, dẫn tới khoảng trống dữ liệu và cảnh báo trễ. Cần quan sát whole-system SLO, không chỉ một panel Grafana.

Khi hệ thống quá tải, hãy đo **query shape + input cardinality + engine stats + queue time + RSS/CPU + rule health**, kiểm chứng giải pháp trên staging, rồi áp dụng thay đổi nhỏ có rollback. Một nền tảng metrics có hiệu năng tốt không chỉ phục vụ một query nhanh, mà phải duy trì độ tin cậy cho **scrape, TSDB, truy vấn Grafana và cảnh báo** trong cùng một giới hạn tài nguyên.

### Tài liệu tham khảo chính thức

- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.timeout`, `--query.max-samples`, `--query.max-concurrency` và các flags liên quan.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range query, `timeout`, `limit`, `stats`, `query_cost` và các mã lỗi.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `query_log_file`, `evaluation_interval`, `sample_limit`, giới hạn `query-cost` khi feature bật.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): cách bật và giới hạn của `query-cost`, yêu cầu kiểm tra khả năng tương thích.
- [Prometheus — Query log](https://prometheus.io/docs/guides/query-log/): JSON timing, queue time, rule group và vận hành query logging.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, `limit`, missed evaluation iterations, tác động của rules chậm.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selector, range vectors, staleness và thời điểm đánh giá.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, vector matching và quy tắc label selectors.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Range/Instant/Both, Min step, Query inspector, Max data points và troubleshooting query.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval` và cách chọn khoảng rate theo scrape interval.
- [Grafana — Prometheus data source configuration](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): query timeout và interval behavior.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): lỗi query timeout, max samples, không có data và query performance.
