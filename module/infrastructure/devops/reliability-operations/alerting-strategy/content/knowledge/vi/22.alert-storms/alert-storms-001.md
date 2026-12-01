# Nhận diện cảnh báo dồn dập và các nguyên nhân thường gặp

Một sự cố lớn có thể tạo ra hàng trăm hoặc hàng nghìn alert trong vài phút. Một node mất kết nối khiến pod không sẵn sàng, request timeout, queue tăng, dependency health check thất bại và SLO burn cùng lúc. Nếu mỗi tín hiệu được gửi thành một page riêng, người trực phải xử lý một dòng thông báo dài trong khi nguyên nhân gốc có thể chỉ là một sự kiện. Tình trạng này được gọi là **alert storm** hay bão cảnh báo.

Trong **DEVOPS_ALERTING_STRATEGY**, nhận diện alert storm là bước đầu để bảo vệ khả năng phản ứng của đội trực. Cần phân biệt số alert instance, số notification, số incident và số nguyên nhân độc lập. Một lượng alert lớn có thể là bản sao, hiệu ứng dây chuyền, rule flapping hoặc lỗi định tuyến. Cách xử lý đúng phụ thuộc hình thái và nguồn phát sinh; tắt toàn bộ cảnh báo có thể che mất tín hiệu quan trọng đang báo tác động tới người dùng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận biết alert storm qua tốc độ tăng alert, số fingerprint, notification và incident.
2. Phân biệt duplicate, fan-out, flapping, cardinality explosion và notification amplification.
3. Xác định nguyên nhân thường gặp từ telemetry, rule, topology, dependency và notification pipeline.
4. Phân tích alert storm theo thời gian, service, cluster, team và alertname.
5. Dùng grouping, deduplication, inhibition và silence có phạm vi để giảm nhiễu.
6. Xử lý storm đang diễn ra mà vẫn giữ các page quan trọng.
7. Thiết kế chỉ số và kịch bản kiểm thử để ngăn storm tái diễn.

## 1. Alert storm là gì?

Alert storm xảy ra khi hệ thống tạo hoặc gửi alert với tốc độ, số lượng hay mức lặp vượt quá khả năng tiếp nhận và xử lý của người trực. Nó thường có một hoặc nhiều đặc điểm:

- Số alert instance firing tăng đột ngột trong một khoảng ngắn.
- Nhiều alert khác nhau cùng xuất hiện sau một sự kiện gốc.
- Một alert lặp lại liên tục do trạng thái firing/resolved dao động.
- Nhiều bản sao của cùng một alert được gửi từ các nguồn giám sát.
- Một thay đổi labels tạo ra nhiều fingerprint cho cùng một triệu chứng.
- Notification được gửi lại hoặc fan-out tới nhiều receiver.
- Người trực nhận nhiều page nhưng không thể xác định tín hiệu nào cần hành động trước.

Alert storm không đơn giản là “có nhiều alert”. Một đợt deploy lớn có thể tạo nhiều alert hợp lệ cho nhiều service độc lập; đó có thể là nhiều sự cố thật chứ không phải một storm duy nhất. Ngược lại, chỉ một alert lặp hàng trăm lần qua nhiều kênh cũng có thể tạo notification storm dù số alert instance rất nhỏ.

Cần quan sát cả ba lớp:

| Lớp | Đang đếm điều gì? | Ví dụ |
|---|---|---|
| **Alert instance** | Một điều kiện alert với một tập labels cụ thể | PodNotReady cho một pod |
| **Notification** | Một lần Alertmanager hoặc integration gửi thông báo | Một notification group được gửi tới chat hoặc pager |
| **Incident / root event** | Sự cố hoặc sự kiện vận hành cần xử lý | Một zone mất kết nối làm nhiều service suy giảm |

Một alert instance có thể xuất hiện trong nhiều lần notification; nhiều alert instance có thể được gom vào một notification; và nhiều alert khác nhau có thể bắt nguồn từ cùng một root event. Không dùng số notification để suy ra trực tiếp số sự cố.

## 2. Những hình thái alert storm thường gặp

### 2.1. Duplicate storm — nhiều bản sao của cùng alert

Hai hoặc nhiều Prometheus replicas có thể đánh giá cùng một rule và gửi alert tới Alertmanager. Nếu labels khác nhau do có prometheus_replica, fingerprint có thể khác nhau và Alertmanager xem chúng là các alert instance riêng.

