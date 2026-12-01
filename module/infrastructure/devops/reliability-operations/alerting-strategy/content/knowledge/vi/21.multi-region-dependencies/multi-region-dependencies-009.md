# Thiết kế luồng cảnh báo hoạt động khi vùng chính gián đoạn

Khi một vùng triển khai gặp sự cố diện rộng, hệ thống giám sát đặt trong chính vùng đó có thể mất cùng ứng dụng: collector ngừng scrape, Prometheus không còn đánh giá rule, Alertmanager không gửi được thông báo hoặc dịch vụ định tuyến mạng không còn truy cập được. Nếu toàn bộ luồng cảnh báo phụ thuộc vào vùng chính, đội trực có thể không biết vùng đã gián đoạn cho tới khi người dùng báo lỗi.

Bài học này thuộc chương **Nhiều vùng và phụ thuộc** của module `DEVOPS_ALERTING_STRATEGY` — thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Mục tiêu là thiết kế một đường cảnh báo vẫn phát hiện và chuyển thông tin khi vùng chính mất kết nối, đồng thời giữ tín hiệu có nguồn gốc rõ ràng để đội trực phân biệt lỗi dịch vụ, lỗi liên vùng và lỗi của chính hệ thống giám sát.

Sau bài học, bạn có thể:

- Nhận diện các thành phần giám sát và phụ thuộc có thể cùng mất khi vùng chính gián đoạn.
- Tách phát hiện sự cố cục bộ khỏi phát hiện vùng mất khả năng truy cập từ bên ngoài.
- Thiết kế collector, rule evaluator, Alertmanager và kênh thông báo dự phòng theo failure domain.
- Định tuyến, grouping và deduplicate cảnh báo từ nhiều vùng mà không che mất sự cố độc lập.
- Xây runbook chuyển vùng và kiểm thử đường cảnh báo trong tình huống mất vùng, mất mạng và mất telemetry.

## 1. Xác định điều gì phải tiếp tục hoạt động

Trước tiên, hãy vẽ đường đi từ tín hiệu tới người trực và đánh dấu vùng lỗi có thể làm đứt từng đoạn. Một luồng cảnh báo thường có các thành phần:

1. Ứng dụng, gateway, database, queue và dependency phát metric, log hoặc trace.
2. Collector hoặc exporter thu thập tín hiệu tại từng vùng.
3. Hệ thống lưu trữ và rule evaluator tính trạng thái, SLI/SLO và điều kiện alert.
4. Alertmanager gom nhóm, áp dụng inhibition và chọn receiver.
5. Notification relay hoặc integration gửi tới nền tảng incident, email, SMS, voice hoặc kênh trực.
6. Người trực nhận cảnh báo, mở dashboard/runbook và thực hiện hành động.

Nếu tất cả thành phần từ collector tới notification đều nằm trong vùng chính, việc mất vùng có thể làm mất cả bằng chứng lẫn cơ chế báo động. Vì vậy, cần hai khả năng độc lập:

- **Phát hiện tại vùng:** nhận biết lỗi thành phần khi vùng còn hoạt động, kể cả khi đường kết nối tới trung tâm bị đứt.
- **Phát hiện từ bên ngoài vùng:** nhận biết vùng không còn trả lời hoặc không còn gửi heartbeat, kể cả khi toàn bộ monitoring cục bộ đã biến mất.

Không có một metric nội bộ nào đủ để chứng minh toàn bộ vùng còn khỏe. Một endpoint health có thể phản hồi trong khi luồng thanh toán hỏng; một collector có thể còn chạy trong khi gateway không truy cập được. Kết hợp heartbeat, synthetic probe từ nhiều vantage point, trạng thái dependency và tín hiệu người dùng.

## 2. Mô hình luồng cảnh báo nhiều vùng

Một thiết kế thực tế thường đặt bộ thu thập và đánh giá rule cục bộ tại mỗi vùng, đồng thời có một lớp quan sát độc lập ở vùng dự phòng hoặc control plane bên ngoài. Ví dụ:

```mermaid
flowchart TB
  subgraph P["Vùng chính"]
    PS["Dịch vụ và exporter"] --> PC["Collector / Prometheus cục bộ"]
    PC --> PA["Alertmanager HA cục bộ"]
  end
  subgraph S["Vùng dự phòng"]
    SS["Dịch vụ và exporter"] --> SC["Collector / Prometheus cục bộ"]
    SC --> SA["Alertmanager HA cục bộ"]
    SP["Synthetic probe từ bên ngoài"] --> SR["Rule vùng / toàn cục"]
    SR --> SA
  end
  PA --> N["Notification relay đa vùng"]
  SA --> N
  N --> I["Incident platform / kênh trực"]
  P -. "remote write / federation" .-> G["Kho quan sát tập trung"]
  S -. "remote write / federation" .-> G
```

Các nguyên tắc thiết kế:

- Mỗi vùng có thể thu thập và đánh giá các cảnh báo cục bộ quan trọng mà không cần kho metric tập trung.
- Alertmanager cục bộ gửi cảnh báo qua đường egress không phụ thuộc vào dịch vụ ứng dụng của vùng chính.
- Một bộ kiểm tra ở vùng khác hoặc bên ngoài liên tục thăm dò endpoint công khai, API quan trọng và heartbeat của vùng chính.
- Kho quan sát tập trung giúp điều tra và so sánh, nhưng không nằm trên đường bắt buộc để phát hiện hoặc gửi page.
- Notification relay và nền tảng incident có khả năng chịu lỗi vùng hoặc có kênh dự phòng đã được thử nghiệm.

Remote write hoặc federation giúp tập trung dữ liệu, nhưng không nên là điều kiện để rule cục bộ được đánh giá. Khi đường truyền liên vùng bị đứt, vùng vẫn cần phát hiện lỗi tại chỗ; vùng dự phòng vẫn cần phát hiện vùng chính không còn gửi dữ liệu.

## 3. Phân chia trách nhiệm giữa phát hiện cục bộ và phát hiện từ xa

Hai lớp giám sát giải quyết hai kiểu lỗi khác nhau.

| Lớp | Nơi chạy | Tín hiệu chính | Khi nào hữu ích |
|---|---|---|---|
| Cục bộ | Trong từng vùng | Tỷ lệ lỗi, latency, saturation, queue lag, trạng thái dependency, lỗi ứng dụng | Một dịch vụ hoặc dependency hỏng nhưng vùng vẫn truy cập được |
| Từ xa | Vùng khác hoặc nhà cung cấp độc lập | Synthetic probe, heartbeat vùng, DNS/TLS/HTTP, trạng thái API công khai | Vùng chính mất mạng, mất control plane hoặc monitoring nội bộ |
| Toàn cục | Vùng dự phòng hoặc control plane độc lập | Tính sẵn sàng liên vùng, khả năng failover, replication lag, lỗi đồng thời | Cần quyết định chuyển traffic hoặc điều phối sự cố nhiều vùng |

Synthetic probe nên chạy từ nhiều vị trí độc lập. Một probe thất bại có thể do tuyến mạng của chính vantage point; nhiều probe ở các mạng hoặc vùng khác nhau cùng thất bại là bằng chứng mạnh hơn. Đối với API quan trọng, kiểm tra một luồng đại diện có xác thực và đọc/ghi an toàn nếu có thể; chỉ kiểm tra TCP port hoặc `/health` thường chưa phản ánh trải nghiệm người dùng.

Heartbeat vùng nên được phát định kỳ từ một thành phần đại diện và gửi tới hệ thống quan sát ở ngoài vùng. Heartbeat phải có timestamp, tên vùng và trạng thái thành phần tối thiểu. Nếu heartbeat biến mất, cảnh báo có thể do vùng mất kết nối, exporter chết, credential hết hạn hoặc đường truyền telemetry bị lỗi. Vì vậy, kết hợp heartbeat với probe từ bên ngoài và kiểm tra sức khỏe collector để khoanh vùng nguyên nhân.

