# Ngăn cảnh báo trùng khi nhiều replica gửi tới Alertmanager

## Mục tiêu bài học

Trong chương **HA và mở rộng** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nhiều Prometheus Server thường cùng scrape một bộ targets và chạy cùng bộ alerting rules để bảo đảm sẵn sàng cao. Khi mỗi replica gửi các alerts đang firing đến một hoặc nhiều Alertmanager, một sự cố thật có thể tạo nhiều sự kiện **trông giống nhau**. Nếu cấu hình nhãn, routing hoặc Alertmanager clustering sai, người trực có thể nhận hai, ba hay nhiều notifications cho **cùng một sự cố**, dẫn tới mệt mỏi vì cảnh báo và bỏ qua tín hiệu thực sự nghiêm trọng.

Bài học trả lời trực tiếp: **Làm thế nào để nhiều Prometheus replica đánh giá và gửi cảnh báo độc lập, nhưng Alertmanager nhận dạng được cùng một sự cố để không nhắn nhiều lần — mà vẫn không bỏ sót những sự cố khác nhau?**

Sau bài, bạn có thể:

1. Phân biệt **HA của Prometheus replica** với **HA của các Alertmanager peer** và mô tả trách nhiệm từng lớp.
2. Hiểu **alert identity** dựa trên **labelset**, không chỉ `alertname`, và vì sao annotation khác không phải nguyên nhân gốc của hai fingerprints.
3. Hiểu thứ tự tạo nhãn: kết quả PromQL → `labels` của rule → `external_labels` → `alert_relabel_configs` → Alertmanager.
4. Chuẩn hóa nhãn chỉ dùng định danh **HA replica** qua `alert_relabel_configs`, đồng thời **giữ `cluster`, `namespace`, `job`, `instance`, `severity`** khi chúng phân biệt sự cố.
5. Cấu hình các Prometheus Server cùng gửi tới **tất cả Alertmanager peers**, không chỉ qua một load balancer.
6. Phân biệt **dedup một alert instance** với **grouping nhiều alerts**, `silence`, `inhibition`, `repeat_interval` và routing.
7. Giải thích vai trò Alertmanager **gossip** trong đồng bộ silences và notification log, cùng cơ chế **fail open** khi network partition.
8. Kiểm tra trường hợp hai replica cùng firing nhưng khác thời điểm, staleness, `for` và `keep_firing_for`.
9. Dùng Prometheus `/api/v1/alerts`, Alertmanager `/api/v2/alerts` và `/api/v2/alerts/groups` để so bộ nhãn cuối cùng và fingerprint.
10. Giám sát notification send errors, Alertmanager peer health và nguy cơ duplicate do nhiều routes/receiver integrations.
11. Thực hành cấu hình trên staging, kiểm thử cả bình thường, một replica chết, một Alertmanager peer chết và split-brain.
12. Sử dụng runbook 15 bước, bài tập tình huống và checklist trước khi đưa cấu hình HA alerts vào production.

**Phạm vi:** Tài liệu chỉ hướng dẫn kiến thức và ví dụ triển khai trong môi trường được phép. Các địa chỉ, nhãn, incidents và kết quả minh họa **không phải số đo thực tế**. Chỉ cấu hình lại alert routing/dedup ở production sau khi đã có thay đổi được phê duyệt, có kế hoạch rollback và test thông báo thử không gây page thật. Không sửa/xóa silence, dữ liệu hay cấu hình đang vận hành chỉ để minh họa.

## 1. Hai tầng HA và hai nơi có thể phát sinh trùng lặp

### 1.1. Cùng một Prometheus khác với nhiều Prometheus replicas

Một **cặp Prometheus HA** thường gồm hai server `prom-a` và `prom-b`:
- Scrape cùng targets hoặc cùng logical target set.
- Chạy cùng alerting rule files và `evaluation_interval` tương đương.
- Mỗi server tự quản lý rule state `pending/firing`; không có shared in-memory rule state.
- Cả hai được cấu hình gửi alerts tới Alertmanager.
- Nếu một server hỏng, server còn lại vẫn scrape/evaluate/send.

```mermaid
flowchart LR
  E["Applications / exporters"] --> P1["Prometheus A"]
  E --> P2["Prometheus B"]
  P1 -->|Alerts| AM1["Alertmanager 1"]
  P1 -->|Alerts| AM2["Alertmanager 2"]
  P2 -->|Alerts| AM1
  P2 -->|Alerts| AM2
  AM1 <-->|Gossip: silences + notification log| AM2
  AM1 --> N["Pager / Email / Chat"]
  AM2 --> N
```

Hai Prometheus servers độc lập **phải có thể cùng gửi một alert**. Nếu một server dừng, alerting không được mất chỉ vì đã chặn server còn lại ở network layer.

### 1.2. Alertmanager clustering là một cơ chế khác

Hai hoặc ba **Alertmanager peers** có thể:
- Nhận cùng alerts độc lập từ các Prometheus servers.
- Route/group/silence/inhibit theo config.
- Đồng bộ **silences** và **notification log** bằng gossip.
- Phối hợp lịch gửi notifications để đa số tình huống bình thường không spam người trực.
- Vẫn gửi khi một peer lỗi hoặc một phân vùng mạng không thấy peers khác.

**Điểm cốt lõi:** Gossip không đồng bộ trực tiếp toàn bộ active alert store như một database có leader. Mỗi Alertmanager vẫn cần nhận alerts từ nguồn gửi; shared state chủ yếu là silences, notification log và thông tin membership.

### 1.3. Hai tầng dedup khác nhau

| Tầng | Input | Identity/điều kiện | Kết quả |
| --- | --- | --- | --- |
| Alert instance trong một Alertmanager | Alert API payloads từ các Prometheus replicas | Bộ nhãn của alert giống nhau | Gộp vào một logical alert instance |
| Notification log giữa Alertmanager peers | Lịch sử đã gửi, receiver/group và tập alerts | Group key + notification log đã gossip | Tránh gửi lại notification giống nhau trong điều kiện bình thường |
| Grouping | Nhiều alert instances | `route.group_by` | Một thông báo chứa nhiều cảnh báo khác nhau |
| Silence | Alert match bộ labels được định nghĩa | Silence matchers + time | Tạm ngừng thông báo phù hợp |
| Inhibition | Alert nguồn ức chế alert mục tiêu | `source_matchers`/`target_matchers`/`equal` | Giảm thông báo thứ cấp khi nguyên nhân gốc đã firing |

**Không dùng group_by thay cho việc chuẩn hóa nhãn replica.** Nó có thể gom hai alert khác fingerprints vào cùng một message, nhưng Alertmanager vẫn có thể xem đó là **hai alert instances**.

### 1.4. HA nghĩa là giảm mất thông báo, không bảo đảm “exactly once”

Alertmanager thiết kế HA theo hướng **fail open**: khi cluster bị chia cắt, mỗi phân vùng có thể gửi notification riêng để tránh bỏ sót cảnh báo. Vì vậy:
- Trong điều kiện peers khỏe, gossip/notification log giúp khử thông báo trùng.
- Khi network partition, duplicates có thể là **hành vi dự kiến**, không phải luôn là bug.
- Một downstream PagerDuty/Email/Chat integration cũng có retries/cơ chế dedup riêng cần xác minh.
- Không viết SLO “exactly one notification trong mọi sự cố mạng” nếu nền tảng không cam kết như vậy.

## 2. Mô hình nhãn: Alertmanager biết hai alerts là “cùng sự cố” như thế nào?

### 2.1. Fingerprint không chỉ dựa trên `alertname`

Ví dụ hai payload (minh họa):

```json
{
  "labels": {
    "alertname": "TargetDown",
    "cluster": "prod-a",
    "job": "api",
    "instance": "api-1:8080",
    "severity": "critical"
  },
  "annotations": {
    "summary": "API target unavailable"
  }
}
```

Hai Prometheus replicas gửi alerts với **bộ nhãn giống nhau** ở trên. Alertmanager coi đây là **cùng một logical alert instance**.

Ngược lại:

```json
{
  "labels": {
    "alertname": "TargetDown",
    "cluster": "prod-a",
    "job": "api",
    "instance": "api-1:8080",
    "severity": "critical",
    "prometheus_replica": "a"
  }
}
```

và bản còn lại `prometheus_replica="b"` là **hai labelsets khác nhau**, nên tạo **hai fingerprints/alert instances**. Ngay cả khi `alertname`/`expr`/`summary` hoàn toàn giống nhau, sự khác biệt ở một label định danh cũng quan trọng.

### 2.2. Bộ nhãn nào cấu thành identity?

| Label | Ý nghĩa | Có nên xóa trước khi gửi? |
| --- | --- | --- |
| `alertname` | Tên loại cảnh báo | **Không** |
| `cluster` | Cụm xảy ra sự cố | **Không**, trừ thiết kế đa-cụm đặc biệt được duyệt |
| `namespace` | Phạm vi namespace | Thường **không** |
| `job` | Nhóm target/service | Thường **không** |
| `instance` | Target gây sự cố | **Không** khi nhiều targets phải được nhận diện riêng |
| `service` | Tên dịch vụ | Thường **không** |
| `severity` | Mức độ quan trọng, có thể ảnh hưởng route | **Không** |
| `team` | Owner/receiver routing | **Không** khi route sử dụng |
| `prometheus_replica` | Danh tính của bản sao **đánh giá** cùng target/rule | Có thể xóa trong alert payload khi đúng là nhãn HA kỹ thuật |
| `replica` | Tên tổng quát; có thể là replica của **ứng dụng** | **Không** xóa bừa; cần biết ý nghĩa thực |
| `pod` | Pod ứng dụng hoặc Pod Prometheus | Không xóa trước khi phân biệt nguồn |

**Cảnh báo:** Tên `replica` không đảm bảo đó là Prometheus replica. Nó có thể là database shard, Redis replica hoặc app pod. Nên thiết kế một nhãn định danh rõ như `prometheus_replica` để tránh làm mất identity nghiệp vụ.

### 2.3. Chỉ giống `group_by` chưa có nghĩa giống labelset

Giả sử route:

```yaml
group_by: [cluster, alertname]
```

Hai alert instances:
- `TargetDown{cluster="prod-a",instance="api-1:8080"}`
- `TargetDown{cluster="prod-a",instance="api-2:8080"}`

có thể đi **cùng notification group** `(cluster=prod-a,alertname=TargetDown)`. Nhưng đây là **hai targets thực sự down**, không phải duplicates cần xóa nhãn `instance`. Một message chứa hai alerts là hợp lý; việc xóa `instance` có thể làm sụp hai sự cố thành một cảnh báo không còn xác định target.

### 2.4. Annotations có tham gia fingerprint không?

**Không**: theo Alertmanager API, **labels** xác định alert identity; **annotations** là thông tin mô tả như `summary`, `description`, `runbook_url`.

Ví dụ hai replicas có:
- Cùng `alertname`, `cluster`, `instance`, `severity`.
- Annotation `description` khác vì `$value` khác đôi chút.

Chúng vẫn có thể được nhận là cùng alert nếu **labels giống nhau**. Tuy nhiên, nội dung notification được lấy từ một trạng thái cụ thể có thể khác và gây khó hiểu. Không để giá trị đo biến động được template vào **label** nếu muốn identity ổn định; ưu tiên đặt giá trị đo vào **annotation**.

### 2.5. Timestamp khác nhau có làm hai fingerprints khác nhau không?

Alert API có `startsAt`, `endsAt` và `generatorURL`. Những trường này **không phải nhãn** để định danh alert bằng fingerprint. Hai replicas có thể đưa timestamp bắt đầu khác do scrape/evaluation lệch nhịp, nhưng nếu alert labels khớp, Alertmanager nhận cùng identity.

Điều đó **không** bảo đảm thông báo sẽ có timing giống hệt, bởi state pending/firing/resolve của hai Prometheus là độc lập. Cần giám sát `for`, staleness và thời điểm kết thúc alert để tránh resolved/firing “flap” do nguồn gửi không đồng bộ.

## 3. Thứ tự tạo nhãn và lỗi phổ biến với `external_labels`

### 3.1. Vòng đời một alert instance

