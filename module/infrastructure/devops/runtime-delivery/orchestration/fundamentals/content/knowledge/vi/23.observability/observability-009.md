# Tránh cảnh báo dư thừa và che khuất nguyên nhân gốc

Một hệ thống quan sát tốt không phải là hệ thống phát ra nhiều cảnh báo nhất. Khi mỗi lần Pod restart, CPU tăng ngắn hạn, một request lỗi hoặc một node thay đổi trạng thái đều tạo một thông báo riêng, đội vận hành nhanh chóng bị ngập trong tín hiệu. Cảnh báo quan trọng có thể bị bỏ qua, người trực mất thời gian phân loại và sự cố thực sự kéo dài hơn.

Mục tiêu của alerting là báo cho đúng người khi có vấn đề cần hành động, với đủ ngữ cảnh để xác định mức ảnh hưởng và bước xử lý tiếp theo. Muốn đạt mục tiêu đó, cần phân biệt triệu chứng với nguyên nhân, ưu tiên tín hiệu phản ánh người dùng và SLO, gộp các cảnh báo cùng một sự cố, khử trùng lặp, kiểm soát inhibition/silence, đặt severity nhất quán và liên tục loại bỏ cảnh báo không còn hữu ích.

## Hiểu alert noise và alert fatigue

**Alert noise** là cảnh báo không giúp người nhận đưa ra hành động có ích tại thời điểm nhận. Nó có thể là cảnh báo sai, cảnh báo lặp, cảnh báo quá sớm, cảnh báo cho sự kiện bình thường hoặc cảnh báo không có người chịu trách nhiệm.

**Alert fatigue** xảy ra khi số lượng hoặc tần suất cảnh báo khiến người trực giảm chú ý, trì hoãn phản hồi hoặc bỏ qua thông báo. Đây là rủi ro vận hành: một cảnh báo critical có thể xuất hiện giữa hàng trăm cảnh báo warning không cần hành động.

Các nguồn noise thường gặp:

- Threshold quá nhạy, chỉ cần metric vượt ngưỡng trong một lần scrape là phát cảnh báo.
- Alert cho từng Pod/container trong khi một sự cố cấp service tạo ra hàng trăm Pod lỗi giống nhau.
- Cảnh báo triệu chứng và nhiều cảnh báo nguyên nhân liên quan cùng kích hoạt nhưng không được nhóm.
- Alert dựa trên CPU hoặc memory đơn lẻ dù người dùng và SLO vẫn bình thường.
- Cảnh báo cho trạng thái ngắn hạn vốn xuất hiện trong rollout, autoscaling hoặc node maintenance.
- Rule thiếu `for`, hysteresis hoặc điều kiện tối thiểu nên liên tục chuyển firing/pending/resolved.
- Alert không có owner, runbook, dashboard hoặc hành động cụ thể.
- Silence bị bỏ quên, quá rộng hoặc kéo dài khiến tín hiệu thật bị che khuất.

Một cảnh báo tốt phải trả lời được: điều gì đang sai, ai bị ảnh hưởng, cần hành động trong bao lâu và người nhận nên bắt đầu từ đâu. Nếu không thể trả lời, hãy xem xét chuyển tín hiệu đó sang dashboard, log, event hoặc báo cáo định kỳ thay vì gửi page cho người trực.

## Phân biệt metric, event, log, trace và alert

Các tín hiệu quan sát có mục đích khác nhau. Không nên biến mọi dữ liệu quan sát thành cảnh báo.

| Tín hiệu | Trả lời câu hỏi | Cách sử dụng phù hợp |
|---|---|---|
| Metric | Điều gì đang thay đổi theo thời gian và ở mức nào? | Dashboard, xu hướng, SLO, alert dựa trên điều kiện định lượng. |
| Event Kubernetes | Cluster vừa ghi nhận sự kiện gì? | Chẩn đoán scheduling, pull image, mount volume, eviction, rollout. |
| Log | Một tiến trình đã ghi nhận chi tiết gì tại thời điểm cụ thể? | Điều tra lỗi, request cụ thể, exception và thông tin nghiệp vụ đã được phép ghi. |
| Trace | Request đi qua những service/span nào và chậm ở đâu? | Tìm bottleneck, dependency lỗi và latency theo từng chặng. |
| Alert | Có tình trạng cần người hoặc hệ thống phản ứng ngay không? | Page/on-call, ticket hoặc thông báo theo severity và ownership. |

