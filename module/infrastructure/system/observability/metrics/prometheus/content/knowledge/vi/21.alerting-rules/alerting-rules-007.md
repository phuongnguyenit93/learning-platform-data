# Viết annotations bằng dữ liệu nhãn hoặc giá trị của biểu thức

## Mục tiêu bài học

Trong chương **Quy tắc cảnh báo** của module **OBSERVABILITY_METRICS_PROMETHEUS**, biểu thức PromQL xác định **khi nào** có vấn đề; **annotations** giải thích **vấn đề ở đâu, giá trị quan sát là bao nhiêu, cần kiểm tra gì và mở runbook nào**. Một cảnh báo có điều kiện chính xác nhưng chỉ ghi “High CPU” thường không đủ để người trực ca xử lý. Tệ hơn, nếu annotation lấy nhầm nhãn hoặc hiển thị sai đơn vị, nó có thể khiến nhóm vận hành điều tra sai đối tượng.

Bài học tập trung vào **Go templates trong trường `annotations` của Prometheus alerting rules**, không nhầm với ngữ cảnh template thông báo của Alertmanager. Người học sẽ dùng các biến `$labels`, `$value`, `$externalLabels`, `$externalURL`; định dạng số; thiết kế summary/description/runbook; kiểm tra nhãn sau aggregation; và viết unit tests khẳng định annotations render đúng.

Sau bài này, bạn có thể:

1. Phân biệt biểu thức `expr`, nhãn `labels` dùng cho định danh/định tuyến và `annotations` dùng cho ngữ cảnh xử lý.
2. Viết `{{ $labels.instance }}`, `{{ index $labels "job" }}`, `{{ $value }}` và `{{ $externalLabels.cluster }}` đúng nguồn.
3. Hiểu rằng `$labels` đến từ **alert instance tại thời điểm evaluation**; các nhãn bị `sum by(...)` loại không tự tồn tại trong annotation.
4. Hiểu rằng `$value` là **giá trị đầu ra của `expr`**, không tự động là ngưỡng hay metric thô.
5. Dùng `printf`, `humanize`, `humanize1024`, `humanizeDuration`, `humanizePercentage` đúng đơn vị; tránh nhầm ratio 0–1 với percent 0–100 và seconds với milliseconds.
6. Viết annotations thực tế cho target down, CPU, disk, HTTP 5xx, latency histogram, metric không còn và deployment.
7. Phân biệt template Prometheus alert rule và template Alertmanager notification; tránh trộn cú pháp hai hệ.
8. Nhận diện nguy cơ thay đổi alert identity khi đặt dữ liệu động vào `labels` thay vì `annotations`.
9. Kiểm thử bằng `promtool check rules`, `promtool test rules` và trường `exp_annotations`, kèm ví dụ pending/firing.
10. Đọc đúng zero/No data, `bool`, lỗi template, yêu cầu bảo mật và chi phí của truy vấn phụ trong annotation.

**Phạm vi:** Đây là một bài knowledge tiếng Việt độc lập, giúp vận hành Prometheus từ scrape/discovery đến alerting. Ví dụ metric, labels, URL và ngưỡng là dữ liệu giả định để học, cần xác minh trên hệ thống thật trước khi dùng production.

## 1. Annotation đứng ở đâu trong quy trình cảnh báo?

Một alerting rule gồm tên, PromQL expression, thời gian chờ, nhãn và annotations:

```yaml
groups:
  - name: target-health
    interval: 30s
    rules:
      - alert: TargetScrapeFailed
        expr: up{job="node"} == 0
        for: 5m
        labels:
          severity: warning
          team: infrastructure
        annotations:
          summary: 'Không scrape được {{ $labels.instance }}'
          description: 'Job {{ $labels.job }} có up=0 trong ít nhất 5 phút.'
          runbook_url: 'https://runbooks.example.org/prometheus/target-down'
```

Đây là **rule group YAML**, cần được Prometheus tải qua cấu hình `rule_files`; nó không phải một file `prometheus.yml` đầy đủ.

```mermaid
flowchart LR
    M["PromQL expr<br/>instant vector"] --> E["Rule evaluation"]
    E --> L["labels: identity, routing"]
    E --> A["annotations: ngữ cảnh, hành động"]
    L --> AM["Alertmanager"]
    A --> AM
    AM --> N["Thông báo tới nhóm trực ca"]
    N --> R["Dashboard, logs, runbook"]
```

Theo Prometheus, mỗi phần tử instant vector được biểu thức trả về tại evaluation time có thể tạo một **alert instance**, phân biệt bằng labels của nó. Nếu quy tắc có `for`, alert có thể ở trạng thái **pending** trước khi **firing**; Alertmanager xử lý thông báo, grouping, routing, silencing và hạn chế lặp lại sau đó.

### 1.1. `expr` xác định điều kiện và giá trị

```promql
up{job="node"} == 0
```

Giả sử:

```text
up{job="node",instance="node-a:9100"} 1
up{job="node",instance="node-b:9100"} 0
```

So sánh `== 0` **không có `bool`** lọc ra `node-b` và giữ **giá trị sample gốc là 0**:

```text
up{job="node",instance="node-b:9100"} 0
```

Với alert này, `$value` bằng **0**. Nó **không phải số phút target đã DOWN**, cũng không phải số targets DOWN; thời gian chờ 5 phút đến từ `for: 5m`.

### 1.2. `labels` định danh và định tuyến

```yaml
labels:
  severity: warning
  team: infrastructure
```

Các labels từ biểu thức như `job`, `instance` kết hợp với nhãn của rule tạo danh tính alert. Alertmanager có thể dựa vào `severity` hoặc `team` để route tới receiver phù hợp. Việc thêm/ghi đè label trong rule có ảnh hưởng tới bộ nhãn alert; không dùng nhãn tùy tiện chỉ để thêm lời giải thích.

**Không làm:**

```yaml
labels:
  current_value: '{{ $value }}'
```

Nếu `$value` thay đổi liên tục, alert identity có thể đổi liên tục và gây reset pending/fragmentation/dedup lỗi. Giá trị đo động nên nằm trong `annotations`.

### 1.3. `annotations` cung cấp thông tin cho người xử lý

```yaml
annotations:
  summary: 'Target {{ $labels.instance }} không scrape được'
  description: 'Kiểm tra DNS, mạng, exporter, authentication và relabeling.'
  runbook_url: 'https://runbooks.example.org/prometheus/target-down'
```

`summary` ngắn gọn; `description` diễn giải đơn vị, phạm vi, ngưỡng và hướng điều tra; `runbook_url` dẫn tới hướng xử lý chuẩn. Annotation không được dùng để route thay cho `labels` và không làm PromQL tính toán theo những nhãn mới.

**Nguyên tắc:** Một annotation có thể thay đổi văn bản `$value` qua các vòng evaluation mà không cần tạo alert identity mới, miễn labels không đổi.

## 2. Các biến có trong Prometheus alert rule template

Prometheus sử dụng ngôn ngữ **Go text/template** cho values của `labels` và `annotations`. Theo tài liệu template reference:

| Biến | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `$labels` | Nhãn alert instance sau khi expression tạo vector phần tử | `job`, `instance`, `cluster`, `service`... nếu có |
| `$value` | Giá trị sample của biểu thức alert | Float ratio, Counter rate, duration... tùy expression |
| `$externalLabels` | `global.external_labels` đã cấu hình cho Prometheus | Cluster/region/replica nếu đã được khai báo |
| `$externalURL` | URL ngoài của Prometheus | Liên kết về Prometheus nếu server được cấu hình |

Các trường tương ứng có thể được truy cập bằng `.Labels`, `.Value`, `.ExternalLabels` và `.ExternalURL` trong alert field templates; cách dùng biến `$labels`/`$value` dễ đọc hơn cho đa số trường hợp.

### 2.1. Chèn nhãn vào summary

```yaml
annotations:
  summary: 'Target {{ $labels.instance }} không phản hồi'
  description: 'Job {{ $labels.job }} có scrape status thất bại.'
```

Với labelset `{job="node",instance="node-b:9100"}`, output minh họa:

```text
summary: Target node-b:9100 không phản hồi
description: Job node có scrape status thất bại.
```

Văn bản chỉ đúng nếu hai nhãn `job` và `instance` thực sự hiện diện trong **alert instance**. Không giả định mọi metric tự có nhãn `service` hoặc `namespace`.

### 2.2. Dùng `index` khi tên label khó truy cập

```yaml
annotations:
  summary: 'Target {{ index $labels "instance" }} của job {{ index $labels "job" }}'
```

`index` truy cập giá trị theo key trong map, thuận tiện khi tên nhãn không phù hợp cú pháp dấu chấm. Tránh viết những tên nhãn tưởng có sẵn nhưng thực tế nguồn dùng `pod`, `kubernetes_pod_name` hay `exported_instance`.

### 2.3. `$externalLabels` khác `$labels`

Giả sử Prometheus config có:

```yaml
global:
  external_labels:
    cluster: prod-a
    region: ap-southeast-1
```

Annotation có thể dùng:

```yaml
annotations:
  summary: 'Sự cố trên cluster {{ $externalLabels.cluster }}'
  description: 'Region {{ $externalLabels.region }}, target {{ $labels.instance }}.'
```

`$externalLabels.cluster` đến từ cấu hình global của server, **không phải** nhãn metric nguồn. Nếu thiếu external label hoặc có nhiều Prometheus HA replicas/tenants, kết quả có thể không như mong muốn; phải kiểm tra config và bộ labels cuối cùng gửi tới Alertmanager.

Đừng mặc định `$labels.cluster` và `$externalLabels.cluster` luôn giống nhau. Quy tắc group-by và relabeling có thể loại nhãn của metric, nhưng external label của server có thể vẫn sẵn trong template.

### 2.4. `$value` là output của cả biểu thức

Ví dụ:

```yaml
- alert: CheckoutHigh5xxRatio
  expr: |
    (
      sum by (cluster, service) (
        rate(http_requests_total{service="checkout",status=~"5.."}[5m])
      )
      /
      sum by (cluster, service) (
        rate(http_requests_total{service="checkout"}[5m])
      )
    ) > 0.05
  for: 5m
  annotations:
    summary: 'Lỗi 5xx cao trên {{ $labels.service }}'
    description: 'Tỷ lệ lỗi {{ $value | humanizePercentage }} (5 phút).'
```

Nếu biểu thức đạt giá trị ratio 0,073 thì `$value` là **0,073**, không phải ngưỡng 0,05. Phép so sánh `> 0.05` không có `bool` giữ sample value gốc của phần tử đạt điều kiện.

`humanizePercentage` dành cho **ratio 0–1**; không nhân 100 trước trong expression rồi lại dùng formatter này.

### 2.5. Nhãn đã bị aggregation loại không tự quay lại

```promql
sum by (cluster, service) (
  rate(http_requests_total{service="checkout"}[5m])
) > 100
```

Ví dụ kết quả:

```text
{cluster="prod-a",service="checkout"} 145.7
```

`$labels.service` và `$labels.cluster` có mặt; `$labels.instance`, `$labels.route`, `$labels.status` đã mất sau `sum by(...)`. Annotation nói “Instance {{ $labels.instance }} lỗi” sẽ thiếu thông tin, không có cách lấy lại nó chỉ bằng template.

**Muốn alert per-instance**, đổi PromQL sang `sum by(cluster,service,instance)(...)` khi đúng yêu cầu nghiệp vụ, chấp nhận tăng số alert instances. **Muốn alert per-service**, giữ query hiện tại và viết thông báo ở cấp service.

## 3. Cú pháp Go template và YAML: hai lớp cần kiểm tra

YAML lưu **chuỗi**, còn Go template render các đoạn `{{ ... }}` trong chuỗi ấy lúc rule evaluation.

### 3.1. Chuỗi single quote và block scalar

```yaml
annotations:
  summary: 'Target {{ $labels.instance }} gặp lỗi'
  description: |
    Job: {{ $labels.job }}
    Target: {{ $labels.instance }}
    Giá trị biểu thức: {{ $value }}
    Kiểm tra logs exporter, DNS và scrape config.
```

Dấu `|` giúp giữ ngắt dòng trong mô tả, trong khi `>-` thường gộp ngắt dòng thành dấu cách:

```yaml
annotations:
  description: >-
    Service {{ $labels.service }} có mức lỗi cao.
    Kiểm tra logs và bản triển khai gần đây.
```

Với template chứa string format như `"%.2f"`, dùng single-quoted YAML string để tránh escape quote bên trong:

```yaml
annotations:
  description: 'Tốc độ: {{ printf "%.2f" $value }} requests/s.'
```

### 3.2. Phải dùng đúng hai cặp dấu ngoặc nhọn

```text
{{ $labels.instance }}
{{ $value }}
{{ printf "%.2f" $value }}
```

Không phải `$labels.instance` viết nguyên như text, cũng không phải chỉ một cặp `{ ... }`. Nếu dùng Helm/Terraform/CUE để sinh rule YAML, hãy đảm bảo **lớp template bên ngoài** không tiêu thụ dấu `{{ ... }}` của Prometheus. Cú pháp escape tùy tool và chart; không copy một biến thể Helm cho mọi dự án.

### 3.3. Pipeline và định dạng trong template

```text
{{ $value | humanizePercentage }}
{{ printf "%.2f" $value }}
{{ index $labels "instance" }}
```

Dấu `|` truyền giá trị ở trái sang hàm ở phải như đối số cuối. Các template conditions `if`, `else`, `with`, `range` dựa trên Go template; chú ý kiểu dữ liệu và trường hợp rỗng.

Ví dụ annotation có nhãn tùy chọn:

```yaml
annotations:
  description: >-
    {{ with $labels.namespace }}Namespace: {{ . }}.{{ else }}
    Không có nhãn namespace trên alert.{{ end }}
```

Đây chỉ là **fallback văn bản**; không tự bổ sung `namespace` vào biểu thức PromQL và không sửa bộ nhãn identity.

### 3.4. Khi nào dùng logic điều kiện?

```yaml
annotations:
  description: >-
    {{ if gt $value 0.9 }}Mức quan sát rất cao.{{ else }}
    Mức quan sát cần điều tra.{{ end }}
    Giá trị: {{ printf "%.3f" $value }}.
```

Điều kiện `gt $value 0.9` chỉ có nghĩa nếu `$value` cùng thang với ngưỡng 0,9 (ví dụ ratio 0–1). Nếu expression đã trả % từ 0–100, điều kiện ấy gần như luôn đúng. Quan trọng hơn, **logic annotation không quyết định firing**; `expr` mới làm điều đó.

## 4. Định dạng số và đơn vị trong annotations

Đừng biến một giá trị PromQL có ý nghĩa đúng thành một câu thông báo sai đơn vị.

### 4.1. `printf` cho độ chính xác có chủ đích

```yaml
annotations:
  summary: 'CPU vượt ngưỡng ở {{ $labels.instance }}'
  description: 'CPU dùng {{ printf "%.2f" $value }} cores (trung bình 5 phút).'
```

Với:

```promql
rate(process_cpu_seconds_total{job="checkout"}[5m]) > 0.8
```

`$value=0,92341` được diễn đạt thành khoảng **0,92 CPU cores**. Nó **không** phải 0,92% CPU host. `printf "%.0f"` có thể làm tròn một ratio nhỏ về 0, nên chọn số chữ số phù hợp ngưỡng và đơn vị.

### 4.2. `humanizePercentage` dành cho ratio 0–1

```yaml
annotations:
  description: 'Tỷ lệ lỗi {{ $value | humanizePercentage }} vượt ngưỡng 5%.'
```

Dùng khi `$value=0,065` đại diện tỷ lệ 6,5%. **Không** dùng trên giá trị `6,5` đã được PromQL nhân 100, vì formatter sẽ diễn giải như ratio và hiển thị kết quả sai.

Nếu biểu thức trả thang 0–100:

```yaml
annotations:
  description: 'Tỷ lệ lỗi {{ printf "%.1f" $value }}%.'
```

### 4.3. `humanizeDuration` dành cho số giây

```yaml
annotations:
  description: 'p95 hiện tại {{ $value | humanizeDuration }} trong cửa sổ 5 phút.'
```

Hợp lý với:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.5
```

`$value` là float **seconds**. Nếu expression đã nhân 1000 ra milliseconds, hãy dùng `printf "%.0f" $value` kèm “ms” thay vì formatter duration tính theo giây.

### 4.4. `humanize` và `humanize1024` cho độ lớn

```yaml
annotations:
  description: 'Dung lượng hiện tại {{ $value | humanize1024 }}B.'
```

`humanize1024` dùng bội số 1024, thường phù hợp bytes trong hệ nhị phân; `humanize` dùng bội số 1000. Hai hàm **không tự kiểm tra metric type**: nếu `expr` đã chia `/1024^3` để trả GiB, dùng formatter và thêm B sẽ hiển thị sai.

`humanizeTimestamp` dùng cho Unix timestamp seconds, không dùng trên **tuổi tính bằng giây**. Với `time() - last_success_timestamp_seconds`, `$value` là duration; hãy dùng `humanizeDuration`.

### 4.5. Bảng quyết định formatter

| Đơn vị `expr` | Cách format | Lỗi cần tránh |
| --- | --- | --- |
| Ratio 0–1 | `{{ $value | humanizePercentage }}` | Nhân 100 hai lần |
| Percentage 0–100 | `{{ printf "%.1f" $value }}%` | Dùng `humanizePercentage` |
| Seconds | `{{ $value | humanizeDuration }}` | Đầu vào thực chất milliseconds |
| Bytes | `{{ $value | humanize1024 }}B` | Đầu vào đã đổi thành GiB |
| Requests/s | `{{ printf "%.2f" $value }} req/s` | Gọi là requests trong cửa sổ |
| CPU cores | `{{ printf "%.2f" $value }} cores` | Gọi là % máy không có mẫu số |
| Target count | `{{ printf "%.0f" $value }} targets` | Nhầm một sample `up=0` với số DOWN |
| UNIX timestamp seconds | `{{ $value | humanizeTimestamp }}` | Dùng trên duration/ratio |

Prometheus cảnh báo các hàm `humanize*` có thể thay đổi format giữa phiên bản; khi unit test cần so chuỗi cố định, `printf` thường dễ dự đoán hơn.

## 5. Kiểm tra nhãn sau aggregation trước khi viết annotation

Một annotation chỉ nhìn thấy **nhãn của phần tử kết quả** được `expr` trả về. PromQL có thể thay đổi tập nhãn đáng kể trước khi cảnh báo được tạo.

### 5.1. `sum by(...)` giữ những nhãn được liệt kê

```promql
sum by (cluster, service) (
  rate(http_requests_total{service="checkout"}[5m])
) > 120
```

Giả sử input có `cluster`, `service`, `instance`, `route`, `status`. Kết quả đã gộp theo cluster/service:

```text
{cluster="prod-a",service="checkout"} 145.7
```

Thông báo đúng:

```yaml
annotations:
  summary: 'Checkout traffic cao trên cluster {{ $labels.cluster }}'
  description: 'Service {{ $labels.service }} đang đạt {{ printf "%.1f" $value }} req/s.'
```

Thông báo sai phạm vi:

```yaml
annotations:
  summary: 'Instance {{ $labels.instance }} có traffic cao'
