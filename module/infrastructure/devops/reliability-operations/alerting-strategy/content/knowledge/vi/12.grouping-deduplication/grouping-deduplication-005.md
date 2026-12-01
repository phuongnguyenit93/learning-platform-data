# Khử thông báo trùng từ nhiều bản sao hệ thống giám sát

Trong môi trường production, một dịch vụ thường được giám sát bởi nhiều bản sao Prometheus để tăng khả năng sẵn sàng. Khi cùng một điều kiện cảnh báo xuất hiện trên các bản sao đó, mỗi Prometheus có thể gửi một alert tới Alertmanager. Nếu các alert mang danh tính khác nhau hoặc các Alertmanager không phối hợp trạng thái, người trực có thể nhận nhiều thông báo cho cùng một sự cố.

**Khử trùng lặp (deduplication)** giúp hệ thống nhận diện các alert có cùng danh tính và tránh gửi nhiều notification giống nhau. Tuy nhiên, deduplication khác với **grouping**: deduplication hợp nhất các bản gửi của cùng một alert instance, còn grouping gom nhiều alert instance vào một notification group. Trong module **DEVOPS_ALERTING_STRATEGY**, cần thiết kế cả hai cùng với nhãn ổn định, Prometheus HA và Alertmanager cluster để cảnh báo đến đúng đội trực mà không tạo nhiễu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích alert fingerprint được tạo từ tên alert và tập labels như thế nào.
2. Phân biệt deduplication, grouping, inhibition, silence và retry khi gửi notification.
3. Cấu hình Prometheus HA để loại bỏ nhãn nhận diện replica trước khi gửi alert.
4. Thiết kế Alertmanager cluster để các node phối hợp trạng thái notification và silence.
5. Nhận biết các nhãn làm phá vỡ deduplication hoặc làm gộp nhầm các sự cố độc lập.
6. Kiểm thử đường đi từ hai bản sao Prometheus đến một notification duy nhất.

## 1. Vì sao nhiều bản sao giám sát có thể tạo thông báo trùng?

Giả sử hai bản sao Prometheus cùng scrape một tập service và cùng đánh giá rule `CheckoutErrorRatioHigh`. Khi tỷ lệ lỗi vượt ngưỡng, cả `prometheus-a` và `prometheus-b` đều phát hiện điều kiện và gửi alert tới Alertmanager.

Nếu hai alert có cùng `alertname` và cùng tập labels, chúng có cùng fingerprint. Alertmanager có thể nhận diện chúng là hai bản gửi của cùng một alert instance. Nếu mỗi alert mang thêm label khác nhau như `prometheus_replica="prometheus-a"` và `prometheus_replica="prometheus-b"`, fingerprint khác nhau. Khi đó Alertmanager xem chúng là hai alert riêng, dù nguyên nhân và biểu thức cảnh báo giống hệt nhau.

Một cấu hình HA thường có ba lớp cần phối hợp:

1. **Prometheus replicas:** đánh giá cùng rule và gửi alert tới tất cả Alertmanager nodes.
2. **Label normalization:** loại bỏ label chỉ dùng để phân biệt bản sao Prometheus trước khi gửi alert, để cùng một điều kiện có cùng label set.
3. **Alertmanager cluster:** các node chia sẻ trạng thái cần thiết để phối hợp silence và notification log, hạn chế việc mỗi node gửi một notification độc lập.

Nếu chỉ có một trong các lớp này, vẫn có thể xảy ra thông báo trùng. Ví dụ, label replica đã được loại bỏ nhưng hai Alertmanager chạy độc lập, không trao đổi trạng thái; hoặc Alertmanager cluster hoạt động đúng nhưng label `replica` vẫn làm hai alert có fingerprint khác nhau.

## 2. Alert identity và fingerprint

Trong Prometheus, một alert instance được xác định bởi tên alert cùng tập labels sau khi rule được đánh giá. Alertmanager dùng tập labels nhận được để tạo fingerprint nhận diện alert. Fingerprint ổn định khi tập labels ổn định.

Ví dụ, hai Prometheus gửi alert với các labels:

~~~yaml
# Alert từ prometheus-a
alertname: CheckoutErrorRatioHigh
service: checkout
environment: production
team: commerce-platform
severity: page

# Alert từ prometheus-b
alertname: CheckoutErrorRatioHigh
service: checkout
environment: production
team: commerce-platform
severity: page
~~~

