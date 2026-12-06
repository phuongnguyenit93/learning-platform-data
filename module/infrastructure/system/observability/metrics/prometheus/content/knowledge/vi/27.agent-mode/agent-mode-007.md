# Chọn Server hoặc Agent theo nhu cầu truy vấn, quy tắc và vận hành tại chỗ

## Mục tiêu và phạm vi bài học

Trong chương **Chế độ Agent** của module **OBSERVABILITY_METRICS_PROMETHEUS**, câu hỏi quan trọng khi thiết kế hệ thống không phải “Agent có nhẹ hơn Server không?”, mà là **dữ liệu metrics cần được truy vấn, đánh giá quy tắc và vận hành độc lập ở đâu?** Prometheus Server và Prometheus Agent cùng dùng cơ chế **pull/scrape**, service discovery và relabeling, nhưng khác căn bản ở nơi lưu trữ, nơi chạy PromQL, nơi đánh giá recording/alerting rules và mức phụ thuộc vào hệ thống lưu trữ từ xa.

Bài này hướng dẫn lựa chọn theo yêu cầu nghiệp vụ, khả năng vận hành, failure modes và chi phí thực tế. Không nên coi Agent là “Prometheus Server nhỏ hơn nhưng vẫn chạy được mọi thứ”. Khi bật Agent mode, Prometheus tối ưu thu thập rồi **gửi qua remote write**; nó **không cung cấp local PromQL/query API có dữ liệu**, không chạy recording rules hoặc alerting rules và không giữ **TSDB block storage dùng cho truy vấn lịch sử**. Nó vẫn có **WAL chuyên dụng**, các endpoint trạng thái và khả năng quan sát mục tiêu scrape; vì thế nói Agent “không lưu gì trên đĩa” cũng sai.

Sau bài học, người học có thể:

1. Phân biệt khả năng của Server và Agent bằng một ma trận có các yêu cầu bắt buộc.
2. Vẽ luồng dữ liệu của **Server-only**, **Server + remote_write**, **Agent → remote backend** và mô hình **hybrid**.
3. Quyết định theo nhu cầu **truy vấn tại chỗ**, **đánh giá recording rules**, **alerting rules**, **retention** và khả năng sống sót khi mạng/backend trung tâm lỗi.
4. Hiểu vai trò của WAL Agent, các giới hạn retry/retention và sự khác biệt với TSDB blocks của Server.
5. Xác định chính xác nơi đặt Grafana datasource, query API, Alertmanager, remote rule evaluator và dashboard tự giám sát.
6. Cấu hình `--agent` và `--storage.agent.path` trên Prometheus hiện hành, phân biệt cú pháp `--enable-feature=agent` đời cũ.
7. Dùng `promtool check config --agent`, kiểm tra targets/SD/`/metrics`/readiness mà không thử truy vấn API không được Agent hỗ trợ.
8. Chọn mô hình Kubernetes Operator `Prometheus` so với `PrometheusAgent` và các lựa chọn HA/sharding.
9. Dự toán tài nguyên CPU/RAM/disk/network, chi phí remote backend, cảnh báo về high cardinality và giới hạn WAL.
10. Xây dựng kế hoạch chuyển Server → Agent hoặc Agent → Server mà không mặc định dữ liệu lịch sử được mang sang.
11. Điều tra outage mạng, receiver 429/5xx, queue backlog, source self-monitoring và khoảng trống dữ liệu.
12. Thực hiện bài lab đọc/kiểm tra cấu hình trong staging, giải tình huống và hoàn thành checklist nghiệm thu.

**Phạm vi:** Đây là bài học tiếng Việt độc lập về **Prometheus server binary chạy ở Server mode hoặc Agent mode**. Nó không đồng nhất với tên thương mại “Grafana Agent” (sản phẩm khác) hoặc mọi OpenTelemetry Collector. Đối với Kubernetes, Prometheus Operator có CRD `PrometheusAgent`; đó là cách **quản lý Agent** qua Operator, không phải một engine truy vấn PromQL mới. Mọi lệnh, URL, số liệu đều là ví dụ, chưa được thực thi trong môi trường của người đọc. Các khác biệt theo phiên bản được ghi rõ, đặc biệt Prometheus 2.x/3.x.

## 1. Kết luận chọn nhanh trước khi thiết kế

**Chọn Prometheus Server** khi một trong các yêu cầu sau **phải thực hiện ngay tại máy/cụm đó**:
- Có người hoặc công cụ gọi `/api/v1/query`, `/api/v1/query_range` để chạy PromQL **trực tiếp trên instance này**.
- Grafana cần đọc metrics từ **Prometheus local** ngay cả khi trung tâm không thể truy cập.
- Recording rules phải chạy tại chỗ để tạo aggregate series hoặc có dependency local.
- Alerting rules phải đánh giá và tiếp tục gửi alerts tại chỗ qua Alertmanager khi mất kết nối đến backend trung tâm.
- Cần giữ **dữ liệu lịch sử cục bộ nhiều giờ/ngày**, có TSDB blocks, retention và compaction để phục vụ chẩn đoán offline.
- Phải điều tra sự cố mạng/remote receiver bằng cách đối chiếu raw metrics trong local query engine.

**Chọn Prometheus Agent** khi **tất cả** các điều kiện dưới đây được thỏa:
- Công việc tại edge/cụm chủ yếu là **service discovery + scrape + remote write**.
- PromQL/Grafana/rules/alerting đã có nơi chạy **phía trung tâm hoặc trên một Server khác**.
- Chấp nhận rằng nếu đường truyền/remote backend gián đoạn, không có local historical-query fallback từ Agent.
- Có remote-write receiver tương thích, chính sách bảo mật/tenant/retention/HA và đầu mối vận hành rõ ràng.
- Có ngân sách cho WAL tạm, retry/backpressure, số labels/series, và giám sát sự sống còn của sender độc lập với đích nhận.

**Chọn mô hình hybrid** khi muốn cả hai lợi ích nhưng ở **những trách nhiệm khác nhau**: dùng Agent thu thập ở nhiều edge clusters rồi gửi tới backend trung tâm, đồng thời giữ một hoặc vài Server **được giới hạn phạm vi** cho các metrics/rules sống còn tại chỗ. Hybrid **không** có nghĩa tự động chạy cả hai collector trên mọi target; nếu cùng scrape một target hai lần, phải định nghĩa dedup/identity và chi phí.

## 2. Ma trận chức năng Server so với Agent

| Khả năng | Server mode | Agent mode |
| --- | --- | --- |
| Scrape `/metrics` từ targets | Có | Có |
| Static/file/Kubernetes/HTTP service discovery | Có, tùy config và quyền | Có, cùng cơ chế SD/scrape |
| Target relabeling, metric relabeling | Có | Có |
| `remote_write` tới receiver hỗ trợ | Có, **tùy chọn** | Có, là luồng xuất dữ liệu cốt lõi |
| Local TSDB blocks/chunks/index, compaction | Có | Không có full local TSDB blocks phục vụ query |
| WAL phục hồi ngắn hạn | Có WAL thuộc Server Head/TSDB | Có Agent-specific WAL |
| Local PromQL instant/range query | Có | **Không** |
| Local `/api/v1/query`, `/api/v1/query_range` như datasource | Có | **Không sử dụng được để truy vấn dữ liệu local** |
| Local `rule_files` với recording rules | Có | **Không chạy** |
| Local alerting rules và `for` state | Có | **Không chạy** |
| Alertmanager notification do rule evaluator local gửi | Có | **Không** |
| Target/SD/status UI, `/metrics`, readiness | Có | Có, với phần query/rules bị vô hiệu |
| Grafana trực tiếp query chính instance | Có | Không; trỏ Grafana tới backend khác |
| Giữ local history khi receiver mất mạng | Có theo retention cục bộ | Chỉ có WAL tạm để **gửi lại**, không để query |
| Offline troubleshooting bằng local PromQL | Có | Không |
| Khôi phục data khi mất remote-write backend | Local blocks còn dữ liệu theo retention, cần quy trình backfill riêng | Giới hạn bởi Agent WAL/retention/retry; không tự backfill mọi dữ liệu |
| Tối ưu RAM/CPU ở edge thuần gửi | Không chuyên biệt, nhưng có thể tinh chỉnh | Thường hiệu quả hơn nếu không cần engine/index |
| Long-term remote retention | Chỉ khi có backend/remote integration | Chỉ khi receiver/backend cung cấp |

**Đọc cột “Có” đúng ngữ cảnh:** Server có thể vừa lưu cục bộ, vừa remote write; không có yêu cầu “đã dùng remote write thì phải chuyển sang Agent”. Ngược lại, một Agent đứng trước remote receiver **không tự tạo** query/rules/retention ở phía receiver nếu backend đó chỉ nhận dữ liệu mà không phục vụ những chức năng này.

### 2.1. Ba nhầm lẫn thường thấy

1. **“Agent cũng dùng Prometheus nên PromQL vẫn chạy được.”** Không. Agent không vận hành local query engine. Cần một Prometheus Server, Mimir/Cortex/Thanos query service hoặc một backend PromQL-compatible phù hợp.
2. **“Server có remote_write thì mất local PromQL.”** Sai. Server tiếp tục có full local TSDB/query/rules/alerting nếu được cấu hình; remote_write là một đường xuất dữ liệu bổ sung.
3. **“Agent không cần disk.”** Sai. Agent cần WAL, state và volume phù hợp để chịu được retry/restart; bỏ volume có thể làm mất backlog khi pod bị thay thế.

### 2.2. Chức năng “alerting” phải tách làm hai lớp

- **Rule evaluator:** tính PromQL conditions theo `evaluation_interval` và `for`; Server có thể làm việc này, Agent không.
- **Alertmanager:** nhận, nhóm, khử trùng lặp và định tuyến alerts; bản thân Alertmanager **không thay thế rule evaluator**.

Nếu triển khai **chỉ Agent + Alertmanager**, hệ không tự tạo một rule kiểu `up == 0` từ dữ liệu agent scrape. Phải có engine đánh giá rules ở backend trung tâm hoặc Server khác, và phải test đường gửi alerts khi xảy ra mất kết nối.

## 3. Kiến trúc dữ liệu: ba kiểu triển khai

### 3.1. Chỉ Server tại chỗ

```mermaid
flowchart LR
    T["Application / exporters"] --> S["Prometheus Server"]
    S --> TS["Local Head + WAL + TSDB blocks"]
    TS --> P["PromQL query engine"]
    P --> G["Grafana (datasource local)"]
    P --> R["Recording/alerting rule manager"]
    R --> AM["Alertmanager"]
```

Phù hợp một cụm sản xuất cần query ngay tại cluster và alert độc lập. Đánh đổi: vận hành disk retention, TSDB compaction, CPU/RAM query engine và local high availability.

### 3.2. Server vừa local vừa remote write

```mermaid
flowchart LR
    T["Targets"] --> S["Prometheus Server"]
    S --> L["Local TSDB"]
    L --> Q["Local PromQL + rules"]
    S --> W["Server WAL → remote_write queue"]
    W --> B["Remote backend / long-term retention"]
    B --> C["Global Grafana / ruler (nếu có)"]
```

Server **không tự mất** query/rules chỉ vì đã bật remote_write. Đây thường là lựa chọn khi:
- Có yêu cầu alerting local và xem nhanh dashboard local.
- Vẫn muốn có global view/retention ở trung tâm.
- Chấp nhận chi phí của **cả TSDB Server lẫn remote write sender**.

Phải tránh ghi cùng recording results hai lần nếu vừa tính rule ở local vừa có central rule ghi cùng series tên/labelset. Cần xác định source-of-truth/ownership của mỗi rule.

### 3.3. Agent ở edge, truy vấn/rules tại trung tâm

```mermaid
flowchart LR
    T["Edge targets / exporters"] --> A["Prometheus Agent"]
    A --> W["Agent WAL + remote_write queues"]
    W --> N["Network / ingress / auth"]
    N --> B["Remote-write-compatible backend"]
    B --> Q["Central query engine / PromQL API"]
    Q --> G["Grafana global dashboard"]
    Q --> R["Central alert/recording rule evaluator"]
    R --> AM["Alertmanager"]
```

**Lưu ý:** Sơ đồ “central query engine + central rule evaluator” là **yêu cầu kiến trúc phải được triển khai riêng**. Remote write receiver có thể thuộc một nền tảng hoàn chỉnh như Mimir, Thanos Receive + Query + Ruler hoặc một dịch vụ cloud; không giả định một URL `/api/v1/write` tự cung cấp đủ mọi chức năng.

### 3.4. Hybrid: giữ đường giám sát sống còn gần nguồn

```text
Cluster A:
  Agent → global backend                 [toàn bộ metrics cho global view]
  Server local (subset targets) → local rules → local Alertmanager
                                     [cảnh báo thiết yếu khi WAN down]

Cluster B:
  Agent → global backend                 [tối ưu edge footprint]

Trung tâm:
  Remote storage + query + ruler + Grafana + Alertmanager
```

Lợi ích: global view vẫn nhận dữ liệu từ Agents khi mạng khỏe, còn subset rules tại cluster A hoạt động khi trung tâm lỗi. Rủi ro: duplicate scrape/duplicate remote series nếu thiết kế không rõ. Chọn subset targets và external labels rõ, không bật cả hai collector scrape và remote write cùng một nhãn identity mà không hiểu dedup.

## 4. Cây quyết định dựa trên yêu cầu không thể thương lượng