Dấu hiệu:

- Nhiều alert có cùng alertname, service, environment và giá trị quan sát.
- Khác biệt chủ yếu nằm ở nhãn replica hoặc nhãn của nguồn giám sát.
- Nhiều notification tương tự xuất hiện gần như cùng thời điểm.
- Số nguồn gửi tăng theo số bản sao Prometheus.

Nguyên nhân thường là label normalization chưa đúng hoặc Alertmanager HA không phối hợp trạng thái như dự kiến. Kiểm tra labels sau alert_relabel_configs, cấu hình external labels và cluster membership. Không xóa các nhãn region, cluster hay service nếu chúng phân biệt những phạm vi lỗi độc lập.

### 2.2. Fan-out storm — một sự cố tạo nhiều alert phụ thuộc

Một sự kiện hạ tầng có thể tác động đồng thời tới nhiều lớp. Ví dụ, một availability zone mất kết nối có thể làm node unreachable, pod unavailable, service endpoint giảm, request timeout, queue backlog tăng và SLO burn.

Dấu hiệu:

- Nhiều alertname khác nhau bắt đầu trong cùng một khoảng thời gian.
- Alert có quan hệ topology hoặc dependency.
- Một alert cấp hạ tầng thường xuất hiện trước các alert cấp ứng dụng.
- Các triệu chứng cùng biến mất khi root event được khắc phục.

Nguyên nhân thường là một failure domain, network path, DNS, storage hoặc dependency dùng chung bị lỗi. Cần tìm alert gốc theo timeline và topology; grouping có thể giúp trình bày các alert liên quan cùng nhau, còn inhibition có thể chặn một số cảnh báo phụ đã biết là hệ quả.

### 2.3. Flapping storm — alert liên tục firing và resolved

Flapping xảy ra khi tín hiệu dao động quanh ngưỡng. Ví dụ, CPU luân phiên ở 79% và 81% với threshold 80%; alert firing rồi resolved liên tục.

Dấu hiệu:

- Cùng alertname và labels xuất hiện nhiều lần trong thời gian ngắn.
- Trạng thái firing/resolved thay đổi liên tục.
- Metric nằm sát ngưỡng hoặc bị ảnh hưởng bởi sampling/noise.
- Người trực nhận nhiều notification dù triệu chứng không thay đổi đáng kể.

Nguyên nhân thường là threshold quá sát vùng nhiễu, cửa sổ đánh giá quá ngắn, dữ liệu thưa, metric reset hoặc thời gian for không phù hợp. Cách xử lý gồm hysteresis, cửa sổ đánh giá phù hợp, xác nhận nhiều tín hiệu và thời gian ổn định trước khi resolved.

### 2.4. Cardinality explosion — quá nhiều alert instance do labels

Một rule tổng hợp sai hoặc giữ labels có độ biến thiên cao có thể tạo một alert instance cho từng pod, container, request path, user ID hoặc ephemeral instance.

Dấu hiệu:

- Một alertname có số lượng instance rất lớn.
- Labels như pod, container_id, endpoint hoặc ID động khác nhau giữa các instance.
- Tổng hợp theo service cho thấy một triệu chứng chung, nhưng alert lại bị chia nhỏ theo từng tài nguyên.
- Số fingerprint tăng nhanh hơn số service hoặc workload thực tế.

Nguyên nhân thường là biểu thức PromQL giữ nhiều labels hơn mức hành động cần thiết, hoặc đưa giá trị động vào labels. Hãy aggregate theo chiều mà người trực cần xử lý; giữ labels định danh failure domain khi chúng thực sự cần thiết. Đưa giá trị đo, timestamp và mô tả động vào annotations.

### 2.5. Notification amplification — notification bị khuếch đại

Một alert có thể được gửi tới nhiều receiver, nhiều route hoặc nhiều kênh. Retry do endpoint chậm, continue không chủ đích, cấu hình receiver trùng hoặc repeat interval quá ngắn có thể làm số notification tăng mạnh.

Dấu hiệu:

- Alert instance không tăng nhiều nhưng số notification tăng.
- Cùng nội dung xuất hiện ở nhiều channel hoặc receiver.
- Notification lặp theo chu kỳ dù không có thay đổi trạng thái.
- Delivery failure và retry tăng cùng thời điểm.

