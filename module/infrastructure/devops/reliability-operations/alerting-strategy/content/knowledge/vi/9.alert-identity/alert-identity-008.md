# Giữ danh tính cảnh báo ổn định khi mở rộng số bản sao

Khi một dịch vụ tăng số replica, số pod hoặc instance có thể thay đổi liên tục do autoscaling, rollout và thay thế node. Nếu alert được tạo riêng cho từng replica nhưng mục tiêu vận hành là bảo vệ toàn bộ dịch vụ, mỗi lần scale có thể làm số alert instance tăng lên, thay đổi danh tính cảnh báo hoặc tạo notification mới dù vấn đề thực tế vẫn là một sự cố của cùng dịch vụ. Đội trực sẽ khó nhận biết cảnh báo mới có phải sự cố mới hay chỉ là một tập replica khác đang cùng gặp một vấn đề.

Trong Prometheus, danh tính của một alert instance gắn với tập labels của alert, bao gồm alertname và các labels còn lại sau khi biểu thức cùng rule labels được áp dụng. Khi một label hoặc giá trị label thay đổi, hệ thống có thể xem đó là một alert instance khác. Alertmanager tiếp tục dùng labels để tạo fingerprint, so khớp route, inhibition và grouping. Vì vậy, thiết kế labels cần phản ánh đúng đơn vị cần hành động: một dịch vụ, một cluster, một region hay một replica cụ thể.

Mục tiêu không phải loại bỏ mọi nhãn instance. Nếu người trực cần xử lý từng replica, danh tính theo replica là cần thiết. Điều quan trọng là chọn cấp danh tính đúng với hành động dự kiến và giữ các labels ổn định trong suốt vòng đời cảnh báo.

Sau bài học này, bạn có thể:

- Giải thích alert identity được hình thành từ alertname và tập labels như thế nào.
- Phân biệt danh tính alert instance với grouping key của Alertmanager.
- Chọn giữa cảnh báo cấp dịch vụ và cảnh báo cấp replica khi số bản sao thay đổi.
- Nhận diện labels gây churn như pod name, container ID, request ID hoặc giá trị động.
- Dùng aggregation để tạo alert ổn định theo service, cluster hoặc region.
- Đưa giá trị biến động vào annotations thay vì labels khi chúng chỉ phục vụ nội dung thông báo.
- Kiểm thử hành vi alert khi scale up, scale down, rollout và thay thế instance.

## 1. Danh tính cảnh báo là gì?

Một alert rule có thể tạo ra một hoặc nhiều alert instance. Mỗi instance tương ứng với một tập labels xác định. Ví dụ, cùng một rule phát hiện tỷ lệ lỗi cao có thể tạo một alert cho từng cluster nếu biểu thức giữ lại nhãn cluster.

Tập labels thường bao gồm:

- alertname: tên của alert rule.
- service: dịch vụ hoặc thành phần được bảo vệ.
- env: môi trường như production hoặc staging.
- team: đội chịu trách nhiệm.
- cluster hoặc region: phạm vi triển khai.
- severity: mức độ phản ứng.
- Các labels còn lại được giữ từ kết quả biểu thức, nếu có.

Một tập labels ổn định giúp hệ thống nhận diện cùng một alert instance qua các lần đánh giá. Khi tập labels thay đổi, danh tính cũng thay đổi. Ví dụ, alert có labels service=checkout, cluster=prod-a và severity=page là một instance khác với alert có service=checkout, cluster=prod-b và severity=page.

### Identity và grouping không phải một khái niệm

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Alert identity | Xác định một alert instance cụ thể thông qua tập labels. | alertname + service + cluster + severity. |
| Fingerprint | Giá trị nhận diện được tạo từ tập labels của alert trong hệ thống cảnh báo. | Hai alert có tập labels khác nhau có fingerprint khác nhau. |
| Grouping key | Tập labels Alertmanager dùng để gom nhiều alert instance vào một notification group. | group_by gồm alertname, service và cluster. |
| Route labels | Labels được dùng để chọn receiver và chính sách định tuyến. | team=checkout, severity=page. |
| Annotation | Nội dung mô tả hoặc liên kết hỗ trợ xử lý, không dùng để xác định alert identity. | Giá trị hiện tại, dashboard URL, runbook URL. |

Một notification group có thể chứa nhiều alert instance. Grouping không làm các alert instance trở thành cùng một danh tính; nó chỉ gom chúng khi gửi notification. Ngược lại, hai alert có cùng grouping key vẫn có thể có fingerprint khác nhau.

