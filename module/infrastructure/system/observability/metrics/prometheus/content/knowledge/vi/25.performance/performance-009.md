# Đọc nhật ký truy vấn và đo trước sau khi tối ưu

## Mục tiêu bài học

Trong chương **Hiệu năng** của module **OBSERVABILITY_METRICS_PROMETHEUS**, việc tối ưu PromQL không nên bắt đầu từ cảm giác “dashboard tải chậm” và kết thúc ở câu “sửa truy vấn thấy nhanh hơn”. Cần trả lời được: **truy vấn nào đang tiêu tốn tài nguyên, nó được gọi từ đâu, chi phí nằm ở giai đoạn nào, phép thay đổi có giữ nguyên ý nghĩa số liệu không và lợi ích có lặp lại dưới điều kiện tương đương không?**

Prometheus vừa scrape metrics dạng chuỗi thời gian, vừa xử lý truy vấn từ Grafana, API, recording rules và alerting rules. Một query tiêu tốn nhiều CPU, RAM hoặc đọc quá nhiều samples có thể ảnh hưởng đến các truy vấn khác, thậm chí cạnh tranh tài nguyên với ingest/TSDB. **Nhật ký truy vấn (query log)**, **thống kê trên HTTP API**, **self-metrics của query engine** và **Grafana Query inspector** giúp điều tra có bằng chứng.

Bài này hướng dẫn một vòng thực nghiệm **đo trước → phân tích → sửa một biến → đo sau → đối chiếu tính đúng → quyết định**. Sau khi học, bạn có thể:

1. Bật/tắt `global.query_log_file` có kiểm soát và nhận diện việc query log có đang hoạt động hay không.
2. Đọc JSONL query log: `params`, `stats.timings`, `ts`, `httpRequest`, `ruleGroup` và giới hạn khi quy trách nhiệm cho một caller.
3. Phân biệt `evalTotalTime`, `execQueueTime`, `execTotalTime`, `innerEvalTime` với độ trễ end-to-end của trình duyệt và Grafana.
4. Sử dụng HTTP API `/api/v1/query` và `/api/v1/query_range` với `stats=all`; đọc `totalQueryableSamples`, `samplesRead`, `seriesTouched`, `peakSamples` khi phiên bản hỗ trợ.
5. Biết khi nào các thống kê **per-step** hay `query-cost` cần feature flag riêng; không mặc định mọi server đều có.
6. Thiết kế baseline tái lập với cùng backend, dữ liệu, timestamps, step, lookback, labels, quyền truy cập, tải hệ thống, cùng kiểu Instant/Range.
7. Đo latency bằng nhiều lần chạy, median/p95, số mẫu, output series, timeout và resources; tránh kết luận từ một lần chạy.
8. Kiểm tra tính **tương đương ngữ nghĩa** trước/sau, nhất là Counter reset, histogram bucket, vector matching, NaN/No data và cardinality.
9. Tối ưu bằng cách lọc labels trước, kiểm soát `by`/`without`, giữ cửa sổ `rate` hợp lý, điều chỉnh `step` có chủ đích và cân nhắc recording rules.
10. Điều tra các trường hợp chậm đến từ query engine, hàng đợi, TSDB storage, remote read, Grafana, query fan-out hoặc chi phí kết quả trả về.
11. Áp dụng runbook, lab API và bảng bằng chứng cho những quyết định tối ưu được phép triển khai lên production.

**Phạm vi và an toàn:** Bài tập dùng API read-only và dữ liệu giả định, không yêu cầu thay đổi các file ngoài bài học. Bật query log là **thay đổi cấu hình thực tế của Prometheus**, có thể ghi nhãn/địa chỉ/IP và truy vấn nội bộ, nên cần quyền được phê duyệt, phân quyền file, retention và kế hoạch tắt/rotate trước khi dùng trên production. Không lấy số liệu benchmark minh họa dưới đây làm ngưỡng SLO chung.

## 1. Phải phân biệt “truy vấn chậm” với bốn vấn đề khác nhau

Một dashboard có thể mất ba giây để vẽ, nhưng chỉ 150 ms thực sự thuộc PromQL engine. Phần còn lại có thể là chờ hàng đợi, truyền mạng, Grafana proxy/datasource, xử lý JavaScript, transformations hoặc rendering.

```mermaid
flowchart LR
  A["Người dùng mở dashboard"] --> B["Grafana query + variables"]
  B --> C["Mạng / proxy / auth"]
  C --> D["Prometheus HTTP API"]
  D --> E["Hàng đợi query"]
  E --> F["PromQL planner + evaluator"]
  F --> G["TSDB index/chunks/remote read"]
  G --> F
  F --> H["Serialize response"]
  H --> I["Grafana DataFrame"]
  I --> J["Transformations + rendering"]
  J --> K["Kết quả người dùng thấy"]
```

Một thay đổi giảm thời gian vẽ ở trình duyệt không nhất thiết làm Prometheus đọc ít samples hơn; ngược lại, một query được recording rule tính trước có thể hiển thị nhanh nhưng tăng công việc nền theo lịch rule evaluation.

### 1.1. Năm câu hỏi cần chốt trước khi tối ưu

| Câu hỏi | Ví dụ câu trả lời đủ cụ thể |
| --- | --- |
| Truy vấn nào? | HTTP p95 theo `cluster,service,route` trong panel 17 |
| Chạy ở đâu? | Prometheus local, Thanos/Mimir gateway hay remote backend |
| Chạy khi nào? | Query range 24 giờ, step 30s, cập nhật dashboard mỗi 30s |
| Đúng là gì? | p95 giây, giữ route template, không gộp giữa clusters |
| Chậm theo tiêu chí nào? | API engine p95 vượt 1,2s, Grafana TTFB p95 vượt 2s, error rate tăng |

Những giá trị ở bảng là **mẫu hợp đồng đo**, không phải SLO mặc định. Cần biết một query thuộc luồng **API/Grafana**, **recording rule**, hay **alerting rule** trước khi can thiệp.

### 1.2. Độ trễ trung bình khác p95

Một truy vấn có chín lần chạy 100 ms và một lần 5 giây có **trung bình 590 ms** nhưng phần lớn người dùng không thấy 590 ms; lần chậm khiến dashboard hoặc alert trễ. Báo cả median, p95/p99 nếu đủ mẫu, min/max và số lỗi thay vì chỉ báo average.

Với ít hơn khoảng vài chục lần chạy, percentile có độ ổn định thấp. Đừng tính “p99” từ 5 mẫu rồi dùng làm SLO chính thức.

### 1.3. Query volume và per-query cost là hai trục

```text
Query A: 2s/lần × 1 lần/ngày   → ít request
Query B: 80ms/lần × 100 lần/s → áp lực nền lớn hơn

Query C: 10k series trong 1 phút → có thể nhẹ
Query D: 10k series trong 30 ngày → đọc rất nhiều samples
```

Ưu tiên đôi khi phải dựa trên **tần suất × chi phí mỗi truy vấn**, không chỉ log dòng chậm nhất. Query log ghi từng lần đánh giá; dashboard refresh/variables và rules quyết định tần suất xuất hiện.

## 2. Bật query log của Prometheus một cách có kiểm soát

Prometheus hỗ trợ query log từ phiên bản 2.16.0. Theo tài liệu chính thức, nó **ghi tất cả queries do engine thực thi** vào file JSON theo từng dòng và có thể bật/tắt bằng thay cấu hình rồi reload.

### 2.1. Cấu hình `global.query_log_file`

Ví dụ đoạn cấu hình YAML:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  query_log_file: /var/log/prometheus/query.log
```

Nội dung trên **chỉ là fragment**, cần hợp nhất với `prometheus.yml` hiện có và bảo đảm path được ghi bởi user chạy Prometheus. Với container/Kubernetes, cần volume writable và định nghĩa rõ rotation/retention cho log. Tránh đặt query log vào một filesystem có quota chung đang gần đầy với WAL/TSDB nếu chưa kiểm soát dung lượng.

**Không nhầm** `global.query_log_file` với `scrape_failure_log_file` dưới một số scrape configs hoặc `--log.level` của process logs. Query log là dòng dữ liệu riêng về hoạt động query engine.

### 2.2. Kiểm tra trước khi reload

1. Xác nhận Prometheus version, file cấu hình cuối sau Helm/Operator render và người sở hữu change.
2. Đảm bảo directory/path tồn tại và Prometheus có quyền ghi.
3. Đảm bảo log storage có dung lượng, retention, rotation và quyền đọc hạn chế.
4. Kiểm tra syntax file bằng `promtool check config` nếu phù hợp version/tooling.
5. Nếu server có HA replicas, xác định **replica nào** sẽ bật logging; đừng mặc định một instance phản ánh toàn bộ truy vấn của cluster.
6. Hạn chế thời lượng bật query log khi điều tra production.

### 2.3. Reload cấu hình

Theo Prometheus docs, nếu server được khởi chạy có `--web.enable-lifecycle`, có thể reload qua POST:

```bash
curl -X POST 'http://127.0.0.1:9090/-/reload'
```

**Đây là thao tác thay đổi runtime, không phải lệnh lab mặc định để chạy trên production.** Lifecycle endpoint cần được bảo vệ sau TLS/auth/proxy, không bật công khai chỉ để reload. Ở Linux có thể dùng SIGHUP theo quy trình vận hành; Prometheus Operator/GitOps có cơ chế reload riêng. Không cố mở rộng quyền nếu không được cho phép.

Tắt query log bằng cách **gỡ `query_log_file` và reload**; không chỉ xóa file trong khi Prometheus còn giữ file descriptor mở.

### 2.4. Xác minh logging thực sự hoạt động

Hai self-metrics được tài liệu query log chỉ rõ:

```promql
prometheus_engine_query_log_enabled

