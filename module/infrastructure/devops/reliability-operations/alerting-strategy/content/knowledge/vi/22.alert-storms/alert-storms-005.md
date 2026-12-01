# Tránh bùng nổ trường hợp cảnh báo do thay đổi nhãn

Trong DEVOPS_ALERTING_STRATEGY, một cảnh báo chỉ hữu ích khi nó giữ được danh tính ổn định, thể hiện đúng phạm vi ảnh hưởng và có thể được gom nhóm, định tuyến tới đội chịu trách nhiệm. Nhãn (label) quyết định danh tính của một alert instance. Khi một nhãn thay đổi liên tục hoặc nhận giá trị có cardinality cao, cùng một vấn đề có thể xuất hiện thành hàng trăm hoặc hàng nghìn alert instance riêng biệt. Người trực nhận nhiều thông báo trùng lặp, grouping khó gom, inhibition có thể không khớp và quá trình xác nhận sự cố trở nên chậm hơn.

Bài học này giải thích vì sao thay đổi nhãn làm tăng số trường hợp cảnh báo, cách phân biệt cardinality của metric với cardinality của alert, cách thiết kế nhãn ổn định, cách dùng grouping và inhibition đúng mục đích, và cách kiểm soát thay đổi nhãn trong quá trình triển khai.

## 1. Alert instance được nhận diện bằng nhãn

Trong Prometheus, một biểu thức cảnh báo trả về một vector gồm các chuỗi kết quả. Mỗi chuỗi kết quả tạo ra một alert instance; danh tính của instance được xác định bởi tên cảnh báo và toàn bộ tập nhãn gắn với nó sau khi áp dụng nhãn từ rule. Khi một giá trị nhãn thay đổi, tập nhãn thay đổi và Prometheus xem đó là một instance khác.

Ví dụ, cùng cảnh báo ServiceHighErrorRate có thể tạo ra các instance:

| alertname | cluster | service | pod | Kết quả |
|---|---|---|---|---|
| ServiceHighErrorRate | prod-a | checkout | checkout-7d8f-a1 | Instance A |
| ServiceHighErrorRate | prod-a | checkout | checkout-7d8f-b2 | Instance B |
| ServiceHighErrorRate | prod-a | checkout | checkout-91bc-c3 | Instance C |

Nếu Pod được tạo lại sau rollout, tên Pod thường thay đổi. Cùng một lỗi ở dịch vụ checkout có thể chuyển từ một tập nhãn sang tập nhãn mới. Instance cũ được resolve khi không còn được trả về; instance mới bắt đầu trạng thái pending hoặc firing theo điều kiện rule. Khi thay đổi diễn ra liên tục, người trực có thể thấy chuỗi resolve/firing hoặc nhiều thông báo cho cùng một nguyên nhân.

Các nhãn thường gặp như service, cluster, environment, severity và team có miền giá trị được kiểm soát. Những nhãn như request_id, trace_id, user_id, timestamp, chuỗi lỗi tự do, container ID hoặc giá trị metric thay đổi liên tục có thể tạo ra số lượng tập nhãn gần như không giới hạn.

### 1.1. Phân biệt hai loại cardinality

- **Cardinality của time series:** một metric name kết hợp với các giá trị nhãn tạo thành một time series. Thêm nhãn có nhiều giá trị làm tăng số series trong TSDB, tăng bộ nhớ, chi phí ingest và công việc truy vấn.
- **Cardinality của alert:** mỗi tập nhãn duy nhất do alert rule tạo ra có thể trở thành một alert instance. Nhãn động làm tăng số instance, ngay cả khi các instance cùng đại diện cho một sự cố ở cấp dịch vụ.

Hai loại cardinality có liên quan nhưng không đồng nhất. Một metric có nhiều series chưa chắc tạo nhiều alert nếu biểu thức được tổng hợp về cấp dịch vụ. Ngược lại, một biểu thức trả về một series cho mỗi Pod có thể tạo nhiều alert instance dù số series tổng thể vẫn nằm trong giới hạn của hệ thống.

group_by của Alertmanager chỉ gom các alert instance thành notification group để gửi thông báo. Nó không làm giảm số time series trong Prometheus, không xóa các alert instance đang hoạt động và không sửa danh tính của chúng. Cần xử lý nhãn và biểu thức ở nguồn; grouping là lớp kiểm soát cách thông báo được trình bày.