Ví dụ, hai replica cùng phát alert:

~~~text
alertname=HighMemory
service=checkout
cluster=prod-a
pod=checkout-7f9d-a1
severity=page

alertname=HighMemory
service=checkout
cluster=prod-a
pod=checkout-7f9d-b2
severity=page
~~~

Đây là hai alert instance vì giá trị pod khác nhau. Nếu Alertmanager group theo alertname, service và cluster, hai instance có thể xuất hiện trong cùng một notification group.

## 2. Vì sao mở rộng replica có thể làm danh tính cảnh báo thay đổi?

Một hệ thống triển khai theo replica thường có các nhãn như instance, pod, container, endpoint hoặc node. Những nhãn này có thể đổi khi:

- Horizontal Pod Autoscaler tăng hoặc giảm số replica.
- Deployment rollout tạo pod mới và kết thúc pod cũ.
- Node bị thay thế hoặc workload được reschedule.
- Container restart và có container ID mới.
- Service discovery thêm hoặc loại target.
- Tên pod có hậu tố hash hoặc ordinal thay đổi theo phiên bản.

Nếu alert rule giữ các labels đó, mỗi replica có thể tạo một alert instance riêng. Điều này phù hợp khi cần sửa từng replica, nhưng không phù hợp nếu hành động thực tế là điều tra một sự cố cấp dịch vụ.

### Ví dụ về alert churn khi scale

Giả sử service checkout đang có ba replica. Rule cảnh báo memory cao giữ nhãn pod:

~~~promql
container_memory_working_set_bytes{container="checkout"}
/
container_spec_memory_limit_bytes{container="checkout"}
> 0.9
~~~

Nếu cả ba pod vượt ngưỡng, rule có thể tạo ba alert instance. Khi autoscaler tăng lên sáu replica, ba pod mới có thể tạo thêm các instance. Khi rollout thay pod cũ, tập labels thay đổi và các alert instance cũ có thể resolved trong khi instance mới được tạo.

Nếu nguyên nhân là một cấu hình làm mọi replica tiêu thụ bộ nhớ quá cao, đội trực có thể nhận nhiều thông báo cho cùng một vấn đề. Nếu mục tiêu là bảo vệ toàn bộ checkout, một cảnh báo tổng hợp theo service và cluster có thể phù hợp hơn.

Tuy nhiên, nếu chỉ một pod bị memory leak, cảnh báo cấp replica giúp tìm đúng workload. Một thiết kế tốt có thể duy trì cả hai góc nhìn: cảnh báo cấp service cho tác động tổng thể và cảnh báo cấp instance để chẩn đoán, với severity và routing khác nhau.

## 3. Chọn cấp danh tính theo hành động cần thực hiện

Trước khi quyết định giữ hay loại nhãn instance, hãy hỏi: người nhận cần làm gì khi alert firing?

| Đơn vị hành động | Cấp danh tính phù hợp | Labels thường cần giữ |
|---|---|---|
| Khôi phục một dịch vụ | Service-level | service, env, team, severity |
| Điều tra một cluster bị ảnh hưởng | Cluster-level | service, env, cluster, team, severity |
| Xử lý một region | Region-level | service, env, region, team, severity |
| Restart hoặc drain một replica cụ thể | Instance-level | service, env, cluster, instance hoặc pod, severity |
| Sửa một dependency dùng chung | Dependency-level | dependency, env, region hoặc cluster, owner |

Không có một cấp danh tính đúng cho mọi alert. Hãy chọn theo ranh giới hành động, quyền sở hữu và phạm vi tác động.

### Khi nên tạo alert cấp dịch vụ

Alert cấp dịch vụ phù hợp khi:

- SLI hoặc SLO được tính ở cấp dịch vụ.
- Hành động xử lý áp dụng cho toàn bộ service hoặc một cluster.
- Nhiều replica cùng biểu hiện một triệu chứng.
- Số replica có thể thay đổi thường xuyên.
- Người trực cần một tín hiệu duy nhất cho tác động tổng thể.

Ví dụ, tỷ lệ request 5xx theo service và cluster:

~~~promql
sum by (service, cluster) (
  rate(http_requests_total{service="checkout", status=~"5.."}[5m])
)
/
sum by (service, cluster) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Phép tổng hợp loại bỏ labels instance hoặc pod khỏi kết quả, nhưng vẫn giữ service và cluster. Khi số replica thay đổi, alert identity vẫn ổn định miễn là service, cluster và các labels khác không đổi.