```mermaid
flowchart TD
  Q["PromQL expression trả vector elements"] --> R["Rule tạo alert per element"]
  R --> L["Áp labels: của rule (ghi đè khi trùng)"]
  L --> E["Bổ sung external_labels thiếu"]
  E --> A["alert_relabel_configs sau external labels"]
  A --> P["HTTP POST /api/v2/alerts"]
  P --> M["Alertmanager fingerprint từ labels cuối"]
```

Về mặt thực hành:
1. PromQL expression tạo các vector elements có labels.
2. Rule thêm/ghi đè `labels:` và `alertname`.
3. Prometheus bổ sung các `external_labels` phù hợp khi gửi đi (nhãn đã có ở alert không bị ghi đè bởi external label trùng key).
4. `alert_relabel_configs` được áp dụng **sau external labels**.
5. Alertmanager nhận **final labelset** và dùng nó để nhận dạng alert.

Tài liệu Prometheus configuration nêu rõ `alert_relabel_configs` được thiết kế cho trường hợp hai HA replicas có `external_labels` khác nhau mà cần gửi **identical alerts** tới Alertmanager.

### 3.2. Ví dụ hai replica có external label khác nhau

Prometheus A:

```yaml
global:
  external_labels:
    cluster: prod-a
    prometheus_replica: a
```

Prometheus B:

```yaml
global:
  external_labels:
    cluster: prod-a
    prometheus_replica: b
```

Các labels này hữu ích khi metrics được `remote_write` hoặc query qua Thanos/Mimir để phân biệt replicas/dedup. Nhưng khi gửi alerts trực tiếp tới Alertmanager, `prometheus_replica` có thể làm hai alerts khác fingerprint.

**Không nên xóa `prometheus_replica` từ `external_labels` ngay lập tức** nếu remote storage đang cần nhãn này cho HA/dedup. Thay vào đó, hãy dùng **alert-specific relabeling**.

### 3.3. Giữ gì và bỏ gì?

Một mô hình an toàn:

```text
Metrics for TSDB/remote_write:
  cluster="prod-a", prometheus_replica="a"/"b"
  → giữ replica label để backend xử lý HA.

Alert payload sent to Alertmanager:
  cluster="prod-a", alertname="TargetDown", instance="api-1:8080"
  → bỏ riêng prometheus_replica trên đường gửi alert.

Other alerts from cluster="prod-b":
  giữ cluster="prod-b" để không nhầm với prod-a.
```

Nếu công ty có nhiều Prometheus replicas nhưng **scrape các target sets khác nhau** (sharding), không được tự xóa nhãn phân biệt shard làm mất nguồn gốc sự cố. Phải định nghĩa identity theo **logical incident**, không chỉ số lượng Prometheus processes.

### 3.4. Trường hợp rule tự gán nhãn replica

Một rule có:

```yaml
labels:
  severity: critical
  prometheus_replica: a
```

sẽ tạo alert có replica label **ở chính rule**, có thể ghi đè ý định của external label và làm cấu hình hai replicas lệch nhau. Dù `alert_relabel_configs` có thể bỏ nhãn này, nên tránh đưa replica-specific label vào rule nếu nó không mô tả sự cố.

Nếu `replica` là **replica ứng dụng**, việc xóa nhãn lại có thể gộp hai database replicas bị lỗi khác nhau. Hãy xác định provenance của nhãn trước.

## 4. Phân biệt nhiều request và nhiều notification

### 4.1. Bốn HTTP POST không nhất thiết là bốn pages

Giả sử:
- Hai Prometheus replicas đều gửi cùng `TargetDown`.
- Hai Alertmanager peers cùng nhận cảnh báo từ cả hai Prometheus.

Có thể quan sát **bốn lần gửi** tới Alertmanager cho một alert logical. Đây là hệ quả bình thường của HA fanout. Nếu alert labelsets giống nhau và cluster gossip khỏe, có thể chỉ có **một notification** được gửi tới người trực trong chu kỳ ban đầu.

```text
P1 -> AM1: TargetDown{cluster=prod-a,instance=api-1}
P1 -> AM2: TargetDown{cluster=prod-a,instance=api-1}
P2 -> AM1: TargetDown{cluster=prod-a,instance=api-1}
P2 -> AM2: TargetDown{cluster=prod-a,instance=api-1}

AM1 and AM2 agree on logical identity + nflog/gossip:
  1 group notification (normal healthy-cluster expectation)
```

Đừng lấy `prometheus_notifications_sent_total` hay inbound HTTP POST count làm số pages cuối cùng. Muốn xác nhận spam, xem **Alertmanager notification metrics**, routing và downstream integration receipts.

### 4.2. Các nguồn làm notification count cao hơn

- Hai alerts có **bộ nhãn khác nhau** vì `prometheus_replica`.
- Hai alerts bị route tới **hai receivers khác nhau** cùng trỏ một webhook/email.
- Các route có `continue: true` dẫn một alert qua nhiều nhánh.
- Alertmanager peers **không cùng gossip cluster** hoặc bị network partition.
- `repeat_interval` quá ngắn dẫn tới nhắc lại liên tục.
- Notification retry ở downstream integration sau timeout/5xx.
- Alert chuyển `resolved ↔ firing` liên tục; nếu `send_resolved` bật sẽ có thêm resolved messages.
- Nhiều alert instances thật bị gộp cùng group, nhưng template khiến người trực tưởng đó là cảnh báo lặp.

**Nguyên tắc chẩn đoán:** Xác định “trùng” ở tầng nào trước khi thay cấu hình.

## 5. Cấu hình Prometheus HA: bỏ riêng nhãn replica trên đường gửi alert

### 5.1. Nguyên tắc chuẩn hóa có kiểm soát

Tại cả hai Prometheus replicas, thêm:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
```

Đây là **fragment của `prometheus.yml`**, với `alert_relabel_configs` nằm **dưới `alerting:`**, cùng cấp `alerting.alertmanagers`; không đặt ở cấp cao nhất, dưới `scrape_configs` hoặc `remote_write`. `labeldrop` dùng `regex` khớp **tên nhãn**, không phải giá trị nhãn. Nó loại nhãn có tên chính xác `prometheus_replica` khỏi alerts **trước khi gửi tới Alertmanager**.

**Điểm quan trọng:** Rule này không xóa `prometheus_replica` khỏi raw metrics trong local TSDB hoặc khỏi `remote_write` samples. Nó chỉ biến đổi labels của alert notification path. Nhờ đó có thể vừa giữ replica label phục vụ long-term storage HA dedup, vừa gửi identical alerts tới Alertmanager.

### 5.2. Prometheus A: cấu hình đầy đủ minh họa

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-a
    prometheus_replica: a

rule_files:
  - /etc/prometheus/rules/availability.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1.example.internal:8080
          - checkout-2.example.internal:8080

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - static_configs:
        - targets:
            - am-1.example.internal:9093
            - am-2.example.internal:9093
```

Đây là cấu hình **ví dụ lab**, chưa có TLS/auth/proxy/SD production. Trong môi trường thực, cần bảo vệ kết nối Prometheus→Alertmanager và secret handling phù hợp. Các hostname chỉ là placeholder; thay chính xác các endpoints của cụm.

### 5.3. Prometheus B: giống A, trừ identity replica

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-a
    prometheus_replica: b

rule_files:
  - /etc/prometheus/rules/availability.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1.example.internal:8080
          - checkout-2.example.internal:8080

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - static_configs:
        - targets:
            - am-1.example.internal:9093
            - am-2.example.internal:9093
```

Các điểm bắt buộc giống nhau:
- Rule expression và **rule labels** mô tả cùng incident.
- `cluster`/`job`/`instance` thực sự đại diện cùng đối tượng.
- `alert_relabel_configs` giống nhau, không bỏ nhãn quan trọng ở một replica.
- Cùng Alertmanager peer set, trừ khi một thay đổi được thiết kế/canary cụ thể.
- Hệ đồng hồ/độ tươi dữ liệu và các target labels không lệch ngoài dự kiến.

### 5.4. Rule file dùng chung

Nội dung ví dụ `/etc/prometheus/rules/availability.yml` (được giữ riêng, không phải file worker đang chỉnh):

```yaml
groups:
  - name: availability
    interval: 30s
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 5m
        keep_firing_for: 1m
        labels:
          severity: critical
          team: checkout
        annotations:
          summary: 'Checkout target không truy cập được: {{ $labels.instance }}'
          description: >-
            Target {{ $labels.instance }} đã báo up=0 ít nhất 5 phút.
            Kiểm tra connectivity và exporter metrics tại source.
```

Với một target checkout đã down:
- Prometheus A tạo alert labels từ `up{job="checkout"}` như `job`/`instance`, bổ sung rule labels.
- Prometheus B làm tương tự.
- External labels thêm `cluster` và `prometheus_replica`.
- `alert_relabel_configs` bỏ **chỉ** `prometheus_replica`.
- Cả hai đưa Alertmanager nhận cùng `alertname, cluster, job, instance, severity, team`.

**Giới hạn:** Với `up == 0`, target phải còn tồn tại trong service discovery. Target **biến mất hoàn toàn** khỏi discovery có thể khiến `up` không còn series; lúc đó một alert up==0 không tự đảm bảo báo thiếu inventory. Đây là vấn đề rule design, không phải dedup.

### 5.5. Thử nghiệm sai để thấy nguồn duplicate

Không có `alert_relabel_configs`:

```text
Prometheus A sends:
  alertname=CheckoutTargetDown
  cluster=prod-a, job=checkout, instance=checkout-1:8080
  severity=critical, team=checkout, prometheus_replica=a

Prometheus B sends:
  alertname=CheckoutTargetDown
  cluster=prod-a, job=checkout, instance=checkout-1:8080
  severity=critical, team=checkout, prometheus_replica=b

Alertmanager sees two different labelsets / alert fingerprints.
```

Sau khi bỏ `prometheus_replica` **ở cả hai**, labelsets cuối giống nhau. Khi cluster AM không có các vấn đề khác, Alertmanager có thể coi đó là một alert logical.

### 5.6. Không xóa `instance` để chữa sai nhãn replica

Ví dụ rất nguy hiểm:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: instance
```

Nếu alerts `CheckoutTargetDown` cho `checkout-1:8080` và `checkout-2:8080` khác nhau **chỉ ở instance**, xóa nhãn này sẽ làm hai sự cố thật trở nên **cùng fingerprint**. Kết quả có thể mất visibility một target, resolved/firing behavior nhiễu, hoặc người trực không biết phải xử lý máy nào.

Cũng không dùng:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: '.*'
```

Rule xóa hết nhãn làm mất `alertname`/severity/identity, có thể invalid và phá routing. Mục tiêu là **loại một nhãn HA kỹ thuật đã xác nhận**, không làm tất cả alerts giống nhau bằng vũ lực.

### 5.7. Nếu tên nhãn replica khác `prometheus_replica`

Chỉ sau khi kiểm tra nhãn thực, có thể thay `regex`:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: 'prometheus_replica'
```

Nếu môi trường dùng `replica`, phải xác minh nó **chỉ biểu thị bản sao Prometheus**, không phải application replica; mới cân nhắc `regex: replica`. **Không** viết regex quá rộng như `.*replica.*` khi chưa review toàn bộ label schema.

### 5.8. Một thay đổi ở Prometheus không cần xóa external labels

Đôi khi nhân viên đề xuất xóa `prometheus_replica` khỏi `global.external_labels` của cả hai. Điều đó có thể giúp alert identities giống nhau, **nhưng** làm hỏng nhận diện HA replicas trong hệ `remote_write`/Thanos/Mimir hoặc khiến samples trùng khi fan-in.

`alert_relabel_configs` là giải pháp được thiết kế riêng cho alert path và được tài liệu Prometheus đề cập chính thức. Chỉ xóa `external_labels` nếu cả metrics và alerts consumers đều không cần nhãn đó, có thay đổi được duyệt và test.

## 6. Vì sao `alert_relabel_configs` không thay `relabel_configs`

### 6.1. Bốn điểm trong pipeline

