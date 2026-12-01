# Kết hợp gom nhóm, khử trùng lặp và ức chế theo phụ thuộc

Bão cảnh báo thường xuất hiện khi một nguyên nhân duy nhất tạo ra nhiều triệu chứng ở các tầng khác nhau. Một cụm cơ sở dữ liệu mất kết nối có thể đồng thời làm tăng độ trễ API, cạn connection pool, lỗi worker và backlog hàng đợi. Nếu mỗi quy tắc gửi một page riêng, người trực nhận hàng chục thông báo nhưng vẫn chỉ có một vấn đề gốc cần điều phối.

Để giảm nhiễu, cần phối hợp ba cơ chế có mục đích khác nhau: **khử trùng lặp (deduplication)** nhận diện cùng một cảnh báo được gửi lặp lại; **gom nhóm (grouping)** tập hợp nhiều cảnh báo có liên quan vào một thông báo; và **ức chế theo phụ thuộc (inhibition)** tạm ngăn thông báo của triệu chứng thứ cấp khi một cảnh báo nguyên nhân đã được xác nhận trong cùng phạm vi. Với `DEVOPS_ALERTING_STRATEGY`, các cơ chế này cần bảo toàn tín hiệu về ảnh hưởng người dùng và SLO, đồng thời giúp người trực nhìn thấy nguyên nhân, phạm vi và hành động cần làm.

## 1. Nhận diện một alert storm

Một alert storm là tình huống hệ thống phát ra lượng cảnh báo hoặc thông báo vượt quá khả năng tiếp nhận và xử lý của người vận hành. Nó có thể bắt nguồn từ:

- Một lỗi hạ tầng lan truyền qua nhiều dịch vụ phụ thuộc.
- Một thay đổi triển khai làm nhiều chỉ số cùng vượt ngưỡng.
- Một quy tắc quá nhạy kích hoạt liên tục quanh ngưỡng.
- Nhãn cảnh báo không ổn định khiến cùng một triệu chứng bị xem như nhiều cảnh báo khác nhau.
- Retry, flapping hoặc sự cố kết nối khiến thông báo được gửi đi lặp lại.
- Một route định tuyến quá rộng, gửi cùng tín hiệu đến nhiều đội không cần hành động riêng.

Không phải cứ có nhiều cảnh báo cùng lúc là alert storm. Một sự cố diện rộng có thể cần nhiều đội xử lý và nhiều cảnh báo độc lập. Vấn đề xuất hiện khi thông báo trùng lặp, không thể hiện quan hệ nguyên nhân, hoặc khiến người trực khó nhận ra cảnh báo nào cần hành động trước.

Ví dụ, khi database `orders-primary` ngừng phục vụ, các dịch vụ `checkout`, `inventory` và `order-history` có thể đồng thời báo lỗi truy vấn. Nếu mỗi service gửi page mỗi phút, đội trực có thể nhận hàng trăm thông báo. Trong khi đó, cảnh báo `DatabaseUnavailable` của đội dữ liệu mới là tín hiệu nguyên nhân có khả năng giải thích phần lớn triệu chứng. Mục tiêu thiết kế là đưa tín hiệu nguyên nhân và phạm vi ảnh hưởng lên đầu, gom các triệu chứng phù hợp, và giữ lại cảnh báo độc lập cần hành động riêng.

## 2. Phân biệt ba cơ chế

| Cơ chế | Vấn đề giải quyết | Đầu vào thường dùng | Kết quả |
| --- | --- | --- | --- |
| Deduplication | Cùng một alert identity hoặc notification bị lặp | Fingerprint/label set và trạng thái đã gửi | Tránh gửi lại thông báo giống nhau khi không có thay đổi cần thông báo |
| Grouping | Nhiều alert khác nhau cùng cần một lần phản ứng | Các nhãn nhóm như environment, region, cluster, service hoặc team | Một notification chứa nhiều alert liên quan |
| Inhibition | Cảnh báo triệu chứng trở nên dư thừa khi nguyên nhân cấp cao hơn đang hoạt động | Quan hệ source-target và nhãn phạm vi phải khớp | Tạm ngăn notification của alert đích trong thời gian source alert phù hợp đang firing |

Ba cơ chế có thể cùng áp dụng cho một sự cố, nhưng không thay thế nhau. Dedup không gom hai alert khác fingerprint. Grouping không xác định alert nào là nguyên nhân. Inhibition không gộp nội dung thành một alert; nó kiểm soát việc gửi thông báo của alert thứ cấp.

Một cơ chế khác là **silence**: người vận hành chủ động tắt thông báo theo điều kiện, lý do và khoảng thời gian xác định, thường dùng cho bảo trì đã lên lịch hoặc một tình huống đã được chấp nhận. Silence không phải là cách thay thế cho inhibition theo quan hệ phụ thuộc. Silence cần người tạo, thời điểm hết hạn và phạm vi rõ ràng; inhibition được áp dụng tự động khi điều kiện source-target thỏa mãn.