Không chỉ dùng `up == 0` làm tín hiệu vùng chính gián đoạn. `up` phản ánh scrape target cụ thể; nó không cho biết tất cả dịch vụ trong vùng có thể truy cập được hay không. Ngược lại, `up == 1` chỉ xác nhận scrape thành công, không chứng minh giao dịch của người dùng hoạt động.

## 4. Đặt các thành phần trên failure domain độc lập

Hãy lập bảng phụ thuộc của đường cảnh báo và xác định thành phần nào có thể cùng bị ảnh hưởng:

| Thành phần | Rủi ro khi đặt duy nhất ở vùng chính | Thiết kế dự phòng |
|---|---|---|
| Collector / rule evaluator | Không thu thập hoặc đánh giá được khi vùng mất | Evaluator cục bộ ở mỗi vùng; evaluator từ xa theo dõi heartbeat và probe |
| Alertmanager | Không gửi alert nếu instance hoặc mạng vùng chính mất | Cặp HA trong từng vùng; instance độc lập ở vùng dự phòng cho cảnh báo toàn cục |
| Kho metric | Không xem được lịch sử khi mất vùng | Remote write/federation sang kho ngoài vùng; giữ đường alert cục bộ |
| DNS và service discovery | Không phân giải được endpoint hoặc receiver khi control plane vùng lỗi | DNS độc lập, endpoint dự phòng, cache và kiểm thử phân giải từ từng vùng |
| Secret, certificate và identity | Alertmanager không xác thực được với receiver | Credential dự phòng được quản lý an toàn ngoài vùng; kiểm tra hạn certificate và quyền truy cập |
| Notification provider | Kênh gửi thông báo mất theo vùng | Relay đa vùng hoặc provider có endpoint dự phòng; kênh SMS/voice độc lập |
| Dashboard và runbook | Người trực không mở được tài liệu khi vùng chính mất | Lưu trữ tài liệu ngoài vùng, bản truy cập khẩn cấp và quyền break-glass |

Đường thông báo phải được xem như một dịch vụ production. Nó có dependency riêng: DNS, egress, firewall, proxy, secret, TLS, API rate limit và nhà cung cấp. Đừng để một notification relay chạy trong vùng dự phòng nhưng vẫn phụ thuộc vào private DNS, identity provider hoặc secret manager chỉ tồn tại ở vùng chính.

Credential dự phòng phải được cấp và xoay vòng theo quy trình bảo mật, có quyền tối thiểu và có người sở hữu. Không ghi token, webhook secret hoặc mật khẩu vào YAML alert, annotation, log hay runbook công khai. Kiểm tra certificate trước hạn và bảo đảm người trực có cách truy cập khẩn cấp khi hệ thống identity chính bị ảnh hưởng.

## 5. Thiết kế đường gửi cảnh báo dự phòng

Một mô hình triển khai có thể gồm:

1. Mỗi vùng chạy một cặp Prometheus/collector và Alertmanager HA trong cùng failure domain phù hợp.
2. Prometheus gửi alert tới các Alertmanager peer trong cụm HA của chính vùng đó. Cấu hình peer và cơ chế gossip theo hướng dẫn của phiên bản đang dùng.
3. Một Prometheus hoặc rule evaluator ở vùng dự phòng thu thập synthetic probe và heartbeat từ tất cả vùng, rồi gửi cảnh báo vùng tới Alertmanager cục bộ.
4. Alertmanager của các vùng gửi thông báo tới notification relay hoặc incident platform có khả năng chịu lỗi đa vùng.
5. Kênh page chính có ít nhất một đường dự phòng độc lập, ví dụ SMS/voice hoặc nhà cung cấp khác, với quy trình escalation đã diễn tập.

