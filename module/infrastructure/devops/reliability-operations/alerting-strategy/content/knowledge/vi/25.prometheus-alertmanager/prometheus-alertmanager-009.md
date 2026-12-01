# Khử trùng lặp khi có nhiều bản sao Prometheus và Alertmanager

Một hệ thống giám sát có tính sẵn sàng cao thường chạy nhiều bản sao Prometheus và nhiều bản sao Alertmanager. Hai Prometheus trong cùng một cặp HA có thể scrape cùng target và đánh giá cùng alert rule; hai Alertmanager trong cùng một cụm HA có thể nhận cùng một alert. Kiến trúc này giúp tiếp tục phát hiện và gửi cảnh báo khi một instance hỏng, nhưng cũng tạo ra nguy cơ gửi nhiều notification cho cùng một sự cố.

Muốn khử trùng lặp đúng, cần hiểu alert đi qua những lớp nào và mỗi lớp chịu trách nhiệm gì. Prometheus phải tạo ra alert có cùng danh tính giữa các replica; Alertmanager phải phối hợp trạng thái notification giữa các peer; cấu hình grouping phải phản ánh cách đội trực muốn nhận thông tin. Nếu chỉ thêm nhiều replica mà không chuẩn hóa nhãn và đường truyền, hệ thống có thể gửi page lặp, che mất sự cố độc lập hoặc bỏ lỡ cảnh báo khi một node bị cô lập.

Bài học này thuộc chương **Prometheus và Alertmanager** của module **DEVOPS_ALERTING_STRATEGY** — thiết kế cảnh báo vận hành có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng.

Sau bài học, người vận hành có thể:

- Phân biệt khử trùng lặp alert giữa Prometheus HA replicas, phối hợp notification giữa Alertmanager peers và grouping notification.
- Thiết kế external labels để các bản sao của cùng một cụm có danh tính chung nhưng vẫn nhận diện được từng replica.
- Loại bỏ nhãn replica khỏi alert gửi đi khi kiến trúc yêu cầu hai Prometheus tạo cùng một alert fingerprint.
- Cấu hình Prometheus gửi alert tới tất cả Alertmanager replicas trong cùng cụm HA.
- Kiểm tra cluster gossip, notification log, route, receiver và các trường hợp mạng phân vùng.
- Phân biệt khử trùng lặp alert với khử trùng lặp dữ liệu metrics ở Thanos, Mimir hoặc hệ thống tương đương.

## 1. Ba lớp cần phân biệt

Từ một metric đến một notification có ba vấn đề riêng:

1. **Khử trùng lặp danh tính alert:** hai Prometheus đánh giá cùng một rule và cùng một sự cố phải gửi alert có cùng tập nhãn định danh. Nếu mỗi replica thêm một nhãn khác nhau, Alertmanager xem chúng là hai alert khác nhau.
2. **Khử trùng lặp notification trong Alertmanager HA:** nhiều Alertmanager peers nhận cùng alert và phối hợp để chỉ gửi một notification theo trạng thái đã đồng bộ. Các peers chia sẻ thông tin cụm và notification log.
3. **Grouping notification:** nhiều alert khác nhau có thể được gom vào một notification theo các nhãn được chọn. Grouping giảm số thông báo nhưng không biến các alert khác nhau thành cùng một alert.

Ba lớp này bổ sung cho nhau. Grouping không sửa được nhãn replica khác nhau nếu mục tiêu là cùng một fingerprint. Alertmanager HA không thể tự đoán hai alert từ hai Prometheus là cùng một sự cố nếu label set khác nhau. Inhibition cũng không phải cơ chế dedup; nó chặn notification của alert đích khi alert nguồn thỏa điều kiện.

| Lớp | Vấn đề | Cơ chế chính |
|---|---|---|
| Prometheus HA | Hai evaluator tạo alert khác nhãn | External labels nhất quán và alert relabeling |
| Alertmanager HA | Nhiều peer cùng nhận alert | Cluster gossip và notification log |
| Notification grouping | Nhiều alert hợp lệ tạo quá nhiều thông báo | group_by, group_wait, group_interval, repeat_interval |

## 2. Kiến trúc HA điển hình

Một cặp Prometheus HA thường chạy cùng rule files và scrape cùng tập target. Mỗi replica có một nhãn nhận diện riêng để phục vụ truy vấn hoặc phân tích nguồn dữ liệu. Hai replica chia sẻ nhãn cluster đại diện cho cùng một cụm logic.

