# honor_labels và việc giữ danh tính dữ liệu của nguồn

## 1. Vấn đề: số liệu vẫn có, nhưng `job` và `instance` đã đổi tên

Một nền tảng metrics có hai lớp Prometheus:

- Prometheus **nguồn** tại cụm ứng dụng scrape service checkout.
- Prometheus **tổng hợp** scrape endpoint `/federate` của nguồn để dựng dashboard đa cụm.

Trên nguồn, một time series có identity:

~~~text
checkout_requests_total{
  job="checkout-api",
  instance="api-a:8000",
  region="east",
  status="200"
} 5100
~~~

Nhưng người vận hành truy vấn Prometheus tổng hợp lại thấy:

~~~text
checkout_requests_total{
  job="federate-east",
  instance="source-east:9090",
  exported_job="checkout-api",
  exported_instance="api-a:8000",
  region="east",
  status="200"
} 5100
~~~

Giá trị Counter vẫn xuất hiện, song ý nghĩa nhãn `job` và `instance` không còn chỉ ứng dụng checkout: chúng trỏ tới **target Prometheus nguồn mà aggregator vừa scrape**. Query cũ:

~~~promql
sum by (job) (rate(checkout_requests_total{job="checkout-api"}[5m]))
~~~

có thể trả **vector rỗng** ở aggregator, dù dữ liệu không biến mất. Một lựa chọn cấu hình quan trọng để giải quyết xung đột nhãn trong **federation** là:

~~~yaml
honor_labels: true
~~~

Nó bảo vệ các label values do Prometheus nguồn cung cấp khi trùng với labels mà Prometheus tổng hợp định gán. Nhưng nếu dùng sai, thiếu namespace nguồn hoặc trộn các replicas, hệ thống vẫn có thể gặp **đếm đôi, series conflicts, nhầm môi trường hoặc mất dữ liệu cần cho SLO**.

Đây là bài thuộc chương **Federation**, trong module `OBSERVABILITY_METRICS_PROMETHEUS`. Phạm vi bao gồm vận hành Prometheus từ time series, scrape, discovery và relabeling đến PromQL, thiết kế labels, recording/alerting rules, TSDB, Grafana, hiệu năng và cardinality. Bài tập trung vào một vấn đề xuyên suốt: **danh tính của dữ liệu khi đi qua lớp thu thập thứ hai**.

**Mục tiêu:** Sau bài, bạn có thể:

1. Giải thích cách Prometheus federation dùng `/federate` và `match[]`.
2. Phân biệt series labels, labels của **federation target** và `external_labels` của nguồn.
3. Dự đoán kết quả label collision khi `honor_labels: true` hoặc `false`.
4. Hiểu `exported_job`/`exported_instance` và không nhầm chúng với một job khác.
5. Giữ source identity nhất quán qua nhiều cụm, phục vụ PromQL và alerts.
6. Phân biệt honor_labels với `honor_timestamps`, `relabel_configs` và `metric_relabel_configs`.
7. Nhận biết giới hạn federation: không tự dedup HA replicas, không backfill lịch sử và không thay long-term storage.
8. Thực hành bằng Docker Compose gồm nguồn và hai aggregators có cấu hình khác nhau.
9. Viết truy vấn kiểm tra nhãn trước/sau, xử lý No data/duplicate series/cardinality.
10. Thiết kế checklist rollout federation có kiểm soát.

## 2. Nhắc lại: identity của một time series là gì?

Prometheus định danh một time series bằng **tên metric** và **toàn bộ tập label pairs** của nó. Ví dụ:

~~~text
checkout_requests_total{job="checkout-api",instance="api-a:8000",status="200"}
checkout_requests_total{job="checkout-api",instance="api-b:8000",status="200"}
checkout_requests_total{job="checkout-api",instance="api-a:8000",status="500"}
~~~

Đây là **ba series riêng biệt**. Samples bên trong mỗi series là những cặp:

\[
(t_i,\ v_i).
\]

Nếu thêm, bỏ hoặc đổi một label, identity có thể thay đổi dù metric name và giá trị sample không đổi. Vì vậy `job`, `instance`, `cluster` và `region` là **dữ liệu ngữ nghĩa**, không chỉ các chuỗi trang trí trên dashboard.

### 2.1. `job` và `instance` thông thường đến từ đâu?

Trong scrape config:

~~~yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          environment: prod
~~~

Khi scrape, Prometheus thường gắn:

- `job="checkout-api"` từ `job_name` nếu không bị relabel thay đổi.
- `instance="api-a:8000"` hoặc `"api-b:8000"` từ target address nếu không bị relabel thay đổi.
- `environment="prod"` từ labels của target.

Metric name + những labels cuối cùng sau xử lý quyết định time series được lưu. Nếu exporter tự xuất label `job`, `instance` hay `environment` trùng với target labels, sẽ có quy tắc **xử lý xung đột**. Quy tắc ấy cũng áp dụng khi aggregator scrape `/federate`, nhưng tại đây exporter là **một Prometheus khác** nên hậu quả có thể rộng hơn.

### 2.2. Ba nguồn nhãn trong federation

Hãy phân biệt:

| Nguồn nhãn | Ví dụ | Được tạo ở đâu? |
| --- | --- | --- |
| **Sample labels từ Prometheus nguồn** | `job="checkout-api"`, `instance="api-a:8000"`, `status="200"` | Series gốc đã ingest ở Prometheus nguồn |
| **Source external labels** | `cluster="east-prod"`, `replica="source-a"` | Cấu hình `global.external_labels` của Prometheus nguồn; gắn khi trao đổi với hệ thống bên ngoài, bao gồm federation |
| **Federation target labels** | `job="federate-east"`, `instance="source-east:9090"`, `site="central"` | Scrape config của Prometheus tổng hợp |

**Xung đột xuất hiện nếu một label name có ở cả sample được trả về lẫn target labels phía aggregator.** Ngược lại, một label chỉ có ở một phía thường được giữ/thêm bình thường. `honor_labels` điều khiển cách giải quyết phần **trùng tên label**, không biến mọi target label thành bị bỏ hoàn toàn.

### 2.3. Identity phải được hiểu theo nơi truy vấn

Một Grafana panel kết nối Prometheus nguồn có thể thấy `job="checkout-api"`. Cùng panel chuyển datasource sang Prometheus tổng hợp có thể không còn thấy label đó nếu federation dùng default `honor_labels: false`.

Đây không phải chỉ là vấn đề hiển thị: recording rules như `sum by(job)`, alert selectors `{job="checkout-api"}`, routing labels và grouping dashboards đều phụ thuộc chính xác vào những label names/values được lưu tại **nơi thực hiện PromQL**.

## 3. Federation hoạt động ra sao?

### 3.1. Endpoint `/federate` và `match[]`

Prometheus hỗ trợ endpoint federation:

~~~text
GET /federate?match[]={job="checkout-api"}
~~~

Thông thường không tự gõ raw URL chứa dấu ngoặc trong shell; dùng URL encoding hoặc `curl --get --data-urlencode`:

~~~bash
curl --get 'http://source:9090/federate' \
  --data-urlencode 'match[]={job="checkout-api"}'
~~~

`match[]` nhận **instant vector selectors**; có thể lặp nhiều tham số để chọn hợp các series:

~~~yaml
params:
  'match[]':
    - '{job="checkout-api"}'
    - '{__name__=~"service:.*"}'
~~~

Hai selector trên có nghĩa: lấy các series thỏa **một trong các selectors**, không nhất thiết vừa thuộc job checkout vừa là recording metric `service:*`. Không đưa toàn bộ biểu thức `sum(rate(...))` vào `match[]`; nếu muốn tổng hợp dạng ấy, hãy định nghĩa recording rule ở nguồn, rồi federate **series output của rule**.

### 3.2. Dòng dữ liệu thực tế

~~~mermaid
flowchart LR
    EX["Exporters /metrics"] -->|"Scrape"| SRC["Source Prometheus"]
    SRC --> TSDB[("Source TSDB / Head / blocks")]
    TSDB --> FED["Source GET /federate + match[]"]
    FED -->|"Scrape"| AGG["Aggregator Prometheus"]
    AGG --> REL["Label conflict handling: honor_labels"]
    REL --> DST[("Aggregator TSDB")]
    DST --> Q["PromQL / recording rules / Grafana"]
~~~

**Federation là một lượt scrape từ Prometheus này sang Prometheus khác**, không phải một bản sao block TSDB. Aggregator nhận **những samples hiện thời được endpoint trả về** theo lịch scrape của nó, rồi ghi thành series riêng ở TSDB của aggregator.

### 3.3. Hai mô hình federation

**Hierarchical federation:** những Prometheus theo service hoặc cluster scrape metrics chi tiết, lớp trên lấy vài nhóm recording metrics hoặc KPI đã được tổng hợp.

~~~text
Prometheus service A ─┐
Prometheus service B ─┼─> Global Prometheus ─> Grafana / global alerts
Prometheus service C ─┘
~~~

**Cross-service federation:** lớp tổng hợp chọn các metrics chi tiết cần dùng để tổng hợp/truy vấn xuyên service; vì cần thêm dữ liệu raw, phải kiểm soát số series và chi phí.

Với hierarchy lớn, **không nên** mặc định federate toàn bộ `{__name__=~".+"}` từ mọi nguồn; việc đó có thể nhân CPU/IO/network/TSDB, và aggregator trở thành thêm một hệ thống ingest raw rất nặng. Ưu tiên chọn tập dữ liệu có consumer rõ.

### 3.4. Federation không phải remote write, remote read hay snapshot

| Cơ chế | Đường dữ liệu | Tính chất |
| --- | --- | --- |
| Federation | Aggregator **scrape** nguồn `/federate` theo `match[]` | Lấy các series được chọn vào local TSDB aggregator |
| Remote write | Sender **push** samples tới receiver/backend | Gửi bất đồng bộ qua queue/protocol, không có `match[]` federation |
| Remote read | PromQL engine/query process đọc dữ liệu bên ngoài qua integration | Không tạo loạt scrape federation thông thường |
| Snapshot/backup | Bảo toàn trạng thái TSDB theo quy trình | Không tạo một chu kỳ scrape federation |

Federation **không** tự chuyển cả lịch sử nhiều ngày: aggregator bắt đầu thu thập từ khi cấu hình hoạt động, và có thể giảm độ phân giải nếu scrape interval của aggregator dài hơn nguồn.

## 4. Quy tắc `honor_labels`: khi labels trùng thì ai thắng?

### 4.1. Mặc định `honor_labels: false`

Trong scrape config thông thường, `honor_labels` mặc định là `false`. Khi một label name từ exposition **trùng** label do scrape target phía Prometheus hiện tại muốn gắn:

1. Giá trị label đến từ **target** được ưu tiên.
2. Giá trị label do nguồn xuất được chuyển sang tên có tiền tố **`exported_`**.
3. Nếu không có xung đột, sample label được giữ nguyên và target label không trùng vẫn có thể được bổ sung.

Ví dụ trước xung đột:

~~~text
Nguồn /federate trả:
  checkout_requests_total{
    job="checkout-api",
    instance="api-a:8000",
    region="east",
    status="200"
  }

Aggregator target labels:
  job="federate-east"
  instance="source-east:9090"
  region="central"
  site="global-scraper"
~~~

Với `honor_labels: false`, series được lưu có thể thành:

~~~text
checkout_requests_total{
  job="federate-east",
  instance="source-east:9090",
  region="central",
  exported_job="checkout-api",
  exported_instance="api-a:8000",
  exported_region="east",
  site="global-scraper",
  status="200"
}
~~~

Ở đây `exported_job` **không** phải tên job trong Prometheus tổng hợp; đó là **giá trị `job` do Prometheus nguồn trả về nhưng bị đổi tên vì xung đột**. Tương tự với `exported_instance` và `exported_region`.

### 4.2. Bật `honor_labels: true`

Khi đặt:

~~~yaml
honor_labels: true
~~~

và các nhãn xung đột như trên, **giá trị do nguồn trả về được giữ**. Target label trùng tên không thay thế label trong sample; target label không trùng vẫn được thêm:

~~~text
checkout_requests_total{
  job="checkout-api",
  instance="api-a:8000",
  region="east",
  status="200",
  site="global-scraper"
}
~~~

Vì thế:

- `job="checkout-api"` vẫn mang nghĩa **job của exporter/service gốc**.
- `instance="api-a:8000"` vẫn chỉ **instance ứng dụng gốc**.
- `region="east"` vẫn là **region của dữ liệu nguồn**.
- `site="global-scraper"` chỉ có phía aggregator nên có thể được thêm.

Nếu Prometheus nguồn có external label `cluster="east-prod"` và label ấy được đưa ra `/federate`, nó cũng được bảo toàn khi không có xung đột hoặc khi `honor_labels: true`.

### 4.3. Bảng đối chiếu trước và sau

| Label name | Sample nguồn | Federation target | `honor_labels: false` | `honor_labels: true` |
| --- | --- | --- | --- | --- |
| `job` | `checkout-api` | `federate-east` | `job=federate-east`, `exported_job=checkout-api` | `job=checkout-api` |
| `instance` | `api-a:8000` | `source-east:9090` | `instance=source-east:9090`, `exported_instance=api-a:8000` | `instance=api-a:8000` |
| `region` | `east` | `central` | `region=central`, `exported_region=east` | `region=east` |
| `status` | `200` | Không có | `status=200` | `status=200` |
| `site` | Không có | `global-scraper` | `site=global-scraper` | `site=global-scraper` |

**Không gọi `honor_labels: true` là “bỏ tất cả labels của aggregator”.** Nó chỉ thay đổi precedence **khi trùng tên**.

### 4.4. Đổi cấu hình có thể tạo series identities mới

Nếu aggregator đã ingest nhiều ngày với `honor_labels: false`, rồi đổi sang `true`:

- Các series mới có `job/instance` của nguồn, khác identity cũ.
- Series cũ có `exported_job/exported_instance` vẫn còn trong TSDB đến hết retention/lifecycle.
- Grafana selectors và recording rules có thể **trống một thời gian**, hoặc kết quả tăng/giảm vì pha trộn schema cũ/mới.
- Không có tự động “rename lịch sử” trong TSDB.

Phải lập kế hoạch query migration/dual-run và ghi rõ mốc chuyển cấu hình. Không sửa thẳng WAL/block files để đổi label của dữ liệu cũ.

## 5. `external_labels`: gắn danh tính cụm trước khi federate

### 5.1. Tại sao chỉ `job` và `instance` chưa đủ?

Hai cụm Kubernetes ở vùng khác nhau có thể cùng:

~~~text
job="checkout-api"
instance="10.2.0.7:8000"
~~~

vì dải IP được tái sử dụng. Tại từng Prometheus nguồn, không có xung đột vì chúng nằm trong **TSDB độc lập**. Khi đưa về aggregator, nếu không có label phân biệt cụm, các series có thể bị ghép vào cùng một identity hoặc trở nên khó phân tích nguồn gốc.

**Quy ước thực dụng:** gắn một giá trị `cluster` ổn định, duy nhất trong miền query tổng hợp, và nếu cần thêm `region`/`environment` với ý nghĩa rõ. Không dùng tên Pod/IP tạm làm cluster identity.

### 5.2. Đặt source external labels

Ở Prometheus của cụm east:

~~~yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: checkout-east-prod
    replica: prometheus-a

scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          region: east
          environment: prod
~~~

Ở cụm west, giá trị nên khác theo hợp đồng:

~~~yaml
global:
  external_labels:
    cluster: checkout-west-prod
    replica: prometheus-a
~~~

**Ý nghĩa:** `cluster` chỉ **logical source cluster**; `replica` phân biệt bản sao Prometheus khi thiết kế HA. Một replica ở cluster khác có thể cũng tên `prometheus-a` vì `cluster` đã khác.

### 5.3. `external_labels` không mặc định là labels của local raw series

Trên Prometheus nguồn, truy vấn:

~~~promql
checkout_requests_total{job="checkout-api"}
~~~

có thể trả các raw series **không có** `cluster` hay `replica` trong identity local, nếu chúng chỉ được đặt ở `global.external_labels` và không có trong scrape labels. Những nhãn này được thêm khi dữ liệu rời Prometheus qua một số cơ chế external communication, bao gồm federation.

Trên aggregator có `honor_labels: true`, samples từ `/federate` có thể mang `cluster="checkout-east-prod"` và `replica="prometheus-a"`. **Không dựa vào việc nhìn query local để kết luận external label đã bị cấu hình sai.** Kiểm tra output `/federate` hoặc labels thật trên aggregator.

### 5.4. Khi nguồn đã có cùng tên label

Nếu một raw series ở nguồn đã có:

~~~text
checkout_requests_total{cluster="customer-beta",...}
~~~

thì `global.external_labels.cluster="checkout-east-prod"` **không nên được hiểu là lệnh ghi đè label đó**; external labels được dùng để bổ sung những nhãn còn thiếu trong các ngữ cảnh tương ứng. Kết quả có thể vẫn là `cluster="customer-beta"`. Đây là rủi ro **nhầm namespace**, không phải điều honor_labels ở aggregator giải quyết triệt để.

Khi thiết kế schema:

- Dành `cluster` cho **cluster sở hữu nguồn quan sát** trên toàn hệ thống.
- Nếu application cần khái niệm cluster nghiệp vụ khác, đặt tên rõ `customer_cluster` hoặc `workload_cluster`.
- Xác minh output federation của **những series chính** trước rollout.
- Không cho exporters không đáng tin tùy ý khai báo các nhãn dùng làm ranh giới dữ liệu.

### 5.5. Tại sao label `replica` không phải cơ chế dedup?

Giả sử HA Prometheus A/B cùng scrape một tập targets, remote/federate ra:

~~~text
checkout_requests_total{cluster="east",replica="a",instance="api-a:8000"} 1000
checkout_requests_total{cluster="east",replica="b",instance="api-a:8000"} 1000
~~~

Đây là **hai series**, không phải một series được tự gộp. Nếu chạy:

~~~promql
sum without (replica) (
  rate(checkout_requests_total{cluster="east"}[5m])
)
~~~

PromQL sẽ **cộng tốc độ của cả hai bản sao**, có thể gần **gấp đôi traffic thực**. `without(replica)` chỉ **bỏ nhãn khỏi khóa aggregation**, **không deduplicate** các samples.

Để có góc nhìn HA đúng, cần một trong các thiết kế: chỉ federate nguồn active duy nhất có health/failover rõ, dùng query/backend hỗ trợ **HA replica dedup** theo contract, hoặc một cơ chế chọn một replica cho mỗi series đúng logic. Không coi `sum without(replica)` hay `avg without(replica)` là giải pháp dedup phổ quát, nhất là khi có gaps, resets hoặc lệch timestamps.

## 6. Cấu hình federation khuyến nghị và trường hợp cần tránh

### 6.1. Aggregator chọn dữ liệu rõ phạm vi

~~~yaml
global:
  scrape_interval: 30s

scrape_configs:
  - job_name: federate-east
    metrics_path: /federate
    scrape_interval: 30s
    scrape_timeout: 20s
    honor_labels: true
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
        - '{__name__="up",job="checkout-api"}'
    static_configs:
      - targets: ["source-east:9090"]
        labels:
          site: central-observability
~~~

Các lựa chọn:

- `metrics_path: /federate`: endpoint nguồn cho federation, không phải `/metrics` của Prometheus source.
- `params.'match[]'`: tập **vector selectors**, có thể chọn recorded series `service:*` và thêm `up` của job quan trọng.
- `honor_labels: true`: giữ nhãn nguồn `job`/`instance` khi aggregator gắn target labels trùng.
- `site`: nhãn của aggregator **không xung đột** nếu nguồn chưa có, nên có thể được thêm. Không gắn `site` nếu nó sẽ làm thay đổi ý nghĩa các series/alerts không mong muốn.

Trong production, selector `{__name__=~"service:.*"}` chỉ phù hợp khi naming convention bảo đảm đây là tập recording metrics được duyệt; nếu không, chọn metric names cụ thể hơn.

### 6.2. Hai `match[]` là phép chọn hợp

~~~yaml
params:
  'match[]':
    - '{job="checkout-api"}'
    - '{__name__=~"service:.*"}'
~~~

Nó cho phép trả cả metric `up{job="checkout-api"}` lẫn recorded metric không có `job`, nếu match. Đừng nhầm là bộ lọc “metric phải thuộc checkout-api **và** service:*”.

Nếu muốn **giao** hai điều kiện, dùng một selector duy nhất:

~~~yaml
params:
  'match[]':
    - '{job="checkout-api",__name__=~"checkout_.*"}'
~~~

Những phép tính như:

~~~promql
sum by (service) (
  rate(checkout_requests_total[5m])
)
~~~

không phải selector phù hợp để đưa trực tiếp vào `match[]`; tạo recording rule nếu cần xuất **kết quả tổng hợp**, rồi match metric đã record.

### 6.3. Vì sao `honor_labels: true` thường là lựa chọn đúng cho federation?

Trên một Prometheus tổng hợp, target chính là **máy Prometheus nguồn**, không phải target của ứng dụng. Nếu dùng `honor_labels: false`, `job`/`instance` trong mọi sample từ nguồn có nguy cơ đổi thành `federate-east`/`source-east:9090` và các nhãn application gốc chỉ còn dưới `exported_*`.

Đặt `honor_labels: true` nghĩa là “dữ liệu nguồn biết nguồn gốc logic của nó; giữ những label values ấy khi có xung đột”. Đây là cấu hình được dùng trong ví dụ federation chính thức của Prometheus, **nhưng cần đi kèm source labels đáng tin và uniqueness**, không phải bật chung cho mọi scrape của ứng dụng.

### 6.4. `honor_labels` có tác động trên mọi sample của scrape job

Nếu cấu hình:

~~~yaml
scrape_configs:
  - job_name: federate-east
    honor_labels: true
    metrics_path: /federate
    ...
~~~

quy tắc precedence áp dụng cho những samples được scrape bởi job này; không chỉ metric `checkout_requests_total`. Khi nguồn trả thêm recorded metrics hoặc `up` của các jobs khác, chúng cũng được xử lý theo cùng quy tắc.

Nếu nguồn bị chiếm quyền hoặc một exporter không đáng tin có thể đưa nhãn giả, `honor_labels: true` không ngăn giả mạo label source. Ranh giới bảo mật và validation ở **nguồn** phải được kiểm soát.

### 6.5. Bảng kiểm những trường không nên chỉ thay bằng honor_labels

| Vấn đề | `honor_labels: true` có sửa được không? | Hướng xử lý đúng |
| --- | --- | --- |
| Aggregator viết đè `job/instance` gốc vì label collision | **Có**, giữ nhãn nguồn | Bật cho job federation, xác minh kết quả |
| Nhiều clusters dùng cùng `job/instance`, không có `cluster` | **Không** | Thiết kế unique source identity/`external_labels` |
| Hai HA replicas phát cùng dữ liệu | **Không dedup** | Source selection hoặc query/backend HA dedup |
| `match[]` chọn quá nhiều series | **Không** | Giới hạn selectors, recorded metrics, sample limits |
| Aggregator scrape quá thưa | **Không** | Điều chỉnh scrape cadence và retention/requirements |
| TSDB đã mất lịch sử | **Không backfill** | Backup/remote storage hoặc migration được hỗ trợ |
| Source `up=0` | **Không sửa scrape nguồn** | Điều tra exporter/targets/service discovery |
| Source trả PII/secrets trong labels | **Không làm sạch dữ liệu** | Thiết kế instrumentation, metric relabel/drop có kiểm soát |
| Alert `sum without(replica)` đếm đôi | **Không** | HA dedup hoặc chọn một replica logic |
| Dashboard No data vì query selector sai nhãn | Giúp **nếu** do collision | Xem raw labels, query/filter/recorded contract |

## 7. `honor_timestamps`, relabeling và thứ tự xử lý labels

### 7.1. Đừng nhầm `honor_labels` với `honor_timestamps`