Kiểm tra route tree, receiver, continue, grouping, repeat_interval, retry của integration và cơ chế idempotency ở receiver. Phân biệt retry giao nhận với reminder cho alert vẫn firing; chúng cần cách xử lý khác nhau.

### 2.6. No-data / monitoring failure storm

Khi scrape, remote write, rule evaluation hoặc telemetry pipeline bị lỗi, nhiều rule có thể mất dữ liệu hoặc chuyển sang trạng thái không xác định. Nếu mỗi target hoặc service phát một alert no-data riêng, lỗi của chính hệ thống giám sát có thể tạo storm.

Dấu hiệu:

- Nhiều target mất sample cùng thời điểm.
- Metric up giảm trên một cụm hoặc một scrape pool.
- Rule evaluation failures hoặc missed iterations tăng.
- Nhiều alert NoData, TargetDown hoặc tương tự xuất hiện đồng loạt.

Cần phân biệt dịch vụ thực sự ngừng hoạt động với hệ thống giám sát không còn quan sát được dịch vụ. Alert telemetry pipeline hoặc scrape pool có thể là tín hiệu gốc; không diễn giải missing data thành giá trị 0 hoặc kết luận service healthy.

## 3. Nguyên nhân thường gặp theo từng lớp hệ thống

| Lớp | Nguyên nhân | Dấu hiệu cần tìm |
|---|---|---|
| Instrumentation | Metric reset, label churn, scrape interval thay đổi, missing series | Dữ liệu nhảy bất thường hoặc nhiều series mới |
| Alert rule | Threshold quá nhạy, for quá ngắn, biểu thức giữ labels dư, rule copy sai | Một alertname có nhiều instance hoặc flapping |
| Topology | Mất node, zone, network path hoặc control plane | Nhiều alert phụ thuộc cùng failure domain |
| Dependency | Database, cache, DNS, storage hoặc provider dùng chung bị lỗi | Nhiều service suy giảm cùng dependency |
| Prometheus HA | Replica label chưa được loại bỏ, external labels không nhất quán | Alert gần giống nhau nhưng fingerprint khác |
| Alertmanager | Grouping quá chi tiết, route fan-out, cluster peer lỗi | Notification count tăng nhanh hoặc nhiều receiver trùng |
| Integration | Webhook timeout, retry, receiver không idempotent | Delivery failure và notification lặp |
| Release/configuration | Deploy rule, đổi threshold, đổi label schema hoặc route | Storm bắt đầu sát thời điểm thay đổi |
| Monitoring pipeline | Scrape outage, remote write lag, rule evaluation lỗi | Nhiều alert telemetry/no-data cùng lúc |

Một storm có thể do nhiều nguyên nhân kết hợp. Ví dụ, một zone mất kết nối là root event; rule per-pod tạo hàng trăm alert instance; route gửi mỗi instance tới cả chat và pager; webhook timeout làm retry. Chỉ sửa grouping sẽ giảm số notification nhưng không xử lý được lỗi topology hoặc cardinality ban đầu.

## 4. Nhận diện storm bằng dữ liệu, không chỉ bằng cảm giác

Nên theo dõi ít nhất bốn loại số liệu:

1. **Current firing instances:** hiện có bao nhiêu alert instance đang firing.
2. **New alert rate:** số alert instance mới xuất hiện trong một cửa sổ.
3. **Notification rate:** số notification gửi ra theo receiver/integration.
4. **Distinct fingerprint / alertname count:** số danh tính alert khác nhau và mức phân tán theo service.

Có thể dùng metric ALERTS của Prometheus để đếm alert instance đang firing:

~~~promql
count by (cluster, service, alertname) (
  ALERTS{alertstate="firing"}
)
~~~

Để xem tổng số alert instance đang firing theo cluster:

~~~promql
count by (cluster) (
  ALERTS{alertstate="firing"}
)
~~~

Nếu Alertmanager version đang triển khai xuất metric alertmanager_notifications_total, có thể theo dõi tốc độ notification theo receiver và integration:

~~~promql
sum by (receiver, integration) (
  rate(alertmanager_notifications_total[5m])
)
~~~

Metric và labels cụ thể có thể thay đổi theo phiên bản hoặc integration. Hãy kiểm tra endpoint metrics của Alertmanager đang chạy trước khi đưa query vào dashboard. Nếu cần đo số alert mới hoặc fingerprint mới, có thể instrument ở pipeline nhận alert bằng counter có labels giới hạn như cluster, service và alertname; không dùng fingerprint làm label Prometheus vì sẽ tạo cardinality cao.