Nhiều Alertmanager replicas chạy trong một cluster. Mỗi Prometheus gửi alert tới tất cả Alertmanager peers thay vì gửi qua một load balancer chỉ chọn một node. Các Alertmanager peers trao đổi trạng thái qua gossip để phối hợp silence và notification log.

~~~mermaid
flowchart TB
  T["Targets / Exporters"] --> P1["Prometheus A"]
  T --> P2["Prometheus B"]
  P1 -->|Alert đã chuẩn hóa nhãn| A1["Alertmanager A"]
  P1 -->|Alert đã chuẩn hóa nhãn| A2["Alertmanager B"]
  P2 -->|Alert đã chuẩn hóa nhãn| A1
  P2 -->|Alert đã chuẩn hóa nhãn| A2
  A1 <-->|Cluster gossip / notification state| A2
  A1 --> N["Notification receiver"]
  A2 --> N
~~~

Trong kiến trúc này:

- Prometheus A và B phải có cùng rule logic, cùng phạm vi target và cùng định nghĩa nhãn của alert.
- Nhãn cluster của hai replica phải giống nhau vì chúng đại diện cho cùng một cụm logic.
- Nhãn replica phải khác nhau để nhận diện nguồn scrape hoặc hỗ trợ hệ thống query.
- Trước khi gửi alert, cần loại bỏ nhãn replica khỏi alert nếu muốn hai bản sao tạo cùng fingerprint tại Alertmanager.
- Tất cả Alertmanager peers trong cùng cụm phải có cấu hình tương thích và liên lạc được qua mạng cluster.
- Mỗi Prometheus phải biết địa chỉ của tất cả Alertmanager peers.

Nếu Prometheus A và B thực tế scrape các shard khác nhau hoặc đánh giá những rule khác nhau, chúng không phải hai bản sao tương đương cho cùng một tập alert. Không được loại bỏ nhãn phân biệt phạm vi dữ liệu một cách máy móc; làm vậy có thể gộp nhầm hai sự cố độc lập hoặc che mất vùng không được scrape.

## 3. Hiểu fingerprint và external labels

Alertmanager nhận diện một alert dựa trên tập label của alert. Cùng tên alert nhưng khác một label vẫn là hai alert khác nhau. Annotation như summary hoặc description cung cấp nội dung giải thích, không thay thế danh tính alert.

Ví dụ, hai replica tạo cùng alert nhưng có nhãn khác nhau:

~~~yaml
# Alert từ Prometheus A
labels:
  alertname: ApiErrorRateHigh
  cluster: prod-ap-southeast-1
  service: checkout
  severity: critical
  prometheus_replica: prometheus-a
~~~

~~~yaml
# Alert từ Prometheus B
labels:
  alertname: ApiErrorRateHigh
  cluster: prod-ap-southeast-1
  service: checkout
  severity: critical
  prometheus_replica: prometheus-b
~~~

Hai alert trên có khác biệt ở prometheus_replica, vì vậy fingerprint khác nhau. Alertmanager không thể coi chúng là cùng một alert chỉ vì alertname, cluster và service giống nhau.

External labels được dùng để bổ sung nhãn cho dữ liệu hoặc alert được gửi ra ngoài Prometheus. Trong một cặp HA, nên dùng:

- **cluster:** giống nhau giữa các replica của cùng một cụm logic.
- **prometheus_replica:** khác nhau giữa từng replica.
- Các nhãn khác như environment, region hoặc tenant: nhất quán với phạm vi thực tế.

Ví dụ cấu hình trên Prometheus A:

~~~yaml
global:
  external_labels:
    cluster: prod-ap-southeast-1
    prometheus_replica: prometheus-a
~~~

Trên Prometheus B, giữ nguyên cluster và đổi replica:

~~~yaml
global:
  external_labels:
    cluster: prod-ap-southeast-1
    prometheus_replica: prometheus-b
~~~

Không đặt cluster khác nhau cho hai replica của cùng một cặp HA. Nếu A dùng cluster prod-a còn B dùng cluster prod-b, alert sau khi bỏ replica vẫn khác fingerprint vì cluster khác nhau.