Ví dụ, một Pod `Pending` trong vài giây có thể là trạng thái bình thường khi scheduler đang xử lý. Event `FailedScheduling` giúp điều tra nguyên nhân; metric số Pod Pending theo thời gian cho thấy xu hướng; alert chỉ nên phát khi số lượng hoặc thời gian Pending vượt ngưỡng ảnh hưởng đến workload quan trọng.

Alert là lớp chọn lọc trên dữ liệu quan sát. Dashboard giúp người vận hành chủ động xem tình trạng; alert cần kéo sự chú ý khi một điều kiện có ý nghĩa vận hành xảy ra.

## Phân biệt cảnh báo triệu chứng và cảnh báo nguyên nhân

Một sự cố có thể tạo ra nhiều triệu chứng: latency tăng, tỷ lệ lỗi tăng, queue backlog tăng, Pod restart, database connection tăng và CPU cao. Nếu mỗi metric đều tạo một page riêng, một sự cố có thể đánh thức nhiều người và làm phân tán điều tra.

Nên phân biệt hai loại:

- **Symptom alert:** báo tác động mà người dùng hoặc SLO đang chịu, ví dụ tỷ lệ request lỗi cao hoặc latency vượt mục tiêu trong thời gian đủ dài.
- **Cause/context alert:** báo một thành phần có dấu hiệu bất thường, ví dụ node MemoryPressure, database connection pool gần đầy hoặc Pod CrashLoopBackOff.

Symptom alert thường quyết định mức độ sự cố và việc có cần page hay không. Cause alert cung cấp ngữ cảnh để điều tra, có thể gửi đến dashboard, channel của owner hoặc ticket tùy mức ảnh hưởng.

Ví dụ, nếu 20 Pod cùng restart vì một node mất kết nối storage, cảnh báo quan trọng có thể là service availability giảm hoặc số replica Available thấp. Hai mươi alert riêng cho từng Pod restart không giúp ích thêm nếu chúng cùng một nguyên nhân. Giữ metric và log chi tiết để điều tra, nhưng nhóm thông báo theo workload/node hoặc incident.

Không phải lúc nào cũng biết nguyên nhân trước khi có alert. Thiết kế tốt là phát hiện tác động nhanh, sau đó dùng các tín hiệu thành phần làm bằng chứng. Đừng trì hoãn page chỉ vì chưa xác định được root cause.

## Ưu tiên theo SLO và mức ảnh hưởng

Alert nên gắn với mức độ ảnh hưởng đến người dùng, dữ liệu hoặc khả năng phục hồi. CPU cao có thể chỉ là một tín hiệu nguyên nhân; nếu service vẫn đáp ứng latency và error budget, có thể chưa cần page. Ngược lại, tỷ lệ lỗi tăng mạnh dù CPU thấp vẫn là sự cố cần xử lý.

Một phân loại severity tham khảo:

| Severity | Mức ảnh hưởng | Phản ứng gợi ý |
|---|---|---|
| Critical / Sev1 | Dịch vụ chính ngừng hoạt động, dữ liệu có nguy cơ mất/hỏng, SLO bị burn rất nhanh hoặc ảnh hưởng diện rộng. | Page on-call ngay, mở incident và phối hợp owner liên quan. |
| High / Sev2 | Một chức năng quan trọng suy giảm rõ, nhiều người dùng bị ảnh hưởng hoặc error budget giảm nhanh. | Page đội sở hữu theo chính sách trực; điều tra khẩn. |
| Warning | Có xu hướng bất thường hoặc headroom thấp nhưng chưa có ảnh hưởng người dùng rõ. | Thông báo/tạo ticket, theo dõi trong giờ làm việc. |
| Info | Thông tin thay đổi hoặc trạng thái phục vụ phân tích. | Dashboard, log hoặc kênh thông tin; không page. |