~~~yaml
scrape_configs:
  - job_name: federate-east
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
~~~

Hai tùy chọn độc lập:

| Cấu hình | Quyết định | Tác động |
| --- | --- | --- |
| `honor_labels` | Khi sample label xung đột với target label, giữ bên nào? | **Identity/labels** |
| `honor_timestamps` | Khi mẫu có timestamp explicit, có giữ timestamp ấy hay gắn scrape timestamp? | **Thời gian mẫu** |

`honor_timestamps` thường mặc định `true` trong scrape, còn federation có thể sử dụng timestamps của source. Nếu đặt `false`, aggregator có thể gắn timestamp của lượt federation scrape, **không đổi** quy tắc label collision. Không sửa một vấn đề label bằng cách đổi `honor_timestamps`, hoặc ngược lại.

### 7.2. Federation có thể không truyền từng sample trong mỗi khoảng

Nếu source scrape ứng dụng mỗi 10 giây, nhưng aggregator federate mỗi 60 giây:

~~~text
Source samples: 10:00:00, 10:00:10, 10:00:20, ... 10:01:00
Federation:     10:00:00,                    10:01:00
~~~

Aggregator **không** nhận tất cả bảy samples chỉ vì source vẫn lưu chúng. Federation scrape lấy tập instant samples tại thời điểm đó (theo selectors và lookback). Lịch federation thưa có thể ảnh hưởng `rate()` trên cửa sổ ngắn, phát hiện Counter resets và độ chi tiết của lịch sử.

**Đừng tăng cadence federation lên 60s rồi vẫn dùng `rate(counter[1m])` với kỳ vọng query luôn có ít nhất hai samples.** Với biên thời gian, lệch pha hoặc scrape gaps, vector có thể rỗng.

### 7.3. Target relabeling xử lý target của aggregator

~~~yaml
scrape_configs:
  - job_name: federate-east
    metrics_path: /federate
    relabel_configs:
      - target_label: scrape_layer
        replacement: global
~~~

`relabel_configs` tác động trước scrape, trên labels của **target source Prometheus**. Nó không phải phép biến đổi từng sample từ nguồn. Nếu muốn nhãn `scrape_layer` được gắn vào samples mà không đè labels nguồn, chọn tên không xung đột.

### 7.4. Metric relabeling xử lý samples đã được trả về

~~~yaml
scrape_configs:
  - job_name: federate-east
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{job="checkout-api"}'
    static_configs:
      - targets: ["source-east:9090"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

`metric_relabel_configs` lọc/đổi **samples sau khi được scrape**, trước ingest local aggregator; không làm source giảm số bytes trả về từ `/federate`, vì response đã được tải/parse. Muốn giảm băng thông, hãy thu hẹp `match[]` tại nguồn hoặc dùng recorded metrics.

### 7.5. Quy tắc ordering minh họa

~~~mermaid
flowchart TD
    T["Discover source Prometheus target"] --> TR["Target relabel_configs"]
    TR --> F["GET /federate?match[]=..."]
    F --> E["Parse samples + labels từ source"]
    E --> HL["honor_labels: xử lý trùng labels với target"]
    HL --> HR["honor_timestamps: xử lý timestamps"]
    HR --> MR["metric_relabel_configs"]
    MR --> ING["Ingest vào aggregator Head/WAL"]
~~~

Sơ đồ mô tả **các quyết định logic** chứ không quy định thứ tự từng lệnh trong implementation. Với một loạt mẫu, parser, label processing, timestamp handling và appender có thể được triển khai theo chi tiết phiên bản. Điều cần nhớ: target relabel diễn ra **trước HTTP scrape**, metric relabel áp dụng với **mẫu nhận về trước ghi TSDB**, còn honor_labels xử lý **label precedence**.

### 7.6. Các trường hợp trùng label phức tạp

Nếu nguồn đã có label `exported_job` và lại xung đột với target `job`, quy tắc đổi tiền tố có thể tạo tình huống cần xử lý tên/giá trị bị trùng. Không dựa vào sơ đồ đơn giản để suy luận toàn bộ **chuỗi rename va chạm**; hãy thử output thực với dữ liệu đại diện và sửa schema ở nguồn cho rõ ràng. Tránh tự chọn `exported_*` làm business labels khi có nguy cơ trùng tên với relabel conflict mechanism.

## 8. Sự khác nhau giữa các nhãn nhìn giống metadata

### 8.1. `job` của ứng dụng và `job` của federation target

| Nguồn thông tin | Ý nghĩa |
| --- | --- |
| `job="checkout-api"` ở source sample | Application/exporter job |
| `job="federate-east"` ở aggregator scrape config | Job dùng để scrape nguồn Prometheus |
| `exported_job="checkout-api"` với `honor_labels: false` | Job nguồn bị đổi tên do collision |
| `up{job="federate-east"}` do aggregator tạo | Tình trạng **scrape endpoint federation** |
| `up{job="checkout-api"}` được federate từ nguồn khi chọn `up` | Tình trạng **scrape ứng dụng tại nguồn** |

Hai phép truy vấn sau đo **hai lớp khác nhau** khi dùng `honor_labels: true` và federate metric `up`:

~~~promql
# Aggregator có scrape thành công /federate của nguồn không?
up{job="federate-east"}

# Prometheus nguồn có scrape checkout-api thành công không?
up{job="checkout-api"}
~~~

Một trường hợp có thể xảy ra: `up{job="federate-east"}=1` nhưng `up{job="checkout-api"}=0`. Nghĩa là aggregator **liên lạc được Prometheus nguồn**, nhưng nguồn **không scrape được exporter**.

Ngược lại, federation target DOWN làm không có samples mới từ nguồn; những series `up{job="checkout-api"}` cũ có thể trở thành stale. Không tự thay “mất telemetry” thành “exporter hoàn toàn khỏe” vì query cũ biến mất.

### 8.2. `instance` dùng cho hai thực thể khác nhau

~~~text
instance="api-a:8000"         -> exporter gốc
instance="source-east:9090"  -> Prometheus nguồn mà aggregator scrape
~~~

Với `honor_labels: true`, giữ `instance="api-a:8000"` ở federated application metrics, tránh lấy địa chỉ source Prometheus làm danh tính service. Nếu bạn muốn quan sát **nguồn federation nào được scrape** ở tầng aggregator, dùng `up{job="federate-east"}` hoặc một nhãn riêng trên federation target có ý nghĩa rõ.

### 8.3. `region`, `cluster`, `environment` phải có contract

Giả sử nguồn báo:

~~~text
region="east"
cluster="prod-east"
environment="prod"
~~~

Không nên ở aggregator đặt các labels target trùng tên nhưng mang nghĩa **nơi aggregator chạy**:

~~~yaml
static_configs:
  - targets: ["source-east:9090"]
    labels:
      region: global-hub   # Dễ nhầm: region của source hay aggregator?
~~~

Với `honor_labels: true`, giá trị `region="east"` của mẫu nguồn sẽ thắng, khiến target region bị bỏ trong series ấy. Nếu cần lưu nơi scrape, dùng nhãn riêng:

~~~yaml
static_configs:
  - targets: ["source-east:9090"]
    labels:
      federation_site: central-1
~~~

Nhờ vậy hai khái niệm có tên riêng; đồng thời tránh việc vô tình biến metric labels thành nhãn định tuyến/aggregation sai.

### 8.4. Labels dùng cho alert routing không được vô tình đổi

Nếu Alertmanager route dựa trên:

~~~yaml
route:
  receiver: default
  routes:
    - matchers:
        - team="payments"
      receiver: payments
~~~

nhãn `team="payments"` trong alert cần có nguồn/owner rõ. Nếu alert expression ở aggregator tạo ra dữ liệu với labels thay đổi sau federation migration, alert có thể mất `team`, bị gộp sai hoặc route sang receiver mặc định.

**Không mặc định mọi metric label tự trở thành alert label**: còn phụ thuộc biểu thức aggregation, rule labels/annotations và Alertmanager config. Kiểm tra **alert output labels thực** ở `/rules` hoặc `/alerts` trước khi dựa vào routing.

## 9. Danh tính nguồn qua hai cấp federation

### 9.1. Từ nhiều Prometheus địa phương lên cấp toàn hệ thống

Giả sử ba cụm:

~~~text
Source east  (cluster="east-prod") --┐
Source west  (cluster="west-prod") --+--> Global Aggregator
Source apac  (cluster="apac-prod") --┘
~~~

Đặt `honor_labels: true` cho scrape jobs trên global aggregator. Các recorded series quan trọng cần có `cluster` để tránh xung đột khi nhiều nguồn sử dụng cùng job/instance.

Một query tổng hợp RPS theo cluster:

~~~promql
sum by (cluster) (
  rate(checkout_requests_total{
    job="checkout-api",
    environment="prod"
  }[5m])
)
~~~

Truy vấn này giả định `checkout_requests_total` được federate đủ dữ liệu, không bị trùng HA, và nhãn `environment` có semantics nhất quán. Nếu nguồn chỉ federate recorded metric `service:checkout_requests:rate5m` thì **không dùng tiếp `rate(recorded_gauge[5m])`**; hãy query recorded rate trực tiếp.

### 9.2. Dùng recording rules tại nguồn để giảm cardinality

Trên source, thay vì federate Counter mỗi instance/route/status, có thể ghi sẵn:

~~~yaml
groups:
  - name: checkout-rate
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(checkout_requests_total[5m])
          )
~~~

Trên aggregator:

~~~yaml
scrape_configs:
  - job_name: federate-recordings
    metrics_path: /federate
    honor_labels: true
    params:
      'match[]':
        - '{__name__="service:checkout_requests:rate5m"}'
    static_configs:
      - targets: ["source-east:9090", "source-west:9090"]
~~~

External label `cluster` từ source giúp các series output của hai clusters phân biệt. Một dashboard:

~~~promql
service:checkout_requests:rate5m

sum by (cluster) (
  service:checkout_requests:rate5m
)
~~~

đọc **giá trị rate đã record**; không áp thêm `rate()` lên recorded series vốn là Gauge về RPS. Lưu ý recording metric đã được tính với interval 30s tại nguồn, aggregator scrape mỗi 30s có thể không thấy **mọi lần evaluation** nếu lịch lệch hoặc gaps.

### 9.3. Bảo toàn tử số/mẫu số SLI

Để tính tỷ lệ HTTP 5xx toàn hệ thống, tuyệt đối không lấy trung bình đơn giản các ratio theo cluster có traffic khác nhau:

~~~text
east:  10 errors / 100 requests  = 10%
west:   1 error  / 900 requests  ≈ 0,111%
Trung bình hai tỷ lệ:            ≈ 5,056%   (SAI khi gộp requests)
Đúng cho toàn bộ 1.000 requests: 11 / 1000 = 1,1%
~~~

Nếu source recording rules ghi **hai rates** có cùng scope:

~~~yaml
groups:
  - name: checkout-sli-inputs
    rules:
      - record: service:checkout_requests5xx:rate5m
        expr: |
          sum by (service, environment) (
            rate(checkout_requests_total{status=~"5.."}[5m])
          )
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(checkout_requests_total[5m])
          )
~~~

thì aggregator có thể tính:

~~~promql
sum by (service, environment) (
  service:checkout_requests5xx:rate5m
)
/
sum by (service, environment) (
  service:checkout_requests:rate5m
)
~~~

Điều kiện: chỉ có **một bản dữ liệu logic cho mỗi source target**, không bị thiếu cluster, và numerator/denominator có population/cadence đồng nhất. Khi mẫu số bằng 0 hoặc một phía mất series, xử lý No data/NaN riêng; **không** tự điền 0% lỗi khi dữ liệu thiếu.

### 9.4. Hai cấp federation không tự hồi phục dữ liệu bị bỏ lỡ

~~~text
Ứng dụng → Source Prometheus (10s)
         → Regional Aggregator (30s)
         → Global Aggregator (60s)
~~~