| Vị trí cấu hình | Áp dụng cho | Có tác động trực tiếp đến alerts outbound? |
| --- | --- | --- |
| `scrape_configs[].relabel_configs` | Target labels trước scrape | Có thể gián tiếp đổi labels trên metrics và alert expression |
| `scrape_configs[].metric_relabel_configs` | Metric samples trước local ingest | Có thể gián tiếp làm alert source metric thay đổi |
| `remote_write[].write_relabel_configs` | Samples trên đường remote write | Không phải giải pháp chuẩn hóa alert payload gửi Alertmanager |
| **`alerting.alert_relabel_configs`** | **Alerts sau external labels, trước Alertmanager** | **Đúng điểm cần xử lý HA replica label** |
| `alerting.alertmanagers[].relabel_configs` | Discovery/route đến Alertmanager endpoints | Không phải chuẩn hóa labels của alert instance |

Các trường đều có “relabel” trong tên, nhưng phạm vi dữ liệu hoàn toàn khác. Sửa `metric_relabel_configs` để xóa `prometheus_replica` có thể không có tác dụng vì `prometheus_replica` chỉ được thêm từ external labels khi gửi đi; đồng thời có thể gây hại cho metrics lưu trữ nếu chọn nhầm label.

### 6.2. Thứ tự thực hiện quan trọng

**External labels trước, alert relabeling sau.** Vì vậy nếu A/B có external labels `prometheus_replica` khác nhau, `alert_relabel_configs` có thể bỏ giá trị khác nhau này để output alert labels trùng.

Nếu rule expression đã mang label riêng ví dụ `source_cluster` khác nhau từ hai receivers, việc bỏ chỉ `prometheus_replica` không sửa được sự khác biệt còn lại. Cần so toàn bộ labelsets cuối và xác định đó là **hai dữ liệu thực sự khác**, hay một metadata mismatch có thể chuẩn hóa an toàn.

### 6.3. Alert relabeling có thể biến đổi labels khác, nhưng phải cẩn trọng

Ví dụ hai HA replicas cùng scrape logical service nhưng một target có label `environment="production"`, replica còn lại có `environment="prod"`. Tự thay cả hai bằng `environment="prod"` trong alert relabeling có thể ổn **nếu đây là metadata naming mismatch đã được owner xác nhận**.

Nhưng nếu `environment="prod"` và `environment="staging"`, chuẩn hóa thành một giá trị sẽ **gộp hai môi trường khác nhau** và làm bỏ sót sự cố. Sự cố lặp phải được xử lý tại **source label schema** khi có thể, không tùy tiện xóa dimensions.

### 6.4. Rủi ro biến số đo thành label động

Ví dụ rule không nên làm:

```yaml
labels:
  severity: critical
  measured_cpu_percent: '{{ printf "%.2f" $value }}'
```

Nếu `$value` lệch vài phần trăm giữa hai Prometheus replicas hoặc đổi theo mỗi evaluation, `measured_cpu_percent` đổi làm identity alert thay đổi liên tục. Điều này dễ gây:
- Nhiều fingerprints qua thời gian.
- Cảnh báo cũ resolved và cảnh báo mới firing.
- Alertmanager nhìn giống alert mới liên tục, khó dedup.
- Silences match không nhất quán.

Đúng hơn:

```yaml
labels:
  severity: critical
  team: platform
annotations:
  current_value: '{{ printf "%.2f" $value }}'
```

Đặt value biến động vào **annotations**, không phải labels. Điều này cũng giữ cardinality của `ALERTS` time series ổn định hơn.

## 7. Cấu hình Alertmanager để nhiều Prometheus replicas không gửi nhiều pages

### 7.1. Alertmanager routing không phải một lớp sửa label tự động

Alertmanager nhận alerts đã có final labels; nó:
- Tìm route phù hợp (trên nhãn `team`, `severity`, `cluster`).
- Tạo groups theo `group_by`.
- Áp silences/inhibition/mute windows.
- Kiểm tra notification log và `repeat_interval`.
- Gửi thông báo đến receivers (email, webhook, PagerDuty,...).

Việc định danh alert instance theo labels đã được quyết định từ trước. Đổi `group_by` không biến hai alert labels khác nhau thành cùng fingerprint.

### 7.2. Cấu hình routing minh họa

```yaml
global:
  resolve_timeout: 5m

route:
  receiver: sandbox-webhook
  group_by: [cluster, alertname, team]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: sandbox-webhook
      matchers:
        - severity="critical"

receivers:
  - name: sandbox-webhook
    webhook_configs:
      - url: http://notification-sink.example.internal:8080/alerts
        send_resolved: true
```

**Đây là cấu hình ví dụ gửi tới webhook test**, không phải production pager. Thay hostname bằng sandbox endpoint do đội vận hành kiểm soát. Với production, dùng TLS/auth, secret management, thích hợp routing và alert lifecycle. Không dùng webhook production để cố kích hoạt trang cảnh báo thật khi lab.

### 7.3. `group_wait`, `group_interval` và `repeat_interval` khác nhau

| Tham số | Mục đích | Ví dụ |
| --- | --- | --- |
| `group_wait` | Chờ trước thông báo đầu tiên của **nhóm mới**, gom các alerts xuất hiện gần nhau và nhường thời gian cho inhibiting alert | 30s |
| `group_interval` | Khoảng kiểm tra thay đổi trong một group sau khi nhóm đã được gửi; alerts mới/resolved có thể kích hoạt notification tiếp theo | 5m |
| `repeat_interval` | Thời gian nhắc lại một group đã thông báo nếu không có thay đổi đủ điều kiện; phụ thuộc `group_interval` và retention nflog | 4h |

**Ghi chú chính xác:** `repeat_interval` được kiểm tra theo nhịp `group_interval`, nên nên chọn là **bội số** của `group_interval`. Nếu không, thực tế có thể được làm tròn lên. Nếu `repeat_interval` lớn hơn retention của notification log, Alertmanager có thể gửi lặp lại khi dữ liệu notification log hết hạn.

### 7.4. Grouping có thể che lỗi nếu cấu hình quá rộng

Ví dụ:

```yaml
group_by: [alertname]
```

Alert `DiskFull` trên `prod-a/node-1` và `prod-b/node-9` có thể nằm cùng notification group, làm template thiếu cluster/site khó phân biệt.

Mặt khác:

```yaml
group_by: [alertname, instance]
```

sẽ tạo group riêng cho từng target, có thể tăng notifications khi một sự cố hạ tầng làm nhiều targets down. Đây là **trade-off giữa giảm số messages và giữ context**; nó không phải sửa dedup fingerprint.

**Quy tắc:** Chọn `group_by` theo hành động của on-call và `route`, không theo mục tiêu số notification càng ít càng tốt.

### 7.5. `group_by: ['...']` là trường hợp đặc biệt

```yaml
group_by: ['...']
```

nghĩa là gom theo **tất cả labels**, gần như tắt grouping nhiều alerts. Khi nhãn `prometheus_replica` chưa được chuẩn hóa, cách này càng dễ thấy nhiều groups/notifications.

Nó có thể hợp lý cho nguồn rất ít alerts hoặc downstream đã tự grouping/dedup, nhưng không phải cách mặc định để giảm spam.

### 7.6. `continue: true` có thể làm một alert đi nhiều receivers

Ví dụ:

```yaml
route:
  receiver: default
  routes:
    - receiver: pager-primary
      matchers: [severity="critical"]
      continue: true
    - receiver: pager-secondary
      matchers: [team="platform"]
```

Một alert critical của platform có thể match **cả hai routes**. Nếu hai receivers dùng cùng địa chỉ email/webhook/Chat channel (hoặc hai integrations forward về một mailbox), người dùng nhận **hai thông báo**, dù alert fingerprint đã chuẩn.

Đây là vấn đề **routing duplication**, không phải lỗi HA Prometheus. Khi xem notification payloads, kiểm tra `receiver`/route/integration, không chỉ alerts count.

### 7.7. `silences` và `inhibition` không phải mẹo xóa replica label

- **Silence**: chủ động tắt notifications trong thời gian định nghĩa khi labels match.
- **Inhibition**: một alert nguồn như `ClusterDown` có thể ức chế các alerts phụ cùng `cluster`.
- **Dedup**: nhiều events cho **cùng alert identity** không bị gửi lặp vô cớ.

Không tạo silence dài hạn cho `prometheus_replica="b"` để “chữa” duplicate: khi replica A chết, B là đường alerting sống còn và sẽ bị silence. Hãy chuẩn hóa identity đúng cách.

## 8. Gửi tới toàn bộ Alertmanager peers, không đặt một LB là đích duy nhất

### 8.1. Vì sao phải fanout

Tài liệu HA Alertmanager yêu cầu mỗi Prometheus được cấu hình gửi alerts đến **tất cả các Alertmanager instances**, thay vì chỉ một load balancer phía trước. Với cụm hai peers:

```yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - am-1.example.internal:9093
            - am-2.example.internal:9093
```

Mỗi Prometheus sẽ gửi firing alerts đến cả hai. Đây là **cơ chế dự phòng**, không phải vì cần 2 notifications. Alertmanager HA gossip/notification log sẽ phối hợp gửi ở phía sau.

### 8.2. Mẫu sai: chỉ gửi qua load balancer

```yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - am-lb.example.internal:9093
```

Mẫu này có thể khiến:
- Một peer không nhận alert nếu LB luôn chọn peer còn lại.
- Từng Alertmanager peer **không có toàn bộ active alerts**, giảm khả năng failover.
- LB trở thành failure domain phụ (tùy HA của LB).
- Peer còn sống nhưng không nhận alert sau khi peer kia gặp sự cố.

Không kết luận load balancer luôn gây duplicate: vấn đề lớn là **không đáp ứng cách hoạt động HA Alertmanager được dự kiến**.

### 8.3. Nếu dùng Kubernetes Service discovery

Prometheus Operator thường tạo discovery các Alertmanager pods/endpoints để fanout. Cần bảo đảm:
- Prometheus thực sự khám phá từng **peer endpoint** (không chỉ ClusterIP VIP).
- Các `alertmanager` targets discovered giống nhau giữa Prom replicas.
- Network policy cho phép Prometheus gửi HTTP tới **mọi peers**.
- Alertmanager peer network cho phép gossip riêng (TCP/UDP theo cấu hình/version).
- Có auth/TLS đúng nếu endpoint không dùng plain HTTP.
- Không để hai Alertmanager CR deployments độc lập nhưng tưởng là cùng gossip cluster.

### 8.4. Mất một Alertmanager peer phải làm gì?

Nếu AM-1 chết:
- Prometheus vẫn gửi tới AM-2 nếu endpoint đã cấu hình.
- AM-2 tiếp tục route/notify dựa trên state còn có; có thể có ảnh hưởng thời gian do membership/gossip settle.
- Monitoring phải báo peer lỗi, nhưng **không được** tự ngưng tất cả notifications chờ AM-1 trở lại.
- Khi AM-1 phục hồi, nó rejoin gossip và nhận lại silences/nflog state, với caveat eventual consistency.

Không hứa 0 duplicate trong mọi quá trình failover. HA ưu tiên **gửi được thông báo** hơn semantics exactly once.

### 8.5. Cluster peer port không giống web API port

Thông thường:
- `9093`: HTTP/web/API của Alertmanager (tùy `--web.listen-address`).
- `9094`: gossip/cluster communication (tùy `--cluster.listen-address`).

Các ports là **giá trị thường gặp**, không phải bắt buộc. Với network policy phải cấu hình đúng addresses/transport thật. Mở 9093 mà chặn 9094 có thể làm peers vẫn hiện UI healthy nhưng không gossip, gây duplicated notifications hoặc silences không đồng bộ.

## 9. Alertmanager HA gossip và khi nào vẫn có duplicate

### 9.1. Tại sao Alertmanager peers phải nói chuyện được với nhau?

Sau khi mỗi peer nhận các alerts độc lập:
1. Peer dựng route và alert groups.
2. Gossip đồng bộ trạng thái **silences**, **notification log** và **membership**.
3. Các peers đợi gossip settle khi cần, sau đó lệch nhịp notification theo peer position.
4. Peer đầu gửi notification, ghi vào notification log.
5. Các peers khác thấy notification log đã được cập nhật và thường không gửi cùng thông báo ngay lập tức.

Điểm chính: **nflog** là nhật ký trạng thái notifications đã gửi. Nó không phải raw alert WAL hay TSDB. Các active alert objects bản thân **không được gossip như một queue thay thế nguồn gửi**. Mỗi Alertmanager vẫn cần được Prometheus gửi alerts đến.