Ngược lại, hai cụm độc lập phải có cluster label khác nhau. Ví dụ production ở ap-southeast-1 và eu-west-1 là hai cụm logic khác nhau thì nên giữ nhãn cluster riêng. Nếu xóa cả cluster label, hai alert cùng alertname/service ở hai cụm có thể bị coi là cùng một alert dù sự cố độc lập.

## 4. Chuẩn hóa alert trước khi gửi Alertmanager

Trong Prometheus, alert_relabel_configs áp dụng quy tắc relabel cho alert trước khi gửi tới Alertmanager. Đây là nơi phù hợp để loại bỏ nhãn chỉ nhận diện replica, trong khi vẫn giữ nhãn cluster và các nhãn mô tả phạm vi sự cố.

Ví dụ cấu hình hoàn chỉnh trên Prometheus A:

~~~yaml
global:
  external_labels:
    cluster: prod-ap-southeast-1
    prometheus_replica: prometheus-a

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica

  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
            - alertmanager-3:9093
~~~

Prometheus B dùng cấu hình tương tự, chỉ thay prometheus_replica thành prometheus-b. Cả hai cùng xóa nhãn prometheus_replica trước khi gửi alert. Sau bước relabel, alert tương ứng sẽ có cùng tập nhãn định danh:

~~~yaml
labels:
  alertname: ApiErrorRateHigh
  cluster: prod-ap-southeast-1
  service: checkout
  severity: critical
~~~

Không xóa cluster, service, region hoặc nhãn nghiệp vụ cần thiết để phân biệt phạm vi sự cố. Nếu rule tạo label có tên replica, pod hoặc instance và label đó không cần thiết cho danh tính alert, cần đánh giá và chuẩn hóa nó trong cùng pipeline. Nhãn có cardinality cao hoặc thay đổi liên tục thường phù hợp với log/trace hơn là alert identity.

Một số lưu ý khi dùng alert relabeling:

- Quy tắc relabel chạy trước khi gửi alert, vì vậy hãy kiểm tra label set thực tế tại Alertmanager hoặc receiver thử nghiệm.
- Regex của labeldrop phải chỉ khớp nhãn replica dự kiến; không dùng mẫu quá rộng như .*.
- Không loại bỏ nhãn cluster khi nhiều cụm độc lập gửi về cùng Alertmanager.
- Hai Prometheus phải có cùng quy tắc relabel để không xảy ra tình trạng chỉ một replica chuẩn hóa nhãn.
- Annotation nên được tạo từ cùng rule logic; không đưa tên replica vào summary nếu không muốn nội dung notification thay đổi theo nguồn.

Nếu hệ thống dùng Mimir hoặc Cortex với cơ chế HA tracker riêng, cần làm theo mô hình cluster/replica label và quy trình leader election của nền tảng đó. Trong kiến trúc có HA tracker, không tự ý xóa replica label trước bước tracker cần dùng nó để nhận diện replica và chọn leader. Cấu hình alert relabeling ở đây áp dụng cho luồng Prometheus gửi trực tiếp tới Alertmanager thông thường.

## 5. Cấu hình Alertmanager HA cluster

Alertmanager replicas cần tham gia cùng một cluster gossip. Mỗi instance có địa chỉ cluster có thể truy cập từ các peer khác. Thông thường, cổng cluster là 9094; cần cho phép cả TCP và UDP giữa các peer theo cấu hình triển khai.

Ví dụ khởi chạy node alertmanager-1; khai báo các peer còn lại, không khai báo chính node này như một peer:

~~~bash
alertmanager \
  --config.file=alertmanager.yml \
  --cluster.listen-address=0.0.0.0:9094 \
  --cluster.peer=alertmanager-2:9094 \
  --cluster.peer=alertmanager-3:9094
~~~

Trong triển khai thực tế, mỗi node phải quảng bá địa chỉ có thể truy cập và cấu hình danh sách các peer còn lại phù hợp với topology. Ví dụ node alertmanager-2 sẽ khai báo alertmanager-1 và alertmanager-3. Không đưa địa chỉ không thể phân giải từ các peer vào danh sách. Kiểm tra firewall, DNS, network policy, port TCP/UDP và log cluster khi node gia nhập hoặc rời cụm.

Các nguyên tắc vận hành:

- Tất cả replicas trong cùng cluster dùng cấu hình route, receiver, inhibition và grouping tương thích.
- Các peer phải giao tiếp được qua mạng cluster, kể cả khi notification receiver vẫn truy cập bình thường.
- Silences và trạng thái notification cần được đồng bộ giữa các peer.
- Không chạy các nhóm Alertmanager độc lập cùng gửi tới một receiver nếu kỳ vọng chúng phối hợp dedup như một cluster.
- Theo dõi số peer đang hoạt động và trạng thái cluster sau mỗi lần deploy, restart hoặc thay đổi network policy.

Alertmanager HA không phải cơ chế exactly-once tuyệt đối. Khi mạng phân vùng, gossip chưa hội tụ, node restart hoặc notification log chưa được chia sẻ, có thể xuất hiện notification lặp. Với receiver có khả năng tạo ticket hoặc gọi workflow, nên cân nhắc idempotency key dựa trên alert identity và group context để hạn chế tác động khi nhận lại cùng sự kiện.

## 6. Gửi alert tới tất cả Alertmanager peers

Prometheus cần gửi cùng alert tới tất cả Alertmanager instances trong cụm HA. Danh sách endpoint được khai báo trực tiếp trong cấu hình Prometheus hoặc được service discovery trả về đầy đủ các peers.

Ví dụ:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica

  alertmanagers:
    - static_configs:
        - targets:
            - alertmanager-1:9093
            - alertmanager-2:9093
            - alertmanager-3:9093
~~~

Không đặt một load balancer chỉ chuyển mỗi lần gửi tới một Alertmanager node nếu mục tiêu là mọi peer đều nhận được alert. Khi Prometheus gửi tới danh sách peers, mỗi Alertmanager có thể tham gia xử lý notification và chia sẻ trạng thái với các node còn lại.

Nếu dùng service discovery, xác nhận kết quả discovery bao gồm tất cả endpoints đang hoạt động. Kiểm tra cả trường hợp một Alertmanager tạm mất kết nối: Prometheus vẫn phải gửi được tới các peer còn lại và cluster phải có đủ thành viên để tiếp tục phối hợp.

Đừng nhầm cổng HTTP của Alertmanager (thường là 9093) với cổng cluster gossip (thường là 9094). Prometheus gửi alert tới HTTP endpoint; các Alertmanager peers dùng cổng cluster để trao đổi trạng thái. Mở một cổng không thay thế cho cổng còn lại.

## 7. Grouping và dedup notification

Alertmanager grouping tạo một nhóm từ các alert có cùng giá trị của những nhãn được khai báo trong group_by. Nhóm được gửi thành một notification, có thể bao gồm nhiều alert riêng biệt.

Ví dụ:

~~~yaml
route:
  receiver: platform-oncall
  group_by:
    - alertname
    - cluster
    - service
    - severity
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Cấu hình này gom các alert cùng tên, cluster, service và severity. Các alert khác region vẫn có thể vào cùng nhóm nếu region không có trong group_by. Điều đó có thể phù hợp khi một notification tóm tắt sự cố của cả dịch vụ trên nhiều vùng. Nếu đội trực cần hành động riêng theo từng vùng, thêm region vào group_by.

Grouping không đồng nghĩa với dedup:

- Hai bản sao Prometheus tạo cùng alert label set sau khi loại replica label: một alert identity, có thể được deduplicated.
- Hai vùng có alert cùng alertname/service nhưng khác cluster hoặc region: hai alert identity khác nhau.
- Nhiều alert khác nhau được đưa vào cùng một group: một notification chứa nhiều alert, không phải một alert duy nhất.
- Nếu group_by là ..., mỗi tập nhãn đầy đủ có thể trở thành nhóm riêng, làm mất lợi ích gom nhóm và tăng số notification.

Chọn group_by theo hành động của người nhận. Nếu alert từ nhiều cluster cần được tổng hợp vào một thông báo toàn cục, có thể bỏ cluster khỏi group_by nhưng vẫn giữ cluster trong alert labels. Như vậy notification được gom chung trong khi từng alert vẫn giữ danh tính và nguồn cụ thể. Chỉ bỏ cluster khỏi group_by khi các đội trực có thể xử lý các vùng đó như một nhóm sự cố chung.

Các tham số thời gian cũng ảnh hưởng tới số notification:

- **group_wait:** khoảng đợi trước notification đầu tiên để các alert cùng nhóm có cơ hội xuất hiện.
- **group_interval:** khoảng cách giữa các lần cập nhật của một group đang tồn tại.
- **repeat_interval:** thời gian nhắc lại khi group vẫn firing.

Giá trị quá ngắn làm tăng thông báo lặp; giá trị quá dài có thể trì hoãn thông tin mới. Điều chỉnh theo thời gian phát hiện và chính sách phản hồi của đội trực.

## 8. Dedup trong Alertmanager và giới hạn của cluster

Khi các Alertmanager peers nhận cùng alert, cluster sử dụng thông tin được chia sẻ để phối hợp gửi notification. Notification log giúp các peer biết một group đã được gửi trong khoảng thời gian nào và khi nào cần gửi lại. Nếu cluster khỏe và cấu hình tương thích, các peers tránh gửi cùng notification lặp lại chỉ vì cùng alert được gửi đến nhiều node.

Tuy vậy, không nên coi đây là bảo đảm giao nhận exactly-once. Các tình huống có thể làm phát sinh bản sao gồm:

- Network partition khiến các peer không trao đổi được notification log.
- Node mới khởi động chưa đồng bộ trạng thái.
- Hai nhóm Alertmanager độc lập nhận cùng alert và cùng gửi tới receiver.
- Cấu hình route hoặc receiver khác nhau giữa các peer.
- Prometheus replica gửi alert có label set khác nhau do nhãn replica, region hoặc cluster không nhất quán.
- Receiver xử lý chậm hoặc timeout khiến notification được gửi lại.

Khi thiết kế receiver, hãy dùng cơ chế idempotency nếu hệ thống đích hỗ trợ. Ví dụ, một workflow tạo incident có thể kiểm tra fingerprint của alert cùng group key và trạng thái incident đang mở trước khi tạo ticket mới. Idempotency key cần giữ đủ thông tin phân biệt cluster, alertname và service; không loại bỏ nhãn phạm vi có ý nghĩa chỉ để làm key ngắn hơn.

Nếu hai Alertmanager clusters được triển khai độc lập cho hai môi trường hoặc vùng, chúng không chia sẻ notification log. Nếu muốn một notification duy nhất trên phạm vi nhiều cụm, hãy dùng một kiến trúc Alertmanager trung tâm hoặc lớp tích hợp có cơ chế dedup phù hợp. Không kỳ vọng hai cluster độc lập tự phối hợp chỉ vì chúng có cùng receiver URL.

## 9. Phân biệt dedup alert với dedup dữ liệu metrics

Một hệ thống có thể dùng Thanos, Mimir, Cortex hoặc giải pháp tương đương để truy vấn metrics từ nhiều Prometheus replicas. Query layer có thể nhận diện nhãn replica và hợp nhất các series tương đương để dashboard không hiển thị hai đường giống nhau.

Đó là khử trùng lặp dữ liệu metrics ở query layer. Nó không tự động bảo đảm alert gửi tới Alertmanager có cùng fingerprint. Đường alert có thể đi trực tiếp từ Prometheus tới Alertmanager và vẫn chứa nhãn replica.

Cần kiểm tra riêng:

- **Metrics query:** nhãn replica được dùng để nhận diện series HA và được query layer xử lý đúng.
- **Alert evaluation:** rule chạy ở replica nào, có cùng dữ liệu và cùng cấu hình hay không.
- **Alert delivery:** label set sau external labels và alert relabeling có giống nhau giữa các replica hay không.
- **Notification:** Alertmanager peers có cùng cluster state, route và receiver hay không.

Với Mimir/Cortex HA tracker, replica label thường được dùng để chọn replica đang hoạt động cho một nhóm Prometheus HA. Cơ chế này khác với cách hai Prometheus gửi trực tiếp cùng alert tới Alertmanager. Hãy tuân theo cấu hình HA tracker của nền tảng; không áp dụng labeldrop theo ví dụ Prometheus trực tiếp nếu nó loại bỏ nhãn mà tracker cần để phân biệt leader và follower.

## 10. Quy trình triển khai an toàn

Khi thêm replica hoặc thay đổi quy tắc dedup, triển khai theo từng lớp để dễ xác định lỗi:

1. **Xác nhận topology:** ghi rõ cặp Prometheus nào là replica của cùng cluster, Alertmanager peers nào thuộc cùng cluster và các cụm độc lập nào chỉ gửi về cùng một nơi.
2. **Chuẩn hóa labels:** thống nhất cluster, prometheus_replica, region, environment và các label dùng cho routing.
3. **Kiểm tra rule:** bảo đảm Prometheus replicas dùng cùng rule files, cùng external labels ngoại trừ nhãn replica và cùng logic đánh giá.
4. **Thêm alert relabeling:** loại bỏ nhãn replica khỏi alert gửi đi trong kiến trúc trực tiếp; giữ lại cluster và nhãn phạm vi sự cố.
5. **Kết nối Alertmanager peers:** cấu hình cluster gossip, DNS, port và network policy.
6. **Kết nối Prometheus:** khai báo tất cả Alertmanager endpoints cho từng Prometheus replica.
7. **Kiểm tra grouping:** xác định rõ có cần group theo cluster, region, service hay owner_team.
8. **Thử nghiệm notification:** tạo alert thử có cùng label set từ hai Prometheus và xác nhận receiver chỉ nhận một notification trong điều kiện cluster khỏe.
9. **Thử lỗi HA:** tắt một Prometheus, một Alertmanager và mô phỏng mất kết nối giữa peers trong môi trường kiểm thử; xác nhận khả năng tiếp tục gửi alert và quan sát hành vi duplicate khi có partition.
10. **Triển khai theo đợt:** quan sát notification count, lỗi gửi, peer health và phản hồi của đội trực trước khi mở rộng toàn bộ cụm.

Không thay đổi đồng thời external labels, alert relabeling, grouping và topology peer nếu không có khả năng tách nguyên nhân khi kết quả sai. Mỗi thay đổi nên có cấu hình trước/sau và phương án rollback.

## 11. Ma trận kiểm thử dedup

| Tình huống | Kết quả mong đợi | Cần kiểm tra |
|---|---|---|
| Hai Prometheus replicas tạo cùng alert | Cùng label set sau alert relabeling | Fingerprint, cluster label và replica label đã bị loại |
| Hai replica có external label cluster khác nhau | Không bị gộp như cùng một HA pair | Phát hiện sai cấu hình cluster |
| Hai cụm độc lập cùng alertname/service | Giữ hai alert riêng | Cluster label vẫn còn |
| Hai Alertmanager peers nhận cùng alert | Một notification theo trạng thái cluster khỏe | Notification log và peer membership |
| Một Alertmanager node dừng | Các peer còn lại tiếp tục nhận và xử lý alert | Prometheus gửi tới toàn bộ endpoint, peer health |
| Cluster gossip bị phân vùng | Có thể xuất hiện notification lặp; cảnh báo cluster health | Network partition, log và idempotency ở receiver |
| Group_by bỏ region | Một notification có thể chứa alert nhiều vùng | Các alert riêng vẫn được giữ trong group |
| Group_by thêm region | Notification tách theo vùng | Hành động khôi phục theo region |
| Receiver timeout | Có thể có retry hoặc gửi lại | Idempotency và delivery failure |
| Thay đổi rule chỉ trên một replica | Alert có thể khác label hoặc điều kiện firing | Đồng bộ rule files và rollout |

Có thể dùng các lệnh kiểm tra cấu hình:

~~~bash
promtool check config prometheus.yml
promtool check rules rules.yml
amtool check-config alertmanager.yml
~~~

Nếu có rule unit tests, dùng promtool test rules với dữ liệu mẫu để kiểm tra điều kiện alert và nhãn đầu ra. Sau đó kiểm tra alert thực tế ở Alertmanager hoặc receiver staging để xác nhận alert relabeling đã xóa đúng nhãn replica và vẫn giữ cluster.

Các kiểm tra vận hành nên quan sát:

- Số Alertmanager peers đang tham gia cluster và trạng thái gossip.
- Số alert đang firing, số notification được gửi và số lần gửi thất bại.
- Độ dài queue gửi notification và độ trễ từ firing đến notification.
- Tỷ lệ notification bị lặp tại receiver hoặc ticketing system.
- Số alert thiếu cluster, service hoặc owner label.
- Khác biệt cấu hình rule và external labels giữa các Prometheus replicas.

Tên metric và endpoint trạng thái cụ thể có thể thay đổi theo phiên bản. Dùng metrics endpoint và tài liệu phiên bản đang triển khai để chọn chỉ số tương ứng; không coi việc không thấy notification lặp là bằng chứng cluster đang khỏe nếu peer membership hoặc delivery queue đã lỗi.