## 3. Deduplication: nhận diện cùng một cảnh báo

### Alert identity và fingerprint

Trong nhiều hệ thống cảnh báo, identity của một alert được xác định từ tập nhãn (label set). Cùng một tập nhãn tạo ra cùng fingerprint; khi một alert được cập nhật hoặc gửi lại với cùng identity, hệ thống có thể xem đó là cùng một alert đang tồn tại thay vì một sự kiện mới.

Ví dụ, hai lần gửi cùng tập nhãn sau đây có cùng identity:

```yaml
labels:
  alertname: ApiHighErrorRate
  service: checkout
  environment: production
  region: ap-southeast-1
  severity: page
```

Nếu thêm `pod: checkout-7d9f8`, tập nhãn thay đổi và fingerprint cũng thay đổi. Khi mỗi pod phát một alert riêng, deduplication không thể coi chúng là cùng một alert; grouping mới là cơ chế thích hợp để gom các alert theo service hoặc cluster.

Trong Alertmanager, việc khử trùng lặp notification còn dựa trên trạng thái thông báo đã gửi cho một alert group. Vì vậy cần phân biệt:

- **Alert deduplication:** nhận diện các bản cập nhật có cùng identity, thường dựa trên labels/fingerprint.
- **Notification deduplication:** tránh gửi lại một notification đã được gửi khi trạng thái của group không có thay đổi cần thông báo.
- **Event deduplication ở nguồn:** producer hoặc hệ thống tiếp nhận loại bỏ sự kiện lặp trước khi tạo alert. Cơ chế này nằm ngoài dedup notification của Alertmanager.

Đừng giả định notification dedup sẽ gộp mọi alert có cùng nội dung. Hai alert có tên hoặc nhãn khác nhau vẫn có thể là hai identity khác nhau dù cùng mô tả một triệu chứng.

### Giữ nhãn ổn định

Nhãn dùng để nhận diện alert cần ổn định trong suốt thời gian một điều kiện cảnh báo đang hoạt động. Đặt giá trị thay đổi liên tục vào labels sẽ tạo fingerprint mới và làm tăng số alert. Ví dụ, không nên đưa các giá trị sau vào labels của alert:

- Timestamp của lần lỗi gần nhất.
- Request ID, trace ID, user ID hoặc order ID.
- Giá trị đo chính xác như tỷ lệ lỗi `0.127` nếu nó thay đổi theo từng lần đánh giá.
- Nội dung lỗi tự do hoặc chuỗi exception có thể thay đổi liên tục.

Những dữ liệu chi tiết này phù hợp hơn trong annotations, log hoặc trace. Labels nên giữ các chiều ổn định để định danh và định tuyến như `alertname`, `service`, `team`, `environment`, `region`, `cluster`, `dependency` và `severity`.

Nếu một alert cần hiển thị giá trị hiện tại, đưa giá trị đó vào annotation hoặc template notification. Tránh làm identity thay đổi chỉ vì con số trong mô tả thay đổi.

### Ví dụ cùng một triệu chứng bị tách thành nhiều identity

Giả sử 20 pod của `checkout` cùng có tỷ lệ lỗi cao. Nếu mỗi alert mang nhãn `pod`, hệ thống tạo 20 fingerprint. Đây không nhất thiết là sai: nhãn pod giúp điều tra. Nhưng nếu page riêng cho từng pod không dẫn đến hành động riêng, nên giữ pod trong dữ liệu chi tiết và gom notification theo các nhãn đại diện cho phạm vi xử lý.

Không xóa nhãn hữu ích chỉ để giảm số alert. Hãy xác định nhãn nào cần cho identity, nhãn nào cần cho routing/grouping và nhãn nào chỉ cần trong log hoặc annotation. Nếu bỏ `region` hoặc `cluster` khỏi identity, hai sự cố độc lập ở hai vùng có thể bị nhập nhằng; nếu dùng `request_id`, cùng một sự cố có thể nổ ra hàng nghìn alert.

## 4. Grouping: gom những alert cần cùng một phản ứng

Grouping tập hợp nhiều alert vào một notification dựa trên khóa nhóm (group key). Trong Alertmanager, khóa này được xác định bởi route và danh sách `group_by`. Các alert có cùng giá trị ở những nhãn nhóm sẽ nằm trong cùng một group của route đó.

Ví dụ, cấu hình:

```yaml
group_by: [environment, region, cluster, team]
```

sẽ gom các alert có cùng môi trường, vùng, cụm và đội phụ trách. Một notification có thể chứa nhiều alertname hoặc service nếu chúng cùng thuộc một phạm vi điều phối. Nếu thêm `service` vào `group_by`, alert của `checkout` và `inventory` có thể tách thành hai group; điều này phù hợp khi hai đội cần xử lý độc lập, nhưng không phù hợp nếu một sự cố cluster duy nhất cần một page chung.

### Chọn khóa nhóm theo hành động vận hành