### Khi nên tạo alert cấp replica

Alert cấp replica phù hợp khi:

- Hành động cần thực hiện trên một pod hoặc instance cụ thể.
- Một replica lỗi có thể bị che bởi các replica khỏe mạnh.
- Sự cố chỉ ảnh hưởng một phần traffic hoặc một workload.
- Cần tìm instance có memory leak, crash loop hoặc queue consumer bị treo.

Ví dụ cảnh báo riêng cho pod có memory usage cao:

~~~promql
(
  container_memory_working_set_bytes{container="checkout"}
  /
  container_spec_memory_limit_bytes{container="checkout"}
) > 0.9
~~~

Ở đây nhãn pod hoặc instance được giữ lại để người trực xác định đúng replica. Cần lọc container không có memory limit, container pause và các series không thuộc workload cần giám sát.

Một lựa chọn khác là tạo alert cấp service để page và alert cấp pod ở mức ticket hoặc chỉ hiển thị dashboard. Cách kết hợp này giúp vừa phát hiện tác động tổng thể vừa giữ khả năng chẩn đoán chi tiết.

## 4. Dùng aggregation để ổn định danh tính khi scale

Aggregation là cách phổ biến để tạo kết quả ở cấp service hoặc cluster thay vì từng replica.

Giả sử metric request counter có labels service, cluster, pod và status. Truy vấn tổng hợp tỷ lệ lỗi:

~~~promql
(
  sum by (service, cluster) (
    rate(http_requests_total{service="checkout", status=~"5.."}[5m])
  )
  /
  sum by (service, cluster) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) > 0.02
~~~

Các điểm cần chú ý:

1. Tính rate trên từng counter series trước khi tổng hợp để xử lý reset của từng replica.
2. Tổng hợp cả tử số và mẫu số theo cùng labels.
3. Giữ service và cluster vì đây là cấp cần hành động.
4. Loại bỏ pod và instance khỏi kết quả vì chúng không phải đơn vị identity của alert này.
5. Kiểm tra traffic thấp và mẫu số bằng 0; không có kết quả không đồng nghĩa tỷ lệ lỗi bằng 0.

### Không aggregation quá sớm

Nếu bỏ tất cả labels:

~~~promql
sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

truy vấn chỉ trả về một tỷ lệ cho toàn bộ phạm vi được chọn. Nếu checkout chạy trên nhiều cluster hoặc region, lỗi ở một cluster nhỏ có thể bị che bởi traffic bình thường ở cluster khác.

Hãy giữ lại mọi chiều có ý nghĩa đối với routing, phạm vi ảnh hưởng hoặc quyết định khôi phục. Danh tính ổn định không đồng nghĩa với danh tính quá rộng.

### Dùng recording rule để chuẩn hóa cấp tổng hợp

Nếu nhiều alert cùng cần tốc độ request theo service và cluster, có thể tạo recording rule:

~~~yaml
groups:
  - name: checkout-recording
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service, cluster) (
            rate(http_requests_total{service="checkout"}[5m])
          )
~~~

Recording rule tạo series mới với labels đã chuẩn hóa. Các alert dùng series này sẽ ít phụ thuộc vào labels pod thay đổi theo autoscaling. Chỉ tạo recording rule khi phép tính được tái sử dụng hoặc có lợi ích vận hành rõ; nó vẫn tiêu thụ tài nguyên và cần được kiểm tra freshness.

## 5. Tránh đưa giá trị động vào labels của alert

Alert labels dùng để nhận diện, route, group và inhibition. Nếu đưa giá trị thay đổi liên tục vào labels, alert identity cũng thay đổi liên tục.

Ví dụ không nên dùng:

~~~yaml
labels:
  service: checkout
  severity: page
  current_error_ratio: '{{ $value }}'
  observed_at: '{{ $labels.pod }}-{{ $value }}'
~~~

Giá trị $value có thể thay đổi ở mỗi lần đánh giá. Nếu nó nằm trong labels, tập labels có thể thay đổi và tạo fingerprint mới. Điều này làm alert churn, trạng thái pending có thể bị khởi tạo lại và notification có thể lặp.

Hãy đặt thông tin thay đổi vào annotations:

~~~yaml
labels:
  service: checkout
  team: checkout
  env: production
  severity: page
annotations:
  summary: "Tỷ lệ lỗi checkout vượt ngưỡng"
  description: "Error ratio hiện tại là {{ $value }}."
  runbook_url: "https://runbooks.example.internal/checkout/high-error-ratio"