Tên severity và thời gian phản hồi phải theo quy ước tổ chức. Điều quan trọng là mỗi mức phải có hành động và owner rõ ràng. Không đặt severity chỉ theo tên metric hoặc ngưỡng phần trăm; đánh giá thêm criticality của service, số người dùng, thời gian kéo dài, khả năng mất dữ liệu và khả năng fallback.

## Alert theo SLI/SLO và error budget

Service Level Indicator (SLI) là chỉ số đo chất lượng dịch vụ, ví dụ tỷ lệ request thành công hoặc tỷ lệ request đáp ứng latency mục tiêu. Service Level Objective (SLO) là mục tiêu cho SLI trong một cửa sổ thời gian.

Ví dụ SLO availability 99,9% trong 30 ngày cho phép tỷ lệ lỗi tối đa 0,1% trong cửa sổ đó. Error budget là phần lỗi được phép theo SLO. Khi tốc độ tiêu thụ error budget tăng cao, đội vận hành cần phản ứng trước khi hết ngân sách.

Burn rate biểu diễn tốc độ tiêu thụ error budget so với tốc độ tương ứng với SLO:

\[
burn\ rate = \frac{observed\ error\ ratio}{1 - SLO}
\]

Với SLO 99,9%, error ratio 1,0% tương ứng burn rate 10 lần tốc độ cho phép. Nếu tốc độ đó duy trì, error budget sẽ cạn nhanh hơn nhiều so với kế hoạch.

### Dùng nhiều cửa sổ thời gian

Chỉ dùng một cửa sổ dài có thể phát hiện sự cố quá muộn; chỉ dùng cửa sổ ngắn dễ bị nhiễu bởi burst ngắn. Multi-window alert kết hợp cửa sổ ngắn và dài để phát hiện cả sự cố tăng nhanh lẫn tình trạng suy giảm kéo dài.

Ví dụ về tư duy thiết kế:

- Cửa sổ ngắn 5 phút xác nhận lỗi đang xảy ra ngay lúc này.
- Cửa sổ dài 1 giờ xác nhận mức tiêu thụ error budget có ý nghĩa trong tổng thể.
- Chỉ page khi cả hai cửa sổ đều vượt burn-rate threshold đã chọn.
- Dùng ticket hoặc cảnh báo warning cho mức burn thấp hơn nhưng kéo dài.

Ngưỡng cụ thể phụ thuộc SLO, cửa sổ đánh giá và thời gian phản ứng mà tổ chức yêu cầu. Không sao chép nguyên threshold từ service khác vì lưu lượng, criticality và error budget có thể khác nhau.

### Ví dụ PromQL cho tỷ lệ lỗi

Giả sử ứng dụng xuất metric `http_requests_total` với label `service` và `code`:

```promql
sum by (service) (rate(http_requests_total{code=~"5.."}[5m]))
/
sum by (service) (rate(http_requests_total[5m]))
```

Biểu thức tính tỷ lệ request HTTP 5xx theo service trong 5 phút. Trong thực tế, cần xử lý trường hợp tổng request bằng 0, định nghĩa rõ request nào được tính vào SLI và bảo đảm metric được instrument nhất quán giữa các phiên bản.

Ví dụ rule cảnh báo khi tỷ lệ lỗi cao liên tục và lưu lượng đủ lớn:

```yaml
groups:
  - name: service-symptoms
    rules:
      - alert: ServiceHighErrorRatio
        expr: |
          (
            sum by (service) (rate(http_requests_total{code=~"5.."}[5m]))
            /
            sum by (service) (rate(http_requests_total[5m]))
          ) > 0.05
          and on (service)
          sum by (service) (rate(http_requests_total[5m])) > 1
        for: 10m
        labels:
          severity: high
          team: service-owner
        annotations:
          summary: "Tỷ lệ HTTP 5xx tăng ở {{ $labels.service }}"
          description: "Tỷ lệ lỗi duy trì trên 5% trong ít nhất 10 phút với lưu lượng đủ lớn. Kiểm tra dashboard SLI và dependency của service."
          runbook_url: "https://runbooks.example.net/service-high-error-ratio"
```