Hãy bắt đầu bằng câu hỏi: “Nếu các alert này cùng xuất hiện, người trực có thực hiện cùng một hành động đầu tiên không?” Nếu có, chúng có thể phù hợp để cùng group. Nếu cần người nhận, runbook hoặc quyết định khác nhau, hãy cân nhắc tách group.

| Mục tiêu grouping | Nhãn thường phù hợp | Khi nào dùng |
| --- | --- | --- |
| Một sự cố hạ tầng theo cụm | `environment`, `region`, `cluster`, `team` | Nhiều node hoặc service bị ảnh hưởng bởi cùng một cụm lỗi |
| Một dịch vụ trong một vùng | `environment`, `region`, `service`, `team` | Cần một nhóm thông báo cho các triệu chứng của cùng service |
| Một loại tín hiệu theo phạm vi | `environment`, `service`, `alertname`, `team` | Cùng loại cảnh báo ở nhiều instance cần được tổng hợp |
| Một dependency dùng chung | `environment`, `region`, `dependency`, `team` | Nhiều service cùng báo lỗi do một dependency có thể được nhận diện chung |

Không có một `group_by` đúng cho toàn bộ hệ thống. Root infrastructure route và service-specific route có thể cần khóa nhóm khác nhau. Cấu hình quá rộng làm một notification chứa nhiều sự cố độc lập; cấu hình quá chi tiết khiến một sự cố bị chia thành nhiều page.

### Tránh khóa nhóm có cardinality cao

Thông thường không nên group theo `pod`, `instance`, `container_id`, `request_id` hoặc `trace_id`. Các nhãn này có thể khác nhau ở từng bản sao và làm vỡ nhóm. Giữ chúng trong alert để người trực có thể xem danh sách instance bị ảnh hưởng hoặc mở dashboard, nhưng chọn khóa nhóm ở cấp dịch vụ, cụm, vùng hoặc dependency.

Tránh dùng nhãn thiếu ổn định hoặc không được chuẩn hóa. Nếu cùng một vùng được ghi lúc là `ap-southeast-1`, lúc là `apse1`, grouping sẽ tạo hai nhóm. Cần thống nhất quy ước labels tại nguồn hoặc qua relabeling trước khi áp dụng grouping và inhibition.

### Điều chỉnh thời gian gom nhóm

Ba tham số thường gặp trong Alertmanager có ảnh hưởng trực tiếp đến độ trễ và mức nhiễu:

- `group_wait`: khoảng chờ sau khi alert đầu tiên của group đến. Khoảng chờ này cho phép các alert liên quan vừa phát sinh được gom vào notification đầu tiên. Đặt quá dài làm chậm page; đặt quá ngắn có thể gửi nhiều cập nhật riêng lẻ khi các triệu chứng đến lệch nhau vài giây.
- `group_interval`: khoảng tối thiểu giữa các notification cập nhật cho một group đã tồn tại khi có thay đổi mới. Khoảng này quá ngắn làm người trực nhận nhiều cập nhật; quá dài có thể làm chậm thông tin quan trọng.
- `repeat_interval`: khoảng thời gian nhắc lại notification khi alert vẫn còn firing và không có thay đổi khác cần gửi. Nhắc quá dày tạo nhiễu; nhắc quá thưa khiến sự cố kéo dài dễ bị quên. Trong Alertmanager, repeat interval có thể được làm tròn theo group interval.

Ví dụ khởi đầu cho thông báo thông thường có thể là `group_wait: 30s`, `group_interval: 5m`, `repeat_interval: 4h`. Với page khẩn cấp, có thể giảm `group_wait` và chọn chính sách nhắc lại ngắn hơn. Đây chỉ là giá trị minh họa; cần kiểm tra thời gian phát hiện, acknowledgement và escalation thực tế của đội trực.

## 5. Inhibition: ức chế triệu chứng theo quan hệ phụ thuộc

### Mô hình source và target

Inhibition áp dụng khi một alert nguồn (source) đang hoạt động và một alert đích (target) thỏa mãn điều kiện. Source đại diện cho nguyên nhân hoặc sự cố cấp cao hơn; target đại diện cho một hay nhiều triệu chứng mà người trực không cần nhận notification riêng trong cùng phạm vi.

Ví dụ chuỗi phụ thuộc:

```mermaid
flowchart TD
    A[Database orders-primary mất kết nối] --> B[Connection pool của checkout cạn]
    A --> C[Truy vấn inventory thất bại]
    A --> D[Order history tăng độ trễ]
    B --> E[API checkout tăng tỷ lệ lỗi]
    C --> F[Worker cập nhật tồn kho retry]
```

Nếu `DatabaseUnavailable` đã firing cho `orders-primary`, các cảnh báo `DatabaseConnectionPoolExhausted` và `DatabaseLatencyHigh` trong cùng database cluster có thể chỉ là hệ quả. Inhibition có thể ngăn notification riêng của hai cảnh báo này trong lúc source alert đang hoạt động. Các alert target vẫn tồn tại để quan sát trên dashboard và phục vụ điều tra; inhibition không xóa dữ liệu hay làm cho điều kiện cảnh báo biến mất.