## 2. Vì sao thay đổi nhãn tạo ra bão cảnh báo

Một số mẫu thay đổi nhãn dễ gây bùng nổ:

| Nguồn thay đổi | Ví dụ nhãn không ổn định | Hậu quả |
|---|---|---|
| Pod và container | pod, pod_uid, container_id | Mỗi lần rollout hoặc reschedule có thể tạo tập nhãn mới. |
| Phiên bản triển khai | git_sha, image_digest, pod_template_hash | Mỗi build có thể làm alert identity đổi dù lỗi dịch vụ vẫn vậy. |
| Request và trace | request_id, trace_id, span_id | Mỗi request hoặc trace có thể tạo một instance riêng. |
| Người dùng và phiên | user_id, session_id, account_id | Tạo số lượng nhãn rất lớn và có nguy cơ lộ dữ liệu nhạy cảm. |
| Thời gian và giá trị | timestamp, now, observed_value, {{ $value }} | Giá trị đổi theo lần đánh giá khiến instance liên tục được tạo mới. |
| Dữ liệu tự do | URL đầy đủ, exception text, error message | Mỗi chuỗi khác nhau tạo một tập nhãn khác nhau. |

Một lỗi cấu hình điển hình là đưa giá trị đo được vào labels:

~~~yaml
groups:
  - name: checkout
    rules:
      - alert: ServiceLatencyHigh
        expr: service_request_duration_seconds_p99 > 1
        for: 5m
        labels:
          severity: page
          service: checkout
          observed_value: '{{ $value }}'
~~~

Nếu observed_value thay đổi ở mỗi lần đánh giá, tập nhãn của alert cũng thay đổi. Trạng thái for: 5m được theo dõi theo danh tính alert; khi danh tính liên tục đổi, bộ đếm pending có thể bị khởi động lại và cảnh báo có thể không bao giờ đạt firing như mong đợi. Ngay cả khi alert đã firing, thay đổi nhãn vẫn có thể tạo instance mới và gây thông báo lặp.

Giá trị đo được, thời gian quan sát và thông tin chẩn đoán nên nằm trong annotations, vì annotations mô tả alert mà không tham gia định danh instance hoặc khóa grouping. Ví dụ:

~~~yaml
labels:
  severity: page
  service: checkout
  team: commerce
annotations:
  summary: "Độ trễ checkout vượt ngưỡng"
  description: "p99 hiện tại là {{ $value }} giây."
  runbook_url: "https://runbooks.example.invalid/checkout/latency"
~~~

URL trong ví dụ là địa chỉ minh họa; thay bằng runbook thực tế của tổ chức. Không đưa thông tin cá nhân, token, nội dung request hoặc dữ liệu bí mật vào cả labels lẫn annotations.

## 3. Thiết kế bộ nhãn ổn định

Một bộ nhãn tốt giúp định danh đúng dịch vụ, môi trường, phạm vi lỗi và đội sở hữu. Mỗi nhãn nên có miền giá trị hữu hạn, ý nghĩa rõ ràng và quy tắc đặt tên thống nhất.

| Nhãn | Mục đích | Nguyên tắc |
|---|---|---|
| alertname | Loại điều kiện đang vi phạm | Tên cố định, mô tả triệu chứng hoặc điều kiện. |
| service | Dịch vụ chịu ảnh hưởng | Dùng tên service ổn định, không dùng tên Pod hoặc request. |
| team | Đội chịu trách nhiệm | Giá trị theo danh mục đội đã thống nhất. |
| environment | Môi trường | Dùng các giá trị hữu hạn như production, staging. |
| cluster | Cụm hạ tầng | Dùng định danh cluster ổn định qua vòng đời vận hành. |
| region | Vùng triển khai | Dùng mã vùng có kiểm soát. |
| namespace | Ranh giới triển khai Kubernetes | Dùng khi namespace là phạm vi vận hành có ý nghĩa. |
| severity | Mức độ và chính sách định tuyến | Dùng tập giá trị cố định như page, ticket, warning. |
| component | Thành phần logic | Dùng tên hữu hạn như api, worker, database-client. |