Càng nhiều cấp, càng nhiều độ trễ, bước lấy mẫu, network và điểm lỗi. Global aggregator **không thể phục hồi đầy đủ mẫu đã bỏ lỡ ở regional** chỉ vì source vẫn có TSDB. Nếu cần query lịch sử chính xác/cấp giây đa cluster, đánh giá remote storage/query layer thay vì ép thêm nhiều cấp federation scrape thưa.

### 9.5. Nguồn đã bị gắn sai label sẽ tiếp tục sai

Giả sử east source đã ingest `environment="staging"` cho một target production vì target relabeling lỗi. `honor_labels: true` **giữ sai sót ấy** khi đưa vào aggregator; không phải công cụ chứng thực nhãn. Chất lượng data contract phải được kiểm soát từ scrape source: đúng service discovery, target labels, metric relabeling và schema validation.

## 10. Các lỗi do HA, relabel và metric naming thường bị lẫn

### 10.1. Đếm đôi hai HA replicas

Hai source HA replicas đều expose cùng Counter raw. Nếu aggregator scrape cả hai, với `cluster` giống nhau nhưng `replica` khác:

~~~text
checkout_requests_total{cluster="east",replica="a",job="checkout-api",instance="api-a:8000"} ...
checkout_requests_total{cluster="east",replica="b",job="checkout-api",instance="api-a:8000"} ...
~~~

Những series **không tự hòa thành một**. Truy vấn:

~~~promql
sum by (cluster) (
  rate(checkout_requests_total{cluster="east"}[5m])
)
~~~

đếm cả hai replicas nếu chúng đều có data. Không lấy việc `honor_labels: true` làm bằng chứng HA dedup. Giải pháp là một tầng query/dedup chuyên dụng hoặc chính sách scrape **một nguồn active** được giám sát khả năng failover.

### 10.2. Nhiều nguồn có label cùng identity

Nếu các nguồn khác cluster nhưng **không có `cluster`**, hai series cùng metric name, job, instance, labels khác có thể có **identity trùng** tại aggregator. TSDB có thể nhận conflict timestamps/out-of-order hoặc thấy dữ liệu “nhảy” giữa nguồn. Việc source A/B nằm ở hai pod khác nhau không tự làm series khác nhau; **identity chỉ được xét theo labels của samples khi ingest**.

Khi sửa, thêm cluster identity **ở nguồn trước federation** hoặc xác định một relabeling có contract rõ, rồi kiểm thử query histories. Đừng đặt lại `honor_labels: false` chỉ để “tạo hai series theo target”, vì sẽ phá ý nghĩa `job/instance` của service gốc và có thể làm query cũ sai.

### 10.3. `exported_job` là tín hiệu gì?

Khi query:

~~~promql
count by (job, exported_job) (
  checkout_requests_total
)
~~~

và thấy `exported_job="checkout-api"`, cần kiểm tra có label conflict do `honor_labels: false` hay exporter thật sự định nghĩa `exported_job`. Không tự suy nghĩa từ tên nhãn mà bỏ qua source/target relabel config.

Một thay đổi an toàn:

1. Xem series trước/sau ở source và aggregator.
2. Xác định vì sao label bị rename.
3. Dự báo query/alert consumers phụ thuộc `job`.
4. Canarize `honor_labels: true` trong môi trường kiểm thử.
5. Chuyển dashboard/rules có kiểm soát.

### 10.4. Metric name trùng nhưng type/semantics khác

Nguồn east xuất `checkout_latency_seconds` là Gauge; west lại xuất cùng tên nhưng là Counter, hoặc sử dụng cùng label `status="500"` với nghĩa không nhất quán. Federation vẫn có thể đưa các series về aggregator, song kết quả `rate()`/aggregation **không có ý nghĩa đúng**.

`honor_labels: true` chỉ giữ nhãn, **không biến các metric cùng tên thành cùng loại hoặc cùng đơn vị**. Quy ước metric names, units và label meanings phải được chuẩn hóa xuyên cụm trước khi tổng hợp.

### 10.5. Classic histograms và native histograms

Classic histogram latency có các series `_bucket{le="..."}`, `_sum`, `_count`. Federation có thể chọn nhiều series liên quan bằng selector như `{__name__=~"checkout_latency_seconds_(bucket|sum|count)"}`, nhưng cần đảm bảo:

- Không bỏ bucket cần thiết cho SLI, đặc biệt threshold có ý nghĩa.
- Các sources có bucket boundaries tương thích.
- Labels `cluster` và `service` giữ identity logic.
- Query histogram quantile tính trên bucket rates sau khi aggregate đúng với `le`.

Native histogram là **kiểu sample khác**; output federation phụ thuộc format truyền/nhận và phiên bản. Không mặc định mọi pipeline/phiên bản chấp nhận đầy đủ native histograms chỉ vì float samples hoạt động; kiểm thử end-to-end và xem warnings/infos của API khi query histogram.

### 10.6. Phân biệt target label với label ràng buộc bảo mật

Những nhãn như `tenant`, `organization` hoặc `environment` trong metrics **không phải cơ chế xác thực**. Một exporter không đáng tin có thể giả mạo labels; `honor_labels: true` còn ưu tiên chúng khi trùng target labels.

Hãy đặt access-control ở network, authentication/authorization, scrape source hoặc query backend, không chỉ trong PromQL selectors. Nếu dùng `cluster` như ranh giới phân quyền, cần cơ chế xác thực/ép nhãn từ nguồn tin cậy thay vì tin vào raw sample labels tùy ý.

## 11. Lab Docker Compose: quan sát trực tiếp `honor_labels` ở hai aggregators

### 11.1. Mục tiêu và giới hạn lab

Tạo bốn dịch vụ:

1. `exporter`: Python mô phỏng checkout Counter và Gauge.
2. `source`: Prometheus scrape exporter, có `external_labels.cluster="edge-east"`.
3. `central-keep`: Prometheus federate từ source với `honor_labels: true`.
4. `central-default`: Prometheus federate cùng source với `honor_labels: false`.

Mỗi Prometheus có **TSDB volume riêng**; không dùng hai processes cùng ghi một thư mục. Các UI chỉ bind loopback host; lab **không công khai Prometheus qua Internet**, không chạy high-cardinality stress hoặc thay production configs.

~~~mermaid
flowchart LR
    EX["Exporter /metrics"] -->|"10s scrape"| SRC["Source Prometheus"]
    SRC -->|"GET /federate"| K["Central KEEP honor_labels=true"]
    SRC -->|"GET /federate"| D["Central DEFAULT honor_labels=false"]
    K --> QK["PromQL: job=checkout-api"]
    D --> QD["PromQL: exported_job=checkout-api"]
~~~

Kỳ vọng khác biệt cơ bản:

| Nơi query | `job` | `instance` | `region` | Các nhãn khác |
| --- | --- | --- | --- | --- |
| Source | `checkout-api` | `exporter:8000` | `east` | `status`, `environment` |
| Central KEEP | `checkout-api` | `exporter:8000` | `east` | `cluster=edge-east`, `replica=a`, `federation_site=central-lab` |
| Central DEFAULT | `federate-east` | `source:9090` | `central` | `exported_job=checkout-api`, `exported_instance=exporter:8000`, `exported_region=east` |

**Đây là ví dụ nhãn của sample business.** Các self-metrics do Prometheus tự tạo, đặc biệt `up` của federation target, có label schema khác; hãy kiểm tra cụ thể ở phần 11.10.

### 11.2. Số liệu synthetic dự kiến

Exporter tăng Counters sau mỗi 5 giây:

| Outcome | Events/tick 5s | RPS |
| --- | ---: | ---: |
| `status="200"` | 44 | 8,8 |
| `status="500"` | 2 | 0,4 |
| **Tổng** | **46** | **9,2** |

Tỷ lệ lỗi lý thuyết:

\[
\frac{2}{46}\approx4{,}3478\%.
\]

Không dùng 9,2 RPS làm giá trị phải khớp chính xác ở mọi giây: source scrape 10s, aggregators 15s, exporter tick 5s nên timing/extrapolation và Counter reset sau restart có thể tạo sai khác nhỏ.

### 11.3. File `app.py`

~~~python
import time
from prometheus_client import Counter, Gauge, start_http_server

requests = Counter(
    "demo_checkout_requests",
    "Synthetic checkout request counter, not real HTTP traffic.",
    ["status"],
)
inflight = Gauge(
    "demo_checkout_inflight",
    "Synthetic in-flight request gauge.",
    ["route"],
)

ok = requests.labels(status="200")
err = requests.labels(status="500")
queue = inflight.labels(route="/api/checkout")

start_http_server(8000, addr="0.0.0.0")
tick = 0
while True:
    tick += 1
    ok.inc(44)
    err.inc(2)
    queue.set(tick % 9)
    time.sleep(5)
~~~

Python Prometheus client thường xuất Counter `demo_checkout_requests` thành `demo_checkout_requests_total`; Gauge `demo_checkout_inflight` giữ nguyên tên. Dùng labels `status` và route template hữu hạn, **không** tạo raw URL/request ID gây cardinality explosion.

### 11.4. File `source.yml`

~~~yaml
global:
  scrape_interval: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: edge-east
    replica: a

scrape_configs:
  - job_name: source-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: checkout-api
    static_configs:
      - targets: ["exporter:8000"]
        labels:
          service: checkout
          region: east
          environment: lab
~~~

`source` có hai scrape jobs. Samples của ứng dụng mang `job="checkout-api"`, `instance="exporter:8000"`, `region="east"`, `environment="lab"`; external labels `cluster` và `replica` được gắn trong dữ liệu federation khi cần.

### 11.5. File `keep.yml` — aggregator giữ nhãn nguồn

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: central-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: federate-east
    metrics_path: /federate
    honor_labels: true
    honor_timestamps: true
    scrape_interval: 15s
    scrape_timeout: 10s
    params:
      'match[]':
        - '{job="checkout-api",__name__=~"demo_checkout_.*"}'
        - '{job="checkout-api",__name__="up"}'
    static_configs:
      - targets: ["source:9090"]
        labels:
          region: central
          federation_site: central-lab
~~~

Ở đây cố ý tạo **xung đột `job`, `instance` và `region`** giữa source sample và federation target. `honor_labels: true` giữ `job="checkout-api"`, `instance="exporter:8000"`, `region="east"`; nhãn `federation_site` không trùng nên có thể thêm vào.

`honor_timestamps: true` nhấn mạnh bài lab dùng timestamps gốc từ federation output khi nguồn cung cấp; đây là tùy chọn **độc lập** với `honor_labels`.

### 11.6. File `default.yml` — aggregator ưu tiên target labels

~~~yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: central-self
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: federate-east
    metrics_path: /federate
    honor_labels: false
    honor_timestamps: true
    scrape_interval: 15s
    scrape_timeout: 10s
    params:
      'match[]':
        - '{job="checkout-api",__name__=~"demo_checkout_.*"}'
        - '{job="checkout-api",__name__="up"}'
    static_configs:
      - targets: ["source:9090"]
        labels:
          region: central
          federation_site: central-lab
~~~

Đây là cấu hình thử nghiệm minh họa **mặc định**: nhãn nguồn trùng tên sẽ thành `exported_*`, nhãn target chiếm `job`, `instance`, `region`. Không dùng `honor_labels: false` như mặc định cho federation production chỉ vì nó không làm scrape thất bại: dữ liệu có thể ingested nhưng semantic contract sai.

### 11.7. File `compose.yaml` — bốn containers, ba TSDB volumes

~~~yaml
services:
  exporter:
    image: python:3.12-slim
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  source:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/source.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=12h
    volumes:
      - ./source.yml:/etc/prometheus/source.yml:ro
      - source-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - exporter

  central-keep:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/keep.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=12h
    volumes:
      - ./keep.yml:/etc/prometheus/keep.yml:ro
      - keep-data:/prometheus
    ports:
      - "127.0.0.1:19090:9090"
    depends_on:
      - source

  central-default:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/default.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=12h
    volumes:
      - ./default.yml:/etc/prometheus/default.yml:ro
      - default-data:/prometheus
    ports:
      - "127.0.0.1:29090:9090"
    depends_on:
      - source

volumes:
  source-data:
  keep-data:
  default-data:
~~~

Các UI:

~~~text
Source Prometheus:         http://127.0.0.1:9090/
Central KEEP honor_labels: http://127.0.0.1:19090/
Central DEFAULT labels:    http://127.0.0.1:29090/
~~~

**Lab-only:** images `latest` và Python package cài lúc startup không reproducible bằng pin digest. Với production cần pin Prometheus/Python dependencies, bảo vệ HTTP API bằng auth/TLS/network policy, cấu hình retention/disk/backup thích hợp. Chỉ bind UI trên loopback host; đây **không phải** multi-tenant security isolation, và containers cùng mạng Compose vẫn có thể giao tiếp.

### 11.8. Khởi động, kiểm tra cấu hình và targets

Trong **thư mục lab riêng** chứa năm file `app.py`, `source.yml`, `keep.yml`, `default.yml` và `compose.yaml`:

~~~bash
docker compose up -d
docker compose ps

docker compose logs --tail=40 exporter
docker compose logs --tail=40 source
docker compose logs --tail=40 central-keep
docker compose logs --tail=40 central-default

docker compose exec source \
  promtool check config /etc/prometheus/source.yml

docker compose exec central-keep \
  promtool check config /etc/prometheus/keep.yml

docker compose exec central-default \
  promtool check config /etc/prometheus/default.yml
~~~

Mở `/targets` ở ba UI. Kỳ vọng:

- Source có `checkout-api` trỏ `exporter:8000` và `source-self` trỏ `localhost:9090`.
- Mỗi aggregator có `federate-east` trỏ `source:9090` và `central-self`.
- Sau khi Python package được cài xong và source đã scrape, targets quan trọng chuyển sang **UP**.

Docker `depends_on` chỉ bảo đảm thứ tự khởi động ở mức Compose thường dùng, **không bảo đảm exporter hoặc source đã sẵn sàng phục vụ**. Nếu vừa khởi động thấy `up=0` trong một vài lượt, đọc logs; tránh thay đổi `honor_labels` chỉ để chữa target startup.

### 11.9. Bước A — Xác minh metric và nhãn tại nguồn

Trên **Source** (port 9090):

~~~promql
up{job="checkout-api"}

demo_checkout_requests_total{job="checkout-api"}

demo_checkout_inflight{job="checkout-api"}

sum (
  rate(demo_checkout_requests_total{job="checkout-api"}[2m])
)
~~~

Kỳ vọng raw series có:

~~~text
demo_checkout_requests_total{
  job="checkout-api",
  instance="exporter:8000",
  region="east",
  environment="lab",
  service="checkout",
  status="200"
}
~~~

Nếu `cluster` và `replica` **không hiện trên local query**, đừng coi đó là lỗi: hai nhãn này được đặt ở `global.external_labels`. Để kiểm chứng đúng đường federation, đọc endpoint:

~~~bash
curl --get 'http://127.0.0.1:9090/federate' \
  --data-urlencode 'match[]={job="checkout-api",__name__=~"demo_checkout_.*"}'
~~~

Ở response text/phần response có thể thấy `cluster="edge-east"` và `replica="a"` do nguồn bổ sung qua external labels. Không cần tự sửa local series hoặc exporter để thêm chúng một lần nữa. Nếu cấu hình/hành vi của phiên bản khác kỳ vọng, kiểm tra cấu hình external labels và output thực trước khi diễn giải nhãn downstream.

### 11.10. Bước B — Cùng Counter trên Central KEEP và Central DEFAULT

Trên **Central KEEP** (port 19090):

~~~promql
demo_checkout_requests_total{
  job="checkout-api",
  instance="exporter:8000",
  region="east",
  cluster="edge-east"
}
~~~

Kỳ vọng một series theo từng `status`, với `replica="a"` và `federation_site="central-lab"`. `job` và `instance` vẫn chỉ service/instance nguồn.

Trên **Central DEFAULT** (port 29090):

~~~promql
demo_checkout_requests_total{
  job="federate-east",
  instance="source:9090",
  region="central",
  exported_job="checkout-api",
  exported_instance="exporter:8000",
  exported_region="east"
}
~~~

Kỳ vọng vẫn có Counter values, nhưng các nhãn nguồn đã bị chuyển sang `exported_*`. Nếu chạy trên Central DEFAULT:

~~~promql
demo_checkout_requests_total{job="checkout-api"}
~~~

sẽ thường trả **vector rỗng**, dù `demo_checkout_requests_total{exported_job="checkout-api"}` vẫn có dữ liệu.

**Kết luận lab phần này:** `honor_labels: false` không nhất thiết làm mất samples; nó làm **thay đổi identity** và có thể phá queries/alerts vốn dùng `job`/`instance` gốc.

### 11.11. Bước C — Kiểm tra `up` của hai lớp

Trên **Central KEEP**:

~~~promql
# Aggregator scrape được Prometheus nguồn hay không?
up{job="federate-east"}

# Source scrape được exporter checkout hay không?
up{job="checkout-api"}
~~~

Hai vector biểu thị **hai quan hệ thu thập khác nhau**. `up{job="federate-east"}=1` không có nghĩa mọi service mà source quản lý đều UP. Trong ví dụ, source `up{job="checkout-api"}` được chọn bởi `match[]` và đi qua federation; target-level `up` của chính aggregator vẫn được tạo riêng.

Trên **Central DEFAULT**, thử:

~~~promql
up{job="federate-east"}

up{exported_job="checkout-api"}
~~~

`up{job="federate-east"}` có thể gồm **tình trạng federation target** và các series `up` federated đã bị viết lại `job`. Vì vậy nếu muốn phân biệt chính xác, xem **tất cả labels** từng series trong kết quả, nhất là `exported_job` và `exported_instance`.

**Bẫy quan trọng:** `sum(up{job="federate-east"})` không phải số exporter nguồn còn sống khi trong cùng selector có cả các lớp `up` khác nghĩa.

### 11.12. Bước D — Kiểm chứng Counter rate/SLI có giữ ngữ nghĩa

Trên **Source** và **Central KEEP**:

~~~promql
sum by (status) (
  rate(demo_checkout_requests_total{job="checkout-api"}[2m])
)

sum (
  rate(demo_checkout_requests_total{job="checkout-api",status="500"}[2m])
)
/
sum (
  rate(demo_checkout_requests_total{job="checkout-api"}[2m])
)
~~~

Trên **Central DEFAULT**, phải đổi selector thành `exported_job` nếu muốn truy vấn business Counter nguồn:

~~~promql
sum by (status) (
  rate(demo_checkout_requests_total{exported_job="checkout-api"}[2m])
)
~~~

Kỳ vọng sau đủ samples: tổng khoảng **9,2 RPS**, error ratio khoảng **4,35%**. Những chênh lệch nhỏ có thể do source scrape 10s, federate 15s, tick 5s và `rate()` extrapolation. Hai central datasets có label identities **khác nhau**, nhưng cùng nguồn Counter nếu không gặp scrape gap.

**Không dùng `sum(demo_checkout_requests_total)` để gọi là “RPS”**: đó là tổng Counter tích lũy, không phải tốc độ theo giây.

### 11.13. Bước E — Phân biệt timestamp và label precedence

Giữ `honor_timestamps: true` ở cả hai aggregators; thay đổi `honor_labels` là biến số đang được kiểm tra. Xem:

~~~promql
# Trên Source:
timestamp(demo_checkout_requests_total{job="checkout-api"})

# Trên Central KEEP:
timestamp(demo_checkout_requests_total{job="checkout-api"})

# Trên Central DEFAULT:
timestamp(demo_checkout_requests_total{exported_job="checkout-api"})
~~~

Tùy scrape phase và freshness, timestamps của Central có thể phản ánh sample từ source đã được federate, không phải thời điểm Grafana query. **Không** suy rằng nếu timestamp gần giống nhau thì honor_labels không có tác dụng; nó đổi **labels**, không phải yêu cầu timestamp mới.

Đừng tự tắt `honor_timestamps` trong lab rồi so rate như một biến duy nhất; lúc đó bạn đã thay đổi cả cách gắn timestamps và sẽ khó xác định nguyên nhân sai số.

### 11.14. Bước F — Giả lập source scrape exporter thất bại

Trong **lab riêng**, tạm dừng exporter:

~~~bash
docker compose stop exporter
~~~

Quan sát:

~~~promql
# Ở Source:
up{job="checkout-api"}

# Ở Central KEEP:
up{job="federate-east"}
up{job="checkout-api"}
~~~

Sau các chu kỳ scrape:

- Source có thể thấy `up{job="checkout-api"}=0`.
- Central KEEP vẫn có thể thấy `up{job="federate-east"}=1` **vì nó vẫn truy cập được source**.
- Central KEEP nhận `up{job="checkout-api"}=0` cho exporter nguồn nếu metric được chọn/nhận.
- Business Counter của exporter có thể không có samples mới, trở thành stale hoặc không đủ để tính `rate` trên cửa sổ.

Khởi động lại:

~~~bash
docker compose start exporter
~~~

Counter phía Python có thể reset khi process khởi động lại; đó là hiện tượng ứng dụng, **không do honor_labels hoặc federation xóa dữ liệu cũ**. Với `rate()`, xử lý Counter resets theo semantics PromQL.

### 11.15. Bước G — Thử source Prometheus tạm ngừng

~~~bash
docker compose stop source
~~~

Trên cả hai aggregators, `up{job="federate-east"}` có thể chuyển thành 0. Đây là lỗi **lượt federation scrape**, không nhất thiết chứng minh ứng dụng checkout đã dừng. Series business nguồn không tiếp tục được cập nhật ở aggregator trong lúc source DOWN.

~~~bash
docker compose start source
~~~

Sau phục hồi, aggregator tiếp tục federate những samples phù hợp tại các lượt scrape tiếp theo. **Không có lịch sử tự backfill** cho các lượt federation đã bị bỏ qua trong thời gian source không sẵn sàng.

### 11.16. Bước H — Ghi so sánh labels thành bằng chứng

Dùng bảng để điền từ kết quả Table của từng instance:

| Kiểm tra | Source | Central KEEP | Central DEFAULT |
| --- | --- | --- | --- |
| `job` của Counter | `checkout-api` | `checkout-api` | `federate-east` |
| `instance` của Counter | `exporter:8000` | `exporter:8000` | `source:9090` |
| `region` của Counter | `east` | `east` | `central` |
| `exported_job` | Vắng nếu exporter không có | Vắng trong case đơn giản | `checkout-api` |
| `exported_instance` | Vắng | Vắng | `exporter:8000` |
| `cluster` từ source external labels | Có thể vắng ở local raw series | `edge-east` | `edge-east` |
| `federation_site` | Vắng | `central-lab` | `central-lab` |

Nếu bảng thực tế khác, **đọc raw labels và cấu hình**. Một metric relabeling, target relabeling hoặc exporter đặc biệt có thể làm kết quả lệch. Không sửa dữ liệu bằng tay để buộc bảng khớp.

### 11.17. Kết thúc lab

~~~bash
docker compose down
~~~

Theo mặc định, các **named volumes** `source-data`, `keep-data` và `default-data` **không bị xóa** khi chạy `docker compose down`. Nếu chạy lại mà vẫn thấy lịch sử mang schema cũ, đó có thể là samples còn trong volume. Chỉ xóa dữ liệu **lab được xác nhận không cần giữ**, không áp dụng thao tác hủy volume lên production.

## 12. Khi đổi `honor_labels` giữa chừng: migration plan

### 12.1. Dữ liệu lịch sử không tự được đổi nhãn

Giả sử ngày 1 aggregator chạy `honor_labels: false` và lưu:

~~~text
checkout_requests_total{job="federate-east",exported_job="checkout-api",...}
~~~

Ngày 2 đổi sang `true`, từ đó ghi:

~~~text
checkout_requests_total{job="checkout-api",...}
~~~

Không có cơ chế tự thay `job` trong block cũ thành `checkout-api`. Một query Grafana xem “Last 7 days” có thể thấy **hai nhóm series khác identity** trong hai khoảng, hoặc vài mốc giao thoa, tùy cửa sổ và staleness.

### 12.2. Các giai đoạn đổi cấu hình có kiểm soát