~~~

Annotations cung cấp ngữ cảnh cho người nhận mà không làm thay đổi identity của alert instance. Nội dung annotation có thể cập nhật theo lần đánh giá mà alert vẫn giữ cùng danh tính.

Các giá trị thường nên để trong annotations:

- Giá trị đo hiện tại như CPU, memory, latency hoặc error ratio.
- Ngưỡng thực tế và độ lệch so với ngưỡng.
- Timestamp, thời lượng hoặc số lượng mẫu.
- URL dashboard, query và runbook.
- Thông tin chẩn đoán thay đổi theo từng lần đánh giá.

Các labels nên ổn định:

- service, team, env.
- cluster, region hoặc workload tier khi chúng là ranh giới xử lý.
- severity và alert class.
- dependency hoặc component có tập giá trị hữu hạn.

## 6. Phân biệt label từ expression và label do rule thêm

Kết quả PromQL mang theo labels từ các series đầu vào. Khi alert rule đánh giá biểu thức, labels của kết quả góp phần tạo identity. Rule có thể bổ sung hoặc ghi đè labels bằng cấu hình labels.

Ví dụ, nếu biểu thức trả về series theo service, cluster và pod, rồi rule chỉ thêm severity, alert vẫn có pod trong danh tính. Muốn alert cấp service, cần aggregation loại pod khỏi kết quả trước khi alert rule tạo instance.

~~~promql
sum by (service, cluster) (
  rate(http_requests_total{service="checkout", status=~"5.."}[5m])
)
~~~

Không thể chỉ thêm labels service hoặc team trong rule để tự động xóa pod, instance hoặc các nhãn khác đã có từ biểu thức. Hãy điều chỉnh kết quả PromQL bằng by() hoặc without() có chủ đích.

### Cẩn thận với without()

Ví dụ:

~~~promql
sum without (pod, instance, container) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

without() giữ lại mọi labels khác ngoài các nhãn được liệt kê. Cách này có thể tiện khi schema ổn định, nhưng nếu instrumentation bổ sung một label mới, kết quả grouping có thể thay đổi ngoài dự kiến. by() thường rõ ràng hơn khi cần danh tính chính xác với một tập labels đã định.

Chọn by() hay without() theo quy ước labels của tổ chức. Điều quan trọng là đọc kết quả thực tế và xác nhận tập labels cuối cùng.

## 7. Identity, grouping, deduplication và inhibition phối hợp thế nào?

Các cơ chế này giải quyết những vấn đề khác nhau:

- **Identity:** xác định một alert instance.
- **Grouping:** gom các alert instance liên quan vào một notification group.
- **Deduplication:** tránh gửi lại notification giống nhau khi group và trạng thái chưa thay đổi theo chính sách.
- **Inhibition:** ức chế notification của alert mức thấp khi alert nguồn có mức cao hơn và các nhãn tương ứng khớp.
- **Silence:** tạm ngừng notification khớp matcher trong một khoảng thời gian.

Ví dụ, mỗi pod checkout tạo một alert HighMemory. Alertmanager có thể group theo alertname, service và cluster:

~~~yaml
route:
  receiver: checkout-oncall
  group_by: ['alertname', 'service', 'cluster']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Các alert instance khác nhau theo pod vẫn được gom vào cùng group nếu các labels trong group_by giống nhau. Notification có thể liệt kê các instance trong group, tùy template và receiver.

Nếu muốn một alert instance duy nhất cho toàn dịch vụ, cần aggregation trong PromQL để loại pod khỏi labels. Grouping không thay thế bước đó.

### Ví dụ inhibition theo cùng phạm vi

Giả sử alert CheckoutUnavailable mức page đã xác nhận toàn cluster không thể phục vụ. Các alert mức ticket về từng pod trong cùng cluster có thể được ức chế để giảm notification trùng:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="CheckoutUnavailable"
      - severity="page"
    target_matchers:
      - service="checkout"
      - severity="ticket"
    equal: ['env', 'cluster']
~~~

Quy tắc cần được điều chỉnh theo phiên bản Alertmanager và labels thực tế. Nếu equal không bao gồm cluster, alert nguồn ở một cluster có thể ức chế cảnh báo đích ở cluster khác. Hãy bảo đảm inhibition chỉ áp dụng cho cùng phạm vi ảnh hưởng.

## 8. Chọn labels ổn định cho từng cấp alert

Một bộ labels có thể được chuẩn hóa theo các cấp:

| Cấp | Labels ví dụ | Khi dùng |
|---|---|---|
| Service | service, team, env, severity | SLO hoặc triệu chứng cấp dịch vụ. |
| Cluster | service, cluster, team, env, severity | Sự cố giới hạn trong một cluster. |
| Region | service, region, team, env, severity | Phân vùng theo khu vực triển khai. |
| Instance | service, cluster, instance, pod, team, severity | Hành động trực tiếp trên một replica. |
| Dependency | dependency, env, region, owner, severity | Sự cố ở database, queue hoặc API bên ngoài. |

Không nên thêm tất cả labels vào mọi alert. Chỉ giữ các nhãn cần thiết để định danh, định tuyến, nhóm hoặc điều tra. Labels có cardinality cao có thể tạo quá nhiều alert instance và tăng tải Alertmanager.

Tên labels cũng cần thống nhất. Ví dụ, nếu một nhóm rule dùng env còn nhóm khác dùng environment, route và inhibition có thể không khớp như mong muốn. Hãy có quy ước tên và tập giá trị dùng chung.

## 9. Ví dụ thiết kế hai mức cảnh báo cho checkout

Giả sử checkout có thể tăng từ 3 lên 20 replica. Đội trực cần một page khi tỷ lệ lỗi toàn dịch vụ vượt ngưỡng, đồng thời đội nền tảng cần biết pod nào có memory usage bất thường.

### Alert cấp dịch vụ

~~~yaml
groups:
  - name: checkout-service-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            sum by (service, cluster) (
              rate(http_requests_total{service="checkout", status=~"5.."}[5m])
            )
            /
            sum by (service, cluster) (
              rate(http_requests_total{service="checkout"}[5m])
            )
          ) > 0.02
        for: 5m
        labels:
          service: checkout
          team: checkout
          env: production
          severity: page
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt 2%"
          description: "Error ratio hiện tại là {{ $value }} tại cluster {{ $labels.cluster }}."
          runbook_url: "https://runbooks.example.internal/checkout/high-error-ratio"
~~~

Biểu thức tổng hợp theo service và cluster nên số replica tăng không làm số alert instance cấp dịch vụ tăng theo pod. Nếu có nhiều cluster, mỗi cluster vẫn có một alert riêng để giữ phạm vi xử lý.

### Alert cấp replica

~~~yaml
groups:
  - name: checkout-replica-alerts
    rules:
      - alert: CheckoutReplicaMemoryHigh
        expr: |
          (
            container_memory_working_set_bytes{container="checkout"}
            /
            container_spec_memory_limit_bytes{container="checkout"}
          ) > 0.9
        for: 10m
        labels:
          service: checkout
          team: platform
          env: production
          severity: ticket
        annotations:
          summary: "Replica checkout sử dụng bộ nhớ cao"
          description: "Pod {{ $labels.pod }} đang dùng {{ $value }} lần giới hạn bộ nhớ."
          runbook_url: "https://runbooks.example.internal/platform/container-memory"
~~~

Alert này giữ nhãn pod vì người xử lý cần xác định replica cụ thể. Có thể group các alert theo service và cluster để giảm số notification, nhưng nội dung group vẫn cần cho biết pod nào bị ảnh hưởng. Trong triển khai thực tế, cần lọc container không có memory limit, xác minh labels pod/container và chọn receiver phù hợp.

Hai alert có cùng service nhưng khác severity và team. Chúng phục vụ hai hành động khác nhau nên có thể giữ danh tính riêng. Nếu alert cấp dịch vụ firing đồng thời với nhiều alert pod, grouping và inhibition có thể giúp đội trực tránh nhận quá nhiều thông báo trùng.

## 10. Kiểm thử khi replica thay đổi

Kiểm thử danh tính cần mô phỏng cả scale và vòng đời workload, không chỉ kiểm tra rule khi số replica cố định.

| Tình huống | Kết quả mong đợi |
|---|---|
| Tăng replica từ 3 lên 10, SLI vẫn bình thường | Alert cấp service không tạo thêm instance chỉ vì số pod tăng. |
| Giảm replica từ 10 xuống 3 | Alert cấp service giữ identity nếu service, cluster và điều kiện không đổi. |
| Rollout thay toàn bộ pod | Alert cấp service không churn theo pod name; alert cấp replica cũ resolve và alert mới được tạo khi điều kiện vẫn đúng. |
| Một pod bị memory leak | Alert cấp replica giữ pod/instance để xác định đúng đối tượng xử lý. |
| Nhiều pod cùng gặp lỗi | Grouping tạo notification phù hợp; alert instance vẫn được phân biệt theo labels. |
| Một cluster lỗi, cluster khác khỏe | Alert cấp cluster giữ đúng cluster; không gộp mất phạm vi. |
| Giá trị error ratio thay đổi liên tục | Identity không đổi nếu giá trị chỉ nằm trong annotation. |
| Team hoặc severity thay đổi | Xác nhận đây là thay đổi identity có chủ đích và route mới đúng. |
| Pod bị thay thế khi alert đang pending | Xác nhận hành vi pending/resolved theo identity mới và đánh giá có cần alert cấp service hay không. |