### 9.2. Cụm Alertmanager không dùng leader/quorum như Raft

Alertmanager HA dùng gossip/memberlist; không có yêu cầu số lượng peer lẻ để đạt quorum bầu leader. Cụm hai hay ba peers có thể được chọn theo fault domains, capacity và vận hành. Khi chỉ còn một peer sống nhưng nó vẫn nhận alerts và có notification route, nó có thể tiếp tục thông báo.

Tuy nhiên, không nên hứa **exactly-once delivery**. Thiết kế ưu tiên **fail open**: có thể chấp nhận thông báo trùng trong network partition để tránh bỏ sót sự cố nghiêm trọng.

### 9.3. Split-brain: hai phân vùng cùng page

```text
Trước sự cố:
  AM-1 <--> AM-2 <--> AM-3  [cùng gossip/nflog]

Sau network partition:
  Nhóm A: AM-1             [không thấy nhóm B]
  Nhóm B: AM-2 <--> AM-3  [không thấy AM-1]

Cả hai nhóm đều nhận same logical alert.
AM-1 gửi notification.
AM-2 gửi notification; AM-3 trong B có thể tự dedup.

Người trực có thể nhận hai notifications.
```

Đây là hành vi **được dự liệu theo fail-open**, không nhất thiết do `alert_relabel_configs` sai. Khi mạng hồi phục, gossip state sẽ hòa nhập, khả năng tránh notifications trùng trong những lần gửi tiếp theo được khôi phục.

### 9.4. Những nguyên nhân gây peers không gossip

- Port cluster `9094` (thường TCP/UDP) bị chặn bởi firewall/NetworkPolicy.
- `--cluster.advertise-address` không thể định tuyến giữa peers.
- Sai peer hostname/IP, Service discovery chỉ trỏ một pod.
- Kết nối TLS/mTLS cluster không tương thích hoặc certificate sai.
- AM peers là **hai deployments độc lập**, không cùng cluster.
- Rollout/restart khiến peers chưa hoàn tất gossip settle.
- Clock skew/membership churn khiến notification timing bất thường.
- Config routing/secrets khác nhau giữa peers.

**Không** sửa bằng cách tắt một peer production hoặc xóa notification log bừa bãi. Cần kiểm tra topology, network, log và cấu hình.

### 9.5. Cluster members không nhất thiết có cùng alert store

Gossip đồng bộ silences/nflog/membership, nhưng không tự nhân bản đầy đủ danh sách active alerts từ AM-1 sang AM-2. Do đó cấu hình Prometheus chỉ gửi qua một load balancer là không phù hợp với mô hình HA này. Khi AM-1 chết, AM-2 có thể không có đầy đủ active alert state nếu nó chưa từng nhận từ nguồn gửi.

Prometheus phải gửi **cùng firing alerts** tới tất cả peers; Alertmanager không tự bù cho một luồng nguồn bị thiếu.

### 9.6. Restart và dữ liệu bền vững

Alertmanager có thể lưu snapshots của silences/nflog trong `--storage.path`. Khi khởi động lại, peer nạp state persisted, join gossip và đồng bộ với peers khác. Một khoảng chờ notification trong giai đoạn gossip settle không có nghĩa rule bị mất, nhưng outage/restart cũng có thể ảnh hưởng notification timing.

Không tự xóa `silences`/`nflog` để “reset dedup”: việc đó có thể gây gửi lại những notifications đã được gửi hoặc bỏ các silences được người trực tạo.

## 10. `for`, `keep_firing_for`, `group_wait` và `repeat_interval`

### 10.1. Mỗi Prometheus replica có state riêng

Ví dụ P-A scrape lúc 10:00:00, P-B lúc 10:00:08, cùng thấy `up=0`. Với `for:5m`, P-A và P-B có thể vào trạng thái firing lệch một evaluation cycle. Điều này bình thường khi hai nguồn scrape/evaluate độc lập.

Fingerprint alert dựa trên labels, **không dựa vào `startsAt`/`endsAt`**; vì vậy lệch thời gian không nhất thiết tạo hai alert identities. Tuy nhiên, sự khác biệt có thể ảnh hưởng thời điểm notification và resolved/firing transitions.

### 10.2. Các tham số ở đúng tầng

| Tham số | Thành phần | Tác dụng |
| --- | --- | --- |
| `for` | Prometheus rule | Condition phải duy trì trước khi firing |
| `keep_firing_for` | Prometheus rule | Giữ firing thêm sau khi condition thôi đúng để giảm flapping |
| `group_wait` | Alertmanager route | Chờ group mới trước notification đầu |
| `group_interval` | Alertmanager route | Kiểm tra thay đổi trong group và gửi notification kế tiếp |
| `repeat_interval` | Alertmanager route | Nhắc lại group chưa thay đổi khi đủ khoảng |
| `--data.retention` | Alertmanager storage/nflog | Giới hạn thời gian lưu notification history |

Tăng `group_wait` có thể gom thêm alerts tới gần nhau, nhưng **không sửa hai fingerprints khác nhau**. Tăng `for` quá nhiều có thể che outages ngắn cần báo. `keep_firing_for` giúp giảm false resolves, không xóa nhãn replica.

### 10.3. Nhắc lại sau bốn giờ là chủ đích

Một alert vẫn firing từ 10:00, nhận notification lần đầu sau `group_wait` và được nhắc lại lúc khoảng 14:00 khi `repeat_interval:4h` có thể là đúng thiết kế. Đừng gọi đó là HA duplicate lỗi nếu chu kỳ nhắc lại được cấu hình như vậy.

`repeat_interval` được kiểm tra theo `group_interval`, nên chọn là bội số của nó. Nếu lớn hơn thời gian retention notification log, việc gửi lại có thể đến sớm hơn `repeat_interval` theo giới hạn nflog.

### 10.4. Resolved/firing không đồng bộ giữa hai nguồn

Một Prometheus replica thấy target hồi phục và gửi resolved trong khi replica còn lại vẫn firing. Có thể do scrape path khác nhau, clock skew, staleness, hoặc một bên chưa cập nhật rule. Cần đối chiếu:
- `/api/v1/alerts` của P-A và P-B.
- `ALERTS{alertstate="firing"}` ở **từng server**, không sum hai replicas rồi gọi là hai sự cố.
- `up` và target discovery/`lastError` của từng Prometheus.
- `startsAt`/`endsAt`/`updatedAt` ở Alertmanager, tùy API version.

Không dùng silence một replica để che sự khác biệt kéo dài; phải điều tra nguồn dữ liệu hoặc rule evaluation.

### 10.5. Một replica đơn độc firing có phải duplicate?

Không. Khi P-A nhìn target down nhưng P-B scrape thành công, một alert từ P-A có thể phản ánh network partition chỉ ở đường P-A. HA giúp phát hiện sự khác biệt nguồn quan sát, không đảm bảo cả hai luôn cùng trạng thái. Alertmanager dedup không giải quyết inconsistency của nguồn.

## 11. Kiểm tra nhãn và fingerprint bằng API (chỉ đọc)

### 11.1. Trên hai Prometheus replicas

```bash
curl -sS 'http://prom-a.example.internal:9090/api/v1/alerts'
curl -sS 'http://prom-b.example.internal:9090/api/v1/alerts'
```

Phản hồi chứa danh sách các alerts đang active, với `labels`, `annotations`, `state` và timestamps. Trạng thái `pending`/`firing` có thể khác giữa hai replicas do evaluation lệch.

**Giới hạn quan trọng:** Labels mà Prometheus local API trả về hoặc metric `ALERTS` lưu **không nhất thiết trùng bộ nhãn cuối cùng sau external labels + alert relabeling**. Vì vậy, muốn kiểm tra AM sẽ dedup ra sao, xem **Alertmanager API** mới là bước quyết định.

### 11.2. Trên Alertmanager: những alerts đã tới

```bash
curl -sS 'http://am-1.example.internal:9093/api/v2/alerts'
```

Khi có `jq`, có thể trích:

```bash
curl -sS 'http://am-1.example.internal:9093/api/v2/alerts' |
  jq -c '.[] | {
    labels,
    fingerprint,
    startsAt,
    endsAt,
    receivers,
    status
  }'
```

Một alert object tùy API/schema có thể chứa fingerprint, receiver, status và times. So **toàn bộ `labels`**, không chỉ `alertname`, để phát hiện nhãn khác như `prometheus_replica`, `region`, `prometheus` hoặc `environment`.

### 11.3. Trước/sau khi chuẩn hóa nhãn

Trước `alert_relabel_configs`:

```json
[
  {
    "labels": {
      "alertname": "CheckoutTargetDown",
      "cluster": "prod-a",
      "instance": "checkout-1:8080",
      "prometheus_replica": "a",
      "severity": "critical"
    }
  },
  {
    "labels": {
      "alertname": "CheckoutTargetDown",
      "cluster": "prod-a",
      "instance": "checkout-1:8080",
      "prometheus_replica": "b",
      "severity": "critical"
    }
  }
]
```

Sau chuẩn hóa, hai gửi cùng alert identity:

```json
{
  "labels": {
    "alertname": "CheckoutTargetDown",
    "cluster": "prod-a",
    "instance": "checkout-1:8080",
    "severity": "critical"
  }
}
```

Các JSON trên là **mẫu tối giản** để giải thích labels, không phải phản hồi API đầy đủ. API có thể hiển thị một alert logical khi data đồng nhất, nhưng số records quan sát phụ thuộc trạng thái/lifecycle. Không cần cố gắng hardcode fingerprint hash.

### 11.4. Alert groups và cluster status

```bash
curl -sS 'http://am-1.example.internal:9093/api/v2/alerts/groups'
curl -sS 'http://am-1.example.internal:9093/api/v2/status'
curl -sS 'http://am-2.example.internal:9093/api/v2/status'
```

Groups giúp kiểm tra **route/receiver**; status và peer metrics giúp kiểm tra gossip membership. Nếu một alert fingerprint nhưng vẫn có hai pages, nghi route `continue`, nhiều receivers có cùng destination hoặc hai AM clusters/split-brain, chứ không vội sửa labels.

Các endpoints là read-only khi GET và có quyền; API schema/version cần được đối chiếu với Alertmanager thực. Alertmanager `/api/v1/alerts` đã bị loại từ bản 0.27.0; không nhầm với `/api/v1/alerts` **của Prometheus**.

### 11.5. Fingerprint và annotation khác nhau

Alertmanager dùng **labels** làm identity. Nếu chỉ có `summary`/`description` khác do `$value`, fingerprint có thể vẫn giống. Thay vì đưa giá trị dao động vào label, chuyển sang annotation để tránh mỗi evaluation tạo identity mới.

Nếu fingerprint khác, làm diff labels và xác định provenance của từng nhãn: expression label, rule label, external label hay alert relabeling.

## 12. Các metric giám sát alerting HA

### 12.1. Metrics của Prometheus notifier khác Alertmanager notifier

| Nhóm | Ví dụ metrics | Mục đích |
| --- | --- | --- |
| Prometheus gửi đến Alertmanager | `prometheus_notifications_sent_total`, `prometheus_notifications_errors_total`, `prometheus_notifications_dropped_total` | Theo dõi sức khỏe đường gửi, **không phải** số pages người nhận |
| Prometheus rule evaluation | `prometheus_rule_evaluation_failures_total`, `prometheus_rule_group_iterations_missed_total` | Phát hiện một replica chạy rules lỗi/trễ |
| Alertmanager nhận alerts | `alertmanager_alerts`, `alertmanager_alerts_received_total` nếu có | Đo active/received alerts theo version |
| Alertmanager notification sends | `alertmanager_notifications_total`, `alertmanager_notifications_failed_total` | Volume/error notifications qua integrations |
| Alertmanager cluster | `alertmanager_cluster_members`, `alertmanager_cluster_failed_peers`, `alertmanager_cluster_peer_info` | Phát hiện peers không nhìn thấy nhau |
| Alertmanager notification latency | `alertmanager_notification_latency_seconds` | Độ trễ gửi integration |