Không phải alert nào cũng cần toàn bộ nhãn trên. Chỉ giữ nhãn thực sự cần cho định tuyến, grouping, inhibition hoặc phân biệt phạm vi ảnh hưởng. Một schema nhỏ, thống nhất thường dễ vận hành hơn một bộ nhãn lớn được sao chép từ mọi metadata của nền tảng.

### 3.1. Đưa chi tiết biến động vào đúng chỗ

- Đưa giá trị động như $value, thời gian, trace ID, request ID và chuỗi lỗi vào annotations hoặc liên kết tới dashboard/log/tracing.
- Dùng service, cluster, environment và team để định danh alert ở cấp dịch vụ.
- Nếu cần điều tra theo Pod, cung cấp dashboard truy vấn các Pod lỗi hoặc tạo một cảnh báo chẩn đoán riêng có chủ đích, mức severity thấp và grouping phù hợp.
- Không sao chép toàn bộ Kubernetes Pod labels vào metric hoặc alert labels. Chỉ chọn metadata có ý nghĩa vận hành và ổn định.
- Chuẩn hóa URL thành route template như /orders/{order_id} thay vì lưu đường dẫn thực tế chứa ID.
- Chuẩn hóa lỗi thành loại lỗi hữu hạn như timeout, dependency_unavailable, validation_error; giữ stack trace hoặc thông báo chi tiết trong log.

Nhãn pod hoặc instance không phải lúc nào cũng sai. Với cảnh báo node down hoặc target không thể scrape, định danh từng target có thể là thông tin cần thiết. Vấn đề xuất hiện khi nhãn cấp instance được gắn vào mọi cảnh báo dịch vụ dù người trực chỉ cần một cảnh báo đại diện cho toàn dịch vụ. Hãy chọn cấp độ alert theo hành động mà người nhận cần thực hiện.

### 3.2. Tổng hợp biểu thức về cấp dịch vụ

Nếu mục tiêu là cảnh báo tỷ lệ lỗi của một dịch vụ, tổng hợp các request theo những chiều ổn định trước khi tính tỷ lệ. Ví dụ khái niệm:

~~~promql
sum by (cluster, environment, namespace, service) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
clamp_min(
  sum by (cluster, environment, namespace, service) (
    rate(http_requests_total[5m])
  ),
  0.001
)
> 0.02
~~~

Biểu thức tạo kết quả theo cluster, environment, namespace và service; các chiều như Pod, instance, request ID không còn trong vector kết quả. Điều này tạo một alert instance cho mỗi dịch vụ/phạm vi ổn định thỏa điều kiện, thay vì một instance cho từng Pod. Tên metric và nhãn status là ví dụ; phải điều chỉnh theo instrumentation thực tế. Ngưỡng 2% và cửa sổ 5 phút chỉ để minh họa, không phải ngưỡng dùng chung.

Nếu dịch vụ có lưu lượng thấp, bổ sung điều kiện lưu lượng tối thiểu hoặc dùng cách đánh giá SLO phù hợp để tránh tỷ lệ lỗi bị chi phối bởi một vài request. Không dùng clamp_min như một cách thay thế việc hiểu mẫu số hoặc thiết kế điều kiện dữ liệu tối thiểu.

### 3.3. Cảnh báo theo Pod khi thực sự cần

Có những vấn đề chỉ có thể xử lý ở cấp Pod, chẳng hạn một Pod crash loop hoặc một node mất kết nối. Khi đó giữ nhãn pod hoặc instance là hợp lý, nhưng cần:

- Chỉ tạo alert cho điều kiện mà đội trực có thể hành động ở cấp đó.
- Đặt for phù hợp để tránh cảnh báo khi Pod đang khởi động hoặc rollout bình thường.
- Group các instance theo service/namespace/cluster nếu người nhận cần một notification cho cùng một đợt lỗi.
- Giới hạn route và severity để hàng nghìn Pod lỗi không tạo hàng nghìn trang gọi điện riêng.
- Có cảnh báo cấp dịch vụ riêng để thể hiện ảnh hưởng tới người dùng, không thay thế bằng cảnh báo Pod.

## 4. Nhãn ổn định giúp grouping và inhibition hoạt động