### Cách kiểm tra thực tế

1. Ghi lại tập labels của alert khi có 3 replica.
2. Tăng replica và kiểm tra alert instance cùng fingerprint.
3. Rollout để pod name thay đổi, rồi quan sát instance cũ resolved và instance mới xuất hiện.
4. So sánh alert cấp service với alert cấp replica.
5. Kiểm tra Alertmanager group_by, receiver và nội dung notification.
6. Kiểm tra route và inhibition ở cùng service, cluster và environment.
7. Xác nhận alert không bị lặp chỉ vì annotation cập nhật.

Có thể xem trạng thái alert trong giao diện Prometheus và Alertmanager hoặc truy vấn API phù hợp với phiên bản triển khai. Hãy lưu lại labels đầy đủ của từng instance để so sánh; chỉ nhìn tên alert trên notification có thể không cho thấy label nào đã làm identity thay đổi.

## 11. Những lỗi thiết kế thường gặp

- Giữ pod hoặc container ID trong alert cấp dịch vụ dù hành động cần làm ở cấp service.
- Xóa tất cả labels để có một alert duy nhất, khiến mất region hoặc cluster cần xử lý.
- Đưa $value, timestamp hoặc URL động vào labels làm identity thay đổi liên tục.
- Cho rằng Alertmanager grouping sẽ hợp nhất identity của các alert instance.
- Dùng cùng một severity và receiver cho alert cấp service lẫn alert cấp replica dù hành động khác nhau.
- Tổng hợp counter trước rate, làm sai kết quả khi replica reset.
- Group inhibition thiếu cluster hoặc region, khiến sự cố ở nơi này ức chế cảnh báo ở nơi khác.
- Dùng labels không nhất quán giữa các rule khiến route và inhibition không khớp.
- Tạo quá nhiều alert instance theo pod trong khi không có người xử lý từng instance.
- Chỉ kiểm thử ở số replica cố định và bỏ qua autoscaling, rollout hoặc reschedule.

## 12. Checklist trước khi đưa alert vào production

- [ ] Đã xác định hành động cần thực hiện ở cấp service, cluster, region hay instance.
- [ ] Alert identity có tập labels ổn định và hữu hạn.
- [ ] Pod/instance chỉ được giữ khi người nhận cần xử lý đúng replica.
- [ ] Alert cấp dịch vụ dùng aggregation loại bỏ nhãn replica không cần thiết.
- [ ] Các chiều cluster/region cần cho phạm vi tác động vẫn được giữ.
- [ ] Tử số và mẫu số được tổng hợp cùng labels và cùng phạm vi.
- [ ] Counter được rate trước khi aggregation.
- [ ] Giá trị động nằm trong annotations thay vì labels.
- [ ] Labels service, team, env và severity thống nhất giữa các rule.
- [ ] Grouping key phản ánh notification group mong muốn.
- [ ] Inhibition có điều kiện equal đủ hẹp để không che sự cố độc lập.
- [ ] Đã kiểm thử scale up, scale down, rollout và thay thế replica.
- [ ] Đã kiểm tra fingerprint/labels, trạng thái pending, firing và resolved.
- [ ] Notification có thông tin đủ để hành động và liên kết runbook phù hợp.

## Kết luận

Danh tính alert được quyết định bởi tập labels, còn grouping của Alertmanager quyết định các alert instance nào được gửi chung trong một notification. Khi dịch vụ mở rộng hoặc thay thế replica, hãy chọn cấp danh tính theo hành động cần thực hiện. Dùng aggregation để tạo alert cấp service hoặc cluster, giữ pod/instance cho cảnh báo cần xử lý từng replica và đặt giá trị thay đổi vào annotations. Kiểm thử autoscaling và rollout giúp bảo đảm cảnh báo không churn ngoài ý muốn mà vẫn giữ đúng phạm vi sự cố và thông tin cần cho đội trực.