```

Vì `instance` **đã bị gộp bỏ**. Nếu thực sự muốn cảnh báo từng instance, đổi `sum by(cluster,service,instance)` theo yêu cầu. Nếu mục tiêu là service, không cần “khôi phục” nhãn instance qua template.

### 5.2. `sum without(...)` cũng có thể tạo tình huống ngược lại

```promql
sum without (pod) (
  rate(http_requests_total[5m])
) > 100
```

Chỉ bỏ `pod`; `route`, `status`, `method`, `instance` và mọi nhãn khác vẫn có thể chia nhóm. Không mặc định `without(pod)` là tương đương `by(service)`. Khi làm annotation, dùng raw PromQL Table để xem **tất cả labelsets** sau aggregation.

### 5.3. Vector matching không tự đưa nhãn RHS vào LHS

```promql
(
  rate(http_requests_total{job="checkout"}[5m]) > 10
)
and on(job, instance)
(
  up{job="checkout"} == 1
)
```

`and` là toán tử tập hợp, giữ series LHS có matching RHS; nó không tự mang nhãn từ RHS vào kết quả. Nếu RHS có `team` còn LHS không có, `$labels.team` trong annotation **không tự xuất hiện** chỉ vì biểu thức dùng `and`.

Nếu muốn enrich nhãn, cần metric metadata, vector matching số học/comparison phù hợp và kiểm tra uniqueness; không giả định set operator có tác dụng join labels.

### 5.4. Nhãn nguồn thay đổi do discovery/relabeling

Một `up` có thể mang `job`, `instance`, `cluster` và `namespace` được gắn bởi relabeling. Trong hệ khác, nhãn có thể là `kubernetes_namespace` hoặc `exported_instance`. Một annotation có thể render rỗng khi tên nhãn sai nhưng biểu thức vẫn active.

Quy trình xác minh:

```promql
up{job="checkout"}

count by (job,instance,cluster,namespace) (up{job="checkout"})
```

Đọc kết quả **Table** tại cùng evaluation time. Nếu alert thực dùng aggregate khác, chạy **nguyên văn `expr` trước so sánh** để quan sát output labels tương ứng. Không chỉ đọc nhãn từ metric nguồn rồi đoán chúng tồn tại sau `sum by`.

### 5.5. Alert labels thêm bởi rule có ảnh hưởng định danh

```yaml
labels:
  severity: warning
  team: checkout
annotations:
  summary: 'Service {{ $labels.service }} có lỗi'
```

`severity` và `team` được dùng để route và nhóm; chúng không biến các series metric gốc thành series mới có hai nhãn đó. Đừng dùng labels động như `observed_value` hoặc timestamp hiện tại để bổ sung “ngữ cảnh”. Annotation có thể đổi theo mỗi evaluation mà vẫn giữ identity ổn định.

## 6. Các ví dụ cảnh báo hoàn chỉnh có annotation hữu ích

Các rule dưới đây là **mẫu học tập**, dùng tên metric và labels giả định. Hãy xác nhận các metric đó thực sự tồn tại, và chỉ nạp rules sau khi kiểm tra bằng `promtool`.

### 6.1. Target scrape thất bại

```yaml
groups:
  - name: exporter-scrape
    interval: 30s
    rules:
      - alert: ExporterScrapeFailed
        expr: up{job="node-exporter"} == 0
        for: 5m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: 'Exporter không scrape được: {{ $labels.instance }}'
          description: >-
            Prometheus job {{ $labels.job }}, target {{ $labels.instance }}
            có up={{ printf "%.0f" $value }} liên tục trong ít nhất 5 phút.
            Kiểm tra DNS, mạng, cổng exporter, HTTP/TLS và scrape target.
          runbook_url: 'https://runbooks.example.org/prometheus/exporter-down'
```

**Dữ liệu annotation:** `$labels.instance` là target identity, `$labels.job` là job; `$value` bằng 0 vì `up==0` giữ sample 0. Nếu muốn “đã DOWN bao nhiêu phút”, phải dựa vào trạng thái alert `for`/lịch sử; `$value` không có duration.

**Giới hạn:** Nếu target bị xóa hoàn toàn khỏi service discovery, nó có thể không còn `up` và rule `up==0` **không kích hoạt** cho target đó. Cần alert missing inventory khác.

### 6.2. Mất toàn bộ targets của một job

```yaml
groups:
  - name: mandatory-targets
    rules:
      - alert: CheckoutTargetsAbsent
        expr: absent(up{job="checkout"})
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: 'Không còn target nào cho job checkout'
          description: >-
            Prometheus không thấy up{job="checkout"} trong ít nhất 2 phút.
            Kiểm tra service discovery, relabeling, cấu hình scrape
            và các endpoints kỳ vọng.
          runbook_url: 'https://runbooks.example.org/prometheus/target-absent'
```

Khi `absent(...)` có output, `$value` thường bằng 1 — tín hiệu **thiếu series**, không phải số targets bằng 1. Có thể có nhãn được suy từ selector trong một số dạng biểu thức; **không giả định `instance` còn tồn tại** khi job không có target. Do đó summary cố định ở cấp job là an toàn hơn việc dùng `$labels.instance`.

### 6.3. CPU process cao

```yaml
groups:
  - name: cpu-pressure
    rules:
      - alert: CheckoutProcessHighCPU
        expr: |
          rate(
            process_cpu_seconds_total{job="checkout"}[5m]
          ) > 1.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: 'CPU cao tại {{ $labels.instance }}'
          description: >-
            Process {{ $labels.instance }} của job {{ $labels.job }}
            dùng {{ printf "%.2f" $value }} CPU cores trung bình trong 5 phút,
            ngưỡng >1.5 cores. Kiểm tra CPU quota, số threads và workload.
          runbook_url: 'https://runbooks.example.org/runtime/process-cpu'
```

Với `process_cpu_seconds_total` là Counter, `rate(...[5m])` có đơn vị **CPU-seconds/giây**, gần tương đương số CPU cores được process sử dụng. Giá trị có thể >1 trên process nhiều luồng; **không gắn dấu %** khi chưa chuẩn hóa theo core/quota.

### 6.4. Disk available thấp

```yaml
groups:
  - name: filesystem-capacity
    rules:
      - alert: NodeFilesystemAvailableLow
        expr: |
          100 * (
            node_filesystem_avail_bytes{
              job="node-exporter",
              fstype!~"tmpfs|overlay"
            }
            /
            node_filesystem_size_bytes{
              job="node-exporter",
              fstype!~"tmpfs|overlay"
            }
          ) < 10
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: 'Disk sắp đầy: {{ $labels.instance }} / {{ $labels.mountpoint }}'
          description: >-
            Filesystem {{ $labels.device }} tại {{ $labels.mountpoint }}
            còn {{ printf "%.1f" $value }}% dung lượng available
            cho non-root (ngưỡng <10%, giữ 15 phút).
            Kiểm tra df, inode usage, reserved blocks và mount.
          runbook_url: 'https://runbooks.example.org/linux/disk-available'