Alertmanager nhận alert labels và dùng chúng để định tuyến, nhóm, deduplicate và áp dụng inhibition. Nếu bộ nhãn không thống nhất giữa các rule, cùng một sự cố có thể bị chia thành nhiều notification group hoặc không được inhibition như dự kiến.

### 4.1. Group theo chiều vận hành

Ví dụ cấu hình:

~~~yaml
route:
  receiver: platform-default
  group_by:
    - alertname
    - cluster
    - environment
    - service
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Với cấu hình này, các alert có cùng alertname, cluster, environment và service được gửi trong cùng notification group. Thông báo có thể chứa nhiều alert instance, giúp người trực nhận ra một sự cố dịch vụ thay vì một thông báo cho từng Pod. Chọn group_by theo cách đội trực xử lý; nếu cần phân biệt tenant hoặc region do phạm vi ảnh hưởng khác nhau, thêm chiều đó một cách có chủ đích.

Không dùng group_by: ['...'] khi mục tiêu là gom các alert có nhãn động, vì dấu ... yêu cầu grouping theo toàn bộ labels và có thể tạo một group riêng cho từng tập nhãn. Ngược lại, group quá rộng có thể trộn các sự cố độc lập vào một thông báo. Cần thử bằng dữ liệu đại diện.

group_wait, group_interval và repeat_interval điều chỉnh thời điểm gửi notification; chúng không giảm số alert instance. Tăng group_wait có thể cho thêm thời gian gom alert liên quan, nhưng cũng làm chậm thông báo đầu tiên. Chọn thời gian theo mức severity và độ khẩn cấp.

### 4.2. Inhibition dựa trên nhãn chung ổn định

Inhibition cho phép một alert nguyên nhân gốc làm im một số alert thứ cấp trong cùng phạm vi. Các nhãn trong equal phải giống nhau giữa source và target. Ví dụ:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="ClusterControlPlaneUnavailable"
      - severity="page"
    target_matchers:
      - alertname=~"NodeNotReady|PodSchedulingFailure"
    equal:
      - cluster
      - environment
~~~

Rule minh họa cho phép cảnh báo control plane ở mức page làm im một số cảnh báo node hoặc scheduling trong cùng cluster và environment. Cần xác minh quan hệ nguyên nhân thực tế trước khi dùng. Không thêm nhãn biến động như pod_uid vào equal, vì source và target có thể không có cùng giá trị; inhibition khi đó không khớp. Cũng không inhibition cảnh báo ảnh hưởng người dùng chỉ vì một cảnh báo hạ tầng đang firing.

Khi xây inhibition, kiểm tra cả trường hợp source alert không tồn tại, target độc lập, nhãn equal bị thiếu và source/target có nhiều instance. Mục tiêu là giảm cảnh báo thứ cấp có quan hệ nguyên nhân rõ ràng, không làm mất tín hiệu quan trọng.

## 5. Tránh label churn trong Prometheus và Kubernetes

Label churn là hiện tượng tập nhãn của metric hoặc alert thay đổi liên tục theo vòng đời workload hoặc theo từng sự kiện. Nó có thể đến từ code instrumentation, cấu hình scrape, relabeling, template của alert rule hoặc metadata Kubernetes.

### 5.1. Instrumentation của ứng dụng

- Không gắn user ID, order ID, session ID, request ID, trace ID hoặc địa chỉ IP người dùng vào metric label.
- Dùng route template thay vì URL thực tế; dùng mã trạng thái hoặc nhóm lỗi hữu hạn thay vì chuỗi lỗi.
- Dùng tên operation hoặc dependency đã chuẩn hóa thay cho tên truy vấn, câu SQL hoặc URL động.
- Giới hạn các nhãn có miền giá trị lớn và thống kê số giá trị thực tế theo thời gian.
- Giữ dữ liệu chi tiết ở log/tracing có sampling, retention và kiểm soát truy cập phù hợp.

### 5.2. Metadata Kubernetes

Các giá trị sau thường thay đổi theo rollout hoặc tái tạo Pod:

- pod, pod_uid, container_id.
- pod_template_hash hoặc label revision.
- Image digest, build SHA hoặc phiên bản phát hành.
- Node name nếu workload thường xuyên được reschedule.