Một dashboard storm nên đặt các đường biểu diễn cạnh nhau:

- Firing alert instances.
- New alert events per minute.
- Notifications per receiver/integration.
- Delivery failures/retries.
- Số service và alertname bị ảnh hưởng.
- Rule evaluation failures và scrape health.
- SLO impact hoặc số hành trình người dùng đang suy giảm.

Số liệu giúp phân biệt trường hợp “nhiều alert nhưng ít notification”, “ít alert nhưng notification bị lặp”, và “nhiều alert độc lập do nhiều service thực sự bị ảnh hưởng”.

## 5. Dùng timeline để tìm root event

Hãy sắp xếp các sự kiện theo timestamp:

- Thay đổi deploy/configuration gần nhất.
- Alert đầu tiên firing.
- Thời điểm node/zone/dependency đổi trạng thái.
- Thời điểm latency, error ratio hoặc queue age bắt đầu xấu đi.
- Thời điểm các alert phụ xuất hiện.
- Thời điểm notification rate tăng.
- Thời điểm receiver bắt đầu lỗi hoặc retry.

Alert xuất hiện đầu tiên chưa chắc là nguyên nhân gốc. Scrape interval, rule evaluation interval và độ trễ notification có thể làm thứ tự quan sát khác với thứ tự thực tế. Hãy đối chiếu logs, traces, topology events và change history.

Ví dụ:

| Thời điểm | Sự kiện | Diễn giải |
|---|---|---|
| 02:14 | Network path tới zone-a mất kết nối | Ứng viên root event |
| 02:15 | NodeNotReady và EndpointUnavailable firing | Hệ quả ở hạ tầng |
| 02:16 | API timeout và queue age tăng | Hệ quả ở service/dependency |
| 02:17 | SLO fast-burn firing | Tín hiệu tác động người dùng |
| 02:18 | Notification rate tăng mạnh | Alert fan-out tới nhiều receiver |

Trong ví dụ này, NetworkPathUnavailable hoặc sự kiện zone loss có thể là tín hiệu gốc; các alert khác mô tả tác động ở những lớp khác nhau. Không nên xóa toàn bộ alert phụ: SLO fast-burn vẫn quan trọng để xác nhận tác động người dùng và ưu tiên xử lý.

## 6. Cây quyết định phân loại nhanh

Khi số alert tăng bất thường, có thể dùng trình tự sau:

~~~mermaid
flowchart TD
    A[Alert hoặc notification tăng đột biến] --> B{Notification tăng nhưng firing instances ổn định?}
    B -- Có --> C[Kiểm tra retry, receiver, route fan-out và repeat interval]
    B -- Không --> D{Nhiều alert có cùng labels gần giống nhau?}
    D -- Có --> E[Kiểm tra HA replica labels và deduplication]
    D -- Không --> F{Nhiều alertname xuất hiện cùng lúc?}
    F -- Có --> G[Kiểm tra topology, dependency và root event]
    F -- Không --> H{Cùng alertname liên tục firing/resolved?}
    H -- Có --> I[Kiểm tra threshold, for, window và metric noise]
    H -- Không --> J{Một alertname có quá nhiều label combinations?}
    J -- Có --> K[Kiểm tra PromQL aggregation và label cardinality]
    J -- Không --> L[Điều tra rule, telemetry và thay đổi gần nhất]
~~~

Đây là cây phân loại ban đầu, không phải quy trình chứng minh nguyên nhân. Một storm có thể đồng thời có fan-out và notification amplification. Sau bước phân loại, vẫn cần xác minh bằng bằng chứng và timeline.

## 7. Xử lý alert storm đang diễn ra

Ưu tiên đầu tiên là bảo vệ khả năng nhận diện sự cố nghiêm trọng và giảm tải cho người trực.