Hai alert có cùng tập labels nên có cùng danh tính. Nếu alert từ bản sao thứ hai có thêm `prometheus_replica: prometheus-b`, danh tính thay đổi. Tương tự, labels như `instance`, `pod` hoặc `endpoint` có thể khiến alert tách thành nhiều instance nếu chúng còn tồn tại trong kết quả biểu thức.

Các giá trị động như error ratio hiện tại, latency hoặc timestamp nên nằm trong annotations. Nếu đưa giá trị đo vào label, mỗi lần giá trị đổi có thể tạo fingerprint mới. Đối với HA, đây là một nguyên nhân phổ biến khiến Alertmanager không thể nhận diện các bản gửi là cùng một alert.

## 3. Phân biệt deduplication với các cơ chế giảm nhiễu khác

Các cơ chế dưới đây thường được dùng cùng nhau nhưng giải quyết các vấn đề khác nhau:

| Cơ chế | Xử lý điều gì? | Ví dụ |
|---|---|---|
| **Deduplication** | Nhiều bản gửi có cùng alert identity được xem là cùng một alert instance | Hai Prometheus replicas gửi `CheckoutErrorRatioHigh` với cùng labels |
| **Grouping** | Nhiều alert instance được gom vào một notification group | Alert của nhiều service cùng cluster được gửi trong một thông báo nhóm |
| **Inhibition** | Chặn thông báo của alert phụ khi một alert nguồn thỏa điều kiện | Mất kết nối cluster làm giảm cảnh báo phụ thuộc trong cùng cluster |
| **Silence** | Tạm ngừng thông báo cho alert khớp label matcher trong thời gian xác định | Tạm im lặng alert của service trong cửa sổ bảo trì đã phê duyệt |
| **Notification retry** | Thử gửi lại khi receiver hoặc mạng không phản hồi thành công | Webhook tạm thời lỗi kết nối và Alertmanager thử gửi lại |

Grouping không tự khử trùng lặp. Nếu hai alert khác fingerprint nhưng cùng `group_by`, chúng có thể xuất hiện trong cùng một notification, nhưng payload vẫn có thể chứa hai alert. Inhibition và silence cũng không sửa alert identity; chúng chỉ điều khiển việc thông báo. Retry giải quyết lỗi giao nhận, không phải việc hai nguồn phát cùng một alert.

## 4. Loại bỏ nhãn replica khỏi alert của Prometheus HA

Prometheus HA thường dùng `external_labels` để nhận diện cluster và replica. Nhãn cluster có thể cần thiết để phân biệt môi trường giám sát, trong khi nhãn replica chỉ nhận diện bản sao Prometheus và thường không nên tham gia alert identity.

Ví dụ cấu hình cho một replica:

~~~yaml
global:
  external_labels:
    cluster: prod-eu
    prometheus_replica: prometheus-a

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-a:9093
            - alertmanager-b:9093
~~~

Replica còn lại dùng cùng `cluster: prod-eu` nhưng có `prometheus_replica: prometheus-b`. `alert_relabel_configs` loại bỏ label `prometheus_replica` trước khi alert được gửi đi. Vì vậy, hai bản sao gửi alert với cùng label set còn lại.

Điều cần lưu ý:

- Chỉ loại bỏ label dùng để nhận diện replica giám sát. Không xóa `region`, `service`, `cluster` hoặc nhãn phân biệt phạm vi sự cố nếu chúng cần cho routing và xử lý.
- Tên trong `regex` phải khớp chính xác tên external label thực tế.
- Cấu hình phải được áp dụng nhất quán trên tất cả Prometheus replicas.
- Không loại bỏ một label nếu nó biểu thị hai nguồn hoặc hai phạm vi lỗi độc lập cần được xử lý riêng.
- Sau khi chuẩn hóa, kiểm tra labels cuối cùng mà Alertmanager thực sự nhận được, không chỉ xem cấu hình nguồn.

`alert_relabel_configs` áp dụng cho alert trước khi gửi tới Alertmanager. Đây là nơi phù hợp để chuẩn hóa nhãn HA. Không nên cố gắng khắc phục label replica bằng cách chỉnh `group_by`, vì grouping không làm hai fingerprint trở thành một.

## 5. Tổng hợp biểu thức để tránh alert riêng cho từng replica ứng dụng