Không mặc định ghép tất cả Alertmanager ở nhiều vùng thành một cụm gossip xuyên WAN. Độ trễ, partition mạng và bất ổn liên vùng có thể làm trạng thái cluster khó dự đoán. Cặp HA trong từng vùng thường dễ vận hành hơn; cảnh báo toàn cục được đánh giá ở vùng dự phòng. Nếu tổ chức chọn một cụm Alertmanager trải nhiều vùng, cần thiết kế quorum, peer reachability, partition behavior và thử nghiệm failover rõ ràng.

Ví dụ cấu hình Prometheus gửi alert tới hai peer Alertmanager trong một cụm HA cục bộ:

```yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-a.monitoring.svc:9093
            - alertmanager-b.monitoring.svc:9093
```

Đây là cấu hình minh họa cho hai peer cùng cụm. Không đưa hai Alertmanager độc lập ở hai vùng vào danh sách này rồi giả định chúng tự deduplicate; nếu chúng không chia sẻ trạng thái HA, có thể phát thông báo trùng. Với các đường gửi độc lập, hãy dùng fingerprint ổn định và cơ chế dedup ở incident platform hoặc notification relay.

Notification relay nên có hàng đợi bền vững nếu yêu cầu delivery cần chịu được mất kết nối tạm thời. Cần xác định thời gian retry, giới hạn queue, chính sách hết hạn, hành vi khi provider rate limit và cách xử lý thông báo cũ sau khi vùng phục hồi. Nếu không có durable queue, hãy ghi rõ giới hạn mất thông báo khi process hoặc vùng relay dừng.

## 6. Phát hiện vùng chính gián đoạn bằng tín hiệu độc lập

### Heartbeat vùng

Giả sử mỗi vùng gửi metric timestamp `region_heartbeat_timestamp_seconds{region="primary"}` tới Prometheus ở vùng dự phòng. Nếu exporter vẫn được scrape nhưng chỉ giữ lại timestamp heartbeat cũ, hãy kiểm tra tuổi của timestamp:

```promql
time() - max_over_time(
  region_heartbeat_timestamp_seconds{region="primary"}[3m]
) > 180
```

Biểu thức này phát hiện timestamp heartbeat cũ hơn ba phút khi vẫn còn mẫu trong cửa sổ. Nếu series hoàn toàn biến mất, dùng thêm kiểm tra vắng mặt:

```promql
absent_over_time(
  region_heartbeat_timestamp_seconds{region="primary"}[3m]
)
```

Rule minh họa:

```yaml
groups:
  - name: regional-connectivity
    rules:
      - alert: PrimaryRegionHeartbeatMissing
        expr: |
          absent_over_time(
            region_heartbeat_timestamp_seconds{region="primary"}[3m]
          )
        for: 1m
        labels:
          severity: page
          category: regional-outage
          affected_region: primary
          team: platform-oncall
        annotations:
          summary: "Không nhận heartbeat từ vùng primary"
          description: "Heartbeat không xuất hiện trong ít nhất 3 phút. Đối chiếu synthetic probe và đường truyền telemetry trước khi kết luận mất vùng."
          runbook_url: "https://docs.example.com/runbooks/primary-region-outage"
```

`absent_over_time` cho biết series không xuất hiện trong cửa sổ, nhưng không tự phân biệt vùng mất hoàn toàn với đường telemetry bị đứt. Cần một cảnh báo riêng cho collector/exporter và so sánh với probe từ nhiều vantage point. Điều chỉnh cửa sổ theo chu kỳ heartbeat, scrape interval và thời gian gián đoạn có thể chấp nhận.

### Synthetic probe từ vùng khác

Giả sử blackbox exporter ở vùng dự phòng kiểm tra endpoint quan trọng của vùng chính và xuất `probe_success` với nhãn `target` và `probe_location`:

```promql
max_over_time(
  probe_success{
    target="primary-critical-api",
    probe_location="secondary"
  }[2m]
) == 0
```