```

**Kiểm tra:**
- `$value` đã là **0–100%**, nên dùng `printf` rồi thêm `%`, **không** dùng `humanizePercentage`.
- `node_filesystem_avail_bytes` khác `free_bytes` do reserved blocks; không gọi số này là “bytes đã dùng” nếu không kiểm tra nghĩa.
- Alert có thể sinh nhiều instance theo device/mountpoint; `instance`/`mountpoint` phải thực sự còn trong output và mount không phải duplicate/container overlay.
- Nếu filesystem size bằng zero hoặc source không còn sample, logic cần kiểm tra completeness riêng.

### 6.5. HTTP 5xx ratio tăng theo service

```yaml
groups:
  - name: http-sli
    interval: 30s
    rules:
      - alert: CheckoutHigh5xxRatio
        expr: |
          (
            sum by (cluster, service) (
              rate(http_requests_total{
                service="checkout",status=~"5.."
              }[5m])
            )
            /
            sum by (cluster, service) (
              rate(http_requests_total{
                service="checkout"
              }[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          severity: warning
          owner: checkout
        annotations:
          summary: '5xx cao ở {{ $labels.service }} / {{ $labels.cluster }}'
          description: >-
            Tỷ lệ 5xx {{ $value | humanizePercentage }}
            trong cửa sổ 5 phút, ngưỡng 5%.
            Kiểm tra lưu lượng mẫu số, logs, deployments và downstream.
          runbook_url: 'https://runbooks.example.org/services/checkout/http-5xx'
          dashboard_url: 'https://grafana.example.org/d/checkout-sli'
```

**Giới hạn rất quan trọng:** Nếu metric Counter chỉ tạo series cho HTTP status **đã xảy ra**, việc không có lỗi 5xx có thể khiến **tử số rỗng**, không tự có sample ratio 0. Không được khẳng định “không có alert là 0% lỗi” khi target/mẫu số cũng có thể vắng mặt.

**Mức độ chi tiết:** Vì `sum by(cluster,service)` đã bỏ `instance`/`route`, annotation không nêu “instance X gây lỗi”; nó nêu cấp service và hướng tới log/dashboard để điều tra.

### 6.6. p95 độ trễ HTTP qua classic histogram

```yaml
groups:
  - name: checkout-latency
    rules:
      - alert: CheckoutP95LatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (service, route, le) (
              rate(
                http_request_duration_seconds_bucket{
                  service="checkout"
                }[5m]
              )
            )
          ) > 0.75
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: 'p95 latency cao: {{ $labels.service }} {{ $labels.route }}'
          description: >-
            p95 hiện tại {{ $value | humanizeDuration }}
            (ước lượng từ classic histogram, cửa sổ 5 phút),
            vượt 0.75 giây liên tục trong 10 phút.
            Kiểm tra traces, tải, lỗi downstream và bucket coverage.
          runbook_url: 'https://runbooks.example.org/services/checkout/latency'
```

Công thức giữ `le` khi gộp bucket rates để `histogram_quantile` có cấu trúc classic histogram; output sau hàm giữ `service`, `route` nhưng không còn `le`. `$value` có đơn vị **seconds**. Không nói “request cụ thể mất $value” vì p95 là **ước lượng phân vị**, không phải duration của một trace riêng.

Với native histogram, công thức cần dùng metric native histogram phù hợp, không sao chép `_bucket` và `le` của classic histogram.

### 6.7. Backup quá lâu chưa thành công

```yaml
groups:
  - name: backup-freshness
    rules:
      - alert: CheckoutBackupStale
        expr: |
          time() - backup_last_success_timestamp_seconds{
            service="checkout"
          } > 3600
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: 'Backup checkout quá hạn trên {{ $labels.instance }}'
          description: >-
            Đã {{ $value | humanizeDuration }}
            kể từ backup thành công gần nhất (ngưỡng 1 giờ).
            Kiểm tra scheduler, backend lưu trữ và logs job backup.
          runbook_url: 'https://runbooks.example.org/backup/stale'
```

`$value` là **số giây tuổi của lần backup thành công**, không phải timestamp backup; vì vậy `humanizeDuration` đúng. Nhưng nếu metric `backup_last_success_timestamp_seconds` **biến mất**, alert trên có thể không tạo output. Cần kiểm tra missing metric/target riêng.

## 7. Phân biệt annotations với labels và alert identity

### 7.1. Những gì thay đổi fingerprint/định danh

Một alert instance được xác định theo tập nhãn của nó. Nhãn `alertname`, `severity`, `job`, `instance`, `cluster`... có thể tham gia vào alert identity và routing. Annotation như `summary`, `description` có thể thay đổi theo lần evaluation mà không tạo labelset khác.

**Không nên:**

```yaml
- alert: HighCPU
  expr: rate(process_cpu_seconds_total[5m]) > 0.8
  labels:
    severity: warning
    cpu_level: '{{ printf "%.3f" $value }}'
```

Vì `cpu_level` đổi từ 0.85 sang 0.86 mỗi lần query, có thể tạo alert identity mới, làm `for` bị reset và phá dedup.

**Nên:**

```yaml
- alert: HighCPU
  expr: rate(process_cpu_seconds_total[5m]) > 0.8
  labels:
    severity: warning
  annotations:
    current_cpu: '{{ printf "%.3f" $value }} cores'
```

### 7.2. Dynamic severity cũng cần rất thận trọng

Một số người muốn viết:

```yaml
labels:
  severity: '{{ if gt $value 0.95 }}critical{{ else }}warning{{ end }}'
```

Template label values được Prometheus hỗ trợ, nhưng **severity thay đổi đồng nghĩa alert labelset thay đổi**. Trong thực tế, nếu muốn cảnh báo warning/critical theo hai ngưỡng khác nhau, thường dễ kiểm soát hơn khi viết **hai rules với alertname/threshold/for rõ ràng**, đồng thời cấu hình Alertmanager inhibition hoặc dedup phù hợp để không spam.

Đừng dùng conditional severity chỉ để đổi màu thông báo nếu nó gây thay đổi identity vào mỗi spike.

### 7.3. Labels là routing, annotations là nội dung

| Dữ liệu | Nên nằm ở | Vì sao |
| --- | --- | --- |
| `severity="warning"` | Label | Phân tuyến và grouping |
| `team="checkout"` | Label | Owner / receiver routing |
| `service="checkout"` | Nhãn metric/rule | Identity của thành phần bị ảnh hưởng |
| CPU 0,93 cores hiện tại | Annotation | Giá trị biến động theo evaluation |
| Mô tả bước khắc phục | Annotation | Văn bản cho người trực |
| URL runbook | Annotation | Liên kết hướng dẫn |
| Request/trace ID ngẫu nhiên từng lần | Không dùng làm label metric/alert động | Cardinality, churn, privacy |
| Tên người trực đang on-call | Hệ quản lý lịch trực/Alertmanager | Thông tin thay đổi theo lịch, không phải metric sample |

### 7.4. Annotations không thay thế `expr`

Một annotation mô tả “quá ngưỡng 90%” nhưng expression là `>0.8` sẽ khiến người trực ca hiểu sai. Ngưỡng và phạm vi trong câu mô tả phải khớp **code thật**, không chỉ tài liệu.

Ví dụ:

```promql
100 * (1 - avg by(instance)(rate(node_cpu_seconds_total{mode="idle"}[5m]))) > 90
```

Lúc đó `$value` đã là **% 0–100**. Annotation:

```yaml
annotations:
  description: 'CPU bận {{ printf "%.1f" $value }}% (trung bình 5 phút), vượt 90%.'
```

Đừng dùng `humanizePercentage` vì giá trị đã ở thang 0–100.

## 8. Prometheus alert template khác Alertmanager notification template

Một sai sót thường gặp khi di chuyển template là dùng cú pháp của **một hệ thống trong hệ thống kia**. Cả hai đều dựa trên Go templates nhưng **ngữ cảnh dữ liệu khác nhau**.

### 8.1. Prometheus rule đang xử lý *một* alert instance

Trong file Prometheus rule:

```yaml
annotations:
  summary: 'Instance {{ $labels.instance }} lỗi, giá trị {{ $value }}'
```

Các biến `$labels`/`$value` thuộc context của **alert instance đang đánh giá**. Người viết không cần vòng lặp toàn bộ danh sách alerts trong một notification.

### 8.2. Alertmanager template đang xử lý nhóm notifications

Trong Alertmanager receiver (ví dụ fragment):

```yaml
receivers:
  - name: ops-email
    email_configs:
      - to: ops@example.org
        headers:
          subject: 'Cảnh báo: {{ .CommonLabels.alertname }}'
        text: |
          {{ range .Alerts }}
          {{ .Annotations.summary }}
          {{ .Annotations.description }}
          {{ end }}
```

Đây là ví dụ cho **Alertmanager**: `.Alerts` là danh sách alerts được nhóm, và mỗi alert có `.Labels`, `.Annotations`, `Status`, `StartsAt`... `.CommonLabels` đại diện cho các nhãn **chung của cả nhóm**. Nó **không** có ý nghĩa “labels của một sample đang được Prometheus rule đánh giá”.

Lưu ý rằng cấu hình thực của từng receiver (email, Slack, webhook) có **các trường và loại template được hỗ trợ khác nhau**; kiểm tra schema của phiên bản Alertmanager/receiver thật. Đoạn minh họa chỉ nêu khác biệt context, không phải cấu hình email production hoàn chỉnh.

### 8.3. Bảng quy chiếu hai context

| Nhu cầu | Prometheus alert rule | Alertmanager notification |
| --- | --- | --- |
| Tên target hiện tại | `{{ $labels.instance }}` | `{{ .Labels.instance }}` bên trong `range .Alerts` |
| Văn bản summary đã render | Tạo dưới `annotations.summary` | Đọc `{{ .Annotations.summary }}` |
| Nhãn chung của nhóm | Không có group notification | `{{ .CommonLabels.service }}` |
| Trạng thái firing/resolved của notification | Theo rule state/context alert | `{{ .Status }}` hoặc `.Alerts.Firing` |
| Giá trị PromQL hiện tại | `{{ $value }}` | Không mặc nhiên có `$value`; đưa giá trị vào annotation |
| Runbook link | Gán `runbook_url` | Đọc `.Annotations.runbook_url` trong từng alert |
| Danh sách alerts trong một notification | Không xử lý tại rule template | `{{ range .Alerts }}...{{ end }}` |

**Không copy** `{{ .CommonAnnotations.summary }}` vào Prometheus `annotations.summary`, vì trường đó là ngữ cảnh Alertmanager sau grouping. Ngược lại, không dùng `{{ $value }}` trong Slack template của Alertmanager nếu biến này chưa được khai báo ở đó.

### 8.4. Thông báo hợp nhất có thể che nhãn cá thể

Nếu Alertmanager nhóm 10 alerts vào một notification theo `service`, `.CommonLabels.instance` có thể không tồn tại vì mỗi alert có instance khác nhau. Muốn liệt kê từng target, phải vòng lặp `.Alerts` và đọc `.Labels.instance` của **từng alert**.

Đây là khác biệt tương tự `sum by` trong PromQL: khi tổng hợp/nối nhóm, cần biết nhãn nào còn chung và nhãn nào thuộc từng phần tử.

### 8.5. Không gán annotation cho routing

Một `team` trong annotation chỉ phục vụ hiển thị:

```yaml
annotations:
  team: checkout
```

Nó **không thay** label `team="checkout"` mà Alertmanager route matcher đang dùng. Nếu cần phân tuyến theo team, đặt **label ổn định** dưới `labels` của rule hoặc gắn từ metric/discovery theo thiết kế.

## 9. Zero, No data, `bool`, staleness và giá trị kỳ vọng

### 9.1. So sánh `bool` có thể biến mọi target thành alert active

```promql
up == bool 0
```

Biểu thức tạo 1 cho target DOWN, 0 cho target UP, nhưng **giữ cả các phần tử**. Một alerting rule kích hoạt dựa trên **sự có mặt của phần tử vector**, không dựa vào sample value có khác 0 hay không. Vì vậy, dùng trực tiếp `expr: up == bool 0` sẽ tạo alert instance cho cả những targets UP (value 0).

**Đúng:**

```promql
up == 0
```

Không có `bool` sẽ lọc bỏ targets UP; phần tử còn lại mang value 0. Annotation `{{ $value }}` có thể hiển thị 0, nhưng alert vẫn đúng vì đó là **một phần tử vừa thỏa điều kiện filter**.

### 9.2. Metric biến mất thì annotation cũng không có gì để render

Nếu expression rỗng, Prometheus **không tạo alert instance** từ expression đó. Không có chuyện annotation “cứ có nhãn từ scrape cũ rồi tự hiển thị”. Ví dụ:

```promql
rate(http_requests_total{job="checkout"}[5m]) > 100
```

có thể rỗng vì Counter không còn, chỉ có một sample, selector sai hoặc data stale. Alert “không firing” trong trường hợp đó không chứng minh traffic thấp.

Cần một rule riêng giám sát dữ liệu bắt buộc mất:

```promql
absent(up{job="checkout"})
```

và đối chiếu inventory nếu muốn phát hiện mất **một số** targets trong khi những target khác vẫn còn.

### 9.3. `$value` có thể là 0, NaN hoặc Inf trong các biểu thức khác nhau

Một số ví dụ:

```promql
up == 0

100 * (1 - node_filesystem_avail_bytes / node_filesystem_size_bytes) > 90

sum(rate(http_requests_total[5m]))
/
sum(rate(http_requests_total[5m]))
```

Ở biểu thức thứ nhất, sample value của alert là **0** nếu target down. Ở biểu thức thứ hai, sample value là **percentage 0–100**. Ở biểu thức thứ ba, nếu mẫu số = 0, output có thể là `NaN`; nếu input rỗng, nó có thể không có phần tử.

Đừng tự render “0%” cho tình huống thiếu dữ liệu hoặc mẫu số 0. Cần thiết kế chính sách data completeness và ý nghĩa cảnh báo riêng.

### 9.4. Annotation nên mô tả dữ kiện, không suy nguyên nhân

Không nên:

```yaml
annotations:
  description: 'Database chết làm p95 tăng.'
```

khi `expr` chỉ đo p95 HTTP. Nên:

```yaml
annotations:
  description: 'p95 tăng; kiểm tra downstream spans, database latency, traffic và rollout gần nhất.'
```

Một trace hoặc log có thể hỗ trợ xác định nguyên nhân, nhưng annotation phải tránh khẳng định điều không được PromQL expression chứng minh.

### 9.5. Alert state và giá trị hiển thị không đồng nhất

Một alert có `for: 10m` ở trạng thái **pending** từ lúc biểu thức lần đầu đúng; `$value` được đánh giá theo sample ở từng vòng và có thể thay đổi trong 10 phút. Khi chuyển sang firing, **không nhất thiết** `$value` là giá trị ngay lần đầu xuất hiện.

Nếu tình huống dao động, `keep_firing_for` có thể giữ trạng thái firing sau khi điều kiện không còn thỏa; đó là điều khiển **state** của alert, không phải phép nội suy sample value. Khi viết description, tránh nói “mức đo luôn là X trong đúng 10 phút” nếu rule chỉ yêu cầu điều kiện `expr` đúng qua các lần đánh giá.

## 10. Truy vấn phụ trong template: có thể dùng nhưng không nên lạm dụng

Prometheus hỗ trợ hàm `query` trong alert field templates. Nó có thể query database Prometheus để điền thông tin bổ sung, nhưng **không trả range vector trực tiếp** và có chi phí riêng. Thường tốt hơn là để `expr` tính đúng giá trị rồi dùng `$value`.

### 10.1. Trường hợp bình thường không cần query phụ

Với một alert:

```promql
sum by (cluster,service) (
  rate(http_requests_total{service="checkout"}[5m])
) > 100
```

giá trị alert đã là request rate theo service/cluster. Annotation:

```yaml
annotations:
  description: 'Đang đạt {{ printf "%.2f" $value }} req/s.'
```

rõ ràng, nhanh và dùng đúng sample của alert. Không cần chạy `query` lần nữa để lấy chính con số đó.

### 10.2. Cách dùng `query` và kiểm tra kết quả rỗng

Một ví dụ tối giản:

```yaml
annotations:
  context: >-
    {{ with query "count(up{job='node-exporter'})" }}
    Hiện có {{ . | first | value | printf "%.0f" }} target series.
    {{ else }}
    Không truy vấn được số target series tại thời điểm đánh giá.
    {{ end }}
```

Đây chỉ là ví dụ template: `query` trả danh sách samples; `with` kiểm tra danh sách có phần tử trước khi dùng `first`; `first` lấy một sample, `value` lấy giá trị sample.

**Không nên dùng vào phần bắt buộc của alert production khi không cần thiết**, vì:
- Thêm một truy vấn theo mỗi alert/evaluation, tăng chi phí khi có hàng nghìn alerts.
- Một query có thể rỗng vì selector sai, chưa scrape hoặc metric stale.
- `first` trên danh sách rỗng nếu không kiểm tra có thể tạo lỗi render.
- Giá trị lấy từ query phụ có thể không cùng bộ nhãn hoặc câu hỏi với `expr` chính.
- Nội dung có thể thay đổi không đồng bộ nếu nguồn query và alert có thời điểm/phạm vi khác.

### 10.3. Truy vấn động bằng nhãn có rủi ro

Có thể dùng `printf` kết hợp `query` để lập biểu thức theo `$labels.instance`, nhưng phải tính đến escape, ký tự đặc biệt trong label value và thao tác query trên dữ liệu không tin cậy.

Không đưa một nhãn chứa dấu ngoặc kép, backslash hoặc regex metacharacters trực tiếp vào một query string rồi giả định sẽ được escape đúng. Với nhiều alerts, cách làm này cũng gây query fan-out. Nếu thông tin cần thiết cho điều tra, thường tốt hơn:
- Thêm nhãn identity ổn định vào biểu thức bằng thiết kế metric/discovery.
- Tạo recording rule riêng để tính chỉ số dùng chung.
- Dùng đường dẫn dashboard Explore với label filters được encode, thay vì query phụ chạy ở lúc alert evaluation.

### 10.4. Template functions và tính ổn định

Tài liệu Prometheus hỗ trợ nhiều hàm như `first`, `label`, `value`, `sortByLabel`, `humanize*`, `title`, `toUpper`, `toLower`, `urlQueryEscape`, `graphLink` và `tableLink`.

- `humanize*` giúp đọc nhanh nhưng text không bảo đảm ổn định giữa Prometheus versions.
- `printf` theo Go template cho kết quả dễ kiểm thử hơn với precision cụ thể.
- `graphLink`/`tableLink` tạo **đường dẫn** expression browser; nếu cần URL tuyệt đối phải ghép với base URL phù hợp, xác minh reverse proxy/path prefix.
- Chỉ dùng các hàm được tài liệu **alert field templates** hỗ trợ, không copy những hàm chỉ dùng trong console template.

## 11. Runbook URL, dashboard URL và an toàn dữ liệu

Annotation link có thể giúp người trực ca rút ngắn thời gian xử lý, nhưng URL sai hoặc chứa secret nguy hiểm hơn annotation thiếu link.

### 11.1. URL runbook cố định dễ kiểm soát

```yaml
annotations:
  runbook_url: 'https://runbooks.example.org/prometheus/target-down'
  dashboard_url: 'https://grafana.example.org/d/target-health'
```

Đường dẫn trong ví dụ là **placeholder domain**; dùng URL thực có owner và quyền truy cập phù hợp trong hệ thống triển khai. URL cố định thường an toàn hơn tự xây URL từ hàng chục labels.

### 11.2. Liên kết theo `instance` phải encode query parameter

```yaml
annotations:
  dashboard_url: >-
    https://grafana.example.org/d/node-health?var-instance={{ $labels.instance | urlQueryEscape }}
```

`urlQueryEscape` dùng để encode giá trị nhãn khi đặt trong query parameter URL. Không dùng `{{ $labels.instance }}` trực tiếp nếu giá trị có ký tự `:`, `/`, dấu cách hoặc ký tự đặc biệt. Biểu thức này vẫn cần Grafana dashboard có biến `instance` đúng tên và scope.

Nếu dashboard còn cần `cluster`/`job`, thêm biến tương ứng và encode từng giá trị; đừng để một `instance` nội bộ trùng giữa clusters dẫn người trực tới sai máy.

### 11.3. Không nhúng bí mật hoặc dữ liệu cá nhân

Tránh đưa vào annotation:

- Token, API key, password, bearer Authorization, session cookies.
- Địa chỉ có chứa query parameters bí mật hoặc raw user IDs không cần thiết.
- Body request, SQL payload, email/người dùng hoặc dữ liệu nhạy cảm từ labels.
- Link công khai trỏ thẳng vào hệ thống nội bộ không có authentication.

**Trace ID** thường dùng cho correlation, nhưng cũng nên truyền qua giao diện tracing có RBAC, không biến nó thành metric label động chứa thông tin của từng request.

Khi sử dụng `$externalURL`, xác minh external URL đã trỏ đúng giao diện Prometheus qua reverse proxy/TLS; không mặc định URL này được phép mở từ máy người nhận hoặc sẽ chứa token đăng nhập.

### 11.4. Annotations không phải nguồn sự thật của tình trạng alert

Một annotation ghi “đã DOWN 5 phút” dựa trên `for: 5m` là diễn giải yêu cầu liên tục qua rule evaluations. Nó không lưu chính xác timestamp từng scrape lỗi và không thay thế logs. Đừng tạo URL hoặc description khẳng định “last failure at” từ `$value` nếu biểu thức không tính timestamp.

## 12. Kiểm tra `promtool check rules` và `promtool test rules`

**Tự kiểm thử là phần quan trọng của bài này.** Một YAML parse được vẫn có thể render sai `$labels`, ghi sai đơn vị hoặc dùng nhãn đã bị aggregate mất.

### 12.1. Tách rule file và test file trong lab

Trong một **workspace học tập riêng** (không phải module Markdown được giao), người học có thể tạo hai file: `alerts.yml` và `test.yml`. Các khối code sau là **nội dung minh họa để người học thực hành**; chúng không được worker tạo thành file bên ngoài nhiệm vụ.

File `alerts.yml`:

```yaml
groups:
  - name: demo-annotations
    interval: 1m
    rules:
      - alert: DemoTargetDown
        expr: up{job="demo"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: 'Target {{ $labels.instance }} DOWN'
          description: 'Job {{ $labels.job }}, up={{ printf "%.0f" $value }}; chờ 2 phút.'
          source_cluster: '{{ $externalLabels.cluster }}'
```

**Phân tích:**
- `expr` trả phần tử `up` có giá trị 0, nên `$value=0` khi có alert.
- `for:2m` yêu cầu điều kiện liên tục trong ít nhất 2 phút qua rule evaluations.
- `source_cluster` là **annotation** lấy external label `cluster` trong ngữ cảnh template; không phải nhãn alert được thêm để route.

File `test.yml`:

```yaml
rule_files:
  - alerts.yml

evaluation_interval: 1m

tests:
  - name: demo-down-annotations
    interval: 1m
    external_labels:
      cluster: lab-a
    input_series:
      - series: 'up{job="demo",instance="demo-a:9100"}'
        values: '0 0 0 0 1'
    alert_rule_test:
      - eval_time: 1m
        alertname: DemoTargetDown
        exp_alerts: []

      - eval_time: 2m
        alertname: DemoTargetDown
        exp_alerts:
          - exp_labels:
              job: demo
              instance: 'demo-a:9100'
              severity: warning
            exp_annotations:
              summary: 'Target demo-a:9100 DOWN'
              description: 'Job demo, up=0; chờ 2 phút.'
              source_cluster: lab-a

      - eval_time: 4m
        alertname: DemoTargetDown
        exp_alerts: []
```

**Dự kiến:** Tại 1 phút alert còn pending nên `exp_alerts` rỗng (test chỉ assert firing). Tại 2 phút nó firing, annotations đã được render đúng. Tại 4 phút `up=1` nên không còn firing theo rule ví dụ.

Đây là **bộ test tham khảo**, chưa được chạy trong nhiệm vụ soạn bài. Kết quả có thể thay đổi nếu người học đổi interval, start timestamp, values hoặc Prometheus version; cần chạy thật và điều chỉnh theo công cụ đang cài.

### 12.2. Kiểm tra cú pháp và chạy unit test

```bash
promtool check rules alerts.yml
promtool test rules test.yml
```

`promtool check rules` kiểm tra cấu trúc/syntax của rules và phát hiện nhiều lỗi parse/format, nhưng **không đủ chứng minh annotation đúng về nghiệp vụ**. `promtool test rules` chạy mô phỏng dữ liệu và so `exp_labels`/`exp_annotations` ở thời điểm được chỉ định.

Khi bài test fail, đọc phần expected/actual, kiểm tra:
- Thời điểm đánh giá có đủ `for` chưa?
- `exp_labels` có chứa đúng các nhãn expression/rule không?
- `$value` là 0 hay 1 khi dùng comparison với/không `bool`?
- `external_labels` có thực sự được đặt trong test group?
- Annotation có thêm xuống dòng/khoảng trắng do `|`/`>-`/Go template không?
- Format numeric có làm tròn khác với expected text không?

### 12.3. Cố ý tạo một test fail để hiểu giá trị của testing

Thay `summary` trong file test thành:

```yaml
summary: 'Target demo-b:9100 DOWN'
```

trong khi input series mang `instance="demo-a:9100"`. `promtool test rules` phải cho thấy **annotation expected khác actual**, dù `expr` và `for` vẫn hợp lệ. Đây là minh chứng rằng unit test không chỉ kiểm tra cú pháp mà còn kiểm tra chính xác nội dung người nhận sẽ đọc.

Sau khi thử, trả expected về `demo-a:9100`.

### 12.4. Kiểm thử nhãn sau aggregation

Tạo một rule thứ hai (nếu muốn mở rộng lab) có expression:

```promql
count by (job) (up{job="demo"}) > 0
```

Output chỉ giữ `job`, nên annotation `{{ $labels.instance }}` không còn phản ánh target nào. Unit test nên assert summary ở cấp job, không chứa instance. Phần này được giao như bài mở rộng, không bao gồm trong hai file lab tối thiểu ở trên.

### 12.5. Kiểm thử missing data và `bool`

Thử lần lượt các thay đổi trên bản sao lab:

- Đổi series giá trị từ `0 0 0 0 1` thành `1 1 1 1 1`; alert `up==0` không nên firing.
- Đổi `expr` thành `up{job="demo"} == bool 0`; **cả giá trị 1 lẫn 0 đều tạo phần tử**, nên có nguy cơ alert luôn active; quan sát test fail.
- Tạo một series bị stale hoặc missing theo cú pháp test framework; phân biệt “không có data” với “có sample up=0”.
- Đổi `for:2m` thành `for:3m`; khẳng định tại phút 2 alert còn pending.
- Đổi annotation từ `printf "%.0f"` sang `printf "%.2f"` và sửa expected string `0.00` để thấy test bắt formatting.

**Không chạy những thử nghiệm này trên rules production chưa có phân tuyến an toàn.** Dùng unit test hoặc môi trường staging.

## 13. Kiểm tra annotations khi Prometheus đang chạy

Unit test có thể xác nhận logic ở môi trường giả lập; sau khi triển khai, cần kiểm tra output đang được server tạo.

### 13.1. Xem mục Alerts trong Prometheus

Vào giao diện **Alerts** của Prometheus:

- Tìm rule group và alert name.
- Xem trạng thái **inactive**, **pending**, **firing**.
- Với alert đang active, xem labels/annotations đã render và evaluation status.
- So output value với query `expr` chạy tại **cùng timestamp**; không so một query “now” với log cũ mà kết luận nhãn/value sai.

Prometheus cũng tạo synthetic time series:

```promql
ALERTS{alertname="DemoTargetDown",alertstate="pending"}

ALERTS{alertname="DemoTargetDown",alertstate="firing"}
```

Giá trị series `ALERTS` thường là **1 khi alert ở trạng thái tương ứng**. Nó **không phải `$value`** của expression gốc; muốn xem numeric expression value phải đọc alert detail hoặc chạy expression.

### 13.2. Dùng Prometheus Alerts API

Ví dụ:

```bash
curl -s 'http://127.0.0.1:9090/api/v1/alerts'
```

Response thành công (minh họa rút gọn) có thể chứa:

```json
{
  "status": "success",
  "data": {
    "alerts": [
      {
        "labels": {
          "alertname": "DemoTargetDown",
          "job": "demo",
          "instance": "demo-a:9100",
          "severity": "warning"
        },
        "annotations": {
          "summary": "Target demo-a:9100 DOWN",
          "description": "Job demo, up=0; chờ 2 phút.",
          "source_cluster": "lab-a"
        },
        "state": "firing",
        "value": "0e+00",
        "activeAt": "2026-12-06T00:00:00Z"
      }
    ]
  }
}
```

**Không coi JSON trên là kết quả của máy thật**. API `/api/v1/alerts` trả những alerts đang active; response có thể trống nếu rule không firing/pending hoặc server khác đang đánh giá rules. Theo tài liệu, endpoint này có lưu ý ổn định riêng so với API v1 nói chung, nên các clients cần kiểm tra schema theo phiên bản Prometheus.

### 13.3. Kiểm tra Alertmanager riêng

Sau khi Prometheus có alert active và gửi sang Alertmanager, cần xem:

- Alert có được gửi tới đúng Alertmanager instance/tenant không?
- Labels dùng cho routing như `severity`, `team` có đúng không?
- Annotations đã render xuất hiện trong alert payload không?
- Template email/Slack đang đọc `.Annotations.summary` hay nhầm `$labels`?
- Alertmanager có **silence**, **inhibition**, grouping hoặc routing khiến notification không được gửi không?

**Prometheus firing không đồng nghĩa sẽ có một tin nhắn Slack ngay.** Alertmanager có `group_wait`, `group_interval`, `repeat_interval` và chính sách routing/silence/inhibition độc lập. Không chỉnh annotation để giải quyết vấn đề notification bị silence.

### 13.4. Quan sát sai nhãn theo từng lớp

Nếu Prometheus Alerts UI hiển thị đúng summary, nhưng Slack sai:

1. **Rule annotation** có thể đã render đúng.
2. Alertmanager grouping có thể dùng `.CommonAnnotations` của một nhóm nhiều alerts và không còn giá trị chung.
3. Receiver template có thể dùng nhầm `.CommonLabels.instance` cho một nhóm instances khác nhau.
4. Notification channel có thể trim/escape Markdown/HTML theo cách riêng.

Dùng dữ liệu nhận từ Alertmanager và receiver template để xác định lớp hỏng; không sửa nhầm PromQL query có sẵn đúng.

## 14. Cách viết annotations có thể mở rộng và chịu được thay đổi

### 14.1. Template ngắn thường tốt hơn template quá thông minh

Annotation được render theo chu kỳ evaluation của các alert instances. Nếu viết nhiều truy vấn phụ hoặc vòng lặp dài trong template, một rule có thể làm tăng tải cho Prometheus và khiến thao tác kiểm thử khó tái lập. Theo tài liệu Prometheus, **template query** nên lightweight; với ngữ cảnh phức tạp, liên kết tới console/dashboard.

**Ưu tiên thứ tự:**
1. Dùng các nhãn hiện có của alert instance.
2. Dùng `$value` và formatter phù hợp.
3. Dùng runbook/dashboard có thể truy cập.
4. Chỉ khi thật sự cần mới dùng `query` phụ hoặc logic template phức tạp.

### 14.2. Không đưa nhiều thông tin biến động vào summary

Summary nên nêu **đối tượng và triệu chứng**:

```yaml
summary: 'Checkout 5xx cao trên {{ $labels.cluster }}'
```

Description mới đặt giá trị biến động:

```yaml
description: 'Hiện tại {{ $value | humanizePercentage }} trên cửa sổ 5 phút.'
```

Điều này giúp grouping/notification dễ đọc. Một summary mang 10 chữ số đo mỗi phút thường khó quét khi đang on-call.

### 14.3. Nhãn định danh phải bền vững

Khi chuyển từ instance-based sang pod-based discovery, `instance` có thể đổi theo IP/cổng. Nếu runbook dựa vào `instance`, nên thêm hướng dẫn tương quan Pod/namespace hoặc dashboard lọc bằng labels ổn định. Không tự thay `$labels.instance` bằng `$labels.pod` nếu biểu thức không còn nhãn Pod sau aggregation.

### 14.4. Không để annotation nói quá điều kiện alert

Với rule `expr: up==0` và `for:5m`, câu “không scrape được 5 phút” là mô tả điều kiện pending→firing. Nhưng câu “dịch vụ mất toàn bộ traffic 5 phút” **không được chứng minh** bằng `up`.

Với rule p95 latency, câu “database là nguyên nhân” không được chứng minh bằng histogram đơn lẻ. Cần viết “kiểm tra database, RPC spans...” như bước điều tra, không phải kết luận.

### 14.5. Data completeness không được giấu bằng annotation đẹp

Nếu metric mất do rollout sai label, expression trả vector rỗng và không có alert để render. Một annotation có runbook hoàn chỉnh không giúp điều kiện kích hoạt khi dữ liệu không còn. Luôn tách:
- Alert metric health/target scrape.
- Alert missing metric/inventory.
- Alert SLI như high 5xx, p95 và capacity.

Phạm vi mỗi alert phải được nói rõ trong annotation. Không gắn “all healthy” vào việc một SLI alert không firing.

## 15. Runbook xử lý lỗi annotation và notification

### 15.1. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và sửa |
| --- | --- | --- |
| `summary` có tên target rỗng | `$labels.instance` không tồn tại sau aggregation hoặc tên nhãn khác | Chạy `expr` dạng Table, xem labelsets, đổi annotation hoặc grouping |
| Alert của service lại ghi tên Pod ngẫu nhiên | Query gộp nhãn theo service nhưng annotation nghĩ còn Pod | Giữ thông báo ở cấp service hoặc đổi expr per-pod có chủ đích |
| `$value` trên alert DOWN hiển thị 0 | `up==0` giữ sample value 0 | Giải thích 0 là scrape status, không gọi là 0 phút DOWN |
| `$value` hiển thị 1 cho `absent` | `absent` tạo tín hiệu hiện diện khi selector rỗng | Không gọi 1 là số target mất; mô tả missing metric |
| CPU 250% xuất hiện | Dùng CPU cores ×100 nhưng ghi % host | Kiểm tra đơn vị; ghi 2,5 cores hoặc chuẩn hóa theo quota |
| Tỷ lệ 5xx 750% thay vì 7,5% | Ratio đã nhân 100 rồi `humanizePercentage` | Chỉ chuyển đổi một lần |
| p95 hiện “750s” trong khi số đo là 750 ms | Expression đã ×1000 rồi gọi `humanizeDuration` | Nếu ms dùng `printf` và hậu tố ms |
| Annotation chỉ chứa ký tự template thô | Template bị escape hoặc sinh sai bởi Helm/Terraform | Xem YAML cuối cùng Prometheus nhận, kiểm tra template layer |
| `promtool check rules` PASS nhưng thông báo sai | Syntax đúng nhưng thiếu nhãn/đơn vị sai | Thêm `promtool test rules` với `exp_annotations` |
| `promtool test rules` FAIL ở description | Khác whitespace, precision, label value hoặc for timeline | Đọc actual/expected, kiểm tra `|`/`>-` và `printf` |
| Description biến mất sau rollout | Nhãn bị relabel/drop hoặc metric đổi tên | Xem raw metric labels và evaluation result |
| Template `first` lỗi khi metric không có | `query` trả danh sách rỗng | Dùng `with query` kiểm tra trước, hoặc bỏ query phụ |
| Prometheus UI đúng, Slack sai | Alertmanager notification template dùng sai context | Kiểm tra `.Alerts`, `.Annotations` và receiver template |
| Alert firing nhưng không nhận tin nhắn | Silence/inhibition/routing/group_wait hoặc kênh lỗi | Kiểm tra Alertmanager; không sửa PromQL/annotation vô cớ |
| Alert liên tục pending lại | Label được template hóa theo giá trị động | Dời `current_value` sang annotation, giữ label identity ổn định |
| Rule khởi động nhưng không thấy alert | Expr rỗng, thiếu sample, `for` chưa đủ | Chạy `expr`, xem rule state, scrape health, `count_over_time` |
| Link Grafana mở sai instance | URL thiếu encode hoặc thiếu cluster scope | `urlQueryEscape` và biến Grafana đúng identity |
| Annotation lộ token hoặc thông tin riêng | Dùng raw labels / URL có secrets | Xóa secrets, áp dụng RBAC, chỉ nhúng thông tin cần xử lý |
| Ngôn ngữ/văn bản biến đổi sau nâng cấp | Formatter `humanize*` khác phiên bản | Dùng `printf` cho assert ổn định hoặc cập nhật expected |
| Alerts grouped mất nhãn instance | `.CommonLabels` chỉ gồm nhãn chung | `range .Alerts` và đọc từng `.Labels.instance` |

### 15.2. Quy trình điều tra tuần tự

1. **Xác nhận rule hiện tại:** đọc tên alert, `expr`, `for`, `labels`, `annotations` và nhịp group; đừng mở nhầm bản đã bị thay bởi GitOps.
2. **Kiểm tra PromQL độc lập:** chạy `expr` ở cùng evaluation timestamp, xem sample values và **tập nhãn output**.
3. **Kiểm tra đơn vị:** ghi rõ `$value` là cores, seconds, bytes, req/s, ratio hay percent.
4. **Kiểm tra missing data:** có sample zero hay vector rỗng? Target down hay không còn target trong discovery?
5. **Kiểm tra YAML cuối cùng:** nếu có Helm/Jsonnet/Terraform hoặc một pipeline generate file, xem template của Prometheus có còn nguyên `{{ ... }}` không.
6. **Kiểm tra syntax:** chạy `promtool check rules` trên bản YAML đã render cuối cùng, không chỉ bản template source.
7. **Kiểm tra output dự kiến:** dùng `promtool test rules` với input series và `exp_annotations` cho các giá trị cụ thể.
8. **Quan sát runtime:** Prometheus Alerts UI hoặc `/api/v1/alerts` xác nhận labels/annotations/`value` thực tế.
9. **Kiểm tra Alertmanager:** nếu Prometheus có annotation đúng, xác minh group routing/silencing/inhibition/notification template và receiver.
10. **Kiểm tra liên kết:** runbook/dashboard URL có thể mở từ môi trường người trực và có quyền truy cập phù hợp?
11. **Kiểm tra cardinality/identity:** labels có thay đổi do giá trị động hoặc số alert tăng sau đổi grouping không?
12. **Ghi kết quả:** nêu lỗi ở lớp PromQL, template, YAML generator, Prometheus rules hay Alertmanager delivery; không ghi chung chung “cảnh báo sai”.

### 15.3. Phiếu kiểm chứng cho một alert

```text
ALERT_NAME:
PROMETHEUS_DATASOURCE:
RULE_FILE / GROUP:
EXPR:
EVAL_TIMESTAMP_UTC:
RESULT_LABELS:
RESULT_VALUE / UNIT:
FOR / EVALUATION_INTERVAL:
EXPECTED_SUMMARY:
EXPECTED_DESCRIPTION:
EXPECTED_RUNBOOK_URL:
EXTERNAL_LABELS_VERIFIED:
ALERTMANAGER_ROUTE:
PROMTOOL_CHECK_RESULT:
PROMTOOL_TEST_RESULT:
PROMETHEUS_RUNTIME_RESULT:
MISSING_DATA_POLICY:
SECURITY / DATA_CLASSIFICATION:
FINAL_DECISION: PASS | NEEDS_FIX | INSUFFICIENT_DATA
```

Một alert mới chỉ được kiểm tra “file YAML parse thành công” chưa đủ để ghi PASS khi chưa có bằng chứng annotation render đúng trên dataset kỳ vọng.

## 16. Bài tập tình huống có đáp án

### Bài 1 — Nhãn instance sau `sum by`

Rule:

```yaml
- alert: HighRequests
  expr: sum by(service) (rate(http_requests_total[5m])) > 100
  annotations:
    summary: 'Instance {{ $labels.instance }} đang cao'
```

**Hỏi:** Lỗi gì?

**Đáp án:** `sum by(service)` đã loại `instance`, nên alert không biết instance nào gây số liệu tổng. Đổi summary thành “Service {{ $labels.service }} có request rate cao” hoặc đổi `expr` thành per-instance khi yêu cầu thật là phát hiện instance.

### Bài 2 — `$value` từ phép so sánh

`expr: up == 0` tạo alert cho một target. `$value` bằng bao nhiêu?

**Đáp án:** **0**, vì `==` không `bool` lọc series nhưng vẫn giữ value gốc. Không coi 0 là false theo Boolean để kết luận alert không nên active.

### Bài 3 — Dùng `bool` làm alert

Rule `expr: up == bool 0`. Vì sao nguy hiểm?

**Đáp án:** So sánh `bool` vẫn giữ cả targets `up=1` (với output value 0) lẫn targets `up=0` (output value 1). Prometheus alerting dựa trên **sự hiện diện của vector elements**, nên có thể tạo alert cho cả healthy targets. Dùng `expr: up == 0` khi muốn chỉ targets DOWN.

### Bài 4 — Ratio vs percent

`expr` trả `0.075` cho error ratio, annotation dùng:

```yaml
description: 'Lỗi {{ printf "%.2f" $value }}%'
```

**Đáp án:** Kết quả là “0.07%” hoặc “0.08%” tùy rounding, **không phải 7,5%**. Dùng `humanizePercentage` trên ratio hoặc `printf "%.1f"` với `$value` đã được PromQL nhân 100.

### Bài 5 — CPU cores vs %

`expr: rate(process_cpu_seconds_total[5m]) > 2`, `$value=2.5`, annotation ghi “CPU 2.5%”. Có đúng không?

**Đáp án:** Không. `rate(process_cpu_seconds_total)` ≈ **2,5 CPU cores**. Đơn vị % của một core nếu nhân 100 có thể là 250%; muốn % host/quota cần thêm mẫu số phù hợp.

### Bài 6 — Duration

`expr` trả p95 bằng `0.72` giây, annotation muốn ghi milliseconds bằng `printf "%.0f" $value` và hậu tố ms.

**Đáp án:** Sai vì sẽ hiển thị “1 ms”. Phải đổi expression sang ms (`*1000`) rồi format ms, hoặc giữ seconds và dùng `humanizeDuration`.

### Bài 7 — Mất toàn bộ target

`expr: absent(up{job="checkout"})` firing; annotation dùng `$labels.instance`.

**Đáp án:** Không có một instance cụ thể để đưa vào thông báo. `absent` báo toàn bộ selector rỗng; dùng summary cấp job và liên kết đến Service Discovery/runbook, không suy một instance từ sự vắng mặt.

### Bài 8 — Dynamic label value

Rule `labels: {cpu: '{{ printf "%.2f" $value }}'}` được thêm để hiển thị mức CPU. Rủi ro?

**Đáp án:** Label `cpu` thay đổi theo số đo, làm alert identity thay đổi, gây reset pending và kém dedup. Chuyển mức CPU sang `annotations`, giữ labels định danh ổn định.

### Bài 9 — Nhầm Alertmanager và Prometheus

Slack template trong Alertmanager dùng `{{ $labels.instance }}` nhưng không có biến tương ứng.

**Đáp án:** Trong Alertmanager, đọc từng alert bằng `{{ range .Alerts }}{{ .Labels.instance }}{{ end }}` hoặc dùng `.CommonLabels` khi nhãn thực sự chung. `$labels` là shortcut trong Prometheus alert field template, không mặc định có trong Alertmanager notification template.

### Bài 10 — Ngưỡng trong description không khớp `expr`

Rule `expr: error_ratio > 0.05`, description ghi “vượt ngưỡng 10%”.

**Đáp án:** Annotation sai hợp đồng. Ngưỡng đúng là 5% nếu `error_ratio` ở thang 0–1. Sửa text hoặc điều chỉnh `expr` theo SLO được phê duyệt; cần test để phát hiện drift.

### Bài 11 — `promtool check rules` đã đủ chưa?

Một rule YAML parse tốt nhưng summary nhắc `$labels.namespace` đã bị aggregate mất.

**Đáp án:** Chưa đủ. `check rules` chủ yếu xác minh syntax/schema; dùng `promtool test rules` với `exp_annotations` và các labels sau aggregation để kiểm tra văn bản thực.

### Bài 12 — Có rule firing nhưng không nhận thông báo

Prometheus API có alert state `firing`, annotation đúng, nhưng không có Slack message.

**Đáp án:** Điều tra Alertmanager routing, receiver, silences, inhibitions, grouping, `group_wait`, connectivity và channel credentials. Không thay đổi annotation hoặc tắt `for` khi nguyên nhân thuộc tầng delivery.

### Bài 13 — Một alert, nhiều targets

Alertmanager grouping theo `service`, receiver template dùng `.CommonLabels.instance` nhưng thông báo không hiện tên instance.

**Đáp án:** Instance khác nhau giữa các alerts nên không phải common label. Trong receiver template, lặp qua `.Alerts` và hiển thị `.Labels.instance` của từng alert.

### Bài 14 — Template query phụ trả rỗng

Annotation dùng `{{ query "some_metric" | first | value }}` và đôi khi render lỗi.

**Đáp án:** `query` có thể trả danh sách rỗng; cần `with query ...` trước khi dùng `first` hoặc tránh query phụ. Đừng coi lỗi template là bằng chứng metric `$value` có vấn đề.

### Bài 15 — Biến external label không có

Một rule dùng `$externalLabels.region` nhưng Prometheus không cấu hình `global.external_labels.region`.

**Đáp án:** Không có giá trị region để chèn; sửa cấu hình nguồn metadata nếu cần hoặc bỏ tham chiếu. Không tự suy region từ instance name/IP trong annotation.

### Bài 16 — Link Grafana chứa ký tự đặc biệt

Instance `10.0.0.1:9100` được nối trực tiếp vào query string URL. Cần gì?

**Đáp án:** Dùng `urlQueryEscape` trên giá trị nhãn và đảm bảo tên biến Grafana, cluster scope đúng. Không đưa user-controlled raw string vào URL/PromQL bằng phép nối tùy tiện.

### Bài 17 — Backup freshness

Rule `expr: time() - backup_last_success_timestamp_seconds > 3600`, `$value=7200`. Annotation cần hiển thị thời gian đã trôi.

**Đáp án:** `$value` là **7200 giây** ≈ 2 giờ, nên dùng `humanizeDuration`. Không dùng `humanizeTimestamp` vì 7200 không phải thời điểm backup trên Unix timeline.

### Bài 18 — Runbook nêu nguyên nhân khi chỉ có triệu chứng

Alert p95 tăng nhưng annotation ghi “database bị lỗi”.

**Đáp án:** Sai phạm vi chứng cứ. Viết “p95 tăng; kiểm tra database latency, downstream traces, queueing và deployment” thay vì khẳng định nguyên nhân chưa được xác minh.

### Bài 19 — Thay đổi formatter sau nâng cấp

Unit test so `humanizeDuration` thành một chuỗi chính xác, sau nâng cấp Prometheus chuỗi khác nhưng ý nghĩa vẫn đúng.

**Đáp án:** Tài liệu không bảo đảm output humanize format ổn định giữa các phiên bản. Nếu cần test exact string ổn định, dùng `printf` cho số và hậu tố unit rõ. Nếu ưu tiên người đọc, cập nhật expected sau khi xác nhận thay đổi formatter là chấp nhận được.

### Bài 20 — Bao giờ được đánh dấu nghiệm thu?

Rule chạy được và đã gửi thông báo, nhưng chưa ai xác minh đơn vị của `$value` và URL runbook trỏ nhầm môi trường.

**Đáp án:** Chưa thể PASS. Cần xác nhận type/unit của biểu thức, nhãn sau aggregation, ngưỡng, chuỗi annotation render, đường dẫn và quyền truy cập; có thể ghi NEEDS_FIX cho những mục còn sai.

## 17. Checklist trước khi triển khai annotation rule

- [ ] `expr` là PromQL hợp lệ và trả instant vector với phần tử đại diện đúng đối tượng.
- [ ] Nhãn `job`, `instance`, `cluster`, `service`, `namespace`... được xác minh trong output **sau** aggregation.
- [ ] Annotation chỉ tham chiếu những nhãn còn tồn tại trong alert instance.
- [ ] `$value` được hiểu theo **biểu thức sau tính toán**, không suy từ metric thô.
- [ ] Đã xác định đơn vị `$value`: ratio, percent, seconds, ms, bytes, cores hay requests/s.
- [ ] Formatter `humanizePercentage` chỉ dùng cho ratio 0–1.
- [ ] Formatter `humanizeDuration` chỉ dùng cho duration seconds.
- [ ] Formatter `humanize1024` chỉ dùng khi số đo cần bội 1024, không trên giá trị GiB đã chuyển.
- [ ] `printf` chọn precision phù hợp và có unit suffix rõ.
- [ ] YAML giữ nguyên dấu `{{ ... }}` sau lớp template Helm/Terraform/Jsonnet.
- [ ] `summary` nêu đối tượng/triệu chứng ngắn gọn; `description` có phạm vi, đơn vị, thời gian, hướng kiểm tra.
- [ ] `runbook_url`/`dashboard_url` có owner, hoạt động và được cấp quyền phù hợp.
- [ ] Thông tin thay đổi thường xuyên đặt trong **annotations**, không đặt thành labels động.
- [ ] Labels dùng routing như `severity`, `team` ổn định và được Alertmanager nhận đúng.
- [ ] `$externalLabels` chỉ được dùng khi đã xác minh external labels trên Prometheus thực.
- [ ] Không nhầm cú pháp Prometheus `$labels` với Alertmanager `.Alerts`/`.CommonLabels`.
- [ ] Không để notification template lấy `.CommonLabels.instance` khi nhóm có nhiều instances khác nhau.
- [ ] Không dùng `expr: up == bool 0` khi mục đích chỉ alert targets DOWN.
- [ ] Có alert riêng cho mất metric/target nếu điều kiện SLI có thể rỗng.
- [ ] `for`, evaluation interval và thời gian ghi trong description phản ánh đúng cấu hình.
- [ ] Đã kiểm tra `promtool check rules` trên file YAML **sau khi render**.
- [ ] Đã kiểm thử `promtool test rules` với `exp_annotations` và `exp_labels`.
- [ ] Có test cho trường hợp normal, abnormal, pending→firing, resolved và missing data khi thích hợp.
- [ ] Đã kiểm tra Alert UI hoặc `/api/v1/alerts` sau deploy để thấy labels/annotations/value thực.
- [ ] Đã kiểm tra Alertmanager routing, silencing/inhibition, grouping và receiver template.
- [ ] Không nhúng secrets, PII hoặc URL nội bộ không an toàn trong annotations.
- [ ] Không chạy template `query` tốn kém theo mỗi alert nếu `$value`/labels đã đủ.
- [ ] Không khẳng định nguyên nhân gốc khi biểu thức chỉ chứng minh triệu chứng.
- [ ] Có người sở hữu và quy trình cập nhật annotation cùng query khi đổi nhãn/SDK/recording rules.
- [ ] Ghi rõ kết quả nghiệm thu: PASS, NEEDS_FIX hoặc INSUFFICIENT_DATA; không đồng nhất syntax pass với delivery pass.

## 18. Tài liệu tham khảo chính thức

- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, `keep_firing_for`, `labels`, `annotations` và biến template cơ bản.
- [Prometheus — Template reference](https://prometheus.io/docs/prometheus/latest/configuration/template_reference/): `$labels`, `$value`, `$externalLabels`, `printf`, `humanizePercentage`, `humanizeDuration`, `query`, `urlQueryEscape`.
- [Prometheus — Template examples](https://prometheus.io/docs/prometheus/latest/configuration/template_examples/): alert field templates, queries, `with`, `range` và cách tối ưu chi phí.
- [Prometheus — Defining recording and alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule file structure, reload và `promtool check rules`.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, `input_series`, `alert_rule_test`, `exp_labels` và `exp_annotations`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/alerts`, `/api/v1/query`, response formats và trạng thái runtime.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): so sánh `bool`, vector matching, `by`/`without`, giữ sample values.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `absent`, `histogram_quantile` và xử lý missing data.
- [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): ưu tiên triệu chứng, link tới consoles và alerts có hành động thực tế.
- [Alertmanager — Notification template reference](https://prometheus.io/docs/alerting/latest/notifications/): `.Alerts`, `.Labels`, `.Annotations`, `.CommonLabels`, `.Status` và khác biệt context.
- [Alertmanager — Notification template examples](https://prometheus.io/docs/alerting/latest/notification_examples/): cách render summary/description trong các receivers và nhóm alerts.
- [Alertmanager — Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/): cấu trúc labels/annotations của alert gửi tới Alertmanager.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): labels ổn định, đơn vị và cardinality.