Các metric names/labels thay đổi theo version/feature flags. Luôn xem `/metrics`/HELP/TYPE ở server thực, không giả định tất cả labels đều có. Đặc biệt, một number từ `prometheus_notifications_sent_total` **không được** chia `alertmanager_notifications_total` để kết luận tỷ lệ duplicate: hai metrics đo hai loại hoạt động khác nhau.

### 12.2. Dashboard Prometheus sends/errors theo từng replica

```promql
sum by (job, instance) (
  rate(prometheus_notifications_sent_total[5m])
)

sum by (job, instance) (
  rate(prometheus_notifications_errors_total[5m])
)

sum by (job, instance) (
  rate(prometheus_notifications_dropped_total[5m])
)
```

Một replica gửi nhiều alert events hơn replica kia có thể do rules/scrapes khác nhau. Đừng dùng `sum` che mất danh tính server đang lỗi.

### 12.3. Dashboard AM notifications theo peer/integration

```promql
sum by (instance, integration) (
  rate(alertmanager_notifications_total[5m])
)

sum by (instance, integration) (
  rate(alertmanager_notifications_failed_total[5m])
)
```

Kiểm tra `integration` thực trên `/metrics`; có môi trường labels khác. Nếu cả AM-1 và AM-2 gửi notifications cho cùng group gần đồng thời, kiểm tra gossip health và route equality. Nếu chỉ một AM gửi nhưng người trực nhận hai emails, điều tra downstream distribution list/gateway trước.

### 12.4. Dashboard AM cluster members

```promql
alertmanager_cluster_members

alertmanager_cluster_failed_peers
```

Với cụm dự kiến ba peers, mỗi instance nên quan sát được membership tương ứng (ngoại trừ rollover/rolling update hợp lệ). Nếu AM-1 báo 1, AM-2 báo 2, không lấy `sum()=3` để kết luận tất cả khỏe; **mỗi peer phải nhìn thấy topology đúng**.

Kết hợp `up{job="alertmanager"}` và expected inventory. `No data` khác 0 failed peers; nếu chính Alertmanager không được scrape, dashboard có thể đánh lừa.

### 12.5. Alert mẫu khi số peer khác kỳ vọng

```yaml
groups:
  - name: alertmanager-ha
    rules:
      - alert: AlertmanagerClusterMembersUnexpected
        expr: alertmanager_cluster_members != 3
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: 'Alertmanager {{ $labels.instance }} thấy số peers bất thường'
          description: >-
            Expected 3 peers. Kiểm tra gossip 9094,
            cluster peers, advertise address và rollout.
```

Ngưỡng **3** chỉ dùng khi chính deployment yêu cầu ba peers. Khi thay topology/autoscaling, phải chỉnh expected count, tránh cảnh báo giả trong rolling updates đã được phê duyệt. Bảo đảm có đường cảnh báo health **độc lập với Alertmanager cluster đang lỗi** nếu đó là yêu cầu SLO.

### 12.6. Metric bị thiếu không nên được gán 0

Nếu một AM peer chết và metrics của nó không còn, `alertmanager_cluster_failed_peers` không còn series từ peer đó. **Không** biến No data thành 0 để dashboard xanh. Giám sát thêm:
- `up`, target reachability.
- Expected inventory từ Kubernetes/VM discovery.
- API health/ready của mỗi peer.
- Cluster members/failed peers từ các peers còn sống.

## 13. Prometheus Operator/Kubernetes: tránh cấu hình trùng hoặc sửa sai nơi

### 13.1. Operator đã có xử lý replica label mặc định

Prometheus Operator thường:
- Triển khai `Prometheus` với `spec.replicas` cho các HA replicas.
- Thêm external label mặc định `prometheus_replica` khác nhau theo replica.
- Sinh `prometheus.yml` và `alert_relabel_configs` thích hợp để loại nhãn replica trên **đường alert** trong các phiên bản/triển khai chuẩn.
- Cấu hình discovery Alertmanager endpoints và Alertmanager HA khi `Alertmanager.spec.replicas > 1` theo các thiết lập tương ứng.

**Điểm vận hành quan trọng:** Đừng tự thêm một rule `labeldrop prometheus_replica` vào mọi cluster mà chưa kiểm tra **cấu hình Prometheus được Operator render**. Một số bản Operator/Helm chart đã tạo rule này sẵn; cấu hình bổ sung có thể thừa và khó bảo trì.

### 13.2. Phân biệt hai nhãn `prometheus` và `prometheus_replica`

Operator API có:
- `spec.prometheusExternalLabelName`: tên external label cho một **Prometheus resource** (mặc định `prometheus`).
- `spec.replicaExternalLabelName`: tên external label cho **replica** (mặc định `prometheus_replica`).

Hai replicas của **cùng một Prometheus resource** thường cùng `prometheus`, khác `prometheus_replica`. Không nên xóa `prometheus` nếu nó giúp phân biệt hai Prometheus installations khác nhau.

Khi ở nhiều cluster:
- `cluster="prod-a"` và `cluster="prod-b"` phải được giữ nếu hai site có incidents khác nhau.
- `prometheus_replica` nên được chuẩn hóa **chỉ trong một HA set thật sự cùng targets/rules**.
- `prometheus` có thể cần giữ để phân biệt stacks, tùy alert identity contract.

### 13.3. Tham chiếu cấu hình bổ sung qua Secret

Prometheus Operator API có trường `spec.additionalAlertRelabelConfigs` (Secret key selector). Ví dụ cấu trúc:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: platform-observability
  namespace: monitoring
spec:
  replicas: 2
  externalLabels:
    cluster: prod-a
  additionalAlertRelabelConfigs:
    name: alert-relabel-extra
    key: alert-relabel.yml
```

Nội dung của `alert-relabel.yml` trong Secret chỉ là **một danh sách relabel rules**, ví dụ:

```yaml
- action: labeldrop
  regex: '^prometheus_replica$'
```

**Không áp dụng ví dụ này nguyên văn nếu Operator đã có rule tương đương.** `additionalAlertRelabelConfigs` được **append** vào config do Operator tạo. Đây là một extension point có thể ảnh hưởng upgrade compatibility. Phải review đúng API schema/Operator version, sử dụng Secret có permission phù hợp, kiểm tra rendered config và đảm bảo không vô tình loại một nhãn mới cần thiết.

### 13.4. Các nơi cần kiểm tra trong hệ Operator

1. `Prometheus` CR: `spec.replicas`, `externalLabels`, `replicaExternalLabelName`, `additionalAlertRelabelConfigs`.
2. `PrometheusRule` CR: selectors, labels, rule files và expression.
3. `Alertmanager` CR: replicas, storage/network/peer configs.
4. `AlertmanagerConfig` hoặc Secret config: routes/receivers/inhibition, `continue` và grouping.
5. Rendered Prometheus config/`/api/v1/status/config` khi có quyền đọc.
6. Running pods: config reloader logs, startup warnings, `/metrics`.
7. Targets discovered: Alertmanager endpoints có từng peer hay một VIP.
8. Alertmanager `/api/v2/alerts` và `/api/v2/status`.

Không sửa trực tiếp `prometheus.yml` trong pod rồi kết luận đã sửa, vì Operator sẽ reconcile. Hãy cập nhật CRD/Secret/GitOps và rollout theo quy trình có kiểm soát.

### 13.5. Sharding khác HA replication

`spec.replicas: 2` trên một shard thường là hai nguồn scrape trùng **mục đích HA**. `spec.shards: 2` có thể chia target set, mỗi shard phụ trách các targets khác nhau. Không gộp alerts giữa **shards không có cùng dữ liệu** bằng cách xóa mọi nhãn cho tới khi giống nhau.

Với nhiều shards, các labels `cluster/prometheus/shard` có thể cần thiết cho identity. Hãy xem effective labels và expected alerts, không chỉ “nhiều pods nên cần dedup”.

### 13.6. Remote storage HA labels là bài toán khác

Một backend Mimir/Thanos có thể dựa trên `cluster` và replica identifier để dedup metrics. Hệ Mimir có thể kỳ vọng tên `__replica__` thay vì `prometheus_replica` tùy cấu hình. Operator có thể điều chỉnh label names hoặc `writeRelabelConfigs`.

**Không sửa cấu hình remote_write metrics để chữa notification duplicates** nếu chỉ thiếu `alert_relabel_configs`, vì có thể làm remote sample dedup sai. Hai bề mặt nhãn cần được review riêng.

## 14. Kiểm thử trước khi triển khai: PASS phải chứng minh **đủ** và **không trùng**

### 14.1. Hai yêu cầu tưởng mâu thuẫn

Một cấu hình đúng phải chứng minh đồng thời:

**A. Không spam khi mọi thứ bình thường**
- Hai Prometheus replicas cùng gửi về cùng Alertmanager HA cluster.
- Cùng một logical incident có **cùng final labelset**.
- Trong cluster gossip khỏe, kỳ vọng một notification group ban đầu theo route/receiver policy.

**B. Không bỏ sót khi có lỗi**
- Một Prometheus chết, replica kia vẫn tạo/sent alert.
- Một Alertmanager peer chết, peer còn lại vẫn nhận và notify.
- Hai targets/tenants/clusters thật sự khác nhau **không** bị gộp sai do xóa nhãn quá rộng.
- Khi split-brain, hệ có thể gửi duplicate để bảo đảm cảnh báo vẫn đến.

Test chỉ yêu cầu “một webhook duy nhất khi hai replicas khỏe” **chưa đủ**, vì có thể đạt kết quả đó bằng cách chặn toàn bộ alerts từ replica B — làm mất HA.

### 14.2. Kiểm tra cấu hình trước khi chạy

Trên staging, có thể dùng:

```bash
promtool check config /etc/prometheus/prometheus-a.yml
promtool check config /etc/prometheus/prometheus-b.yml
promtool check rules /etc/prometheus/rules/availability.yml
amtool check-config /etc/alertmanager/alertmanager.yml
```

`promtool check config` kiểm tra cấu hình Prometheus; `check rules` kiểm tra rule syntax. `amtool check-config` kiểm tra cấu hình Alertmanager. Các bước này **không tự chứng minh** networking, gossip, notification delivery hoặc label equality. Với Operator, kiểm tra YAML **được render** hoặc config thực sự đang chạy, không chỉ mẫu local.

### 14.3. Unit test cho rule logic riêng

Có thể dùng `promtool test rules` để kiểm tra `up==0` qua `for:5m`, `keep_firing_for` và labels theo rule. Nhưng `promtool test rules` **không chạy đầy đủ Alertmanager gossip/notification dedup**; nó là unit test cho rule evaluator.

Cần test integration với **hai Prometheus** và **hai Alertmanagers**, webhook sandbox và capture số notifications, không page production.

### 14.4. Ma trận test bắt buộc

| Test | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| T1 | P-A/P-B, AM-1/AM-2 đều khỏe, cùng một target down | Final labels tương đương, normal case không notification duplicate |
| T2 | Chỉ P-A còn hoạt động | Alert vẫn firing/đến on-call |
| T3 | Chỉ P-B còn hoạt động | Alert vẫn firing/đến on-call |
| T4 | AM-1 down, AM-2 alive | Tiếp tục nhận và gửi alerts |
| T5 | AM-2 down, AM-1 alive | Tiếp tục nhận và gửi alerts |
| T6 | Hai targets khác nhau down cùng lúc | Giữ hai alert instances; grouping có thể chung message |
| T7 | Hai clusters cùng tên target xảy ra sự cố | Giữ hai identities khác nhau nhờ `cluster` |
| T8 | Replica A/B annotation value khác | Identity vẫn ổn khi labels giống |
| T9 | Replica B có extra label `region` | Phát hiện mismatch, không xóa nhãn khi chưa hiểu |
| T10 | Một Alertmanager peer bị isolate gossip | Có thể có duplicate theo fail-open; alert không bị bỏ sót |
| T11 | Receiver webhook timeout/retry | Điều tra downstream idempotency/notification retries |
| T12 | Cấu hình `continue: true` match hai receivers | Ghi nhận route có chủ đích/loại duplicate integration sai |
| T13 | Alert firing sau 4h với repeat=4h | Nhắc lại là thiết kế, không dedup regression |
| T14 | Một Prometheus ngừng scrape target do SD khác | Báo mismatch/failure domain, không mù hóa bằng labeldrop |
| T15 | Một AM peer restart/rejoin | Silences/nflog gossip reconcile, thông báo không bị mất; duplicate tạm thời có thể xảy ra |

Với T10, **không cố làm split-brain trong production**. Dùng staging test harness được phê duyệt, hoặc sử dụng diễn giải kiến trúc nếu không có môi trường phù hợp. Ghi NOT_RUN thay vì PASS giả.

### 14.5. Bộ kết quả cần thu

```text
TEST_ID:
PROMETHEUS_VERSIONS:
ALERTMANAGER_VERSION:
OPERATOR_VERSION (if any):
LOGICAL_INCIDENT_LABELS:
PROM_A_LOCAL_ALERT_LABELS:
PROM_B_LOCAL_ALERT_LABELS:
PROM_A_EXTERNAL_LABELS:
PROM_B_EXTERNAL_LABELS:
ALERT_RELABEL_CONFIGS:
AM_RECEIVED_FINAL_LABELSETS:
AM_FINGERPRINTS:
AM_GROUP_KEY / RECEIVER:
GOSSIP_MEMBERS_AM1 / AM2:
NOTIFICATION_COUNT_PER_INTEGRATION:
NOTIFICATION_TIMESTAMPS:
CONDITIONS: healthy | P-A down | P-B down | AM-1 down | AM-2 down | partition
EXPECTED_BEHAVIOR:
ACTUAL_BEHAVIOR:
PASS / FAIL / NOT_RUN:
EVIDENCE_LINKS (redacted):
OWNER:
```

**Không** coi hai webhook messages trong mạng split-brain là lỗi của `alert_relabel_configs` nếu labels đã giống nhau và nguyên nhân là hai phân vùng độc lập. Nhưng phải ghi rõ độ lệch so với mục tiêu notification noise bình thường.

### 14.6. Nên kiểm tra cả hai Alertmanager APIs

Nếu chỉ query `/api/v2/alerts` của AM-1, có thể bỏ sót việc AM-2 chưa nhận alert do Prometheus chỉ gửi tới AM-1 hoặc NetworkPolicy. Với hệ HA, so alerts/groups/status trên **từng peer** và đối chiếu expected Prometheus send targets.

### 14.7. Không test bằng cách silence toàn bộ production

Một silence mẫu `alertname=CheckoutTargetDown` trên production sẽ che mọi instance cùng alertname, kể cả sự cố thật đang diễn ra. Dùng webhook sandbox và test labels riêng (chẳng hạn `environment="staging"`) để không tương tác với on-call integration thật.

## 15. Case study: hai notifications cho cùng CheckoutTargetDown

### 15.1. Triệu chứng

Sau nâng Prometheus replicas từ 1 lên 2:
- Người trực nhận hai emails trong vài giây cho `CheckoutTargetDown` trên cùng `checkout-1:8080`.
- P-A và P-B đều có rule firing.
- Alertmanager cluster vẫn đủ hai peers, notification failures=0.
- Hai messages khác nhau ở label hiển thị `prometheus_replica`.

### 15.2. Điều tra theo bằng chứng

1. Query `/api/v1/alerts` trên P-A/P-B: expression/rule output đều tương đương.
2. Query `/api/v2/alerts` trên AM-1: thấy hai alert records với `prometheus_replica=a/b`.
3. Kiểm tra `global.external_labels`: A/B có replica labels khác nhau như thiết kế.
4. Kiểm tra rendered `alert_relabel_configs`: không có rule bỏ replica label.
5. Kiểm tra route `group_by: [cluster, alertname]`: có thể đang gom vào cùng group nhưng vẫn **hai alert instances**.
6. Xác định `prometheus_replica` chỉ là Prometheus replica identity, không phải app replica.
7. Chốt giải pháp chỉ bỏ nhãn này khỏi alert payload.

### 15.3. Thay đổi đề xuất

Trên **cả hai** Prometheus configs:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
```