Không tự động đưa tất cả metadata này vào alert labels. Nếu cần biết phiên bản gây lỗi, thêm thông tin phiên bản vào annotation, dashboard hoặc log. Nếu cần phân tích sự cố theo node, tạo cảnh báo node riêng thay vì gắn node vào mọi alert cấp dịch vụ.

### 5.3. Relabeling và recording rules

Có thể dùng scrape relabeling hoặc metric relabeling để kiểm soát nhãn và metric được ingest, nhưng phải hiểu tác động trước khi xóa nhãn. Xóa một nhãn phân biệt các nguồn dữ liệu có thể làm nhiều series khác nhau va chạm vào cùng một label set; Prometheus không tự cộng các mẫu đó lại. Hãy ưu tiên sửa instrumentation, loại bỏ metric không cần thiết hoặc tạo recording rule tổng hợp có chủ đích.

Ví dụ recording rule:

~~~yaml
groups:
  - name: service-aggregates
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (cluster, environment, namespace, service) (
            rate(http_requests_total[5m])
          )
~~~

Recording rule giữ lại các chiều có ý nghĩa vận hành và tổng hợp các chiều chi tiết hơn. Kiểm tra rằng các series đầu vào có cùng ý nghĩa, cùng đơn vị và cùng phạm vi trước khi cộng. Không gộp các tenant, region hoặc service nếu việc đó làm mất khả năng phát hiện sự cố riêng biệt.

Nếu cần dùng metric_relabel_configs để loại một metric debug hoàn toàn không dùng, có thể lọc metric đó theo tên hoặc nhãn có kiểm soát. Không dùng labeldrop hàng loạt để chữa cardinality mà chưa đánh giá va chạm label set và ý nghĩa dữ liệu.

## 6. Kiểm tra danh tính alert trước và sau thay đổi

Trước khi triển khai rule mới hoặc thay đổi nhãn, hãy kiểm tra các tập nhãn thực tế mà biểu thức tạo ra.

1. Chạy biểu thức trong Prometheus UI hoặc công cụ tương đương với khoảng dữ liệu đại diện.
2. Xem số chuỗi kết quả và các label set khác nhau. Xác nhận mỗi chiều còn lại đều có mục đích vận hành.
3. So sánh kết quả ở các thời điểm rollout, scale, reschedule và thay đổi phiên bản.
4. Kiểm tra alert instance ở trạng thái pending/firing và thông báo thực tế trong Alertmanager.
5. Xác nhận cùng một sự cố không tạo ra một tập nhãn mới chỉ vì giá trị $value, timestamp, Pod UID hoặc build SHA thay đổi.
6. Thử grouping, inhibition, route, silence và repeat notification bằng dữ liệu đại diện trước khi áp dụng production.

Một checklist rà soát nhãn:

| Câu hỏi | Nếu câu trả lời là không |
|---|---|
| Nhãn có miền giá trị hữu hạn và được kiểm soát không? | Đưa giá trị động sang annotation hoặc chuẩn hóa nguồn dữ liệu. |
| Nhãn có cần để định tuyến, grouping hoặc phân biệt phạm vi lỗi không? | Loại khỏi alert identity hoặc tổng hợp biểu thức. |
| Giá trị nhãn có đổi theo mỗi request, lần đánh giá hoặc rollout không? | Không dùng làm alert label cấp dịch vụ. |
| Source và target của inhibition có cùng nhãn equal không? | Sửa schema hoặc phạm vi inhibition, rồi kiểm thử lại. |
| Alertmanager có gom đúng các instance theo hành động của đội trực không? | Điều chỉnh group_by và route. |
| Dashboard vẫn cho phép tìm ra Pod/trace cụ thể không? | Bổ sung truy vấn chẩn đoán hoặc liên kết từ annotation. |

## 7. Theo dõi dấu hiệu bùng nổ

Không chỉ đếm số notification đã gửi. Theo dõi đồng thời số alert instance, số notification group, tốc độ tạo alert mới, số lần resolve/firing, thời gian gửi và lỗi giao nhận.