```mermaid
flowchart TD
    A["Định nghĩa nhu cầu cụ thể của cluster"] --> B{"Có bắt buộc query PromQL tại chỗ?"}
    B -->|Có| S["Chọn Server hoặc thêm Server local"]
    B -->|Không| C{"Có local recording/alerting rules bắt buộc?"}
    C -->|Có| S
    C -->|Không| D{"Cần giữ local lịch sử khi WAN/receiver mất?"}
    D -->|Có| S
    D -->|Không| E{"Đã có remote backend + query/ruler + alert delivery?"}
    E -->|Chưa| F["Không chuyển thuần Agent; bổ sung backend/hybrid"]
    E -->|Có| H{"Chấp nhận WAL-only retry horizon và giám sát độc lập?"}
    H -->|Không| F
    H -->|Có| AG["Agent phù hợp để thử trên staging/canary"]
```

### 4.1. Phân loại tiêu chí

| Tiêu chí | Trọng số gợi ý | Server có lợi khi | Agent có lợi khi |
| --- | --- | --- | --- |
| Truy vấn khẩn cấp ngay tại cluster | Bắt buộc nếu SLO yêu cầu | Luôn có local query theo TSDB retention | Không đáp ứng một mình |
| Alerting sống khi WAN đứt | Bắt buộc nếu an toàn vận hành | Local rule evaluator | Cần thiết kế đường alert khác/hybrid |
| Local recording rules/preaggregation | Bắt buộc nếu có dependency | Tính tại chỗ | Phải chuyển về nơi khác |
| Global dashboards và centralized retention | Quan trọng | Server + remote_write vẫn đáp ứng | Là mô hình tự nhiên |
| Chi phí CPU/RAM tại edge | Tùy budget | Query/index thường tốn hơn | Giảm footprint nếu chỉ scrape/ship |
| Disk/local data recovery | Quan trọng | Lưu theo retention/backup đã đặt | WAL tạm, không local history |
| Độ bền trong outage dài | Quan trọng | Local data có thể vẫn tồn tại, cần remote catch-up/backfill riêng | WAL có thể không đủ để replay |
| Vận hành K8s đa cụm | Quan trọng | Nhiều TSDB/rules cần quản lý | Tập trung query/rules nhưng đòi backend đáng tin |
| Tenant/HA/dedup | Quan trọng | Phải thiết kế nếu remote write | Cũng phải thiết kế, không tự có |

“Trọng số” là phân loại quyết định, không phải phép chấm điểm phổ quát. Nếu một tiêu chí **bắt buộc** mà Agent không thể đáp ứng, không được dùng tổng điểm tiết kiệm tài nguyên để bỏ qua nó.

### 4.2. Những câu hỏi bắt buộc hỏi owner trước khi triển khai

- Khi central WAN down trong **30 phút / 4 giờ / một ngày**, ai phải tiếp tục nhìn dashboard và nhận alerts?
- Những recording rules nào đang phục vụ SLO, autoscaling hay bảng thống kê có dependency?
- Có bao nhiêu ngày dữ liệu phải query được tại chỗ? Có backup/RPO/RTO cho local TSDB không?
- Backend trung tâm có **thật** sự chạy PromQL/rules hay chỉ nhận remote write?
- Một sample vừa scrape phải xuất hiện ở dashboard trung tâm trong bao nhiêu giây?
- Hạ tầng có phương án giảm blast radius khi một tenant/batch gây overload receiver?
- Ai sở hữu certificates, secrets, quota, log, error budgets và runbook?
- Có cần tách edge producers khỏi governance ở trung tâm, và traffic cross-region có được phép không?

**Kết quả đầu ra của bước chọn mode phải là một hợp đồng tính năng.** Không chỉ ghi “chọn Agent vì nhẹ” trong tài liệu kiến trúc.

## 5. Quyết định theo nhu cầu truy vấn cục bộ và Grafana

### 5.1. Truy vấn PromQL là năng lực của Server, không phải UI trang Targets

Ở Server mode, người học có thể dùng:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up'

curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(process_cpu_seconds_total[5m])' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=1m'
```

Server trả Instant vector hoặc Range matrix khi expression hợp lệ và dữ liệu tồn tại. Query engine dùng local TSDB, có thể phối hợp remote read nếu được cấu hình theo phiên bản/hệ thống.

Ở **Agent mode**, các API query này **không được cung cấp như một local PromQL datasource**. Một số routes UI/API liên quan cấu hình, targets, SD và build status vẫn có; đừng nhầm “trang web mở được” với “instance có query engine”.

### 5.2. Grafana phải trỏ đúng nơi có query engine

| Nhu cầu Grafana | Nơi nên đặt datasource |
| --- | --- |
| Dashboard khẩn cấp trong một site không có WAN | Local Prometheus Server |
| Dashboard tổng hợp nhiều clusters theo historical data | Central PromQL-compatible backend |
| Dashboard SLO cần rule/remote data sau scrape | Backend có query/rules/retention |
| Xem target scrape gần nguồn | Agent `/targets` hoặc status UI (không phải dashboard PromQL) |
| So local với remote để kiểm tra lag | Server local cùng backend remote; Agent không có query history local |

Nếu chỉ có Agent + một remote_write receiver không hỗ trợ truy vấn, Grafana **không** thể lấy history từ Agent qua `/api/v1/query_range`. Cần thêm query service đúng sản phẩm.

### 5.3. Truy vấn hiện trạng trong sự cố mạng

Giả sử service checkout vẫn chạy nhưng mất đường WAN tới trung tâm:
- Server có local TSDB: người trực có thể chạy `up`, `rate(http_requests_total[5m])`, `histogram_quantile(...)` trên dữ liệu vừa scrape gần nhất.
- Agent: vẫn có thể scrape và giữ tạm trong WAL tùy cấu hình/khả năng lưu; nhưng không cho người trực query số liệu đó qua PromQL local.
- Khi WAN hồi phục, remote-write queue có thể bắt kịp trong phạm vi WAL và receiver chấp nhận; ngoài phạm vi đó có nguy cơ data gap.

Nếu doanh nghiệp cần “ngay cả khi central backend sập, on-call phải xem local CPU/latency và gửi alert”, **Server/hybrid** phù hợp hơn Agent đơn độc.

### 5.4. Một biểu thức được đánh giá ở đâu?

Ví dụ:

```promql
100 * sum by (cluster,service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (cluster,service) (
  rate(http_requests_total[5m])
)
```

Nếu chọn Server local, biểu thức này được đánh giá trên **local TSDB samples** ở timestamp tương ứng. Nếu chọn Agent, cùng biểu thức phải chuyển tới **central rule/query engine** đọc dữ liệu receiver sau khi đã remote write, với độ trễ dữ liệu, retention, dedup và tenant rules của backend đó.

Hai nơi có thể trả con số khác nếu:
- Remote data chưa đến.
- Write relabeling bỏ một metric/labelset.
- HA replicas được dedup khác local.
- Backend có ingestion/retention gaps.
- Query time/rate window, labels hoặc lookback khác.

Không coi việc “PromQL text giống hệt” là bằng chứng số liệu luôn tương đương dưới mọi failure mode.

### 5.5. Agent có thể nhận yêu cầu xem status nhưng không thể dùng remote_read như query engine local

`remote_read` là chức năng **đọc về remote series để phục vụ query của Server**, không phải lối vòng để bật PromQL trong Agent. Đừng thêm `remote_read` vào cấu hình Agent rồi kỳ vọng Grafana query trực tiếp ở Agent. Kiểm tra schema/config validation theo phiên bản; nếu cần query remote, hãy dùng datasource của **remote query backend**.

## 6. Recording rules và alerting rules quyết định mạnh nhất tới lựa chọn mode

### 6.1. Recording rule lưu kết quả vào đâu?

Ví dụ một rule Server:

```yaml
groups:
  - name: checkout-rates
    interval: 30s
    rules:
      - record: cluster_service:http_requests:rate5m
        expr: |
          sum by (cluster, service) (
            rate(http_requests_total[5m])
          )
```

Server có rule manager đánh giá định kỳ, ghi series mới vào local TSDB. Nếu Server có remote_write, series ghi bởi recording rules cũng có thể được gửi đi theo pipeline phù hợp, tùy nhãn và policy.

Agent **không** đánh giá `rule_files`. Nếu dashboard trung tâm cần `cluster_service:http_requests:rate5m` sau khi edge đổi thành Agent:
- Hoặc central backend/ruler chạy một rule tương đương trên data đã nhận.
- Hoặc một Server riêng tiếp tục đánh giá rule ở nơi có dữ liệu.
- Hoặc dashboard tính expression raw on demand (đánh đổi query cost).

**Không** chuyển cấu hình Server có `rule_files` sang Agent rồi giả định recorded series vẫn tiếp tục xuất hiện.

### 6.2. Alerting rule cũng cần query engine

Ví dụ rule Server:

```yaml
groups:
  - name: checkout-availability
    interval: 30s
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: 'Checkout target down: {{ $labels.instance }}'
```

Server đánh giá `up==0` theo lịch, duy trì state `for` và gửi alert tới Alertmanager theo cấu hình. Agent **không làm các bước này**. Nếu chuyển sang Agent, phải bảo đảm remote query/ruler thực thi rule và có kênh gửi alert phù hợp.

### 6.3. Alertmanager chỉ phân phối alerts

```text
Server:
  samples → PromQL rule evaluator → alert event → Alertmanager → notification

Agent:
  samples → remote_write → remote query/ruler → alert event → Alertmanager
```

Một Alertmanager đang chạy trong cùng cluster **không tự đánh giá `up==0`** nếu chỉ có Agent thu thập. Ngoài ra, alert rule trung tâm phụ thuộc freshness của remote samples, nên network outage có thể làm “mất tín hiệu” đúng lúc cần cảnh báo nhất.

### 6.4. Rule `for` và thời gian vận chuyển dữ liệu

Giả sử:
- Agent scrape mỗi 15 giây.
- Remote_write và backend index làm data có độ trễ 45 giây.
- Central ruler đánh giá mỗi 30 giây.
- Rule alert có `for: 5m`.

Thời gian alert tới người trực còn phụ thuộc:
1. Khi target chuyển trạng thái và scrape thấy thay đổi.
2. Khi sample đến/query-visible ở trung tâm.
3. Khi ruler có kết quả đúng.
4. Khi state `for` tích lũy theo các lần evaluate.
5. Khi Alertmanager route/notify.

**Không** cộng cứng “45s + 5m” rồi gọi là latency chính xác; evaluation alignment, missing samples/staleness, routing và retries có thể làm khác. Nhưng độ trễ remote write rõ ràng là một **rủi ro** mà local Server rule không chịu theo cùng cách.

### 6.5. Phân biệt rule expression freshness với rule ownership

Trong architecture review, mỗi rule cần ghi:
- **Owner** và mục đích (SLO, cảnh báo hạ tầng, capacity, billing).
- **Data source** / tenant / labels.
- **Evaluation engine**: local Server, central ruler, managed service, hay khác.
- **Interval**, `for`, lookback/rule query offset nếu có.
- **Tác động khi WAN/backend mất**.
- **Output recorded series** nằm ở đâu và ai dùng.
- **Duplicate rule policy** nếu tồn tại cả local và remote.

Khi chuyển mode, một rule chưa có nơi chạy mới là **blocker**, không phải một mục có thể “tự đồng bộ sau”.

### 6.6. Các loại rules ưu tiên giữ cục bộ trong hybrid

Những loại alert có thể hợp lý để giữ trên Server local:
- Prometheus/sender hoặc network path tới remote bị gián đoạn.
- Cơ sở dữ liệu quan trọng tại site và on-call cần phản ứng dù WAN mất.
- Resource exhaustion/availability của hệ điều hành, node, storage quan trọng.
- Các service availability alarms phụ thuộc vào truy cập local duy nhất.

Những rule phù hợp trung tâm hơn:
- Cross-cluster SLA/SLO aggregations.
- Global fleet-wide burn rates.
- Long-term trend, prediction và so sánh nhiều sites.
- Các rule không yêu cầu cảnh báo tồn tại độc lập trong sự cố mất liên vùng.

Đây là thiết kế theo yêu cầu, không phải quy tắc tuyệt đối. Một số tổ chức cần cả **local rule** lẫn **global rule**, với nhãn/Alertmanager dedup rõ để tránh báo trùng.

## 7. Local storage, WAL và retention: khác biệt cốt lõi

### 7.1. Server giữ dữ liệu để **query lịch sử**

Server dùng:
- Head cho samples đang ingest.
- WAL và head chunks để phục hồi dữ liệu chưa đóng block.
- Các block có `chunks/`, `index`, `meta.json`, tombstones khi cần.
- Background compaction để hợp nhất blocks.
- Retention time/size để dọn block cũ.

Dữ liệu trong local TSDB có thể phục vụ PromQL ngay cả khi remote receiver down, miễn server/volume vẫn hoạt động và samples còn trong retention. Local TSDB **không phải HA database** tự replication/backup; phải thiết kế HA/snapshot/restore nếu yêu cầu.

### 7.2. Agent có **WAL chuyên dụng**, không có local query block store

Agent tối ưu đường ghi:
- Scrape và nhận samples.
- Lưu trong Agent WAL + trạng thái series cần cho forwarding.
- WAL watcher/queue managers đọc và gửi qua remote_write.
- WAL entries có thể được dọn khi đã được phục vụ theo cơ chế/retention.

Agent **không** tạo đầy đủ TSDB block/index phục vụ truy vấn lịch sử như Server, nên thường có footprint RAM/CPU/disk thấp hơn khi chỉ cần gửi. Nhưng Agent vẫn có:
- RAM cho series state, relabeling, scrape buffers và remote write queues.
- Disk cho WAL/agent data.
- Network/TLS/CPU compression.
- Nguy cơ high cardinality, churn và receiver overload.

**Không** suy “Agent càng nhiều target càng không cần capacity planning”. Agent bị áp lực bởi series counts và mỗi destination vẫn có queue riêng.

### 7.3. Các cờ theo phiên bản mới

Tài liệu CLI **Prometheus hiện hành** mô tả:

| Cờ | Áp dụng | Default trên trang CLI hiện hành |
| --- | --- | --- |
| `--storage.tsdb.path` | Server only | `data/` |
| `--storage.agent.path` | Agent only | `data-agent/` |
| `--storage.agent.wal-compression` | Agent only | `true` |
| `--storage.agent.retention.min-time` | Agent only | `5m` |
| `--storage.agent.retention.max-time` | Agent only | `4h` |
| `--storage.remote.flush-deadline` | Cả hai theo cờ shared | `1m` |
| `--storage.tsdb.retention.time` | Server only; flag hiện được đánh dấu deprecated | Nếu không cấu hình retention, Server thường mặc định `15d` |
| `--agent` | Bật Agent mode | Mặc định Server |

**Chú ý khác biệt quan trọng giữa các tài liệu:** Trang hướng dẫn Agent lâu đời vẫn nói WAL buffer “khoảng hai giờ”; trong khi CLI reference mới có `retention.max-time=4h` mặc định. Không coi hai câu này là một bảo đảm giống nhau. Khả năng replay thực chịu ảnh hưởng version, WAL checkpoint/truncation schedule, queue/backpressure, disk và cấu hình; 4 giờ là **ngưỡng tối đa theo cấu hình hiện hành**, **không phải SLA cam kết không mất dữ liệu trong 4 giờ outage**. Khi kiến trúc đòi khôi phục outage dài, phải xác minh behavior **trên phiên bản triển khai** với test được phép và có giải pháp replay/backfill ngoài phạm vi WAL nếu cần.

### 7.4. Size và retention của Server không điều khiển Agent WAL

Một Server có thể cấu hình retention trong YAML theo schema mới:

```yaml
storage:
  tsdb:
    retention:
      time: 15d
      size: 50GB
```

Đây là policy lưu **completed blocks** của Server, không phải cách làm Agent giữ lịch sử queryable 15 ngày. Trên Agent, dùng các cờ dành riêng `storage.agent.*` và cơ chế remote backend; không tự sao chép `storage.tsdb.retention.time` vào Agent để kỳ vọng WAL giữ 15 ngày.

### 7.5. Outage receiver dài: Server cũng có rủi ro remote-write backlog

Server có thể giữ raw samples local dài ngày, nhưng **đường remote_write thông thường** vẫn dựa vào WAL/queue với giới hạn replay; receiver down quá lâu có thể gây gap remote dù local data còn nguyên. Khi đó việc **backfill/restore remote data** cần quy trình riêng.

Với Agent, không có kho TSDB queryable dài ngày để hỗ trợ điều tra hoặc backfill dễ dàng. Đây là khác biệt về khả năng phục hồi:
- Server: local data vẫn có thể kiểm tra/query, nhưng không tự re-send mọi sample cũ đã bị WAL truncate.
- Agent: WAL chỉ phục vụ vận chuyển tạm thời, không phải archive; khi hết window có thể thiếu dữ liệu cả ở phía agent lẫn receiver.

### 7.6. Restart, mất volume và ngưỡng dữ liệu

Nếu Agent dùng `emptyDir` trong Kubernetes hoặc filesystem ephemeral:
- Pod replacement có thể xóa toàn bộ Agent WAL.
- Remote backend vẫn giữ những samples đã được accepted.
- Samples chưa remote write thành công có thể mất ngay khi pod bị thay thế.

Nếu Agent dùng PVC:
- Có thể khôi phục WAL backlog qua restart trong phạm vi retention và tính nhất quán.
- Cần kiểm tra access mode/lockfile, disk quota, pod scheduling và RTO.
- PVC **không** biến Agent thành Server queryable TSDB.

Với Server, PVC cũng không tự là HA hoặc offsite backup. Volume, snapshot, replicas/dedup và disaster recovery phải được chọn theo RPO/RTO.

## 8. Remote write là trọng tâm của Agent nhưng không miễn phí

### 8.1. Mỗi destination cần hợp đồng

Một Agent có thể cấu hình nhiều `remote_write` endpoints. Mỗi queue đọc từ WAL, shard/batch và retry theo chính sách. Nên xác nhận:
- Receiver hỗ trợ Remote Write 1.0 hay 2.0 message.
- TLS/auth, tenant headers và quotas.
- Label policy/external labels/replica identifier.
- Data retention, query API và nơi chạy ruler.
- Backpressure/timeout/429/5xx behavior.
- Mức chấp nhận mất dữ liệu và khả năng backfill.

Một receiver chỉ có HTTP ingestion endpoint **chưa đủ** để gọi là “Prometheus platform hoàn chỉnh”.

### 8.2. Write relabeling làm thay đổi kết quả trung tâm

```yaml
remote_write:
  - name: longterm
    url: https://metrics.example.org/api/v1/push
    write_relabel_configs:
      - source_labels: [__name__]
        regex: 'http_.*|up'
        action: keep
```

Chỉ các metrics phù hợp regex được gửi. Agent vẫn scrape những metrics khác nhưng receiver không có chúng. Nếu central rule về CPU dùng `node_cpu_seconds_total`, nó sẽ **không chạy đúng** nếu metric này bị loại ở write relabeling.

**Không** coi metric missing trên receiver chắc chắn là outage receiver; trước tiên xem scrape, metric relabeling, write relabeling, external labels, remote quotas và query tenant.

### 8.3. Queue metrics quan trọng để chọn Agent một cách an toàn

```promql
prometheus_remote_storage_samples_pending

rate(prometheus_remote_storage_samples_total[5m])

rate(prometheus_remote_storage_samples_failed_total[5m])

rate(prometheus_remote_storage_samples_retried_total[5m])

sum by (reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
```

Các metric này được **Agent xuất qua `/metrics`**, nhưng vì Agent không có local PromQL engine, các biểu thức PromQL trên phải được chạy bởi **một Server hoặc backend queryable có dữ liệu self-metrics Agent**.

Nếu Agent chỉ remote write metrics vào **chính backend đang lỗi**, dashboard trung tâm có thể mất khả năng quan sát Agent đúng lúc cần nhất. Phải có external monitoring hoặc Server local/đường giám sát độc lập cho exporter và sender.

### 8.4. Lag khác thời gian một batch request

```promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
  -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
```

Đây là một thước đo tiến độ queue so với gửi thành công (seconds) trong phiên bản có metrics tương ứng. Một thước đo khác:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

là tuổi timestamp mẫu đã gửi, **không hoàn toàn giống lag** nếu scrape ngừng hoặc WAL watcher đang chậm. Các gauges có thể bằng 0 lúc chưa có samples; guard condition và identity theo sender/destination là cần thiết khi alerting.

### 8.5. Permanent failure, retry và drop không đồng nghĩa

- `samples_failed_total`: lỗi non-recoverable theo sender.
- `samples_retried_total`: có lỗi được retry; một sample có thể bị thử nhiều lần.
- `samples_dropped_total{reason="too_old"}`: data bị loại vì age policy hoặc backlog.
- `samples_dropped_total{reason="dropped_series"}`: có thể là write relabeling **đúng chủ đích**.

Chỉ nhìn `samples_pending=0` không chứng minh dữ liệu đã đến đủ: receiver có thể reject ngay hoặc write relabeling bỏ samples. Cần so metric canary tại sender/receiver, với lưu ý Agent không query local raw history như Server.

### 8.6. Agent tiết kiệm local resources nhưng chi phí hệ thống chuyển nơi khác

Khi đổi Server → Agent:
- Giảm công việc local TSDB block/index, PromQL, compaction và rule evaluation.
- Vẫn tốn CPU/RAM scrape/SD/relabel/WAL/remote write.
- Tăng tầm quan trọng của network/receiver/backend query/ruler, có thể tăng chi phí egress và lưu trữ trung tâm.
- Tăng operational dependency trên external query/alert/observability stack.

**Không** công bố “Agent giảm 80% CPU/RAM trong mọi hệ” nếu chưa đo workload thật. Lợi ích tùy số series, churn, số remote destinations, data types, batch size, compression và query load cũ.

## 9. Chi phí và sizing: đừng chọn mode chỉ dựa vào một con số RAM

### 9.1. Các nguồn chi phí theo mode

| Thành phần chi phí | Server | Agent |
| --- | --- | --- |
| Scrape target discovery và HTTP | Có | Có |
| Metric relabeling/cardinality | Có | Có |
| Head/WAL phục vụ ingest | Có | Agent WAL và series state riêng |
| Local TSDB blocks/index/compaction | Có | Không phải full block/index store |
| Query engine và active PromQL | Có | Không chạy local |
| Local recording/alert evaluation | Có nếu cấu hình | Không |
| Remote-write queues/shards | Có nếu cấu hình | Có |
| Remote query/ruler/backend chi phí | Tùy kiến trúc | Gần như bắt buộc nếu cần query/rules |
| Network egress và TLS compression | Có nếu remote_write | Có, thường là luồng chính |
| Offsite backup/data durability | Phải thiết kế riêng | Phải do backend/DR cung cấp |

**Chọn Agent có thể giảm footprint tại edge**, nhưng không tự giảm tổng chi phí của toàn hệ thống: central storage/query/ruler, network egress, telemetry pipelines, HA và vận hành vẫn tốn tài nguyên.

### 9.2. Tính nhanh số samples mỗi giây

Giả sử cluster có **120.000 active float time series** và mọi series được scrape mỗi **15 giây**:

\[
R_\mathrm{ingest} = \frac{120000}{15}
= 8000\ \mathrm{samples/s}
\]

Mỗi ngày:

\[
N_\mathrm{day} = 8000 \times 86400
= 691\,200\,000\ \mathrm{samples/day}
\]

Nếu một số series có scrape gaps/churn hoặc native histograms, số sample thực sẽ khác. Đây là con số cần **đo** bằng scrape/appended counters và labels, không chỉ dựa trên target count.

### 9.3. Dự toán local blocks của Server

Một ước lượng tài liệu Prometheus local storage cho float samples đã nén là khoảng **1–2 bytes/sample** tùy metric. Nếu dùng giả định 1,5 bytes/sample trong 15 ngày:

\[
D_\mathrm{block} = 8000 \times 86400 \times 15 \times 1.5
= 15\,552\,000\,000\ \mathrm{bytes}
\]

Tức khoảng 15,55 GB (thập phân) ≈ 14,48 GiB **chỉ là phần sample block ước lượng**. Chưa bao gồm index overhead/chunks variation, WAL/Head, compaction source+output tạm, filesystem và snapshots. Không cấp PVC đúng 14,48 GiB.

Server với remote_write còn tốn queues/series cache bổ sung; cost có thể đáng kể khi high churn.

### 9.4. Agent WAL sizing khác hoàn toàn

Đừng lấy 1,5 bytes/sample của **Server compacted blocks** để nhân cho `Agent WAL` rồi kết luận volume Agent chỉ cần vài GiB. Agent WAL, checkpoints, metadata, series state và batch/queue behavior có format/overhead riêng; muốn sizing cần:
- Đo data bytes/s ghi vào `storage.agent.path`.
- Đo peak khi receiver 429/5xx và WAL giữ nhiều records.
- Xác định retention min/max, truncation cadence theo version.
- Tính disk headroom, pod restart/eviction, log output, snapshots nếu có.
- Test workload native histogram/exemplars và cardinality churn.

WAL lưu **tạm** không đồng nghĩa disk sẽ không bao giờ đầy. Đồng thời, tăng `--storage.agent.retention.max-time` có thể tăng disk risk mà vẫn không thay data durability/receiver quota.

### 9.5. Remote write network budget

Nếu gửi trung bình 8000 float samples/s, và **giả sử** payload sau nén/tính các nhãn là 15 bytes/sample trên đường truyền (chỉ minh họa):

\[
R_\mathrm{wire}=8000\times15
=120\,000\ \mathrm{bytes/s}
\]

Một ngày:

\[
D_\mathrm{egress}=120\,000\times86400
=10\,368\,000\,000\ \mathrm{bytes/day}
\]

Đây là khoảng 10,37 GB/day **theo giả định** chưa gồm TLS/network overhead, retries, native histograms, metadata, multi-destination replication. Không dùng giá trị 15 bytes/sample như benchmark chuẩn; đo thực bằng `prometheus_remote_storage_bytes_total` (nếu version hỗ trợ) và hóa đơn/bandwidth counters.

### 9.6. Nhãn động làm cả Server và Agent trả giá

Nếu một metric có nhãn `user_id`/`request_id`/raw URL với hàng triệu values:
- Agent vẫn phải quản lý series state và remote-write labels/queues.
- Receiver phải ingest/index/store nhiều series.
- Server local càng tăng áp lực Head/index/compaction/query.
- Chuyển sang Agent **không sửa** cardinality hỏng.

Để giảm cost, xử lý tại nguồn: dùng route templates, labels có cardinality bị chặn, giảm targets/metrics không cần thiết theo policy; phân biệt `metric_relabel_configs` (sau scrape, trước local ingest) và `write_relabel_configs` (lọc trên đường remote write).

### 9.7. Hiệu quả đo bằng workload thực

Thiết lập test có:
- Cùng targets và `scrape_interval`.
- Cùng external labels, remote write destinations và batch/shard policy khi so.
- Cùng khoảng đo và background load.
- Cùng metric types và số active/churn series.
- Đo RSS/CPU, file descriptor, disk write throughput, WAL bytes, egress, sample lost/dropped, receiver query visibility.
- Với Server, đo thêm local query/rule workload; nếu so Server đang chạy 100 queries/s với Agent không query, phải ghi rằng **đã chuyển công việc query đi nơi khác**.

Một benchmark “Agent dùng 20% RAM Server” chỉ có nghĩa trong workload đã mô tả, không chứng minh mọi công ty giảm 80% tài nguyên toàn hệ thống.

## 10. Cấu hình Server minh họa: khi cần local query/rules

### 10.1. `prometheus-server.yml` có scrape, rules và optional remote write

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: prod-a
    prometheus_replica: server-1

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ['127.0.0.1:9090']
  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1.example.internal:8080
          - checkout-2.example.internal:8080

remote_write:
  - name: longterm
    url: https://metrics-receiver.example.org/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
```

Đây là **ví dụ kiến trúc**, không phải file production hoàn chỉnh:
- `static_configs` chưa có TLS/auth của exporters.
- Remote URL và paths phải được thay theo hệ thật; Bearer token file cần được cấp qua secret manager/volume với permission nghiêm ngặt.
- Nếu **không cần long-term backend**, có thể bỏ `remote_write`; Server vẫn scrape/query/rules tại chỗ.
- `rule_files` có ý nghĩa với Server vì rule manager được bật.

### 10.2. Lệnh khởi chạy Server

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus-server.yml \
  --storage.tsdb.path=/var/lib/prometheus/server-tsdb \
  --web.listen-address=127.0.0.1:9090
```

Lệnh minh họa môi trường Linux đơn máy với local-only listener (127.0.0.1). Nếu Grafana/Alertmanager ở host khác, cần ingress/bảo mật phù hợp thay vì giữ bind localhost; không dùng `0.0.0.0` công khai mà thiếu auth/TLS/firewall.

Để test syntax trước startup:

```bash
promtool check config /etc/prometheus/prometheus-server.yml
```

`promtool check config` kiểm tra cấu hình trên hệ có promtool phiên bản tương ứng; nó **không** chứng minh receiver reachable, rule contents đúng nghiệp vụ, hoặc đã có permission đọc secret file trong production runtime.

### 10.3. Query và rule test trong Server mode

Với Server đã chạy và có dữ liệu:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) (up)'

curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=rate(process_cpu_seconds_total[5m])'
```

Có thể kiểm tra `/api/v1/rules`, `/api/v1/alerts` theo quyền truy cập/server version và UI. Nếu `rule_files` không có rule đúng hoặc syntax sai, dù chạy Server, **không tự có alert**; phải deploy/validate rule và Alertmanager route.

### 10.4. Cần nguồn rule file thật, không chỉ một string glob

Nếu `rule_files: [/etc/prometheus/rules/*.yml]` nhưng thư mục không có file, Server không chạy một rule kỳ vọng. Đối với rule bắt buộc:
1. Ghi exact rule file path và owner.
2. Chạy `promtool check rules`, `promtool test rules` khi có test fixtures.
3. Kiểm tra targets/metrics/labels trước khi bật.
4. Xem `/api/v1/rules` sau deploy.
5. Xác nhận Alertmanager nhận và định tuyến đúng.

Không coi `evaluation_interval: 30s` trong YAML là bằng chứng rule `for: 5m` đang thực thi.

## 11. Cấu hình Agent minh họa: chỉ scrape, SD và remote write

### 11.1. `prometheus-agent.yml` tối giản

```yaml
global:
  scrape_interval: 15s
  external_labels:
    cluster: prod-a
    prometheus_replica: agent-1

scrape_configs:
  - job_name: prometheus-agent
    metrics_path: /metrics
    static_configs:
      - targets: ['127.0.0.1:9095']
  - job_name: checkout
    metrics_path: /metrics
    static_configs:
      - targets:
          - checkout-1.example.internal:8080
          - checkout-2.example.internal:8080

remote_write:
  - name: global-metrics
    url: https://metrics-receiver.example.org/api/v1/push
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-write-token
    queue_config:
      capacity: 10000
      min_shards: 1
      max_shards: 30
      max_samples_per_send: 2000
      batch_send_deadline: 5s
```

**Chủ ý không có `rule_files`, `alerting`, `remote_read` hoặc cấu hình retention TSDB Server.** Agent vẫn có `scrape_configs` và `remote_write`; ví dụ self-scrape riêng `job="prometheus-agent"` để gửi sức khỏe Agent về backend. Nhưng nếu receiver down, self-metrics gửi qua đường đó cũng chậm, nên cần đường giám sát độc lập.

Port 9095 trong `targets` tương ứng **lệnh Agent có `--web.listen-address=127.0.0.1:9095` bên dưới**. Trang Agent mode chính thức có ví dụ UI 9095; CLI tham chiếu hiện hành ghi **listen mặc định 9090** cho binary, vì thế không nên giả định bật `--agent` tự đổi tất cả listener sang 9095. Đặt port **rõ ràng** cho từng deployment.

### 11.2. Khởi chạy bằng `--agent` trong Prometheus 3.x

```bash
prometheus \
  --agent \
  --config.file=/etc/prometheus/prometheus-agent.yml \
  --storage.agent.path=/var/lib/prometheus/agent-wal \
  --web.listen-address=127.0.0.1:9095
```

Phân biệt:
- `--agent` **chọn mode lúc process khởi động**.
- `--storage.agent.path` chỉ nơi Agent giữ WAL/state.
- `--storage.tsdb.path` là đường local TSDB **Server mode**, không thay thế Agent path.
- `--web.listen-address` đặt địa chỉ/port cho status/UI/telemetry của Agent; không tạo PromQL query engine.

Mode và storage path thuộc cờ khởi động; **không thể chuyển Server thành Agent chỉ bằng cách reload YAML** và kỳ vọng chuyển đổi TSDB tại chỗ an toàn.

### 11.3. Tài liệu cũ: `--enable-feature=agent`

Bài blog giới thiệu Agent từ Prometheus 2.32 có ví dụ:

```text
--enable-feature=agent
```

Trong **Prometheus 3.0 migration guide**, feature flag `agent` đã được bỏ và thay bằng dedicated `--agent`. Prometheus 3.x có thể cảnh báo khi vẫn dùng flag cũ; không sao chép cấu hình v2 vào v3 mà bỏ qua startup logs. Hãy dùng `prometheus --version` và `prometheus --help` trên binary thực tế để xác định cờ được hỗ trợ.

### 11.4. Kiểm tra config Agent đúng mode

```bash
promtool check config --agent /etc/prometheus/prometheus-agent.yml
```

Theo tài liệu promtool mới, `--agent` là flag của `promtool check config` để validate config theo Agent mode. Nó giúp bắt những cấu hình chỉ dành cho Server, nhưng chưa test:
- Credentials hoặc TLS path của pod runtime.
- DNS/network/receiver reachability.
- Có metrics thật tại targets hay không.
- Receiver có query/rules, retention và tenant đúng yêu cầu hay không.

Nếu bản promtool cũ chưa có `--agent`, kiểm tra version/hướng dẫn tương ứng; không lờ validation failure bằng cách chạy như Server rồi đem YAML lên Agent.

### 11.5. Self-scrape Agent và endpoint kiểm tra

Khi Agent đã hoạt động ở port minh họa:

```bash
curl -s 'http://127.0.0.1:9095/-/ready'
curl -s 'http://127.0.0.1:9095/-/healthy'
curl -s 'http://127.0.0.1:9095/metrics'
curl -s 'http://127.0.0.1:9095/api/v1/targets'
```

Readiness/health/API targets phải được xác minh theo version/endpoint đang thực thi. Tài liệu Agent xác nhận status/targets/SD UI, không có local query. Thử `/api/v1/query` và `/api/v1/query_range` chỉ nên dùng như **negative expectation**, không diễn giải một lỗi query route là Agent hỏng.

**Lưu ý:** `/-/ready` healthy không bảo đảm remote_write receiver đang nhận đủ samples. Cần xem thêm pending, lag, dropped/failed counters và kiểm tra end-to-end ở backend.

### 11.6. Không đưa secret vào Git hoặc URL labels

Ví dụ sử dụng `credentials_file` giúp tách token khỏi YAML, nhưng file đó vẫn phải được quản lý:
- File permission tối thiểu và rotation.
- Cơ chế Kubernetes Secret/Vault/CSI phù hợp.
- TLS/mTLS nếu receiver hỗ trợ và chính sách yêu cầu.
- Egress policy đến đúng endpoint.
- Không đưa query params chứa token vào URL; endpoint URLs có thể xuất hiện trong self-metrics/logs.

**Một Agent không có query engine vẫn có thể là điểm rò rỉ dữ liệu metrics nhạy cảm** nếu write relabeling/tenancy sai. Giới hạn quyền access tới /config/status endpoints và bảo vệ giao thông nội bộ.

## 12. Kubernetes Operator: `Prometheus` so với `PrometheusAgent`

### 12.1. Dùng đúng Custom Resource, đừng cưỡng ép mô hình cũ

Prometheus Operator hiện cung cấp hai CRDs có trách nhiệm khác nhau:
- `kind: Prometheus`: triển khai Server với selectors cho `ServiceMonitor`/`PodMonitor`/`Probe` và `PrometheusRule`, local storage/rules/Alertmanager có thể cấu hình.
- `kind: PrometheusAgent`: triển khai Agent; vẫn lựa chọn targets qua `ServiceMonitor`/`PodMonitor`/`Probe`/`ScrapeConfig` nhưng **không có local rule evaluator hoặc full local TSDB**.

Tài liệu Operator nói Agent CRD là `monitoring.coreos.com/v1alpha1` trong API reference đang xem. Version của Operator/CRD có thể thay đổi; xác minh bằng `kubectl api-resources` và schema installed trên cụm trước deploy.

### 12.2. Ví dụ PrometheusAgent CR minh họa

```yaml
apiVersion: monitoring.coreos.com/v1alpha1
kind: PrometheusAgent
metadata:
  name: edge-collector
  namespace: monitoring
spec:
  replicas: 1
  serviceMonitorSelector:
    matchLabels:
      observability-role: edge
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability-scrape: enabled
  remoteWrite:
    - name: central-metrics
      url: https://metrics-receiver.example.org/api/v1/push
```

**Đây là fragment để minh họa cấu trúc CRD**, không phải manifest production đầy đủ. Sản phẩm thực cần:
- CRD version/field support đúng Operator release.
- RBAC/ServiceAccount cho Kubernetes discovery.
- Secret auth/TLS cho remoteWrite; không để trống trên receiver yêu cầu auth.
- Volume/WAL storage policy và recovery budget.
- NetworkPolicy/egress/DNS.
- Liveness/readiness/rollout và size limits.
- Nhãn `ServiceMonitor`/namespace thực sự khớp selectors.

Không chuyển toàn bộ `PrometheusRule` từ CRD Server sang Agent rồi nghĩ Operator sẽ đưa rules vào Agent; phải deploy một ruler/Server xử lý rules bên cạnh.

### 12.3. ServiceMonitor và PodMonitor vẫn dùng được

Một `ServiceMonitor` không “tự sinh PromQL dashboard”. Nó mô tả cách tìm và scrape một nhóm services. Agent có thể dùng `ServiceMonitor`/`PodMonitor` thông qua Operator vì phần scrape/SD được giữ, nhưng query/rules nằm ở backend khác.

Khi không thấy targets trong Agent:
- Kiểm tra selectors của `PrometheusAgent.spec`.
- Xem namespace labels, `ServiceMonitor`/`PodMonitor` namespace.
- Kiểm tra endpoints/ports, service accounts/RBAC, TLS và scrape auth.
- Dùng targets/SD status UI của Agent để xem dropped/active targets.
- Kiểm tra `sample_limit`/`target_limit` theo config/version nếu có.

### 12.4. DaemonSet vs StatefulSet cần đọc feature gate

Prometheus Operator có Agent deployment modes theo phiên bản. Tài liệu API hiện tại nêu `spec.mode: DaemonSet` là **alpha** và yêu cầu feature gate `PrometheusAgentDaemonSet`, trong khi kiểu StatefulSet có thể là triển khai mặc định.

Không gắn `mode: DaemonSet` vào mọi manifest rồi kỳ vọng Operator cũ chấp nhận. Kiểm tra operator feature gate và chiến lược sharding/discovery:
- DaemonSet phù hợp một số mô hình node-local scraping khi được hỗ trợ.
- StatefulSet có identity/volume lifecycle thích hợp cho WAL persistence và replicas/shards.
- Sharding/replication phải được thiết kế tránh target duplication ngoài ý muốn.

### 12.5. Operator reconcile là nguồn sự thật

Trong mô hình Operator, chỉnh trực tiếp `prometheus.yml` bên trong pod hoặc command-line flags của container thường bị **reconcile ghi đè**. Thay đổi phải đi qua CRDs, Secret/ConfigMaps theo flow GitOps và Operator version.

Khi migration Server → Agent trên Kubernetes, không nên dùng cách “thêm `--agent` vào container args của resource `Prometheus`” để né CRD, vì config do Operator phát sinh có thể còn `rule_files`/`alerting` không hợp lệ ở Agent. Ưu tiên CRD `PrometheusAgent` chuyên biệt và có rollback.

## 13. HA, sharding, external labels và failure domains

### 13.1. Hai replicas Agent có thể scrape trùng dữ liệu

Nếu hai Agent replicas cùng target set, cùng scrape `up{job="checkout",instance="..."}`:
- Chúng có thể gửi **cùng logical metric** nhưng với các timestamps lệch nhau.
- Nếu không có `replica`/`cluster` label riêng, backend có thể nhận duplicate/overlap hoặc hiểu thành một series không mong muốn.
- Nếu có nhãn replica riêng, backend nhận **hai series** và cần dedup HA theo policy khi query/alert.

Ví dụ:

```yaml
global:
  external_labels:
    cluster: prod-a
    prometheus_replica: a
```

Replica còn lại dùng `prometheus_replica: b`. **Không** hardcode cùng giá trị cho cả hai. Cũng cần biết backend có xử lý HA labels/dedup hay không; chỉ thêm label không tự bật dedup.

### 13.2. HA sender không tự tạo HA receiver

Hai Agent cùng gửi tới một receiver có thể bảo vệ một phần sự cố Agent, nhưng receiver vẫn là điểm lỗi chung. Cần có:
- HA ingress/load balancing hoặc nhiều endpoints.
- Data ingestion/replication và object storage durability nếu backend yêu cầu.
- Query frontend/ruler HA phù hợp.
- Alertmanager HA và notification routing độc lập khi cần.

Một URL remote_write trả 2xx không bảo đảm data đã được replicate theo RPO; phải kiểm tra contract receiver.

### 13.3. Sharding khác replication

- **Sharding:** chia targets giữa các Agent/Server collectors để giảm tải per instance, mỗi target **được thu thập bởi một shard** theo chính sách.
- **Replication/HA:** hai collectors cùng scrape một tập targets để chịu lỗi, tăng ingress và cần dedup.

Không gọi tăng `spec.replicas` là “mở rộng ingestion tuyến tính” khi nó làm mỗi replica scrape lại cùng tất cả targets; phải xem Operator sharding và target ownership thực tế.

### 13.4. Phạm vi hỏng khi network partition

| Sự cố | Server local | Agent thuần | Hybrid |
| --- | --- | --- | --- |
| WAN tới central receiver down | Local PromQL/rules có thể tiếp tục | Local scrape/WAL có thể tiếp tục; không query/rule local | Local Server xử lý critical subset |
| Receiver từ chối 429/5xx | Local vẫn query được nhưng remote write backlog | Queue/WAL backlog; central dashboards lag | Alerts local có thể tiếp tục nếu được bố trí |
| Edge collector pod bị xóa | WAL/TSDB cần PVC/HA phục hồi | WAL ephemeral có thể mất backlog | Tùy cấu hình của cả hai |
| Central query frontend down | Local dashboards vẫn có (nếu được bố trí) | Không có query local; global dashboards unavailable | Local dashboards còn cho subset |
| Central ruler/Alertmanager down | Local rule vẫn evaluate; alert route còn phụ thuộc cấu hình | Không có rule local; alert trung tâm bị ảnh hưởng | Có thể có local alert delivery path |
| Cụm edge mất toàn bộ nguồn scrape | Local cũng không nhận data mới | Agent cũng không nhận data mới | Không mode nào tự “sáng tạo” metrics |
| Local disk hỏng | Local history/WAL rủi ro | Agent WAL/backlog rủi ro | Cần backup/HA và durability policy |

### 13.5. Cảnh báo sống còn phải độc lập với failure domain

Nếu toàn bộ metrics sức khỏe Agent chỉ remote write về cùng backend, một sự cố đường gửi có thể làm dashboard trung tâm stale/No data. Thiết kế ít nhất một **lớp ngoài băng**:
- Prometheus Server local/secondary monitor scrape Agent `/metrics`.
- Synthetic probe độc lập đo endpoint/receiver/WAN.
- External log/monitoring service khác failure domain.
- Alert route hoạt động dù backend tập trung đang mất kết nối.

Không coi việc Agent có `/-/ready` là đáp ứng “self-monitoring end-to-end” nếu không có hệ nào đọc signal đó trong outage.

## 14. Giám sát Server và Agent theo đúng năng lực từng mode

### 14.1. Tách ba mức quan sát

Một collector “khỏe” phải được xem ở nhiều tầng:

1. **Process/service:** container sống, `/-/healthy`, `/-/ready`, CPU/RSS, disk usage, restart.
2. **Scrape:** discovery có đúng targets, `up` tại backend query được, duration, missed/failed scrapes, dropped samples do limits.
3. **Delivery hoặc local query/rules:** với Agent xem remote-write queues/lag/failures; với Server xem query/rule health, TSDB/compaction và thêm remote_write nếu có.

Không gắn một badge “Healthy” khi chỉ biết port 9095 mở. Một Agent có thể scrape thành công và health endpoint trả 200 nhưng receiver từ chối mọi batch vì token sai.

### 14.2. Các kiểm tra đọc trực tiếp tại collector

Khi có quyền truy cập Agent local ở port ví dụ 9095:

```bash
curl -sS 'http://127.0.0.1:9095/-/ready'
curl -sS 'http://127.0.0.1:9095/-/healthy'
curl -sS 'http://127.0.0.1:9095/api/v1/targets?state=active'
curl -sS 'http://127.0.0.1:9095/metrics'
```

Trong `/api/v1/targets`, cần xem:
- `health` và `lastError` của từng target.
- `lastScrape`/`lastScrapeDuration`.
- `labels` sau relabeling so với `discoveredLabels` ban đầu.
- Nhãn `job`, `instance`, `cluster` hoặc labels được thiết kế.
- `activeTargets` và `droppedTargets` (có thể bị giới hạn bởi cấu hình).

Những endpoint này để **kiểm tra scrape/status**. Query PromQL về targets như `up==0` cần một **Server hoặc remote query engine** có nhận data, không phải Agent local.

### 14.3. Dashboard trung tâm cho Agent

Trong central PromQL backend, khi Agent đã self-scrape và remote write self-metrics:

```promql
up{job="prometheus-agent"}

rate(prometheus_remote_storage_samples_total[5m])

prometheus_remote_storage_samples_pending

rate(prometheus_remote_storage_samples_failed_total[5m])

rate(prometheus_remote_storage_samples_retried_total[5m])

sum by (instance,remote_name,reason) (
  rate(prometheus_remote_storage_samples_dropped_total[5m])
)
```

Hãy giữ nhãn `cluster`, `instance`, `remote_name`/`url` của từng destination khi vẽ, nếu dữ liệu có các nhãn đó. Một tổng `sum(rate(samples_total[5m]))` trên tất cả Agent có thể đẹp dù một Agent ở khu vực quan trọng đã ngừng gửi.

### 14.4. Queue lag và độ tươi phải đọc cùng nhau

```promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
  -
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
```

Và:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

- Công thức đầu: **lag từ progress enqueue tới send** trong queue của destination.
- Công thức sau: **tuổi timestamp sample đã gửi** so với lúc evaluation.
- Nếu WAL watcher chậm hoặc source không còn tạo data mới, hai số có thể khác rất nhiều.
- Nếu timestamp gauge là 0 khi Agent chưa gửi sample, kết quả rất lớn/không hợp lệ cần rule điều kiện.
- Cả hai chỉ có ý nghĩa khi metric đang được scrape và timestamp/clock của source phù hợp.

Không đưa hai biểu thức vào chung một Stat với nhãn “remote write latency” rồi kết luận khi giá trị khác nhau là lỗi công thức.

### 14.5. Central alerts có thể bị mù khi chính delivery path lỗi

Một central rule:

```promql
increase(prometheus_remote_storage_samples_failed_total[15m]) > 0
```

chỉ đánh giá khi data self-metrics đã tới central backend. Nếu network tới trung tâm bị cắt, Counter không đến, rule có thể trở thành No data/stale thay vì chỉ ra số failure thực tế.

Để phát hiện mất Agent/đứt WAN, cần:
- Central health rule về **missing expected Agent data** có inventory và handling staleness phù hợp.
- Một monitoring path **không dùng chính remote_write destination đang kiểm tra**, chẳng hạn secondary Server/probe/log telemetry.
- On-call runbook có cách query `/metrics` và targets trực tiếp qua network path độc lập khi có.

Một alert `absent(up{job="prometheus-agent"})` có thể báo khi **toàn bộ** Agent metrics không còn, nhưng không bảo đảm phát hiện mất **một replica** trong số nhiều instances. Phải đối chiếu expected inventory.

### 14.6. Server có các signal nội bộ khác

Ngoài scrape và remote_write, Server nên được giám sát thêm:

```promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_samples_appended_total[5m])

prometheus_tsdb_blocks_loaded

increase(prometheus_tsdb_compactions_failed_total[1h])

increase(prometheus_rule_group_iterations_missed_total[1h])

prometheus_engine_queries
```

Những metrics phản ánh Head/cardinality, compaction, query engine, rule scheduling; chúng **không phải bộ metrics dùng để chứng minh Agent hoạt động đủ các chức năng này**. Một Agent không có `prometheus_engine_queries` không phải lỗi scrape.

### 14.7. Mẫu dashboard health đủ tối thiểu

| Panel | Server local | Agent edge |
| --- | --- | --- |
| Process health/restarts | Có | Có |
| Targets/SD scrape status | Có | Có |
| Active series, samples scraped | Có | Có, theo metrics hỗ trợ |
| Query latency/queue | Có | Không có local query engine |
| Rules evaluation/missed iterations | Có | Không |
| TSDB blocks/compaction | Có | Không có full block compaction |
| Agent WAL/queue backpressure | Không áp dụng Agent-only | Có |
| Remote write pending/failures/drops | Khi Server có remote_write | Bắt buộc để bảo đảm delivery |
| Disk usage | Local TSDB + WAL | Agent WAL |
| Remote backend query visibility | Khi xuất remote data | Cần thiết |
| Central alert delivery | Tùy rule ownership | Phải có nơi evaluate rules |
| Independent monitor path | Khuyến nghị | Đặc biệt quan trọng |

## 15. Security, reliability và vận hành ở edge

### 15.1. Ranh giới truy cập và secrets

Agent thường được đặt gần ứng dụng và có quyền:
- Discover services/pods/nodes.
- Kết nối endpoints nội bộ để scrape.
- Đọc credentials/TLS certificates của exporters.
- Gửi metrics qua WAN tới remote receiver.
- Phát metadata như labels `cluster`, `namespace`, `instance`.

Vì vậy, Agent vẫn là một **thành phần nhạy cảm**:
- RBAC chỉ đủ cho namespace/SD cần thiết.
- NetworkPolicy giới hạn egress remote receiver, ingress management.
- TLS/mTLS phù hợp, xác thực token qua secret file/store.
- Chặn leak credentials qua query params, logs hoặc metrics labels.
- Audit thay đổi `write_relabel_configs` và external labels để tránh cross-tenant leakage.
- Không công khai Agent UI hoặc `/metrics` cho Internet nếu chưa có auth/proxy policy.

Không có query engine **không đồng nghĩa không có bề mặt tấn công**.

### 15.2. Reconciliation và rollout trên Kubernetes

Mỗi thay đổi Agent CRD/config có thể gây:
- Config reload hoặc pod restart.
- Reshard remote write queue.
- Tạm tụt lag khi remote reconnect.
- Tăng disk/CPU lúc backlog được gửi bù.
- Thiếu samples nếu pod bị thay trước khi WAL flush trên ephemeral volume.

Dùng GitOps/change management:
1. Xác minh CRD/Operator/Prometheus version.
2. Validate config `promtool check config --agent` trên cấu hình render đúng phiên bản nếu có thể.
3. Canary một Agent/target subset/cluster.
4. Quan sát remote-write queue và remote query visibility.
5. Đánh giá RPO khi restart/eviction.
6. Rollout có pause/rollback, tránh cùng lúc thay mọi edge clusters.

### 15.3. Không dựa vào restart tự động để sửa receiver lỗi

Nếu remote receiver liên tục 401/403:
- Restart Agent thường **không sửa** authorization.
- WAL có thể replay rồi lại bị reject, gây churn và tăng disk pressure.
- Nếu volume ephemeral, mỗi restart còn làm mất buffer chờ.

Xác định nguyên nhân theo HTTP status trước; thay token/permissions bằng quy trình được phê duyệt, test receiver compatibility rồi quan sát backlog.

### 15.4. Độ tin cậy của Alertmanager/ruler ở trung tâm

Nếu Agent phụ thuộc vào central ruler/Alertmanager, SLO alerting cần kiểm tra:
- Central metrics ingestion delay và data freshness.
- Rule evaluation interval, missed iterations, query timeout.
- Rule offset/lookback và staleness behavior khi data đến chậm.
- Alertmanager HA, notification receiver, dedup và escalation.
- Cross-region/tenant outage scenarios.
- Khả năng giám sát chính central system bằng một nguồn độc lập.

Nếu ứng dụng có yêu cầu an toàn rất cao, nên cân nhắc local Server hoặc một alternate signal path, không chỉ lập luận “central backend HA nên remote alerting không bao giờ mất”.

### 15.5. Tên gọi Agent của hệ khác không tương đương

- **Prometheus Agent mode:** cùng binary `prometheus` với `--agent`, không chạy local queries/rules.
- **Prometheus Operator PrometheusAgent:** CRD quản lý Prometheus Agent mode.
- **Grafana Alloy / Grafana Agent legacy:** sản phẩm thu thập khác, có thể hỗ trợ nhiều pipeline protocols, cấu hình/metrics khác; không giả định chạy cùng cờ hay WAL semantics.
- **OpenTelemetry Collector:** pipeline receivers/processors/exporters; có thể scrape Prometheus thông qua receiver phù hợp nhưng không tự biến thành Prometheus Server.

Khi tài liệu nói “Agent supports X”, phải biết **Agent nào** và **phiên bản nào**.

## 16. Chuyển đổi mode mà không làm mất rules hoặc dữ liệu

### 16.1. Migration Server → Agent: điều kiện tiên quyết

**Không đổi mode trên cùng process rồi xem như đã di chuyển TSDB.** Trước khi cutover, lập một bảng inventory:

| Hạng mục | Kiểm kê | Nơi phải chuyển |
| --- | --- | --- |
| `scrape_configs`/file SD/ServiceMonitor | Targets, auth, intervals, relabeling | Agent |
| `remote_write` | Endpoint, tenant, TLS, queues | Agent |
| Local `rule_files` | Recording + alerting rules | Central ruler hoặc Server local khác |
| Grafana local datasource | Dashboards/Explore/annotations | Central query endpoint hoặc Server local |
| Local TSDB retention | Time/size, backup, historical requirements | Central retention; giữ Server đến hết migration nếu cần |
| Alertmanager route | Labels, silences, notification paths | Ruler/Server rule delivery phù hợp |
| External labels | Cluster, replica, tenant, region | Thiết kế mới chống duplicate |
| `remote_read` | Query dependency | Query-capable backend, không ở Agent |
| Self-monitoring | Alerts về remote write và scrape | Đường monitor độc lập |
| WAL/persistence | PVC/ephemeral policy | Agent WAL path và RPO |
| Rollback | Image/version/config/PVC | Bản Server có thể quay lại theo kế hoạch |

**Blocker migration** nếu một rule quan trọng không còn nơi đánh giá, Grafana datasource chưa có nơi query thay thế, hoặc failover WAN làm mất chức năng bắt buộc.

### 16.2. Quy trình 10 bước Server → Agent

1. **Inventory tất cả consumers:** Grafana, rules, federation, API clients, recording outputs, alerts, backfills.
2. **Phê duyệt yêu cầu:** central backend/ruler có retention, tenant, HA và SLIs đáp ứng không?
3. **Bảo toàn local history:** snapshot/backup hoặc duy trì Server theo chính sách; đừng kỳ vọng Agent đọc các block cũ.
4. **Chuẩn bị config Agent:** chỉ scrape/remote_write, external labels, TLS/auth, WAL path, quotas.
5. **Validate:** `promtool check config --agent`, receiver compatibility, Operator CRDs và secrets.
6. **Chạy canary tách biệt:** scope target subset hoặc labels replica khác để không gửi duplicate series ngoài ý muốn.
7. **So samples end-to-end:** metric canary tại Server local và central backend (đúng timestamps/labels/dedup).
8. **Chuyển Grafana/rule ownership:** kiểm tra dashboards, remote ruler và Alertmanager thực sự hoạt động.
9. **Chuyển traffic từ Server sang Agent:** tránh duplicate scrape; giám sát gap/queue/restarts.
10. **Decommission có điều kiện:** chỉ sau observation window, backup/rollback và runbook đã được phê duyệt.

**Điểm dễ sai:** Nếu both Server và Agent chạy song song trên **cùng target** nhưng nhãn `cluster,job,instance` trùng, receiver có thể thấy samples từ hai scrapers. Không đánh giá dual-run “không đổi dữ liệu” khi chưa xử lý replica labeling/dedup.

### 16.3. Dữ liệu lịch sử của Server không tự được chuyển vào Agent

Các thư mục TSDB block có `chunks`/`index`/`meta.json` dùng cho Server. Agent WAL có định dạng/chức năng khác. **Không copy nguyên data directory Server sang `storage.agent.path`** rồi cho rằng Agent sẽ convert thành WAL hoặc gửi hết lịch sử.

Nếu cần chuyển historical data tới central backend:
- Sử dụng snapshot/backup và import/backfill được backend hỗ trợ.
- Kiểm tra retention và out-of-order/duplicate semantics.
- Giữ provenance/tenant/labels rõ ràng.
- Không tạo backfill khối lớn trên production khi chưa đánh giá quota và impact.

### 16.4. Migration Agent → Server: mở lại năng lực local

Nếu yêu cầu mới bắt buộc local queries/alerts:
1. Chuẩn bị `prometheus-server.yml` với `rule_files`, Alertmanager và local storage.
2. Chọn `--storage.tsdb.path`/PVC phù hợp, không tái sử dụng bừa Agent WAL path.
3. Validate rule files và expression semantics.
4. Nếu cần dashboards local, xác nhận TSDB đã có samples đủ cửa sổ `rate[5m]`/`avg_over_time`.
5. Cấu hình optional remote_write để giữ global view.
6. So time series/labels ở central backend để tránh duplication.
7. Test WAN outage: local PromQL/rules/notifications hoạt động thật.
8. Có rollback và ownership của data gaps trước thời điểm chuyển.

**Server mới không tự có local historical blocks** chỉ vì Agent trước đó đã gửi remote data nhiều ngày. Local TSDB bắt đầu tích lũy sau cutover, trừ khi có import/restore được hỗ trợ.

### 16.5. Không chuyển mode chỉ bằng thay port hoặc relabel

- `--web.listen-address` chỉ thay địa chỉ giao diện, không bật query engine.
- `write_relabel_configs` chỉ lọc dữ liệu gửi, không tạo local rules.
- `--storage.agent.retention.max-time` chỉ điều chỉnh WAL lifecycle, không tạo local TSDB blocks.
- Thêm `remote_read` không biến Agent thành Server.
- Đưa `rule_files` vào YAML Agent không phải cách “mở nhẹ recording rules”.

Nếu yêu cầu vượt giới hạn Agent, hãy dùng Server hoặc một thành phần rule/query ngoài Agent đúng kiến trúc.

## 17. Lab thiết kế và kiểm chứng trên staging

### 17.1. Nguyên tắc lab

Lab được thiết kế để **người học tự thực hiện trong staging hoặc môi trường được phép**; nhiệm vụ viết bài này **không** chạy các lệnh trên máy và không cấu hình production. Không cần cố tình làm mất mạng receiver thật để chứng minh Agent không có local queries.

Chuẩn bị:
- Prometheus binary và promtool **cùng phiên bản**.
- Hai bộ cấu hình minh họa ở phần 10 và 11 đã được điều chỉnh đúng filesystem/targets.
- Một receiver test tương thích remote write nếu muốn thực nghiệm delivery.
- Quyền đọc status API, metrics, backend PromQL query API.
- Các target `/metrics` đơn giản, labelsets không chứa secrets.
- Không tái sử dụng một TSDB/WAL data directory cho cả hai modes.

### 17.2. Bước 1 — Kiểm tra mode flags

```bash
prometheus --version
prometheus --help | grep -E -- '--agent|--storage.agent.path|--storage.tsdb.path|--web.listen-address'

promtool --version
```

**Dự kiến ở Prometheus 3.x:** có dedicated `--agent`, `storage.agent.path` cho Agent và `storage.tsdb.path` cho Server. Nếu bản 2.x chỉ hỗ trợ feature flag cũ, dùng tài liệu đúng version, không ép lệnh từ latest.

### 17.3. Bước 2 — Validate cấu hình hai mode

```bash
promtool check config /etc/prometheus/prometheus-server.yml
promtool check config --agent /etc/prometheus/prometheus-agent.yml
```

Đọc log/lỗi từ validator. Mục tiêu là biết **Agent-specific validation** khác Server; không lén bỏ rule/alert config mà không cập nhật danh sách migration.

**Nếu không có file ví dụ thật ở đường dẫn trên, không chạy nguyên lệnh**. Tạo file staging theo quy trình đã được phép, không chỉnh file production.

### 17.4. Bước 3 — Xem trạng thái targets

Sau khi Server/Agent được khởi chạy ở hai ports theo lệnh minh họa:

```bash
curl -sS 'http://127.0.0.1:9090/api/v1/targets?state=active'
curl -sS 'http://127.0.0.1:9095/api/v1/targets?state=active'

curl -sS 'http://127.0.0.1:9090/-/ready'
curl -sS 'http://127.0.0.1:9095/-/ready'
```

**Kỳ vọng:** Cả Server và Agent có thể thấy active/dropped targets với đúng relabeling. Nếu target `checkout` không xuất hiện ở Agent, kiểm tra discovery/RBAC/labels trước khi đổ lỗi remote receiver.

### 17.5. Bước 4 — Kiểm chứng năng lực query

Chỉ gọi query Server:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up'
```

Kỳ vọng có JSON `resultType=vector` sau khi Server scrape ít nhất một sample. Với Agent local, **không yêu cầu output PromQL** và không ghi lỗi HTTP query endpoint như một lỗi Agent.

Trong báo cáo test:
- Server local query: PASS nếu có data.
- Agent local query: NOT_SUPPORTED_BY_DESIGN.
- Agent `/targets`: PASS khi scrape config/targets đúng.

### 17.6. Bước 5 — Kiểm chứng rule ownership

Trong staging Server, xem `/api/v1/rules` và một recording rule `cluster_service:http_requests:rate5m` nếu đã triển khai. Trên Agent, không mong có local rule evaluator.

Nếu central backend có ruler:
1. Deploy một **test rule** trên central rule engine (không chỉ lên Alertmanager).
2. Kiểm tra rule evaluation interval và output series.
3. Kiểm tra nơi gửi alert.
4. Nếu source data đến trễ, đối chiếu query offset/lookback/`for` và data gaps.

Không cần tạo rule nguy hiểm hoặc gửi thông báo thật tới on-call chỉ để làm lab.

### 17.7. Bước 6 — Remote write self-metrics và receiver visibility

Đọc Agent trực tiếp:

```bash
curl -sS 'http://127.0.0.1:9095/metrics'
```

Kiểm tra metric names thực:
- `prometheus_remote_storage_samples_pending`.
- `prometheus_remote_storage_samples_total`.
- `prometheus_remote_storage_samples_failed_total`.
- `prometheus_remote_storage_samples_retried_total`.
- `prometheus_remote_storage_samples_dropped_total`, khi hỗ trợ.
- `prometheus_remote_storage_queue_highest_timestamp_seconds`.
- `prometheus_remote_storage_queue_highest_sent_timestamp_seconds`.

Sau đó query **central backend** ở cùng evaluation timestamp một canary như `up{job="prometheus-agent"}`. Nếu write relabeling/tenant policy không gửi `up`, chọn metric khác phù hợp thay vì gọi không thấy `up` là network failure.

### 17.8. Bước 7 — Kịch bản mất WAN bằng phân tích tình huống

Không bắt buộc tắt mạng thật. Sử dụng bảng giả định:

| Thời điểm | Local scrape | Remote receiver | Server local query/rules | Agent local query/rules |
| --- | --- | --- | --- | --- |
| 10:00 | Healthy | Healthy | Có | Không, theo thiết kế |
| 10:05 | Healthy | 503 | Vẫn có | Không |
| 10:20 | Healthy | 503 | Vẫn có, backlog remote write tăng | Không; Agent WAL/queues tích |
| 10:50 | Healthy | Recovered | Vẫn có | Không; Agent gửi bù nếu WAL còn |
| 14:00 | Healthy | Có data gap có thể | Local history có thể còn | Không, không query/backfill local tự động |

**Câu hỏi:** Nếu WAN down một giờ và local alerting bắt buộc, chọn gì? **Server/hybrid.** Agent-only không đáp ứng; đồng thời ngay cả Server có thể mất remote-write backlog nếu outage quá dài, cần kế hoạch remote backfill.

### 17.9. Bước 8 — Lập quyết định và tiêu chí PASS

Mẫu phiếu:

```text
SCENARIO:
PROMETHEUS_VERSION:
MODE_CHOSEN: Server / Agent / Hybrid
LOCAL_QUERY_REQUIRED: yes/no
LOCAL_RULES_REQUIRED: yes/no
LOCAL_ALERTS_DURING_WAN_OUTAGE: yes/no
LOCAL_RETENTION_REQUIRED: ...
REMOTE_BACKEND_AND_PROMQL_API:
REMOTE_RULER_AND_ALERTMANAGER:
TARGET_DISCOVERY_AND_SCRAPE:
WAL_PATH_AND_PERSISTENCE:
REMOTE_WRITE_RECEIVER_COMPATIBILITY:
REMOTE_WRITE_FAILURE/LAG_METRICS:
BACKUP/DATA_RECOVERY_PLAN:
EXPECTED_LABELS_AND_DEDUP:
RESOURCE_BUDGET_CPU_RAM_DISK_NETWORK:
INDEPENDENT_MONITORING_PATH:
VALIDATION_RESULTS:
VERDICT: PASS / NEEDS_FIX / INSUFFICIENT_DATA
```

Nếu thiếu backend/ruler/WAN outage test hoặc chưa biết retention, ghi **INSUFFICIENT_DATA** thay vì “PASS vì Agent nhẹ”. Nếu một yêu cầu bắt buộc không được đáp ứng, kết luận **NEEDS_FIX**, không áp dụng lựa chọn mode.

## 18. Runbook: chọn sai mode, mất remote backend hoặc mất giám sát tại chỗ

### 18.1. Trường hợp A — Grafana “No data” sau khi chuyển Server sang Agent

**Triệu chứng:** Agent vẫn hiển thị targets và readiness healthy, nhưng Grafana datasource cũ trỏ trực tiếp Agent và các panel `up`, `rate(...)` không chạy.

**Chẩn đoán ưu tiên:** Agent không có local PromQL engine. Đây là đặc tính thiết kế, không phải hỏng TSDB hoặc cú pháp expression.

**Quy trình:**
1. Kiểm tra mode/process flag `--agent`, Prometheus version, Grafana datasource URL.
2. Xác nhận remote backend có **PromQL query API**, không chỉ remote-write ingestion URL.
3. Chuyển Grafana datasource sang central query service hoặc local Server trong hybrid.
4. Test query với cùng timestamps, labels, tenant và units.
5. Kiểm tra write relabeling, queue lag và data visibility nếu backend chưa có metrics.
6. Kiểm kê recording-rule outputs do Server cũ tạo; Agent không tự tạo lại chúng.
7. Chỉ cutover khi dashboards/alerts đạt yêu cầu và có rollback.

**Không** cố bật `/api/v1/query` trên Agent bằng một flag không được hỗ trợ.

### 18.2. Trường hợp B — Alert ngừng firing sau cutover

**Triệu chứng:** Trước đây `CheckoutTargetDown` có alert khi `up==0`, sau cutover Agent vẫn scrape và remote write, Alertmanager không nhận alerts mới.

**Chẩn đoán:** Alertmanager là router; Agent không đánh giá alerting rules. `rule_files` có thể đã bị bỏ khi chuyển mode mà chưa có central ruler/Server thay thế.

**Quy trình:**
1. Tìm rule owner và file/rule expression đã triển khai trước cutover.
2. Xác định **rule evaluator mới** (Server hoặc remote ruler).
3. Kiểm tra expression có đủ nguồn metric/labels/retention.
4. Validate rule syntax và `for`/evaluation interval bằng test/staging.
5. Xác nhận Alertmanager route và data freshness khi remote write có độ trễ.
6. Kiểm tra WAN outage: có alert thiết yếu nào phải chạy local không?
7. Nếu có, dùng Server/hybrid hoặc independent evaluator tại chỗ.

**Không** chỉ cài Alertmanager cạnh Agent rồi nghĩ nó tự tính PromQL.

### 18.3. Trường hợp C — Receiver trả 503/429, Agent WAL tăng

**Triệu chứng:** `samples_pending` tăng; `samples_retried_total`/lag tăng; remote query thiếu dữ liệu mới.

**Runbook:**
1. Xác minh URL/TLS/DNS/proxy/auth và HTTP codes.
2. Phân biệt retry với non-recoverable failure và `dropped_total{reason=...}`.
3. Đọc queue lag **và** `time()-highest_sent_timestamp`, tránh bỏ sót WAL watcher chậm.
4. So `shards`/`shards_desired`/`shards_max`, batch duration, throughput.
5. Kiểm tra receiver quota/backend CPU/RAM/disk, nhất là 429.
6. Giữ disk headroom của `storage.agent.path`; theo dõi thời lượng outage so với khả năng WAL recovery **theo phiên bản**.
7. Nếu có nguy cơ data loss, kích hoạt DR/backfill approval; không xóa WAL.
8. Sau recovery, so receiver query tại timestamps cố định để phát hiện gap, không chỉ chờ pending về 0.

**Không** tăng shards vô hạn khi receiver đã rate-limit; điều đó có thể làm retry storm.

### 18.4. Trường hợp D — WAN outage nhưng cần local metrics và alert

**Triệu chứng:** Central query/ruler không còn truy cập được; Agent tại site scrape targets healthy nhưng không có local query/rules.

**Kết luận:** Nếu yêu cầu đầu vào là local PromQL/alerts trong outage, **Agent-only không đáp ứng được**. Đây là thiếu năng lực kiến trúc, không phải thông số queue có thể chỉnh.

**Hành động:** Bảo vệ Agent WAL và local scrape, theo dõi bằng kênh độc lập, phục hồi WAN/backend; trong postmortem xây dựng Server local/hybrid cho critical subset và alert route cùng failure domain phù hợp. Test cả trường hợp Alertmanager trung tâm mất liên lạc.

### 18.5. Trường hợp E — Pod bị thay làm mất backlog

**Triệu chứng:** Agent đang pending nhưng sau rescheduling trên `emptyDir` pending về 0, remote có data gap.

**Giải thích:** Agent không có local history; WAL trên ephemeral volume có thể bị mất theo vòng đời pod. Pending=0 sau restart không chứng minh mọi sample đã gửi.

**Hành động:** Kiểm tra pod UID/volume/WAL path/eviction/OOM, so receiver data gap, xem logs/counters có sẵn và triển khai persistence/RPO đúng yêu cầu. Nếu cần khôi phục dữ liệu, dùng import/backfill chính thức của backend, không copy raw TSDB files từ Server vào Agent path.

### 18.6. Trường hợp F — Chuyển Agent → Server nhưng lịch sử trống

**Triệu chứng:** Server mới query metrics gần hiện tại được, nhưng query lịch sử trước thời điểm cutover không có trên local TSDB.

**Giải thích:** Server không tự import dữ liệu Agent đã remote write. Nó phải xây lịch sử cục bộ từ samples mới hoặc được restore/import qua cơ chế được hỗ trợ.

**Hành động:** Giữ remote datasource cho lịch sử trước cutover; nếu local history là bắt buộc, lập kế hoạch import/restore/retention và kiểm tra duplicates/labels. Không dùng Agent WAL như một TSDB block archive.

### 18.7. Bảng tra cứu lỗi nhanh

| Dấu hiệu | Khả năng | Kiểm tra đầu tiên |
| --- | --- | --- |
| Agent UI hoạt động nhưng PromQL API lỗi | Không hỗ trợ local query | Mode và datasource |
| Rules không firing | Agent không có evaluator | Central ruler/Server local |
| Server có remote write và query local vẫn chạy | Bình thường | Không cần đổi mode |
| Agent healthy, receiver lag | Remote-write path lỗi | Pending, lag, retry/drop |
| Pending về 0 nhưng receiver gap | Drop, permanent failure, WAL lost | Query theo timestamp cố định |
| Agent RAM tăng mạnh | Cardinality/churn/queue shards | Scrape rates, series, RSS |
| Server disk tăng khi remote write khỏe | Local TSDB/WAL/compaction | TSDB retention/Head metrics |
| Config Agent chứa `rule_files` | Mismatch Server → Agent | `promtool check config --agent` |
| Central dashboard thiếu một metric | Filter/relabel/tenant/receiver | End-to-end samples |
| Một replica chết, aggregate sent rate vẫn tăng | Các replicas khác che lỗi | Per-instance identity |
| Central alert đến trễ | Ingest lag + rule interval | Ruler/query freshness |
| Agent ready nhưng receiver trả 403 | Readiness không kiểm tra delivery | Token/tenant permissions |
| Agent WAL path khác Server TSDB path | Đúng thiết kế | Không dùng chung directory |
| Operator ghi đè sửa trực tiếp | Reconciliation | Sửa CRD/GitOps source |

### 18.8. Mẫu biên bản triage

```text
INCIDENT_ID:
UTC_START:
BUSINESS_IMPACT:
MODE: Server | Agent | Hybrid
PROMETHEUS_AND_OPERATOR_VERSIONS:
DATASOURCE_AND_REMOTE_BACKEND:
LOCAL_QUERY_REQUIRED / AVAILABLE:
LOCAL_RULES_REQUIRED / EVALUATOR_OWNER:
ALERTMANAGER_ROUTE_AND_FAILURE_DOMAIN:
SCRAPE_TARGETS_STATUS:
REMOTE_WRITE_DESTINATIONS:
QUEUE_PENDING_AND_SENT_LAG:
FAILED / RETRIED / DROPPED_COUNTS:
WAL_PATH / PERSISTENCE / FREE_DISK:
RECEIVER_INGEST_AND_QUERY_VISIBILITY:
CENTRAL_RULER_DATA_FRESHNESS:
HA_REPLICA_LABELS / DEDUP:
LAST_CONFIRMED_SAMPLE_TIMESTAMP:
ROOT_CAUSE:
AUTHORIZED_REMEDIATION:
ROLLBACK:
CONFIRMED_DATA_GAP:
OWNER_AND_FOLLOW_UP:
```

Có thể phân loại kết quả là **CONFIGURATION_MISMATCH**, **ARCHITECTURAL_GAP**, **RUNTIME_INCIDENT** hoặc **INSUFFICIENT_DATA**. Phải phân biệt việc Agent cố ý không có query/rules với một Server thực sự gặp lỗi.

## 19. Bài tập tình huống có đáp án

Mọi tình huống và số liệu dưới đây đều **giả định** để học cách chọn mode; không mô tả một hệ thống production đã kiểm thử.

### Bài 1 — Dashboard tại chỗ khi WAN mất

Nhà máy yêu cầu xem CPU/request latency tại chỗ, kể cả khi WAN mất 8 giờ. Đề xuất chạy chỉ Agent để tiết kiệm RAM.

**Đáp án:** Agent-only không đáp ứng local PromQL/history. Chọn Server local hoặc hybrid với Server cho critical targets; lập kế hoạch TSDB retention, disk, Alertmanager và kiểm thử WAN isolation.

### Bài 2 — Server đang remote write vẫn có rules

Prometheus Server đang remote write tới Mimir và chạy `rule_files`. Có bắt buộc chuyển Agent để dùng Mimir không?

**Đáp án:** Không. Server vẫn có local queries/rules và remote write là tính năng tùy chọn. Chuyển Agent chỉ khi chấp nhận chuyển toàn bộ nhu cầu local query/rule sang nơi khác.

### Bài 3 — Agent gửi vào ingestion-only endpoint

Receiver có `/api/v1/write` nhưng không có query API/ruler. Grafana trỏ Agent.

**Đáp án:** Kiến trúc thiếu query engine. Cần PromQL-compatible query service và ruler nếu muốn alerts; Agent không cung cấp local PromQL.

### Bài 4 — Agent cộng Alertmanager

Cài Alertmanager cạnh Agent có tự tạo alert `up==0` không?

**Đáp án:** Không. Alertmanager route alert events, không đánh giá PromQL rules. Phải có Server/remote ruler.

### Bài 5 — Cùng scrape configs, kết quả remote có luôn bằng nhau?

Server và Agent cùng scrape targets và dùng cùng static discovery.

**Đáp án:** Không bảo đảm. External labels, metric/write relabeling, remote queue loss, receiver dedup/tenant, scrape timing và samples types có thể khác; so data end-to-end.

### Bài 6 — Đổi port 9090 sang 9095

Đổi `--web.listen-address` có biến Server thành Agent không?

**Đáp án:** Không. Mode do `--agent`/cờ theo phiên bản quyết định; port chỉ thay listener/status UI.

### Bài 7 — Flag đời cũ

Prometheus 3.x vẫn có trong Helm `--enable-feature=agent` từ 2021.

**Đáp án:** Migration guide 3.0 chuyển sang `--agent`. Kiểm tra binary version và flags thực, chỉnh nguồn cấu hình Operator/Helm và validate trước rollout.

### Bài 8 — Agent có WAL, vậy query local được?

**Đáp án:** Không. WAL dùng cho forwarding/recovery, không phải local TSDB query/index/rules.

### Bài 9 — Agent retention max-time 4h và outage 3h

Có thể cam kết không mất bất kỳ sample nào trong outage ba giờ không?

**Đáp án:** Không. 4h là ngưỡng retention max-time theo CLI hiện hành, không bảo đảm replay; truncation, queue, disk, restart, receiver và version ảnh hưởng. Trang Agent hướng dẫn còn có giải thích bộ đệm 2h lịch sử. Cần test/DR plan.

### Bài 10 — Agent pod mất `emptyDir`

Pod bị replace khi receiver down. Có nguy cơ mất samples chưa gửi không?

**Đáp án:** Có, vì WAL ephemeral có thể mất theo pod. Đánh giá PVC/RPO/termination grace, không xem pending=0 sau restart là thành công.

### Bài 11 — Server local retention dài có bảo đảm remote write gửi bù?

Server giữ blocks 30 ngày, receiver down 10 giờ. Server tự replay toàn bộ qua remote write khi receiver hồi phục?

**Đáp án:** Không bảo đảm. Remote-write WAL/replay window có giới hạn riêng; historical local data có thể còn nhưng backfill cần quy trình chính thức.

### Bài 12 — `rule_files` trong Agent config

Một nhân viên giữ `rule_files` rồi nghĩ Agent sẽ chạy các rules vì file YAML đúng cú pháp.

**Đáp án:** Sai về chức năng. Agent không chạy rule manager; validate `promtool check config --agent` và chuyển rules tới Server/ruler.

### Bài 13 — `up` query ở đâu?

Sau khi đổi mode, curl `/api/v1/query?query=up` tới Agent thất bại.

**Đáp án:** Chạy PromQL tại remote query service có data, hoặc một Server khác. Agent status `/targets`/`/metrics` có ích cho scrape nhưng không thay query engine.

### Bài 14 — Không thấy remote queue metrics

Central query không trả `prometheus_remote_storage_samples_pending`; dashboard fill zero.

**Đáp án:** Không nên fill zero chung. Có thể Agent self-scrape vắng, remote_write chính đang lỗi, backend mất dữ liệu hoặc metrics đổi theo version. Kiểm tra `/metrics` trực tiếp và expected inventory.

### Bài 15 — Recording series biến mất

Một rule trước đây ghi `cluster_service:http_requests:rate5m`. Sau Server→Agent, dashboard query series đó rỗng.

**Đáp án:** Agent không evaluate rule. Chuyển rule tới central ruler hoặc giữ local Server chạy rule; kiểm tra data freshness và output name/labels.

### Bài 16 — Alert disk full vẫn phải sống tại site

WAN thất bại nhưng on-call cần local disk full alert.

**Đáp án:** Server local/hybrid hoặc một independent alert evaluator local, kèm notification path không phụ thuộc WAN đang hỏng.

### Bài 17 — Sizing từ active series

Có 50.000 series scrape mỗi 10s, lý tưởng bao nhiêu samples/s?

**Đáp án:** 50.000 / 10 = **5.000 samples/s**. Capacity Agent WAL/remote egress không dự báo được chỉ bằng bytes/sample của Server compacted blocks.

### Bài 18 — Cardinality tăng sau khi bật Agent

Label `request_id` làm hàng triệu series, Agent RAM và receiver cost tăng. Có sửa bằng chuyển sang Agent không?

**Đáp án:** Không. Giảm cardinality tại instrumentation/relabeling với chính sách đúng, xem queue/series churn và tenant quota.

### Bài 19 — Hai replicas dùng cùng identity

Hai Agents cùng scrape và `prometheus_replica="a"`.

**Đáp án:** Nguy cơ dữ liệu duplicate/overlap hoặc dedup nhầm. Thiết kế identity riêng và backend HA dedup theo chính sách.

### Bài 20 — Sharding khác replication

Hai Agent chia đều targets, mỗi target chỉ được scrape bởi một shard. Có phải HA kép không?

**Đáp án:** Không; đây là sharding để chia tải. HA replication đòi thu thập lặp một cách được thiết kế và receiver dedup.

### Bài 21 — Receiver query được nhưng không có alert

Agent gửi đủ data tới backend query-compatible, nhưng alert `up==0` chưa bao giờ firing.

**Đáp án:** Kiểm tra **ruler/evaluation engine** và Alertmanager route. Có query endpoint không đồng nghĩa đang có rule evaluator.

### Bài 22 — Float metrics khỏe nhưng native histograms lỗi

Sau chuyển Agent, CPU Gauge có data nhưng p95 latency dashboard remote rỗng.

**Đáp án:** Kiểm tra cấu hình send native histograms, RW1/RW2 receiver compatibility, histogram error/drop counters và metric labels; không coi toàn remote-write khỏe chỉ từ float samples.

### Bài 23 — Server-only không remote write

Có thể chạy PromQL/recording/alerting rules ở Server độc lập không?

**Đáp án:** Có, nếu rules và Alertmanager được cấu hình đúng. Remote write không phải điều kiện để Server làm query/rules.

### Bài 24 — Cần local query chỉ cho nhóm metrics quan trọng

Có bắt buộc chạy hai collectors scrape toàn bộ targets?

**Đáp án:** Không. Có thể Server local chỉ giám sát critical subset và Agent cho global fleet, hoặc Server local scrape toàn bộ rồi remote write; cân đối duplicate collection, RPO và cost.

### Bài 25 — Agent → Server rồi cần lịch sử bảy ngày

Server mới không query được tuần trước, backend remote vẫn có.

**Đáp án:** Server không tự có history của Agent. Giữ datasource remote hoặc import/restore đúng cơ chế và kiểm tra retention/duplicates.

### Bài 26 — Agent ready nhưng receiver 403

**Đáp án:** Ready chỉ cho biết lifecycle endpoint healthy, không chứng minh delivery. Kiểm tra token/tenant, failure counters và receiver logs; tăng shards không chữa auth.

### Bài 27 — Chỉ central monitoring, mất WAN

Central dashboard không thấy Agent self-metrics nên không biết Agent có còn scrape.

**Đáp án:** Thiếu independent monitoring path. Bổ sung local Server/probe/secondary telemetry và incident workflow truy cập status Agent khi WAN đứt.

### Bài 28 — Dùng Server path cho Agent

Automation chạy `--agent --storage.tsdb.path=/data` nhưng không có Agent WAL path.

**Đáp án:** Dùng `--storage.agent.path` cho Agent, `--storage.tsdb.path` cho Server. Không trỏ chung live data directory.

### Bài 29 — Copy Server blocks vào Agent path để replay

**Đáp án:** Không hợp lệ. Agent WAL không đồng nghĩa TSDB blocks. Dùng historical import/backfill/snapshot theo backend và quy trình có kiểm soát.

### Bài 30 — Agent-only được chấp nhận khi nào?

Một cluster không cần query/rules tại chỗ, central backend có query/ruler/retention/HA, alerts và outage RPO đã test, Agent có WAL persistence và monitoring độc lập.

**Đáp án:** Agent-only là lựa chọn phù hợp để canary; vẫn phải kiểm tra remote data visibility, scrape parity, queue lag, cost và rollback.

### Bài 31 — Quy định site phải sống trong WAN outage

“Trong 6h mất kết nối ngoài site, on-call phải đọc 15 phút CPU/latency gần nhất và nhận alerts cục bộ.”

**Đáp án:** Agent-only không đạt. Chọn Server/hybrid với local storage, rule evaluator và notification route phù hợp; chứng minh bằng outage drill.

### Bài 32 — Đo hiệu năng toàn hệ thống

Benchmark Agent dùng 50% local RAM Server nhưng remote backend storage/query cost tăng ba lần.

**Đáp án:** Không thể nói Agent giảm 50% **tổng chi phí**. Phải tính local, network egress, central storage/ruler, HA, backup và vận hành theo cùng workload/SLO.

## 20. Checklist nghiệm thu lựa chọn Server, Agent hoặc Hybrid

### 20.1. Yêu cầu nghiệp vụ và kiến trúc

- [ ] Đã ghi rõ **câu hỏi nghiệp vụ**: thu thập, query tại chỗ, rules, alerting, global view hay long-term retention.
- [ ] Đã xác nhận người dùng/ứng dụng có cần gọi **local `/api/v1/query` và `query_range`** hay không.
- [ ] Nếu local query bắt buộc, đã chọn **Server/hybrid**, không Agent-only.
- [ ] Đã kiểm kê local recording rules, alerting rules, evaluation intervals, `for` và dependencies.
- [ ] Nếu local rules bắt buộc, đã giữ Server hoặc một evaluator local thật.
- [ ] Đã phân biệt **rule evaluator** với **Alertmanager router**, không coi hai thành phần là một.
- [ ] Đã xác định nơi chạy central PromQL query service và central ruler.
- [ ] Remote-write receiver có thật sự hỗ trợ query/retention/rules theo kiến trúc yêu cầu; không chỉ có ingestion URL.
- [ ] Đã xác định local retention, history và RPO/RTO theo site/cụm.
- [ ] Đã mô tả hành vi khi WAN đứt 15 phút, vài giờ và dài hơn WAL recovery horizon.
- [ ] Đã kiểm tra critical alerting vẫn hoạt động trong failure domain cần thiết.
- [ ] Nếu cần global query và local alert, hybrid được phân quyền ownership rõ ràng.
- [ ] Không chấm Agent “đạt” chỉ vì dùng ít RAM trong benchmark.
- [ ] Đã so tổng chi phí local + network + central storage/query/ruler/HA, không chỉ local RSS.

### 20.2. Cấu hình và phiên bản

- [ ] Ghi Prometheus version, mode, flags và Operator version nếu có.
- [ ] Trên Prometheus 3.x dùng **`--agent`**, không sao chép `--enable-feature=agent` đời cũ.
- [ ] Dùng **`--storage.agent.path`** cho Agent; **`--storage.tsdb.path`** cho Server.
- [ ] Không tái sử dụng một live data directory cho cả hai modes.
- [ ] Biết `--web.listen-address` quyết định port; không mặc định Agent tự dùng 9095 nếu không khai báo.
- [ ] Agent YAML có scrape/SD và remote_write, không mang local `rule_files`/alerting/remote_read sai chức năng.
- [ ] Đã chạy/định nghĩa quy trình `promtool check config --agent` và test startup trong staging.
- [ ] Server YAML có đúng rule files và Alertmanager settings khi yêu cầu alerts.
- [ ] Đã validate recording/alerting rule syntax và có unit tests khi thay engine.
- [ ] Cấu hình scrape_interval, scrape_timeout, metrics_path, SD/RBAC và relabeling phù hợp.
- [ ] External labels `cluster`, `replica`, `tenant` được thiết kế để tránh duplicate/cross-tenant leakage.
- [ ] Remote_write credentials, TLS, tenant headers và URL được lấy từ secrets, không hardcode tokens.
- [ ] `write_relabel_configs` không loại nhầm metrics cần cho central rules/dashboards.
- [ ] Native histogram/exemplar/metadata compatibility đã được test với receiver.
- [ ] Nếu dùng Operator, triển khai **`kind: PrometheusAgent`** CRD phù hợp version, không sửa file pod sẽ bị reconcile.
- [ ] Biết `PrometheusAgent` CRD hiện là `monitoring.coreos.com/v1alpha1` trong docs tham khảo và kiểm tra schema installed.
- [ ] Không bật Agent DaemonSet `spec.mode` nếu Operator chưa hỗ trợ feature gate tương ứng.
- [ ] ServiceMonitor/PodMonitor/Probe selectors được kiểm tra ở đúng namespace và có RBAC.

### 20.3. Tính tin cậy và bảo toàn dữ liệu

- [ ] Đã hiểu Agent WAL là **buffer gửi lại**, không phải local TSDB queryable/history.
- [ ] Biết Server local TSDB vẫn có WAL, Head, blocks, compaction và retention.
- [ ] Đã phân biệt Server block retention và Agent WAL retention min/max flags.
- [ ] Đã đối chiếu sự khác biệt “~2h trong Agent guide cũ” với “max-time 4h trong CLI hiện hành”; **không hứa 4h data loss free**.
- [ ] Disk headroom đã được tính cho Agent WAL peak và Server TSDB/compaction.
- [ ] Pod persistence policy (PVC hay ephemeral), restart/eviction/termination và RPO được ghi rõ.
- [ ] Một sự cố receiver 429/503 có runbook riêng, không tự tăng shards hay xóa WAL.
- [ ] Có hướng dẫn phân biệt pending, lag, retries, non-recoverable failures và drops.
- [ ] Monitoring sender không chỉ phụ thuộc vào **chính remote receiver đang giám sát**.
- [ ] Có expected inventory/health monitoring để phát hiện mất một Agent replica.
- [ ] Đã kiểm tra HA sharding khác replication; biết backend dedup semantics.
- [ ] Central receiver/query/ruler/Alertmanager có các failure domains và HA theo SLO.
- [ ] Backup/snapshot/long-term retention được đặt ở đúng thành phần, không gán cho Agent WAL.
- [ ] Có giải pháp backfill/restore nếu remote-write replay horizon bị vượt và data còn nguồn hợp lệ.

### 20.4. Migration, Grafana, vận hành

- [ ] Đã kiểm kê Grafana datasource trỏ Server cũ và xây đường chuyển sang backend queryable.
- [ ] Các recording metrics bị mất khi bỏ Server rule manager đã có replacement/ruler ownership.
- [ ] Các local alerts đã được chuyển hoặc giữ đúng nơi cần evaluate.
- [ ] Khi canary chạy Server/Agent song song, có kiểm soát duplicate scrape và external labels.
- [ ] Không copy TSDB blocks sang Agent WAL hoặc Agent WAL sang Server TSDB như một “migration tự động”.
- [ ] Server mới không được giả định có dữ liệu lịch sử Agent đã gửi từ trước.
- [ ] Đã test `/targets`/SD/`/metrics` trên Agent và local query API trên Server/central backend.
- [ ] `/-/ready` được hiểu là process readiness, không tự chứng minh receiver có đủ data.
- [ ] Dashboard central đã quan sát queue pending, lag, sent rate, failed/retried/dropped cùng sender identity.
- [ ] Đã có ít nhất một metric canary để đối chiếu data at sender/receiver theo UTC timestamps.
- [ ] Nếu không truy cập được Agent/receiver staging, ghi **INSUFFICIENT_DATA**, không tự khai PASS.
- [ ] Có owner cho remote_write, WAL data protection, backend/ruler, Alertmanager và incident escalation.
- [ ] Có GitOps/change management, canary, observation window và rollback cho mode migration.
- [ ] Kết luận cuối được ghi **SERVER / AGENT / HYBRID**, kèm lý do, rủi ro chấp nhận và bằng chứng kiểm thử.
- [ ] Đã test ít nhất một tình huống “receiver unavailable” và một tình huống “central query/ruler unavailable” trong môi trường được phép.
- [ ] Không coi hoàn tất viết tài liệu là đã triển khai, chạy lab hoặc QA học thuật.

## 21. Tài liệu tham khảo chính thức

Các tài liệu dưới đây là nguồn để đối chiếu **đúng phiên bản đang vận hành**. Đặc biệt, docs Agent mode có ví dụ buffer/port cũ, trong khi CLI reference hiện hành có các defaults cụ thể khác; khi triển khai thực tế ưu tiên `prometheus --version`, `--help` và tài liệu tương ứng release.

- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): định nghĩa Agent, scrape/SD còn giữ, local query/rules/alerting bị tắt, WAL chuyên dụng, hạn chế và các flag khởi chạy.
- [Prometheus — CLI reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--agent`, `--storage.agent.path`, retention min/max, `--storage.tsdb.path`, `--web.listen-address` và flags Server-only.
- [Prometheus — Migration 3.0](https://prometheus.io/docs/prometheus/latest/migration/): `--enable-feature=agent` chuyển sang dedicated `--agent`; những thay đổi khác về config/behavior giữa 2.x và 3.x.
- [Prometheus — promtool commands](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check config --agent`, config/rules validators và các công cụ thử nghiệm.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, `remote_write`, `write_relabel_configs`, `external_labels`, `rule_files` và các tham số HTTP/TLS/auth.
- [Prometheus — Local storage](https://prometheus.io/docs/prometheus/latest/storage/): Head/WAL/TSDB blocks/compaction, retention, local durability caveats và remote storage integrations.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL watcher, shard queues, buffer/batching, memory/CPU, backlog khi receiver down và risk limits.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range query và targets/discovery APIs; phân biệt query routes của Server với status/targets của Agent.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule evaluation, ghi series và missed iterations khi query chậm.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`/`for`/labels, quan hệ Alertmanager và nơi đánh giá alerts.
- [Prometheus — Unit testing rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): kiểm thử recording/alerting rules sau khi di chuyển evaluator.
- [Prometheus — Metric/label naming](https://prometheus.io/docs/practices/naming/): thiết kế nhãn, cardinality và metric identity.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): CRD `PrometheusAgent`, `PrometheusAgentSpec`, `remoteWrite`, selectors và deployment mode/feature gates.
- [Prometheus Operator — Design](https://prometheus-operator.dev/docs/getting-started/design/): vai trò khác nhau của `Prometheus` và `PrometheusAgent` cùng ServiceMonitor/PodMonitor.
- [Prometheus Operator — Agent guide](https://prometheus-operator.dev/docs/platform/prometheus-agent/): triển khai Agent CRD và quản lý cấu hình bằng Operator.
- [Prometheus Operator — Agent support proposal](https://prometheus-operator.dev/docs/proposals/implemented/prometheus-agent/): bối cảnh thiết kế Operator Agent, WAL-only và khác biệt với Server mode.
- [Prometheus — Agent mode introduction](https://prometheus.io/blog/2021/11/16/agent/): lịch sử Agent từ Prometheus 2.32 và flag experimental đời đầu; **không dùng blog cũ thay CLI hiện hành**.
- [Prometheus — API stability](https://prometheus.io/docs/prometheus/latest/stability/): Agent mode là phần của bề mặt API stable trong Prometheus 3.x, nhưng on-disk formats và self-metric labels có thể thay đổi.
- [Prometheus — Remote Write 1.0](https://prometheus.io/docs/specs/remote_write_spec/): wire protocol cho sender/receiver.
- [Prometheus — Remote Write 2.0](https://prometheus.io/docs/specs/remote_write_spec_2_0/): message/metadata/native histogram và receiver acknowledgement semantics; cần kiểm tra backend support.