Rule này phát hiện probe thất bại liên tục trong cửa sổ quan sát của một vị trí. Với hệ thống có nhiều vantage point, hãy đánh giá kết quả từ nhiều mạng độc lập và đặt ngưỡng phù hợp, ví dụ cần ít nhất hai vị trí thất bại trước khi page. Cũng nên có cảnh báo khi probe series biến mất:

```promql
absent_over_time(
  probe_success{target="primary-critical-api"}[3m]
)
```

Nếu chỉ một probe location mất dữ liệu, có thể là lỗi probe hoặc mạng của vị trí đó. Nếu heartbeat vùng chính vẫn tới nhưng tất cả probe từ xa thất bại, có thể endpoint công khai hoặc đường ingress bị lỗi. Nếu heartbeat và mọi probe đều mất, khả năng vùng hoặc kết nối diện rộng cao hơn. Runbook nên hướng người trực so sánh các tổ hợp tín hiệu này.

### Không nhầm mất telemetry với dịch vụ khỏe

Một hệ thống có thể ngừng gửi metric vì collector chết, remote write bị nghẽn, credential hết hạn hoặc firewall chặn. Do đó cần cảnh báo cho:

- Target scrape quan trọng biến mất hoặc `up` bằng 0.
- Remote write queue tăng, retry hoặc gửi mẫu thất bại.
- Heartbeat của collector hoặc evaluator không còn cập nhật.
- Không có alert test canary tới receiver trong thời gian đã cam kết.
- Notification relay không gửi được hoặc provider từ chối thông báo.

Một tín hiệu canary nên đi qua cùng đường rule, Alertmanager, relay và receiver như page alert thật. Nếu canary không tới đích, hệ thống phải phát cảnh báo từ một đường giám sát độc lập khác, nếu không lỗi của notification path cũng có thể âm thầm.

## 7. Grouping, deduplication và inhibition giữa các vùng

Khi một vùng chính mất kết nối, nhiều alert có thể đồng thời firing: API không truy cập được, heartbeat mất, probe thất bại, database replica lag tăng và downstream timeout. Cần gom các triệu chứng có cùng sự cố nhưng giữ được nguồn gốc và phạm vi ảnh hưởng.

Nhãn hữu ích thường gồm:

- `alertname`: loại sự cố.
- `affected_region`: vùng bị ảnh hưởng.
- `alert_origin_region`: vùng hoặc hệ thống phát hiện alert.
- `service` hoặc `dependency`: thành phần liên quan.
- `severity`, `team` và `environment`: mức phản ứng, owner và môi trường.
- `incident_scope`: `regional`, `service` hoặc `global` nếu tổ chức có quy ước rõ.

Không đưa timestamp, request ID, probe run ID hoặc giá trị thay đổi liên tục vào fingerprint. Nếu cùng một sự cố được phát hiện bởi nhiều vùng, các alert có thể dùng cùng khóa incident ổn định như `affected_region`, `service`, `category` và `severity` để hệ thống incident deduplicate. Vẫn giữ `alert_origin_region` trong nội dung để biết ai đã phát hiện và đường nào còn hoạt động.

Ví dụ grouping trong Alertmanager:

```yaml
route:
  receiver: incident-fallback
  group_by: [environment, affected_region, category, severity]
  group_wait: 15s
  group_interval: 2m
  repeat_interval: 30m
  routes:
    - matchers:
        - category="regional-outage"
        - severity="page"
      receiver: regional-incident-bridge
      continue: true
    - matchers:
        - severity="page"
      receiver: primary-oncall
```

Khi dùng `continue: true`, alert có thể tiếp tục khớp route tiếp theo; nếu bỏ đi, route con đầu tiên khớp thường kết thúc quá trình chọn route. Hãy xác nhận hành vi theo cấu hình và phiên bản Alertmanager của tổ chức. Receiver mặc định vẫn cần được cấu hình để không làm rơi alert không khớp route chuyên biệt.