1. **Xác nhận phạm vi:** xác định cluster, service, region, alertname và receiver bị ảnh hưởng.
2. **Tìm root event:** đối chiếu timeline với topology, deploy, dependency và telemetry pipeline.
3. **Bảo vệ tín hiệu critical:** giữ page SLO/user-impact và alert gốc cần hành động; xác nhận ai đang incident command.
4. **Phân loại storm:** duplicate, fan-out, flapping, cardinality, notification amplification hay no-data.
5. **Giảm nhiễu có phạm vi:** dùng grouping/inhibition hoặc silence ngắn cho alert phụ đã xác định; ghi owner và thời hạn.
6. **Kiểm tra kết quả:** theo dõi notification rate, firing instances, delivery failures và SLI sau mỗi thay đổi.
7. **Khôi phục cấu hình:** gỡ silence/mute tạm khi điều kiện kết thúc; kiểm tra các route và alert đã trở lại.
8. **Ghi nhận nguyên nhân:** tạo follow-up sửa rule, label, topology, integration hoặc monitoring pipeline.

Không tắt toàn bộ Alertmanager, không silence cả severity page và không xóa hàng loạt alert chỉ để làm dashboard yên. Nếu phải mute một nhóm, hãy chọn matcher hẹp theo service/cluster/alertname, đặt expiry rõ ràng và bảo đảm có một tín hiệu gốc thay thế.

## 8. Grouping để gom các alert liên quan

Grouping gom nhiều alert instance vào một notification group theo các labels đã chọn. Ví dụ:

~~~yaml
route:
  receiver: central-oncall
  group_by: ["cluster", "service"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Với group_by như trên, các alert cùng cluster và service có thể được gửi chung một notification. Người trực vẫn cần thấy từng alert trong payload để không bỏ sót khác biệt về triệu chứng.

Các tham số:

- **group_by:** xác định những labels tạo ranh giới notification group.
- **group_wait:** thời gian chờ trước notification đầu tiên để có thể gom thêm alert.
- **group_interval:** khoảng chờ trước khi gửi cập nhật cho group đã tồn tại.
- **repeat_interval:** khoảng thời gian trước khi nhắc lại một group vẫn firing.

Không có một cấu hình group_by phù hợp cho mọi đội. Group theo cluster và service có thể phù hợp khi một đội xử lý cả service; nếu mỗi region có owner hoặc hành động độc lập, cần giữ region. Nếu group quá rộng, payload có thể chứa nhiều sự cố không liên quan; nếu quá chi tiết, storm vẫn tạo nhiều notification.

Grouping không biến các alert khác fingerprint thành một alert instance. Nó chỉ gom cách trình bày notification.

## 9. Inhibition để chặn cảnh báo phụ thuộc

Inhibition chặn notification của một alert đích khi alert nguồn thỏa matcher và các labels trong equal khớp nhau. Ví dụ, khi cluster thực sự unavailable, một số cảnh báo node/pod warning có thể chỉ là hệ quả đã biết:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="ClusterUnavailable"
      - severity="page"
    target_matchers:
      - alertname=~"NodeNotReady|PodUnavailable"
      - severity="warning"
    equal:
      - cluster
~~~

Rule trên chỉ minh họa một quan hệ đã biết: ClusterUnavailable ở cùng cluster có thể inhibit một số alert warning của node/pod. Cần xác minh matcher phù hợp với alertname và label thực tế. Không inhibit alert SLO/user-impact nếu chúng vẫn cung cấp thông tin độc lập về tác động.

Một inhibition rule tốt phải trả lời:

- Alert nguồn nào chứng minh root condition?
- Alert đích nào là triệu chứng phụ thuộc và có thể gây nhiễu?
- Labels nào phải bằng nhau để giới hạn phạm vi?
- Alert đích có chứa thông tin hành động độc lập không?
- Khi alert nguồn resolved, alert đích có được phép thông báo lại nếu vẫn firing không?

Inhibition không xóa alert và không ngăn alert được đánh giá. Nó điều khiển notification. Nếu source alert sai hoặc quá rộng, inhibition có thể che nhiều tín hiệu cần thiết.

## 10. Silence chỉ dùng tạm thời và có phạm vi

Silence phù hợp khi có bảo trì đã biết, test có kiểm soát hoặc một nhóm alert phụ đang được điều tra và cần giảm nhiễu trong thời gian ngắn. Một silence cần có:

- Matcher cụ thể cho cluster, service, alertname hoặc labels liên quan.
- Người tạo và owner chịu trách nhiệm.
- Lý do rõ ràng.
- Thời điểm hết hạn.
- Tín hiệu thay thế để theo dõi tác động quan trọng.
- Kế hoạch gỡ silence và xác minh alert sau đó.

Ví dụ, trong bảo trì node pool pool-a, có thể silence một alert cụ thể cho pool đó trong maintenance window đã phê duyệt. Không silence toàn bộ cảnh báo của cluster nếu SLO hoặc security/critical path vẫn cần được giám sát.

Silence không sửa nguyên nhân storm. Nếu cùng alert tiếp tục gây nhiễu sau khi silence hết hạn, cần sửa rule, label hoặc topology.

## 11. Các nguyên nhân ở Prometheus và alert rules

Một số lỗi rule thường gây storm:

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Threshold quá sát vùng nhiễu | Alert flapping | Chọn ngưỡng theo baseline/SLO, thêm hysteresis |
| for quá ngắn | Spike ngắn tạo page | Dùng thời gian xác nhận theo tốc độ tác động |
| Giữ pod/instance khi alert cấp service | Một sự cố tạo nhiều alert instance | Aggregate PromQL theo service/region cần hành động |
| Label động hoặc ID duy nhất | Fingerprint churn và cardinality tăng | Giữ labels ổn định; đưa dữ liệu động vào annotations |
| Dùng absent() hoặc no-data quá rộng | Một nguồn telemetry lỗi tạo alert cho nhiều đối tượng | Chia theo scrape pool/service và có alert pipeline cấp cao |
| Rule copy sai label | Routing phân tán hoặc gửi sai owner | Validate labels và rule unit test |
| Rule evaluation quá tải | Missed iterations và alert trễ | Giảm query cost, điều chỉnh interval và capacity Prometheus |

Ví dụ, nếu mục tiêu là cảnh báo error ratio toàn service, hãy aggregate theo các chiều cần định tuyến:

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{outcome="error"}[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total[5m])
)
~~~