Ngoài replica Prometheus, labels từ target như `instance` hoặc `pod` cũng có thể tạo nhiều alert cho một sự cố cấp service. Nếu mục tiêu là cảnh báo tỷ lệ lỗi toàn service, biểu thức nên tổng hợp các instance và chỉ giữ những chiều cần thiết.

Ví dụ:

~~~promql
sum by (service, environment, region) (
  rate(http_server_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
sum by (service, environment, region) (
  rate(http_server_requests_total{
    environment="production"
  }[5m])
)
~~~

Biểu thức giữ `service`, `environment` và `region`, đồng thời loại `instance` hoặc `pod` khỏi kết quả. Khi cùng điều kiện được đánh giá trên các Prometheus replicas, các alert có thể có identity giống nhau sau khi bỏ nhãn replica Prometheus.

Nếu mục tiêu là cảnh báo một pod hoặc shard cụ thể, giữ nhãn tương ứng là đúng. Không nên xóa mọi nhãn phân đoạn chỉ để đạt một notification. Hãy quyết định mức alert identity dựa trên hành động mà người trực cần thực hiện: khôi phục toàn service, xử lý một region hay kiểm tra một instance.

## 6. Cấu hình Alertmanager cluster

Prometheus nên gửi alert tới tất cả Alertmanager nodes trong cùng một cụm HA. Các Alertmanager nodes cần tham gia cùng cluster và trao đổi trạng thái qua cơ chế peer/gossip để đồng bộ thông tin silence và notification log.

Ví dụ lệnh khởi chạy minh họa cho hai node:

~~~bash
# Node A
alertmanager \
  --config.file=/etc/alertmanager/alertmanager.yml \
  --cluster.listen-address=0.0.0.0:9094 \
  --cluster.peer=alertmanager-b:9094

# Node B
alertmanager \
  --config.file=/etc/alertmanager/alertmanager.yml \
  --cluster.listen-address=0.0.0.0:9094 \
  --cluster.peer=alertmanager-a:9094
~~~

Các địa chỉ và tham số ở trên là ví dụ. Trong triển khai thật, cần cấu hình peer discovery hoặc danh sách peer theo nền tảng, bảo đảm các node có thể kết nối qua cổng cluster, và kiểm tra trạng thái cluster sau khi khởi động.

Prometheus có thể cấu hình gửi alert tới nhiều endpoint Alertmanager:

~~~yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-a:9093
            - alertmanager-b:9093
~~~

Không nên tạo hai cụm Alertmanager độc lập rồi kỳ vọng chúng tự phối hợp dedup notification. Nếu các node không chia sẻ trạng thái, mỗi cụm có thể gửi cùng một notification tới receiver. Hãy kiểm tra cluster membership, network, notification log và trạng thái peer khi kiểm thử HA.

## 7. Grouping vẫn cần được thiết kế sau deduplication

Sau khi loại nhãn replica và bảo đảm cùng alert có cùng fingerprint, grouping quyết định các alert khác nhau được gom vào notification nào.

Ví dụ:

~~~yaml
route:
  receiver: default-notifications
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Các tham số có ý nghĩa:

- `group_by`: tập labels dùng để xác định notification group.
- `group_wait`: thời gian chờ trước notification đầu tiên để có thể gom thêm alert liên quan.
- `group_interval`: khoảng chờ trước khi gửi cập nhật cho một group đã tồn tại.
- `repeat_interval`: thời gian trước khi gửi nhắc lại nếu group vẫn firing.

Không đưa nhãn replica Prometheus vào `group_by`. Nếu label đó vẫn còn, grouping có thể bị chia theo replica. Cũng không nên đặt `group_by: ["..."]` một cách mặc định nếu mục tiêu là gom nhiều alert; cấu hình đó có thể giữ mọi label và làm mỗi alert thành một group riêng.

Chọn grouping theo công việc của người nhận. Nếu một đội xử lý sự cố cấp service, group theo `service` và `environment` thường hữu ích. Nếu mỗi region có đội trực hoặc quy trình phục hồi độc lập, giữ `region` trong `group_by` có thể phù hợp.

## 8. Những trường hợp hai alert không nên bị khử trùng lặp

Không phải mọi alert giống tên đều là bản sao. Hai region có thể gặp sự cố độc lập; hai operation có SLO khác nhau; hoặc hai cluster có cùng loại lỗi nhưng cần đội khác nhau xử lý.

Hãy giữ các labels phân biệt có chủ đích khi:

- Mỗi region có SLO, owner hoặc hành động khôi phục riêng.
- Mỗi cluster là một miền lỗi độc lập.
- Mỗi operation cần ngưỡng, severity hoặc runbook riêng.
- Một alert là tình trạng của service, alert còn lại là tình trạng của dependency khác.
- Người trực cần biết chính xác instance/shard nào phải được xử lý.

Ví dụ, hai alert cùng `alertname=ServiceUnavailable` nhưng một alert có `region=eu-west` và alert kia có `region=ap-southeast` là hai phạm vi khác nhau. Xóa nhãn region có thể khiến Alertmanager coi chúng là cùng một alert và che mất một sự cố độc lập.

Nguyên tắc là loại bỏ định danh của bản sao giám sát, giữ định danh của phạm vi dịch vụ hoặc sự cố cần hành động. Deduplication chỉ nên hợp nhất những alert thực sự đại diện cho cùng một điều kiện vận hành.

## 9. Receiver và xử lý retry

Ngay cả khi Alertmanager đã khử trùng lặp alert đúng, receiver vẫn cần xử lý tình huống notification được gửi lại do timeout hoặc lỗi mạng. Hệ thống webhook/ticket nội bộ nên có cơ chế idempotency để một lần gửi lại không tạo nhiều incident hoặc ticket giống nhau.

Các thực hành phù hợp:

- Lưu `groupKey`, trạng thái notification và fingerprint của từng alert nếu receiver cần đối chiếu.
- Dùng khóa idempotency ổn định theo notification group và trạng thái xử lý, theo hợp đồng của receiver.
- Nếu nhận lại cùng một sự kiện, cập nhật bản ghi hiện có thay vì tạo ticket mới.
- Phân biệt notification firing, resolved và reminder; mỗi loại có thể cần hành động khác nhau.
- Ghi log kết quả gửi, mã phản hồi và lần retry để điều tra giao nhận.

Không nên giả định hệ thống notification bảo đảm exactly-once end-to-end. Cần thiết kế receiver chịu được việc nhận lại cùng payload, đồng thời không bỏ qua một trạng thái mới như resolved hoặc một alert khác trong cùng group.

## 10. Kiểm tra labels trước khi bật HA deduplication

Trước khi triển khai, hãy lấy một alert mẫu từ từng Prometheus replica và so sánh toàn bộ labels sau bước relabel. Kiểm tra:

1. `alertname` giống nhau giữa các bản sao.
2. `service`, `environment`, `cluster`, `region`, `team` và `severity` giống nhau khi cùng đại diện cho một điều kiện.
3. Nhãn replica như `prometheus_replica` đã bị loại bỏ khỏi alert gửi đi.
4. Các nhãn `instance`, `pod` hoặc `endpoint` chỉ còn khi cần tạo alert riêng.
5. Giá trị động như `$value`, timestamp và mô tả nằm trong annotations.
6. Hai alert độc lập ở region hoặc cluster khác nhau vẫn có labels phân biệt.
7. Tất cả Prometheus replicas gửi tới đúng tập Alertmanager endpoints.
8. Alertmanager nodes cùng cluster và có thể trao đổi trạng thái.
9. Receiver xử lý notification retry theo cách idempotent.

Nếu labels khác nhau ngoài dự kiến, cần xác định label nào thực sự biểu thị phạm vi sự cố và label nào chỉ nhận diện bản sao giám sát. Không xóa nhãn một cách hàng loạt để làm fingerprint giống nhau.

## 11. Kịch bản kiểm thử deduplication end-to-end

Thử nghiệm nên thực hiện ở môi trường staging hoặc hệ thống thử nghiệm có kiểm soát.

| Kịch bản | Cách tạo | Kết quả mong đợi |
|---|---|---|
| Cùng alert từ hai Prometheus replicas | Kích hoạt cùng rule và cùng labels trên hai bản sao | Alertmanager nhận cùng fingerprint; receiver chỉ nhận một notification cho cùng group/state |
| Label replica chưa bị loại bỏ | Tạm thử cấu hình có `prometheus_replica` trong alert labels | Hai fingerprint khác nhau; có thể xuất hiện hai alert instance trong cùng hoặc khác notification group |
| Hai region lỗi độc lập | Kích hoạt alert với `region` khác nhau | Hai alert được giữ riêng nếu region là phạm vi cần hành động |
| Nhiều alert khác nhau cùng service | Kích hoạt hai alertname trong cùng service | Grouping gom theo `group_by`, nhưng payload vẫn thể hiện từng alert |
| Alertmanager node mất kết nối | Dừng một node hoặc cô lập peer trong môi trường thử nghiệm | Kiểm tra khả năng gửi qua node còn lại và trạng thái cluster khi phục hồi |
| Receiver tạm thời lỗi | Cho webhook trả lỗi tạm thời rồi phục hồi | Retry không tạo ticket/incident trùng nhờ idempotency |
| Alert chuyển sang resolved | Khôi phục điều kiện cảnh báo | Trạng thái resolved được xử lý đúng, không bị nhầm với duplicate firing |

Đo số notification thực tế tại receiver thay vì chỉ đếm số alert trong giao diện. Kiểm tra cả fingerprint, group key, trạng thái firing/resolved và nội dung payload. Sau thử nghiệm, khôi phục cấu hình và xác nhận các peer cùng trạng thái ổn định.

## 12. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Giữ label replica trong alert | Hai Prometheus replicas tạo fingerprint khác nhau | Dùng `alert_relabel_configs` loại bỏ đúng label replica |
| Chỉ dùng grouping để xử lý bản sao | Một notification group vẫn có thể chứa nhiều alert instance trùng | Chuẩn hóa labels để dedup trước, sau đó mới group |
| Alertmanager nodes không cùng cluster | Mỗi node có thể gửi notification riêng và silence không đồng bộ | Kiểm tra peer discovery, network và notification log |
| Xóa cả region hoặc cluster label | Gộp nhầm sự cố độc lập | Chỉ xóa nhãn định danh replica giám sát |
| Giữ `instance` khi alert cấp service | Một sự cố tạo nhiều alert theo từng instance | Tổng hợp PromQL nếu hành động ở cấp service |
| Đưa giá trị đo vào label | Fingerprint thay đổi theo mỗi lần đánh giá | Đưa giá trị động vào annotation |
| Receiver không idempotent | Retry có thể tạo ticket hoặc incident trùng | Dùng khóa idempotency và cập nhật bản ghi hiện có |
| Không kiểm thử alert resolved | Receiver có thể giữ incident mở hoặc đóng sai | Thử cả firing, reminder và resolved |

## 13. Checklist trước khi phát hành

- [ ] Các Prometheus replicas đánh giá cùng rule và có cấu hình external labels rõ ràng.
- [ ] Nhãn nhận diện replica được loại bỏ trước khi gửi alert.
- [ ] Labels của cùng alert sau relabel giống nhau giữa các bản sao.
- [ ] Labels biểu thị phạm vi lỗi độc lập như service, cluster hoặc region vẫn được giữ.
- [ ] Biểu thức PromQL tổng hợp đúng cấp service hoặc giữ instance khi cần xử lý riêng.
- [ ] Prometheus gửi tới tất cả Alertmanager nodes của cùng HA cluster.
- [ ] Alertmanager nodes trao đổi được trạng thái cluster và notification log.
- [ ] `group_by` được chọn theo cách đội trực xử lý alert.
- [ ] Receiver chịu được notification retry và xử lý idempotent.
- [ ] Đã kiểm thử duplicate, alert độc lập, firing, resolved và node failure.

## Kết luận

Khử thông báo trùng từ nhiều bản sao giám sát cần bắt đầu bằng một alert identity ổn định. Prometheus HA phải loại bỏ nhãn chỉ dùng để nhận diện replica trước khi gửi alert, trong khi vẫn giữ các nhãn phân biệt phạm vi sự cố thực sự. Alertmanager nodes cần chạy cùng cluster để phối hợp notification log và silence; grouping sau đó gom các alert khác nhau theo ngữ cảnh xử lý. Receiver cần chịu được retry bằng cơ chế idempotency. Khi phân biệt đúng deduplication với grouping và kiểm thử cả tình huống độc lập lẫn bản sao, đội trực nhận được một thông báo cho cùng điều kiện mà vẫn nhìn thấy đầy đủ các sự cố cần xử lý riêng.