Ngưỡng 5%, 10 phút và 1 request/giây chỉ là ví dụ. Với service ít lưu lượng, cần cửa sổ hoặc điều kiện khác; với service critical, ngưỡng có thể thấp hơn. Rule này là symptom alert; cần có dashboard và runbook tương ứng.

## Chọn ngưỡng và thời gian `for` để giảm flapping

Một alert rule có thể chuyển trạng thái liên tục nếu metric dao động quanh ngưỡng. Prometheus hỗ trợ `for` để yêu cầu điều kiện duy trì trong một khoảng thời gian trước khi alert chuyển sang firing.

Ví dụ:

```yaml
- alert: PodRestartingFrequently
  expr: increase(kube_pod_container_status_restarts_total[15m]) > 3
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Container restart nhiều lần"
```

Rule minh họa phát hiện container có hơn 3 lần restart trong cửa sổ 15 phút và điều kiện tồn tại liên tục 5 phút. Cần bổ sung label ổn định như namespace, workload và container nếu metric source cung cấp; không nên page chỉ vì một Pod Job hoàn tất rồi kết thúc.

`for` giảm cảnh báo do dao động ngắn nhưng cũng làm chậm phát hiện. Chọn thời gian dựa trên tốc độ ảnh hưởng và thời gian phản ứng. Với lỗi nghiêm trọng, có thể dùng threshold tức thời kết hợp một tín hiệu khác thay vì kéo dài `for` quá lâu.

Một số cách giảm flapping:

- Dùng rate hoặc rolling window thay vì so sánh một sample tức thời.
- Yêu cầu điều kiện tồn tại liên tục bằng `for`.
- Dùng hysteresis: ngưỡng mở cảnh báo và ngưỡng phục hồi khác nhau nếu hệ thống alerting hỗ trợ.
- Bỏ qua mẫu thiếu hoặc lưu lượng quá thấp theo logic SLI phù hợp.
- Dùng `keep_firing_for` khi cần tránh resolve/re-fire liên tục do mất metric ngắn; kiểm tra phiên bản Prometheus hỗ trợ trường này.
- Tách cảnh báo symptom khỏi cảnh báo chi tiết từng Pod.

Không tăng `for` chỉ để làm dashboard trông yên tĩnh. Nếu sự cố ảnh hưởng người dùng trong 30 giây, chờ 15 phút mới page là một lựa chọn sai dù noise giảm.

## Gộp và khử trùng lặp cảnh báo

Một sự cố có thể tạo ra nhiều alert instance. Alertmanager cung cấp các cơ chế chính:

- **Grouping:** gom các alert có cùng giá trị của một tập label vào một notification.
- **Deduplication:** tránh gửi lặp notification cho cùng tập alert đang active trong các lần đánh giá.
- **Inhibition:** tạm ngăn alert mức thấp hơn khi alert nguyên nhân/mức cao hơn đang active và các label xác định tương quan khớp nhau.
- **Silence:** tạm ngừng gửi notification cho alert khớp matcher trong một khoảng thời gian có giới hạn.

Grouping giúp một node failure tạo một thông báo tổng hợp thay vì gửi riêng hàng chục alert Pod. Tuy nhiên, grouping quá rộng có thể gom các service hoặc team không liên quan vào một notification khó xử lý. Chọn label nhóm theo ranh giới hành động: thường gồm `alertname`, `cluster`, `namespace`, `service` hoặc `team` tùy loại alert.

### Ví dụ cấu hình Alertmanager

```yaml
route:
  receiver: default-team
  group_by: [alertname, cluster, namespace, service]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="critical"
      receiver: oncall-critical
      group_wait: 10s
      repeat_interval: 1h
    - matchers:
        - severity="warning"
      receiver: team-ticket
      repeat_interval: 12h

inhibit_rules:
  - source_matchers:
      - severity="critical"
    target_matchers:
      - severity="warning"
    equal: [alertname, cluster, namespace, service]

receivers:
  - name: default-team
  - name: oncall-critical
  - name: team-ticket
```