### Ba phần của một inhibition rule

Một inhibition rule trong Alertmanager có ba thành phần quan trọng:

1. **`source_matchers`:** xác định alert nào đủ điều kiện làm nguyên nhân cấp cao. Nên chọn alert có tín hiệu đáng tin cậy và hành động xử lý rõ ràng.
2. **`target_matchers`:** xác định những alert triệu chứng có thể bị ức chế. Phạm vi phải hẹp và dựa trên quan hệ phụ thuộc đã biết.
3. **`equal`:** liệt kê các nhãn phải có cùng giá trị giữa source và target, chẳng hạn `environment`, `region` và `db_cluster`.

Ví dụ:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="DatabaseUnavailable"
      - severity="page"
      - db_cluster!=""
    target_matchers:
      - alertname=~"DatabaseConnectionPoolExhausted|DatabaseLatencyHigh"
    equal:
      - environment
      - region
      - db_cluster
```

Trong ví dụ, chỉ cảnh báo nguồn `DatabaseUnavailable` có severity page mới ức chế hai loại cảnh báo đích, và chỉ khi cùng `environment`, `region`, `db_cluster`. Điều kiện `db_cluster!=""` yêu cầu nhãn phạm vi có giá trị. Đây là cách tránh trường hợp source và target cùng thiếu nhãn trong danh sách `equal` rồi vô tình được coi là cùng phạm vi. Hãy xác nhận cú pháp matcher phù hợp với phiên bản Alertmanager đang dùng.

### Chọn quan hệ phụ thuộc, không chỉ chọn alert có severity cao

Một cảnh báo severity cao không tự động là nguyên nhân của mọi cảnh báo severity thấp. Chỉ tạo inhibition khi có quan hệ nhân quả hoặc quan hệ phụ thuộc được hiểu rõ. Ví dụ, `ClusterUnreachable` có thể ức chế `NodeNotReady` trong cùng cluster. Nhưng một cảnh báo CPU cao trên một node không nên tự động ức chế mọi cảnh báo latency của service trong cả region.

Trước khi thêm rule, hãy ghi lại:

- Thành phần nào phụ thuộc vào thành phần nào?
- Alert nguồn chứng minh điều kiện gốc nào?
- Những alert đích nào thực sự là hệ quả và không cần page riêng?
- Nhãn nào xác định đúng ranh giới môi trường, vùng, cụm hoặc dependency?
- Alert đích nào vẫn cần được gửi vì nó biểu thị ảnh hưởng độc lập tới người dùng?

Nếu database mất kết nối, page `CheckoutPaymentFailure` có thể vẫn cần gửi tới đội checkout vì nó phản ánh ảnh hưởng trực tiếp tới người dùng và có thể cần quyết định giảm thiểu riêng. Trong khi đó, cảnh báo kỹ thuật lặp lại về connection pool có thể chỉ cần được gom hoặc ức chế. Chính sách cần phân biệt thông tin giải thích nguyên nhân với tín hiệu ảnh hưởng có owner và hành động riêng.

### Thời gian sống của inhibition

Inhibition chỉ có hiệu lực khi source alert đang firing và target alert khớp điều kiện. Khi source resolved, target vẫn firing có thể trở lại được gửi theo trạng thái hiện tại của group và notification policy. Vì vậy, sau khi source hết cảnh báo, người trực cần kiểm tra xem triệu chứng đã thực sự hết hay vẫn còn một sự cố độc lập.

Source alert sai hoặc quá nhạy có thể ức chế nhầm nhiều target. Nếu source liên tục flapping, notification của target có thể bị ngăn rồi xuất hiện trở lại nhiều lần. Chỉ dùng source có ngưỡng được kiểm chứng, thời gian duy trì phù hợp và labels xác định phạm vi chính xác.

Alertmanager không dùng inhibition để thay thế việc sửa alert rule hoặc điều tra. Target vẫn nên hiển thị trong dashboard và có thể được lưu trong hồ sơ sự cố. Inhibition là chính sách notification, không phải cơ chế xóa triệu chứng.

## 6. Kết hợp ba cơ chế trong một luồng xử lý

Có thể hình dung luồng vận hành theo các bước logic sau. Thứ tự nội bộ cụ thể có thể khác giữa các sản phẩm, nhưng trách nhiệm của từng cơ chế cần rõ:

```mermaid
flowchart TD
    A[Alert rules phát sinh cảnh báo] --> B[Chuẩn hóa labels và xác định identity]
    B --> C[Định tuyến theo service, team và severity]
    C --> D[Dedup: nhận diện alert/notification đã có]
    D --> E[Grouping: gom alert theo khóa nhóm]
    E --> F[Inhibition: đánh giá source-target theo dependency]
    F --> G{Có notification cần gửi?}
    G -- Có --> H[Gửi tới receiver và lịch trực]
    G -- Không --> I[Giữ trạng thái để quan sát và điều tra]
    H --> J[Acknowledge, xử lý và cập nhật sự cố]