Giữ `global.external_labels.prometheus_replica` phục vụ remote_write HA metrics. Nếu dùng Operator, kiểm tra rendered config trước: Operator có thể đã tạo rule này, lúc đó mismatch đến từ nhãn khác và phải tìm nguyên nhân thật.

### 15.4. Kết quả kỳ vọng sau canary

- P-A/P-B vẫn scrape/evaluate alerts độc lập.
- Mỗi bản gửi alerts tới toàn bộ AM peers.
- AM-1/AM-2 đều nhận **cùng final labelset** cho một target down.
- Alertmanager giảm còn một logical alert identity cho target đó.
- Receiver sandbox nhận notification group ban đầu theo policy, không hai emails do `prometheus_replica` nữa.
- Khi một Prometheus chết, replica còn lại tiếp tục gửi alert.
- Khi một AM peer chết, peer kia tiếp tục gửi notification.
- Hai targets khác nhau `checkout-1` và `checkout-2` vẫn tồn tại riêng.

**Chưa thể khẳng định “zero duplicate luôn luôn”** vì network partition/downstream retries có thể gây lặp.

### 15.5. Những điều phải kiểm tra không bị ảnh hưởng

- Remote storage HA dedup: `prometheus_replica` vẫn có trên samples gửi remote.
- Grafana query labels/legends: không biến mất `cluster`/`instance` của alerts.
- Alertmanager route `team`/`severity` vẫn hoạt động.
- Silences cũ nếu match `prometheus_replica`: sau khi bỏ label này, **các silence matchers có thể không còn match**. Phải kiểm kê/sửa silences theo chính sách, không xóa silence chung để giải quyết.
- Receiver templates: đừng phụ thuộc vào `.CommonLabels.prometheus_replica` sau thay đổi.
- Alert grouping/notification timing: bản chất không thay nếu chỉ bỏ identity label kỹ thuật.
- Nếu các đội khác dùng `prometheus_replica` để route diagnostics, cần thông báo và chuyển sang metadata khác (như logs/sender metrics) thay vì giữ nhãn gây duplicate.

## 16. Runbook chẩn đoán duplicate notifications theo từng tầng

### 16.1. Cách nhận diện vấn đề ngay đầu

Hỏi “trùng” đang ở tầng nào:
1. **Một logical incident thành hai alert instances**? So AM API final labels/fingerprint.
2. **Một alert instance đi hai routes/receivers**? So `/alerts/groups`, receiver names và `continue`.
3. **Một route/group được gửi bởi hai AM peers**? So HA membership/nflog/gossip.
4. **Một AM gửi một lần nhưng người dùng nhận hai**? Xem downstream integration/Email forwarding/retries.
5. **Thông báo lặp lại sau vài giờ**? Xem `repeat_interval`/`group_interval` và lifecycle.

Làm rõ tầng trước giúp tránh thay nhầm `labeldrop`, `group_by` hoặc silence.

### 16.2. Runbook 15 bước

1. Ghi **thời điểm UTC**, alertname, service, target, cluster, receiver và hai notification payloads (redacted).
2. Xác nhận **đó thực sự là cùng sự cố** theo target identity, không phải hai nodes khác nhau.
3. So **full final labels** trong `/api/v2/alerts` trên các AM peers.
4. Nếu fingerprints khác, diff label names/values (đặc biệt replica, region, namespace, instance).
5. Lần ngược provenance labels qua rule expression, `labels:`, `external_labels`, `alert_relabel_configs`.
6. Xác định replica technical label nào được phép loại, không làm mất app identity.
7. Kiểm tra Prometheus A/B đang có cùng rules/config và targets, `/api/v1/alerts`/`ALERTS`.
8. Kiểm tra Prometheus đang gửi tới **tất cả Alertmanager peers**, không qua một VIP làm che topology.
9. Kiểm tra Alertmanager `/api/v2/status` và `alertmanager_cluster_members`/`failed_peers`.
10. Nếu fingerprint giống nhưng notifications trùng, xem routes/`continue`/receivers/grouping/silences.
11. Kiểm tra `group_wait`, `group_interval`, `repeat_interval` và nflog retention.
12. Xem integration logs (receiver/webhook/email) để phát hiện retry/fanout phía sau Alertmanager.
13. Tạo thay đổi **nhỏ và có kiểm soát** trên staging/canary; kiểm tra Prometheus/AM config trước rollout.
14. Test cả **no duplicate bình thường** và **failover một replica/peer**, cùng hai target khác nhau.
15. Rollout quan sát và rollback nếu alerts bị mất, routes sai hoặc HA health xấu hơn.

### 16.3. Không chữa spam bằng cách làm mất redundancy

Các “mẹo” sai cần tránh:
- Dừng rule evaluation trên P-B mà không có kiến trúc alerting ownership khác.
- Silence tất cả alerts từ `prometheus_replica=b` vô thời hạn.
- Cắt một Alertmanager peer khỏi network để chỉ còn một nơi gửi.
- Xóa nhãn `instance` hoặc `cluster` khỏi mọi alerts.
- Tắt toàn bộ resolved notifications chỉ vì nó làm tăng số messages (cần xem incident lifecycle policy).
- Tăng `repeat_interval` cực lớn mà không có chính sách escalation.
- Chỉ gửi alerts qua một load balancer đến một AM peer bất kỳ.
- Xóa notification log của Alertmanager khi không hiểu tác động resend.
- Bỏ health monitoring vì alerts “trông có vẻ ít đi”.

**Giải pháp phải giữ được tính chính xác của incident và khả năng dự phòng**, không chỉ giảm con số notifications/s.

## 17. Lab staging: xác minh dedup và failover mà không page production

### 17.1. Mục tiêu của lab

Dựng hoặc sử dụng môi trường staging đã được cấp quyền gồm:
- Hai Prometheus Server replicas có cùng targets/rules.
- Hai Alertmanager peers thuộc **cùng một gossip cluster**.
- Một **webhook capture** test độc lập, không nối người trực thật.
- Một target test có thể biểu diễn trạng thái down một cách an toàn.
- Quyền query HTTP APIs/metrics; quyền thay config staging nếu được phê duyệt.

Lab không bắt buộc phá mạng production. Mọi câu lệnh dưới đây là ví dụ để người học thực hiện ở staging; **chưa được chạy** trong nhiệm vụ tạo bài.

### 17.2. Bước 1 — Ghi phiên bản và đường cấu hình

```bash
prometheus --version
promtool --version
alertmanager --version
amtool --version
```

Nếu dùng Operator, ghi `Prometheus.spec.replicas`/`Alertmanager.spec.replicas`, tên CRDs, Operator version và source GitOps. Kiểm tra rendered `alerting.alert_relabel_configs` trước khi sửa.

### 17.3. Bước 2 — Xác minh config YAML

```bash
promtool check config /etc/prometheus/prom-a.yml
promtool check config /etc/prometheus/prom-b.yml
promtool check rules /etc/prometheus/rules/availability.yml
amtool check-config /etc/alertmanager/alertmanager.yml
```

Nếu file paths không có trong staging, dùng đường thực; các ví dụ không tạo file bằng cách tự thực hiện. `promtool` và `amtool` chỉ kiểm tra cú pháp/kiểu dữ liệu, không chứng minh alerts đã dedup qua network.

### 17.4. Bước 3 — So rules và labels tại hai nguồn

```bash
curl -sS 'http://prom-a.example.internal:9090/api/v1/rules'
curl -sS 'http://prom-b.example.internal:9090/api/v1/rules'
curl -sS 'http://prom-a.example.internal:9090/api/v1/alerts'
curl -sS 'http://prom-b.example.internal:9090/api/v1/alerts'
```

Kiểm tra:
- Cả hai có `CheckoutTargetDown` cùng expression, `for`, labels.
- Target test `checkout-1:8080` có cùng `job`/`instance` trên hai server.
- Khi chưa đến `for`, state có thể pending; không coi đó là lỗi.
- Nếu một bên firing, một bên không, xem scrape paths/clock/rule evaluation.
- Ghi `external_labels`, nhất là `cluster` và `prometheus_replica`.

### 17.5. Bước 4 — Xác minh các Alertmanager peers được khám phá

Trên **mỗi** Prometheus:
- Mở trang Status → Configuration hoặc API `/api/v1/status/config` nếu có quyền.
- Xác nhận discovery/targets của `alerting.alertmanagers` gồm **AM-1 và AM-2**, không phải một VIP ngẫu nhiên.
- Kiểm tra notifier error counters sau khi rule firing.
- Xác nhận URL/TLS/auth trỏ đúng cụm.