Đây là ví dụ cấu trúc, cần bổ sung cấu hình tích hợp receiver và kiểm tra phiên bản Alertmanager. Inhibition chỉ hoạt động khi các label trong `equal` khớp; nếu thiếu label hoặc dùng label không ổn định, cảnh báo warning có thể không được suppress như dự kiến. Không đặt `equal` quá rộng khiến một alert critical ở service A che mất warning độc lập ở service B.

`group_wait` cho phép gom các alert đến gần nhau trước notification đầu tiên. `group_interval` quyết định thời gian giữa các lần cập nhật group; `repeat_interval` kiểm soát nhắc lại khi alert vẫn active. Đặt các khoảng này quá dài có thể làm chậm thông tin quan trọng; quá ngắn tạo notification lặp.

## Dùng inhibition có chủ đích

Inhibition hữu ích khi một cảnh báo mức cao làm cho cảnh báo mức thấp hơn trở nên thừa hoặc không thể xử lý độc lập. Ví dụ, nếu toàn bộ node trong một zone mất kết nối, alert `NodeUnreachable` có thể suppress các cảnh báo Pod unavailable do cùng nguyên nhân trong zone đó.

Một inhibition rule cần:

- Source alert có độ tin cậy và mức severity cao hơn.
- Target alert thật sự bị bao hàm bởi source condition.
- Label `equal` xác định đúng phạm vi tương quan như cluster, zone, namespace hoặc service.
- Có cách quan sát target bị suppress để không mất bằng chứng điều tra.

Không dùng inhibition để che mọi warning khi có bất kỳ critical alert nào. Một critical alert về database không nhất thiết giải thích warning certificate sắp hết hạn ở ingress. Inhibition sai có thể làm mất cảnh báo độc lập quan trọng.

## Silence phải có lý do và thời hạn

Silence phù hợp cho bảo trì có kế hoạch, điều tra false positive đã biết hoặc khoảng thời gian migration. Silence không sửa alert rule và không làm hệ thống khỏe hơn; nó chỉ ngừng gửi notification cho alert khớp matcher.

Một silence có trách nhiệm cần:

- Matcher hẹp, ví dụ cluster, namespace, alertname và service cụ thể.
- Lý do rõ ràng và incident/change ticket liên quan.
- Người tạo hoặc owner chịu trách nhiệm.
- Thời gian bắt đầu và kết thúc hữu hạn.
- Kế hoạch kiểm tra lại alert sau khi bảo trì hoàn tất.

Tránh silence theo matcher rộng như `severity=~".*"` hoặc `namespace=production` nếu không có phạm vi rất rõ. Không để silence không có expiry. Nếu alert liên tục bị silence, hãy sửa rule hoặc điều kiện monitor thay vì kéo dài silence.

## Thiết kế label để grouping mà không tạo cardinality cao

Label giúp nhóm, định tuyến và lọc alert. Tuy nhiên, label cần ổn định và có cardinality hữu hạn.

Label phù hợp thường gồm:

- `cluster`, `environment`, `namespace`.
- `service`, `workload`, `team`.
- `severity`, `alertname`, `region` hoặc `zone` khi cần.

Không đưa request ID, trace ID, user ID, session ID, URL path động hoặc error message tự do vào label metric/alert. Những giá trị này có thể tạo số lượng time series/alert instance rất lớn, làm Prometheus và Alertmanager tốn tài nguyên và gây noise.

Thông tin chi tiết nên nằm trong log/trace hoặc annotation có kiểm soát. Alert label xác định danh tính và routing; annotation mô tả ngữ cảnh đọc được cho con người. Không dùng annotation thay cho label trong matcher vì Alertmanager grouping/inhibition dựa trên label.

## Định tuyến cảnh báo đến đúng owner

Một alert tốt nhưng gửi sai đội vẫn là alert không hiệu quả. Cần có quy ước ownership rõ:

- Platform alerts: DNS, CNI, CSI, API server, node pool và control plane.
- Service alerts: latency, error rate, saturation và availability của ứng dụng.
- Data alerts: database health, replication lag, backup và storage capacity.
- Security alerts: image policy, credential, certificate, RBAC hoặc hành vi bất thường.

Label `team` hoặc metadata tương đương có thể dùng để route. Cần có default receiver cho alert thiếu owner để không bị bỏ rơi; đồng thời theo dõi số alert đi vào default route vì đó thường là dấu hiệu thiếu metadata.

Thông báo nên chứa tên service/cluster/namespace và severity, mô tả tác động, thời điểm bắt đầu, giá trị hiện tại nếu hữu ích, link dashboard/query/runbook, owner/escalation path và hành động ban đầu an toàn. Không nhúng secret, token, dữ liệu cá nhân hoặc nội dung request nhạy cảm vào alert annotation.

## Kubernetes: tránh cảnh báo theo từng Pod cho sự kiện bình thường

Kubernetes có nhiều trạng thái thay đổi thường xuyên: Pod được tạo/xóa trong rollout, HPA tăng/giảm replica, Job hoàn tất, node drain, image pull và rescheduling. Alert từng sự kiện riêng lẻ thường tạo noise.

Thay vì page cho mọi Pod restart, có thể kết hợp:

- Số lần restart tăng nhanh trong một cửa sổ thời gian.
- Tỷ lệ replica Ready/Available thấp hơn mục tiêu trong thời gian đủ dài.
- Deployment rollout không tiến triển.
- Pod Pending kéo dài đối với workload critical.
- Service không có endpoint Ready trong khi có lưu lượng cần phục vụ.
- Node pressure kéo dài hoặc ảnh hưởng nhiều workload.

Ví dụ alert số replica Available thấp:

```yaml
groups:
  - name: kubernetes-workloads
    rules:
      - alert: DeploymentReplicasUnavailable
        expr: |
          kube_deployment_spec_replicas{namespace="production"}
          >
          kube_deployment_status_replicas_available{namespace="production"}
        for: 10m
        labels:
          severity: high
          team: platform-apps
        annotations:
          summary: "Deployment thiếu replica Available"
          description: "Kiểm tra rollout, Pod events, scheduling và readiness của workload."
          runbook_url: "https://runbooks.example.net/deployment-availability"
```

Rule cần điều chỉnh theo metric source và workload; metric `kube_deployment_*` thường đến từ kube-state-metrics. Có thể thêm filter theo label workload quan trọng, tránh alert cho Deployment test hoặc workload được scale về 0 theo chủ đích. Khi `spec.replicas` bằng 0, biểu thức trên không firing vì không có thiếu replica.

Với Pod Pending, có thể cảnh báo khi trạng thái kéo dài thay vì mỗi lần scheduler thử lại:

```promql
max by (namespace, pod) (kube_pod_status_phase{phase="Pending", namespace="production"}) == 1
```

Đưa biểu thức này vào rule có `for` phù hợp và giới hạn workload quan trọng. Nếu tạo alert cho mọi Pod Pending ngay lập tức, rollout và Job ngắn hạn sẽ làm notification tăng mạnh.

## Không biến mọi metric bất thường thành page

Metric bất thường có thể là tín hiệu hữu ích nhưng không phải lúc nào cũng cần người trực phản ứng ngay.

| Metric | Thường phù hợp với | Khi nào cần page |
|---|---|---|
| CPU usage cao | Dashboard hoặc warning capacity. | Khi gây latency/error hoặc ảnh hưởng SLO, hay không còn headroom để xử lý tải. |
| Memory tăng dần | Dashboard/forecast leak. | Khi tiến gần OOM/eviction và có nguy cơ gián đoạn trong thời gian ngắn. |
| Disk usage cao | Warning theo xu hướng. | Khi tốc độ tăng dự báo sắp hết dung lượng hoặc đã gây DiskPressure. |
| Pod restart | Metric theo workload. | Khi restart liên tục làm giảm availability hoặc không thể duy trì replica. |
| Queue depth tăng | Dashboard và alert theo oldest message age. | Khi backlog đe dọa deadline/SLO hoặc queue sắp hết capacity. |
| Certificate sắp hết hạn | Warning theo thời gian còn lại. | Page khi còn quá ít thời gian để xử lý và endpoint critical sắp bị ảnh hưởng. |
| Node NotReady | Alert theo node/zone và thời gian. | Page khi ảnh hưởng capacity hoặc workload critical. |