## 12. Các lỗi thường gặp và cách xử lý

- **Giữ nhãn replica trong alert:** hai Prometheus tạo fingerprint khác nhau. Dùng alert_relabel_configs để loại bỏ đúng nhãn replica trước khi gửi trực tiếp tới Alertmanager.
- **Cluster label khác nhau giữa hai replica:** alert không được nhận diện là cùng một cặp HA. Đồng bộ cluster label, chỉ để nhãn replica khác nhau.
- **Xóa cluster label trên các cụm độc lập:** alert của hai cụm có thể bị gộp nhầm. Giữ cluster để phân biệt phạm vi sự cố.
- **Chỉ cấu hình Prometheus gửi tới một Alertmanager:** node khác có thể không nhận alert và failover không như mong muốn. Khai báo tất cả peers.
- **Đặt load balancer trước cụm Alertmanager:** alert chỉ đến một node theo mỗi request, khó bảo đảm mọi peer nhận dữ liệu. Gửi trực tiếp tới từng peer theo hướng dẫn HA.
- **Alertmanager peers không cùng cluster:** mỗi nhóm gửi notification riêng. Kiểm tra peer discovery, port TCP/UDP và cluster identity.
- **Cấu hình Alertmanager lệch nhau:** route hoặc receiver khác nhau tạo hành vi notification không nhất quán. Quản lý cấu hình tập trung và rollout đồng bộ.
- **Nhầm grouping với dedup:** một notification có thể chứa nhiều alert riêng. Kiểm tra label set và group key thay vì chỉ đếm số thông báo.
- **Inhibition để che duplicate:** inhibition có thể chặn một alert hợp lệ hoặc che sự cố độc lập. Chuẩn hóa identity trước, dùng inhibition cho quan hệ nguyên nhân/triệu chứng.
- **Giả định exactly-once:** network partition hoặc retry có thể tạo notification lặp. Thiết kế receiver idempotent và theo dõi cluster health.
- **Áp dụng labeldrop cho Mimir/Cortex HA tracker:** xóa nhãn replica quá sớm có thể làm mất tín hiệu leader/follower. Theo đúng cơ chế HA tracker của nền tảng.

## 13. Checklist trước khi đưa HA dedup vào production

- [ ] Xác định rõ Prometheus replicas nào thuộc cùng một HA pair và scrape cùng phạm vi.
- [ ] External label cluster giống nhau trong cùng cặp; nhãn prometheus_replica khác nhau.
- [ ] Alert relabeling loại bỏ đúng nhãn replica trước khi gửi trực tiếp tới Alertmanager.
- [ ] Cluster, region, service và các nhãn phân biệt sự cố độc lập vẫn được giữ.
- [ ] Các Prometheus replicas dùng cùng rule logic và cấu hình alert delivery.
- [ ] Mỗi Prometheus gửi alert tới tất cả Alertmanager peers trong cụm.
- [ ] Alertmanager peers có cluster gossip hoạt động và cùng cấu hình route/receiver.
- [ ] Cổng HTTP nhận alert và cổng cluster gossip được phân biệt, mở đúng theo topology.
- [ ] Grouping được thiết kế theo hành động; không nhầm grouping với dedup.
- [ ] Receiver có cơ chế idempotency khi workflow đích cần chống gửi lặp.
- [ ] Đã thử duplicate, node failure, network partition, cluster label drift và resolved.
- [ ] Metrics query dedup và alert delivery dedup được kiểm tra như hai luồng riêng.
- [ ] Có dashboard và cảnh báo cho peer health, delivery error, queue và notification lặp.

Khử trùng lặp hiệu quả bắt đầu từ danh tính alert nhất quán giữa các Prometheus replicas, tiếp tục bằng việc gửi alert tới toàn bộ Alertmanager peers và đồng bộ trạng thái notification trong cùng cluster. Khi giữ cluster label để phân biệt các cụm độc lập, loại bỏ riêng nhãn replica khỏi alert trực tiếp, thiết kế grouping theo nhu cầu đội trực và kiểm thử cả trường hợp mạng phân vùng, hệ thống HA có thể giảm page lặp mà vẫn giữ được những sự cố độc lập cần được xử lý.