| Tín hiệu | Ý nghĩa |
|---|---|
| Số alert instance firing theo alertname, service và cluster | Phát hiện một rule bất ngờ tạo nhiều instance. |
| Tốc độ xuất hiện fingerprint mới | Phát hiện label churn khi cùng điều kiện tạo tập nhãn mới liên tục. |
| Tỷ lệ firing/resolve lặp lại | Nhận diện alert identity thay đổi hoặc điều kiện chập chờn. |
| Số notification group và notification gửi ra | Phân biệt bùng nổ instance với bùng nổ thông báo. |
| Alertmanager notification failure | Phát hiện đường truyền thông báo quá tải hoặc lỗi. |
| Prometheus head series và series mới theo thời gian | Nhận diện cardinality của metric tăng bất thường. |
| Thời gian đánh giá rule và lỗi đánh giá | Phát hiện chi phí truy vấn hoặc rule group tăng. |

Tên metric giám sát nội bộ của Prometheus và Alertmanager có thể khác theo phiên bản. Dùng /metrics, tài liệu của phiên bản đang triển khai và dashboard hiện có để xác nhận tên metric, label và đơn vị trước khi tạo rule. Không đưa tên metric chưa xác minh vào cảnh báo production.

Đặt ngưỡng theo baseline của từng cluster và dịch vụ. Một hệ thống có hàng nghìn target có thể có số alert instance bình thường cao hơn hệ thống nhỏ; tín hiệu quan trọng là thay đổi đột ngột, tốc độ tăng, mức phân tán theo rule và ảnh hưởng tới người nhận.

## 8. Quy trình xử lý khi phát hiện label churn

Khi notification tăng bất thường, người trực nên giữ lại bằng chứng trước khi sửa cấu hình:

1. Xác định alertname, service, cluster, route và khoảng thời gian bắt đầu bùng nổ.
2. So sánh các alert instance cùng alertname; tìm nhãn có giá trị thay đổi giữa các instance.
3. Đối chiếu thời điểm thay đổi với release, rollout, autoscaling, thay đổi scrape config hoặc sửa alert rule.
4. Kiểm tra Prometheus expression output để biết instance được tạo từ series nào; kiểm tra Alertmanager để phân biệt instance và notification group.
5. Nếu nhãn động không phục vụ định tuyến hoặc phân biệt hành động, sửa rule để tổng hợp theo chiều ổn định và chuyển chi tiết sang annotation/dashboard.
6. Nếu nhãn động cần cho cảnh báo theo target, điều chỉnh severity, grouping và route để tránh mỗi target tạo một page độc lập không cần thiết.
7. Kiểm thử inhibition và silence sau khi schema nhãn thay đổi; matcher cũ có thể không còn khớp.
8. Triển khai theo từng nhóm rule hoặc cluster, theo dõi số instance, group và notification trước khi mở rộng.
9. Ghi nhận nguyên nhân, nhãn gây churn, số lượng trước/sau và cách ngăn tái diễn.

Không xóa alert hoặc silence hàng loạt để che triệu chứng. Silence chỉ là biện pháp tạm thời có phạm vi và thời hạn; cần sửa nguyên nhân ở instrumentation, biểu thức hoặc schema nhãn.

## 9. Kiểm soát thay đổi nhãn trong quy trình triển khai

Mỗi thay đổi metric hoặc alert rule nên được review như thay đổi schema:

- Ghi rõ nhãn mới, nhãn bị xóa, kiểu dữ liệu và miền giá trị dự kiến.
- Ước tính số giá trị có thể có và số series/alert instance mới trong tải cực đại.
- Xác định nhãn có ảnh hưởng tới fingerprint, route, group_by, inhibition hoặc silence matcher hay không.
- Chạy kiểm thử rule và kiểm tra kết quả vector; so sánh label set trước/sau.
- Thử trong staging hoặc một cluster canary, theo dõi notification và trạng thái alert trong thời gian đủ dài.
- Chuẩn bị rollback rule hoặc cấu hình relabeling và người chịu trách nhiệm.
- Sau rollout, xác nhận alert cũ resolve đúng, alert mới firing đúng và không có khoảng trống giám sát.

Nếu cần đổi schema nhãn, cân nhắc giai đoạn chuyển tiếp. Có thể cập nhật matcher, route và inhibition tương thích trước; sau đó mới chuyển rule sang nhãn mới. Không duy trì hai rule giống nhau quá lâu nếu chúng cùng page cho một sự cố, vì điều đó cũng tạo trùng lặp.

## 10. Ví dụ: rollout tạo ra hàng trăm alert instance