Alert theo triệu chứng giúp giảm việc page cho những metric chỉ là dấu hiệu phụ. Tuy nhiên, cảnh báo nguyên nhân có thể cần page riêng nếu bản thân nó đòi hỏi hành động khẩn, ví dụ backup thất bại liên tục trước cửa sổ retention hoặc certificate của control plane sắp hết hạn.

## Liên kết alert với dashboard, log và trace

Alert không nên cố chứa toàn bộ thông tin điều tra. Notification cần liên kết đến nơi người trực có thể đi sâu:

1. Dashboard service hiển thị traffic, error rate, latency và saturation.
2. Dashboard workload hiển thị replica, Pod Ready, restart, HPA và rollout.
3. Dashboard node hiển thị CPU, memory, disk, network và pressure.
4. Log theo service/Pod/container với timestamp và correlation ID.
5. Trace cho request bị lỗi hoặc chậm, thể hiện span đến database/API ngoài.
6. Kubernetes events để xác định scheduling, image pull, mount, eviction và probe failure.

Đồng bộ thời gian giữa node, application log, trace và hệ thống metric giúp ghép các sự kiện. Dùng trace ID hoặc request ID trong log/trace, nhưng không đưa chúng thành metric label có cardinality cao.

## Runbook và hành động cụ thể

Một cảnh báo không có runbook dễ biến thành câu hỏi “bây giờ làm gì?”. Runbook cần ngắn, có thứ tự và bắt đầu bằng các bước an toàn:

- Xác định phạm vi và tác động đến người dùng.
- Kiểm tra dashboard/SLI và thời điểm bắt đầu.
- Xác định thay đổi gần đây: rollout, config, node maintenance hoặc dependency release.
- Chạy các lệnh read-only để thu thập trạng thái trước khi thay đổi.
- Nêu điều kiện rollback, scale, failover hoặc load shedding và quyền phê duyệt tương ứng.
- Ghi rõ cách xác minh phục hồi và tiêu chí đóng incident.
- Cung cấp owner/escalation khi bước đầu không giải quyết được.

Không để annotation của alert chứa lệnh phá hủy hoặc hành động tự động không có guardrail. Với thao tác như xóa Pod, restore database, thay đổi quota hoặc failover, runbook phải mô tả điều kiện và kiểm tra tác động trước khi thực hiện.

## Vòng đời quản trị alert rule

Alert rule cần được xem như code và có owner. Một quy trình quản trị tốt gồm:

1. Xác định mục tiêu: SLO, triệu chứng, nguyên nhân cần phát hiện hay capacity warning.
2. Viết mô tả tác động và hành động mong đợi.
3. Chọn metric, label ổn định, cửa sổ và ngưỡng có cơ sở từ dữ liệu lịch sử.
4. Kiểm tra rule với dữ liệu bình thường, burst, rollout, maintenance và tình huống lỗi.
5. Chạy ở chế độ quan sát hoặc warning trước khi page nếu rủi ro false positive cao.
6. Gắn owner, severity, dashboard và runbook.
7. Review notification volume, false positive, missed incident và thời gian xử lý.
8. Sửa, gộp hoặc xóa rule không còn hữu ích.

Mỗi alert rule nên có owner chịu trách nhiệm cập nhật khi service thay đổi. Nếu một rule bị firing thường xuyên nhưng không có hành động, không nên mặc định người trực phải quen với nó; cần xem lại mục tiêu hoặc bỏ rule.

## Đo chất lượng hệ thống cảnh báo

Để biết alerting có đang tạo giá trị hay không, theo dõi các chỉ số:

| Chỉ số | Câu hỏi đánh giá |
|---|---|
| Notifications per on-call shift | Người trực nhận bao nhiêu thông báo và xu hướng ra sao? |
| Actionable alert ratio | Bao nhiêu cảnh báo dẫn đến hành động cụ thể? |
| False-positive rate | Bao nhiêu cảnh báo không có sự cố hoặc không cần phản ứng? |
| Duplicate/group size | Một incident tạo bao nhiêu alert instance và notification? |
| Time to acknowledge | Người trực mất bao lâu để xác nhận? |
| Time to mitigate/resolve | Cảnh báo giúp giảm thời gian xử lý hay không? |
| Missed incident | Có sự cố ảnh hưởng SLO nhưng không có alert phù hợp không? |
| Silence age and scope | Có silence cũ, rộng hoặc không có ticket không? |
| Unowned/default-routed alerts | Có alert thiếu owner hoặc rơi vào default route không? |

Không tối ưu chỉ để giảm số notification. Nếu số alert giảm nhưng sự cố bị phát hiện muộn hơn, hệ thống cảnh báo đã kém đi. Cần cân bằng noise với khả năng phát hiện và thời gian phản ứng.

## Runbook tinh chỉnh khi alert quá nhiều

Khi on-call bị ngập cảnh báo:

1. Nhóm notification theo incident, alertname, service, cluster và thời điểm.
2. Xác định alert nào là symptom, alert nào là cause/context.
3. Tìm các rule cùng firing do một nguyên nhân và thiết kế grouping/inhibition phù hợp.
4. Kiểm tra threshold, `for`, cửa sổ metric và điều kiện lưu lượng tối thiểu.
5. Chuyển tín hiệu không cần hành động ngay sang dashboard, ticket hoặc báo cáo.
6. Thu hẹp matcher và đặt expiry cho silence đang dùng.
7. Bổ sung owner, severity, dashboard và runbook cho alert còn lại.
8. Chạy thử rule qua dữ liệu lịch sử hoặc staging để kiểm tra false positive và missed detection.
9. Theo dõi notification volume và actionable ratio sau thay đổi.
10. Review định kỳ với đội on-call và owner dịch vụ.

Nếu nhiều alert cùng xuất hiện sau một lần deploy, kiểm tra rollout và dependency trước khi chỉnh threshold hàng loạt. Có thể cần sửa một nguyên nhân gốc như readiness probe sai, retry storm hoặc metric instrumentation bị nhân đôi.

## Các sai lầm thường gặp

- Page cho mọi metric vượt ngưỡng trong một lần scrape.
- Coi CPU cao, Pod restart hoặc một event riêng lẻ luôn là sự cố người dùng.
- Không phân biệt symptom alert với cause/context alert.
- Tạo một alert cho mỗi Pod/container và gửi riêng từng notification.
- Group quá rộng khiến các service/owner khác nhau bị gom chung.
- Inhibit theo label thiếu chính xác làm mất cảnh báo độc lập.
- Silence không có lý do, owner hoặc thời hạn kết thúc.
- Đưa request ID, user ID hoặc error message tự do vào label.
- Không có default route cho alert thiếu owner.
- Alert không có runbook hoặc hành động mong đợi.
- Chỉ đo số notification mà không theo dõi missed incident và SLO.
- Giữ rule cũ dù service, metric hoặc ngưỡng đã thay đổi.

## Ghi nhớ

Alerting cần ưu tiên tín hiệu có thể hành động và phản ánh ảnh hưởng đến người dùng hoặc SLO. Dùng symptom alert để nhận diện tác động; giữ cause alert làm ngữ cảnh điều tra. Chọn threshold và thời gian duy trì dựa trên dữ liệu, error budget và tốc độ phản ứng cần thiết.

Grouping và deduplication giảm thông báo lặp; inhibition chỉ suppress cảnh báo thực sự được bao hàm; silence phải hẹp, có lý do và hết hạn. Label cần ổn định, alert phải route đến đúng owner và liên kết dashboard/runbook. Đo chất lượng qua actionable ratio, false positive, missed incident và thời gian xử lý; thường xuyên loại bỏ rule không còn giúp người trực hành động.