```

Khi triển khai, hãy kiểm tra cách công cụ thực hiện routing, inhibition, grouping và deduplication để không giả định thứ tự trên là thứ tự thực thi bắt buộc. Điều quan trọng là alert phải được gắn nhãn nhất quán trước khi các cơ chế này đánh giá chúng.

### Một ví dụ kết hợp

Giả sử một database cluster gặp sự cố và tạo ra các alert:

| Alert | Labels quan trọng | Ý nghĩa |
| --- | --- | --- |
| `DatabaseUnavailable` | `db_cluster=orders-primary`, `region=ap-southeast-1`, `severity=page` | Nguyên nhân gốc có khả năng ảnh hưởng nhiều service |
| `DatabaseConnectionPoolExhausted` | Cùng `db_cluster`, `region`, `environment` | Triệu chứng ở tầng kết nối |
| `DatabaseLatencyHigh` | Cùng `db_cluster`, `region`, `environment` | Triệu chứng độ trễ của database |
| `CheckoutPaymentFailure` | `service=checkout`, `region=ap-southeast-1`, `severity=page` | Ảnh hưởng trực tiếp tới giao dịch thanh toán |
| `InventoryWorkerRetrying` | `service=inventory`, `region=ap-southeast-1`, `severity=warning` | Tác động tới worker xử lý nền |

Quy trình có thể kết hợp như sau:

1. Dedup nhận diện các bản cập nhật lặp của cùng `DatabaseUnavailable` theo identity ổn định.
2. Grouping gom các cảnh báo liên quan cùng cluster vào notification của đội dữ liệu; các pod hoặc instance khác nhau không tạo page riêng.
3. Inhibition tạm ngăn notification của `DatabaseConnectionPoolExhausted` và `DatabaseLatencyHigh` trong cùng `orders-primary`.
4. `CheckoutPaymentFailure` vẫn được gửi tới đội checkout nếu đội này cần hành động giảm thiểu hoặc giao tiếp với người dùng.
5. `InventoryWorkerRetrying` có thể được đưa vào group cập nhật hoặc chuyển thành ticket tùy chính sách; không tự động ức chế nếu nó cần xử lý retry hoặc bảo vệ dữ liệu riêng.

Nhờ đó, đội dữ liệu nhận một tín hiệu nguyên nhân rõ ràng, đội checkout vẫn thấy tác động người dùng, còn các thông báo kỹ thuật trùng lặp không tạo thêm page không cần thiết.

## 7. Ví dụ cấu hình Alertmanager

Đoạn cấu hình dưới đây minh họa route, group key và inhibition cho môi trường production. Tên receiver chỉ là tên logic, cần được ánh xạ tới paging, ticket hoặc kênh thông báo thật.

```yaml
route:
  receiver: platform-triage
  group_by: [environment, region, cluster, team]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
        - environment="production"
      receiver: platform-oncall
      group_wait: 10s
      repeat_interval: 30m
    - matchers:
        - severity="warning"
      receiver: platform-ticket

inhibit_rules:
  - source_matchers:
      - alertname="DatabaseUnavailable"
      - severity="page"
      - db_cluster!=""
    target_matchers:
      - alertname=~"DatabaseConnectionPoolExhausted|DatabaseLatencyHigh"
    equal: [environment, region, db_cluster]

receivers:
  - name: platform-triage
  - name: platform-oncall
  - name: platform-ticket
```

Đây là ví dụ cấu trúc, chưa phải cấu hình triển khai hoàn chỉnh. Mỗi receiver cần cấu hình tích hợp thật; route cần được rà soát với cây ownership; `team` trong group key phải được gắn nhất quán. Nếu source và target được định tuyến tới các team khác nhau, cần xác nhận chính sách grouping và receiver có giữ được đường thông báo tới đội cần hành động hay không.

Lưu ý: `group_by` ở route gốc ảnh hưởng tới các route con nếu chúng không ghi đè. Nếu cần gom toàn bộ cảnh báo cùng cluster bất kể service, đừng đưa `service` vào khóa nhóm của route đó. Nếu muốn mỗi service có một notification riêng, hãy thêm `service`. Khi dùng `alertname` trong `group_by`, các alert khác tên sẽ nằm ở group khác; bỏ `alertname` chỉ khi chúng thực sự có thể được xử lý chung.

## 8. Chuẩn hóa labels để ba cơ chế hoạt động đúng

Labels là hợp đồng giữa alert rules, routing, grouping và inhibition. Một schema cơ bản có thể gồm:

```yaml
labels:
  service: checkout
  team: commerce
  environment: production
  region: ap-southeast-1
  cluster: prod-az-a
  dependency: orders-primary
  severity: page