increase(prometheus_engine_query_log_failures_total[15m])
```

- `prometheus_engine_query_log_enabled == 1`: tính năng log đang bật trên Prometheus instance đó.
- `query_log_failures_total`: Counter số lần ghi log thất bại; `increase(...) > 0` cần điều tra quyền ghi/dung lượng/log rotation.
- Nếu self-metrics vắng mặt, có thể Prometheus không scrape chính nó hoặc phiên bản/backend không công bố chúng; **No data không có nghĩa 0 lỗi**.

Trong lab, có thể thực hiện một query `up` rồi đọc dòng log mới; nếu log không có, kiểm tra permissions/reload/địa chỉ server query thay vì chỉ nhìn flag.

### 2.5. Rotation: Prometheus không tự xoay query log

Tài liệu chính thức khẳng định **Prometheus không tự rotate query log**. Dùng hệ thống bên ngoài như logrotate hoặc log platform, và **reload/reopen file theo cách an toàn**.

Mẫu `logrotate` tham khảo cho Linux:

```text
/var/log/prometheus/query.log {
    daily
    rotate 7
    compress
    delaycompress
    missingok
    notifempty
    postrotate
        # Reopen bằng cơ chế reload được đội vận hành phê duyệt.
        # Không gửi tín hiệu tới mọi process Prometheus cùng tên.
    endscript
}
```

**Đây là cấu hình minh họa, chưa hoàn chỉnh để áp dụng tự động**: hook `postrotate` phải được thay bằng cơ chế reopen đúng instance. Tài liệu ví dụ có `killall -HUP prometheus` nhưng trên host nhiều tiến trình, lệnh này có thể tác động sai instance. Không khuyến nghị chạy nguyên lệnh đó trong hệ nhiều tenants.

**Rủi ro `copytruncate`:** Có thể làm mất/chồng một phần log giữa copy và truncate; ưu tiên rotate + reopen theo runbook của hệ thống.

### 2.6. Bảo vệ dữ liệu trong query log

Query text có thể chứa:
- Tên service, cluster, namespace, tenant, máy chủ và địa chỉ IP nội bộ.
- Labels mang ID người dùng hoặc đường dẫn nghiệp vụ nếu instrumentation sai.
- Những thông tin nhạy cảm vô tình đưa vào metric label/selector.
- Client IP theo kết nối trực tiếp; phía sau proxy, đây thường là IP của proxy.

Vì vậy:
- Chỉ cấp quyền đọc cho người điều tra có trách nhiệm, có thời hạn lưu tối thiểu.
- Áp dụng giới hạn dung lượng/rotate/cleanup, tránh làm đầy volume Prometheus.
- Không đẩy bản query log raw ra ticket công khai hoặc paste công khai.
- Làm sạch dữ liệu khi chia sẻ benchmark, giữ query shape nhưng không lộ tenant/IP/secret.
- Không gắn `request_id`/`user_id` vào metric labels chỉ để lần theo query; đó còn là vấn đề cardinality.

## 3. Đọc một dòng query log: JSONL và nguồn truy vấn

Prometheus ghi **mỗi query một JSON object trên một dòng**; không nhất thiết mỗi object được format nhiều dòng như ví dụ để người học đọc.

### 3.1. Query range từ HTTP API

Một dòng được trình bày lại nhiều dòng để dễ đọc:

```json
{
  "params": {
    "query": "sum by (service) (rate(http_requests_total[5m]))",
    "start": "2026-12-05T00:00:00Z",
    "end": "2026-12-05T01:00:00Z",
    "step": 30
  },
  "stats": {
    "timings": {
      "evalTotalTime": 0.42,
      "execQueueTime": 0.03,
      "execTotalTime": 0.46,
      "innerEvalTime": 0.36,
      "queryPreparationTime": 0.05,
      "resultSortTime": 0.01
    }
  },
  "httpRequest": {
    "clientIP": "192.0.2.10",
    "method": "GET",
    "path": "/api/v1/query_range"
  },
  "ts": "2026-12-05T01:00:02Z"
}
```

**Đây là một ví dụ nhân tạo về các field**, không phải response thực. Các phần `stats.timings` là **giây** và không nên cộng tùy tiện tất cả vì các phase có thể chồng/bao nhau; các số minh họa không phải một trace timing có quan hệ tổng chính xác.

| Trường | Diễn giải |
| --- | --- |
| `params.query` | PromQL expression chạy trên engine |
| `params.start/end` | Khoảng thời gian đánh giá của Range query |
| `params.step` | Khoảng cách giữa các evaluation timestamps; theo ví dụ là 30 giây |
| `stats.timings.evalTotalTime` | Thời gian đánh giá biểu thức (giây) |
| `stats.timings.execQueueTime` | Thời gian chờ hàng đợi điều phối query (giây) |
| `stats.timings.execTotalTime` | Tổng thời gian thực thi theo phạm vi đo engine (giây) |
| `stats.timings.queryPreparationTime` | Thời gian chuẩn bị expression/query |
| `stats.timings.innerEvalTime` | Phần thực thi evaluator được đo riêng |
| `stats.timings.resultSortTime` | Pha sắp xếp kết quả khi áp dụng |
| `ts` | Thời điểm **query hoàn tất**, không phải timestamp của từng metric sample |
| `httpRequest` | Metadata của HTTP caller nếu query đến từ HTTP |
| `ruleGroup` | Metadata file/group nếu query do recording/alerting rule kích hoạt |

**Quan trọng:** Không mọi field xuất hiện trong mọi dòng, và các field có thể thay đổi theo phiên bản. Một query Instant không cần đầy đủ `start/end/step` như Range; `ruleGroup` chỉ xuất hiện khi đúng nguồn. Viết parser theo field tùy chọn, không gán thiếu field bằng 0.

### 3.2. `httpRequest.clientIP` là IP mạng nhìn thấy bởi Prometheus

Theo tài liệu Prometheus, `clientIP` **không tự đọc `X-Forwarded-For`**. Nếu Grafana gửi qua một proxy hoặc ingress, bạn có thể chỉ thấy IP của proxy chứ không thấy browser/người dùng cuối.

**Không suy ra danh tính cá nhân từ một IP** hoặc cho rằng mọi query cùng `clientIP` do một dashboard. Để truy vết caller khi được phép, ghép request logs ở reverse proxy/Grafana với timestamp, path, request ID hoặc trace ID được quản lý theo chính sách quyền riêng tư.

### 3.3. `ruleGroup` báo nguồn là rules, không phải browser

Một dòng liên quan rule có thể chứa:

```json
{
  "ruleGroup": {
    "file": "/etc/prometheus/rules/checkout.yml",
    "name": "checkout-recording"
  }
}
```

Khi query log có `ruleGroup`, biết evaluation đến từ rule group cụ thể, giúp điều tra **recording rule**/alerting rule tiêu tốn tài nguyên. Nếu người dùng sửa Grafana panel mà không làm giảm số query từ `ruleGroup`, có thể vấn đề thuộc workload nền, không phải panel.

Phải so rule group `interval` và số rules với nhịp truy vấn. Một recording rule chạy mỗi 15s tạo chi phí thường xuyên, khác một ad hoc API query chỉ chạy vài lần/ngày.

### 3.4. Phân biệt `ts` và evaluation timestamp

`ts` là **lúc query hoàn tất**. Với Range query có `start`/`end`, mỗi evaluation step ở một timestamp trong khoảng; chúng không phải thời điểm `ts`. Một dashboard xem dữ liệu tuần trước có thể được chạy lúc hôm nay; query log `ts` là hôm nay.

Khi so trước/sau, phải cố định **evaluation time/start/end/step**, không chỉ lọc các dòng log có `ts` gần nhau.

### 3.5. Query log không phải HTTP access log đầy đủ

Query log tập trung vào **PromQL engine queries**. Nó không phải bản ghi tất cả requests HTTP đến Prometheus và không chứa toàn bộ đường đi trình duyệt → Grafana → proxy → Prometheus.

Một query đi qua cache ở tầng proxy/Thanos có thể không đến engine Prometheus local. Không có query trong log **không đồng nghĩa người dùng không mở dashboard**; cần kiểm tra backend thực và cache layers.

## 4. Phân loại query chậm từ JSON log

Đọc log phải phục vụ một câu hỏi: **cái gì lặp lại, tốn bao lâu, ở đâu và thuộc nhóm nào?**

### 4.1. Đơn vị quan sát là một lần thực thi, không phải một panel

Trong log có thể có:
- Một HTTP Instant query từ Prometheus Expression browser.
- Một HTTP Range query từ Grafana.
- Một lần evaluation recording rule (có `ruleGroup`).
- Một lần evaluation alerting rule (có `ruleGroup`).
- Những query API chạy từ công cụ nội bộ.

Để xếp hạng, nhóm theo **query shape + nguồn + khoảng/step**. Hai query text giống nhau nhưng một chạy 1 giờ step 60s, một chạy 30 ngày step 15s **không có cùng workload**.

### 4.2. Tại sao xếp hạng theo `evalTotalTime` trước?

`evalTotalTime` phản ánh phần **đánh giá biểu thức**. Khi một query có thời gian chờ queue cao nhưng eval thấp, việc sửa PromQL có thể không giúp nhiều bằng giảm concurrency/fanout của dashboards.

Ví dụ:

| Query | evalTotalTime | execQueueTime | Chẩn đoán ban đầu |
| --- | ---: | ---: | --- |
| Q1 | 1,9s | 0,01s | Bản thân query nặng |
| Q2 | 0,08s | 2,3s | Có contention/hàng đợi |
| Q3 | 0,03s | 0,00s | Engine nhanh; xem network/Grafana nếu UI chậm |
| Q4 | 1,5s | 0,8s | Vừa query nặng vừa hệ thống có tải đồng thời |

Đây chỉ là **ví dụ minh họa**, không phải số đo thật. `evalTotalTime`, `execQueueTime` và các phases có ý nghĩa riêng; không suy rằng `execTotalTime = evalTotalTime + queueTime` chính xác tuyệt đối cho mọi phiên bản.

### 4.3. Mẫu phân tích một dòng khi được phép đọc log

Ví dụ dòng JSONL tự tạo:

```json
{"params":{"query":"up","start":"2026-12-05T00:00:00Z","end":"2026-12-05T00:10:00Z","step":30},"stats":{"timings":{"evalTotalTime":0.015,"execQueueTime":0.001}},"httpRequest":{"clientIP":"192.0.2.10","method":"GET","path":"/api/v1/query_range"},"ts":"2026-12-05T00:10:01Z"}
```

Khi dùng `jq` trên **file đã được phê duyệt**:

```bash
jq -c '{
  completed_at: .ts,
  source: (if .ruleGroup then "rule" elif .httpRequest then "http" else "unknown" end),
  path: .httpRequest.path,
  query: .params.query,
  start: .params.start,
  end: .params.end,
  step: .params.step,
  eval_s: .stats.timings.evalTotalTime,
  queue_s: .stats.timings.execQueueTime
}' query.log
```

Đây là ví dụ đọc file hiện có, không tạo/chỉnh file log hay chạy command trong bước soạn bài. Trước khi đưa log sang một môi trường khác để phân tích, phải redaction dữ liệu nhạy cảm và tuân thủ quy định của tổ chức.

### 4.4. Xếp hạng bằng một pipeline đơn giản

Với file đã được copy an toàn vào môi trường phân tích và `jq` được cài:

```bash
jq -r '
  select(.stats.timings.evalTotalTime != null)
  | [.stats.timings.evalTotalTime, .params.query, (.httpRequest.path // "rule")]
  | @tsv
' query.log | sort -nr | head -n 20
```

**Giới hạn:** Pipeline này xếp theo **một lần chạy chậm nhất**, không tính tần suất query hoặc cùng query nhưng time range khác nhau. `@tsv` giúp tách cột nhưng query text có thể chứa ký tự xuống dòng/tab. Với phân tích production, dùng parser có schema, nhóm theo time range/step/normalized query và tính distribution từ nhiều executions.

### 4.5. Tránh nhóm sai khi normalize PromQL

Chuỗi `service="checkout"` và `service="payments"` có thể cùng *query shape* nhưng khác cardinality, số targets và workload. Không tự thay mọi literal thành placeholder rồi cho rằng hai trường hợp phải có latency bằng nhau.

Tương tự, cùng `sum by(service)(rate(http_requests_total[5m]))` có thể rất nhanh ở tenant nhỏ và rất chậm ở tenant có nhãn động. Giữ query identity + data scope + time range + backend để so có ý nghĩa.

## 5. Thống kê HTTP API: đo chi phí mà không phụ thuộc query log

Khi chỉ cần khảo sát một query trên môi trường được phép, có thể dùng HTTP API `stats=all`, không nhất thiết bật query log cho toàn server.

### 5.1. Instant query có `stats=all`

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'time=2026-12-05T00:00:00Z' \
  --data-urlencode 'stats=all'
```

- `query`: PromQL expression.
- `time`: cố định evaluation timestamp để có khả năng tái lập.
- `stats=all`: yêu cầu Prometheus trả query stats.
- Response có `status`, `data.resultType`, `data.result` và khi hỗ trợ thêm `data.stats`.
- Cần xem cả `warnings`/`infos` khi có để tránh “query nhanh hơn vì dữ liệu bị loại”.

### 5.2. Range query có `stats=all`

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'start=2026-12-05T00:00:00Z' \
  --data-urlencode 'end=2026-12-05T02:00:00Z' \
  --data-urlencode 'step=30s' \
  --data-urlencode 'stats=all'
```

Khoảng 2 giờ, step 30s có **241 evaluation timestamps** nếu hai biên khớp step và cùng được lấy (120×60/30+1). Một Instant query tại end chỉ có **một** evaluation timestamp, nên **không được so trực tiếp latency** với Range rồi kết luận Type Instant “tối ưu hơn” nếu dashboard cần lịch sử.

### 5.3. Các trường stats cần hiểu rõ

| Trường | Ý nghĩa đo | Điều không nên suy |
| --- | --- | --- |
| `timings.evalTotalTime` | Thời gian đánh giá biểu thức theo engine, giây | Không phải tổng thời gian load panel |
| `timings.execQueueTime` | Thời gian chờ slot thực thi | Không đồng nghĩa thời gian đọc TSDB |
| `samples.totalQueryableSamples` | Tổng lượng mẫu nguồn **về mặt logic** mà evaluation dùng | Không phải số sample trả về hoặc physical disk reads |
| `samples.samplesRead` | Số mẫu evaluator thực sự đọc (có xét các cửa sổ chồng nhau theo quy tắc) | Không tương đương disk IOPS |
| `samples.seriesTouched` | Số series engine tiêu thụ, cộng qua selectors | Không phải số series output và có thể đếm lặp selectors |
| `samples.peakSamples` | Đỉnh số sample trong memory khi đánh giá | Không phải RSS bytes chính xác |
| `data.result` | Giá trị và labels trả về | Ít rows hơn không tự nghĩa đúng và nhanh hơn |

**Theo tài liệu HTTP API hiện hành**, `totalQueryableSamples` tính logical consumption qua các cửa sổ (một sample có thể được đếm nhiều lần trong `rate[5m]` qua nhiều steps). `samplesRead` tính đọc mới cho cửa sổ chồng nhau và có quy tắc riêng cho subquery. `seriesTouched` có thể đếm cùng series nhiều lần nếu các selectors lặp. Native histograms được tính theo trọng số bộ nhớ thay vì tương đương float 1:1.

**Không yêu cầu** mọi trường tồn tại trên mọi phiên bản/backend; kết quả `stats=all` cần được kiểm tra thực tế. Tránh xây parser chỉ đọc `totalQueryableSamples` và bỏ qua `samplesRead`, vì đây là hai khái niệm khác nhau.

### 5.4. Per-step stats cần điều kiện riêng

Theo feature flag Prometheus:

```text
--enable-feature=promql-per-step-stats
```

Khi bật, `stats=all` có thể bao gồm `totalQueryableSamplesPerStep` và `samplesReadPerStep`. Nếu chưa bật hoặc backend không hỗ trợ, hai trường này có thể vắng mặt. **Không cần bật feature flag chỉ để lấy một con số latency thông thường.**

Trước khi bật feature flag trên production, đánh giá tài liệu đúng phiên bản, tương thích, overhead và quyền triển khai.

### 5.5. Query cost estimation là tính năng riêng và có overhead

Prometheus hiện hành có `query-cost` feature flag và endpoint/parameters như `cost=true` hoặc `/api/v1/query_cost`, nhưng chúng **chỉ hoạt động khi tính năng này được bật và backend hỗ trợ**.

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)' \
  --data-urlencode 'stats=all' \
  --data-urlencode 'cost=true'
```

Khi bật tính năng, `cost` so `estimated.seriesTouched`/`estimated.samplesRead` với actual. Estimate là **ước tính**, không phải hard upper bound: có thể cao hoặc thấp hơn thực tế, và chi phí estimate (index enumeration/sample density sampling) cũng tốn concurrency slot và nằm trong timeout.

**Không bật `query-cost` hoặc tăng query limits hàng loạt như một bước benchmark mặc định.** Hãy xác định version, yêu cầu và chi phí có phù hợp hay không. API cũng hỗ trợ một số limits theo request khi feature flag bật; đây là **guardrail**, không phải biện pháp làm query nhanh hơn.

## 6. Self-metrics cho query engine, queue và HTTP API

Query log ghi từng lần chạy. Self-metrics mô tả **xu hướng toàn server**, giúp phát hiện hai lần đo A/B có chịu tải nền khác nhau hay không.

### 6.1. Những metric cần biết

| Metric | Dạng thường gặp | Diễn giải |
| --- | --- | --- |
| `prometheus_engine_query_duration_seconds` | Summary với nhãn `slice` | Các pha `inner_eval`, `prepare_time`, `queue_time`, `result_sort` |
| `prometheus_engine_queries` | Gauge | Queries đang thực thi hoặc đang chờ |
| `prometheus_engine_queries_concurrent_max` | Gauge | Giới hạn số queries thực thi đồng thời |
| `prometheus_engine_query_samples_total` | Counter | Mẫu logic được query engine tiêu thụ |
| `prometheus_engine_query_samples_read_total` | Counter khi hỗ trợ | Samples evaluator thực sự đọc |
| `prometheus_http_request_duration_seconds` | Histogram | Thời gian xử lý HTTP requests |
| `prometheus_http_requests_total` | Counter | HTTP request counts theo handler/status |
| `prometheus_http_response_size_bytes` | Histogram khi hỗ trợ | Độ lớn HTTP response |
| `prometheus_rule_group_iterations_missed_total` | Counter | Số lịch đánh giá rule group bị bỏ do chạy chậm |

Tên/nhãn có thể khác giữa phiên bản hoặc backend Prometheus-compatible. Hãy kiểm tra `/metrics` và HELP/TYPE của **Prometheus đang chạy**, không chỉ sao chép query mẫu.

### 6.2. Hàng đợi khác công việc đánh giá

```promql
prometheus_engine_queries

prometheus_engine_queries_concurrent_max

prometheus_engine_queries
/
prometheus_engine_queries_concurrent_max
```

Tỷ số cuối là số queries **đang chạy hoặc chờ** chia giới hạn concurrency; nó có thể vượt 1 khi có queue. Nó **không phải % CPU**. Nếu thời gian chờ cao nhưng `inner_eval` thấp, giảm số queries đồng thời từ dashboard/rules có thể có ích hơn rewrite một query nhỏ.

**Không tự tăng `--query.max-concurrency`** để chữa queue: điều đó có thể tăng CPU/RAM/TSDB I/O và làm toàn hệ thống xấu hơn.

### 6.3. Tốc độ đọc mẫu khác ingest

```promql
rate(prometheus_engine_query_samples_total[5m])

rate(prometheus_tsdb_head_samples_appended_total[5m])
```

Query đầu là logical samples/giây được **query engine** tiêu thụ. Query sau là samples/giây **append vào Head**, tùy version/nhãn. Không gán hai metric cùng tên “samples per second” rồi so trực tiếp mà không nêu read vs write.

### 6.4. Mean của một pha engine

```promql
rate(prometheus_engine_query_duration_seconds_sum{
  slice="inner_eval"
}[5m])
/
rate(prometheus_engine_query_duration_seconds_count{
  slice="inner_eval"
}[5m])
```

Đây là **mean seconds/event**, không phải p95. Nếu summary xuất ra quantiles:

```promql
prometheus_engine_query_duration_seconds{
  slice="inner_eval",quantile="0.9"
}
```

thì đó là quantile theo implementation/horizon của Summary; **không cộng trung bình các quantiles của nhiều Prometheus replicas** để tạo global p90.

### 6.5. API latency và tải Grafana

Một query có engine eval 200 ms nhưng response gồm hàng trăm nghìn samples có thể tốn thêm thời gian serialize, network, Grafana transformations hoặc browser rendering. Hãy kết hợp:
- Self-metrics HTTP request duration/size, error counters.
- Query log `evalTotalTime`, `execQueueTime`.
- Grafana panel Query inspector → Query/Stats/Data.
- Client wall-clock timing từ cùng vị trí người dùng.

Không dùng phép trừ `HTTP_duration - evalTotalTime` rồi tự gọi phần dư là “network latency chính xác”: các bộ đo có ranh giới không giống nhau.

### 6.6. Recording rule bị trễ evaluation

Theo tài liệu Prometheus recording rules, nếu một lần chạy rule group chưa kết thúc khi tới lượt kế tiếp, lần sau có thể **bị skip**.

```promql
increase(prometheus_rule_group_iterations_missed_total[1h])
```

Khi tăng, xem thêm durations, `ruleGroup` trong query log, group interval, khả năng query timeout và gap ở recording time series. Chỉ sửa dashboard không giúp rule group nền được nhẹ hơn nếu nó vẫn chạy cùng expression.

## 7. Quy trình benchmark trước/sau có kiểm soát

### 7.1. Phiếu hợp đồng thí nghiệm

```text
BENCH_ID: checkout-rate-2026-12
Owner: observability
Prometheus version/backend/tenant: ...
Query mode: /api/v1/query_range
Start UTC: 2026-12-05T00:00:00Z
End UTC:   2026-12-05T06:00:00Z
Step: 30s
Lookback delta: ...
Source metric: http_requests_total
Scope: cluster=prod-a, namespace=payments, service=checkout
Output unit: requests/s
Output label keys: cluster,service
Variant A: original expression
Variant B: new expression
Warm-up: 5 runs each (excluded)
Measurement: >= 30 successful/attempted requests per variant
Order: ABBA / randomized matched pairs
Record: HTTP status, warnings, client wall time, engine eval/queue,
        totalQueryableSamples, samplesRead, seriesTouched,
        peakSamples, result count, data diff
Acceptance: semantic PASS + repeatable gains + no alert/recording regression
```

Con số/lịch ở đây chỉ làm mẫu; thực tế phải điều chỉnh để không gây tải quá mức cho production.

### 7.2. Những biến phải giữ nguyên

| Biến | Tại sao quan trọng? |
| --- | --- |
| Query mode | Instant có một evaluation time, Range nhiều steps |
| Start/end/step/time | Quyết định số lần đánh giá và số samples trong cửa sổ |
| Lookback delta/offset | Ảnh hưởng sample selection và staleness |
| Backend/version/feature flags | Engine, cache, dedup và limits có thể khác |
| Labels/tenant/cluster/namespace | Thay số series matching |
| Scrape interval/dataset | Thay density và Counter reset |
| Query timeout/limits | Có thể che lỗi bằng truncated/aborted query |
| Concurrency | Ảnh hưởng queue, CPU, memory, I/O |
| Client/proxy/Grafana settings | Ảnh hưởng end-to-end latency |

**Thu ngắn 24 giờ thành 1 giờ** có thể tăng tốc nhưng không còn trả lời cùng một câu hỏi. Ghi đó là **thay đổi độ phân giải/phạm vi sản phẩm**, không phải tối ưu tương đương.

### 7.3. Warm-up và thứ tự chạy

Đừng đo A 30 lần lúc cache lạnh rồi B 30 lần lúc cache nóng và kết luận B hơn hẳn. Có thể dùng matched pairs xen kẽ:

```text
Warm-up A,B; không tính
A1 B1 B2 A2
B3 A3 A4 B4
...
```

Cache của TSDB/OS, Grafana, Thanos/Mimir, proxy và server load biến thiên. **Cold-cache** và **warm-cache** là hai workload khác; ghi rõ bạn đo cái nào. Cần xem cả queue/CPU/disk I/O khi chạy thử.

### 7.4. Chạy nhiều lần và báo cả lỗi

Nếu A timeout 8/30 requests, còn B timeout 0/30, không loại 8 lần timeout rồi giả vờ hai mẫu bằng nhau. Báo:
- Tổng số requests, successful, error, timeout.
- Median/p95 trong successful subset với nhãn rõ.
- Success rate/error rate.
- Cùng query time/step và output correctness.
- Tài nguyên và mức tải lúc chạy.

Đừng tính p99 từ 5 lần chạy rồi tuyên bố production p99 đã cải thiện đáng tin.

### 7.5. Đặt chuẩn PASS trước khi chạy

**PASS** chỉ khi:
1. Output labels, timestamps, float/histogram values và No data semantics đúng.
2. Cải thiện latency/cost có tính lặp lại theo tiêu chí đã chọn.
3. Không làm lỗi alerting/recording rules, dashboard units hay quyền truy cập.
4. Tài nguyên tổng thể không bị chuyển gánh nặng sang workload khác.
5. Có bằng chứng và rollback plan.

Nếu một phép đổi step/range khiến các điểm ít hơn, phải đánh giá **loss of temporal resolution** chứ không báo semantic PASS mặc định.

## 8. Tính hiệu quả: median, p95, speedup và resource cost

### 8.1. Công thức định lượng

Ví dụ median client wall time của A = **920 ms**, B = **380 ms**:

\[
\mathrm{Speedup}=\frac{920}{380}\approx2{,}42\times
\]

\[
\mathrm{Latency\ reduction}
=\frac{920-380}{920}\times100\%\approx58{,}7\%
\]

Diễn đạt “**median giảm 58,7%**” hoặc “**nhanh khoảng 2,42 lần**”; giữ cả số tuyệt đối để tránh mơ hồ “nhanh hơn 142%”.

### 8.2. Bảng A/B minh họa

| Chỉ tiêu | A: trước | B: sau | Diễn giải |
| --- | ---: | ---: | --- |
| Successful | 30/30 | 30/30 | Cùng kích thước mẫu |
| Client median | 920 ms | 380 ms | Giảm ~58,7% |
| Client p95 | 1700 ms | 610 ms | Tail latency giảm |
| Engine median eval | 740 ms | 250 ms | Engine giảm tải |
| Queue median | 20 ms | 18 ms | Queue gần như không đổi |
| Logical samples | 12M | 3M | Ít work logical hơn |
| `samplesRead` | 2M | 0,8M | Ít evaluator reads hơn |
| `peakSamples` | 220k | 80k | Memory sample peak giảm |
| Output series | 120 | 120 | Chưa đủ để chứng minh equivalence |
| Timestamps/labelsets/value diff | PASS | PASS | Đã kiểm tra ngữ nghĩa |

**Bảng hoàn toàn giả lập**, không phải số đo của môi trường thật. Một số trường statistics phụ thuộc Prometheus version và không nên điền 0 khi không có.

### 8.3. Vì sao median chưa đủ?

Có thể B chạy nhanh ở median nhưng một số requests bị timeout khi user chọn “All services”. Cần thêm:
- p95/p99 với đủ dữ liệu.
- Variance, p50/p95 của queue và eval tách riêng.
- Scope “all”/large tenant và missing-data cases.
- CPU/RAM/TSDB storage I/O khi hàng chục panels chạy đồng thời.

Nếu latency giảm nhưng samplesRead tăng, xem cache/load và khả năng query B chỉ tốt trong lab. Nếu samplesRead giảm mà client latency không đổi, có thể bottleneck bên ngoài engine.

## 9. Semantic diff: nhanh nhưng đúng mới là tối ưu

### 9.1. Đối chiếu như một bộ dữ liệu, không chỉ như một đồ thị

Cho hai Range responses:
1. Kiểm tra `status=success`, `warnings`/`infos` và `resultType`.
2. So danh sách **labelsets** đầy đủ (không dựa thứ tự JSON array).
3. So timestamp từng point; phải cùng `start/end/step`.
4. So units, giá trị float có tolerance phù hợp và `NaN/Inf`.
5. So phần tử present/missing, stale markers khi cần.
6. Nếu có native histogram, so sample type/buckets/count/sum theo semantics, không ép về float.
7. Đối chứng ít nhất một nguồn độc lập khi query là metric nghiệp vụ quan trọng.

### 9.2. Quy tắc dung sai minh họa

```text
Pass for floats iff:
  abs(A - B) <= max(abs_tolerance, rel_tolerance * max(abs(A),abs(B)))
Missing vs present: FAIL unless explicitly approved
NaN vs finite: FAIL
Labelset mismatch: FAIL unless scope change approved
Timestamp mismatch: FAIL for strict semantic equivalence
```

Chọn tolerance **theo đơn vị**; tỷ lệ 0–1 và bytes lớn không nên dùng cùng một ngưỡng tuyệt đối.

### 9.3. Không đổi thứ tự `rate` và `sum`

Đúng:

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Nguy hiểm:

```promql
rate(
  (sum by (service) (http_requests_total))[5m:]
)
```

Câu thứ hai tạo subquery sau khi Counter đã gộp, có thể che **Counter reset của từng instance**. Không được đánh đổi tính đúng khi process restart để lấy một query nhìn có vẻ ngắn.

### 9.4. Classic histogram phải giữ `le`

Đúng:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Sai:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Bỏ `le` khiến classic histogram mất bucket boundaries. Nếu query B rỗng/NaN mà “chạy nhanh hơn”, đó là regression.

### 9.5. Không tráo ý nghĩa percentile

- p95 **toàn service**: gộp bucket rates theo `service,le` rồi `histogram_quantile`.
- Trung bình p95 **per-instance**: tính quantile từng instance rồi `avg`.

Hai đại lượng thường khác nhau; query có fewer series sau rewrite không đủ chứng minh business correctness.

### 9.6. So sánh rỗng/zero đúng cách

Một query B lỡ dùng `status="500"` trong khi metric có nhãn `code="500"` có thể trả vector rỗng tức thì. Đừng tính speedup cho một query không còn dữ liệu.

Tương tự, thêm `or vector(0)` bừa bãi có thể che outage scrape, tạo sample không có label identity. Nếu muốn zero-fill, phải định nghĩa điều kiện cụ thể và test missing targets.

## 10. Ước lượng chi phí Range query để chọn nơi tối ưu

Một mô hình trực giác:

\[
Work \propto N_{\mathrm{series}} \times N_{\mathrm{samples/window}} \times N_{\mathrm{evaluation\ steps}}
\]

Đây **không phải** công thức tính chính xác CPU/I/O engine, vì các cửa sổ chồng nhau và storage/caching có thể tái sử dụng dữ liệu. `totalQueryableSamples` khác `samplesRead` là ví dụ rõ.

### 10.1. Tính số evaluation steps

Với 24 giờ, step 15s:

\[
24 \times 3600 / 15 + 1 = 5761
\]

Với step 60s:

\[
24 \times 3600 / 60 + 1 = 1441
\]

Giảm step density gần 4 lần có thể giúp query nhanh, nhưng **có thể bỏ lỡ spike 15 giây**. Đây là thay đổi resolution; chỉ nên áp dụng nếu người dùng chấp nhận và dashboard mô tả rõ.

### 10.2. `rate[5m]` khác dashboard time range

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Mỗi Range evaluation tính tốc độ trung bình từ cửa sổ 5 phút phía trước. Một dashboard 6 giờ step 30s có ~721 evaluation times và nhiều cửa sổ chồng nhau. Đừng kết luận Prometheus scrape 721 lần hoặc query chỉ đọc samples 6 giờ/5 phút một lần.

### 10.3. Input series khác output series

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

có thể trả 20 services nhưng tải 500.000 series chia theo instance, route, status, method. `sum by` giảm số output series, **không giúp query bỏ qua input cần tính**. Đo `seriesTouched`/`samplesRead` và đánh giá cardinality thật.

### 10.4. Matcher và data scope quyết định hiệu quả

`route=~".*"` có thể không lọc gì đáng kể; `service=~"checkout|cart"` hẹp hơn nếu đúng scope, nhưng còn phụ thuộc số series của hai dịch vụ. Không tuyên bố regex luôn chậm hơn equality ở mọi workload; đo số labelsets và hiệu quả postings/index thực tế.

Nếu query chậm, bắt đầu từ câu hỏi **phạm vi có cần toàn bộ clusters/routes/statuses không**, chứ không tự thêm matcher khiến kết quả nghiệp vụ bị thiếu.

## 11. Ca tối ưu A — Giới hạn phạm vi metrics và labels

### 11.1. Khi log cho thấy query quá rộng

Ví dụ query trong dashboard chỉ nói về checkout production nhưng expression thực tế là:

```promql
sum by (service, route) (
  rate(http_requests_total[5m])
)
```

Nếu metric chứa toàn hệ thống với nhiều clusters/namespaces, query phải đọc series không cần thiết rồi mới tổng hợp. Từ query log:
- `params.query` không có selector `cluster` hay `namespace`.
- `evalTotalTime` cao ở các Range requests có nhiều steps.
- HTTP API `seriesTouched`/`samplesRead` cao (khi version hỗ trợ).
- Grafana Query inspector cho thấy variable “All” đang mở scope toàn bộ tenants.

Một phiên bản hẹp hơn cho **câu hỏi production checkout**:

```promql
sum by (cluster, namespace, service, route) (
  rate(
    http_requests_total{
      cluster="prod-a",
      namespace="payments",
      service="checkout"
    }[5m]
  )
)
```

Nếu mục tiêu nghiệp vụ **ban đầu thực ra là toàn hệ thống**, A và B **không tương đương**. Phải xác nhận scope đúng với owner trước. Được phép đổi query scope theo yêu cầu mới, nhưng ghi đó là **sửa phạm vi** chứ không gọi một phép tối ưu giữ nguyên kết quả.

### 11.2. Test số series theo từng selector

Trước khi benchmark, chạy từng bước:

```promql
count(http_requests_total)

count(http_requests_total{cluster="prod-a"})

count(http_requests_total{cluster="prod-a",namespace="payments"})

count(http_requests_total{
  cluster="prod-a",namespace="payments",service="checkout"
})
```

Các queries này trả **số series hiện diện tại thời điểm đánh giá**, không phải tổng requests hoặc số samples lịch sử. Chúng giúp định lượng dữ liệu bị loại bởi selector và tìm matcher hiệu quả. Việc chạy `count` trên toàn metric có thể cũng tốn tài nguyên trong hệ cực lớn; làm ở staging hoặc có giới hạn.

### 11.3. Giữ đúng identity trong `by(...)`

```promql
sum by (service) (
  rate(http_requests_total{
    service="checkout"
  }[5m])
)
```

có thể gộp checkout từ nhiều clusters nếu nguồn có label `cluster`. Sửa thành `sum by(cluster,service)` giữ phạm vi mỗi cluster, nhưng output sẽ khác. Đây là **sửa semantic bug**, không phải rewrite tương đương với query sai ban đầu.

Mẫu báo cáo nên tách:
- **Performance change:** B đọc ít hơn bao nhiêu mẫu, latency giảm bao nhiêu?
- **Correctness change:** B có thêm/bỏ dimensions nào, nghĩa nghiệp vụ mới là gì?
- **Compatibility:** Legends/alerts/recording rules/queries phụ có bị ảnh hưởng?

### 11.4. Regex vs equality phải đo bằng label distribution

Nếu dashboard đã biết `service="checkout"`, equality matcher dễ đọc và tránh vô tình chọn thêm service. Nhưng không cần sửa mọi regex matcher chỉ vì sợ regex:
- `service=~"checkout|payments"` có mục tiêu multi-value hợp lệ.
- `route=~".*"` thường chọn quá rộng; nên loại nếu không cần.
- `route=~"/users/[0-9]+"` có thể tiết lộ model path có cardinality cao.
- Một matcher regex hiệu quả hay không phụ thuộc postings/index/number of values.

Đo số series matching và latency của **cùng câu hỏi** trước khi quyết định. Một matcher lọc đi 90% dữ liệu nhưng cũng lọc mất 90% kết quả cần dùng thì không phải tối ưu.

### 11.5. Cardinality là nguồn gốc thay vì cú pháp query

Một metric chứa `user_id`/`session_id`/`request_id` có thể tạo hàng triệu series, khiến mọi query cùng metric chậm. Đừng chỉ chỉnh `sum by(service)` và hy vọng đủ; engine vẫn phải duyệt các series đầu vào. Lối xử lý bền vững là:
- Thay raw path bằng route template.
- Không ghi ID động vào labels.
- Bổ sung sampling/tracing/logging cho dữ liệu cấp request.
- Theo dõi `prometheus_tsdb_head_series`, churn và TSDB status/cardinality.

## 12. Ca tối ưu B — Giảm lặp tính toán, giữ đúng semantics

### 12.1. Một dashboard có hàng chục panels chạy cùng base expression

Ví dụ dashboard có 12 panels, mỗi panel chạy một biến thể của:

```promql
sum by (cluster, service) (
  rate(http_requests_total{job="checkout"}[5m])
)
```

Query log có thể cho thấy query xuất hiện dày đặc cùng các timestamp range. Nếu refresh 15s, một người mở dashboard tạo nhiều query calls; nhiều người mở đồng thời sẽ tạo tải lớn.

Bước đầu: xác minh thật sự có **các calls lặp** và dữ liệu giống nhau, không chỉ nhìn query text (range/step khác thì cost khác). Nếu đúng, cân nhắc:
- Dùng Grafana query reuse/multi-panel design khi phù hợp.
- Giảm số panels/truy vấn không dùng.
- Cân nhắc recording rule cho biểu thức phổ biến/tốn nhiều tài nguyên.

### 12.2. Recording rule precompute: chuyển cost, không biến mất cost

```yaml
groups:
  - name: checkout-query-optimization
    interval: 30s
    rules:
      - record: cluster_service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total{
              job="checkout"
            }[5m])
          )
```

Sau khi rule đã được nạp và có samples, dashboard có thể query:

```promql
cluster_service:http_requests:rate5m
```

Điều này thường làm query dashboard nhanh hơn khi biểu thức gốc tốn công, nhưng:
- Rule **vẫn chạy mỗi 30s**, tốn CPU/I/O riêng.
- Rule tạo time series mới trong TSDB, thêm ingest/storage/cardinality.
- Query range trên recording metric có độ phân giải phụ thuộc **evaluation interval của rule**.
- Nếu rule evaluation bị chậm/gap, dashboard có thể thiếu điểm.
- Với query Instant gần “now”, recording sample cuối có thể cũ hơn raw expression chạy lúc đó.

Do vậy, B **không hoàn toàn tương đương từng giây** với A cho mọi timestamp nếu B đọc một series precomputed 30s và A tính tại chính timestamp truy vấn. Benchmark phải căn chỉnh timestamp với rule evaluation và chấp nhận/đo độ trễ dữ liệu.

### 12.3. Đo tổng chi phí chứ không chỉ dashboard latency

Giả sử:
- Trước: 120 dashboard queries/phút, mỗi query tiêu thụ 4 triệu logical samples.
- Sau: dashboard mỗi lần chỉ đọc 300 samples.
- Recording rule mới: chạy 2 lần/phút, mỗi lần 4 triệu samples.

Chí phí logical ước tính trước:

\[
120 \times 4\,000\,000 = 480\,000\,000\ \text{samples/phút}
\]

Sau:

\[
120 \times 300 + 2 \times 4\,000\,000
=8\,036\,000\ \text{samples/phút}
\]

Giảm rất lớn trong **ví dụ giả định** nếu rule được chia sẻ. Nhưng nếu dashboard chỉ chạy một lần/ngày, materialization có thể **tăng** tổng chi phí. Cần đo lưu lượng query thực bằng log trước khi đề xuất recording rule.

### 12.4. Khi không nên tạo recording rule

Tránh tạo rule chỉ vì:
- Một query ad hoc chạy rất hiếm.
- Expression chỉ là `metric / (1024^3)` để đổi đơn vị, Grafana unit conversion có thể đủ.
- Output labelset quá nhiều do `route`, `pod`, `user_id`.
- Không có owner/retention/cost budget cho series mới.
- Expression không ổn định theo yêu cầu dashboard time range hoặc dynamic variables.

### 12.5. Đọc query log của rule group sau khi triển khai

Tìm entries có:

```json
{
  "ruleGroup": {
    "file": "checkout-recording.yml",
    "name": "checkout-query-optimization"
  }
}
```

Đo `evalTotalTime` và tần suất trước/sau, đồng thời theo dõi `prometheus_rule_group_iterations_missed_total`. Cần kiểm tra **hai tổng chi phí**: giảm requests từ dashboards **và** tăng rule evaluations/recorded series.

## 13. Ca tối ưu C — Step, cửa sổ rate và query range

### 13.1. Kéo dài step chỉ là tối ưu nếu chịu được giảm độ phân giải

Một Time series dashboard xem 7 ngày với `step=15s` thực hiện:

\[
7 \times 24 \times 3600 / 15 + 1 = 40\,321\ \text{steps}
\]

Nếu dùng `step=5m`:

\[
7 \times 24 \times 3600 / 300 + 1 = 2\,017\ \text{steps}
\]

Giảm số evaluation times gần 20 lần, nhưng **mất khả năng nhìn biến động ngắn dưới nhiều phút**. Với dashboard overview xu hướng tuần, có thể chấp nhận. Với incident latency 30 giây, không thể lấy cùng đồ thị thưa để điều tra.

### 13.2. `$__interval` không thay `$__rate_interval`

Trong Grafana, `$__interval` phụ thuộc time range và pixel width. `$__rate_interval` được thiết kế cho `rate`/`increase`; theo docs công thức:

```text
max($__interval + scrape_interval, 4 * scrape_interval)
```

Nó phụ thuộc dữ liệu `scrape_interval` lấy từ Min step query hoặc datasource config. Nếu thực tế scrape 60s nhưng Grafana khai báo 15s, `rate` có thể thiếu samples.

**Benchmark phải dùng query sau khi Grafana đã interpolate variables**, ví dụ literal `[5m]` trong request thực, không so một dòng chứa `$__rate_interval` với một dòng raw PromQL khác.

### 13.3. Window thay đổi có thể thay ý nghĩa thống kê

```promql
rate(http_requests_total[1m])

rate(http_requests_total[5m])

rate(http_requests_total[1h])
```

Ba biểu thức trả requests/s nhưng smoothing khác nhau. Một query 1 giờ có thể nhìn “mượt” hơn, query nhanh hơn hoặc chậm hơn tùy steps/samples, nhưng **không cùng tín hiệu** với 1 phút. Khi chọn range, xem:
- Scrape interval, sample density, missed scrapes.
- Mức burst cần quan sát.
- Alert `for`/SLO windows.
- Khả năng so với logs/traces.

Một phép đổi `[1m]` sang `[5m]` là thay thiết kế thời gian, không được ghi “100% semantic equivalent”.

### 13.4. Both/Instant/Range trong Grafana

Một Table hiện trạng cần **Instant** có thể không cần Range query. Một Time series lịch sử cần **Range**, không nhất thiết cần Both. Nếu Grafana Prometheus editor đang Type=Both, có thể có **hai HTTP requests** cho cùng biểu thức, tăng tải.

Khi phân tích query log, nhìn `httpRequest.path` và `params.start/end/step`:
- `/api/v1/query`: snapshot Instant.
- `/api/v1/query_range`: lịch sử Range.
- Nếu cùng panel có cả hai, xác minh cần cả snapshot và trend hay không.

**Đổi Both sang Range/Instant** khi panel không dùng cả hai là tối ưu giảm số query **không phải rewrite PromQL**; vẫn cần kiểm tra panel biểu diễn giá trị đúng.

### 13.5. Query limit không phải tối ưu thật

Đặt `limit=100` trong API có thể giới hạn **số series output**, nhưng **không** tự làm engine bỏ qua toàn bộ computation cần thiết để tính expression. Nếu trước có 5.000 series output mà sau chỉ có 100, semantic diff FAIL trừ khi business scope đã cho phép.

Nếu query bị lỗi `too many samples`, tăng `--query.max-samples` có thể ngăn lỗi nhưng làm tăng memory pressure. Đó là thay guardrail, không phải giảm cost.

## 14. Ca tối ưu D — Histogram p95 và các phép join

### 14.1. Classic histogram: thứ tự tổng hợp bắt buộc

Đúng:

```promql
histogram_quantile(
  0.95,
  sum by (service,route,le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Đây là p95 ước tính từ **bucket rates đã gộp**. Nếu chỉ cần cấp service, có thể bỏ `route` khỏi `by`, nhưng đầu ra **mất từng route**. Điều đó có thể giảm output cardinality và cost hậu xử lý nhưng **đổi câu hỏi nghiệp vụ**.

Sai ngữ nghĩa:

```promql
avg by (service) (
  histogram_quantile(
    0.95,
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Nó tính trung bình các quantiles per-series, không phải quantile của tất cả observations.

### 14.2. Native histogram có sample type riêng

Nếu metric chứa native histogram Counter samples, công thức có thể là:

```promql
histogram_quantile(
  0.95,
  sum by (service,route) (
    rate(http_request_duration_seconds[5m])
  )
)
```

Không dùng `le` như classic histogram vì native histogram chứa buckets trong sample. Trong quá trình migration, mixed float/native histogram samples có thể khiến `rate` bỏ phần tử với warning. Query “nhanh vì thiếu series” là regression, không phải tối ưu.

### 14.3. Vector matching many-to-one là nguồn lỗi và cost

Ví dụ tỷ lệ container memory usage/limit:

```promql
container_memory_working_set_bytes
/
on(cluster,namespace,pod,container)
kube_pod_container_resource_limits{
  resource="memory",
  unit="byte"
}
```

Đây là công thức **phụ thuộc metric names/labels thực tế** và giả định RHS có một series duy nhất cho mỗi bộ khóa. Không thêm `group_left` tự động nếu xảy ra many-to-many; cần kiểm tra uniqueness, lọc labels và cùng identity.

Tối ưu sai `on(pod)` có thể match nhầm pods trùng tên giữa namespaces/clusters. Một query trả ít lỗi hơn sau khi bỏ khóa namespace không đồng nghĩa đúng hơn.

### 14.4. Điều tra cardinality của RHS/LHS

```promql
count by (cluster,namespace,pod,container) (
  container_memory_working_set_bytes
)

count by (cluster,namespace,pod,container) (
  kube_pod_container_resource_limits{
    resource="memory",unit="byte"
  }
)
```

Nếu có nhiều series theo cùng khóa, xác định thừa labels/containers hoặc duplicate scrape. Không “chữa” bằng `max by(...)` nếu không hiểu semantics; có thể giấu lỗi nguồn dữ liệu.

## 15. Khi chậm không nằm trong PromQL

### 15.1. Dấu hiệu từ log và Stats

| Hiện tượng | Dấu hiệu | Nơi kiểm tra |
| --- | --- | --- |
| Query nặng thật | `evalTotalTime` cao, samples/series cao | Query log + `stats=all` |
| Queue saturation | `execQueueTime` cao, `prometheus_engine_queries` cao | Engine metrics, concurrency |
| Network/proxy | Engine nhanh nhưng client wall time cao | Gateway/proxy/Grafana logs |
| Serialization/large response | Output nhiều series/points, response lớn | HTTP response size + inspector |
| TSDB I/O contention | Query latency cao khi disk busy/compaction | Disk metrics, Head/TSDB logs |
| Remote read bottleneck | Query chờ remote backend, cache miss | Thanos/Mimir/remote backend telemetry |
| Grafana transformations | Query API nhanh, browser render chậm | Inspector Stats/Data/Transformations |
| Rule engine | `ruleGroup` hot trong logs, skipped evaluations | Rule group metrics/rules UI |
| API error/limits | HTTP 422/503, `errorType`/`warnings` | API response và server logs |

### 15.2. HA, federation và caching

Một query qua Thanos/Mimir có thể được xử lý bởi nhiều components, remote object storage, query frontend và caches. **Query log của một Prometheus replica không có toàn bộ đường đi** của request nếu query đến nơi khác.

Trước khi áp dụng một kết luận A/B:
- Đối chiếu backend URL/datasource và tenant.
- Kiểm tra dedup HA replicas, federation, remote read và cache.
- Ghi cold/warm cache và thông số frontend query splitting/downsampling nếu dùng.
- Không dùng kết quả nhanh từ backend cache để khẳng định PromQL đã giảm sample cost trong Prometheus local.

### 15.3. Vấn đề ingest/TSDB có thể khiến query chậm

Query sử dụng Head và completed blocks; cardinality/churn tăng đột biến có thể tạo áp lực memory, index và WAL. Compaction nền dùng I/O cùng hệ, remote read cũng có thể cạnh tranh bandwidth.

Quan sát `prometheus_tsdb_head_series`, ingestion rate, disk latency, CPU/RSS và compaction metrics cùng timestamp query log. Nhưng **tương quan không đủ chứng minh nguyên nhân**, cần test hoặc loại trừ biến gây nhiễu.

### 15.4. Đừng đổ toàn bộ lỗi cho Grafana

Một panel có 10 transformations có thể render chậm dù query nhẹ; ngược lại, một backend query-range trả data chậm dù Grafana chỉ hiển thị Table. Dùng Grafana **Inspect → Query/Stats/Data** để thấy raw requests và dữ liệu trước/hoặc sau transformations theo chế độ Inspector.

Chẩn đoán nên tách:
1. Query backend latency/cost.
2. Network/gateway/proxy.
3. Grafana datasource processing.
4. Browser transformations/rendering.

Chỉ tối ưu từng lớp khi có bằng chứng lớp đó thực sự chiếm phần lớn độ trễ.

## 16. Case study A/B hoàn chỉnh: dashboard HTTP requests/s chậm

### 16.1. Bối cảnh và mục tiêu

Đội trực cho biết dashboard “Checkout throughput — prod-a” tải chậm trong thời gian cao điểm. Panel cần:
- Xem requests/s theo `service` trong cluster `prod-a`/namespace `payments`.
- Time picker: **Last 6 hours**.
- `step=30s`.
- Tính tốc độ trung bình bằng `rate[5m]`.
- Không cần tách route, instance, method hay HTTP status.
- Không được bỏ series của service checkout khi target đang healthy.

**Truy vấn A (cũ) được tìm trong query log:**

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Đây là một biểu thức hợp lệ, nhưng nó đọc **mọi cluster/namespace/service** trong metric và gộp cả các cluster có tên service giống nhau.

**Truy vấn B (đề xuất):**

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster="prod-a",
    namespace="payments",
    service="checkout"
  }[5m])
)
```

### 16.2. Phân loại chính xác thay đổi

**A và B không tương đương tuyệt đối**: A tổng hợp toàn bộ services theo `service`, trong khi B chỉ lấy prod-a/payments/checkout và giữ thêm cluster/namespace. Do đó đây là **sửa scope theo yêu cầu dashboard**, không phải micro-optimization của cùng một biểu thức.

Để đo công bằng hai query tính cùng yêu cầu, tạo một **baseline A'** với cùng selector/scope nhưng giữ các thành phần mà người viết muốn đánh giá:

```promql
sum by (cluster, namespace, service) (
  rate(http_requests_total{
    cluster=~"prod-a",
    namespace=~"payments",
    service=~"checkout"
  }[5m])
)
```

`A'` và B có phạm vi/labels dự kiến giống nhau, nhưng regex anchored patterns và equality không được mặc định sẽ cho cùng workload/hiệu năng trong mọi TSDB. Đo và semantic diff mới cho phép kết luận. Nếu metric labels có giá trị chứa ký tự bất thường hoặc hệ thay đổi naming, cần test selectors thực tế.

**Hai kết luận cần tách riêng:**
- So **A với B**: có lợi về performance nhưng đồng thời sửa logic/phạm vi panel.
- So **A' với B**: có thể đánh giá tác động cụ thể của matcher/query form trong scope tương đương.

### 16.3. Tạo baseline

Ghi:

```text
Backend: prometheus-staging-main, version/pod pinned
Dataset: snapshot/retention có dữ liệu 6h đó
Start: 2026-12-05T00:00:00Z
End: 2026-12-05T06:00:00Z
Step: 30s
Window: [5m]
Expected output labels: cluster,namespace,service
Expected unit: requests/s
Scrape interval: 15s
Scenario: warm cache, controlled load
Runs: 30 A' and 30 B, alternating
```

Cần xác minh backend có thể query được timestamp nêu trên; nếu dữ liệu staging không còn retention đó, chọn một khoảng **có dữ liệu** và lưu lại timestamps thực.

### 16.4. Đo HTTP API với stats

Truy vấn A':

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (cluster,namespace,service) (rate(http_requests_total{cluster=~"prod-a",namespace=~"payments",service=~"checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-05T00:00:00Z' \
  --data-urlencode 'end=2026-12-05T06:00:00Z' \
  --data-urlencode 'step=30s' \
  --data-urlencode 'stats=all'
```

Truy vấn B:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by (cluster,namespace,service) (rate(http_requests_total{cluster="prod-a",namespace="payments",service="checkout"}[5m]))' \
  --data-urlencode 'start=2026-12-05T00:00:00Z' \
  --data-urlencode 'end=2026-12-05T06:00:00Z' \
  --data-urlencode 'step=30s' \
  --data-urlencode 'stats=all'
```

Các câu lệnh trên là ví dụ gọi API **read-only**. Chúng không chạy trong nhiệm vụ soạn bài. Với production, cần xác nhận quyền, giới hạn thời gian và mức tải phù hợp.

### 16.5. Bảng kết quả minh họa

Giả định đã đo đúng điều kiện (không phải dữ liệu thực tế):

| Chỉ số | A' regex exact | B equality | Cách hiểu |
| --- | ---: | ---: | --- |
| Runs | 30 | 30 | Số lần đủ để so sơ bộ |
| Engine median | 180ms | 167ms | B cải thiện ~7,2% |
| Engine p95 | 330ms | 290ms | Tail giảm |
| Queue median | 11ms | 12ms | B không cải thiện queue |
| `seriesTouched` | 5.200 | 5.200 | Match cùng số series |
| `samplesRead` | 25.000 | 25.000 | Không giảm samples |
| Result labelsets | 1 | 1 | Bảng cần so chi tiết |
| Data equivalence | PASS | PASS | Tất cả timestamps/values so khớp |

Ví dụ trên cho thấy một cải thiện nhỏ có thể đến từ query form/index/normalization hoặc nhiễu đo; vì seriesTouched/samplesRead giống nhau, **chưa có bằng chứng B giảm khối lượng samples**. Nên lặp lại dưới tải thật hoặc dùng kết quả như tối ưu dễ đọc, không hứa giảm 50% CPU.

Nếu kết quả **A vs B** cho 3 giây xuống 200 ms, nguyên nhân chính có thể đơn giản là A đã đọc nhiều dữ liệu ngoài phạm vi. Đó là một **sửa dashboard scope có giá trị lớn**, nhưng không được báo số liệu như speedup của hai queries tương đương nghiệp vụ.

### 16.6. Quy trình phê duyệt

1. Owner xác nhận dashboard **chỉ** cần prod-a/payments/checkout.
2. Test A' và B tương đương; test A và B khác như mong đợi để ghi scope correction.
3. Cập nhật legend mới chứa cluster/namespace khi cần.
4. So Query inspector query đã interpolate; kiểm tra dashboard All/multi-value không vô tình mở scope.
5. Chạy cùng bước/độ phân giải và data retention.
6. Kiểm tra traffic và 5xx baseline bằng nguồn độc lập như ingress logs trong cùng thời gian.
7. Theo dõi query latency/error/output sau rollout.
8. Có rollback nếu dashboard khác phụ thuộc kết quả A toàn hệ thống.

### 16.7. Kết luận case study

Nếu B nhanh hơn nhiều vì chỉ đo một cluster theo yêu cầu, báo:
- **Correctness:** sửa phạm vi sai ở dashboard.
- **Performance:** giảm workload và latency cho panel prod-a.
- **Tradeoff:** không còn kết quả all clusters trong panel này.
- **Evidence:** query log/API stats/semantic diff và đối chứng logs.
- **Rollout:** cập nhật dashboard, kiểm tra affected links và người nhận.

**Không** báo “tối ưu PromQL không thay đổi dữ liệu” cho trường hợp này.

## 17. Lab thực hành an toàn: đọc log và đo với API

Lab có hai lớp:
- **A — Không cần thay cấu hình:** dùng Prometheus API có quyền read-only và `stats=all`.
- **B — Có query log:** chỉ tiến hành trên staging đã được phép bật logging hoặc log có sẵn; không tự bật trên production.

### 17.1. Điều kiện chuẩn bị

- Có Prometheus server mode hoặc backend tương thích; biết version và base URL.
- Có quyền read-only query API; bật query log là một quyền riêng.
- Cố định namespace/backend/tenant/source metrics.
- Chọn time range có dữ liệu trong retention, không chọn timestamp trống.
- Hạn chế số requests để không tạo load test ngoài ý muốn.
- Nếu đọc query log, xác nhận filesystem permission, retention, rotation và cách redaction.

### 17.2. Lab A1 — Instant query hằng số làm control

```promql
vector(5)
```

Gọi:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(5)' \
  --data-urlencode 'time=2026-12-05T00:00:00Z' \
  --data-urlencode 'stats=all'
```

**Dự kiến:** `status=success`, `resultType=vector`, một sample float value `"5"`. Query không đọc time series từ TSDB như selector `up`; nó vẫn đi qua query engine và có overhead parse/eval.

Kết quả API thực phụ thuộc version. Nếu response có `samples.totalQueryableSamples=0` hoặc các fields sample không xuất hiện, đó không tự là lỗi; giá trị 5 không lấy từ TSDB.

### 17.3. Lab A2 — Range query hằng số

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=vector(5)' \
  --data-urlencode 'start=2026-12-05T00:00:00Z' \
  --data-urlencode 'end=2026-12-05T00:05:00Z' \
  --data-urlencode 'step=1m' \
  --data-urlencode 'stats=all'
```

**Dự kiến:** `resultType=matrix`, một series có sáu timestamps (00:00 đến 00:05, gồm cả hai đầu) và value 5 tại mỗi timestamp. Lưu ý nó không chứng minh có sáu samples `vector(5)` được lưu trong TSDB.

**Đối chứng:** Lần A1 và A2 không phải hai biến thể cùng workload; chúng minh họa sự khác nhau Instant và Range.

### 17.4. Lab A3 — Query real metric ở hai phạm vi

Nếu server scrape chính nó:

```promql
up

count(up)

sum by (job) (up)

count_over_time(up[5m])
```

Đo `stats=all` lần lượt trên **cùng evaluation timestamp** và ghi:
- Query nào có input series?
- `count` có trả ít result series hơn `up` không?
- Sample cost có giảm tương ứng output count không?
- Cửa sổ `count_over_time(up[5m])` đọc bao nhiêu samples?

**Kết quả quan trọng:** `count(up)` có thể trả một con số nhưng phải xem nhiều series đầu vào; output nhỏ không đồng nghĩa query không đọc series.

### 17.5. Lab B1 — Kiểm tra query log đã bật

```promql
prometheus_engine_query_log_enabled

increase(prometheus_engine_query_log_failures_total[15m])
```

Nếu log không được bật, **không yêu cầu chỉnh config chỉ để hoàn thành lab**; phần này có thể ghi NOT_APPLICABLE. Nếu log đã bật hợp lệ:
- Chạy một query đơn giản như `vector(5)`.
- Đọc một dòng JSON mới trong query log trên staging.
- Xác định `params.query`, `ts`, `stats.timings`, `httpRequest.path`.
- Kiểm tra `clientIP` có thể là reverse proxy hay không.

### 17.6. Lab B2 — Phân biệt query HTTP và rule group

Nếu log có các mẫu từ recording rules:
1. Chọn một dòng với `httpRequest`.
2. Chọn một dòng với `ruleGroup`.
3. So tên source, số lần xuất hiện trong 5 phút và median `evalTotalTime`.
4. Nếu muốn truy vết Grafana caller, ghép bằng request logs đã được phép, **không đoán từ IP của proxy**.
5. Ghi nhận query log không phải access log đầy đủ và có thể vắng query đã được cache ở tầng khác.

Nếu staging chưa có rule group, không thêm recording rule mới chỉ để “có đủ mọi trường”; dùng JSON minh họa trong bài và ghi NOT_APPLICABLE.

### 17.7. Lab A4 — Benchmark A/B không thay semantic scope

Chọn hai biểu thức được kỳ vọng tương đương:

```promql
# A: regex anchored chọn đúng một job.
sum by (job) (up{job=~"prometheus"})

# B: equality chọn đúng một job.
sum by (job) (up{job="prometheus"})
```

Với PromQL regex match toàn label value theo semantics anchored, A và B thường có cùng labelsets/value; xác minh bằng API ở đúng `time`, đặc biệt nếu job `prometheus` không tồn tại trong server. Nếu selector rỗng ở cả hai, **không** được coi benchmark hữu ích; chọn job thực có dữ liệu.

Chạy xen kẽ và đo 10–30 lần trong staging. Vì query nhỏ, chênh lệch có thể nằm trong noise/HTTP overhead. Đây là bài lab về **quy trình** nhiều hơn là tối ưu lớn.

### 17.8. Lab A5 — Tạo bảng kết quả

Mẫu điền:

```text
Experiment ID:
Prometheus version/backend:
Query A:
Query B:
Timestamp/range/step:
Number of runs:
Source metrics and label scope:
Warm/cold cache:
A median/p95 client:
B median/p95 client:
A median/p95 engine eval:
B median/p95 engine eval:
A/B queue median:
A/B totalQueryableSamples:
A/B samplesRead:
A/B peakSamples:
A/B output series:
A/B labels/timestamps/values:
Warnings/infos:
Timeouts/errors:
Correctness verdict:
Performance verdict:
Decision: PASS / NO_CLEAR_GAIN / NEEDS_FIX / INSUFFICIENT_DATA
```

**Không điền các ô bằng 0 khi thống kê không được server hỗ trợ**; ghi N/A kèm version. Đừng tự tuyên bố bài lab đã chạy chỉ vì đã có ví dụ lệnh.

### 17.9. Lab A6 — Query inspector của Grafana

Nếu có Grafana nối datasource:
1. Mở panel đang chậm → Inspect/Query inspector.
2. Ở **Query**, đọc PromQL **đã nội suy** `$service`/`$__rate_interval`, time range, step, Type Instant/Range/Both.
3. Ở **Stats**, xem request timing, số queries và response size/rows.
4. Ở **Data**, kiểm tra raw result, labels, null và transformations.
5. So raw request với query log cùng backend; nếu thấy hai requests Instant+Range, xem Type=Both có cần thiết không.
6. Ghi panel ID, datasource UID và time picker để người khác tái lập.

**Lưu ý:** UI panels/tabs khác nhau theo Grafana version; không suy query được cache chỉ vì không thấy một dòng log trên Prometheus khác backend.

## 18. Runbook: truy vấn chậm, đọc log và quyết định thay đổi

### 18.1. Sơ đồ chẩn đoán có thứ tự

```mermaid
flowchart TD
  A["Có báo cáo dashboard/query chậm"] --> B["Xác nhận backend, query, time, step"]
  B --> C{"API có trả success?"}
  C -->|Không| D["HTTP status, timeout, auth, limits, errors"]
  C -->|Có| E["Đọc query log + stats=all"]
  E --> F{"eval cao hay queue cao?"}
  F -->|Queue cao| G["Kiểm tra concurrency, dashboard fanout, rule groups"]
  F -->|Eval cao| H["Selectors, seriesTouched, samplesRead, TSDB/I/O"]
  F -->|Engine thấp| I["Network/proxy, response size, Grafana render"]
  G --> J["Thiết kế can thiệp có kiểm soát"]
  H --> J
  I --> J
  J --> K["Benchmark matched A/B + semantic diff"]
  K --> L{"Correctness PASS và cải thiện lặp lại?"}
  L -->|Có| M["Canary rollout + giám sát + rollback ready"]
  L -->|Không| N["Không merge; điều tra tiếp / đổi giả thuyết"]
```

### 18.2. Bảng triệu chứng và nguyên nhân có thể

| Triệu chứng | Khả năng | Kiểm tra đầu tiên |
| --- | --- | --- |
| API chậm nhưng `evalTotalTime` thấp | Queue, serialization, proxy, network | `execQueueTime`, HTTP latency, Grafana Stats |
| `evalTotalTime` cao, samplesRead cao | Query quá rộng/dài, nhiều selectors | Labelsets, cardinality, start/end/step |
| `seriesTouched` cao nhưng output chỉ một sample | Aggregation sau khi đọc nhiều series | Raw `count` theo nhãn/TSDB cardinality |
| Query log không có dòng mới | Chưa bật, sai server, ghi log lỗi, backend cache | `query_log_enabled`, failures, path |
| Log chỉ có proxy IP | Reverse proxy/LB | HTTP access logs đúng tầng; không suy user |
| Query chậm vào lúc dashboard auto-refresh | Fanout nhiều panels/người dùng | Grafana Query inspector, tần suất và queue |
| Query chậm theo chu kỳ rule evaluation | Recording/alerting rules | `ruleGroup`, rule group interval/missed iterations |
| Range 30 ngày chậm nhưng Instant nhanh | Số evaluation steps và samples tăng | Start/end/step, totalQueryableSamples |
| API nhanh, biểu đồ vẫn chậm | Response lớn, Grafana transform/browser | Inspector Stats/Data/Transformations |
| B nhanh hơn A nhưng output ít series hơn | Selector sai/đổi scope/drop labels | Semantic diff labelsets và timestamps |
| B nhanh hơn nhưng nhiều `warnings`/`infos` | Invalid native histogram/mixed types | Raw API annotations, sample type |
| Sau tăng `--query.max-concurrency` RAM tăng | Nhiều queries chạy cùng lúc | Head memory, RSS, query queue, OOM |
| Tăng `max-samples` làm query không lỗi nữa | Guardrail thay đổi, chưa giảm work | Query stats và memory pressure |
| Tạo recording rule rồi Grafana nhanh | Work chuyển sang rule evaluation | Rule duration, missed intervals, storage growth |
| No data khi window ngắn | Không đủ hai Counter samples | `count_over_time` và scrape_interval |
| Query success nhưng `data.result=[]` | Selector không match/stale/missing | Raw metric/targets/labels |
| Query có NaN/Inf | Chia mẫu số 0 hoặc phép không xác định | Tách tử/mẫu và kiểm tra math |
| Lúc nhanh lúc chậm | Cache, load, compaction, remote backend | Paired runs, CPU/disk/network/queue |
| Log file phình lớn | Không rotate, query rate cao | Log rotation policy, permissions, disk quota |
| API `stats=all` thiếu per-step | Flag/version chưa hỗ trợ | Version, `promql-per-step-stats` |
| Query cost estimate chậm | `query-cost` tự duyệt index/sampling | Feature flag, overhead, cost-request timeout |

### 18.3. Quy trình 15 bước cho on-call

1. **Ghi yêu cầu:** panel/rule nào chậm, user impact và thời gian UTC.
2. **Định danh đúng backend:** Prometheus instance, Thanos/Mimir, tenant và data source Grafana.
3. **Chép exact query:** PromQL sau interpolation, request path, start/end/step/time, timeout/limit.
4. **Tách frontend và backend:** đo client wall time, Grafana Stats và query engine eval.
5. **Đọc query log nếu được bật:** xem `httpRequest` hay `ruleGroup`, `ts`, timing slices.
6. **Xác minh log health:** `query_log_enabled` và `query_log_failures_total`, disk quota.
7. **Chạy read-only API với `stats=all`:** đúng timestamp/scope, không tự tăng concurrency.
8. **Kiểm tra input/output:** `seriesTouched`, `samplesRead`, result series, warnings, errors.
9. **Điều tra label cardinality:** các labelsets/route/status/namespace làm query fanout.
10. **Đo queue/TSDB:** self-metrics, CPU/RSS, disk I/O, WAL/compaction khi cần.
11. **Lập một giả thuyết:** ví dụ selector quá rộng, step quá dày, duplicate panels, rule lặp.
12. **Chọn thay đổi nhỏ:** ghi rõ có đổi scope/window/resolution/units hay không.
13. **Benchmark A/B:** cùng dataset/time/backend/step/load, nhiều lần, xen kẽ.
14. **Semantic diff:** so raw JSON labels/timestamps/value, No data và alert behavior.
15. **Canary + rollback:** nếu đạt, rollout có giám sát; nếu không, không merge hoặc chuyển điều tra.

### 18.4. Khi nào cần ưu tiên khôi phục ổn định hơn benchmark?

Nếu Prometheus đang:
- OOM liên tục hoặc hết memory.
- Disk TSDB gần đầy và bắt đầu mất ingest.
- HTTP query timeout hàng loạt ảnh hưởng alert/rules.
- Compaction failure/reload errors hoặc I/O errors liên tục.
- SLO nghiêm trọng bị ảnh hưởng.

thì **không tự chạy 1000 query load test**. Ưu tiên giảm blast radius, áp dụng rate limiting/giảm các dashboards thừa theo quy trình cho phép, khôi phục ingest/alerting, và lưu bằng chứng cần thiết. Benchmark nặng nên làm trên staging hoặc bản sao sau khi môi trường ổn định.

### 18.5. Báo cáo postmortem một thay đổi thành công

```text
INCIDENT:
DATE_UTC:
OWNER:
PROMETHEUS_VERSION / BACKEND / TENANT:
QUERY_SOURCE: Grafana API / recording rule / alerting rule
QUERY_A:
QUERY_B:
EXACT_TIME_OR_START_END_STEP:
LOOKBACK_AND_RATE_WINDOW:
SCOPES_AND_OUTPUT_LABELS:
WARMUP / RUN_ORDER / NUMBER_OF_RUNS:
CLIENT_MEDIAN_AND_P95_A_B:
ENGINE_MEDIAN_AND_P95_A_B:
QUEUE_TIME_A_B:
SAMPLES_LOGICAL_A_B:
SAMPLES_READ_A_B:
SERIES_TOUCHED_A_B:
PEAK_SAMPLES_A_B:
OUTPUT_RESULT_COUNT_AND_CHECKSUM:
LABELSET_TIMESTAMP_VALUE_DIFF:
WARNINGS_INFOS:
ERROR_TIMEOUT_COUNTS:
RESOURCE_SIDE_EFFECTS:
ROLLBACK_PLAN:
DECISION:
```

Không lưu raw labels chứa thông tin người dùng hoặc access tokens trong ticket. Nếu cần mẫu raw để tái hiện, redaction và chia sẻ qua kho có phân quyền.

## 19. Bài tập tình huống có đáp án

Các số liệu bên dưới là **dữ liệu giả định** để rèn kỹ năng điều tra/benchmark; chúng không mô tả hệ thống thật.

### Bài 1 — Median nhanh nhưng tail chậm

Query A median 120 ms/p95 180 ms, B median 95 ms/p95 900 ms. Có nên rollout B?

**Đáp án:** Không thể quyết định chỉ vì median B tốt hơn. Tail latency B xấu đi đáng kể; cần xem số runs/errors, queue, cached vs cold, workload người dùng và mục tiêu SLO. Nếu p95 là tiêu chí bắt buộc, B chưa PASS.

### Bài 2 — Một dòng query log có `ts` lúc 15:00

`params.start` là 08:00, `params.end` là 09:00, `ts` là 15:00. Query đọc dữ liệu lúc nào?

**Đáp án:** Query **hoàn tất lúc 15:00**, nhưng các evaluation timestamps nằm trong 08:00–09:00. Không gọi `ts` là thời gian sample khi lập benchmark.

### Bài 3 — Cùng IP nhưng nhiều clients

Prometheus log có `clientIP="10.0.0.5"` cho 300 requests. Kết luận một người đã gửi 300 queries?

**Đáp án:** Không. Có thể đây là ingress/proxy/Grafana server chung; query log không tự đọc `X-Forwarded-For`. Cần ghép access log tầng proxy nếu được phép và có chính sách privacy.

### Bài 4 — `query_log_enabled=1` nhưng file trống

**Đáp án:** Kiểm tra đã có query nào đến **đúng engine instance** chưa, file path/container volume, permission, reload, metric `query_log_failures_total`, rotation/reopen và backend cache. Không chụp màn hình file trống rồi kết luận Prometheus không phục vụ queries.

### Bài 5 — `query_log_failures_total` tăng

**Đáp án:** Logging đang gặp lỗi, có thể do permissions, disk full, rotation hoặc path; cần xử lý vì query log có thể thiếu những requests quan trọng. Đây **không tự chứng minh query execution thất bại**; phân biệt query log errors với HTTP query errors.

### Bài 6 — `execQueueTime=2.5s`, `evalTotalTime=0.05s`

**Đáp án:** Bottleneck ban đầu nghiêng về **hàng đợi** hơn là một PromQL phức tạp. Điều tra concurrency, dashboard fanout, rule evaluations, load và resource pressure trước khi rewrite expression.

### Bài 7 — `evalTotalTime=3s` và `samplesRead` rất cao

**Đáp án:** Có cơ sở nghi chi phí engine/storage lớn; xem selectors, time window, step, seriesTouched, subqueries, TSDB/remote read và data cardinality. Nhưng không thể kết luận lỗi do disk nếu chưa kiểm tra I/O.

### Bài 8 — `totalQueryableSamples` lớn hơn `samplesRead`

**Đáp án:** Có thể bình thường: logical query samples đếm lại samples trong những cửa sổ chồng nhau, trong khi samplesRead đếm các điểm evaluator mới đọc theo semantics. Không dùng chênh lệch làm bằng chứng Prometheus “đọc thiếu dữ liệu”.

### Bài 9 — `seriesTouched=10.000` nhưng output chỉ một value

**Đáp án:** Aggregation như `sum(...)` có thể đọc nhiều series rồi tổng hợp thành một output. Số output rows không cho biết số series đã load.

### Bài 10 — Range 24h step 15s đổi thành step 1m

**Đáp án:** Số timestamps từ 5761 còn 1441, có thể giảm cost, nhưng có rủi ro mất spikes ngắn; **không phải semantic equivalent** nếu yêu cầu ban đầu cần phân giải 15 giây. Cần owner chấp thuận.

### Bài 11 — A timeout 5/30, B success 30/30

**Đáp án:** Báo success/timeout counts riêng; không loại timeout A để median được đẹp. Kiểm tra cùng timeout, backend, load và correctness B. Tỷ lệ thành công cải thiện cũng là một KPI quan trọng.

### Bài 12 — B có 15 series, A có 150

**Đáp án:** Chưa đủ điều kiện PASS. Kiểm tra B đã bỏ label/selector nào, mất cluster/route hay chỉ đang gộp đúng yêu cầu. Nếu hợp đồng output không đổi, đó là semantic regression.

### Bài 13 — Query nhanh vì `status` label sai

A chọn `code=~"5.."`, B chọn `status=~"5.."` trong môi trường chỉ có `code`.

**Đáp án:** B có thể nhanh vì vector rỗng. Semantic diff FAIL, không phải tối ưu.

### Bài 14 — Tổng rate được tính từ Counter đã sum

`rate((sum by(service)(http_requests_total))[5m:])` chạy nhanh hơn `sum by(service)(rate(http_requests_total[5m]))`.

**Đáp án:** Không chấp nhận nếu Counter reset giữa instances, vì bản sum-first có thể che reset. Phải giữ `rate` trước aggregation.

### Bài 15 — Classic histogram bỏ `le`

Query B bỏ `le` khi `sum by` và p95 trở thành NaN/No data.

**Đáp án:** B sai cấu trúc classic histogram, không phải tối ưu. Giữ `le` trước `histogram_quantile`, sau đó output có thể không còn `le`.

### Bài 16 — p95 service chuyển thành trung bình p95 Pods

**Đáp án:** Hai phép đo khác về thống kê, nhất là khi Pods nhận traffic không đều. Không chấp nhận dù B chạy nhanh hơn; giữ aggregation buckets đúng.

### Bài 17 — B được cache, A chưa warm

**Đáp án:** Thí nghiệm có bias cache. Dùng warm-up có kiểm soát, matched pairs/ABBA hoặc môi trường snapshot, ghi cold/warm scenarios. Không cần xóa cache shared production chỉ để thử.

### Bài 18 — B giảm latency client nhưng engine stats không đổi

**Đáp án:** Có thể thay đổi response size, network, Grafana transformations hoặc cache. Đây vẫn có thể là cải thiện trải nghiệm người dùng, nhưng **không được khẳng định engine tính ít samples** nếu stats không hỗ trợ.

### Bài 19 — `stats=all` không có per-step arrays

**Đáp án:** Phiên bản/backend có thể không hỗ trợ hoặc chưa bật `promql-per-step-stats`. Không điền 0 vào bảng; ghi N/A, version và dùng các thống kê tổng đang có.

### Bài 20 — Bật `cost=true` làm thời gian query tăng

**Đáp án:** Có thể vì ước lượng query-cost tự duyệt index/sample density, chiếm concurrency slot và tính vào timeout. Không đo A không cost với B có cost rồi kết luận PromQL B chậm hơn; giữ cùng request options.

### Bài 21 — Sau recording rule dashboard nhanh gấp 10

**Đáp án:** Cần đo thêm rule evaluation CPU/I/O, số series mới, storage/retention, delay của recorded sample và missed rule group iterations. Đó là **chuyển nơi tính toán**, không mặc nhiên giảm tổng cost.

### Bài 22 — Prometheus query log không chứa query mà Grafana vẫn trả data

**Đáp án:** Có thể Grafana đang dùng một Prometheus replica khác, Thanos/Mimir, proxy cache hoặc datasource UID khác. Kiểm tra request path/target backend và query inspector trước khi kết luận query log bị lỗi.

### Bài 23 — Giảm `max-samples` là tối ưu?

**Đáp án:** Không. Đó là giới hạn bảo vệ/có thể làm queries thất bại sớm, không giảm chi phí cho truy vấn thành công theo cùng semantics. Cần sửa workload thật hoặc chấp nhận query bị từ chối theo chính sách.

### Bài 24 — Khi nào ghi PASS?

B nhanh hơn A 60% median và 40% p95 nhưng không ai so labels, timestamps, data types hoặc API warnings.

**Đáp án:** **Chưa PASS.** Ghi `INSUFFICIENT_DATA` về tính đúng; chạy semantic diff và kiểm tra source scope, Counter reset, missing data/NaN, histogram types. Benchmark thành công chỉ khi cả **correctness** và **performance** đạt.

## 20. Checklist nghiệm thu trước khi triển khai tối ưu

- [ ] Đã xác định đúng câu hỏi nghiệp vụ mà query đang giải quyết.
- [ ] Biết query phát ra từ Grafana/HTTP API hay recording/alerting rule.
- [ ] Biết Prometheus instance/backend/tenant, version và feature flags.
- [ ] Có exact PromQL **sau khi Grafana interpolate variables**.
- [ ] Đã ghi query mode Instant/Range/Both và `time` hoặc `start/end/step` cụ thể.
- [ ] Cùng nguồn metric, label scope, scrape interval và lookback delta trước/sau.
- [ ] Biết metric TYPE: Counter, Gauge, classic histogram hay native histogram.
- [ ] Query log chỉ bật khi có quyền và có kế hoạch rotation/retention/disable.
- [ ] File query log có permission phù hợp, không nằm trên volume sắp đầy.
- [ ] Đã xác nhận `prometheus_engine_query_log_enabled` và failure counter.
- [ ] Khi đọc log đã phân biệt `params`, `stats.timings`, `ts` và `httpRequest`/`ruleGroup`.
- [ ] Không coi `clientIP` là danh tính người dùng khi có proxy.
- [ ] Không lộ query text/labels chứa thông tin nội bộ hoặc dữ liệu nhạy cảm.
- [ ] Đã phân biệt engine eval, queue time, HTTP duration, client wall time và Grafana rendering.
- [ ] Có `stats=all` khi hỗ trợ, kiểm tra `totalQueryableSamples`, `samplesRead`, `seriesTouched`, `peakSamples`.
- [ ] Không coi `totalQueryableSamples` là số mẫu trả về hoặc physical reads.
- [ ] Các stats vắng mặt được ghi N/A, không coi là 0.
- [ ] Nếu dùng per-step stats hoặc `query-cost`, ghi feature flag/overhead/version rõ.
- [ ] Đã theo dõi self-metrics query engine, queue, HTTP và rule group khi phù hợp.
- [ ] Đã ghi số lần chạy, warm-up, randomized/paired order và trạng thái cache.
- [ ] Đã đo **median/p95**, không chỉ một lần chạy hoặc average.
- [ ] Đã báo timeout/error counts, không bỏ requests thất bại khỏi kết luận.
- [ ] Đã tính speedup/reduction theo công thức và giữ số trước/sau tuyệt đối.
- [ ] Có semantic diff labels/timestamps/values/units trên data có thật.
- [ ] Không dùng B ít rows hơn để tự kết luận tối ưu thành công.
- [ ] Đã phân biệt zero, No data, stale, NaN/Inf và warnings/infos.
- [ ] Counter `rate` trước `sum`; không che reset của từng series.
- [ ] Classic histogram giữ `le`; native histogram có sample type đúng.
- [ ] Không thay p95 toàn service bằng trung bình p95 Pods.
- [ ] Nếu scope/filter thay đổi, owner đã chấp thuận **thay đổi hành vi**.
- [ ] Nếu step/window thay đổi, có đánh giá mức mất độ phân giải và tác động SLO.
- [ ] Nếu giảm `Both` hoặc số panels, đã kiểm tra Type/Format và hiển thị Grafana.
- [ ] Nếu dùng recording rule, đã đo query load chuyển sang rule group và series storage mới.
- [ ] Không tăng query concurrency/max-samples/timeout rồi ghi “đã tối ưu”.
- [ ] Nếu latency không đến từ engine, đã chuyển điều tra đúng proxy/Grafana/TSDB/backend.
- [ ] Có kế hoạch canary, theo dõi sau rollout và rollback.
- [ ] Có một báo cáo PASS / NO_CLEAR_GAIN / NEEDS_FIX / INSUFFICIENT_DATA với bằng chứng.
- [ ] Không tuyên bố hoàn tất nếu chỉ sửa query mà chưa xác minh dữ liệu và hiệu năng.

## 21. Tài liệu tham khảo chính thức

- [Prometheus — Using the query log](https://prometheus.io/docs/guides/query-log/): `global.query_log_file`, reload, `query_log_enabled`, JSONL `params`/`stats`/`httpRequest`/`ruleGroup`, rotation.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `stats=all`, timings, samplesRead, seriesTouched, peakSamples và query-cost.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): `promql-per-step-stats` và `query-cost` khi được hỗ trợ.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `global.query_log_file`, query-cost limits, evaluation interval và reload.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--query.max-concurrency`, `--query.max-samples`, `--query.timeout` và giới hạn vận hành.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector, lookback, time/offset và staleness.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation `by/without`, vector matching và các phép so sánh.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `count_over_time` và sample type limitations.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precompute biểu thức, rule group intervals và missed evaluations.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): test các biểu thức ghi/chạy rule, so output khi thay đổi logic.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): labels, cardinality, units và tránh IDs động.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histogram quantile và điều kiện aggregation buckets.
- [Grafana — Panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/): Query/Stats/Data tabs, raw request, timings và transformations.
- [Grafana — Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/): request/response data, Stats và CSV.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): Type Instant/Range/Both, Format, step và cách debug query.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): `$__rate_interval`, `$__interval`, macro resolution, multi-value regex.
- [Grafana — Prometheus troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): No data, intervals, time range và query performance.