Trên **mỗi** AM:
- Query `/api/v2/status` và xem `alertmanager_cluster_members`.
- Xác nhận gossip ports/connectivity và route/webhook sandbox.
- Không cần chờ tất cả alerts gửi trước khi xác minh cấu hình.

### 17.6. Bước 5 — Tạo alert test theo cách được cấp quyền

Trong một staging-only target, hãy sử dụng tình huống **target down đã được mô phỏng bằng test fixture** hoặc một exporter test chuyên biệt. Đừng cố tắt exporter/Ingress production.

Nếu không có môi trường đủ quyền:
- Dùng unit test rule qua `promtool test rules`.
- Dùng JSON alert payload minh họa để phân tích lý thuyết fingerprints.
- Ghi NOT_RUN cho notification integration test, không giả lập thành PASS.

### 17.7. Bước 6 — Quan sát trước khi sửa label

Nếu môi trường đang gặp duplicates:
1. Để A/B cùng firing trong một khoảng đã kiểm soát.
2. Query `/api/v2/alerts` của AM-1/AM-2.
3. Lưu hai bộ labels và fingerprint.
4. Xác nhận khác nhau **chỉ** ở nhãn kỹ thuật `prometheus_replica`; nếu khác ở `cluster`/`instance`, cần điều tra riêng.
5. Xem webhook sandbox nhận bao nhiêu notification groups, với những labels nào.
6. Ghi `group_wait`/`repeat_interval` và receiver names để phân biệt repeat khỏi duplicate.

### 17.8. Bước 7 — Chuẩn hóa nhãn

Nếu nguyên nhân đã xác nhận là HA technical replica label, triển khai qua config source của **cả hai replicas**:

```yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
```

Nếu Operator đã tạo rule sẵn, **không thêm lại**; tìm label mismatch khác. Sau khi validate, reload/rollout theo workflow có phê duyệt. Không chỉnh trực tiếp một pod rồi kỳ vọng Operator giữ thay đổi.

### 17.9. Bước 8 — So final identity và số notification

Sau thay đổi:
- AM-1/AM-2 nhận cùng final labels cho incident trên `checkout-1:8080`.
- Không còn `prometheus_replica` trong alert payload.
- Giữ `cluster`/`job`/`instance`/`severity`/`team`.
- Có một logical alert instance với fingerprint ổn định trong một Alertmanager.
- Webhook sandbox có hành vi notification tương ứng một incident/group theo route.
- Bên gửi vẫn có thể tạo nhiều HTTP POSTs: đó là **redundancy**, không phải bốn pages.

Chỉ kết luận giảm duplicate khi quan sát webhook và final labels, không chỉ nhìn notification counters tổng.

### 17.10. Bước 9 — Failover P-A và P-B

Trong staging, theo quy trình được phê duyệt:
1. Mô phỏng P-A unavailable (không xóa dữ liệu production).
2. Kiểm tra P-B vẫn evaluate và gửi alerts tới AM-1/AM-2.
3. Khôi phục P-A, xem notification noise và fingerprint ổn định.
4. Lặp lại với P-B unavailable, P-A hoạt động.
5. Kiểm tra rule `for` khởi động lại không gây regression SLO.

**Nếu sau khi loại `prometheus_replica` thì chỉ P-A có thể gửi**, cấu hình không đạt HA; có thể đã dùng silence/route/filter sai ở P-B.

### 17.11. Bước 10 — Failover từng Alertmanager peer

Kiểm tra ở staging:
- AM-1 tạm unavailable, AM-2 vẫn nhận firing alerts và webhook nhận notification.
- AM-2 tạm unavailable, AM-1 vẫn nhận firing alerts và webhook nhận notification.
- Rejoin gossip đưa cluster members về mức dự kiến.
- Không có outbound notifications bị âm thầm bỏ do `Alertmanager target` bị single VIP che.

Đừng coi một duplicate notification tạm thời trong recovery là tín hiệu duy nhất; đánh giá cả **không mất alert** và thời gian phục hồi.

### 17.12. Bước 11 — Hai targets thật phải là hai alerts

Cho `checkout-1:8080` và `checkout-2:8080` đều down. Kiểm tra:
- Hai alert instances **khác fingerprint** vì `instance` khác.
- Alertmanager có thể đưa chúng vào **một group** theo `cluster,alertname,team`.
- Webhook template hiển thị rõ cả hai affected targets.
- Không có rule nào bỏ `instance`/`cluster` ngoài ý muốn.

Đây là bước bảo đảm **không bỏ sót sự cố** khi tối ưu chống spam.

### 17.13. Bước 12 — Kết quả lab

```text
LAB_ID:
PROMETHEUS_VERSIONS:
ALERTMANAGER_VERSION:
OPERATOR_VERSION:
PROM_A / PROM_B:
AM_PEERS:
TEST_TARGETS:
PROM_A/B_RULE_LABELS:
EXTERNAL_LABELS:
EFFECTIVE_ALERT_RELABEL:
AM1_FINAL_LABELS:
AM2_FINAL_LABELS:
FINGERPRINTS:
GROUP_BY / RECEIVER:
GOSSIP_MEMBERSHIP:
NORMAL_NOTIFICATION_COUNT:
P-A_DOWN_FAILOVER:
P-B_DOWN_FAILOVER:
AM-1_DOWN_FAILOVER:
AM-2_DOWN_FAILOVER:
TWO_TARGETS_IDENTITY:
SPLIT_BRAIN_RESULT: NOT_RUN / EXPECTED_FAIL_OPEN / INVESTIGATE
NO_ALERT_LOSS_CHECK:
VERDICT: PASS / NEEDS_FIX / INSUFFICIENT_DATA
```

**PASS** chỉ hợp lệ nếu có bằng chứng đúng trên staging. Nếu không có quyền test failover, ghi `NOT_RUN`, không tự nhận thành công.

## 18. Những lỗi thực tế dễ nhầm và cách đọc nguyên nhân

### 18.1. Hai alert fingerprints khác nhưng đều vào cùng group

**Dấu hiệu:** `group_by: [alertname,cluster]`, `/api/v2/alerts` có hai records với `prometheus_replica=a/b`. Người trực nhận một message chứa hai dòng cùng incident.

**Nguyên nhân:** Grouping gom hai alert instances khác labels, **không dedup**. Khắc phục bằng cách chuẩn hóa nhãn replica ở `alerting.alert_relabel_configs`, không chỉ sửa `group_by`.

### 18.2. Một fingerprint nhưng hai webhook notifications

Có thể do:
- Alertmanager peers thuộc hai gossip clusters/partition.
- Routes `continue: true` gửi hai receivers cùng endpoint.
- Webhook integration tự retry sau timeout.
- Một notification là `resolved`, cái còn lại là `firing`.
- Một notification là repeat theo `repeat_interval`.

Kiểm tra `/api/v2/status`, `/api/v2/alerts/groups`, notification log metrics và webhook request IDs/time. **Không tự xóa `instance`**, vì identity không phải nguồn lỗi.

### 18.3. Sau khi bỏ replica label, một alert được “mất”

Nếu hai targets thực sự khác nhau nhưng bộ nhãn còn lại trở thành giống nhau, bạn có thể đã bỏ nhầm:
- `instance`/`pod`/`cluster`/`namespace`.
- Nhãn `replica` của **ứng dụng** thay vì Prometheus.
- Một label khác mà alerts phụ thuộc để phân biệt.

Cần rollback quy tắc labeldrop sai, khôi phục label schema, xác minh từng target và runbook alert correctness. Giảm số alerts bằng cách làm mất identity là lỗi nghiêm trọng.

### 18.4. Kỳ vọng không có duplicate khi split-brain

Alertmanager HA được thiết kế **fail open**. Nếu gossip cluster bị chia 1+2 và cả hai phân vùng còn nhận alerts, hai notifications có thể xuất hiện. Đây là đánh đổi để không bỏ sót một cảnh báo nghiêm trọng. Theo dõi cluster health và khôi phục gossip; không kỳ vọng một flag `--no-duplicates-ever` không tồn tại.

### 18.5. Hai Prometheus replicas không thực sự cùng targets

Nếu P-A scrape `checkout-1:8080` còn P-B scrape `10.0.0.11:8080` và không có nhãn canonical identity, Prometheus có thể sinh hai alerts có `instance` khác nhau dù là cùng server vật lý. Kiểm tra target relabeling/service discovery, thiết kế label `instance` chuẩn và consistent; **không** xóa `instance` toàn bộ chỉ để làm hai alert giống nhau.

### 18.6. `prometheus_replica` đã bỏ nhưng alert vẫn khác ở `prometheus`

Trong Operator, `prometheus` external label thường biểu thị **Prometheus resource/installation**. Hai Prometheus resources khác nhau có thể vừa scrape overlapping targets vừa chạy cùng rules. Nếu chúng thuộc hai stacks khác trách nhiệm, giữ `prometheus` có thể đúng để tránh nhầm. Nếu thật sự là một HA logical pair, cần thiết kế labeling/ownership phù hợp thay vì xóa indiscriminately.

### 18.7. Silence cũ không còn hiệu lực sau normalization

Nếu một silence dùng matcher `prometheus_replica="a"`, khi alert payload đã bỏ nhãn này, matcher sẽ không còn khớp. Người trực có thể ngỡ silences “bị mất”. Kiểm tra và cập nhật silences theo labels còn hợp lệ, có audit/time-bound change; không tạo silence quá rộng.

### 18.8. `group_wait` ngắn nên notifications liên tiếp

Một group nhận cảnh báo A, gửi sau `group_wait:0s`, rồi cảnh báo B phát sinh sát đó sẽ vào `group_interval` tiếp theo; nếu cấu hình group intervals nhỏ, notifications tới gần nhau. Tăng `group_wait` phù hợp có thể gom các alerts liên quan, nhưng không sửa labels khác fingerprint.

### 18.9. `repeat_interval` khác `data.retention`

Nếu `repeat_interval:24h` nhưng notification log retention thực thấp hơn, Alertmanager có thể gửi lại sớm theo giới hạn retention. Xem config/`--data.retention` thực và log/reload. Không coi notification mới sau restart là HA duplicate lỗi khi lịch sử gửi bị mất.

### 18.10. Failover Alertmanager nhưng route configs khác

AM-1 có `receiver=team-a`, AM-2 có `receiver=team-b` cùng một địa chỉ page. Khi AM-1 down, AM-2 có thể bắt đầu gửi các notifications khác format; khi hai peers sống, có thể có trùng từ hai receiver identities. Giải pháp là **đồng bộ route/receiver config** giữa peers, không chỉ gossip.

### 18.11. Một Prometheus gửi lỗi, nhưng người trực vẫn nhận alert

Đó có thể là HA đúng: P-A gửi tới AM-1 lỗi, P-B và AM-2 vẫn gửi. Tuy nhiên, lỗi notifier P-A vẫn cần khắc phục để giữ redundancy; không đánh dấu **healthy** chỉ vì có người nhận một page.

### 18.12. Metrics `ALERTS` nhiều hơn số page

Hai Prometheus replicas mỗi bên có `ALERTS{alertstate="firing"}=1` cho cùng target, tổng federation có thể hiển thị 2. Điều này **không** có nghĩa Alertmanager đã gửi hai notifications; phải so final labelsets/fingerprints và notification metrics.

## 19. Bài tập tình huống có đáp án

Các dữ liệu và phản hồi mẫu dưới đây là **giả định** để luyện chẩn đoán; không phải kết quả benchmark hay production đã được kiểm tra.

### Bài 1 — Hai replicas, một target

P-A và P-B chạy cùng rule `TargetDown` cho `instance="api-1:8080"`, cùng `cluster="prod-a"`, cùng severity/team. P-A gửi `prometheus_replica="a"`, P-B gửi `prometheus_replica="b"`. Alertmanager xem mấy identities?

**Đáp án:** Hai fingerprints/alert instances, vì final labelsets khác nhau ở `prometheus_replica`. Đặt rule `labeldrop` chính xác cho nhãn kỹ thuật này ở `alerting.alert_relabel_configs` trên cả hai Prometheus instances.

### Bài 2 — Chỉ thay `group_by`