Inhibition có thể giảm cảnh báo phụ khi đã có alert vùng chính gián đoạn:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="PrimaryRegionUnavailable"
      - severity="page"
    target_matchers:
      - category="primary-region-symptom"
      - severity="warning"
    equal: [environment, affected_region]
```

Quy tắc trên chỉ là ví dụ. Hãy gắn `category="primary-region-symptom"` cho đúng các cảnh báo triệu chứng đã được xác nhận là phụ thuộc vào cùng sự cố. Không inhibition các alert độc lập như mất replication quorum, nguy cơ split-brain, lỗi backup hoặc lỗi vùng dự phòng. Chúng có thể cần hành động ngay cả khi vùng chính đã được xác nhận mất.

Grouping gom thông báo; dedup nhận diện cùng một alert hoặc incident qua nhiều nguồn; inhibition ẩn alert đích khi điều kiện nguồn khớp. Ba cơ chế có tác dụng khác nhau và cần được kiểm thử riêng.

## 8. Định tuyến và escalation khi vùng chính không còn truy cập

Page alert vùng chính phải có đường tới đội trực không phụ thuộc vào dịch vụ đang gặp sự cố. Hãy xác định:

1. Đội trực chính và đội dự phòng khi receiver hoặc lịch trực chính không khả dụng.
2. Kênh thông báo thứ hai, chẳng hạn SMS/voice hoặc nhà cung cấp khác.
3. Thời gian xác nhận (acknowledgement) và điều kiện escalation.
4. Người có quyền quyết định chuyển traffic hoặc kích hoạt disaster recovery.
5. Cách liên lạc khi SSO, chat hoặc incident platform chính cũng bị ảnh hưởng.

Không gửi mọi thông báo qua một webhook duy nhất đặt trong vùng chính. Endpoint receiver, DNS, TLS, egress và credential đều phải được thử từ vùng dự phòng. Kênh dự phòng không có ý nghĩa nếu nó dùng chung một dependency có thể bị lỗi cùng vùng.

Thông báo page nên nêu vùng bị ảnh hưởng, thời điểm bắt đầu, tín hiệu độc lập đang thất bại, vùng phát hiện, dịch vụ/luồng người dùng liên quan, trạng thái failover và liên kết runbook. Nêu rõ điều gì đã được xác nhận và điều gì mới là nghi vấn; tránh khẳng định “toàn vùng down” chỉ từ một probe lỗi.

## 9. Runbook xử lý gián đoạn vùng chính

Runbook phải giúp đội trực xác nhận sự cố và bảo vệ dữ liệu trước khi chuyển traffic. Có thể dùng trình tự sau:

1. **Xác nhận tín hiệu độc lập:** kiểm tra heartbeat từ vùng chính, synthetic probe từ ít nhất hai vantage point, DNS/TLS và endpoint nghiệp vụ quan trọng. Xem collector, remote write và notification canary để phân biệt mất vùng với mất telemetry.
2. **Xác định phạm vi:** kiểm tra các service, region, dependency, availability zone và nhóm người dùng bị ảnh hưởng. So sánh lỗi từ phía client với tín hiệu nội bộ.
3. **Đánh giá trạng thái vùng dự phòng:** xác nhận capacity, health, phiên bản, secret, kết nối dependency và khả năng nhận traffic. Không chuyển tải chỉ vì endpoint dự phòng trả HTTP 200.
4. **Kiểm tra dữ liệu:** xác minh replication lag, trạng thái commit, RPO/RTO, tính nhất quán và quyền ghi. Xác định vùng nào đang có quyền ghi để tránh split-brain.
5. **Quyết định failover:** theo chính sách disaster recovery, người có thẩm quyền xác nhận điều kiện chuyển traffic, fencing vùng cũ nếu cần và thực hiện từng bước có kiểm soát. Alert chỉ cung cấp tín hiệu; không tự động promote database hoặc đổi routing nếu chưa có quy trình và guardrail rõ ràng.
6. **Xác minh sau chuyển vùng:** chạy synthetic transaction, kiểm tra tỷ lệ lỗi, latency, queue, replication và dữ liệu mới. Theo dõi cả capacity và saturation khi traffic tăng đột ngột.
7. **Duy trì liên lạc và ghi nhận:** cập nhật incident timeline, phạm vi ảnh hưởng, quyết định, người thực hiện và điều kiện quay lại vùng chính.
8. **Failback có kiểm soát:** chỉ chuyển về khi vùng chính phục hồi ổn định, dữ liệu đã đồng bộ, quyền ghi rõ ràng và kế hoạch chuyển ngược đã được phê duyệt.

Nếu vùng chính mất hoàn toàn, đội trực vẫn cần truy cập dashboard và runbook từ vùng khác. Tài liệu khẩn cấp nên nêu rõ cách truy cập break-glass, nơi xem trạng thái replication, ai có quyền failover và cách xác nhận vùng cũ đã bị fencing.

## 10. Kiểm thử đường cảnh báo khi mất vùng

Không thể kết luận thiết kế dự phòng hoạt động chỉ vì từng Alertmanager báo `UP`. Cần diễn tập toàn bộ failure path trong môi trường được kiểm soát.

| Kịch bản | Kết quả cần xác nhận |
|---|---|
| Mất một collector trong vùng chính | Cảnh báo scrape/collector xuất hiện từ hệ thống còn hoạt động; không kết luận nhầm toàn vùng mất |
| Mất kết nối remote write nhưng ứng dụng còn khỏe | Rule cục bộ vẫn đánh giá; cảnh báo telemetry backlog được gửi qua đường độc lập |
| Mất toàn bộ vùng chính | Evaluator ở vùng dự phòng phát hiện heartbeat/probe mất và gửi page tới đội trực |
| Chỉ một vantage point không truy cập được | Cảnh báo probe location; không tự động kết luận vùng chính gián đoạn |
| Notification relay chính dừng | Relay hoặc provider dự phòng gửi được page; canary xác nhận đường thay thế |
| DNS, TLS hoặc credential của receiver lỗi | Kiểm tra phát hiện được lỗi gửi và có hướng khôi phục/đường dự phòng |
| Mạng liên vùng bị partition | Alert cục bộ vẫn được đánh giá và gửi theo đường còn hoạt động; không phụ thuộc gossip xuyên WAN ngoài thiết kế |
| Nhiều vùng cùng phát hiện một sự cố | Incident được deduplicate/group đúng; vẫn giữ nguồn phát hiện và các lỗi độc lập |
| Vùng dự phòng thiếu capacity hoặc replication lag cao | Runbook ngăn failover mù; cảnh báo nêu rõ điều kiện chưa sẵn sàng |
| Khôi phục và failback | Alert tự đóng theo điều kiện rõ ràng; dữ liệu và quyền ghi được xác minh trước khi quay lại |

Một buổi diễn tập nên ghi lại thời gian từ khi lỗi bắt đầu tới khi probe phát hiện, rule firing, receiver nhận được và người trực acknowledge. So sánh các mốc đó với mục tiêu thời gian phát hiện và phản ứng. Kiểm tra cả trường hợp thông báo đến muộn sau khi mạng phục hồi để tránh tạo một loạt page đã lỗi thời.

Sau mỗi lần thay đổi route, DNS, secret, certificate, Alertmanager, receiver hoặc lịch trực, chạy lại canary end-to-end từ từng vùng. Thử nghiệm mất vùng nên có phạm vi, người điều phối, tiêu chí dừng và phương án khôi phục được phê duyệt.

## 11. Các lỗi thiết kế thường gặp

- **Monitoring nằm cùng vùng với workload:** mất vùng làm mất cả detector và notifier. Đặt một lớp phát hiện từ xa ngoài failure domain.
- **Chỉ tập trung metric về một kho trung tâm:** khi đường liên vùng đứt, alert cục bộ ngừng hoạt động. Đánh giá rule quan trọng ngay tại vùng.
- **Dùng một probe làm bằng chứng duy nhất:** lỗi mạng của probe tạo false positive. Dùng nhiều vantage point và heartbeat độc lập.
- **Coi `up == 1` là vùng khỏe:** scrape thành công không chứng minh luồng nghiệp vụ hoạt động. Bổ sung synthetic transaction và SLI người dùng.
- **Alertmanager dự phòng vẫn phụ thuộc vùng chính:** DNS, secret, identity hoặc webhook không truy cập được. Kiểm kê và thử mọi dependency của đường gửi.
- **Ghép Alertmanager xuyên WAN mà không kiểm thử partition:** trạng thái peer và notification có thể khó dự đoán. Chọn failure domain rõ ràng và thử tình huống mất kết nối.
- **Nhân đôi alert không có dedup:** nhiều vùng gửi page cho cùng incident. Dùng fingerprint ổn định và khóa nhóm phù hợp.
- **Inhibition quá rộng:** ẩn mất lỗi replication hoặc lỗi độc lập ở vùng dự phòng. Chỉ ẩn triệu chứng đã xác nhận cùng nguyên nhân.
- **Tự động failover chỉ từ một alert:** probe false positive có thể gây chuyển vùng hoặc split-brain. Dùng guardrail, fencing và quy trình quyết định rõ ràng.
- **Không thử notification canary:** đường cảnh báo chết âm thầm. Theo dõi canary qua đúng pipeline và có detector độc lập cho canary mất.
- **Không có tài liệu ngoài vùng:** người trực không truy cập được runbook khi cần nhất. Lưu bản tài liệu và quyền truy cập khẩn cấp độc lập.

## 12. Checklist trước khi đưa thiết kế vào vận hành

- [ ] Có sơ đồ đường tín hiệu từ từng vùng tới người trực và đánh dấu failure domain.
- [ ] Mỗi vùng có thể đánh giá các alert cục bộ quan trọng khi mất kho quan sát tập trung.
- [ ] Vùng dự phòng hoặc hệ thống bên ngoài kiểm tra heartbeat và synthetic probe của vùng chính.
- [ ] Probe chạy từ nhiều vantage point; có cảnh báo riêng khi probe hoặc exporter biến mất.
- [ ] Alertmanager HA được triển khai và kiểm thử theo đúng mô hình cluster đã chọn.
- [ ] Notification relay, DNS, egress, secret, TLS và receiver không phụ thuộc duy nhất vào vùng chính.
- [ ] Có kênh page dự phòng và escalation khi incident platform hoặc chat chính không khả dụng.
- [ ] Grouping và dedup giữ nguồn phát hiện; inhibition chỉ ẩn triệu chứng cùng sự cố.
- [ ] Alert nêu rõ affected region, origin region, mức ảnh hưởng, owner và runbook.
- [ ] Dashboard, runbook và break-glass access truy cập được từ vùng khác.
- [ ] Failover có điều kiện kiểm tra capacity, replication, RPO/RTO và fencing.
- [ ] Đã diễn tập mất collector, mất remote write, mất toàn vùng, lỗi notification, partition và failback.
- [ ] Có canary end-to-end và đo thời gian phát hiện, gửi, acknowledge.

Một luồng cảnh báo chịu lỗi vùng phải tiếp tục trả lời được bốn câu hỏi khi vùng chính biến mất: **vùng nào đang mất khả năng phục vụ, tín hiệu độc lập nào xác nhận điều đó, kênh nào còn gửi được thông báo và ai có quyền thực hiện bước khôi phục tiếp theo**. Khi phát hiện cục bộ, phát hiện từ xa và notification path nằm trên các failure domain đã được kiểm thử, sự cố vùng không còn đồng nghĩa với việc hệ thống cảnh báo cũng im lặng.