1. **Inventory:** tìm mọi dashboards, alerts, recording rules sử dụng `job`/`instance` của dữ liệu federation.
2. **Baseline:** lưu cấu hình và sample label sets hiện tại, số series, query results quan trọng.
3. **Canary:** dựng aggregator test riêng như lab, `honor_labels: true` và source external labels đúng.
4. **So sánh:** query Source/Canary cho cùng metric, timestamp, rate/SLI, check distinct clusters/replicas.
5. **Chuẩn hóa:** sửa selectors/rules theo semantic contract `job=checkout-api`, `cluster=...`.
6. **Rollout:** chuyển clients và theo dõi No data, alert states, generated series count.
7. **Bảo toàn lịch sử:** không tự xóa blocks cũ; nếu cần query chuyển tiếp có thể tạo compatibility queries rõ ràng theo thời gian/schema.
8. **Rollback:** có kế hoạch quay lại cấu hình cũ và thông báo ảnh hưởng time series; rollback **cũng** tạo thay đổi identity.

### 12.3. Chú ý tính gộp trong khoảng chuyển

Một query tổng quá rộng:

~~~promql
sum(rate(checkout_requests_total[5m]))
~~~

trong thời gian một số series cũ và mới còn tồn tại có thể vô tình cộng **hai copies logic** ở biên chuyển đổi. Điều này càng nguy hiểm khi hai scrape jobs federation cũ/mới chạy song song cùng lấy một nguồn và chỉ đổi cách gắn labels.

Không để hai jobs có input dataset giống nhau cùng ghi rồi dùng `sum` tất cả làm báo cáo SLO nếu chưa thiết kế dedup/selection. Trong canary, dùng **Prometheus riêng hoặc labels namespace tách biệt**, không trộn vào production aggregator trước khi đánh giá.

### 12.4. Tài liệu và owner của labels

Lập bảng contract:

| Label | Được sở hữu bởi | Ý nghĩa | Có ổn định qua federation? |
| --- | --- | --- | --- |
| `job` | Source scrape config | Nhóm targets nghiệp vụ | Có, nếu `honor_labels: true` |
| `instance` | Source target/relabel config | Target ứng dụng | Có, nếu `honor_labels: true` |
| `cluster` | Source external labels/policy | Cụm sở hữu metrics | Có nếu source data contract hợp lệ |
| `replica` | Prometheus source HA policy | Replica identity | Có, **nhưng không tự dedup** |
| `region` | Source instrumentation/target policy | Region của workload | Giữ từ source khi xung đột và honor=true |
| `federation_site` | Aggregator target metadata | Nơi aggregator scrape | Có nếu nguồn không gắn cùng tên label |
| `environment` | Nguồn đáng tin/target policy | Dev/staging/prod | Có khi mọi nguồn thống nhất semantics |

Đối với toàn module observability, label contract này phải được dùng nhất quán từ **exporter → scrape source → federation → PromQL → recording/alerting → Grafana**. Một lần đổi nhãn ngầm có thể làm hỏng cả chuỗi dù `up` ở các target vẫn bằng 1.

## 13. Giám sát chất lượng federation và danh tính dữ liệu

### 13.1. Tách health của aggregator khỏi health của source exporter

Hai PromQL đo **hai tầng** trên Central KEEP:

~~~promql
# Khả năng truy cập Prometheus source qua /federate.
up{job="federate-east"}

# Sức khỏe scrape checkout-api của chính source, nếu đã chọn metric up.
up{job="checkout-api"}
~~~

Nếu chỉ giám sát `up{job="federate-east"}`, bạn có thể **bỏ qua** trường hợp source vẫn chạy nhưng checkout exporter DOWN. Nếu chỉ giám sát `up{job="checkout-api"}` mà không kiểm tra target federation, sự biến mất của dữ liệu do federation outage có thể bị hiểu nhầm thành “mọi ứng dụng không còn tồn tại”.

### 13.2. Theo dõi số series và số samples của lượt federation

~~~promql
# Lượt federation scrape bao nhiêu samples?
scrape_samples_scraped{job="federate-east"}

# Sau metric relabeling còn bao nhiêu?
scrape_samples_post_metric_relabeling{job="federate-east"}

# Lượt federation scrape mất bao lâu?
scrape_duration_seconds{job="federate-east"}

# Số active series Head tại aggregator (self-scrape cần được bật).
prometheus_tsdb_head_series
~~~

Không gọi `scrape_samples_scraped` là samples/s; đây là **Gauge số samples của lần scrape gần nhất**. Nếu cần throughput dự kiến:

\[
\mathrm{samples/s}_{\mathrm{federation}}
\approx
\frac{\mathrm{samples/scrape}}{\mathrm{scrape\ interval\ seconds}}
\]

khi mọi lượt scrape đều thành công và sample count ổn định. Tốc độ append thực của aggregator còn bao gồm self-scrape, recording rules và các scrape jobs khác; dùng self-metrics TSDB để đối chiếu.

### 13.3. Alert khi federation target bị DOWN

~~~yaml
groups:
  - name: federation-health
    rules:
      - alert: PrometheusFederationTargetDown
        expr: up{job="federate-east"} == 0
        for: 3m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Không scrape được Prometheus federation source"
          description: "Kiểm tra /federate, source, network và scrape logs"
~~~

`for: 3m` chỉ là minh họa; độ trễ chấp nhận phụ thuộc cadence, mục tiêu phát hiện và chất lượng mạng. Nếu target biến mất hẳn khỏi service discovery, **series `up` có thể không còn**; một alert chỉ dựa `up == 0` có thể bỏ sót. Cần inventory nguồn kỳ vọng/heartbeat/target discovery monitoring độc lập.

### 13.4. Phát hiện biến mất của job nguồn

Trong mô hình biết chắc luôn có checkout API target:

~~~promql
# Có series up checkout-api trong cửa sổ 5 phút hay không?
absent_over_time(up{job="checkout-api",cluster="edge-east"}[5m])
~~~

Nếu series hoàn toàn không xuất hiện trong khoảng, biểu thức có thể trả vector dùng để cảnh báo. Nhưng **không thay thế `up==0`**: nếu `up` vẫn có sample 0, `absent_over_time` không firing. Cần cả hai góc nhìn và một inventory đáng tin về targets/clusters kỳ vọng.

Không dùng `absent_over_time` trên toàn bộ cluster mà thiếu label contract: khi target không còn match selector vì đổi schema `exported_job`, alert có thể báo “mất nguồn” dù dữ liệu đã chuyển tên.

### 13.5. Kiểm tra label schema đang dùng

~~~promql
# Số series business theo job gốc, trên Central KEEP.
count by (job, cluster) (
  demo_checkout_requests_total
)

# Phát hiện nhóm exported_job nếu Central DEFAULT vẫn đang được dùng.
count by (job, exported_job) (
  demo_checkout_requests_total
)

# Đếm theo region và cluster để thấy bất nhất trước/sau migration.
count by (cluster, region) (
  demo_checkout_requests_total
)
~~~

PromQL aggregation với label absent vẫn hợp lệ nhưng nhóm sẽ khác; **không** kết luận từ việc nhóm `exported_job` trống rằng không có series: hãy xem raw labels ở Table và số series theo `job`.

### 13.6. Coverage của source không được đánh giá chỉ bằng các series hiện có

Giả sử expected clusters = east, west, apac; một ngày west mất hẳn khỏi discovery. Query:

~~~promql
sum(rate(checkout_requests_total[5m]))
~~~

vẫn có thể trả số RPS hợp lệ của east+apac, làm tưởng toàn tổ chức traffic giảm. Tỷ lệ lỗi có thể “tốt” hơn vì data của west biến mất khỏi cả numerator và denominator.

Vì vậy cần **expected source inventory độc lập** và kiểm tra coverage theo cluster/service trước khi dùng tổng liên cụm cho SLO/báo cáo kinh doanh. `honor_labels: true` giúp giữ identity của các series **đã được nhận**, không giúp tái tạo các series của nguồn hoàn toàn không có.

## 14. Hiệu năng, cardinality và retention khi dùng federation

### 14.1. Federation phát sinh thêm một vòng scrape + ingest

Với 5 source Prometheus, mỗi nguồn trả 20.000 series/15s:

\[
5\times\frac{20.000}{15}
\approx6.667\ \text{samples/giây}
\]

trên aggregator, chỉ tính federation input. Nếu thêm 5 sources mới và giữ nguyên selectors, chi phí ingest có thể tăng gần tương ứng với samples/s, đồng thời số **series identity** có thể tăng tùy các labels.

**Đây là phép ước lượng**, không phải capacity benchmark. Prometheus source còn phải thực thi `/federate` query, serialize exposition và truyền dữ liệu; aggregator phải parse, label process và ghi Head/WAL/chunks.

### 14.2. `match[]` quá rộng tạo chi phí hai phía

~~~yaml
params:
  'match[]':
    - '{__name__=~".+"}'
~~~

Cấu hình chọn rất nhiều series có thể làm:

- Source query/exposition CPU tăng.
- Payload HTTP lớn, network ingress/egress tăng.
- Aggregator scrape duration tăng, có thể vượt timeout hoặc sample/body-size limits.
- Aggregator Head series/cardinality, WAL/compaction và RAM tăng.
- Vài loạt label động từ nguồn lan sang aggregator, nhân đôi gánh nặng observability.

**Không mặc định federate tất cả metrics.** Đưa KPI/recorded metrics đã được tổng hợp vào hierarchy; chỉ giữ raw series cần thiết để làm global alerts hoặc phân tích chuyên biệt có đủ tài nguyên.

### 14.3. Sample limit và timeout

Trong scrape config aggregator, có thể dùng:

~~~yaml
scrape_configs:
  - job_name: federate-east
    metrics_path: /federate
    honor_labels: true
    scrape_interval: 30s
    scrape_timeout: 20s
    sample_limit: 20000
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["source-east:9090"]
~~~

`sample_limit: 20000` là **giá trị minh họa**, không phải capacity phổ quát. Khi vượt giới hạn, một lượt scrape có thể thất bại, **không có nghĩa Prometheus chỉ chọn đại 20.000 samples đầu tiên rồi báo thành công**. Tham chiếu config/version để hiểu chính xác hành vi và các metrics `up`/scrape failures.

Không dùng `scrape_timeout` dài hơn interval theo kiểu “cứ chờ cho đủ”: còn scheduling, network, nguồn và query contention. Với workload lớn, nên giảm tập match và dùng recording rules từ nguồn thay vì chỉ nới timeout/limits.

### 14.4. Federation labels không miễn phí

Thêm label `cluster` ổn định thường là **cần thiết** để phân biệt nguồn. Nhưng thêm:

~~~text
federation_run_id="random-uuid-per-scrape"
~~~

vào mỗi series làm toàn bộ identity thay đổi liên tục. Đây là **series churn rất cao**, nguy hiểm cho Head/WAL/compaction. Các nhãn `cluster`, `region`, `environment`, `federation_site` phải có tập giá trị hữu hạn và ý nghĩa ổn định, không dựa trên timestamp/request ID.

### 14.5. Lịch source scrape và federation scrape tạo độ phân giải

Ví dụ:

| Tầng | Interval | Ý nghĩa |
| --- | --- | --- |
| Exporter tick giả lập | 5s | Counter tăng phía ứng dụng |
| Source scrape | 10s | Raw Counter samples có trong source TSDB |
| Regional federation | 30s | Chọn tập series hiện tại theo lịch |
| Global federation | 60s | Lấy dữ liệu đã qua regional theo lịch |
| Grafana query step | 1m | Số mốc đánh giá trả về dashboard |

Chúng **không đồng nghĩa**. Đổi Grafana step từ 1m sang 5s không tạo thêm samples ở regional/global. Đổi `honor_labels` không tạo thêm timestamps. Khi thiết kế `rate[W]` phải xem **cadence của tầng TSDB đang query** và các gap, không chỉ scrape interval ban đầu.

### 14.6. Local retention của aggregator độc lập với nguồn

Nếu source giữ 15 ngày nhưng aggregator giữ 48 giờ, query trên aggregator không tự truy cập đủ 15 ngày source đã lưu. Federation không tự query history blocks của source khi người dùng chọn 15 ngày.