Nếu giữ pod, một service có 100 pod có thể tạo 100 alert instance cho cùng một vấn đề cấp service. Nếu cần phát hiện pod cụ thể, hãy có một rule riêng với severity và hành động tương ứng.

## 12. Các nguyên nhân ở Alertmanager và notification pipeline

Kiểm tra những điểm sau:

- group_by quá chi tiết, bao gồm nhãn replica hoặc nhãn ephemeral.
- group_wait quá ngắn khiến các alert gần nhau được gửi thành nhiều notification.
- repeat_interval quá ngắn so với thời gian xử lý.
- Route con có continue không chủ đích khiến một alert đi nhiều receiver mà không có yêu cầu fan-out rõ ràng.
- Nhiều receiver tích hợp cùng một channel.
- Alertmanager nodes không ở cùng cluster hoặc gossip/network bị lỗi.
- Webhook timeout khiến notification retry; receiver không xử lý idempotent.
- Receiver tạo ticket mới cho mỗi lần nhận lại cùng payload.
- Alert resolved/firing mapping bị sai ở integration.

Không tăng repeat_interval để che lỗi giao nhận hoặc không ack. Nếu người trực chưa nhận page, tăng khoảng nhắc có thể làm chậm phản ứng. Hãy sửa nguyên nhân retry/duplicate và giữ escalation policy ở nền tảng on-call.

## 13. Dùng chỉ số để xác định lớp bị khuếch đại

Một cách phân tích nhanh là so sánh các tỷ lệ:

| Quan sát | Khả năng cao | Hướng điều tra |
|---|---|---|
| Firing instances tăng, notifications tăng tương ứng | Alert rule hoặc root event fan-out | Kiểm tra alertname, labels, topology và dependency |
| Firing instances ổn định, notifications tăng | Repeat/retry/fan-out receiver | Kiểm tra Alertmanager route và delivery |
| Một alertname có rất nhiều label sets | Cardinality hoặc per-instance rule | Kiểm tra PromQL aggregation và labels |
| Nhiều alertname cùng thời điểm | Root event hoặc telemetry pipeline | Xây timeline và dependency map |
| Một alertname đổi trạng thái liên tục | Flapping | Kiểm tra threshold, window, for và metric freshness |
| Cùng nội dung ở nhiều channel | Receiver duplication hoặc intentional fan-out | Kiểm tra integration, route và chính sách kênh |

Nếu có nhiều cụm Alertmanager, hãy phân biệt số liệu từng cụm với tổng số notification tới cùng một receiver. Nếu một integration nhận event từ nhiều nguồn, dedup key cần ổn định theo incident/group và receiver phải xử lý retry an toàn.

## 14. Phòng ngừa alert storm trong thiết kế

Trước khi phát hành rule mới:

1. Xác định hành động mà người trực cần thực hiện.
2. Chọn cấp alert identity: service, region, cluster hay instance.
3. Chỉ giữ labels cần cho identity và routing.
4. Đưa metric value, timestamp, URL và mô tả động vào annotations.
5. Chọn threshold theo SLI/SLO và baseline.
6. Chọn for/window để lọc nhiễu mà không trễ quá mức.
7. Kiểm tra grouping và route fan-out.
8. Xác định inhibition source/target nếu có quan hệ phụ thuộc rõ.
9. Kiểm thử alert firing, resolved, flapping, HA duplicate và nhiều instance.
10. Kiểm tra receiver có idempotency và xử lý được payload group lớn.

Nên dùng rule review hoặc CI để kiểm tra labels bắt buộc, severity, owner/team, runbook và cardinality. Alert không có owner hoặc hành động rõ ràng cần được sửa trước khi bật page.

## 15. Kiểm thử storm và hành vi giảm nhiễu

Có thể dùng staging hoặc dữ liệu mô phỏng để tạo các tình huống:

| Kịch bản | Cách tạo | Kết quả mong đợi |
|---|---|---|
| Duplicate HA | Hai Prometheus replicas gửi cùng alert | Một alert identity sau normalization và notification không bị nhân đôi |
| Fan-out dependency | Làm một dependency thử nghiệm unavailable | Root alert và các alert tác động được group; inhibition chỉ chặn đúng alert phụ |
| Flapping | Cho metric dao động quanh threshold | Hysteresis/for giảm notification lặp nhưng vẫn phát khi suy giảm kéo dài |
| Cardinality | Tạo nhiều pod/instance cùng triệu chứng | Rule cấp service aggregate đúng; alert cấp instance chỉ tồn tại khi có hành động riêng |
| Route fan-out | Bật route thử nghiệm có nhiều receiver | Số receiver đúng theo policy, không gửi ngoài ý muốn |
| Receiver retry | Cho webhook thử nghiệm timeout rồi phục hồi | Retry được ghi nhận; receiver không tạo ticket/incident trùng |
| No-data | Ngắt scrape một pool trong môi trường thử | Alert telemetry pipeline có phạm vi rõ, không che alert SLO độc lập |
| Silence expiry | Tạo silence có TTL ngắn | Alert được gửi lại sau khi silence hết hạn nếu vẫn firing |

Đo alert instances, notifications, delivery failures, số incident được tạo và thời gian người trực nhận page. Một test chỉ xem YAML hợp lệ không chứng minh đường notification hoạt động đúng.

## 16. Checklist xử lý alert storm

- [ ] Xác định thời điểm bắt đầu và phạm vi cluster/service/receiver.
- [ ] Đếm riêng alert instances, notifications và incidents.
- [ ] Phân loại duplicate, fan-out, flapping, cardinality, retry hoặc no-data.
- [ ] Xây timeline với deploy, topology, dependency và telemetry events.
- [ ] Xác định root event và giữ alert user-impact/SLO quan trọng.
- [ ] Dùng grouping để gom notification theo ngữ cảnh xử lý.
- [ ] Dùng inhibition chỉ cho alert phụ thuộc đã xác minh.
- [ ] Silence có matcher hẹp, owner, lý do và thời hạn.
- [ ] Kiểm tra labels, for, threshold, route, continue và repeat interval.
- [ ] Kiểm tra Alertmanager HA, receiver retry và idempotency.
- [ ] Theo dõi notification rate và SLI sau từng thay đổi.
- [ ] Gỡ suppression tạm và xác nhận alert phục hồi.
- [ ] Tạo follow-up để sửa nguyên nhân gốc và kiểm thử hồi quy.

## Kết luận

Alert storm có thể đến từ duplicate giữa các bản sao giám sát, fan-out của một sự cố gốc, flapping quanh ngưỡng, cardinality do labels, notification amplification hoặc lỗi telemetry pipeline. Hãy đếm riêng alert instances, notifications và incidents; dùng timeline cùng topology để tìm root event. Grouping gom các alert liên quan, inhibition chặn những triệu chứng phụ đã xác minh, còn silence chỉ nên dùng tạm với phạm vi và thời hạn rõ ràng. Giữ các tín hiệu SLO và tác động người dùng cần hành động, sau đó sửa rule, labels, routing hoặc integration để storm không tái diễn.