```

Không phải alert nào cũng cần mọi nhãn. Nhưng với các nhãn được dùng trong `equal`, source và target phải có giá trị tương ứng, ổn định. Với dependency cụ thể, nên dùng nhãn định danh tài nguyên như `db_cluster` thay vì nhãn chung `dependency` nếu nhiều tầng có tên dependency trùng nhau.

Các nguyên tắc chuẩn hóa:

- Dùng cùng tên và cùng cách viết cho environment, region, cluster và service trên toàn bộ rule liên quan.
- Dùng giá trị có kiểm soát, không tự do nhập chuỗi từ exception hoặc tên pod ngẫu nhiên.
- Phân biệt `service` sở hữu alert với `dependency` đang được service sử dụng.
- Giữ labels dùng để routing và inhibition trong alert rule hoặc relabeling đã được kiểm thử.
- Đặt thông tin biến động, giá trị đo và liên kết điều tra trong annotations.
- Định nghĩa nhãn bắt buộc cho mỗi loại alert và cảnh báo riêng khi metadata bị thiếu.

Nếu thiếu `region` ở cả source và target, một inhibition rule có `equal: [region]` có thể đánh giá hai giá trị rỗng là bằng nhau trong một số triển khai. Điều đó có thể làm alert ở các vùng khác nhau bị ức chế ngoài ý muốn. Yêu cầu nhãn không rỗng bằng matcher, kiểm tra schema và thử các trường hợp thiếu nhãn trước khi đưa rule vào production.

## 9. Tránh các lỗi thiết kế phổ biến

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng dedup để giải quyết các alert có labels khác nhau | Nhiều page vẫn xuất hiện vì fingerprint khác | Chọn grouping phù hợp hoặc sửa labels không ổn định |
| Group theo `pod` hoặc `instance` | Mỗi replica tạo một nhóm riêng | Group theo service, cluster, region hoặc team; giữ instance trong chi tiết |
| Group quá rộng theo mỗi `environment` | Nhiều sự cố độc lập bị nhập thành một notification khó xử lý | Bổ sung service, cluster hoặc dependency theo ranh giới hành động |
| Inhibit mọi alert warning khi có một alert page | Triệu chứng độc lập hoặc ảnh hưởng người dùng bị che | Chỉ target các alert có quan hệ phụ thuộc đã xác nhận |
| Source alert quá yếu hoặc flapping | Target bị ức chế nhầm hoặc notification xuất hiện lại liên tục | Tăng độ tin cậy source, hiệu chỉnh `for` và kiểm tra dữ liệu |
| Thiếu nhãn trong `equal` | Inhibit có thể vượt phạm vi mong muốn | Bắt buộc nhãn không rỗng và kiểm thử mismatch |
| Inhibit alert ảnh hưởng người dùng mà không có owner thay thế | Đội chịu tác động không biết để giảm thiểu | Giữ page hoặc route riêng cho tín hiệu cần hành động |
| `group_wait` quá dài cho page khẩn cấp | Chậm phản ứng ban đầu | Đặt thời gian ngắn cho route page và đo end-to-end latency |
| `repeat_interval` quá ngắn | Nhắc lại liên tục dù không có thay đổi | Điều chỉnh theo severity, acknowledgement và quy trình escalation |
| Silence không có hạn hết | Alert bị tắt lâu sau khi bảo trì kết thúc | Bắt buộc lý do, owner và expiry; rà soát silence định kỳ |
| Chỉ đếm số notification đã giảm | Có thể bỏ sót sự cố thay vì giảm nhiễu | Đo cùng lúc incident detection, SLO violation và page có hành động hữu ích |

## 10. Kiểm thử grouping, deduplication và inhibition

Không nên bật một bộ rule mới trên production chỉ dựa vào việc cấu hình có vẻ hợp lý. Hãy kiểm thử bằng alert mẫu trong staging hoặc công cụ kiểm tra cấu hình, rồi diễn tập đường thông báo với đội trực.

| Kịch bản | Dữ liệu thử | Kết quả mong đợi |
| --- | --- | --- |
| Cùng alert được gửi lặp | Gửi lại cùng tập labels nhiều lần | Identity được nhận diện ổn định, không tạo page mới cho mỗi lần refresh |
| Cùng triệu chứng trên nhiều pod | Phát alert với cùng service/cluster nhưng pod khác nhau | Notification được gom theo khóa nhóm; chi tiết vẫn liệt kê instance bị ảnh hưởng |
| Hai cluster độc lập | Phát cùng alertname ở hai cluster | Không gộp thành một sự cố nếu cluster là ranh giới xử lý |
| Nhiều loại alert cùng một sự cố | Phát các alert khác alertname nhưng cùng group labels | Một group notification chứa các alert liên quan khi route được cấu hình như vậy |
| Source và target cùng dependency | Source firing, target khớp matcher và labels `equal` | Notification target bị ức chế theo rule |
| Source và target khác vùng | Giữ alertname nhưng đổi `region` hoặc `db_cluster` | Target ở phạm vi khác không bị ức chế |
| Source thiếu nhãn bắt buộc | Bỏ `db_cluster` khỏi source | Rule không ức chế target ngoài ý muốn; metadata thiếu được phát hiện |
| Target là tác động độc lập | Phát `CheckoutPaymentFailure` cùng lúc với database alert | Page tới đội checkout vẫn được gửi nếu có hành động riêng |
| Source resolved, target còn firing | Kết thúc source nhưng giữ target | Target trở lại chính sách thông báo bình thường và được đánh giá lại |
| Source flapping | Cho source liên tục firing/resolved | Đo được việc notification target bị ngăn/mở lại và hiệu chỉnh rule |
| HA replicas | Gửi alert identity giống nhau từ các replica | Không tạo page trùng cho cùng alert group theo cơ chế HA của hệ thống |
| Thay đổi labels | Thêm hoặc đổi một nhãn identity | Xác nhận alert mới được tạo có chủ đích và không làm tăng page ngoài dự kiến |

Ngoài kiểm tra từng rule, hãy thử cả chuỗi từ alert generator đến receiver: nhãn có đầy đủ không, route có chọn đúng receiver không, group key có đúng không, inhibition có áp dụng đúng phạm vi không, notification có chứa thông tin hữu ích không và người trực có xác nhận được không. Thử cả trường hợp receiver lỗi hoặc không có người acknowledge để xác minh escalation.

### Kiểm tra cấu hình và diễn tập

Với Alertmanager, dùng công cụ kiểm tra cấu hình phù hợp với phiên bản triển khai trước khi reload. Sau khi áp dụng, kiểm tra trạng thái rule, route và inhibition bằng alert thử. Đừng coi cấu hình hợp lệ về cú pháp là bằng chứng logic đã đúng; lỗi nguy hiểm nhất thường là matcher quá rộng hoặc labels `equal` không đại diện cho ranh giới dependency.

Ghi lại kết quả diễn tập: số alert đầu vào, số group tạo ra, số notification gửi, số target bị ức chế, receiver nhận, thời gian tới acknowledgement và trường hợp bị bỏ sót. Khi thay đổi `group_by` hoặc inhibition, so sánh với incident thật gần đây để xem một cảnh báo quan trọng có bị che hoặc một sự cố độc lập có bị gộp nhầm không.

## 11. Đo hiệu quả giảm nhiễu

Đếm tổng notification là chưa đủ. Một cấu hình có thể giảm notification bằng cách che mất cảnh báo quan trọng. Hãy theo dõi nhiều chỉ số:

- **Notification per incident:** số notification trung bình cho một incident có cùng nguyên nhân.
- **Duplicate notification rate:** tỷ lệ notification lặp mà không mang thêm thay đổi có ích.
- **Group size:** số alert trong mỗi group; group quá lớn có thể che khuất alert quan trọng.
- **Inhibition rate:** số target bị ức chế theo source và loại dependency.
- **Missed-action rate:** số sự cố có ảnh hưởng nhưng không có page hoặc không có owner nhận xử lý.
- **Time to acknowledge:** thời gian từ page đầu tiên tới khi có người xác nhận.
- **SLO detection coverage:** tỷ lệ vi phạm SLO có cảnh báo đúng thời gian.

Phân tích theo service, team, region và severity để tìm nơi còn nhiều nhiễu. Rà soát các trường hợp target bị ức chế nhưng sau đó vẫn cần hành động; đó là dấu hiệu rule đang quá rộng. Ngược lại, nếu nhiều alert con cùng một sự cố vẫn tạo page riêng, có thể group key chưa phù hợp hoặc source alert chưa đủ sớm.

Một thay đổi tốt cần giảm số lần người trực phải đọc cùng một thông tin mà vẫn giữ hoặc cải thiện khả năng phát hiện sự cố. Theo dõi cả false positive, false negative, thời gian acknowledgement và SLO; không tối ưu một con số notification riêng lẻ.

## 12. Quy trình vận hành và bảo trì chính sách

Mỗi rule grouping hoặc inhibition cần có người sở hữu và lý do thiết kế. Khi service hoặc dependency thay đổi, chính sách cảnh báo cũng phải được rà soát. Một quy trình thực tế gồm:

1. **Mô hình hóa dependency:** cập nhật quan hệ service, database, broker, cluster và vùng; xác định hướng phụ thuộc.
2. **Chuẩn hóa labels:** thống nhất service owner, environment, region, cluster và dependency ID.
3. **Xác định ranh giới group:** ghi rõ những alert nào cần cùng một người nhận và cùng hành động.
4. **Xác định source-target:** chỉ định nguyên nhân có thể ức chế triệu chứng nào, với điều kiện nhãn nào.
5. **Review tác động:** đội sở hữu service và đội trực kiểm tra những alert người dùng có thể bị ảnh hưởng.
6. **Test trong staging:** phát các trường hợp match, mismatch, thiếu nhãn, source flapping và alert độc lập.
7. **Triển khai có theo dõi:** áp dụng thay đổi, quan sát notification và SLO trong một khoảng thời gian đã thống nhất.
8. **Rà soát định kỳ:** kiểm tra inhibition không còn phù hợp, route cũ, receiver lỗi và silence quá hạn.

Khi có incident lớn, lưu lại ví dụ notification trước và sau khi áp dụng grouping/inhibition. Những ví dụ này giúp xác định liệu alert nào thực sự dư thừa, alert nào là tác động cần giữ, và nhãn nào phải được bổ sung.

## 13. Ví dụ xuyên suốt: mất kết nối một database dùng chung

Một database cluster phục vụ ba dịch vụ `checkout`, `inventory` và `order-history`. Trong vòng hai phút, database mất kết nối. Hệ thống phát hiện:

| Alert | Owner | Hành động cần thiết |
| --- | --- | --- |
| `DatabaseUnavailable` | Data Platform | Kiểm tra cluster, failover hoặc khôi phục database |
| `DatabaseConnectionPoolExhausted` | Data Platform / service owner | Xác nhận kết nối và giới hạn pool |
| `DatabaseLatencyHigh` | Data Platform | Kiểm tra trạng thái database và truy vấn |
| `CheckoutPaymentFailure` | Commerce | Giảm thiểu ảnh hưởng thanh toán, cập nhật hỗ trợ |
| `InventoryWorkerRetrying` | Inventory | Bảo vệ retry, kiểm tra backlog và tính idempotent |
| `OrderHistoryReadErrors` | Order History | Đánh giá ảnh hưởng đọc lịch sử và fallback |

Chính sách được thiết kế như sau:

- Alert `DatabaseUnavailable` có nhãn `db_cluster=orders-primary`, `environment=production`, `region=ap-southeast-1`, `severity=page`.
- Grouping theo `environment`, `region`, `cluster`, `team` gom các alert của cùng phạm vi hạ tầng, nhưng vẫn tách notification theo team nếu receiver cần xử lý khác nhau.
- Inhibition chỉ áp dụng cho `DatabaseConnectionPoolExhausted` và `DatabaseLatencyHigh` có cùng `db_cluster`, `environment`, `region`.
- `CheckoutPaymentFailure` vẫn page tới Commerce vì đội này cần quyết định giảm tải hoặc thông báo ảnh hưởng người dùng.
- `InventoryWorkerRetrying` được gửi dưới dạng warning/ticket nếu retry vẫn nằm trong chính sách; nếu backlog hoặc age vượt SLO thì cảnh báo tác động riêng phải được gửi.
- `OrderHistoryReadErrors` chỉ được gom với các alert khác nếu đội trực có cùng bước xử lý; nếu có fallback hoặc cam kết sản phẩm riêng thì giữ route riêng.

Khi database được khôi phục, source alert resolved. Nếu connection pool và latency đã ổn định, target không còn firing. Nếu một service vẫn có lỗi riêng, alert của service đó tiếp tục được gửi và được điều tra độc lập. Đội trực xác nhận cả database health, tỷ lệ lỗi người dùng, backlog worker và SLO trước khi đóng incident.

## 14. Checklist trước khi đưa grouping và inhibition vào production

- [ ] Đã phân biệt rõ deduplication, grouping, inhibition và silence.
- [ ] Labels định danh alert ổn định; không chứa timestamp, request ID hoặc dữ liệu biến động cao.
- [ ] `group_by` phản ánh cùng phạm vi xử lý và không gom các sự cố độc lập.
- [ ] Các nhãn có cardinality cao như pod, instance và request ID không được dùng làm khóa nhóm nếu không có lý do cụ thể.
- [ ] `group_wait`, `group_interval` và `repeat_interval` phù hợp với severity và quy trình trực.
- [ ] Mỗi inhibition rule có source đáng tin cậy, target hẹp và quan hệ dependency được ghi nhận.
- [ ] Các nhãn trong `equal` xác định đúng environment, region, cluster hoặc dependency và được yêu cầu không rỗng.
- [ ] Alert ảnh hưởng người dùng hoặc cần hành động độc lập vẫn có đường thông báo tới owner.
- [ ] Đã kiểm thử match, mismatch, thiếu nhãn, source resolved, source flapping và HA replicas.
- [ ] Dashboard vẫn hiển thị target bị ức chế để phục vụ điều tra.
- [ ] Đã đo notification per incident, inhibition rate, missed-action rate và thời gian acknowledgement.
- [ ] Có owner rà soát labels, routes, dependency graph, receiver và silence hết hạn.

Gom nhóm, khử trùng lặp và ức chế theo phụ thuộc chỉ hiệu quả khi được thiết kế dựa trên identity ổn định, ranh giới xử lý và quan hệ nguyên nhân rõ ràng. Dedup loại bỏ thông báo lặp của cùng alert, grouping đưa các tín hiệu cần cùng phản ứng vào một notification, còn inhibition tạm ngăn triệu chứng đã được một nguyên nhân cấp cao giải thích. Kết hợp đúng ba cơ chế giúp đội trực tập trung vào sự cố và tác động tới người dùng mà vẫn giữ đủ tín hiệu để phát hiện những vấn đề độc lập.