Nếu cần 90 ngày query đa cluster hoặc backfill khi mất kết nối, hãy đánh giá long-term remote storage/query layer có chức năng phù hợp. `honor_labels: true` giữ metadata của các **samples được ingest**, không thay đổi chính sách TSDB retention.

## 15. Bảo mật và data governance

### 15.1. `/federate` là endpoint đọc dữ liệu nhạy cảm

Một Prometheus nguồn có thể chứa metric labels mang IP nội bộ, service identifiers, tenant names, business counts hoặc (nếu instrumentation sai) PII/secrets. Người có quyền gọi `/federate` với selector rộng có thể đọc nhiều series.

Do đó cần:

- Giới hạn network truy cập nguồn: private network, firewall/NetworkPolicy, reverse proxy.
- Dùng HTTPS/TLS và authentication phù hợp giữa aggregator và source.
- Kiểm soát ai được sửa `match[]`, relabel configs và external labels.
- Thiết kế danh sách metric families được federate có owner và data classification.
- Loại PII/secrets khỏi labels **tại instrumentation/source** trước khi federation.
- Giám sát query/exposition load của source, tránh cho client lạ làm quá tải.

### 15.2. Ví dụ nguồn cần xác thực

Khi federation endpoint nằm sau reverse proxy hỗ trợ Bearer token:

~~~yaml
scrape_configs:
  - job_name: federate-secure
    metrics_path: /federate
    honor_labels: true
    scheme: https
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/federation-token
    tls_config:
      ca_file: /etc/prometheus/certs/internal-ca.pem
    params:
      'match[]':
        - '{__name__=~"service:.*"}'
    static_configs:
      - targets: ["source.internal.example:443"]
~~~

**Không** commit token, certificate private keys hoặc passwords trong Markdown/config repo. Cấp file secret bằng secret manager, mount read-only và rotation. Không dùng `insecure_skip_verify: true` để “chữa” lỗi trust chain trong production.

Chỉ có `authorization` phía aggregator **không đảm bảo** source/proxy đang kiểm tra credentials. Chính sách kiểm tra token và cấp quyền phải được cấu hình ở server/proxy/backend tương ứng.

### 15.3. `honor_labels: true` là lựa chọn trust về nhãn

Với honor=true, aggregator tin nhãn do nguồn phát biểu khi trùng target labels. Nếu nguồn không đáng tin khai báo:

~~~text
cluster="production"
team="security"
environment="prod"
~~~

trong khi thực chất là nguồn thử nghiệm, những nhãn giả có thể xuất hiện ở lớp tổng hợp, gây sai dashboards/alerts. Đừng sử dụng các metric labels tự khai báo làm **quy tắc phân quyền**. Cần xác thực nguồn, quy ước ownership và validation/normalization ở trust boundary.

### 15.4. PII/cardinality thường cùng một vấn đề

Một label như `user_email` hoặc `session_id` vừa chứa dữ liệu riêng tư, vừa có tập giá trị rất lớn, tạo cardinality explosion khi federate. Đổi sang route template/status class có giới hạn và đưa trace/request ID vào logs/tracing có kiểm soát. Không đưa secret/token vào metric HELP text hoặc annotation rồi nghĩ chỉ labels mới cần bảo vệ.

### 15.5. Không mở federation endpoint trực tiếp lên Internet

Lab dùng host loopback. Trong production, nhiều endpoint của Prometheus cùng nằm trên một web listener: query API, targets, configuration information và federation. Thiết kế TLS/auth/network boundary cho toàn bộ bề mặt phù hợp. Không mở `/federate` công khai chỉ vì nó là HTTP GET, và không coi `honor_labels` là một security feature.

## 16. Troubleshooting: 18 triệu chứng liên quan danh tính dữ liệu

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đúng |
| --- | --- | --- |
| Query `{job="checkout-api"}` rỗng trên aggregator | `honor_labels: false` đổi job thành federation job | Table labels, `exported_job` |
| Có `exported_instance` nhưng không có instance gốc | Source `instance` xung đột với federation target `instance` | Scrape config, source raw labels |
| Source có `region=east`, aggregator báo `region=central` | Target region thắng do honor=false | `exported_region`, chuyển true có canary |
| `honor_labels: true` mà `job` vẫn sai | Source đã ingest sai label hoặc relabel đổi | Source raw series, target/metric relabel |
| `cluster` biến mất | Source external labels thiếu hoặc collision | Source config, `/federate` response |
| Có hai series tương tự với `replica=a/b` | Hai HA replicas được federate | Dedup/selection policy |
| RPS toàn cụm tăng gấp đôi sau HA | `sum` cộng hai replicas | Query labels, HA topology, selection |
| Aggregator `up=1` nhưng exporter `up=0` | Hai tầng scrape khác nhau | `up{job=federate}` vs `up{job=checkout-api}` |
| `up{job=federate}` lẫn nhiều ý nghĩa | Honor=false làm upstream `up` đổi job | Xem `exported_job`; tách layers |
| Source UP, aggregator `up=0` | Không gọi được `/federate` | URL, network/TLS, source logs, selectors |
| Aggregator No data khi mới bật | Cần đủ federation scrapes cho range selector | `count_over_time`, source up |
| `rate[1m]` rỗng khi federate 60s | Cửa sổ thiếu hai samples | Kéo W phù hợp, kiểm tra gaps |
| Scrape timeout sau khi mở rộng `match[]` | Payload/source query lớn | Scrape duration, sample counts, scope |
| Head series aggregator tăng bất thường | Selector quá rộng, labels động | Head series, source cardinality, metric inventory |
| Recorded metric mất lịch sử sau migration | Identity/schema mới không tự backfill | Cutover date, raw labels, retention |
| 5xx ratio “tốt” bất thường sau mất một cluster | Missing denominator/coverage | Expected inventory, `up`, per-cluster numerator |
| Native histogram query thiếu series | Format/version/mixed sample types | Raw federation, API warnings/infos |
| Alert route sai team sau đổi federation | Aggregation/rule labels thay đổi | Alert output, Alertmanager matchers |

### 16.1. Hướng phân tích trước khi gọi là TSDB corruption

Nếu một metric biến mất trên aggregator nhưng source vẫn có:

1. `/targets` aggregator có scrape `/federate` thành công?
2. `match[]` có chọn đúng series cần tìm không?
3. `/federate` ở source thực sự trả metric nào?
4. `honor_labels` có đổi `job/instance` sang `exported_*` không?
5. `external_labels` có đưa `cluster` và `replica` theo kỳ vọng không?
6. `metric_relabel_configs` aggregator có drop series không?
7. Query range/cửa sổ/rate có đủ samples sau các lượt federation không?
8. Có migration/restart/retention khiến schema cũ/mới khác nhau không?

**Không** bắt đầu bằng xóa WAL hoặc sửa TSDB blocks. Trong nhiều sự cố federation, dữ liệu vẫn còn, chỉ **khác nhãn, selector, timestamp hoặc đường thu thập**.

### 16.2. Khi cần rollback

Nếu canary mới dùng honor=true làm alert errors:

- Chụp/sao lại alert output labels, source/aggregator raw series và timestamps.
- Xác định alert rule đang chọn `job` cũ hay mới.
- Tạm chuyển consumers về datasource đã có contract ổn định, nếu được phép.
- Rollback config có kiểm soát, hiểu rằng **rollback cũng tạo series identities theo schema cũ**.
- Không xoá trực tiếp historical samples để “dọn” schema.
- Lên lịch migration có owners, window và monitor coverage/double-count.

## 17. Runbook thiết kế và triển khai một lớp federation mới

### 17.1. Các bước trước rollout

1. **Mục tiêu:** chọn recorded/global KPIs nào cần, SLO nào phải bảo toàn, query consumers là ai.
2. **Inventory:** lập danh sách nguồn Prometheus và expected source targets/clusters.
3. **Label contract:** chuẩn hóa `job`, `instance`, `cluster`, `environment`, `region`, `replica`, `team`; phân biệt source metadata và aggregator metadata.
4. **Unique identity:** mỗi source có `cluster` phù hợp; các HA replicas có convention rõ, không trùng định danh ngoài ý muốn.
5. **Scope:** chọn `match[]` đúng dữ liệu cần; ưu tiên recording rules tại nguồn cho hierarchy.
6. **Cadence:** chọn interval/timeout theo yêu cầu rate/rule/alert, không giả định federation lưu tất cả raw samples.
7. **Label precedence:** đặt `honor_labels: true` cho federation jobs đã xác thực và canary output.
8. **Security:** bảo vệ endpoint và credentials, hạn chế labels chứa dữ liệu nhạy cảm.
9. **Capacity:** benchmark response samples/bytes, scrape duration, Head cardinality, network và disk.
10. **Rules/queries:** kiểm chứng SLI numerator/denominator, không double count HA, alert routing đúng owner.
11. **Failover:** thử mất một exporter, một Prometheus source và aggregator; theo dõi up/absence/freshness.
12. **Rollback:** có schema migration plan và xác định thời điểm dual-run kết thúc.

### 17.2. Các bước sau rollout

1. Kiểm tra `up{job="federate-..."}` ở aggregator và health của exporter nguồn riêng.
2. So một vài series source/aggregator: metric name, labels, sample timestamps, Counter rate.
3. Kiểm tra `exported_job/exported_instance` có đúng kỳ vọng hoặc bất ngờ xuất hiện không.
4. Kiểm tra `cluster/replica` uniqueness trên toàn dataset.
5. Đo scrape duration/samples/Head series và query/rule SLO.
6. Chạy end-to-end incident canary cho alerts quan trọng.
7. Kiểm tra data coverage khi một source ngừng discovery hoặc federation fails.
8. Ghi contracts và danh sách consumers trong tài liệu vận hành.

### 17.3. Điều kiện dừng/không go-live

Không go-live nếu:

- Source identity chưa xác định được hoặc nhiều cụm trùng `cluster`.
- Alert/rule service-wide sẽ đếm hai HA replicas.
- `match[]` vô tình chọn toàn bộ raw series, vượt capacity đã đo.
- Dashboards/alerts quan trọng mất dữ liệu vì nhãn đổi mà chưa có migration plan.
- Không phân biệt được `up` của federation target và `up` của exporter nguồn.
- Không có kiểm soát truy cập `/federate` hoặc có dữ liệu nhạy cảm đi vào lớp tổng hợp trái chính sách.

## 18. Câu hỏi và bài tập tự kiểm tra