Người trực sửa `group_by: [cluster,alertname]` nhưng Alertmanager API vẫn hiển thị hai alerts với `prometheus_replica=a/b`. Đây đã là dedup đúng chưa?

**Đáp án:** Chưa. Grouping có thể gộp hai alerts vào một notification batch nhưng chúng vẫn có **hai identities**. Phải chuẩn hóa final alert labels; đừng dựa vào group_by để che duplicates.

### Bài 3 — Có nên xóa `instance` không?

Hai alerts khác nhau ở `instance="api-1"` và `instance="api-2"`, các labels khác giống. Có thể xóa instance để chỉ còn một page không?

**Đáp án:** Không nếu hai targets thật sự khác nhau. Đó là hai incidents/alert instances hợp lệ. Có thể grouping chúng theo cluster/alertname thành một message nhưng giữ identity từng target.

### Bài 4 — Ngăn hai clusters bị gộp

Prod-a và prod-b đều có `instance="api-1"` down. Bỏ nhãn `cluster` có hậu quả gì?

**Đáp án:** Có thể gộp hai incidents khác cluster thành cùng fingerprint, che sự cố hoặc route nhầm team. Giữ `cluster` để phân biệt failure domains.

### Bài 5 — Thay annotations

P-A `description="CPU 93%"`, P-B `description="CPU 95%"`. Labels giống nhau. Có tạo hai fingerprints không?

**Đáp án:** Không vì annotations không định danh alert. Tuy nhiên nội dung message có thể thay đổi theo trạng thái nhận mới nhất; tránh gửi phép đo biến động dưới dạng label.

### Bài 6 — `$value` trong labels

Rule đặt `labels.current_cpu='{{ $value }}'`. Tại sao dễ gây spam?

**Đáp án:** Mỗi lần giá trị khác có thể làm alert labelset/fingerprint đổi, sinh alert “mới”. Đưa số liệu vào `annotations`, giữ labels nhận diện ổn định.

### Bài 7 — External labels được thêm khi nào?

Hai replicas có `external_labels.prometheus_replica=a/b`, `alert_relabel_configs` bỏ tên này. Thứ tự áp dụng?

**Đáp án:** Rule expression + rule labels → bổ sung external labels khi gửi alert → **alert relabeling** → Alertmanager. Vì vậy rule có thể bỏ nhãn được thêm từ external labels.

### Bài 8 — Vị trí đúng của cấu hình

Một người đặt `alert_relabel_configs` ở cấp top-level của `prometheus.yml`. Có đúng schema không?

**Đáp án:** Không. Nó phải ở **`alerting.alert_relabel_configs`**. Cần `promtool check config` trên cấu hình được render; không coi fragment YAML có nội dung đúng nhưng sai vị trí là usable.

### Bài 9 — Xóa replica label khỏi `global.external_labels`

Có thể bỏ nhãn này khỏi cả hai Prometheus để giảm duplicate alerts không?

**Đáp án:** Có thể tác động tới HA remote_write/Thanos/Mimir dedup vì backend cần phân biệt replicas. Ưu tiên chuẩn hóa **alert payload** bằng `alert_relabel_configs`, giữ metrics external labels nếu kiến trúc cần.

### Bài 10 — Nhiều HTTP sends

Hai Prometheus replicas gửi tới hai Alertmanager peers, có bốn HTTP sends cho một logical alert. Có chắc bốn notifications tới người trực không?

**Đáp án:** Không. Đây là HA fanout hợp lệ. Alertmanager identity/gossip/nflog có thể giúp một notification group trong điều kiện bình thường.

### Bài 11 — Một Alertmanager endpoint qua load balancer

Mỗi Prometheus chỉ gửi tới `am-lb:9093`, sau LB là hai AM peers. Tại sao không phù hợp khuyến nghị HA?

**Đáp án:** Mỗi peer không chắc nhận tất cả active alerts; failover có thể mất alert state nếu peer trước chết. Tài liệu Alertmanager khuyến nghị Prometheus gửi **tới mọi peer trực tiếp** hoặc discovery tương đương.

### Bài 12 — Chặn port 9094

AM-1/AM-2 đều healthy trên 9093 nhưng không gossip do 9094 bị chặn. Có thể page trùng không?

**Đáp án:** Có. Peers không chia sẻ silences/nflog, có thể gửi độc lập. Kiểm tra cluster members/failed peers, NetworkPolicy, advertise address và transport.

### Bài 13 — Split-brain

AM cluster 3 peers bị chia nhóm 1+2, cùng logical alert firing. Người trực nhận hai notifications. Có phải lỗi `labeldrop`?

**Đáp án:** Không nhất thiết. Trong split-brain, Alertmanager **fail open**, ưu tiên gửi ít nhất một notification từ mỗi phân vùng có thể hoạt động. Kiểm tra final labels rồi cluster membership trước khi sửa rule labels.

### Bài 14 — Silences có replicate không?

Tạo silence trên AM-1, AM-2 cũng có thể thấy không?

**Đáp án:** Có trong cluster gossip khỏe theo eventual consistency. Nếu hai peers không thấy cùng silences, kiểm tra peer connectivity/split-brain, không giả định mọi silence sẽ đồng bộ ngay tức khắc.

### Bài 15 — Active alerts có gossip thay cho Prometheus sends không?

Prometheus chỉ gửi tới AM-1. AM-1 chết, AM-2 vẫn alive. Có thể nhờ gossip chắc chắn AM-2 đang giữ mọi alerts không?

**Đáp án:** Không. Active alerts không được dùng như một hàng đợi replicated để thay thế sender fanout; Prometheus cần gửi trực tiếp tới **tất cả Alertmanager peers**.

### Bài 16 — `for=5m` và hai nguồn lệch vài giây

P-A firing trước P-B 15 giây. Có bắt buộc cùng `startsAt` để dedup không?

**Đáp án:** Không; fingerprint dựa trên labels. Nhưng differences có thể ảnh hưởng notifications/resolved timing; vẫn kiểm tra datasets/rule configs.

### Bài 17 — `group_wait` bằng 0

Hai alerts liên quan xuất hiện cách nhau 10 giây, `group_wait=0`. Tại sao có thể nhận nhiều messages?

**Đáp án:** Group gửi ngay alert đầu, alert thứ hai đến sau có thể tạo notification kế tiếp theo `group_interval`. Dùng group_wait hợp lý để batch, nhưng vẫn cần identity đúng.

### Bài 18 — Repeat sau 4 giờ

`repeat_interval=4h`, incident kéo dài sáu giờ và được page hai lần cách nhau khoảng bốn giờ. Có phải HA dedup thất bại?

**Đáp án:** Không. Đây có thể là **notification reminder** chủ đích. Đối chiếu timestamp, repeat policy và group changes.

### Bài 19 — Repeat vượt retention

`repeat_interval=24h`, Alertmanager nflog retention thấp hơn. Vì sao gửi lặp sớm hơn kỳ vọng?

**Đáp án:** Notification repeat bị giới hạn bởi thời gian lưu notification log theo docs. Kiểm tra `--data.retention` và đã restart/restore state đúng chưa.

### Bài 20 — Route `continue:true`

Một alert critical team=platform match cả `pager-primary` và `pager-secondary`, hai receivers cùng gửi về một mailbox. Làm sao sửa?

**Đáp án:** Kiểm tra routing tree và mục đích fanout. Nếu không muốn hai integrations nhận cùng một sự cố, chỉnh `continue`/matchers/receivers. Đây là routing duplicate, không phải cần xóa thêm nhãn.

## 20. Checklist nghiệm thu chống cảnh báo trùng

### 20.1. Identity của sự cố

- [ ] Hai Prometheus HA replicas thực sự scrape cùng targets và evaluate cùng rules.
- [ ] Phân biệt **HA replication** với **sharding** chia targets.
- [ ] Định nghĩa incident identity: `alertname`, `cluster`, `job`, `instance`, `namespace`, `service`, `severity` khi cần.
- [ ] Không đưa số đo biến động/`$value`/timestamp vào alert **labels**.
- [ ] So **final labels/fingerprint trên Alertmanager**, không chỉ local `ALERTS`.
- [ ] Chỉ bỏ nhãn kỹ thuật `prometheus_replica` sau khi xác định đúng provenance.
- [ ] Không xóa `instance`, `cluster`, nhãn pod/app replica gây mất phân biệt incidents.
- [ ] Đã kiểm tra hai targets thật sự khác nhau vẫn tạo hai alert identities.

### 20.2. Prometheus và Operator

- [ ] `alert_relabel_configs` được đặt đúng trong **`alerting.alert_relabel_configs`**.
- [ ] `labeldrop` regex khớp chính xác tên nhãn, không dùng `.*`.
- [ ] Biết alert relabeling được áp **sau `external_labels`**.
- [ ] Không sửa metric/remote_write labels khi chỉ cần chuẩn hóa alert payload.
- [ ] Rule files và external labels của P-A/P-B được review cho consistency.
- [ ] Nếu dùng Operator, kiểm tra **rendered config** vì rule loại `prometheus_replica` có thể đã được tạo tự động.
- [ ] `promtool check config` và `check rules` đạt trên phiên bản thực.

### 20.3. Alertmanager HA và notification routing

- [ ] Mỗi Prometheus gửi alerts tới **mọi Alertmanager peers**, không qua một LB duy nhất.
- [ ] Peers thuộc cùng gossip cluster, có kết nối trên cluster port và advertise address đúng.
- [ ] Giám sát `alertmanager_cluster_members`, `failed_peers`, `up` và expected inventory.
- [ ] Hiểu gossip đồng bộ **silences/nflog**, không thay thế việc Prometheus gửi alert tới từng peer.
- [ ] Chấp nhận cơ chế **fail-open** có thể page trùng khi split-brain.
- [ ] `group_by` chỉ gom alerts, không thay fingerprint dedup.
- [ ] `group_wait`/`group_interval`/`repeat_interval` hợp SLO và notification-log retention.
- [ ] Routes `continue: true` và receivers không gửi trùng tới cùng downstream ngoài chủ đích.
- [ ] Silences/templates không còn phụ thuộc nhãn replica đã loại.
- [ ] Kiểm tra downstream webhook/email/PagerDuty retries và dedup riêng.

### 20.4. Kiểm thử tính đúng và dự phòng

- [ ] Hai Prometheus cùng firing một incident → **same final labels**.
- [ ] Staging gossip khỏe → không spam notification cho cùng incident.
- [ ] P-A down → P-B vẫn gửi alerts; P-B down → P-A vẫn gửi.
- [ ] AM-1 down → AM-2 vẫn notify; AM-2 down → AM-1 vẫn notify.
- [ ] Hai targets/clusters khác nhau không bị gộp nhầm.
- [ ] Không silence một replica vĩnh viễn để “chữa” duplicate.
- [ ] Có webhook test, redaction, change approval và rollback.
- [ ] Test chưa chạy được ghi **NOT_RUN**, không tuyên bố PASS.
- [ ] Kết luận rõ **PASS / NEEDS_FIX / INSUFFICIENT_DATA** kèm labels, timestamps, version và bằng chứng.

## 21. Tài liệu tham khảo chính thức

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): schema `alerting.alert_relabel_configs`, external labels và Alertmanager discovery.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels/annotations, `ALERTS`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/alerts`, `rules` và `status/config`.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): kiểm tra cấu hình, rules và unit tests.
- [Alertmanager — Overview](https://prometheus.io/docs/alerting/latest/alertmanager/): dedup, grouping, silences, inhibition.
- [Alertmanager — High Availability](https://prometheus.io/docs/alerting/latest/high_availability/): gossip/nflog, fail-open, gửi tới mọi peers.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): routing, group/repeat intervals và receivers.
- [Alertmanager — Alerts API](https://prometheus.io/docs/alerting/latest/alerts_api/): labels/fingerprint, annotations, APIv2.
- [Prometheus Operator — HA](https://prometheus-operator.dev/docs/platform/high-availability/): HA replicas, shards và gossip.
- [Prometheus Operator — API](https://prometheus-operator.dev/docs/api-reference/api/): replica labels, `additionalAlertRelabelConfigs`.
- [Grafana — Meta monitoring](https://grafana.com/docs/grafana/latest/alerting/set-up/meta-monitoring/): notification và peer health metrics.