Một dịch vụ triển khai phiên bản mới. Alert ServiceHighErrorRate vốn tổng hợp theo service và cluster được sửa để thêm nhãn pod nhằm giúp người trực tìm nhanh instance lỗi. Trong đợt rollout, mỗi Pod mới có tên và UID khác. Tỷ lệ lỗi tăng trong toàn dịch vụ, nhưng Prometheus tạo một alert instance cho mỗi Pod có lỗi. Alertmanager đang group theo alertname, cluster, service, vì vậy các instance có thể được gom vào một notification group; số alert instance vẫn tăng, và các route khác hoặc group_by bao gồm Pod có thể tạo nhiều notification riêng.

Đội trực nhận thấy nhiều alert cùng chỉ tới checkout, cùng cửa sổ thời gian và cùng nguyên nhân release. Họ kiểm tra vector của rule, thấy nhãn pod làm danh tính từng instance khác nhau. Đội sửa cảnh báo cấp dịch vụ để tổng hợp theo service, cluster và environment; thông tin Pod lỗi được truy vấn qua dashboard và log. Cảnh báo PodCrashLooping riêng vẫn giữ nhãn Pod vì người trực cần xác định target cụ thể, nhưng được group theo cluster và namespace với severity phù hợp.

Sau thay đổi, đội kiểm thử một rollout canary, xác nhận số alert instance cấp dịch vụ giảm về một instance cho mỗi phạm vi ổn định, notification group phản ánh đúng sự cố và cảnh báo Pod vẫn có đủ chi tiết chẩn đoán. Họ cũng kiểm tra inhibition để bảo đảm cảnh báo phụ thuộc được làm im đúng phạm vi, còn cảnh báo SLO không bị che.

## 11. Luồng quyết định và checklist

~~~mermaid
flowchart TD
    A[Alert instances tăng bất thường] --> B[Phân nhóm theo alertname, service và cluster]
    B --> C[So sánh toàn bộ label set]
    C --> D{Có nhãn động hoặc cardinality cao?}
    D -- Không --> E[Kiểm tra điều kiện alert, tải và lỗi thực]
    D -- Có --> F{Nhãn có cần cho hành động?}
    F -- Không --> G[Tổng hợp theo chiều ổn định; chuyển chi tiết sang annotation]
    F -- Có --> H[Giữ alert theo target; group và route có giới hạn]
    G --> I[Kiểm thử fingerprint, grouping, inhibition và route]
    H --> I
    E --> I
    I --> J{Số instance và notification hợp lý?}
    J -- Không --> C
    J -- Có --> K[Triển khai có kiểm soát và theo dõi]
~~~

Checklist trước khi đưa thay đổi nhãn vào production:

- [ ] Đã phân biệt cardinality của time series và cardinality của alert instance.
- [ ] Không dùng request ID, trace ID, user ID, timestamp, giá trị $value hoặc chuỗi lỗi tự do làm alert label.
- [ ] Nhãn cấp dịch vụ dùng miền giá trị hữu hạn và ổn định qua rollout.
- [ ] Biểu thức đã tổng hợp theo đúng chiều cần định tuyến và xử lý sự cố.
- [ ] Chi tiết Pod, trace và giá trị đo được nằm trong annotation hoặc dashboard khi phù hợp.
- [ ] group_by gom đúng phạm vi; không vô tình group theo toàn bộ nhãn động.
- [ ] Inhibition dùng nhãn equal ổn định và không che cảnh báo SLO độc lập.
- [ ] Route, silence matcher và runbook đã được kiểm tra với schema mới.
- [ ] Đã thử qua rollout, autoscaling và reschedule trong môi trường canary.
- [ ] Có dashboard theo dõi alert instances, notification groups, fingerprint churn và metric cardinality.
- [ ] Có cách rollback và người chịu trách nhiệm khi số instance hoặc notification tăng ngoài dự kiến.

Một schema nhãn tốt giúp mỗi alert instance đại diện cho một phạm vi có ý nghĩa và một hành động có thể thực hiện. Khi nhãn ổn định, Prometheus duy trì trạng thái cảnh báo đúng qua các lần đánh giá, Alertmanager gom nhóm và inhibition chính xác hơn, còn người trực có thể tập trung vào nguyên nhân và ảnh hưởng tới người dùng.