1. Vì sao `job` của một Counter có thể đổi thành `federate-east` khi đưa qua aggregator?
2. Trong Prometheus, identity của một time series gồm những thành phần nào?
3. `job="checkout-api"` của sample nguồn và `job="federate-east"` của target federation cùng mô tả một đối tượng không?
4. `honor_labels` xử lý vấn đề nào, và giá trị mặc định thông thường của nó là gì?
5. Khi `honor_labels: false`, source job/instance trùng target labels được lưu dưới tên nào?
6. Khi `honor_labels: true`, label không trùng của target có bị bỏ hết không?
7. Nếu source `region=east` và federation target `region=central`, với honor=true series cuối có region nào?
8. Với cùng đầu vào câu 7 nhưng honor=false, những label names/values nào xuất hiện?
9. `exported_job` có luôn là job thật của exporter trong mọi tình huống không?
10. Một aggregator có `honor_labels: true` có tự đảm bảo source labels đều đúng không?
11. Endpoint và HTTP method thường dùng để scrape federation là gì?
12. `match[]` được cấu hình ở nguồn hay ở federation scrape job của aggregator?
13. Hai entries `match[]` có nghĩa giao của hai điều kiện hay hợp của các tập kết quả?
14. Có thể đưa `sum(rate(metric[5m]))` trực tiếp vào `match[]` như một instant vector selector không?
15. Muốn federate rate đã tổng hợp, nên thực hiện bước nào ở nguồn?
16. Federation khác remote write về ai chủ động kết nối?
17. Federation có tự backfill tất cả lịch sử source TSDB khi mới bật không?
18. Source scrape 10s, aggregator federate 60s; aggregator có nhận mọi raw samples 10s ở source không?
19. `honor_labels` và `honor_timestamps` xử lý hai trục nào của sample?
20. `relabel_configs` và `metric_relabel_configs` khác nhau về thời điểm xử lý?
21. Nếu `metric_relabel_configs` ở aggregator drop metric, source có giảm network payload của `/federate` không?
22. Vì sao cluster identity cần thiết khi các cụm dùng IP range và job/instance giống nhau?
23. `global.external_labels` thường tác động tới local raw series thế nào?
24. Nếu một source metric đã có label `cluster`, external label `cluster` có được coi là lệnh ghi đè chắc chắn không?
25. Source replica A/B có `replica` khác nhau; honor=true có tự dedup chúng không?
26. Vì sao `sum without(replica)` thường sai khi cộng cùng Counter của hai HA replicas?
27. Phân biệt sharding và HA replication nếu cả hai đều có nhiều Prometheus.
28. `up{job="federate-east"}` và `up{job="checkout-api"}` trên Central KEEP khác nhau thế nào?
29. Nếu federation `up=1` nhưng checkout exporter `up=0`, vấn đề ở tầng nào?
30. Nếu federation `up=0` nhưng source exporter đang chạy, aggregator có thể thấy business samples mới không?
31. Tại sao `up{job="federate-east"}` trên Central DEFAULT có thể trộn hai loại up khác nhau?
32. Một Prometheus nguồn chỉ giữ 15 ngày, aggregator giữ 48h; query 7 ngày trên aggregator tự lấy 7 ngày từ source không?
33. Một `match[]` selector `{__name__=~".+"}` tạo rủi ro gì cho nguồn và aggregator?
34. `scrape_samples_scraped` có phải Counter samples/s không?
35. Vì sao đổi `honor_labels: false` sang `true` có thể tạo các series identities mới và khiến query Last 7 days không liên tục?
36. Khi migration có cả cặp series nhãn cũ/mới, `sum(rate(metric[5m]))` có thể sai theo hướng nào?
37. Trong lab, `demo_checkout_requests_total` từ exporter có label `status` với hai giá trị nào?
38. Trong lab, source scrape exporter mỗi bao nhiêu giây và aggregator federate mỗi bao nhiêu giây?
39. Tính tổng RPS lý thuyết và error ratio khi mỗi 5s có 44 request 200 và hai request 500.
40. Kể ba labels dự kiến giữ nguyên ở Central KEEP nhưng đổi vai trò ở Central DEFAULT.
41. Trên Central DEFAULT, query nào giúp tìm Counter có nguồn job checkout-api?
42. `cluster="edge-east"` và `replica="a"` trong lab được cấu hình ở đâu?
43. Vì sao một label `federation_site="central-lab"` vẫn được gắn dù honor=true?
44. Vì sao không nên dùng `federation_run_id` thay đổi mỗi scrape làm label?
45. Để tính 5xx ratio toàn cluster, có nên lấy trung bình tỷ lệ east=10% trên 100 req và west≈0,111% trên 900 req không?
46. Khi một cluster biến mất khỏi discovery, `sum(rate(...))` có tự báo lỗi coverage không?
47. Một alert `up{job="federate-east"} == 0` có thể bỏ sót trường hợp nào?
48. Vì sao không dùng labels metrics tự khai báo như `tenant` để thay authentication?
49. Nếu native histogram không qua được federation, nên kiểm tra những yếu tố nào?
50. Viết năm bước tối thiểu để xác minh nguồn và aggregator giữ đúng source identity.

**Đáp án định hướng:**

- (1) Label collision: target `job` thắng khi honor=false. (2) Metric name và toàn bộ label pairs. (3) Không; job nguồn vs job scrape source Prometheus.
- (4) Điều khiển precedence khi nhãn trùng; mặc định `false`. (5) `exported_job` và `exported_instance`. (6) Không, target labels không trùng vẫn được thêm.
- (7) `east`. (8) `region=central` và `exported_region=east`. (9) Không; còn tùy collision và label schema.
- (10) Không, chỉ giữ values nguồn, không xác minh đúng nghĩa. (11) `GET /federate`. (12) Trong scrape config của aggregator.
- (13) Hợp của các selectors. (14) Không, tạo recording rule rồi chọn recorded series. (15) Recording rule tại source và federate output.
- (16) Federation do aggregator scrape/pull; remote write do sender gửi/push. (17) Không. (18) Không; federation chọn instant samples theo cadence của nó.
- (19) Nhãn/identity vs timestamps. (20) Target relabel trước scrape, metric relabel sau nhận samples trước ingest.
- (21) Không; body đã được trả/parse trước metric relabel. (22) Tránh series identity trùng trên lớp tổng hợp.
- (23) Bổ sung khi external communication; không nhất thiết hiện trên local raw query. (24) Không; cần hiểu quy tắc bổ sung/không ghi đè và kiểm tra output.
- (25) Không. (26) Nó cộng cả hai bản sao, có thể gấp đôi RPS. (27) Shard chia target sets; HA replicas scrape cùng dataset với TSDB riêng.
- (28) Đường federation scrape vs nguồn scrape checkout exporter. (29) Source không scrape được exporter dù aggregator truy cập được source.
- (30) Không nhận từ source trong outage; có thể còn samples cũ trong phạm vi query/lookback. (31) `job` của upstream up bị đổi thành federation target job.
- (32) Không, aggregator chỉ có retention/data mà nó đã ingest. (33) Chọn tập dữ liệu rất lớn, tăng query/source/network/ingest/cardinality.
- (34) Không, Gauge samples/lần scrape gần nhất. (35) Label identities mới không rewrite block lịch sử.
- (36) Có thể đếm đôi input logic trong thời gian schemas cùng tồn tại. (37) `status=200` và `status=500`.
- (38) Source 10s, central 15s. (39) `46/5=9,2 RPS`, error ratio `2/46≈4,35%`.
- (40) `job`, `instance`, `region`. (41) `demo_checkout_requests_total{exported_job="checkout-api"}`.
- (42) `global.external_labels` ở `source.yml`. (43) Không xung đột label nguồn.
- (44) Tạo new series mỗi scrape và tăng churn/Head/WAL. (45) Không; đúng `(10+1)/(100+900)=1,1%`.
- (46) Không; chỉ tính các series còn thấy. (47) Target biến mất hẳn khỏi discovery và không còn `up` series.
- (48) Labels không xác thực người gửi; có thể bị giả mạo. (49) Version, negotiation/exposition format, sample types và warnings/infos.
- (50) Xem source raw labels; xem source `/federate`; kiểm tra external labels và honor_labels; so query Central KEEP/DEFAULT; xác minh source coverage, no dedup/alert semantics.

## 19. Checklist vận hành trước khi bật federation

### 19.1. Thiết kế nguồn và labels

- [ ] Đã xác nhận mỗi source Prometheus thuộc cluster/region/environment nào.
- [ ] `global.external_labels` đặt `cluster` duy nhất, ổn định; replica identity có convention rõ.
- [ ] Biết labels gốc `job`, `instance`, `service` và source ownership.
- [ ] Không có collisions `cluster` do exporter tự tạo sai namespace.
- [ ] Không có dynamic IDs/PII/secrets trong metric labels, metadata hoặc naming.
- [ ] Đã thống nhất metric names, types, units và histograms bucket schema.

### 19.2. Federation scrape config

- [ ] `metrics_path: /federate` chính xác, source reachable.
- [ ] `params.'match[]'` chỉ chọn dữ liệu cần, có owner/consumer.
- [ ] `honor_labels: true` cho federation scrape jobs được tin cậy.
- [ ] Đã kiểm tra label collision `job`/`instance`/`region` và việc sinh `exported_*`.
- [ ] `honor_timestamps` được chọn có chủ đích, không nhầm với honor_labels.
- [ ] `relabel_configs` xử lý targets; `metric_relabel_configs` lọc samples có kiểm soát.
- [ ] Scrape interval/timeout, sample/body size limit phù hợp dữ liệu và latency.
- [ ] Target labels của aggregator không dùng lại những tên có ý nghĩa khác ở source.

### 19.3. Query, rules và Grafana

- [ ] Query `job="checkout-api"` và `instance` trên aggregator còn chỉ đúng ứng dụng nguồn.
- [ ] `up` của federation target và `up` của exporter nguồn được phân biệt.
- [ ] Recording rules/grafana panels không còn phụ thuộc vào nhãn bị rewrite bất ngờ.
- [ ] Các SLO service-wide được tổng hợp theo numerator/denominator đúng, không trung bình ratios sai.
- [ ] HA replicas không bị tính hai lần; có policy dedup/active source được kiểm thử.
- [ ] Khi cluster missing, coverage checks độc lập phát hiện, không coi No data là zero.
- [ ] Các recorded rate metrics không bị áp lại `rate()` như Counter.
- [ ] Khi chuyển label schema có cutover plan, không giả định tự rewrite history.

### 19.4. Capacity và bảo mật

- [ ] Đo số samples/lượt federation, query time, Head series và network payload.
- [ ] Không default federate mọi raw metrics/high-cardinality series khi không cần.
- [ ] Source và aggregator có disk/RAM/CPU đủ cho peak và failover.
- [ ] Endpoint `/federate` được bảo vệ bằng network/TLS/auth phù hợp.
- [ ] Các credentials nằm trong secret manager, không dùng `insecure_skip_verify` ở production.
- [ ] Nguồn không đáng tin không thể giả mạo cluster/tenant dùng để phân quyền.
- [ ] Có alerts về source availability, aggregator scrape availability và data coverage.
- [ ] Có khả năng rollback config và kiểm tra query/alert outputs sau thay đổi.

## 20. Tài liệu tham khảo chính thức và kết luận

Các liên kết sau cung cấp khái niệm và cú pháp chính thống; cần đối chiếu **đúng phiên bản Prometheus đang chạy**, đặc biệt với format native histogram, scrape validation và relabeling:

- [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/) — `/federate`, `match[]`, hierarchical/cross-service federation và `honor_labels: true`.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — `scrape_configs`, `metrics_path`, `params`, `honor_labels`, `honor_timestamps`, relabeling và limits.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — metric name, label identity, timestamps.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/) — `job` và `instance` trong mô hình thu thập.
- [Prometheus — Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config) — target relabeling, label names và `exported_*`.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/) — định nghĩa recorded metrics để federate dữ liệu tổng hợp.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — điều kiện, alert labels và `for`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — selectors, lookback, staleness và query semantics.
- [Prometheus — Query operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — `sum by`, `sum without` và vector matching.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `count_over_time`, `absent_over_time`.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — giới hạn TSDB/retention khi có thêm lớp aggregator.
- [Prometheus — Remote storage integrations](https://prometheus.io/docs/prometheus/latest/storage/#remote-storage-integrations) — phân biệt federation với remote write/read và lưu dài hạn.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/) — ranh giới tin cậy của endpoints/query/scrape.
- [Prometheus — Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/) — nhãn hữu hạn, phân loại metrics và giảm cardinality.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/) — PromQL datasource và chuyển đổi query/dashboards.

**Kết luận:** Trong Prometheus federation, `honor_labels: true` là lựa chọn quan trọng để **giữ các nhãn có ý nghĩa của Prometheus nguồn**, đặc biệt `job`, `instance` và các label metadata trùng với nhãn target của aggregator. Với giá trị mặc định `false`, nhãn nguồn trùng tên thường bị đổi thành `exported_job`, `exported_instance` hoặc `exported_region`, có thể làm PromQL, recording/alerting rules và Grafana hiểu sai nguồn dữ liệu dù samples vẫn tồn tại. Nhưng **honor_labels không phải dedup HA, không tự bảo đảm external labels đúng, không backfill lịch sử, không thay bảo mật hay long-term storage**. Một federation vận hành tốt cần **source identity duy nhất, cluster/replica contract, selectors `match[]` có giới hạn, data coverage checks, query/SLI đúng và migration plan**. Giữ được danh tính của dữ liệu là giữ đúng ý nghĩa của việc quan sát hệ thống qua nhiều lớp.
